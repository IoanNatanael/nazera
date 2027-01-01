"""Synthetic regressions for secondary journal and learning token-shape gates."""
import unittest

from experience_journal import _label, action_summary
from learning_core.contract import ContractError, check_safe, identifier


class SecondarySecretShapeTests(unittest.TestCase):
    def cases(self):
        # Construct inert repetitive sentinel strings without literal token values.
        for prefix, body in (('nvapi-', 'Z0_' * 8), ('gsk_', 'Z0' * 24),
                             ('hf_', 'Z0' * 17), ('xapp-', '1-A0-' * 6)):
            yield prefix, body

    def reject_all(self, value):
        self.assertIsNone(_label(value))
        with self.assertRaises(ContractError):
            identifier(value)
        with self.assertRaises(ContractError):
            check_safe({'outer': [{'summary': value}]})
        with self.assertRaises(ContractError):
            check_safe({'outer': {value: 'ordinary'}})

    def test_explicit_shapes_rejected_by_both_boundaries(self):
        for prefix, body in self.cases():
            with self.subTest(family=prefix):
                self.reject_all(prefix + body)

    def test_case_insensitive_and_composite_boundaries(self):
        for prefix, body in self.cases():
            for join in ('record:', 'record_', 'record-', 'record.'):
                with self.subTest(family=prefix, separator=join):
                    self.reject_all(join + prefix.upper() + body)
            with self.assertRaises(ContractError):
                check_safe({'summary': '(provider returned ' + prefix + body + ')'})

    def test_minimum_length_is_exact_and_short_labels_survive(self):
        for prefix, _ in self.cases():
            with self.subTest(family=prefix):
                short = prefix + 'A' * 19
                if prefix == 'gsk_':
                    # Legacy journal substring sk_ already rejects all gsk_ lengths.
                    self.assertIsNone(_label(short))
                else:
                    self.assertEqual(_label(short), short)
                self.assertEqual(identifier(short), short)
                check_safe({'summary': short})
                self.reject_all(prefix + 'A' * 20)

    def test_non_token_names_remain_legal(self):
        for value in ('nvidia/qwen', 'groq_model', 'hf_hub', 'xapp-worker',
                      'nvapi-driver-version', 'template:calculation-2',
                      'myhf_' + 'A' * 24):
            self.assertEqual(_label(value), value)
            if '/' not in value:
                self.assertEqual(identifier(value), value)
            check_safe({'summary': value})

    def test_journal_projection_drops_token_shaped_parameters_and_labels(self):
        for prefix, body in self.cases():
            suspect = prefix + body
            result = action_summary({'kind': 'simulate', 'args': {
                'model': suspect, 'parameters': {'normal': 3, suspect: 5}},
                'evidence': [], 'route': 'local', 'fingerprint': 'synthetic'})['args']
            self.assertEqual(result['parameters'], {'normal': 3})
            self.assertIsNone(result['model'])

    def test_legacy_rejections_still_apply(self):
        self.assertIsNone(_label('password'))
        self.assertIsNone(_label('sk-' + 'A' * 15))
        with self.assertRaises(ContractError):
            check_safe({'summary': 'Authorization: Bearer synthetic-value'})
        with self.assertRaises(ContractError):
            check_safe({'api_key': 'synthetic-value'})
