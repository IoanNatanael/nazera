"""Deterministic AML-03 qualification; no inference or task execution."""
import json
import unittest
from aml.validation.structured import validate_structured_output as validate


def mission(mid='M-1', agent='worker-gpt-1'):
    return {'id': mid, 'agent': agent, 'scope': 'github-only', 'prompt': 'Fixture'}


def batch(*rows, **kw):
    return validate(json.dumps({'missions': list(rows)}), **kw)


class StructuredQualificationTests(unittest.TestCase):
    def test_normalization_keeps_original_and_identity(self):
        r = batch(mission())
        self.assertTrue(r.ok)
        self.assertEqual(r.parsed['missions'][0], mission())
        self.assertEqual(r.normalized['missions'][0], dict(mission(), agent='WORKER_GPT_I', scope='GITHUB_ONLY'))
        self.assertEqual(len(r.normalizations), 2)

    def test_malformed_identifiers_rejected_with_or_without_normalization(self):
        for mid in ('},{', '', ' M-1', 'A/B', 12, 'x'*49):
            for enabled in (True, False):
                with self.subTest(mid=mid, enabled=enabled):
                    r = batch(mission(mid), normalize_mission_aliases=enabled)
                    self.assertFalse(r.ok)
                    self.assertEqual(r.level_failed, 'L3')
                    self.assertIsNone(r.normalized)

    def test_duplicate_identifiers_case_insensitive(self):
        for enabled in (True, False):
            r = batch(mission('M-1'), mission('m-1'), normalize_mission_aliases=enabled)
            self.assertFalse(r.ok)
            self.assertEqual(r.level_failed, 'L3')

    def test_alias_disabled_preserves_valid_raw_object(self):
        r = batch(mission(), normalize_mission_aliases=False)
        self.assertTrue(r.ok)
        self.assertEqual(r.normalized, r.parsed)
        self.assertEqual(r.normalizations, ())

    def test_normalized_value_must_still_match_schema(self):
        r = validate('{"route_to":"COORDINATOR"}', {'type':'object', 'properties':{
            'route_to': {'enum':['COORDINATOR']}}})
        self.assertFalse(r.ok)
        self.assertIsNone(r.normalized)
        self.assertEqual(r.level_failed, 'L2')

    def test_single_fence_accepted_multiple_or_extra_content_rejected(self):
        self.assertTrue(validate('```json\n{"x":1}\n```').ok)
        for raw in ('```json\n{"x":1}\n```\n```json\n{"x":2}\n```',
                    'prefix\n```json\n{"x":1}\n```', '{"x":1} {"x":2}'):
            with self.subTest(raw=raw):
                self.assertFalse(validate(raw).ok)

    def test_nonmission_and_empty_batch_unchanged(self):
        self.assertTrue(batch().ok)
        self.assertTrue(validate('{"value":42}').ok)
        self.assertEqual(validate('{"route_to":"COORDINATOR"}').normalized['route_to'], 'COORDONATOR')


if __name__ == '__main__':
    unittest.main()
