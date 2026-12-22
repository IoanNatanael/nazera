"""Private temporary SQLite databases, no WSB or host execution."""
import json
from pathlib import Path
import sqlite3
import tempfile
import unittest
from dataclasses import replace

from tools.wsb_host_authority import Store, Head
from tools.wsb_host_controller import (
    Budget, CommandEvidence, Controller, Fence, FinalizationReceipt, ListEvidence, Observation,
    Operation, Phase, Record, RestrictedConfig,
)

STORE = "12345678-1234-4234-8234-1234567890ab"
INSTANCE = "12345678-1234-4234-8234-1234567890ac"
OTHER = "12345678-1234-4234-8234-1234567890ad"
CONFIG = RestrictedConfig()


class Clock:
    def __init__(self):
        self.ms = 100

    def __call__(self):
        return self.ms


class Anchor:
    """Synthetic independent high-water mark, not a physical trust anchor."""
    def __init__(self):
        self.id = None
        self.head = None
        self.invalid = False
        self.available = True
        self.reject_advance = False
        self.reject_readback = False
        self.on_advance = None
        self.on_verify = None

    def reserve(self, store_id, head):
        if self.invalid or not self.available or self.id is not None:
            return False
        self.id, self.head = store_id, head
        return True

    def verify(self, store_id, head):
        if self.on_verify:
            self.on_verify()
        return (not self.invalid and self.available and not self.reject_readback
                and self.id == store_id and self.head == head)

    def advance(self, store_id, old, new):
        if self.reject_advance or not self.verify(store_id, old) or new.sequence != old.sequence + 1:
            return False
        self.head = new
        if self.on_advance:
            self.on_advance()
        return True

    def invalidate(self, store_id):
        self.invalid = True


class FakeSlotPort:
    """Only records simulated effects after SQLite slot reservation.

    This is not atomic effect fencing and never executes a host process.
    """
    def __init__(self, store, clock):
        self.store, self.clock = store, clock
        self.calls = []

    def op(self, instance_id, fence, operation, limit):
        if not self.store.reserve_operation(fence, operation, limit):
            raise PermissionError("slot unavailable")
        self.calls.append(operation)
        self.clock.ms += 1
        return CommandEvidence(operation, instance_id, self.clock.ms, True)

    def start(self, instance_id, fence, config, deadline_ms):
        return self.op(instance_id, fence, Operation.START, deadline_ms)

    def stop(self, instance_id, fence, deadline_ms):
        return self.op(instance_id, fence, Operation.STOP, deadline_ms)

    def list(self, instance_id, fence, deadline_ms):
        cmd = self.op(instance_id, fence, Operation.LIST, deadline_ms)
        return ListEvidence(cmd, Observation(instance_id, self.clock.ms,
                            True, True, True, True, 0))


class StoreTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / "host.sqlite"
        self.clock, self.anchor = Clock(), Anchor()
        self.store = Store.provision(self.path, STORE, INSTANCE, self.anchor, self.clock)
        self.assertFalse(self.store.held)

    def events(self):
        db = sqlite3.connect(self.path.as_uri() + "?mode=ro", uri=True)
        try:
            return [(seq, json.loads(payload), digest) for seq, payload, digest in
                    db.execute("SELECT seq,payload,digest FROM events ORDER BY seq")]
        finally:
            db.close()

    def hold(self):
        self.assertTrue(self.store.held)
        self.assertTrue(self.anchor.invalid)
        self.assertIsNone(self.store.read())
        self.assertIsNone(self.store.claim(INSTANCE))

    def arm(self):
        fence = self.store.claim(INSTANCE)
        self.assertIsInstance(fence, Fence)
        old = self.store.read()
        row = replace(old, phase=Phase.ARMED, revision=1, fence=fence, config=CONFIG,
                      armed_ms=100, work_until_ms=170, stop_until_ms=190, deadline_ms=200)
        self.assertTrue(self.store.compare_and_append(old, row))
        self.assertEqual(self.store.read(), row)
        return fence, row

    def through_list(self):
        fence, armed = self.arm()
        self.assertTrue(self.store.reserve_operation(fence, Operation.START, 170))
        self.clock.ms = 101
        running = replace(armed, phase=Phase.RUNNING, revision=2, start_dispatch_ms=100,
                          start=CommandEvidence(Operation.START, INSTANCE, 101, True))
        self.assertTrue(self.store.compare_and_append(armed, running))
        stopping = replace(running, phase=Phase.STOPPING, revision=3, reason="stop_requested")
        self.assertTrue(self.store.compare_and_append(running, stopping))
        self.assertTrue(self.store.reserve_operation(fence, Operation.STOP, 190))
        self.clock.ms = 102
        confirming = replace(stopping, phase=Phase.CONFIRMING, revision=4, stop_dispatch_ms=101,
                             stop=CommandEvidence(Operation.STOP, INSTANCE, 102, True))
        self.assertTrue(self.store.compare_and_append(stopping, confirming))
        self.assertTrue(self.store.reserve_operation(fence, Operation.LIST, 200))
        self.clock.ms = 103
        obs = Observation(INSTANCE, 103, True, True, True, True, 0)
        final = replace(confirming, revision=5, phase=Phase.FINALIZED,
                        confirmation=ListEvidence(CommandEvidence(Operation.LIST, INSTANCE, 103, True), obs))
        return confirming, final

    def test_explicit_private_provision(self):
        self.assertEqual(self.store.read(), Record(INSTANCE))
        self.assertEqual(self.events()[0][1]["event"], "provision")
        self.assertEqual(self.anchor.head, Head(0, self.events()[0][2]))

    def test_exclusive_provision_never_overwrites(self):
        original = self.path.read_bytes()
        duplicate = Store.provision(self.path, STORE, INSTANCE, self.anchor, self.clock)
        self.assertTrue(duplicate.held)
        self.assertEqual(original, self.path.read_bytes())
        self.assertIsNone(self.store.claim(INSTANCE))
        self.hold()

    def test_second_provision_other_identity_refused_by_global_anchor(self):
        duplicate = Store.provision(Path(self.temp.name) / "second.sqlite",
                                    OTHER, INSTANCE, self.anchor, self.clock)
        self.assertTrue(duplicate.held)
        self.assertIsNone(self.store.claim(INSTANCE))
        self.hold()

    def test_two_sequential_claims_on_fresh_connections(self):
        fence = self.store.claim(INSTANCE)
        self.assertIsInstance(fence, Fence)
        self.assertEqual(self.events()[-1][1]["admission"], "CLAIMED")
        self.assertIsNone(self.store.claim(INSTANCE))
        self.hold()
        self.assertEqual(sum(row["event"] == "claim" for _, row, _ in self.events()), 1)

    def test_two_connections_contending_lock_no_retry(self):
        other = sqlite3.connect(self.path.as_uri() + "?mode=rw", uri=True, timeout=0)
        try:
            other.execute("BEGIN IMMEDIATE")
            self.assertIsNone(self.store.claim(INSTANCE))
            self.hold()
        finally:
            other.close()
        self.assertIsNone(self.store.claim(INSTANCE))
        self.assertEqual(len(self.events()), 1)

    def test_interleaved_claims_two_connections_fail_closed(self):
        second = []
        self.anchor.on_advance = lambda: second.append(self.store.claim(INSTANCE))
        first = self.store.claim(INSTANCE)
        self.assertIsNone(first)
        self.assertEqual(second, [None])
        self.hold()

    def test_claim_durable_before_arm(self):
        fence = self.store.claim(INSTANCE)
        _, row, _ = self.events()[-1]
        self.assertEqual(row["record"]["phase"], "READY")
        self.assertEqual(row["fence"]["token"], fence.token)
        self.assertEqual(row["admission"], "CLAIMED")

    def test_reopen_after_claim_crash_requires_manual(self):
        self.store.claim(INSTANCE)
        reopened = Store.reopen(self.path, STORE, self.anchor, self.clock)
        self.assertTrue(reopened.held)
        self.assertEqual(reopened.reason, "restart_requires_manual_reconciliation")
        self.assertIsNone(reopened.claim(INSTANCE))
        self.assertIsNone(self.store.claim(INSTANCE))
        self.hold()

    def test_reopen_pristine_ready_never_recovers_admission(self):
        reopened = Store.reopen(self.path, STORE, self.anchor, self.clock)
        self.assertTrue(reopened.held)
        self.assertIsNone(reopened.claim(INSTANCE))
        self.assertIsNone(self.store.claim(INSTANCE))
        self.hold()

    def test_missing_database_no_creation(self):
        missing = Path(self.temp.name) / "missing.sqlite"
        recovered = Store.reopen(missing, STORE, self.anchor, self.clock)
        self.assertTrue(recovered.held)
        self.assertFalse(missing.exists())

    def test_corrupt_database_no_recreation(self):
        corrupt = Path(self.temp.name) / "corrupt.sqlite"
        corrupt.write_bytes(b"not sqlite")
        recovered = Store.reopen(corrupt, STORE, self.anchor, self.clock)
        self.assertTrue(recovered.held)
        self.assertEqual(corrupt.read_bytes(), b"not sqlite")

    def test_identity_mismatch(self):
        recovered = Store.reopen(self.path, OTHER, self.anchor, self.clock)
        self.assertTrue(recovered.held)
        self.assertEqual(recovered.reason, "recovery_untrusted_or_missing")

    def test_observable_rollback_against_anchor(self):
        original = self.path.read_bytes()
        self.store.claim(INSTANCE)
        # Controlled replacement of test-only SQLite bytes, never real data.
        self.path.write_bytes(original)
        self.assertIsNone(self.store.read())
        self.hold()

    def test_event_tampering_detected(self):
        db = sqlite3.connect(self.path)
        try:
            db.execute("UPDATE events SET digest=? WHERE seq=0", ("0"*64,))
            db.commit()
        finally:
            db.close()
        self.assertIsNone(self.store.read())
        self.hold()

    def test_anchor_unavailable_no_admission(self):
        self.anchor.available = False
        self.assertIsNone(self.store.claim(INSTANCE))
        self.hold()

    def test_anchor_cas_failure_rollback_db(self):
        self.anchor.reject_advance = True
        self.assertIsNone(self.store.claim(INSTANCE))
        self.hold()
        self.assertEqual(len(self.events()), 1)

    def test_postcommit_readback_failure_consumes_admission(self):
        self.anchor.on_advance = lambda: setattr(self.anchor, "reject_readback", True)
        self.assertIsNone(self.store.claim(INSTANCE))
        self.hold()
        self.assertEqual(self.events()[-1][1]["admission"], "CLAIMED")

    def test_write_failure_latches_independent_anchor(self):
        db = sqlite3.connect(self.path)
        try:
            db.execute("CREATE TRIGGER reject_event BEFORE INSERT ON events BEGIN SELECT RAISE(ABORT,'test failure'); END")
            db.commit()
        finally:
            db.close()
        self.assertIsNone(self.store.claim(INSTANCE))
        self.hold()
        self.assertEqual(len(self.events()), 1)

    def test_arm_cas_stale_revision(self):
        fence, row = self.arm()
        stale = Record(INSTANCE)
        self.assertFalse(self.store.compare_and_append(stale, row))
        self.hold()

    def test_arm_without_claim(self):
        old = self.store.read()
        new = replace(old, phase=Phase.ARMED, revision=1, fence=Fence(INSTANCE, OTHER),
                      config=CONFIG, armed_ms=100, work_until_ms=170, stop_until_ms=190, deadline_ms=200)
        self.assertFalse(self.store.compare_and_append(old, new))
        self.hold()

    def test_phase_not_resettable(self):
        fence, row = self.arm()
        self.assertFalse(self.store.compare_and_append(row, Record(INSTANCE, revision=2)))
        self.hold()

    def test_operation_slot_replay(self):
        fence, _ = self.arm()
        self.assertTrue(self.store.reserve_operation(fence, Operation.START, 170))
        self.assertFalse(self.store.reserve_operation(fence, Operation.START, 170))
        self.hold()
        self.assertEqual(self.events()[-1][1]["slots"], ["start"])

    def test_wrong_fence(self):
        _, _ = self.arm()
        self.assertFalse(self.store.reserve_operation(Fence(INSTANCE, OTHER), Operation.START, 170))
        self.hold()

    def test_operation_order(self):
        fence, _ = self.arm()
        self.assertFalse(self.store.reserve_operation(fence, Operation.STOP, 190))
        self.hold()

    def test_operation_deadline_not_extendable(self):
        fence, _ = self.arm()
        self.assertFalse(self.store.reserve_operation(fence, Operation.START, 171))
        self.hold()

    def test_expired_operation(self):
        fence, _ = self.arm()
        self.clock.ms = 170
        self.assertFalse(self.store.reserve_operation(fence, Operation.START, 170))
        self.hold()

    def test_clock_regression(self):
        fence, _ = self.arm()
        self.clock.ms = 99
        self.assertFalse(self.store.reserve_operation(fence, Operation.START, 170))
        self.hold()

    def test_deadline_after_anchor_advance_leaves_mismatch(self):
        fence, _ = self.arm()
        count = len(self.events())
        self.anchor.on_advance = lambda: setattr(self.clock, "ms", 170)
        self.assertFalse(self.store.reserve_operation(fence, Operation.START, 170))
        self.hold()
        self.assertEqual(len(self.events()), count)
        self.assertEqual(self.anchor.head.sequence, count)

    def test_hold_durable_event_and_no_new_admission(self):
        self.store.claim(INSTANCE)
        self.store.latch_hold()
        self.hold()
        self.assertEqual(self.events()[-1][1]["admission"], "HOLD")
        self.assertEqual(self.events()[-1][1]["record"]["phase"], "UNCERTAIN/HOLD")

    def test_finalize_prompt_commit_produces_volatile_witness_only(self):
        row, final = self.through_list()
        receipt = self.store.finalize_before(row, final, 200)
        self.assertIsInstance(receipt, FinalizationReceipt)
        self.assertEqual(receipt.record, final)
        self.assertEqual(receipt.proof.confirmed_ms, 103)
        self.assertEqual(receipt.proof.head_digest, self.anchor.head.digest)
        self.assertEqual(receipt.proof.head_sequence, self.anchor.head.sequence)
        persisted = self.events()[-1][1]["record"]
        self.assertEqual(persisted["phase"], "FINALIZED_UNQUALIFIED")
        self.assertIsNone(persisted["completion"])
        self.assertTrue(self.store.verify_completion(receipt))
        self.assertFalse(self.store.held)

    def test_finalize_late_never_qualified(self):
        row, final = self.through_list()
        self.clock.ms = 200
        self.assertIsNone(self.store.finalize_before(row, final, 200))
        self.hold()
        self.assertEqual(self.events()[-1][1]["record"]["phase"], "CONFIRMING")

    def test_finalize_late_readback_never_qualified(self):
        row, final = self.through_list()
        def install_late_readback():
            self.anchor.on_verify = lambda: setattr(self.clock, "ms", 200)
        self.anchor.on_advance = install_late_readback
        self.assertIsNone(self.store.finalize_before(row, final, 200))
        self.hold()
        persisted = self.events()[-1][1]["record"]
        self.assertEqual(persisted["phase"], "FINALIZED_UNQUALIFIED")
        self.assertIsNone(persisted["completion"])

    def test_finalize_wrong_fence_no_proof(self):
        row, final = self.through_list()
        final = replace(final, fence=Fence(INSTANCE, OTHER))
        self.assertIsNone(self.store.finalize_before(row, final, 200))
        self.hold()
        self.assertEqual(self.events()[-1][1]["record"]["phase"], "CONFIRMING")

    def test_finalize_unconfirmed_observation(self):
        row, final = self.through_list()
        final = replace(final, confirmation=replace(final.confirmation, observation=None))
        self.assertIsNone(self.store.finalize_before(row, final, 200))
        self.hold()

    def test_actual_controller_live_synthetic_termination_not_admission(self):
        port = FakeSlotPort(self.store, self.clock)
        ctrl = Controller(self.clock, port, self.store, self.store)
        self.assertIs(ctrl.start(CONFIG, Budget(100, 20, 10)), Phase.RUNNING)
        self.assertIs(ctrl.stop(), Phase.TERMINATED)
        self.assertEqual(port.calls, [Operation.START, Operation.STOP, Operation.LIST])
        result = ctrl.synthetic_evidence({}, b"", {})
        self.assertEqual(result["verdict"], "HOLD")
        self.assertEqual(result["native_admission"], "NO_NATIVE_ADMISSION")
        self.assertEqual(result["physical_boundary"], "HOLD_EXTERNAL_BOUNDARY")
        self.assertIsNone(self.events()[-1][1]["record"]["completion"])

    def test_r1_confirmation_upper_bound_sampled_after_readback(self):
        row, final = self.through_list()
        def install_readback_delay():
            def delay():
                self.clock.ms = 110
                self.anchor.on_verify = None
            self.anchor.on_verify = delay
        self.anchor.on_advance = install_readback_delay
        receipt = self.store.finalize_before(row, final, 200)
        self.assertIsInstance(receipt, FinalizationReceipt)
        self.assertEqual(receipt.proof.confirmed_ms, 110)
        self.assertTrue(self.store.verify_completion(receipt))

    def test_r1_late_before_commit_no_qualified_snapshot(self):
        row, final = self.through_list()
        self.anchor.on_advance = lambda: setattr(self.clock, "ms", 200)
        self.assertIsNone(self.store.finalize_before(row, final, 200))
        self.assertEqual(self.events()[-1][1]["record"]["phase"], "CONFIRMING")
        self.hold()

    def test_r1_witness_replay_latches_hold(self):
        row, final = self.through_list()
        receipt = self.store.finalize_before(row, final, 200)
        self.assertTrue(self.store.verify_completion(receipt))
        self.assertFalse(self.store.verify_completion(receipt))
        self.hold()

    def test_r1_copied_receipt_refuses(self):
        row, final = self.through_list()
        receipt = self.store.finalize_before(row, final, 200)
        self.assertFalse(self.store.verify_completion(replace(receipt)))
        self.hold()

    def test_r1_head_invalidated_after_readback(self):
        row, final = self.through_list()
        receipt = self.store.finalize_before(row, final, 200)
        self.anchor.head = Head(self.anchor.head.sequence, "0"*64)
        self.assertFalse(self.store.verify_completion(receipt))
        self.hold()

    def test_r1_fence_revoked_after_readback(self):
        row, final = self.through_list()
        receipt = self.store.finalize_before(row, final, 200)
        self.anchor.invalidate(STORE)
        self.assertFalse(self.store.verify_completion(receipt))
        self.hold()

    def test_r1_anchor_unavailable_at_consumption(self):
        row, final = self.through_list()
        receipt = self.store.finalize_before(row, final, 200)
        self.anchor.available = False
        self.assertFalse(self.store.verify_completion(receipt))
        self.hold()

    def test_r1_late_consumption(self):
        row, final = self.through_list()
        receipt = self.store.finalize_before(row, final, 200)
        self.clock.ms = 200
        self.assertFalse(self.store.verify_completion(receipt))
        self.hold()

    def test_r1_lost_witness_controller_holds(self):
        port = FakeSlotPort(self.store, self.clock)
        ctrl = Controller(self.clock, port, self.store, self.store)
        self.assertIs(ctrl.start(CONFIG, Budget(100, 20, 10)), Phase.RUNNING)
        finalize = self.store.finalize_before
        def lose(*args):
            finalize(*args)
            return None
        self.store.finalize_before = lose
        self.assertIs(ctrl.stop(), Phase.HOLD)
        self.hold()

    def test_r1_restart_cannot_reconstruct_witness(self):
        row, final = self.through_list()
        receipt = self.store.finalize_before(row, final, 200)
        recovered = Store.reopen(self.path, STORE, self.anchor, self.clock)
        self.assertFalse(recovered.verify_completion(receipt))
        self.assertFalse(self.store.verify_completion(receipt))
        self.hold()

    def test_f01_future_arm_on_direct_port(self):
        fence = self.store.claim(INSTANCE)
        row = self.store.read()
        arm = replace(row, phase=Phase.ARMED, revision=1, fence=fence, config=CONFIG,
                      armed_ms=101, work_until_ms=170, stop_until_ms=190, deadline_ms=200)
        self.assertFalse(self.store.compare_and_append(row, arm))
        self.hold()

    def test_f01_future_start_finish_on_direct_port(self):
        fence, armed = self.arm()
        self.assertTrue(self.store.reserve_operation(fence, Operation.START, 170))
        running = replace(armed, phase=Phase.RUNNING, revision=2, start_dispatch_ms=100,
                          start=CommandEvidence(Operation.START, INSTANCE, 101, True))
        self.assertFalse(self.store.compare_and_append(armed, running))
        self.hold()

    def test_f01_future_start_dispatch_on_direct_port(self):
        fence, armed = self.arm()
        self.assertTrue(self.store.reserve_operation(fence, Operation.START, 170))
        running = replace(armed, phase=Phase.RUNNING, revision=2, start_dispatch_ms=101,
                          start=CommandEvidence(Operation.START, INSTANCE, 101, True))
        self.assertFalse(self.store.compare_and_append(armed, running))
        self.hold()

    def test_f01_future_stop_dispatch_and_finish_on_direct_port(self):
        fence, armed = self.arm()
        self.assertTrue(self.store.reserve_operation(fence, Operation.START, 170))
        self.clock.ms = 101
        running = replace(armed, phase=Phase.RUNNING, revision=2, start_dispatch_ms=100,
                          start=CommandEvidence(Operation.START, INSTANCE, 101, True))
        self.assertTrue(self.store.compare_and_append(armed, running))
        stopping = replace(running, phase=Phase.STOPPING, revision=3, reason="stop_requested")
        self.assertTrue(self.store.compare_and_append(running, stopping))
        self.assertTrue(self.store.reserve_operation(fence, Operation.STOP, 190))
        confirming = replace(stopping, phase=Phase.CONFIRMING, revision=4, stop_dispatch_ms=102,
                             stop=CommandEvidence(Operation.STOP, INSTANCE, 102, True))
        self.assertFalse(self.store.compare_and_append(stopping, confirming))
        self.hold()

    def test_f01_future_list_finish_at_finalization(self):
        row, final = self.through_list()
        final = replace(final, confirmation=replace(final.confirmation,
                        command=replace(final.confirmation.command, finished_ms=104)))
        self.assertIsNone(self.store.finalize_before(row, final, 200))
        self.hold()

    def test_f01_future_observation_at_finalization(self):
        row, final = self.through_list()
        final = replace(final, confirmation=replace(final.confirmation,
                        command=replace(final.confirmation.command, finished_ms=104),
                        observation=replace(final.confirmation.observation, observed_ms=104)))
        self.assertIsNone(self.store.finalize_before(row, final, 200))
        self.hold()


if __name__ == "__main__":
    unittest.main()
