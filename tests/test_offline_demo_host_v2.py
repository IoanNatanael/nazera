"""Actual Python thread/slot routing, inert requests and listener only."""
import threading
from types import MethodType
import unittest
from unittest.mock import Mock, patch

import offline_demo_host_v2 as host
import offline_demo_shutdown_owner as owner
import execution_authority as authority
import test_stop_admission as old


class InertServer:
    def __init__(self):
        self._request_slots = threading.BoundedSemaphore(1)
        self._stop_slot = threading.BoundedSemaphore(1)
        self.normal, self.reserved = [], []
        self.release = threading.Event()
        self.normal_started = threading.Event()
        self.reserved_started = threading.Event()
    def process_request_thread(self, request, address):
        try:
            self.normal.append((request,address))
            self.normal_started.set()
            self.release.wait(1)
        finally:
            self._request_slots.release()
    def _stop_request_thread(self, request, deadline):
        try:
            self.reserved.append((request,deadline))
            self.reserved_started.set()
            self.release.wait(1)
        finally:
            self._stop_slot.release()


class HostTests(unittest.TestCase):
    setUp = old.StopAdmission.setUp
    ledger = old.StopAdmission.ledger
    fill = old.StopAdmission.fill
    wire = old.StopAdmission.wire

    def make(self):
        listener, lifecycle = owner.DemoShutdownOwner.synthetic()
        server = InertServer()
        hooks = host._WorkerHooks(server,lifecycle)
        self.addCleanup(server.release.set)
        return listener,lifecycle,server,hooks

    def test_public_off_hold_no_issuer_input(self):
        self.assertEqual(host.offline_demo_host_v2().status,"OFF")
        h=host.offline_demo_host_v2(enabled=True)
        self.assertTrue(h.status.startswith("HOLD"))
        self.assertFalse(h.launch_authorized or h.listener_created or h.operational_authority)
        with self.assertRaises(TypeError):host.offline_demo_host_v2(enabled=True,receipt=object())
        with self.assertRaises(ValueError):host._WorkerHooks(object(),object())

    def test_normal_reserved_and_saturation_owned_before_start(self):
        _,lifecycle,server,hooks=self.make()
        self.assertEqual(hooks.start_request("a","local"),"OWNED_NORMAL")
        self.assertTrue(server.normal_started.wait(.5))
        self.assertEqual(hooks.start_request("b","local"),"OWNED_RESERVED_STOP")
        self.assertTrue(server.reserved_started.wait(.5))
        self.assertEqual(hooks.start_request("c","local"),"BUSY")
        self.assertEqual(set(lifecycle._threads.values()),{"http","reserved_stop"})
        self.assertEqual(server.normal,[("a","local")])
        self.assertEqual(server.reserved[0][0],"b")
        server.release.set()
        for t in lifecycle._threads:t.join(.5);self.assertFalse(t.is_alive())
        self.assertTrue(server._request_slots.acquire(blocking=False))
        self.assertTrue(server._stop_slot.acquire(blocking=False))

    def test_registered_console_watcher_real_stop_observation(self):
        listener,lifecycle,server,hooks=self.make()
        hooks.start_watcher(authority.watch_stop,self.root)
        def console(port,done,barrier):
            barrier.wait(timeout=1);done.wait(1)
        hooks.start_console(console,object())
        self.assertEqual(set(lifecycle._threads.values()),{"watcher","console"})
        authority.request_emergency_stop()
        hooks.seal()
        listener.close();listener.exited.set()
        result=hooks.observe()
        self.assertEqual(result.status,"SYNTHETIC_OWNED_CESSATION_OBSERVED")
        self.assertFalse(result.native_start_authorized or result.operational_authority)
        self.assertEqual(hooks.start_request("a","local"),"HOLD")

    def test_pre_registration_refusal_releases_slot_and_no_replay(self):
        _,lifecycle,server,hooks=self.make()
        with patch.object(lifecycle,"start_registered",side_effect=ValueError("refused")):
            with self.assertRaises(ValueError):hooks.start_request("a","local")
        self.assertTrue(server._request_slots.acquire(blocking=False))
        self.assertEqual(hooks.start_request("b","local"),"HOLD")
        self.assertEqual(server.normal,[])

    def test_start_uncertain_does_not_release_or_retry(self):
        _,lifecycle,server,hooks=self.make()
        with patch.object(threading.Thread,"start",side_effect=RuntimeError("indeterminate")):
            with self.assertRaises(RuntimeError):hooks.start_request("a","local")
        self.assertFalse(server._request_slots.acquire(blocking=False))
        self.assertEqual(hooks.start_request("b","local"),"HOLD")
        self.assertTrue(lifecycle._poisoned)

    def test_exact_legacy_worker_methods_on_unconstructed_server(self):
        _,lifecycle=owner.DemoShutdownOwner.synthetic()
        hooks=host._WorkerHooks(self.server,lifecycle)
        self.server.finish_request=Mock()
        request=old.FakeSocket()
        self.assertEqual(hooks.start_request(request,("127.0.0.1",1)),"OWNED_NORMAL")
        first=next(iter(lifecycle._threads));first.join(.5)
        self.assertFalse(first.is_alive())
        self.server.finish_request.assert_called_once_with(request,("127.0.0.1",1))
        self.server.shutdown_request.assert_called_once_with(request)
        self.fill()
        request=old.FakeSocket(self.wire(),self.clock)
        self.assertEqual(hooks.start_request(request,("127.0.0.1",1)),"OWNED_RESERVED_STOP")
        reserved=next(t for t,role in lifecycle._threads.items() if role=="reserved_stop")
        reserved.join(.5);self.assertFalse(reserved.is_alive())
        self.assertTrue(authority._STOP.is_set())
        self.assertTrue(self.server._stop_slot.acquire(blocking=False))
        self.assertTrue(request.sent[0].startswith(b"HTTP/1.1 202 Accepted\r\n"))

    def test_reject_constructed_server_and_thread_constructor_failure(self):
        _,lifecycle,server,hooks=self.make()
        server.socket=object()
        with self.assertRaises(ValueError):host._WorkerHooks(server,lifecycle)
        del server.socket
        with patch.object(threading,"Thread",side_effect=RuntimeError("constructor")):
            with self.assertRaises(RuntimeError):hooks.start_request("a","local")
        self.assertTrue(server._request_slots.acquire(blocking=False))
        self.assertEqual(hooks.start_request("b","local"),"HOLD")

    def test_late_constructed_server_and_target_swap_poison(self):
        _,lifecycle,server,hooks=self.make()
        late=Mock()
        server.socket=object();server.server_address=("127.0.0.1",8773)
        server.process_request_thread=late
        self.assertEqual(hooks.start_request("a","local"),"HOLD")
        del server.socket;del server.server_address;del server.process_request_thread
        self.assertEqual(hooks.start_request("b","local"),"HOLD")
        late.assert_not_called();self.assertTrue(lifecycle._poisoned)
        self.assertEqual(lifecycle._threads,{})

    def test_target_or_slot_drift_without_socket_is_sticky(self):
        for attribute,value in (("process_request_thread",Mock()),
                                ("_stop_request_thread",Mock()),
                                ("_request_slots",threading.BoundedSemaphore(1))):
            _,lifecycle,server,hooks=self.make()
            original=getattr(server,attribute);setattr(server,attribute,value)
            self.assertEqual(hooks.start_request("a","local"),"HOLD")
            setattr(server,attribute,original)
            self.assertEqual(hooks.start_request("b","local"),"HOLD")
            self.assertTrue(lifecycle._poisoned);self.assertEqual(lifecycle._threads,{})
            if isinstance(value,Mock):value.assert_not_called()

    def test_drift_at_thread_construction_prevents_registration(self):
        _,lifecycle,server,hooks=self.make()
        real_thread=threading.Thread;late=Mock()
        def construct(*a,**kw):
            server.process_request_thread=late
            return real_thread(*a,**kw)
        with patch.object(threading,"Thread",side_effect=construct):
            with self.assertRaisesRegex(ValueError,"HOLD_V2_WORKER_OWNER_DRIFT"):
                hooks.start_request("a","local")
        late.assert_not_called();self.assertEqual(lifecycle._threads,{})
        self.assertTrue(lifecycle._poisoned)
        self.assertTrue(server._request_slots.acquire(blocking=False))

    def test_bound_method_replacement_and_owner_drift_refused(self):
        _,lifecycle,server,hooks=self.make()
        runs=[]
        def other(self,*args):runs.append(args)
        server.process_request_thread=MethodType(other,server)
        self.assertEqual(hooks.start_request("a","local"),"HOLD")
        self.assertEqual(runs,[]);self.assertEqual(lifecycle._threads,{})
        _,lifecycle,server,hooks=self.make()
        lifecycle._synthetic=False
        self.assertEqual(hooks.start_request("a","local"),"HOLD")
        lifecycle._synthetic=True
        self.assertEqual(hooks.start_request("b","local"),"HOLD")
        self.assertTrue(lifecycle._poisoned);self.assertEqual(lifecycle._threads,{})
