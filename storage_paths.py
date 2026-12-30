"""Resolve the storage profile once, before a session opens application data."""
import json
import os
import shutil
import sqlite3
import sys
import tempfile
import threading
from contextlib import closing
from dataclasses import dataclass
from pathlib import Path

from identity import DATA_DIRECTORY, LEGACY_DATA_DIRECTORY
import profile_guard

LOCK=threading.RLock()
ROOT=Path(__file__).resolve().parent
NOTICE=''
MIGRATION_MARKER = '.migration-complete.json'
PROFILE_DATABASES = {
    'workspace/studio.sqlite': 'missions',
    'workspace/quota.sqlite': 'calls',
    'providers/providers.sqlite': 'config',
    'intelligence/benchmarks.sqlite': 'results',
    'semantic/memory.sqlite': 'chunks',
}
# Learning inventory is validated by the authorized host, not by normal OFF startup.
LEARNING_DATABASES = {'OBSERVE': 'learning/observe.sqlite', 'SHADOW': 'learning/shadow.sqlite'}



class ProfileError(RuntimeError):
    def __init__(self, message):
        super().__init__(f'{message} Urmează „Recuperarea profilului” din CONTRIBUTING.md.')


@dataclass(frozen=True)
class StoragePaths:
    profile: Path
    workspace: Path


_session_paths: StoragePaths | None = None


def _contains_file(path):
    if path.is_symlink() or not path.is_dir():
        return True
    return any(_contains_file(entry) for entry in path.iterdir())


def _has_profile_data(root):
    try:
        entries = list(root.iterdir())
    except FileNotFoundError:
        return False
    return any(
        _contains_file(entry)
        for entry in entries
        if entry.name not in ('backups', MIGRATION_MARKER,'.nazera-process.lock')
    )


def _present_databases(root):
    return {
        relative for relative in PROFILE_DATABASES
        if any((root / (relative + suffix)).exists() for suffix in ('', '-wal', '-journal', '-shm'))
    }


def _validate_databases(root, names):
    for relative in sorted(names):
        database = root / relative
        if not database.is_file() or database.stat().st_size == 0:
            raise ProfileError(f'Profilul {root} este incomplet. Baza de date {relative} lipsește sau este goală.')
        try:
            with closing(sqlite3.connect(database.as_uri() + '?mode=ro', uri=True, timeout=5)) as connection:
                table = connection.execute(
                    "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = ?",
                    (PROFILE_DATABASES[relative],),
                ).fetchone()
                if not table or connection.execute('PRAGMA quick_check(1)').fetchall() != [('ok',)]:
                    raise sqlite3.DatabaseError('Structură SQLite invalidă')
        except sqlite3.Error as exc:
            raise ProfileError(f'Baza de date {relative} din profilul {root} este invalidă sau inaccesibilă.') from exc


def _select_windows_profile(base):
    preferred = base / DATA_DIRECTORY
    legacy = base / LEGACY_DATA_DIRECTORY
    marker = preferred / MIGRATION_MARKER

    try:
        migration = json.loads(marker.read_text(encoding='utf-8'))
    except FileNotFoundError:
        legacy_has_data = _has_profile_data(legacy)
        preferred_has_data = _has_profile_data(preferred)
        if legacy_has_data and preferred_has_data:
            raise ProfileError(
                f'Profilurile {DATA_DIRECTORY} și {LEGACY_DATA_DIRECTORY} conțin date, '
                f'iar marcajul {MIGRATION_MARKER} lipsește.'
            ) from None
        selected = legacy if legacy_has_data else preferred
        _validate_databases(selected, _present_databases(selected))
        return selected
    except (OSError, ValueError) as exc:
        raise ProfileError(f'Marcajul {marker} este invalid sau inaccesibil.') from exc

    try:
        databases = migration['databases']
        if type(migration['schema']) is not int or migration['schema'] != 1 or not isinstance(databases, list):
            raise ValueError('Format necunoscut')
        if any(not isinstance(path, str) or path not in PROFILE_DATABASES for path in databases):
            raise ValueError('Cale de bază invalidă')
    except (ValueError, KeyError, TypeError) as exc:
        raise ProfileError(f'Marcajul {marker} este invalid.') from exc

    required = set(databases) | _present_databases(legacy) | _present_databases(preferred)
    _validate_databases(preferred, required)
    return preferred


def session_paths(*, verify_fresh=None):
    global _session_paths
    with LOCK:
        rehearsal=sys.modules.get("project_file_import_rehearsal_fixture")
        if _session_paths is None and rehearsal is not None and rehearsal._ATTEMPTED:
            raise ProfileError('Rehearsal HOLD')
        if verify_fresh is not None:
            if _session_paths is not None or not os.environ.get('RSA_DATA'):
                raise OSError('Fresh override required')
            verify_fresh()
        if _session_paths is None:
            override = os.environ.get('RSA_DATA')
            if override or os.name != 'nt':
                profile = Path(override).resolve() if override else ROOT / 'data'
                if verify_fresh is None:
                    profile.mkdir(parents=True, exist_ok=True)
                else:
                    verify_fresh()
                    if str(profile) != override:
                        raise OSError('Fresh override changed')
                workspace = profile
            else:
                local_app_data = os.environ.get('LOCALAPPDATA')
                if not local_app_data:
                    raise OSError('LOCALAPPDATA indisponibil')
                profile = _select_windows_profile(Path(local_app_data).resolve()).resolve()
                workspace = profile / 'workspace'
            try:
                # Lock both profile and actual workspace before any migration.
                profile_guard.acquire(profile)
                if verify_fresh is not None:
                    verify_fresh()
                profile_guard.acquire(workspace)
                if verify_fresh is not None:
                    verify_fresh()
            except (profile_guard.ProfileBusy,OSError) as exc:
                raise ProfileError('Profilul este ocupat sau autoritatea exclusivă nu este disponibilă.') from exc
            if workspace!=profile:
                workspace = migrate_workspace(workspace, ROOT / 'data')
            _session_paths = StoragePaths(profile, workspace)
        return _session_paths


def user_data_root():
    return session_paths().profile


def workspace_data():
    return session_paths().workspace


def migrate_workspace(target,legacy):
    global NOTICE
    with LOCK:
        if target.exists():
            if legacy.exists() and not NOTICE:
                NOTICE='Date permanente existente; folderul data vechi este păstrat ca backup, nu se combină automat.'
            return target
        target.parent.mkdir(parents=True,exist_ok=True)
        if not legacy.exists():
            target.mkdir(exist_ok=True);return target
        # Copy into a temporary sibling and publish only after successful copy.
        tmp=Path(tempfile.mkdtemp(prefix='workspace-migrate-',dir=target.parent))
        try:
            shutil.copytree(legacy,tmp/'copy')
            (tmp/'copy').rename(target)
            NOTICE='Datele anterioare au fost copiate în directorul permanent. Folderul data original rămâne backup.'
        finally:
            shutil.rmtree(tmp,ignore_errors=True)
        return target


def _install_operator_rehearsal(plan, owned):
    """One exact private bootstrap; no normal resolver/migration/fallback."""
    global _session_paths
    import project_file_import_rehearsal_fixture as fixture
    with LOCK:
        if (_session_paths is not None or os.environ.get("RSA_DATA")
                or not fixture.bootstrap_current(plan,owned)
                or owned.workspace!=owned.profile/"workspace"):
            raise ProfileError("Rehearsal HOLD")
        _session_paths=StoragePaths(owned.profile,owned.workspace)
        return _session_paths
