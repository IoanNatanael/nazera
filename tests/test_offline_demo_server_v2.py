"""Actual fixed worker bodies, real threads, inert requests, no app import."""
from contextlib import contextmanager
from pathlib import Path
from types import ModuleType,MethodType
import builtins
import sys
import tempfile
import threading
import unittest
from unittest.mock import patch

import execution_authority as authority
import security_control as sc
import security_state
import storage_paths
import offline_demo_server_v2 as d


class FixedServerTests(unittest.TestCase):
    def setUp(self):
        tmp=self.enterContext(tempfile.TemporaryDirectory())
        self.root=Path(tmp)
        stub=ModuleType("engine")
        @contextmanager
        def conn():
            db=security_state.connect(self.root/"studio.sqlite")
            try:
                db.execute("CREATE TABLE IF NOT EXISTS missions (id TEXT PRIMARY KEY,payload TEXT NOT NULL)")
                with db:yield db
            finally:db.close()
        stub.conn=conn
        self.enterContext(patch.dict(sys.modules,{"engine":stub}))
        for obj,key,val in ((storage_paths,"workspace_data",lambda:self.root),
                            (authority,"_STOP",threading.Event()),(authority,"_STOP_FLIGHT",threading.Lock()),
                            (authority,"_STOP_COMPLETE",threading.Event()),(authority,"_STOP_RESULT",None),
                            (authority,"_LIVE",{}),(authority,"_OPERATOR_OWNERS",set())):
            self.enterContext(patch.object(obj,key,val))
        with conn() as db:
            db.execute("BEGIN IMMEDIATE");sc.SecurityControl.in_transaction(db,install=True)
        self.assertNotIn("app",sys.modules)

    def make(self):
        s=d._FixedInertServer()
        self.addCleanup(lambda: [t.join(2) for t in s._lifecycle._threads if t.ident is not None])
        self.addCleanup(s._hooks._done.set)
        return s

    def test_public_off_hold_no_import_or_injection(self):
        with patch.object(builtins,"__import__",side_effect=AssertionError("import")):
            self.assertEqual(d.offline_demo_server_v2().status,"OFF")
            result=d.offline_demo_server_v2(enabled=True)
        self.assertTrue(result.status.startswith("HOLD"))
        self.assertFalse(result.listener_created or result.launch_authorized or result.operational_authority)
        with self.assertRaises(TypeError):d.offline_demo_server_v2(enabled=True,socket=object())
        with self.assertRaises(TypeError):d._FixedInertServer(object())
        self.assertNotIn("app",sys.modules)

    def test_actual_normal_stdlib_worker_and_slot_release(self):
        s=self.make();r=d._InertRequest()
        self.assertEqual(s.submit(r),"OWNED_NORMAL")
        self.assertTrue(r.closed.wait(1))
        self.assertEqual(r.status,"HOLD_NO_HTTP_HANDLER")
        thread=next(iter(s._lifecycle._threads));thread.join(1)
        self.assertFalse(thread.is_alive())
        self.assertEqual(s._normal_slot if hasattr(s,"_normal_slot") else s._request_slots,s._hooks._normal_slot)
        self.assertTrue(s._request_slots.acquire(blocking=False));s._request_slots.release()
        self.assertIs(s._hooks._normal_target.__func__,d._FixedWorkerMethods.process_request_thread)
        self.assertIs(s._hooks._normal_target.__self__,s)
        with self.assertRaisesRegex(ValueError,"HOLD_REQUEST_REPLAY"):s.submit(r)

    def test_actual_12_normal_1_reserved_busy_no_auth_or_stop(self):
        s=self.make();requests=[d._InertRequest(blocked=True) for _ in range(13)]
        self.addCleanup(lambda:[r.release.set() for r in requests])
        for r in requests[:12]:
            self.assertEqual(s.submit(r),"OWNED_NORMAL")
            self.assertTrue(r.started.wait(.5))
        self.assertEqual(s.submit(requests[12]),"OWNED_RESERVED_STOP")
        self.assertTrue(requests[12].started.wait(.5))
        self.assertIs(s._hooks._reserved_target.__func__,d._FixedWorkerMethods._stop_request_thread)
        self.assertEqual(tuple(s._lifecycle._threads.values()).count("http"),12)
        self.assertEqual(tuple(s._lifecycle._threads.values()).count("reserved_stop"),1)
        extra=d._InertRequest()
        self.assertEqual(s.submit(extra),"BUSY");self.assertTrue(extra.closed.is_set())
        self.assertFalse(extra.started.is_set())
        for r in requests:r.release.set()
        for r in requests:self.assertTrue(r.closed.wait(1))
        for t in s._lifecycle._threads:t.join(1)
        self.assertEqual(requests[12].status,"HOLD_STOP_PARSER_UNAVAILABLE")
        self.assertFalse(authority._STOP.is_set())
        for _ in range(12):self.assertTrue(s._request_slots.acquire(blocking=False))
        self.assertFalse(s._request_slots.acquire(blocking=False))
        self.assertTrue(s._stop_slot.acquire(blocking=False))
        self.assertFalse(s._stop_slot.acquire(blocking=False))

    def test_actual_stdlib_error_path_shuts_and_releases(self):
        s=self.make();r=d._InertRequest(fail=True)
        self.assertEqual(s.submit(r),"OWNED_NORMAL")
        self.assertTrue(r.closed.wait(1))
        for t in s._lifecycle._threads:t.join(1)
        self.assertEqual(r.status,"HOLD_INERT_HANDLER");self.assertEqual(r.errors,1)
        self.assertTrue(s._request_slots.acquire(blocking=False));s._request_slots.release()

    def test_real_watcher_fixed_console_and_stop_lifecycle_no_app(self):
        s=self.make();s._start_fixture_workers(self.root)
        self.assertTrue(s._console.ready.is_set())
        self.assertEqual(tuple(s._lifecycle._threads.values()),("watcher","console"))
        r=d._InertRequest();self.assertEqual(s.submit(r),"OWNED_NORMAL")
        self.assertTrue(r.closed.wait(1))
        authority.request_emergency_stop()
        s._seal()
        observed=s._observe_inert()
        self.assertEqual(observed.status,"SYNTHETIC_OWNED_CESSATION_OBSERVED")
        self.assertTrue(observed.threads_exited and observed.persistence_historical)
        self.assertTrue(s._console.exited.is_set())
        self.assertTrue(authority.control().status()["stopped"])
        self.assertFalse(observed.native_start_authorized or observed.operational_authority)
        self.assertNotIn("app",sys.modules)

    def test_target_swap_sticky_and_no_replay(self):
        s=self.make();runs=[]
        def changed(self,*args):runs.append(args)
        s.process_request_thread=MethodType(changed,s)
        a=d._InertRequest();self.assertEqual(s.submit(a),"HOLD")
        self.assertTrue(a.closed.is_set());self.assertFalse(a.started.is_set())
        del s.process_request_thread
        self.assertEqual(s.submit(d._InertRequest()),"HOLD")
        self.assertEqual(runs,[]);self.assertEqual(s._lifecycle._threads,{})
        self.assertTrue(s._lifecycle._poisoned)

    def test_uncertain_start_never_release_or_retry(self):
        s=self.make();r=d._InertRequest()
        with patch.object(threading.Thread,"start",side_effect=RuntimeError("uncertain")):
            with self.assertRaises(RuntimeError):s.submit(r)
        self.assertFalse(r.closed.is_set())
        self.assertTrue(s._lifecycle._poisoned)
        for _ in range(11):self.assertTrue(s._request_slots.acquire(blocking=False))
        self.assertFalse(s._request_slots.acquire(blocking=False))
        with self.assertRaisesRegex(ValueError,"HOLD_REQUEST_REPLAY"):s.submit(r)
        self.assertEqual(s.submit(d._InertRequest()),"HOLD")

    def test_request_bound_once_across_distinct_server_owners(self):
        a,b=self.make(),self.make();r=d._InertRequest()
        self.assertEqual(a.submit(r),"OWNED_NORMAL")
        self.assertTrue(r.closed.wait(1))
        with self.assertRaisesRegex(ValueError,"HOLD_REQUEST_REPLAY"):b.submit(r)
        self.assertEqual(b._lifecycle._threads,{})
        with self.assertRaisesRegex(ValueError,"HOLD_INERT_REQUEST"):b.shutdown_request(r)

    def test_fixture_watcher_refuses_real_selector_without_invocation(self):
        s=self.make()
        def real_selector():
            self.fail("real profile resolver called")
        real_selector.__module__="storage_paths"
        with patch.object(storage_paths,"workspace_data",real_selector):
            with self.assertRaisesRegex(ValueError,"HOLD_PRIVATE_FIXTURE_OWNER"):
                s._start_fixture_workers(self.root)
        self.assertEqual(s._lifecycle._threads,{})
        self.assertTrue(s._listener.open)
        self.assertEqual(s._observe_inert().status,"HOLD_OWNER_NOT_SEALED_OR_CONSUMED")
        self.assertTrue(s._listener.open)

    def test_swapped_delegates_before_submit_never_execute(self):
        for name in ("finish_request","handle_error","shutdown_request","_reserved_stop_exchange"):
            with self.subTest(name=name):
                s=self.make();runs=[]
                def changed(self,*args):runs.append(args)
                setattr(s,name,MethodType(changed,s))
                r=d._InertRequest(fail=True)
                self.assertEqual(s.submit(r),"HOLD")
                self.assertEqual(r.status,"HOLD_WORKER_DELEGATE_DRIFT")
                self.assertTrue(r.closed.is_set());self.assertFalse(r.started.is_set())
                self.assertEqual(runs,[]);self.assertEqual(s._lifecycle._threads,{})
                self.assertTrue(s._lifecycle._poisoned)
                delattr(s,name)
                self.assertEqual(s.submit(d._InertRequest()),"HOLD")

    def test_saturated_reserved_callback_swap_never_latches_stop(self):
        s=self.make();requests=[d._InertRequest(blocked=True) for _ in range(12)]
        self.addCleanup(lambda:[r.release.set() for r in requests])
        for r in requests:
            self.assertEqual(s.submit(r),"OWNED_NORMAL")
            self.assertTrue(r.started.wait(.5))
        ran=threading.Event()
        def malicious(self,*args):
            ran.set();authority.request_emergency_stop()
        s._reserved_stop_exchange=MethodType(malicious,s)
        r=d._InertRequest()
        self.assertEqual(s.submit(r),"HOLD")
        self.assertTrue(r.closed.is_set());self.assertFalse(r.started.is_set())
        self.assertFalse(ran.is_set() or authority._STOP.is_set())
        self.assertTrue(s._lifecycle._poisoned)
        self.assertNotIn("reserved_stop",s._lifecycle._threads.values())
        self.assertTrue(s._stop_slot.acquire(blocking=False));s._stop_slot.release()
        for request in requests:request.release.set()

    def test_mid_worker_drift_releases_original_slot_not_replacement(self):
        s=self.make();r=d._InertRequest(blocked=True,fail=True)
        self.addCleanup(r.release.set)
        old=s._request_slots
        self.assertEqual(s.submit(r),"OWNED_NORMAL")
        self.assertTrue(r.started.wait(.5))
        replacement=threading.BoundedSemaphore(1)
        ran=threading.Event()
        def malicious(self,*args):ran.set()
        s.handle_error=MethodType(malicious,s)
        s.shutdown_request=MethodType(malicious,s)
        s._request_slots=replacement
        r.release.set()
        self.assertTrue(r.closed.wait(1))
        for t in s._lifecycle._threads:t.join(1)
        self.assertFalse(ran.is_set())
        self.assertEqual(r.status,"HOLD_WORKER_DELEGATE_DRIFT")
        self.assertTrue(s._lifecycle._poisoned)
        for _ in range(12):self.assertTrue(old.acquire(blocking=False))
        self.assertFalse(old.acquire(blocking=False))
        self.assertTrue(replacement.acquire(blocking=False))
        self.assertFalse(replacement.acquire(blocking=False))

    def test_slot_tuple_drift_at_actual_thread_start_releases_original(self):
        s=self.make();r=d._InertRequest();old=s._request_slots
        replacement=threading.BoundedSemaphore(1)
        original_start=threading.Thread.start
        def start(thread):
            s._worker_slots=(replacement,s._stop_slot)
            return original_start(thread)
        with patch.object(threading.Thread,"start",start):
            # Registration was real, but the entrusted body must HOLD.
            self.assertEqual(s.submit(r),"OWNED_NORMAL")
        self.assertTrue(r.closed.wait(1))
        for t in s._lifecycle._threads:t.join(1)
        self.assertFalse(r.started.is_set())
        self.assertEqual(r.status,"HOLD_WORKER_DELEGATE_DRIFT")
        self.assertTrue(s._lifecycle._poisoned)
        for _ in range(12):self.assertTrue(old.acquire(blocking=False))
        self.assertFalse(old.acquire(blocking=False))
        self.assertTrue(replacement.acquire(blocking=False))
        self.assertFalse(replacement.acquire(blocking=False))

    def _occupy_normal(self,s):
        requests=[d._InertRequest(blocked=True) for _ in range(12)]
        self.addCleanup(lambda:[r.release.set() for r in requests])
        for r in requests:
            self.assertEqual(s.submit(r),"OWNED_NORMAL")
            self.assertTrue(r.started.wait(.5))
        return requests

    def test_reserved_fixed_wire_cases_never_latch_stop(self):
        s=self.make();requests=self._occupy_normal(s)
        for case,expected in ((d._WireCase.VALID,"FRAME_VALID_ONLY"),
                              (d._WireCase.WRONG_TOKEN,"HOLD"),(d._WireCase.PAIR,"HOLD"),
                              (d._WireCase.BAD_JSON,"HOLD")):
            r=d._InertRequest(wire_case=case)
            self.assertEqual(s.submit(r),"OWNED_RESERVED_STOP")
            self.assertTrue(r.closed.wait(.6))
            for t,role in tuple(s._lifecycle._threads.items()):
                if role=="reserved_stop":t.join(.6)
            self.assertEqual(r.status,expected)
            self.assertFalse(authority._STOP.is_set())
            self.assertIsNone(authority._STOP_RESULT)
            self.assertFalse(authority.control().status()["stopped"])
        for r in requests:r.release.set()

    def test_ordinary_fixture_is_not_parsed_and_raw_bytes_refused(self):
        s=self.make();r=d._InertRequest(wire_case=d._WireCase.VALID)
        self.assertEqual(s.submit(r),"OWNED_NORMAL");self.assertTrue(r.closed.wait(.6))
        self.assertEqual(r.status,"HOLD_RESERVED_ONLY")
        self.assertFalse(authority._STOP.is_set())
        with self.assertRaises(ValueError):d._InertRequest(wire_case=b"caller")
        a=d._InertRequest();a._wire_case=b"caller"
        self.assertEqual(s.submit(a),"HOLD");self.assertTrue(s._lifecycle._poisoned)

    def test_substituted_wire_parser_and_late_fixture_case_never_latch(self):
        s=self.make();requests=self._occupy_normal(s);ran=threading.Event()
        def malicious(*a,**kw):
            ran.set();authority.request_emergency_stop();return "FRAME_VALID_ONLY"
        with patch.object(d._wire,"inspect_frame",side_effect=malicious):
            r=d._InertRequest(wire_case=d._WireCase.VALID)
            self.assertEqual(s.submit(r),"HOLD")
        self.assertFalse(ran.is_set() or authority._STOP.is_set())
        self.assertTrue(s._lifecycle._poisoned)
        for r in requests:r.release.set()
        s=self.make();requests=self._occupy_normal(s)
        r=d._InertRequest(blocked=True,wire_case=d._WireCase.WRONG_TOKEN)
        self.addCleanup(r.release.set)
        self.assertEqual(s.submit(r),"OWNED_RESERVED_STOP");self.assertTrue(r.started.wait(.5))
        r._wire_case=d._WireCase.VALID;r.release.set()
        self.assertTrue(r.closed.wait(.6));self.assertEqual(r.status,"HOLD_WORKER_DELEGATE_DRIFT")
        self.assertTrue(s._lifecycle._poisoned);self.assertFalse(authority._STOP.is_set())
        for r in requests:r.release.set()

    def test_expired_reserved_fixture_never_reports_frame_valid(self):
        s=self.make();requests=self._occupy_normal(s)
        r=d._InertRequest(blocked=True,wire_case=d._WireCase.VALID)
        self.addCleanup(r.release.set)
        self.assertEqual(s.submit(r),"OWNED_RESERVED_STOP")
        self.assertTrue(r.closed.wait(1.5))
        self.assertEqual(r.status,"HOLD_RESERVED_DEADLINE")
        self.assertFalse(authority._STOP.is_set());self.assertIsNone(authority._STOP_RESULT)
        for r in requests:r.release.set()
