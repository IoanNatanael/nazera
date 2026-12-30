"""Deterministic cooperative presentation delivery-fence tests."""
from dataclasses import replace
import os
from pathlib import Path
import tempfile
import threading
import unittest
from unittest.mock import patch

import project_archive_shelf as shelf
from tools.operator_rehearsal import archive_review as review
from tools.operator_rehearsal import archive_presentation as presentation
import test_detached_archive_review as fixtures


class PresentationTests(unittest.TestCase):
    def setUp(self):
        # Reuse the independently pinned synthetic archive fixture,
        # but NOT ReviewTests.local(): its directory name is fixed.
        fixture = fixtures.ReviewTests()
        fixture.setUp()

        parent = Path(os.environ["TMPDIR"]).parent

        staging = tempfile.TemporaryDirectory(
            prefix="nz576-nz594-presentation-",
            dir=parent,
        )
        self.addCleanup(staging.cleanup)

        # Cleanup order is LIFO: close fixture descriptors first,
        # then remove this test's private directory.
        self.addCleanup(fixture.doCleanups)

        self.root = Path(staging.name)

        oracle = Path(
            os.environ["NZ576_ORACLE_" + fixture.case]
        )
        original = oracle.read_bytes()

        self.assertEqual(
            (len(original), shelf.sha(original)),
            (fixture.pin.size, fixture.pin.digest),
        )

        leaf = self.root / shelf.FILE
        leaf.write_bytes(original)
        leaf.chmod(0o400)

        self.owner, self.permit = fixture.bind(self.root)

        self.gate = presentation.ArchivePresentation(
            self.owner, self.permit
        )

    def assert_empty(self, result):
        self.assertIsNone(result.view)
        self.assertIsNone(result.member)
        self.assertFalse(hasattr(result, "body"))
        self.assertIs(result.operational_authority, False)

    def opened(self):
        result = self.gate.command("OPEN")
        self.assertEqual(
            result.state, "HISTORICAL_SYNTHETIC_RESULT_ONLY"
        )
        self.assertIs(type(result.view), review.HistoricalView)
        return result

    def delayed(self, action, op="OPEN", name=None):
        """Hold actual successful reply after controller return."""
        ready = threading.Event()
        release = threading.Event()
        actual = review.ArchiveReview.command
        results = []
        observed = []
        errors = []

        def intercept(controller, operation, member=None):
            reply = actual(controller, operation, member)

            if operation == op:
                observed.append(reply.state)
                ready.set()

                if not release.wait(5):
                    raise AssertionError("delivery barrier timeout")

            return reply

        def worker():
            try:
                results.append(self.gate.command(op, name))
            except BaseException as exc:
                errors.append(exc)

        with patch.object(
            review.ArchiveReview, "command", intercept
        ):
            thread = threading.Thread(target=worker)
            thread.start()

            try:
                self.assertTrue(ready.wait(5))
                self.assertEqual(
                    observed,
                    [
                        "MEMBER_READ_ONLY"
                        if op == "READ"
                        else "HISTORICAL_SYNTHETIC_RESULT_ONLY"
                    ],
                )
                self.assert_empty(self.gate.snapshot())
                action()

            finally:
                release.set()
                thread.join(5)

            self.assertFalse(thread.is_alive())
            self.assertEqual(errors, [])
            self.assertEqual(len(results), 1)
            self.assert_empty(results[0])

        self.assert_empty(self.gate.snapshot())

    def assert_currentness_refused_without_io(self):
        calls = self.owner.calls

        with (
            patch.object(os, "open") as opened,
            patch.object(os, "read") as read,
            patch.object(os, "stat") as stat,
            patch.object(os, "fstat") as fstat,
            patch.object(self.owner, "observe_read") as owner,
        ):
            result = self.gate.snapshot()

            self.assertEqual(result.state, "HOLD_ARCHIVE")
            self.assert_empty(result)

            opened.assert_not_called()
            read.assert_not_called()
            stat.assert_not_called()
            fstat.assert_not_called()
            owner.assert_not_called()

        self.assertEqual(self.owner.calls, calls)

        with patch.object(
            review.ArchiveReview, "command"
        ) as backend:
            self.assert_empty(self.gate.command("RESULT"))
            backend.assert_not_called()

    def test_initial_empty_and_actual_open(self):
        self.assertEqual(self.owner.calls, 0)
        self.assertEqual(self.gate.snapshot().state, "READY")
        self.assert_empty(self.gate.snapshot())

        result = self.opened()
        self.assertEqual(
            tuple(q.value for q in result.view.last),
            fixtures.EXPECTED_LAST["A"],
        )
        self.assertEqual(len(result.view.attachments), 4)

    def test_fresh_result(self):
        first = self.opened()
        calls = self.owner.calls

        second = self.gate.command("RESULT")

        self.assertEqual(first.view, second.view)
        self.assertIsNot(first.view, second.view)
        self.assertGreater(self.owner.calls, calls)

    def test_stop_after_actual_reply_before_delivery(self):
        def stop():
            calls = self.owner.calls

            with (
                patch.object(os, "open") as opened,
                patch.object(os, "read") as read,
                patch.object(os, "stat") as stat,
                patch.object(os, "fstat") as fstat,
                patch.object(
                    self.owner, "observe_read"
                ) as owner,
                patch.object(
                    review.ArchiveReview,
                    "_release_fence",
                ) as fence,
            ):
                result = self.gate.command("STOP")

                self.assertTrue(self.permit.latch.is_set())
                self.assertEqual(result.state, "STOP_REQUESTED")
                self.assert_empty(result)

                opened.assert_not_called()
                read.assert_not_called()
                stat.assert_not_called()
                fstat.assert_not_called()
                owner.assert_not_called()
                fence.assert_not_called()

            self.assertEqual(self.owner.calls, calls)

        self.delayed(stop)

        self.assertEqual(
            self.gate.snapshot().state, "STOP_REQUESTED"
        )

    def test_close_after_actual_reply_before_delivery(self):
        def close():
            result = self.gate.command("CLOSE")
            self.assertEqual(result.state, "CLOSED")
            self.assert_empty(result)

        self.delayed(close)
        self.assertEqual(self.gate.snapshot().state, "CLOSED")

    def test_expiry_after_actual_reply_before_delivery(self):
        def expire():
            with patch.object(
                shelf.time,
                "monotonic_ns",
                return_value=self.permit.expires_ns,
            ):
                self.assertEqual(
                    self.gate.snapshot().state, "HOLD_ARCHIVE"
                )

        self.delayed(expire)

        self.assertEqual(
            self.gate.snapshot().state, "HOLD_ARCHIVE"
        )

    def test_owner_drift_after_actual_reply(self):
        def drift():
            self.owner._approval = None
            self.assert_empty(self.gate.snapshot())

        self.delayed(drift)

    def test_permit_drift_after_actual_reply(self):
        def drift():
            self.owner._approval = replace(self.permit)
            self.assert_empty(self.gate.snapshot())

        self.delayed(drift)

    def test_unknown_lifecycle_loss_no_retry(self):
        self.delayed(self.gate.invalidate)
        calls = self.owner.calls

        with patch.object(
            review.ArchiveReview, "command"
        ) as backend:
            self.assert_empty(self.gate.command("OPEN"))
            self.assert_empty(self.gate.command("RESULT"))
            backend.assert_not_called()

        self.assertEqual(self.owner.calls, calls)

    def test_read_clears_previous_view(self):
        first = self.opened()
        name = first.view.attachments[0].name

        result = self.gate.command("READ", name)

        self.assertEqual(result.state, "MEMBER_READ_ONLY")
        self.assertIsNone(result.view)
        self.assertEqual(
            result.member, first.view.attachments[0]
        )
        self.assertFalse(hasattr(result, "body"))

        fresh = self.gate.command("RESULT")

        self.assertEqual(fresh.view, first.view)
        self.assertIsNot(fresh.view, first.view)
        self.assertIsNone(fresh.member)

    def test_late_read_after_stop(self):
        self.opened()

        self.delayed(
            lambda: self.gate.command("STOP"),
            op="READ",
            name="report.md",
        )

        self.assertEqual(
            self.gate.snapshot().state, "STOP_REQUESTED"
        )

    def test_overlapping_data_command_invalidates(self):
        def overlap():
            calls = self.owner.calls
            result = self.gate.command("OPEN")

            self.assertEqual(result.state, "HOLD_ARCHIVE")
            self.assertEqual(self.owner.calls, calls)

        self.delayed(overlap)

    def test_idle_expiry_at_explicit_boundary(self):
        self.opened()
        calls = self.owner.calls

        with patch.object(
            shelf.time,
            "monotonic_ns",
            return_value=self.permit.expires_ns,
        ):
            self.assert_empty(self.gate.snapshot())

        self.assertEqual(self.owner.calls, calls)

    def test_unknown_reply_loss(self):
        self.opened()
        actual = review.ArchiveReview.command

        def lost(controller, op, name=None):
            actual(controller, op, name)
            raise OSError("synthetic delivery loss")

        with patch.object(
            review.ArchiveReview, "command", lost
        ):
            self.assert_empty(self.gate.command("RESULT"))

        calls = self.owner.calls
        self.assert_empty(self.gate.command("RESULT"))
        self.assertEqual(self.owner.calls, calls)

    def test_stop_latch_before_backend_confirmation(self):
        self.opened()
        actual = review.ArchiveReview.command

        def checked(controller, op, name=None):
            self.assertEqual(op, "STOP")
            self.assertTrue(self.permit.latch.is_set())
            self.assert_empty(self.gate.snapshot())

            return actual(controller, op, name)

        with patch.object(
            review.ArchiveReview, "command", checked
        ):
            result = self.gate.command("STOP")
            self.assertEqual(result.state, "STOP_REQUESTED")

    def test_stop_confirmation_loss(self):
        self.opened()

        with patch.object(
            review.ArchiveReview,
            "command",
            side_effect=OSError("synthetic confirmation loss"),
        ):
            result = self.gate.command("STOP")

        self.assertTrue(self.permit.latch.is_set())
        self.assertEqual(result.state, "HOLD_ARCHIVE")
        self.assert_empty(result)

    def test_no_owner_permit_default_hold(self):
        gate = presentation.ArchivePresentation(None, None)

        self.assertEqual(gate.snapshot().state, "HOLD_ARCHIVE")
        self.assert_empty(gate.command("OPEN"))

    # NZ594: targeted additional delivery/currentness tests.

    def test_late_read_after_close(self):
        self.opened()

        def close():
            result = self.gate.command("CLOSE")
            self.assertEqual(result.state, "CLOSED")
            self.assert_empty(result)

        self.delayed(
            close,
            op="READ",
            name="report.md",
        )

        self.assertEqual(self.gate.snapshot().state, "CLOSED")

    def test_late_result_after_stop(self):
        self.opened()

        def stop():
            calls = self.owner.calls

            with (
                patch.object(os, "open") as opened,
                patch.object(os, "read") as read,
                patch.object(os, "stat") as stat,
                patch.object(os, "fstat") as fstat,
                patch.object(
                    self.owner, "observe_read"
                ) as owner,
                patch.object(
                    review.ArchiveReview,
                    "_release_fence",
                ) as fence,
            ):
                result = self.gate.command("STOP")

                self.assertEqual(result.state, "STOP_REQUESTED")
                self.assertTrue(self.permit.latch.is_set())
                self.assert_empty(result)

                opened.assert_not_called()
                read.assert_not_called()
                stat.assert_not_called()
                fstat.assert_not_called()
                owner.assert_not_called()
                fence.assert_not_called()

            self.assertEqual(self.owner.calls, calls)

        self.delayed(stop, op="RESULT")

        self.assertEqual(
            self.gate.snapshot().state, "STOP_REQUESTED"
        )

    def test_underlying_shelf_closed_at_boundary(self):
        self.opened()

        controller = self.gate._review

        # Actual existing shelf CLOSE, without controller CLOSE.
        self.assertEqual(
            controller._shelf.command("CLOSE"), "CLOSED"
        )
        self.assertFalse(controller._closed)
        self.assertTrue(controller._shelf._closed)

        self.assert_currentness_refused_without_io()

    def test_underlying_shelf_blocked_at_boundary(self):
        self.opened()

        controller = self.gate._review

        # Inject only the existing underlying failure state.
        # No fabricated successful reply or snapshot.
        controller._shelf._blocked = True

        self.assertFalse(controller._blocked)
        self.assertTrue(controller._shelf._blocked)

        self.assert_currentness_refused_without_io()

    def test_process_id_refusal_at_boundary(self):
        self.opened()

        with patch.object(
            shelf.os,
            "getpid",
            return_value=self.permit.pid + 1,
        ):
            self.assert_currentness_refused_without_io()

        # Returning to the original PID cannot reset the gate.
        self.assertEqual(
            self.gate.snapshot().state, "HOLD_ARCHIVE"
        )

    def test_expiry_upper_bound_refusal_at_boundary(self):
        self.opened()

        # Positive remaining time alone is insufficient:
        # the existing _expiry() also limits validity to 120 seconds.
        with patch.object(
            shelf.time,
            "monotonic_ns",
            return_value=(
                self.permit.expires_ns - 120_000_000_001
            ),
        ):
            self.assert_currentness_refused_without_io()

    def test_actual_release_fence_reused_at_boundary(self):
        self.opened()

        controller = self.gate._review
        calls = self.owner.calls

        with (
            patch.object(
                controller,
                "_release_fence",
                wraps=controller._release_fence,
            ) as fence,
            patch.object(os, "open") as opened,
            patch.object(os, "read") as read,
            patch.object(os, "stat") as stat,
            patch.object(os, "fstat") as fstat,
            patch.object(
                self.owner, "observe_read"
            ) as owner,
        ):
            result = self.gate.snapshot()

            self.assertEqual(
                result.state,
                "HISTORICAL_SYNTHETIC_RESULT_ONLY",
            )
            self.assertIs(type(result.view), review.HistoricalView)

            fence.assert_called_once_with()
            opened.assert_not_called()
            read.assert_not_called()
            stat.assert_not_called()
            fstat.assert_not_called()
            owner.assert_not_called()

        self.assertEqual(self.owner.calls, calls)


if __name__ == "__main__":
    unittest.main()
