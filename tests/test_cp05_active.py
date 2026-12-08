"""Integrated qualification for the combined checkout with explicit pins.
No external inference or product activation. Never use a personal profile.
NAZERA_CP05_QUALIFICATION_PINS points to a separately approved JSON pin file.
"""
from contextlib import closing
from dataclasses import asdict,replace
import json, os, sqlite3, time, unittest, threading, uuid, subprocess, sys, tempfile
from pathlib import Path
from unittest.mock import patch
import autonomous_engine as ae
import cle_active_manifest as manifest
import cle_active_profile as active
import cle_budget as b
import execution_authority as authority
import experience_journal as journal
import learning_host as host
from learning_admission_port import AdmissionPort, register_observation, revoke_observation
from learning_core import exact_use as X, contract, budget as cb
from learning_core.authorized import AdmissionContext
from learning_evidence_adapter import EvidenceRequest,EvidenceRef
from security_control import SecurityDenied,LAUNCH_GATE,POLICY
from storage_fixtures import isolated_storage

def rid():return uuid.uuid4().hex

def configuration():
    good=X.ApplicationContext('mathematics',contract.canonical({'kind':'exact_arithmetic','op':'mul','a':17,'b':23}),contract.canonical({'arithmetic':'exact_rational'}))
    wrong=replace(good,task_json=contract.canonical({'kind':'exact_arithmetic','op':'mul','a':23,'b':17}))
    missing=replace(good,conditions_json='{}')
    return {'consumer_missions':{k:{'application':asdict(v),'consumer':'rational_plus_one/1.0'} for k,v in [('compatible',good),('incompatible',wrong),('unknown',missing)]}}

class ActiveQualification(unittest.TestCase):
    def setUp(self):
        self.checkout=Path(host.__file__).resolve().parent
        pin_path=os.environ.get('NAZERA_CP05_QUALIFICATION_PINS')
        if not pin_path:self.skipTest('explicit independently approved pins required')
        self.pins=json.loads(Path(pin_path).read_text());self.config=configuration()
        supplied=os.environ.get('NAZERA_CP05_RESTART_FIXTURE_ROOT')
        if supplied:
            # Parent test allocated an empty synthetic temporary root. It never
            # opens storage. Only the creation child owns this root.
            self.root=Path(supplied)
            if self.root.parent!=Path(__import__('tempfile').gettempdir()).resolve() or not self.root.name.startswith(manifest._PREFIX) or any(self.root.iterdir()):raise AssertionError('not fresh synthetic restart fixture')
            mark=manifest._HARNESS.set(self.root);self.addCleanup(manifest._HARNESS.reset,mark)
        else:self.root=self.enterContext(manifest.synthetic_profile())
        self.enterContext(isolated_storage(self.root))
        self.enterContext(patch.object(ae.tools,'invoke',side_effect=AssertionError('inference forbidden')))
        self.studio=self.root/'studio.sqlite';self.core=self.root/'learning'/'active.sqlite'
        self.ctx=AdmissionContext('admit','ACTIVE','cp05-off','cp05-budget',str(self.core),5000)
        self.resume_token='1'*64
    def sql(self,path,query,params=()):
        with closing(sqlite3.connect(path)) as c:return c.execute(query,params).fetchall()
    def mission(self,negative=False):
        def decide(m):
            if not m['evidence']:
                return {'kind':'calculate','reason':'synthetic exact calculation','args':{'expression':'17*23','unit':'1'},'evidence':[]},{}
            return {'kind':'finish','reason':'synthetic closure','args':{'claim':'Synthetic result'},'evidence':[m['evidence'][0]['id']]},{}
        mid=ae.create('CP05 synthetic calculation',mode='demo')['id']
        with patch.object(ae,'decide',side_effect=decide):
            if negative:
                with patch.object(ae.tools,'arithmetic',return_value=392):ae.claim(mid);ae.run_loop(mid)
            else:ae.claim(mid);ae.run_loop(mid)
        self.assertEqual(ae.get(mid)['status'],'completed_unreviewed');return mid
    def setup_profile(self,negative=False,checks=40,*,initialize=True):
        host.configure_envelope(total=b.vector(actions=70,milliseconds=900000,checks=checks),execution=b.vector(actions=20,milliseconds=200000),learning=b.vector(actions=50,milliseconds=700000,checks=checks),deadline=time.time()+1800)
        mid=self.mission(negative);reader=journal.ExperienceReader(self.studio)
        allocation=cb.amounts({'milliseconds':300000,'checks':checks})
        self.base={'id':self.ctx.baseline_id,'environment':'synthetic','commit':'8002d8f336132e177186b11fb781602f0957c020','suite_id':'cp05-active','suite_digest':'a'*64,'settings_digest':'b'*64,'model_versions':{},'instrument_versions':{},'budget':allocation,'learning_mode':'OFF','metrics':{'correctness':None,'completeness':None,'evidence_quality':None,'by_domain':{},'tokens':0,'cost_micros':0,'duration_ms':0}}
        with closing(sqlite3.connect(self.studio)) as db:env=b.envelope(db)
        self.ident={**manifest.measure_runtime_inputs(self.checkout,approved_pins=self.pins,configuration=self.config),'experiment_id':'cp05-real-harness','baseline_id':self.base['id'],'baseline_digest':contract.digest(self.base),'nebs_baseline_id':'nebs-off-reference','nebs_baseline_digest':'c'*64,'profile_id':'cp05-profile','source_id':reader.source_id,'policy_digest':b.digest(POLICY.identity),'budget_id':self.ctx.budget_id,'envelope_id':env[0],'envelope_digest':b.digest(list(env)),'authorization_revision':1,'deadline':time.time()+900,'allocation':allocation,'profile_path_digest':b.digest(str(self.root)),'resume_digest':manifest.resume_digest(self.resume_token)}
        self.enterContext(active.bind_experiment(self.ident,checkout=self.checkout,approved_pins=self.pins,configuration=self.config))
        if not initialize:return
        self.init_id=rid();active.initialize(self.base,request_id=self.init_id)
        self.assertEqual(self.sql(self.core,'SELECT mode,baseline_id FROM learning_scope'),[('ACTIVE',self.base['id'])])
        ingest=replace(self.ctx,operation='ingest');p=AdmissionPort(ingest,None);p.adopt_engine();self.assertGreater(p.run(ingest,request_id=rid()),0)
        exp=next(e for e in reader.read_after()['experiences'] if e['mission_id']==mid and e['action_kind']=='calculate' and e['output_evidence_id'])
        req=EvidenceRequest(reader.source_id,mid,exp['experience_id'],exp['revision'],EvidenceRef(exp['output_evidence_id'],1))
        claim={'kind':'exact_arithmetic','op':'mul','a':17,'b':23,'numerator':392 if negative else 391,'denominator':1}
        self.handle=register_observation(self.ctx,req,contract.canonical(claim),request_id=rid());self.port=AdmissionPort(self.ctx,self.handle);self.port.adopt_engine()
    def prepare(self,negative=False,checks=40,*,validate=True):
        self.setup_profile(negative,checks);self.key=self.port.run(self.ctx,request_id=rid());self.assertEqual(len(self.key),2)
        if validate:self.assertEqual(self.port.run(replace(self.ctx,operation='validate'),key=self.key,request_id=rid()),'refuted' if negative else 'validated')
    def retrieve(self,mission='compatible',*,request_id=None):
        app=X.ApplicationContext(**self.config['consumer_missions'][mission]['application'])
        req=X.ExactUseRequest(self.handle,X.LessonKey(*self.key),app)
        ctx=replace(self.ctx,operation='retrieve',limit=1);r=request_id or rid()
        result=self.port.run_exact(ctx,req,request_id=r,mission_id=mission)
        return X.ExactUseContext(ctx,req),r,result
    def consume(self,exact,r,*,request_id=None,mission='compatible'):
        ctx=replace(exact.admission,operation='consume_recheck');cid=request_id or rid()
        return self.port.run_exact(ctx,exact.request,request_id=cid,mission_id=mission,retrieval_context=exact,retrieval_request_id=r)
    def revoke(self):
        ctx=replace(self.ctx,operation='revoke',duration_ms=None);revoke_observation(ctx,self.handle,request_id=rid());return ctx
    def test_HT01_fresh_profile(self):
        self.setup_profile();self.assertEqual(host.status()['mode'],'OFF');self.assertEqual(self.sql(self.core,'PRAGMA user_version'),[(3,)])
    def test_HT02_no_standalone_adoption(self):
        self.setup_profile(initialize=False);self.core.parent.mkdir();self.core.write_bytes(b'not a registered store');before=self.core.read_bytes()
        with self.assertRaises(SecurityDenied):active.initialize(self.base,request_id=rid())
        self.assertEqual(self.core.read_bytes(),before)
    def test_HT03_no_shadow_transfer(self):
        self.setup_profile(initialize=False);self.core.parent.mkdir();shadow=self.core.with_name('shadow.sqlite');shadow.write_bytes(b'fixture shadow marker')
        with self.assertRaises(SecurityDenied):active.initialize(self.base,request_id=rid())
        self.assertFalse(self.core.exists());self.assertEqual(shadow.read_bytes(),b'fixture shadow marker')
    def test_HT04_real_negative_gate(self):
        self.prepare(negative=True);_,_,v=self.retrieve();self.assertNotEqual(v['exact_result']['status'],'ELIGIBLE');self.assertIsNone(v['exact_result']['data'])
    def test_HT05_actual_consume(self):
        self.prepare();ctx,r,v=self.retrieve();self.assertEqual(v['exact_result']['status'],'ELIGIBLE');self.assertIsNone(v['consumption']);spent=host.audit_summary()['budget']['charged']
        cid=rid();out=self.consume(ctx,r,request_id=cid);self.assertEqual(out['consumption']['state'],'CONSUMED');self.assertEqual(out['consumption']['result']['output'],{'numerator':392,'denominator':1,'unit':'scalar'})
        now=host.audit_summary()['budget']['charged'];self.assertEqual(now['learning']['checks']-spent['learning']['checks'],2);self.assertEqual(now['execution']['actions']-spent['execution']['actions'],1)
        rec=self.port.recover_exact_receipt(replace(ctx.admission,operation='consume_recheck'),ctx.request,request_id=cid,mission_id='compatible',retrieval_context=ctx,retrieval_request_id=r);self.assertFalse(rec['authorization']);self.assertEqual(rec['receipt']['core_result']['consumption'],out['consumption'])
    def test_HT06_incompatible_and_unknown(self):
        self.prepare()
        for mission in ('incompatible','unknown'):
            _,_,out=self.retrieve(mission);self.assertNotEqual(out['exact_result']['status'],'ELIGIBLE');self.assertIsNone(out['exact_result']['data']);self.assertIsNone(out['consumption'])
    def test_HT07_revoke_between(self):
        self.prepare();ctx,r,_=self.retrieve();self.revoke()
        with self.assertRaises(SecurityDenied):self.consume(ctx,r)
    def test_HT08_exhausted_global_checks(self):
        self.prepare(checks=5);ctx,r,_=self.retrieve();before=host.audit_summary()['budget']['charged']['learning']
        with self.assertRaises(Exception):self.consume(ctx,r)
        self.assertEqual(host.audit_summary()['budget']['charged']['learning'],before);self.revoke()
    def test_HT09_reservation_mismatch(self):
        self.prepare();before=self.sql(self.studio,"SELECT COUNT(*) FROM cle_operation WHERE state='COMMITTED'")
        expected=active.expected_reservation
        with patch.object(active,'expected_reservation',side_effect=lambda ctx: (expected(ctx)[0],'wrong-purpose')):
            with self.assertRaises(SecurityDenied):self.retrieve()
        self.assertEqual(self.sql(self.studio,"SELECT COUNT(*) FROM cle_operation WHERE state='COMMITTED'"),before)
    def test_HT10_historical_no_replay(self):
        self.prepare();ctx,r,_=self.retrieve();spent=host.audit_summary()['budget']['charged']['learning']
        with self.assertRaises(SecurityDenied):self.retrieve(request_id=r)
        result=self.port.recover_exact_receipt(ctx.admission,ctx.request,request_id=r,mission_id='compatible');self.assertTrue(result['historical']);self.assertFalse(result['authorization']);self.assertEqual(host.audit_summary()['budget']['charged']['learning'],spent)
    def _restart_probe(self,wrong=False):
        # Never pass the profile owned by this test to another process. A
        # separate fresh root is allocated solely for two sequential children.
        with __import__('tempfile').TemporaryDirectory(prefix=manifest._PREFIX) as temporary:
            root=Path(temporary).resolve()
            env={**os.environ,'NAZERA_CP05_RESTART_FIXTURE_ROOT':str(root),
                 'PYTHONPATH':os.pathsep.join(map(str,(self.checkout,self.checkout/'tests')))}
            command=[sys.executable,str(Path(__file__).resolve())]
            made=subprocess.run(command+['--restart-create'],env=env,capture_output=True,text=True,timeout=120)
            self.assertEqual(made.returncode,0,made.stderr);data=json.loads(made.stdout.splitlines()[-1])
            recovered=subprocess.run(command+['--restart-check'],input=json.dumps({**data,'wrong':wrong}),env=env,capture_output=True,text=True,timeout=120)
            self.assertEqual(recovered.returncode,0,recovered.stderr);self.assertEqual(json.loads(recovered.stdout.splitlines()[-1])['result'],'DENIED' if wrong else 'HISTORICAL_ONLY')
    def test_HT11_restart(self):self._restart_probe()
    def test_HT12_wrong_restart_token(self):self._restart_probe(wrong=True)
    def test_HT13_split_commit(self):
        self.prepare();r=rid()
        with patch.object(active,'advance',side_effect=RuntimeError('controlled split commit')):
            with self.assertRaises(RuntimeError):self.retrieve(request_id=r)
        self.assertTrue(host.audit_summary()['reconciliation_required'])
        self.assertEqual(self.sql(self.studio,
            'SELECT o.state FROM cle_operation o JOIN cle_request q ON o.id=q.operation_id WHERE q.request_id=?',
            (r,)),[('UNCERTAIN',)])
        with self.assertRaises(SecurityDenied):self.retrieve(request_id=r)
    def test_HT14_revoked_dependency(self):
        self.prepare();ctx,r,_=self.retrieve();cid=rid();self.consume(ctx,r,request_id=cid);rev=self.revoke()
        recovered=self.port.recover_exact_receipt(replace(ctx.admission,operation='consume_recheck'),ctx.request,request_id=cid,mission_id='compatible',retrieval_context=ctx,retrieval_request_id=r)
        self.assertEqual(recovered['dependency_status'],'REEVALUATION_REQUIRED');self.assertFalse(recovered['authorization'])
        eid=self.sql(self.core,"SELECT id FROM evidence WHERE rev=1 AND json_extract(body,'$.authorized_observation.handle')=?",(self.handle,))[0][0]
        p=AdmissionPort(rev,self.handle);p.adopt_engine();p.run(rev,key=eid,request_id=rid())
        self.assertEqual(self.sql(self.studio,'SELECT revoked,propagation_pending FROM cle_observation WHERE handle=?',(self.handle,)),[(1,0)])
    def test_HT15_contended_gate(self):
        self.prepare();ready=threading.Event();release=threading.Event()
        def holder():
            with LAUNCH_GATE:ready.set();release.wait(15)
        t=threading.Thread(target=holder);t.start()
        try:
            self.assertTrue(ready.wait(2));start=time.monotonic()
            with self.assertRaises(SecurityDenied):self.retrieve()
            print('CP05 contention denial seconds:',time.monotonic()-start)
        finally:release.set();t.join(16)
        self.assertFalse(t.is_alive())
    def test_HT16_product_off(self):
        self.prepare();ctx,r,_=self.retrieve();self.consume(ctx,r);self.assertEqual(host.status()['mode'],'OFF')
        with self.assertRaises(SecurityDenied):host.shadow()

    def test_HT17_T20_functional_core_path(self):
        import cle_exact_host
        with tempfile.TemporaryDirectory(prefix='nazera-cp05-off-') as td, isolated_storage(td):
            mid = self.mission()
            reader = journal.ExperienceReader(Path(td) / 'studio.sqlite')
            calculation = next(e for e in reader.read_after()['experiences']
                               if e['mission_id'] == mid and e['action_kind'] == 'calculate'
                               and e['output_evidence_id'])
            self.assertEqual(calculation['operational_status'], 'succeeded')
            self.assertEqual(calculation['result_summary']['value'], 391)
            self.assertEqual(host.status()['mode'], 'OFF')
            self.assertFalse((Path(td) / 'learning').exists())
        self.prepare();before=manifest.measure_runtime_inputs(self.checkout,approved_pins=self.pins,configuration=self.config)
        with patch.object(cle_exact_host, 'deterministic_consumer', wraps=cle_exact_host.deterministic_consumer) as consumer:
            ctx,r,selected=self.retrieve()
            consumer.assert_not_called()
            self.assertEqual(selected['exact_result']['data']['claim']['numerator'], 391)
            out=self.consume(ctx,r)
            self.assertEqual(out['consumption']['result']['output']['numerator'],392)
            for mission in ('incompatible','unknown'):
                _,_,x=self.retrieve(mission);self.assertIsNone(x['exact_result']['data']);self.assertIsNone(x['consumption'])
            self.revoke()
            with self.assertRaises(SecurityDenied):self.consume(ctx,r)
            consumer.assert_called_once()
        self.assertEqual(before,manifest.measure_runtime_inputs(self.checkout,approved_pins=self.pins,configuration=self.config));self.assertEqual(host.status()['mode'],'OFF')
    def test_HT18_ST33_functional_core_path(self):
        self.prepare();ctx,r,v=self.retrieve();self.assertEqual(v['exact_result']['data']['trust'],X.TRUST)
        cid=rid();out=self.consume(ctx,r,request_id=cid);self.assertEqual(out['exact_result']['data_digest'],out['consumption']['result']['payload_digest'])
        with closing(sqlite3.connect(self.studio)) as db:
            checks = {'authorized_admission': 1, 'validate': 2, 'authorized_retrieve': 2,
                      'authorized_consume_recheck': 2}
            execution = out['consumption']['execution_id']
            for purpose, expected in checks.items():
                [(local_id, amounts)] = self.sql(self.core, 'SELECT id,amounts FROM reservation WHERE purpose=?', (purpose,))
                [(global_id, domain, charged, receipt)] = db.execute(
                    'SELECT c.id,c.domain,c.amounts,q.result_json FROM cle_charge c '
                    'JOIN cle_operation o ON c.id=o.id JOIN cle_request q ON q.operation_id=o.id '
                    'WHERE o.core_reservation=? AND o.state=?', (local_id, 'COMMITTED')).fetchall()
                self.assertNotEqual(global_id, execution)
                self.assertEqual(domain, 'learning')
                self.assertEqual((json.loads(amounts)['checks'], json.loads(charged)['checks']), (expected, expected))
                recorded = json.loads(receipt)
                self.assertEqual((recorded['checks_reserved'], recorded['checks_attempted']), (expected, expected))
            self.assertEqual(host.audit_summary()['budget']['charged']['learning']['checks'], 7)
            self.assertEqual(db.execute('SELECT state FROM executions WHERE id=?',(execution,)).fetchone(),('succeeded',))
            domain, amounts = db.execute('SELECT domain,amounts FROM cle_charge WHERE id=?', (execution,)).fetchone()
            self.assertEqual((domain, json.loads(amounts)['actions'], json.loads(amounts)['checks']), ('execution', 1, 0))
        self.revoke()
        with self.assertRaises(SecurityDenied):self.consume(ctx,r)
        self.assertEqual(host.status()['mode'],'OFF')

def restart_create():
    t=ActiveQualification();t.setUp()
    try:
        t.prepare();ctx,r,_=t.retrieve()
        consumed_id=rid()
        result=t.consume(ctx,r,request_id=consumed_id)
        t.assertEqual(result['consumption']['state'],'CONSUMED')
        t.revoke()
        data={'identity':t.ident,'request_id':r,'context':ctx.as_record(),'token':t.resume_token,
              'consumed_id':consumed_id,'consumption':result['consumption']}
        print(json.dumps(data))
    finally:t.doCleanups()

def restart_check():
    data=json.load(sys.stdin);root=Path(os.environ['NAZERA_CP05_RESTART_FIXTURE_ROOT']);config=configuration();checkout=Path(host.__file__).resolve().parent;pins=json.loads(Path(os.environ['NAZERA_CP05_QUALIFICATION_PINS']).read_text())
    raw=data['context'];ctx=AdmissionContext(**raw['admission']);request=raw['request'];req=X.ExactUseRequest(request['handle'],X.LessonKey(**request['lesson']),X.ApplicationContext(**request['application']))
    with isolated_storage(root):
        authority.startup_recover()
        try:
            with active.reauthorize(root,data['identity'],resume_token=('0'*64 if data['wrong'] else data['token']),checkout=checkout,approved_pins=pins,configuration=config):
                if data['wrong']:raise AssertionError('invalid token accepted')
                p=AdmissionPort(ctx,req.handle);p.adopt_engine();rec=p.recover_exact_receipt(ctx,req,request_id=data['request_id'],mission_id='compatible');assert rec['historical'] and not rec['authorization']
                original=X.ExactUseContext(ctx,req)
                consume=replace(ctx,operation='consume_recheck')
                binding={'mission_id':'compatible','retrieval_context':original,'retrieval_request_id':data['request_id']}
                rec=p.recover_exact_receipt(consume,req,request_id=data['consumed_id'],**binding)
                assert rec['historical'] and not rec['authorization']
                assert rec['dependency_status']=='REEVALUATION_REQUIRED'
                assert rec['receipt']['core_result']['consumption']==data['consumption']
                with closing(sqlite3.connect(root/'studio.sqlite')) as db:
                    assert db.execute('SELECT revoked FROM cle_observation WHERE handle=?',(req.handle,)).fetchone()==(1,)
                try:p.run_exact(consume,req,request_id=rid(),**binding)
                except SecurityDenied:pass
                else:raise AssertionError('reuse after persistent revocation was accepted')
                print(json.dumps({'result':'HISTORICAL_ONLY'}))
        except SecurityDenied:
            if not data['wrong']:raise
            print(json.dumps({'result':'DENIED'}))

if __name__=='__main__':
    if sys.argv[1:]==['--restart-create']:restart_create()
    elif sys.argv[1:]==['--restart-check']:restart_check()
    else:unittest.main(verbosity=2)
