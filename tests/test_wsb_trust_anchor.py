"""Temporary private directories only; no native host transport or effects."""
from concurrent.futures import ThreadPoolExecutor
import copy
from dataclasses import replace
import json
import os
from pathlib import Path
import pickle
import shutil
import tempfile
from types import SimpleNamespace
from threading import Barrier
import unittest
from unittest.mock import patch

from tools.wsb_host_authority import Head, Store
from tools.wsb_host_controller import Operation, Phase, RestrictedConfig
from tools.wsb_trust_anchor import LocalTrustAnchor, _read_exact, _write_exclusive

STORE = "12345678-1234-4234-8234-1234567890ab"
INSTANCE = "12345678-1234-4234-8234-1234567890ac"
OTHER = "12345678-1234-4234-8234-1234567890ad"
H0, H1, H2 = Head(0, "0"*64), Head(1, "1"*64), Head(2, "2"*64)


class AnchorTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.path = self.root / "anchor"
        self.anchor = LocalTrustAnchor.provision(self.path)
        self.assertFalse(self.anchor.held)

    def state(self):
        return json.loads((self.path / "state.json").read_bytes())

    def reserved(self):
        self.assertTrue(self.anchor.reserve(STORE, H0))
        self.assertTrue(self.anchor.verify(STORE, H0))

    def held(self):
        self.assertTrue(self.anchor.held)
        self.assertFalse(self.anchor.verify(STORE, H0))
        self.assertFalse(self.anchor.reserve(STORE, H0))
        self.assertFalse(self.anchor.advance(STORE, H0, H1))

    def test_explicit_provision_and_session_identity(self):
        self.assertIsNone(self.state()["store_id"])
        self.assertIsNotNone(self.state()["session_id"])
        self.reserved()
        self.assertEqual(self.state()["store_id"], STORE)
        self.assertEqual(self.state()["head"], {"sequence": 0, "digest": H0.digest})
        self.assertNotEqual(self.state()["session_id"], STORE)

    def test_constructor_not_authority(self):
        obj = LocalTrustAnchor(self.path)
        self.assertTrue(obj.held)
        self.assertFalse(obj.reserve(STORE, H0))

    def test_duplicate_provision_existing_path_refused_without_overwrite(self):
        old = (self.path / "state.json").read_bytes()
        duplicate = LocalTrustAnchor.provision(self.path)
        self.assertTrue(duplicate.held)
        self.assertFalse(duplicate.reserve(STORE, H0))
        self.assertEqual((self.path / "state.json").read_bytes(), old)

    def test_second_provision_at_sibling_path_refused_in_registered_root(self):
        other = self.root / "other"
        new = LocalTrustAnchor.provision(other)
        self.assertTrue(new.held)
        self.assertFalse(other.exists())
        self.reserved()

    def test_lost_global_guard_latches_and_root_cannot_be_reprovisioned(self):
        self.reserved()
        (self.root / ".wsb-anchor-owner").unlink()
        self.assertFalse(self.anchor.verify(STORE, H0))
        self.held()
        other = LocalTrustAnchor.provision(self.root / "other")
        self.assertTrue(other.held)

    def test_reserve_twice_latches(self):
        self.reserved()
        self.assertFalse(self.anchor.reserve(STORE, H0))
        self.held()
        self.assertTrue(self.anchor.hold_persisted)

    def test_reserve_other_store_latches_global(self):
        self.reserved()
        self.assertFalse(self.anchor.reserve(OTHER, H0))
        self.held()

    def test_reserve_nonzero_sequence_refuses(self):
        self.assertFalse(self.anchor.reserve(STORE, H1))
        self.held()

    def test_invalid_store_refuses(self):
        self.assertFalse(self.anchor.reserve("not-a-uuid", H0))
        self.held()

    def test_verify_before_reserve_refuses(self):
        self.assertFalse(self.anchor.verify(STORE, H0))
        self.held()

    def test_cas_advances_exact_head_and_persists(self):
        self.reserved()
        self.assertTrue(self.anchor.advance(STORE, H0, H1))
        self.assertTrue(self.anchor.verify(STORE, H1))
        self.assertTrue(self.anchor.advance(STORE, H1, H2))
        self.assertTrue(self.anchor.verify(STORE, H2))
        self.assertEqual(self.state()["head"], {"sequence": 2, "digest": H2.digest})

    def test_stale_cas_denies(self):
        self.reserved()
        self.assertTrue(self.anchor.advance(STORE, H0, H1))
        self.assertFalse(self.anchor.advance(STORE, H0, H1))
        self.held()

    def test_sequence_skip_denies(self):
        self.reserved()
        self.assertFalse(self.anchor.advance(STORE, H0, H2))
        self.held()

    def test_malformed_digest_denies(self):
        self.reserved()
        self.assertFalse(self.anchor.advance(STORE, H0, Head(1, "not-digest")))
        self.held()

    def test_repeated_digest_denies(self):
        self.reserved()
        self.assertFalse(self.anchor.advance(STORE, H0, Head(1, H0.digest)))
        self.held()

    def test_stale_verify_permanently_denies(self):
        self.reserved()
        self.assertTrue(self.anchor.advance(STORE, H0, H1))
        self.assertFalse(self.anchor.verify(STORE, H0))
        self.held()

    def test_wrong_store_verification_denies(self):
        self.reserved()
        self.assertFalse(self.anchor.verify(OTHER, H0))
        self.held()

    def test_invalidate_is_global_permanent(self):
        self.reserved()
        self.anchor.invalidate(OTHER)
        self.assertTrue(self.anchor.hold_persisted)
        self.assertEqual((self.path / "HOLD").read_bytes(), b"UNCERTAIN/HOLD\n")
        self.held()

    def test_removed_hold_does_not_restore_live_authority(self):
        self.reserved()
        self.anchor.invalidate(STORE)
        (self.path / "HOLD").unlink()
        self.held()
        recovered = LocalTrustAnchor.reopen(self.path)
        self.assertTrue(recovered.held)
        self.assertTrue(recovered.hold_persisted)

    def test_restart_after_reserve_only_hold(self):
        self.reserved()
        old = (self.path / "state.json").read_bytes()
        restarted = LocalTrustAnchor.reopen(self.path)
        self.assertTrue(restarted.held)
        self.assertTrue(restarted.hold_persisted)
        self.assertFalse(restarted.verify(STORE, H0))
        self.assertFalse(restarted.reserve(STORE, H0))
        self.assertEqual((self.path / "state.json").read_bytes(), old)
        self.assertFalse(self.anchor.verify(STORE, H0))
        self.held()

    def test_restart_from_pristine_state_never_ready(self):
        restarted = LocalTrustAnchor.reopen(self.path)
        self.assertTrue(restarted.held)
        self.assertFalse(restarted.reserve(STORE, H0))
        self.assertFalse(self.anchor.reserve(STORE, H0))

    def test_missing_directory_not_recreated(self):
        self.reserved()
        self.path.rename(self.root / "moved")
        self.assertFalse(self.anchor.verify(STORE, H0))
        self.held()
        self.assertFalse(self.anchor.hold_persisted)
        self.assertTrue(LocalTrustAnchor.reopen(self.path).held)
        self.assertFalse(self.path.exists())

    def test_missing_state_denies(self):
        self.reserved()
        (self.path / "state.json").unlink()
        self.assertFalse(self.anchor.verify(STORE, H0))
        self.held()
        self.assertFalse((self.path / "state.json").exists())

    def test_corrupt_state_denies(self):
        self.reserved()
        (self.path / "state.json").write_bytes(b"corrupt")
        self.assertFalse(self.anchor.verify(STORE, H0))
        self.held()

    def test_observable_rollback_denies_even_if_caller_uses_old_head(self):
        self.reserved()
        original = (self.path / "state.json").read_bytes()
        self.assertTrue(self.anchor.advance(STORE, H0, H1))
        (self.path / "state.json").write_bytes(original)
        self.assertFalse(self.anchor.verify(STORE, H0))
        self.held()

    def test_equal_bytes_replacement_detected(self):
        self.reserved()
        raw = (self.path / "state.json").read_bytes()
        replacement = self.path / "replacement"
        shutil.copy2(self.path / "state.json", replacement)
        self.assertEqual(replacement.read_bytes(), raw)
        replacement.replace(self.path / "state.json")
        self.assertFalse(self.anchor.verify(STORE, H0))
        self.held()

    def test_state_directory_copy_cannot_activate(self):
        self.reserved()
        copied = self.root / "copy"
        shutil.copytree(self.path, copied)
        self.assertFalse(LocalTrustAnchor.provision(copied).reserve(STORE, H0))
        self.assertFalse(LocalTrustAnchor.reopen(copied).verify(STORE, H0))
        self.assertTrue(self.anchor.verify(STORE, H0))

    def test_live_object_copy_pickle_refused(self):
        self.reserved()
        for attempt in (copy.copy, copy.deepcopy, pickle.dumps):
            with self.subTest(attempt=attempt.__name__):
                with self.assertRaises(TypeError):
                    attempt(self.anchor)
        self.assertTrue(self.anchor.verify(STORE, H0))

    def test_staged_crash_marker_refuses(self):
        self.reserved()
        (self.path / "state.next").write_bytes(b"abandoned")
        self.assertFalse(self.anchor.verify(STORE, H0))
        self.held()

    def test_write_fault_latches_and_preserves_no_positive_return(self):
        self.reserved()
        with patch("tools.wsb_trust_anchor._write_exclusive", side_effect=OSError("test I/O failure")):
            self.assertFalse(self.anchor.advance(STORE, H0, H1))
        self.held()
        self.assertFalse(self.anchor.hold_persisted)
        self.assertTrue(LocalTrustAnchor.reopen(self.path).held)

    def test_directory_sync_fault_after_replace_cannot_return_pass(self):
        self.reserved()
        with patch("tools.wsb_trust_anchor._sync_directory", side_effect=OSError("test fsync failure")):
            self.assertFalse(self.anchor.advance(STORE, H0, H1))
        self.held()
        self.assertFalse(self.anchor.hold_persisted)
        self.assertTrue(LocalTrustAnchor.reopen(self.path).held)

    def test_externally_created_hold_revokes_live(self):
        self.reserved()
        (self.path / "HOLD").write_bytes(b"external uncertainty")
        self.assertFalse(self.anchor.verify(STORE, H0))
        self.held()
        self.assertFalse(self.anchor.hold_persisted)

    def test_two_explicit_provisioners_same_root_at_most_one(self):
        fresh = self.root / "isolated"
        fresh.mkdir(mode=0o700)
        barrier = Barrier(2)
        def provision(name):
            barrier.wait(timeout=5)
            return LocalTrustAnchor.provision(fresh / name)
        with ThreadPoolExecutor(max_workers=2) as pool:
            candidates = list(pool.map(provision, ["a", "b"]))
        self.assertEqual(sum(not item.held for item in candidates), 1)
        self.assertEqual(sum(item.reserve(STORE, H0) for item in candidates), 1)

    def test_post_replace_readback_corruption_refuses(self):
        self.reserved()
        original = os.replace
        def corrupt(source, destination):
            original(source, destination)
            Path(destination).write_bytes(b"test corruption")
        with patch("tools.wsb_trust_anchor.os.replace", side_effect=corrupt):
            self.assertFalse(self.anchor.advance(STORE, H0, H1))
        self.held()

    def test_synthetic_concurrent_reservations_one_success_then_hold(self):
        barrier = Barrier(2)
        def reserve(store):
            barrier.wait(timeout=5)
            return self.anchor.reserve(store, H0)
        with ThreadPoolExecutor(max_workers=2) as pool:
            outcomes = list(pool.map(reserve, [STORE, OTHER]))
        self.assertEqual(sorted(outcomes), [False, True])
        self.held()

    def test_synthetic_concurrent_cas_one_success_then_hold(self):
        self.reserved()
        barrier = Barrier(2)
        def advance(head):
            barrier.wait(timeout=5)
            return self.anchor.advance(STORE, H0, head)
        with ThreadPoolExecutor(max_workers=2) as pool:
            outcomes = list(pool.map(advance, [H1, Head(1, "3"*64)]))
        self.assertEqual(sorted(outcomes), [False, True])
        self.held()

    def test_f01_descriptor_rejects_changed_type_owner_mode_links(self):
        state = self.path / "state.json"
        real_fstat = os.fstat
        fields = ("st_dev", "st_ino", "st_size", "st_mtime_ns", "st_ctime_ns",
                  "st_mode", "st_uid", "st_gid", "st_nlink")
        cases = {"type": ("st_mode", 0o040600),
                 "owner": ("st_uid", os.geteuid() + 1),
                 "mode": ("st_mode", 0o100644),
                 "links": ("st_nlink", 2),
                 "group": ("st_gid", state.stat().st_gid + 1)}
        for name, (field, value) in cases.items():
            def changed(fd):
                actual = real_fstat(fd)
                data = {k: getattr(actual, k) for k in fields}
                data[field] = value
                return SimpleNamespace(**data)
            with self.subTest(name=name), patch("tools.wsb_trust_anchor.os.fstat", side_effect=changed):
                with self.assertRaises(OSError):
                    _read_exact(state)

    def test_f01_descriptor_rechecked_after_read(self):
        state = self.path / "state.json"
        real_fstat = os.fstat
        count = 0
        def changed(fd):
            nonlocal count
            actual = real_fstat(fd)
            count += 1
            if count == 1:
                return actual
            fields = ("st_dev", "st_ino", "st_size", "st_mtime_ns", "st_ctime_ns",
                      "st_mode", "st_uid", "st_gid", "st_nlink")
            data = {k: getattr(actual, k) for k in fields}
            data["st_nlink"] = 2
            return SimpleNamespace(**data)
        with patch("tools.wsb_trust_anchor.os.fstat", side_effect=changed):
            with self.assertRaises(OSError):
                _read_exact(state)

    def test_f02_existing_hold_marker_descriptor_synced(self):
        self.reserved()
        marker = self.path / "HOLD"
        _write_exclusive(marker, b"UNCERTAIN/HOLD\n")
        target = marker.stat().st_ino
        seen = []
        real_sync = os.fsync
        def sync(fd):
            seen.append(os.fstat(fd).st_ino)
            return real_sync(fd)
        with patch("tools.wsb_trust_anchor.os.fsync", side_effect=sync):
            self.anchor.invalidate(STORE)
        self.assertIn(target, seen)
        self.assertTrue(self.anchor.hold_persisted)
        self.held()

    def test_f02_existing_marker_sync_fault_never_persisted(self):
        self.reserved()
        marker = self.path / "HOLD"
        _write_exclusive(marker, b"UNCERTAIN/HOLD\n")
        target = marker.stat().st_ino
        real_sync = os.fsync
        def sync(fd):
            if os.fstat(fd).st_ino == target:
                raise OSError("marker sync failed")
            return real_sync(fd)
        with patch("tools.wsb_trust_anchor.os.fsync", side_effect=sync):
            self.anchor.invalidate(STORE)
        self.assertFalse(self.anchor.hold_persisted)
        self.held()

    def test_f02_existing_marker_replacement_during_sync_denied(self):
        self.reserved()
        marker = self.path / "HOLD"
        _write_exclusive(marker, b"UNCERTAIN/HOLD\n")
        target = marker.stat().st_ino
        replacement = self.path / "replacement"
        shutil.copy2(marker, replacement)
        real_sync = os.fsync
        def sync(fd):
            real_sync(fd)
            if os.fstat(fd).st_ino == target:
                replacement.replace(marker)
        with patch("tools.wsb_trust_anchor.os.fsync", side_effect=sync):
            self.anchor.invalidate(STORE)
        self.assertFalse(self.anchor.hold_persisted)
        self.held()

    def test_existing_sqlite_port_integration(self):
        db = Store.provision(self.root / "host.sqlite", STORE, INSTANCE,
                             self.anchor, lambda: 100)
        self.assertFalse(db.held)
        old = db.read()
        fence = db.claim(INSTANCE)
        self.assertIsNotNone(fence)
        arm = replace(old, phase=Phase.ARMED, revision=1, fence=fence,
                      config=RestrictedConfig(), armed_ms=100, work_until_ms=170,
                      stop_until_ms=190, deadline_ms=200)
        self.assertTrue(db.compare_and_append(old, arm))
        self.assertTrue(db.reserve_operation(fence, Operation.START, 170))
        self.assertEqual(db.read(), arm)
        self.anchor.invalidate(STORE)
        self.assertIsNone(db.read())
        self.assertTrue(db.held)
        self.assertFalse(db.reserve_operation(fence, Operation.START, 170))
        self.held()

    def test_sqlite_reopen_latches_local_anchor(self):
        db = Store.provision(self.root / "host.sqlite", STORE, INSTANCE,
                             self.anchor, lambda: 100)
        self.assertIsNotNone(db.claim(INSTANCE))
        reopened = Store.reopen(self.root / "host.sqlite", STORE, self.anchor, lambda: 100)
        self.assertTrue(reopened.held)
        self.assertIsNone(reopened.claim(INSTANCE))
        self.assertIsNone(db.read())
        self.held()


if __name__ == "__main__":
    unittest.main()
