"""Offline resource diagnostics with mocked measurements only."""
import unittest
from unittest.mock import patch

import nexus_ornith_resources as diag


class OrnithResourceTests(unittest.TestCase):
    def sample(self, ram, vram):
        with patch.object(diag, 'sample_free_ram_mb', return_value=ram) as a, \
             patch.object(diag, 'sample_gpu', return_value={'vram_mb': vram}) as b:
            result = diag.diagnose_resources()
        a.assert_called_once_with()
        b.assert_called_once_with()
        self.assertFalse(result['inference_performed'])
        self.assertFalse(result['hardware_admission_confirmed'])
        return result

    def test_within_limits_is_snapshot_only(self):
        result = self.sample(3800, 5200)
        self.assertEqual(result['status'], 'SNAPSHOT_WITHIN_LIMITS')
        self.assertEqual(result['free_ram_mb'], 3800)
        self.assertEqual(result['used_vram_mb'], 5200)
        self.assertEqual(len(result['policy_hash']), 64)

    def test_missing_measurements_are_unknown(self):
        for ram, vram in ((None, 5200), (3800, None), (None, None)):
            with self.subTest(ram=ram, vram=vram):
                result = self.sample(ram, vram)
                self.assertEqual(result['status'], 'UNKNOWN')
                self.assertEqual(result['reason'], 'MEASUREMENT_UNAVAILABLE')

    def test_measured_limit_failure_overrides_unknown(self):
        for ram, vram, reason in ((512, None, 'INSUFFICIENT_RAM'),
                                  (None, 6500, 'VRAM_BUDGET_EXCEEDED')):
            with self.subTest(reason=reason):
                result = self.sample(ram, vram)
                self.assertEqual(result['status'], 'BLOCKED')
                self.assertEqual(result['reason'], reason)

    def test_invalid_measurement_is_blocked(self):
        result = self.sample(3800, float('nan'))
        self.assertEqual(result['status'], 'BLOCKED')
        self.assertEqual(result['reason'], 'INVALID_RESOURCE_READING')
        self.assertIsNone(result['used_vram_mb'])

    def test_probe_exception_is_blocked(self):
        with patch.object(diag, 'sample_free_ram_mb', side_effect=OSError('fixture')):
            result = diag.diagnose_resources()
        self.assertEqual(result['status'], 'BLOCKED')
        self.assertEqual(result['reason'], 'RESOURCE_PROBE_FAILED')

    def test_default_cli_does_not_sample(self):
        with patch('sys.argv', ['resources']), patch.object(diag, 'diagnose_resources') as run, patch('sys.stdout'):
            self.assertEqual(diag.main(), 0)
        run.assert_not_called()

    def test_explicit_check_returns_nonzero_when_unknown(self):
        with patch('sys.argv', ['resources', '--check']), \
             patch.object(diag, 'diagnose_resources', return_value={'status': 'UNKNOWN'}), patch('sys.stdout'):
            self.assertEqual(diag.main(), 1)


if __name__ == '__main__':
    unittest.main()
