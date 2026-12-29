"""Fixed inventory CSV validator. The trusted byte validator is pure.

The optional, explicitly invoked CLI is a separate, read-only boundary.
Importing this module neither reads an input nor invokes the CLI.
"""
from dataclasses import dataclass, field
from enum import Enum

MAX_BYTES = 4096
MAX_ROWS = 32
HEADER = b"item_id,quantity"


class Reason(str, Enum):
    INPUT_TYPE = "INPUT_TYPE"
    SIZE = "SIZE"
    ENCODING = "ENCODING"
    FRAMING = "FRAMING"
    HEADER = "HEADER"
    ROW_COUNT = "ROW_COUNT"
    FIELD_COUNT = "FIELD_COUNT"
    ITEM_ID = "ITEM_ID"
    QUANTITY = "QUANTITY"
    DUPLICATE_ID = "DUPLICATE_ID"


@dataclass(frozen=True, slots=True)
class Valid:
    row_count: int
    status: str = field(default="VALID", init=False)


@dataclass(frozen=True, slots=True)
class Invalid:
    reason: Reason
    status: str = field(default="INVALID", init=False)


def _item_id(value: bytes) -> bool:
    return (1 <= len(value) <= 16 and 65 <= value[0] <= 90
            and all(65 <= c <= 90 or 48 <= c <= 57 or c == 95 for c in value[1:]))


def _quantity(value: bytes) -> bool:
    # Canonical unsigned decimal 0..9999; length and ASCII digits prove the
    # numeric range without converting untrusted text to an integer.
    return (1 <= len(value) <= 4 and all(48 <= c <= 57 for c in value)
            and (len(value) == 1 or value[0] != 48))


def validate_csv_bytes(raw: bytes) -> Valid | Invalid:
    """Validate one bounded byte string with deterministic priority.

    INPUT_TYPE first, then SIZE, ENCODING, FRAMING, HEADER, ROW_COUNT.
    For each row in input order: FIELD_COUNT, ITEM_ID, QUANTITY, DUPLICATE_ID.
    No data is retained or reflected in either outcome.
    """
    if type(raw) is not bytes:
        return Invalid(Reason.INPUT_TYPE)
    if len(raw) > MAX_BYTES:
        return Invalid(Reason.SIZE)
    if not raw.isascii():
        return Invalid(Reason.ENCODING)
    # LF is the only control/whitespace allowed. No quotes, escape or DEL.
    if not raw.endswith(b"\n") or any(
        c != 10 and (c < 33 or c == 127 or c in (34, 39, 92)) for c in raw
    ):
        return Invalid(Reason.FRAMING)
    # Drop exactly the mandatory final newline; no stripping or normalization.
    lines = raw[:-1].split(b"\n")
    if lines[0] != HEADER:
        return Invalid(Reason.HEADER)
    count = len(lines) - 1
    if not 1 <= count <= MAX_ROWS:
        return Invalid(Reason.ROW_COUNT)
    seen = set()
    for line in lines[1:]:
        fields = line.split(b",")
        if len(fields) != 2:
            return Invalid(Reason.FIELD_COUNT)
        item_id, quantity = fields
        if not _item_id(item_id):
            return Invalid(Reason.ITEM_ID)
        if not _quantity(quantity):
            return Invalid(Reason.QUANTITY)
        if item_id in seen:
            return Invalid(Reason.DUPLICATE_ID)
        seen.add(item_id)
    return Valid(count)


def _read_explicit_file(path: str) -> bytes:
    """CLI only. Bounded regular-file read; no hostile-filesystem guarantee."""
    import os
    import stat

    if type(path) is not str or not path or "\x00" in path:
        raise ValueError("input refused")
    # Reject UNC/device spellings, URI-like values and drive-relative paths.
    # A caller's local mount configuration is not attested by this check.
    if path.replace("\\", "/").startswith("//") or "://" in path:
        raise ValueError("input refused")
    drive, tail = os.path.splitdrive(path)
    if (drive and not tail.startswith(("/", "\\"))) or ":" in tail:
        raise ValueError("input refused")

    def snapshot(st):
        if (not stat.S_ISREG(st.st_mode)
                or getattr(st, "st_file_attributes", 0)
                & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0)):
            raise ValueError("input refused")
        return (st.st_dev, st.st_ino, st.st_mode, st.st_size, st.st_mtime_ns, st.st_ctime_ns)

    named = snapshot(os.lstat(path))
    flags = (os.O_RDONLY | getattr(os, "O_BINARY", 0) | getattr(os, "O_NOFOLLOW", 0)
             | getattr(os, "O_NONBLOCK", 0) | getattr(os, "O_CLOEXEC", 0))
    fd = os.open(path, flags)
    try:
        if snapshot(os.fstat(fd)) != named:
            raise ValueError("input changed")
        # Never request or accumulate more than 4097 bytes, even if the
        # input file grows. The extra byte lets the pure core report SIZE.
        chunks = bytearray()
        while len(chunks) < MAX_BYTES + 1:
            block = os.read(fd, MAX_BYTES + 1 - len(chunks))
            if not block:
                break
            chunks.extend(block)
        if (len(chunks) != min(named[3], MAX_BYTES + 1)
                or snapshot(os.fstat(fd)) != named or snapshot(os.lstat(path)) != named):
            raise ValueError("input changed")
        return bytes(chunks)
    finally:
        os.close(fd)


def main(argv=None) -> int:
    """Explicit CLI: one input path; 0 valid, 2 invalid, 3 I/O/usage refusal."""
    import sys

    arguments = sys.argv[1:] if argv is None else argv
    code, message = 3, "REFUSED"
    if type(arguments) is list and len(arguments) == 1 and type(arguments[0]) is str:
        try:
            result = validate_csv_bytes(_read_explicit_file(arguments[0]))
            if type(result) is Valid:
                code, message = 0, "VALID rows=" + str(result.row_count)
            else:
                code, message = 2, "INVALID " + result.reason.value
        except (OSError, ValueError, UnicodeError):
            pass
    try:
        print(message, flush=True)
    except OSError:
        return 3
    return code


if __name__ == "__main__":
    raise SystemExit(main())
