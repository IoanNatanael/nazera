"""PREPARED for exact CP04-H + CP04-E01/E02 checkout; NOT RUN detached.
No external inference, personal profile, ACTIVE, native execution or Q2/Q3.
"""
from contextlib import closing
from dataclasses import replace
import json
import os
from pathlib import Path
import secrets
import sqlite3
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from unittest.mock import patch

import autonomous_engine as ae
import cle_budget as b
import cle_shadow_profile as shadow
import execution_authority as authority
import experience_journal as journal
import learning_host as host
from learning_admission_port import AdmissionPort, register_observation, revoke_observation
from learning_core import authorized, policy
from learning_core.authorized import AdmissionContext
from learning_core.contract import canonical
from learning_evidence_adapter import EvidenceRequest,EvidenceRef
from security_control import SecurityDenied,LAUNCH_GATE
from storage_fixtures import isolated_storage


def synthetic_baseline(context):
    allocation={'milliseconds':300000,'checks':30}
    return {'id':context.baseline_id,'environment':'synthetic','commit':shadow.BASELINE_COMMIT,'suite_id':'cp04-real-shadow','suite_digest':'a'*64,'settings_digest':'b'*64,'model_versions':{},'instrument_versions':{},'budget':allocation,'learning_mode':'OFF','metrics':{'correctness':None,'completeness':None,'evidence_quality':None,'by_domain':{},'tokens':0,'cost_micros':0,'duration_ms':0}},allocation


class RealShadowQualification(unittest.TestCase):
    def setUp(self):
        self.assertTrue(callable(getattr(authorized,'require_journal_history',None)), 'Install CP04-E01/E02 first')
        self.root=self.enterContext(shadow.synthetic_profile(resume_token=getattr(self,'resume_token',None)))
        self.enterContext(isolated_storage(self.root))
        self.enterContext(patch.object(ae.tools,'invoke',side_effect=AssertionError('inference forbidden')))
        self.studio=self.root/'studio.sqlite';self.db=self.root/'learning'/'shadow.sqlite'
        self.ctx=AdmissionContext('admit','SHADOW','cp04-synthetic','cp04-budget',str(self.db),5000)
        host.configure_envelope(total=b.vector(actions=50,milliseconds=600000,checks=40),execution=b.vector(actions=12,milliseconds=100000),learning=b.vector(actions=38,milliseconds=500000,checks=40),deadline=time.time()+1800)
    def mission(self,negative=False):
        def decide(m):
            if not m['evidence']:
                return {'kind':'calculate','reason':'synthetic exact calculation','args':{'expression':'17*23','unit':'1'},'evidence':[]},{}
            return {'kind':'finish','reason':'synthetic closure','args':{'claim':'Synthetic result'},'evidence':[m['evidence'][0]['id']]},{}
        mid=ae.create('CP04 synthetic calculation',mode='demo')['id']
        with patch.object(ae,'decide',side_effect=decide):
            if negative:
                # Deliberately wrong reported result at the synthetic producer,
                # BEFORE the real action receipt is committed. Never alter an
                # artifact or receipt after issuance, never patch the oracle.
                with patch.object(ae.tools,'arithmetic',return_value=392):ae.claim(mid);ae.run_loop(mid)
            else:ae.claim(mid);ae.run_loop(mid)
        self.assertEqual(ae.get(mid)['status'],'completed_unreviewed')
        return mid
    def baseline(self):
        return synthetic_baseline(self.ctx)
    def prepare(self,negative=False):
        mid=self.mission(negative);reader=journal.ExperienceReader(self.studio)
        base,allocation=self.baseline();shadow.initialize(self.ctx,base,allocation,time.time()+900)
        ingest=replace(self.ctx,operation='ingest')
        p=AdmissionPort(ingest,None);p.adopt_engine();self.assertGreater(p.run(ingest,request_id='1'*32),0)
        exp=next(e for e in reader.read_after()['experiences'] if e['mission_id']==mid and e['action_kind']=='calculate' and e['output_evidence_id'])
        self.assertEqual(exp['operational_status'], 'succeeded')
        self.assertEqual(exp['epistemic_status'], 'not_assessed')
        req=EvidenceRequest(reader.source_id,mid,exp['experience_id'],exp['revision'],EvidenceRef(exp['output_evidence_id'],1))
        claim={'kind':'exact_arithmetic','op':'mul','a':17,'b':23,'numerator':392 if negative else 391,'denominator':1}
        self.handle=register_observation(self.ctx,req,canonical(claim))
        self.port=AdmissionPort(self.ctx,self.handle);self.engine=self.port.adopt_engine()
        self.claim=claim;return mid
    def application(self):
        spec=policy.reference_spec(self.claim)
        return {'domain':spec[0],'conditions':spec[1],'task':{k:self.claim[k] for k in spec[2]}}
    def verify_receipt(self,ctx,rid,value,**kwargs):
        recovered=self.port.recover_receipt(ctx,rid,**kwargs)
        self.assertTrue(recovered['historical']);self.assertFalse(recovered['authorization'])
        receipt=recovered['receipt'];expected=json.loads(b.canonical(value));self.assertEqual(receipt['core_result']['value'],expected)
        with closing(sqlite3.connect(self.studio)) as db:
            op=db.execute('SELECT state,core_reservation FROM cle_operation WHERE id=?',(receipt['operation'],)).fetchone()
            self.assertEqual(op[0],'COMMITTED')
            self.assertEqual(op[1],receipt['core_reservation'] or 'none:'+receipt['operation'])
        return receipt
    def manifest(self):
        with closing(sqlite3.connect(self.studio)) as db:return json.loads(db.execute('SELECT manifest FROM cle_shadow_profile').fetchone()[0])
    def evidence_id(self):
        with closing(sqlite3.connect(self.db)) as c:
            return c.execute("SELECT id FROM evidence WHERE rev=1 AND json_extract(body,'$.authorized_observation.handle')=?",(self.handle,)).fetchone()[0]
    def test_positive_real_port_and_receipt(self):
        self.prepare()
        with self.assertRaises((PermissionError,SecurityDenied)):self.engine.admit_authorized_observation(self.handle,duration_ms=5000)
        key=self.port.run(self.ctx,request_id='2'*32);self.verify_receipt(self.ctx,'2'*32,key)
        ctx=replace(self.ctx,operation='validate');result=self.port.run(ctx,key=key,request_id='3'*32)
        self.assertEqual(result,'validated');self.verify_receipt(ctx,'3'*32,result,key=key)
        app=replace(self.ctx,operation='applicability',duration_ms=None);conditions=self.application()
        value=self.port.run(app,key=key,application=conditions,request_id='4'*32);self.assertEqual(value,'applicable')
        receipt=self.verify_receipt(app,'4'*32,value,key=key,application=conditions);self.assertFalse(receipt['core_reservation_required']);self.assertEqual(receipt['checks_reserved'],2)
        spent=host.audit_summary()['budget']['charged']['learning']
        with self.assertRaises(SecurityDenied):self.port.run(app,key=key,application=conditions,request_id='4'*32)
        self.assertEqual(host.audit_summary()['budget']['charged']['learning'],spent)
        self.assertEqual(host.status()['mode'],'OFF');self.assertEqual(self.engine.retrieve(conditions,duration_ms=5000),[])
        with self.assertRaises(SecurityDenied):host.shadow()
    def test_negative_real_reference_not_validated(self):
        self.prepare(negative=True);key=self.port.run(self.ctx)
        ctx=replace(self.ctx,operation='validate');value=self.port.run(ctx,key=key,request_id='3'*32)
        self.assertEqual(value,'refuted');self.verify_receipt(ctx,'3'*32,value,key=key)
        app=replace(self.ctx,operation='applicability',duration_ms=None)
        self.assertEqual(self.port.run(app,key=key,application=self.application()),'not_applicable')
    def test_revocation_after_startup_recovery(self):
        self.prepare();key=self.port.run(self.ctx);eid=self.evidence_id()
        ctx=replace(self.ctx,operation='revoke',duration_ms=None);revoke_observation(ctx,self.handle)
        # Real startup-recover entrypoint, fresh port/store objects. Not a new
        # OS process; cross-process restart remains a separate Codex probe.
        authority.startup_recover();p=AdmissionPort(ctx,self.handle);p.adopt_engine();p.run(ctx,key=eid)
        self.assertEqual(self.manifest()['revocations'][self.handle],'PROPAGATED')
        with closing(sqlite3.connect(self.studio)) as db:self.assertEqual(db.execute('SELECT revoked,propagation_pending FROM cle_observation WHERE handle=?',(self.handle,)).fetchone(),(1,0))
        with self.assertRaises(SecurityDenied):self.port.run(replace(self.ctx,operation='validate'),key=key)
    def test_registered_but_never_admitted(self):
        self.prepare();ctx=replace(self.ctx,operation='revoke',duration_ms=None);revoke_observation(ctx,self.handle)
        p=AdmissionPort(ctx,self.handle);p.adopt_engine();self.assertEqual(p.run(ctx),'NO_ADMISSION')
        self.assertEqual(self.manifest()['revocations'][self.handle],'NO_ADMISSION')
        with closing(sqlite3.connect(self.studio)) as db:self.assertEqual(db.execute('SELECT revoked,propagation_pending FROM cle_observation WHERE handle=?',(self.handle,)).fetchone(),(1,0))
    def test_postcore_interruption_blocks_replay_and_keeps_pending(self):
        self.prepare();ctx=replace(self.ctx,operation='revoke',duration_ms=None)
        with patch.object(shadow,'advance',side_effect=RuntimeError('synthetic interruption after Core commit')):
            with self.assertRaises(RuntimeError):self.port.run(self.ctx,request_id='5'*32)
        authority.startup_recover();self.assertTrue(host.audit_summary()['reconciliation_required'])
        with self.assertRaises(SecurityDenied):self.port.run(self.ctx,request_id='5'*32)
        revoke_observation(ctx,self.handle)
        with self.assertRaises(SecurityDenied):AdmissionPort(ctx,self.handle).adopt_engine()
        with closing(sqlite3.connect(self.studio)) as db:self.assertEqual(db.execute('SELECT revoked,propagation_pending FROM cle_observation WHERE handle=?',(self.handle,)).fetchone(),(1,1))
    def test_contention_and_expiry_no_late_effect(self):
        self.prepare();ctx=replace(self.ctx,duration_ms=1000);ready=threading.Event();release=threading.Event()
        def holder():
            with LAUNCH_GATE:ready.set();release.wait(15)
        spent=host.audit_summary()['budget']['charged']['learning'];t=threading.Thread(target=holder);t.start()
        try:
            self.assertTrue(ready.wait(2));start=time.monotonic()
            with self.assertRaises(SecurityDenied):self.port.run(ctx)
            print('CP04 gate wait seconds:',time.monotonic()-start)
        finally:release.set();t.join(16)
        self.assertFalse(t.is_alive())
        self.assertEqual(host.audit_summary()['budget']['charged']['learning'],spent)
        real=self.port._bind_manifest
        def expire(s):
            real(s);time.sleep(max(0,s._lease.deadline_mono-time.monotonic())+.05)
        with patch.object(self.port,'_bind_manifest',side_effect=expire):
            with self.assertRaises(SecurityDenied):self.port.run(ctx)
        with closing(sqlite3.connect(self.db)) as c:self.assertEqual(c.execute("SELECT COUNT(*) FROM evidence WHERE json_type(body,'$.authorized_observation') IS NOT NULL").fetchone()[0],0)
    def test_stop_signal_and_durable_stop_latency(self):
        self.prepare();ready=threading.Event();times={};failures=[]
        from learning_evidence_adapter import AuthorizedEvidenceAdapter
        original=AuthorizedEvidenceAdapter.verify
        def pause(adapter,*a,**kw):
            ready.set();end=time.monotonic()+5
            while not authority.is_stopped() and time.monotonic()<end:time.sleep(.005)
            times['signal_observed']=time.monotonic();return original(adapter,*a,**kw)
        def stopper():
            try:
                if not ready.wait(10):raise RuntimeError('no verification')
                times['request']=time.monotonic();result=authority.emergency_stop();times['persisted_return']=time.monotonic();self.assertTrue(result['persisted'])
            except BaseException as e:failures.append(e)
        t=threading.Thread(target=stopper);t.start()
        try:
            with patch.object(AuthorizedEvidenceAdapter,'verify',pause):
                with self.assertRaises(Exception):self.port.run(self.ctx)
        finally:t.join(30)
        self.assertFalse(t.is_alive());self.assertEqual(failures,[]);self.assertTrue(authority.is_stopped())
        print('CP04 stop latency observations:',{k:v-times['request'] for k,v in times.items() if k!='request'})
        self.assertTrue(host.audit_summary()['reconciliation_required'])
    def test_refuse_standalone_file_and_missing_semantic_contract(self):
        self.mission();base,allocation=self.baseline();self.db.parent.mkdir();self.db.write_bytes(b'not an anchored profile')
        before=self.db.read_bytes()
        with self.assertRaises(SecurityDenied):shadow.initialize(self.ctx,base,allocation,time.time()+900)
        self.assertEqual(self.db.read_bytes(),before)
        with patch.object(authorized,'require_journal_history',None):
            with self.assertRaises(SecurityDenied):shadow.initialize(self.ctx,base,allocation,time.time()+900)
        self.assertEqual(host.status()['mode'],'OFF')


_RESTART_WORKER = """
import json, os, sys
data = json.load(sys.stdin)
if 'root' in data:
    os.environ['RSA_DATA'] = data['root']
sys.path.insert(0, 'tests')
from test_cle_cp04_shadow_local import *
token = data['token']
case = RealShadowQualification()
if 'root' not in data:
    case.resume_token = token
    case.setUp()
    case.prepare()
    key = case.port.run(case.ctx, request_id='2' * 32)
    evidence_id = case.evidence_id()
    ctx = replace(case.ctx, operation='revoke', duration_ms=None)
    revoke_observation(ctx, case.handle)
    print(json.dumps({'pid': os.getpid(), 'root': str(case.root), 'handle': case.handle,
                      'evidence_id': evidence_id, 'key': key}), flush=True)
    # Simulate process exit without the harness deleting its temporary profile.
    # The outer test owns the enclosing temporary directory and cleans it up.
    os._exit(0)

root = Path(data['root'])
ctx = AdmissionContext('revoke', 'SHADOW', 'cp04-synthetic', 'cp04-budget',
                       str(root / 'learning' / 'shadow.sqlite'), None)
with case.assertRaises(SecurityDenied):
    AdmissionPort(ctx, data['handle']).adopt_engine()
with case.assertRaisesRegex(SecurityDenied, 'cle_shadow_resume_denied'):
    with shadow.reauthorize_synthetic_profile(root, ctx, resume_token='0' * 64):
        case.fail('wrong token was accepted')
with shadow.reauthorize_synthetic_profile(root, ctx, resume_token=token):
    authority.startup_recover()
    port = AdmissionPort(ctx, data['handle'])
    port.adopt_engine()
    admit = replace(ctx, operation='admit', duration_ms=5000)
    receipt = port.recover_receipt(admit, '2' * 32)
    case.assertTrue(receipt['historical'])
    case.assertFalse(receipt['authorization'])
    case.assertEqual(receipt['receipt']['core_result']['value'], data['key'])
    case.assertEqual(port.run(ctx, key=data['evidence_id']), 1)
    with closing(sqlite3.connect(root / 'studio.sqlite')) as db:
        row = db.execute('SELECT revoked, propagation_pending FROM cle_observation WHERE handle=?',
                         (data['handle'],)).fetchone()
        case.assertEqual(row, (1, 0))
    with case.assertRaises(SecurityDenied):
        port.run(admit, request_id='2' * 32)
with case.assertRaises(SecurityDenied):
    AdmissionPort(ctx, data['handle']).adopt_engine()
print(json.dumps({'pid': os.getpid(), 'propagated': True}))
"""


class ProcessRestartQualification(unittest.TestCase):
    def test_explicit_reauthorization_in_new_process(self):
        token = secrets.token_hex(32)
        with tempfile.TemporaryDirectory(prefix='nazera-cp04-process-') as td:
            env = dict(os.environ, TEMP=td, TMP=td, TMPDIR=td, RSA_DATA=td, LOCALAPPDATA=td)
            for name in ('GEMINI_API_KEY', 'GOOGLE_API_KEY', 'OPENAI_API_KEY', 'ANTHROPIC_API_KEY'):
                env.pop(name, None)

            def run(payload):
                result = subprocess.run([sys.executable, '-B', '-X', 'utf8', '-c', _RESTART_WORKER],
                                        input=json.dumps(payload), encoding='utf-8',
                                        capture_output=True, timeout=90, env=env)
                self.assertEqual(result.returncode, 0, result.stderr)
                return json.loads(result.stdout)

            prior = run({'token': token})
            later = run({**prior, 'token': token})
            self.assertNotEqual(prior['pid'], later['pid'])
            self.assertTrue(later['propagated'])
