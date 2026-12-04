import hashlib
import tempfile
import unittest
from pathlib import Path
import safe_artifacts as safe

class SnapshotTests(unittest.TestCase):
    def test_exact_bytes_and_no_reopen(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);file=root/'data.txt';file.write_bytes(b'original')
            raw=safe.read_snapshot(root,'data.txt',64,digest=hashlib.sha256(b'original').hexdigest())
            file.write_bytes(b'changed')
            self.assertEqual(raw,b'original')
            with self.assertRaises(ValueError):
                safe.read_snapshot(root,'data.txt',64,digest=hashlib.sha256(raw).hexdigest())
    def test_traversal_and_hardlink_rejected(self):
        import os
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);file=root/'data.txt';file.write_bytes(b'fixture')
            for name in ('../data.txt','/data.txt','x//data.txt','x\\data.txt'):
                with self.assertRaises(ValueError):safe.read_snapshot(root,name,64)
            try:os.link(file,root/'alias.txt')
            except OSError:self.skipTest('hardlink unavailable')
            with self.assertRaises(ValueError):safe.read_snapshot(root,'data.txt',64)
