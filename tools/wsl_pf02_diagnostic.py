"""NZ-063 PF02_DIAGNOSTIC_ONLY: read-only fixed public POSIX profile inspector.

No workload, command, supervisor, authority or native admission path exists.
The observed profile is operator-supplied evidence, not an authentication root.
"""
import codecs
from dataclasses import dataclass
import hashlib
import os
import re
import stat
import struct
from contextlib import ExitStack

from tools.wsl_pf02_contract import Artifact, MAX_ENTRIES, SCRATCH_BYTES


MODE = "PF02_DIAGNOSTIC_ONLY"
HOLD_NATIVE = "HOLD_NATIVE"
MAX_FILE_BYTES = 8 * 1024 * 1024
MAX_TOTAL_BYTES = 16 * 1024 * 1024
CHUNK_BYTES = 65536


@dataclass(frozen=True)
class ProfileObject:
    path: str
    size: int
    sha256: str
    kind: str


# Exact NZ-059/NZ-062 reported Ubuntu / Python 3.14.4 observations.
PROFILE = (
    ProfileObject("/usr/bin/python3.14", 7477160, "52e0a13e60a981d8c4b6478be2ba5176f69da07948a056bf49cf6f077e30cb41", "PYTHON_ELF"),
    ProfileObject("/usr/bin/gnutrue", 35288, "913a39cd38f353497086bcf317b12f91f93c23b51869cea763b8340b4f84cfd3", "CLI_ELF"),
    ProfileObject("/usr/lib/x86_64-linux-gnu/ld-linux-x86-64.so.2", 254864, "8ca1a184ad6a9326fa2a9aca9b21e78ee73b74eaf2970ee92131e17b1ba531df", "ELF_DEP"),
    ProfileObject("/usr/lib/x86_64-linux-gnu/libm.so.6", 1198376, "5b6e6e88a31ee02d3b4587bdfe7a116a4cb21b941b1b3af09d03ff59b2212cb0", "ELF_DEP"),
    ProfileObject("/usr/lib/x86_64-linux-gnu/libz.so.1.3.1", 121272, "27fa6c6cb94fb5b099ead61758a300dbc392d1dbf307fff6c16a9b8e57fdc9de", "ELF_DEP"),
    ProfileObject("/usr/lib/x86_64-linux-gnu/libexpat.so.1.11.2", 190808, "0bd45d6c5148372bb7b2ec1aa859f53f230937dfd90edc8bc1b82e4ce17bd3c6", "ELF_DEP"),
    ProfileObject("/usr/lib/x86_64-linux-gnu/libc.so.6", 2190608, "84039e504775f21108120293af37094656c586ae974c9b9b13aae26463e4a476", "ELF_DEP"),
    ProfileObject("/usr/lib/python3.14/encodings/__init__.py", 5945, "2b708410495acf12a6fad9d2de928dd89e567537c253eaa2b51aaae578e96c59", "PY_SOURCE"),
    ProfileObject("/usr/lib/python3.14/encodings/aliases.py", 15957, "e38fc524cc8b2355807921411c918c0d971419c4d6ba6147409785db42d257a3", "PY_SOURCE"),
    ProfileObject("/usr/lib/python3.14/encodings/utf_8.py", 1005, "ba0cac060269583523ca9506473a755203037c57d466a11aa89a30a5f6756f3d", "PY_SOURCE"),
    ProfileObject("/usr/lib/python3.14/enum.py", 85442, "982843c2dd6dbec992bfed44abe9ef5464be81876a180d977ccd1a69e26ec16d", "PY_SOURCE"),
    ProfileObject("/usr/lib/python3.14/signal.py", 2495, "0363c964c90ac0b3e515de5749205e6e6454051a1211058375d84d91eab6071a", "PY_SOURCE"),
    ProfileObject("/usr/lib/python3.14/types.py", 11459, "fcfdd1c5ae56a9c35f207743d774e236da0153bf78e6e4629193a8e0e9438a6b", "PY_SOURCE"),
)
_FIXED = {row.path: row for row in PROFILE}
_LIB = "/usr/lib/x86_64-linux-gnu/"
_LOADER = _LIB + "ld-linux-x86-64.so.2"
_PYTHON = "/usr/bin/python3.14"
_CLI = "/usr/bin/gnutrue"
_PY_FILES = tuple(row.path for row in PROFILE if row.kind == "PY_SOURCE")
_OBSERVED_EDGES = {
    _PYTHON: (_LIB+"libm.so.6", _LIB+"libz.so.1.3.1", _LIB+"libexpat.so.1.11.2",
              _LIB+"libc.so.6", _LOADER) + _PY_FILES,
    _CLI: (_LIB+"libc.so.6", _LOADER),
    _LIB+"libm.so.6": (_LIB+"libc.so.6", _LOADER),
    _LIB+"libz.so.1.3.1": (_LIB+"libc.so.6",),
    _LIB+"libexpat.so.1.11.2": (_LIB+"libc.so.6",),
    _LIB+"libc.so.6": (_LOADER,),
    _LOADER: (),
    **{path: () for path in _PY_FILES},
}
# Reported aliases only; the inspector never follows or creates them.
OBSERVED_ALIASES = (
    ("/usr/bin/true", _CLI),
    ("/lib64/ld-linux-x86-64.so.2", _LOADER),
    ("/lib", "/usr/lib"),
    (_LIB+"libz.so.1", _LIB+"libz.so.1.3.1"),
    (_LIB+"libexpat.so.1", _LIB+"libexpat.so.1.11.2"),
)


@dataclass(frozen=True)
class ObjectObservation:
    path: str
    status: str
    reason: str
    size: int | None = None
    sha256: str | None = None
    object_id: str | None = None
    mode: int | None = None
    link_count: int | None = None


@dataclass(frozen=True)
class CompatibilityPlan:
    status: str
    observed_artifacts: tuple[Artifact, ...]
    mount_targets: tuple[tuple[str, str], ...]
    aliases_observed_only: tuple[tuple[str, str], ...]
    blockers: tuple[str, ...]
    scratch_bytes: int
    closure_exhaustive: bool
    supervisor: str
    authority: str
    verifier: str
    native_admission: str


@dataclass(frozen=True)
class DiagnosticReport:
    mode: str
    status: str
    objects: tuple[ObjectObservation, ...]
    plan: CompatibilityPlan
    physical_boundary: str = "HOLD_EXTERNAL_BOUNDARY"
    native_admission: str = "NO_NATIVE_ADMISSION"


class _Refused(OSError):
    pass


def _supported():
    return (os.name == "posix"
            and all(hasattr(os, x) for x in ("O_DIRECTORY", "O_NOFOLLOW", "O_CLOEXEC", "O_NONBLOCK"))
            and os.open in os.supports_dir_fd and os.stat in os.supports_dir_fd
            and os.stat in os.supports_follow_symlinks)


def _identity(st):
    # Atime is deliberately excluded: reading can update it.
    return (st.st_dev, st.st_ino, st.st_mode, st.st_uid, st.st_gid, st.st_nlink,
            st.st_size, st.st_mtime_ns, st.st_ctime_ns)


def _safe_owner(st, root):
    return st.st_dev == root.st_dev and st.st_uid == root.st_uid and not st.st_mode & 0o022


def _directory(st, root):
    return stat.S_ISDIR(st.st_mode) and _safe_owner(st, root)


def _file(st, root, spec):
    return (stat.S_ISREG(st.st_mode) and _safe_owner(st, root) and st.st_nlink == 1
            and not st.st_mode & (stat.S_ISUID | stat.S_ISGID)
            and (spec.kind not in ("PYTHON_ELF", "CLI_ELF") or bool(st.st_mode & stat.S_IXUSR))
            and type(st.st_size) is int and st.st_size == spec.size)


def _valid_spec(spec):
    # Private fixture seam may substitute expected bytes/hash, never paths or
    # kinds. Public inspect_profile() accepts no caller-supplied spec/root.
    return (type(spec) is ProfileObject and type(spec.path) is str and spec.path in _FIXED
            and spec.kind == _FIXED[spec.path].kind
            and type(spec.size) is int and 1 <= spec.size <= MAX_FILE_BYTES
            and type(spec.sha256) is str and re.fullmatch(r"[a-f0-9]{64}", spec.sha256) is not None)


def _stat_at(parent, leaf):
    return os.stat(leaf, dir_fd=parent, follow_symlinks=False)


def _validate_type(kind, header):
    if kind == "PY_SOURCE":
        return not header.startswith(b"\x7fELF")
    if len(header) < 64 or header[:7] != b"\x7fELF\x02\x01\x01":
        return False
    elf_type, machine, version = struct.unpack_from("<HHI", header, 16)
    return machine == 62 and version == 1 and (
        elf_type == 3 if kind == "ELF_DEP" else elf_type in (2, 3))


def _read_bounded(fd, spec):
    digest = hashlib.sha256()
    remaining = spec.size
    header = b""
    decoder = codecs.getincrementaldecoder("utf-8")("strict") if spec.kind == "PY_SOURCE" else None
    while remaining:
        requested = min(CHUNK_BYTES, remaining)
        raw = os.read(fd, requested)
        if type(raw) is not bytes or not raw or len(raw) > requested:
            raise _Refused("short_or_excess_read")
        digest.update(raw)
        if len(header) < 64:
            header += raw[:64-len(header)]
        if decoder is not None:
            if b"\0" in raw:
                raise _Refused("nontext_source")
            decoder.decode(raw)
        remaining -= len(raw)
    if os.read(fd, 1):
        raise _Refused("file_grew")
    if decoder is not None:
        decoder.decode(b"", final=True)
    if not _validate_type(spec.kind, header):
        raise _Refused("unexpected_file_format")
    return digest.hexdigest()


def _inspect_at(root_fd, spec):
    """Private fixture seam: descriptor-relative, fixed public path set only."""
    if not _valid_spec(spec):
        return ObjectObservation("<unapproved>", "HOLD", "unknown_path_or_invalid_spec")
    try:
        # Keep every traversed descriptor open through hash and revalidation.
        # No absolute reopen, symlink following, directory enumeration, or
        # reading aliases, home, drvfs, credentials or other distributions.
        root = os.fstat(root_fd)
        if not _directory(root, root):
            raise _Refused("untrusted_root")
        with ExitStack() as stack:
            parent = root_fd
            chain = []
            parts = spec.path[1:].split("/")
            for leaf in parts[:-1]:
                before = _stat_at(parent, leaf)
                if not _directory(before, root):
                    raise _Refused("directory_type_owner_or_device_mismatch")
                fd = os.open(leaf, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC,
                             dir_fd=parent)
                stack.callback(os.close, fd)
                actual = os.fstat(fd)
                if not _directory(actual, root) or _identity(actual) != _identity(before):
                    raise _Refused("directory_replaced")
                chain.append((parent, leaf, fd, _identity(actual)))
                parent = fd
            leaf = parts[-1]
            before = _stat_at(parent, leaf)
            if not _file(before, root, spec):
                raise _Refused("file_type_owner_device_link_or_size_mismatch")
            fd = os.open(leaf, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_CLOEXEC,
                         dir_fd=parent)
            stack.callback(os.close, fd)
            opened = os.fstat(fd)
            if not _file(opened, root, spec) or _identity(opened) != _identity(before):
                raise _Refused("file_replaced_before_read")
            digest = _read_bounded(fd, spec)
            final = os.fstat(fd)
            last = _stat_at(parent, leaf)
            if (not _file(final, root, spec) or not _file(last, root, spec)
                    or _identity(opened) != _identity(final) or _identity(final) != _identity(last)):
                raise _Refused("file_changed_during_read")
            for ancestor, name, child, initial in reversed(chain):
                current, linked = os.fstat(child), _stat_at(ancestor, name)
                if (not _directory(current, root) or not _directory(linked, root)
                        or _identity(current) != initial or _identity(linked) != initial):
                    raise _Refused("ancestor_changed_during_read")
            if _identity(os.fstat(root_fd)) != _identity(root):
                raise _Refused("root_changed_during_read")
            if digest != spec.sha256:
                return ObjectObservation(spec.path, "HOLD", "sha256_mismatch")
            result = ObjectObservation(spec.path, "OBSERVED_ONLY", "matched",
                opened.st_size, digest, str(opened.st_dev)+":"+str(opened.st_ino),
                stat.S_IMODE(opened.st_mode), opened.st_nlink)
        return result
    except _Refused as exc:
        # Only internal fixed reason codes, never pathname/OS error payload.
        return ObjectObservation(spec.path, "HOLD", str(exc))
    except (OSError, UnicodeError, ValueError, OverflowError):
        return ObjectObservation(spec.path, "HOLD", "descriptor_or_read_uncertain")


def _compatibility(specs, observations):
    """Observed Artifact-format candidates, never a PF02 Plan or admission."""
    matched = (type(specs) is tuple and specs == PROFILE and len(observations) == len(PROFILE)
               and all(type(row) is ObjectObservation and row.status == "OBSERVED_ONLY" and row.path == spec.path
                       and type(row.size) is int and row.size == spec.size and row.sha256 == spec.sha256
                       and type(row.object_id) is str and re.fullmatch(r"[0-9]+:[0-9]+", row.object_id)
                       and type(row.mode) is int and not row.mode & 0o022
                       and type(row.link_count) is int and row.link_count == 1
                       for row, spec in zip(observations, PROFILE))
               and len({row.object_id for row in observations}) == len(PROFILE))
    artifacts = ()
    targets = ()
    if matched:
        role = {"PYTHON_ELF":"PYTHON", "CLI_ELF":"CLI", "ELF_DEP":"DEPENDENCY", "PY_SOURCE":"DEPENDENCY"}
        artifacts = tuple(sorted((Artifact(row.path[1:], role[spec.kind], row.object_id, row.sha256,
             row.size, tuple(dep[1:] for dep in _OBSERVED_EDGES[row.path]))
             for row, spec in zip(observations, PROFILE)), key=lambda row:row.path))
        targets = tuple((row.path, "/runtime/"+row.path) for row in artifacts)
    blockers = (
        "UNAUTHENTICATED_OBSERVED_PROFILE",
        "PT_INTERP_ABSOLUTE_LIB64_NOT_IN_RUNTIME_LAYOUT",
        "SONAME_AND_TRUE_ALIASES_UNRESOLVED",
        "PYTHON_STDLIB_PREFIX_AND_ABSOLUTE_LAYOUT_UNRESOLVED",
        "TRANSITIVE_RUNTIME_AND_MODULE_CLOSURE_UNPROVEN",
        "STABLE_READ_NOT_IMMUTABLE_STAGING",
        "WSL_SYSTEMD_USER_SESSION_WARNING_AND_CGROUP_CREATION_UNPROVEN",
        "ISOLATION_PERIMETER_UNPROVEN",
        "NO_QUALIFIED_OUTER_SUPERVISOR_AUTHORITY_OR_VERIFIER",
    )
    if not matched:
        blockers = ("PROFILE_INCOMPLETE_OR_MISMATCH",) + blockers
    return CompatibilityPlan("HOLD", artifacts, targets, OBSERVED_ALIASES, blockers, SCRATCH_BYTES,
                             False, "HOLD", "HOLD", "HOLD", "NO_NATIVE_ADMISSION")


def _inspect_specs(root_fd, specs):
    """Private seam for tests; reject unknown/duplicate/oversized requests."""
    if (type(specs) is not tuple or not 1 <= len(specs) <= min(MAX_ENTRIES, len(PROFILE))
            or not all(_valid_spec(row) for row in specs)
            or len({row.path for row in specs}) != len(specs)
            or sum(row.size+1 for row in specs) > MAX_TOTAL_BYTES or not _supported()):
        return DiagnosticReport(MODE, "HOLD",
            (ObjectObservation("<unapproved>", "HOLD", "invalid_or_oversized_profile"),),
            _compatibility((), ()))
    observations = []
    for spec in specs:
        row = _inspect_at(root_fd, spec)
        observations.append(row)
        if row.status != "OBSERVED_ONLY":
            break
    rows = tuple(observations)
    plan = _compatibility(specs, rows)
    status = "OBSERVED_ONLY" if plan.observed_artifacts else "HOLD"
    return DiagnosticReport(MODE, status, rows, plan)


def inspect_profile():
    """Only public inspector: fixed current POSIX root and exact 13 objects.

    Intentionally never called on a real runtime by this mission. Requires
    separate permission to collect a host diagnostic; even a full match is
    OBSERVED_ONLY and cannot authorize any workload.
    """
    if not _supported():
        return DiagnosticReport(MODE, "HOLD", (), _compatibility((), ()))
    try:
        with ExitStack() as stack:
            root = os.open("/", os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC)
            stack.callback(os.close, root)
            info = os.fstat(root)
            if info.st_uid != 0:
                raise _Refused("unexpected_public_root_owner")
            result = _inspect_specs(root, PROFILE)
        return result
    except OSError:
        return DiagnosticReport(MODE, "HOLD", (), _compatibility((), ()))
