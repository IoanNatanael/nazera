"""CP04 functional controls: bounded identity and fixture profile separation.

No product activation, real authority, network, provider or adversarial
qualification. Original standalone fixtures are retained.
"""
from copy import deepcopy
import unittest
import time

import test_learning_authorized_admission as boundary
import test_learning_evidence_adapter as prior
import test_learning_core as fixture
from learning_core import LearningEngine, LearningStore, Mode, budget, policy
from learning_core import authorized, semantic
from learning_core.contract import digest, ContractError, canonical


class SemanticIdentityTests(unittest.TestCase):
    def test_exact_rational_representation(self):
        a=prior.arith(result=5); b=prior.arith(result=10,denominator=2)
        self.assertNotEqual(digest(a),digest(b))
        self.assertEqual(semantic.claim_identity(a),semantic.claim_identity(b))
        self.assertNotEqual(semantic.claim_identity(a),semantic.claim_identity(prior.arith(result=6)))
        self.assertEqual(semantic.claim_identity(prior.arith(a=0,b=0,result=0)),
                         semantic.claim_identity(prior.arith(a=0,b=0,result=0,denominator=7)))
        self.assertEqual(semantic.claim_identity(prior.arith(a=-4,b=1,result=-3)),
                         semantic.claim_identity(prior.arith(a=-4,b=1,result=-9,denominator=3)))

    def test_only_commutative_operations_group_swapped_inputs(self):
        for op,result in [('add',5),('mul',6)]:
            with self.subTest(op=op):
                self.assertEqual(semantic.claim_identity(prior.arith(a=2,b=3,result=result,op=op)),
                                 semantic.claim_identity(prior.arith(a=3,b=2,result=result,op=op)))
        for op in ('sub','div'):
            with self.subTest(op=op):
                self.assertNotEqual(semantic.claim_identity(prior.arith(a=2,b=3,result=1,op=op)),
                                    semantic.claim_identity(prior.arith(a=3,b=2,result=1,op=op)))
        self.assertNotEqual(semantic.claim_identity(prior.arith(a=1,b=4)),
                            semantic.claim_identity(prior.arith(a=2,b=3)))

    def test_dc_output_rational_not_scaled_input_equivalence(self):
        a=prior.dc(); b=prior.dc(24,2)
        self.assertEqual(semantic.claim_identity(a),semantic.claim_identity(b))
        changed={**a,'voltage_mv':24000,'resistance_ohm':2000}
        self.assertNotEqual(semantic.claim_identity(a),semantic.claim_identity(changed))
        self.assertNotEqual(semantic.claim_identity(a),semantic.claim_identity(prior.dc(13)))

    def test_unsupported_claims_have_no_semantic_key(self):
        for claim in ('2+3=5',{}, {'kind':'general_symbolic'},
                      prior.arith(denominator=0), prior.arith(a=True),
                      prior.arith(a=10**13),prior.arith(op='div',b=0),
                      {**prior.dc(),'resistance_ohm':0}):
            with self.subTest(claim=claim): self.assertIsNone(semantic.claim_identity(claim))

    def test_scope_and_record_representation_unchanged(self):
        p=fixture.proposal(prior.arith(result=10,denominator=2)); before=canonical(p)
        meta=semantic.describe(p)
        self.assertEqual(meta['claim_digest'],digest(p['claim']))
        self.assertEqual(meta['version'],'cle-semantic/1.0')
        self.assertEqual(canonical(p),before)
        other=deepcopy(p);other['applicability']['fixed']={'temperature':20}
        self.assertIsNone(semantic.lesson_identity(other))
        other=deepcopy(p);other['memory_type']='procedural'
        self.assertIsNone(semantic.lesson_identity(other))


class CP04FunctionalTests(unittest.TestCase):
    # Reuse the unchanged Boundary-01 setup only, not its test methods.
    setUp=boundary.BoundaryTests.setUp
    fixture=boundary.BoundaryTests.fixture
    setup_engine=boundary.BoundaryTests.setup_engine
    reopen=staticmethod(boundary.BoundaryTests.reopen)
    originals=staticmethod(boundary.BoundaryTests.originals)
    aux=staticmethod(boundary.BoundaryTests.aux)
    context=staticmethod(boundary.BoundaryTests.context)

    def admit_pair(self,first,second):
        store,port,engine=self.setup_engine(first)
        key1=engine.admit_authorized_observation(boundary.HANDLE,duration_ms=boundary.DURATION)
        engine.ingest(second[1],duration_ms=boundary.DURATION)
        port.grant(second,boundary.OTHER_HANDLE)
        key2=engine.admit_authorized_observation(boundary.OTHER_HANDLE,duration_ms=boundary.DURATION)
        return store,port,engine,key1,key2

    def check_distinct_records_shared_semantics(self,store,engine,key1,key2,f1,f2):
        self.assertNotEqual(key1[0],key2[0])
        a,b=self.aux(store,key1),self.aux(store,key2)
        self.assertNotEqual(a['id'],b['id'])
        self.assertNotEqual(a['claim_digest'],b['claim_digest'])
        records=[a['authorized_observation']['attestation'],b['authorized_observation']['attestation']]
        for record,f in zip(records,(f1,f2)):
            self.assertEqual(record['claim_json'],canonical(f[5]))
            self.assertEqual(record['original_independence'],'UNKNOWN')
        self.assertEqual(semantic.reference_family(records[0]),semantic.reference_family(records[1]))
        self.assertEqual(semantic.claim_identity(f1[5]),semantic.claim_identity(f2[5]))
        return a,b

    def test_equivalent_arithmetic_validation_and_revocation_are_distinct(self):
        f1=self.fixture(prior.arith()); f2=self.fixture(prior.arith(result=10,denominator=2))
        store,port,engine,k1,k2=self.admit_pair(f1,f2)
        originals=self.originals(store)
        a,b=self.check_distinct_records_shared_semantics(store,engine,k1,k2,f1,f2)
        self.assertEqual(a['semantic_origins'],b['semantic_origins'])
        for key in (k1,k2):
            self.assertEqual(store.status(*key)['state'],'candidate')
            self.assertEqual(engine.validate(key,duration_ms=boundary.DURATION),'validated')
        d1,d2=[store.status(*key)['details']['semantic'] for key in (k1,k2)]
        self.assertEqual(d1['semantic_id'],d2['semantic_id'])
        self.assertEqual(d1['reference_family'],d2['reference_family'])
        self.assertNotEqual(d1['claim_digest'],d2['claim_digest'])
        h2=store.history(*k2)
        engine.revoke_authorized_observation(a['id'])
        self.assertEqual(store.status(*k1)['state'],'contested')
        self.assertEqual(store.history(*k2),h2)
        self.assertEqual(engine.evaluate_applicability(k1,self.context(f1[5])),'not_applicable')
        self.assertEqual(engine.evaluate_applicability(k2,self.context(f2[5])),'applicable')
        self.assertFalse(any(x.get('event')=='semantic_refutation' for x in store.audit_events()))
        self.assertEqual(self.originals(store),originals)
        with store.read() as c:
            self.assertEqual(c.execute('PRAGMA user_version').fetchone(),(3,))
            self.assertEqual(c.execute('PRAGMA foreign_key_check').fetchall(),[])
        engine=self.reopen(store,port)
        self.assertEqual(engine.evaluate_applicability(k2,self.context(f2[5])),'applicable')
        self.assertEqual(engine.retrieve(self.context(f2[5]),duration_ms=boundary.DURATION),[])

    def test_commutative_group_preserves_exact_reference_and_applicability(self):
        f1=self.fixture(prior.arith()); f2=self.fixture(prior.arith(a=3,b=2),expression='3+2')
        store,port,engine,k1,k2=self.admit_pair(f1,f2)
        a,b=self.check_distinct_records_shared_semantics(store,engine,k1,k2,f1,f2)
        self.assertNotEqual(a['semantic_origins'],b['semantic_origins'])  # historical method input ordering
        for key in (k1,k2): self.assertEqual(engine.validate(key,duration_ms=boundary.DURATION),'validated')
        d1,d2=[store.status(*key)['details'] for key in (k1,k2)]
        self.assertEqual(d1['provenance']['reference_families'],d2['provenance']['reference_families'])
        self.assertNotEqual(d1['semantic']['reference_origin'],d2['semantic']['reference_origin'])
        self.assertEqual(engine.evaluate_applicability(k1,self.context(f2[5])),'not_applicable')
        self.assertEqual(engine.evaluate_applicability(k2,self.context(f2[5])),'applicable')

    def test_equivalent_dc_controls(self):
        f1=self.fixture(prior.dc(),expression='12000/1000',value=12.0,unit='mA')
        f2=self.fixture(prior.dc(24,2),expression='12000/1000',value=12.0,unit='mA')
        store,port,engine,k1,k2=self.admit_pair(f1,f2)
        self.check_distinct_records_shared_semantics(store,engine,k1,k2,f1,f2)
        for key in (k1,k2): self.assertEqual(engine.validate(key,duration_ms=boundary.DURATION),'validated')
        self.assertEqual(store.status(*k1)['details']['semantic']['semantic_id'],store.status(*k2)['details']['semantic']['semantic_id'])

    def test_refutation_of_equivalent_false_representations(self):
        f1=self.fixture(prior.arith(result=6),value=6.0)
        f2=self.fixture(prior.arith(result=12,denominator=2),value=6.0)
        store,port,engine,k1,k2=self.admit_pair(f1,f2)
        self.check_distinct_records_shared_semantics(store,engine,k1,k2,f1,f2)
        for key in (k1,k2): self.assertEqual(engine.validate(key,duration_ms=boundary.DURATION),'refuted')
        d1,d2=[store.status(*key)['details'] for key in (k1,k2)]
        self.assertEqual(d1['semantic_refutation'],d2['semantic_refutation'])
        self.assertEqual(d1['semantic_refutation'],d1['semantic']['semantic_id'])
        self.assertEqual(engine.evaluate_applicability(k1,self.context(f1[5])),'not_applicable')
        self.assertEqual(engine.evaluate_applicability(k2,self.context(f2[5])),'not_applicable')
        self.assertEqual(len([x for x in store.audit_events() if x['event']=='semantic_refutation']),2)

    def test_dc_refutation_equivalent_false_representations(self):
        f1=self.fixture(prior.dc(13),expression='12000/1000',value=13.0,unit='mA')
        f2=self.fixture(prior.dc(26,2),expression='12000/1000',value=13.0,unit='mA')
        store,port,engine,k1,k2=self.admit_pair(f1,f2)
        self.check_distinct_records_shared_semantics(store,engine,k1,k2,f1,f2)
        for key in (k1,k2): self.assertEqual(engine.validate(key,duration_ms=boundary.DURATION),'refuted')
        self.assertEqual(store.status(*k1)['details']['semantic_refutation'],store.status(*k2)['details']['semantic_refutation'])

    def test_semantic_metadata_replay_no_new_record(self):
        f=self.fixture(prior.arith(result=10,denominator=2))
        store,port,engine=self.setup_engine(f)
        key=engine.admit_authorized_observation(boundary.HANDLE,duration_ms=boundary.DURATION)
        body=store.inspect_lesson(*key)['lesson']; hist=store.history(*key)
        original=self.aux(store,key)
        engine=self.reopen(store,port)
        self.assertEqual(engine.admit_authorized_observation(boundary.HANDLE,duration_ms=boundary.DURATION),key)
        self.assertEqual(store.inspect_lesson(*key)['lesson'],body)
        self.assertEqual(store.history(*key),hist)
        self.assertEqual(self.aux(store,key),original)

    def make_standalone(self):
        store=LearningStore(self.root/'standalone.sqlite')
        budget.initialize(store,'fixture-budget',total=boundary.LIMITS,execution_reserved={},learning=boundary.LIMITS,deadline=time.time()+180)
        LearningEngine.record_baseline(store,{'id':'fixture-baseline','environment':'synthetic','commit':'37999df8','suite_id':'cp04-fixture',
            'suite_digest':'a'*64,'settings_digest':'b'*64,'model_versions':{},'instrument_versions':{},'budget':boundary.LIMITS,
            'learning_mode':'OFF','metrics':{'correctness':None,'completeness':None,'evidence_quality':None,
                'by_domain':{},'tokens':0,'cost_micros':0,'duration_ms':0}})
        engine=LearningEngine(store,mode=Mode.SHADOW,budget_id='fixture-budget',baseline_id='fixture-baseline',isolated_experiment=True)
        evidence=fixture.ev('fixture-cp04'); exp=fixture.exp(1,[evidence])
        engine.ingest(fixture.Reader(episodes=[exp],evidence=[evidence]),duration_ms=boundary.DURATION)
        engine.detect(duration_ms=boundary.DURATION)
        key,=engine.extract(fixture.Provider([fixture.proposal(fixture.claim(),[evidence])]),request={'milliseconds':boundary.DURATION})
        self.assertEqual(engine.validate(key,duration_ms=boundary.DURATION),'validated')
        self.assertEqual(engine.evaluate_applicability(key,fixture.context()),'applicable')
        return store,engine,key

    def test_existing_standalone_history_not_adoptable(self):
        store,standalone,key=self.make_standalone()
        original=store.history(*key); counts=store.counts(); ledger=budget.usage(store,'fixture-budget')
        with store.read() as c:
            with self.assertRaises(ContractError): authorized.require_journal_history(c)
        port=boundary.SyntheticPort(store)
        connected=self.reopen(store,port)
        self.assertEqual(connected.evaluate_applicability(key,fixture.context()),'not_applicable')
        with self.assertRaises(ContractError): connected.validate(key,duration_ms=boundary.DURATION)
        provider=fixture.Provider([])
        self.assertEqual(connected.detect(duration_ms=boundary.DURATION),0)
        self.assertEqual(connected.extract(provider,request={'milliseconds':boundary.DURATION}),[])
        self.assertEqual(provider.called,0)
        f=self.fixture();port.grant(f)
        with self.assertRaises(ContractError): connected.admit_authorized_observation(boundary.HANDLE,duration_ms=boundary.DURATION)
        self.assertEqual(f[3].reads,0)
        self.assertEqual(store.history(*key),original)
        self.assertEqual(store.counts(),counts)
        self.assertEqual(budget.usage(store,'fixture-budget'),ledger)
        self.assertEqual(standalone.evaluate_applicability(key,fixture.context()),'applicable')

    def test_journal_profile_structural_precondition_before_and_after_admission(self):
        f=self.fixture();store,port,engine=self.setup_engine(f)
        with store.read() as c: authorized.require_journal_history(c)
        key=engine.admit_authorized_observation(boundary.HANDLE,duration_ms=boundary.DURATION)
        self.assertEqual(engine.validate(key,duration_ms=boundary.DURATION),'validated')
        with store.read() as c: authorized.require_journal_history(c)
        engine.revoke_authorized_observation(self.aux(store,key)['id'])
        with store.read() as c: authorized.require_journal_history(c)
        self.assertEqual(engine.evaluate_applicability(key,self.context(f[5])),'not_applicable')


if __name__=='__main__': unittest.main()
