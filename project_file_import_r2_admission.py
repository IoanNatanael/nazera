"""NZ676 versioned R2 *pre-bind* classification; no native listener authority.

This adapter is a private cooperating-host candidate, not an app route or
launcher. Existing R1 Server identity, app direct HOLD, pairing and routes
are not altered. Typed observations and synthetic owner receipts are not
physical source, namespace, browser, profile or consent authentication.
"""
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from enum import Enum
import hashlib
from pathlib import Path
import re
import stat
import sys
import threading
import time

VERSION = "R2_PREBIND_V1"
COMMIT = "b2487c00300f716b242d138c093619bc8744a4ed"
TREE = "52cb68a4e05951a682dd9e4dca069cae61dc1093"
MANIFEST_SHA256 = "52e3f7e898e3484b16803db20ee83737c394f3baf3ec73c3f1b71395152c417f"
ORIGIN = "http://127.0.0.1:8773"
ATTR = "_operator_import_r2_prebind"
ROOT = Path(__file__).resolve().parent
SEAMS = {
    "app.py": "f90d1a8612d24b05a98021ca008e2b29e5d8fe97d6f0d7e6d6ebc4daa510bc55",
    "project_file_import_rehearsal.py": "f0b5ae6501150737152f436ababbb2108c06003586a7ef3d7361d7fbd8161f93",
    "project_file_import_rehearsal_fixture.py": "7ed8eb0786a3d3c2468217de890159fc9c836362305c05eed9805472b3a170eb",
    "tools/operator_rehearsal/run_import.py": "9a7a3783c86d295437c1658cdbdb8d31a652840b8a26daf55776770524a14645",
}
MAX_RECORDS = 32
MAX_LIFETIME_NS = 300_000_000_000
MAX_OBSERVATION_NS = 2_000_000_000
CHECKS = ("source_bytes", "owner_current", "profile_fresh", "locks_current",
          "namespace_isolated", "egress_denied", "loopback_configured",
          "browser_clean", "browser_same_namespace", "port_available",
          "restricted_learning_off_free_only", "stop_clear", "consent_current")


class Evidence(Enum):
    VERIFIED = "VERIFIED"
    UNKNOWN = "UNKNOWN"
    FAILED = "FAILED"


@dataclass(frozen=True, slots=True)
class Identity:
    commit: str
    tree: str
    manifest_sha256: str
    owner_id: str
    profile_id: str
    lock_digest: str
    namespace_id: str
    browser_namespace_id: str
    browser_session_id: str
    browser_executable_sha256: str


@dataclass(frozen=True, slots=True)
class Plan:
    version: str
    identity: Identity
    case: str
    generation: str
    approval_id: str
    issued_ns: int
    expires_ns: int
    origin: str
    stop_latch: threading.Event = field(repr=False)


@dataclass(frozen=True, slots=True)
class Observation:
    plan: Plan = field(repr=False)
    identity: Identity
    observed_ns: int
    checks: tuple[Evidence, ...]


@dataclass(frozen=True, slots=True)
class ConsentReceipt:
    plan: Plan = field(repr=False)
    approval_id: str
    consumed_ns: int
    status: str


class Authority(ABC):
    """Separate trusted fixture port; no HTTP/caller-data conversion."""
    @abstractmethod
    def approved_plan(self): ...
    @abstractmethod
    def observe(self): ...
    @abstractmethod
    def consume(self, plan): ...


class PrebindServer:
    """Distinct identity marker only. No bind, listen, socket or handler."""
    pass


@dataclass(frozen=True, slots=True)
class Decision:
    status: str
    reason: str
    server: object = field(default=None, repr=False)
    operational_authority: bool = False
    live_bind_allowed: bool = False
    synthetic_only: bool = True


@dataclass
class _Record:
    server: PrebindServer
    plan: Plan
    owner: Authority
    marker: object
    phase: str = "CLASSIFIED"
    busy: bool = False
    receipt: ConsentReceipt | None = None
    observations: list = field(default_factory=list, repr=False)


class Denied(ValueError):
    pass


def need(ok):
    if not ok:
        raise Denied("HOLD")


def _hex(value, width):
    return type(value) is str and value != "0"*width and re.fullmatch(r"[a-f0-9]{%d}" % width, value)


def _identity(x):
    return (type(x) is Identity and type(x.commit) is str and type(x.tree) is str
            and x.commit == COMMIT and x.tree == TREE
            and type(x.manifest_sha256) is str and x.manifest_sha256 == MANIFEST_SHA256
            and all(_hex(v, 64) for v in (x.lock_digest, x.browser_executable_sha256))
            and all(_hex(v, 32) for v in (x.owner_id, x.profile_id, x.browser_session_id))
            and len({x.owner_id, x.profile_id, x.browser_session_id}) == 3
            and type(x.namespace_id) is str and re.fullmatch(r"net:\[[0-9]{1,20}\]", x.namespace_id)
            and type(x.browser_namespace_id) is str and x.browser_namespace_id == x.namespace_id)


def _plan(p, now):
    return (type(p) is Plan and type(now) is int and type(p.version) is str and p.version == VERSION and _identity(p.identity)
            and type(p.case) is str and p.case in ("A","B") and type(p.origin) is str and p.origin == ORIGIN
            and _hex(p.generation,32) and _hex(p.approval_id,32)
            and len({p.generation,p.approval_id,p.identity.owner_id,p.identity.profile_id,
                     p.identity.browser_session_id}) == 5
            and type(p.issued_ns) is int and type(p.expires_ns) is int
            and 0 < p.issued_ns <= now < p.expires_ns <= p.issued_ns+MAX_LIFETIME_NS
            and type(p.stop_latch) is threading.Event)


def _seam_parity():
    """Actual static current source seam equality, never imports app/R1."""
    try:
        for relative, expected in SEAMS.items():
            path = ROOT/relative
            before = path.lstat()
            need(path.resolve() == path and stat.S_ISREG(before.st_mode)
                 and before.st_nlink == 1 and 0 < before.st_size <= 1024*1024)
            with path.open("rb") as f:
                raw = f.read(before.st_size+1)
            key = lambda s: (s.st_dev,s.st_ino,s.st_mode,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
            need(key(path.lstat()) == key(before) and len(raw)==before.st_size
                 and hashlib.sha256(raw).hexdigest()==expected)
        return True
    except Exception:
        return False


def _marker(server):
    try:
        fields = object.__getattribute__(server,"__dict__")
        return fields.get(ATTR) if type(fields) is dict else None
    except (AttributeError,TypeError):
        return None


def _marker_present(server):
    try:
        fields = object.__getattribute__(server,"__dict__")
        return type(fields) is dict and ATTR in fields
    except (AttributeError,TypeError):
        return False


class Registry:
    """Short-lock classification and one-use consent, process-local only.

    Independent authority remains responsible for durable consent consumption.
    No callbacks under registry lock, no fallback after observed R2 intent.
    """
    def __init__(self):
        self._lock = threading.Lock()
        self._records = {}
        self._used = set()
        self._orphans = {}
        self._saturated = False

    def classify(self, server):
        with self._lock:
            if type(server) is PrebindServer or id(server) in self._records:
                return "R2_PREBIND_ONLY"
            if id(server) in self._orphans or _marker_present(server):
                if len(self._orphans)<MAX_RECORDS:
                    self._orphans[id(server)] = server
                else:
                    self._saturated = True
                return "R2_ORPHAN_HOLD"
            if self._saturated:
                return "R2_CLASSIFICATION_HOLD"
        # No import or call into R1, no type conversion, and no implication of
        # ordinary access. Actual existing R1 identity receives no R2 marker.
        r1 = sys.modules.get("project_file_import_rehearsal")
        if r1 is not None and type(server) is getattr(r1,"Server",None):
            return "R1_SOCKETLESS_UNCHANGED"
        return "OTHER_UNCLASSIFIED_NO_AUTHORITY"

    def _live(self, r):
        # Caller holds lock. No callbacks, filesystem, waits or socket.
        p = r.plan
        return (self._records.get(id(r.server)) is r and type(r.server) is PrebindServer
                and _marker(r.server) is r.marker and r.phase not in ("HOLD","REVOKED")
                and _plan(p,time.monotonic_ns()) and not p.stop_latch.is_set())

    def _hold(self,r):
        with self._lock:
            if r.phase != "REVOKED":
                r.phase = "HOLD"
            r.busy = False

    def _check(self,r):
        with self._lock:
            need(self._live(r) and r.busy)
        need(r.owner.approved_plan() is r.plan)
        with self._lock:
            need(self._live(r) and r.busy)
        observation = r.owner.observe()
        now=time.monotonic_ns()
        need(type(observation) is Observation and observation.plan is r.plan
             and _identity(observation.identity) and observation.identity == r.plan.identity
             and observation.identity is not r.plan.identity
             and type(observation.observed_ns) is int
             and r.plan.issued_ns <= observation.observed_ns <= now
             and now-observation.observed_ns <= MAX_OBSERVATION_NS
             and type(observation.checks) is tuple and len(observation.checks)==len(CHECKS)
             and all(type(x) is Evidence and x is Evidence.VERIFIED for x in observation.checks))
        with self._lock:
            need(self._live(r) and r.busy
                 and all(observation is not old and observation.identity is not old.identity
                         and observation.observed_ns >= old.observed_ns for old in r.observations))
            # Bounded observation list: no unbounded polling.
            need(len(r.observations)<8)
            r.observations.append(observation)

    def prepare(self, owner, plan):
        try:
            need(isinstance(owner,Authority) and _plan(plan,time.monotonic_ns()))
        except Exception:
            return Decision("HOLD","PLAN_INVALID")
        # Mark intent and reserve the attempt before any owner callback.
        server=PrebindServer()
        marker=object()
        record=_Record(server,plan,owner,marker,busy=True)
        with self._lock:
            keys={plan.generation,plan.approval_id,plan.identity.profile_id,
                  plan.identity.browser_session_id}
            if len(self._records)>=MAX_RECORDS or not self._used.isdisjoint(keys):
                return Decision("HOLD","REPLAY_OR_LIMIT")
            self._used.update(keys)
            setattr(server,ATTR,marker)
            self._records[id(server)]=record
        try:
            need(_seam_parity())
            self._check(record)
            self._check(record)
            with self._lock:
                need(self._live(record) and record.busy)
                now=time.monotonic_ns()
            receipt=owner.consume(plan)
            observed=time.monotonic_ns()
            need(type(receipt) is ConsentReceipt and receipt.plan is plan
                 and type(receipt.approval_id) is str and receipt.approval_id==plan.approval_id
                 and type(receipt.status) is str and receipt.status=="CONSUMED"
                 and type(receipt.consumed_ns) is int and now<=receipt.consumed_ns<=observed
                 and receipt.consumed_ns<plan.expires_ns)
            self._check(record)
            need(_seam_parity())
            with self._lock:
                need(self._live(record) and record.busy)
                record.receipt=receipt
                record.phase="PREBIND_READY"
                record.busy=False
            return Decision("PREBIND_READY_ONLY","NO_LIVE_BIND",server)
        except (Exception, KeyboardInterrupt):
            self._hold(record)
            return Decision("HOLD","PREBIND_OBSERVATION_OR_CONSENT",server)

    def recheck(self,server,owner):
        with self._lock:
            record=self._records.get(id(server))
            if record is None or record.server is not server:
                return Decision("HOLD","UNREGISTERED")
            if (record.owner is not owner or record.phase!="PREBIND_READY"
                    or record.busy or not self._live(record)):
                if record.phase!="REVOKED":
                    record.phase="HOLD"
                return Decision("HOLD","STALE_OR_BUSY",server)
            record.busy=True
        try:
            need(_seam_parity())
            self._check(record)
            with self._lock:
                need(self._live(record) and record.busy and type(record.receipt) is ConsentReceipt)
                record.busy=False
            return Decision("PREBIND_READY_ONLY","NO_LIVE_BIND",server)
        except (Exception, KeyboardInterrupt):
            self._hold(record)
            return Decision("HOLD","CURRENTNESS_LOST",server)

    def request_stop(self,server):
        with self._lock:
            record=self._records.get(id(server))
            if record is None or record.server is not server:
                return Decision("HOLD","UNREGISTERED")
            # This is the private prebind latch only, no live STOP persistence.
            record.plan.stop_latch.set()
            record.phase="REVOKED"
            record.busy=False
        return Decision("HOLD","PREBIND_STOP_LATCHED_NO_LIVE_STOP_PROOF",server)

    def request_bind(self,server):
        # Intentionally no effect even with a fully matched typed prebind.
        return Decision("HOLD","LIVE_R2_LIFECYCLE_NOT_QUALIFIED",server)


REGISTRY=Registry()
