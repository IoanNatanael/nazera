"""Independent dummy authority and host ports; no Hyper-V/native operations."""
from dataclasses import asdict, replace
import hashlib
import json
import os
from pathlib import Path
import tempfile
import threading
import time
import unittest

import watchdog as w

GUID="12345678-1234-4abc-8123-123456789abc"
OTHER="87654321-4321-4abc-8123-abcdef123456"
def pin(x):
    return hashlib.sha256(x.encode("ascii")).hexdigest()


def make_plan(**changes):
    now=time.monotonic_ns()
    p=w.Plan(GUID,"1"*32,"2"*32,pin("approval"),pin("source"),pin("epoch"),
             pin("controller"),pin("observer"),pin("backend"),pin("watchdog"),
             123,456,now,now+120_000_000,now+400_000_000,80_000_000,150_000_000)
    return replace(p,**changes)


def heartbeat(p,**changes):
    return replace(w.Heartbeat(w.digest(p),p.vm_guid,p.run_id,
        p.controller_identity_sha256,p.observer_identity_sha256,p.controller_pid,
        p.controller_creation_id,time.monotonic_ns(),"ALIVE","ALIVE",False),**changes)


def exclusive(path,value):
    raw=json.dumps(asdict(value),sort_keys=True,separators=(",",":")).encode()
    with path.open("xb") as f:
        f.write(raw)
        f.flush()
        os.fsync(f.fileno())


class Authority(w.ProtectedAuthority):
    """Fixture only: independent no-replace durable file per owned GUID."""
    def __init__(self,root,approved,mode="ok"):
        self.root=Path(root)
        self.approved=w.digest(approved)
        self.mode=mode
        self.claims=0
        self.latches=0
    def claim(self,plan,challenge):
        self.claims+=1
        if w.digest(plan)!=self.approved or self.mode=="denied":
            raise w.Hold("not approved")
        receipt=w.Fence(w.digest(plan),challenge,time.monotonic_ns(),pin("registry"))
        exclusive(self.root/"fence.json",receipt)
        return receipt
    def read_fence(self,plan,challenge):
        value=w.Fence(**json.loads((self.root/"fence.json").read_bytes()))
        if self.mode=="wrong_readback":
            return replace(value,challenge="f"*32)
        if self.mode=="missing_readback":
            return None
        return value
    def latch_stop(self,latch):
        self.latches+=1
        if self.mode=="latch_error":
            raise OSError()
        exclusive(self.root/"stop.json",latch)
    def read_stop(self,plan):
        result=w.StopLatch(**json.loads((self.root/"stop.json").read_bytes()))
        return replace(result,vm_guid=OTHER) if self.mode=="latch_mismatch" else result


class Backend(w.HostBackend):
    def __init__(self,mode="ok"):
        self.mode=mode
        self.calls=[]
        self.entered=threading.Event()
        self.release=threading.Event()
        self.finished=threading.Event()
    def stop_vm_turn_off(self,call):
        self.calls.append(call)
        self.entered.set()
        try:
            if self.mode=="stall":
                self.release.wait(2)
            if self.mode=="raise":
                raise OSError()
            return w.CommandResult(w.digest(call),OTHER if self.mode=="wrong_guid" else call.vm_guid,
                time.monotonic_ns(),"FAILED" if self.mode=="failed" else "RETURNED_OK")
        finally:
            self.finished.set()


class Observer(w.IndependentObserver):
    def __init__(self,p,mode="ok"):
        self.p=p
        self.mode=mode
        self.calls=[]
    def read_off(self,call):
        self.calls.append(call)
        if self.mode=="absent":
            return None
        return w.OffEvidence(w.digest(call),OTHER if self.mode=="wrong_guid" else call.vm_guid,
            call.run_id,self.p.observer_identity_sha256,
            self.p.armed_ns if self.mode=="stale" else time.monotonic_ns(),
            "Running" if self.mode=="running" else "Off",
            "UNKNOWN" if self.mode=="pending" else "COMPLETE",
            2 if self.mode=="ambiguous" else 1)


class Tests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.p=make_plan()
        self.root=Path(self.temp.name)
        self.auth=Authority(self.root,self.p)
        self.backend=Backend()
        self.observer=Observer(self.p)
        self.box=w.Mailbox(self.p)
    def reset_plan(self,p):
        self.p=p
        self.auth=Authority(self.root,p)
        self.observer=Observer(p)
        self.box=w.Mailbox(p)
    def run_watch(self,obs=None,*,auth=None,backend=None,observer=None):
        if obs is not None:
            self.box.publish(obs)
        return w.watch(self.p,auth or self.auth,self.box,observer or self.observer,
                       backend or self.backend)
    def assert_one(self,report,reason):
        self.assertEqual(report.reason,reason)
        self.assertFalse(report.native_qualified)
        self.assertFalse(report.operational_authority)
        self.assertEqual(len(self.backend.calls),1)
        call=self.backend.calls[0]
        self.assertEqual((call.vm_guid,call.operation,call.mode),(GUID,"Stop-VM","TurnOff"))
        self.assertEqual(call.run_id,self.p.run_id)
        self.assertEqual(call.plan_sha256,w.digest(self.p))
        self.assertEqual(call.latch_sha256,report.latch_sha256)
        self.assertEqual(w.digest(call),report.call_sha256)
        self.assertEqual(call.deadline_ns,report.command_deadline_ns)
        self.assertEqual(self.p.confirm_deadline_ns,report.confirm_deadline_ns)
        self.assertLessEqual(call.deadline_ns,self.p.confirm_deadline_ns)
    def test_denied_approval_zero_effect(self):
        self.auth.mode="denied"
        with self.assertRaises(w.Hold):
            self.run_watch(heartbeat(self.p,stop=True))
        self.assertEqual(self.backend.calls,[])
        self.assertFalse((self.root/"fence.json").exists())
    def test_default_native_disabled_before_fence(self):
        with self.assertRaisesRegex(w.Hold,"native_backend_unavailable"):
            w.watch(self.p,self.auth,self.box,self.observer)
        self.assertEqual(self.auth.claims,0)
        self.assertEqual(self.backend.calls,[])
    def test_malformed_guid_and_plan_zero_effect(self):
        for p in (replace(self.p,vm_guid=GUID+"; Stop-VM *"),
                  replace(self.p,vm_guid=GUID.upper()),replace(self.p,vm_guid="0"*36),
                  replace(self.p,run_id="x"*32),replace(self.p,controller_pid=True),
                  replace(self.p,confirm_deadline_ns=self.p.armed_ns+w.MAX_SESSION+1)):
            with self.subTest(p=p.vm_guid),self.assertRaises(w.Hold):
                w.watch(p,self.auth,self.box,self.observer,self.backend)
        self.assertEqual(self.auth.claims,0)
        self.assertEqual(self.backend.calls,[])
    def test_missing_and_mismatched_fence_readback(self):
        for mode in ("missing_readback","wrong_readback"):
            with self.subTest(mode=mode),tempfile.TemporaryDirectory() as d:
                auth=Authority(d,self.p,mode)
                with self.assertRaises(w.Hold):
                    self.run_watch(auth=auth)
                self.assertEqual(self.backend.calls,[])
    def test_absolute_deadline_with_recent_alive_observation(self):
        self.reset_plan(make_plan(heartbeat_ns=1*w.NS))
        r=self.run_watch(heartbeat(self.p))
        self.assert_one(r,"DEADLINE")
        latch=w.StopLatch(**json.loads((self.root/"stop.json").read_bytes()))
        self.assertGreaterEqual(latch.latched_ns,self.p.stop_deadline_ns)
        self.assertLess(latch.latched_ns,self.p.confirm_deadline_ns)
        self.assertEqual(r.status,"STOP_EVIDENCE_CONSISTENT")
    def test_deadline_precedes_fresh_heartbeat_pure(self):
        self.assertEqual(w._reason(self.p,heartbeat(self.p,observed_ns=self.p.stop_deadline_ns),
                                   self.p.stop_deadline_ns),"DEADLINE")
    def test_no_controller_or_collector_observation(self):
        r=self.run_watch()
        self.assert_one(r,"OBSERVATION_LOST")
        self.assertEqual(r.status,"STOP_EVIDENCE_CONSISTENT")
    def test_last_heartbeat_expires_when_producer_silent(self):
        r=self.run_watch(heartbeat(self.p))
        self.assert_one(r,"OBSERVATION_LOST")
    def test_controller_death_sticky_not_overwritten(self):
        self.box.publish(heartbeat(self.p,controller="DEAD"))
        self.box.publish(heartbeat(self.p))
        r=self.run_watch()
        self.assert_one(r,"CONTROLLER_DEAD")
    def test_collector_unknown_stops(self):
        r=self.run_watch(heartbeat(self.p,collector="UNKNOWN"))
        self.assert_one(r,"OBSERVATION_LOST")
    def test_stop_sticky_and_durable_readback(self):
        self.box.publish(heartbeat(self.p,stop=True))
        self.box.publish(heartbeat(self.p))
        r=self.run_watch()
        self.assert_one(r,"STOP")
        self.assertTrue(r.stop_persisted)
        fresh=Authority(self.root,self.p)
        self.assertEqual(w.digest(fresh.read_stop(self.p)),r.latch_sha256)
        self.assertEqual(fresh.read_stop(self.p).reason,"STOP")
        self.assertEqual(r.off,"OFF_READBACK")
        self.assertTrue(w.hexpin(r.command_result_sha256,64))
        self.assertTrue(w.hexpin(r.off_evidence_sha256,64))
        self.assertNotEqual(r.command_result_sha256,r.off_evidence_sha256)
    def test_wrong_guid_heartbeat_does_not_target_other_vm(self):
        self.box.publish(heartbeat(self.p,vm_guid=OTHER))
        self.box.publish(heartbeat(self.p))
        r=self.run_watch()
        self.assert_one(r,"OBSERVATION_INVALID")
    def test_controller_process_rebind_refused(self):
        r=self.run_watch(heartbeat(self.p,controller_creation_id=457))
        self.assert_one(r,"OBSERVATION_INVALID")
    def test_command_stall_bounded_and_off_never_clears_uncertain(self):
        self.backend.mode="stall"
        start=time.monotonic_ns()
        try:
            r=self.run_watch(heartbeat(self.p,stop=True))
            self.assert_one(r,"STOP")
            self.assertTrue(self.backend.entered.is_set())
            self.assertFalse(self.backend.finished.is_set())
            self.assertEqual((r.command,r.status),("TIMEOUT","UNCERTAIN"))
            self.assertIsNone(r.command_result_sha256)
            self.assertTrue(w.hexpin(r.off_evidence_sha256,64))
            self.assertEqual(r.off,"OFF_READBACK")
            self.assertLess(time.monotonic_ns()-start,1*w.NS)
        finally:
            self.backend.release.set()
            self.assertTrue(self.backend.finished.wait(1))
        self.assertEqual(len(self.backend.calls),1)
        self.assertEqual(r.status,"UNCERTAIN")
    def test_command_failure_and_wrong_identity_uncertain(self):
        # Distinct owned fixture directories, no same-fence replay.
        for mode in ("failed","raise","wrong_guid"):
            with self.subTest(mode=mode),tempfile.TemporaryDirectory() as d:
                p=make_plan()
                a=Authority(d,p)
                b=Backend(mode)
                box=w.Mailbox(p)
                box.publish(heartbeat(p,stop=True))
                r=w.watch(p,a,box,Observer(p),b)
                self.assertEqual(r.status,"UNCERTAIN")
                self.assertEqual(r.off,"OFF_READBACK")
                self.assertEqual(len(b.calls),1)
                self.assertEqual(b.calls[0].vm_guid,GUID)
    def test_off_absent_wrong_guid_ambiguous_stale_or_pending(self):
        for mode in ("absent","wrong_guid","ambiguous","stale","pending","running"):
            with self.subTest(mode=mode),tempfile.TemporaryDirectory() as d:
                p=make_plan()
                a=Authority(d,p)
                b=Backend()
                box=w.Mailbox(p)
                box.publish(heartbeat(p,stop=True))
                observer=Observer(p,mode)
                r=w.watch(p,a,box,observer,b)
                self.assertEqual(r.command,"RETURNED_OK")
                self.assertEqual(r.off,"NOT_VERIFIED")
                self.assertEqual(r.status,"UNCERTAIN")
                self.assertEqual(len(observer.calls),1)
    def test_latch_storage_failure_remains_uncertain_no_retry(self):
        self.auth.mode="latch_error"
        r=self.run_watch(heartbeat(self.p,stop=True))
        self.assert_one(r,"STOP")
        self.assertFalse(r.stop_persisted)
        self.assertEqual(r.status,"UNCERTAIN")
    def test_latch_mismatched_readback_remains_uncertain(self):
        self.auth.mode="latch_mismatch"
        r=self.run_watch(heartbeat(self.p,stop=True))
        self.assert_one(r,"STOP")
        self.assertFalse(r.stop_persisted)
        self.assertEqual(r.status,"UNCERTAIN")
    def test_fresh_authority_same_fence_cannot_replay_after_uncertain(self):
        self.backend.mode="failed"
        r=self.run_watch(heartbeat(self.p,stop=True))
        self.assertEqual(r.status,"UNCERTAIN")
        # Fresh object, same durable authority. Even a fresh run/approval for
        # this unresolved owned GUID is refused, fixture no-replace record.
        p=make_plan(run_id="3"*32,fence_id="4"*32,approval_sha256=pin("new"))
        fresh=Authority(self.root,p)
        b=Backend()
        box=w.Mailbox(p)
        box.publish(heartbeat(p,stop=True))
        with self.assertRaises(w.Hold):
            w.watch(p,fresh,box,Observer(p),b)
        self.assertEqual(b.calls,[])
        self.assertEqual(len(self.backend.calls),1)
        self.assertEqual(fresh.read_stop(self.p).run_id,self.p.run_id)
    def test_bound_plan_mismatched_mailbox_zero_effect(self):
        other=make_plan(vm_guid=OTHER)
        with self.assertRaises(w.Hold):
            w.watch(self.p,self.auth,w.Mailbox(other),self.observer,self.backend)
        self.assertEqual(self.auth.claims,0)
        self.assertEqual(self.backend.calls,[])


    def test_off_observer_stall_bounded_never_inferred(self):
        release=threading.Event()
        entered=threading.Event()
        finished=threading.Event()
        class Stalled(w.IndependentObserver):
            def read_off(self,call):
                entered.set()
                try:
                    release.wait(2)
                finally:
                    finished.set()
        try:
            r=self.run_watch(heartbeat(self.p,stop=True),observer=Stalled())
            self.assert_one(r,"STOP")
            self.assertTrue(entered.is_set())
            self.assertFalse(finished.is_set())
            self.assertEqual((r.command,r.off,r.status),
                             ("RETURNED_OK","NOT_VERIFIED","UNCERTAIN"))
        finally:
            release.set()
            self.assertTrue(finished.wait(1))

    def test_latch_stall_cannot_block_one_preapproved_stop(self):
        entered=threading.Event()
        release=threading.Event()
        finished=threading.Event()
        class Stalled(Authority):
            def latch_stop(self,latch):
                entered.set()
                try:
                    release.wait(2)
                    super().latch_stop(latch)
                finally:
                    finished.set()
        auth=Stalled(self.root,self.p)
        try:
            r=self.run_watch(heartbeat(self.p,stop=True),auth=auth)
            self.assert_one(r,"STOP")
            self.assertTrue(entered.is_set())
            self.assertFalse(r.stop_persisted)
            self.assertEqual((r.command,r.status),("RETURNED_OK","UNCERTAIN"))
        finally:
            release.set()
            self.assertTrue(finished.wait(1))
        self.assertEqual(r.status,"UNCERTAIN")


    def test_exact_fence_replay_fresh_authority_zero_effect(self):
        now=time.monotonic_ns()
        self.reset_plan(make_plan(armed_ns=now,stop_deadline_ns=now+600_000_000,
                                  confirm_deadline_ns=now+1_000_000_000))
        r=self.run_watch(heartbeat(self.p,stop=True))
        self.assert_one(r,"STOP")
        fresh=Authority(self.root,self.p)
        b=Backend()
        with self.assertRaises(w.Hold):
            w.watch(self.p,fresh,self.box,self.observer,b)
        self.assertEqual(b.calls,[])
        self.assertEqual(fresh.claims,1)

    def test_mailbox_lock_stalled_does_not_block_watchdog(self):
        self.box._lock.acquire()
        try:
            r=self.run_watch()
            self.assert_one(r,"OBSERVATION_LOST")
        finally:
            self.box._lock.release()


if __name__=="__main__":
    unittest.main()
