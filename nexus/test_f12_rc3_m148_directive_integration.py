"""Integration fixtures for M148; offline only, actual OrchestratorStore."""
import hashlib
import json
import sqlite3
import tempfile
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from nexus_orchestrator import AutopilotController, OrchestratorStore, reconcile_deferred_reply
from nexus_continuity_supervisor import queue_operational_continuity
from nexus_operational_directives import KEY, quiet, read, outbound_allowed
from nexus_ollama import try_parse_json_missions

ORIGIN='https://chatgpt.com/c/fixture-coordinator'
WAIT='Nu transmite nimic până când nu ai un raport gata.'
RESUME='Reia comunicarea normală.'


class DirectiveIntegrationTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path=Path(self.tmp.name)/'orch'
        self.store=OrchestratorStore(self.path)
        self.addCleanup(lambda:self.store.close())
        self.ap=AutopilotController(self.store,background=False)
        self.ap.enabled=True
        self.seq=0
        self.quota_patch=patch('nexus_operational_requests.compact_quota_summary',return_value='Fixture quota UNKNOWN')
        self.quota_patch.start()
        self.addCleanup(self.quota_patch.stop)
        self.desk=SimpleNamespace(root=str(Path(self.tmp.name)/'desk'))
        Path(self.desk.root).mkdir()
        with sqlite3.connect(str(Path(self.desk.root)/'handoff.sqlite3')) as db:
            db.execute('CREATE TABLE agents(role TEXT,url TEXT)')
            db.execute('INSERT INTO agents VALUES(?,?)',('COORDONATOR',ORIGIN))

    def ingest(self,text,*,live=True,report=None):
        self.seq+=1
        digest=hashlib.sha256(text.encode()).hexdigest()
        parsed=try_parse_json_missions(text) or dict(missions=[],decision=dict(outcome='REPLY_RECEIVED',structured=False))
        return self.store.add_missions(parsed['missions'],source='bridge:json_direct',
            auto_approve=True,decision=parsed['decision'],reply_text=text,decision_origin=ORIGIN,
            decision_digest=digest,live_directives=live,directive_turn='msg:'+str(self.seq),
            report_reply=('report_reply:'+report,digest) if report else None)

    def worker(self,mid='M-Q1'):
        self.store.add_missions([dict(id=mid,agent='ARHITECT_II',scope='REVIEW',prompt='fixture '+mid)],
                                auto_approve=True)
        return self.store.next_for_agent('ARHITECT_II',claim=True)

    def queued_result(self,mid='M-Q1',state='FAILED'):
        self.assertIsNotNone(self.worker(mid))
        self.store.record_result(mid,'fixture outcome',state=state,error='fixture failure' if state=='FAILED' else None)
        row=self.store.get(mid)
        with self.ap._lock:
            self.assertTrue(self.ap._queue_report('REP-'+mid,'fixture outcome',[mid],result_versions={mid:row['updated']}))
        return self.ap.pending_report

    def test_queued_sync_parked_independent_worker_and_result_release(self):
        self.assertTrue(queue_operational_continuity(self.ap))
        old=self.ap.pending_report['id']
        self.ingest(WAIT)
        self.ap.supervise_pending_report(time.time())
        self.assertIsNone(self.ap.pending_report)
        self.assertTrue(self.store.get_setting('deferred_report:'+old))
        self.assertFalse(queue_operational_continuity(self.ap,time.time()+300))
        rep=self.queued_result()
        self.assertTrue(quiet(self.store))
        self.assertTrue(outbound_allowed(self.store,rep))
        self.assertTrue(self.store.claim_send_intent(rep['id'],ORIGIN,report=rep))
        self.assertTrue(quiet(self.store))
        self.ingest('Am primit raportul.',report=rep['id'])
        self.assertTrue(self.ap.ack_report(rep['id']))
        self.assertFalse(quiet(self.store))
        self.assertEqual(read(self.store,KEY)['state'],'SATISFIED')

    def test_restart_unrelated_pause_and_new_directive(self):
        self.ingest(WAIT)
        self.ingest('Am primit raportul.')
        self.ingest('Continuă activitățile independente.')
        self.store.close()
        self.store=OrchestratorStore(self.path)
        self.ap=AutopilotController(self.store,background=False)
        self.ap.enabled=True
        self.assertTrue(quiet(self.store))
        self.assertFalse(queue_operational_continuity(self.ap))
        self.ingest('{"missions":[],"status":"PAUSE"}')
        self.ingest(RESUME)
        self.assertFalse(quiet(self.store))
        self.assertIsNone(self.worker())
        self.ingest('{"missions":[],"status":"CONTINUE"}')
        self.assertIsNotNone(self.store.next_for_agent('ARHITECT_II',claim=True))

    def test_stale_and_worker_prompt_cannot_resume(self):
        self.ingest(WAIT)
        self.ingest(RESUME,live=False)
        self.assertTrue(quiet(self.store))
        self.ingest(json.dumps(dict(missions=[dict(id='M-X',agent='ARHITECT_II',scope='REVIEW',prompt=RESUME)])))
        self.assertTrue(quiet(self.store))
        self.ingest(RESUME)
        self.assertFalse(quiet(self.store))

    def test_exact_late_reply_current_vs_stale(self):
        self.ingest(WAIT)
        rep=self.queued_result()
        self.assertTrue(self.store.claim_send_intent(rep['id'],ORIGIN,report=rep))
        self.assertTrue(self.ap.defer_pending_report(rep['id'],'fixture timeout'))
        # A newer directive supersedes the version bound to the old report.
        self.ingest('{"operational_directives":["WAIT_FOR_REPORT"],"missions":[]}')
        digest=hashlib.sha256(RESUME.encode()).hexdigest()
        rid=rep['id']
        self.store.set_setting('deferred_reply:'+rid+':'+digest,RESUME)
        self.store.set_setting('deferred_reply_origin:'+rid+':'+digest,ORIGIN)
        self.store.set_setting('historical_reply:'+rid+':'+digest,'msg-old')
        reconcile_deferred_reply(self.store,self.desk,rid,digest,ORIGIN,auto_approve=True,historical=True)
        self.assertTrue(quiet(self.store))
        self.assertEqual(read(self.store,KEY)['version'],2)
        self.assertTrue(self.store.get_setting('report_reply:'+rid))

    def test_current_exact_late_directive_is_applied(self):
        self.assertTrue(queue_operational_continuity(self.ap))
        rep=self.ap.pending_report
        rid=rep['id']
        self.assertTrue(self.store.claim_send_intent(rid,ORIGIN,report=rep))
        self.assertTrue(self.ap.defer_pending_report(rid,'fixture timeout'))
        digest=hashlib.sha256(WAIT.encode()).hexdigest()
        self.store.set_setting('deferred_reply:'+rid+':'+digest,WAIT)
        self.store.set_setting('deferred_reply_origin:'+rid+':'+digest,ORIGIN)
        self.store.set_setting('historical_reply:'+rid+':'+digest,'msg-current')
        reconcile_deferred_reply(self.store,self.desk,rid,digest,ORIGIN,auto_approve=True,historical=True)
        self.assertTrue(quiet(self.store))

    def test_command_only_structured_and_refresh(self):
        self.ingest('{"operational_directives":["WAIT_FOR_REPORT","REFRESH_CODEX"]}')
        self.assertTrue(quiet(self.store))
        self.assertEqual(read(self.store,'coordinator_codex_refresh')['state'],'UNKNOWN')
        self.assertFalse(queue_operational_continuity(self.ap))


if __name__=='__main__':
    unittest.main()
