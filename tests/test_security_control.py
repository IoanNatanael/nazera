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

    def test_joined_transaction_rolls_back_grant_and_activity(self):
        other = Path(self.temp.name)/"host.sqlite"
        with closing(sqlite3.connect(other)) as db:
            db.execute("CREATE TABLE operational (id TEXT PRIMARY KEY)")
            db.execute("BEGIN IMMEDIATE")
            control = SecurityControl.in_transaction(db, install=True, clock=lambda:self.now)
            control.register_grant(MissionGrant("joint",frozenset({"calculate"}),frozenset(),2,0,0,30,1100.0))
            control.acquire_activity("joint","autonomous")
            db.execute("INSERT INTO operational VALUES('joint')")
            db.rollback()
            self.assertEqual(db.execute("SELECT * FROM operational").fetchall(),[])
            db.execute("BEGIN IMMEDIATE")
            with self.assertRaises(SecurityDenied):
                SecurityControl.in_transaction(db)
            db.rollback()
            db.execute("BEGIN IMMEDIATE")
            control=SecurityControl.in_transaction(db,install=True,clock=lambda:self.now)
            control.register_grant(MissionGrant("joint",frozenset({"calculate"}),frozenset(),2,0,0,30,1100.0))
            control.acquire_activity("joint","autonomous")
            db.execute("INSERT INTO operational VALUES('joint')")
            db.commit()
        self.assertEqual(SecurityControl(other,clock=lambda:self.now).activity(),("joint","autonomous"))

    def test_activity_is_exclusive_and_owner_bound(self):
        self.control.acquire_activity("mission","autonomous")
        with self.assertRaises(SecurityDenied):
            self.control.acquire_activity("future-shadow","shadow")
        with self.assertRaises(SecurityDenied):
            self.control.release_activity("other")
        self.control.release_activity("mission")
        self.control.acquire_activity("future-shadow","shadow")
        self.assertEqual(self.control.activity(),("future-shadow","shadow"))
        with self.assertRaises(SecurityDenied):
            self.control.acquire_activity("classic","classic")

    def test_interrupt_and_runtime_recheck(self):
        request=self.request()
        lease=self.control.reserve(request)
        self.control.dispatch(lease,request)
        self.assertTrue(self.control.check_running(lease.execution_id,"mission"))
        self.control.revoke_mission("mission")
        with self.assertRaises(SecurityDenied):
            self.control.check_running(lease.execution_id,"mission")
        self.control.interrupt_mission("mission")
        self.assertEqual(self.control.state(lease.execution_id),"uncertain")

    def test_deadline_is_not_sum_of_sequential_timeouts(self):
        first=self.request(seconds=20)
        lease=self.control.reserve(first)
        self.control.dispatch(lease,first)
        self.control.finalize(lease.execution_id,ExecutionOutcome("succeeded",True))
        second=ExecutionRequest.create("mission","calculate",{"expression":"2+2"},seconds=20)
        self.assertEqual(self.control.authorize(second).verdict,"ALLOW")

    def test_sqlite_backup_retains_uncertain_and_stop_latch(self):
        request=self.cloud(data_class="PUBLIC")
        lease=self.control.reserve(request)
        self.control.dispatch(lease,request)
        self.control.emergency_stop()
        self.control.recover()
        restored=Path(self.temp.name)/"restored.sqlite"
        with closing(sqlite3.connect(self.path)) as source,closing(sqlite3.connect(restored)) as target:
            source.backup(target)
            self.assertEqual(target.execute("PRAGMA quick_check").fetchone()[0],"ok")
        ledger=SecurityControl(restored,clock=lambda:self.now)
        self.assertTrue(ledger.status()["stopped"])
        self.assertEqual(ledger.state(lease.execution_id),"uncertain")
        with self.assertRaises(SecurityDenied):
            ledger.reserve(request)
