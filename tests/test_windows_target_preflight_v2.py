"""NZ794: measured Windows stat-domain differences, modeled on Linux only."""
import hashlib
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import stat

from tools.operator_rehearsal import current_install_preflight_v2 as check
from tools.operator_rehearsal import independent_windows_target_preflight_v2 as verifier
from tools.operator_rehearsal import build_windows_preflight_bundle_v2 as bundle


def observed(mode=0o100666, **kw):
    fields = dict(st_dev=123, st_ino=456, st_mode=mode, st_nlink=1,
                  st_size=3, st_mtime_ns=100, st_ctime_ns=200,
                  st_birthtime_ns=199, st_file_attributes=32)
    return SimpleNamespace(**(fields | kw))


class WindowsDomains(unittest.TestCase):
    def setUp(self):
        self.parent = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.file = self.parent / "sample.bat"
        self.file.write_bytes(b"abc")
        self.enterContext(patch.object(check, "_windows_identity", return_value=True))

    def read(self, path_before, handle_before, path_after=None, handle_after=None):
        with patch.object(Path, "lstat", side_effect=[path_before, path_after or path_before]), \
             patch.object(check.os, "fstat", side_effect=[handle_before, handle_after or handle_before]):
            return check._read(self.file, 3, keep=True)

    def test_domain_difference_actual_file_bytes(self):
        p = observed(0o100777)
        h = observed(st_ctime_ns=201)
        self.assertEqual(self.read(p,h), (hashlib.sha256(b"abc").hexdigest(),b"abc"))

    def test_same_domain_drift_refused(self):
        p,h = observed(0o100777),observed(st_ctime_ns=201)
        for kw in (dict(path_after=observed(0o100777, st_ctime_ns=202)),
                   dict(handle_after=observed(st_ctime_ns=203)),
                   dict(path_after=observed()),
                   dict(handle_after=observed(0o100777, st_ctime_ns=201))):
            with self.subTest(kw=kw), self.assertRaises(check.Refused):
                self.read(p,h,**kw)

    def test_identity_change_and_missing_birthtime_refused(self):
        p = observed(0o100777)
        for kw in ({"st_dev":0},{"st_ino":0},{"st_nlink":0},{"st_nlink":2},
                   {"st_ino":457},{"st_dev":124},{"st_birthtime_ns":0},
                   {"st_birthtime_ns":198},{"st_birthtime_ns":None},
                   {"st_mtime_ns":101},{"st_size":2},{"st_file_attributes":1056}):
            with self.subTest(kw=kw), self.assertRaises(check.Refused):
                self.read(p, observed(st_ctime_ns=201,**kw))
        h=observed();del h.st_birthtime_ns
        with self.assertRaises(check.Refused):self.read(p,h)

    def test_mode_change_only_known_suffix_full_path_execute_bits(self):
        for p,h in ((observed(0o100700), observed(0o100600)),
                    (observed(0o100777), observed(0o100444)),
                    (observed(0o100666), observed(0o100777)),
                    (observed(0o100766), observed(0o100666)),
                    (observed(0o100777), observed(0o040666))):
            with self.assertRaises(check.Refused):self.read(p,h)
        self.file=self.parent/"sample.txt";self.file.write_bytes(b"abc")
        with self.assertRaises(check.Refused):self.read(observed(0o100777), observed())

    def test_inventory_uses_path_not_incomplete_direntry(self):
        folder=observed(0o40777, st_ino=123, st_nlink=2, st_size=0)
        leaf=observed()
        class Entry:
            name="sample.bat"
            def stat(self, **kw):raise AssertionError("Windows DirEntry stat incomplete")
        from contextlib import nullcontext
        with patch.object(Path,"lstat",side_effect=[folder,leaf,folder]), \
             patch.object(check.os,"scandir",return_value=nullcontext([Entry()])):
            self.assertEqual(check._inventory(self.parent,{"sample.bat":(3,"")},{""}),
                             {"":check._identity(folder),"sample.bat":check._identity(leaf)})


class Pins(unittest.TestCase):
    def test_versioned_pins_and_old_checker_unchanged(self):
        self.assertTrue(verifier._local_parity())
        old,_,actual=verifier._verified_ports()
        self.assertIs(actual,check)
        self.assertIn("tools/operator_rehearsal/current_install_preflight.py",old.LOCAL_PINS)
        self.assertEqual(len(bundle.VERIFIER_PINS),11)
        for name,digest in bundle.VERIFIER_PINS.items():
            self.assertEqual(hashlib.sha256((bundle.ROOT/name).read_bytes()).hexdigest(),digest)
        self.assertIn(b"independent_windows_target_preflight_v2.py",bundle._cmd("1"*40,"2"*40,"3"*64))
