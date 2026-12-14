"""Offline regression tests for presentation, long text and explicit model errors."""
import json
import tempfile
import time
import unittest
from unittest.mock import patch
from aml.brain_session import MAX_MESSAGE_CHARS, append_turn, load_turns
from aml.operational import analyze, validate_recommendation
from nexus_orchestrator import OrchestratorStore
import nexus_ollama


class BrainReadabilityTests(unittest.TestCase):
    def test_long_message_delivered_without_truncation(self):
        question = 'Raport de verificare\n' + 'ș' * 11000
        def infer(model, messages, schema):
            self.assertEqual(json.loads(messages[1]['content'])['question'], question)
            self.assertEqual(schema['properties']['summary']['maxLength'], 1200)
            return json.dumps({'choice':'OBSERVE','target':'','summary':'x'*1100})
        result = analyze({'missions':[], 'observed_at':time.time()}, question, 'local', infer)
        self.assertEqual(len(result['summary']), 1100)

    def test_over_limit_rejected_before_inference(self):
        with self.assertRaisesRegex(ValueError, '12000'):
            analyze({'missions':[]}, 'x'*(MAX_MESSAGE_CHARS+1), 'local', lambda *args: self.fail('unexpected inference'))

    def test_persistent_full_text(self):
        with tempfile.TemporaryDirectory() as d:
            store = OrchestratorStore(d)
            try:
                text = 'Șir\n' + 'a' * 11000
                append_turn(store, 'operator', text)
                self.assertEqual(load_turns(store)[0]['text'], text)
                with self.assertRaises(ValueError):
                    append_turn(store, 'operator', 'x'*(MAX_MESSAGE_CHARS+1))
                self.assertEqual(len(load_turns(store)), 1)
            finally:
                store.close()

    def test_invalid_json_explicit_reason(self):
        for raw, reason in [('', 'nu a primit'), ('{"choice":', 'incomplet')]:
            with self.subTest(raw=raw), self.assertRaisesRegex(ValueError, reason):
                validate_recommendation(raw, {'missions':[]})

    def test_no_new_action_authority(self):
        with self.assertRaises(ValueError):
            validate_recommendation('{"choice":"SEND","target":"","summary":"x"}', {'missions':[], 'observed_at':time.time()})

    def test_model_empty_and_truncated_rejected(self):
        for raw in ({'message':{'content':'','thinking':'private'},'done_reason':'length'}, {'message':{'content':'{}'},'done_reason':'length'}):
            with self.subTest(raw=raw), patch.object(nexus_ollama,'list_models_detailed',return_value=[{'name':'local','size_gb':3}]), patch.object(nexus_ollama,'_post_json',return_value=raw), self.assertRaisesRegex(RuntimeError,'[Rr]ăspuns'):
                nexus_ollama.operational_advice('local',[],{})

    def test_context_bound_for_long_text(self):
        with patch.object(nexus_ollama,'list_models_detailed',return_value=[{'name':'local','size_gb':3}]), patch.object(nexus_ollama,'_post_json',return_value={'message':{'content':'{}'}}) as post:
            nexus_ollama.operational_advice('local',[{'role':'user','content':'x'*13000}],{})
            payload = post.call_args.args[1]
            self.assertEqual(payload['options']['num_ctx'],12288)
            self.assertFalse(payload['think'])
            self.assertNotIn('tools',payload)

    def test_invalid_http_json_reason(self):
        with patch.object(nexus_ollama,'list_models_detailed',return_value=[{'name':'local','size_gb':3}]), patch.object(nexus_ollama,'_post_json',side_effect=json.JSONDecodeError('Expecting value','',0)), self.assertRaisesRegex(RuntimeError,'HTTP'):
            nexus_ollama.operational_advice('local',[],{})
