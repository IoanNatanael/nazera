"""Read-only approval evidence and existing refusal paths; no execution."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from aml.provider_readiness import review
from nexus_governance import check_ollama_fallback_eligibility
from test_gemini_fixture import body


class ApprovalBoundaryTests(unittest.TestCase):
    def assert_review_only(self, result):
        boundary = result['approval_boundary']
        self.assertEqual(boundary['mission_authorization'], 'NOT_EVALUATED')
        self.assertEqual(boundary['previous_executor_outcome'], 'NOT_EVALUATED')
        self.assertFalse(boundary['approval_granted_by_review'])
        self.assertFalse(boundary['fallback_authorized_by_review'])
        self.assertIsNone(result['selected_executor'])
        self.assertFalse(result['automatic_selection'])

    def test_inventory_alone_cannot_grant_approval(self):
        self.assert_review_only(review([], inventory={}))

    def test_static_pass_and_declared_capacity_do_not_grant_approval(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'fixture.json'
            path.write_bytes(body())
            result = review([('gemini', path)], remaining=500,
                            inventory={'gemini_key_present': True})
        self.assertEqual(result['gemini_declared_capacity'], 25)
        self.assertEqual(next(r for r in result['candidates'] if r['provider'] == 'gemini')['static_state'], 'STATIC_PASS')
        self.assert_review_only(result)

    def test_asserted_inventory_authority_is_ignored(self):
        self.assert_review_only(review([], inventory={
            'opencode_detected': True,
            'approval_granted_by_review': True,
            'fallback_authorized_by_review': True,
            'previous_executor_outcome': 'CONFIRMED',
        }))

    def test_existing_uncertain_outcome_refuses_substitution(self):
        with patch('nexus_governance.preflight_local_execution') as preflight:
            ok, _ = check_ollama_fallback_eligibility({'agent': 'CODEX'}, None,
                                                       'read-only', initial_state_uncertain=True)
        self.assertFalse(ok)
        preflight.assert_not_called()

    def test_existing_nemotron_mandate_refuses_substitution(self):
        with patch('nexus_governance.preflight_local_execution') as preflight:
            ok, _ = check_ollama_fallback_eligibility({'agent': 'NEMOTRON'}, None, 'read-only')
        self.assertFalse(ok)
        preflight.assert_not_called()


if __name__ == '__main__':
    unittest.main()
