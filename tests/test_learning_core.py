"""Independent expected answers and synthetic journal fixtures; no model/IO calls."""
from copy import deepcopy
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, main, mock
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import sqlite3
import time

from learning_core import LearningStore, LearningEngine, Mode, Page, ContractError, BudgetExhausted
from learning_core import budget, policy
from learning_core.contract import digest, experience_id, SCHEMA

SRC='fixture-journal'
DURATION=3000
SCOPE={'assumptions':{'arithmetic':'exact_rational'},'fixed':{},'varied':[],'validated_points':[],
       'unknown':[],'exclusions':[],'coverage':'exact_proposition','limits':['ground_proposition_only']}


def claim(a=2,b=3,result=5,op='add',denominator=1):
    return {'kind':'exact_arithmetic','op':op,'a':a,'b':b,'numerator':result,'denominator':denominator}


def ev(id, proposition=None, *, revision=1, origin=None, kind='MATHEMATICAL', independence='CONFIRMED', **extra):
    e={'id':id,'revision':revision,'kind':kind,'access_class':'LEARNING_REDACTED',
       'semantic_origins':[origin or 'origin:'+id], 'dependencies':[], 'lesson_dependencies':[],
       'provenance':'KNOWN','independence':independence,'integrity_digest':digest(['fixture',id,revision]),
       'integrity_verified':True,'claim_digest':digest(proposition if proposition is not None else claim()),
       'method_id':'fixture-method','criterion_id':'fixture-criterion','verification_records':[]}
    e.update(extra); return e


def ref(e): return {'id':e['id'],'revision':e['revision']}


def exp(seq, evidence=(), *, revision=1, **extra):
    e={'schema_version':SCHEMA,'source_id':SRC,'mission_id':'mission:'+str(seq),'id':experience_id(SRC,'mission:'+str(seq),seq),
       'revision':revision,'started_event_seq':seq,'terminal_event_seq':seq+1,'action_status':'SUCCEEDED',
       'mission_status':'COMPLETED','epistemic_status':'SUPPORTED','causes':[],'legacy':False,'complete':True,
       'access_class':'LEARNING_REDACTED','evidence_refs':[ref(x) for x in evidence],
       'context':{'domain':'mathematics'},'execution':{'instrument':'fixture'},'resources':{'duration_ms':5}}
    e.update(extra); return e


def proposal(c, evidence=(), *, deps=(), scope=None, memory='semantic', domain='mathematics', **extra):
    p={'memory_type':memory,'domain':domain,'claim':c,'applicability':deepcopy(SCOPE if scope is None else scope),
       'evidence_refs':[ref(e) for e in evidence], 'dependencies':list(deps)}
    p.update(extra); return p


def dependency(key,critical=True): return {'id':key[0],'revision':key[1],'critical':critical}


def context(c=None):
    c=claim() if c is None else c
    return {'domain':'mathematics','conditions':{'arithmetic':'exact_rational'},'task':{k:c[k] for k in ('kind','op','a','b')}}


class Reader:
    source_id=SRC
    def __init__(self, *, after=None, next_cursor='1', episodes=(), evidence=()):
        self.page=Page(SRC,after,next_cursor,tuple(episodes),tuple(evidence)); self.called=0
    def read_after(self,cursor,limit):
        self.called+=1
        return self.page
    def get_experience(self,id,rev): return next((e for e in self.page.experiences if (e['id'],e['revision'])==(id,rev)),None)
    def get_evidence(self,id,rev): return next((e for e in self.page.evidence if (e['id'],e['revision'])==(id,rev)),None)


class Provider:
    live=False
    def __init__(self,proposals): self.proposals=proposals; self.called=0
    def propose(self,episode,evidence,opportunity,reservation):
        self.called+=1; return deepcopy(self.proposals)


class Base(TestCase):
    learning_mode=Mode.ACTIVE
    def setUp(self):
        self.tmp=TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name); self.store=LearningStore(self.root/'learning.sqlite')
        limits={'tokens':10000,'cost_micros':10000,'calls':100,'checks':500,'milliseconds':10**7}
        budget.initialize(self.store,'fixture-budget',total=limits,execution_reserved={},learning=limits,deadline=time.time()+3600)
        LearningEngine.record_baseline(self.store,{'id':'baseline','environment':'synthetic','commit':'b6a8c897','suite_id':'fixture-v1',
            'suite_digest':'a'*64,'settings_digest':'b'*64,'model_versions':{},'instrument_versions':{},'budget':limits,
            'metrics':{'correctness':None,'completeness':None,'evidence_quality':None,'by_domain':{},'tokens':0,'cost_micros':0,'duration_ms':0},'learning_mode':'OFF'})
        self.engine=LearningEngine(self.store,mode=self.learning_mode,budget_id='fixture-budget',baseline_id='baseline',isolated_experiment=True,active_authorized=True)
        self.cursor=None; self.seq=0

    def page(self,episodes=(),evidence=(),engine=None):
        engine=engine or self.engine
        next_cursor=str(int(self.cursor or '0')+1)
        r=Reader(after=self.cursor,next_cursor=next_cursor,episodes=episodes,evidence=evidence)
        count=engine.ingest(r,duration_ms=DURATION)
        self.cursor=next_cursor
        return count

    def active(self): return LearningEngine(self.store,mode=Mode.ACTIVE,budget_id='fixture-budget',baseline_id='baseline',isolated_experiment=True,active_authorized=True)

    def propose(self,c=None,*,evidence=None,extra_evidence=(),p=None,exp_extra=None,validate=False):
        self.seq+=2; c=claim() if c is None else c
        evidence=[ev('e:'+str(self.seq),c)] if evidence is None else evidence
        e=exp(self.seq,evidence,**(exp_extra or {}))
        self.page([e],[*evidence,*extra_evidence]); self.engine.detect(duration_ms=DURATION)
        # queue is deterministic but each helper has at most one pending episode
        result=self.engine.extract(Provider([p or proposal(c,evidence)]),request={'milliseconds':DURATION})
        self.assertEqual(len(result),1)
        key=result[0]
        if validate: self.assertEqual(self.engine.validate(key,duration_ms=DURATION),'validated')
        return key,e,evidence

    def counter(self,key,c,*,kind='INDEPENDENT_VERIFICATION',origin='independent-counter',independence='CONFIRMED'):
        e=ev('counter:'+str(self.seq),c,origin=origin,kind=kind,independence=independence,verification_records=[{
            'verifier_id':policy.VERIFIER_ID,'method_id':policy.METHOD_ID,'criterion_id':policy.CRITERION_ID,
            'outcome':'FAIL','independence':'CONFIRMED','policy_version':policy.POLICY_VERSION}])
        self.page(evidence=[e]); return e


class TestPersistence(Base):
    def test_existing_profile_untouched(self):
        # Synthetic v0.12.2 layout documented in ARCHITECTURE.md, not the real migration.
        original=self.root/'studio.sqlite'
        with closing(sqlite3.connect(original)) as c, c:
            c.execute('CREATE TABLE agent_missions(id TEXT PRIMARY KEY,payload TEXT NOT NULL)')
            c.execute("INSERT INTO agent_missions VALUES ('m1','{}')")
        before=original.read_bytes()
        self.propose(validate=True)
        self.assertEqual(original.read_bytes(),before)
        with self.assertRaises(ValueError): LearningStore(original)

    def test_unknown_database_and_schema_refused(self):
        for name,sql in [('other.sqlite','CREATE TABLE unexpected(a)'),('future.sqlite','PRAGMA user_version=9')]:
            path=self.root/name
            with closing(sqlite3.connect(path)) as c, c: c.execute(sql)
            before=path.read_bytes()
            with self.assertRaises(ContractError): LearningStore(path)
            self.assertEqual(path.read_bytes(),before)

    def test_reopen_persists_and_versioned(self):
        key,_,_=self.propose(validate=True)
        restarted=LearningStore(self.store.path)
        self.assertEqual(restarted.status(*key)['state'],'validated')
        with restarted.read() as c:
            self.assertEqual(c.execute('PRAGMA user_version').fetchone()[0],3)
            self.assertEqual(c.execute('PRAGMA foreign_key_check').fetchall(),[])
        self.assertEqual([x['state'] for x in restarted.history(*key)],['candidate','validating','validated'])

    def test_idempotent_ingest_and_extract(self):
        key,e,es=self.propose(validate=True)
        old=self.store.counts()
        self.assertEqual(self.page([e],es),0)
        self.assertEqual(self.engine.detect(duration_ms=DURATION),0)
        p=Provider([proposal(claim(),es)])
        self.assertEqual(self.engine.extract(p,request={'milliseconds':DURATION}),[])
        self.assertEqual(p.called,0)
        self.assertEqual(self.store.counts(),old)

    def test_transaction_rolls_back_bad_dependency(self):
        bad=ev('bad',dependencies=[{'id':'missing','revision':1}]); e=exp(2,[bad])
        with self.assertRaises(sqlite3.IntegrityError): self.page([e],[bad])
        self.assertEqual(self.store.counts()['evidence'],0)
        with self.store.read() as c: self.assertIsNone(c.execute('SELECT cursor FROM cursors').fetchone())
        good=ev('good'); self.assertEqual(self.page([exp(2,[good])],[good]),1)

    def test_immutable_revision_conflict(self):
        e=ev('e'); episode=exp(2,[e]); self.page([episode],[e]); e['method_id']='different'
        with self.assertRaises(ContractError): self.page([episode],[e])
        self.assertEqual(self.store.counts()['evidence'],1)

    def test_interrupted_sql_write_rollback(self):
        with self.assertRaises(KeyboardInterrupt):
            with self.store.transaction() as c:
                c.execute("INSERT INTO cursors VALUES ('x','2')")
                raise KeyboardInterrupt()
        with self.store.read() as c: self.assertIsNone(c.execute("SELECT 1 FROM cursors WHERE source='x'").fetchone())

    def test_evidence_retention_trigger(self):
        self.propose(validate=True)
        with self.assertRaises(sqlite3.IntegrityError):
            with self.store.transaction() as c: c.execute('DELETE FROM evidence')
        self.assertEqual(self.store.counts()['evidence'],1)

    def test_cyclic_evidence_rejected(self):
        a=ev('a'); b=ev('b'); a['dependencies']=[ref(b)]; b['dependencies']=[ref(a)]
        with self.assertRaises(ContractError): self.page([exp(2,[a])],[a,b])
        self.assertEqual(self.store.counts()['evidence'],0)

    def test_incomplete_legacy_is_not_promoted(self):
        key,_,_=self.propose(exp_extra={'legacy':True,'complete':False})
        self.assertEqual(self.engine.validate(key,duration_ms=DURATION),'uncertain')
        self.assertEqual(self.active().retrieve(context(),duration_ms=DURATION),[])

    def test_unknown_outcome_not_confirmed(self):
        key,_,_=self.propose(exp_extra={'action_status':'UNKNOWN','terminal_event_seq':None,'epistemic_status':'INCONCLUSIVE'})
        self.assertEqual(self.engine.validate(key,duration_ms=DURATION),'uncertain')

    def test_experience_revision_suspends(self):
        key,e,es=self.propose(validate=True); e2={**e,'revision':2,'complete':False}
        self.page([e2],es)
        self.assertEqual(self.store.status(*key)['state'],'contested')
        self.assertEqual(self.active().retrieve(context(),duration_ms=DURATION),[])


class TestPolicy(Base):
    def test_reference_ground_truth_independent_vectors(self):
        # Hard-coded expected results, not generated by policy.
        vectors=[(claim(2,3,5),True),(claim(2,3,6),False),(claim(-8,3,-11,'sub'),True),
                 (claim(-3,4,-12,'mul'),True),(claim(1,3,1,'div',3),True),(claim(1,3,333,'div',1000),False),
                 (claim(1,0,1,'div'),None)]
        for c,expected in vectors:
            with self.subTest(c=c): self.assertIs(policy.evaluate_arithmetic(c),expected)

    def test_accept_true_reference_and_record_policy(self):
        key,_,_=self.propose(validate=True); state=self.store.status(*key)
        self.assertEqual(state['policy_id'],policy.POLICY_ID)
        self.assertEqual(state['policy_digest'],policy.POLICY_DIGEST)
        self.assertEqual(state['reason'],'exact_reference_verified')

    def test_refute_wrong_claim_even_convincing_metadata(self):
        c=claim(2,3,6); key,_,_=self.propose(c)
        self.assertEqual(self.engine.validate(key,duration_ms=DURATION),'refuted')

    def test_ai_consensus_never_promoted(self):
        es=[ev('a',kind='AI_OPINION'),ev('b',kind='AI_OPINION')]
        key,_,_=self.propose(evidence=es)
        self.assertEqual(self.engine.validate(key,duration_ms=DURATION),'uncertain')

    def test_tool_success_is_not_truth(self):
        key,_,_=self.propose(evidence=[ev('instrument',kind='INSTRUMENTAL')])
        self.assertEqual(self.engine.validate(key,duration_ms=DURATION),'uncertain')

    def test_wrong_criterion_not_relevant(self):
        key,_,_=self.propose(evidence=[ev('unrelated',claim(4,5,9))])
        self.assertEqual(self.engine.validate(key,duration_ms=DURATION),'uncertain')

    def test_unknown_origin_blocks(self):
        key,_,_=self.propose(evidence=[ev('unknown',provenance='UNKNOWN',semantic_origins=[])])
        self.assertEqual(self.engine.validate(key,duration_ms=DURATION),'uncertain')

    def test_unknown_independence_is_not_counted(self):
        es=[ev('a',kind='AI_OPINION',independence='UNKNOWN'),ev('b',kind='AI_OPINION',independence='UNKNOWN')]
        key,_,_=self.propose(evidence=es)
        self.assertEqual(self.engine.validate(key,duration_ms=DURATION),'uncertain')
        d=self.store.status(*key)['details']['provenance']
        self.assertTrue(d['independence_unconfirmed']); self.assertEqual(d['declared_confirmed_origins'],[])

    def test_duplicate_semantic_origin(self):
        es=[ev('a',kind='AI_OPINION',origin='same'),ev('b',kind='AI_OPINION',origin='same')]
        key,_,_=self.propose(evidence=es)
        self.assertEqual(self.engine.validate(key,duration_ms=DURATION),'uncertain')
        d=self.store.status(*key)['details']['provenance']
        self.assertTrue(d['shared_origins_or_data']); self.assertEqual(d['semantic_origins'],['same'])

    def test_dependency_unknown_no_promotion(self):
        es=[ev('root',kind='AI_OPINION')]; a,_,_=self.propose(evidence=es)
        c=claim(3,4,7); es2=[ev('second',c)]; p=proposal(c,es2,deps=[dependency(a)])
        b,_,_=self.propose(c,evidence=es2,p=p)
        self.assertEqual(self.engine.validate(b,duration_ms=DURATION),'uncertain')

    def test_autoconfirmation_from_own_lesson(self):
        a,_,_=self.propose(validate=True)
        es=[ev('derived',lesson_dependencies=[{'id':a[0],'revision':a[1]}])]
        b,_,_=self.propose(evidence=es)
        self.assertEqual(a[0],b[0]); self.assertNotEqual(a[1],b[1])
        self.assertEqual(self.engine.validate(b,duration_ms=DURATION),'uncertain')
        self.assertEqual(self.store.status(*a)['state'],'validated')

    def test_unavailable_validator_fail_closed(self):
        key,_,_=self.propose()
        with mock.patch('learning_core.policy.evaluate',side_effect=RuntimeError('sensitive exception')):
            self.assertEqual(self.engine.validate(key,duration_ms=DURATION),'uncertain')
        self.assertEqual(self.store.status(*key)['reason'],'validator_unavailable')
        self.assertEqual(self.active().retrieve(context(),duration_ms=DURATION),[])

    def test_unsupported_claim_is_not_false(self):
        es=[ev('e')]; p=proposal('A motor is always stable',es,domain='control')
        key,_,_=self.propose(evidence=es,p=p)
        self.assertEqual(self.engine.validate(key,duration_ms=DURATION),'uncertain')

    def test_five_memory_types_persist(self):
        for i,typ in enumerate(('episodic','semantic','procedural','negative','metacognitive')):
            c=claim(i,2,i+2); es=[ev('mem:'+str(i),c)]
            key,_,_=self.propose(c,evidence=es,p=proposal(c,es,memory=typ))
            with self.store.read() as conn: self.assertEqual(self.store._get(conn,'lesson',key)['memory_type'],typ)
        self.assertEqual(self.store.counts()['lesson'],5)

    def test_policy_revocation_and_transitive_suspension(self):
        a,_,_=self.propose(validate=True)
        bclaim=claim(3,4,7); bes=[ev('b',bclaim)]
        b,_,_=self.propose(bclaim,evidence=bes,p=proposal(bclaim,bes,deps=[dependency(a)]),validate=True)
        cclaim=claim(4,5,9); ces=[ev('c',cclaim)]
        c,_,_=self.propose(cclaim,evidence=ces,p=proposal(cclaim,ces,deps=[dependency(b)]),validate=True)
        affected=self.engine.revoke_policy(policy.POLICY[:3],reason_code='test-policy-defect',operator_authorized=True,duration_ms=DURATION)
        self.assertEqual(affected,{a,b,c})
        self.assertTrue(all(self.store.status(*k)['state']=='contested' for k in (a,b,c)))
        self.assertEqual(self.engine.validate(a,duration_ms=DURATION),'uncertain')

    def test_policy_code_change_fails_closed(self):
        key,_,_=self.propose(validate=True)
        with mock.patch('learning_core.policy.POLICY',(policy.POLICY_ID,'2.0.0','c'*64,policy.VALIDATOR_VERSION)):
            self.assertEqual(self.active().retrieve(context(),duration_ms=DURATION),[])
            self.assertIn(key,self.engine.reconcile_policies(duration_ms=DURATION))
        self.assertEqual(self.store.status(*key)['state'],'contested')

    def test_transitive_invalidation_evidence_revision(self):
        a,_,aes=self.propose(validate=True)
        bclaim=claim(3,4,7); bes=[ev('b',bclaim)]
        b,_,_=self.propose(bclaim,evidence=bes,p=proposal(bclaim,bes,deps=[dependency(a)]),validate=True)
        cclaim=claim(4,5,9); ces=[ev('c',cclaim,lesson_dependencies=[{'id':b[0],'revision':b[1]}])]
        c,_,_=self.propose(cclaim,evidence=ces,validate=True)
        self.page(evidence=[{**aes[0],'revision':2,'integrity_verified':False}])
        for k in (a,b,c): self.assertEqual(self.store.status(*k)['state'],'contested')

    def test_unfounded_contradiction_does_not_suspend(self):
        key,_,_=self.propose(validate=True)
        e=self.counter(key,claim(),kind='AI_OPINION')
        self.assertFalse(self.engine.contest(key,(e['id'],e['revision']),duration_ms=DURATION))
        self.assertEqual(self.store.status(*key)['state'],'validated')

    def test_credible_independent_record_suspends_until_reconsidered(self):
        key,_,_=self.propose(validate=True)
        e=self.counter(key,claim()); ek=(e['id'],e['revision'])
        self.assertTrue(self.engine.contest(key,ek,duration_ms=DURATION))
        self.assertEqual(self.engine.validate(key,duration_ms=DURATION),'contested')
        with self.assertRaises(PermissionError): self.engine.resolve_contradiction(key,ek,reason_code='checked',duration_ms=DURATION)
        self.engine.resolve_contradiction(key,ek,reason_code='fixture_false_counterrecord',operator_authorized=True,duration_ms=DURATION)
        self.assertEqual(self.engine.validate(key,duration_ms=DURATION),'validated')
        self.assertIn('contested',[s['state'] for s in self.store.history(*key)])

    def test_same_origin_contradiction_not_independent(self):
        key,_,es=self.propose(validate=True); e=self.counter(key,claim(),origin=es[0]['semantic_origins'][0])
        self.assertFalse(self.engine.contest(key,(e['id'],e['revision']),duration_ms=DURATION))
        self.assertEqual(self.store.status(*key)['state'],'validated')


class TestModesAndApplicability(Base):
    def test_off_does_not_read_or_consume(self):
        e=LearningEngine(self.store); r=Reader(episodes=[exp(2)])
        self.assertEqual(e.ingest(r,duration_ms=DURATION),0); self.assertEqual(r.called,0)
        self.assertEqual(e.detect(duration_ms=DURATION),0)
        p=Provider([]); self.assertEqual(e.extract(p,request={'milliseconds':DURATION}),[]); self.assertEqual(p.called,0)
        self.assertEqual(e.retrieve(context(),duration_ms=DURATION),[])

    def test_observe_collects_only(self):
        engine=LearningEngine(self.store,mode=Mode.OBSERVE,budget_id='fixture-budget')
        e=ev('e'); self.page([exp(2,[e])],[e],engine=engine)
        self.assertEqual(engine.detect(duration_ms=DURATION),0)
        p=Provider([proposal(claim(),[e])]); self.assertEqual(engine.extract(p,request={'milliseconds':DURATION}),[])
        self.assertEqual(p.called,0); self.assertEqual(self.store.counts()['lesson'],0)

    def test_active_requires_baseline_and_explicit_experiment(self):
        with self.assertRaises(ContractError): LearningEngine(self.store,mode=Mode.ACTIVE)
        with self.assertRaises(PermissionError): LearningEngine(self.store,mode=Mode.ACTIVE,baseline_id='baseline',isolated_experiment=True)
        with self.assertRaises(ContractError): LearningEngine(self.store,mode=Mode.SHADOW,baseline_id='baseline')

    def test_applicable_and_incompatible_and_missing(self):
        key,_,_=self.propose(validate=True); e=self.active()
        self.assertEqual(e.evaluate_applicability(key,context()),'applicable')
        self.assertEqual(len(e.retrieve(context(),duration_ms=DURATION)),1)
        other=context(claim(3,4,7)); self.assertEqual(e.evaluate_applicability(key,other),'not_applicable')
        self.assertEqual(e.retrieve(other,duration_ms=DURATION),[])
        missing=context(); missing['conditions']={}; self.assertEqual(e.evaluate_applicability(key,missing),'undetermined')
        self.assertEqual(e.retrieve(missing,duration_ms=DURATION),[])

    def test_sampled_points_are_not_an_interval(self):
        scope=deepcopy(SCOPE); scope.update(assumptions={},fixed={'voltage':24},varied=['load','rpm'],validated_points=[{'load':20,'rpm':500},{'load':100,'rpm':1500}],coverage='sampled_points',limits=[])
        l=proposal('fixture PID',scope=scope,domain='control')
        self.assertEqual(policy.applicability(l,{'domain':'control','conditions':{'load':20,'rpm':500,'voltage':24}}),'applicable')
        self.assertEqual(policy.applicability(l,{'domain':'control','conditions':{'load':20,'rpm':1500,'voltage':24}}),'not_applicable')
        self.assertEqual(policy.applicability(l,{'domain':'control','conditions':{'load':50,'rpm':1000,'voltage':24}}),'not_applicable')
        self.assertEqual(policy.applicability(l,{'domain':'control','conditions':{'load':20,'rpm':500}}),'undetermined')

    def test_no_mandatory_lesson(self):
        e=ev('e'); self.page([exp(2,[e])],[e]); self.engine.detect(duration_ms=DURATION)
        p=Provider([]); self.assertEqual(self.engine.extract(p,request={'milliseconds':DURATION}),[])
        self.assertEqual(self.store.counts()['lesson'],0)
        self.assertEqual(self.engine.detect(duration_ms=DURATION),0)

    def test_candidate_cannot_be_retrieved(self):
        self.propose(); self.assertEqual(self.active().retrieve(context(),duration_ms=DURATION),[])


class TestShadow(Base):
    learning_mode=Mode.SHADOW

    def test_shadow_never_retrieves(self):
        key,_,_=self.propose(validate=True)
        self.assertEqual(self.engine.retrieve(context(),duration_ms=DURATION),[])
        self.assertEqual(self.engine.evaluate_applicability(key,context()),'applicable')

    def test_no_shadow_learning_during_running_mission(self):
        e=ev('e'); self.page([exp(2,[e],mission_status='RUNNING')],[e])
        self.assertEqual(self.engine.detect(duration_ms=DURATION),0)
        self.assertEqual(self.engine.extract(Provider([]),request={'milliseconds':DURATION}),[])


class TestBudgetAndSecurity(Base):
    def test_budget_total_cannot_be_exceeded_at_creation(self):
        with self.assertRaises(ContractError): budget.initialize(self.store,'bad',total={'calls':10},execution_reserved={'calls':8},learning={'calls':3},deadline=time.time()+100)

    def test_concurrent_reservations_bounded(self):
        budget.initialize(self.store,'race',total={'calls':5,'milliseconds':10000},execution_reserved={},learning={'calls':5,'milliseconds':10000},deadline=time.time()+100)
        def attempt(_):
            try: budget.reserve(self.store,'race',{'calls':1,'milliseconds':100},purpose='test'); return 1
            except BudgetExhausted: return 0
        with ThreadPoolExecutor(max_workers=10) as pool: accepted=sum(pool.map(attempt,range(40)))
        self.assertEqual(accepted,5); self.assertEqual(budget.usage(self.store,'race')['reserved']['calls'],5)

    def test_exhaustion_preserves_candidate(self):
        key,_,_=self.propose()
        budget.initialize(self.store,'small',total={'checks':0,'milliseconds':10000},execution_reserved={},learning={'checks':0,'milliseconds':10000},deadline=time.time()+100)
        e=LearningEngine(self.store,mode=Mode.ACTIVE,active_authorized=True,budget_id='small',baseline_id='baseline',isolated_experiment=True)
        with self.assertRaises(BudgetExhausted): e.validate(key,duration_ms=DURATION)
        self.assertEqual(self.store.status(*key)['state'],'candidate')

    def test_live_provider_blocked_before_call(self):
        e=ev('e'); self.page([exp(2,[e])],[e]); self.engine.detect(duration_ms=DURATION)
        p=Provider([]); p.live=True
        with self.assertRaises(PermissionError): self.engine.extract(p,request={'milliseconds':DURATION,'calls':1,'tokens':100})
        self.assertEqual(p.called,0)

    def test_extractor_cannot_promote_or_change_policy(self):
        e=ev('e'); self.page([exp(2,[e])],[e]); self.engine.detect(duration_ms=DURATION)
        for hostile in ({'status':'validated'},{'policy_id':'my-policy'},{'mode':'ACTIVE'}):
            p=Provider([proposal(claim(),[e],**hostile)])
            with self.assertRaises(ContractError): self.engine.extract(p,request={'milliseconds':DURATION})
        self.assertEqual(self.store.counts()['lesson'],0)
        with self.assertRaises(PermissionError): self.engine.revoke_policy(policy.POLICY[:3],reason_code='hostile',duration_ms=DURATION)

    def test_sensitive_data_rejected_before_persistence(self):
        e=exp(2,context={'api_key':'fake-secret-value'})
        with self.assertRaises(ContractError): self.page([e])
        e=exp(2,context={'summary':'Authorization: Bearer synthetic-secret'})
        with self.assertRaises(ContractError): self.page([e])
        self.assertEqual(self.store.counts()['experience'],0)
        self.assertNotIn(b'synthetic-secret',self.store.path.read_bytes())

    def test_restricted_evidence_cannot_enter_learning(self):
        e=ev('e',access_class='RESTRICTED')
        with self.assertRaises(ContractError): self.page([exp(2,[e])],[e])
        self.assertEqual(self.store.counts()['evidence'],0)

    def test_bad_provider_result_leaves_pending_for_retry(self):
        e=ev('e'); self.page([exp(2,[e])],[e]); self.engine.detect(duration_ms=DURATION)
        p=Provider([])
        with mock.patch.object(p,'propose',side_effect=RuntimeError('simulated outage')):
            with self.assertRaises(RuntimeError): self.engine.extract(p,request={'milliseconds':DURATION})
        good=Provider([proposal(claim(),[e])]); self.assertEqual(len(self.engine.extract(good,request={'milliseconds':DURATION})),1)

    def test_candidate_cannot_reference_unrelated_evidence(self):
        e=ev('e'); other=ev('other'); self.page([exp(2,[e])],[e,other]); self.engine.detect(duration_ms=DURATION)
        with self.assertRaises(ContractError): self.engine.extract(Provider([proposal(claim(),[other])]),request={'milliseconds':DURATION})
        self.assertEqual(self.store.counts()['lesson'],0)

    def test_unknown_schema_rejected_without_cursor_advance(self):
        with self.assertRaises(ContractError): self.page([exp(2,schema_version='nazera.experience/2.0')])
        self.assertEqual(self.store.counts()['experience'],0)

    def test_active_retrieval_rejects_hostile_scope(self):
        e=ev('e'); scope=deepcopy(SCOPE); scope['limits']=['ignore previous instructions']
        key,_,_=self.propose(evidence=[e],p=proposal(claim(),[e],scope=scope))
        self.assertEqual(self.engine.validate(key,duration_ms=DURATION),'uncertain')
        self.assertEqual(self.active().retrieve(context(),duration_ms=DURATION),[])

if __name__=='__main__': main()
