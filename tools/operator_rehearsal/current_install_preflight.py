"""NZ613: read-only byte precheck of an explicit, owned distribution.

Use an independently prepared manifest outside the distribution, and its
independently obtained SHA-256. MATCH is equality to that manifest only,
not Git provenance, ownership, isolation or authorization to START.
Only trusted, quiescent, public/synthetic distributions; not a sandbox.
"""
import hashlib
import hmac
import json
import os
from pathlib import Path
import re
import stat
import sys

MAX_MANIFEST = 1024 * 1024
MAX_FILES = 2048
MAX_DIRS = 4096
MAX_FILE = 8 * 1024 * 1024
MAX_TOTAL = 64 * 1024 * 1024
MAX_DEPTH = 16
MAX_PATH = 240
_CHUNK = 65536
_SEGMENT = re.compile(r"[A-Za-z0-9._-]{1,120}", re.ASCII)
_RESERVED = {"CON", "PRN", "AUX", "NUL",
             *(f"COM{i}" for i in range(10)), *(f"LPT{i}" for i in range(10))}


class Refused(ValueError):
    pass


def _need(ok):
    if not ok:
        raise Refused("HOLD")


def _hex(value, width):
    return type(value) is str and re.fullmatch(r"[0-9a-f]{%d}" % width, value) is not None


def _segment(name):
    return (name not in (".", "..") and not name.endswith(".")
            and name.upper().split(".")[0] not in _RESERVED
            and name.lower() != ".git" and _SEGMENT.fullmatch(name) is not None)


def _path_parts(value):
    _need(type(value) is str and 0 < len(value) <= MAX_PATH)
    parts = value.split("/")
    _need(len(parts) <= MAX_DEPTH and all(_segment(p) for p in parts))
    return parts


def _local_absolute(value):
    # No cwd discovery, UNC/device paths, URI, alternate stream, or traversal.
    _need(type(value) is str and 0 < len(value) <= 1024
          and not any(ord(c) < 32 or ord(c) == 127 for c in value))
    raw = value.replace("\\", "/")
    _need(not raw.startswith("//") and "://" not in raw)
    _need(os.name == "nt" or "\\" not in value)
    path = Path(value)
    _need(path.is_absolute() and path != Path(path.anchor))
    if os.name == "nt":
        _need(re.fullmatch(r"[A-Za-z]:", path.drive) is not None)
        raw = raw[2:]
    _need(":" not in raw)
    _need(all(part not in ("", ".", "..") for part in raw[1:].split("/")))
    if os.name == "nt":
        _need(all(not part.endswith((" ", "."))
                  and part.split(".")[0].upper() not in _RESERVED
                  and not any(c in '<>"|?*' for c in part)
                  for part in path.parts[1:]))
    return path


def _outside(root, manifest):
    # Windows path comparison is case-insensitive; neither path is resolved
    # through links. Conservative on POSIX too (no case-alias manifest).
    r = tuple(p.casefold() for p in root.parts)
    m = tuple(p.casefold() for p in manifest.parts)
    _need(m[:len(r)] != r)


def _ordinary(st):
    return not (getattr(st, "st_file_attributes", 0)
                & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0))


def _identity(st):
    return (st.st_dev, st.st_ino, st.st_mode, st.st_nlink, st.st_size,
            st.st_mtime_ns, st.st_ctime_ns,
            getattr(st, "st_file_attributes", 0))


def _directory(st):
    _need(stat.S_ISDIR(st.st_mode) and _ordinary(st))


def _regular(st, limit):
    _need(stat.S_ISREG(st.st_mode) and _ordinary(st)
          and st.st_nlink == 1 and 0 <= st.st_size <= limit)


def _parents(path):
    for parent in reversed(path.parents):
        _directory(parent.lstat())


def _read(path, limit, *, expected=None, keep=False):
    """Bounded read, no second execution or interpretation of file bytes."""
    before = path.lstat()
    _regular(before, limit)
    identity = _identity(before)
    if expected is not None:
        _need(identity == expected)
    flags = (os.O_RDONLY | getattr(os, "O_BINARY", 0)
             | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0))
    fd = os.open(path, flags)
    digest = hashlib.sha256()
    data = bytearray() if keep else None
    count = 0
    try:
        _need(_identity(os.fstat(fd)) == identity)
        # Read at most the initial size plus one, including growth detection.
        while count <= before.st_size:
            chunk = os.read(fd, min(_CHUNK, before.st_size + 1 - count))
            if not chunk:
                break
            count += len(chunk)
            digest.update(chunk)
            if data is not None:
                data.extend(chunk)
        _need(count == before.st_size
              and _identity(os.fstat(fd)) == identity
              and _identity(path.lstat()) == identity)
    finally:
        os.close(fd)
    return digest.hexdigest(), bytes(data) if keep else None


def _unique(pairs):
    result = {}
    for key, value in pairs:
        _need(key not in result)
        result[key] = value
    return result


def _manifest(raw):
    obj = json.loads(raw.decode("utf-8", errors="strict"), object_pairs_hook=_unique)
    _need(type(obj) is dict and set(obj) == {"version", "commit", "tree", "files"})
    _need(type(obj["version"]) is int and obj["version"] == 1)
    _need(_hex(obj["commit"], 40) and _hex(obj["tree"], 40))
    records = obj["files"]
    _need(type(records) is list and 1 <= len(records) <= MAX_FILES)
    files, dirs, spellings = {}, {""}, {}
    total = 0
    for row in records:
        _need(type(row) is dict and set(row) == {"path", "size", "sha256"})
        parts = _path_parts(row["path"])
        name, size, digest = row["path"], row["size"], row["sha256"]
        _need(name not in files and type(size) is int and 0 <= size <= MAX_FILE
              and _hex(digest, 64))
        total += size
        _need(total <= MAX_TOTAL)
        for i in range(1, len(parts) + 1):
            prefix = "/".join(parts[:i])
            folded = prefix.casefold()
            _need(spellings.setdefault(folded, prefix) == prefix)
            if i < len(parts):
                dirs.add(prefix)
                _need(len(dirs) <= MAX_DIRS)
        files[name] = (size, digest)
    _need(not files.keys() & dirs)
    return files, dirs


def _inventory(root, files, dirs):
    """Walk only declared directories; fail on the first unexpected entry."""
    identities = {}
    pending = [""]
    while pending:
        parent = pending.pop()
        folder = root / parent
        before = folder.lstat()
        _directory(before)
        _need(parent not in identities or identities[parent] == _identity(before))
        identities[parent] = _identity(before)
        with os.scandir(folder) as entries:
            for entry in entries:
                name = parent + "/" + entry.name if parent else entry.name
                _need(name not in identities and (name in files or name in dirs))
                st = entry.stat(follow_symlinks=False)
                if name in dirs:
                    _directory(st)
                    pending.append(name)
                else:
                    _regular(st, MAX_FILE)
                    _need(st.st_size == files[name][0])
                identities[name] = _identity(st)
        _need(_identity(folder.lstat()) == _identity(before))
    _need(identities.keys() == files.keys() | dirs)
    return identities


def inspect_distribution(root_arg, manifest_arg, manifest_sha256):
    """Return bool for byte/inventory equality only. No live evidence API."""
    try:
        _need(_hex(manifest_sha256, 64))
        root, manifest = _local_absolute(root_arg), _local_absolute(manifest_arg)
        _outside(root, manifest)
        _parents(root)
        _directory(root.lstat())
        _parents(manifest)
        digest, raw = _read(manifest, MAX_MANIFEST, keep=True)
        _need(hmac.compare_digest(digest, manifest_sha256))
        files, dirs = _manifest(raw)
        before = _inventory(root, files, dirs)
        for relative, (size, expected) in files.items():
            path = root / relative
            _parents(path)
            digest, _ = _read(path, size, expected=before[relative])
            _need(hmac.compare_digest(digest, expected))
        _need(_inventory(root, files, dirs) == before)
        return True
    except Exception:
        return False


def main(argv):
    """SOURCE_BYTES MATCH exit 0 only; START_HOLD always; no path echo."""
    matched = (type(argv) is list and len(argv) == 3
               and inspect_distribution(argv[0], argv[1], argv[2]))
    print("SOURCE_BYTES MATCH" if matched else "SOURCE_BYTES HOLD")
    version = sys.version_info
    supported = (sys.implementation.name == "cpython"
                 and (3, 12) <= version[:2] <= (3, 14))
    print("PYTHON_VERSION", f"{version.major}.{version.minor}.{version.micro}",
          "CPYTHON_RANGE_MATCH" if supported else "CPYTHON_RANGE_HOLD")
    print("PLATFORM", "WINDOWS" if sys.platform == "win32" else "NON_WINDOWS")
    print("PYTHON_FLAGS", "ISOLATED_NO_SITE_NO_BYTECODE"
          if sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode
          else "NOT_MATCHED")
    print("MANIFEST_AUTHENTICITY NOT_VERIFIED; WINDOWS_DACL ISOLATION PORT STOP CONSENT NOT_MEASURED")
    print("START_HOLD")
    return 0 if matched else 3


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
