"""CP04 component tests: real SQLite, host digest/anchor, synthetic table fixture.
Not the real LearningStore/Engine or full application qualification.
"""
from contextlib import closing
import hashlib
import json
from pathlib import Path
import sqlite3
import time
from types import SimpleNamespace
import unittest
import cle_budget as b
import cle_shadow_profile as p
import security_state as anchor
import learning_host as host
from learning_core import contract, budget as cb
from security_control import SecurityDenied,POLICY
from test_cle_host_components import FIXTURE_SCHEMA,SRC,M,OWNER,BIND

class ShadowComponents(unittest.TestCase):
    def setUp(self):
        self.root=self.enterContext(p.synthetic_profile())
        self.paths=SimpleNamespace(profile=self.root,workspace=self.root)
        self.studio=self.root/'studio.sqlite'
        self.shadow=self.root/'learning'/'shadow.sqlite'
        self.shadow.parent.mkdir()
        self.scope={'mode':'SHADOW','baseline_id':'synthetic-base','budget_id':'synthetic-budget','store_path':str(self.shadow)}
        self.now=time.time()
        self.allocation=cb.amounts({'milliseconds':20000,'checks':4})
        self.deadline=self.now+80
        with closing(anchor.connect(self.studio)) as db:
            db.execute('BEGIN IMMEDIATE')
            for sql in FIXTURE_SCHEMA.split(';'):
                if sql.strip():db.execute(sql)
            db.execute('INSERT INTO control VALUES(1,?,0)',(POLICY.identity,))
            db.execute('INSERT INTO agent_journal_meta VALUES(1,?,?)',(SRC,'1.0'))
            self.envelope=b.activate(db,total=b.vector(actions=10,milliseconds=100000,checks=4),execution=b.vector(actions=5,milliseconds=50000),learning=b.vector(actions=5,milliseconds=50000,checks=4),deadline=self.now+100,now=self.now)
            db.commit()
        baseline={'id':'synthetic-base','environment':'synthetic','learning_mode':'OFF','commit':p.BASELINE_COMMIT}
        with closing(sqlite3.connect(self.shadow)) as c,c:
            c.executescript('''PRAGMA user_version=3;
                CREATE TABLE meta(name TEXT PRIMARY KEY,value TEXT);
                CREATE TABLE baseline(id TEXT PRIMARY KEY,body TEXT,digest TEXT,created REAL);
                CREATE TABLE learning_scope(singleton INTEGER PRIMARY KEY,mode TEXT,baseline_id TEXT);
                CREATE TABLE budgets(id TEXT PRIMARY KEY,total TEXT,execution TEXT,learning TEXT,used TEXT,deadline REAL);
                CREATE TABLE reservation(id TEXT PRIMARY KEY,budget_id TEXT,amounts TEXT,purpose TEXT,created REAL);
                CREATE TABLE cursors(source TEXT PRIMARY KEY,cursor TEXT);
                CREATE TABLE fixture_data(id INTEGER PRIMARY KEY,body TEXT);''')
            c.execute("INSERT INTO meta VALUES('format','nazera.learning')")
            c.execute('INSERT INTO baseline VALUES(?,?,?,?)',(baseline['id'],contract.canonical(baseline),contract.digest(baseline),self.now))
            c.execute("INSERT INTO learning_scope VALUES(1,'SHADOW','synthetic-base')")
            c.execute('INSERT INTO budgets VALUES(?,?,?,?,?,?)',(self.scope['budget_id'],contract.canonical(self.allocation),contract.canonical(cb.amounts({})),contract.canonical(self.allocation),contract.canonical(cb.amounts({})),self.deadline))
        inv=p._inventory(self.shadow,self.scope)
        self.manifest={'format':p.VERSION,'source':SRC,'baseline':self.scope['baseline_id'],'baseline_digest':inv['baseline_digest'],'scope':self.scope,'budget':inv['budget'],'envelope':self.envelope,'schema':3,'database_digest':inv['digest'],'checkpoint':[0,hashlib.sha256(b'').hexdigest()],'generation':0,'revocations':{},'resume_digest':None}
    def install(self):
        with closing(anchor.connect(self.studio)) as db,db:
            db.execute('BEGIN IMMEDIATE');db.execute(p.SCHEMA);db.execute('INSERT INTO cle_shadow_profile VALUES(1,?)',(b.canonical(self.manifest),))
    def verify(self):
        with closing(anchor.connect(self.studio)) as db,db:
            db.execute('BEGIN IMMEDIATE');return p.verify(db,self.paths,self.scope,lambda:None)
    def operation(self,db,ident='9'*32,checks=1,ms=2000):
        db.execute('INSERT INTO grants VALUES(?,?,0,?)',(OWNER,POLICY.identity,self.now+80))
        db.execute('INSERT INTO execution_activity VALUES(1,?,?)',(OWNER,'shadow'))
        b.reserve(db,ident,'learning',b.vector(actions=1,checks=checks,milliseconds=ms),self.now)
        db.execute("INSERT INTO cle_operation VALUES(?,?,?,?,'ADMITTED',NULL,NULL)",(ident,OWNER,'evidence',BIND))
        return ident
    def local_reservation(self,amounts,purpose='authorized_admission',rid='reservation:fixture'):
        amounts=cb.amounts(amounts)
        with closing(sqlite3.connect(self.shadow)) as c,c:
            c.execute('INSERT INTO reservation VALUES(?,?,?,?,?)',(rid,self.scope['budget_id'],contract.canonical(amounts),purpose,self.now))
            c.execute('UPDATE budgets SET used=?',(contract.canonical(amounts),))
        return rid,(amounts,purpose)
    def test_manifest_required_and_off_digest_stable(self):
        before=anchor.anchor_path(self.studio).read_bytes()
        with self.assertRaises(SecurityDenied):self.verify()
        self.assertEqual(before,anchor.anchor_path(self.studio).read_bytes())
        self.install();self.assertNotEqual(before,anchor.anchor_path(self.studio).read_bytes())
        self.assertEqual(self.verify()[0],self.manifest)
    def test_manifest_tamper_detected_by_common_anchor(self):
        self.install()
        with closing(sqlite3.connect(self.studio)) as db,db:db.execute("UPDATE cle_shadow_profile SET manifest='{}'")
        with self.assertRaises(SecurityDenied):anchor.connect(self.studio)
    def test_manifest_deletion_detected_by_common_anchor(self):
        self.install()
        with closing(sqlite3.connect(self.studio)) as db,db:db.execute('DROP TABLE cle_shadow_profile')
        with self.assertRaises(SecurityDenied):anchor.connect(self.studio)
    def test_database_mutation_rejected_on_reopen(self):
        self.install()
        with closing(sqlite3.connect(self.shadow)) as c,c:c.execute("INSERT INTO fixture_data VALUES(1,'changed')")
        with self.assertRaises(SecurityDenied):self.verify()
    def test_source_checkpoint_append_then_mutation(self):
        self.install()
        with closing(anchor.connect(self.studio)) as db,db:
            db.execute('BEGIN IMMEDIATE');db.execute('INSERT INTO agent_events VALUES(?,?,?,?,?)',(1,M,self.now,'fixture','{}'))
        self.assertEqual(self.verify()[2][0],1)
        with closing(anchor.connect(self.studio)) as db,db:
            db.execute('BEGIN IMMEDIATE');m=p.load(db);p.advance(db,self.paths,self.scope,m,lambda:None)
        with closing(sqlite3.connect(self.studio)) as db,db:db.execute("UPDATE agent_events SET payload='changed'")
        with self.assertRaises(SecurityDenied):self.verify()
    def test_scope_and_nonharness_denied(self):
        self.install()
        with closing(anchor.connect(self.studio)) as db,db:
            db.execute('BEGIN IMMEDIATE')
            with self.assertRaises(SecurityDenied):p.verify(db,self.paths,{**self.scope,'budget_id':'another'},lambda:None)
            with self.assertRaises(SecurityDenied):p.verify(db,SimpleNamespace(profile=self.root/'other',workspace=self.root),self.scope,lambda:None)
    def test_exact_reservation_link_and_single_charge(self):
        self.install();ctx=SimpleNamespace(operation='admit',duration_ms=1000)
        with closing(anchor.connect(self.studio)) as db,db:
            db.execute('BEGIN IMMEDIATE');ident=self.operation(db);prior=p.load(db)
            rid,value=self.local_reservation({'checks':1,'milliseconds':1000})
            self.assertEqual(p.reconcile_reservation(db,ident,ctx,{}, {rid:value}),rid)
            m,inv=p.advance(db,self.paths,self.scope,prior,lambda:None)
            self.assertEqual(p.reconcile_reservation(db,ident,ctx,{},inv['reservations'],final=True),rid)
            db.execute("UPDATE cle_operation SET state='COMMITTED' WHERE id=?",(ident,))
            self.assertEqual(b.usage(db)['charged']['learning']['actions'],1)
            self.assertEqual(b.usage(db)['charged']['learning']['checks'],1)
        self.assertEqual(self.verify()[0]['generation'],1)
        self.assertEqual(self.verify()[1]['reservations'],{rid:value})
    def test_wrong_reservation_amount_count_and_history_denied(self):
        self.install();ctx=SimpleNamespace(operation='admit',duration_ms=1000)
        with closing(anchor.connect(self.studio)) as db,db:
            db.execute('BEGIN IMMEDIATE');ident=self.operation(db)
            val=(cb.amounts({'checks':1,'milliseconds':1000}),'authorized_admission')
            for before,after in [({}, {'r':(cb.amounts({'checks':1,'milliseconds':999}),'authorized_admission')}),({}, {'r':val,'r2':val}),({'r':val},{})]:
                with self.assertRaises(SecurityDenied):p.reconcile_reservation(db,ident,ctx,before,after,final=True)
            self.assertIsNone(db.execute('SELECT core_reservation FROM cle_operation').fetchone()[0])
    def test_explicit_no_reservation_for_applicability(self):
        self.install();ctx=SimpleNamespace(operation='applicability',duration_ms=None)
        with closing(anchor.connect(self.studio)) as db,db:
            db.execute('BEGIN IMMEDIATE');ident=self.operation(db,checks=2)
            self.assertIsNone(p.reconcile_reservation(db,ident,ctx,{}, {},final=True))
            self.assertEqual(db.execute('SELECT core_reservation FROM cle_operation').fetchone()[0],'none:'+ident)
            db.execute("UPDATE cle_operation SET state='COMMITTED' WHERE id=?",(ident,))
            self.assertEqual(b.usage(db)['charged']['learning']['checks'],2)
        self.assertEqual(self.verify()[1]['reservations'],{})
    def test_unlinked_reservation_and_cross_database_gap_fail_closed(self):
        self.install();ctx=SimpleNamespace(operation='admit',duration_ms=1000)
        with closing(anchor.connect(self.studio)) as db,db:
            db.execute('BEGIN IMMEDIATE');ident=self.operation(db)
        rid,val=self.local_reservation({'checks':1,'milliseconds':1000})
        # Simulate the Core commit with no corresponding host commit.
        with self.assertRaises(SecurityDenied):self.verify()
        with closing(anchor.connect(self.studio)) as db,db:
            db.execute('BEGIN IMMEDIATE');b.recover(db)
            self.assertEqual(db.execute('SELECT state FROM cle_operation').fetchone()[0],'UNCERTAIN')
            self.assertTrue(b.unresolved(db))
        with self.assertRaises(SecurityDenied):self.verify()
    def test_expired_budget_administrative_exception_only(self):
        with closing(anchor.connect(self.studio)) as db,db:
            db.execute('BEGIN IMMEDIATE');info={'limit':self.allocation,'deadline':self.now-1}
            with self.assertRaises(SecurityDenied):p._check_budget(db,info)
            self.assertEqual(p._check_budget(db,info,allow_expired=True),self.envelope)
    def test_baseline_commit_mismatch_rejected(self):
        with closing(sqlite3.connect(self.shadow)) as c,c:
            raw=json.loads(c.execute('SELECT body FROM baseline').fetchone()[0]);raw['commit']='0'*40
            c.execute('UPDATE baseline SET body=?,digest=?',(contract.canonical(raw),contract.digest(raw)))
        with self.assertRaises(SecurityDenied):p._inventory(self.shadow,self.scope)
