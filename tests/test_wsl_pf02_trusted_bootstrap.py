"""Synthetic NZ-080 campaign. No procfs, profile or Linux calls."""
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from io import BytesIO
import stat
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from tools import wsl_pf02_trusted_bootstrap as b


HOST = b._HostContext("synthetic-session", "Ubuntu")
FDINFO = b"pos:\t0\nflags:\t012000000\nmnt_id:\t67\nino:\t22\n"
METADATA = SimpleNamespace(st_dev=11, st_ino=22, st_mode=stat.S_IFDIR | 0o755,
                           st_uid=0, st_gid=0, st_nlink=2, st_size=4096,
                           st_mtime_ns=100, st_ctime_ns=200)
EXPECTED = b.Binding(b.Context(HOST.session, "Ubuntu", (23, 45), 67),
                     (11, 22, stat.S_IFDIR | 0o755, 0, 0, 2, 4096, 100, 200))
DEFAULT_HOST_SOURCE = b._host_context


class BootstrapTests(unittest.TestCase):
    def setUp(self):
        self.os = self.start_patch("os", Mock(name="synthetic_os"))
        self.os.name = "posix"
        self.os.O_RDONLY = 0
        self.os.O_PATH = 0x200000
        self.os.O_DIRECTORY = 0x10000
        self.os.O_CLOEXEC = 0x80000
        self.os.getpid.return_value = 456
        self.os.open.return_value = 10
        self.os.get_inheritable.return_value = False
        self.os.stat.return_value = SimpleNamespace(st_dev=23, st_ino=45)
        self.os.fstat.return_value = METADATA
        self.proc = self.start_patch("open", Mock(side_effect=lambda *args: BytesIO(FDINFO)),
                                     create=True)
        self.host = self.start_patch("_host_context", Mock(return_value=HOST))
        self.clock = self.start_patch("time", Mock())
        self.clock.monotonic_ns.return_value = 100
        self.start_patch("sys", SimpleNamespace(platform="linux", argv=["bootstrap"]))

    def start_patch(self, name, value, **kwargs):
        patcher = patch.object(b, name, value, **kwargs)
        self.addCleanup(patcher.stop)
        return patcher.start()

    def issue(self):
        authority = b._Authority()
        self.addCleanup(authority._close)
        fd, evidence = authority._issue()
        return authority, fd, evidence

    def test_metadata_only_and_exact_owned_fd(self):
        report = b._probe_once()
        self.assertEqual(report, b.BootstrapReport("metadata_observed_only", EXPECTED))
        self.os.open.assert_called_once_with("/", 0x290000)
        self.os.close.assert_called_once_with(10)
        self.assertEqual(self.os.fstat.call_args_list, [unittest.mock.call(10)] * 3)
        self.assertEqual(self.os.stat.call_args_list,
                         [unittest.mock.call("/proc/self/ns/mnt")] * 3)
        self.assertEqual(self.proc.call_args_list,
                         [unittest.mock.call("/proc/self/fdinfo/10", "rb")] * 3)

    def test_missing_independent_context_uses_real_default_and_opens_nothing(self):
        self.host.side_effect = DEFAULT_HOST_SOURCE
        self.assertEqual(b._probe_once().reason, "host_or_capability_unavailable")
        self.os.open.assert_not_called()
        self.proc.assert_not_called()

    def test_wrong_designation_and_missing_capability_are_held(self):
        self.host.return_value = replace(HOST, distribution="Other")
        self.assertIsNone(b._probe_once().binding)
        self.host.return_value = HOST
        del self.os.O_PATH
        self.assertIsNone(b._probe_once().binding)
        self.os.open.assert_not_called()

    def test_atomic_consumption_replay_and_wrong_fd(self):
        authority, fd, evidence = self.issue()
        self.assertIsNone(authority.consume(evidence, fd + 1))
        self.assertIsNone(authority.consume(b"unrecognized", fd))
        self.assertIsNone(authority.recheck(evidence, fd))
        with ThreadPoolExecutor(max_workers=2) as pool:
            first = pool.submit(authority.consume, evidence, fd)
            second = pool.submit(authority.consume, evidence, fd)
            self.assertCountEqual([first.result(), second.result()], [EXPECTED, None])
        self.assertIsNone(authority.consume(evidence, fd))
        self.assertEqual(authority.recheck(evidence, fd), EXPECTED)

    def test_revocation_before_and_after_consume(self):
        pending, fd, evidence = self.issue()
        pending._revoke()
        self.assertIsNone(pending.consume(evidence, fd))
        pending._close()
        used, fd, evidence = self.issue()
        self.assertEqual(used.consume(evidence, fd), EXPECTED)
        used._revoke()
        self.assertIsNone(used.recheck(evidence, fd))

    def test_deadline_rejects_consume_and_late_recheck(self):
        expired, fd, evidence = self.issue()
        self.clock.monotonic_ns.return_value = 100 + b._GRANT_NS
        self.assertIsNone(expired.consume(evidence, fd))
        expired._close()
        used, fd, evidence = self.issue()
        self.assertEqual(used.consume(evidence, fd), EXPECTED)
        self.clock.monotonic_ns.return_value += b._GRANT_NS
        self.assertIsNone(used.recheck(evidence, fd))

    def test_live_context_changes_stick_even_if_restored(self):
        cases = ((self.host, replace(HOST, session="other-session")),
                 (self.host, None),
                 (self.os.stat, SimpleNamespace(st_dev=24, st_ino=45)),
                 (self.os.fstat, SimpleNamespace(**(vars(METADATA) | {"st_ctime_ns": 201}))))
        for source, changed in cases:
            with self.subTest(changed=changed):
                authority, fd, evidence = self.issue()
                self.assertEqual(authority.consume(evidence, fd), EXPECTED)
                original = source.return_value
                source.return_value = changed
                self.assertIsNone(authority.recheck(evidence, fd))
                source.return_value = original
                self.assertIsNone(authority.recheck(evidence, fd))
                authority._close()

    def test_changed_mount_on_exact_fd_refuses_consume(self):
        authority, fd, evidence = self.issue()
        self.proc.side_effect = lambda *args: BytesIO(FDINFO.replace(b"67", b"68"))
        self.assertIsNone(authority.consume(evidence, fd))

    def test_cleanup_uncertainty_is_sticky_and_suppresses_report(self):
        self.os.close.side_effect = OSError("synthetic close error")
        report = b._probe_once()
        self.assertEqual(report, b.BootstrapReport("cleanup_uncertain"))
        self.os.close.assert_called_once_with(10)
        authority, fd, evidence = self.issue()
        self.assertFalse(authority._close())
        self.assertFalse(authority._close())
        self.assertIsNone(authority.consume(evidence, fd))
        self.assertEqual(self.os.close.call_count, 2)

    def test_restart_discards_grant_even_if_fd_number_is_reused(self):
        first, fd, old = self.issue()
        self.assertTrue(first._close())
        self.assertIsNone(first.consume(old, fd))
        with self.assertRaises(ValueError):
            first._issue()
        self.os.getpid.return_value += 1
        self.host.return_value = replace(HOST, session="new-session")
        second, reused, new = self.issue()
        self.assertEqual(reused, fd)
        self.assertIsNone(second.consume(old, reused))
        self.assertEqual(second.consume(new, reused).context.session, "new-session")

    def test_malformed_fdinfo_and_read_bound(self):
        for data in (b"", FDINFO[:-1], FDINFO + b"mnt_id:\t68\n", b"pos:\t0\n",
                     b"mnt_id:\t0\n", b"mnt_id:\t+1\n", b"mnt_id:\t01\n",
                     b"mnt_id:\t18446744073709551616\n", b"x" * (b._FDINFO_LIMIT + 1)):
            with self.subTest(data=data[:60]):
                with self.assertRaises(ValueError):
                    b._mount_id(data)
        reader = Mock()
        reader.read.return_value = b"mnt_id:\t0\n"
        self.proc.side_effect = None
        self.proc.return_value = unittest.mock.MagicMock()
        self.proc.return_value.__enter__.return_value = reader
        self.assertIsNone(b._probe_once().binding)
        reader.read.assert_called_once_with(b._FDINFO_LIMIT + 1)
        self.os.close.assert_called_once_with(10)
