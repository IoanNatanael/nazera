"""M160: sanitized Issue #107 field projection; no installed CLI/provider calls."""
import copy
import json
import os
from pathlib import Path
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

from nexus_antigravity_quota import (MAX_BYTES, Observation, balances, parse_usage,
                                     read_usage, utc_timestamp)

NOW = utc_timestamp('2026-12-16T01:03:00Z')
# Projection of the reported fields, not a byte-for-byte CLI transcript.
FIXTURE = {'status': 'SUCCESS', 'command': {'name': 'usage', 'data': {'groups': [
    {'buckets': [{'id': 'gemini-weekly', 'remaining_fraction': 0, 'reset_time': '2026-12-16T13:54:57Z'},
                 {'id': 'gemini-5h', 'disabled': True, 'remaining_fraction': 1}]},
    {'buckets': [{'id': '3p-weekly', 'remaining_fraction': 0, 'reset_time': '2026-12-16T22:34:25Z'},
                 {'id': '3p-5h', 'disabled': True, 'remaining_fraction': 1}]}],
    'num_turns': 0, 'total_tokens': 0}}}


def encoded(data=FIXTURE):
    return json.dumps(data).encode()


class ParseTests(unittest.TestCase):
    def test_operator_projection_both_exhausted(self):
        obs = parse_usage(encoded(), observed_at=NOW)
        self.assertEqual(obs.reason, 'OBSERVED')
        self.assertEqual(obs.billing, 'UNKNOWN')
        self.assertEqual(balances(obs, now=NOW), {'gemini': 'EXHAUSTED', '3p': 'EXHAUSTED'})
        self.assertEqual({w.id for w in obs.windows if w.disabled}, {'gemini-5h', '3p-5h'})
        self.assertEqual(next(w.reset_at for w in obs.windows if w.id == 'gemini-weekly'),
                         utc_timestamp('2026-12-16T13:54:57Z'))

    def test_expiry_and_staleness_never_replenish(self):
        obs = parse_usage(encoded(), observed_at=NOW)
        for now in (NOW-1, NOW+661, float('nan'), True):
            self.assertEqual(balances(obs, now=now), {'gemini': 'UNKNOWN', '3p': 'UNKNOWN'})
        reset = utc_timestamp('2026-12-16T13:54:57Z')
        obs = parse_usage(encoded(), observed_at=reset-1)
        self.assertEqual(balances(obs, now=reset), {'gemini': 'UNKNOWN', '3p': 'EXHAUSTED'})

    def test_positive_balance_is_only_observation(self):
        data = copy.deepcopy(FIXTURE)
        groups = data['command']['data']['groups']
        groups[0]['buckets'][0]['remaining_fraction'] = 0.125
        obs = parse_usage(encoded(data), observed_at=NOW)
        self.assertEqual(balances(obs, now=NOW), {'gemini': 'POSITIVE_BALANCE', '3p': 'EXHAUSTED'})
        self.assertEqual(obs.billing, 'UNKNOWN')
        groups[0]['buckets'][1].update(disabled=False, remaining_fraction=0, reset_time='2026-12-16T02:00:00Z')
        self.assertEqual(balances(parse_usage(encoded(data), observed_at=NOW), now=NOW)['gemini'], 'EXHAUSTED')
        groups[0]['buckets'][0]['disabled'] = True
        self.assertEqual(balances(parse_usage(encoded(data), observed_at=NOW), now=NOW)['gemini'], 'UNKNOWN')

    def test_real_1532_omitted_reset_on_full_3p_and_ambiguous_fail_closed(self):
        real_shape = {
            'status': 'SUCCESS',
            'command': {'name': 'usage', 'data': {'groups': [
                {'buckets': [
                    {'id': 'gemini-weekly', 'remaining_fraction': 0.86, 'reset_time': '2026-12-23T13:54:57Z'},
                    {'id': 'gemini-5h', 'remaining_fraction': 0.85, 'reset_time': '2026-12-20T02:30:13Z'},
                ]},
                {'buckets': [
                    {'id': '3p-weekly', 'remaining_fraction': 1},
                    {'id': '3p-5h', 'remaining_fraction': 1},
                ]},
            ]}},
        }
        now_1532 = utc_timestamp('2026-12-20T00:54:00Z')
        obs = parse_usage(encoded(real_shape), observed_at=now_1532)
        self.assertEqual(obs.reason, 'OBSERVED')
        self.assertEqual(balances(obs, now=now_1532), {'gemini': 'POSITIVE_BALANCE', '3p': 'POSITIVE_BALANCE'})

        # Ambiguous: omitted reset_time with fraction < 1 or explicit null must still fail closed.
        for bad_fraction in (0.99, 0):
            ambiguous = copy.deepcopy(real_shape)
            ambiguous['command']['data']['groups'][1]['buckets'][0]['remaining_fraction'] = bad_fraction
            self.assertEqual(parse_usage(encoded(ambiguous), observed_at=now_1532).reason, 'INVALID_USAGE')
        explicit_null = copy.deepcopy(real_shape)
        explicit_null['command']['data']['groups'][1]['buckets'][0]['reset_time'] = None
        self.assertEqual(parse_usage(encoded(explicit_null), observed_at=now_1532).reason, 'INVALID_USAGE')

    def test_invalid_bucket_fields(self):
        for key, value in [('remaining_fraction', True), ('remaining_fraction', '1'),
                           ('remaining_fraction', -1), ('remaining_fraction', 1.1),
                           ('remaining_fraction', float('nan')), ('disabled', 'false'),
                           ('reset_time', None), ('reset_time', '2026-12-16T02:00:00'),
                           ('reset_time', '2026-12-16T02:00:00+02:00'), ('reset_time', 'bad'),
                           ('id', 'unknown-weekly')]:
            with self.subTest(key=key, value=value):
                data = copy.deepcopy(FIXTURE)
                data['command']['data']['groups'][0]['buckets'][0][key] = value
                self.assertEqual(parse_usage(encoded(data), observed_at=NOW).reason, 'INVALID_USAGE')

    def test_invalid_groups_and_missing_fields(self):
        for action in ('extra', 'missing', 'duplicate', 'mixed', 'missing_field', 'missing_bucket'):
            data = copy.deepcopy(FIXTURE)
            g = data['command']['data']['groups']
            if action == 'extra': g.append({'buckets': []})
            elif action == 'missing': g.pop()
            elif action == 'duplicate': g[1] = g[0]
            elif action == 'mixed': g[0]['buckets'][0], g[1]['buckets'][0] = g[1]['buckets'][0], g[0]['buckets'][0]
            elif action == 'missing_field': del g[0]['buckets'][0]['remaining_fraction']
            else: g[0]['buckets'].pop()
            self.assertEqual(parse_usage(encoded(data), observed_at=NOW).reason, 'INVALID_USAGE', action)

    def test_bad_envelope_duplicate_json_and_bounds(self):
        for raw in (b'{', b'\xff', b'null', b'[]', b'{"status":"SUCCESS","status":"SUCCESS"}',
                    encoded().replace(b'"SUCCESS"', b'"FAILURE"'), encoded().replace(b'"usage"', b'"models"')):
            self.assertEqual(parse_usage(raw, observed_at=NOW).reason, 'INVALID_USAGE')
        self.assertEqual(parse_usage(b'x'*(MAX_BYTES+1), observed_at=NOW).reason, 'OUTPUT_LIMIT_OR_TYPE')
        self.assertEqual(parse_usage(encoded(), observed_at=True).reason, 'INVALID_OBSERVATION_TIME')

    def test_version_path_timeout_fences_before_launch(self):
        with patch('nexus_antigravity_quota.subprocess.Popen', side_effect=AssertionError('no launch')):
            self.assertEqual(read_usage('agy', verified_version='1.5.31').reason, 'UNVERIFIED_VERSION')
            self.assertEqual(read_usage('agy', verified_version='1.5.33').reason, 'UNVERIFIED_VERSION')
            self.assertEqual(read_usage('agy', verified_version='1.5.32').reason, 'INVALID_EXECUTABLE')
            self.assertEqual(read_usage('agy', verified_version='1.5.32', timeout=16).reason, 'INVALID_TIMEOUT')


@unittest.skipUnless(os.name == 'posix', 'native POSIX fake executable; Windows real CLI NOT_RUN')
class ProcessTests(unittest.TestCase):
    def run_fake(self, body, timeout=3):
        with tempfile.TemporaryDirectory() as tmp:
            exe = Path(tmp)/'agy'
            exe.write_text('#!'+sys.executable+'\nimport sys,time\nassert sys.argv[1:] == ["usage","--json"]\n'+body)
            exe.chmod(0o700)
            return read_usage(exe, verified_version='1.5.32', timeout=timeout)

    def test_real_local_subprocess_valid_output(self):
        obs = self.run_fake('sys.stdout.buffer.write('+repr(encoded())+')\n')
        self.assertEqual(obs.reason, 'OBSERVED')
        self.assertEqual(obs.billing, 'UNKNOWN')
        self.assertEqual(len(obs.windows), 4)

    def test_nonzero_even_with_valid_json(self):
        obs = self.run_fake('sys.stdout.buffer.write('+repr(encoded())+'); sys.exit(7)\n')
        self.assertEqual(obs.reason, 'NONZERO_EXIT')
        self.assertEqual(obs.windows, ())

    def test_timeout_and_output_limit(self):
        start = time.monotonic()
        self.assertEqual(self.run_fake('time.sleep(20)\n', timeout=0.15).reason, 'TIMEOUT')
        self.assertLess(time.monotonic()-start, 3)
        self.assertEqual(self.run_fake('sys.stdout.buffer.write(b"x"*'+str(MAX_BYTES+1)+')\ntime.sleep(20)\n').reason,
                         'OUTPUT_LIMIT_OR_TYPE')


if __name__ == '__main__':
    unittest.main()
