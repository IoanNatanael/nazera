"""Portable mocked tests for NZ-069; no POSIX runtime is started."""
from dataclasses import replace
import copy
import hashlib
import os
import pickle
import threading
import struct
from types import SimpleNamespace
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

    def fstat(self, fd):
        return SimpleNamespace(st_dev=1, st_ino=fd, st_size=len(self.memory[fd]))

    def close(self, fd):
        self.closed.append(fd)


def small_fixture():
    source_specs = [row for row in diagnostic.PROFILE if row.kind == "PY_SOURCE"][:2]
    payloads = (b"fixture = 1\n", b"fixture = 2\n")
    specs = tuple(replace(row, size=len(data), sha256=hashlib.sha256(data).hexdigest())
                  for row, data in zip(source_specs, payloads))
    rows = tuple(staging.AuthorizedBytes(spec, data) for spec, data in zip(specs, payloads))
    return specs, rows


def full_fixture():
    rows = []
    for index, spec in enumerate(diagnostic.PROFILE):
        if spec.kind == "PY_SOURCE":
            data = f"fixture = {index}\n".encode()
        else:
            header = bytearray(64)
            header[:7] = b"\x7fELF\x02\x01\x01"
            struct.pack_into("<HHI", header, 16, 3, 62, 1)
            data = bytes(header) + bytes([index])
        rows.append(staging.AuthorizedBytes(replace(spec, size=len(data),
                            sha256=hashlib.sha256(data).hexdigest()), data))
    return tuple(rows)


class MockTrustedPort(staging.TrustedStagingPort):
    def __init__(self, action=None):
        super().__init__()
        self.action = action
        self.calls = 0

    def _accept_profile(self):
        self.calls += 1
        if self.action is not None:
            return self.action()
        return staging.TransferStatus.ACCEPTED_DIAGNOSTIC_ONLY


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
                 patch.object(staging.os, "fstat", fake.fstat),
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

    def test_transfer_exact_profile_one_shot(self):
        rows = full_fixture()
        fake = MemfdFixture()
        report, owner = self.run_with_fake(rows, fake)
        self.assertEqual(report.status, staging.STAGED)
        port = MockTrustedPort()
        result = owner.transfer(port)
        self.assertIs(result.status, staging.TransferStatus.ACCEPTED_DIAGNOSTIC_ONLY)
        self.assertEqual(result.cleanup, "RECIPIENT_OWNS")
        self.assertEqual([(b.fd, b.profile, b.target) for b in port._bindings],
                         [(20+i, row.profile_object, row.profile_object.path) for i, row in enumerate(rows)])
        self.assertEqual(owner._bindings, [])
        self.assertFalse(owner.close())
        self.assertIs(owner.transfer(port).status, staging.TransferStatus.HOLD)
        self.assertIs(owner.transfer(MockTrustedPort()).status, staging.TransferStatus.HOLD)
        self.assertEqual(port.calls, 1)
        self.assertEqual(fake.closed, [])
        for reproduce in (copy.copy, copy.deepcopy, pickle.dumps):
            with self.assertRaises(TypeError):
                reproduce(port)
        self.assertTrue(port.close())
        self.assertTrue(port.close())
        self.assertEqual(fake.closed, list(range(20, 33)))

    def test_transfer_mismatch_never_exposes_batch(self):
        rows = full_fixture()
        for fault in ("target", "hash", "seal", "size", "identity", "profile"):
            with self.subTest(fault=fault):
                fake = MemfdFixture()
                report, owner = self.run_with_fake(rows, fake)
                self.assertEqual(report.status, staging.STAGED)
                if fault == "target":
                    owner._bindings[0] = replace(owner._bindings[0], target="/wrong")
                elif fault == "hash":
                    fake.memory[20][0] ^= 1
                elif fault == "seal":
                    fake.fcntl.seals[20] = 0
                elif fault == "size":
                    fake.memory[20].append(0)
                elif fault == "identity":
                    owner._bindings[0] = replace(owner._bindings[0], identity=(1, 999))
                else:
                    owner._bindings[0] = replace(owner._bindings[0], profile=rows[1].profile_object)
                port = MockTrustedPort()
                result = owner.transfer(port)
                self.assertIs(result.status, staging.TransferStatus.HOLD)
                self.assertEqual(port.calls, 0)
                self.assertEqual(port._bindings, [])
                self.assertEqual(fake.closed, list(range(21 if fault == "identity" else 20, 33)))
                self.assertEqual(owner.close(), fault != "identity")
                self.assertIs(owner.transfer(port).status, staging.TransferStatus.HOLD)

    def test_recipient_failure_and_uncertainty_are_terminal(self):
        rows = full_fixture()
        def fail():
            raise OSError("synthetic recipient uncertain")
        for action in (lambda: staging.TransferStatus.HOLD, lambda: True, fail):
            with self.subTest(action=action):
                fake = MemfdFixture()
                _, owner = self.run_with_fake(rows, fake)
                port = MockTrustedPort(action)
                result = owner.transfer(port)
                self.assertIs(result.status, staging.TransferStatus.HOLD)
                self.assertEqual(result.cleanup, "CLOSED_CLEAN")
                self.assertEqual(port.calls, 1)
                self.assertFalse(owner.close())
                self.assertTrue(port.close())
                self.assertEqual(fake.closed, list(range(20, 33)))
                self.assertIs(owner.transfer(port).status, staging.TransferStatus.HOLD)

    def test_recipient_uncertain_cleanup_sticky(self):
        rows = full_fixture()
        fake = MemfdFixture()
        _, owner = self.run_with_fake(rows, fake)
        port = MockTrustedPort(lambda: staging.TransferStatus.HOLD)
        attempts = []
        def close(fd):
            attempts.append(fd)
            if fd == 20:
                raise OSError("uncertain cleanup")
        with patch.object(staging.os, "close", side_effect=close):
            result = owner.transfer(port)
            self.assertIs(result.status, staging.TransferStatus.HOLD)
            self.assertEqual(result.cleanup, "CLOSED_UNCERTAIN")
            self.assertFalse(port.close())
            self.assertFalse(owner.close())
            self.assertIs(owner.transfer(port).status, staging.TransferStatus.HOLD)
            self.assertEqual(attempts, list(range(20, 33)))

    def test_closed_or_untyped_recipient_and_closed_source_refused(self):
        rows = full_fixture()
        for target in (object(), MockTrustedPort()):
            fake = MemfdFixture()
            _, owner = self.run_with_fake(rows, fake)
            if isinstance(target, MockTrustedPort):
                self.assertTrue(target.close())
            self.assertIs(owner.transfer(target).status, staging.TransferStatus.HOLD)
            self.assertEqual(fake.closed, list(range(20, 33)))
            self.assertIs(owner.transfer(MockTrustedPort()).status, staging.TransferStatus.HOLD)
        fake = MemfdFixture()
        _, owner = self.run_with_fake(rows, fake)
        self.assertTrue(owner.close())
        self.assertIs(owner.transfer(MockTrustedPort()).status, staging.TransferStatus.HOLD)
        self.assertEqual(fake.closed, list(range(20, 33)))

    def test_close_wins_concurrent_transfer(self):
        rows = full_fixture()
        fake = MemfdFixture()
        entered, release, waiting = threading.Event(), threading.Event(), threading.Event()
        class ObservedLock:
            def __init__(self):
                self.lock = threading.RLock()
            def __enter__(self):
                if threading.current_thread().name == "transfer":
                    waiting.set()
                self.lock.acquire()
                return self
            def __exit__(self, *exc):
                self.lock.release()
        with patch.object(staging, "Lock", ObservedLock):
            _, owner = self.run_with_fake(rows, fake)
        port = MockTrustedPort()
        results = {}
        def close(fd):
            fake.close(fd)
            if fd == 20:
                entered.set()
                if not release.wait(5):
                    raise AssertionError("fixture timeout")
        closer = threading.Thread(target=lambda: results.update(close=owner.close()))
        transfer = threading.Thread(name="transfer", target=lambda: results.update(transfer=owner.transfer(port)))
        with patch.object(staging.os, "close", side_effect=close):
            closer.start()
            try:
                self.assertTrue(entered.wait(5))
                transfer.start()
                self.assertTrue(waiting.wait(5))
                self.assertEqual(results, {})
                self.assertEqual(port.calls, 0)
            finally:
                release.set()
                for thread in (closer, transfer):
                    if thread.ident is not None:
                        thread.join(5)
        self.assertFalse(any(thread.is_alive() for thread in (closer, transfer)))
        self.assertTrue(results["close"])
        self.assertIs(results["transfer"].status, staging.TransferStatus.HOLD)
        self.assertEqual(port.calls, 0)
        self.assertEqual(fake.closed, list(range(20, 33)))

    def test_recipient_interruption_cleans_without_replay(self):
        rows = full_fixture()
        fake = MemfdFixture()
        _, owner = self.run_with_fake(rows, fake)
        def interrupt():
            raise KeyboardInterrupt
        port = MockTrustedPort(interrupt)
        with self.assertRaises(KeyboardInterrupt):
            owner.transfer(port)
        self.assertFalse(owner.close())
        self.assertTrue(port.close())
        self.assertEqual(fake.closed, list(range(20, 33)))
        self.assertIs(owner.transfer(port).status, staging.TransferStatus.HOLD)

    def test_concurrent_transfer_close_and_replay_serialized(self):
        rows = full_fixture()
        fake = MemfdFixture()
        entered, release = threading.Event(), threading.Event()
        waiting = {name: threading.Event() for name in ("close", "replay")}
        class ObservedLock:
            def __init__(self):
                self.lock = threading.RLock()
            def __enter__(self):
                event = waiting.get(threading.current_thread().name)
                if event is not None:
                    event.set()
                self.lock.acquire()
                return self
            def __exit__(self, *exc):
                self.lock.release()
        with patch.object(staging, "Lock", ObservedLock):
            _, owner = self.run_with_fake(rows, fake)
        def accept():
            entered.set()
            if not release.wait(5):
                raise AssertionError("fixture timeout")
            return staging.TransferStatus.ACCEPTED_DIAGNOSTIC_ONLY
        port = MockTrustedPort(accept)
        results = {}
        transfer = threading.Thread(target=lambda: results.update(transfer=owner.transfer(port)))
        closer = threading.Thread(name="close", target=lambda: results.update(close=owner.close()))
        replay = threading.Thread(name="replay", target=lambda: results.update(replay=owner.transfer(MockTrustedPort())))
        transfer.start()
        try:
            self.assertTrue(entered.wait(5))
            closer.start()
            replay.start()
            self.assertTrue(all(event.wait(5) for event in waiting.values()))
            self.assertEqual(results, {})
            self.assertEqual(fake.closed, [])
        finally:
            release.set()
            for thread in (transfer, closer, replay):
                if thread.ident is not None:
                    thread.join(5)
        self.assertFalse(any(thread.is_alive() for thread in (transfer, closer, replay)))
        self.assertIs(results["transfer"].status, staging.TransferStatus.ACCEPTED_DIAGNOSTIC_ONLY)
        self.assertFalse(results["close"])
        self.assertIs(results["replay"].status, staging.TransferStatus.HOLD)
        self.assertTrue(port.close())
        self.assertEqual(fake.closed, list(range(20, 33)))


if __name__ == "__main__":
    unittest.main()
