"""Read the exact validated file descriptor; never verify then reopen a path."""
import hashlib
import os
import stat
from pathlib import Path

def read_snapshot(root,name,limit,*,digest=None,size=None):
    if (not isinstance(name,str) or not name or '\\' in name or ':' in name
            or any(part in ('','.','..') for part in name.split('/'))
            or type(limit) is not int or limit<0):
        raise ValueError('Invalid artifact path or limit')
    root=Path(root).absolute()
    relative=Path(name)
    if relative.is_absolute() or root.is_symlink():raise ValueError('Invalid artifact root')
    import engineering_execution as ex
    try:
        with ex.open_artifact(root,relative) as source:
            before=os.fstat(source.fileno())
            if not stat.S_ISREG(before.st_mode) or before.st_nlink!=1 or before.st_size>limit:
                raise ValueError('Artifact type or size rejected')
            raw=source.read(limit+1)
            after=os.fstat(source.fileno())
        if (len(raw)>limit or len(raw)!=before.st_size or before.st_size!=after.st_size
                or before.st_mtime_ns!=after.st_mtime_ns or before.st_ino!=after.st_ino or after.st_nlink!=1):
            raise ValueError('Artifact changed during read')
        if size is not None and (type(size) is not int or size!=len(raw)):
            raise ValueError('Artifact size mismatch')
        if digest is not None and hashlib.sha256(raw).hexdigest()!=digest:
            raise ValueError('Artifact digest mismatch')
        return raw
    except (OSError,ex.runtime.EngineeringFailure) as exc:
        raise ValueError('Artifact unavailable or unsafe') from exc
