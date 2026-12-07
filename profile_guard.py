"""Exclusive cooperating host process ownership, keyed by canonical storage path.

Windows: named kernel object lifetime, not thread-owned mutex acquisition.
POSIX: nonblocking advisory flock on a permanent file. Never unlink the lock.
This is not a security boundary against arbitrary same-user native code.
"""
import hashlib
import os
from pathlib import Path
import threading

_LOCK=threading.RLock()
_HANDLES={}
_PID=os.getpid()

class ProfileBusy(RuntimeError):
    pass

def acquire(path):
    path=Path(path).resolve()
    key=os.path.normcase(str(path))
    with _LOCK:
        if os.getpid()!=_PID:
            raise ProfileBusy('Forked host cannot inherit execution authority')
        if key in _HANDLES:return
        if os.name=='nt':
            import ctypes
            from ctypes import wintypes as wt
            api=ctypes.WinDLL('kernel32',use_last_error=True)
            create=api.CreateMutexW
            create.argtypes=(wt.LPVOID,wt.BOOL,wt.LPCWSTR)
            create.restype=wt.HANDLE
            close=api.CloseHandle
            close.argtypes=(wt.HANDLE,);close.restype=wt.BOOL
            name='Global\\NAZERA-profile-'+hashlib.sha256(key.encode('utf-8')).hexdigest()
            ctypes.set_last_error(0)
            handle=create(None,False,name)
            error=ctypes.get_last_error()
            if not handle:raise ProfileBusy('Profile ownership unavailable')
            if error==183:
                close(handle)
                raise ProfileBusy('Profile already owned by another process')
            _HANDLES[key]=handle
        else:
            import fcntl
            path.mkdir(parents=True,exist_ok=True)
            flags=os.O_CREAT|os.O_RDWR|os.O_NOFOLLOW
            fd=os.open(path/'.nazera-process.lock',flags,0o600)
            try:
                fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
            except OSError as exc:
                os.close(fd)
                raise ProfileBusy('Profile ownership unavailable or busy') from exc
            _HANDLES[key]=fd
