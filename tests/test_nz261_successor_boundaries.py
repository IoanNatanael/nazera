"""NZ261 pre-activation diagnostic; no revision or provider is executed.

These assertions verify the exact baseline authority/quotas/family contract,
not a B+ implementation. All stores are fresh, private synthetic fixtures.
"""
from contextlib import closing
from itertools import product
from pathlib import Path
from types import SimpleNamespace
import importlib.util
import tempfile
import unittest
from unittest.mock import patch

import model_family
import model_registry
import security_control as sc
import security_state as state
import storage_paths
from test_classic_artifact_provenance import ClassicProvenance


class SuccessorBoundaryDiagnostics(unittest.TestCase):
    def setUp(self):
        self.base = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch.object(storage_paths, 'workspace_data',
                                       return_value=self.base))
        self.now = 1800000000
        # Exact real quota implementation. Load it after redirecting storage;
        # no provider or credential module is imported.
        path = Path(__file__).resolve().parents[1] / 'quotas.py'
        spec = importlib.util.spec_from_file_location('nz261_exact_quotas', path)
        self.q = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.q)
        self.q.time = SimpleNamespace(time=lambda: self.now)

    def test_d01_catalog_does_not_establish_an_approved_family(self):
        names = ('gemini-2.5-flash', 'gemini-2.5-flash-lite',
                 'gemini-4-hydrogen')
        for name in names:
            normalized, row = model_registry.normalize({
                'name': 'models/' + name,
                'supportedGenerationMethods': ['generateContent']})
            self.assertEqual(normalized, name)
            self.assertTrue(row['candidate'])
            self.assertFalse(row['alias'])
            self.assertFalse(any(name in members for members in
                                 model_family.GROUPS.values()))
            self.assertEqual(model_family.group('gemini', name),
                             'gemini:' + name)
        self.assertNotEqual(model_family.group('gemini', names[0]),
                            model_family.group('gemini', names[1]))
        # Distinct fallback labels are not positive proof of family identity.

    def test_d02_no_third_explicit_gemini_family_for_historical_pair(self):
        # Even optimistically treating every explicitly mapped model that
        # passes the actual catalog syntax/filter as eligible, and ignoring
        # restrictive current account/grant/quota checks, there are only two.
        accepted = {}
        for family, members in model_family.GROUPS.items():
            for name in members:
                info = model_registry.normalize({
                    'name': 'models/' + name,
                    'supportedGenerationMethods': ['generateContent']})
                if info and info[1]['candidate'] and not info[1]['alias']:
                    accepted[name] = family
        self.assertEqual(accepted, {
            'gemma-4-31b-it': 'Gemma 4 31B',
            'gemma-4-26b-a4b-it': 'Gemma 4 26B A4B'})
        self.assertTrue(all(name in self.q.DEFAULT_LIMITS for name in accepted))
        self.assertEqual(set(accepted) & self.q.CONFIRMED, {'gemma-4-31b-it'})
        # The ancestor work AND independent REVISE reviewer are the relevant
        # historical producers, since their output/feedback affects M1.
        feasible = []
        for work0, review0, work1, review1 in product(accepted, repeat=4):
            w0, r0, w1, r1 = (accepted[x] for x in
                                (work0, review0, work1, review1))
            if w0 != r0 and r1 not in {w0, r0, w1}:
                feasible.append((work0, review0, work1, review1))
        self.assertEqual(feasible, [])

    def create_ledger(self):
        path = self.base/'studio.sqlite'
        with closing(state.connect(path)) as db:
            db.execute('BEGIN IMMEDIATE')
            sc.SecurityControl.in_transaction(db, install=True,
                                              clock=lambda: self.now)
            db.commit()
        return path, sc.SecurityControl(path, anchored=True,
                                       clock=lambda: self.now)

    def grant(self, mission, actions=5, calls=5, tokens=50, seconds=100):
        return sc.MissionGrant(mission, frozenset({'delegate'}),
                frozenset({'gemini:gemma-4-31b-it'}), actions, calls, tokens,
                seconds, self.now+1000, frozenset({'LOCAL'}))

    def request(self, mission, label, seconds=20):
        return sc.ExecutionRequest.create(mission, 'delegate',
            {'prompt': label}, destination='gemini:gemma-4-31b-it',
            calls=1, tokens=10, seconds=seconds)

    def test_d03_distinct_grant_representable_with_conservative_residual(self):
        path, ledger = self.create_ledger()
        m0, m1 = 'a'*12, 'b'*12
        ledger.register_grant(self.grant(m0))
        ledger.acquire_activity(m0, 'classic')
        for label, outcome in (('one', 'succeeded'), ('two', 'failed'),
                               ('three', 'revoked')):
            req = self.request(m0, label)
            lease = ledger.reserve(req)
            if outcome == 'revoked':
                self.assertEqual(ledger.cancel(lease.execution_id), 'revoked')
            else:
                ledger.dispatch(lease, req)
                self.assertEqual(ledger.finalize(lease.execution_id,
                    sc.ExecutionOutcome(outcome, True, observed_calls=1)), outcome)
        ledger.release_activity(m0)
        ledger.revoke_mission(m0)
        with closing(state.connect(path)) as db:
            db.execute('BEGIN IMMEDIATE')
            control = sc.SecurityControl.in_transaction(db, clock=lambda: self.now)
            oldrows = db.execute('SELECT * FROM executions WHERE mission=? ORDER BY id',
                                 (m0,)).fetchall()
            oldgrant = db.execute('SELECT * FROM grants WHERE mission=?',(m0,)).fetchone()
            used = db.execute('SELECT COUNT(*),SUM(calls),SUM(tokens),SUM(seconds) '
                              'FROM executions WHERE mission=?',(m0,)).fetchone()
            self.assertEqual(used, (3, 3, 30, 60))
            self.assertEqual(db.execute("SELECT COUNT(*) FROM executions WHERE mission=? "
                                        "AND state!='revoked'", (m0,)).fetchone()[0], 2)
            residual = tuple(a-b for a,b in zip((5,5,50,100),used))
            self.assertEqual(residual, (2,2,20,40))
            control.register_grant(self.grant(m1, *residual))
            control.acquire_activity(m1, 'classic')
            db.commit()
        with state.read_transaction(path) as db:
            self.assertEqual(db.execute('SELECT * FROM executions WHERE mission=? ORDER BY id',
                                        (m0,)).fetchall(), oldrows)
            self.assertEqual(db.execute('SELECT * FROM grants WHERE mission=?',(m0,)).fetchone(),
                             oldgrant)
            self.assertEqual(db.execute('SELECT actions,calls,tokens,seconds,deadline '
                             'FROM grants WHERE mission=?',(m1,)).fetchone(),
                             (2,2,20,40,self.now+1000))
        self.assertEqual(ledger.activity(), (m1,'classic'))
        with self.assertRaisesRegex(sc.SecurityDenied, 'grant_exists'):
            ledger.register_grant(self.grant(m1))
        ledger.release_activity(m1)

    def test_d04_legacy_seconds_are_not_a_successor_cumulative_limit(self):
        path, ledger = self.create_ledger()
        m1 = 'b'*12
        ledger.register_grant(self.grant(m1, actions=3, calls=3,
                                         tokens=30, seconds=30))
        ledger.acquire_activity(m1,'classic')
        # No external effect. Both reservations are real and unused.
        first = ledger.reserve(self.request(m1,'one',20))
        second = ledger.reserve(self.request(m1,'two',20))
        with state.read_transaction(path) as db:
            self.assertEqual(db.execute('SELECT SUM(seconds) FROM executions '
                                        'WHERE mission=?',(m1,)).fetchone()[0],40)
        self.assertEqual(ledger.cancel(first.execution_id),'revoked')
        self.assertEqual(ledger.cancel(second.execution_id),'revoked')
        ledger.release_activity(m1)

    def test_d05_distinct_quota_mission_id_resets_shared_and_premium_counters(self):
        m0, m1 = 'a'*12, 'b'*12
        model = 'gemini-4-hydrogen'
        # Real quota.sqlite rows and unique execution link IDs in private
        # storage, no effects. Time steps exceed the RPM window.
        for n in range(8):
            ident = f'{n+1:032x}'
            row = self.q.reserve(model,1,m0,9,execution_id=ident)
            self.assertTrue(self.q.reservation_matches(ident,model,row))
            self.now += 61
        self.q.reserve_external_mission(m0,9,execution_id='f'*32)
        with self.assertRaisesRegex(self.q.QuotaError,'Bugetul misiunii'):
            self.q.reserve(model,1,m0,9,execution_id='e'*32)
        with self.assertRaisesRegex(self.q.QuotaError,'Buget premium'):
            self.q.reserve(model,1,m0,20,execution_id='e'*32)
        row = self.q.reserve(model,1,m1,9,execution_id='d'*32)
        self.assertTrue(self.q.reservation_matches('d'*32,model,row))
        with state.read_transaction(self.base/'quota.sqlite') as db:
            self.assertEqual(self.q.mission_count(db,m0),9)
            self.assertEqual(self.q.mission_count(db,m1),1)
            self.assertEqual(db.execute('SELECT COUNT(*) FROM calls WHERE mission IN (?,?) '
                                        'AND model=?',(m0,m1,model)).fetchone()[0],9)
            self.assertEqual(db.execute('SELECT COUNT(*) FROM quota_execution_links').fetchone()[0],10)
        # Ordinary v1 is correct for distinct unrelated missions. This is
        # precisely why M1 cannot be treated as an ordinary new mission.
