"""CP05 preparatory primitives, not the integrated ACTIVE path.
Uses temporary SQLite fixture tables and the common HostConnection anchor.
"""
from contextlib import contextmanager,closing
import hashlib
import json
from pathlib import Path
import sqlite3
import time
import unittest
from unittest.mock import patch

import cle_active_manifest as active
import cle_budget as b
import security_state as anchor
from security_control import SecurityDenied,POLICY
from learning_core import authorized,contract,budget as cb
from test_cle_host_components import FIXTURE_SCHEMA,SRC

OWNER='operator:cp05-test'
REQUEST='init-cp05-1'

class ManifestComponents(unittest.TestCase):
    def setUp(self):
        self.root=self.enterContext(active.synthetic_profile())
        self.path=self.root/'studio.sqlite'
        self.now=time.time()
        self.core=self.root/'learning'/'active.sqlite'
        self.body={'id':'exp-off-baseline','environment':'synthetic','learning_mode':'OFF'}
        self.allocation=cb.amounts({'milliseconds':20000,'checks':5})
        with self.tx() as db:
            for sql in FIXTURE_SCHEMA.split(';'):
                if sql.strip():db.execute(sql)
            db.execute('INSERT INTO control VALUES(1,?,0)',(POLICY.identity,))
            db.execute('INSERT INTO agent_journal_meta VALUES(1,?,?)',(SRC,'1.0'))
            db.execute('INSERT INTO grants VALUES(?,?,0,?)',(OWNER,POLICY.identity,self.now+100))
            db.execute("INSERT INTO execution_activity VALUES(1,?,'operator')",(OWNER,))
            eid=b.activate(db,total=b.vector(actions=10,checks=5,milliseconds=100000),execution=b.vector(actions=5,milliseconds=50000),learning=b.vector(actions=5,checks=5,milliseconds=50000),deadline=self.now+100)
            env=b.envelope(db)
        self.ident={'experiment_id':'exp-05','candidate_sha':'a'*40,'runtime_digest':'b'*64,'baseline_id':self.body['id'],'baseline_digest':contract.digest(self.body),'nebs_baseline_id':'nebs-off-baseline','nebs_baseline_digest':'c'*64,'profile_id':'exp-05-profile','source_id':SRC,'policy_digest':b.digest(POLICY.identity),'evaluator_digest':'d'*64,'configuration_digest':'e'*64,'budget_id':'exp-05-budget','envelope_id':eid,'envelope_digest':b.digest(list(env)),'authorization_revision':1,'deadline':self.now+80,'allocation':self.allocation,'profile_path_digest':b.digest(str(self.root)),'resume_digest':active.resume_digest('f'*64)}

    @contextmanager
    def tx(self):
        with closing(anchor.connect(self.path)) as db,db:
            db.execute('BEGIN IMMEDIATE');yield db

    def start(self):
        with self.tx() as db:return active.begin_initialization(db,OWNER,REQUEST,self.ident)

    def fresh(self,mode='ACTIVE'):
        self.core.parent.mkdir(exist_ok=True)
        with closing(sqlite3.connect(self.core)) as db,db:
            db.executescript('''PRAGMA user_version=3;
                CREATE TABLE meta(name TEXT PRIMARY KEY,value TEXT);
                CREATE TABLE learning_scope(singleton INTEGER PRIMARY KEY,mode TEXT,baseline_id TEXT);
                CREATE TABLE baseline(id TEXT PRIMARY KEY,body TEXT,digest TEXT,created REAL);
                CREATE TABLE budgets(id TEXT PRIMARY KEY,total TEXT,execution TEXT,learning TEXT,used TEXT,deadline REAL);
                CREATE TABLE reservation(id TEXT PRIMARY KEY);
                CREATE TABLE cursors(source TEXT PRIMARY KEY);
                CREATE TABLE experience(id TEXT PRIMARY KEY,rev INTEGER,body TEXT);
                CREATE TABLE evidence(id TEXT PRIMARY KEY,rev INTEGER,body TEXT);
                CREATE TABLE lesson(id TEXT PRIMARY KEY,rev INTEGER,body TEXT);
                CREATE TABLE lesson_evidence(id TEXT,rev INTEGER,ev_id TEXT,ev_rev INTEGER);
                CREATE TABLE lesson_experience(id TEXT,rev INTEGER,exp_id TEXT,exp_rev INTEGER);
                CREATE TABLE opportunity(id TEXT PRIMARY KEY);
                CREATE TABLE decision(id TEXT PRIMARY KEY);''')
            db.execute("INSERT INTO meta VALUES('format','nazera.learning')")
            db.execute('INSERT INTO learning_scope VALUES(1,?,?)',(mode,self.body['id']))
            db.execute('INSERT INTO baseline VALUES(?,?,?,?)',(self.body['id'],contract.canonical(self.body),contract.digest(self.body),self.now))
            db.execute('INSERT INTO budgets VALUES(?,?,?,?,?,?)',(self.ident['budget_id'],contract.canonical(self.allocation),contract.canonical(cb.amounts({})),contract.canonical(self.allocation),contract.canonical(cb.amounts({})),self.ident['deadline']))

    def seal(self):
        with self.tx() as db:return active.seal_initialization(db,OWNER,REQUEST,self.ident)

    def create(self):
        self.start();self.fresh();return self.seal()

    def test_absence_does_not_change_anchor(self):
        before=anchor.anchor_path(self.path).read_bytes()
        with self.tx() as db:
            with self.assertRaises(SecurityDenied):active.load(db,OWNER,self.ident)
        self.assertEqual(before,anchor.anchor_path(self.path).read_bytes())
        self.assertFalse(self.core.exists())

    def test_new_intent_is_anchored_and_no_replay(self):
        before=anchor.anchor_path(self.path).read_bytes();self.start()
        self.assertNotEqual(before,anchor.anchor_path(self.path).read_bytes())
        with self.tx() as db:
            self.assertEqual(db.execute('SELECT state FROM cle_active_admin').fetchone(),('INTENT',))
            for fn in (lambda:active.begin_initialization(db,OWNER,REQUEST,self.ident),lambda:active.load(db,OWNER,self.ident),lambda:active.historical_receipt(db,REQUEST,'initialize',self.ident)):
                with self.assertRaises(SecurityDenied):fn()

    def test_stranded_intent_quarantine_is_monotonic(self):
        self.start()
        with self.tx() as db:active.quarantine_intent(db,OWNER,REQUEST,'initialize',self.ident)
        with self.tx() as db:
            self.assertEqual(db.execute('SELECT state FROM cle_active_admin').fetchone(),('QUARANTINED',))
            for fn in (lambda:active.begin_initialization(db,OWNER,'new-id',self.ident),lambda:active.load(db,OWNER,self.ident),lambda:active.historical_receipt(db,REQUEST,'initialize',self.ident)):
                with self.assertRaises(SecurityDenied):fn()

    def test_preexisting_store_and_shadow_rejected(self):
        self.fresh('SHADOW')
        with self.assertRaises(SecurityDenied):self.start()
        with self.tx() as db:self.assertFalse(active._tables(db))

    def test_scope_and_history_requirements(self):
        self.start();self.fresh('SHADOW')
        with self.assertRaises(SecurityDenied):self.seal()
        with self.tx() as db:
            self.assertEqual(db.execute('SELECT state FROM cle_active_admin').fetchone(),('INTENT',))

    def test_fresh_seal_and_historical_receipt(self):
        self.start();self.fresh()
        with patch.object(authorized,'require_journal_history',wraps=authorized.require_journal_history) as checker:
            m=self.seal();self.assertEqual(checker.call_count,1)
        with self.tx() as db:
            self.assertEqual(active.load(db,OWNER,self.ident),m)
            receipt=active.historical_receipt(db,REQUEST,'initialize',self.ident)
            self.assertEqual(receipt['result']['manifest_digest'],b.digest(m))
            self.assertEqual(b.usage(db)['charged']['learning']['actions'],0)
        with self.assertRaises(SecurityDenied):self.seal()

    def test_seal_requires_previously_committed_intent(self):
        with self.tx() as db:
            active.begin_initialization(db,OWNER,REQUEST,self.ident);self.fresh()
            with self.assertRaisesRegex(SecurityDenied,'durable_intent'):active.seal_initialization(db,OWNER,REQUEST,self.ident)

    def test_missing_history_helper_has_no_fallback(self):
        self.start();self.fresh()
        with patch.object(authorized,'require_journal_history',None):
            with self.assertRaises(SecurityDenied):self.seal()
        with self.tx() as db:self.assertEqual(db.execute('SELECT state FROM cle_active_admin').fetchone(),('INTENT',))

    def test_nonempty_core_refused(self):
        self.start();self.fresh()
        with closing(sqlite3.connect(self.core)) as db,db:db.execute("INSERT INTO opportunity VALUES('fixture')")
        with self.assertRaises(SecurityDenied):self.seal()

    def test_exact_identity_reopen_and_receipt(self):
        self.create()
        with self.tx() as db:
            for key,value in [('candidate_sha','0'*40),('runtime_digest','0'*64),('evaluator_digest','0'*64),('configuration_digest','0'*64),('nebs_baseline_id','other-nebs'),('authorization_revision',2),('resume_digest','0'*64)]:
                changed={**self.ident,key:value}
                with self.assertRaises(SecurityDenied):active.load(db,OWNER,changed)
                with self.assertRaises(SecurityDenied):active.historical_receipt(db,REQUEST,'initialize',changed)

    def test_expired_budget_and_wrong_operator(self):
        with self.tx() as db:
            for ident in ({**self.ident,'deadline':self.now-1},{**self.ident,'allocation':{**self.allocation,'checks':6}},{**self.ident,'policy_digest':'0'*64}):
                with self.assertRaises(SecurityDenied):active.begin_initialization(db,OWNER,REQUEST,ident)
            with self.assertRaises(SecurityDenied):active.begin_initialization(db,'other',REQUEST,self.ident)

    def test_anchor_tamper_admin(self):
        self.start()
        with closing(sqlite3.connect(self.path)) as db,db:db.execute("UPDATE cle_active_admin SET state='QUARANTINED'")
        with self.assertRaises(SecurityDenied):anchor.connect(self.path)

    def test_anchor_missing_one_table(self):
        self.start()
        with closing(sqlite3.connect(self.path)) as db,db:db.execute('DROP TABLE cle_active_profile')
        with self.assertRaises(SecurityDenied):anchor.connect(self.path)

    def test_changed_core_file_refused(self):
        self.create()
        with closing(sqlite3.connect(self.core)) as db,db:db.execute("INSERT INTO opportunity VALUES('new')")
        with self.tx() as db:
            with self.assertRaises(SecurityDenied):active.load(db,OWNER,self.ident)

    def test_plain_connection_not_authority(self):
        with closing(sqlite3.connect(self.path)) as db:
            db.execute('BEGIN IMMEDIATE')
            with self.assertRaises(SecurityDenied):active.begin_initialization(db,OWNER,REQUEST,self.ident)

    def test_journal_prefix_checked_on_reopen(self):
        with self.tx() as db:db.execute("INSERT INTO agent_events VALUES(1,'synthetic',1.0,'fixture','{}')")
        self.create()
        with closing(sqlite3.connect(self.path)) as db,db:db.execute("UPDATE agent_events SET payload='changed'")
        with self.tx() as db:
            with self.assertRaises(SecurityDenied):active.load(db,OWNER,self.ident)

    def test_stop_blocks_reopen_but_not_historical_receipt(self):
        self.create()
        with self.tx() as db:db.execute('UPDATE control SET stopped=1')
        with self.tx() as db:
            with self.assertRaises(SecurityDenied):active.load(db,OWNER,self.ident)
            self.assertEqual(active.historical_receipt(db,REQUEST,'initialize',self.ident)['request_id'],REQUEST)

    def test_shadow_coexistence_denied_on_load(self):
        self.create();(self.core.parent/'shadow.sqlite').write_bytes(b'fixture')
        with self.tx() as db:
            with self.assertRaises(SecurityDenied):active.load(db,OWNER,self.ident)

    def test_manifest_table_mutation_detected(self):
        self.create()
        with closing(sqlite3.connect(self.path)) as db,db:db.execute("UPDATE cle_active_profile SET manifest='{}'")
        with self.assertRaises(SecurityDenied):anchor.connect(self.path)

    def test_legitimate_equal_baseline_identifiers(self):
        self.ident['nebs_baseline_id']=self.ident['baseline_id']
        self.ident['nebs_baseline_digest']=self.ident['baseline_digest']
        m=self.create()
        self.assertEqual(m['identity']['baseline_id'],m['identity']['nebs_baseline_id'])
        with self.tx() as db:
            self.assertEqual(active.load(db,OWNER,self.ident),m)
            with self.assertRaises(SecurityDenied):
                active.load(db,OWNER,{**self.ident,'nebs_baseline_digest':'0'*64})

    def test_empty_learning_directory_allowed(self):
        self.core.parent.mkdir()
        self.assertEqual(self.create()['scope'],'ACTIVE')

    def test_existing_sidecar_refused(self):
        self.core.parent.mkdir()
        sidecar=self.core.parent/'active.sqlite-wal'
        sidecar.write_bytes(b'prior')
        with self.assertRaises(SecurityDenied):self.start()
        self.assertEqual(sidecar.read_bytes(),b'prior')
        with self.tx() as db:self.assertFalse(active._tables(db))

    def test_existing_unregistered_active_database_refused(self):
        self.fresh()
        before=self.core.read_bytes()
        with self.assertRaises(SecurityDenied):self.start()
        self.assertEqual(self.core.read_bytes(),before)
        with self.tx() as db:self.assertFalse(active._tables(db))

    def test_existing_learning_symlink_refused(self):
        target=self.root/'empty-target';target.mkdir()
        try:self.core.parent.symlink_to(target,target_is_directory=True)
        except (OSError,NotImplementedError):self.skipTest('symlink unavailable')
        with self.assertRaises(SecurityDenied):self.start()
        self.assertFalse(any(target.iterdir()))

    def runtime_fixture(self):
        root=self.root/'checkout';root.mkdir()
        (root/'learning_core').mkdir()
        files={'host.py':b'# synthetic host\n','learning_core/evaluator.py':b'# synthetic evaluator\n'}
        for name,content in files.items():(root/name).write_bytes(content)
        config={'mode':'ACTIVE','providers':[],'limit':1}
        pins={'candidate_sha':'a'*40,'files':{name:hashlib.sha256(content).hexdigest() for name,content in files.items()},'evaluator_paths':['learning_core/evaluator.py'],'configuration_digest':b.digest(config)}
        return root,pins,config

    def test_runtime_source_measurement_and_manifest_binding(self):
        root,pins,config=self.runtime_fixture()
        measured=active.measure_runtime_inputs(root,approved_pins=pins,configuration=config)
        self.ident.update(measured)
        self.assertEqual(active.verify_runtime_inputs(self.ident,root,approved_pins=pins,configuration=config),measured)
        self.create()
        with self.tx() as db:self.assertEqual(active.load(db,OWNER,self.ident)['identity']['runtime_digest'],measured['runtime_digest'])
        for key in ('candidate_sha','runtime_digest','configuration_digest','evaluator_digest'):
            with self.assertRaises(SecurityDenied):active.verify_runtime_inputs({**self.ident,key:'0'*len(self.ident[key])},root,approved_pins=pins,configuration=config)

    def test_runtime_pin_mutation_and_missing_file(self):
        root,pins,config=self.runtime_fixture()
        path=root/'host.py';path.write_bytes(path.read_bytes().replace(b'host',b'HOST'))
        with self.assertRaisesRegex(SecurityDenied,'pin_mismatch'):active.measure_runtime_inputs(root,approved_pins=pins,configuration=config)
        path.unlink()
        with self.assertRaises(SecurityDenied):active.measure_runtime_inputs(root,approved_pins=pins,configuration=config)

    def test_runtime_configuration_mismatch(self):
        root,pins,config=self.runtime_fixture()
        with self.assertRaisesRegex(SecurityDenied,'configuration_changed'):
            active.measure_runtime_inputs(root,approved_pins=pins,configuration={**config,'limit':2})

    def test_runtime_pin_invalid_evaluator_and_path(self):
        root,pins,config=self.runtime_fixture()
        for malformed in ({**pins,'evaluator_paths':['missing.py']},{**pins,'evaluator_paths':[]},{**pins,'files':{**pins['files'],'../outside.py':'a'*64}},{**pins,'files':{**pins['files'],'HOST.PY':'b'*64}}):
            with self.assertRaises(SecurityDenied):active.measure_runtime_inputs(root,approved_pins=malformed,configuration=config)

    def test_runtime_environment_change_detected(self):
        root,pins,config=self.runtime_fixture();self.ident.update(active.measure_runtime_inputs(root,approved_pins=pins,configuration=config))
        with patch.object(active.sqlite3,'sqlite_version','0.0.0'):
            with self.assertRaisesRegex(SecurityDenied,'runtime_identity_changed'):active.verify_runtime_inputs(self.ident,root,approved_pins=pins,configuration=config)

    def test_runtime_symlink_refused(self):
        root,pins,config=self.runtime_fixture();path=root/'host.py';data=path.read_bytes();path.unlink();target=self.root/'other.py';target.write_bytes(data)
        try:path.symlink_to(target)
        except (OSError,NotImplementedError):self.skipTest('symlink unavailable')
        with self.assertRaises(SecurityDenied):active.measure_runtime_inputs(root,approved_pins=pins,configuration=config)

    def test_pending_intent_inspection_and_quarantine(self):
        binding=self.start()
        with self.tx() as db:
            self.assertEqual(active.pending_administration(db,OWNER),({'request_id':REQUEST,'kind':'initialize','binding':binding,'state':'INTENT'},))
        with self.tx() as db:
            with self.assertRaises(SecurityDenied):active.quarantine_intent(db,OWNER,REQUEST,'initialize',{**self.ident,'profile_id':'other'})
            active.quarantine_intent(db,OWNER,REQUEST,'initialize',self.ident)
        with self.tx() as db:
            self.assertEqual(active.pending_administration(db,OWNER)[0]['state'],'QUARANTINED')
            with self.assertRaises(SecurityDenied):active.historical_receipt(db,REQUEST,'initialize',self.ident)

    def test_uncommitted_admin_not_recoverable(self):
        with self.tx() as db:
            active.begin_initialization(db,OWNER,REQUEST,self.ident)
            with self.assertRaisesRegex(SecurityDenied,'durable_intent'):active.pending_administration(db,OWNER)
            with self.assertRaisesRegex(SecurityDenied,'durable_intent'):active.quarantine_intent(db,OWNER,REQUEST,'initialize',self.ident)
        with self.tx() as db:self.assertEqual(active.pending_administration(db,OWNER)[0]['state'],'INTENT')

    def test_admin_inspection_after_learning_deadline(self):
        self.start()
        with patch.object(active.time,'time',return_value=self.ident['deadline']+1):
            with self.tx() as db:
                self.assertEqual(active.pending_administration(db,OWNER)[0]['state'],'INTENT')
                active.quarantine_intent(db,OWNER,REQUEST,'initialize',self.ident)
        with self.tx() as db:self.assertEqual(active.pending_administration(db,OWNER)[0]['state'],'QUARANTINED')

    def test_receipt_not_recoverable_before_commit(self):
        self.start();self.fresh()
        with self.tx() as db:
            active.seal_initialization(db,OWNER,REQUEST,self.ident)
            with self.assertRaisesRegex(SecurityDenied,'durable_intent'):
                active.historical_receipt(db,REQUEST,'initialize',self.ident)
        with self.tx() as db:self.assertEqual(active.historical_receipt(db,REQUEST,'initialize',self.ident)['request_id'],REQUEST)

    def test_candidate_and_baseline_ids_can_all_coincide(self):
        shared=self.ident['candidate_sha'];self.body['id']=shared
        self.ident.update(baseline_id=shared,nebs_baseline_id=shared,baseline_digest=contract.digest(self.body),nebs_baseline_digest=contract.digest(self.body))
        m=self.create();self.assertEqual({m['identity'][k] for k in ('candidate_sha','baseline_id','nebs_baseline_id')},{shared})
