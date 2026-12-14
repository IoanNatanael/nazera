"""Mocked role-specific transport checks; never run candidate code."""
import copy
import json
import threading
import unittest
from unittest.mock import patch
from test_executor_fixture import submission
from aml.operational import recommendation_schema
import nexus_llama as llama
import nexus_ornith_fixture as fixture


def reply(obj):
    return {'model': llama.ORNITH_MODEL, 'choices': [
        {'finish_reason': 'stop', 'message': {'content': json.dumps(obj)}}]}


class OrnithFixtureTests(unittest.TestCase):
    def test_existing_static_grader_and_separate_budgets(self):
        with patch.object(llama, '_post_json', side_effect=[reply(submission()), reply({'choice':'WAIT'})]) as post:
            result = fixture.qualify_fixture()
            llama.operational_advice(llama.ORNITH_MODEL, [{'role':'user','content':'Brain only'}], recommendation_schema())
        self.assertEqual(result['qualification']['status'], 'FIXTURE_STATIC_PASS')
        self.assertFalse(result['execution_performed'] or result['production_ready'])
        self.assertFalse(result['qualification']['executor_qualified'])
        agent, brain = post.call_args_list
        self.assertEqual(agent.args[1]['max_tokens'], 2048)
        self.assertEqual(agent.kwargs['timeout'], 180)
        self.assertEqual(brain.args[1]['max_tokens'], 768)
        self.assertEqual(brain.kwargs['timeout'], 120)
        for call in (agent, brain):
            self.assertFalse(call.args[1]['cache_prompt'])
            self.assertNotIn('tools', call.args[1])
            self.assertEqual(call.kwargs['base_url'], 'http://127.0.0.1:8080')
        self.assertNotIn('Brain only', str(agent.args[1]['messages']))
        self.assertNotIn(fixture.FIXTURE_ID, str(brain.args[1]['messages']))

    def test_incorrect_candidate_not_accepted(self):
        candidate = submission()
        candidate['observed'] = [0, 0, 0]
        with patch.object(llama, '_post_json', return_value=reply(candidate)) as post:
            result = fixture.qualify_fixture()
        self.assertEqual(result['qualification']['status'], 'FIXTURE_STATIC_FAIL')
        post.assert_called_once()

    def test_extra_code_is_not_executed_or_accepted(self):
        candidate = submission()
        candidate['proposed_source'] += '\nraise RuntimeError("never executed")'
        with patch.object(llama, '_post_json', return_value=reply(candidate)):
            result = fixture.qualify_fixture()
        self.assertEqual(result['qualification']['status'], 'FIXTURE_STATIC_FAIL')

    def test_no_retry_after_transport_failure(self):
        with patch.object(llama, '_post_json', side_effect=TimeoutError) as post:
            with self.assertRaises(TimeoutError):
                fixture.qualify_fixture()
            post.assert_called_once()
        with patch.object(llama, '_post_json', return_value=reply(submission())):
            self.assertEqual(fixture.qualify_fixture()['qualification']['score'], 5)

    def test_shared_slot_busy(self):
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
                    fixture.qualify_fixture()
                post.assert_not_called()
        finally:
            release.set()
            t.join(5)

    def test_cli_default_never_infers(self):
        with patch('sys.argv', ['fixture']), patch.object(fixture, 'qualify_fixture') as run, patch('sys.stdout'):
            self.assertEqual(fixture.main(), 0)
            run.assert_not_called()

    def test_fixture_messages_are_fresh(self):
        before = fixture.fixture_messages()
        modified = copy.deepcopy(before)
        modified[0]['content'] = 'changed'
        self.assertEqual(fixture.fixture_messages(), before)
        self.assertNotEqual(modified, before)


if __name__ == '__main__':
    unittest.main()
