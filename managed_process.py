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

_BOOTSTRAP = (
    "import os,subprocess,sys\n"
    "if os.read(0,1)!=b'G':sys.exit(125)\n"
    "sys.exit(subprocess.call(sys.argv[1:],shell=False))\n"
)

class JobFailure(RuntimeError):
    pass

class WindowsJob:
    def __init__(self):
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
        limits.BasicLimitInformation.ActiveProcessLimit=32
        limits.JobMemoryLimit=4*1024**3
        if not k.SetInformationJobObject(self.handle,9,c.byref(limits),c.sizeof(limits)):
            self.close()
            raise JobFailure('Job limits could not be applied')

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
