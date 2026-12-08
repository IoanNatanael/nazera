"""Run on exact candidate checkout. Synthetic data, real producer/Core/ledger.
No external provider, Docker, native simulator or ACTIVE execution.
"""
from contextlib import closing
from dataclasses import replace
import hashlib
import json
from pathlib import Path
import sqlite3
import tempfile
import time
import unittest
from unittest.mock import patch

import autonomous_engine as ae
import engine
import execution_authority as authority
import experience_journal as journal
import cle_budget as b
import learning_host as host
from learning_authority_port import terminal_material
from learning_core import LearningStore,LearningEngine
from security_control import SecurityDenied,SecurityControl,LAUNCH_GATE
from storage_fixtures import isolated_storage

class HostIntegrationTests(unittest.TestCase):
    def setUp(self):
        self.profile=Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.enterContext(isolated_storage(self.profile))
        self.enterContext(patch.object(ae.tools,'invoke',side_effect=AssertionError('inference forbidden')))
        self.source=self.profile/'studio.sqlite'
        self.db=self.profile/'learning'/'observe.sqlite'
    def configure(self):
        return host.configure_envelope(total=b.vector(actions=30,milliseconds=400_000,checks=20),
            execution=b.vector(actions=12,milliseconds=100_000),learning=b.vector(actions=18,milliseconds=300_000,checks=20),deadline=time.time()+1800)
    def mission(self):
        def decide(m):
            if not m['evidence']:
                return {'kind':'calculate','reason':'synthetic exact calculation','args':{'expression':'17*23','unit':'1'},'evidence':[]},{}
            return {'kind':'finish','reason':'synthetic close','args':{'claim':'Synthetic result'},'evidence':[m['evidence'][0]['id']]},{}
        mid=ae.create('synthetic calculation',mode='demo')['id']
        with patch.object(ae,'decide',side_effect=decide):
            ae.claim(mid);ae.run_loop(mid)
        self.assertEqual(ae.get(mid)['status'],'completed_unreviewed')
        return mid
    def raw_rows(self):
        with closing(sqlite3.connect(self.source)) as db:
            return db.execute('SELECT seq,mission,created,kind,payload FROM agent_events ORDER BY seq').fetchall(), db.execute('SELECT id,payload FROM agent_missions ORDER BY id').fetchall()
    def observe(self,limit=100):return host.observe(limit=limit,duration_ms=20_000)
    def test_real_reader_incremental_revision_idempotent_and_no_epistemic_effect(self):
        self.configure();mid=self.mission();before=self.raw_rows()
        reader=journal.ExperienceReader(self.source);page=reader.read_after(limit=100)
        self.assertGreater(len(page['experiences']),1)
        with patch.object(LearningEngine,'detect',side_effect=AssertionError('OBSERVE extraction')),patch.object(LearningEngine,'extract',side_effect=AssertionError('OBSERVE extraction')),patch.object(LearningEngine,'validate',side_effect=AssertionError('OBSERVE validation')),patch.object(LearningEngine,'retrieve',side_effect=AssertionError('OBSERVE retrieval')):
            self.assertEqual(self.observe(limit=1)['imported'],1)
            self.assertEqual(self.observe()['imported'],len(page['experiences'])-1)
            self.assertEqual(self.observe()['imported'],0)
        self.assertEqual(before,self.raw_rows())
        store=LearningStore(self.db)
        for raw in page['experiences']:
            self.assertEqual(store.journal_experience(raw['experience_id'],raw['revision']),raw)
        self.assertEqual(store.counts()['lesson'],0)
        target=next(e for e in page['experiences'] if e['action_kind']=='calculate')
        with engine.conn() as db:
            db.execute('BEGIN IMMEDIATE')
            journal.append_usage_revision(db,target['terminal_event_seq'],2,{'requests':1})
        self.assertEqual(self.observe()['imported'],1)
        self.assertEqual(self.observe()['imported'],0)
        self.assertEqual(store.journal_experience(target['experience_id'],1),target)
        self.assertEqual(store.journal_experience(target['experience_id'],2),reader.get_experience(target['experience_id'],2))
        with closing(sqlite3.connect(self.source)) as db:
            ops=db.execute("SELECT id,core_reservation,state FROM cle_operation WHERE purpose='observe'").fetchall()
            self.assertTrue(all(x[1] and x[2]=='COMMITTED' for x in ops))
            self.assertEqual(len({x[1] for x in ops}),len(ops))
        self.assertEqual(host.status()['mode'],'OFF')
    def test_backup_restore_same_checkpoint_without_rollback_of_budget(self):
        self.configure();self.mission();self.observe()
        report=host.backup(duration_ms=20_000);before=host.audit_summary()['budget']['charged']['learning']['actions']
        original=self.db.read_bytes();self.db.unlink() # synthetic fixture only
        restored=host.restore(report['backup_id'],duration_ms=20_000)
        self.assertEqual(restored['counts']['experience'],report['counts']['experience'])
        self.assertEqual(host.audit_summary()['budget']['charged']['learning']['actions'],before+1)
        self.assertEqual(self.observe()['imported'],0)
        self.assertTrue(self.db.is_file())
    def test_active_classic_or_autonomous_slot_prevents_learning(self):
        self.configure()
        mid=ae.create('synthetic pending',mode='demo')['id'];ae.claim(mid)
        with self.assertRaises(SecurityDenied):self.observe()
        self.assertFalse(self.db.exists())
        ae.interrupt(mid)
        self.assertIsNone(authority.control().activity())
    def test_revocation_after_reservation_before_reader_blocks_import(self):
        self.configure();self.mission()
        real=journal.ExperienceReader.read_after
        def revoke(reader,*a,**kw):
            result=real(reader,*a,**kw)
            owner=authority.control().activity()[0]
            authority.revoke_mission(owner)
            return result
        with patch.object(journal.ExperienceReader,'read_after',revoke):
            with self.assertRaises(SecurityDenied):self.observe()
        self.assertTrue(host.audit_summary()['reconciliation_required'])
        with self.assertRaises(SecurityDenied):self.observe()
        with closing(sqlite3.connect(self.db)) as db:
            self.assertEqual(db.execute('SELECT COUNT(*) FROM experience').fetchone()[0],0)
            self.assertEqual(db.execute('SELECT COUNT(*) FROM cursors').fetchone()[0],0)
    def test_emergency_stop_blocks_learning_and_retains_charges(self):
        self.configure();self.mission()
        real=journal.ExperienceReader.read_after
        def stop(reader,*a,**kw):
            result=real(reader,*a,**kw);authority.emergency_stop();return result
        with patch.object(journal.ExperienceReader,'read_after',stop):
            with self.assertRaises(SecurityDenied):self.observe()
        self.assertTrue(authority.status()['stopped'])
        self.assertTrue(host.audit_summary()['reconciliation_required'])
        with self.assertRaises(SecurityDenied):self.observe()
    def test_historical_source_no_receipt_but_observe_imports(self):
        mid=self.mission();self.configure();self.observe()
        reader=journal.ExperienceReader(self.source)
        exp=next(e for e in reader.read_after()['experiences']
                 if e['action_kind']=='calculate' and e['output_evidence_id'])
        with engine.conn() as db:
            db.execute('BEGIN IMMEDIATE');SecurityControl.in_transaction(db)
            with self.assertRaises(SecurityDenied):terminal_material(db,exp,reader.source_id,mid,exp['action_id'])
    def test_actual_mission_operational_receipt_and_tamper_detection(self):
        self.configure();mid=self.mission();reader=journal.ExperienceReader(self.source)
        exp=next(e for e in reader.read_after()['experiences']
                 if e['action_kind']=='calculate' and e['output_evidence_id'])
        with engine.conn() as db:
            db.execute('BEGIN IMMEDIATE');SecurityControl.in_transaction(db)
            mat=terminal_material(db,exp,reader.source_id,mid,exp['action_id'])
            self.assertGreater(mat['terminal_event_seq'],exp['terminal_event_seq'])
        import safe_artifacts
        raw=safe_artifacts.read_snapshot(self.profile/'autonomous'/mid,mat['path'],4096,digest=mat['sha256'],size=mat['bytes'])
        self.assertEqual(json.loads(raw)['value'],391)
        # Revocation of the original grant invalidates the future port receipt.
        authority.revoke_mission(mid)
        with engine.conn() as db:
            db.execute('BEGIN IMMEDIATE');SecurityControl.in_transaction(db)
            with self.assertRaises(SecurityDenied):terminal_material(db,exp,reader.source_id,mid,exp['action_id'])
    def test_shadow_and_active_not_available(self):
        with self.assertRaises(SecurityDenied):host.shadow()
        self.assertEqual(host.status()['active'],'UNAVAILABLE')
        self.assertFalse(self.db.exists())

    def test_request_and_observation_persist_under_common_integrity_anchor(self):
        import cle_shadow_profile
        import security_state
        from learning_admission_port import register_observation, revoke_observation
        from learning_core.authorized import AdmissionContext
        from learning_core.contract import canonical
        from learning_evidence_adapter import EvidenceRef, EvidenceRequest
        from test_cle_cp04_shadow_local import synthetic_baseline

        self.profile = self.enterContext(cle_shadow_profile.synthetic_profile())
        self.enterContext(isolated_storage(self.profile))
        self.source = self.profile / 'studio.sqlite'
        host.configure_envelope(total=b.vector(actions=30,milliseconds=500_000,checks=40),
            execution=b.vector(actions=12,milliseconds=100_000),
            learning=b.vector(actions=18,milliseconds=400_000,checks=40),deadline=time.time()+1800)
        mid = self.mission()
        request_id = 'f' * 32
        result = host.observe(request_id=request_id)
        reader = journal.ExperienceReader(self.source)
        exp = next(e for e in reader.read_after()['experiences']
                   if e['action_kind'] == 'calculate' and e['output_evidence_id'])
        request = EvidenceRequest(reader.source_id, mid, exp['experience_id'], exp['revision'],
                                  EvidenceRef(exp['output_evidence_id'], 1))
        shadow = self.profile / 'learning' / 'shadow.sqlite'
        context = AdmissionContext('admit', 'SHADOW', 'fixture-baseline', 'fixture-budget',
                                   str(shadow), 1000)
        baseline, allocation = synthetic_baseline(context)
        cle_shadow_profile.initialize(context, baseline, allocation, time.time()+900)
        before = shadow.read_bytes()
        claim = canonical({'kind': 'exact_arithmetic', 'op': 'mul', 'a': 17, 'b': 23,
                           'numerator': 391, 'denominator': 1})
        handle = register_observation(context, request, claim)
        revoke_observation(replace(context, operation='revoke', duration_ms=None), handle)
        self.assertEqual(shadow.read_bytes(), before)

        anchor = security_state.anchor_path(self.source).read_bytes()
        with closing(security_state.connect(self.source)) as db:
            row = db.execute('SELECT result_json FROM cle_request WHERE request_id=?',
                             (request_id,)).fetchone()
            self.assertEqual(json.loads(row[0]), result)
            row = db.execute('SELECT revoked, propagation_pending FROM cle_observation WHERE handle=?',
                             (handle,)).fetchone()
            self.assertEqual(tuple(row), (1, 1))
            for table, sql, key in (
                ('cle_request', "UPDATE cle_request SET result_json='{}' WHERE request_id=?", request_id),
                ('cle_observation', 'UPDATE cle_observation SET propagation_pending=0 WHERE handle=?', handle),
            ):
                with self.subTest(table=table), tempfile.TemporaryDirectory() as td:
                    copy = Path(td) / self.source.name
                    with closing(sqlite3.connect(copy)) as raw:
                        db.backup(raw)
                        self.assertEqual(raw.execute(sql, (key,)).rowcount, 1)
                        raw.commit()
                    security_state.anchor_path(copy).write_bytes(anchor)
                    with self.assertRaisesRegex(SecurityDenied, 'security_state_reconciliation_required'):
                        security_state.connect(copy)

    def test_known_secret_is_blocked_before_import(self):
        self.configure();self.mission()
        import export_guard
        original=journal.ExperienceReader.read_after
        marker='synthetic-learning-marker-only'
        def inject(reader,*a,**kw):
            page=original(reader,*a,**kw)
            page['experiences'][0]['unapproved_field']=marker
            return page
        with patch.object(export_guard,'known_secrets',return_value={marker}),patch.object(journal.ExperienceReader,'read_after',inject):
            with self.assertRaises(PermissionError):self.observe()
        self.assertNotIn(marker.encode(),self.db.read_bytes())
        self.assertTrue(host.audit_summary()['reconciliation_required'])
    def test_crash_window_after_core_commit_is_not_replayed(self):
        self.configure();self.mission()
        with patch.object(host,'_finish',side_effect=RuntimeError('synthetic postcommit interruption')):
            with self.assertRaises(RuntimeError):self.observe()
        self.assertGreater(LearningStore(self.db).counts()['experience'],0)
        state=host.audit_summary();self.assertTrue(state['reconciliation_required'])
        self.assertEqual(state['operations'].get('UNCERTAIN'),1)
        with self.assertRaises(SecurityDenied):self.observe()

if __name__=='__main__':unittest.main()
