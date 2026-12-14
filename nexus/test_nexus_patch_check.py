import hashlib
from pathlib import Path
import tempfile
import unittest
from nexus_patch_check import inspect


class PatchCheckTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        root = Path(self.temp.name)
        self.stage, self.local = root / 'stage', root / 'installed'
        self.stage.mkdir(); self.local.mkdir()
        (self.stage / 'sample.py').write_bytes(b'new')
        h = lambda b: hashlib.sha256(b).hexdigest()
        self.meta = {'sha256': h(b'new'), 'baseline_sha256': h(b'old'),
                     'known_previous_sha256': [h(b'old'), h(b'intermediate')]}
        self.manifest = {'files': {'sample.py': self.meta}}

    def check(self, expected, overall):
        result = inspect(self.stage, self.local, self.manifest)
        self.assertEqual(result['files'][0]['state'], expected)
        self.assertEqual(result['status'], overall)

    def test_baseline_and_intermediate(self):
        for content in (b'old', b'intermediate'):
            (self.local / 'sample.py').write_bytes(content)
            self.check('KNOWN_PREVIOUS', 'LISTED_FILES_COMPATIBLE')
            self.assertEqual((self.local / 'sample.py').read_bytes(), content)

    def test_current(self):
        (self.local / 'sample.py').write_bytes(b'new')
        self.check('CURRENT', 'LISTED_FILES_COMPATIBLE')

    def test_conflict(self):
        (self.local / 'sample.py').write_bytes(b'local edits')
        self.check('LOCAL_CONFLICT', 'REVIEW_REQUIRED')
        self.assertEqual((self.local / 'sample.py').read_bytes(), b'local edits')

    def test_missing_baseline(self):
        self.check('MISSING_BASELINE', 'REVIEW_REQUIRED')

    def test_new(self):
        self.meta['baseline_sha256'] = None
        self.check('NEW_FILE', 'LISTED_FILES_COMPATIBLE')

    def test_corrupted_payload(self):
        (self.stage / 'sample.py').write_bytes(b'corrupted')
        self.check('PATCH_MISMATCH', 'REVIEW_REQUIRED')

    def test_traversal(self):
        self.manifest = {'files': {'../sample.py': self.meta}}
        self.check('PATH_UNREADABLE_OR_UNSAFE', 'REVIEW_REQUIRED')

    def test_same_root(self):
        with self.assertRaises(ValueError):
            inspect(self.stage, self.stage, self.manifest)

    def test_symlink(self):
        try:
            (self.local / 'sample.py').symlink_to(self.stage / 'sample.py')
        except (OSError, NotImplementedError):
            self.skipTest('symlinks unavailable')
        self.check('PATH_UNREADABLE_OR_UNSAFE', 'REVIEW_REQUIRED')
