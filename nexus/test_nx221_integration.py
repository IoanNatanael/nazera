"""NX-221 Phase 1 integration tests: NX-219 A + NX-220-R1 + NX-219 B + DomainGuard <-> ResourceRegistry."""
import json
import os
from pathlib import Path
import subprocess
import tempfile
import threading
import time
import unittest
from unittest.mock import patch

from nexus_conversations import Desk
from nexus_executor_resources import ResourceRegistry
from nexus_guard_r1 import CAPS, VERSION, DomainGuard
import nexus_orchestrator as nx
from nexus_quota import CodexQuotaObservation, CodexWindow
try:
    from nexus_ui.backend import BackendAdapter
except ModuleNotFoundError as exc:
    if exc.name != 'PySide6':
        raise
    BackendAdapter = None
import test_nx219_security_links as nx219b


class _FakeClock:
    def __init__(self, initial: float = 1_798_000_000.0):
        self.t = float(initial)

    def __call__(self) -> float:
        return self.t

    def advance(self, seconds: float) -> float:
        self.t += float(seconds)
        return self.t


class NX221IntegrationTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.clock = _FakeClock()

    def _obs(self, *, acct='acct-1', verified=True, w5=80, w7=60):
        now = self.clock()
        return CodexQuotaObservation(
            ok=True,
            reason='LIMIT_REACHED' if (w5 == 0 or w7 == 0) else 'CHECKED',
            observed_at=now,
            account_id=acct,
            identity_verified=verified,
            limit_id='codex',
            windows=(
                CodexWindow(300, 100 - w5, w5, now + 1800, 'EXHAUSTED' if w5 == 0 else 'OBSERVED'),
                CodexWindow(10080, 100 - w7, w7, now + 86400, 'EXHAUSTED' if w7 == 0 else 'OBSERVED'),
            ),
        )

    def _packet(self, url, **kw):
        base = {
            'bridge_version': VERSION,
            'caps': CAPS,
            'schema': 'reasoning_guard_v1',
            'reasoning': 'instant',
            'confidence': 'UI_ONLY',
            'ui': 'yes',
            'checked': int(self.clock() * 1000),
            'origin': url,
            'model': 'instant',
            'reason': 'OK',
            'quota': 'NO_VISIBLE_LIMIT',
        }
        base.update(kw)
        return base

    def test_01_production_bridge_defaults_fail_closed_with_registry_wired(self):
        store = nx.OrchestratorStore(self.root / 'orch')
        self.addCleanup(store.close)
        desk = Desk(self.root / 'desk')
        self.addCleanup(desk.close)
        coord_url = 'https://chatgpt.com/c/nx221-prod-coord'
        desk.register('COORDONATOR', coord_url)

        ap = nx.AutopilotController(store, background=False)
        ap.enabled = True
        p1 = self.root / 'prof1'
        p1.mkdir()
        ap.resource_registry.configure_codex_profile(
            'CODEX_1', str(p1), account_id='prod@example.com', identity_verified=True
        )
        ap.resource_registry.record_codex_observation('CODEX_1', self._obs(acct='prod@example.com', w5=90, w7=90), now=self.clock())

        bridge = nx.LocalBridgeServer(store, desk=desk, autopilot=ap, port=0)
        self.assertIsNone(bridge.guard.observer)
        self.assertIs(bridge.guard.registry, ap.resource_registry)

        # Unbound URL -> IDENTITY hold
        now_ms = int(time.time() * 1000)
        self.assertEqual(bridge.guard.check(coord_url, self._packet(coord_url, checked=now_ms))['reason'], 'IDENTITY')

        # Even if bound, observer=None in production MUST remain fail-closed (NO_EVIDENCE)
        bridge.guard.bind(coord_url, 'CODEX_1')
        res = bridge.guard.check(coord_url, self._packet(coord_url, checked=now_ms))
        self.assertFalse(res['allowed'])
        self.assertEqual(res['reason'], 'NO_EVIDENCE')

    def test_02_durable_opaque_bindings_survive_restart_and_reject_pii_and_profile_swap(self):
        u1 = 'https://chatgpt.com/c/nx221-tab-1'
        u2 = 'https://chatgpt.com/c/nx221-tab-2'
        p1 = self.root / 'p1'
        p2 = self.root / 'p2'
        p1_alt = self.root / 'p1_alt'
        for p in (p1, p2, p1_alt):
            p.mkdir()

        store = nx.OrchestratorStore(self.root / 'orch_restart')
        try:
            reg = ResourceRegistry(store, clock=self.clock)
            guard = DomainGuard(store, clock=self.clock, registry=reg)

            # Unconfigured CODEX_2 cannot be bound
            with self.assertRaises(ValueError):
                guard.bind(u2, 'CODEX_2')
            # Raw email / URL cannot be used as domain identifier
            with self.assertRaises(ValueError):
                guard.bind(u1, 'user@example.com')

            r1 = reg.configure_codex_profile('CODEX_1', str(p1), account_id='alice@example.com', identity_verified=True)
            r2 = reg.configure_codex_profile('CODEX_2', str(p2), account_id='bob@example.com', identity_verified=True)
            reg.record_codex_observation('CODEX_1', self._obs(acct='alice@example.com', w5=70), profile_rev=r1)
            reg.record_codex_observation('CODEX_2', self._obs(acct='bob@example.com', w5=85), profile_rev=r2)

            b1 = guard.bind(u1, 'CODEX_1')
            with self.assertRaises(ValueError):
                guard.bind(u2, reg.codex_domain_key('CODEX_2'))
            b2 = guard.bind(u2, 'CODEX_2')
            self.assertTrue(b1['domain'].startswith('codex:acct:codex-'))
            self.assertTrue(b2['domain'].startswith('codex:acct:codex-'))
            self.assertNotEqual(b1['domain'], b2['domain'])
        finally:
            store.close()
        store2 = nx.OrchestratorStore(self.root / 'orch_restart')
        self.addCleanup(store2.close)
        reg2 = ResourceRegistry(store2, clock=self.clock)
        guard2 = DomainGuard(store2, clock=self.clock, registry=reg2)
        guard2.observer = guard2.read_registry_observer

        # Domain switch remains denied after restart
        with self.assertRaises(ValueError):
            guard2.bind(u1, 'CODEX_2')

        # Cross-domain rotation denied; both independent domains allowed via ResourceRegistry
        self.assertFalse(guard2.check(u2, self._packet(u2), rotation_origin=u1)['allowed'])
        self.assertTrue(guard2.check(u1, self._packet(u1))['allowed'])
        self.assertTrue(guard2.check(u2, self._packet(u2))['allowed'])

        # Exhaust CODEX_1 in ResourceRegistry -> u1 blocked (EXHAUSTED), u2 stays allowed
        reg2.record_codex_observation('CODEX_1', self._obs(acct='alice@example.com', w5=0), profile_rev=r1)
        c1 = guard2.check(u1, self._packet(u1))
        self.assertFalse(c1['allowed'])
        self.assertEqual(c1['reason'], 'EXHAUSTED')
        self.assertTrue(guard2.check(u2, self._packet(u2))['allowed'])

        # Profile swap on CODEX_1 -> u1 binding immediately invalidates (IDENTITY)
        reg2.configure_codex_profile('CODEX_1', str(p1_alt), account_id='charlie@example.com', identity_verified=True)
        c1_swapped = guard2.check(u1, self._packet(u1))
        self.assertFalse(c1_swapped['allowed'])
        self.assertEqual(c1_swapped['reason'], 'IDENTITY')

        # Verify zero PII (emails or raw URLs) in persisted registry JSON or guard audit events
        raw_reg = store2.get_setting('executor_resources_registry_v1', '')
        self.assertNotIn('alice@example.com', raw_reg)
        self.assertNotIn('bob@example.com', raw_reg)
        self.assertNotIn('charlie@example.com', raw_reg)
        self.assertNotIn('chatgpt.com', raw_reg)
        events = list(store2.db.execute("SELECT detail FROM events WHERE event LIKE 'GUARD_%'"))
        details = ' '.join(row[0] or '' for row in events)
        self.assertNotIn('alice@example.com', details)
        self.assertNotIn('chatgpt.com', details)

    def test_03_shared_codex_domain_propagates_exhaustion_in_guard(self):
        u1 = 'https://chatgpt.com/c/nx221-shared-1'
        u2 = 'https://chatgpt.com/c/nx221-shared-2'
        p1 = self.root / 'sp1'
        p2 = self.root / 'sp2'
        p1.mkdir()
        p2.mkdir()

        store = nx.OrchestratorStore(self.root / 'orch_shared')
        self.addCleanup(store.close)
        reg = ResourceRegistry(store, clock=self.clock)
        guard = DomainGuard(store, clock=self.clock, registry=reg)
        guard.observer = guard.read_registry_observer

        r1 = reg.configure_codex_profile('CODEX_1', str(p1), account_id='shared@example.com', identity_verified=True)
        r2 = reg.configure_codex_profile('CODEX_2', str(p2), account_id='shared@example.com', identity_verified=True)
        self.assertTrue(reg.is_codex_shared_quota())

        guard.bind(u1, 'CODEX_1')
        guard.bind(u2, 'CODEX_2')
        reg.record_codex_observation('CODEX_1', self._obs(acct='shared@example.com', w5=50), profile_rev=r1)
        self.assertTrue(guard.check(u1, self._packet(u1))['allowed'])
        self.assertTrue(guard.check(u2, self._packet(u2))['allowed'])

        # Exhaust via CODEX_2 -> u1 (bound to CODEX_1) is immediately EXHAUSTED too
        reg.record_codex_observation('CODEX_2', self._obs(acct='shared@example.com', w5=0), profile_rev=r2)
        res1 = guard.check(u1, self._packet(u1))
        res2 = guard.check(u2, self._packet(u2))
        self.assertFalse(res1['allowed'])
        self.assertFalse(res2['allowed'])
        self.assertEqual(res1['reason'], 'EXHAUSTED')
        self.assertEqual(res2['reason'], 'BACKOFF')

    def test_independent_domains_restart_revoke_and_switch_account(self):
        store = nx.OrchestratorStore(self.root / 'mixed')
        self.addCleanup(store.close)
        g = DomainGuard(store, self.clock)
        urls = ['https://chatgpt.com/c/tab'+str(i) for i in range(3)]
        for i in (1, 2):
            ex = 'CODEX_'+str(i)
            account = 'acct-'+str(i)
            store.set_setting(ex.lower()+'_profile_dir', str(self.root / ex))
            store.set_setting(ex.lower()+'_account_id', account)
            g.registry.sync_codex_profiles_from_store(store)
            self.assertFalse(g.registry.codex_profile(ex)['identity_verified'])
            g.registry.record_codex_observation(ex, self._obs(acct=account))
            g.bind(urls[i-1], ex)
        g.bind(urls[2], 'CODEX_1')
        self.assertFalse(g.registry.is_codex_shared_quota())
        g.check(urls[0], self._packet(urls[0], quota='CREDITS'))
        g = DomainGuard(store, self.clock)
        self.assertIsNone(g.observer)
        self.assertEqual(g.check(urls[2], self._packet(urls[2]))['reason'], 'BACKOFF')
        self.assertEqual(g.check(urls[1], self._packet(urls[1]))['reason'], 'NO_EVIDENCE')
        g.observer = g.read_registry_observer
        self.clock.advance(6)
        self.assertTrue(g.check(urls[1], self._packet(urls[1]))['allowed'])
        store.set_setting('codex_2_account_id', '')
        store.set_setting('codex_1_account_id', 'acct-changed')
        for u in urls:
            self.assertEqual(g.check(u, self._packet(u))['reason'], 'IDENTITY')
        self.assertFalse(g.registry.codex_profile('CODEX_2')['identity_verified'])

    def test_registry_does_not_refresh_delayed_or_unverified_evidence(self):
        store = nx.OrchestratorStore(self.root / 'delayed')
        self.addCleanup(store.close)
        g = DomainGuard(store, self.clock)
        g.observer = g.read_registry_observer
        g.registry.configure_codex_profile('CODEX_1', str(self.root), account_id='acct-1', identity_verified=True)
        url = 'https://chatgpt.com/c/delayed'
        g.bind(url, 'CODEX_1')
        old = self._obs()
        self.clock.advance(15)
        g.registry.record_codex_observation('CODEX_1', old)
        self.assertEqual(g.check(url, self._packet(url))['reason'], 'NO_EVIDENCE')
        self.clock.advance(5)
        g.registry.record_codex_observation('CODEX_1', self._obs(verified=False))
        self.assertFalse(g.check(url, self._packet(url))['allowed'])
        self.clock.advance(10)
        g.registry.record_codex_observation('CODEX_1', self._obs())
        self.assertTrue(g.check(url, self._packet(url))['allowed'])

    def test_negative_source_order_not_poll_time(self):
        from dataclasses import replace
        reg = ResourceRegistry(clock=self.clock)
        ex = 'CODEX_1'
        reg.configure_codex_profile(ex, 'one', account_id='acct-1', identity_verified=True)
        start = self.clock()
        self.assertTrue(reg.record_codex_observation(ex, self._obs(w5=0)))
        self.clock.advance(6)
        for offset, verified in [(2, True), (3, False)]:
            negative = replace(self._obs(verified=verified), ok=not verified, observed_at=start+offset)
            self.assertTrue(reg.record_codex_observation(ex, negative))
            for delta in (-1, 0):
                self.assertFalse(reg.record_codex_observation(ex, replace(self._obs(), observed_at=start+offset+delta)))
            self.assertGreater(reg.codex_blocked_until(ex), self.clock())
        rec = reg._state['codex_domains'][reg.codex_domain_key(ex)]
        self.assertEqual((rec['last_limit_at'], rec['last_source_at'], rec['last_negative_poll_at']),
                         (start, start+3, start+6))
        self.assertTrue(reg.record_codex_observation(ex, replace(self._obs(), observed_at=start+4)))
        self.assertEqual(reg.codex_blocked_until(ex), 0)

    def test_independent_to_unknown_preserves_both_buckets(self):
        reg = ResourceRegistry(clock=self.clock)
        keys = {}
        for ex in ('CODEX_1','CODEX_2'):
            reg.configure_codex_profile(ex, ex, account_id=ex, identity_verified=True)
            keys[ex] = reg.codex_domain_key(ex)
            self.assertTrue(reg.reserve_local_admission(keys[ex], ex)[0])
            self.assertTrue(reg.record_codex_observation(ex, self._obs(acct=ex,
                w5=0 if ex=='CODEX_1' else 70, w7=0 if ex=='CODEX_2' else 80)))
        before = json.dumps(reg._state['codex_domains'], sort_keys=True)
        reg.configure_codex_profile('CODEX_2', 'two', account_id='', identity_verified=False)
        self.assertTrue(reg.is_codex_shared_quota())
        for ex, key in keys.items():
            self.assertEqual(reg.codex_blocked_until(ex), self.clock()+86400)
            self.assertFalse(reg.codex_quota_snapshot(ex)['windows'])
            self.assertTrue(reg.has_local_admission(key, ex))
            for k in (key, reg.codex_domain_key(ex)):
                self.assertFalse(reg.reserve_local_admission(k, 'new', max_concurrent=3)[0])
        reg.configure_codex_profile('CODEX_2', 'two', account_id='CODEX_2', identity_verified=True)
        self.assertEqual(json.dumps(reg._state['codex_domains'], sort_keys=True), before)
        for ex, key in keys.items():
            self.assertEqual(reg.codex_domain_key(ex), key)
            self.assertTrue(reg.has_local_admission(key, ex))
            reg.release_local_admission(key, ex)

    def test_watermark_topology_restart_and_multiple_instances(self):
        root = self.root / 'ledger'
        store = nx.OrchestratorStore(root)
        self.addCleanup(store.close)
        reg, other = (ResourceRegistry(store, clock=self.clock) for _ in range(2))
        one, two = 'CODEX_1', 'CODEX_2'
        acct = 'acct-name@example.com'
        reg.configure_codex_profile(one, 'p1', account_id=acct, identity_verified=True)
        key = reg.codex_domain_key(one)
        self.assertNotIn('@', key)
        self.assertTrue(reg.reserve_local_admission(key, 'active')[0])
        delayed = self._obs(acct=acct)
        self.clock.advance(2)
        self.assertTrue(other.record_codex_observation(one, self._obs(acct=acct, w5=0)))
        self.assertFalse(reg.record_codex_observation(one, self._obs(acct=acct)))
        other.configure_codex_profile(two, 'p2', account_id=acct, identity_verified=True)
        self.assertEqual(key, other.codex_domain_key(two))
        self.assertFalse(other.reserve_local_admission(key, 'other')[0])
        self.assertGreater(other.codex_blocked_until(two), self.clock())
        self.clock.advance(1)
        self.assertFalse(reg.record_codex_observation(two, delayed))
        before = other.codex_profile(two)['profile_rev']
        self.assertTrue(reg.record_codex_observation(two, self._obs(acct='acct-other')))
        self.assertGreater(other.codex_profile(two)['profile_rev'], before)
        self.assertEqual(other.codex_blocked_until(two), 0)
        self.assertTrue(reg.has_local_admission(key, 'active'))
        self.assertNotIn(acct, store.get_setting('executor_resources_registry_v1'))
        store.close()
        reopened = nx.OrchestratorStore(root)
        self.addCleanup(reopened.close)
        reg = ResourceRegistry(reopened, clock=self.clock)
        self.assertFalse(reg.record_codex_observation(one, delayed))
        self.assertGreater(reg.codex_blocked_until(one), self.clock())

    def test_migrate_shared_legacy_guard_without_losing_limit_or_lease(self):
        store = nx.OrchestratorStore(self.root / 'migrate')
        self.addCleanup(store.close)
        old = 'codex:shared:acct-0123456789abcdef'
        new = old.replace('shared', 'acct')
        store.set_setting('executor_resources_registry_v1', json.dumps(dict(codex_domains={
            old: dict(limited=True, source_at=103, blocked_until=500)})))
        store.set_setting('guard_r1:'+old, json.dumps(dict(last_limit_at=103, busy_until=120, busy_id='attempt')))
        reg = ResourceRegistry(store)
        state = json.loads(store.get_setting('guard_r1:'+new))
        self.assertEqual((state['last_limit_at'], state['busy_id']), (103, 'attempt'))
        self.assertEqual(reg._state['codex_domains'][new]['blocked_until'], 500)
        self.assertEqual(reg._state['codex_domains'][new]['last_limit_at'], 103)

    def test_legacy_manual_both_profiles_before_claim(self):
        import ast
        from unittest.mock import Mock
        # Run the actual nested handler without initializing a Tk window.
        code = Path(__file__).with_name('nexus_v09_ui.py').read_text(encoding='utf-8-sig')
        fn = next(n for n in ast.walk(ast.parse(code)) if isinstance(n, ast.FunctionDef)
                  and n.name == 'manual_run_local')
        store = nx.OrchestratorStore(self.root / 'legacy')
        self.addCleanup(store.close)
        reg = ResourceRegistry(store)
        fake = Mock(return_value=dict(ok=True, response='ok'))
        ctx = dict(DEFAULT_NEMOTRON_MODEL='unused', store=store, autopilot=Mock(enabled=False, resource_registry=reg),
                   manual_codex_allowed=nx.manual_codex_allowed, ws_var=Mock(), sb_var=Mock(),
                   refresh_queue=Mock(), start_manual_worker=lambda f: f(), run_codex_mission=fake,
                   ui_queue=Mock(), manual_cancel=threading.Event())
        exec(compile(ast.Module(body=[fn], type_ignores=[]), 'legacy-handler', 'exec'), ctx)
        for ex in ('CODEX_1', 'CODEX_2'):
            mid = 'LEGACY-'+ex[-1]
            ctx['selected_mission_id'] = lambda: mid
            rev = reg.configure_codex_profile(ex, ex, account_id=ex, identity_verified=True)
            store.add_missions([dict(id=mid, agent=ex, scope='REVIEW', prompt='synthetic')], auto_approve=True)
            store.set_setting('manual_codex_policy', 'DENY')
            with self.assertRaises(PermissionError):
                ctx['manual_run_local']()
            self.assertEqual(store.get(mid)['state'], 'APPROVED')
            store.set_setting('manual_codex_policy', 'ALLOW')
            ctx['manual_run_local']()
            kw = fake.call_args.kwargs
            self.assertEqual((kw['executor'], kw['profile_revision'], kw['codex_home']), (ex, rev, ex))

    def test_redacted_telemetry_errors(self):
        from unittest.mock import Mock
        import nexus_antigravity_executor as agy
        store = nx.OrchestratorStore(self.root / 'diag')
        self.addCleanup(store.close)
        reg = ResourceRegistry(store)
        with patch.object(agy, 'limits_due', return_value=True), patch.object(agy, '_trusted_cli', return_value=None), \
                patch.object(reg, 'record_agy_observation', side_effect=ValueError('hidden')):
            agy.refresh_limits(Mock(store=store, resource_registry=reg))
        with patch('aml.provider_budget.gemini_quota_snapshot', side_effect=RuntimeError('hidden')):
            reg.sync_opencode_from_store(store)
        rows = store.db.execute("SELECT detail FROM events WHERE event='TELEMETRY_SYNC_ERROR'").fetchall()
        self.assertEqual([r[0] for r in rows], ['ValueError', 'RuntimeError'])

    def test_native_launch_fence_both_profiles(self):
        store = nx.OrchestratorStore(self.root / 'spawn')
        self.addCleanup(store.close)
        store.set_setting('manual_codex_policy', 'ALLOW')
        registry = ResourceRegistry(store)
        homes = []
        def runner(args, **kw):
            homes.append(kw['env']['CODEX_HOME'])
            Path(args[args.index('--output-last-message')+1]).write_text('OK')
            return subprocess.CompletedProcess(args, 0, b'', b'')
        for ex in ('CODEX_1','CODEX_2'):
            home = self.root / ex
            home.mkdir()
            revision = registry.configure_codex_profile(ex, str(home), account_id=ex, identity_verified=True)
            opts = dict(policy_store=store, executor=ex, profile_revision=revision, codex_home=str(home),
                        runner=runner, workspace=str(self.root))
            with patch.object(nx, 'find_codex', return_value='fake'):
                nx.run_codex_mission('synthetic', **opts)
            self.assertEqual(homes[-1], str(home.resolve()))
            store.set_setting('manual_codex_policy', 'DENY')
            with self.assertRaises(PermissionError):
                nx.run_codex_mission('synthetic', **opts)
            store.set_setting('manual_codex_policy', 'ALLOW')
            with patch.dict(os.environ, NEXUS_PRIMARY_CODEX_MANUAL='DENY'), self.assertRaises(PermissionError):
                nx.run_codex_mission('synthetic', **opts)
            def pause(*args):
                store.set_setting('coordinator_last_receipt', json.dumps(dict(control_status='PAUSE')))
                return 'fake'
            with patch.object(nx, 'find_codex', side_effect=pause), self.assertRaises(PermissionError):
                nx.run_codex_mission('synthetic', **opts)
            store.set_setting('coordinator_last_receipt', '{}')
            def swap(*args):
                registry.configure_codex_profile(ex, str(home), account_id='different', identity_verified=True)
                return 'fake'
            with patch.object(nx, 'find_codex', side_effect=swap), self.assertRaises(PermissionError):
                nx.run_codex_mission('synthetic', **opts)
        self.assertEqual(len(homes), 2)

    def test_manual_deny_wrong_identity_and_expired_autopilot_slot(self):
        store = nx.OrchestratorStore(self.root / 'policy')
        self.addCleanup(store.close)
        store.set_setting('manual_codex_policy', 'ALLOW')
        store.set_setting('codex_1_profile_dir', str(self.root))
        store.set_setting('codex_1_account_id', 'acct-test')
        reg = ResourceRegistry(store)
        reg.sync_codex_profiles_from_store(store)
        rev = reg.codex_profile('CODEX_1')['profile_rev']
        domain = reg.codex_domain_key('CODEX_1')
        reg.reserve_local_admission(domain, 'expired')
        reg.release_local_admission(domain, 'expired')
        with patch.object(nx, 'find_codex') as lookup:
            for kw in [dict(executor='CODEX_2'), dict(codex_home=str(self.root/'other')),
                       dict(_dispatch=nx._AUTOPILOT_CODEX, profile_revision=rev,
                            _reservation=(reg, domain, 'expired'))]:
                with self.assertRaises(PermissionError):
                    nx.run_codex_mission('synthetic', policy_store=store, **kw)
            store.set_setting('codex_1_account_id', '')
            with self.assertRaises(PermissionError):
                nx.run_codex_mission('synthetic', policy_store=store)
            lookup.assert_not_called()

    def test_capability_table_is_strict_and_read_only(self):
        from nexus_executor_resources import load_executor_capabilities
        target = self.root / 'table.json'
        table = load_executor_capabilities()
        self.assertEqual(len(table), 5)
        for change in (dict(free_only=False), dict(max_concurrent=True), dict(max_concurrent=0),
                       dict(sandbox='all'), dict(scopes=['UNKNOWN']), dict(supports_git=1), dict(extra=1)):
            data = dict(table, CODEX_1=dict(table['CODEX_1'], **change))
            target.write_text(json.dumps(data))
            with self.assertRaises(ValueError):
                load_executor_capabilities(target)
        for raw in ('{}', '{"CODEX_1":1,"CODEX_1":2}'):
            target.write_text(raw)
            with self.assertRaises(ValueError):
                load_executor_capabilities(target)
        self.assertEqual(load_executor_capabilities(), table)

    def test_04_merged_codex_policy_and_isolated_codex_home_and_nx219b_links(self):
        ws = self.root / 'ws'
        p2 = self.root / 'codex2_home'
        ws.mkdir()
        p2.mkdir()
        store = nx.OrchestratorStore(self.root / 'orch_merged')
        self.addCleanup(store.close)

        # NX-220-R1 manual policy blocks manual Codex by default while NX-219 A passes codex_home for autopilot
        with patch.dict(os.environ, NEXUS_PRIMARY_CODEX_MANUAL='ALLOW'):
            with patch('nexus_orchestrator.find_codex', return_value='codex.exe'):
                with self.assertRaises(PermissionError):
                    nx.run_codex_mission('Ping', workspace=str(ws), codex_home=str(p2), policy_store=store)

        reg = ResourceRegistry(store)
        revision = reg.configure_codex_profile('CODEX_2', str(p2), account_id='synthetic', identity_verified=True)
        domain = reg.codex_domain_key('CODEX_2')
        self.assertTrue(reg.reserve_local_admission(domain, 'test')[0])
        captured = {}

        def fake_runner(args, *, input=None, env=None, **kwargs):
            captured['env'] = dict(env or {})
            out_idx = args.index('--output-last-message')
            Path(args[out_idx + 1]).write_text('MERGED_OK', encoding='utf-8')
            return subprocess.CompletedProcess(args, 0, b'', b'')

        with patch('nexus_orchestrator.find_codex', return_value='codex.exe'):
            res = nx.run_codex_mission(
                'Ping',
                workspace=str(ws),
                sandbox='read-only',
                runner=fake_runner,
                _dispatch=nx._AUTOPILOT_CODEX, policy_store=store, executor='CODEX_2',
                profile_revision=revision, _reservation=(reg, domain, 'test'),
                codex_home=str(p2),
            )
        self.assertTrue(res['ok'])
        self.assertEqual(captured['env'].get('CODEX_HOME'), str(p2.resolve()))

        # NX-219 B strict case-sensitive link extraction conserved alongside NX-220-R1 bridge
        url_exact = 'https://Example.COM/Path/Case?Key=Val#Frag'
        url_diff_case = 'https://Example.COM/path/case?Key=Val#Frag'
        probe = nx219b._run_node_bridge_probe(f"""
const nExact = elem('div', {{}}, [
  elem('a', {{ href: {json.dumps(url_exact)} }}, [textNode({json.dumps(url_exact)})])
]);
const nDiff = elem('div', {{}}, [
  elem('a', {{ href: {json.dumps(url_diff_case)} }}, [textNode({json.dumps(url_diff_case)})])
]);
return {{
  exact: ctx.composerDraftMatches(nExact.innerText, {json.dumps(url_exact)}, nExact),
  diffCase: ctx.composerDraftMatches(nDiff.innerText, {json.dumps(url_exact)}, nDiff),
}};
""")
        self.assertTrue(probe['exact'])
        self.assertFalse(probe['diffCase'])


    @unittest.skipIf(BackendAdapter is None, 'PySide6 unavailable')
    def test_manual_ui_profile(self):
        ws, p2 = self.root / 'ws', self.root / 'home2'
        ws.mkdir()
        p2.mkdir()
        # BackendAdapter respects BOTH manual_codex_policy and CODEX_2 codex_home
        backend = BackendAdapter(self.root / 'h_ui', self.root / 'o_ui', start_bridge=False)
        self.addCleanup(backend.close)
        backend.store.set_setting('codex_workspace', str(ws))
        backend.store.set_setting('codex_sandbox', 'read-only')
        backend.store.set_setting('codex_mode', 'primary')
        seen_kwargs = []

        def fake_manual(prompt, **kw):
            seen_kwargs.append(kw)
            return {'ok': True, 'response': 'UI_OK', 'session_id': '11111111-1111-4111-8111-111111111111', 'error': None}

        with patch.dict(os.environ, NEXUS_PRIMARY_CODEX_MANUAL='ALLOW'), \
             patch('nexus_ui.backend.run_codex_mission', side_effect=fake_manual):
            for n in (1, 2):
                ex, mid = f'CODEX_{n}', f'NX-221-UI-{n}'
                home = self.root / f'home{n}'
                home.mkdir(exist_ok=True)
                backend.store.set_setting(f'codex_{n}_profile_dir', str(home))
                backend.store.set_setting(f'codex_{n}_account_id', ex)
                rev = backend.autopilot.resource_registry.configure_codex_profile(ex, str(home),
                    account_id=ex, identity_verified=True)
                backend.store.add_missions([dict(id=mid, agent=ex, scope='REVIEW', prompt='test')], auto_approve=True)
                backend.store.set_setting('manual_codex_policy', 'DENY')
                backend.run_mission_local(mid)
                self.assertEqual(backend.store.get(mid)['state'], 'APPROVED')
                backend.store.set_setting('manual_codex_policy', 'ALLOW')
                backend.run_mission_local(mid)
                for t in list(threading.enumerate()):
                    if t.name.startswith('Thread-') and t is not threading.current_thread():
                        t.join(timeout=2)
                self.assertEqual(len(seen_kwargs), n)
                kw = seen_kwargs[-1]
                self.assertIs(kw['policy_store'], backend.store)
                self.assertEqual((kw['executor'],kw['profile_revision'],Path(kw['codex_home'])),
                                 (ex,rev,home.resolve()))

if __name__ == '__main__':
    unittest.main()
