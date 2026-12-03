"""WP-01 contract tests. No runtime, real credentials or inference."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from dataclasses import replace
from pathlib import Path
import sqlite3
import tempfile
import unittest

from security_control import (
    ExecutionRequest, ExecutionOutcome, MissionGrant, SecurityControl, SecurityDenied,
)


class SecurityControlTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / "control.sqlite"
        self.now = 1000.0
        self.control = SecurityControl.initialize(self.path, clock=lambda: self.now)
        self.control.register_grant(MissionGrant(
            "mission", frozenset({"calculate", "delegate"}), frozenset({"local", "provider:model"}),
            2, 1, 100, 30, 1100.0,
        ))

    def request(self, **kw):
        return ExecutionRequest.create("mission", "calculate", {"expression":"1+1"}, **kw)

    def cloud(self, **kw):
        return ExecutionRequest.create("mission", "delegate", {"task":"synthetic public datum"},
                                       destination="provider:model", calls=1, tokens=100, **kw)

    def test_unknown_and_missing_permissions(self):
        for action in ("shell", "simulate"):
            self.assertEqual(self.control.authorize(replace(self.request(), action=action)).verdict, "DENY")
        with self.assertRaises(SecurityDenied):
            self.control.reserve(replace(self.request(), mission_id="other"))
        with self.assertRaises(SecurityDenied):
            self.control.register_grant(MissionGrant(
                "mission", frozenset({"calculate", "simulate"}), frozenset(), 2, 0, 0, 30, 1100.0))

    def test_lease_binding_and_single_use(self):
        request = self.request()
        lease = self.control.reserve(request)
        changed = ExecutionRequest.create("mission", "calculate", {"expression":"2+2"})
        for different in (changed, replace(request, seconds=2)):
            with self.assertRaises(SecurityDenied):
                self.control.dispatch(lease, different)
        with self.assertRaises(SecurityDenied):
            self.control.dispatch(None, request)
        self.assertEqual(self.control.dispatch(lease, request), lease.execution_id)
        with self.assertRaises(SecurityDenied):
            self.control.dispatch(lease, request)
        self.assertEqual(self.control.finalize(lease.execution_id, ExecutionOutcome("succeeded", True)), "succeeded")

    def test_expiry(self):
        request = self.request()
        lease = self.control.reserve(request, ttl=1)
        self.now += 1
        with self.assertRaises(SecurityDenied):
            self.control.dispatch(lease, request)
        renewed = self.control.reserve(request)
        self.assertNotEqual(renewed.execution_id, lease.execution_id)
        self.assertEqual(self.control.state(lease.execution_id), "revoked")

    def test_revocation_and_stop(self):
        request = self.request()
        lease = self.control.reserve(request)
        self.control.revoke_mission("mission")
        with self.assertRaises(SecurityDenied):
            self.control.dispatch(lease, request)
        self.assertEqual(self.control.state(lease.execution_id), "revoked")
        self.control.emergency_stop()
        reopened = SecurityControl(self.path, clock=lambda: self.now)
        self.assertEqual(reopened.authorize(request).verdict, "DENY")

    def test_active_stop_and_uncertain(self):
        request = self.cloud(data_class="PUBLIC")
        lease = self.control.reserve(request)
        self.control.dispatch(lease, request)
        self.assertEqual(self.control.emergency_stop(), (lease.execution_id,))
        self.assertEqual(self.control.finalize(lease.execution_id, ExecutionOutcome("cancelled", False)), "uncertain")

    def test_concurrent_last_call(self):
        a = self.cloud(data_class="PUBLIC")
        b = ExecutionRequest.create("mission", "delegate", {"task":"another synthetic datum"},
                                    destination="provider:model", calls=1, tokens=100, data_class="PUBLIC")
        def attempt(request):
            try:
                return self.control.reserve(request)
            except SecurityDenied:
                return None
        with ThreadPoolExecutor(max_workers=2) as pool:
            result = list(pool.map(attempt, (a,b)))
        self.assertEqual(sum(r is not None for r in result), 1)

    def test_recovery_keeps_uncertain_reservation(self):
        request = self.cloud(data_class="PUBLIC")
        lease = self.control.reserve(request)
        self.control.dispatch(lease, request)
        reopened = SecurityControl(self.path, clock=lambda: self.now)
        reopened.recover()
        self.assertEqual(reopened.state(lease.execution_id), "uncertain")
        with self.assertRaises(SecurityDenied):
            reopened.reserve(request)
        other = ExecutionRequest.create("mission", "delegate", {"task":"new"},
                                        destination="provider:model", calls=1, tokens=1, data_class="PUBLIC")
        with self.assertRaises(SecurityDenied):
            reopened.reserve(other)

    def test_route_and_data_classification(self):
        request = self.cloud(data_class="PUBLIC")
        for changed in (replace(request, destination="other:model"),
                        replace(request, data_class="SECRET"),
                        replace(request, data_class="LOCAL"),
                        replace(request, data_class="UNKNOWN")):
            self.assertEqual(self.control.authorize(changed).verdict, "DENY")

    def test_missing_and_corrupt_policy_fail_closed(self):
        with self.assertRaises(SecurityDenied):
            SecurityControl(Path(self.temp.name)/"missing.sqlite")
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("UPDATE control SET policy='invalid'")
        self.assertEqual(self.control.authorize(self.request()).verdict, "DENY")
        with self.assertRaises(SecurityDenied):
            self.control.reserve(self.request())
