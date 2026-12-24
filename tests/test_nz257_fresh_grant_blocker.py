"""NZ257: diagnose fresh-grant representability on the exact cumulative base.

These are blocker diagnostics, not G1 implementation or activation tests.
The original R3-A fixture supplies real anchored receipts and inert effects.
"""
from copy import deepcopy
from contextlib import closing
import time
import unittest

import execution_authority as auth
import security_control as sc
import security_state
from test_classic_artifact_provenance import ClassicProvenance


class FreshGrantBlocker(unittest.TestCase):
    def pair(self):
        fixture = ClassicProvenance()
        self.addCleanup(fixture.doCleanups)
        fixture.setUp()
        adapter = fixture._v_run()
        self.assertEqual(fixture.m['status'], 'interrupted')
        self.assertEqual(fixture.e.classic_revision_proposal(fixture.m, 'b')['feedback'],
                         ' exact finding ')
        self.assertIsNone(auth.control().activity())
        self.assertEqual(len(fixture._nz130_execution_rows()), 2)
        return fixture, adapter

    def grant(self, f, owner=None):
        with security_state.read_transaction(f.base/'studio.sqlite') as db:
            return tuple(db.execute('SELECT * FROM grants WHERE mission=?',
                                    (owner or f.mid,)).fetchone())

    def historical(self, f):
        return f._nz130_execution_rows()

    def unchanged(self, f, adapter, rows, grant):
        self.assertEqual(self.historical(f), rows)
        self.assertEqual(self.grant(f), grant)
        self.assertIsNone(auth.control().activity())
        self.assertEqual(f.e.get(f.mid), f.m)
        adapter.generate.assert_called_once()

    def test_f01_existing_grant_is_reused_not_fresh(self):
        f, adapter = self.pair()
        prior, history = self.grant(f), self.historical(f)
        proposed = deepcopy(f.m)
        self.assertTrue(proposed['security_granted'])
        proposed['status'] = 'running'
        with f.e.conn() as db:
            db.execute('BEGIN IMMEDIATE')
            auth.claim_classic(db, proposed)
            self.assertEqual(tuple(db.execute('SELECT * FROM grants WHERE mission=?',
                                              (f.mid,)).fetchone()), prior)
            self.assertEqual(sc.SecurityControl.in_transaction(db).activity(),
                             (f.mid, 'classic'))
            self.assertEqual(proposed['security_deadline'], f.m['security_deadline'])
            # Deliberately do not activate or commit a successor.
            db.rollback()
        self.unchanged(f, adapter, history, prior)

    def test_f02_fresh_registration_same_mission_is_denied(self):
        f, adapter = self.pair()
        prior, history = self.grant(f), self.historical(f)
        proposed = deepcopy(f.m)
        proposed.update(status='running', security_granted=False)
        with self.assertRaisesRegex(sc.SecurityDenied, '^grant_exists$'):
            with f.e.conn() as db:
                db.execute('BEGIN IMMEDIATE')
                auth.claim_classic(db, proposed)
        proposed['security_deadline'] = time.time() + 60
        with self.assertRaisesRegex(sc.SecurityDenied, '^grant_exists$'):
            auth.control().register_grant(auth.classic_grant(proposed))
        self.unchanged(f, adapter, history, prior)

    def test_f03_revocation_is_not_a_fresh_grant_mechanism(self):
        f, adapter = self.pair()
        history = self.historical(f)
        auth.control().revoke_mission(f.mid)
        revoked = self.grant(f)
        for flag, error in ((True, 'grant_unavailable'), (False, 'grant_exists')):
            proposed = deepcopy(f.m)
            proposed.update(status='running', security_granted=flag)
            with self.assertRaisesRegex(sc.SecurityDenied, '^'+error+'$'):
                with f.e.conn() as db:
                    db.execute('BEGIN IMMEDIATE')
                    auth.claim_classic(db, proposed)
        self.unchanged(f, adapter, history, revoked)

    def test_f04_operator_configuration_does_not_issue_mission_grant(self):
        f, adapter = self.pair()
        prior, history = self.grant(f), self.historical(f)
        def inspect():
            owner, kind = auth.control().activity()
            self.assertEqual(kind, 'operator')
            self.assertNotEqual(owner, f.mid)
            with security_state.read_transaction(f.base/'studio.sqlite') as db:
                row = db.execute('SELECT capabilities,routes,calls FROM grants WHERE mission=?',
                                 (owner,)).fetchone()
                self.assertEqual(tuple(row), ('[]', '[]', 0))
            self.assertEqual(self.grant(f), prior)
            return owner
        self.assertTrue(auth.operator_configuration(inspect).startswith('operator:'))
        self.unchanged(f, adapter, history, prior)
