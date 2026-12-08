"""CP05-ET01–15: functional Core tests, synthetic explicit host only.

No product activation, operational consumption gate or SEC-002 campaign.
ET09/11/12/13/14/15 cover the epistemic side only; real authority and product
T20/ST-33 are a separate integrated qualification.
"""
from contextlib import contextmanager
from dataclasses import replace
from pathlib import Path
import time
import unittest
from unittest import mock

import test_learning_authorized_admission as boundary
import test_learning_evidence_adapter as prior
import test_learning_core as fixture
from learning_core import LearningEngine, LearningStore, Mode, budget, policy, BudgetExhausted
from learning_core import authorized, semantic, exact_use as X
from learning_core.contract import canonical, digest, ContractError
from learning_evidence_adapter import AuthorityDecision

D=boundary.DURATION; H=boundary.HANDLE; H2=boundary.OTHER_HANDLE
STAGES={'admit':('admit','resolve','verify','verified','commit_admission'),
        'validate':('validate','resolve','verify','verified','eligible','evaluate_gate','promote','commit_promotion'),
        'retrieve':('retrieve','resolve','verify','verified','eligible','evaluate_gate','reuse','return_eligible'),
        'consume_recheck':('consume_recheck','resolve','verify','verified','eligible','evaluate_gate','reuse','return_eligible'),
        'revoke':('revoke','commit_revocation'),
        'applicability':('resolve','verify','verified','eligible','evaluate_gate','reuse','return_eligible')}

class ActiveSyntheticPort(boundary.SyntheticPort):
    """Test double representing a registered isolated scope, NOT authority code."""
    def __init__(self,store):
        super().__init__(store); self.approved=None; self.stages=[]; self.sessions=[]; self.baseline_id='fixture-baseline'
    @contextmanager
    def session(self,ctx):
        exact=type(ctx) is X.ExactUseContext
        a=ctx.admission if exact else ctx
        if (type(a) is not authorized.AdmissionContext or a.mode!='ACTIVE' or a.baseline_id!=self.baseline_id
                or a.budget_id!='fixture-budget' or a.store_path!=str(self.store.path)):
            raise PermissionError('synthetic registered scope mismatch')
        if a.operation in ('retrieve','consume_recheck'):
            if not exact or self.approved!=ctx: raise PermissionError('synthetic invocation not approved')
        elif exact: raise PermissionError('synthetic operation mismatch')
        with self.lock:
            if self.active is not None: raise PermissionError('overlap')
            self.active=ctx; self.stages=[]; self.sessions.append(ctx)
            try:
                yield self
                if self.on_exit: self.on_exit(a)
            finally:
                self.active=None; self.approved=None
    def check(self,handle,stage):
        if self.active is None: return AuthorityDecision.DENY
        ctx=self.active; a=ctx.admission if type(ctx) is X.ExactUseContext else ctx
        if type(ctx) is X.ExactUseContext and handle!=ctx.request.handle: return AuthorityDecision.DENY
        expected=STAGES[a.operation]
        if len(self.stages)>=len(expected) or expected[len(self.stages)]!=stage:
            return AuthorityDecision.DENY
        decision=super().check(handle,stage)
        if decision is AuthorityDecision.ALLOW: self.stages.append(stage)
        return decision
    def approve(self,request,operation='retrieve',expected=None,duration=D):
        self.approved=X.ExactUseContext(authorized.AdmissionContext(operation,'ACTIVE',self.baseline_id,'fixture-budget',str(self.store.path),duration,1),request,expected)


class CP05ET(unittest.TestCase):
    setUp=boundary.BoundaryTests.setUp
    fixture=boundary.BoundaryTests.fixture
    context=staticmethod(boundary.BoundaryTests.context)
    originals=staticmethod(boundary.BoundaryTests.originals)
    aux=staticmethod(boundary.BoundaryTests.aux)

    def setup_active(self,f=None,*,limits=None,path=None):
        f=f or self.fixture(); limits=limits or boundary.LIMITS
        store=LearningStore(path or self.root/'active.sqlite')
        budget.initialize(store,'fixture-budget',total=limits,execution_reserved={},learning=limits,deadline=time.time()+180)
        LearningEngine.record_baseline(store,{'id':'fixture-baseline','environment':'synthetic','commit':'8002d8f3','suite_id':'cp05-fixture',
            'suite_digest':'a'*64,'settings_digest':'b'*64,'model_versions':{},'instrument_versions':{},'budget':limits,
            'learning_mode':'OFF','metrics':{'correctness':None,'completeness':None,'evidence_quality':None,
                'by_domain':{},'tokens':0,'cost_micros':0,'duration_ms':0}})
        port=ActiveSyntheticPort(store);port.grant(f)
        engine=self.reopen(store,port)
        engine.ingest(f[1],duration_ms=D)
        return f,store,port,engine

    @staticmethod
    def reopen(store,port):
        return LearningEngine(LearningStore(store.path),mode=Mode.ACTIVE,budget_id='fixture-budget',
                   baseline_id='fixture-baseline',isolated_experiment=True,active_authorized=True,admission_port=port)

    def request(self,key,claim,handle=H,context=None):
        c=context if context is not None else self.context(claim)
        return X.ExactUseRequest(handle,X.LessonKey(*key),X.ApplicationContext(c['domain'],canonical(c.get('task',{})),canonical(c.get('conditions',{}))))

    def validated(self,f=None,**kwargs):
        f,s,p,e=self.setup_active(f,**kwargs)
        k=e.admit_authorized_observation(H,duration_ms=D)
        self.assertEqual(e.validate(k,duration_ms=D),'validated')
        return f,s,p,e,k,self.request(k,f[5])

    def retrieve(self,e,p,r):
        p.approve(r);return e.retrieve_authorized(r,duration_ms=D)

    def consume(self,e,p,r,d):
        p.approve(r,'consume_recheck',d);return e.reverify_for_consumption(r,expected_data_digest=d,duration_ms=D)

    def setup_shadow(self,f):
        with mock.patch.object(self,'reopen',boundary.BoundaryTests.reopen):
            return boundary.BoundaryTests.setup_engine(self,f)

    def test_ET01_distinct_active_profile_and_scope(self):
        f,s,p,e=self.setup_active()
        with s.read() as c:
            self.assertEqual(c.execute('SELECT mode,baseline_id FROM learning_scope').fetchone(),('ACTIVE','fixture-baseline'))
            self.assertEqual(c.execute('PRAGMA user_version').fetchone(),(3,))
        with self.assertRaises(PermissionError):
            LearningEngine(s,mode=Mode.ACTIVE,baseline_id='fixture-baseline',isolated_experiment=True,admission_port=p)
        with self.assertRaises(PermissionError):e.retrieve_authorized(self.request(('lesson:missing',1),f[5]),duration_ms=D)

    def test_ET02_profile_separation(self):
        f=self.fixture(); s,p,e=self.setup_shadow(f)
        with self.assertRaises(ContractError):self.reopen(s,ActiveSyntheticPort(s))
        with self.assertRaises(PermissionError): e.retrieve_authorized(self.request(('lesson:missing',1),f[5]),duration_ms=D)
        # Ordinary standalone fixture remains allowed by its original API, not exact use.
        t=fixture.Base();t.setUp();self.addCleanup(t.doCleanups)
        key,_,_=t.propose(validate=True); history=t.store.history(*key)
        r=self.request(key,f[5])
        with self.assertRaises(PermissionError):t.engine.retrieve_authorized(r,duration_ms=D)
        port=ActiveSyntheticPort(t.store);port.baseline_id='baseline';port.grant(f)
        connected=LearningEngine(t.store,mode=Mode.ACTIVE,budget_id='fixture-budget',baseline_id='baseline',
            isolated_experiment=True,active_authorized=True,admission_port=port)
        # Even if the synthetic harness constructs an engine on a fixture,
        # real authorized epistemic operations refuse its history. Host must
        # reject profile adoption before constructing the engine in product.
        with self.assertRaises(ContractError): self.retrieve(connected,port,r)
        with self.assertRaises(ContractError):connected.validate(key,duration_ms=D)
        with self.assertRaises(ContractError):connected.admit_authorized_observation(H,duration_ms=D)
        self.assertEqual(t.store.history(*key),history)

    def test_ET03_active_admit_candidate(self):
        f,s,p,e=self.setup_active();before=self.originals(s)
        k=e.admit_authorized_observation(H,duration_ms=D)
        self.assertEqual(s.status(*k)['state'],'candidate');self.assertEqual(self.originals(s),before)
        self.assertEqual(self.retrieve(e,p,self.request(k,f[5])).status,X.ExactUseStatus.NOT_ELIGIBLE)

    def test_ET04_learning_gate_positive_and_negative(self):
        f,s,p,e,k,r=self.validated()
        self.assertEqual(self.retrieve(e,p,r).status,X.ExactUseStatus.ELIGIBLE)
        dc=self.fixture(prior.dc(),expression='12000/1000',value=12.0,unit='mA')
        _,_,dc_port,dc_engine,_,dc_request=self.validated(dc,path=self.root/'dc-positive.sqlite')
        self.assertEqual(self.retrieve(dc_engine,dc_port,dc_request).status,X.ExactUseStatus.ELIGIBLE)
        neg=self.fixture(prior.dc(13),expression='12000/1000',value=13.0,unit='mA')
        # Independent profile, no cross-mode or cross-profile adoption.
        f2,s2,p2,e2=self.setup_active(neg,path=self.root/'negative.sqlite')
        k2=e2.admit_authorized_observation(H,duration_ms=D)
        self.assertEqual(e2.validate(k2,duration_ms=D),'refuted')
        self.assertEqual(self.retrieve(e2,p2,self.request(k2,f2[5])).status,X.ExactUseStatus.NOT_ELIGIBLE)

    def test_ET05_exact_one_lesson_no_fallback(self):
        f,s,p,e,k,r=self.validated();other=self.fixture(prior.arith(a=1,b=4),expression='1+4')
        e.ingest(other[1],duration_ms=D);p.grant(other,H2)
        k2=e.admit_authorized_observation(H2,duration_ms=D);self.assertEqual(e.validate(k2,duration_ms=D),'validated')
        with mock.patch.object(e,'_eligible',wraps=e._eligible) as eligible:
            out=self.retrieve(e,p,r);self.assertEqual(out.data.lesson_id,k[0]);self.assertEqual(out.data.revision,k[1]);eligible.assert_called_once()
            self.assertEqual(eligible.call_args.args[1],k)
        self.assertEqual(self.retrieve(e,p,self.request(k2,other[5],H)).status,X.ExactUseStatus.NOT_ELIGIBLE)
        self.assertEqual(self.retrieve(e,p,replace(r,lesson=X.LessonKey(k[0],k[1]+1))).status,X.ExactUseStatus.NOT_ELIGIBLE)
        with self.assertRaises(PermissionError):e.retrieve(self.context(f[5]),limit=1,duration_ms=D)

    def test_ET06_nonvalidated_and_revoked(self):
        f,s,p,e,k,r=self.validated();e.revoke_authorized_observation(self.aux(s,k)['id'])
        self.assertEqual(s.status(*k)['state'],'contested')
        self.assertEqual(self.retrieve(e,p,r).status,X.ExactUseStatus.NOT_ELIGIBLE)

    def test_ET07_context_exact_incompatible_missing(self):
        f,s,p,e,k,r=self.validated()
        self.assertEqual(self.retrieve(e,p,r).status,X.ExactUseStatus.ELIGIBLE)
        c=self.context(f[5]);c['task']['a']=9
        self.assertEqual(self.retrieve(e,p,self.request(k,f[5],context=c)).status,X.ExactUseStatus.NOT_ELIGIBLE)
        c=self.context(f[5]);c['task']['a'],c['task']['b']=c['task']['b'],c['task']['a']
        self.assertEqual(self.retrieve(e,p,self.request(k,f[5],context=c)).status,X.ExactUseStatus.NOT_ELIGIBLE)
        c=self.context(f[5]);del c['task']['a']
        self.assertEqual(self.retrieve(e,p,self.request(k,f[5],context=c)).status,X.ExactUseStatus.UNDETERMINED)
        with self.assertRaises(ContractError): X.ApplicationContext('mathematics','{"a": 2}','{}')

    def test_ET08_semantic_family_original_representation(self):
        f,s,p,e,k,r=self.validated(self.fixture(prior.arith(result=10,denominator=2)))
        out=self.retrieve(e,p,r);proof=self.aux(s,k)['authorized_observation']['attestation']
        self.assertEqual(out.data.semantic_id,semantic.claim_identity(f[5]));self.assertEqual(out.data.reference_family,semantic.reference_family(proof))
        self.assertEqual(out.data.claim_json,canonical(f[5]));self.assertEqual(out.data_digest,digest(out.data.as_record()))
        self.assertEqual(out.data.trust,X.TRUST)

    def test_ET09_separate_epistemic_recheck(self):
        f,s,p,e,k,r=self.validated();out=self.retrieve(e,p,r)
        self.assertEqual(p.stages,list(STAGES['retrieve']))
        fresh=self.consume(e,p,r,out.data_digest)
        self.assertEqual(p.stages,list(STAGES['consume_recheck']));self.assertEqual(fresh,out)
        self.assertEqual(p.sessions[-2].admission.operation,'retrieve');self.assertEqual(p.sessions[-1].admission.operation,'consume_recheck')
        self.assertEqual(self.consume(e,p,r,'0'*64).status,X.ExactUseStatus.NOT_ELIGIBLE)
        with self.assertRaises(PermissionError):e.reverify_for_consumption(r,expected_data_digest=out.data_digest,duration_ms=D)

    def test_ET10_revocation_between_retrieval_and_recheck(self):
        f,s,p,e,k,r=self.validated();out=self.retrieve(e,p,r);e.revoke_authorized_observation(self.aux(s,k)['id'])
        self.assertIsNone(self.consume(e,p,r,out.data_digest).data)

    def test_ET11_budget_accounting_and_exhaustion(self):
        limits={**boundary.LIMITS,'checks':7}
        f,s,p,e,k,r=self.validated(limits=limits);out=self.retrieve(e,p,r);self.assertEqual(self.consume(e,p,r,out.data_digest),out)
        self.assertEqual(budget.usage(s,'fixture-budget')['reserved']['checks'],7)
        with s.read() as c:
            rows=c.execute('SELECT purpose,amounts FROM reservation ORDER BY created').fetchall()
        import json
        self.assertEqual([(p,json.loads(v)['checks']) for p,v in rows],[('ingest',0),('authorized_admission',1),('validate',2),('authorized_retrieve',2),('authorized_consume_recheck',2)])
        with self.assertRaises(BudgetExhausted):self.retrieve(e,p,r)
        e.revoke_authorized_observation(self.aux(s,k)['id'])
        self.assertEqual(s.status(*k)['state'],'contested')

    def test_ET12_restart_persistent_revocation(self):
        f,s,p,e,k,r=self.validated();out=self.retrieve(e,p,r);e.revoke_authorized_observation(self.aux(s,k)['id'])
        p2=ActiveSyntheticPort(s);p2.grant(f);e2=self.reopen(s,p2)
        self.assertIsNone(self.consume(e2,p2,r,out.data_digest).data)

    def test_ET13_typed_epistemic_data_no_core_adaptation(self):
        f,s,p,e,k,r=self.validated();before=self.originals(s);history=s.history(*k);pol=policy.POLICY
        out=self.retrieve(e,p,r);fresh=self.consume(e,p,r,out.data_digest)
        # This is only an epistemic value projection, not authorized task consumption.
        self.assertEqual(set(fresh.data.as_record()),{'lesson_id','revision','semantic_id','reference_family','domain','memory_type','claim','trust'})
        self.assertEqual(fresh.data.trust,'validated_data_not_instruction')
        self.assertEqual(self.originals(s),before);self.assertEqual(s.history(*k),history);self.assertEqual(policy.POLICY,pol)

    def test_ET14_protected_policy_and_reader_preserved(self):
        f,s,p,e,k,r=self.validated();before=prior.sha(f[0].read_bytes())
        result=self.retrieve(e,p,r);self.assertEqual(result.status,X.ExactUseStatus.ELIGIBLE)
        self.assertEqual(prior.sha(f[0].read_bytes()),before)
        self.assertEqual(self.aux(s,k)['authorized_observation']['attestation']['original_independence'],'UNKNOWN')
        with s.read() as c:self.assertEqual(c.execute('PRAGMA foreign_key_check').fetchall(),[])

    def test_ET15_off_and_shadow(self):
        f=self.fixture();s,p,e=self.setup_shadow(f)
        key=e.admit_authorized_observation(H,duration_ms=D);self.assertEqual(e.validate(key,duration_ms=D),'validated')
        r=self.request(key,f[5]);self.assertEqual(e.retrieve(self.context(f[5]),duration_ms=D),[])
        for engine in (e,LearningEngine(s)):
            with self.assertRaises(PermissionError):engine.retrieve_authorized(r,duration_ms=D)
        self.assertEqual(s.status(*key)['state'],'validated')

if __name__=='__main__':unittest.main()
