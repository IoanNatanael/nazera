"""Read-only checkpoint evidence checks on temporary synthetic files."""
import json
from pathlib import Path
import tempfile
import unittest
from nexus_engineering import evidence, encode, sha


class CheckpointEvidenceTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.folder = Path(self.tmp.name)
        self.spec = {'write': ['demo.py', 'other.py']}

    def fixture(self, raw, rows=None):
        (self.folder / 'checkpoint.json').write_bytes(raw)
        if rows is None:
            rows = [{'checkpoint': sha(raw)}, {'t': 1, 'total_calls': 1}]
        (self.folder / 'audit.jsonl').write_text(
            '\n'.join(json.dumps(row) for row in rows), encoding='utf-8')

    def test_valid_checkpoint_is_read_only(self):
        files = {'demo.py': encode(b'progress'), 'other.py': ''}
        self.fixture(json.dumps(files).encode())
        before = {p.name: p.read_bytes() for p in self.folder.iterdir()}
        rows, actual = evidence(self.folder, self.spec)
        self.assertEqual(actual, files)
        self.assertEqual(rows[-1]['total_calls'], 1)
        self.assertEqual({p.name: p.read_bytes() for p in self.folder.iterdir()}, before)

    def test_empty_snapshot_is_valid_evidence_not_a_resume(self):
        self.fixture(b'{}')
        self.assertEqual(evidence(self.folder, self.spec)[1], {})

    def test_non_object_and_duplicate_keys_rejected(self):
        for raw in (b'[]', b'null', b'"demo.py"', b'1',
                    b'{"demo.py":"YQ==","demo.py":"Yg=="}'):
            with self.subTest(raw=raw):
                self.fixture(raw)
                with self.assertRaises(ValueError):
                    evidence(self.folder, self.spec)

    def test_invalid_file_content_rejected(self):
        for value in (None, 42, [], {}, 'not base64!', 'é', 'YQ'):
            with self.subTest(value=value):
                self.fixture(json.dumps({'demo.py': value}).encode())
                with self.assertRaises(ValueError):
                    evidence(self.folder, self.spec)

    def test_scope_and_integrity_guards_preserved(self):
        self.fixture(b'{"outside.py":"YQ=="}')
        with self.assertRaises(ValueError):
            evidence(self.folder, self.spec)
        raw = b'{"demo.py":"YQ=="}'
        for rows in ([{'checkpoint': 'wrong'}], [],
                     [{'checkpoint': sha(raw)}, {'violations': ['fixture']}],
                     [{'checkpoint': sha(raw)}, []]):
            with self.subTest(rows=rows):
                self.fixture(raw, rows)
                with self.assertRaises(ValueError):
                    evidence(self.folder, self.spec)

    def test_latest_checkpoint_required(self):
        raw = b'{"demo.py":"YQ=="}'
        self.fixture(raw, [{'checkpoint': sha(raw)}, {'checkpoint': 'later'}])
        with self.assertRaises(ValueError):
            evidence(self.folder, self.spec)


if __name__ == '__main__':
    unittest.main()
