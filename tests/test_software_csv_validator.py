"""Independent literal NZ515 schema oracles for the trusted pure function only."""
from dataclasses import FrozenInstanceError
import unittest

from software_csv_validator import Invalid, Reason, Valid, validate_csv_bytes


# Literal external contract, not derived from validator constants or behavior.
H = b"item_id,quantity\n"
THIRTY_TWO = (
    b"A0,1\nA1,1\nA2,1\nA3,1\nA4,1\nA5,1\nA6,1\nA7,1\n"
    b"A8,1\nA9,1\nA10,1\nA11,1\nA12,1\nA13,1\nA14,1\nA15,1\n"
    b"A16,1\nA17,1\nA18,1\nA19,1\nA20,1\nA21,1\nA22,1\nA23,1\n"
    b"A24,1\nA25,1\nA26,1\nA27,1\nA28,1\nA29,1\nA30,1\nA31,1\n"
)


class SoftwareCsvValidatorTests(unittest.TestCase):
    def valid(self, raw, expected, label=None):
        observed = validate_csv_bytes(raw)
        self.assertIs(type(observed), Valid)
        self.assertEqual(observed.status, "VALID")
        self.assertIs(type(observed.row_count), int)
        self.assertEqual(observed.row_count, expected)
        self.assertFalse(hasattr(observed, "reason"))
        if label:
            print(label, "VALID", observed.row_count)

    def invalid(self, raw, reason, label=None):
        observed = validate_csv_bytes(raw)
        self.assertIs(type(observed), Invalid)
        self.assertEqual(observed.status, "INVALID")
        self.assertIs(type(observed.reason), Reason)
        self.assertEqual(observed.reason.value, reason)
        self.assertFalse(hasattr(observed, "row_count"))
        if label:
            print(label, "INVALID", observed.reason.value)

    def test_01_two_rows_zero_and_upper_quantity(self):
        self.valid(H + b"A1,0\nB_2,9999\n", 2, "V01")

    def test_02_single_row(self):
        self.valid(H + b"Z,7\n", 1, "V02")

    def test_03_wrong_header(self):
        self.invalid(b"quantity,item_id\n1,A\n", "HEADER", "V03")

    def test_04_duplicate_id(self):
        self.invalid(H + b"A1,1\nA1,2\n", "DUPLICATE_ID", "V04")

    def test_05_leading_zero(self):
        self.invalid(H + b"A,01\n", "QUANTITY", "V05")

    def test_06_quantity_overflow(self):
        self.invalid(H + b"A,10000\n", "QUANTITY", "V06")

    def test_07_lowercase_id(self):
        self.invalid(H + b"a,1\n", "ITEM_ID", "V07")

    def test_08_extra_field(self):
        self.invalid(H + b"A,1,x\n", "FIELD_COUNT", "V08")

    def test_09_forbidden_crlf(self):
        self.invalid(H + b"A,1\r\n", "FRAMING", "V09")

    def test_10_no_final_lf(self):
        self.invalid(H + b"A,1", "FRAMING", "V10")

    def test_11_non_ascii(self):
        self.invalid(H + b"A,\xff\n", "ENCODING", "V11")

    def test_12_oversize(self):
        self.invalid(b"x" * 4097, "SIZE", "V12")

    def test_13_no_data_rows(self):
        self.invalid(H, "ROW_COUNT", "V13")

    def test_14_thirty_three_rows(self):
        self.invalid(H + THIRTY_TWO + b"A32,1\n", "ROW_COUNT", "V14")

    def test_15_id_quantity_and_row_boundaries(self):
        self.valid(H + THIRTY_TWO, 32)
        self.valid(H + b"A,0\nZ123456789012345,9999\n", 2)
        for value in (b"", b"Z1234567890123456", b"1A", b"_A", b"A-B", b"Aa", b"A."):
            with self.subTest(value=value):
                self.invalid(H + value + b",1\n", "ITEM_ID")
        for value in (b"", b"+1", b"-1", b"1.0", b"1e2", b"00", b"0000", b"99999"):
            with self.subTest(value=value):
                self.invalid(H + b"A," + value + b"\n", "QUANTITY")

    def test_16_byte_boundaries_and_precedence(self):
        # 4096 is permitted by size gate, but independently malformed grammar.
        raw = H + b"A," + b"9" * (4096 - len(H) - 3) + b"\n"
        self.assertEqual(len(raw), 4096)
        self.invalid(raw, "QUANTITY")
        self.invalid(raw + b"\xff", "SIZE")
        self.invalid(b"\xff" + raw[1:], "ENCODING")
        self.invalid(b"\xef\xbb\xbf" + H + b"A,1\n", "ENCODING")

    def test_17_exact_input_type_without_coercion(self):
        class BytesSubclass(bytes):
            def __len__(self):
                raise AssertionError("must not inspect subtype")
        for value in (None, True, 1, H.decode(), bytearray(H), memoryview(H), BytesSubclass(H)):
            with self.subTest(kind=type(value).__name__):
                self.invalid(value, "INPUT_TYPE")

    def test_18_framing_has_no_normalization(self):
        for raw in (b"", H+b"A,1\x00\n", H+b"A,1\t\n", H+b"A, 1\n",
                    H+b'"A",1\n', H+b"'A',1\n", H+b"A,\\1\n",
                    H+b"A,1\x7f\n", H+b"A,1\v\n"):
            with self.subTest(raw=raw):
                self.invalid(raw, "FRAMING")
        # Blank rows aren't stripped and are invalid data rows.
        self.invalid(H+b"\n", "FIELD_COUNT")
        self.invalid(H+b"A,1\n\n", "FIELD_COUNT")
        self.invalid(H+b"A\n", "FIELD_COUNT")

    def test_19_multidefect_exact_error_priority(self):
        cases = (
            (b"\xff" * 4097, "SIZE"),  # size before encoding
            (b"\xff\r", "ENCODING"),   # encoding before framing
            (b"wrong\r\n", "FRAMING"),  # framing before header
            (b"wrong\n", "HEADER"),   # header before row count
            (H+THIRTY_TWO+b"a,01,x\n", "ROW_COUNT"), # row count before fields
            (H+b"a,01,x\n", "FIELD_COUNT"),  # field count before ID
            (H+b"a,01\n", "ITEM_ID"), # ID before quantity
            (H+b"A,1\nA,01\n", "QUANTITY"),  # quantity before duplicate
            (H+b"A,1\nA,2\na,01,x\n", "DUPLICATE_ID"), # earlier row first
            (H+b"a,1\nA,1\r\n", "FRAMING"), # earlier row cannot bypass framing
        )
        for raw, reason in cases:
            with self.subTest(reason=reason):
                self.invalid(raw, reason)

    def test_20_typed_immutable_no_data_reflection(self):
        good = validate_csv_bytes(H+b"PRIVATE_MARKER,1\n")
        bad = validate_csv_bytes(H+b"private_marker,1\n")
        self.assertIs(type(good), Valid)
        self.assertIs(type(bad), Invalid)
        self.assertEqual(good, Valid(1))
        self.assertEqual(bad, Invalid(Reason.ITEM_ID))
        self.assertNotIn("PRIVATE_MARKER", repr(good))
        self.assertNotIn("private_marker", repr(bad))
        self.assertFalse(hasattr(good, "__dict__"))
        self.assertFalse(hasattr(bad, "__dict__"))
        with self.assertRaises(FrozenInstanceError):
            good.row_count = 2
        with self.assertRaises(FrozenInstanceError):
            bad.reason = Reason.SIZE
        self.assertEqual(validate_csv_bytes(H+b"PRIVATE_MARKER,1\n"), good)
