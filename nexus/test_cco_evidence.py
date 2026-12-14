"""Local synthetic checks for evidence reporting; no browser, network or model."""
import ast
import copy
import json
from pathlib import Path
import sqlite3
import threading
import time
from types import SimpleNamespace
import unittest
from unittest.mock import Mock
from aml.continuity_status import assess
from nexus_ui.report_diagnostic import audit_reports, describe_reports, report_index
from nexus_redaction import redact_secrets
from test_cco_continuity import fixture


def result(mid, version=1):
    return dict(id=mid, agent='TEST', updated=version, state='RESULT_READY')


def report(rid, versions, **kwargs):
    return dict(ok=True, report_id=rid, mission_ids=list(versions), result_versions=versions, **kwargs)


class EvidenceTests(unittest.TestCase):
    def test_waiting_decision_not_unknown_or_idle(self):
        x = assess(fixture(counts={'AWAITING_DECISION': 2}))
        self.assertEqual(x['phase'], 'WORK_PENDING')
        self.assertIn('în așteptarea unei decizii: 2', x['text'])
        self.assertFalse(x['draft'])

    def test_rejected_is_known_not_pending(self):
        x = assess(fixture(counts={'REJECTED': 2}))
        self.assertEqual(x['phase'], 'NO_LOCAL_WORK')
        self.assertIn('respinse: 2', x['text'])

    def test_completion_cannot_hide_work(self):
        for changes in (dict(counts={'RESULT_READY':4}), dict(counts={'AWAITING_DECISION':1}),
                        dict(counts={'RUNNING':1}), dict(pending={'id':'r','phase':'PREPARED'})):
            x = assess(fixture(roadmap_completed=True, **changes))
            self.assertEqual(x['phase'], 'COMPLETION_CONFLICT')
            self.assertFalse(x['draft'])

    def test_four_results_three_groups(self):
        ms = [result('M1'), result('M2'), result('M3'), result('M4')]
        rs = [report('R1', {'M1':1}), report('R2', {'M2':1}), report('R3', {'M3':1,'M4':1})]
        before = copy.deepcopy((ms, rs))
        x = audit_reports(ms, rs)
        self.assertEqual(x['groups'], 3)
        self.assertEqual(list(x['cases'].values()), ['UNCONFIRMED']*4)
        self.assertEqual(before,(ms,rs))
        self.assertIn('4 rezultate gata de raportare, asociate cu 3 ID-uri', describe_reports(ms,rs))

    def test_missing_stale_ambiguous_and_conflict_separate(self):
        ms=[result(x) for x in ('a','b','c','d','e')]
        rs=[report('R1',{'b':0}), report('R2',{'c':1}), report('R3',{'c':1}),
            report('R4',{'d':1},phase='RESPONSE_CONFIRMED',next_action='DO NOT SHOW'),
            report('R5',{'e':1},phase='MESSAGE_OBSERVED'),
            dict(ok=False,report_id='INVALID')]
        x=audit_reports(ms,rs)
        self.assertEqual(x['cases'],dict(a='NO_REPORT',b='STALE',c='AMBIGUOUS',d='RECEIPT_STATE_CONFLICT',e='UNCONFIRMED'))
        self.assertEqual(x['invalid'],['INVALID'])
        text=describe_reports(ms,rs)
        self.assertIn('Nu o declar predată',text)
        self.assertIn('nu aleg automat',text)
        self.assertNotIn('DO NOT SHOW',text)
        self.assertIn('INVALID',text)

    def test_missing_version_is_not_match(self):
        self.assertEqual(audit_reports([dict(id='x',state='RESULT_READY')],
                                       [report('R',{'x':None})])['cases']['x'],'STALE')

    def test_invalid_records_are_not_silently_discarded(self):
        rows=[('deferred_report:R1',json.dumps(dict(id='R1',mission_ids=['M1']))),
              ('confirmed_report:R2',json.dumps(dict(id='R2',mission_ids=['M1']))),
              ('deferred_report:R3','{'), ('deferred_report:R4','[]'),
              ('deferred_report:R5',json.dumps(dict(id='other',mission_ids=['M1']))),
              ('deferred_report:R6',json.dumps(dict(id='R6',mission_ids='M1'))),
              ('deferred_report:R7',json.dumps(dict(id='R7',mission_ids=['old'])))]
        ids, bad=report_index(rows,json.dumps(dict(id='R1',mission_ids=['M1'])),{'M1'})
        self.assertEqual(ids,['R1','R2'])
        self.assertEqual([x['report_id'] for x in bad],['R3','R4','R5','R6'])
        self.assertEqual(report_index([], 'bad', set())[1][0]['report_id'],'pending_report_json')
        self.assertIn('neverificabile',describe_reports([],bad))

    def test_incident_inventory_does_not_expand_delivery_review(self):
        from nexus_ui.report_diagnostic import current_report_rows, first_delivery_candidate
        ms = [dict(result('M'+str(i)), state=state, report_held=True)
              for i, state in enumerate(('RESULT_READY','FAILED','BLOCKED','CANCELLED','UNCERTAIN'))]
        rs = [report('R'+str(i), {m['id']:1}, phase='TRANSMISSION_INITIATED',
                     next_action='DO NOT SHOW' if i else 'check') for i,m in enumerate(ms)]
        before = copy.deepcopy((ms, rs))
        self.assertEqual(audit_reports(ms, rs)['cases'], {m['id']:'UNCONFIRMED' for m in ms})
        text = describe_reports(ms, rs)
        for m in ms:
            self.assertIn(m['id']+' · TEST · '+m['state'], text)
        self.assertNotIn('DO NOT SHOW', text)
        self.assertEqual([r['report_id'] for r in current_report_rows(ms,rs)], ['R0'])
        for m in ms[1:]:
            self.assertFalse(first_delivery_candidate(dict(id='R', text='fixture',
                mission_ids=[m['id']], result_versions={m['id']:1}), {m['id']:m},
                prior_evidence=False, pending=False, coordinator_url='fixture'))
        self.assertEqual((ms, rs), before)

    def test_incident_receipt_conflict_and_stale_version(self):
        ms = [dict(result('a'), state='CANCELLED'), dict(result('b'), state='FAILED'),
              dict(result('c'), state='UNCERTAIN'), dict(result('d'), state='BLOCKED')]
        rs = [report('R1', {'a':1}, phase='RESPONSE_CONFIRMED'), report('R2', {'b':0}),
              report('R3', {'c':1}), report('R4', {'c':1})]
        self.assertEqual(audit_reports(ms, rs)['cases'], dict(a='RECEIPT_STATE_CONFLICT',
                         b='STALE', c='AMBIGUOUS', d='NO_REPORT'))
        self.assertIn('încă CANCELLED. Nu o declar predată.', describe_reports(ms, rs))

    def test_pending_read_only_and_projection(self):
        tree=ast.parse(Path('nexus_ui/backend.py').read_text(encoding='utf-8'))
        cls=next(n for n in tree.body if isinstance(n,ast.ClassDef) and n.name=='BackendAdapter')
        methods=[n for n in cls.body if isinstance(n,ast.FunctionDef) and n.name in ('brain_report_inventory','brain_continuity_status')]
        env=dict(json=json,time=time,redact_secrets=redact_secrets)
        exec(compile(ast.Module(body=methods,type_ignores=[]),'backend_fixture','exec'),env)
        db=sqlite3.connect(':memory:');self.addCleanup(db.close);db.row_factory=sqlite3.Row
        db.executescript('CREATE TABLE missions(id,agent,state,updated,source,prompt,response); CREATE TABLE settings(key,value);')
        db.executemany('INSERT INTO missions VALUES (?,?,?,?,?,?,?)',[
            ('M1','test','RESULT_READY',1,'coordinator','secret body','secret body'),
            ('L1','test','RESULT_READY',2,'chat_ui','private','private')])
        db.executemany('INSERT INTO settings VALUES (?,?)',[
            ('deferred_report:R1',json.dumps(dict(id='R1',mission_ids=['M1']))),
            ('confirmed_report:R2',json.dumps(dict(id='R2',mission_ids=['M1']))),
            ('deferred_report:BAD','{')])
        settings={};store=SimpleNamespace(db=db,_lock=threading.RLock(),get_setting=settings.get,report_held=lambda m:False)
        be=SimpleNamespace(store=store,coordinator_report_status=Mock(side_effect=lambda rid:report(rid,{'M1':1})),
                           autopilot=SimpleNamespace(_lock=threading.RLock(),pending_report=None,enabled=True,roadmap_completed=False,report_load_error=''),
                           bridge=None,desk=SimpleNamespace(mapping=lambda:{}))
        stmts=[];db.set_trace_callback(stmts.append)
        missions,reports=env['brain_report_inventory'](be)
        self.assertEqual(missions,[dict(id='M1',agent='test',state='RESULT_READY',updated=1,report_held=False)])
        self.assertEqual({r['report_id'] for r in reports},{'R1','R2','BAD'})
        self.assertTrue(all(x.startswith('SELECT ') for x in stmts))
        self.assertNotIn('SELECT *', '\n'.join(stmts))
        db.executemany('INSERT INTO missions VALUES (?,?,?,?,?,?,?)',[
            ('M2','test','FAILED',3,'coordinator','secret body','secret body'),
            ('M3','test','BLOCKED',4,'coordinator','secret body','secret body'),
            ('M4','test','CANCELLED',5,'coordinator','secret body','secret body'),
            ('M5','test','UNCERTAIN',6,'coordinator','secret body','secret body'),
            ('L2','test','FAILED',7,'ui:local_chat','private','private'),
            ('M6','test','RUNNING',8,'coordinator','secret body','secret body')])
        db.execute('INSERT INTO settings VALUES (?,?)', ('deferred_report:R3',json.dumps(dict(id='R3',mission_ids=['M4']))))
        stmts.clear()
        missions, reports = env['brain_report_inventory'](be, include_terminal=True)
        self.assertEqual([m['id'] for m in missions], ['M1','M2','M3','M4','M5'])
        self.assertTrue(all(set(m)=={'id','agent','state','updated','report_held'} for m in missions))
        self.assertIn('R3', {r['report_id'] for r in reports})
        self.assertEqual([m['id'] for m in env['brain_report_inventory'](be)[0]], ['M1'])
        self.assertTrue(all(x.startswith('SELECT ') for x in stmts))
        settings['coordinator_last_receipt']='not json'
        self.assertEqual(env['brain_continuity_status'](be)['phase'],'REGISTRY_REVIEW')
        settings.clear()
        be.autopilot.pending_report=dict(id='R1',mission_ids=['M1'],result_versions={'M1':1})
        settings['pending_report_json']=json.dumps(dict(id='R1',mission_ids=['M1'],result_versions={'M1':2}))
        self.assertEqual(env['brain_continuity_status'](be)['phase'],'REGISTRY_REVIEW')
        self.assertTrue(all(x.startswith('SELECT ') for x in stmts))

if __name__ == '__main__':
    unittest.main()
