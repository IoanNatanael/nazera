"""Actual ordinary planner rejects DAG edges its guarded execution cannot consume."""
import json
import unittest
from unittest.mock import patch
import engine as e
import export_guard

class PreflightTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.object(export_guard,'known_secrets',return_value=set()))
        self.enterContext(patch.object(e.python_lab,'status',return_value={'ready':False}))
        self.cloud=self.enterContext(patch.object(e.gemini_api,'routed',side_effect=AssertionError('no provider')))
        self.addCleanup(self.cloud.assert_not_called)
        self.m={'id':'a'*12,'mode':'live','goal':'Synthetic ordinary plan','providers':['research','python'],
                'status':'planning','advisor':False,'profile':'balanced','budget':10}
        self.enterContext(patch.object(e.authority,'classic_state',return_value=self.m.copy()))
        self.enterContext(patch.object(e,'local_plan_prompt',side_effect=lambda m,prompt:prompt))

    def plan(self,provider='python',deps=None):
        first=dict(id='one',title='One',prompt='First',provider='ollama',deps=[])
        second=dict(id='two',title='Two',prompt='Second',provider=provider,deps=['one'] if deps is None else deps)
        if provider=='python':second['params']={'altitudes_m':[100,20000],'wind_ms':None}
        return {'tasks':[first,second]}

    def test_exact_impossible_research_or_isa_dependency_denied(self):
        for provider in ('research','python'):
            with self.subTest(provider=provider):
                with self.assertRaisesRegex(ValueError,'fără dependențe'):e.validate_plan(self.plan(provider),self.m['providers'])

    def test_independent_nontext_and_text_consumers_unchanged(self):
        for provider in ('research','python'):
            with self.subTest(provider=provider):
                raw=self.plan(provider,[])
                raw['tasks'].append(dict(id='three',title='Three',prompt='Summarize',provider='ollama',deps=['two']))
                tasks=e.validate_plan(raw,self.m['providers'])
                self.assertEqual(tasks[1]['deps'],[]);self.assertEqual(tasks[2]['deps'],['two'])
                self.assertEqual(tasks[1]['provider'],provider)

    def test_planner_retries_locally_once_for_invalid_edge(self):
        bad=json.dumps(self.plan());good=json.dumps(self.plan('python',[]))
        with patch.object(e,'classic_model',side_effect=[bad,good]) as leaf:
            tasks=e.make_plan(self.m.copy())
        self.assertEqual(tasks[1]['deps'],[]);self.assertEqual(leaf.call_count,2)
        self.assertIn('Corectează formatul:',leaf.call_args_list[1].args[1])

    def test_retry_bound_and_historical_demo_unchanged(self):
        with patch.object(e,'classic_model',return_value=json.dumps(self.plan('research'))) as leaf:
            with self.assertRaisesRegex(ValueError,'Plan invalid după trei încercări'):e.make_plan(self.m.copy())
            self.assertEqual(leaf.call_count,3)
        with patch.object(e,'classic_model',side_effect=AssertionError('demo model forbidden')) as leaf:
            demo=e.make_plan({**self.m,'mode':'demo','providers':[]})
            leaf.assert_not_called()
        self.assertEqual([x['id'] for x in demo],['scope','model','review','report'])

    def test_existing_consented_advisor_invalid_edge_retries_only_locally(self):
        m={**self.m,'advisor':True,'providers':['gemini','research','python'],'models':['fixture-advisor']}
        m['advisor_consent']=e._advisor_binding(m)
        self.assertIsNotNone(m['advisor_consent'])
        bad=json.dumps(self.plan('research'));good=json.dumps(self.plan('research',[]))
        with patch.object(e.authority,'classic_state',return_value=m.copy()), \
             patch.object(e.authority,'control') as ledger, \
             patch.object(e,'log'), \
             patch.object(e.gemini_api,'routed',return_value=(bad,'fixture-advisor',[])) as inert_advisor, \
             patch.object(e,'classic_model',return_value=good) as inert_local:
            ledger.return_value.grant_exists.return_value=True
            tasks=e.make_plan(m)
            self.assertEqual(tasks[1]['deps'],[])
            inert_advisor.assert_called_once();inert_local.assert_called_once()
            self.assertNotIn('Corectează formatul:',inert_advisor.call_args.args[0])
            self.assertIn('Corectează formatul:',inert_local.call_args.args[1])
