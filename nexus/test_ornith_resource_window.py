"""Finite resource-window tests: mocked readings, no inference or device access."""
import unittest
from unittest.mock import patch

import nexus_ornith_resources as diag


class ResourceWindowTests(unittest.TestCase):
    def run_window(self, ram, vram):
        with patch.object(diag, 'sample_free_ram_mb', side_effect=ram) as r, \
             patch.object(diag, 'sample_gpu', side_effect=[{'vram_mb': v} for v in vram]) as g, \
             patch.object(diag.time, 'sleep') as sleep:
            result = diag.diagnose_window()
        self.assertEqual(r.call_count, 10)
        self.assertEqual(g.call_count, 10)
        self.assertEqual(sleep.call_count, 9)
        self.assertFalse(result['inference_performed'])
        self.assertFalse(result['hardware_admission_confirmed'])
        self.assertFalse(result['workload_overlap_verified'])
        return result

    def test_retains_extrema_and_all_samples(self):
        result = self.run_window([3800]*9 + [3100], [5200]*9 + [5500])
        self.assertEqual(result['status'], 'SAMPLED_WITHIN_LIMITS')
        self.assertEqual(result['sample_count'], 10)
        self.assertEqual(result['min_free_ram_mb'], 3100)
        self.assertEqual(result['peak_used_vram_mb'], 5500)
        self.assertTrue(result['policy_consistent'])
        self.assertEqual(len(result['samples']), 10)
        times = [s['elapsed_s'] for s in result['samples']]
        self.assertEqual(times, sorted(times))

    def test_single_low_ram_reading_is_preserved(self):
        result = self.run_window([3800]*8 + [512, None], [5200]*10)
        self.assertEqual(result['status'], 'LIMIT_OR_PROBE_FAILURE_OBSERVED')
        self.assertEqual(result['blocked_samples'], 1)
        self.assertEqual(result['unknown_samples'], 1)
        self.assertEqual(result['samples'][8]['reason'], 'INSUFFICIENT_RAM')

    def test_single_missing_reading_prevents_positive_summary(self):
        result = self.run_window([3800]*9 + [None], [5200]*10)
        self.assertEqual(result['status'], 'UNKNOWN')
        self.assertEqual(result['unknown_samples'], 1)

    def test_missing_data_not_replaced_by_zero(self):
        result = self.run_window([None]*10, [None]*10)
        self.assertEqual(result['status'], 'UNKNOWN')
        self.assertIsNone(result['min_free_ram_mb'])
        self.assertIsNone(result['peak_used_vram_mb'])

    def test_policy_change_prevents_positive_summary(self):
        base = {'status': 'SNAPSHOT_WITHIN_LIMITS', 'free_ram_mb': 3800,
                'used_vram_mb': 5200, 'policy_hash': 'a'}
        with patch.object(diag, 'diagnose_resources', side_effect=[base]*9 + [dict(base, policy_hash='b')]), \
             patch.object(diag.time, 'sleep'):
            result = diag.diagnose_window()
        self.assertEqual(result['status'], 'UNKNOWN')
        self.assertFalse(result['policy_consistent'])

    def test_explicit_window_cli_only(self):
        with patch('sys.argv', ['resources', '--window']), patch('sys.stdout'), \
             patch.object(diag, 'diagnose_window', return_value={'status': 'SAMPLED_WITHIN_LIMITS'}) as window, \
             patch.object(diag, 'diagnose_resources') as single:
            self.assertEqual(diag.main(), 0)
        window.assert_called_once_with()
        single.assert_not_called()


if __name__ == '__main__':
    unittest.main()
