"""Persistent workspace location, with non-destructive first-run migration."""
import json, os, shutil, tempfile, threading
from pathlib import Path
from identity import DATA_DIRECTORY, LEGACY_DATA_DIRECTORY

LOCK=threading.RLock()
ROOT=Path(__file__).resolve().parent
NOTICE=''
MIGRATION_MARKER = '.migration-complete.json'
PROFILE_DATABASES = {
    'workspace/studio.sqlite', 'workspace/quota.sqlite', 'providers/providers.sqlite',
    'intelligence/benchmarks.sqlite', 'semantic/memory.sqlite',
}


def user_data_root():
    local_app_data = os.environ.get('LOCALAPPDATA')
    if not local_app_data:
        raise OSError('LOCALAPPDATA indisponibil')
    base = Path(local_app_data)
    preferred = base / DATA_DIRECTORY
    legacy = base / LEGACY_DATA_DIRECTORY
    marker = preferred / MIGRATION_MARKER
    if not marker.exists():
        return legacy if legacy.is_dir() else preferred

    try:
        migration = json.loads(marker.read_text(encoding='utf-8'))
        databases = migration['databases']
        if type(migration['schema']) is not int or migration['schema'] != 1 or not isinstance(databases, list):
            raise ValueError('Format necunoscut')
        if any(not isinstance(path, str) or path not in PROFILE_DATABASES for path in databases):
            raise ValueError('Cale de bază invalidă')
    except (OSError, ValueError, KeyError, TypeError) as exc:
        raise RuntimeError('Marcajul de migrare al profilului este invalid.') from exc

    required = set(databases)
    required.update(relative for relative in PROFILE_DATABASES if (legacy / relative).is_file())
    for relative in sorted(required):
        database = preferred / relative
        if not database.is_file() or database.stat().st_size == 0:
            raise RuntimeError(f'Profilul migrat este incomplet. Verifică baza de date {relative}.')
    return preferred

def workspace_data():
    global NOTICE
    if os.environ.get('RSA_DATA'):
        p=Path(os.environ['RSA_DATA']).resolve();p.mkdir(parents=True,exist_ok=True);return p
    if os.name!='nt':
        p=ROOT/'data';p.mkdir(parents=True,exist_ok=True);return p
    return migrate_workspace(user_data_root()/'workspace', ROOT/'data')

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
