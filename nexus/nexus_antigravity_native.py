"""M164 native launch/termination primitive; not an authority or sandbox.

Only trusted host code may call it after independent native admission. The
controller requires actual native standing authorization and Free-only checks.
"""
from dataclasses import dataclass
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import threading
import time

MAX_STREAM = 512 * 1024
# Trusted Python starts outside the worktree and waits for job assignment.
# No model-selected program runs before the parent releases the one-byte gate.
_SHIM = ('import sys,subprocess; '
         'sys.exit(subprocess.Popen(sys.argv[2:],cwd=sys.argv[1],'
         'stdin=subprocess.DEVNULL,shell=False).wait() '
         'if sys.stdin.buffer.read(1)==b"G" else 125)')


def headless_argv(exe, prompt, model, effort, seconds):
    """Fixed documented print protocol; model/effort from trusted host, not job."""
    exe = Path(exe)
    if (not exe.is_absolute() or exe.name.lower() != 'agy.exe'
            or not isinstance(prompt, str) or not prompt.strip() or '\0' in prompt
            or not isinstance(model, str) or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.-]{0,100}', model)
            or effort not in ('low', 'medium', 'high')
            or type(seconds) is not int or not 1 <= seconds <= 3600):
        raise ValueError('AGY_INVALID_NATIVE_ARGS')
    settings = json.dumps({'agentMode': 'accept-edits', 'enableTerminalSandbox': True,
                           'toolPermission': 'proceed-in-sandbox', 'useG1Credits': False,
                           'modelProvider': ''},
                          separators=(',', ':'))
    args = [str(exe), '--mode=accept-edits', '--sandbox', '--settings', settings,
            '--model', model, '--effort', effort, '--output-format', 'stream-json',
            '--print-timeout', str(seconds)+'s', '--print='+prompt]
    # Windows command line includes the trusted trampoline and workspace path.
    if len(subprocess.list2cmdline(args).encode('utf-16-le')) // 2 > 24000:
        raise ValueError('AGY_NATIVE_ARGS_TOO_LONG')
    return args


@dataclass(frozen=True)
class NativeObservation:
    started: bool = False
    exit_code: int | None = None
    stdout: bytes = b''
    reason: str = 'AGY_NATIVE_NOT_STARTED'
    tree_stopped: bool = False
    stderr_bytes: int = 0


class _Job:
    """Native Windows Job Object with no breakaway and kill-on-close."""
    def __init__(self):
        import ctypes as c
        from ctypes import wintypes as w
        self.c = c
        k = self.k = c.WinDLL('kernel32', use_last_error=True)
        class Basic(c.Structure):
            _fields_ = [('per_process', c.c_longlong), ('per_job', c.c_longlong),
                        ('flags', w.DWORD), ('min_ws', c.c_size_t), ('max_ws', c.c_size_t),
                        ('active_limit', w.DWORD), ('affinity', c.c_size_t),
                        ('priority', w.DWORD), ('scheduling', w.DWORD)]
        class IO(c.Structure):
            _fields_ = [(name, c.c_ulonglong) for name in ('read_ops','write_ops','other_ops','read_bytes','write_bytes','other_bytes')]
        class Extended(c.Structure):
            _fields_ = [('basic', Basic), ('io', IO)] + [(n,c.c_size_t) for n in ('process_memory','job_memory','peak_process','peak_job')]
        class Accounting(c.Structure):
            _fields_ = [(n,c.c_longlong) for n in ('user','kernel','period_user','period_kernel')] + [(n,w.DWORD) for n in ('faults','total','active','terminated')]
        self.Accounting = Accounting
        for name, result, args in (
            ('CreateJobObjectW', w.HANDLE, [c.c_void_p,w.LPCWSTR]),
            ('SetInformationJobObject', w.BOOL, [w.HANDLE,c.c_int,c.c_void_p,w.DWORD]),
            ('AssignProcessToJobObject', w.BOOL, [w.HANDLE,w.HANDLE]),
            ('TerminateJobObject', w.BOOL, [w.HANDLE,w.UINT]),
            ('QueryInformationJobObject', w.BOOL, [w.HANDLE,c.c_int,c.c_void_p,w.DWORD,c.c_void_p]),
            ('CloseHandle', w.BOOL, [w.HANDLE])):
            fn = getattr(k,name); fn.restype = result; fn.argtypes = args
        self.handle = k.CreateJobObjectW(None,None)
        if not self.handle:
            raise c.WinError(c.get_last_error())
        info = Extended(); info.basic.flags = 0x2000
        if not k.SetInformationJobObject(self.handle,9,c.byref(info),c.sizeof(info)):
            self.close()
            raise c.WinError(c.get_last_error())

    def assign(self, proc):
        if not self.k.AssignProcessToJobObject(self.handle,int(proc._handle)):
            raise self.c.WinError(self.c.get_last_error())

    def stop(self):
        if not self.k.TerminateJobObject(self.handle,1):
            return False
        end = time.monotonic()+3
        while time.monotonic()<end:
            info = self.Accounting()
            if not self.k.QueryInformationJobObject(self.handle,1,self.c.byref(info),self.c.sizeof(info),None):
                return False
            if info.active == 0:
                return True
            time.sleep(.025)
        return False

    def close(self):
        if self.handle:
            self.k.CloseHandle(self.handle)
            self.handle = None


def run_windows(argv, *, workspace, env, deadline, cancel):
    """Launch one trusted argv in a prepared worktree; never retries.

    STOP/PAUSE share cancel. Result is an observation, never an authorization
    or a success receipt. Caller must independently authorize env/workspace,
    effective account/billing and the selected trusted-user scope first.
    This is lifecycle control, not an OS filesystem/network sandbox.
    """
    if os.name != 'nt':
        return NativeObservation(reason='AGY_NATIVE_WINDOWS_REQUIRED')
    if cancel.is_set() or time.time() >= deadline:
        return NativeObservation(reason='STOP_OR_PAUSE' if cancel.is_set() else 'AGY_TIMEOUT')
    workspace = Path(workspace).resolve(strict=True)
    if not workspace.is_dir() or not argv or not Path(argv[0]).is_absolute():
        raise ValueError('AGY_NATIVE_WORKSPACE_OR_EXE')
    proc = job = None
    started = stopped = False
    code = None
    reason = 'AGY_NATIVE_START_FAILED'
    output = [bytearray(),bytearray()]
    overflow, read_failed = threading.Event(),threading.Event()
    readers = []
    def drain(pipe, target):
        try:
            with pipe:
                while True:
                    chunk = pipe.read(8192)
                    if not chunk:
                        break
                    room = MAX_STREAM-len(target)
                    target.extend(chunk[:room])
                    if len(chunk)>room:
                        overflow.set()
                        break
        except OSError:
            read_failed.set()
    try:
        job = _Job()
        python = str(Path(sys.executable).resolve(strict=True))
        args = [python,'-I','-S','-c',_SHIM,str(workspace),*argv]
        proc = subprocess.Popen(args,cwd=str(Path(python).parent),env=dict(env),
                                stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,
                                shell=False,bufsize=0,creationflags=subprocess.CREATE_NO_WINDOW)
        job.assign(proc)
        for pipe,target in zip((proc.stdout,proc.stderr),output):
            reader = threading.Thread(target=drain,args=(pipe,target),daemon=True)
            reader.start(); readers.append(reader)
        if cancel.is_set() or time.time() >= deadline:
            reason = 'STOP_OR_PAUSE' if cancel.is_set() else 'AGY_TIMEOUT'
        else:
            # Treat even a failed gate write as potentially launched.
            started = True
            if proc.stdin.write(b'G') != 1:
                raise OSError('gate write')
            proc.stdin.close()
            while True:
                if cancel.is_set():
                    reason = 'STOP_OR_PAUSE'; break
                if time.time() >= deadline:
                    reason = 'AGY_TIMEOUT'; break
                if overflow.is_set() or read_failed.is_set():
                    reason = 'AGY_STREAM_LIMIT' if overflow.is_set() else 'AGY_NATIVE_STREAM_UNKNOWN'; break
                code = proc.poll()
                if code is not None:
                    reason = 'AGY_NATIVE_EXIT_OBSERVED'; break
                time.sleep(.025)
    except (OSError,ValueError,RuntimeError):
        reason = 'AGY_NATIVE_EXECUTION_UNKNOWN' if started else 'AGY_NATIVE_START_FAILED'
    finally:
        if proc is not None:
            if proc.stdin and not proc.stdin.closed:
                try:
                    proc.stdin.close()
                except OSError:
                    pass
            try:
                stopped = job is not None and job.stop()
            except OSError:
                stopped = False
            try:
                if proc.poll() is None:
                    proc.kill()
                proc.wait(timeout=3)
            except (OSError,subprocess.TimeoutExpired):
                stopped = False
        if job is not None:
            job.close()
        for reader in readers:
            reader.join(1)
        if any(reader.is_alive() for reader in readers) or read_failed.is_set():
            reason = 'AGY_NATIVE_STREAM_UNKNOWN'
        if overflow.is_set():
            reason = 'AGY_STREAM_LIMIT'
        if started and not stopped:
            reason = 'AGY_NATIVE_TERMINATION_UNKNOWN'
    return NativeObservation(started,code,bytes(output[0]),reason,stopped,len(output[1]))
