"""Deterministic AML-10 resource checks; no physical model loading or inference."""
from pathlib import Path
import unittest
from unittest.mock import Mock, patch

from aml.contracts import TerminalState
from aml.models.profiles import ProfileManager
from aml.models.resources import ResourceOptimizer
import test_aml_workflow_qualification as workflow_fixture


class ResourceQualificationTests(unittest.TestCase):
    def setUp(self):
        self.policy = ProfileManager(Path(__file__).parent / 'config' / 'aml').load_resource_policy()

    def test_valid_readings_and_warm_start(self):
        opt = ResourceOptimizer(self.policy, free_ram_fn=lambda: 2048, vram_fn=lambda: 5200)
        first = opt.prepare_inference('ornith:9b')
        second = opt.prepare_inference('ornith:9b')
        self.assertTrue(first.ok and first.cold_start)
        self.assertTrue(second.ok and not second.cold_start)
        self.assertEqual(second.used_vram_mb, 5200)

    def test_invalid_readings_block_without_exception(self):
        for value in (float('nan'), float('inf'), -1, True, '5200', 10**400):
            for field in ('free_ram_fn', 'vram_fn'):
                with self.subTest(value=str(value)[:20], field=field):
                    opt = ResourceOptimizer(self.policy, **{field: lambda: value})
                    snap = opt.prepare_inference('ornith:9b')
                    self.assertFalse(snap.ok)
                    self.assertEqual(snap.reason_code, 'INVALID_RESOURCE_READING')
                    self.assertIsNone(opt.active_model)

    def test_probe_failure_blocks(self):
        opt = ResourceOptimizer(self.policy, free_ram_fn=Mock(side_effect=OSError('fixture')))
        snap = opt.prepare_inference('ornith:9b')
        self.assertFalse(snap.ok)
        self.assertEqual(snap.reason_code, 'RESOURCE_PROBE_FAILED')
        self.assertIsNone(opt.active_model)

    def test_failed_unload_preserves_previous_model(self):
        unload = Mock(side_effect=RuntimeError('fixture'))
        opt = ResourceOptimizer(self.policy, unload_fn=unload)
        self.assertTrue(opt.prepare_inference('ornith:9b').ok)
        snap = opt.prepare_inference('gemma4:e4b')
        self.assertFalse(snap.ok)
        self.assertEqual(snap.reason_code, 'MODEL_UNLOAD_FAILED')
        self.assertEqual(opt.active_model, 'ornith:9b')
        self.assertEqual(opt.unloaded_models, ())
        unload.assert_called_once_with('ornith:9b')

    def test_successful_unload_precedes_sampling(self):
        readings = {'vram': 5200}
        def unload(_):
            readings['vram'] = 800
        opt = ResourceOptimizer(self.policy, unload_fn=unload, vram_fn=lambda: readings['vram'])
        self.assertTrue(opt.prepare_inference('ornith:9b').ok)
        readings['vram'] = 6500
        snap = opt.prepare_inference('gemma4:e4b')
        self.assertTrue(snap.ok)
        self.assertEqual(snap.used_vram_mb, 800)
        self.assertEqual(opt.unloaded_models, ('ornith:9b',))

    def test_missing_probes_remain_unknown_in_synthetic_mode(self):
        opt = ResourceOptimizer(self.policy)
        snap = opt.prepare_inference('ornith:9b')
        self.assertTrue(snap.ok)
        self.assertIsNone(snap.free_ram_mb)
        self.assertIsNone(snap.used_vram_mb)
        self.assertTrue(opt.prepare_inference('gemma4:e4b').ok)
        opt.release_active()
        self.assertIsNone(opt.active_model)
        self.assertEqual(opt.unloaded_models, ())

    def test_real_thresholds_remain_unchanged(self):
        for probes, code in (({'free_ram_fn': lambda: 512}, 'INSUFFICIENT_RAM'),
                             ({'vram_fn': lambda: 6500}, 'VRAM_BUDGET_EXCEEDED')):
            with self.subTest(code=code):
                snap = ResourceOptimizer(self.policy, **probes).prepare_inference('ornith:9b')
                self.assertFalse(snap.ok)
                self.assertEqual(snap.reason_code, code)

    def test_runtime_stops_before_model_call_on_invalid_reading(self):
        def factory(policy):
            return ResourceOptimizer(policy, vram_fn=lambda: float('nan'))
        with patch.object(workflow_fixture, 'ResourceOptimizer', side_effect=factory):
            art, sim, client = workflow_fixture.WorkflowQualificationTests().run_case([{'tool': 'done'}], steps=1)
        self.assertEqual(art.terminal_state, TerminalState.BLOCKED)
        self.assertEqual(art.block_reason_category, 'RESOURCE_BLOCK')
        self.assertEqual(art.model_calls, 0)
        self.assertFalse(art.protocol_completed)
        client.chat.assert_not_called()
        sim.assert_not_called()


if __name__ == '__main__':
    unittest.main()
