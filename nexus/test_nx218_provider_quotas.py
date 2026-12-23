"""NX-218 offline acceptance tests: per-domain provider quotas, schema contract, UI/Coordinator parity."""
from copy import deepcopy
from datetime import datetime, timezone
import json
from pathlib import Path
import tempfile
import threading
import unittest

from nexus_antigravity_quota import Observation as AgyObservation, Window as AgyWindow
from nexus_executor_resources import (
    ResourceRegistry,
    format_bucharest,
    next_pacific_midnight_utc,
    safe_pct_from_fraction,
    validate_executor_resources_v1,
)
from nexus_orchestrator import AutopilotController, OrchestratorStore
from nexus_quota import CodexQuotaObservation, CodexWindow, parse_codex_rate_limits

SCHEMA_PATH = Path(__file__).resolve().parent / 'config' / 'executor_resources_v1.schema.json'


class FakeClock:
    def __init__(self, ts: float = 1797868800.0):
        self.ts = float(ts)

    def __call__(self) -> float:
        return self.ts

    def advance(self, seconds: float) -> float:
        self.ts += float(seconds)
        return self.ts


class NX218ProviderQuotasTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.clock = FakeClock(1797868800.0)  # 2026-12-21T16:00:00Z
        self.store = OrchestratorStore(Path(self.tmp.name) / 'orch')
        self.addCleanup(self.store.close)

    def _codex_obs(self, *, acct='', verified=False, w5=64, w7=22, r5=10800, r7=432000, ok=True, reason='CHECKED', single=False):
        now = self.clock()
        wins = []
        if w5 is not None:
            wins.append(CodexWindow(300, 100 - w5, w5, now + r5 if r5 is not None else None,
                                    'EXHAUSTED' if w5 == 0 else ('STALE' if (r5 is not None and r5 <= 0) else 'OBSERVED')))
        if not single and w7 is not None:
            wins.append(CodexWindow(10080, 100 - w7, w7, now + r7 if r7 is not None else None,
                                    'EXHAUSTED' if w7 == 0 else ('STALE' if (r7 is not None and r7 <= 0) else 'OBSERVED')))
        return CodexQuotaObservation(ok=ok, reason=reason, observed_at=now, account_id=acct,
                                     identity_verified=verified, limit_id='codex', windows=tuple(wins))

    def test_01_codex_profiles_shared_independent_unverified_switch_and_legacy_migration(self):
        # Legacy codex_limits_v1 migration preserves block ONLY for CODEX_1, never CODEX_2
        self.store.set_setting('codex_limits_v1', json.dumps({
            'limited': True, 'until': self.clock() + 600, 'at': self.clock() - 10,
            'windows': {'300': [0, self.clock() + 600], '10080': [40, self.clock() + 86400]},
        }))
        reg = ResourceRegistry(self.store, clock=self.clock)
        snap = reg.build_snapshot()
        c_doms = {tuple(d['executors']): d for d in snap['domains'] if d['service'] == 'codex'}
        self.assertEqual(c_doms[('CODEX_1',)]['state'], 'EXHAUSTED')
        self.assertEqual(c_doms[('CODEX_2',)]['state'], 'UNCONFIGURED')
        self.assertEqual(c_doms[('CODEX_2',)]['reason'], 'AUTH_REQUIRED')

        # Configure CODEX_1 and CODEX_2 with DIFFERENT verified identities -> two independent domains
        r1 = reg.configure_codex_profile('CODEX_1', '/p1', account_id='user-alpha', identity_verified=True)
        r2 = reg.configure_codex_profile('CODEX_2', '/p2', account_id='user-beta', identity_verified=True)
        self.assertFalse(reg.is_codex_shared_quota())
        reg.record_codex_observation('CODEX_1', self._codex_obs(acct='acct-a', verified=True, w5=64, w7=22), profile_rev=r1)
        reg.record_codex_observation('CODEX_2', self._codex_obs(acct='acct-b', verified=True, w5=90, w7=80), profile_rev=r2)
        snap = reg.build_snapshot()
        c_doms = [d for d in snap['domains'] if d['service'] == 'codex']
        self.assertEqual(len(c_doms), 2)

        # Late response from stale profile revision is rejected
        r2_new = reg.configure_codex_profile('CODEX_2', '/p2-new', account_id='user-beta-2', identity_verified=True)
        self.assertFalse(reg.record_codex_observation('CODEX_2', self._codex_obs(acct='acct-b', verified=True, w5=99, w7=99), profile_rev=r2))
        self.assertTrue(reg.record_codex_observation('CODEX_2', self._codex_obs(acct='acct-b2', verified=True, w5=55, w7=50), profile_rev=r2_new))

        # Shared account OR unverified identity -> ONE shared domain, block propagates to both
        reg.configure_codex_profile('CODEX_1', '/p1', account_id='same-acct', identity_verified=True)
        r2_same = reg.configure_codex_profile('CODEX_2', '/p2', account_id='same-acct', identity_verified=True)
        self.assertTrue(reg.is_codex_shared_quota())
        reg.record_codex_observation('CODEX_2', self._codex_obs(w5=0, w7=20), profile_rev=r2_same)
        snap_shared = reg.build_snapshot()
        c_shared = [d for d in snap_shared['domains'] if d['service'] == 'codex']
        self.assertEqual(len(c_shared), 1)
        self.assertEqual(c_shared[0]['executors'], ['CODEX_1', 'CODEX_2'])
        self.assertEqual(c_shared[0]['state'], 'EXHAUSTED')
        self.assertGreater(reg.codex_blocked_until('CODEX_1'), self.clock())
        self.assertGreater(reg.codex_blocked_until('CODEX_2'), self.clock())

        # Unverified identity never proves independence
        reg.configure_codex_profile('CODEX_2', '/p2-unv', account_id='', identity_verified=False)
        self.assertTrue(reg.is_codex_shared_quota())

        # Persistence across restart
        reg2 = ResourceRegistry(self.store, clock=self.clock)
        self.assertTrue(reg2.is_codex_shared_quota())

    def test_02_codex_windows_single_double_extra_exhausted_expired_and_error(self):
        now = self.clock()
        # Single legitimate non-5h window (e.g., 60m)
        obs1 = parse_codex_rate_limits({
            'result': {'rateLimits': {'limitId': 'codex', 'primary': {'windowDurationMins': 60, 'usedPercent': 35, 'resetsAt': now + 1800}}}
        }, now=now)
        self.assertTrue(obs1.ok)
        self.assertEqual(len(obs1.windows), 1)
        self.assertEqual((obs1.windows[0].duration_min, obs1.windows[0].remaining_pct), (60, 65))

        # Two windows + model-specific additionalRateLimits + single window exhaustion
        obs2 = parse_codex_rate_limits({
            'result': {
                'rateLimits': {
                    'limitId': 'codex',
                    'primary': {'windowDurationMins': 300, 'usedPercent': 100, 'resetsAt': now + 3600},
                    'secondary': {'windowDurationMins': 10080, 'usedPercent': 20, 'resetsAt': now + 500000},
                },
                'additionalRateLimits': [{
                    'limitId': 'gpt-6-luna',
                    'primary': {'windowDurationMins': 300, 'usedPercent': 40, 'resetsAt': now + 3600},
                }],
            }
        }, now=now)
        self.assertTrue(obs2.ok)
        self.assertEqual(obs2.windows[0].state, 'EXHAUSTED')
        self.assertEqual(obs2.windows[1].state, 'OBSERVED')
        self.assertEqual(len(obs2.extra_domains), 1)

        # Failed read never erases active block
        reg = ResourceRegistry(self.store, clock=self.clock)
        reg.record_codex_observation('CODEX_1', obs2)
        err_obs = parse_codex_rate_limits({'error': {'code': 500, 'message': 'process crash'}}, now=now + 5)
        self.assertFalse(err_obs.ok)
        reg.record_codex_observation('CODEX_1', err_obs, now=now + 5)
        self.assertGreater(reg.codex_blocked_until('CODEX_1', now=now + 5), now + 5)

        # Expired observation -> STALE, never auto-reset to 100%
        reg_fresh = ResourceRegistry(self.store, clock=self.clock)
        reg_fresh.configure_codex_profile('CODEX_1', '/p1', account_id='fresh', identity_verified=True)
        reg_fresh.record_codex_observation('CODEX_1', self._codex_obs(w5=50, w7=40, r5=100, r7=5000))
        self.clock.advance(700)
        snap_stale = reg_fresh.build_snapshot()
        c1 = next(d for d in snap_stale['domains'] if d['service'] == 'codex' and 'CODEX_1' in d['executors'])
        self.assertEqual(c1['state'], 'STALE')
        self.assertEqual(c1['reason'], 'EXPIRED')

    def test_03_antigravity_families_disabled_full_reset_omitted_credits_and_api_independence(self):
        now = self.clock()
        # Write a custom limits file with gemini.Antigravity = 999 RPD to prove CLI balance is independent
        custom_limits = Path(self.tmp.name) / 'limits.json'
        custom_limits.write_text(json.dumps({
            'gemini': {'Antigravity': {'rpm': 60, 'tpm': 100000, 'rpd': 999}}
        }), encoding='utf-8')
        reg = ResourceRegistry(self.store, clock=self.clock, limits_path=custom_limits)

        # Tiny positive fraction does not round to 0; incomplete does not round to 100
        self.assertEqual(safe_pct_from_fraction(0.00001), 0.01)
        self.assertEqual(safe_pct_from_fraction(0.99999), 99.99)
        self.assertEqual(safe_pct_from_fraction(1.0), 100)

        obs = AgyObservation(
            at=now,
            windows=(
                AgyWindow('gemini-5h', False, 0.72, now + 10800),
                AgyWindow('gemini-weekly', False, 0.31, now + 400000),
                AgyWindow('3p-5h', False, 1.0, None),   # omitted reset_at at 100% preserved
                AgyWindow('3p-weekly', True, None, None),  # disabled window marked DISABLED
            ),
            reason='OBSERVED',
            billing='UNKNOWN',
        )
        reg.record_agy_observation(obs, version_ok=True, hash_ok=True, authority_ok=True, free_only=True, use_g1_credits=False)
        snap = reg.build_snapshot()
        agy_by_fam = {d['family']: d for d in snap['domains'] if d['service'] == 'agy'}
        self.assertEqual(agy_by_fam['gemini']['state'], 'READY')
        self.assertEqual(agy_by_fam['gemini']['windows'][0]['remaining_pct'], 72)
        self.assertEqual(agy_by_fam['3p']['windows'][0]['remaining_pct'], 100)
        self.assertNotIn('reset_at', agy_by_fam['3p']['windows'][0])
        self.assertEqual(agy_by_fam['3p']['windows'][1]['state'], 'DISABLED')
        self.assertNotIn('remaining_pct', agy_by_fam['3p']['windows'][1])
        # Catalog reflects modified 999 RPD, strictly ineligible and separate from CLI AGY
        self.assertEqual(snap['catalog'][0]['rpd'], 999)
        self.assertFalse(snap['catalog'][0]['eligible'])

        # Credits enabled or expired authority or unknown CLI -> BLOCKED
        reg.record_agy_observation(obs, use_g1_credits=True)
        snap_cred = reg.build_snapshot()
        self.assertTrue(all(d['state'] == 'BLOCKED' for d in snap_cred['domains'] if d['service'] == 'agy'))
        reg.record_agy_observation(obs, authority_ok=False)
        snap_auth = reg.build_snapshot()
        self.assertTrue(all(d['state'] == 'BLOCKED' and d['reason'] == 'AUTH_REQUIRED' for d in snap_auth['domains'] if d['service'] == 'agy'))

    def test_04_opencode_shared_project_concurrent_reservation_dst_429_503_and_tpd(self):
        reg = ResourceRegistry(self.store, clock=self.clock)
        # Same Google project across two API keys -> ONE domain key
        k1 = reg.record_opencode_status(
            project_id='proj-729519219257', model='gemini-3.5-flash-lite',
            rpm_limit=15, tpm_limit=250000, rpd_limit=500,
            rpm_used=1, tpm_used=3100, rpd_used=17,
            tpd_limit=5000000, tpd_used=12000, tpd_reset_at=self.clock() + 36000,
        )
        k2 = reg.record_opencode_status(
            project_id='proj-729519219257', model='gemini-3.5-flash-lite',
            rpm_limit=15, tpm_limit=250000, rpd_limit=500,
            rpm_used=2, tpm_used=6200, rpd_used=18,
        )
        self.assertEqual(k1, k2)
        snap = reg.build_snapshot()
        oc = [d for d in snap['domains'] if d['service'] == 'opencode']
        self.assertEqual(len(oc), 1)
        self.assertEqual(oc[0]['state'], 'LOCAL_ONLY')
        self.assertEqual(oc[0]['reason'], 'LOCAL_LEDGER')
        # Without explicit tpd_limit in k2, TPD is NOT derived from TPM * 1440
        self.assertNotIn('TPD', [c['metric'] for c in oc[0]['counters']])

        # Concurrent admission at last slot: only ONE attempt wins; same attempt_id deduplicates
        winners = []
        def worker(aid):
            ok, _ = reg.reserve_local_admission(k1, aid, max_concurrent=1, remaining_slots=1)
            if ok:
                winners.append(aid)
        threads = [threading.Thread(target=worker, args=(f'ATT-{i}',)) for i in range(6)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        self.assertEqual(len(winners), 1)
        # Same attempt_id is idempotent
        self.assertEqual(reg.reserve_local_admission(k1, winners[0], max_concurrent=1, remaining_slots=1), (True, 'ALREADY_RESERVED'))
        reg.release_local_admission(k1, winners[0])

        # Pacific DST transitions (spring forward 2026-03-08 & fall back 2026-11-01)
        spring_ts = datetime(2026, 3, 8, 12, 0, tzinfo=timezone.utc).timestamp()
        fall_ts = datetime(2026, 11, 1, 12, 0, tzinfo=timezone.utc).timestamp()
        self.assertEqual(datetime.fromtimestamp(next_pacific_midnight_utc(spring_ts), timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'),
                         '2026-03-09T07:00:00Z')  # PDT = UTC-7
        self.assertEqual(datetime.fromtimestamp(next_pacific_midnight_utc(fall_ts), timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'),
                         '2026-11-02T08:00:00Z')  # PST = UTC-8

        # 429 cooldown (not automatic daily exhaustion) vs 503 availability incident
        reg.record_opencode_http_incident(project_id='proj-729519219257', model='gemini-3.5-flash-lite', http_status=429, retry_after_s=45)
        oc429 = next(d for d in reg.build_snapshot()['domains'] if d['service'] == 'opencode')
        self.assertEqual((oc429['state'], oc429['reason']), ('BLOCKED', 'COOLDOWN'))
        reg.record_opencode_http_incident(project_id='proj-729519219257', model='gemini-3.5-flash-lite', http_status=503, retry_after_s=30)
        oc503 = next(d for d in reg.build_snapshot()['domains'] if d['service'] == 'opencode')
        self.assertEqual((oc503['state'], oc503['reason']), ('UNKNOWN', 'OFFLINE'))

        # Expired probe budget & unavailable ledger & unknown billing fail closed
        reg.record_opencode_status(
            project_id='proj-729519219257', model='gemini-3.5-flash-lite',
            rpm_limit=15, tpm_limit=250000, rpd_limit=500, probe_budget_ok=False,
        )
        self.assertEqual(next(d for d in reg.build_snapshot()['domains'] if d['service'] == 'opencode')['state'], 'BLOCKED')
        reg.record_opencode_status(
            project_id='proj-729519219257', model='gemini-3.5-flash-lite',
            rpm_limit=15, tpm_limit=250000, rpd_limit=500, billing_enabled=None,
        )
        self.assertEqual(next(d for d in reg.build_snapshot()['domains'] if d['service'] == 'opencode')['state'], 'BLOCKED')
        reg.record_opencode_status(
            project_id='proj-729519219257', model='gemini-3.5-flash-lite',
            rpm_limit=15, tpm_limit=250000, rpd_limit=500, ledger_available=False,
        )
        oc_nol = next(d for d in reg.build_snapshot()['domains'] if d['service'] == 'opencode')
        self.assertEqual(oc_nol['state'], 'UNKNOWN')
        self.assertTrue(all(c['source'] == 'CONFIG_ONLY' and 'used' not in c for c in oc_nol['counters']))

    def test_05_schema_validator_ui_coordinator_parity_no_pii_and_immutable_report_hash(self):
        # Validate all 10 domain negative cases + 3 catalog negative cases from verifica_contract.py
        reg = ResourceRegistry(self.store, clock=self.clock)
        reg.configure_codex_profile('CODEX_1', '/p1', account_id='user@secret.example', identity_verified=True)
        reg.record_codex_observation('CODEX_1', self._codex_obs(w5=64, w7=22))
        reg.record_agy_observation(AgyObservation(
            at=self.clock(),
            windows=(AgyWindow('gemini-5h', False, 0.72, self.clock() + 10800), AgyWindow('3p-5h', False, 0.0, self.clock() + 10800)),
            reason='OBSERVED', billing='UNKNOWN',
        ))
        reg.record_opencode_status(
            project_id='729519219257', model='gemini-3.5-flash-lite',
            rpm_limit=15, tpm_limit=250000, rpd_limit=500, rpm_used=1, tpm_used=3100, rpd_used=17,
        )
        reg.record_ornith_status(online=True, slots_free=1, roles=('BRAIN', 'TOOLS'))

        snap = reg.build_snapshot(mode='LIVE')
        self.assertEqual(validate_executor_resources_v1(snap, allow_synthetic=False)['mode'], 'LIVE')
        raw_json = json.dumps(snap, ensure_ascii=False)
        self.assertNotIn('user@secret.example', raw_json)
        self.assertNotIn('729519219257', raw_json)
        self.assertNotIn('/p1', raw_json)

        # SYNTHETIC cannot activate live routes
        synth = deepcopy(snap)
        synth['mode'] = 'SYNTHETIC'
        with self.assertRaises(ValueError):
            validate_executor_resources_v1(synth, allow_synthetic=False)
        self.assertEqual(reg.reserve_local_admission('codex:1', 'ATT-S', is_synthetic=True), (False, 'SYNTHETIC_NOT_ALLOWED'))

        # Negative contract cases (mirroring verifica_contract.py)
        neg_mutations = [
            lambda x: x['domains'][0].update(email='secret@example.invalid'),
            lambda x: x['domains'][0]['windows'][0].update(remaining_pct=101),
            lambda x: x['domains'][1].update(state='READY'),  # UNCONFIGURED CODEX_2 with empty windows
            lambda x: x['domains'][2].update(family='invalid'),
            lambda x: x['domains'][3].update(counters=[]),
            lambda x: x['domains'][4].update(windows=[]),
            lambda x: x['domains'][4]['counters'][0].update(used=-1),
            lambda x: x['domains'][4]['counters'][0].update(source='CONFIG_ONLY'),
            lambda x: x['domains'][4]['counters'][1].pop('token_basis'),
            lambda x: x['domains'][5].update(executors=['CODEX_1']),
            lambda x: x['catalog'][0].update(eligible=True),
            lambda x: x['catalog'][0].update(remaining=100),
            lambda x: x['catalog'][0].update(source='PROVIDER'),
        ]
        for idx, mut in enumerate(neg_mutations, 1):
            bad = deepcopy(snap)
            mut(bad)
            with self.subTest(neg_case=idx):
                with self.assertRaises(ValueError):
                    validate_executor_resources_v1(bad, allow_synthetic=False)

        # UI view reads the exact same snapshot revision, formats Europe/Bucharest, and includes catalog
        ui = reg.format_ui_view(snap)
        self.assertEqual(ui['revision'], snap['revision'])
        self.assertIn('EET', ui['as_of_local'])
        self.assertEqual(ui['opencode_catalog'][0]['title'], 'Antigravity · Google AI Studio')
        self.assertFalse(ui['opencode_catalog'][0]['eligible'])
        self.assertIn('Plafon configurat', ui['opencode_catalog'][0]['summary'])

        # Mission text stays independent of the standalone resource bulletin.
        ap = AutopilotController(self.store, background=False)
        ap.resource_registry = reg
        self.store.add_missions([dict(id='NX-T1', agent='CODEX_1', scope='LOCAL_AND_GIT', prompt='test')], auto_approve=True)
        self.store.mark_dispatched('NX-T1', 'fixture')
        self.store.record_result('NX-T1', 'done', state='RESULT_READY')
        ver = self.store.get('NX-T1')['updated']
        with ap._lock:
            self.assertTrue(ap._queue_report('REP-nx218imm', 'Rezultat NX-T1', ['NX-T1'], result_versions={'NX-T1': ver}))
        original_text = ap.pending_report['text']
        self.assertEqual(original_text, 'Rezultat NX-T1')
        from types import SimpleNamespace
        from nexus_operational_requests import quota_bulletin
        bulletin = quota_bulletin(SimpleNamespace(autopilot=ap, store=self.store), self.clock())
        self.assertIn('CODEX_1', bulletin)
        self.assertIn('OpenCode', bulletin)
        self.assertNotIn('executor_resources_v1:', bulletin)
        # Subsequent quota refresh must NOT mutate already-queued report text
        reg.record_codex_observation('CODEX_1', self._codex_obs(w5=10, w7=5))
        self.assertEqual(ap.pending_report['text'], original_text)
        # STOP/PAUSE still block local admission
        self.assertEqual(reg.reserve_local_admission('codex:1', 'ATT-STOP', stop_active=True), (False, 'STOP_OR_PAUSE'))


if __name__ == '__main__':
    unittest.main()
