"""Portable mocked tests for NZ-069; no POSIX runtime is started."""
from dataclasses import replace
import copy
import hashlib
import os
import pickle
import threading
import unittest
from unittest.mock import patch

from tools import wsl_pf02_diagnostic as diagnostic
from tools import wsl_pf02_sealed_staging as staging


class FakeFcntl:
    F_ADD_SEALS = 1
    F_GET_SEALS = 2
    F_GETFD = 3
    FD_CLOEXEC = 1
    F_SEAL_SEAL = 1
    F_SEAL_SHRINK = 2
    F_SEAL_GROW = 4
    F_SEAL_WRITE = 8

    def __init__(self, mode="ok"):
        self.mode = mode
        self.seals = {}

    def fcntl(self, fd, command, argument=None):
        if command == self.F_GETFD:
            return 0 if self.mode == "no_cloexec" else self.FD_CLOEXEC
        if command == self.F_ADD_SEALS:
            self.seals[fd] = argument
            return 0
        if command == self.F_GET_SEALS:
            result = self.seals.get(fd, 0)
            return result & ~self.F_SEAL_WRITE if self.mode == "missing_seal" else result
        raise AssertionError("unexpected fcntl command")


class MemfdFixture:
    def __init__(self, fcntl_mode="ok", fail_create_at=None):
        self.memory = {}
        self.closed = []
        self.next_fd = 20
        self.create_count = 0
        self.fail_create_at = fail_create_at
        self.fcntl = FakeFcntl(fcntl_mode)

    def create(self, name, flags):
        self.create_count += 1
        if self.create_count == self.fail_create_at:
            raise OSError("synthetic create error")
        fd = self.next_fd
        self.next_fd += 1
        self.memory[fd] = bytearray()
        return fd

    def pwrite(self, fd, data, offset):
        if offset != len(self.memory[fd]):
            raise OSError("unexpected offset")
        self.memory[fd].extend(data)
        return len(data)

    def pread(self, fd, count, offset):
        data = bytes(self.memory[fd])
        return data[offset:offset + count]

    def close(self, fd):
        self.closed.append(fd)


def small_fixture():
    source_specs = [row for row in diagnostic.PROFILE if row.kind == "PY_SOURCE"][:2]
    payloads = (b"fixture = 1\n", b"fixture = 2\n")
    specs = tuple(replace(row, size=len(data), sha256=hashlib.sha256(data).hexdigest())
                  for row, data in zip(source_specs, payloads))
    rows = tuple(staging.AuthorizedBytes(spec, data) for spec, data in zip(specs, payloads))
    return specs, rows


class SealedStagingTests(unittest.TestCase):
    def run_with_fake(self, rows, fake, expected_profile=None, **patches):
        profile = tuple(row.profile_object for row in rows) if expected_profile is None else expected_profile
        stack = [patch.object(diagnostic, "PROFILE", profile),
                 patch.object(staging.os, "name", "posix"),
                 patch.object(staging.os, "MFD_CLOEXEC", 1, create=True),
                 patch.object(staging.os, "MFD_ALLOW_SEALING", 2, create=True),
                 patch.object(staging.os, "memfd_create", fake.create, create=True),
                 patch.object(staging.os, "pwrite", fake.pwrite, create=True),
                 patch.object(staging.os, "pread", fake.pread, create=True),
                 patch.object(staging.os, "close", fake.close),
                 patch.object(staging, "_fcntl_module", return_value=fake.fcntl)]
        stack.extend(patch.object(staging.os, name, value) for name, value in patches.items())
        for item in stack:
            item.start()
        self.addCleanup(lambda: [item.stop() for item in reversed(stack)])
        return staging.stage_authorized_bytes(rows)

    def test_synthetic_complete_fixture_seals_and_returns_private_owner(self):
        _, rows = small_fixture()
        fake = MemfdFixture()
        report, owner = self.run_with_fake(rows, fake)
        self.assertEqual(report.status, staging.STAGED)
        self.assertEqual(report.object_count, 2)
        self.assertEqual(report.total_bytes, sum(map(len, (row.data for row in rows))))
        self.assertIsNotNone(owner)
        self.assertFalse(hasattr(owner, "fds"))
        self.assertEqual(set(fake.fcntl.seals.values()), {15})
        self.assertTrue(owner.close())
        self.assertEqual(fake.closed, [20, 21])
        self.assertEqual(report.native_admission, "NO_NATIVE_ADMISSION")
        self.assertEqual(report.proof_authority, "HOLD")

    def test_hash_mismatch_fails_before_memfd_creation(self):
        specs, rows = small_fixture()
        bad = (replace(rows[0], profile_object=replace(specs[0], sha256="0" * 64)), rows[1])
        fake = MemfdFixture()
        report, owner = self.run_with_fake(bad, fake)
        self.assertEqual(report.status, staging.HOLD)
        self.assertIsNone(owner)
        self.assertEqual(fake.create_count, 0)

    def test_missing_object_extra_object_and_duplicate_rejected(self):
        _, rows = small_fixture()
        fake = MemfdFixture()
        for supplied in (rows[:1], rows + (rows[0],), (rows[0], rows[0])):
            report, owner = self.run_with_fake(supplied, fake, expected_profile=tuple(r.profile_object for r in rows))
            self.assertEqual(report.status, staging.HOLD)
            self.assertIsNone(owner)
        self.assertEqual(fake.create_count, 0)

    def test_missing_seal_holds_and_closes_partial_descriptor(self):
        _, rows = small_fixture()
        fake = MemfdFixture("missing_seal")
        report, owner = self.run_with_fake(rows, fake)
        self.assertEqual(report.status, staging.HOLD)
        self.assertIsNone(owner)
        self.assertEqual(fake.closed, [20])

    def test_missing_close_on_exec_holds_and_closes_descriptor(self):
        _, rows = small_fixture()
        fake = MemfdFixture("no_cloexec")
        report, owner = self.run_with_fake(rows, fake)
        self.assertEqual(report.status, staging.HOLD)
        self.assertIsNone(owner)
        self.assertEqual(fake.closed, [20])

    def test_uncertain_readback_holds_and_closes_partial_descriptor(self):
        _, rows = small_fixture()
        fake = MemfdFixture()
        def uncertain(fd, count, offset):
            return b"?" * min(count, len(fake.memory[fd]) - offset) if offset < len(fake.memory[fd]) else b""
        report, owner = self.run_with_fake(rows, fake, pread=uncertain)
        self.assertEqual(report.status, staging.HOLD)
        self.assertIsNone(owner)
        self.assertEqual(fake.closed, [20])

    def test_second_create_error_closes_all_partial_descriptors(self):
        _, rows = small_fixture()
        fake = MemfdFixture(fail_create_at=2)
        report, owner = self.run_with_fake(rows, fake)
        self.assertEqual(report.status, staging.HOLD)
        self.assertIsNone(owner)
        self.assertEqual(fake.closed, [20])

    def test_owner_cleanup_failure_is_reported(self):
        _, rows = small_fixture()
        fake = MemfdFixture()
        report, owner = self.run_with_fake(rows, fake)
        self.assertEqual(report.status, staging.STAGED)
        with patch.object(staging.os, "close", side_effect=OSError("close uncertain")):
            self.assertFalse(owner.close())

    def test_owner_close_uncertain_is_sticky_and_never_retried(self):
        _, rows = small_fixture()
        fake = MemfdFixture()
        report, owner = self.run_with_fake(rows, fake)
        self.assertEqual(report.status, staging.STAGED)
        attempts = []
        def close(fd):
            attempts.append(fd)
            if fd == 20:
                raise OSError("synthetic close uncertain")
        with patch.object(staging.os, "close", side_effect=close):
            self.assertFalse(owner.close())
            self.assertFalse(owner.close())
            self.assertEqual(attempts, [20, 21])
            with self.assertRaisesRegex(RuntimeError, "staging_owner_closed"):
                owner.__enter__()
            with self.assertRaisesRegex(OSError, "staging_cleanup_uncertain"):
                owner.__exit__(None, None, None)
            self.assertEqual(attempts, [20, 21])

    def test_owner_copy_deepcopy_pickle_refused_without_effect(self):
        _, rows = small_fixture()
        fake = MemfdFixture()
        report, owner = self.run_with_fake(rows, fake)
        self.assertEqual(report.status, staging.STAGED)
        for reproduce in (copy.copy, copy.deepcopy,
                          lambda obj: pickle.dumps(obj, protocol=0),
                          lambda obj: pickle.dumps(obj, protocol=pickle.HIGHEST_PROTOCOL)):
            with self.subTest(reproduce=reproduce):
                with self.assertRaises(TypeError):
                    reproduce(owner)
                self.assertEqual(fake.closed, [])
        self.assertTrue(owner.close())
        self.assertTrue(owner.close())
        self.assertEqual(fake.closed, [20, 21])

    def test_context_manager_cleanup_failure_sticky(self):
        _, rows = small_fixture()
        fake = MemfdFixture()
        report, owner = self.run_with_fake(rows, fake)
        self.assertEqual(report.status, staging.STAGED)
        with patch.object(staging.os, "close", side_effect=OSError("uncertain")) as close:
            with self.assertRaisesRegex(OSError, "staging_cleanup_uncertain"):
                with owner as entered:
                    self.assertIs(entered, owner)
            self.assertFalse(owner.close())
            self.assertEqual([call.args[0] for call in close.call_args_list], [20, 21])

    def test_owner_interrupted_cleanup_latches_uncertainty(self):
        _, rows = small_fixture()
        fake = MemfdFixture()
        report, owner = self.run_with_fake(rows, fake)
        self.assertEqual(report.status, staging.STAGED)
        with patch.object(staging.os, "close", side_effect=KeyboardInterrupt) as close:
            with self.assertRaises(KeyboardInterrupt):
                owner.close()
            self.assertFalse(owner.close())
            close.assert_called_once_with(20)

    def test_owner_concurrent_close_clean_and_uncertain(self):
        _, rows = small_fixture()
        for uncertain in (False, True):
            with self.subTest(uncertain=uncertain):
                # Observe second entry to the lock while the first caller is
                # blocked in fake close. No timing/sleep-based race oracle.
                second_waiting = threading.Event()
                in_close = threading.Event()
                release = threading.Event()
                second_done = threading.Event()
                results = {}
                errors = []
                attempts = []

                class ObservedLock:
                    def __init__(self):
                        self.lock = threading.Lock()
                    def __enter__(self):
                        if threading.current_thread().name == "nz077-second":
                            second_waiting.set()
                        self.lock.acquire()
                        return self
                    def __exit__(self, *exc):
                        self.lock.release()

                fake = MemfdFixture()
                with patch.object(staging, "Lock", ObservedLock):
                    report, owner = self.run_with_fake(rows, fake)
                self.assertEqual(report.status, staging.STAGED)

                def close(fd):
                    attempts.append(fd)
                    if fd == 20:
                        in_close.set()
                        if not release.wait(5):
                            raise AssertionError("fixture release timeout")
                        if uncertain:
                            raise OSError("synthetic uncertain close")

                def caller(label):
                    try:
                        results[label] = owner.close()
                    except BaseException as exc:
                        errors.append(exc)
                    finally:
                        if label == "second":
                            second_done.set()

                first = threading.Thread(target=caller, args=("first",), name="nz077-first")
                second = threading.Thread(target=caller, args=("second",), name="nz077-second")
                with patch.object(staging.os, "close", side_effect=close):
                    first.start()
                    try:
                        self.assertTrue(in_close.wait(5))
                        second.start()
                        self.assertTrue(second_waiting.wait(5))
                        self.assertFalse(second_done.is_set())
                        self.assertEqual(attempts, [20])
                    finally:
                        release.set()
                        first.join(5)
                        if second.ident is not None:
                            second.join(5)
                    self.assertFalse(first.is_alive())
                    self.assertFalse(second.is_alive())
                    self.assertEqual(errors, [])
                    self.assertEqual(results, {"first": not uncertain, "second": not uncertain})
                    self.assertEqual(attempts, [20, 21])
                    self.assertEqual(owner.close(), not uncertain)
                    self.assertEqual(attempts, [20, 21])

    def test_unsupported_windows_or_missing_api_has_no_positive_path(self):
        _, rows = small_fixture()
        fake = MemfdFixture()
        with patch.object(diagnostic, "PROFILE", tuple(row.profile_object for row in rows)), \
             patch.object(staging.os, "name", "nt"), \
             patch.object(staging, "_fcntl_module", return_value=fake.fcntl):
            report, owner = staging.stage_authorized_bytes(rows)
        self.assertEqual(report.status, staging.HOLD)
        self.assertIsNone(owner)
        self.assertEqual(fake.create_count, 0)

    def test_per_object_and_aggregate_budgets_reject_before_creation(self):
        entries = [row for row in diagnostic.PROFILE if row.kind == "PY_SOURCE"][:3]
        data = b"x" * staging.MAX_OBJECT_BYTES
        specs = tuple(replace(row, size=len(data), sha256=hashlib.sha256(data).hexdigest()) for row in entries)
        rows = tuple(staging.AuthorizedBytes(spec, data) for spec in specs)
        fake = MemfdFixture()
        report, owner = self.run_with_fake(rows, fake)
        self.assertEqual(report.status, staging.HOLD)
        self.assertIsNone(owner)
        self.assertEqual(fake.create_count, 0)


if __name__ == "__main__":
    unittest.main()
