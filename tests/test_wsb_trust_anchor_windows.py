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
    inspect_handle, owner_only_descriptor,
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
            buf.value = PATH
            return len(PATH)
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


if __name__ == "__main__":
    unittest.main()
