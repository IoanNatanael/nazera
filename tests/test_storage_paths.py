import json
import os
import tempfile, unittest
from pathlib import Path
from unittest.mock import patch
import storage_paths as sp
from identity import DATA_DIRECTORY, LEGACY_DATA_DIRECTORY


class ProfileTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        env = patch.dict(os.environ, {'LOCALAPPDATA': tmp.name})
        env.start()
        self.addCleanup(env.stop)
        self.profile = Path(tmp.name) / DATA_DIRECTORY
        self.legacy = Path(tmp.name) / LEGACY_DATA_DIRECTORY

    def marker(self, databases):
        self.profile.mkdir(exist_ok=True)
        (self.profile / sp.MIGRATION_MARKER).write_text(
            json.dumps({'schema': 1, 'databases': databases}), encoding='utf-8',
        )

    def test_fresh_profile_uses_new_identity(self):
        self.assertEqual(sp.user_data_root(), self.profile)
        self.assertFalse(self.profile.exists())

    def test_unverified_profile_keeps_legacy_data(self):
        self.legacy.mkdir()
        self.profile.mkdir()
        (self.profile / 'partial').touch()
        self.assertEqual(sp.user_data_root(), self.legacy)

    def test_verified_profile_uses_copied_database(self):
        name = 'semantic/memory.sqlite'
        self.legacy.mkdir()
        self.marker([name])
        database = self.profile / name
        database.parent.mkdir()
        database.write_bytes(b'copied')
        self.assertEqual(sp.user_data_root(), self.profile)

    def test_missing_or_empty_migrated_database_stops_startup(self):
        name = 'workspace/studio.sqlite'
        self.marker([name])
        with self.assertRaisesRegex(RuntimeError, 'studio.sqlite'):
            sp.user_data_root()
        database = self.profile / name
        self.assertFalse(database.exists())
        database.parent.mkdir()
        database.touch()
        with self.assertRaisesRegex(RuntimeError, 'studio.sqlite'):
            sp.user_data_root()

    def test_legacy_database_cannot_be_omitted_from_copy(self):
        database = self.legacy / 'providers/providers.sqlite'
        database.parent.mkdir(parents=True)
        database.write_bytes(b'legacy')
        self.marker([])
        with self.assertRaisesRegex(RuntimeError, 'providers.sqlite'):
            sp.user_data_root()

    def test_invalid_marker_path_fails_closed(self):
        self.marker(['../workspace/studio.sqlite'])
        with self.assertRaises(RuntimeError):
            sp.user_data_root()

    def test_explicit_workspace_override_precedes_profile(self):
        override = self.profile.parent / 'manual-workspace'
        with patch.dict(os.environ, {'RSA_DATA': str(override)}):
            self.assertEqual(sp.workspace_data(), override.resolve())
            self.assertTrue(override.is_dir())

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
