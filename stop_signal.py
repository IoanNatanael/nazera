"""Independent, sticky operator stop signal; no HTTP, credentials or SQLite.

Only a fixed marker in an explicitly selected existing workspace is written.
The owning host observes it at every execution boundary and in a watchdog.
No automatic reset. The caller must select the actual active workspace.
"""
import argparse
import os
from pathlib import Path
import stat

NAME='.nazera-emergency-stop'

def requested(workspace):
    try:
        (Path(workspace)/NAME).lstat()
        return True
    except FileNotFoundError:return False
    except OSError:return True

def request(workspace):
    root=Path(workspace).absolute()
    if not root.is_dir() or root.resolve()!=root:raise ValueError('Select the canonical existing workspace')
    path=root/NAME
    try:
        fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|getattr(os,'O_NOFOLLOW',0),0o600)
    except FileExistsError:return
    with os.fdopen(fd,'wb') as out:
        out.write(b'STOP\n');out.flush();os.fsync(out.fileno())
    if os.name!='nt':
        fd=os.open(root,os.O_RDONLY|os.O_DIRECTORY)
        try:os.fsync(fd)
        finally:os.close(fd)

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--workspace',required=True)
    args=parser.parse_args()
    request(args.workspace)
    print('STOP REQUESTED. Marker is persistent. Confirm cleanup in owning host.')
if __name__=='__main__':main()
