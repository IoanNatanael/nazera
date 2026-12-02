"""Persistent workspace location, with non-destructive first-run migration."""
import os, shutil, tempfile, threading
from pathlib import Path
LOCK=threading.RLock()
ROOT=Path(__file__).resolve().parent
NOTICE=''

def workspace_data():
    global NOTICE
    if os.environ.get('RSA_DATA'):
        p=Path(os.environ['RSA_DATA']).resolve();p.mkdir(parents=True,exist_ok=True);return p
    if os.name!='nt':
        p=ROOT/'data';p.mkdir(parents=True,exist_ok=True);return p
    return migrate_workspace(Path(os.environ['LOCALAPPDATA'])/'ResearchStudioAI'/'workspace',ROOT/'data')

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
