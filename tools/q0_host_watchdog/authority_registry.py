"""NZ365: research-only persistent implementation of NZ361's authority port.

No native adapter, VM operation, provisioning, registry creation or operational
permission. A trusted out-of-process verifier and protected namespace are
prerequisites, not supplied by this module. The POSIX storage checks here are
supplementary synthetic-test checks, not a Windows protection implementation.
"""
from abc import ABC, abstractmethod
from contextlib import contextmanager, closing
from dataclasses import dataclass, asdict
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import stat
import threading
import time
import uuid

from watchdog import ProtectedAuthority, Plan, Fence, StopLatch, Hold, need, digest, hexpin

MAX_ROWS = 128
MAX_DB = 2 * 1024 * 1024
MAX_JSON = 4096
MAX_NS = 2**63 - 1
BUSY_SECONDS = 0.050
REASONS = frozenset(("DEADLINE", "OBSERVATION_LOST", "OBSERVATION_INVALID",
                     "STOP", "CONTROLLER_DEAD"))

# Schema is known exactly. Initialization is deliberately absent from the
# registry. Only the test fixture provisions a new private DB.
SCHEMA = (
    "CREATE TABLE header (registry_id TEXT PRIMARY KEY, config_pin TEXT NOT NULL, epoch_pin TEXT NOT NULL, authority_pin TEXT NOT NULL)",
    "CREATE TABLE spent (run_id TEXT PRIMARY KEY, fence_id TEXT NOT NULL UNIQUE, challenge TEXT NOT NULL UNIQUE, vm_guid TEXT NOT NULL UNIQUE, approval TEXT NOT NULL UNIQUE, plan_pin TEXT NOT NULL UNIQUE, payload TEXT NOT NULL, record_pin TEXT NOT NULL UNIQUE)",
    "CREATE TABLE stopped (run_id TEXT PRIMARY KEY REFERENCES spent(run_id), payload TEXT NOT NULL, record_pin TEXT NOT NULL UNIQUE)",
    *("CREATE TRIGGER " + table + "_" + op.lower() + " BEFORE " + op +
      " ON " + table + " BEGIN SELECT RAISE(ABORT, 'append_only'); END"
      for table in ("header", "spent", "stopped") for op in ("UPDATE", "DELETE")),
)
SCHEMA_OBJECTS = {s.split()[2]: s for s in SCHEMA}


@dataclass(frozen=True)
class StorageAnchor:
    """Returned by independent authority, never obtained from a model/request.

    root/db identity is from independent protected namespace evidence. This
    POSIX prototype verifies device/inode/uid only as supplemental checks.
    """
    root: str
    root_id: tuple
    db_id: tuple
    registry_id: str
    config_pin: str
    epoch_pin: str
    authority_pin: str


@dataclass(frozen=True)
class VerifiedReadiness:
    """Typed output of trusted verifier after independent observation.

    The verifier must verify authentic approval, exact plan/source/config,
    protected principal/owner/epoch, controller and watchdog process identities,
    and challenge-bound readiness; a digest or caller assertion is not proof.
    BOOTSTRAP is a distinct post-consume observation of the live armed watchdog,
    exact Off VM ownership/config and absence of unresolved external effects.
    """
    phase: str
    plan_pin: str
    anchor_pin: str
    challenge: str
    fence_pin: str | None
    watchdog_identity: str
    watchdog_pid: int
    watchdog_creation_id: int
    controller_pid: int
    controller_creation_id: int
    observed_ns: int
    expires_ns: int
    evidence_pin: str


class IndependentVerifier(ABC):
    """External protected dependency. No implementation shipped here.

    Returned values are assertions of an independently verified external
    authority, NOT a mechanism that verifies signatures or ACLs in Python.
    Implementations must reject unknown/spent/uncertain approvals and rotated
    or rolled-back storage; never issue a replacement after ambiguous effect.
    The verifier is selected by the trusted bootstrap, not by a caller.
    """
    @abstractmethod
    def protected_storage(self) -> StorageAnchor: ...

    @abstractmethod
    def verify_readiness(self, plan, challenge, phase, fence_pin) -> VerifiedReadiness: ...


@dataclass(frozen=True)
class Projection:
    plan_pin: str
    fence_pin: str
    bootstrap_evidence_pin: str
    observed_ns: int
    status: str = "CONSISTENT_PREBOOT_EVIDENCE_ONLY"
    operational_authority: bool = False
    native_qualified: bool = False


def canonical(obj):
    s = json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True,
                   allow_nan=False)
    need(len(s) <= MAX_JSON, "record_bound")
    return s


def pin(s):
    return hashlib.sha256(s.encode("ascii")).hexdigest()


def exact_json(raw):
    need(type(raw) is str and len(raw) <= MAX_JSON, "record_bound")
    x = json.loads(raw)
    need(canonical(x) == raw, "record_encoding")
    return x


def int_range(x, low, high):
    return type(x) is int and low <= x <= high


def _check_anchor(a):
    need(type(a) is StorageAnchor and type(a.root) is str and 0 < len(a.root) <= 1024
         and all(hexpin(x,64) for x in (a.registry_id,a.config_pin,a.epoch_pin,a.authority_pin)),
         "protected_storage_required")
    need(all(type(v) is tuple and len(v)==3 and
             all(int_range(x,0,2**64-1) for x in v) and v[1]>0
             for v in (a.root_id,a.db_id)), "storage_identity")
    root = Path(a.root)
    need(os.name == "posix" and root.is_absolute() and
         str(root.resolve(strict=True)) == str(root) == a.root, "unsupported_root")
    db = root / "authority.sqlite"
    for path, want, kind in ((root,a.root_id,stat.S_ISDIR),(db,a.db_id,stat.S_ISREG)):
        s = path.lstat()
        need(kind(s.st_mode) and not stat.S_ISLNK(s.st_mode) and
             (s.st_dev,s.st_ino,s.st_uid)==want and s.st_uid==os.geteuid()
             and not s.st_mode & 0o077 and
             (path==root or (s.st_nlink==1 and 0<s.st_size<=MAX_DB)), "storage_identity")
    return db


def _plan(plan):
    need(type(plan) is Plan, "plan_type")
    plan.validate()
    need(plan.confirm_deadline_ns <= MAX_NS, "clock_range")


def _readiness(p, plan, a, challenge, phase, fence_pin, now):
    need(type(p) is VerifiedReadiness and p.phase==phase and
         p.plan_pin==digest(plan) and p.anchor_pin==digest(a) and
         p.challenge==challenge and p.fence_pin==fence_pin and
         hexpin(p.evidence_pin,64) and p.watchdog_identity==plan.watchdog_identity_sha256
         and int_range(p.watchdog_pid,1,2**32-1) and p.watchdog_pid!=plan.controller_pid
         and int_range(p.watchdog_creation_id,1,2**64-1)
         and int_range(p.controller_pid,1,2**32-1) and p.controller_pid==plan.controller_pid
         and int_range(p.controller_creation_id,1,2**64-1)
         and p.controller_creation_id==plan.controller_creation_id, "readiness_binding")
    need(int_range(now,0,MAX_NS) and int_range(p.observed_ns,0,MAX_NS)
         and int_range(p.expires_ns,0,MAX_NS) and
         plan.armed_ns<=p.observed_ns<=now<p.expires_ns<=plan.stop_deadline_ns
         and now-p.observed_ns<plan.heartbeat_ns
         and p.expires_ns-p.observed_ns<=plan.heartbeat_ns, "readiness_expired")


def _fence_from(row, a):
    run, fid, challenge, vm, approval, plan_pin, raw, record_pin = row
    need(type(raw) is str and len(raw)<=MAX_JSON and hexpin(record_pin,64) and pin(raw)==record_pin, "record_digest")
    obj = exact_json(raw)
    need(type(obj) is dict and set(obj)=={"plan","proof","consumed_ns"}, "spent_schema")
    p, e, n = Plan(**obj["plan"]), VerifiedReadiness(**obj["proof"]), obj["consumed_ns"]
    _plan(p)
    need(p.host_epoch_sha256==a.epoch_pin and (run,fid,vm,approval,plan_pin)==
         (p.run_id,p.fence_id,p.vm_guid,p.approval_sha256,digest(p))
         and hexpin(challenge,32), "spent_binding")
    _readiness(e,p,a,challenge,"CLAIM",None,n)
    return p, Fence(plan_pin,challenge,n,record_pin), e


def _checked_stop(row, p, f):
    run, raw, sha = row
    need(type(raw) is str and len(raw)<=MAX_JSON and run==p.run_id and hexpin(sha,64) and pin(raw)==sha,"stop_digest")
    latch = StopLatch(**exact_json(raw))
    _latch_binding(latch,p,f)
    return latch


def _latch_binding(latch,p,f):
    need(type(latch) is StopLatch and latch.run_id==p.run_id and
         latch.vm_guid==p.vm_guid and latch.plan_sha256==digest(p) and
         latch.fence_sha256==digest(f) and type(latch.reason) is str and
         latch.reason in REASONS and int_range(latch.latched_ns,f.consumed_ns,MAX_NS),
         "stop_binding")


class Registry(ProtectedAuthority):
    """One claimant object, persistent cross-connection uniqueness.

    No native authority by default. Even successful synthetic calls create
    only evidence, never authority to start/stop a VM. A fresh object can read
    stored STOP but cannot receive a previously issued fence receipt.
    """
    def __init__(self, verifier=None, *, clock=time.monotonic_ns):
        self._verifier = verifier
        self._clock = clock
        self._anchor = None
        self._attempted = False
        self._won = None
        self._readback_attempted = False
        self._readback_ok = False
        self._projection_attempted = False
        self._lock = threading.Lock()

    def _storage(self):
        need(isinstance(self._verifier,IndependentVerifier),"independent_verifier_required")
        a = self._verifier.protected_storage()
        db = _check_anchor(a)
        if self._anchor is None:
            self._anchor = a
        need(a==self._anchor,"storage_rebound")
        return a,db

    @contextmanager
    def _connection(self, write=False, deadline=None):
        try:
            a,db = self._storage()
            # Do not let SQLite automatically recover/reopen a pre-existing
            # hot journal or change journal mode. Contention may fail closed.
            for suffix in ("-journal","-wal","-shm"):
                need(not os.path.lexists(str(db)+suffix),"journal_unresolved")
            uri = db.as_uri()+("?mode=rw" if write else "?mode=ro")
            with closing(sqlite3.connect(uri,uri=True,timeout=BUSY_SECONDS,
                                         isolation_level=None)) as c:
                c.execute("PRAGMA trusted_schema=OFF")
                c.execute("PRAGMA foreign_keys=ON")
                c.execute("PRAGMA recursive_triggers=ON")
                c.execute("PRAGMA synchronous=FULL")
                if not write:
                    c.execute("PRAGMA query_only=ON")
                need(c.execute("PRAGMA journal_mode").fetchone()==("delete",),"journal_mode")
                c.execute("BEGIN IMMEDIATE" if write else "BEGIN")
                records,stops = self._inventory(c,a)
                yield a,c,records,stops
                need(self._storage()==(a,db),"storage_rebound")
                need(deadline is None or self._clock()<deadline,"readiness_expired")
                c.execute("COMMIT")
            need(self._storage()==(a,db),"storage_rebound")
        except Hold:
            raise
        except Exception as exc:
            # Connection close rolls back only an uncommitted transaction.
            # A committed SPENT/STOP is never undone, even if readback fails.
            raise Hold("registry_unavailable_or_uncertain") from exc

    def _inventory(self,c,a):
        need(c.execute("PRAGMA quick_check(1)").fetchone()==("ok",),"registry_integrity")
        schema = c.execute("SELECT name,sql FROM sqlite_master WHERE sql IS NOT NULL").fetchmany(32)
        need(len(schema)==len(SCHEMA_OBJECTS) and dict(schema)==SCHEMA_OBJECTS,"registry_schema")
        need(c.execute("SELECT * FROM header").fetchmany(2)==
             [(a.registry_id,a.config_pin,a.epoch_pin,a.authority_pin)],"registry_header")
        rows=c.execute("SELECT * FROM spent ORDER BY run_id").fetchmany(MAX_ROWS+1)
        need(len(rows)<=MAX_ROWS,"registry_full")
        records={}
        keys=set()
        for row in rows:
            p,f,e=_fence_from(row,a)
            need(p.run_id not in keys and p.fence_id not in keys and
                 f.challenge not in keys and len({p.run_id,p.fence_id,f.challenge})==3,"registry_duplicate")
            keys.update((p.run_id,p.fence_id,f.challenge))
            records[p.run_id]=(p,f,e)
        srows=c.execute("SELECT * FROM stopped ORDER BY run_id").fetchmany(MAX_ROWS+1)
        need(len(srows)<=len(records),"orphan_stop")
        stops={}
        for row in srows:
            need(row[0] in records,"orphan_stop")
            p,f,_=records[row[0]]
            stops[p.run_id]=_checked_stop(row,p,f)
        return records,stops

    def _proof(self,p,a,challenge,phase,fence_pin=None):
        try:
            e=self._verifier.verify_readiness(p,challenge,phase,fence_pin)
            _readiness(e,p,a,challenge,phase,fence_pin,self._clock())
            return e
        except Hold:
            raise
        except Exception as exc:
            raise Hold("independent_readiness_unavailable") from exc

    def claim(self, plan, challenge):
        _plan(plan)
        need(hexpin(challenge,32) and challenge not in (plan.run_id,plan.fence_id),"challenge")
        with self._lock:
            need(not self._attempted,"claim_already_attempted")
            self._attempted=True
        try:
            a,_=self._storage()
        except Hold:
            raise
        except Exception as exc:
            raise Hold("protected_storage_unavailable") from exc
        need(plan.host_epoch_sha256==a.epoch_pin and a.authority_pin not in
             (plan.controller_identity_sha256,plan.watchdog_identity_sha256,
              plan.observer_identity_sha256,plan.backend_identity_sha256),"authority_binding")
        e=self._proof(plan,a,challenge,"CLAIM")
        with self._connection(write=True,deadline=e.expires_ns) as (actual,c,records,stops):
            need(actual==a and len(records)<MAX_ROWS,"registry_full_or_rebound")
            for p,f,_ in records.values():
                need(plan.vm_guid!=p.vm_guid and plan.approval_sha256!=p.approval_sha256
                     and not ({plan.run_id,plan.fence_id,challenge} &
                              {p.run_id,p.fence_id,f.challenge}),"already_spent_or_unresolved")
            # NZ314's one disposable VM/run: any unresolved prior fence
            # blocks another Q0 claim, even with a distinct GUID. No local
            # resolution/release API; operator reconciliation is separate.
            need(not records,"unresolved_prior_run")
            n=self._clock()
            _readiness(e,plan,a,challenge,"CLAIM",None,n)
            raw=canonical({"plan":asdict(plan),"proof":asdict(e),"consumed_ns":n})
            f=Fence(digest(plan),challenge,n,pin(raw))
            c.execute("INSERT INTO spent VALUES (?,?,?,?,?,?,?,?)",
                      (plan.run_id,plan.fence_id,challenge,plan.vm_guid,plan.approval_sha256,
                       digest(plan),raw,f.registry_record_sha256))
            need(n<=self._clock()<e.expires_ns,"readiness_expired")
        # A committed record may exist if a post-commit check raises. Never
        # issue a substitute or recover the receipt with a new object.
        need(n<=self._clock()<e.expires_ns,"claim_result_expired")
        with self._lock:
            self._won=(plan,f,e)
        return f

    def read_fence(self, plan, challenge):
        _plan(plan)
        with self._lock:
            won=self._won
            need(won is not None and won[0]==plan and won[1].challenge==challenge and
                 not self._readback_attempted,"not_claim_winner_or_readback_attempted")
            self._readback_attempted=True
        with self._connection() as (_,c,records,stops):
            need(records.get(plan.run_id)==won and plan.run_id not in stops,"fence_readback_mismatch")
        need(won[1].consumed_ns<=self._clock()<won[2].expires_ns,"fence_readback_expired")
        with self._lock:
            self._readback_ok=True
        return won[1]

    def latch_stop(self,latch):
        with self._lock:
            won=self._won
        need(won is not None,"not_claim_winner")
        p,f,_=won
        _latch_binding(latch,p,f)
        need(latch.latched_ns<=self._clock(),"stop_clock")
        with self._connection(write=True) as (_,c,records,stops):
            need(records.get(p.run_id)==won,"fence_readback_mismatch")
            need(p.run_id not in stops,"stop_already_latched")
            raw=canonical(asdict(latch))
            c.execute("INSERT INTO stopped VALUES (?,?,?)",(p.run_id,raw,pin(raw)))

    def read_stop(self,plan):
        _plan(plan)
        with self._connection() as (_,c,records,stops):
            need(plan.run_id in records and records[plan.run_id][0]==plan
                 and plan.run_id in stops,"stop_missing_or_mismatch")
            latch=stops[plan.run_id]
        return latch

    def preboot_projection(self,plan):
        """Non-authorizing diagnostic, requires POST-consume independent proof.

        NOT an admission latch for a real launcher. STOP may race the return;
        a future external launch gate must consume its own current evidence.
        No VM calls, no grant, no resumption after restart or error.
        """
        _plan(plan)
        with self._lock:
            won=self._won
            need(won is not None and won[0]==plan and self._readback_ok and
                 not self._projection_attempted,"not_claim_winner_or_projection_attempted")
            self._projection_attempted=True
        p,f,claim=won
        with self._connection() as (a,c,records,stops):
            need(records.get(p.run_id)==won and p.run_id not in stops,"not_preboot_ready")
        challenge=uuid.uuid4().hex
        need(challenge not in (p.run_id,p.fence_id,f.challenge),"challenge")
        e=self._proof(p,a,challenge,"BOOTSTRAP",digest(f))
        need(e.evidence_pin!=claim.evidence_pin and e.observed_ns>=f.consumed_ns and
             e.watchdog_pid==claim.watchdog_pid and
             e.watchdog_creation_id==claim.watchdog_creation_id,"bootstrap_rebound")
        with self._connection() as (a2,c,records,stops):
            need(a2==a and records.get(p.run_id)==won and p.run_id not in stops,"not_preboot_ready")
        _readiness(e,p,a,challenge,"BOOTSTRAP",digest(f),self._clock())
        return Projection(digest(p),digest(f),e.evidence_pin,e.observed_ns)
