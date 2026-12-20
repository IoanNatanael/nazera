"""Read-only quota evidence regressions; no external calls or executor launch."""
import sqlite3
import tempfile
import unittest
from contextlib import closing
from datetime import datetime
from pathlib import Path
from unittest.mock import Mock, patch

from aml import provider_budget as budget
from nexus_operational_requests import executor_availability_request, opencode_status_lines


class OpenCodeQuotaTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / 'ledger.sqlite3'
        self.now = datetime(2026, 12, 15, 2, 24, tzinfo=budget.PACIFIC).timestamp()
        self.policy = {'gemini': {name: dict(rpd=20, rpm=5, tpm=250000)
                                 for name in budget.PROBE_NAMES.values()}}
        self.policy['gemini']['Gemini 3.5 Flash Lite']['rpd'] = 500
        p = patch.object(budget, 'limits', return_value=self.policy)
        p.start()
        self.addCleanup(p.stop)

    def seed(self):
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute('CREATE TABLE local_attempts(provider TEXT,model TEXT,ts REAL,tokens INTEGER)')
            db.execute('CREATE TABLE gemini_exhausted(model TEXT PRIMARY KEY, ts REAL)')
            db.executemany('INSERT INTO local_attempts VALUES(?,?,?,?)', [
                ('gemini', 'gemini-4-hydrogen', self.now-120, 100),
                ('gemini', 'gemini-4-hydrogen', self.now-20, 200),
                ('gemini', 'gemini-3.8-flash', self.now-10, 300),
                ('gemini', 'gemini-3.8-flash', self.now-86400, 300),
                ('gemini', 'gemini-3.8-flash', self.now+1, 300),
            ])
            db.execute('INSERT INTO gemini_exhausted VALUES(?,?)',
                       ('gemini-4-hydrogen', self.now-1))

    def test_missing_ledger_is_unknown_not_full_quota(self):
        snapshot = budget.gemini_quota_snapshot(self.path, self.now)
        self.assertFalse(self.path.exists())
        self.assertFalse(snapshot['provider_quota_verified'])
        self.assertEqual(snapshot['ledger'], 'MISSING')
        self.assertTrue(all(r['remaining'] is None for r in snapshot['models']))

    def test_counts_exhaustion_and_no_writes(self):
        self.seed()
        before = self.path.read_bytes()
        s = budget.gemini_quota_snapshot(self.path, self.now)
        h, f, l = s['models']
        self.assertEqual([r['used'] for r in (h, f, l)], [2, 1, 0])
        self.assertEqual(h['state'], 'DAILY_LIMIT_OBSERVED')
        self.assertEqual(h['remaining'], 18)
        self.assertEqual(f['remaining'], 19)
        self.assertEqual(l['remaining'], 500)
        self.assertEqual(h['calls_60s'], 1)
        self.assertEqual(h['estimated_tokens_60s'], 200)
        self.assertEqual(datetime.fromtimestamp(s['reset_at'], budget.PACIFIC).hour, 0)
        self.assertEqual(self.path.read_bytes(), before)

    def test_rate_limit_and_disabled(self):
        self.seed()
        self.policy['gemini']['Gemini 3.8 Flash']['rpm'] = 1
        self.policy['gemini']['Gemini 3.5 Flash Lite']['rpd'] = 0
        h, f, l = budget.gemini_quota_snapshot(self.path, self.now)['models']
        self.assertEqual(f['state'], 'LOCAL_RPM_LIMIT')
        self.assertEqual(l['state'], 'DISABLED')

    def test_direct_report_contains_actual_local_values_not_key(self):
        self.seed()
        store = Mock()
        store.get_setting.return_value = '1'
        with patch.object(budget, 'default_budget_path', return_value=self.path), patch.dict(
                'os.environ', {'GEMINI_API_KEY': 'fixture-secret-key'}, clear=True):
            text = '\n'.join(opencode_status_lines(store, self.now))
        self.assertIn('Gemini 4 Hydrogen', text)
        self.assertIn('2/20 utilizate', text)
        self.assertIn('limită zilnică semnalată de provider', text)
        self.assertIn('0/500 utilizate', text)
        self.assertIn('UNKNOWN', text)
        self.assertNotIn('fixture-secret-key', text)

    def test_recognizes_quota_questions(self):
        for question in ('Care sunt cotele OpenCode?', 'Raportează limitele Gemini.',
                         'Ce cotă mai are OpenCode?'):
            with self.subTest(question=question):
                self.assertTrue(executor_availability_request(question))


if __name__ == '__main__':
    unittest.main()
