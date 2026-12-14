"""Read-only candidate status tests; no real inference or hardware access."""
from http.client import IncompleteRead
import unittest
from unittest.mock import call, patch

import nexus_ornith_status as diag


class GemmaCPUStatusTests(unittest.TestCase):
    def test_exact_candidate_endpoint_and_alias(self):
        with patch.object(diag, '_get_status', side_effect=[
                (200, {'status': 'ok'}), (200, {'data': [{'id': diag.GEMMA_CPU_MODEL}]})]) as get:
            result = diag.diagnose_gemma_cpu()
        self.assertEqual(get.call_args_list, [call('/health', base_url=diag.GEMMA_CPU_URL),
                                              call('/v1/models', base_url=diag.GEMMA_CPU_URL)])
        self.assertEqual(result['status'], 'SERVER_REPORTED_READY')
        self.assertTrue(result['candidate_only'])
        for field in ('cpu_placement_verified', 'fallback_activated', 'production_ready',
                      'inference_performed', 'model_identity_verified'):
            self.assertFalse(result[field])
        self.assertIsNone(result['slot_available'])

    def test_ornith_alias_does_not_qualify_gemma(self):
        with patch.object(diag, '_get_status', side_effect=[
                (200, {'status': 'ok'}), (200, {'data': [{'id': diag.ORNITH_MODEL}]})]):
            result = diag.diagnose_gemma_cpu()
        self.assertEqual(result['reason'], 'ALIAS_NOT_LISTED')
        self.assertFalse(result['model_alias_listed'])

    def test_candidate_failure_does_not_contact_ornith(self):
        with patch.object(diag, '_get_status', side_effect=TimeoutError) as get:
            result = diag.diagnose_gemma_cpu()
        get.assert_called_once_with('/health', base_url=diag.GEMMA_CPU_URL)
        self.assertEqual(result['status'], 'UNKNOWN')
        self.assertFalse(result['fallback_activated'])

    def test_incomplete_http_response_is_unknown(self):
        with patch.object(diag, '_get_status', side_effect=IncompleteRead(b'')):
            result = diag.diagnose_gemma_cpu()
        self.assertEqual(result['status'], 'UNKNOWN')
        self.assertEqual(result['reason'], 'DIAGNOSTIC_REQUEST_FAILED')

    def test_explicit_cli_selects_only_gemma(self):
        with patch('sys.argv', ['status', '--check-gemma']), patch('sys.stdout'), \
             patch.object(diag, 'diagnose_gemma_cpu', return_value={'status': 'UNKNOWN'}) as gemma, \
             patch.object(diag, 'diagnose_runtime') as ornith:
            self.assertEqual(diag.main(), 1)
        gemma.assert_called_once_with()
        ornith.assert_not_called()

    def test_default_cli_never_queries_candidate(self):
        with patch('sys.argv', ['status']), patch('sys.stdout'), \
             patch.object(diag, 'diagnose_gemma_cpu') as gemma:
            self.assertEqual(diag.main(), 0)
        gemma.assert_not_called()


if __name__ == '__main__':
    unittest.main()
