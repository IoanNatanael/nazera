"""CLE-I3-BOUNDARY-01: actual reader, adapter, Core gate and SQLite 3.

The host authority is explicitly synthetic. No runtime, real profile, model,
network, Docker, native process or new ACTIVE experiment is used here.
"""
from contextlib import contextmanager, closing
from dataclasses import replace
from pathlib import Path
import json
import sqlite3
import tempfile
import threading
import time
import unittest
from unittest import mock
from concurrent.futures import ThreadPoolExecutor

import test_learning_evidence_adapter as prior
import experience_journal as journal
from learning_core import LearningEngine, LearningStore, Mode, budget, policy
from learning_core.contract import canonical, digest, ContractError, Page
from learning_core.authorized import AdmissionGrant, AdmissionContext
from learning_evidence_adapter import AuthorityDecision, AuthorizedEvidenceAdapter, Verdict

HANDLE='obs-ref:'+'a'*64
OTHER_HANDLE='obs-ref:'+'b'*64
DURATION=3000
LIMITS={'milliseconds':300000,'checks':100,'calls':0,'tokens':0,'cost_micros':0}

class SyntheticPort:
    """Explicit host-owned registry and exclusion guard, not product authority."""
    def __init__(self,store):
        self.store=store; self.registry={}; self.lock=threading.RLock()
        self.active=None; self.denied=set(); self.calls=[]; self.on_check=None
        self.on_exit=None
    @contextmanager
    def session(self,ctx):
        if (type(ctx) is not AdmissionContext or ctx.mode!='SHADOW'
                or ctx.baseline_id!='fixture-baseline' or ctx.budget_id!='fixture-budget'
                or ctx.store_path!=str(self.store.path)):
            raise PermissionError('synthetic scope mismatch')
        with self.lock:
            assert self.active is None
            self.active=ctx
            self.calls.append(('enter',ctx.operation))
            try:
                yield self
                if self.on_exit:self.on_exit(ctx)
            finally:
                self.calls.append(('exit',ctx.operation)); self.active=None
    def resolve(self,handle):
        if self.active is None:raise AssertionError('resolution outside session')
        return self.registry.get(handle)
    def check(self,handle,stage):
        if self.active is None:raise AssertionError('check outside session')
        self.calls.append((handle,stage))
        if self.on_check:self.on_check(handle,stage)
        if (handle,stage) in self.denied:return AuthorityDecision.REVOKED
        if handle not in self.registry:return AuthorityDecision.DENY
        return AuthorityDecision.ALLOW
    def grant(self,fixture,handle=HANDLE):
        _,_,req,_,adapter,claim,_=fixture
        self.registry[handle]=AdmissionGrant(adapter,req,canonical(claim))

class BoundaryTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(prefix='cle-admission-test-');self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)
        for target in ('socket.socket','socket.create_connection','subprocess.Popen'):
            patcher=mock.patch(target,side_effect=AssertionError('unexpected network/process'))
            trap=patcher.start();self.addCleanup(patcher.stop);self.addCleanup(trap.assert_not_called)
    def fixture(self,*args,**kwargs):
        return prior.CLEI3Test.fixture(self,*args,**kwargs)
    def setup_engine(self,fixture,*,store=None):
        _,reader,_,_,_,_,_=fixture
        if store is None:
            store=LearningStore(self.root/'learning.sqlite')
            budget.initialize(store,'fixture-budget',total=LIMITS,execution_reserved={},learning=LIMITS,deadline=time.time()+180)
            LearningEngine.record_baseline(store,{'id':'fixture-baseline','environment':'synthetic','commit':'bf6d3696','suite_id':'cle-boundary-fixture',
                'suite_digest':'a'*64,'settings_digest':'b'*64,'model_versions':{},'instrument_versions':{},'budget':LIMITS,
                'learning_mode':'OFF','metrics':{'correctness':None,'completeness':None,'evidence_quality':None,
                'by_domain':{},'tokens':0,'cost_micros':0,'duration_ms':0}})
        observer=LearningEngine(store,mode=Mode.OBSERVE,budget_id='fixture-budget')
        observer.ingest(reader,duration_ms=DURATION)
        port=SyntheticPort(store);port.grant(fixture)
        engine=self.reopen(store,port)
        return store,port,engine
    @staticmethod
    def reopen(store,port):
        return LearningEngine(LearningStore(store.path),mode=Mode.SHADOW,budget_id='fixture-budget',
                              baseline_id='fixture-baseline',isolated_experiment=True,admission_port=port)
    @staticmethod
    def originals(store):
        with store.read() as c:
            return (c.execute('SELECT * FROM experience ORDER BY id,rev').fetchall(),
                    c.execute("SELECT * FROM evidence WHERE json_type(body,'$.release_projection') IS NOT NULL ORDER BY id,rev").fetchall(),
                    c.execute('SELECT * FROM cursors ORDER BY source').fetchall(),
                    c.execute('SELECT * FROM experience_evidence ORDER BY id,rev,ev_id,ev_rev').fetchall())
    @staticmethod
    def aux(store,key):
        lesson=store.inspect_lesson(*key)['lesson']; ev=lesson['evidence_refs'][0]
        with store.read() as c:return store._get(c,'evidence',(ev['id'],ev['revision']))
    @staticmethod
    def context(claim):
        spec=policy.reference_spec(claim)
        return {'domain':spec[0],'conditions':spec[1],'task':{k:claim[k] for k in spec[2]}}
    def positive(self,fixture):
        path,reader,req,authority,adapter,claim,_=fixture
        store,port,engine=self.setup_engine(fixture)
        orig=self.originals(store);source=prior.sha(path.read_bytes());schema=None
        with store.read() as c:
            schema=c.execute('SELECT type,name,sql FROM sqlite_master ORDER BY type,name').fetchall()
        key=engine.admit_authorized_observation(HANDLE,duration_ms=DURATION)
        self.assertEqual(store.status(*key)['state'],'candidate')
        self.assertEqual(store.pending_validation(),[key])
        used=budget.usage(store,'fixture-budget')['reserved']['checks']
        self.assertEqual(engine.validate(key,duration_ms=DURATION),'validated')
        self.assertEqual(budget.usage(store,'fixture-budget')['reserved']['checks'],used+2)
        self.assertEqual([x['state'] for x in store.history(*key)],['candidate','validating','validated'])
        self.assertEqual(engine.evaluate_applicability(key,self.context(claim)),'applicable')
        self.assertEqual(engine.retrieve(self.context(claim),duration_ms=DURATION),[])
        ev=self.aux(store,key);at=ev['authorized_observation']['attestation']
        self.assertEqual(at['original_independence'],'UNKNOWN');self.assertEqual(at['reference_independence'],'CONFIRMED')
        self.assertEqual(at['observed_result'],'PASS');self.assertEqual(at['claim_digest'],digest(claim))
        self.assertEqual(ev['semantic_origins'],at['semantic_origins']);self.assertEqual(len(ev['dependencies']),1)
        self.assertEqual(self.originals(store),orig);self.assertEqual(prior.sha(path.read_bytes()),source)
        self.assertEqual(store.journal_experience(req.experience_id,req.experience_revision),reader.get_experience(req.experience_id,req.experience_revision))
        self.assertEqual(store.journal_evidence(reader.source_id,req.evidence.id,1),reader.get_evidence(req.evidence.id,1))
        with store.read() as c:
            self.assertEqual(c.execute('PRAGMA user_version').fetchone()[0],3)
            self.assertEqual(c.execute('SELECT type,name,sql FROM sqlite_master ORDER BY type,name').fetchall(),schema)
            self.assertEqual(c.execute('PRAGMA foreign_key_check').fetchall(),[])
            self.assertEqual(c.execute('SELECT mode FROM learning_scope').fetchone(),('SHADOW',))
            self.assertEqual(c.execute('SELECT dep_id,dep_rev FROM evidence_edge WHERE id=? AND rev=1',(ev['id'],)).fetchall(),[(ev['dependencies'][0]['id'],1)])
        return store,port,engine,key
    def test_exact_arithmetic_end_to_end(self):
        self.positive(self.fixture())
    def test_dc_end_to_end(self):
        self.positive(self.fixture(prior.dc(),expression='12000/1000',value=12.0,unit='mA'))
    def negative(self,fixture):
        path,_,_,_,_,claim,_=fixture
        store,port,engine=self.setup_engine(fixture);orig=self.originals(store);h=prior.sha(path.read_bytes())
        key=engine.admit_authorized_observation(HANDLE,duration_ms=DURATION)
        self.assertEqual(store.status(*key)['state'],'candidate')
        self.assertEqual(engine.validate(key,duration_ms=DURATION),'refuted')
        self.assertEqual(self.aux(store,key)['authorized_observation']['attestation']['observed_result'],'FAIL')
        self.assertEqual(engine.evaluate_applicability(key,self.context(claim)),'not_applicable')
        self.assertEqual(self.originals(store),orig);self.assertEqual(prior.sha(path.read_bytes()),h)
    def test_arithmetic_negative_end_to_end(self):
        self.negative(self.fixture(prior.arith(result=6),value=6.0))
    def test_dc_negative_end_to_end(self):
        self.negative(self.fixture(prior.dc(13),expression='12000/1000',value=13.0,unit='mA'))
    def test_fabricated_attestation_and_bool_denied(self):
        f=self.fixture();store,port,engine=self.setup_engine(f);before=store.counts()
        genuine=f[4].verify(f[2],f[5]).attestation
        forged=replace(genuine,claim_digest='0'*64,terminal_event_digest='1'*64,
                       attestation_id='attestation:'+'2'*64)
        for bad in (genuine,genuine.as_record(),forged,forged.as_record(),True,{'handle':HANDLE},'unknown-handle'):
            with self.subTest(bad=type(bad).__name__),self.assertRaises((ContractError,PermissionError)):
                engine.admit_authorized_observation(bad,duration_ms=DURATION)
        port.registry[HANDLE]=forged.as_record()
        with self.assertRaises(PermissionError):engine.admit_authorized_observation(HANDLE,duration_ms=DURATION)
        port.grant(f)
        with mock.patch.object(port,'check',return_value=True),self.assertRaises(PermissionError):
            engine.admit_authorized_observation(HANDLE,duration_ms=DURATION)
        self.assertEqual(store.counts(),before)
    def test_no_port_and_off_observe(self):
        f=self.fixture();store,port,engine=self.setup_engine(f);before=store.counts()
        for mode in (Mode.OFF,Mode.OBSERVE,Mode.SHADOW):
            e=LearningEngine(store,mode=mode,budget_id='fixture-budget',baseline_id='fixture-baseline',isolated_experiment=True,
                             admission_port=port if mode!=Mode.SHADOW else None)
            with self.assertRaises(PermissionError):e.admit_authorized_observation(HANDLE,duration_ms=DURATION)
        self.assertEqual(store.counts(),before);self.assertEqual(port.calls,[])
    def test_replay_idempotent_after_restart_and_alias_rejected(self):
        f=self.fixture();store,port,engine,key=self.positive(f);before=store.counts();history=store.history(*key);audit=store.audit_events()
        engine=self.reopen(store,port)
        self.assertEqual(engine.admit_authorized_observation(HANDLE,duration_ms=DURATION),key)
        port.grant(f,OTHER_HANDLE)
        with self.assertRaises(ContractError):engine.admit_authorized_observation(OTHER_HANDLE,duration_ms=DURATION)
        self.assertEqual(store.counts(),before);self.assertEqual(store.history(*key),history);self.assertEqual(store.audit_events(),audit)
    def test_same_handle_cannot_bind_different_observation(self):
        f=self.fixture();store,port,engine,key=self.positive(f)
        f2=self.fixture(prior.arith(a=4,b=5,result=9),expression='4+5',value=9.0)
        engine.ingest(f2[1],duration_ms=DURATION);before=store.counts()
        port.grant(f2,HANDLE)
        with self.assertRaisesRegex(ContractError,'handle conflict'):
            engine.admit_authorized_observation(HANDLE,duration_ms=DURATION)
        self.assertEqual(store.counts(),before)
        self.assertNotEqual(engine.evaluate_applicability(key,self.context(f[5])),'applicable')
    def test_interruption_after_commit_is_replay_safe(self):
        f=self.fixture();store,port,engine=self.setup_engine(f)
        def interrupt(ctx):
            if ctx.operation=='admit':raise RuntimeError('synthetic lost receipt after commit')
        port.on_exit=interrupt
        with self.assertRaises(RuntimeError):engine.admit_authorized_observation(HANDLE,duration_ms=DURATION)
        self.assertEqual(store.counts()['lesson'],1);before=store.counts();audit=store.audit_events()
        port.on_exit=None
        key=engine.admit_authorized_observation(HANDLE,duration_ms=DURATION)
        self.assertEqual(store.status(*key)['state'],'candidate');self.assertEqual(store.counts(),before)
        self.assertEqual(store.audit_events(),audit)
    def test_concurrent_replay_serialized(self):
        f=self.fixture();store,port,engine=self.setup_engine(f)
        with ThreadPoolExecutor(2) as pool:
            results=list(pool.map(lambda _:engine.admit_authorized_observation(HANDLE,duration_ms=DURATION),range(2)))
        self.assertEqual(results[0],results[1]);self.assertEqual(store.counts()['lesson'],1)
        self.assertEqual(store.counts()['evidence'],2)
        self.assertEqual(len(store.history(*results[0])),1)
    def test_interruption_rolls_back_aux_candidate_edges_and_audit(self):
        f=self.fixture();store,port,engine=self.setup_engine(f);orig=self.originals(store);before=store.counts();audit=store.audit_events()
        initial=budget.usage(store,'fixture-budget')['reserved']['checks']
        with mock.patch.object(engine.store,'_audit',side_effect=sqlite3.OperationalError('synthetic interrupted transaction')):
            with self.assertRaises(sqlite3.OperationalError):engine.admit_authorized_observation(HANDLE,duration_ms=DURATION)
        self.assertEqual(store.counts(),before);self.assertEqual(self.originals(store),orig);self.assertEqual(store.audit_events(),audit)
        self.assertEqual(budget.usage(store,'fixture-budget')['reserved']['checks'],initial+1)
        with store.read() as c:self.assertEqual(c.execute('SELECT COUNT(*) FROM evidence_edge').fetchone(),(0,))
        key=engine.admit_authorized_observation(HANDLE,duration_ms=DURATION)
        self.assertEqual(store.status(*key)['state'],'candidate')
    def test_revocation_at_admission_commit(self):
        f=self.fixture();store,port,engine=self.setup_engine(f);before=store.counts();orig=self.originals(store)
        port.denied.add((HANDLE,'commit_admission'))
        with self.assertRaises(PermissionError):engine.admit_authorized_observation(HANDLE,duration_ms=DURATION)
        self.assertEqual(store.counts(),before);self.assertEqual(self.originals(store),orig)
    def test_revocation_at_promotion_commit_rolls_back(self):
        f=self.fixture();store,port,engine=self.setup_engine(f)
        key=engine.admit_authorized_observation(HANDLE,duration_ms=DURATION);history=store.history(*key)
        port.denied.add((HANDLE,'commit_promotion'))
        with self.assertRaises(PermissionError):engine.validate(key,duration_ms=DURATION)
        self.assertEqual(store.history(*key),history);self.assertEqual(store.status(*key)['state'],'candidate')
    def test_revocation_before_promotion(self):
        f=self.fixture();store,port,engine=self.setup_engine(f)
        key=engine.admit_authorized_observation(HANDLE,duration_ms=DURATION)
        port.denied.add((HANDLE,'promote'))
        self.assertEqual(engine.validate(key,duration_ms=DURATION),'uncertain')
        self.assertNotIn('validated',[x['state'] for x in store.history(*key)])
    def test_revocation_before_reuse_and_persistent_tombstone(self):
        f=self.fixture();store,port,engine,key=self.positive(f);orig=self.originals(store)
        ev=self.aux(store,key);ctx=self.context(f[5]);port.denied.add((HANDLE,'reuse'))
        self.assertNotEqual(engine.evaluate_applicability(key,ctx),'applicable')
        port.denied.clear(); port.denied.add((HANDLE,'return_eligible'))
        self.assertNotEqual(engine.evaluate_applicability(key,ctx),'applicable')
        port.denied.clear(); f[3].revoke_stage='issue_attestation'
        self.assertNotEqual(engine.evaluate_applicability(key,ctx),'applicable')
        # Revocation authority is a separate operator permission; does not
        # require a positive verifier lease or remaining Learning budget.
        with mock.patch.object(engine,'_reserve',side_effect=AssertionError('revocation must not reserve')):
            self.assertEqual(engine.revoke_authorized_observation(ev['id']),1)
        self.assertEqual(store.status(*key)['state'],'contested')
        with store.read() as c:
            self.assertEqual(store._get(c,'evidence',(ev['id'],1)),ev)
            tomb=store._get(c,'evidence',(ev['id'],2))
            self.assertEqual(tomb['authorized_observation']['state'],'revoked')
        f[3].revoke_stage=None;engine=self.reopen(store,port)
        self.assertEqual(engine.revoke_authorized_observation(ev['id']),0)
        self.assertNotEqual(engine.evaluate_applicability(key,ctx),'applicable')
        with self.assertRaises(ContractError):engine.admit_authorized_observation(HANDLE,duration_ms=DURATION)
        self.assertEqual(self.originals(store),orig)
    def test_stale_live_revision_and_ingested_revision_suspend(self):
        f=self.fixture();store,port,engine,key=self.positive(f);path,reader,req,a,adapter,claim,seq=f
        with closing(sqlite3.connect(path)) as c,c:
            c.execute('BEGIN IMMEDIATE');journal.append_usage_revision(c,seq,2,{'requests':1})
        self.assertNotEqual(engine.evaluate_applicability(key,self.context(claim)),'applicable')
        with self.assertRaises(PermissionError):engine.admit_authorized_observation(HANDLE,duration_ms=DURATION)
        self.assertEqual(engine.ingest(reader,duration_ms=DURATION),1)
        self.assertEqual(store.status(*key)['state'],'contested')
        req2=replace(req,experience_revision=2)
        a2=prior.SyntheticAuthority(path,reader,a.raw,req2,claim)
        adapter2=AuthorizedEvidenceAdapter(reader,source_id=reader.source_id,lease_id='fixture-lease',authority=a2)
        port.grant((path,reader,req2,a2,adapter2,claim,seq),OTHER_HANDLE)
        key2=engine.admit_authorized_observation(OTHER_HANDLE,duration_ms=DURATION)
        self.assertEqual(key2[0],key[0]);self.assertGreater(key2[1],key[1]);self.assertEqual(engine.validate(key2,duration_ms=DURATION),'validated')
        self.assertEqual(store.journal_experience(req.experience_id,1)['usage'],{})
        self.assertEqual(store.journal_experience(req.experience_id,2)['usage']['requests'],1)
    def test_conflicting_same_revision_refused(self):
        f=self.fixture();store,port,engine=self.setup_engine(f);before=store.counts();path,_,_,_,_,_,seq=f
        # Deliberately change a synthetic committed event without revision.
        with closing(sqlite3.connect(path)) as c,c:c.execute('UPDATE agent_events SET created=created+1 WHERE seq=?',(seq,))
        self.assertEqual(f[4].verify(f[2],f[5]).verdict,Verdict.PASS)
        with self.assertRaisesRegex(ContractError,'original mismatch'):
            engine.admit_authorized_observation(HANDLE,duration_ms=DURATION)
        self.assertEqual(store.counts(),before)
    def test_terminal_receipt_conflict_on_replay_and_reuse(self):
        f=self.fixture();store,port,engine,key=self.positive(f)
        with closing(sqlite3.connect(f[0])) as c,c:c.execute("UPDATE agent_events SET payload=? WHERE kind='completed_unreviewed'",('{"reason":"changed synthetic terminal"}',))
        self.assertEqual(f[4].verify(f[2],f[5]).verdict,Verdict.PASS)
        with self.assertRaises(ContractError):engine.admit_authorized_observation(HANDLE,duration_ms=DURATION)
        self.assertNotEqual(engine.evaluate_applicability(key,self.context(f[5])),'applicable')
    def test_common_reference_origin_not_extra_confirmation(self):
        f=self.fixture();store,port,engine,key=self.positive(f)
        f2=self.fixture();self.assertNotEqual(f[1].source_id,f2[1].source_id)
        engine.ingest(f2[1],duration_ms=DURATION);port.grant(f2,OTHER_HANDLE)
        key2=engine.admit_authorized_observation(OTHER_HANDLE,duration_ms=DURATION)
        self.assertEqual(key2[0],key[0]);self.assertNotEqual(key2[1],key[1])
        a,b=self.aux(store,key),self.aux(store,key2)
        self.assertNotEqual(a['id'],b['id']);self.assertEqual(a['semantic_origins'],b['semantic_origins'])
        self.assertEqual(engine.validate(key2,duration_ms=DURATION),'validated')
        self.assertEqual(store.status(*key)['state'],'superseded')
        details=store.status(*key2)['details']['provenance']
        self.assertEqual(len(details['declared_confirmed_origins']),1)
        self.assertEqual(details['original_independence'],'UNKNOWN')
    def test_unknown_legacy_and_missing_terminal_do_not_admit(self):
        for options in ({'status':'unknown'},{'legacy':True},{'closure':None}):
            with self.subTest(options=options),tempfile.TemporaryDirectory() as td:
                old=self.root;self.root=Path(td)
                try:
                    f=self.fixture(**options);store,port,engine=self.setup_engine(f);before=store.counts()
                    with self.assertRaises(PermissionError):engine.admit_authorized_observation(HANDLE,duration_ms=DURATION)
                    self.assertEqual(store.counts(),before);self.assertEqual(store.counts()['lesson'],0)
                finally:self.root=old
    def test_fixture_page_cannot_enter_journal_store(self):
        f=self.fixture();store,port,engine=self.setup_engine(f)
        # Empty Page is sufficient to exercise the separate fixture boundary.
        class FixturePageReader:
            source_id='fixture-only-source'
            def read_after(self,cursor,limit):return Page(self.source_id,cursor,None,(),())
        for e in (engine,self.reopen(store,None)):
            with self.assertRaisesRegex(ContractError,'fixture pages forbidden'):
                e.ingest(FixturePageReader(),duration_ms=DURATION)
        self.assertEqual(store.counts()['lesson'],0)
    def test_guard_spans_commit(self):
        f=self.fixture();store,port,engine=self.setup_engine(f);observed=[]
        def on_exit(ctx):
            if ctx.operation in ('admit','validate'):
                observed.append((ctx.operation,store.counts()['lesson'],store.counts()['decision']))
        port.on_exit=on_exit
        key=engine.admit_authorized_observation(HANDLE,duration_ms=DURATION)
        self.assertEqual(engine.validate(key,duration_ms=DURATION),'validated')
        self.assertEqual(observed,[('admit',1,1),('validate',1,3)])
    def test_no_port_after_restart_blocks_reuse(self):
        f=self.fixture();store,port,engine,key=self.positive(f)
        e=self.reopen(store,None)
        self.assertNotEqual(e.evaluate_applicability(key,self.context(f[5])),'applicable')
        history=store.history(*key);used=budget.usage(store,'fixture-budget')['reserved']
        with self.assertRaises(PermissionError):e.validate(key,duration_ms=DURATION)
        self.assertEqual(store.history(*key),history)
        self.assertEqual(budget.usage(store,'fixture-budget')['reserved'],used)
        self.assertEqual(e.retrieve(self.context(f[5]),duration_ms=DURATION),[])
    def test_authorized_proof_not_usable_after_artifact_change(self):
        f=self.fixture();store,port,engine,key=self.positive(f)
        f[3].raw=b'x'*len(f[3].raw)
        self.assertNotEqual(engine.evaluate_applicability(key,self.context(f[5])),'applicable')
        self.assertEqual(engine.validate(key,duration_ms=DURATION),'uncertain')
    def test_revoked_policy_still_blocks(self):
        f=self.fixture();store,port,engine=self.setup_engine(f)
        key=engine.admit_authorized_observation(HANDLE,duration_ms=DURATION)
        engine.revoke_policy(policy.POLICY[:3],reason_code='synthetic-revocation',operator_authorized=True)
        self.assertEqual(engine.validate(key,duration_ms=DURATION),'uncertain')
        self.assertEqual(store.status(*key)['reason'],'policy_revoked')

if __name__=='__main__':unittest.main()
