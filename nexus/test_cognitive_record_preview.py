"""Deterministic tests of the offline R1 record preview, with no model calls."""
from copy import deepcopy
import unittest
from unittest.mock import patch

from aml.input.cognitive_assistance import prepare_record_preview
from aml.input.context import build_context
from aml.input.normalizer import normalize_task
from aml.models.profiles import ORNITH_AGENT_FIXTURE, ORNITH_BRAIN, ProfileManager
from pathlib import Path


class RecordPreviewTests(unittest.TestCase):
    def fixture(self):
        props = {'id': {'type': 'string'}, 'revision': {'type': 'integer'},
                 'quantity': {'type': 'integer'}, 'status': {'type': 'string'}}
        return {'system_prompt': 'Extract the confirmed record.',
                'user_prompt': 'Record EX-01: revision 2, quantity 12, confirmed.',
                'domain': 'synthetic_records', 'requires_json_schema': True,
                'schema': {'type': 'object', 'properties': props, 'required': list(props),
                           'additionalProperties': False}, 'max_steps': 1, 'max_tokens': 2048}

    def test_default_matches_existing_context_and_is_reversible(self):
        raw = self.fixture()
        off = prepare_record_preview(raw, role='brain')
        adjusted = dict(raw, max_tokens=768)
        profile = ProfileManager(Path(__file__).parent / 'config' / 'aml').resolve('ornith:9b', use_generic=True)
        expected = build_context(task=normalize_task(adjusted, 'RECORD-PREVIEW'), evidence_records=(),
                                 working_turns=[], profile=profile, budget_tokens=16384,
                                 reserve_output_tokens=768)
        self.assertEqual(off.context, expected)
        self.assertFalse(off.guidance_enabled)
        self.assertIsNone(off.guidance_hash)
        prepare_record_preview(raw, role='brain', enabled=True)
        self.assertEqual(off, prepare_record_preview(raw, role='brain', enabled=False))

    def test_guidance_only_changes_system_prompt_and_preserves_input(self):
        raw = self.fixture()
        before = deepcopy(raw)
        off = prepare_record_preview(raw, role='brain')
        on = prepare_record_preview(raw, role='brain', enabled=True)
        self.assertTrue(on.context.ok)
        self.assertTrue(on.guidance_enabled)
        self.assertEqual(on.context.messages[1], off.context.messages[1])
        self.assertTrue(on.context.messages[0]['content'].startswith(raw['system_prompt']))
        self.assertIn('Schema publică: ' + on.schema_json, on.context.messages[0]['content'])
        self.assertNotIn('EX-01', on.context.messages[0]['content'])
        self.assertEqual(raw, before)
        self.assertEqual(on, prepare_record_preview(raw, role='brain', enabled=True))

    def test_role_profiles_are_separate_and_frozen(self):
        raw = self.fixture()
        brain = prepare_record_preview(raw, role='brain', enabled=True)
        agent = prepare_record_preview(raw, role='agent_fixture', enabled=True)
        self.assertEqual((brain.output_cap, agent.output_cap), (768, 2048))
        self.assertEqual(brain.profile_hash, ORNITH_BRAIN.profile_hash)
        self.assertEqual(agent.profile_hash, ORNITH_AGENT_FIXTURE.profile_hash)
        self.assertNotEqual(brain.profile_hash, agent.profile_hash)
        self.assertEqual(brain.guidance_hash, agent.guidance_hash)
        raw['max_tokens'] = 128
        self.assertEqual(prepare_record_preview(raw, role='brain').output_cap, 128)
        with self.assertRaises(ValueError):
            prepare_record_preview(raw, role='unknown')

    def test_public_only_and_inert_contract(self):
        for extra in ({'expected': {}}, {'test_id': 'secret'}, {'allowed_tools': ['x']},
                      {'max_steps': 2}, {'max_steps': True}, {'domain': 'orchestration'},
                      {'declared_workflow': ['x']}, {'declared_preconditions': {'x': True}},
                      {'requires_json_schema': False}, {'max_tokens': True}):
            with self.subTest(extra=extra), self.assertRaises(ValueError):
                prepare_record_preview(dict(self.fixture(), **extra), role='brain', enabled=True)
        with self.assertRaises(ValueError):
            prepare_record_preview(self.fixture(), role='brain', enabled='true')

    def test_nonrecord_and_answer_bearing_schemas_are_rejected(self):
        for field, declaration in [('missions', {'type': 'array'}), ('route_to', {'type': 'string'}),
                                   ('id', {'type': 'string', 'const': 'EX-01'}),
                                   ('id', {'type': 'string', 'description': 'hidden answer'})]:
            raw = self.fixture()
            raw['schema']['properties'][field] = declaration
            raw['schema']['required'] = list(raw['schema']['properties'])
            with self.subTest(field=field, declaration=declaration), self.assertRaises(ValueError):
                prepare_record_preview(raw, role='brain', enabled=True)

    def test_context_budget_failure_does_not_remove_guidance_or_infer(self):
        result = prepare_record_preview(self.fixture(), role='brain', enabled=True, budget_tokens=768)
        self.assertFalse(result.context.ok)
        self.assertTrue(result.guidance_enabled)
        self.assertEqual(result.context.messages, ())
        self.assertEqual(result.context.error_code, 'CONTEXT_BUDGET_EXCEEDED')

    def test_existing_validator_not_replaced_or_relaxed(self):
        preview = prepare_record_preview(self.fixture(), role='brain', enabled=True)
        for raw in ('not JSON', '{"id":"a","id":"b"}', '{"id":"a"}',
                    '{"id":"a","revision":true,"quantity":12,"status":"ok"}'):
            self.assertFalse(preview.validate(raw).ok)
        self.assertTrue(preview.validate('{"id":"a","revision":2,"quantity":12,"status":"ok"}').ok)
        with patch('aml.input.cognitive_assistance.validate_structured_output') as validator:
            preview.validate('{}')
        validator.assert_called_once()

    def test_all_four_public_record_shapes_supported(self):
        for props in (
                {'lot': {'type': 'string'}, 'status': {'type': 'string', 'enum': ['CONFLICT', 'MATCH']},
                 'value_a': {'type': 'integer'}, 'value_b': {'type': 'integer'}},
                {'id': {'type': 'string'}, 'units': {'type': 'integer'},
                 'weight_kg': {'type': ['number', 'null']}, 'measured': {'type': 'boolean'}},
                {'id': {'type': 'string'}, 'revision': {'type': 'integer'},
                 'quantity': {'type': 'integer'}, 'code': {'type': 'string'}}):
            raw = self.fixture()
            raw['schema'].update(properties=props, required=list(props))
            with self.subTest(props=props):
                self.assertTrue(prepare_record_preview(raw, role='brain', enabled=True).context.ok)


if __name__ == '__main__':
    unittest.main()
