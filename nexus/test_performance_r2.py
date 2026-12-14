"""Synthetic local regression tests; no GUI, real browser, model or external requests."""
import ast
import json
from pathlib import Path
import tempfile
import threading
import time
from types import SimpleNamespace
import unittest
from unittest.mock import Mock
from nexus_observability import DiagnosticFilters
from nexus_ui.diagnostic_frame import collect_frame
from nexus_ui.report_diagnostic import (report_action_request, report_question,
    current_report_rows, first_delivery_candidate, prepared_delivery_fingerprint)
from nexus_orchestrator import OrchestratorStore


class FrameTests(unittest.TestCase):
    def setUp(self):
        self.rows = [{'id':'M-1','state':'RESULT_READY','source':'coordinator'},
                     {'id':'L-1','state':'REPORTED','source':'chat_ui'}]
        self.obs = Mock()
        self.obs.build_system_health.return_value = [{'status':'HEALTHY'},{'status':'DEGRADED'}]
        self.obs.detect_incidents.return_value = [{'incident_id':'I','status':'OPEN','mission_id':'M-1'}]
        self.obs.collect_events.return_value = []
        self.obs.build_neural_graph.return_value = {'nodes': []}
        self.backend = Mock()
        self.backend.observability = self.obs
        self.backend.store.list_missions.return_value = self.rows
        self.backend.agent_status_snapshot.return_value = []
        self.backend.diagnostic_snapshot.return_value = {'active_missions':[]}

    def test_stream_never_builds_graph_and_reads_missions_once(self):
        frame = collect_frame(self.backend, 'stream', DiagnosticFilters())
        self.obs.build_neural_graph.assert_not_called()
        self.backend.store.list_missions.assert_called_once_with(include_local_chat=True)
        self.backend.diagnostic_snapshot.assert_called_once_with(include_live_preview=True, missions=self.rows[:1])
        self.obs.collect_events.assert_called_once_with(limit=120, group_repetitive=True, mission_rows=self.rows)
        self.assertEqual(frame['graph']['health_summary'], {'healthy':1,'attention':1})
        self.assertEqual(len(frame['graph']['open_incidents']),1)

    def test_neural_only_when_requested(self):
        collect_frame(self.backend,'neural',DiagnosticFilters(agent='DESIGNER'),True)
        self.obs.build_neural_graph.assert_called_once_with(show_all=True, mission_filter='', agent_filter='DESIGNER', query='')
        self.backend.diagnostic_snapshot.assert_not_called()

    def test_incident_monitoring_remains_even_when_filter_hides_incident(self):
        frame = collect_frame(self.backend,'stream',DiagnosticFilters(mission_id='M-OTHER'))
        self.assertEqual(frame['graph']['incidents'],[])
        self.assertEqual(len(frame['graph']['open_incidents']),1)

    def test_timeline_does_not_build_graph_or_stream(self):
        collect_frame(self.backend,'timeline',DiagnosticFilters())
        self.obs.build_neural_graph.assert_not_called()
        self.backend.diagnostic_snapshot.assert_not_called()
        self.obs.build_timeline_spans.assert_called_once()


class ReportIntentTests(unittest.TestCase):
    def test_direct_request(self):
        self.assertTrue(report_action_request('trimite aceste 4 rezultate catre coordonator'))
        self.assertTrue(report_action_request('MANDAT OBLIGATORIU — TEST\n\nTrimite către Coordonator cele patru rapoarte amânate, individual.'))
        self.assertTrue(report_action_request('Te rog să transmiți rapoartele Coordonatorului'))

    def test_question_and_negation_are_not_delivery(self):
        for text in ['De ce nu ai trimis rapoartele Coordonatorului?', 'Nu trimite rapoartele către Coordonator', 'Spune-i coordonatorului să verifice raportul.', 'Scrie un raport despre UI.']:
            self.assertFalse(report_action_request(text),text)
        self.assertTrue(report_question('De ce nu ai trimis rezultatele?'))

    def test_oldest_first_group_identity_preserved(self):
        missions=[{'id':'M-1','state':'RESULT_READY','updated':20}, {'id':'M-2','state':'RESULT_READY','updated':10}, {'id':'M-3','state':'RESULT_READY','updated':30}]
        rows=current_report_rows(missions,[{'ok':True,'report_id':'R','mission_ids':['M-1','M-2']}])
        self.assertEqual(rows[0]['report_id'],'R')
        self.assertEqual(rows[0]['mission_ids'],['M-1','M-2'])
        self.assertEqual(rows[1]['phase'],'NO_ASSOCIATED_REPORT')

    def test_eligibility(self):
        report={'id':'R','text':'Original','mission_ids':['M'],'result_versions':{'M':2}}
        missions={'M':{'state':'RESULT_READY','updated':2,'report_held':True}}
        for prior,pending,url,expected in [(False,False,'coord',True),(True,False,'coord',False),(False,True,'coord',False),(False,False,'',False)]:
            self.assertEqual(first_delivery_candidate(report,missions,prior_evidence=prior,pending=pending,coordinator_url=url),expected)
        for bad in [dict(report,result_versions={'M':1}),dict(report,recovery_only=True),dict(report,result_versions=[]),dict(report,mission_ids=['M','M'])]:
            self.assertFalse(first_delivery_candidate(bad,missions,prior_evidence=False,pending=False,coordinator_url='coord'))


# Execute the actual backend method bodies against a synthetic store and
# controller, even on systems without Qt. This does not start BackendAdapter.
class BackendMethodTests(unittest.TestCase):
    def setUp(self):
        from nexus_redaction import redact_secrets
        from typing import Any
        src=Path(__file__).parent/'nexus_ui'/'backend.py'
        tree=ast.parse(src.read_text(encoding='utf-8'))
        cls=next(n for n in tree.body if isinstance(n,ast.ClassDef) and n.name=='BackendAdapter')
        methods={'_prepared_report_eligibility_locked','queue_prepared_coordinator_report','coordinator_report_status','recover_deferred_coordinator_report'}
        code=ast.Module(body=[n for n in cls.body if isinstance(n,ast.FunctionDef) and n.name in methods],type_ignores=[])
        ns={'Any':Any,'json':json,'time':time,'redact_secrets':redact_secrets}
        exec(compile(code,str(src),'exec'),ns)
        harness=type('Harness',(),{name:ns[name] for name in methods})
        self.b=harness()
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.b.store=OrchestratorStore(Path(self.tmp.name)/'store');self.addCleanup(self.b.store.close)
        self.url='https://chatgpt.com/c/00000000-0000-0000-0000-000000000001'
        self.b.desk=SimpleNamespace(mapping=lambda:{'COORDONATOR':self.url})
        self.b.autopilot=SimpleNamespace(_lock=threading.Lock(),enabled=True,pending_report=None,pending_report_ts=0,_report_observation=None,_set_status=Mock(),on_change=Mock())
        self.b.missions_changed=SimpleNamespace(emit=Mock())
        self.b.store.add_missions([{'id':'M-R2','agent':'WORKER_GPT_I','scope':'REVIEW','prompt':'Synthetic'}],auto_approve=True)
        self.b.store.mark_dispatched('M-R2')
        self.b.store.record_result('M-R2','Synthetic result',state='RESULT_READY')
        self.version=self.b.store.get('M-R2')['updated']
        self.report={'id':'REP-R2','text':'Original report','mission_ids':['M-R2'],'result_versions':{'M-R2':self.version},'ts':time.time()}
        self.b.store.defer_report(self.report,'Synthetic timeout')

    def status(self):return self.b.coordinator_report_status('REP-R2')
    def queue(self,status,verified=True):return self.b.queue_prepared_coordinator_report('REP-R2',status['report_fingerprint'],status['coordinator_url'],operator_verified=verified)

    def test_first_delivery_queues_original_never_marks_reported(self):
        status=self.status();self.assertTrue(status['can_first_send'])
        result=self.queue(status)
        self.assertEqual(result['phase'],'DELIVERY_QUEUED')
        self.assertEqual(self.b.autopilot.pending_report['id'],'REP-R2')
        self.assertEqual(self.b.autopilot.pending_report['text'],'Original report')
        self.assertEqual(self.b.store.get('M-R2')['state'],'RESULT_READY')
        self.assertIsNone(self.b.store.get_setting('delivery_intent:REP-R2'))
        self.assertTrue(self.b.store.report_held(self.b.store.get('M-R2')))
        with self.assertRaises(ValueError):self.queue(status)

    def test_existing_intent_disallows_first_delivery_and_can_recover(self):
        status=self.status()
        self.b.store.claim_send_intent('REP-R2',self.url)
        self.assertFalse(self.status()['can_first_send'])
        with self.assertRaises(ValueError):self.queue(status)
        recovered=self.b.recover_deferred_coordinator_report('REP-R2')
        self.assertEqual(recovered['phase'],'RECOVERY_QUEUED')
        self.assertTrue(self.b.autopilot.pending_report['recovery_only'])
        self.assertEqual(self.b.store.get('M-R2')['state'],'RESULT_READY')

    def test_operator_confirmation_required(self):
        with self.assertRaises(ValueError):self.queue(self.status(),False)
        self.assertIsNone(self.b.autopilot.pending_report)

    def test_dismissed_reply_still_blocks(self):
        status=self.status()
        self.b.store.set_setting('dismissed_deferred_reply:REP-R2:abc','Earlier reply')
        self.assertFalse(self.status()['can_first_send'])
        with self.assertRaises(ValueError):self.queue(status)

    def test_changed_conversation_or_report_rejects(self):
        status=self.status()
        self.url+='-changed'
        with self.assertRaises(ValueError):self.queue(status)
        self.url=status['coordinator_url']
        report=json.loads(self.b.store.get_setting('deferred_report:REP-R2'));report['text']='Changed'
        self.b.store.set_setting('deferred_report:REP-R2',json.dumps(report))
        with self.assertRaises(ValueError):self.queue(status)

    def test_changed_result_rejects(self):
        status=self.status()
        self.b.store.record_result('M-R2','Updated result',state='RESULT_READY')
        with self.assertRaises(ValueError):self.queue(status)

    def test_autopilot_off_does_not_start(self):
        status=self.status();self.b.autopilot.enabled=False
        with self.assertRaises(ValueError):self.queue(status)
        self.assertIsNone(self.b.autopilot.pending_report)

    def test_other_pending_report_not_overwritten(self):
        status=self.status();self.b.autopilot.pending_report={'id':'OTHER'}
        with self.assertRaises(ValueError):self.queue(status)
        self.assertEqual(self.b.autopilot.pending_report['id'],'OTHER')

if __name__=='__main__':unittest.main()
