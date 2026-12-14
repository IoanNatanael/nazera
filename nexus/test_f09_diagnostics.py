"""Read-only combined diagnostic contract with mocked measurements."""
import unittest
from unittest.mock import patch

import nexus_f09_diagnostics as diag


class F09DiagnosticsTests(unittest.TestCase):
    def run_case(self, primary='SERVER_REPORTED_READY', resources='SNAPSHOT_WITHIN_LIMITS',
                 candidate='SERVER_REPORTED_READY', include=False):
        with patch.object(diag, 'diagnose_runtime', return_value={'status': primary}) as ornith, \
             patch.object(diag, 'diagnose_resources', return_value={'status': resources}) as hardware, \
             patch.object(diag, 'diagnose_gemma_cpu', return_value={'status': candidate}) as gemma:
            result = diag.collect(include_gemma=include)
        ornith.assert_called_once_with()
        hardware.assert_called_once_with()
        if include:
            gemma.assert_called_once_with()
        else:
            gemma.assert_not_called()
        for field in ('sampling_atomic', 'slot_reserved', 'hardware_admission_confirmed',
                      'production_ready', 'inference_performed', 'fallback_activated'):
            self.assertFalse(result[field])
        return result

    def test_primary_positive_is_observation_only(self):
        result = self.run_case()
        self.assertEqual(result['status'], 'PRIMARY_OBSERVATIONS_OK')
        self.assertEqual(result['gemma_candidate']['status'], 'NOT_REQUESTED')
        self.assertEqual(result['schema_version'], '1.0')

    def test_candidate_cannot_replace_unavailable_primary(self):
        result = self.run_case(primary='NOT_READY', include=True)
        self.assertEqual(result['status'], 'LIMIT_OR_NOT_READY_OBSERVED')
        self.assertEqual(result['gemma_candidate']['status'], 'SERVER_REPORTED_READY')

    def test_unknown_primary_or_hardware_is_not_positive(self):
        for primary, resources in (('UNKNOWN', 'SNAPSHOT_WITHIN_LIMITS'),
                                   ('SERVER_REPORTED_READY', 'UNKNOWN')):
            with self.subTest(primary=primary, resources=resources):
                self.assertEqual(self.run_case(primary=primary, resources=resources,
                                               include=True)['status'], 'UNKNOWN')

    def test_resource_block_dominates_unknown_primary(self):
        result = self.run_case(primary='UNKNOWN', resources='BLOCKED')
        self.assertEqual(result['status'], 'LIMIT_OR_NOT_READY_OBSERVED')

    def test_optional_candidate_failure_does_not_change_primary_observation(self):
        result = self.run_case(candidate='NOT_READY', include=True)
        self.assertEqual(result['status'], 'PRIMARY_OBSERVATIONS_OK')
        self.assertEqual(result['gemma_candidate']['status'], 'NOT_READY')

    def test_config_error_preserves_primary_observation(self):
        with patch.object(diag, 'diagnose_runtime', return_value={'status': 'SERVER_REPORTED_READY'}), \
             patch.object(diag, 'diagnose_resources', side_effect=ValueError('fixture')):
            result = diag.collect()
        self.assertEqual(result['status'], 'UNKNOWN')
        self.assertEqual(result['ornith']['status'], 'SERVER_REPORTED_READY')
        self.assertEqual(result['resources']['reason'], 'RESOURCE_CONFIG_ERROR')

    def test_no_arguments_or_candidate_without_check_do_not_probe(self):
        with patch.object(diag, 'collect') as collect, patch('sys.stdout'), patch('sys.stderr'):
            with patch('sys.argv', ['diag']):
                self.assertEqual(diag.main(), 0)
            with patch('sys.argv', ['diag', '--include-gemma']), self.assertRaises(SystemExit):
                diag.main()
        collect.assert_not_called()

    def test_cli_explicit_candidate_and_negative_exit(self):
        with patch('sys.argv', ['diag', '--check', '--include-gemma']), patch('sys.stdout'), \
             patch.object(diag, 'collect', return_value={'status': 'UNKNOWN'}) as collect:
            self.assertEqual(diag.main(), 1)
        collect.assert_called_once_with(include_gemma=True)


if __name__ == '__main__':
    unittest.main()
