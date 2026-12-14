"""Integrated offline evidence review, not a live executor qualification."""
import copy
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from aml.provider_readiness import review
from aml.continuity_status import assess
from nexus_governance import check_ollama_fallback_eligibility
from nexus_ui.report_diagnostic import audit_reports, report_index
from test_cco_continuity import fixture
from test_gemini_fixture import body


class IntegratedReviewTests(unittest.TestCase):
    def candidate_review(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'fixture.json'
            raw = body()
            path.write_bytes(raw)
            result = review([('gemini', path)], remaining=500, reserve=100,
                            inventory={'gemini_key_present': True})
            self.assertEqual(path.read_bytes(), raw)
        self.assertEqual(result['gemini_declared_capacity'], 20)
        row = next(r for r in result['candidates'] if r['provider'] == 'gemini')
        self.assertEqual(row['static_state'], 'STATIC_PASS')
        self.assertEqual(row['runtime_availability'], 'UNKNOWN')
        self.assertFalse(row['operational_qualified'])
        self.assertFalse(result['approval_boundary']['fallback_authorized_by_review'])
        self.assertIsNone(result['selected_executor'])
        return result

    def test_candidate_pass_does_not_resolve_uncertain_original(self):
        self.candidate_review()
        snapshot = fixture(counts={'UNCERTAIN': 1}, receipt={'outcome': 'UNCERTAIN'})
        before = copy.deepcopy(snapshot)
        self.assertEqual(assess(snapshot)['phase'], 'RECONCILE')
        with patch('nexus_governance.preflight_local_execution') as preflight:
            allowed, _ = check_ollama_fallback_eligibility(
                {'agent': 'CODEX'}, None, 'read-only', initial_state_uncertain=True)
        self.assertFalse(allowed)
        preflight.assert_not_called()
        self.assertEqual(snapshot, before)

    def test_existing_unconfirmed_report_is_not_closed_by_candidate_pass(self):
        self.candidate_review()
        missions = [{'id': 'M1', 'state': 'RESULT_READY', 'updated': 2}]
        reports = [{'ok': True, 'report_id': 'R1', 'mission_ids': ['M1'],
                    'result_versions': {'M1': 2}, 'phase': 'TRANSMISSION_INITIATED'}]
        before = copy.deepcopy((missions, reports))
        self.assertEqual(audit_reports(missions, reports)['cases'], {'M1': 'UNCONFIRMED'})
        snapshot = fixture(counts={'RESULT_READY': 1}, roadmap_completed=True)
        self.assertEqual(assess(snapshot)['phase'], 'COMPLETION_CONFLICT')
        self.assertEqual((missions, reports), before)

    def test_stop_preserved_with_unresolved_evidence(self):
        self.candidate_review()
        snapshot = fixture(enabled=False, counts={'UNCERTAIN': 1, 'RESULT_READY': 1})
        before = copy.deepcopy(snapshot)
        result = assess(snapshot)
        self.assertEqual(result['phase'], 'STOPPED')
        self.assertFalse(result['draft'])
        self.assertEqual(snapshot, before)

    def test_invalid_report_visible_without_erasing_valid_candidate_id(self):
        self.candidate_review()
        raw = json.dumps({'id': 'R1', 'mission_ids': ['M1']})
        rows = [('deferred_report:R1', raw),
                ('confirmed_report:R2', '{"id":"R2","id":"R3","mission_ids":["M1"]}')]
        before = copy.deepcopy(rows)
        ids, invalid = report_index(rows, '', {'M1'})
        self.assertEqual(ids, ['R1'])
        self.assertEqual([r['report_id'] for r in invalid], ['R2'])
        self.assertEqual(rows, before)


if __name__ == '__main__':
    unittest.main()
