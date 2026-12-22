"""NZ-055 PF02: synthetic Windows/WSL outer-supervisor contract, no launcher.

No OS, process, network, mount, privilege, or runtime operations are supplied.
PASS_SYNTHETIC validates only mutually bound abstract evidence.
"""
from dataclasses import dataclass
import re
from threading import RLock
from typing import Protocol
from uuid import UUID

from tools.external_boundary_contract import MAX_LIMIT_MS, MAX_TIME_MS
from tools.wsb_host_controller import Budget, Fence


CHECKS = ("O1", "O2", "O3", "O4", "O5", "O6")
MAX_ENTRIES = 128
MAX_IO = 65536
MAX_PROOF = 4096
MAX_OBJECT_BYTES = 1 << 30
SCRATCH_BYTES = 32 * 1024 * 1024
NAMESPACES = ("user", "mount", "pid", "net", "ipc", "uts", "cgroup")
RESOURCE_KINDS = ("scratch", "mounts", "proc", "namespaces", "objects", "domain", "stdio")
LEGACY_LAYOUT = "PF02_RUNTIME"
PF02_CANONICAL13 = "PF02_CANONICAL13"
CANONICAL_RESOURCE_KINDS = RESOURCE_KINDS + ("root", "aliases")

# Fixed NZ-063 observed profile. Checked against diagnostic.PROFILE and
# _OBSERVED_EDGES by regression tests (no reverse import).
CANONICAL_PROFILE = (
    ("usr/bin/python3.14", 7477160, "52e0a13e60a981d8c4b6478be2ba5176f69da07948a056bf49cf6f077e30cb41", "PYTHON_ELF", ("usr/lib/x86_64-linux-gnu/libm.so.6", "usr/lib/x86_64-linux-gnu/libz.so.1.3.1", "usr/lib/x86_64-linux-gnu/libexpat.so.1.11.2", "usr/lib/x86_64-linux-gnu/libc.so.6", "usr/lib/x86_64-linux-gnu/ld-linux-x86-64.so.2", "usr/lib/python3.14/encodings/__init__.py", "usr/lib/python3.14/encodings/aliases.py", "usr/lib/python3.14/encodings/utf_8.py", "usr/lib/python3.14/enum.py", "usr/lib/python3.14/signal.py", "usr/lib/python3.14/types.py")),
    ("usr/bin/gnutrue", 35288, "913a39cd38f353497086bcf317b12f91f93c23b51869cea763b8340b4f84cfd3", "CLI_ELF", ("usr/lib/x86_64-linux-gnu/libc.so.6", "usr/lib/x86_64-linux-gnu/ld-linux-x86-64.so.2")),
    ("usr/lib/x86_64-linux-gnu/ld-linux-x86-64.so.2", 254864, "8ca1a184ad6a9326fa2a9aca9b21e78ee73b74eaf2970ee92131e17b1ba531df", "ELF_DEP", ()),
    ("usr/lib/x86_64-linux-gnu/libm.so.6", 1198376, "5b6e6e88a31ee02d3b4587bdfe7a116a4cb21b941b1b3af09d03ff59b2212cb0", "ELF_DEP", ("usr/lib/x86_64-linux-gnu/libc.so.6", "usr/lib/x86_64-linux-gnu/ld-linux-x86-64.so.2")),
    ("usr/lib/x86_64-linux-gnu/libz.so.1.3.1", 121272, "27fa6c6cb94fb5b099ead61758a300dbc392d1dbf307fff6c16a9b8e57fdc9de", "ELF_DEP", ("usr/lib/x86_64-linux-gnu/libc.so.6",)),
    ("usr/lib/x86_64-linux-gnu/libexpat.so.1.11.2", 190808, "0bd45d6c5148372bb7b2ec1aa859f53f230937dfd90edc8bc1b82e4ce17bd3c6", "ELF_DEP", ("usr/lib/x86_64-linux-gnu/libc.so.6",)),
    ("usr/lib/x86_64-linux-gnu/libc.so.6", 2190608, "84039e504775f21108120293af37094656c586ae974c9b9b13aae26463e4a476", "ELF_DEP", ("usr/lib/x86_64-linux-gnu/ld-linux-x86-64.so.2",)),
    ("usr/lib/python3.14/encodings/__init__.py", 5945, "2b708410495acf12a6fad9d2de928dd89e567537c253eaa2b51aaae578e96c59", "PY_SOURCE", ()),
    ("usr/lib/python3.14/encodings/aliases.py", 15957, "e38fc524cc8b2355807921411c918c0d971419c4d6ba6147409785db42d257a3", "PY_SOURCE", ()),
    ("usr/lib/python3.14/encodings/utf_8.py", 1005, "ba0cac060269583523ca9506473a755203037c57d466a11aa89a30a5f6756f3d", "PY_SOURCE", ()),
    ("usr/lib/python3.14/enum.py", 85442, "982843c2dd6dbec992bfed44abe9ef5464be81876a180d977ccd1a69e26ec16d", "PY_SOURCE", ()),
    ("usr/lib/python3.14/signal.py", 2495, "0363c964c90ac0b3e515de5749205e6e6454051a1211058375d84d91eab6071a", "PY_SOURCE", ()),
    ("usr/lib/python3.14/types.py", 11459, "fcfdd1c5ae56a9c35f207743d774e236da0153bf78e6e4629193a8e0e9438a6b", "PY_SOURCE", ()),
)
CANONICAL_ROLES = {"PYTHON_ELF": "PYTHON", "CLI_ELF": "CLI",
                   "ELF_DEP": "DEPENDENCY", "PY_SOURCE": "DEPENDENCY"}


@dataclass(frozen=True)
class Artifact:
    path: str                  # canonical relative to the designated runtime root
    kind: str                  # PYTHON, CLI or DEPENDENCY
    object_id: str             # independently provisioned stable identity
    sha256: str
    size: int
    dependencies: tuple[str, ...]
    profile_kind: str | None = None  # exact NZ-063 kind for canonical layout only


@dataclass(frozen=True)
class Plan:
    run_id: str
    root_id: str
    supervisor_id: str
    linux_source_id: str
    artifacts: tuple[Artifact, ...]
    layout: str = LEGACY_LAYOUT


@dataclass(frozen=True)
class PinnedObject:
    artifact: Artifact
    root_id: str
    regular: bool
    link_count: int
    within_root: bool
    hash_verified: bool
    pinned: bool


@dataclass(frozen=True)
class Manifest:
    root_id: str
    objects: tuple[PinnedObject, ...]
    complete: bool
    dependency_closure_verified: bool
    foreign_objects_absent: bool


@dataclass(frozen=True)
class Request:
    plan: Plan
    fence: Fence
    armed_ms: int
    work_until_ms: int
    cleanup_until_ms: int
    deadline_ms: int
    io_limit: int = MAX_IO


@dataclass(frozen=True)
class Preflight:
    request: Request
    source_id: str
    checked_ms: int
    manifest: Manifest
    pin_token: str
    proof: bytes
    layout_evidence: "CanonicalLayout | None" = None


@dataclass(frozen=True)
class SupervisorReceipt:
    request: Request
    preflight: Preflight
    source_id: str
    effect_started_ms: int
    work_finished_ms: int
    cleanup_started_ms: int
    cleanup_finished_ms: int
    stdout_bytes: int
    stderr_bytes: int
    captures_complete: bool
    timed_out: bool
    exit_code: int
    fence_consumed_at_effect: bool
    manifest_enforced_before_runtime: bool
    isolation_enforced_before_runtime: bool
    init_host_pid: int
    init_identity: str
    domain_id: str
    pid_namespace_id: str
    proof: bytes
    layout_enforced_before_runtime: bool = False


@dataclass(frozen=True)
class Mount:
    kind: str
    source_id: str
    target: str
    read_only: bool
    limit_bytes: int


@dataclass(frozen=True)
class Alias:
    path: str
    relative_target: str
    resolved_target: str


# Only these exact literal relative symlinks are permitted; no caller path
# normalization, generic targets or host-path resolution.
CANONICAL_ALIASES = (
    Alias("/lib", "usr/lib", "/usr/lib"),
    Alias("/lib64/ld-linux-x86-64.so.2", "../usr/lib/x86_64-linux-gnu/ld-linux-x86-64.so.2",
          "/usr/lib/x86_64-linux-gnu/ld-linux-x86-64.so.2"),
    Alias("/usr/bin/true", "gnutrue", "/usr/bin/gnutrue"),
    Alias("/usr/lib/x86_64-linux-gnu/libexpat.so.1", "libexpat.so.1.11.2",
          "/usr/lib/x86_64-linux-gnu/libexpat.so.1.11.2"),
    Alias("/usr/lib/x86_64-linux-gnu/libz.so.1", "libz.so.1.3.1",
          "/usr/lib/x86_64-linux-gnu/libz.so.1.3.1"),
)


@dataclass(frozen=True)
class CanonicalLayout:
    layout: str
    root_mount_id: str
    minimal_root: bool
    read_only_root: bool
    aliases: tuple[Alias, ...]
    alias_enumeration_complete: bool


@dataclass(frozen=True)
class Namespace:
    kind: str
    sandbox_id: str
    host_id: str


@dataclass(frozen=True)
class Isolation:
    namespaces: tuple[Namespace, ...]
    namespace_enumeration_complete: bool
    mount_enumeration_complete: bool
    maintained_through_exit: bool
    own_proc: bool
    uid: int
    gid: int
    supplementary_groups: tuple[int, ...]
    no_new_privs: bool
    capabilities: tuple[int, ...]  # effective/permitted/inheritable/bounding/ambient
    network_enumeration_complete: bool
    network_devices: tuple[str, ...]  # no device or loopback only, down
    loopback_down: bool
    routes_absent: bool
    socket_creation_blocked: bool
    socket_enumeration_complete: bool
    sockets_absent: bool
    windows_interop_blocked: bool
    interop_enumeration_complete: bool
    interop_absent: bool
    fd_enumeration_complete: bool
    fds: tuple[int, ...]
    stdio_bounded: bool
    credential_inheritance_blocked: bool
    credential_enumeration_complete: bool
    credentials_absent: bool
    host_mounts_absent: bool
    extra_devices_absent: bool


@dataclass(frozen=True)
class Tree:
    domain_id: str
    pid_namespace_id: str
    init_host_pid: int
    init_identity: str
    init_namespace_pid: int
    contained_before_runtime: bool
    exclusive_domain: bool
    whole_tree_accounted: bool
    init_exited: bool
    init_reaped: bool
    all_members_reaped: bool
    remaining: int


@dataclass(frozen=True)
class Resource:
    kind: str
    identity: str
    owner: str
    members: tuple[str, ...]  # exact identities accounted for in this category
    released: bool
    remaining: int


@dataclass(frozen=True)
class Resources:
    rows: tuple[Resource, ...]
    complete: bool
    only_owned_cleanup: bool
    scratch_limit_bytes: int
    scratch_peak_bytes: int


@dataclass(frozen=True)
class LinuxReport:
    request: Request
    supervisor: SupervisorReceipt
    source_id: str
    observed_ms: int
    manifest: Manifest
    pin_token: str
    pinned_through_cleanup: bool
    mounts: tuple[Mount, ...]
    isolation: Isolation
    tree: Tree
    resources: Resources
    proof: bytes
    layout_evidence: CanonicalLayout | None = None
    layout_maintained_through_exit: bool = False


class SessionAuthority(Protocol):
    """Bounded single-use claim, consumed durably even on uncertain response.

    Reuses Fence semantics, not the WSB transport. Implementations must deny
    after lost trust/restart; a real persistent/antirollback authority is HOLD.
    Claim/hold must independently honor the absolute deadlines.
    """
    def claim(self, run_id: str, deadline_ms: int) -> Fence | None: ...
    def latch_hold(self, run_id: str, deadline_ms: int) -> bool: ...


class OuterSupervisor(Protocol):
    """External Windows/WSL supervision boundary, no native implementation.

    Atomically validate/consume live fence and exact fixed cuts at the effect
    boundary; refuse with zero runtime effects on stale/uncertain authority.
    Authenticate pinned preflight and enforce exact manifest, mounts and
    isolation BEFORE any runtime execution. Own independent cleanup budget:
    no attempt after work cutoff; stop/reap/account own domain by cleanup
    cutoff, no extended deadline or retry. Bound I/O during capture, even if
    child or native calls stall. If any capability absent, do not launch.
    """
    def run(self, request: Request, preflight: Preflight) -> SupervisorReceipt: ...


class IndependentLinuxEvidence(Protocol):
    """Separately sourced bounded Linux evidence, not supervisor self-report.

    Preflight must be read-only and preserve stable objects; report must
    account for exact run/domain/namespace, not infer negatives from paths.
    """
    def preflight(self, request: Request) -> Preflight: ...
    def observe(self, request: Request, receipt: SupervisorReceipt) -> LinuxReport: ...


class ProofVerifier(Protocol):
    """Independent authenticated provenance/qualification, read-only bounded.

    No real implementation supplied. Opaque bytes/booleans are not proofs on
    their own. Verify that ports are qualified for exactly this request before
    an effect, and that evidence is independent, authentic and bound.
    """
    def authorize(self, supervisor: OuterSupervisor, linux: IndependentLinuxEvidence,
                  request: Request, preflight: Preflight) -> bool: ...
    def verify_supervisor(self, request: Request, receipt: SupervisorReceipt) -> bool: ...
    def verify_linux(self, request: Request, report: LinuxReport) -> bool: ...


def _int(value, minimum=0, maximum=MAX_TIME_MS):
    return type(value) is int and minimum <= value <= maximum


def _uuid(value):
    try:
        return type(value) is str and len(value) == 36 and str(UUID(value)) == value and UUID(value).int != 0
    except (ValueError, AttributeError, TypeError):
        return False


def _token(value):
    return type(value) is str and re.fullmatch(r"[A-Za-z0-9_.:-]{1,128}", value) is not None


def _digest(value):
    return type(value) is str and re.fullmatch(r"[a-f0-9]{64}", value) is not None


def _proof(value):
    return type(value) is bytes and 1 <= len(value) <= MAX_PROOF


def _path(value):
    return (type(value) is str and 1 <= len(value) <= 256
            and all(part not in ("", ".", "..") and
                    re.fullmatch(r"[A-Za-z0-9_.-]{1,128}", part)
                    for part in value.split("/")))


def _plan_ok(plan):
    if (type(plan) is not Plan or not _uuid(plan.run_id)
            or not all(_token(x) for x in (plan.root_id, plan.supervisor_id, plan.linux_source_id))
            or len({plan.root_id, plan.supervisor_id, plan.linux_source_id}) != 3
            or type(plan.layout) is not str or plan.layout not in (LEGACY_LAYOUT, PF02_CANONICAL13)
            or type(plan.artifacts) is not tuple or not 2 <= len(plan.artifacts) <= MAX_ENTRIES):
        return False
    rows = {}
    objects = set()
    roots = []
    kinds = []
    for row in plan.artifacts:
        if (type(row) is not Artifact or not _path(row.path) or row.path in rows
                or type(row.kind) is not str or row.kind not in ("PYTHON", "CLI", "DEPENDENCY")
                or not _token(row.object_id) or row.object_id in objects
                or row.object_id == plan.root_id or not _digest(row.sha256)
                or not _int(row.size, 1, MAX_OBJECT_BYTES)
                or type(row.dependencies) is not tuple or len(row.dependencies) > MAX_ENTRIES
                or not all(_path(x) for x in row.dependencies)
                or len(set(row.dependencies)) != len(row.dependencies)):
            return False
        rows[row.path] = row
        objects.add(row.object_id)
        if row.kind != "DEPENDENCY":
            roots.append(row.path)
            kinds.append(row.kind)
    if sorted(kinds) != ["CLI", "PYTHON"]:
        return False
    if plan.layout == PF02_CANONICAL13:
        expected = tuple(sorted((path, size, digest, kind, deps, CANONICAL_ROLES[kind])
                                for path, size, digest, kind, deps in CANONICAL_PROFILE))
        actual = tuple((row.path, row.size, row.sha256, row.profile_kind, row.dependencies, row.kind)
                       for row in plan.artifacts)
        if (any(type(row.profile_kind) is not str for row in plan.artifacts) or actual != expected
                or objects & {prefix + plan.run_id for prefix in
                              ("root:", "scratch:", "mounts:", "objects:", "aliases:", "namespaces:", "stdio:")}):
            return False
    elif any(row.profile_kind is not None for row in plan.artifacts):
        return False
    # Fixed sorted canonical manifest; no path can be both file and ancestor.
    if tuple(rows) != tuple(sorted(rows)):
        return False
    if any("/".join(parts[:i]) in rows for path in rows
           for parts in [path.split("/")] for i in range(1, len(parts))):
        return False
    if any(dep not in rows for row in rows.values() for dep in row.dependencies):
        return False
    seen, pending = set(), list(roots)
    while pending:
        path = pending.pop()
        if path not in seen:
            seen.add(path)
            pending.extend(rows[path].dependencies)
    return seen == set(rows)


def _manifest_ok(plan, report):
    return (type(report) is Manifest and report.root_id == plan.root_id
            and report.complete is True and report.dependency_closure_verified is True
            and report.foreign_objects_absent is True and type(report.objects) is tuple
            and len(report.objects) == len(plan.artifacts)
            and all(type(obj) is PinnedObject and type(obj.artifact) is Artifact
                    and type(obj.artifact.size) is int and type(obj.artifact.dependencies) is tuple
                    and obj.artifact == expected
                    and (plan.layout != PF02_CANONICAL13 or
                         (type(obj.artifact.profile_kind) is str
                          and all(type(v) is str for v in (obj.artifact.path, obj.artifact.kind,
                              obj.artifact.object_id, obj.artifact.sha256, *obj.artifact.dependencies))))
                    and obj.root_id == plan.root_id and obj.regular is True
                    and _int(obj.link_count, 1, 1) and obj.within_root is True
                    and obj.hash_verified is True and obj.pinned is True
                    for obj, expected in zip(report.objects, plan.artifacts)))


def _layout_ok(plan, layout):
    if plan.layout == LEGACY_LAYOUT:
        return layout is None
    return (plan.layout == PF02_CANONICAL13 and type(layout) is CanonicalLayout
            and type(layout.layout) is str and layout.layout == PF02_CANONICAL13
            and type(layout.root_mount_id) is str and layout.root_mount_id == "root:" + plan.run_id
            and layout.minimal_root is True and layout.read_only_root is True
            and layout.alias_enumeration_complete is True
            and type(layout.aliases) is tuple and len(layout.aliases) == len(CANONICAL_ALIASES)
            and all(type(a) is Alias and all(type(v) is str for v in
                    (a.path, a.relative_target, a.resolved_target)) and a == b
                    for a, b in zip(layout.aliases, CANONICAL_ALIASES)))


def _mounts(plan, pid_namespace):
    canonical = plan.layout == PF02_CANONICAL13
    prefix = "/" if canonical else "/runtime/"
    fixed = [Mount("FILE", row.object_id, prefix + row.path, True, 0)
             for row in plan.artifacts]
    if canonical:
        fixed.append(Mount("ROOT", "root:" + plan.run_id, "/", True, 0))
    fixed += [Mount("SCRATCH", "scratch:" + plan.run_id, "/scratch", False, SCRATCH_BYTES),
              Mount("PROC", pid_namespace, "/proc", True, 0)]
    return tuple(sorted(fixed, key=lambda row: row.target))


def _mount_ok(plan, pid_namespace, mounts, layout=None):
    expected = _mounts(plan, pid_namespace)
    return (_layout_ok(plan, layout) and type(mounts) is tuple and len(mounts) == len(expected)
            and (plan.layout != PF02_CANONICAL13 or
                 len({x.source_id for x in expected}) == len(expected))
            and all(type(x) is Mount and type(x.read_only) is bool
                    and type(x.limit_bytes) is int and x == y for x,y in zip(mounts, expected)))


def _isolation_ok(report, pid_namespace):
    if (type(report) is not Isolation or type(report.namespaces) is not tuple
            or len(report.namespaces) != len(NAMESPACES)):
        return False
    ids, hosts = set(), set()
    for kind, ns in zip(NAMESPACES, report.namespaces):
        if (type(ns) is not Namespace or ns.kind != kind or not _token(ns.sandbox_id)
                or not _token(ns.host_id) or ns.sandbox_id == ns.host_id
                or ns.sandbox_id in ids or ns.host_id in hosts
                or (kind == "pid" and ns.sandbox_id != pid_namespace)):
            return False
        ids.add(ns.sandbox_id)
        hosts.add(ns.host_id)
    if ids & hosts:
        return False
    return (
        all(value is True for value in (
            report.namespace_enumeration_complete, report.mount_enumeration_complete,
            report.maintained_through_exit, report.own_proc, report.no_new_privs,
            report.network_enumeration_complete, report.loopback_down, report.routes_absent,
            report.socket_creation_blocked, report.socket_enumeration_complete, report.sockets_absent,
            report.windows_interop_blocked, report.interop_enumeration_complete, report.interop_absent,
            report.fd_enumeration_complete, report.stdio_bounded,
            report.credential_inheritance_blocked, report.credential_enumeration_complete,
            report.credentials_absent, report.host_mounts_absent, report.extra_devices_absent))
        and _int(report.uid, 1, 2**32-2) and _int(report.gid, 1, 2**32-2)
        and type(report.supplementary_groups) is tuple and not report.supplementary_groups
        and type(report.capabilities) is tuple and len(report.capabilities) == 5
        and all(_int(x, 0, 0) for x in report.capabilities)
        and type(report.network_devices) is tuple and report.network_devices in ((), ("lo",))
        and type(report.fds) is tuple and len(report.fds) == 3
        and all(type(x) is int for x in report.fds) and report.fds == (0, 1, 2))


def _tree_ok(tree, supervisor):
    return (type(tree) is Tree and tree.domain_id == supervisor.domain_id
            and tree.pid_namespace_id == supervisor.pid_namespace_id
            and _int(tree.init_host_pid, 1, 2**31-1)
            and tree.init_host_pid == supervisor.init_host_pid
            and tree.init_identity == supervisor.init_identity and _int(tree.init_namespace_pid, 1, 1)
            and all(x is True for x in (tree.contained_before_runtime, tree.exclusive_domain,
                tree.whole_tree_accounted, tree.init_exited, tree.init_reaped, tree.all_members_reaped))
            and _int(tree.remaining, 0, 0))


def _resources_ok(resources, request, supervisor, isolation, layout=None):
    kinds = CANONICAL_RESOURCE_KINDS if request.plan.layout == PF02_CANONICAL13 else RESOURCE_KINDS
    if (type(resources) is not Resources or resources.complete is not True
            or resources.only_owned_cleanup is not True
            or not _int(resources.scratch_limit_bytes, SCRATCH_BYTES, SCRATCH_BYTES)
            or not _int(resources.scratch_peak_bytes, 0, SCRATCH_BYTES)
            or type(resources.rows) is not tuple or len(resources.rows) != len(kinds)
            or not _layout_ok(request.plan, layout)):
        return False
    run = request.plan.run_id
    expected = {"scratch": "scratch:"+run, "domain": supervisor.domain_id,
                "proc": supervisor.pid_namespace_id, "mounts": "mounts:"+run,
                "namespaces": "namespaces:"+run, "objects": "objects:"+run, "stdio": "stdio:"+run}
    members = {
        "scratch": ("scratch:"+run,), "domain": (supervisor.domain_id,),
        "proc": (supervisor.pid_namespace_id,),
        "mounts": tuple(x.target for x in _mounts(request.plan, supervisor.pid_namespace_id)),
        "namespaces": tuple(x.sandbox_id for x in isolation.namespaces),
        "objects": tuple(x.object_id for x in request.plan.artifacts),
        "stdio": ("fd:0", "fd:1", "fd:2"),
    }
    if request.plan.layout == PF02_CANONICAL13:
        expected.update(root="root:"+run, aliases="aliases:"+run)
        members.update(root=("root:"+run,), aliases=tuple(a.path for a in CANONICAL_ALIASES))
    return (len(set(expected.values())) == len(expected)
            and all(type(row) is Resource and row.kind == kind and row.identity == expected[kind]
                    and row.owner == run and type(row.members) is tuple and row.members == members[kind]
                    and row.released is True and _int(row.remaining, 0, 0)
                    for kind, row in zip(kinds, resources.rows)))


class _Hold(Exception):
    pass


class Runner:
    """One-use synthetic lifecycle; missing/late/uncertain evidence is HOLD.

    Ports are not security boundaries against malicious in-process Python.
    No production gateway, qualified trust anchor or real evidence source.
    """
    def __init__(self, clock, authority: SessionAuthority | None = None,
                 supervisor: OuterSupervisor | None = None,
                 linux: IndependentLinuxEvidence | None = None,
                 verifier: ProofVerifier | None = None):
        self._clock, self._authority, self._supervisor = clock, authority, supervisor
        self._linux, self._verifier = linux, verifier
        self._lock = RLock()
        self._used = False
        self._held = False
        self._last = None

    def _now(self):
        value = self._clock()
        if not _int(value) or (self._last is not None and value < self._last):
            raise _Hold("clock uncertain")
        self._last = value
        return value

    def _before(self, limit):
        value = self._now()
        if self._held or value >= limit:
            raise _Hold("deadline exhausted")
        return value

    @staticmethod
    def _result(checks, hold_recorded=False):
        return {"verdict": "PASS_SYNTHETIC" if all(v == "PASS" for v in checks.values()) else "HOLD",
                "checks": dict(checks), "mode": "SYNTHETIC_ONLY",
                "physical_boundary": "HOLD_EXTERNAL_BOUNDARY",
                "native_admission": "NO_NATIVE_ADMISSION",
                "hold_recorded": hold_recorded}

    def run(self, plan, budget):
        checks = dict.fromkeys(CHECKS, "HOLD")
        if not self._lock.acquire(blocking=False):
            return self._result(checks)
        try:
            if self._used:
                self._held = True
                return self._result(checks)
            self._used = True  # burn before any port access
            deadline = None
            try:
                # The only earlier actions are local lock/state and trusted
                # monotonic clock. Arm before validation/claim/preflight/I/O.
                armed = self._now()
                if (type(budget) is not Budget or not budget.approved()
                        or budget.total_ms > MAX_LIMIT_MS
                        or not _int(armed + budget.total_ms)):
                    raise _Hold("invalid budget")
                deadline = armed + budget.total_ms
                cleanup_until = deadline - budget.confirm_ms
                work_until = cleanup_until - budget.stop_ms
                if (not _plan_ok(plan) or self._authority is None or self._supervisor is None
                        or self._linux is None or self._verifier is None):
                    raise _Hold("unqualified plan or ports")
                self._before(work_until)
                fence = self._authority.claim(plan.run_id, work_until)
                self._before(work_until)
                if (type(fence) is not Fence or fence.instance_id != plan.run_id
                        or not _uuid(fence.token) or fence.token == plan.run_id):
                    raise _Hold("admission unavailable")
                request = Request(plan, fence, armed, work_until, cleanup_until, deadline)
                sent = self._before(work_until)
                pre = self._linux.preflight(request)
                received = self._before(work_until)
                if (type(pre) is not Preflight or pre.request != request
                        or pre.source_id != plan.linux_source_id or not _int(pre.checked_ms)
                        or not sent <= pre.checked_ms <= received or not _token(pre.pin_token)
                        or not _proof(pre.proof) or not _manifest_ok(plan, pre.manifest)
                        or not _layout_ok(plan, pre.layout_evidence)):
                    raise _Hold("manifest preflight uncertain")
                if self._verifier.authorize(self._supervisor, self._linux, request, pre) is not True:
                    raise _Hold("independent gateway/provenance authorization absent")
                sent = self._before(work_until)
                sup = self._supervisor.run(request, pre)
                received = self._before(cleanup_until)
                if (type(sup) is not SupervisorReceipt or sup.request != request
                        or sup.preflight is not pre or sup.source_id != plan.supervisor_id
                        or not _proof(sup.proof)
                        or not all(_int(t) for t in (sup.effect_started_ms, sup.work_finished_ms,
                                                     sup.cleanup_started_ms, sup.cleanup_finished_ms))
                        or not sent <= sup.effect_started_ms <= sup.work_finished_ms <= sup.cleanup_started_ms
                               < work_until < cleanup_until
                        or not sup.cleanup_started_ms <= sup.cleanup_finished_ms <= received < cleanup_until
                        or not _int(sup.stdout_bytes, 0, MAX_IO) or not _int(sup.stderr_bytes, 0, MAX_IO)
                        or sup.stdout_bytes + sup.stderr_bytes > request.io_limit
                        or sup.captures_complete is not True or sup.timed_out is not False
                        or not _int(sup.exit_code, 0, 0)
                        or sup.fence_consumed_at_effect is not True
                        or sup.manifest_enforced_before_runtime is not True
                        or sup.isolation_enforced_before_runtime is not True
                        or (plan.layout == PF02_CANONICAL13 and sup.layout_enforced_before_runtime is not True)
                        or not _int(sup.init_host_pid, 1, 2**31-1)
                        or not all(_token(x) for x in (sup.init_identity, sup.domain_id, sup.pid_namespace_id))
                        or len({sup.init_identity, sup.domain_id, sup.pid_namespace_id}) != 3):
                    raise _Hold("outer supervisor evidence uncertain")
                if self._verifier.verify_supervisor(request, sup) is not True:
                    raise _Hold("unverified outer supervisor")
                self._before(cleanup_until)
                checks["O6"] = "PASS"  # synthetic fence consumption only
                sent = self._before(deadline)
                obs = self._linux.observe(request, sup)
                received = self._before(deadline)
                if (type(obs) is not LinuxReport or obs.request != request or obs.supervisor is not sup
                        or obs.source_id != plan.linux_source_id or obs.source_id == sup.source_id
                        or not _int(obs.observed_ms) or not sup.cleanup_finished_ms <= sent <= obs.observed_ms <= received
                        or not _proof(obs.proof) or self._verifier.verify_linux(request, obs) is not True):
                    raise _Hold("independent evidence uncertain")
                self._before(deadline)
                checks["O2"] = "PASS" if (obs.pin_token == pre.pin_token
                    and obs.pinned_through_cleanup is True and _manifest_ok(plan, obs.manifest)
                    and obs.manifest == pre.manifest and obs.layout_evidence == pre.layout_evidence
                    and (obs.layout_maintained_through_exit is True if plan.layout == PF02_CANONICAL13
                         else obs.layout_maintained_through_exit is False)
                    and _mount_ok(plan, sup.pid_namespace_id, obs.mounts, obs.layout_evidence)) else "HOLD"
                checks["O3"] = "PASS" if (_isolation_ok(obs.isolation, sup.pid_namespace_id)
                    and checks["O2"] == "PASS") else "HOLD"
                checks["O4"] = "PASS" if _tree_ok(obs.tree, sup) and checks["O3"] == "PASS" else "HOLD"
                checks["O5"] = "PASS" if (checks["O4"] == "PASS"
                    and _resources_ok(obs.resources, request, sup, obs.isolation, obs.layout_evidence)) else "HOLD"
                self._before(deadline)
                checks["O1"] = "PASS"
                if all(value == "PASS" for value in checks.values()):
                    return self._result(checks)
                raise _Hold("mandatory evidence missing")
            except BaseException as exc:
                self._held = True  # local latch BEFORE potential hold I/O
                # No late blocking hold request. A consumed admission must
                # remain non-reusable even if this local write cannot occur.
                recorded = False
                try:
                    if (deadline is not None and type(plan) is Plan and _uuid(plan.run_id)
                            and self._authority is not None and self._now() < deadline):
                        recorded = self._authority.latch_hold(plan.run_id, deadline) is True
                        recorded = recorded and self._now() < deadline
                except Exception:
                    recorded = False
                if all(v == "PASS" for v in checks.values()):
                    checks["O1"] = "HOLD"
                if not isinstance(exc, Exception):
                    raise
                return self._result(checks, recorded)
        finally:
            self._lock.release()
