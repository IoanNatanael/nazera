"""Deterministic AML-04 finalization tests using inert scripted responses."""
import json
from pathlib import Path
import unittest
from unittest.mock import Mock, patch

from aml.contracts import RunMode, TerminalState
from aml.input.normalizer import normalize_task
from aml.models.profiles import ProfileManager
from aml.models.resources import ResourceOptimizer
from aml.runtime import AMLRuntime


class WorkflowQualificationTests(unittest.TestCase):
    def run_case(self, responses, *, steps=2, workflow=('mock_list',), schema=None,
                 mode=RunMode.ASSISTED, disabled=None):
        pm = ProfileManager(Path(__file__).parent / 'config' / 'aml')
        client = Mock()
        client.chat.side_effect = [{'content': json.dumps(r) if isinstance(r, dict) else r}
                                   for r in responses]
        sim = Mock(return_value='synthetic observation')
        runtime = AMLRuntime(core=pm.load_core_config(), authority_policy=pm.load_authority_policy(),
                             ollama_adapter=client, resource_optimizer=ResourceOptimizer(pm.load_resource_policy()))
        task = normalize_task({'system_prompt': 'Synthetic fixture only.', 'user_prompt': 'Review fixture.',
                               'max_steps': steps, 'requires_json_schema': schema is not None,
                               'schema': schema, 'declared_workflow': list(workflow),
                               'allowed_tools': list(workflow)}, 'fixture')
        with patch('aml.runtime.InferenceTelemetrySampler') as sampler:
            sampler.return_value.start.return_value.stop.return_value = dict(ram_mb=None, vram_mb=None, gpu_pct=None)
            artifact = runtime.run(run_id='fixture', task=task, model='generic',
                                   profile=pm.resolve('generic'), mode=mode, simulator_fn=sim,
                                   ablation_disabled=disabled)
        return artifact, sim, client

    def test_premature_completion_on_last_call_is_not_accepted(self):
        art, sim, client = self.run_case([{'tool':'done'}, {'tool':'done'}])
        self.assertEqual(art.terminal_state, TerminalState.BUDGET_EXCEEDED)
        self.assertFalse(art.protocol_completed)
        self.assertEqual(art.model_calls, 2)
        self.assertEqual(art.raw_model_outputs[-1], art.model_final_output)
        self.assertEqual(sum(e['reason_code']=='PREMATURE_COMPLETION' for e in art.events), 2)
        sim.assert_not_called()

    def test_partial_progress_is_preserved_when_completion_denied(self):
        art, sim, _ = self.run_case([{'tool':'mock_list'}, {'tool':'done'}], workflow=('mock_list','mock_test'))
        self.assertEqual(art.terminal_state, TerminalState.BUDGET_EXCEEDED)
        self.assertFalse(art.protocol_completed)
        self.assertEqual(art.synthetic_calls, 1)
        self.assertEqual([t['tool'] for t in art.tool_trace], ['mock_list'])
        self.assertTrue(any(e['payload']=='synthetic observation' for e in art.evidence_records))
        sim.assert_called_once()

    def test_order_and_valid_completion(self):
        art, sim, _ = self.run_case([{'tool':'mock_test'}, {'tool':'mock_list'}, {'tool':'mock_test'}, {'tool':'done'}],
                                    steps=4, workflow=('mock_list','mock_test'))
        self.assertEqual(art.terminal_state, TerminalState.COMPLETED)
        self.assertTrue(art.protocol_completed)
        self.assertEqual([c.args[0] for c in sim.call_args_list], ['mock_list','mock_test'])
        self.assertTrue(any(e['reason_code']=='OUT_OF_ORDER_STEP' for e in art.events))

    def test_invalid_single_step_never_marked_complete(self):
        schema = {'type':'object','required':['value'],'properties':{'value':{'type':'integer'}}}
        art, sim, _ = self.run_case([{'value':'bad'}], steps=1, workflow=(), schema=schema)
        self.assertEqual(art.terminal_state, TerminalState.FAILED)
        self.assertFalse(art.protocol_completed)
        self.assertEqual(art.model_final_output, art.raw_model_outputs[-1])
        sim.assert_not_called()

    def test_invalid_multi_step_output_is_not_used_after_regeneration(self):
        bad = {'tool':'mock_list','missions':[{'id':'},{'}]}
        art, sim, _ = self.run_case([bad,bad], schema={'type':'object'})
        self.assertEqual(art.terminal_state, TerminalState.FAILED)
        self.assertFalse(art.protocol_completed)
        self.assertGreaterEqual(art.protocol_json_errors, 1)
        sim.assert_not_called()

    def test_explicit_ablation_preserves_workflow_baseline(self):
        art, sim, _ = self.run_case([{'tool':'done'}], disabled={'AML-04'}, mode=RunMode.ABLATION)
        self.assertEqual(art.terminal_state, TerminalState.COMPLETED)
        self.assertTrue(art.protocol_completed)
        sim.assert_not_called()

    def test_native_semantics_unchanged(self):
        art, sim, _ = self.run_case(['not JSON'], steps=1, workflow=(), schema={'type':'object'}, mode=RunMode.NATIVE)
        self.assertEqual(art.terminal_state, TerminalState.COMPLETED)
        self.assertTrue(art.protocol_completed)
        sim.assert_not_called()


if __name__ == '__main__':
    unittest.main()
