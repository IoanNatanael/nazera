"""Synthetic Windows HANDLE/descriptor evidence only, no Win32 or real ACLs."""
import ctypes
from dataclasses import replace
import struct
import unittest
from unittest.mock import patch

from tools.wsb_host_authority import Head
from tools.wsb_trust_anchor import LocalTrustAnchor
from tools.wsb_trust_anchor_windows import (
    ExpectedHandle, HandleFacts, HANDLE_MATCH_ONLY, HOLD_WINDOWS,
    WindowsTrustAnchor, Win32HandleReader, _Attributes, _FileId, _PTR, _Standard,
    inspect_handle, owner_only_descriptor, NativeRootPort, PinnedRoot,
    RelativeRequest, RelativeResult, GUARD_LEAF, ROOT_PINNED_ONLY, GUARD_READBACK_ONLY,
    _ObjectAttributes, _IoStatus,
)

OWNER = b"\x01\x05\x00\x00\x00\x00\x00\x05" + struct.pack("<IIIII", 21, 100, 200, 300, 1001)
OTHER = OWNER[:-4] + struct.pack("<I", 1002)
PATH = r"\\?\Volume{12345678-1234-4234-8234-1234567890ab}\operator-private\state.json"
ID = b"1"*16
HANDLE = 42
STORE = "12345678-1234-4234-8234-1234567890ab"


def sd(owner=OWNER, ace_sid=OWNER, control=0x9004, mask=0x1F01FF,
       flags=0, ace_type=0, count=1):
    ace = struct.pack("<BBHI", ace_type, flags, 8 + len(ace_sid), mask) + ace_sid
    acl = struct.pack("<BBHHH", 2, 0, 8 + len(ace), count, 0) + ace
    return struct.pack("<BBHIIII", 1, 0, control, 20, 0, 0, 20 + len(owner)) + owner + acl


FACTS = HandleFacts(True, False, False, 1, 0x80, 0, 1, ID, PATH, sd())
EXPECTED = ExpectedHandle(False, 1, ID, PATH, OWNER)


class Reader:
    def __init__(self, *facts):
        self.facts = list(facts)
        self.calls = []

    def read(self, handle):
        self.calls.append(handle)
        return self.facts.pop(0)


class WindowsTests(unittest.TestCase):
    def assert_rejected(self, facts=FACTS, expected=EXPECTED):
        reader = Reader(facts, facts)
        self.assertEqual(inspect_handle(reader, HANDLE, expected), HOLD_WINDOWS)

    def test_exact_handle_metadata_is_diagnostic_only(self):
        reader = Reader(FACTS, FACTS)
        self.assertEqual(inspect_handle(reader, HANDLE, EXPECTED), HANDLE_MATCH_ONLY)
        self.assertEqual(reader.calls, [HANDLE, HANDLE])
        hold = WindowsTrustAnchor.provision("synthetic")
        self.assertTrue(hold.held)
        self.assertFalse(hold.reserve(STORE, Head(0, "0"*64)))

    def test_directory_handle_type(self):
        facts = replace(FACTS, directory=True, attributes=0x10)
        expected = replace(EXPECTED, directory=True)
        self.assertEqual(inspect_handle(Reader(facts, facts), HANDLE, expected), HANDLE_MATCH_ONLY)
        self.assert_rejected(facts)

    def test_non_disk_handle(self):
        self.assert_rejected(replace(FACTS, disk=False))

    def test_delete_pending(self):
        self.assert_rejected(replace(FACTS, delete_pending=True))

    def test_volume_and_id_mismatch(self):
        self.assert_rejected(replace(FACTS, volume=2))
        self.assert_rejected(replace(FACTS, file_id=b"2"*16))

    def test_zero_file_id(self):
        facts = replace(FACTS, file_id=b"\0"*16)
        self.assert_rejected(facts, replace(EXPECTED, file_id=b"\0"*16))

    def test_reparse_tag_or_attribute(self):
        self.assert_rejected(replace(FACTS, reparse_tag=0xA000000C))
        self.assert_rejected(replace(FACTS, attributes=0x400))

    def test_hardlink(self):
        self.assert_rejected(replace(FACTS, links=2))

    def test_unsupported_offline_attribute(self):
        self.assert_rejected(replace(FACTS, attributes=0x1000))

    def test_path_redirection(self):
        self.assert_rejected(replace(FACTS, final_path=PATH.replace("state.json", "other.json")))

    def test_noncanonical_names_refused_even_when_equal(self):
        for path in (r"\\server\share\state.json", r"C:\private\file",
                     PATH + ":alternate", PATH.replace("operator-private", ".."),
                     PATH + ".", PATH.replace("operator-private", "operator/private")):
            with self.subTest(path=path):
                self.assert_rejected(replace(FACTS, final_path=path), replace(EXPECTED, final_path=path))

    def test_owner_sid_mismatch(self):
        self.assert_rejected(replace(FACTS, security_descriptor=sd(owner=OTHER)))

    def test_other_sid_ace(self):
        self.assert_rejected(replace(FACTS, security_descriptor=sd(ace_sid=OTHER)))

    def test_null_or_absent_dacl(self):
        for raw in (sd()[:16] + b"\0"*4 + sd()[20:], sd(control=0x9000)):
            self.assertFalse(owner_only_descriptor(raw, OWNER))

    def test_unprotected_or_defaulted_dacl(self):
        for control in (0x8004, 0x900C, 0x9005):
            self.assertFalse(owner_only_descriptor(sd(control=control), OWNER))

    def test_unsupported_ace_flags_type_or_mask(self):
        for raw in (sd(flags=0x10), sd(ace_type=1), sd(mask=0xFFFFFFFF), sd(count=2)):
            self.assertFalse(owner_only_descriptor(raw, OWNER))

    def test_broad_sid_not_expected_identity(self):
        everyone = b"\x01\x01\x00\x00\x00\x00\x00\x01" + struct.pack("<I", 0)
        self.assertFalse(owner_only_descriptor(sd(owner=everyone, ace_sid=everyone), everyone))

    def test_descriptor_bounds_and_alignment(self):
        raw = sd()
        for bad in (raw[:-1], raw[:4] + struct.pack("<I", 21) + raw[8:],
                    raw[:16] + struct.pack("<I", 99999) + raw[20:],
                    b"x"*65537):
            self.assertFalse(owner_only_descriptor(bad, OWNER))

    def test_metadata_change_between_reads(self):
        reader = Reader(FACTS, replace(FACTS, file_id=b"2"*16))
        self.assertEqual(inspect_handle(reader, HANDLE, EXPECTED), HOLD_WINDOWS)
        self.assertEqual(reader.calls, [HANDLE, HANDLE])

    def test_query_failure_on_second_read(self):
        reader = Reader(FACTS)
        self.assertEqual(inspect_handle(reader, HANDLE, EXPECTED), HOLD_WINDOWS)

    def test_invalid_handle_never_queried(self):
        for handle in (0, -1, True, None, 2**64-1):
            reader = Reader(FACTS)
            self.assertEqual(inspect_handle(reader, handle, EXPECTED), HOLD_WINDOWS)
            self.assertEqual(reader.calls, [])

    def test_native_binding_dispatch_mock_uses_same_handle(self):
        # No DLL loads. Exercise read() assembly with mocked documented calls.
        reader = Win32HandleReader.__new__(Win32HandleReader)
        seen = []
        def get_type(h):
            seen.append(("type", h.value))
            return 1
        def query(h, kind, structure):
            seen.append((kind, h.value))
            if structure is _FileId:
                return _FileId(1, (ctypes.c_ubyte*16)(*ID))
            if structure is _Standard:
                return _Standard(0, 0, 1, 0, 0)
            return _Attributes(0x80, 0)
        def name(h, buf, size, flags):
            seen.append(("name", h.value, flags))
            units = PATH.encode("utf-16-le")
            ctypes.memmove(buf, units + b"\0\0", len(units)+2)
            return len(units)//2
        def descriptor(h):
            seen.append(("security", h.value))
            return sd()
        reader._get_type, reader._query = get_type, query
        reader._name, reader._descriptor = name, descriptor
        self.assertEqual(reader.read(HANDLE), FACTS)
        self.assertEqual(seen, [("type", HANDLE), (18, HANDLE), (1, HANDLE),
                                (9, HANDLE), ("name", HANDLE, 1), ("security", HANDLE)])

    def test_mock_security_descriptor_handle_and_cleanup(self):
        reader = Win32HandleReader.__new__(Win32HandleReader)
        raw = sd()
        buf = ctypes.create_string_buffer(raw)
        released = []
        handles = []
        def security(h, kind, flags, _a, _b, _c, _d, out):
            handles.append((h.value, kind, flags))
            ctypes.cast(out, ctypes.POINTER(_PTR))[0] = ctypes.addressof(buf)
            return 0
        def control(ptr, control_out, revision_out):
            ctypes.cast(control_out, ctypes.POINTER(ctypes.c_uint16))[0] = 0x9004
            ctypes.cast(revision_out, ctypes.POINTER(ctypes.c_uint32))[0] = 1
            return True
        reader._security = security
        reader._valid_sd = lambda ptr: True
        reader._control = control
        reader._length = lambda ptr: len(raw)
        reader._free = lambda ptr: released.append(ptr.value)
        self.assertEqual(reader._descriptor(_PTR(HANDLE)), raw)
        self.assertEqual(handles, [(HANDLE, 1, 5)])
        self.assertEqual(released, [ctypes.addressof(buf)])

    def test_windows_route_always_hold_without_touching_path(self):
        class NoPath:
            def __fspath__(self):
                raise AssertionError("Windows mutation must not touch path")
        with patch("tools.wsb_trust_anchor.os.name", "nt"):
            provisioned = LocalTrustAnchor.provision(NoPath())
            reopened = LocalTrustAnchor.reopen(NoPath())
        for anchor in (provisioned, reopened):
            self.assertIsInstance(anchor, WindowsTrustAnchor)
            self.assertEqual(anchor.reason, HOLD_WINDOWS)
            self.assertTrue(anchor.held)
            self.assertFalse(anchor.hold_persisted)
            self.assertFalse(anchor.reserve(STORE, Head(0, "0"*64)))
            self.assertFalse(anchor.verify(STORE, Head(0, "0"*64)))
            self.assertFalse(anchor.advance(STORE, Head(0, "0"*64), Head(1, "1"*64)))
            anchor.invalidate(STORE)
            self.assertTrue(anchor.held)


    def _reader_with_name(self, writer):
        reader = Win32HandleReader.__new__(Win32HandleReader)
        reader._get_type = lambda h: 1
        def query(h, kind, structure):
            if structure is _FileId:
                return _FileId(1, (ctypes.c_ubyte*16)(*ID))
            if structure is _Standard:
                return _Standard(0, 0, 1, 0, 0)
            return _Attributes(0x80, 0)
        reader._query = query
        reader._name = writer
        reader._descriptor = lambda h: sd()
        return reader

    def test_f01_supplementary_unicode_utf16_units(self):
        path = PATH + "\U0001f600"
        def writer(h, buf, size, flags):
            raw = path.encode("utf-16-le")
            ctypes.memmove(buf, raw + b"\0\0", len(raw)+2)
            return len(raw)//2
        reader = self._reader_with_name(writer)
        self.assertEqual(reader.read(HANDLE).final_path, path)

    def test_f01_reject_reported_codepoint_count(self):
        path = PATH + "\U0001f600"
        def writer(h, buf, size, flags):
            raw = path.encode("utf-16-le")
            ctypes.memmove(buf, raw + b"\0\0", len(raw)+2)
            return len(path)
        with self.assertRaises(OSError):
            self._reader_with_name(writer).read(HANDLE)

    def test_f01_reject_missing_terminator_early_nul_and_truncation(self):
        for kind in ("missing", "embedded", "truncated", "surrogate"):
            def writer(h, buf, size, flags):
                if kind == "truncated":
                    return size
                if kind == "surrogate":
                    buf[0], buf[1] = 0xD800, 0
                    return 1
                raw = PATH.encode("utf-16-le")
                ctypes.memmove(buf, raw, len(raw))
                end = len(raw)//2
                if kind == "embedded":
                    buf[2], buf[end] = 0, 0
                return end
            with self.subTest(kind=kind), self.assertRaises(OSError):
                self._reader_with_name(writer).read(HANDLE)

    def test_native_root_relative_mock_uses_fixed_leaf_and_owned_root(self):
        port = NativeRootPort.__new__(NativeRootPort)
        seen = []
        def ntcreate(out, access, attributes, ios, allocation, attrs, share, disp, opts, ea, n):
            a = ctypes.cast(attributes, ctypes.POINTER(_ObjectAttributes)).contents
            name = a.object_name.contents
            leaf = ctypes.string_at(name.buffer, name.length).decode("utf-16-le")
            seen.append((a.root_directory, leaf, a.attributes, a.security_descriptor,
                         access, share, disp, opts))
            ctypes.cast(out, ctypes.POINTER(_PTR))[0] = 77
            info = ctypes.cast(ios, ctypes.POINTER(_IoStatus)).contents
            info.result.status, info.information = 0, 1
            return 0
        port._ntcreate = ntcreate
        port._close = lambda h: True
        self.assertEqual(port.relative(51, RelativeRequest(GUARD_LEAF, 1, None)), RelativeResult(77, 1))
        self.assertEqual(seen, [(51, GUARD_LEAF, 0, None, 0x120080, 0, 1, 0x00200060)])

    def test_native_root_mutating_and_arbitrary_relative_requests_never_dispatch(self):
        port = NativeRootPort.__new__(NativeRootPort)
        def forbidden(*args):
            raise AssertionError("native mutation or arbitrary leaf")
        port._ntcreate = forbidden
        for request in (RelativeRequest(GUARD_LEAF, 2, sd()),
                        RelativeRequest("..\\guard", 1, None),
                        RelativeRequest("C:\\guard", 1, None),
                        RelativeRequest(GUARD_LEAF, 1, sd())):
            with self.subTest(request=request), self.assertRaises(OSError):
                port.relative(51, request)
        for action in (lambda: port.append(51, b"data"), lambda: port.flush(51),
                       lambda: port.readback(51, 4096)):
            with self.assertRaises(OSError):
                action()

    def test_native_root_relative_wrong_information_cleanup(self):
        port = NativeRootPort.__new__(NativeRootPort)
        closed = []
        def ntcreate(out, access, attributes, ios, *rem):
            ctypes.cast(out, ctypes.POINTER(_PTR))[0] = 78
            info = ctypes.cast(ios, ctypes.POINTER(_IoStatus)).contents
            info.result.status, info.information = 0, 2
            return 0
        port._ntcreate = ntcreate
        port._close = lambda h: closed.append(h.value) or True
        with self.assertRaises(OSError):
            port.relative(51, RelativeRequest(GUARD_LEAF, 1, None))
        self.assertEqual(closed, [78])

    def test_native_duplicate_mock_non_inheritable(self):
        port = NativeRootPort.__new__(NativeRootPort)
        port._current = lambda: 99
        seen = []
        def duplicate(srcproc, source, dstproc, out, access, inherit, opts):
            seen.append((srcproc, source.value, dstproc, access, inherit, opts))
            ctypes.cast(out, ctypes.POINTER(_PTR))[0] = 51
            return True
        port._duplicate = duplicate
        self.assertEqual(port.duplicate(42), 51)
        self.assertEqual(seen, [(99, 42, 99, 0, False, 2)])


ROOT_PATH = PATH.rsplit("\\", 1)[0]
ROOT_ID = b"R"*16
CHILD_ID = b"C"*16
ROOT_EXPECTED = ExpectedHandle(True, 1, ROOT_ID, ROOT_PATH, OWNER)
ROOT_FACTS = replace(FACTS, directory=True, attributes=0x10,
                     file_id=ROOT_ID, final_path=ROOT_PATH)
CHILD_FACTS = replace(FACTS, file_id=CHILD_ID, final_path=ROOT_PATH+"\\"+GUARD_LEAF)
CHILD_EXPECTED = ExpectedHandle(False, 1, CHILD_ID, CHILD_FACTS.final_path, OWNER)
H0, H1 = Head(0, "0"*64), Head(1, "1"*64)


class FakeRootPort:
    def __init__(self):
        self.root, self.child = ROOT_FACTS, CHILD_FACTS
        self.calls = []
        self.closed = []
        self.created = False
        self.data = b""
        self.bad_readback = False
        self.fail_flush = False
        self.fail_close = None
        self.on_relative = None

    def duplicate(self, source):
        self.calls.append(("duplicate", source))
        return 51

    def close(self, handle):
        self.closed.append(handle)
        if self.fail_close == handle:
            raise OSError("close uncertain")

    def read(self, handle):
        self.calls.append(("read", handle))
        if handle == 51:
            return self.root
        if handle == 77:
            return self.child
        raise OSError("unexpected handle")

    def relative(self, root, request):
        self.calls.append(("relative", root, request))
        if root != 51 or request.name != GUARD_LEAF:
            raise OSError("wrong parent")
        if self.on_relative:
            self.on_relative()
        if request.disposition == 2:
            if self.created:
                raise FileExistsError("exclusive guard exists")
            if not owner_only_descriptor(request.descriptor, OWNER):
                raise OSError("unsafe security descriptor")
            self.created = True
            return RelativeResult(77, 2)
        return RelativeResult(77, 1)

    def append(self, handle, raw):
        if handle != 77:
            raise OSError("wrong child")
        self.calls.append(("append", handle))
        self.data += raw

    def flush(self, handle):
        self.calls.append(("flush", handle))
        if self.fail_flush:
            raise OSError("fake flush uncertainty")

    def readback(self, handle, limit):
        self.calls.append(("readback", handle))
        if self.bad_readback and self.data:
            return b"changed"
        return self.data


class RootTests(unittest.TestCase):
    def setUp(self):
        self.port = FakeRootPort()
        self.root = PinnedRoot.pin(self.port, HANDLE, ROOT_EXPECTED)
        self.assertEqual(self.root.status, ROOT_PINNED_ONLY)
        self.assertTrue(self.root.held)

    def test_root_identity_and_owned_duplicate(self):
        self.assertEqual(self.port.calls[:3], [("duplicate", HANDLE), ("read", 51), ("read", 51)])
        self.root.close()
        self.assertEqual(self.port.closed, [51])
        self.assertEqual(self.root.status, HOLD_WINDOWS)

    def test_root_wrong_expected_id_releases_duplicate(self):
        port = FakeRootPort()
        root = PinnedRoot.pin(port, HANDLE, replace(ROOT_EXPECTED, file_id=b"X"*16))
        self.assertEqual(root.status, HOLD_WINDOWS)
        self.assertEqual(port.closed, [51])

    def test_root_reparse_or_owner_refused(self):
        for facts in (replace(ROOT_FACTS, reparse_tag=0xA000000C),
                      replace(ROOT_FACTS, security_descriptor=sd(owner=OTHER))):
            port = FakeRootPort()
            port.root = facts
            self.assertEqual(PinnedRoot.pin(port, HANDLE, ROOT_EXPECTED).status, HOLD_WINDOWS)
            self.assertEqual(port.closed, [51])

    def test_relative_open_existing_only_metadata_then_hold(self):
        self.assertEqual(self.root.inspect_existing_guard(CHILD_EXPECTED), HANDLE_MATCH_ONLY)
        requests = [c for c in self.port.calls if c[0] == "relative"]
        self.assertEqual(requests, [("relative", 51, RelativeRequest(GUARD_LEAF, 1, None))])
        self.assertEqual(self.port.closed, [77, 51])
        self.assertEqual(self.root.status, HOLD_WINDOWS)
        self.assertEqual(self.root.create_guard(STORE, H0), HOLD_WINDOWS)

    def test_relative_open_requires_independent_child_identity(self):
        self.assertEqual(self.root.inspect_existing_guard(replace(CHILD_EXPECTED, file_id=b"X"*16)),
                         HOLD_WINDOWS)
        self.assertEqual(self.port.closed, [77, 51])

    def test_relative_open_cleanup_failure_refuses_diagnostic(self):
        self.port.fail_close = 51
        self.assertEqual(self.root.inspect_existing_guard(CHILD_EXPECTED), HOLD_WINDOWS)
        self.assertEqual(self.port.closed, [77, 51])

    def test_unrelated_child_path_denied_before_open(self):
        self.assertEqual(self.root.inspect_existing_guard(replace(CHILD_EXPECTED, final_path=PATH)),
                         HOLD_WINDOWS)
        self.assertFalse(any(c[0] == "relative" for c in self.port.calls))

    def test_guard_create_exclusive_fake_append_exact_handle(self):
        self.assertEqual(self.root.create_guard(STORE, H0), GUARD_READBACK_ONLY)
        requests = [c for c in self.port.calls if c[0] == "relative"]
        self.assertEqual(len(requests), 1)
        self.assertEqual(requests[0][1:2], (51,))
        self.assertEqual(requests[0][2].disposition, 2)
        self.assertTrue(owner_only_descriptor(requests[0][2].descriptor, OWNER))
        original = self.port.data
        self.assertEqual(self.root.append_guard(H0, H1), GUARD_READBACK_ONLY)
        self.assertTrue(self.port.data.startswith(original))
        self.assertGreater(len(self.port.data), len(original))
        self.assertEqual([c for c in self.port.calls if c[0] == "append"], [("append", 77)]*2)
        self.assertTrue(self.root.held)
        self.root.close()
        self.assertEqual(self.port.closed, [77, 51])

    def test_guard_collision_never_overwrite(self):
        self.port.created = True
        self.port.data = b"existing"
        self.assertEqual(self.root.create_guard(STORE, H0), HOLD_WINDOWS)
        self.assertEqual(self.port.data, b"existing")
        self.assertFalse(any(c[0] == "append" for c in self.port.calls))
        self.assertEqual(self.root.create_guard(STORE, H0), HOLD_WINDOWS)
        self.assertEqual(len([c for c in self.port.calls if c[0] == "relative"]), 1)

    def test_guard_retry_never_creates_twice(self):
        self.assertEqual(self.root.create_guard(STORE, H0), GUARD_READBACK_ONLY)
        self.assertEqual(self.root.create_guard(STORE, H0), HOLD_WINDOWS)
        self.assertEqual(len([c for c in self.port.calls if c[0] == "relative"]), 1)

    def test_guard_root_changes_before_create_no_effect(self):
        self.port.root = replace(ROOT_FACTS, reparse_tag=1)
        self.assertEqual(self.root.create_guard(STORE, H0), HOLD_WINDOWS)
        self.assertFalse(self.port.created)

    def test_guard_child_wrong_type_reparse_or_path_rejected(self):
        self.port.child = replace(CHILD_FACTS, reparse_tag=1)
        self.assertEqual(self.root.create_guard(STORE, H0), HOLD_WINDOWS)
        self.assertEqual(self.port.data, b"")
        self.assertEqual(self.port.closed, [77, 51])

    def test_root_change_during_fake_create_no_append(self):
        self.port.on_relative = lambda: setattr(self.port, "root", replace(ROOT_FACTS, file_id=b"X"*16))
        self.assertEqual(self.root.create_guard(STORE, H0), HOLD_WINDOWS)
        self.assertEqual(self.port.data, b"")

    def test_guard_flush_failure_no_diagnostic(self):
        self.port.fail_flush = True
        self.assertEqual(self.root.create_guard(STORE, H0), HOLD_WINDOWS)
        self.assertEqual(self.port.closed, [77, 51])
        self.assertEqual(self.root.append_guard(H0, H1), HOLD_WINDOWS)

    def test_guard_readback_failure_no_diagnostic(self):
        self.port.bad_readback = True
        self.assertEqual(self.root.create_guard(STORE, H0), HOLD_WINDOWS)

    def test_guard_stale_head_cas_latches(self):
        self.assertEqual(self.root.create_guard(STORE, H0), GUARD_READBACK_ONLY)
        self.assertEqual(self.root.append_guard(H0, H1), GUARD_READBACK_ONLY)
        self.assertEqual(self.root.append_guard(H0, H1), HOLD_WINDOWS)

    def test_guard_external_prefix_change_latches_no_new_append(self):
        self.assertEqual(self.root.create_guard(STORE, H0), GUARD_READBACK_ONLY)
        self.port.data = b"rollback"
        self.assertEqual(self.root.append_guard(H0, H1), HOLD_WINDOWS)
        self.assertEqual(self.port.data, b"rollback")

    def test_guard_reopened_port_never_reuses_existing_object(self):
        self.assertEqual(self.root.create_guard(STORE, H0), GUARD_READBACK_ONLY)
        self.root.close()
        reopened = PinnedRoot.pin(self.port, HANDLE, ROOT_EXPECTED)
        self.assertEqual(reopened.create_guard(STORE, H0), HOLD_WINDOWS)
        self.assertTrue(reopened.held)

    def test_guard_invalidation_before_cleanup_latches(self):
        self.assertEqual(self.root.create_guard(STORE, H0), GUARD_READBACK_ONLY)
        self.port.fail_close = 77
        self.root.invalidate()
        self.assertEqual(self.root.status, HOLD_WINDOWS)
        self.assertEqual(self.root.append_guard(H0, H1), HOLD_WINDOWS)
        self.assertEqual(self.port.closed, [77, 51])


if __name__ == "__main__":
    unittest.main()
