"""Inert listener, actual Python threads and existing temporary STOP ledger."""
import threading
import time
import unittest
from unittest.mock import patch

import execution_authority as authority
import offline_demo_shutdown_owner as owner
import test_stop_admission as old


class CleanupOwnerTests(unittest.TestCase):
    # Reuse actual legacy checked STOP fixture setup without duplicating tests.
    setUp = old.StopAdmission.setUp
    ledger = old.StopAdmission.ledger
    def establish(self, *, watcher=True, console=True, worker=None):
        listener, lifecycle = owner.DemoShutdownOwner.synthetic()
        if watcher:
            done = threading.Event()
            lifecycle.start_registered("watcher", threading.Thread(
                target=authority.watch_stop, args=(done, self.root), daemon=True))
        if console:
            lifecycle.start_registered("console", threading.Thread(target=lambda: None))
        if worker is not None:
            lifecycle.start_registered("http", threading.Thread(target=worker, daemon=True))
        return listener, lifecycle

    def close(self, listener, lifecycle, *, timeout=1_000_000_000):
        lifecycle.seal(timeout)
        listener.close()
        listener.exited.set()
        return lifecycle.observe()

    def test_owned_actual_stop_and_thread_cessation(self):
        listener, lifecycle = self.establish(worker=lambda: None)
        authority.request_emergency_stop()
        result = self.close(listener, lifecycle)
        self.assertEqual(result.status, "SYNTHETIC_OWNED_CESSATION_OBSERVED")
        self.assertTrue(result.listener_closed and result.serve_loop_exited and result.threads_exited)
        self.assertTrue(result.stop_latched and result.stop_flight_completed)
        self.assertTrue(result.persistence_historical and result.cancellation_no_errors)
        self.assertFalse(result.operational_authority or result.native_start_authorized)
        self.assertTrue(self.ledger().status()["stopped"])
        self.assertEqual(lifecycle.observe().status, "HOLD_OWNER_NOT_SEALED_OR_CONSUMED")
        with self.assertRaisesRegex(ValueError, "HOLD_CLOSING"):
            lifecycle.start_registered("http", threading.Thread(target=lambda: self.fail("late start")))

    def test_persistence_with_callback_error_is_not_cleanup(self):
        def error():
            raise OSError("synthetic")
        authority._LIVE["child"] = ("m", "e", error)
        listener, lifecycle = self.establish()
        authority.request_emergency_stop()
        result = self.close(listener, lifecycle)
        self.assertTrue(result.persistence_historical)
        self.assertTrue(result.threads_exited)
        self.assertFalse(result.cancellation_no_errors)
        self.assertEqual(result.status, "HOLD_STOP_RECONCILIATION_UNCONFIRMED")
        # Actual legacy function returns True despite error; no regression to
        # this historical behavior, only new typed seam refuses cleanup.
        self.assertTrue(authority.finish_stop(threading.Event(), None, 0))

    def test_missing_console_handle_never_positive(self):
        listener, lifecycle = self.establish(console=False)
        authority.request_emergency_stop()
        result = self.close(listener, lifecycle)
        self.assertTrue(result.persistence_historical)
        self.assertFalse(result.threads_exited)
        self.assertEqual(result.status, "HOLD_CESSATION_UNCONFIRMED")

    def test_deadline_live_worker_and_missing_listener_loop(self):
        release = threading.Event()
        listener, lifecycle = self.establish(worker=lambda: release.wait(2))
        authority.request_emergency_stop()
        try:
            self.assertTrue(authority._STOP_COMPLETE.wait(1))
            lifecycle.seal(10_000_000)
            before = time.monotonic_ns()
            result = lifecycle.observe()
            self.assertLess(time.monotonic_ns() - before, 300_000_000)
            self.assertEqual(result.status, "HOLD_DEADLINE")
            self.assertFalse(result.listener_closed or result.serve_loop_exited or result.threads_exited)
            self.assertTrue(result.persistence_historical)
        finally:
            release.set()
            for thread in lifecycle._threads:
                thread.join(1)

    def test_missing_stop_not_positive_even_with_handles_exited(self):
        listener, lifecycle = owner.DemoShutdownOwner.synthetic()
        for role in ("watcher", "console"):
            lifecycle.start_registered(role, threading.Thread(target=lambda: None))
        result = self.close(listener, lifecycle)
        self.assertTrue(result.threads_exited)
        self.assertFalse(result.stop_latched or result.persistence_historical)
        self.assertEqual(result.status, "HOLD_STOP_RECONCILIATION_UNCONFIRMED")

    def test_historical_pin_and_owner_swap_refused(self):
        with patch.object(self.app, "OFFLINE_DEMO", True):
            with self.assertRaisesRegex(ValueError, "HOLD_LISTENER_OWNER"):
                owner.DemoShutdownOwner(self.server, creation=owner.FreshListenerCreation())
        listener, lifecycle = self.establish()
        authority.request_emergency_stop()
        self.assertTrue(authority._STOP_COMPLETE.wait(1))
        with patch.object(authority, "_STOP", threading.Event()):
            result = self.close(listener, lifecycle)
        self.assertFalse(result.stop_latched or result.persistence_historical)
        self.assertEqual(result.status, "HOLD_STOP_RECONCILIATION_UNCONFIRMED")

    def test_listener_open_or_loop_unknown_never_positive(self):
        listener, lifecycle = self.establish()
        authority.request_emergency_stop()
        lifecycle.seal()
        listener.exited.set()
        result = lifecycle.observe()
        self.assertTrue(result.threads_exited and result.serve_loop_exited)
        self.assertFalse(result.listener_closed)
        self.assertEqual(result.status, "HOLD_CESSATION_UNCONFIRMED")

    def test_busy_seal_sticky_no_late_registration_or_retry(self):
        _, lifecycle = owner.DemoShutdownOwner.synthetic()
        with lifecycle._lock:
            lifecycle.seal()
        self.assertEqual(lifecycle.observe().status, "HOLD_OWNER_BUSY")
        with self.assertRaisesRegex(ValueError, "HOLD_CLOSING"):
            lifecycle.start_registered("console", threading.Thread(target=lambda: self.fail("late start")))
        with self.assertRaisesRegex(ValueError, "HOLD_ALREADY_SEALED"):
            lifecycle.seal()
        self.assertEqual(lifecycle.observe().status, "HOLD_OWNER_NOT_SEALED_OR_CONSUMED")

    def test_stale_stop_complete_and_flight_owner_never_start_target(self):
        set_event = threading.Event()
        set_event.set()
        for attr, replacement in (("_STOP", set_event), ("_STOP", threading.Event()),
                                  ("_STOP_COMPLETE", threading.Event()),
                                  ("_STOP_FLIGHT", threading.Lock())):
            with self.subTest(attr=attr):
                _, lifecycle = owner.DemoShutdownOwner.synthetic()
                ran = threading.Event()
                thread = threading.Thread(target=ran.set)
                with patch.object(authority, attr, replacement):
                    with self.assertRaisesRegex(ValueError, "HOLD_STOP_OWNER_CHANGED"):
                        lifecycle.start_registered("http", thread)
                self.assertIsNone(thread.ident)
                self.assertFalse(ran.is_set())
                self.assertTrue(lifecycle._poisoned)
                # Reverting the global reference must not undo the refusal.
                with self.assertRaisesRegex(ValueError, "HOLD_CLOSING"):
                    lifecycle.start_registered("http", thread)
                self.assertIsNone(thread.ident)

    def test_existing_stop_flight_state_never_start_target(self):
        for attr in ("_STOP_COMPLETE", "_STOP_FLIGHT"):
            with self.subTest(attr=attr):
                _, lifecycle = owner.DemoShutdownOwner.synthetic()
                ran = threading.Event()
                thread = threading.Thread(target=ran.set)
                signal = getattr(authority, attr)
                if attr == "_STOP_COMPLETE":
                    signal.set()
                else:
                    signal.acquire()
                try:
                    with self.assertRaisesRegex(ValueError, "HOLD_STOP_FLIGHT_STATE"):
                        lifecycle.start_registered("http", thread)
                    self.assertIsNone(thread.ident)
                    self.assertFalse(ran.is_set())
                    self.assertTrue(lifecycle._poisoned)
                finally:
                    if attr == "_STOP_COMPLETE":
                        signal.clear()
                    else:
                        signal.release()

    def test_owner_lost_between_register_and_start_never_runs(self):
        _, lifecycle = owner.DemoShutdownOwner.synthetic()
        ran = threading.Event()
        thread = threading.Thread(target=ran.set)
        original = lifecycle._start_fence
        old_stop = authority._STOP
        changed = threading.Event()
        changed.set()
        calls = 0

        def fence():
            nonlocal calls
            original()
            calls += 1
            if calls == 1:
                authority._STOP = changed

        try:
            with patch.object(lifecycle, "_start_fence", side_effect=fence):
                with self.assertRaisesRegex(ValueError, "HOLD_STOP_OWNER_CHANGED"):
                    lifecycle.start_registered("http", thread)
        finally:
            authority._STOP = old_stop
        self.assertIn(thread, lifecycle._threads)
        self.assertIsNone(thread.ident)
        self.assertFalse(ran.is_set())
        self.assertTrue(lifecycle._poisoned)
