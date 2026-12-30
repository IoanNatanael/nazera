import json
import os
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

import credentials
import data_engine
import engine
import external_providers
import intelligence_lab
import model_registry
import quotas
import semantic_memory
import storage_paths as sp
from identity import DATA_DIRECTORY, LEGACY_DATA_DIRECTORY


class ProfileTest(unittest.TestCase):
    def setUp(self):
        self.base = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.profile = self.base / DATA_DIRECTORY
        self.legacy = self.base / LEGACY_DATA_DIRECTORY
        self.enterContext(patch.dict(os.environ, {'LOCALAPPDATA': str(self.base), 'RSA_DATA': ''}))
        self.enterContext(patch.object(sp, '_session_paths', None))
        self.enterContext(patch.object(sp, 'ROOT', self.base / 'checkout'))

    def marker(self, databases):
        self.profile.mkdir(exist_ok=True)
        path = self.profile / sp.MIGRATION_MARKER
        path.write_text(json.dumps({'schema': 1, 'databases': databases}), encoding='utf-8')
        return path

    def database(self, root, name, value='original'):
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        with closing(sqlite3.connect(path)) as connection, connection:
            table = sp.PROFILE_DATABASES[name]
            connection.execute(f'CREATE TABLE {table} (value TEXT NOT NULL)')
            connection.execute(f'INSERT INTO {table} VALUES (?)', (value,))
        return path

    def select(self):
        return sp._select_windows_profile(self.base)

    def test_fresh_profile_uses_new_identity(self):
        self.assertEqual(self.select(), self.profile)
        self.assertFalse(self.profile.exists())

    def test_empty_new_profile_keeps_legacy_data(self):
        self.database(self.legacy, 'workspace/studio.sqlite')
        (self.profile / 'workspace' / 'workspaces').mkdir(parents=True)
        (self.profile / 'backups').mkdir()
        (self.profile / 'backups' / 'archived.sqlite').write_bytes(b'archive')
        self.assertEqual(self.select(), self.legacy)

    def test_only_new_profile_has_data(self):
        self.legacy.mkdir()
        self.database(self.profile, 'semantic/memory.sqlite')
        self.assertEqual(self.select(), self.profile)

    def test_verified_profile_uses_copied_database(self):
        name = 'semantic/memory.sqlite'
        self.database(self.legacy, name)
        self.database(self.profile, name)
        self.marker([name])
        self.assertEqual(self.select(), self.profile)

    def test_disappearing_marker_blocks_restart_with_both_profiles(self):
        name = 'workspace/studio.sqlite'
        original = self.database(self.legacy, name)
        current = self.database(self.profile, name, value='after migration')
        original_bytes, current_bytes = original.read_bytes(), current.read_bytes()
        marker = self.marker([name])
        self.assertEqual(self.select(), self.profile)
        marker.unlink()
        with self.assertRaisesRegex(sp.ProfileError, 'NAZERA și ResearchStudioAI.*Recuperarea profilului'):
            self.select()
        self.assertEqual((original.read_bytes(), current.read_bytes()), (original_bytes, current_bytes))

    def test_two_profiles_with_artifacts_or_credentials_are_ambiguous(self):
        artifact = self.profile / 'workspace' / 'workspaces' / 'artifact.txt'
        artifact.parent.mkdir(parents=True)
        artifact.write_text('local artifact', encoding='utf-8')
        self.legacy.mkdir()
        (self.legacy / 'gemini.json').write_text('{}', encoding='utf-8')
        with self.assertRaisesRegex(sp.ProfileError, 'marcajul .* lipsește'):
            self.select()

    @unittest.skipUnless(os.name == 'nt', 'Windows profile selection')
    def test_all_components_keep_profile_during_marker_loss(self):
        name = 'workspace/studio.sqlite'
        self.database(self.legacy, name)
        self.database(self.profile, name)
        marker = self.marker([name])
        self.assertEqual(sp.workspace_data(), self.profile / 'workspace')
        marker.unlink()
        alternate = self.base / 'alternate'
        with patch.dict(os.environ, {'RSA_DATA': str(alternate), 'LOCALAPPDATA': str(alternate)}):
            self.assertEqual(quotas.data_path(), self.profile / 'workspace')
            self.assertEqual(engine.workspace('1' * 12).parent, self.profile / 'workspace' / 'workspaces')
            self.assertEqual(credentials.location(), self.profile / 'gemini.json')
            self.assertEqual(external_providers.root(), self.profile / 'providers')
            self.assertEqual(intelligence_lab.storage(), self.profile / 'intelligence')
            self.assertEqual(semantic_memory.root(), self.profile / 'semantic')
            self.assertEqual(data_engine.root(), self.profile / 'workspace' / 'datasets_library')
            self.assertEqual(model_registry.path(), self.profile / 'workspace' / 'model_registry.json')
        self.assertFalse(alternate.exists())
        self.assertFalse((self.legacy / 'providers').exists())

    def test_profile_error_is_handled_before_application_imports(self):
        app = Path(sp.__file__).resolve().parent / 'app.py'
        import hashlib
        prefix = b'\n'.join(app.read_bytes().replace(b'\r\n', b'\n').split(b'\n')[:17])
        # Refuse to execute a changed/unreviewed entry prefix.
        self.assertEqual(hashlib.sha256(prefix).hexdigest(),
                         '6710da20e582feb30c54c77a833da2c8a81bcb9d4a65f0e9f60d191d5971a221')
        sentinel = self.base / 'cold-profile-sentinel'
        env = {'LOCALAPPDATA': str(sentinel), 'RSA_DATA': str(sentinel)}
        if os.name == 'nt':
            env['SystemRoot'] = os.environ['SystemRoot']
        result = subprocess.run(
            [sys.executable, '-I', '-S', '-B', '-X', 'utf8', '-X', 'importtime', str(app)],
            cwd=self.base, env=env, capture_output=True, encoding='utf-8', timeout=10,
        )
        self.assertEqual(result.returncode, 3)
        self.assertIn('HOLD_CURRENT_START', result.stdout.splitlines())
        self.assertIn('Intrare directa refuzata. Folositi START.bat pentru verificare.', result.stdout.splitlines())
        self.assertIn('Niciun profil accesat. Niciun serviciu pornit.', result.stdout.splitlines())
        self.assertNotIn('Recuperarea profilului', result.stdout + result.stderr)
        self.assertNotIn('Traceback', result.stderr)
        imports = [line.rsplit('|', 1)[-1].strip() for line in result.stderr.splitlines()
                   if line.startswith('import time:')]
        self.assertIn('encodings', imports)
        self.assertTrue(set(imports) <= set(sys.builtin_module_names) | {'_frozen_importlib_external', '_frozen_importlib', 'zipimport', 'codecs', 'encodings', 'encodings.aliases', 'encodings.utf_8', 'encodings.cp1252', 'io', 'abc', 'time', 'marshal', 'posix', 'nt', '_io', '_codecs', '_abc', '_signal', '_thread', '_warnings', '_weakref', 'winreg', 'imported package'})
        self.assertFalse(sentinel.exists())

    @unittest.skipUnless(os.name == 'nt', 'Windows profile selection')
    def test_startup_stops_before_writing_with_two_profiles(self):
        source = self.database(self.legacy, 'workspace/studio.sqlite')
        destination = self.database(self.profile, 'providers/providers.sqlite')
        before = (source.read_bytes(), destination.read_bytes())
        with self.assertRaisesRegex(sp.ProfileError, 'NAZERA și ResearchStudioAI.*Recuperarea profilului'):
            self.select()
        self.assertEqual((source.read_bytes(), destination.read_bytes()), before)
        app = Path(sp.__file__).resolve().parent / 'app.py'
        import hashlib
        prefix = b'\n'.join(app.read_bytes().replace(b'\r\n', b'\n').split(b'\n')[:17])
        # Refuse to execute a changed/unreviewed entry prefix.
        self.assertEqual(hashlib.sha256(prefix).hexdigest(),
                         '6710da20e582feb30c54c77a833da2c8a81bcb9d4a65f0e9f60d191d5971a221')
        env = {'LOCALAPPDATA': str(self.base), 'RSA_DATA': ''}
        if os.name == 'nt':
            env['SystemRoot'] = os.environ['SystemRoot']
        result = subprocess.run(
            [sys.executable, '-I', '-S', '-B', '-X', 'utf8', '-X', 'importtime', str(app)],
            cwd=self.base, env=env, capture_output=True, encoding='utf-8', timeout=10,
        )
        self.assertEqual(result.returncode, 3)
        self.assertIn('HOLD_CURRENT_START', result.stdout.splitlines())
        self.assertIn('Intrare directa refuzata. Folositi START.bat pentru verificare.', result.stdout.splitlines())
        self.assertIn('Niciun profil accesat. Niciun serviciu pornit.', result.stdout.splitlines())
        self.assertNotIn('Recuperarea profilului', result.stdout + result.stderr)
        self.assertNotIn('Traceback', result.stderr)
        imports = [line.rsplit('|', 1)[-1].strip() for line in result.stderr.splitlines()
                   if line.startswith('import time:')]
        self.assertIn('encodings', imports)
        self.assertTrue(set(imports) <= set(sys.builtin_module_names) | {'_frozen_importlib_external', '_frozen_importlib', 'zipimport', 'codecs', 'encodings', 'encodings.aliases', 'encodings.utf_8', 'encodings.cp1252', 'io', 'abc', 'time', 'marshal', 'posix', 'nt', '_io', '_codecs', '_abc', '_signal', '_thread', '_warnings', '_weakref', 'winreg', 'imported package'})
        self.assertEqual((source.read_bytes(), destination.read_bytes()), before)
        self.assertFalse((self.profile / 'workspace').exists())
        self.assertFalse((self.legacy / 'providers').exists())

    def test_missing_or_empty_migrated_database_stops_startup(self):
        name = 'workspace/studio.sqlite'
        self.marker([name])
        with self.assertRaisesRegex(sp.ProfileError, 'studio.sqlite'):
            self.select()
        database = self.profile / name
        self.assertFalse(database.exists())
        database.parent.mkdir()
        database.touch()
        with self.assertRaisesRegex(sp.ProfileError, 'studio.sqlite'):
            self.select()

    def test_every_marked_database_is_required_and_checked(self):
        self.marker(list(sp.PROFILE_DATABASES))
        databases = [self.database(self.profile, name) for name in sp.PROFILE_DATABASES]
        self.assertEqual(self.select(), self.profile)
        for database in databases:
            with self.subTest(database=database.name):
                original = database.read_bytes()
                database.write_bytes(b'corrupt database')
                with self.assertRaisesRegex(sp.ProfileError, database.name + '.*invalidă'):
                    self.select()
                database.write_bytes(original)

    def test_legacy_database_cannot_be_omitted_from_copy(self):
        self.database(self.legacy, 'providers/providers.sqlite')
        self.marker([])
        with self.assertRaisesRegex(sp.ProfileError, 'providers.sqlite'):
            self.select()

    def test_orphan_journal_cannot_be_treated_as_fresh_database(self):
        database = self.profile / 'workspace' / 'quota.sqlite'
        database.parent.mkdir(parents=True)
        database.with_name(database.name + '-wal').write_bytes(b'pending transaction')
        with self.assertRaisesRegex(sp.ProfileError, 'quota.sqlite.*lipsește'):
            self.select()
        self.assertFalse(database.exists())

    def test_incomplete_migration_recovers_from_latest_verified_copy(self):
        name = 'workspace/quota.sqlite'
        self.database(self.legacy, name)
        current = self.database(self.profile, name, value='after migration')
        artifact = current.parent / 'new-artifact.txt'
        artifact.write_text('created after migration', encoding='utf-8')
        self.marker([name])
        backup = self.base / 'backup-after-migration'
        shutil.copytree(self.profile, backup)
        current.rename(self.base / 'detached-quota.sqlite')
        with self.assertRaisesRegex(sp.ProfileError, 'quota.sqlite.*lipsește'):
            self.select()
        shutil.copy2(backup / name, current)
        self.assertEqual(self.select(), self.profile)
        with closing(sqlite3.connect(current.as_uri() + '?mode=ro', uri=True)) as connection:
            self.assertEqual(connection.execute('SELECT value FROM calls').fetchone(), ('after migration',))
        self.assertEqual(artifact.read_bytes(), (backup / 'workspace/new-artifact.txt').read_bytes())

    def test_invalid_marker_path_fails_closed(self):
        self.marker(['../workspace/studio.sqlite'])
        with self.assertRaises(sp.ProfileError):
            self.select()

    def test_explicit_workspace_override_precedes_profile(self):
        override = self.base / 'manual-workspace'
        with patch.dict(os.environ, {'RSA_DATA': str(override)}):
            self.assertEqual(sp.workspace_data(), override.resolve())
            self.assertEqual(sp.user_data_root(), override.resolve())
            self.assertEqual(external_providers.root(), override / 'providers')
            if os.name == 'nt':
                self.assertEqual(credentials.location(), override / 'gemini.json')
        self.assertEqual(sp.workspace_data(), override.resolve())
        self.assertFalse(self.profile.exists())
        self.assertFalse(self.legacy.exists())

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
