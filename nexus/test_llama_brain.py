"""Synthetic transport and AML integration checks; no real inference."""
import copy
import json
from pathlib import Path
import tempfile
import threading
import unittest
from unittest.mock import patch

from aml.operational import evidence_snapshot, recommendation_schema
from nexus_aml_bridge import NexusAMLController
import nexus_llama as llama


class LlamaBrainTests(unittest.TestCase):
    def setUp(self):
        self.messages = [{'role': 'user', 'content': 'Fixture'}]
        self.schema = recommendation_schema()
        self.text = json.dumps({'choice': 'WAIT', 'target': '', 'summary': 'Fixture'})
        self.response = {'model': llama.ORNITH_MODEL, 'choices': [
            {'finish_reason': 'stop', 'message': {'content': self.text}}]}

    def call(self):
        return llama.operational_advice(llama.ORNITH_MODEL, self.messages, self.schema)

    def test_single_local_call_no_tools(self):
        before = copy.deepcopy((self.messages, self.schema))
        with patch.object(llama, '_post_json', return_value=self.response) as post:
            self.assertEqual(self.call(), self.text)
        post.assert_called_once()
        path, payload = post.call_args.args
        self.assertEqual(path, '/v1/chat/completions')
        self.assertEqual(post.call_args.kwargs, {'base_url': 'http://127.0.0.1:8080', 'timeout': 240})
        self.assertEqual(payload['max_tokens'], 4096)
        self.assertNotEqual(payload.get('chat_template_kwargs', {}).get('enable_thinking'), False)
        self.assertFalse(payload['stream'] or payload['cache_prompt'])
        self.assertNotIn('tools', payload)
        self.assertEqual(payload['response_format']['schema'], self.schema)
        self.assertEqual((self.messages, self.schema), before)

    def test_brain_budget_and_truncation_are_distinct(self):
        for used in (769, 2048, 4096):
            with self.subTest(used=used), patch.object(llama, '_post_json',
                    return_value=dict(self.response, usage={'completion_tokens': used})):
                self.assertEqual(self.call(), self.text)
        truncated = dict(self.response, choices=[{'finish_reason': 'length',
                         'message': {'content': self.text, 'reasoning_content': 'private'}}])
        with patch.object(llama, '_post_json', return_value=truncated) as post:
            with self.assertRaisesRegex(RuntimeError, 'finish_reason=length') as ctx:
                self.call()
            self.assertNotIn('private', str(ctx.exception))
            post.assert_called_once()

    def test_wrong_model_or_invalid_input_never_calls(self):
        with patch.object(llama, '_post_json') as post:
            for model, messages, schema in [('other', self.messages, self.schema),
                    (llama.ORNITH_MODEL, [], self.schema),
                    (llama.ORNITH_MODEL, [{'role': 'tool', 'content': 'x'}], self.schema),
                    (llama.ORNITH_MODEL, [{'role': 'user', 'content': 'x'*40001}], self.schema),
                    (llama.ORNITH_MODEL, self.messages, {})]:
                with self.subTest(model=model), self.assertRaises(ValueError):
                    llama.operational_advice(model, messages, schema)
            post.assert_not_called()

    def test_bad_output_has_no_fallback(self):
        invalid = [None, dict(self.response, model='different'),
                   dict(self.response, choices=[]),
                   dict(self.response, choices=[{'finish_reason': 'length', 'message': {'content': self.text}}])]
        for message in ({'content': ''}, {'content': self.text, 'tool_calls': [{}]},
                        {'content': self.text, 'function_call': {'name': 'x'}},
                        {'content': 'not JSON'}, {'content': '[]'},
                        {'content': '{"choice":"WAIT","choice":"OBSERVE"}'}):
            invalid.append(dict(self.response, choices=[{'finish_reason': 'stop', 'message': message}]))
        for response in invalid:
            with self.subTest(response=response), patch.object(llama, '_post_json', return_value=response) as post:
                with self.assertRaises((ValueError, RuntimeError)):
                    self.call()
                post.assert_called_once()

    def test_lock_contention_is_nonblocking(self):
        ready, release = threading.Event(), threading.Event()
        def holder():
            with llama.LOCAL_INFERENCE_LOCK:
                ready.set()
                release.wait(5)
        t = threading.Thread(target=holder)
        t.start()
        try:
            self.assertTrue(ready.wait(2))
            with patch.object(llama, '_post_json') as post:
                with self.assertRaises(RuntimeError):
                    self.call()
                post.assert_not_called()
        finally:
            release.set()
            t.join(5)

    def test_transport_error_releases_lock(self):
        with patch.object(llama, '_post_json', side_effect=TimeoutError):
            with self.assertRaises(TimeoutError):
                self.call()
        self.test_single_local_call_no_tools()

    def test_aml_controller_explicit_route_and_semantic_validation(self):
        with tempfile.TemporaryDirectory() as d:
            controller = NexusAMLController(aml_root=Path(d))
            ev = evidence_snapshot({})
            with patch.object(llama, '_post_json', return_value=self.response) as post:
                rec = controller.analyze_operations(ev, 'Fixture?', local_runtime='llama.cpp')
                self.assertEqual(rec['choice'], 'WAIT')
                self.assertTrue(rec['advisory_only'])
                post.assert_called_once()
            bad = copy.deepcopy(self.response)
            bad['choices'][0]['message']['content'] = json.dumps({'choice': 'SEND', 'target': '', 'summary': 'Fixture'})
            with patch.object(llama, '_post_json', return_value=bad):
                with self.assertRaises(ValueError):
                    controller.analyze_operations(ev, 'Fixture?', local_runtime='llama.cpp')
            with patch.object(llama, '_post_json') as post:
                for kwargs in ({'local_runtime': 'other'}, {'local_runtime': 'llama.cpp', 'infer': lambda *a: self.text}):
                    with self.assertRaises(ValueError):
                        controller.analyze_operations(ev, 'Fixture?', **kwargs)
                post.assert_not_called()


if __name__ == '__main__':
    unittest.main()
