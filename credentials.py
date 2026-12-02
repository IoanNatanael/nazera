"""Per-user Windows credential storage, protected by DPAPI (no plaintext on disk)."""
import base64
import ctypes
from ctypes import wintypes
import json
import os
from pathlib import Path
import tempfile


def location():
    if os.name != 'nt':
        return None
    root = os.environ.get('LOCALAPPDATA')
    if not root:
        raise OSError('LOCALAPPDATA indisponibil')
    return Path(root) / 'ResearchStudioAI' / 'gemini.json'


class Blob(ctypes.Structure):
    _fields_ = [('cbData', wintypes.DWORD), ('pbData', ctypes.POINTER(ctypes.c_ubyte))]


def _dpapi(data, decrypt=False):
    crypt = ctypes.WinDLL('crypt32', use_last_error=True)
    kernel = ctypes.WinDLL('kernel32', use_last_error=True)
    ptr = ctypes.POINTER(Blob)
    fn = crypt.CryptUnprotectData if decrypt else crypt.CryptProtectData
    fn.argtypes = [ptr, ctypes.c_void_p if decrypt else wintypes.LPCWSTR, ptr,
                   ctypes.c_void_p, ctypes.c_void_p, wintypes.DWORD, ptr]
    fn.restype = wintypes.BOOL
    kernel.LocalFree.argtypes = [ctypes.c_void_p]
    kernel.LocalFree.restype = ctypes.c_void_p
    buf = (ctypes.c_ubyte * len(data)).from_buffer_copy(data)
    source = Blob(len(data), ctypes.cast(buf, ctypes.POINTER(ctypes.c_ubyte)))
    dest = Blob()
    # CRYPTPROTECT_UI_FORBIDDEN; default user scope, not machine scope.
    if not fn(ctypes.byref(source), None, None, None, None, 1, ctypes.byref(dest)):
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        return ctypes.string_at(dest.pbData, dest.cbData)
    finally:
        kernel.LocalFree(ctypes.cast(dest.pbData, ctypes.c_void_p))


def save(key, model, enabled):
    p = location()
    if p is None:
        return False
    p.parent.mkdir(parents=True, exist_ok=True)
    record = {'version': 1, 'encrypted_key': base64.b64encode(_dpapi(key.encode('utf-8'))).decode('ascii'),
              'model': model, 'enabled': sorted(enabled), 'free_confirmed': True}
    tmp = None
    try:
        with tempfile.NamedTemporaryFile(mode='w', encoding='utf-8', dir=p.parent, delete=False) as f:
            tmp = Path(f.name)
            json.dump(record, f)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, p)
    finally:
        if tmp is not None:
            tmp.unlink(missing_ok=True)
    return True


def load():
    p = location()
    if p is None or not p.exists():
        return None
    record = json.loads(p.read_text(encoding='utf-8'))
    if record.get('version') != 1 or record.get('free_confirmed') is not True:
        raise ValueError('Configurație invalidă')
    key = _dpapi(base64.b64decode(record['encrypted_key'], validate=True), decrypt=True).decode('utf-8')
    return key, record['model'], record['enabled']


def forget():
    p = location()
    if p is not None:
        p.unlink(missing_ok=True)
