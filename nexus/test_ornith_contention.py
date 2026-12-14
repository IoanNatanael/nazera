"""Concurrent inert role fixtures: no actual inference or candidate execution."""
import threading
import unittest
from unittest.mock import patch

from aml.operational import recommendation_schema
import nexus_llama as llama
import nexus_ornith_fixture as fixture
import nexus_ornith_qualification as pair
from test_ornith_pair import BRAIN, reply
from test_executor_fixture import submission


class OrnithContentionTests(unittest.TestCase):
    def brain(self):
        return llama.operational_advice(llama.ORNITH_MODEL,
                                        [{'role': 'user', 'content': 'Fixture'}],
                                        recommendation_schema())

    def exercise(self, owner, contender, response):
        entered, release = threading.Event(), threading.Event()
        results, errors = [], []

        def post(*args, **kwargs):
            entered.set()
            if not release.wait(5):
                raise TimeoutError('test barrier')
            if isinstance(response, Exception):
                raise response
            return response

        def run_owner():
            try:
                results.append(owner())
            except Exception as exc:
                errors.append(exc)

        with patch.object(llama, '_post_json', side_effect=post) as transport:
            thread = threading.Thread(target=run_owner)
            thread.start()
            try:
                self.assertTrue(entered.wait(2))
                with self.assertRaises(llama.LocalInferenceBusy):
                    contender()
                # No second transport request and no implicit retry or fallback.
                transport.assert_called_once()
            finally:
                release.set()
                thread.join(6)
            self.assertFalse(thread.is_alive())
            transport.assert_called_once()
        return results, errors

    def test_brain_occupancy_rejects_agent_fixture(self):
        results, errors = self.exercise(self.brain, fixture.qualify_fixture, reply(BRAIN))
        self.assertEqual(len(results), 1)
        self.assertEqual(errors, [])

    def test_agent_fixture_occupancy_rejects_brain(self):
        results, errors = self.exercise(fixture.qualify_fixture, self.brain, reply(submission()))
        self.assertEqual(errors, [])
        self.assertEqual(results[0]['qualification']['status'], 'FIXTURE_STATIC_PASS')
        self.assertFalse(results[0]['execution_performed'])

    def test_failure_releases_lock_for_explicit_next_call(self):
        results, errors = self.exercise(self.brain, fixture.qualify_fixture, TimeoutError('fixture'))
        self.assertEqual(results, [])
        self.assertIsInstance(errors[0], TimeoutError)
        with patch.object(llama, '_post_json', return_value=reply(BRAIN)) as post:
            self.brain()
        post.assert_called_once()

    def test_busy_pair_preserves_distinct_reason_and_does_not_infer(self):
        entered, release = threading.Event(), threading.Event()
        def holder():
            with llama.LOCAL_INFERENCE_LOCK:
                entered.set()
                release.wait(5)
        thread = threading.Thread(target=holder)
        thread.start()
        try:
            self.assertTrue(entered.wait(2))
            with patch.object(llama, '_post_json') as post:
                result = pair.qualify_pair()
            post.assert_not_called()
            self.assertEqual(result['brain']['status'], 'ERROR')
            self.assertEqual(result['brain']['error_type'], 'LocalInferenceBusy')
            self.assertEqual(result['agent']['status'], 'NOT_RUN')
            self.assertFalse(result['production_ready'])
        finally:
            release.set()
            thread.join(6)
        self.assertFalse(thread.is_alive())


if __name__ == '__main__':
    unittest.main()
