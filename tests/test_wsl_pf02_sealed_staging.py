"""Portable mocked tests for NZ-069; no POSIX runtime is started."""
from dataclasses import replace
import hashlib
import os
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
