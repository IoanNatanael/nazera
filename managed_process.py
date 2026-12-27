"""Windows trusted-template lifecycle. No candidate code executes on the host.

A trusted Python bootstrap waits for a one-byte gate before launching the
allowlisted solver. The parent assigns it to a kill-on-close Job first.
Job membership prevents ordinary descendant breakaway, not OS compromise.
"""
import os
import subprocess
import sys
import time
import threading
from dataclasses import dataclass
from types import MappingProxyType

_BOOTSTRAP = (
    "import os,subprocess,sys\n"
    "if os.read(0,1)!=b'G':sys.exit(125)\n"
    "sys.exit(subprocess.call(sys.argv[1:],shell=False))\n"
)

class JobFailure(RuntimeError):
    pass

@dataclass(frozen=True,slots=True)
class _ScannerJobLimits:
    processes:int
    memory_bytes:int

_SCANNER_JOB_PROFILE = _ScannerJobLimits(8,512*1024**2)

class WindowsJob:
    def __init__(self, *, _profile=None):
        if _profile is not None and _profile is not _SCANNER_JOB_PROFILE:
            raise JobFailure("Unknown Job profile")
        if os.name!='nt':raise JobFailure('Windows containment unavailable')
        import ctypes as c
        from ctypes import wintypes as w
        class Basic(c.Structure):
            _fields_=[('PerProcessUserTimeLimit',c.c_longlong),('PerJobUserTimeLimit',c.c_longlong),
                      ('LimitFlags',w.DWORD),('MinimumWorkingSetSize',c.c_size_t),
                      ('MaximumWorkingSetSize',c.c_size_t),('ActiveProcessLimit',w.DWORD),
                      ('Affinity',c.c_size_t),('PriorityClass',w.DWORD),('SchedulingClass',w.DWORD)]
        class Io(c.Structure):
            _fields_=[(n,c.c_ulonglong) for n in ('ReadOperationCount','WriteOperationCount','OtherOperationCount',
                                                   'ReadTransferCount','WriteTransferCount','OtherTransferCount')]
        class Extended(c.Structure):
            _fields_=[('BasicLimitInformation',Basic),('IoInfo',Io),('ProcessMemoryLimit',c.c_size_t),
                      ('JobMemoryLimit',c.c_size_t),('PeakProcessMemoryUsed',c.c_size_t),
                      ('PeakJobMemoryUsed',c.c_size_t)]
        class Accounting(c.Structure):
            _fields_=[(n,c.c_longlong) for n in ('TotalUserTime','TotalKernelTime','ThisPeriodTotalUserTime','ThisPeriodTotalKernelTime')]+[
                (n,w.DWORD) for n in ('TotalPageFaultCount','TotalProcesses','ActiveProcesses','TotalTerminatedProcesses')]
        k=c.WinDLL('kernel32',use_last_error=True)
        for name,args,result in [
            ('CreateJobObjectW',(w.LPVOID,w.LPCWSTR),w.HANDLE),
            ('SetInformationJobObject',(w.HANDLE,c.c_int,w.LPVOID,w.DWORD),w.BOOL),
            ('AssignProcessToJobObject',(w.HANDLE,w.HANDLE),w.BOOL),
            ('TerminateJobObject',(w.HANDLE,w.UINT),w.BOOL),
            ('QueryInformationJobObject',(w.HANDLE,c.c_int,w.LPVOID,w.DWORD,w.LPVOID),w.BOOL),
            ('CloseHandle',(w.HANDLE,),w.BOOL)]:
            fn=getattr(k,name);fn.argtypes=args;fn.restype=result
        self.k=k;self.c=c;self.Accounting=Accounting;self.lock=threading.RLock()
        self.handle=k.CreateJobObjectW(None,None)
        if not self.handle:raise c.WinError(c.get_last_error())
        limits=Extended()
        # KILL_ON_JOB_CLOSE + ACTIVE_PROCESS + JOB_MEMORY; no breakaway flags.
        limits.BasicLimitInformation.LimitFlags=0x2000|0x8|0x200
        limits.BasicLimitInformation.ActiveProcessLimit=_SCANNER_JOB_PROFILE.processes if _profile is _SCANNER_JOB_PROFILE else 32
        limits.JobMemoryLimit=_SCANNER_JOB_PROFILE.memory_bytes if _profile is _SCANNER_JOB_PROFILE else 4*1024**3
        if not k.SetInformationJobObject(self.handle,9,c.byref(limits),c.sizeof(limits)):
            self.close()
            raise JobFailure('Job limits could not be applied')

    @classmethod
    def _scanner_fixture_job(cls):
        """Stricter fixed Job limits only; no launch or admission."""
        return cls(_profile=_SCANNER_JOB_PROFILE)

    def _scanner_terminate_until(self, deadline_ns, clock):
        # No new five-second deadline; preserve the original absolute fence.
        with self.lock:
            if not self.handle or clock()>=deadline_ns:
                raise JobFailure("Job termination unconfirmed")
            if not self.k.TerminateJobObject(self.handle,1):
                raise JobFailure("Job termination failed")
            while self.active():
                remaining=(deadline_ns-clock())/1e9
                if remaining<=0:raise JobFailure("Job still has active processes")
                time.sleep(min(.025,remaining))

    def _scanner_close(self):
        # Retain handle identity on failed close. No automatic retry.
        with self.lock:
            if not self.handle or not self.k.CloseHandle(self.handle):
                raise JobFailure("Job handle close unconfirmed")
            self.handle=None

    def assign(self,p):
        if not self.k.AssignProcessToJobObject(self.handle,int(p._handle)):
            raise JobFailure('Job assignment failed')

    def active(self):
        info=self.Accounting()
        if not self.k.QueryInformationJobObject(self.handle,1,self.c.byref(info),self.c.sizeof(info),None):
            raise JobFailure('Job accounting unavailable')
        return info.ActiveProcesses

    def terminate(self):
        with self.lock:
            if not self.handle:return
            if self.active() and not self.k.TerminateJobObject(self.handle,1):
                raise JobFailure('Job termination failed')
            deadline=time.monotonic()+5
            while self.active():
                if time.monotonic()>=deadline:raise JobFailure('Job still has active processes')
                time.sleep(.025)

    def close(self):
        with self.lock:
            if self.handle:
                handle=self.handle;self.handle=None
                if not self.k.CloseHandle(handle):raise JobFailure('Job handle close failed')

def start_windows(command,*,cwd,env,stdin=None,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,before_start=None):
    """Start trusted bootstrap, assign before solver dispatch, then open gate."""
    job=WindowsJob()
    p=None
    try:
        p=subprocess.Popen([sys.executable,'-I','-S','-c',_BOOTSTRAP,*command],
                           cwd=cwd,env=env,stdin=subprocess.PIPE,stdout=stdout,stderr=stderr,shell=False)
        job.assign(p)
        if before_start is not None:before_start()
        p.stdin.write(b'G');p.stdin.flush()
        if stdin is None:p.stdin.close()
        return p,job
    except BaseException:
        try:
            if p is not None and p.poll() is None:p.kill();p.wait(timeout=5)
        finally:job.close()
        raise

# NZ422 Slice B: fixture-only lifecycle. Nothing here chooses a native
# executable, environment, cwd or starts a process. A future native adapter
# needs separate approval and OS evidence; default native backend is absent.
_SCANNER_LIMIT_NS=90_000_000_000
_SCANNER_CLEANUP_NS=15_000_000_000
_SCANNER_CHUNK=4096
_SCANNER_STDOUT=1024*1024
_SCANNER_STDERR=64*1024
_SCANNER_TICK_NS=25_000_000

@dataclass(frozen=True,slots=True)
class _ScannerTemplate:
    name:str
    program:str

# Fixed benign catalog, not runnable via this module. The trusted fixture
# port receives only one exact template, never argv, executable, cwd or env.
_SCANNER_GATE_PREFIX="import os,sys\nif os.read(0,1)!=b'G':sys.exit(125)\n"
_SCANNER_CATALOG=MappingProxyType({t.name:_ScannerTemplate(t.name,_SCANNER_GATE_PREFIX+t.program) for t in (
    _ScannerTemplate("normal","print('fixture',flush=True)"),
    _ScannerTemplate("tree","import subprocess,sys\np=subprocess.Popen([sys.executable,'-I','-S','-c',\"import subprocess,sys; p=subprocess.Popen([sys.executable,'-I','-S','-c','print(1)']); p.wait()\"]); p.wait()"),
    _ScannerTemplate("stdout_flood","import sys\nsys.stdout.buffer.write(b'x'*(1048576+1))"),
    _ScannerTemplate("stderr_flood","import sys\nsys.stderr.buffer.write(b'x'*(65536+1))"),
    _ScannerTemplate("root_exit_child","import subprocess,sys\nsubprocess.Popen([sys.executable,'-I','-S','-c','import time; time.sleep(2)'])"),
    _ScannerTemplate("stalled_eof","import time\ntime.sleep(2)"),
)})

class _ScannerFixturePort:
    """Trusted offline *test* port, no default native implementation.

    Preparation must set job/root immediately on acquisition, even if a
    later operation raises. Methods are bounded/nonblocking except read and
    wait; those receive absolute or remaining bounds. A root must be a
    waiting bootstrap until release_gate sends exactly G. No native trust
    is inferred from this cooperating Python interface.
    """
    job=None
    root=None
    def create_job(self,profile,deadline_ns):raise JobFailure("fixture backend unavailable")
    def prepare_waiting(self,template,deadline_ns):raise JobFailure("fixture backend unavailable")
    def release_gate(self,gate,deadline_ns):raise JobFailure("fixture backend unavailable")
    def read_chunk(self,pipe,maximum,deadline_ns):raise JobFailure("fixture backend unavailable")
    def kill_waiting_root(self,deadline_ns):raise JobFailure("fixture backend unavailable")
    def close_io(self,deadline_ns):raise JobFailure("fixture backend unavailable")
    def wait_tick(self,maximum_ns):raise JobFailure("fixture backend unavailable")

@dataclass(frozen=True,slots=True)
class _ScannerProcessResult:
    status:str
    reason:str
    cleanup_verified:bool
    gate_attempted:bool
    root_exit:int|None
    active_zero:bool
    stdout_eof:bool
    stderr_eof:bool
    readers_terminated:bool
    job_closed:bool
    io_closed:bool
    stdout_bytes:int
    stderr_bytes:int
    operational_authority:bool=False

class _ScannerPipe:
    """Count bounded data, never keep or return raw bytes."""
    def __init__(self,owner,name,cap):
        self.owner=owner;self.name=name;self.cap=cap
        self.count=0;self.eof=False;self.error=None;self.thread=None
    def start(self):
        self.thread=threading.Thread(target=self._read,daemon=True)
        self.thread.start()
    def _read(self):
        try:
            while self.owner.clock()<self.owner.deadline:
                data=self.owner.port.read_chunk(self.name,min(_SCANNER_CHUNK,self.cap-self.count+1),self.owner.deadline)
                if type(data) is not bytes or len(data)>min(_SCANNER_CHUNK,self.cap-self.count+1):
                    self.error="PIPE_PROTOCOL";break
                if not data:self.eof=True;return
                if self.count+len(data)>self.cap:
                    self.count=self.cap;self.error=self.name.upper()+"_OVERFLOW";break
                self.count+=len(data)
            if self.error is None:self.error="DEADLINE"
        except Exception:self.error="PIPE_READ"
        finally:
            if self.error:self.owner.cancel.set()
    def ended(self):
        return self.thread is not None and not self.thread.is_alive()

class _ScannerProcessOwner:
    """One attempt, port-held handles retained on ambiguous cleanup.

    There is no native adapter and no scanner command here. The authority
    wrapper controls registration, final fence and single gate attempt.
    Deadline derives from the original run; never reset for cleanup.
    """
    def __init__(self,port,template,clock,deadline):
        self.port=port;self.template=template;self.clock=clock;self.deadline=deadline
        self.scan_end=deadline-_SCANNER_CLEANUP_NS
        self.cancel=threading.Event();self.gate_attempted=False;self.assigned=False
        self.root_exit=None;self.active_zero=False;self.closed=False;self.io_closed=False
        self.terminate_attempted=False;self.close_attempted=False
        self.pipes=(_ScannerPipe(self,"stdout",_SCANNER_STDOUT),_ScannerPipe(self,"stderr",_SCANNER_STDERR))
    def request_cancel(self):self.cancel.set()
    def prepare(self):
        if self.clock()>=self.scan_end:raise JobFailure("fixture deadline")
        self.port.create_job(_SCANNER_JOB_PROFILE,self.deadline)
        if self.port.job is None:raise JobFailure("fixture job unavailable")
        if self.clock()>=self.scan_end or self.cancel.is_set():raise JobFailure("fixture interrupted")
        self.port.prepare_waiting(self.template,self.deadline)
        if self.port.root is None:raise JobFailure("fixture root unavailable")
        if self.clock()>=self.scan_end or self.cancel.is_set():raise JobFailure("fixture interrupted")
        self.port.job.assign(self.port.root)
        self.assigned=True
        for pipe in self.pipes:pipe.start()
    def release(self):
        if self.gate_attempted or not self.assigned or self.cancel.is_set() or self.clock()>=self.scan_end:
            raise JobFailure("fixture release refused")
        self.gate_attempted=True # even an ambiguous write is never repeated
        self.port.release_gate(b"G",self.deadline)
    def _tick(self,end):
        remaining=end-self.clock()
        if remaining>0:self.port.wait_tick(min(remaining,_SCANNER_TICK_NS))
    def _observe(self):
        root=self.port.root;job=self.port.job
        if root is None or job is None:raise JobFailure("fixture identity unavailable")
        v=root.poll()
        if v is not None and type(v) is not int:raise JobFailure("fixture exit unknown")
        n=job.active()
        if type(n) is not int or not 0<=n<=_SCANNER_JOB_PROFILE.processes:raise JobFailure("fixture active unknown")
        return v,n
    def _reason(self,stop_reason):
        stop=stop_reason()
        if stop:return stop
        for p in self.pipes:
            if p.error:return p.error
        if self.cancel.is_set():return "CANCELLED"
        if self.clock()>=self.scan_end:return "SCAN_DEADLINE"
        return None
    def observe_until_idle(self,stop_reason):
        while self.clock()<self.scan_end:
            reason=self._reason(stop_reason)
            if reason:return reason
            try:v,n=self._observe()
            except Exception:return "OBSERVATION"
            if v is not None and n==0 and all(p.eof and p.ended() for p in self.pipes):
                return "EXIT" if v!=0 else "COMPLETE"
            self._tick(self.scan_end)
        return self._reason(stop_reason) or "SCAN_DEADLINE"
    def _terminate_once(self):
        if self.terminate_attempted or self.close_attempted or self.port.job is None or self.clock()>=self.deadline:
            return False
        self.terminate_attempted=True
        try:
            self.port.job._scanner_terminate_until(self.deadline,self.clock)
            return True
        except Exception:return False

    def cleanup(self,reason):
        """One bounded termination attempt, positive root/idle/EOF/close.
        No retry after an ambiguous termination or close. A port with an
        unbounded native call is not qualified by this fixture.
        """
        job=self.port.job;root=self.port.root
        ok=True
        if self.clock()>=self.deadline:return False
        if job is None or root is None:
            # Even partially acquired ownership receives one bounded cleanup
            # attempt. Missing identity precludes a positive terminal proof.
            if job is not None:self._terminate_once()
            elif root is not None and not self.gate_attempted:
                try:self.port.kill_waiting_root(self.deadline)
                except Exception:pass
            return False
        if reason!="COMPLETE":
            if not self._terminate_once():ok=False
            # Assignment may have failed; before G no child can exist outside
            # the Job, but the waiting bootstrap still needs a positive exit.
            if not self.assigned and not self.gate_attempted and self.clock()<self.deadline:
                try:self.port.kill_waiting_root(self.deadline)
                except Exception:ok=False
        if self.clock()>=self.deadline:return False
        # Readers are installed even if preparation failed after obtaining a
        # root. No unbounded communicate or join; absent EOF is unknown.
        for p in self.pipes:
            if p.thread is None:
                try:p.start()
                except Exception:ok=False
        try:
            while self.clock()<self.deadline:
                v,n=self._observe()
                if v is not None and n==0:
                    remaining=(self.deadline-self.clock())/1e9
                    if remaining<=0:break
                    if self.root_exit is None:
                        observed=root.wait(timeout=min(remaining,.1))
                        if type(observed) is not int or observed!=v:ok=False;break
                        self.root_exit=observed
                    elif self.root_exit!=v:ok=False;break
                    if all(p.ended() for p in self.pipes):break
                self._tick(self.deadline)
            for p in self.pipes:
                if p.thread is not None and p.ended():p.thread.join(timeout=0)
            if self.clock()>=self.deadline:return False
            if type(self.root_exit) is not int or not all(p.eof and p.ended() for p in self.pipes):return False
            n=job.active()
            self.active_zero=type(n) is int and n==0
            if not self.active_zero or not ok:return False
            self.port.close_io(self.deadline)
            self.io_closed=True
            if self.clock()>=self.deadline:return False
            # Re-observe the Job while its handle is still valid immediately
            # before close, not merely from an earlier root-poll sample.
            n=job.active()
            self.active_zero=type(n) is int and n==0
            if not self.active_zero:return False
            self.close_attempted=True
            job._scanner_close()
            self.closed=True
            return self.clock()<self.deadline
        except Exception:return False
    def result(self,reason,cleanup):
        return _ScannerProcessResult("FIXTURE_COMPLETE" if reason=="COMPLETE" and cleanup else "HOLD",
             reason if cleanup or reason!="COMPLETE" else "CLEANUP_UNCONFIRMED",cleanup,self.gate_attempted,
             self.root_exit,self.active_zero,self.pipes[0].eof,self.pipes[1].eof,
             all(p.ended() for p in self.pipes),self.closed,self.io_closed,self.pipes[0].count,self.pipes[1].count)
