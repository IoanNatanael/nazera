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

    def test_write_rejects_linked_ancestor_and_final_hardlink(self):
        import os,subprocess
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);outside=root/'outside';outside.mkdir()
            (outside/'marker.txt').write_bytes(b'untouched')
            link=root/'linked'
            if os.name=='nt':
                subprocess.run(['cmd.exe','/d','/c','mklink','/J',str(link),str(outside)],check=True,capture_output=True,timeout=10)
            else:link.symlink_to(outside,target_is_directory=True)
            for effect in (lambda:safe.read_snapshot(link,'marker.txt',64),
                           lambda:safe.write_snapshot(link,'marker.txt',b'changed'),
                           lambda:safe.ensure_directory(root,'linked/new')):
                with self.assertRaises(ValueError):effect()
            self.assertEqual((outside/'marker.txt').read_bytes(),b'untouched')
            self.assertFalse((outside/'new').exists())
            alias=root/'alias.txt';os.link(outside/'marker.txt',alias)
            with self.assertRaises(ValueError):safe.write_snapshot(root,'alias.txt',b'changed')
            self.assertEqual((outside/'marker.txt').read_bytes(),b'untouched')
            digest=safe.write_snapshot(root,'normal/result.txt',b'synthetic',exclusive=True)
            self.assertEqual(safe.read_snapshot(root,'normal/result.txt',64,digest=digest),b'synthetic')
            with self.assertRaises(ValueError):safe.write_snapshot(root,'normal/result.txt',b'other',exclusive=True)

    def test_classic_context_rejects_substituted_result(self):
        import engine
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            digest=safe.write_text(root,'one.md','expected')
            m={'tasks':[{'id':'one','artifact':'one.md','artifact_digest':digest}]}
            self.assertEqual(engine.read_result(m,'one',root),'expected')
            safe.write_text(root,'one.md','changed')
            with self.assertRaises(ValueError):engine.read_result(m,'one',root)

    def test_write_receipt_matches_published_bytes_not_reopened_path(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            with safe.capture_writes(root) as receipts:
                digest=safe.write_text(root,'one/result.txt','synthetic')
            self.assertEqual(receipts,{'one/result.txt':digest})
            safe.write_text(root,'one/result.txt','replacement')
            with self.assertRaises(ValueError):safe.read_snapshot(root,'one/result.txt',64,digest=receipts['one/result.txt'])
