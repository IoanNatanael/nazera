"""Self-contained synthetic end-to-end demonstration. No network or user profile.

Run: python -B -m learning_core.demo
"""
from __future__ import annotations

from pathlib import Path
from tempfile import TemporaryDirectory
import json
import time

from . import LearningStore, LearningEngine, Mode, Page, ReferenceObservationExtractor, process_batch
from . import budget
from .contract import SCHEMA, digest, experience_id

SOURCE = 'synthetic-demo'


def _reference(e):
    return {'id':e['id'],'revision':e['revision']}


def _episode(seq, claim, domain, kind, evidence_kind):
    evidence = {'id':f'demo:evidence:{seq}','revision':1,'kind':evidence_kind,
                'access_class':'LEARNING_REDACTED','semantic_origins':[f'demo:origin:{seq}'],
                'dependencies':[],'lesson_dependencies':[],'provenance':'KNOWN',
                'independence':'CONFIRMED' if evidence_kind=='MATHEMATICAL' else 'UNKNOWN',
                'integrity_digest':digest(['synthetic-demo',seq,claim]),'integrity_verified':True,
                'claim_digest':digest(claim),'method_id':'demo_reference_observation',
                'criterion_id':'demo_reported_claim','verification_records':[]}
    mission = f'demo:mission:{seq}'
    episode = {'schema_version':SCHEMA,'source_id':SOURCE,'mission_id':mission,
               'id':experience_id(SOURCE,mission,seq),'revision':1,'started_event_seq':seq,
               'terminal_event_seq':seq+1,'action_status':'SUCCEEDED','mission_status':'COMPLETED',
               'epistemic_status':'SUPPORTED','causes':[],'legacy':False,'complete':True,
               'access_class':'LEARNING_REDACTED','evidence_refs':[_reference(evidence)],
               'context':{'domain':domain},'execution':{'instrument':'synthetic_fixture'},
               'resources':{'duration_ms':0},'observations':[{'kind':kind,'claim':claim}]}
    return episode,evidence


class SyntheticReader:
    source_id=SOURCE
    def __init__(self):
        samples = [
            ({'kind':'exact_arithmetic','op':'add','a':2,'b':3,'numerator':5,'denominator':1},
             'mathematics','reported_arithmetic_result','MATHEMATICAL'),
            ({'kind':'exact_arithmetic','op':'mul','a':2,'b':3,'numerator':7,'denominator':1},
             'mathematics','reported_arithmetic_result','MATHEMATICAL'),
            ({'kind':'exact_arithmetic','op':'add','a':4,'b':4,'numerator':8,'denominator':1},
             'mathematics','reported_arithmetic_result','AI_OPINION'),
            ({'kind':'ideal_dc_resistor','voltage_mv':12000,'resistance_ohm':1000,
              'current_ma_numerator':12,'current_ma_denominator':1},
             'electrical_engineering','reported_dc_resistor_result','MATHEMATICAL'),
        ]
        self.items=[_episode(i*2+1,*sample) for i,sample in enumerate(samples)]

    def read_after(self,cursor,limit):
        offset=int(cursor or '0'); rows=self.items[offset:offset+limit]
        return Page(SOURCE,cursor,str(offset+len(rows)),tuple(x[0] for x in rows),tuple(x[1] for x in rows))

    def get_experience(self,id,rev):
        return next((x[0] for x in self.items if (x[0]['id'],x[0]['revision'])==(id,rev)),None)

    def get_evidence(self,id,rev):
        return next((x[1] for x in self.items if (x[1]['id'],x[1]['revision'])==(id,rev)),None)


def main():
    with TemporaryDirectory(prefix='nazera-learning-demo-') as td:
        db_path=Path(td)/'learning.sqlite'; store=LearningStore(db_path)
        reader=SyntheticReader(); limits={'milliseconds':120000,'checks':30,'calls':0,'tokens':0,'cost_micros':0}
        budget.initialize(store,'demo-budget',total=limits,execution_reserved={},learning=limits,deadline=time.time()+180)
        baseline={'id':'synthetic-baseline','environment':'synthetic','commit':'b6a8c897',
            'suite_id':'learning-core-demo','suite_digest':digest(reader.items),'settings_digest':digest({'live':False}),
            'model_versions':{},'instrument_versions':{},'budget':limits,'learning_mode':'OFF',
            'metrics':{'correctness':None,'completeness':None,'evidence_quality':None,'by_domain':{},'tokens':0,'cost_micros':0,'duration_ms':0}}
        LearningEngine.record_baseline(store,baseline)
        shadow=LearningEngine(store,mode=Mode.SHADOW,budget_id='demo-budget',baseline_id='synthetic-baseline',isolated_experiment=True)
        report=process_batch(shadow,reader,ReferenceObservationExtractor(),execution_idle=True,duration_ms=2000)
        ctx={'domain':'electrical_engineering','conditions':{'circuit':'single_ideal_linear_resistor','regime':'dc_steady_state'},
             'task':{'kind':'ideal_dc_resistor','voltage_mv':12000,'resistance_ohm':1000}}
        shadow_hits=shadow.retrieve(ctx,duration_ms=2000)
        # Shadow history remains inaccessible to ACTIVE, even after restart.
        reopened=LearningStore(db_path)
        from .contract import ContractError
        try:
            LearningEngine(reopened,mode=Mode.ACTIVE,budget_id='demo-budget',baseline_id='synthetic-baseline',isolated_experiment=True,active_authorized=True)
        except ContractError:
            refused=True
        else:
            refused=False
        # An independently initialized ACTIVE experiment reprocesses input.
        active_store=LearningStore(Path(td)/'active.sqlite')
        budget.initialize(active_store,'demo-budget',total=limits,execution_reserved={},learning=limits,deadline=time.time()+180)
        LearningEngine.record_baseline(active_store,baseline)
        active=LearningEngine(active_store,mode=Mode.ACTIVE,budget_id='demo-budget',baseline_id='synthetic-baseline',isolated_experiment=True,active_authorized=True)
        active_report=process_batch(active,reader,ReferenceObservationExtractor(),execution_idle=True,duration_ms=2000)
        active=LearningEngine(LearningStore(active_store.path),mode=Mode.ACTIVE,budget_id='demo-budget',baseline_id='synthetic-baseline',isolated_experiment=True,active_authorized=True)
        hits=active.retrieve(ctx,duration_ms=2000)
        incompatible={**ctx,'conditions':{**ctx['conditions'],'regime':'ac'}}
        output={'environment':'synthetic; temporary database','batch':report,'shadow_retrieval':len(shadow_hits),
                'shadow_database_active_refused':refused,'independent_active_batch':active_report,
                'isolated_active_dc_retrieval_after_reopen':len(hits),
                'isolated_active_ac_retrieval':len(active.retrieve(incompatible,duration_ms=2000)),
                'claim':hits[0]['claim'] if hits else None,'counts_after_reopen':reopened.counts(),
                'learning_budget':budget.usage(reopened,'demo-budget')['reserved'],'live_ai_calls':0}
        print(json.dumps(output,indent=2,ensure_ascii=False))
        assert report['decisions']=={'validated':2,'refuted':1,'uncertain':1}
        assert refused and output['shadow_retrieval']==0 and output['isolated_active_dc_retrieval_after_reopen']==1 and output['isolated_active_ac_retrieval']==0
    return 0


if __name__=='__main__':
    raise SystemExit(main())
