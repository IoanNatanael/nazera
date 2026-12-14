"""Offline status semantics; no provider contact or executor invocation."""
import unittest
from unittest.mock import Mock

from aml.provider_qualification import candidate_inventory
from aml.provider_readiness import review


class ExecutorStatusTests(unittest.TestCase):
    def row(self, result, label):
        return next(r for r in result['candidates'] if r['provider'] == label)

    def test_absence_and_missing_observation_are_distinct(self):
        for inventory, expected in (({}, 'UNKNOWN'),
                                    ({'opencode_detected': False}, 'BINARY_NOT_DETECTED'),
                                    ({'opencode_detected': True}, 'BINARY_PRESENT'),
                                    ({'opencode_detected': 'yes'}, 'UNKNOWN')):
            with self.subTest(inventory=inventory):
                row = self.row(review([], inventory=inventory), 'opencode')
                self.assertEqual(row['local_presence'], expected)
                self.assertEqual(row['runtime_availability'], 'UNKNOWN')
                self.assertFalse(row['operational_qualified'])
                self.assertEqual('LOCAL_PREREQUISITE_UNKNOWN' in row['gaps'], expected == 'UNKNOWN')

    def test_key_presence_never_means_available(self):
        row = self.row(review([], inventory={'gemini_key_present': True}, remaining=500), 'gemini')
        self.assertEqual(row['local_presence'], 'KEY_PRESENT')
        self.assertEqual(row['runtime_availability'], 'UNKNOWN')
        self.assertFalse(row['operational_qualified'])

    def test_missing_inventory_does_not_assert_missing_key(self):
        row = self.row(review([], inventory={}), 'gemini')
        self.assertEqual(row['local_presence'], 'UNKNOWN')
        self.assertIn('LOCAL_PREREQUISITE_UNKNOWN', row['gaps'])
        self.assertNotIn('LOCAL_PREREQUISITE_NOT_DETECTED', row['gaps'])

    def test_failed_local_lookup_preserves_unknown(self):
        lookup = Mock(side_effect=OSError('fixture'))
        inventory = candidate_inventory({}, which=lookup)
        lookup.assert_called_once_with('opencode')
        self.assertIsNone(inventory['opencode_detected'])
        self.assertFalse(inventory['gemini_key_present'])
        row = self.row(review([], inventory=inventory), 'opencode')
        self.assertEqual(row['local_presence'], 'UNKNOWN')

    def test_malformed_key_is_not_detected_as_present(self):
        for value in (None, True, 123, [], {}):
            with self.subTest(value=value):
                inventory = candidate_inventory({'GEMINI_API_KEY': value}, which=lambda _: None)
                self.assertIsNone(inventory['gemini_key_present'])

    def test_unchecked_candidates_have_unknown_runtime(self):
        result = review([], inventory={})
        self.assertEqual(result['schema_version'], '1.2')
        for label in ('codex', 'ollama', 'groq', 'nvidia', 'openrouter'):
            row = self.row(result, label)
            self.assertEqual(row['local_presence'], 'NOT_CHECKED')
            self.assertEqual(row['runtime_availability'], 'UNKNOWN')
        self.assertIsNone(result['selected_executor'])
        self.assertFalse(result['automatic_selection'])


if __name__ == '__main__':
    unittest.main()
