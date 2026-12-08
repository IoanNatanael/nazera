"""Focused offline SQL/receipt tests; no actual product providers or inference."""
from contextlib import closing,contextmanager
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import sqlite3
import tempfile
import threading
import time
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import cle_budget as b
import learning_host as host
from learning_authority_port import terminal_material,_classified_calculation
from security_control import SecurityDenied,POLICY

M='1'*32; E='2'*32; F='3'*32; SRC='4'*32; CALC='5'*32; FIN='6'*32
OWNER='learning:'+'7'*32
BIND='8'*64
FIXTURE_SCHEMA='''
CREATE TABLE control(singleton INTEGER PRIMARY KEY,policy TEXT,stopped INTEGER);
CREATE TABLE grants(mission TEXT PRIMARY KEY,policy TEXT,revoked INTEGER,deadline REAL);
CREATE TABLE executions(id TEXT PRIMARY KEY,mission TEXT,policy TEXT,action TEXT,state TEXT,cleanup INTEGER);
CREATE TABLE execution_activity(singleton INTEGER PRIMARY KEY,owner TEXT,kind TEXT);
CREATE TABLE agent_journal_meta(singleton INTEGER PRIMARY KEY,source_id TEXT,schema_version TEXT);
CREATE TABLE agent_missions(id TEXT PRIMARY KEY,payload TEXT);
CREATE TABLE agent_events(seq INTEGER PRIMARY KEY,mission TEXT,created REAL,kind TEXT,payload TEXT);
'''

class ComponentTests(unittest.TestCase):
    def setUp(self):
        self.root=Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.path=self.root/'studio.sqlite'
        self.now=time.time()
        with closing(sqlite3.connect(self.path)) as db,db:
            db.executescript(FIXTURE_SCHEMA)
            db.execute('INSERT INTO control VALUES(1,?,0)',(POLICY.identity,))
            db.execute('INSERT INTO agent_journal_meta VALUES(1,?,?)',(SRC,'1.0'))
    @contextmanager
    def tx(self):
        with closing(sqlite3.connect(self.path,timeout=10,isolation_level=None)) as db:
            db.execute('PRAGMA foreign_keys=ON');db.execute('BEGIN IMMEDIATE')
            try:yield db;db.commit()
            except BaseException:db.rollback();raise
    def activate(self,db,actions=5,learning=3):
        return b.activate(db,total=b.vector(actions=actions+learning,calls=2,tokens=1000,checks=3,milliseconds=100000),
            execution=b.vector(actions=actions,calls=2,tokens=1000,milliseconds=50000),
            learning=b.vector(actions=learning,checks=3,milliseconds=50000),deadline=self.now+100,now=self.now)
    def grant(self,db,owner=M,kind='autonomous'):
        db.execute('INSERT INTO grants VALUES(?,?,0,?)',(owner,POLICY.identity,self.now+90))
        db.execute('INSERT INTO execution_activity VALUES(1,?,?)',(owner,kind))
    def req(self,**kw):
        return SimpleNamespace(**({'mission_id':M,'destination':'','calls':0,'tokens':0,'seconds':1}|kw))
    def test_off_does_not_install_tables_or_charge(self):
        with self.tx() as db:
            self.assertFalse(b.installed(db));b.reserve_execution(db,CALC,self.req(),self.now)
            self.assertFalse(b.installed(db));self.assertIsNone(b.usage(db))
        with patch.object(host,'_runtime',side_effect=AssertionError('OFF touched runtime')):
            self.assertEqual(host.status()['mode'],'OFF')
            with self.assertRaises(SecurityDenied):host.shadow()
            self.assertEqual(host.prepare_shadow_plan(M,'synthetic-baseline').state,'BLOCKED')
            with self.assertRaises(SecurityDenied):host.prepare_shadow_plan(M,'synthetic-baseline',validation_limit=21)
        self.assertFalse((self.root/'learning').exists())
    def test_reject_overallocation_bool_unknown_cost_and_reconfigure(self):
        with self.tx() as db:
            for bad in (True,-1,1.2,2**53):
                with self.assertRaises(SecurityDenied):b.vector(actions=bad)
            with self.assertRaises(SecurityDenied):b.amounts({'actions':1})
            with self.assertRaises(SecurityDenied):b.activate(db,total=b.vector(actions=1),execution=b.vector(actions=1),learning=b.vector(actions=1),deadline=self.now+10,now=self.now)
            with self.assertRaises(SecurityDenied):b.activate(db,total=b.vector(actions=1,cost_micros=1),execution=b.vector(actions=1,cost_micros=1),learning=b.vector(),deadline=self.now+10,now=self.now)
            self.activate(db)
            with self.assertRaises(SecurityDenied):self.activate(db)
    def test_global_budget_across_grants_and_no_refund(self):
        with self.tx() as db:
            self.activate(db,actions=2,learning=1)
            self.grant(db)
            b.reserve_execution(db,CALC,self.req(),self.now)
            b.check_execution(db,CALC,self.req(),self.now+.1)
            b.check_running_execution(db,CALC,M,self.now+.2)
            db.execute('DELETE FROM execution_activity')
            self.grant(db,F,'classic')
            b.reserve_execution(db,FIN,self.req(mission_id=F),self.now)
            with self.assertRaises(SecurityDenied):b.reserve_execution(db,E,self.req(mission_id=F),self.now)
            self.assertEqual(b.usage(db)['charged']['execution']['actions'],2)
            with self.assertRaises(SecurityDenied):b.check_execution(db,FIN,self.req(mission_id=F,seconds=2),self.now)
    def test_shared_slot_and_unknown_destination_deny(self):
        with self.tx() as db:
            self.activate(db);self.grant(db,OWNER,'shadow')
            with self.assertRaises(SecurityDenied):b.reserve_execution(db,CALC,self.req(),self.now)
            self.assertEqual(b.usage(db)['charged']['execution']['actions'],0)
            db.execute('DELETE FROM execution_activity');self.grant(db)
            with self.assertRaises(SecurityDenied):b.reserve_execution(db,CALC,self.req(destination='remote'),self.now)
    def test_global_reservation_race(self):
        with self.tx() as db:self.activate(db,actions=1,learning=1);self.grant(db)
        barrier=threading.Barrier(8)
        def attempt(n):
            barrier.wait()
            try:
                with self.tx() as db:b.reserve_execution(db,f'{n:032x}',self.req(),self.now)
                return True
            except SecurityDenied:return False
        with ThreadPoolExecutor(max_workers=8) as pool:out=list(pool.map(attempt,range(1,9)))
        self.assertEqual(sum(out),1)
        with self.tx() as db:self.assertEqual(b.usage(db)['charged']['execution']['actions'],1)
    def test_learning_reservation_requires_exact_slot_grant_binding_and_deadline(self):
        with self.tx() as db:
            self.activate(db);self.grant(db,OWNER,'shadow')
            ident=b.operation(db,OWNER,'observe',BIND,b.vector(actions=1,milliseconds=2000),self.now)
            with self.assertRaises(SecurityDenied):b.check_operation(db,ident,OWNER,'observe',BIND,self.now)
            db.execute("UPDATE cle_operation SET state='ADMITTED' WHERE id=?",(ident,))
            self.assertEqual(b.check_operation(db,ident,OWNER,'observe',BIND,self.now)['milliseconds'],2000)
            for owner,purpose,binding,now in [(M,'observe',BIND,self.now),(OWNER,'restore',BIND,self.now),(OWNER,'observe','9'*64,self.now),(OWNER,'observe',BIND,self.now+3)]:
                with self.assertRaises(SecurityDenied):b.check_operation(db,ident,owner,purpose,binding,now)
            b.revoke(db,OWNER)
            with self.assertRaises(SecurityDenied):b.check_operation(db,ident,OWNER,'observe',BIND,self.now)
            self.assertTrue(b.unresolved(db));self.assertEqual(b.usage(db)['charged']['learning']['actions'],1)
    def test_restart_unknown_charge_retained_no_replay(self):
        with self.tx() as db:
            self.activate(db);self.grant(db,OWNER,'shadow')
            ident=b.operation(db,OWNER,'observe',BIND,b.vector(actions=1,milliseconds=1000),self.now)
        with self.tx() as db:
            b.recover(db)
            self.assertEqual(db.execute('SELECT state FROM cle_operation WHERE id=?',(ident,)).fetchone(),('UNCERTAIN',))
            with self.assertRaises(SecurityDenied):b.operation(db,OWNER,'observe',BIND,b.vector(actions=1,milliseconds=1000),self.now)
            self.assertEqual(b.usage(db)['charged']['learning']['actions'],1)
    def test_shadow_operation_cannot_be_issued(self):
        with self.tx() as db:
            self.activate(db);self.grant(db,OWNER,'shadow')
            with self.assertRaises(SecurityDenied):b.operation(db,OWNER,'evidence',BIND,b.vector(actions=1,checks=1,milliseconds=1000),self.now)
            self.assertEqual(b.usage(db)['charged']['learning']['checks'],0)
    def test_partial_optional_schema_fail_closed(self):
        with self.tx() as db:
            db.execute(b.SCHEMA[0])
            with self.assertRaises(SecurityDenied):b.installed(db)
    def test_source_checkpoint_detects_replacement_or_prefix_rollback(self):
        with self.tx() as db:
            db.execute('INSERT INTO agent_events VALUES(1,?,?,?,?)',(M,self.now,'first','{}'))
        first=host._source_checkpoint(self.path,SRC)
        with self.tx() as db:db.execute('INSERT INTO agent_events VALUES(2,?,?,?,?)',(M,self.now,'second','{}'))
        second=host._source_checkpoint(self.path,SRC,first)
        self.assertEqual(second[0],2);self.assertNotEqual(first,second)
        with self.tx() as db:db.execute("UPDATE agent_events SET payload='changed' WHERE seq=1")
        with self.assertRaises(SecurityDenied):host._source_checkpoint(self.path,SRC,first)
        with self.assertRaises(SecurityDenied):host._source_checkpoint(self.path,'9'*32)
    def test_file_digest_rejects_sidecars_and_symlink(self):
        path=self.root/'observe.sqlite';path.write_bytes(b'fixture')
        self.assertEqual(host._file_digest(path),hashlib.sha256(b'fixture').hexdigest())
        side=Path(str(path)+'-wal');side.write_bytes(b'fixture')
        with self.assertRaises(SecurityDenied):host._file_digest(path)
        side.unlink()
        link=self.root/'alias.sqlite'
        try:link.symlink_to(path)
        except OSError:self.skipTest('symlink unavailable')
        with self.assertRaises(SecurityDenied):host._file_digest(link)
    def make_terminal(self,db):
        self.activate(db);self.grant(db)
        sha=hashlib.sha256(b'fixture').hexdigest();row={'sha256':sha,'bytes':7}
        p={'id':E,'kind':'calculate','status':'running','journal':{'operational_status':'succeeded','started_event_seq':1,'evidence_id':E,'artifact_digests':[row]}}
        finish={'id':F,'kind':'finish','status':'completed_unreviewed','journal':{'operational_status':'succeeded','started_event_seq':3,'evidence_id':None,'artifact_digests':[]}}
        m={'id':M,'security_granted':True,'status':'completed_unreviewed','inflight':None,'pause_requested':False,
           'evidence':[{'id':E,'kind':'calculate','files':[dict(row,path='steps/'+E+'/result.txt')],'evidence_metadata':{'integrity_digest':'sha256:'+sha}}]}
        db.execute('INSERT INTO agent_missions VALUES(?,?)',(M,json.dumps(m)))
        for seq,kind,body in ((1,'action_started',{}),(2,'action_finished',p),(3,'action_started',{}),(4,'action_finished',finish),(5,'completed_unreviewed',{'reason':'fixture'})):
            db.execute('INSERT INTO agent_events VALUES(?,?,?,?,?)',(seq,M,self.now,kind,json.dumps(body)))
        for ex,action,kind,seq,cl in ((CALC,E,'calculate',2,None),(FIN,F,'finish',4,5)):
            b.reserve_execution(db,ex,self.req(),self.now)
            db.execute('INSERT INTO executions VALUES(?,?,?,?,?,1)',(ex,M,POLICY.identity,kind,'succeeded'))
            b.record_action(db,M,action,ex,seq,kind,cl)
        db.execute('DELETE FROM execution_activity')
        return {'mission_id':M,'action_id':E,'output_evidence_id':E,'action_kind':'calculate','operational_status':'succeeded','terminal_event_seq':2,'started_event_seq':1,'artifact_digests':[row]}
    def test_terminal_receipt_anchored_action_and_closure(self):
        with self.tx() as db:
            exp=self.make_terminal(db)
            r=terminal_material(db,exp,SRC,M,E)
            self.assertEqual(r['terminal_event_seq'],5)
            self.assertEqual(r['terminal_event_digest'],b.event_digest(5,db.execute('SELECT mission,created,kind,payload FROM agent_events WHERE seq=5').fetchone()))
            self.assertEqual(r['path'],'steps/'+E+'/result.txt')
    def test_terminal_receipt_no_historical_upgrade(self):
        with self.tx() as db:
            exp=self.make_terminal(db)
            db.execute('DELETE FROM cle_action_receipt WHERE action_id=?',(E,))
            with self.assertRaises(SecurityDenied):terminal_material(db,exp,SRC,M,E)
    def test_terminal_receipt_rejects_revocation_and_uncertain_execution(self):
        with self.tx() as db:
            exp=self.make_terminal(db)
            db.execute('UPDATE grants SET revoked=1 WHERE mission=?',(M,))
            with self.assertRaises(SecurityDenied):terminal_material(db,exp,SRC,M,E)
            db.execute('UPDATE grants SET revoked=0 WHERE mission=?',(M,))
            db.execute("UPDATE executions SET state='uncertain' WHERE id=?",(CALC,))
            with self.assertRaises(SecurityDenied):terminal_material(db,exp,SRC,M,E)
    def test_terminal_receipt_rejects_event_mutation(self):
        with self.tx() as db:
            exp=self.make_terminal(db)
            db.execute("UPDATE agent_events SET payload='{}' WHERE seq=5")
            with self.assertRaises(SecurityDenied):terminal_material(db,exp,SRC,M,E)
    def test_terminal_receipt_rejects_manifest_mismatch(self):
        with self.tx() as db:
            exp=self.make_terminal(db)
            exp['artifact_digests'][0]['bytes']=9
            with self.assertRaises(SecurityDenied):terminal_material(db,exp,SRC,M,E)
    def test_classification_is_not_epistemic_validation(self):
        import export_guard
        good={'expression':'2+2','value':99,'unit_label':'1','limitation':'Numeric inputs and unit label supplied by agent; dimensional validity not checked.'}
        # Incorrect answer intentionally survives CLASSIFICATION, not Learning Gate.
        raw=json.dumps(good).encode()
        with patch.object(export_guard,'checked_bytes',return_value=raw):
            self.assertEqual(_classified_calculation(raw),raw)
            for mutation in ({'expression':'arbitrary text'},{'value':float('inf')},{'unit_label':'secret marker'},{'extra':'untrusted'}):
                with self.assertRaises((SecurityDenied,ValueError)):_classified_calculation(json.dumps(good|mutation).encode())
        with patch.object(export_guard,'checked_bytes',side_effect=PermissionError('fixture')):
            with self.assertRaises(PermissionError):_classified_calculation(raw)

if __name__=='__main__':unittest.main()
