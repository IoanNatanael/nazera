"""Synthetic, read-only qualification of the first CCO increment."""
import ast
import copy
import json
from pathlib import Path
import sqlite3
import threading
import time
from types import SimpleNamespace
import unittest
from aml.continuity_status import assess, request_kind
from nexus_redaction import redact_secrets


def fixture(**changes):
    value = dict(counts={}, receipt={}, pending={}, enabled=True,
                 roadmap_completed=False, registry_error=False, context='a',
                 dialog_enabled=True, coordinator_state='conectat', origin='fixture')
    value.update(changes)
    return value


class ContinuityTests(unittest.TestCase):
    def test_idle_is_not_completion(self):
        x = assess(fixture())
        self.assertEqual(x['phase'], 'NO_LOCAL_WORK')
        self.assertIn('nu înseamnă', x['text'])
        self.assertIn('fără a emite mandate noi', x['draft'])

    def test_stop_prevents_draft(self):
        x = assess(fixture(enabled=False))
        self.assertEqual(x['phase'], 'STOPPED')
        self.assertFalse(x['draft'])

    def test_explicit_completion(self):
        for updates in (dict(roadmap_completed=True), dict(receipt={'outcome':'ROADMAP_COMPLET'})):
            x = assess(fixture(**updates))
            self.assertEqual(x['phase'], 'ROADMAP_COMPLETE')
            self.assertFalse(x['draft'])

    def test_completion_cannot_mask_missing_missions_or_conflicting_decision(self):
        receipts = [dict(outcome='ROADMAP_COMPLET', pending_missing=['M-fixture'])]
        receipts += [dict(outcome=value) for value in (
            'UNCERTAIN', 'BLOCKED', 'WAITING', 'STANDBY', 'RESUME_EXISTING_WORK')]
        for receipt in receipts:
            with self.subTest(receipt=receipt):
                snapshot = fixture(roadmap_completed=True, receipt=receipt)
                original = copy.deepcopy(snapshot)
                result = assess(snapshot)
                self.assertEqual(result['phase'], 'COMPLETION_CONFLICT')
                self.assertFalse(result['draft'])
                self.assertEqual(snapshot, original)

    def test_cancelled_mission_requires_reconciliation_without_restart(self):
        for counts in ({'CANCELLED':1}, {'CANCELLED':1, 'RUNNING':1}):
            snapshot = fixture(counts=counts)
            original = copy.deepcopy(snapshot)
            result = assess(snapshot)
            self.assertEqual(result['phase'], 'RECONCILE')
            self.assertIn('anulate de reconciliat: 1', result['text'])
            self.assertIn('Anularea nu autorizează reluarea', result['text'])
            self.assertFalse(result['draft'])
            self.assertEqual(snapshot, original)
        for updates in (dict(roadmap_completed=True), dict(receipt={'outcome':'ROADMAP_COMPLET'})):
            result = assess(fixture(counts={'CANCELLED':1}, **updates))
            self.assertEqual(result['phase'], 'COMPLETION_CONFLICT')
            self.assertFalse(result['draft'])
        result = assess(fixture(counts={'CANCELLED':1}, enabled=False))
        self.assertEqual(result['phase'], 'STOPPED')
        self.assertFalse(result['draft'])

    def test_pending_delivery_is_not_confirmation(self):
        x = assess(fixture(pending={'id':'REP-fixture','phase':'TRANSMISSION_INITIATED'}))
        self.assertEqual(x['phase'],'CHANNEL_PENDING')
        self.assertIn('TRANSMISSION_INITIATED',x['text'])
        self.assertFalse(x['draft'])

    def test_results_and_failures(self):
        x = assess(fixture(counts={'RESULT_READY':4,'BLOCKED':1}))
        self.assertEqual(x['phase'],'RECONCILE')
        self.assertIn('rezultate gata: 4',x['text'])
        self.assertIn('Nu emite mandate noi',x['draft'])

    def test_waiting_approval_not_idle(self):
        for state in ('APPROVED','PENDING_APPROVAL','RUNNING','QUEUED','WAITING'):
            x = assess(fixture(counts={state:1}))
            self.assertEqual(x['phase'],'WORK_PENDING')
            self.assertFalse(x['draft'])

    def test_missing_and_uncertain(self):
        for receipt in ({'outcome':'UNCERTAIN'},{'pending_missing':['M-fixture']}):
            x = assess(fixture(receipt=receipt))
            self.assertEqual(x['phase'],'CLARIFICATION_REQUIRED')
            self.assertTrue(x['draft'])

    def test_explicit_wait(self):
        x = assess(fixture(receipt={'outcome':'WAITING','reason':'Aștept verificarea.'}))
        self.assertEqual(x['phase'],'WAIT_DECISION')
        self.assertIn('Aștept verificarea.',x['text'])

    def test_offline_or_disabled(self):
        for update in (dict(coordinator_state='neconfirmat'),dict(dialog_enabled=False)):
            self.assertFalse(assess(fixture(**update))['draft'])

    def test_unknown_state_and_corrupt_registry(self):
        for update in (dict(counts={'OTHER':1}),dict(registry_error=True)):
            x = assess(fixture(**update))
            self.assertEqual(x['phase'],'REGISTRY_REVIEW')
            self.assertFalse(x['draft'])

    def test_binding_detects_change(self):
        snap = fixture()
        original = copy.deepcopy(snap)
        tok = assess(snap)['token']
        self.assertEqual(snap,original)
        for update in (dict(context='b'),dict(origin='other'),dict(counts={'RUNNING':1}),dict(enabled=False)):
            self.assertNotEqual(tok,assess(fixture(**update))['token'])
        self.assertEqual(tok,assess(fixture())['token'])

    def test_routing_is_narrow(self):
        self.assertEqual(request_kind('Ce urmează?'),'status')
        self.assertEqual(request_kind('Ce faci?'),'status')
        self.assertEqual(request_kind('Nu mai ai misiuni?'),'status')
        self.assertEqual(request_kind('Pregătește o clarificare pentru Coordonator'),'draft')
        for text in ('Oprește-te','Nu pregăti o clarificare','Trimite rapoartele','Ce a răspuns Coordonatorul?','Ce urmează? Trimite mesajul'):
            self.assertFalse(request_kind(text))

    def test_real_backend_method_read_only_without_qt(self):
        # Execute exactly the extracted method against an in-memory fixture;
        # no Qt runtime, remote browser, model or operational store.
        tree = ast.parse(Path('nexus_ui/backend.py').read_text(encoding='utf-8'))
        cls = next(n for n in tree.body if isinstance(n,ast.ClassDef) and n.name=='BackendAdapter')
        method = next(n for n in cls.body if isinstance(n,ast.FunctionDef) and n.name=='brain_continuity_status')
        env = {'time':time,'json':json,'redact_secrets':redact_secrets}
        exec(compile(ast.Module(body=[method],type_ignores=[]),'backend_method','exec'),env)
        db = sqlite3.connect(':memory:')
        self.addCleanup(db.close)
        db.row_factory = sqlite3.Row
        db.execute('CREATE TABLE missions(state TEXT, source TEXT)')
        db.executemany('INSERT INTO missions VALUES (?,?)',[('RESULT_READY','ui:local_chat'),('RESULT_READY','coordinator'),('BLOCKED','coordinator')])
        settings = {'coordinator_last_receipt':json.dumps({'outcome':'WAITING'})}
        store = SimpleNamespace(db=db,_lock=threading.RLock(),get_setting=settings.get)
        ap = SimpleNamespace(_lock=threading.RLock(),pending_report=None,enabled=True,roadmap_completed=False,report_load_error='')
        url = 'fixture'
        bridge = SimpleNamespace(_trace_lock=threading.Lock(),tab_polls={'COORDONATOR':{'ts':time.time(),'url':url}})
        be = SimpleNamespace(store=store,autopilot=ap,bridge=bridge,desk=SimpleNamespace(mapping=lambda:{'COORDONATOR':url}))
        stmts=[]
        db.set_trace_callback(stmts.append)
        res = env['brain_continuity_status'](be)
        self.assertEqual(res['phase'],'RECONCILE')
        self.assertIn('rezultate gata: 1',res['text'])
        self.assertTrue(res['draft'])
        self.assertEqual(len(stmts),1)
        self.assertTrue(stmts[0].startswith('SELECT state, COUNT(*)'))
        bridge.tab_polls['COORDONATOR']['url']='other'
        self.assertFalse(env['brain_continuity_status'](be)['draft'])
        settings['pending_report_json'] = '{bad'
        self.assertEqual(env['brain_continuity_status'](be)['phase'], 'REGISTRY_REVIEW')

if __name__ == '__main__':
    unittest.main()
