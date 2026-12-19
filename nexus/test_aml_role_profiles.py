"""Offline role-profile regression checks; no real inference or execution."""
from dataclasses import FrozenInstanceError, replace
from pathlib import Path
import unittest
from unittest.mock import patch

from aml.models.profiles import (ORNITH_BRAIN, ORNITH_AGENT_FIXTURE, ProfileManager,
                                 resolve_ornith_role)
import nexus_llama as llama
import nexus_ornith_fixture as fixture
import nexus_ornith_qualification as pair
from test_ornith_pair import BRAIN, reply
from test_executor_fixture import submission


class RoleProfileTests(unittest.TestCase):
    def test_distinct_frozen_profiles_same_model(self):
        self.assertIs(resolve_ornith_role('brain'), ORNITH_BRAIN)
        self.assertIs(resolve_ornith_role('agent_fixture'), ORNITH_AGENT_FIXTURE)
        self.assertEqual(ORNITH_BRAIN.model, ORNITH_AGENT_FIXTURE.model)
        self.assertNotEqual(ORNITH_BRAIN.profile_hash, ORNITH_AGENT_FIXTURE.profile_hash)
        with self.assertRaises(FrozenInstanceError):
            ORNITH_BRAIN.max_output_tokens = 4096

    def test_hash_changes_with_limits(self):
        self.assertNotEqual(ORNITH_BRAIN.profile_hash,
                            replace(ORNITH_BRAIN, max_output_tokens=1024).profile_hash)

    def test_unknown_role_fails_before_transport(self):
        with patch.object(llama, '_post_json') as post:
            with self.assertRaises(ValueError):
                llama._request_json(llama.ORNITH_MODEL, [], {}, role='unknown')
            post.assert_not_called()

    def test_brain_v11_and_unchanged_fixture_limits(self):
        self.assertEqual((ORNITH_BRAIN.version, ORNITH_BRAIN.max_output_chars,
                          ORNITH_BRAIN.max_input_bytes), ("1.1", 8000, 40000))
        self.assertEqual((llama.MAX_OUTPUT_TOKENS, ORNITH_BRAIN.request_timeout_s), (4096, 240))
        self.assertEqual((fixture.OUTPUT_TOKENS, fixture.REQUEST_TIMEOUT), (2048, 180))

    def test_qualification_receipts_identify_actual_profile(self):
        with patch.object(llama, '_post_json', side_effect=[reply(BRAIN), reply(submission())]) as post:
            result = pair.qualify_pair()
        self.assertEqual(result['status'], 'PAIR_FIXTURE_PASS')
        self.assertFalse(result['production_ready'])
        for role, profile, call in zip(('brain', 'agent'), (ORNITH_BRAIN, ORNITH_AGENT_FIXTURE), post.call_args_list):
            receipt = result[role]['transport']
            self.assertEqual(receipt['role'], profile.role)
            self.assertEqual(receipt['profile_version'], profile.version)
            self.assertEqual(receipt['profile_hash'], profile.profile_hash)
            self.assertEqual(call.args[1]['max_tokens'], profile.max_output_tokens)
            self.assertEqual(call.kwargs['timeout'], profile.request_timeout_s)

    def test_historical_generic_resolution_unchanged(self):
        pm = ProfileManager(Path(__file__).parent / 'config' / 'aml')
        self.assertEqual(pm.resolve('ornith:9b'), pm.resolve('generic'))
        self.assertEqual(pm.resolve('ornith:9b', use_generic=True), pm.resolve('generic'))


if __name__ == '__main__':
    unittest.main()
