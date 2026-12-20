"""Offline method-level recovery qualification, not an OrchestratorStore integration test.
Loads exact tracked method ASTs without importing provider/desktop dependencies.
SQLite and ArtifactStore are real; surrounding execution/transition methods are fixtures.
"""
import ast
import hashlib
import io
import json
from pathlib import Path
import re
import sqlite3
import tempfile
import threading
import time
import unittest
import zipfile
from aml.operation_actions import mission_retired
from nexus_governance import ArtifactStore, sha256_text

ROOT=Path(__file__).parent
ORIGIN='https://chatgpt.com/c/original'
ATTEMPT='M-TEST-ATT-1'
METHODS={'can_reconcile_browser','recovered_artifacts','save_recovered_artifact','reconcile_browser_result'}


def load_methods():
    tree=ast.parse((ROOT/'nexus_orchestrator.py').read_text(encoding='utf-8'))
    cls=next(n for n in tree.body if isinstance(n,ast.ClassDef) and n.name=='OrchestratorStore')
    defs=[n for n in cls.body if isinstance(n,ast.FunctionDef) and n.name in METHODS]
    defs += [n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name in ('promised_zip_names','missing_promised_zips')]
    sup=ast.parse((ROOT/'nexus_continuity_supervisor.py').read_text(encoding='utf-8'))
    defs += [n for n in sup.body if isinstance(n,ast.FunctionDef) and n.name=='restore_unsent_report']
    env=dict(hashlib=hashlib,json=json,re=re,time=time,sha256_text=sha256_text,
        WORKER_AGENTS={'ARHITECT_II'},stop_fenced=lambda s,m:m.get('stopped',False),
        browser_delivery_prompt=lambda m,s:m['prompt'],_norm_url=lambda u:u.rstrip('/'),
        redact_secrets=lambda v:v,mission_retired=mission_retired,
        report_archived=lambda s,r:bool(s.get_setting('coordinator_report_archive:'+r)))
    exec(compile(ast.Module(body=defs,type_ignores=[]),'tracked-methods','exec'),env)
    assert METHODS<=set(env)
    return env


CODE=load_methods()


class Store:
    def __init__(self,root):
        self.db=sqlite3.connect(root/'fixture.db')
        self.db.row_factory=sqlite3.Row
        self.db.executescript('''CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY,value TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS missions(id TEXT PRIMARY KEY,result_msg_id TEXT,data TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS events(at REAL,mission TEXT,event TEXT,detail TEXT);''')
        self.artifacts=ArtifactStore(self.db,root)
        self._lock=threading.RLock()
        self.fail_commit=False
    def get_setting(self,key,default=None):
        row=self.db.execute('SELECT value FROM settings WHERE key=?',(key,)).fetchone()
        return row[0] if row else default
    def set_setting(self,key,value):
        with self.db:
            self.db.execute('INSERT OR REPLACE INTO settings VALUES(?,?)',(key,value))
    def get(self,mid):
        row=self.db.execute('SELECT data FROM missions WHERE id=?',(mid,)).fetchone()
        return json.loads(row[0]) if row else None
    def put(self,row):
        with self.db:
            self.db.execute('INSERT OR REPLACE INTO missions VALUES(?,?,?)',(row['id'],row.get('result_msg_id'),json.dumps(row)))
    def is_dynamic_browser_agent(self,agent): return False
    def log(self,*args): pass
    def record_result(self,mid,response,*,state,error=None,result_msg_id=None,recovered_artifact_ids=None):
        if self.fail_commit: raise RuntimeError('fixture crash before commit')
        row=self.get(mid)
        row.update(state=state,response=response,result_hash=sha256_text(response),error=error,
                   result_msg_id=result_msg_id,updated=row['updated']+1,artifacts_json=json.dumps(recovered_artifact_ids or []),
                   result_attempt_id=row['attempt_id'] if state=='RESULT_READY' else None)
        self.put(row)
    def accept_browser_result(self,mid,response,**kw):
        self.record_result(mid,response,state='RESULT_READY',result_msg_id=kw['msg_id'],recovered_artifact_ids=kw['recovered_artifact_ids'])


for name in METHODS:
    setattr(Store,name,CODE[name])


class RecoveryCoreTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)
        self.store=Store(self.root)
        self.addCleanup(lambda:self.store.db.close())
        self.store.put(dict(id='M-TEST',agent='ARHITECT_II',actual_executor='ARHITECT_II',source='coordinator',
            attempt_id=ATTEMPT,state='UNCERTAIN',prompt='fixture prompt',updated=1,result_msg_id=None,response='',error='timeout'))
        self.store.set_setting('delivery_intent:'+ATTEMPT,'1')
        self.store.set_setting('delivery_origin:'+ATTEMPT,ORIGIN)
        f=io.BytesIO()
        with zipfile.ZipFile(f,'w') as archive: archive.writestr('hello.txt','fixture')
        self.raw=f.getvalue()
        self.digest=hashlib.sha256(self.raw).hexdigest()
        self.response='Download result.zip\nSHA-256: '+self.digest
    def reconcile(self,**kw):
        args=dict(msg_id='answer',prev_msg_id='previous',conversation_url=ORIGIN,expected_url=ORIGIN,artifact_pending=True)
        args.update(kw)
        return self.store.reconcile_browser_result('M-TEST',ATTEMPT,'fixture prompt',self.response,**args)
    def artifact(self,**kw):
        args=dict(mission_id='M-TEST',attempt=ATTEMPT,origin=ORIGIN,msg_id='answer',prompt='fixture prompt',
                  agent='ARHITECT_II',name='result.zip',raw=self.raw,digest=self.digest)
        args.update(kw)
        return self.store.save_recovered_artifact(**args)
    def reopen(self):
        self.store.db.close()
        self.store=Store(self.root)
    def test_partial_then_verified_bytes_then_duplicate(self):
        self.assertTrue(self.reconcile())
        self.assertFalse(self.reconcile())
        art=self.artifact()
        self.assertTrue(self.store.artifacts.verify_artifact(art['artifact_id'])[0])
        self.assertTrue(self.reconcile(artifact_pending=False,artifact_ids=[art['artifact_id']],artifact_errors=[],capture_finished=True))
        self.assertEqual(self.store.get('M-TEST')['state'],'RESULT_READY')
        self.assertEqual(self.store.get('M-TEST')['attempt_id'],ATTEMPT)
        self.assertFalse(self.reconcile())
    def test_wrong_origin_turn_and_producer_digest(self):
        with self.assertRaises(ValueError): self.reconcile(conversation_url='https://chatgpt.com/c/other')
        self.reconcile()
        for kw in (dict(origin='https://chatgpt.com/c/other'),dict(msg_id='wrong'),dict(attempt='M-TEST-ATT-2'),
                   dict(raw=b'wrong',digest=hashlib.sha256(b'wrong').hexdigest())):
            with self.assertRaises(ValueError): self.artifact(**kw)
        self.assertEqual(self.store.artifacts.list_for_mission('M-TEST'),[])
    def test_previous_attempt_file_does_not_satisfy(self):
        old=self.store.artifacts.save_artifact('M-TEST','result.zip',self.raw,artifact_type='zip')
        self.reconcile(artifact_pending=False)
        self.assertEqual(self.store.get('M-TEST')['state'],'UNCERTAIN')
        with self.assertRaises(ValueError): self.reconcile(artifact_ids=[old['artifact_id']])
    def test_capture_commit_crash_restarts_without_new_download(self):
        self.reconcile()
        art=self.artifact()
        self.store.fail_commit=True
        with self.assertRaises(RuntimeError): self.reconcile(artifact_pending=False,artifact_ids=[art['artifact_id']],artifact_errors=[],capture_finished=True)
        self.reopen()
        self.assertTrue(self.reconcile())
        self.assertEqual(self.store.get('M-TEST')['state'],'RESULT_READY')
    def test_corrupted_bytes_after_capture_do_not_complete(self):
        self.reconcile()
        art=self.artifact()
        self.store.fail_commit=True
        with self.assertRaises(RuntimeError): self.reconcile(artifact_pending=False,artifact_ids=[art['artifact_id']],artifact_errors=[],capture_finished=True)
        Path(art['file_path']).write_bytes(b'changed')
        self.reopen()
        self.reconcile()
        self.assertEqual(self.store.get('M-TEST')['state'],'UNCERTAIN')
        self.assertFalse(self.store.artifacts.verify_artifact(art['artifact_id'])[0])
    def test_detailed_partial_survives_restart_without_new_version(self):
        self.reconcile()
        self.reconcile(artifact_errors=['expired link'],artifact_ids=[],capture_finished=True)
        row=self.store.get('M-TEST')
        self.reopen()
        self.assertFalse(self.reconcile())
        self.assertEqual(self.store.get('M-TEST'),row)
    def test_restore_same_id_preserves_evidence_and_fences_ambiguous(self):
        rid='REP-fixture'
        old=dict(id=rid,text='original',mission_ids=['M-TEST'],result_versions={'M-TEST':1},deferred_at=2)
        self.store.set_setting('deferred_report:'+rid,json.dumps(old))
        report=dict(old,ts=3)
        restore=CODE['restore_unsent_report']
        self.store.set_setting('delivery_intent:'+rid,'2')
        self.assertFalse(restore(self.store,report,old,'delivery_retry:'+rid,'3'))
        with self.store.db: self.store.db.execute('DELETE FROM settings WHERE key=?',('delivery_intent:'+rid,))
        self.assertFalse(restore(self.store,dict(report,text='changed'),old,'delivery_retry:'+rid,'3'))
        self.assertTrue(restore(self.store,report,old,'delivery_retry:'+rid,'3'))
        self.reopen()
        self.assertEqual(json.loads(self.store.get_setting('pending_report_json'))['id'],rid)
        self.assertEqual(json.loads(self.store.get_setting('retry_source:'+rid)),old)
        self.assertIsNone(self.store.get_setting('deferred_report:'+rid))
        self.assertFalse(restore(self.store,report,old,'delivery_retry:'+rid,'4'))


if __name__=='__main__':
    unittest.main()
