"""Executable integration of the independent learning components with fixtures."""
from copy import deepcopy
import time
from unittest import mock
from test_learning_core import Base, Reader, Provider, claim, ev, exp, context, proposal, DURATION
from learning_core import (LearningEngine, Mode, ArithmeticObservationExtractor,
                           process_batch, budget, policy)


def observed(c):
    return {'kind':'reported_arithmetic_result','claim':c}


class TestBatch(Base):
    def run_batch(self, reader, engine=None, provider=None, **kw):
        return process_batch(engine or self.engine, reader, provider or ArithmeticObservationExtractor(),
                             execution_idle=True, duration_ms=DURATION, **kw)

    def test_end_to_end_true_false_ai_only(self):
        true, false, ai = claim(), claim(2,3,6), claim(4,4,8)
        evidence=[ev('true',true),ev('false',false),ev('ai',ai,kind='AI_OPINION')]
        episodes=[exp(i+2,[e],observations=[observed(c)]) for i,(e,c) in enumerate(zip(evidence,[true,false,ai]))]
        result=self.run_batch(Reader(episodes=episodes,evidence=evidence))
        self.assertEqual(result['imported'],3)
        self.assertEqual(result['proposals'],3)
        self.assertEqual(result['decisions'],{'validated':1,'refuted':1,'uncertain':1})
        self.assertEqual(len(self.engine.retrieve(context(),duration_ms=DURATION)),1)
        self.assertEqual(self.active().retrieve(context(false),duration_ms=DURATION)[0]['claim'],true)
        self.assertEqual(self.active().retrieve(context(ai),duration_ms=DURATION),[])

    def test_unknown_observations_do_not_generate(self):
        e=ev('e'); r=Reader(episodes=[exp(2,[e],observations=['arbitrary narrative',{'kind':'wrong','claim':claim()}])],evidence=[e])
        self.assertEqual(self.run_batch(r)['proposals'],0)
        self.assertEqual(self.store.pending_opportunities(),[])

    def test_no_invented_or_unanchored_claim(self):
        e=ev('e',claim()); r=Reader(episodes=[exp(2,[e],observations=[observed(claim(10,10,20))])],evidence=[e])
        self.assertEqual(self.run_batch(r)['proposals'],0)

    def test_duplicate_observation_only_one_candidate(self):
        e=ev('e'); r=Reader(episodes=[exp(2,[e],observations=[observed(claim()),observed(claim())])],evidence=[e])
        self.assertEqual(self.run_batch(r)['proposals'],1)

    def test_observe_only(self):
        e=ev('e'); engine=LearningEngine(self.store,mode=Mode.OBSERVE,budget_id='fixture-budget')
        result=self.run_batch(Reader(episodes=[exp(2,[e],observations=[observed(claim())])],evidence=[e]),engine=engine)
        self.assertEqual(result['stop'],'observe_only'); self.assertEqual(self.store.counts()['lesson'],0)
        self.assertEqual(self.store.pending_opportunities(),[])

    def test_off_does_not_read(self):
        r=Reader(); result=process_batch(LearningEngine(self.store),r,ArithmeticObservationExtractor(),execution_idle=False,duration_ms=DURATION)
        self.assertEqual(result['stop'],'off'); self.assertEqual(r.called,0)

    def test_idle_required(self):
        r=Reader()
        with self.assertRaises(PermissionError): process_batch(self.engine,r,ArithmeticObservationExtractor(),execution_idle=False,duration_ms=DURATION)
        self.assertEqual(r.called,0)

    def test_live_provider_blocked(self):
        r=Reader(); p=Provider([]); p.live=True
        with self.assertRaises(PermissionError): self.run_batch(r,provider=p)
        self.assertEqual(r.called,0); self.assertEqual(p.called,0)

    def test_resumes_saved_candidate(self):
        key,_,_=self.propose(); r=Reader(after=self.cursor,next_cursor=self.cursor)
        result=self.run_batch(r)
        self.assertEqual(result['decisions'],{'validated':1})
        self.assertEqual(self.store.status(*key)['state'],'validated')

    def test_budget_exhaustion_preserves_saved_candidate(self):
        key,_,_=self.propose()
        limits={'milliseconds':3*DURATION,'checks':0}
        budget.initialize(self.store,'small-batch',total=limits,execution_reserved={},learning=limits,deadline=time.time()+300)
        engine=LearningEngine(self.store,mode=Mode.ACTIVE,active_authorized=True,budget_id='small-batch',baseline_id='baseline',isolated_experiment=True)
        result=self.run_batch(Reader(after=self.cursor,next_cursor=self.cursor),engine=engine)
        self.assertEqual(result['stop'],'budget_exhausted'); self.assertEqual(self.store.status(*key)['state'],'candidate')

    def test_audit_and_retention(self):
        key,_,_=self.propose(); item=self.store.inspect_lesson(*key)
        self.assertEqual(item['retention'],'candidate'); self.assertEqual(item['decision']['state'],'candidate')
        self.engine.validate(key,duration_ms=DURATION)
        self.assertEqual(self.store.inspect_lesson(*key)['retention'],'consolidated')
        events=self.store.audit_events(limit=1)
        self.assertEqual(events[0]['event'],'ingest'); self.assertEqual(self.store.audit_events(after=events[0]['seq']),[])

    def test_disputed_experience_not_promoted(self):
        key,_,_=self.propose(exp_extra={'epistemic_status':'CONTESTED'})
        self.assertEqual(self.engine.validate(key,duration_ms=DURATION),'uncertain')
        self.assertEqual(self.active().retrieve(context(),duration_ms=DURATION),[])

    def test_reference_dc_resistor_validates_only_exact_scope(self):
        c={'kind':'ideal_dc_resistor','voltage_mv':12000,'resistance_ohm':1000,
           'current_ma_numerator':12,'current_ma_denominator':1}
        e=ev('dc',c); observation={'kind':'reported_dc_resistor_result','claim':c}
        result=self.run_batch(Reader(episodes=[exp(2,[e],context={'domain':'electrical_engineering'},observations=[observation])],evidence=[e]))
        self.assertEqual(result['decisions'],{'validated':1})
        ctx={'domain':'electrical_engineering','conditions':{'circuit':'single_ideal_linear_resistor','regime':'dc_steady_state'},
             'task':{'kind':'ideal_dc_resistor','voltage_mv':12000,'resistance_ohm':1000}}
        self.assertEqual(self.active().retrieve(ctx,duration_ms=DURATION)[0]['claim'],c)
        changed=deepcopy(ctx); changed['conditions']['regime']='ac'; self.assertEqual(self.active().retrieve(changed,duration_ms=DURATION),[])
        changed=deepcopy(ctx); changed['task']['resistance_ohm']=2000; self.assertEqual(self.active().retrieve(changed,duration_ms=DURATION),[])
        changed=deepcopy(ctx); del changed['conditions']['regime']; self.assertEqual(self.active().retrieve(changed,duration_ms=DURATION),[])

    def test_dc_reference_independent_vectors(self):
        for v,r,i,d,expected in [(12000,1000,12,1,True),(12000,1000,13,1,False),
                                 (1000,3000,1,3,True),(-1500,1000,-3,2,True),
                                 (12000,0,12,1,None),(12000,-1000,12,1,None),
                                 (True,1000,1,1,None)]:
            c={'kind':'ideal_dc_resistor','voltage_mv':v,'resistance_ohm':r,
               'current_ma_numerator':i,'current_ma_denominator':d}
            self.assertIs(policy.evaluate_dc_resistor(c),expected)

    def test_admin_revocation_available_without_learning_budget(self):
        key,_,_=self.propose(validate=True)
        off=LearningEngine(self.store,mode=Mode.OFF)
        with self.assertRaises(PermissionError): off.revoke_policy(policy.POLICY[:3],reason_code='untrusted')
        self.assertIn(key,off.revoke_policy(policy.POLICY[:3],reason_code='fixture_emergency',operator_authorized=True))
        self.assertEqual(self.store.status(*key)['state'],'contested')
        self.assertEqual(self.active().retrieve(context(),duration_ms=DURATION),[])

    def test_extractor_does_not_consult_truth_evaluator(self):
        c=claim(2,3,99); e=ev('false',c)
        episode=exp(2,[e],observations=[observed(c)])
        with mock.patch('learning_core.policy.evaluate_arithmetic',side_effect=AssertionError('extractor must not ask oracle')):
            proposals=ArithmeticObservationExtractor().propose(episode,[e],{}, {})
        self.assertEqual(len(proposals),1)
        self.assertEqual(proposals[0]['claim'],c)

    def test_auto_counterrecord_and_readtime_guard(self):
        key,_,_=self.propose(validate=True); counter=self.counter(key,claim())
        # Ingestion alone does not pretend an evaluation took place, but the
        # retrieval gate must not use a premise with a pending credible conflict.
        self.assertEqual(self.store.status(*key)['state'],'validated')
        self.assertEqual(self.active().retrieve(context(),duration_ms=DURATION),[])
        result=self.engine.review_counterrecords(duration_ms=DURATION)
        self.assertEqual(result,{'reviewed':1,'credible':1})
        self.assertEqual(self.store.status(*key)['state'],'contested')
        self.assertEqual(self.engine.review_counterrecords(duration_ms=DURATION),{'reviewed':0,'credible':0})
        self.engine.resolve_contradiction(key,(counter['id'],counter['revision']),reason_code='fixture_review',operator_authorized=True,duration_ms=DURATION)
        self.assertEqual(self.engine.validate(key,duration_ms=DURATION),'validated')
        self.assertEqual(len(self.active().retrieve(context(),duration_ms=DURATION)),1)

    def test_auto_counterrecord_same_origin_no_suspend(self):
        key,_,es=self.propose(validate=True); self.counter(key,claim(),origin=es[0]['semantic_origins'][0])
        self.assertEqual(len(self.active().retrieve(context(),duration_ms=DURATION)),1)
        self.assertEqual(self.engine.review_counterrecords(duration_ms=DURATION),{'reviewed':1,'credible':0})
        self.assertEqual(self.store.status(*key)['state'],'validated')

    def test_batch_counterrecord_review(self):
        key,_,_=self.propose(validate=True); self.counter(key,claim())
        result=self.run_batch(Reader(after=self.cursor,next_cursor=self.cursor))
        self.assertEqual(result['counterrecords'],{'reviewed':1,'credible':1})
        self.assertEqual(self.store.status(*key)['state'],'contested')

    def test_ordinary_verification_does_not_flood_counter_scan(self):
        key,_,_=self.propose(validate=True)
        # The records lack a trusted negative attestation, even though their
        # metadata calls them independent verifications.
        records=[ev('ordinary:'+str(i),kind='INDEPENDENT_VERIFICATION') for i in range(110)]
        self.page(evidence=records)
        self.assertEqual(self.engine.review_counterrecords(duration_ms=DURATION),{'reviewed':0,'credible':0})
        self.assertEqual(len(self.active().retrieve(context(),duration_ms=DURATION)),1)

    def test_v1_to_v2_migration_preserves_data(self):
        import sqlite3
        from contextlib import closing
        from learning_core import LearningStore
        key,episode,evidence=self.propose(validate=True)
        v1=self.root/'historical-learning.sqlite'
        with closing(sqlite3.connect(self.store.path)) as src, closing(sqlite3.connect(v1)) as dest:
            src.backup(dest)
            with dest:
                dest.execute('DROP TABLE learning_scope')
                dest.execute('DROP TABLE counter_review')
                dest.execute('DROP TABLE lesson_claim')
                dest.execute('DROP INDEX evidence_claim_digest')
                dest.execute('PRAGMA user_version=1')
        migrated=LearningStore(v1)
        self.assertEqual(migrated.counts(),self.store.counts())
        self.assertEqual(migrated.history(*key),self.store.history(*key))
        with migrated.read() as c:
            self.assertEqual(c.execute('PRAGMA user_version').fetchone()[0],3)
            self.assertEqual(c.execute('SELECT claim_digest FROM lesson_claim WHERE id=? AND rev=?',key).fetchone()[0],evidence[0]['claim_digest'])
            self.assertEqual(c.execute('PRAGMA foreign_key_check').fetchall(),[])
        with self.assertRaises(sqlite3.IntegrityError):
            with migrated.transaction() as c: c.execute('DELETE FROM lesson_claim')

    def test_v1_migration_rolls_back_on_invalid_record(self):
        import sqlite3
        from contextlib import closing
        from learning_core import LearningStore, ContractError
        key,_,_=self.propose(validate=True)
        v1=self.root/'damaged-learning.sqlite'
        with closing(sqlite3.connect(self.store.path)) as src, closing(sqlite3.connect(v1)) as dest:
            src.backup(dest)
            with dest:
                dest.execute('DROP TABLE learning_scope')
                dest.execute('DROP TABLE counter_review'); dest.execute('DROP TABLE lesson_claim'); dest.execute('DROP INDEX evidence_claim_digest')
                dest.execute('PRAGMA user_version=1')
                dest.execute('DROP TRIGGER protect_lesson_update'); dest.execute("UPDATE lesson SET digest='invalid'")
        with self.assertRaises(ContractError): LearningStore(v1)
        with closing(sqlite3.connect(v1)) as c:
            self.assertEqual(c.execute('PRAGMA user_version').fetchone()[0],1)
            self.assertIsNone(c.execute("SELECT 1 FROM sqlite_master WHERE name='lesson_claim'").fetchone())
