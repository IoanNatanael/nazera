"""Windows-only private directory creation and handle-based inspection."""
from contextlib import contextmanager
import ctypes as c
from ctypes.wintypes import BOOL, DWORD, HANDLE, LPVOID, LPWSTR

kernel = c.WinDLL("kernel32", use_last_error=True)
security = c.WinDLL("advapi32", use_last_error=True)


def api(lib, name, result, *args):
    fn = getattr(lib, name)
    fn.restype, fn.argtypes = result, args
    return fn


class Attributes(c.Structure):
    _fields_ = [("length", DWORD), ("descriptor", LPVOID), ("inherit", BOOL)]


def checked(ok):
    if not ok:
        raise c.WinError(c.get_last_error())


def console_pair(reader, writer):
    import msvcrt
    mode = api(kernel, "GetConsoleMode", BOOL, HANDLE, LPVOID)
    return all(stream.isatty() and mode(msvcrt.get_osfhandle(stream.fileno()), c.byref(DWORD()))
               for stream in (reader, writer))


free = api(kernel, "LocalFree", LPVOID, LPVOID)
close = api(kernel, "CloseHandle", BOOL, HANDLE)
token_info = api(security, "GetTokenInformation", BOOL, HANDLE, DWORD, LPVOID, DWORD, LPVOID)
sid_string = api(security, "ConvertSidToStringSidW", BOOL, LPVOID, LPVOID)
parse = api(security, "ConvertStringSecurityDescriptorToSecurityDescriptorW",
            BOOL, LPWSTR, DWORD, LPVOID, LPVOID)
create = api(kernel, "CreateDirectoryW", BOOL, LPWSTR, LPVOID)
open_dir = api(kernel, "CreateFileW", HANDLE, LPWSTR, DWORD, DWORD, LPVOID, DWORD, DWORD, HANDLE)
get_info = api(security, "GetSecurityInfo", DWORD, HANDLE, DWORD, DWORD,
               LPVOID, LPVOID, LPVOID, LPVOID, LPVOID)
format_sd = api(security, "ConvertSecurityDescriptorToStringSecurityDescriptorW",
                BOOL, LPVOID, DWORD, DWORD, LPVOID, LPVOID)


def private_descriptor():
    # GetCurrentProcessToken pseudo-handle, TokenUser, TOKEN_USER starts with PSID.
    buf = c.create_string_buffer(256)
    checked(token_info(-4, 1, buf, len(buf), c.byref(DWORD())))
    sid = LPWSTR()
    checked(sid_string(LPVOID.from_buffer(buf), c.byref(sid)))
    try:
        return f"O:{sid.value}D:P(A;OICI;FA;;;{sid.value})"
    finally:
        free(sid)


def mkdir(path):
    descriptor = LPVOID()
    checked(parse(private_descriptor(), 1, c.byref(descriptor), None))
    try:
        attrs = Attributes(c.sizeof(Attributes), descriptor, False)
        checked(create(str(path), c.byref(attrs)))
    finally:
        free(descriptor)


@contextmanager
def locked(path):
    # READ_CONTROL | FILE_LIST_DIRECTORY, share read/write without delete, OPEN_EXISTING,
    # BACKUP_SEMANTICS | OPEN_REPARSE_POINT. No ACL edits.
    handle = open_dir(str(path), 0x20001, 3, None, 3, 0x02200000, None)
    checked(handle != HANDLE(-1).value)
    try:
        yield handle
    finally:
        checked(close(handle))


def private(handle):
    descriptor, text = LPVOID(), LPWSTR()
    # SE_FILE_OBJECT, OWNER_SECURITY_INFORMATION | DACL_SECURITY_INFORMATION
    error = get_info(handle, 1, 5, None, None, None, None, c.byref(descriptor))
    if error:
        raise c.WinError(error)
    try:
        checked(format_sd(descriptor, 1, 5, c.byref(text), None))
        try:
            return text.value == private_descriptor()
        finally:
            free(text)
    finally:
        free(descriptor)
