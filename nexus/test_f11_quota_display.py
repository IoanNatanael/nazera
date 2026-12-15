"""Deterministic UI presentation tests; no Qt, provider calls, or quota writes."""
import ast
import copy
from pathlib import Path
import unittest
from unittest.mock import patch

from nexus_governance import MISSION_STATES
from nexus_ui.quota_display import quota_details, quota_rows


NOW = 1800000000


class QuotaDisplayTests(unittest.TestCase):
    def snapshot(self):
        return {'at': NOW - 5, 'windows': {'300': [78, NOW + 44*60],
                '10080': [28, NOW + 4*86400 + 18*3600 + 2*60]}, 'limited': False}

    def test_two_countdowns_without_absolute_dates(self):
        q = self.snapshot()
        before = copy.deepcopy(q)
        short, week = quota_rows(q, now=NOW)
        self.assertEqual(short[:2], ('5h', '78% rămas · Se resetează în 44min'))
        self.assertEqual(week[:2], ('Săptămânală', '28% rămas · Se resetează în 4z 19h'))
        self.assertIn('rotunjit în sus', short[2])
        self.assertEqual(q, before)

    def test_requested_compact_examples_and_distinct_unknown(self):
        q = self.snapshot()
        q['windows'] = {'300': [78, NOW+3600], '10080': [28, NOW+2*86400+3*3600]}
        short, week = quota_details(q, now=NOW)
        self.assertEqual((short.remaining, short.message), (78, 'Se resetează în 1h'))
        self.assertEqual((week.remaining, week.message), (28, 'Se resetează în 2z 3h'))
        self.assertIsNone(quota_details(None, now=NOW)[0].remaining)
        q['windows']['300'] = [0, NOW+60]
        self.assertEqual(quota_details(q, now=NOW)[0].remaining, 0)

    def test_countdown_uses_current_time_not_last_measurement(self):
        q = self.snapshot()
        self.assertIn('43min', quota_rows(q, now=NOW+60)[0][1])
        with patch('nexus_ui.quota_display.time.time', return_value=NOW+120):
            self.assertIn('42min', quota_rows(q)[0][1])

    def test_zero_percent_and_round_up_last_second(self):
        q = self.snapshot()
        q['windows']['300'] = [0, NOW+1]
        self.assertEqual(quota_rows(q, now=NOW)[0][1], '0% rămas · Se resetează în 1min')
        self.assertEqual(quota_rows(q, now=NOW+1)[0][1], 'Așteaptă actualizarea cotei')
        self.assertEqual(quota_rows(q, now=NOW+2)[0][1], 'Așteaptă actualizarea cotei')

    def test_expired_window_does_not_hide_other_window(self):
        q = self.snapshot()
        q['windows']['300'][1] = NOW-1
        short, week = quota_rows(q, now=NOW)
        self.assertEqual(short[1], 'Așteaptă actualizarea cotei')
        self.assertIn('28%', week[1])

    def test_stale_and_future_observation_never_show_balance(self):
        for at in (NOW-661, NOW+1, 0, float('nan'), True, None, '1800000000'):
            with self.subTest(at=at):
                q = self.snapshot()
                q['at'] = at
                self.assertTrue(all(row[1] == 'Cotă neactualizată' for row in quota_rows(q, now=NOW)))

    def test_missing_and_partial_windows(self):
        self.assertTrue(all(row[1] == 'Cotă necunoscută' for row in quota_rows(None, now=NOW)))
        q = self.snapshot()
        q['windows'] = {'300': [78, None]}
        short, week = quota_rows(q, now=NOW)
        self.assertEqual(short[1], '78% rămas · Resetare necunoscută')
        self.assertEqual(week[1], 'Cotă necunoscută')

    def test_invalid_cached_values_are_not_positive_evidence(self):
        for pair in ([True, NOW+1], [-1, NOW+1], [101, NOW+1], [78, True],
                     [78, float('inf')], [78, 'soon'], [78, NOW+86400],
                     [78], {'left': 78}, [78, 10**400], [78, 0]):
            with self.subTest(pair=pair):
                q = self.snapshot()
                q['windows']['300'] = pair
                self.assertEqual(quota_rows(q, now=NOW)[0][1], 'Cotă necunoscută')


class OverviewPresentationTests(unittest.TestCase):
    def setUp(self):
        root = Path(__file__).parent / 'nexus_ui'
        self.source = (root / 'overview_page.py').read_text(encoding='utf-8')
        tree = ast.parse(self.source)
        # Compile only the local static bucket declaration and pure presentation function.
        selected = [n for n in tree.body if
                    (isinstance(n, ast.AnnAssign) and ast.unparse(n.target) == 'BUCKET_STATES') or
                    (isinstance(n, ast.FunctionDef) and n.name == 'mission_bucket')]
        scope = {}
        exec(compile(ast.Module(body=selected, type_ignores=[]), '<bucket fixture>', 'exec'), scope)
        self.bucket = scope['mission_bucket']
        self.states = scope['BUCKET_STATES']
        self.settings = (root / 'settings_page.py').read_text(encoding='utf-8')

    def test_all_known_states_have_exactly_one_bucket(self):
        for state in MISSION_STATES:
            self.assertEqual(sum(state in values for values in self.states.values()), 1, state)
        self.assertEqual(self.bucket('VALIDATING'), 'active')
        self.assertEqual(self.bucket('AWAITING_DECISION'), 'active')
        self.assertEqual(self.bucket('RESULT_READY'), 'ready')

    def test_unknown_state_requires_attention(self):
        for state in ('NEW_STATE', None, '', 123):
            self.assertEqual(self.bucket(state), 'attention')
        self.assertIn('counts[mission_bucket(m.get("state"))]', self.source)
        self.assertIn('mission_bucket(m.get("state")) != self._active_bucket', self.source)

    def test_cached_quota_only_in_settings_and_scoped_attention_style(self):
        self.assertIn('from nexus_ui.quota_display import quota_details', self.settings)
        self.assertIn("quota_details(getattr(ap, 'quota', None))", self.settings)
        self.assertIn('timer.start(1000)', self.settings)
        self.assertIn('QFrame#OverviewAttention', self.source)
        self.assertNotIn('QuotaPanel', self.source)
        self.assertNotIn('_quota_timer', self.source)


if __name__ == '__main__':
    unittest.main()
