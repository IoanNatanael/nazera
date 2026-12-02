import tempfile, unittest
from pathlib import Path
from unittest.mock import patch
import storage_paths as sp

class StorageTest(unittest.TestCase):
    def test_non_destructive_migration(self):
        with tempfile.TemporaryDirectory() as td:
            base=Path(td);legacy=base/'old'/'data';target=base/'profile'/'workspace'
            legacy.mkdir(parents=True);(legacy/'studio.sqlite').write_bytes(b'old');(legacy/'workspaces').mkdir();(legacy/'workspaces'/'test.csv').write_text('x',encoding='utf-8')
            with patch.object(sp,'NOTICE',''):
                self.assertEqual(sp.migrate_workspace(target,legacy),target)
                self.assertEqual((target/'studio.sqlite').read_bytes(),b'old')
                self.assertTrue((legacy/'studio.sqlite').exists())
                self.assertEqual((target/'workspaces'/'test.csv').read_text(encoding='utf-8'),'x')
                (target/'studio.sqlite').write_bytes(b'new')
                sp.migrate_workspace(target,legacy)
                self.assertEqual((target/'studio.sqlite').read_bytes(),b'new')
    def test_existing_profile_never_overwritten(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td);target=p/'target';legacy=p/'legacy';target.mkdir();legacy.mkdir();(legacy/'unmerged').touch()
            with patch.object(sp,'NOTICE',''):
                sp.migrate_workspace(target,legacy)
                self.assertFalse((target/'unmerged').exists());self.assertIn('nu se combină',sp.NOTICE)
    def test_failed_migration_does_not_publish_partial_data(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td);target=p/'target';legacy=p/'legacy';legacy.mkdir();(legacy/'a').touch()
            with patch.object(sp.shutil,'copytree',side_effect=OSError('copy failed')):
                with self.assertRaises(OSError):sp.migrate_workspace(target,legacy)
            self.assertFalse(target.exists());self.assertTrue((legacy/'a').exists())
