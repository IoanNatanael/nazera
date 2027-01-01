"""Ordinary make_plan response normalization, actual parser/validator, no effects."""
import importlib.util
import json
from pathlib import Path
import sys
from types import ModuleType
import unittest
from unittest.mock import Mock,patch

ROOT=Path(__file__).resolve().parents[1]


def load(name,path):
    spec=importlib.util.spec_from_file_location(name,path)
    module=importlib.util.module_from_spec(spec);sys.modules[name]=module
    spec.loader.exec_module(module);return module


class Tests(unittest.TestCase):
    def setUp(self):
        # Profile, provider, storage and action ports are explicit inert stubs.
        # Both parse implementations and classic make_plan/validate_plan are
        # loaded from actual sources, under separate test-only module names.
        names=('gemini_api','research_tools','quotas','python_lab','external_providers','tool_ecosystem',
               'data_engine','semantic_memory','execution_authority','safe_artifacts','export_guard','storage_paths')
        stubs={n:ModuleType(n) for n in names}
        stubs['storage_paths'].workspace_data=Mock(side_effect=AssertionError('no profile'))
        stubs['storage_paths'].user_data_root=Mock(side_effect=AssertionError('no profile'))
        stubs['python_lab'].status=Mock(return_value={'ready':False})
        stubs['export_guard'].checked_record=lambda value:json.dumps(value,ensure_ascii=False,allow_nan=False).encode('utf-8','strict').decode('utf-8')
        stubs['gemini_api'].routed=Mock(side_effect=AssertionError('no provider'))
        self.authority=stubs['execution_authority']
        self.m={'id':'a'*12,'mode':'live','goal':'Synthetic ordinary plan','providers':[],
                'status':'planning','advisor':False,'profile':'balanced','budget':10}
        self.authority.classic_state=Mock(return_value=self.m.copy())
        self.enterContext(patch.dict(sys.modules,stubs))
        self.neutral=load('nz746_neutral_parser',ROOT/'intelligence_lab.py');sys.modules['intelligence_lab']=self.neutral
        self.engine=load('nz746_actual_classic_engine',ROOT/'engine.py')

    def plan(self):
        one=dict(id='one',title='One',prompt='First',provider='ollama',deps=[])
        two=dict(id='two',title='Two',prompt='Second',provider='ollama',deps=['one'])
        return {'tasks':[one,two]}

    def retry(self,bad):
        good=json.dumps(self.plan())
        with patch.object(self.engine,'classic_model',side_effect=[bad,good]) as leaf, \
             patch.object(self.engine,'local_plan_prompt',side_effect=lambda m,prompt:prompt):
            tasks=self.engine.make_plan(self.m.copy())
        self.assertEqual([x['id'] for x in tasks],['one','two'])
        self.assertEqual(leaf.call_count,2)
        self.assertIn('Corectează formatul:',leaf.call_args_list[1].args[1])
        self.authority.classic_state.assert_called_once_with(self.m['id'])

    def test_duplicate_provider_is_not_silently_overwritten(self):
        raw=json.dumps(self.plan()).replace('"provider": "ollama"','"provider": "gemini", "provider": "ollama"',1)
        self.retry(raw)

    def test_duplicate_tasks_is_not_silently_overwritten(self):
        raw=json.dumps(self.plan()).replace('"tasks":','"tasks": [], "tasks":',1)
        self.retry(raw)

    def test_non_json_fence_rejected_and_retried(self):
        self.retry('```python\n'+json.dumps(self.plan())+'\n```')

    def test_valid_json_and_exact_json_fence_remain_accepted(self):
        for raw in (json.dumps(self.plan()),'```JSON\n'+json.dumps(self.plan())+'\n```'):
            with self.subTest(raw=raw),patch.object(self.engine,'classic_model',return_value=raw) as leaf, \
                 patch.object(self.engine,'local_plan_prompt',side_effect=lambda m,prompt:prompt):
                tasks=self.engine.make_plan(self.m.copy())
                self.assertEqual([x['id'] for x in tasks],['one','two']);leaf.assert_called_once()

    def test_three_malformed_responses_stop_at_existing_bound(self):
        raw=json.dumps(self.plan()).replace('"tasks":','"tasks": [], "tasks":',1)
        with patch.object(self.engine,'classic_model',return_value=raw) as leaf, \
             patch.object(self.engine,'local_plan_prompt',side_effect=lambda m,prompt:prompt):
            with self.assertRaisesRegex(ValueError,'Plan invalid după trei încercări'):
                self.engine.make_plan(self.m.copy())
            self.assertEqual(leaf.call_count,3)

    def test_numeric_overflow_and_unpaired_surrogate_refused_without_raw_retry(self):
        raw=json.dumps(self.plan())
        cases=(raw.replace('"tasks":','"extra": NaN, "tasks":',1),
               raw.replace('"tasks":','"extra": 1e309, "tasks":',1),
               raw.replace('"First"','"private-synthetic-marker\\ud800"',1))
        for bad in cases:
            with self.subTest(bad=bad),patch.object(self.engine,'classic_model',side_effect=[bad,raw]) as leaf, \
                 patch.object(self.engine,'local_plan_prompt',side_effect=lambda m,prompt:prompt):
                self.assertEqual(len(self.engine.make_plan(self.m.copy())),2)
                self.assertEqual(leaf.call_count,2)
                self.assertNotIn('private-synthetic-marker',leaf.call_args_list[1].args[1])
                self.assertIn('Corectează formatul:',leaf.call_args_list[1].args[1])

    def test_parity_with_neutral_object_and_fence_contract(self):
        raw=json.dumps(self.plan())
        cases=(raw,'```\n'+raw+'\n```','```JSON\n'+raw+'\n```',
               '```python\n'+raw+'\n```','~~~json\n'+raw+'\n~~~',
               raw.replace('"tasks":','"tasks": [], "tasks":',1),
               raw.replace('"tasks":','"extra": Infinity, "tasks":',1),'[]','not JSON')
        for text in cases:
            with self.subTest(text=text):
                try:expected=self.neutral.parse(text)
                except ValueError:
                    with self.assertRaises(ValueError):self.engine.parse_json(text)
                else:self.assertEqual(self.engine.parse_json(text),expected)
