"""Explicit approval of detected trusted executables; never approve on discovery.

No model-facing mutation API. Maintainers supply an offline JSON allowlist.
This is binary identity verification, not a sandbox or DLL supply-chain audit.
"""
import hashlib
import json
import os
import re
import stat
from datetime import datetime, timezone
from pathlib import Path
import storage_paths

def registry_path():
    return storage_paths.user_data_root()/'approved-executables.json'

def _records():
    path=registry_path()
    if not path.is_file() or path.is_symlink():return {}
    try:
        if path.stat().st_size>128*1024:raise ValueError()
        data=json.loads(path.read_text(encoding='utf-8'))
        if not isinstance(data,dict) or set(data)!={'schema','executables'} or data['schema']!=1 or not isinstance(data['executables'],dict):
            raise ValueError()
        return data['executables']
    except (OSError,ValueError,TypeError):
        return {}

def digest_file(path):
    path=Path(path)
    if not path.is_absolute() or path.is_symlink() or path.resolve(strict=True)!=path:
        raise ValueError('Noncanonical executable')
    if not stat.S_ISREG(path.stat().st_mode):raise ValueError('Not a regular executable')
    before=path.stat()
    digest=hashlib.sha256()
    with path.open('rb') as handle:
        for chunk in iter(lambda:handle.read(1024*1024),b''):digest.update(chunk)
    after=path.stat()
    if (before.st_size,before.st_mtime_ns,before.st_ino)!=(after.st_size,after.st_mtime_ns,after.st_ino):
        raise ValueError('Executable changed during verification')
    return digest.hexdigest()

def approved(tool,path,template,profile='trusted-native'):
    if path is None:return False
    try:
        rec=_records().get(tool)
        if (not isinstance(rec,dict) or set(rec)!={'path','sha256','version','templates','profile','status','approved_at'}
            or rec['profile']!=profile or rec['status']!='approved' or not isinstance(rec['version'],str) or not rec['version'].strip()
            or not isinstance(rec['templates'],list) or template not in rec['templates']
            or not isinstance(rec['sha256'],str) or not re.fullmatch('[a-f0-9]{64}',rec['sha256'])):
            return False
        timestamp=datetime.fromisoformat(rec['approved_at'])
        if timestamp.tzinfo is None or timestamp.timestamp()>datetime.now(timezone.utc).timestamp()+300:return False
        path=Path(path)
        if not isinstance(rec['path'],str) or Path(rec['path'])!=path or not path.is_absolute():return False
        return digest_file(path)==rec['sha256']
    except (OSError,ValueError,TypeError,RuntimeError):
        return False
