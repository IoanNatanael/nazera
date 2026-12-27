"""NZ444: offline process lifecycle via inert handles and actual NZ425 ledger.

Native Windows, process creation and egress are NOT_RUN. The port is a
cooperating deterministic test fixture, never an operator authority.
"""
from pathlib import Path
from types import SimpleNamespace
import ctypes
import os
import threading
import time
import unittest
from unittest.mock import patch

import execution_authority as auth
import managed_process as mp
import security_control as sc
import security_state as host
import test_scanner_native_authority as prior


class Root:
    def __init__(self,port):self.port=port
    def poll(self):
        p=self.port
        p.outside()
        return 0 if p.killed or p.released and p.ticks>=2 else None
    def wait(self,timeout):
        p=self.port;p.outside();p.waits.append(timeout);p.record("root_wait")
        if "root_wait" in p.faults:raise RuntimeError("wait")
        value=self.poll()
        if value is None:raise TimeoutError()
        return value


class Job:
    def __init__(self,port):self.port=port;self.handle=object()
    def assign(self,root):
        p=self.port;p.record("assign")
        if "assign" in p.faults:raise RuntimeError("assign")
        p.assigned=True
    def active(self):
        p=self.port;p.outside();p.record("active")
        if self.handle is None:raise RuntimeError("closed")
        if "query" in p.faults:raise RuntimeError("query")
        if p.killed:return 0
        if not p.assigned:return 0
        if not p.released:return 1
        if p.template.name in ("tree","root_exit_child"):
            n=max(0,4-p.ticks)
        else:n=int(p.ticks<2)
        p.active_seen.append(n)
        if p.root.poll() is not None and n:p.descendant_after_root=True
        return n
    def _scanner_terminate_until(self,end,clock):
        p=self.port;p.outside();p.record("terminate");p.termination_deadlines.append(end)
        if "terminate" in p.faults:raise RuntimeError("terminate")
        p.killed=True;p.ready.set()
    def _scanner_close(self):
        p=self.port;p.outside();p.record("close")
        if "close" in p.faults:raise RuntimeError("close")
        if not self.handle:raise AssertionError("closed twice")
        self.handle=None


class Port(mp._ScannerFixturePort):
    def __init__(self,clock,*,faults=(),stop_at=None,stall=False,advance_to=None):
        self.clock=clock;self.faults=set(faults);self.stop_at=stop_at;self.stall=stall
        self.advance_to=advance_to
        self.job=None;self.root=None;self.released=False;self.assigned=False;self.killed=False
        self.ready=threading.Event();self.ticks=0;self.events=[];self.reads=[];self.waits=[]
        self.active_seen=[];self.descendant_after_root=False;self.termination_deadlines=[]
        self.template=None;self.remaining={};self.gates=[];self.deadlines=[]
        self.lock=threading.Lock()
    def record(self,event):
        with self.lock:self.events.append(event)
    def outside(self):
        if auth.LAUNCH_GATE._is_owned():raise AssertionError("wait under launch gate")
    def create_job(self,profile,deadline_ns):
        if profile is not mp._SCANNER_JOB_PROFILE or (profile.processes,profile.memory_bytes)!=(8,512*1024**2):raise AssertionError("job profile")
        self.outside();self.record("create");self.deadlines.append(deadline_ns)
        self.job=Job(self)
        if "job" in self.faults:raise RuntimeError("job")
    def prepare_waiting(self,template,deadline_ns):
        self.outside();self.record("prepare");self.deadlines.append(deadline_ns)
        if template is not mp._SCANNER_CATALOG[template.name] or not template.program.startswith(mp._SCANNER_GATE_PREFIX):raise AssertionError("template")
        self.template=template;self.root=Root(self)
        self.remaining={"stdout":mp._SCANNER_STDOUT+1 if template.name=="stdout_flood" else 7,
                        "stderr":mp._SCANNER_STDERR+1 if template.name=="stderr_flood" else 0}
        if self.stop_at=="prepare":auth.request_emergency_stop()
        if "prepare" in self.faults:raise RuntimeError("prepare")
    def release_gate(self,gate,deadline_ns):
        self.record("release");self.deadlines.append(deadline_ns);self.gates.append(gate)
        if not auth.LAUNCH_GATE._is_owned() or not self.assigned or not auth._LIVE:
            raise AssertionError("release without assigned registered fence")
        if gate!=b"G" or len(self.gates)!=1:raise AssertionError("gate")
        self.released=True;self.ready.set()
        if self.stop_at=="release":auth.request_emergency_stop()
        if "release" in self.faults:raise RuntimeError("ambiguous gate")
    def read_chunk(self,pipe,maximum,deadline_ns):
        self.outside()
        with self.lock:self.reads.append((pipe,maximum,deadline_ns))
        if not 1<=maximum<=mp._SCANNER_CHUNK:raise AssertionError("chunk")
        while self.clock.mono()<deadline_ns:
            if self.ready.wait(.001):
                if self.stall and pipe=="stdout":
                    time.sleep(.0001);continue
                if self.killed:return b""
                n=min(maximum,self.remaining[pipe]);self.remaining[pipe]-=n
                return b"x"*n
        raise TimeoutError("fixture EOF missing")
    def kill_waiting_root(self,deadline_ns):
        self.outside();self.record("kill_waiting");self.killed=True;self.ready.set()
        if self.released:raise AssertionError("root kill after gate")
    def close_io(self,deadline_ns):
        self.outside();self.record("close_io")
        if "io_close" in self.faults:raise RuntimeError("close io")
    def wait_tick(self,maximum_ns):
        self.outside()
        if not 0<maximum_ns<=mp._SCANNER_TICK_NS:raise AssertionError("tick bound")
        self.ticks+=1
        if self.stop_at=="running" and self.ticks==2:auth.request_emergency_stop()
        if self.stop_at=="callback" and self.ticks==2:auth._cancel_all(auth._cancel_callbacks())
        if self.advance_to is not None and self.ticks==1:
            # Inject time already consumed elsewhere; the absolute bound must
            # never be reset in response to that observation.
            self.clock.advance(self.advance_to)
        else:self.clock.advance(maximum_ns/1e9)
        time.sleep(.0001)


class ScannerProcessTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        prior.ScannerTests.setUpClass()
        cls.config=prior.ScannerTests.config
    def setUp(self):
        self.a=prior.ScannerTests("test_A01_policy_identity_capabilities_and_ordinary_grant_unchanged")
        self.a.config=self.config
        self.a.setUp();self.addCleanup(self.a.doCleanups)
    def fixture(self):
        f=self.a.fixture();r=self.a.start(f);q=sc._scanner_request(f.approval)
        self.addCleanup(self.a.doCleanups)
        return f,r,q
    def run_port(self,f,r,q,p,name="normal"):
        before=f.snapshot()
        with patch.object(host,"connect",side_effect=AssertionError("no writer")) as w, \
             patch.object(sc.SecurityControl,"reserve",side_effect=AssertionError("no reserve")) as reserve, \
             patch.object(sc.SecurityControl,"dispatch",side_effect=AssertionError("no dispatch")) as dispatch, \
             patch.object(mp.subprocess,"Popen",side_effect=AssertionError("no process")) as launch:
            result=auth._scanner_fixture_process(r,q,name,port=p)
            for spy in (w,reserve,dispatch,launch):spy.assert_not_called()
        self.assertEqual(f.snapshot(),before);self.assertFalse(result.operational_authority)
        self.assertLessEqual(len(p.gates),1)
        self.assertTrue(all(x[1]<=4096 for x in p.reads))
        return result
    def positive(self,result,p,r):
        self.assertEqual(result.status,"FIXTURE_COMPLETE")
        self.assertTrue(result.cleanup_verified and result.root_exit==0 and result.active_zero
             and result.stdout_eof and result.stderr_eof and result.readers_terminated and result.job_closed and result.io_closed)
        self.assertEqual(p.gates,[b"G"]);self.assertEqual(auth._LIVE,{})
        self.assertIsNone(r._process_claim.owner)
        self.assertLess(p.events.index("assign"),p.events.index("release"))
        self.assertLess(p.events.index("root_wait"),p.events.index("close_io"))
        self.assertLess(p.events.index("close_io"),p.events.index("close"))
        self.assertTrue(all(d==r.plan.started_monotonic_ns+90_000_000_000 for d in p.deadlines))
    def test_B01_normal_actual_readback_registered_one_gate(self):
        f,r,q=self.fixture();p=Port(f.clock)
        with patch.object(auth,"_scanner_fixture_recheck",wraps=auth._scanner_fixture_recheck) as check:
            out=self.run_port(f,r,q,p);self.assertEqual(check.call_count,3)
        self.positive(out,p,r)
        self.assertEqual((out.stdout_bytes,out.stderr_bytes),(7,0))
        with self.assertRaises(sc.SecurityDenied):auth._scanner_fixture_process(r,q,"normal",port=Port(f.clock))
    def test_B02_child_grandchild_lifetime_root_exit_not_idle(self):
        f,r,q=self.fixture();p=Port(f.clock);out=self.run_port(f,r,q,p,"tree")
        self.positive(out,p,r);self.assertTrue(p.descendant_after_root)
        self.assertIn(3,p.active_seen);self.assertIn(1,p.active_seen)
    def test_B03_root_exit_with_live_descendant_waits(self):
        f,r,q=self.fixture();p=Port(f.clock);out=self.run_port(f,r,q,p,"root_exit_child")
        self.positive(out,p,r);self.assertTrue(p.descendant_after_root)
    def test_B04_stdout_overflow_hold_no_raw(self):
        self.overflow("stdout_flood","STDOUT_OVERFLOW",mp._SCANNER_STDOUT)
    def test_B05_stderr_overflow_hold_no_raw(self):
        self.overflow("stderr_flood","STDERR_OVERFLOW",mp._SCANNER_STDERR)
    def overflow(self,name,reason,limit):
        f,r,q=self.fixture();p=Port(f.clock);out=self.run_port(f,r,q,p,name)
        self.assertEqual((out.status,out.reason),("HOLD",reason))
        self.assertEqual(out.stdout_bytes if name=="stdout_flood" else out.stderr_bytes,limit)
        self.assertIn("terminate",p.events);self.assertFalse(out.cleanup_verified)
        self.assertEqual(len(auth._LIVE),1);self.assertIsNotNone(r._process_claim.owner)
    def test_B06_stalled_eof_deadline_retained_not_closed(self):
        f,r,q=self.fixture();p=Port(f.clock,stall=True);out=self.run_port(f,r,q,p,"stalled_eof")
        self.assertEqual(out.status,"HOLD");self.assertFalse(out.cleanup_verified)
        self.assertFalse(out.stdout_eof);self.assertNotIn("close",p.events)
        self.assertEqual(p.termination_deadlines,[r.plan.started_monotonic_ns+90_000_000_000])
        self.assertEqual(len(auth._LIVE),1)
    def test_B07_stop_before_prepare_no_port_effect(self):
        f,r,q=self.fixture();p=Port(f.clock);auth.request_emergency_stop()
        with self.assertRaises(sc.SecurityDenied):auth._scanner_fixture_process(r,q,"normal",port=p)
        self.assertEqual(p.events,[]);self.assertEqual(auth._LIVE,{})
    def test_B08_stop_before_gate_waiting_root_cleaned(self):
        f,r,q=self.fixture();p=Port(f.clock,stop_at="prepare");out=self.run_port(f,r,q,p)
        self.assertEqual((out.status,out.reason),("HOLD","STOP"));self.assertEqual(p.gates,[])
        self.assertTrue(out.cleanup_verified);self.assertEqual(auth._LIVE,{})
    def test_B09_stop_during_single_gate_release(self):
        f,r,q=self.fixture();p=Port(f.clock,stop_at="release");out=self.run_port(f,r,q,p)
        self.assertEqual((out.status,out.reason),("HOLD","STOP"))
        self.assertEqual(p.gates,[b"G"]);self.assertIn("terminate",p.events)
        self.assertTrue(out.cleanup_verified)
    def test_B10_stop_running_and_live_cancellation_callback(self):
        for stop_at in ("running","callback"):
            with self.subTest(stop_at=stop_at):
                auth._STOP.clear()
                f,r,q=self.fixture();p=Port(f.clock,stop_at=stop_at);out=self.run_port(f,r,q,p,"tree")
                self.assertEqual(out.status,"HOLD")
                self.assertEqual(out.reason,"STOP" if stop_at=="running" else "CANCELLED")
                self.assertIn("terminate",p.events);self.assertTrue(out.cleanup_verified)
    def test_B11_assignment_failure_no_gate_waiting_root_positive_cleanup(self):
        f,r,q=self.fixture();p=Port(f.clock,faults=("assign",));out=self.run_port(f,r,q,p)
        self.assertEqual(out.reason,"PREPARATION");self.assertEqual(p.gates,[])
        self.assertIn("kill_waiting",p.events);self.assertTrue(out.cleanup_verified)
    def test_B12_registration_failure_no_gate_cleanup(self):
        class Broken(dict):
            def __setitem__(self,k,v):raise RuntimeError("registration")
        f,r,q=self.fixture();p=Port(f.clock)
        with patch.object(auth,"_LIVE",Broken()):
            out=self.run_port(f,r,q,p)
        self.assertEqual(out.reason,"REGISTRATION");self.assertEqual(p.gates,[])
        self.assertTrue(out.cleanup_verified)
    def test_B13_actual_recheck_failure_after_registration_no_gate(self):
        f,r,q=self.fixture();p=Port(f.clock)
        actual=auth._scanner_fixture_recheck;calls=[]
        def recheck(*args):
            calls.append(True)
            if len(calls)==2:raise sc.SecurityDenied("fixture readback loss")
            return actual(*args)
        with patch.object(auth,"_scanner_fixture_recheck",side_effect=recheck):
            out=self.run_port(f,r,q,p)
        self.assertEqual((out.status,out.reason),("HOLD","RECHECK"));self.assertEqual(p.gates,[])
        self.assertTrue(out.cleanup_verified);self.assertEqual(calls,[True,True])
    def test_B14_termination_failure_retains_ownership_no_close(self):
        f,r,q=self.fixture();p=Port(f.clock,faults=("terminate",),stop_at="release")
        out=self.run_port(f,r,q,p)
        self.assertEqual(out.status,"HOLD");self.assertFalse(out.cleanup_verified)
        self.assertEqual(p.events.count("terminate"),1);self.assertNotIn("close",p.events)
        self.assertEqual(len(auth._LIVE),1)
    def test_B15_query_failure_no_idle_claim(self):
        f,r,q=self.fixture();p=Port(f.clock,faults=("query",));out=self.run_port(f,r,q,p)
        self.assertEqual(out.status,"HOLD");self.assertFalse(out.cleanup_verified)
        self.assertIn("terminate",p.events);self.assertFalse(out.active_zero);self.assertNotIn("close",p.events)
    def test_B16_close_failure_retains_handle_no_retry(self):
        f,r,q=self.fixture();p=Port(f.clock,faults=("close",));out=self.run_port(f,r,q,p)
        self.assertEqual(out.status,"HOLD");self.assertFalse(out.cleanup_verified)
        self.assertEqual(p.events.count("close"),1);self.assertNotIn("terminate",p.events);self.assertIsNotNone(p.job.handle)
        self.assertEqual(len(auth._LIVE),1)
    def test_B17_absolute_deadline_from_admission_cleanup_reserve(self):
        f,r,q=self.fixture();f.clock.advance(70);p=Port(f.clock,advance_to=6)
        out=self.run_port(f,r,q,p,"tree")
        self.assertEqual(out.status,"HOLD");self.assertEqual(out.reason,"SCAN_DEADLINE")
        self.assertEqual(p.termination_deadlines,[r.plan.started_monotonic_ns+90_000_000_000])
        self.assertTrue(out.cleanup_verified)
    def test_B18_expiry_before_preparation_and_no_reset(self):
        f,r,q=self.fixture();f.clock.advance(76);p=Port(f.clock)
        with self.assertRaises(sc.SecurityDenied):auth._scanner_fixture_process(r,q,"normal",port=p)
        self.assertEqual(p.events,[])
    def test_B19_ambiguous_gate_never_retry_and_cleanup(self):
        f,r,q=self.fixture();p=Port(f.clock,faults=("release",));out=self.run_port(f,r,q,p)
        self.assertEqual(out.status,"HOLD");self.assertEqual(p.gates,[b"G"])
        self.assertTrue(out.cleanup_verified)
        with self.assertRaises(sc.SecurityDenied):auth._scanner_fixture_process(r,q,"normal",port=Port(f.clock))
    def test_B20_final_readback_loss_no_success_even_after_idle(self):
        f,r,q=self.fixture();p=Port(f.clock);actual=auth._scanner_fixture_recheck;calls=[]
        def check(*args):
            calls.append(True)
            if len(calls)==3:raise sc.SecurityDenied("lost readback")
            return actual(*args)
        with patch.object(auth,"_scanner_fixture_recheck",side_effect=check):
            out=self.run_port(f,r,q,p)
        self.assertEqual((out.status,out.reason),("HOLD","READBACK"))
        self.assertTrue(out.cleanup_verified);self.assertEqual(auth._LIVE,{})
    def test_B21_public_hold_no_backend_or_storage(self):
        f,r,q=self.fixture();p=Port(f.clock)
        with patch.object(host,"connect",side_effect=AssertionError("DB")):
            with self.assertRaisesRegex(sc.SecurityDenied,"HOLD_SCANNER_EGRESS_UNAVAILABLE"):
                auth.scanner_admission(r,q,port=p)
        self.assertEqual(p.events,[])
        for name,port in (("bad",p),("normal",None),("normal",mp._ScannerFixturePort())):
            with self.assertRaises(sc.SecurityDenied):auth._scanner_fixture_process(r,q,name,port=port)
        self.assertEqual(p.events,[])
    def test_B22_default_and_fixed_job_limits_actual_constructor_mock(self):
        class Fn:
            def __init__(self,body):self.body=body
            def __call__(self,*args):return self.body(*args)
        limits=[]
        def set_limits(handle,kind,ptr,size):
            i=ptr._obj
            limits.append((i.BasicLimitInformation.ActiveProcessLimit,i.JobMemoryLimit,i.BasicLimitInformation.LimitFlags))
            return 1
        k=SimpleNamespace(**{name:Fn(body) for name,body in (
            ("CreateJobObjectW",lambda *a:123),("SetInformationJobObject",set_limits),
            ("AssignProcessToJobObject",lambda *a:1),("TerminateJobObject",lambda *a:1),
            ("QueryInformationJobObject",lambda *a:1),("CloseHandle",lambda *a:1))})
        with patch.object(mp,"os",SimpleNamespace(name="nt")),patch.object(ctypes,"WinDLL",return_value=k,create=True):
            ordinary=mp.WindowsJob();fixture=mp.WindowsJob._scanner_fixture_job()
            ordinary.close();fixture._scanner_close()
        self.assertEqual(limits,[(32,4*1024**3,0x2208),(8,512*1024**2,0x2208)])
    def test_B23_preparation_error_retains_acquired_root_and_cleanup(self):
        f,r,q=self.fixture();p=Port(f.clock,faults=("prepare",));out=self.run_port(f,r,q,p)
        self.assertEqual(out.status,"HOLD");self.assertEqual(p.gates,[])
        self.assertTrue(out.cleanup_verified);self.assertIn("kill_waiting",p.events)
    def test_B24_wrong_request_denied_before_effect(self):
        f,r,q=self.fixture();p=Port(f.clock)
        wrong=sc.ExecutionRequest.create(q.mission_id,"scanner_native_v1",{},destination="local",data_class="LOCAL",calls=0,tokens=0,seconds=90)
        with self.assertRaises(sc.SecurityDenied):auth._scanner_fixture_process(r,wrong,"normal",port=p)
        self.assertEqual(p.events,[])

    def test_B25_register_insertion_then_ack_loss_no_gate_or_orphan(self):
        class Lost(dict):
            def __setitem__(self,k,v):
                super().__setitem__(k,v)
                raise RuntimeError("registration ack lost")
        f,r,q=self.fixture();p=Port(f.clock)
        with patch.object(auth,"_LIVE",Lost()):
            out=self.run_port(f,r,q,p);self.assertEqual(auth._LIVE,{})
        self.assertEqual((out.status,out.reason),("HOLD","REGISTRATION"))
        self.assertEqual(p.gates,[]);self.assertTrue(out.cleanup_verified)

    def test_B26_io_close_failure_retains_job_after_positive_idle(self):
        f,r,q=self.fixture();p=Port(f.clock,faults=("io_close",));out=self.run_port(f,r,q,p)
        self.assertEqual(out.status,"HOLD");self.assertFalse(out.cleanup_verified)
        self.assertTrue(out.active_zero and out.stdout_eof and out.stderr_eof)
        self.assertFalse(out.io_closed);self.assertNotIn("close",p.events);self.assertIsNotNone(p.job.handle)
        self.assertEqual(p.events.count("terminate"),1)
        self.assertEqual(len(auth._LIVE),1)

    def test_B27_job_creation_error_retains_owned_handle_no_bootstrap(self):
        f,r,q=self.fixture();p=Port(f.clock,faults=("job",));out=self.run_port(f,r,q,p)
        self.assertEqual(out.status,"HOLD");self.assertFalse(out.cleanup_verified)
        self.assertEqual(p.events,["create","terminate"]);self.assertIsNotNone(p.job.handle)
        self.assertIs(r._process_claim.owner.port,p);self.assertEqual(len(auth._LIVE),1)

    def test_B28_actual_native_method_mock_original_deadline_and_close_failure(self):
        # Exercise the actual private WindowsJob methods, with no WinDLL or
        # OS handle. The mock clock advances only through bounded sleep.
        job=object.__new__(mp.WindowsJob);job.handle=123;job.lock=threading.RLock()
        clock=prior.Clock();end=clock.mono()+50_000_000;calls=[]
        job.k=SimpleNamespace(TerminateJobObject=lambda *args:calls.append(args) or 1,
                              CloseHandle=lambda handle:0)
        with patch.object(job,"active",return_value=1),patch.object(mp.time,"sleep",side_effect=clock.advance):
            with self.assertRaises(mp.JobFailure):job._scanner_terminate_until(end,clock.mono)
        self.assertEqual(clock.mono(),end);self.assertEqual(calls,[(123,1)])
        with self.assertRaises(mp.JobFailure):job._scanner_close()
        self.assertEqual(job.handle,123)

    def test_B29_ordinary_launch_mock_assign_before_gate_and_unchanged_argv(self):
        order=[]
        class Gate:
            def write(self,data):order.append(("write",data))
            def flush(self):order.append("flush")
            def close(self):order.append("close_stdin")
        child=SimpleNamespace(stdin=Gate())
        job=SimpleNamespace(assign=lambda p:order.append(("assign",p)))
        cmd=["fixture-executable","fixture-argument"];env={"FIXTURE":"1"}
        with patch.object(mp,"WindowsJob",return_value=job) as factory, \
             patch.object(mp.subprocess,"Popen",return_value=child) as launch:
            result=mp.start_windows(cmd,cwd="fixture-directory",env=env,before_start=lambda:order.append("check"))
        factory.assert_called_once_with()
        launch.assert_called_once_with([mp.sys.executable,"-I","-S","-c",mp._BOOTSTRAP,*cmd],
              cwd="fixture-directory",env=env,stdin=mp.subprocess.PIPE,stdout=mp.subprocess.PIPE,
              stderr=mp.subprocess.STDOUT,shell=False)
        self.assertEqual(result,(child,job))
        self.assertEqual(order,[("assign",child),"check",("write",b"G"),"flush","close_stdin"])

    def test_B30_root_wait_failure_never_claims_cleanup(self):
        f,r,q=self.fixture();p=Port(f.clock,faults=("root_wait",));out=self.run_port(f,r,q,p)
        self.assertEqual(out.status,"HOLD");self.assertFalse(out.cleanup_verified)
        self.assertIsNone(out.root_exit);self.assertNotIn("close",p.events)
        self.assertEqual(p.events.count("terminate"),1)
        self.assertEqual(len(auth._LIVE),1)

    def test_B31_cancellation_during_final_readback_withholds_complete(self):
        f,r,q=self.fixture();p=Port(f.clock);actual=auth._scanner_fixture_recheck;calls=[]
        def check(*args):
            calls.append(True)
            answer=actual(*args)
            if len(calls)==3:auth._cancel_all(auth._cancel_callbacks())
            return answer
        with patch.object(auth,"_scanner_fixture_recheck",side_effect=check):
            out=self.run_port(f,r,q,p)
        self.assertEqual((out.status,out.reason),("HOLD","CANCELLED"))
        self.assertTrue(out.cleanup_verified);self.assertEqual(auth._LIVE,{})
