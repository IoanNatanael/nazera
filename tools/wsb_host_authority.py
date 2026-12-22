"""NZ-027: SQLite host-side candidate. No WSB or operating-system transport."""
from dataclasses import asdict, dataclass, replace
import hashlib
import json
import os
from pathlib import Path
import sqlite3
from typing import Protocol
from uuid import UUID, uuid4

from tools.wsb_host_controller import (
    Record, Phase, Fence, RestrictedConfig, CommandEvidence, ListEvidence,
    Observation, Operation, Completion, FinalizationReceipt,
)


@dataclass(frozen=True)
class Head:
    sequence: int
    digest: str


class TrustAnchor(Protocol):
    """External global single-use, non-rollback authority; no real implementation.

    reserve must refuse a second provisioning (even a different store UUID).
    advance is atomic CAS over the exact prior head, only while live.
    verify checks the exact head AND live authority. invalidate is permanent,
    global, independent of SQLite; loss/uncertainty itself must deny authority.
    A physical adapter must supply authenticated provenance and anti-rollback.
    """
    def reserve(self, store_id: str, head: Head) -> bool: ...
    def verify(self, store_id: str, head: Head) -> bool: ...
    def advance(self, store_id: str, old: Head, new: Head) -> bool: ...
    def invalidate(self, store_id: str) -> None: ...


def _uuid(value):
    try:
        return type(value) is str and str(UUID(value)) == value and UUID(value).int != 0
    except (ValueError, AttributeError, TypeError):
        return False


def _ms(value):
    return type(value) is int and 0 <= value <= (1 << 63) - 1


def _json(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False,
                      default=lambda obj: obj.value)


def _command(data):
    return None if data is None else CommandEvidence(**dict(data, operation=Operation(data["operation"])))


def _record(data):
    fields = dict(data)
    fields["phase"] = Phase(fields["phase"])
    if fields["config"] is not None:
        cfg = fields["config"]
        fields["config"] = RestrictedConfig(**dict(cfg, mapped_folders=tuple(cfg["mapped_folders"])))
    if fields["fence"] is not None:
        fields["fence"] = Fence(**fields["fence"])
    fields["start"] = _command(fields["start"])
    fields["stop"] = _command(fields["stop"])
    if fields["confirmation"] is not None:
        conf = fields["confirmation"]
        fields["confirmation"] = ListEvidence(_command(conf["command"]),
            None if conf["observation"] is None else Observation(**conf["observation"]))
    if fields["completion"] is not None:
        raise ValueError("volatile proof must not be persisted")
    record = Record(**fields)
    if _json(asdict(record)) != _json(data):
        raise ValueError("noncanonical record")
    return record


def _digest(payload):
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


class Store:
    """Implements AdmissionAuthority + HostJournal within a single live session.

    No open-existing admission path. A fresh explicit provisioning is the only
    source of a live instance. Every transaction uses a fresh SQLite connection;
    a private directory and a trusted external anchor are required. No effects
    or positive deadline-bounded completion are provided.
    """
    def __init__(self, path, store_id, anchor, clock):
        self._path = Path(path).absolute()
        self._id, self._anchor, self._clock = store_id, anchor, clock
        self._disabled = True
        self._last = None
        self._pending_completion = None
        self.reason = "not_provisioned"

    @property
    def held(self):
        return self._disabled

    def _poison(self, reason):
        self._pending_completion = None
        self._disabled, self.reason = True, reason
        try:
            self._anchor.invalidate(self._id)
        except Exception:
            # No local authority survives. The independent anchor must deny
            # while unavailable; SQLite cannot guarantee that property.
            pass

    def _now(self):
        now = self._clock()
        if not _ms(now) or (self._last is not None and now < self._last):
            raise ValueError("clock uncertain")
        self._last = now
        return now

    def _connect(self, mode="rw"):
        # URI mode rw/ro never silently creates a missing database.
        db = sqlite3.connect(self._path.as_uri() + "?mode=" + mode,
                             uri=True, timeout=0, isolation_level=None)
        try:
            db.execute("PRAGMA busy_timeout=0")
            db.execute("PRAGMA trusted_schema=OFF")
            if mode == "rw":
                if db.execute("PRAGMA journal_mode").fetchone()[0] != "delete":
                    raise RuntimeError("unexpected journal mode")
                db.execute("PRAGMA synchronous=FULL")
                if db.execute("PRAGMA synchronous").fetchone()[0] != 2:
                    raise RuntimeError("unexpected durability mode")
            return db
        except BaseException:
            db.close()
            raise

    @classmethod
    def provision(cls, path, store_id, instance_id, anchor: TrustAnchor, clock):
        self = cls(path, store_id, anchor, clock)
        if not _uuid(store_id) or not _uuid(instance_id) or store_id == instance_id:
            self._poison("invalid_identity")
            return self
        db = None
        try:
            # Exclusive file creation; never overwrite, follow an existing
            # target, restore from backup, or create parents.
            fd = os.open(self._path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
            os.close(fd)
            db = self._connect()
            db.execute("BEGIN IMMEDIATE")
            db.execute("CREATE TABLE events(seq INTEGER PRIMARY KEY, payload TEXT NOT NULL, digest TEXT NOT NULL)")
            state = dict(store_id=store_id, seq=0, previous=None, event="provision",
                         admission="AVAILABLE", fence=None, slots=[], record=asdict(Record(instance_id)))
            payload = _json(state)
            head = Head(0, _digest(payload))
            db.execute("INSERT INTO events VALUES(?,?,?)", (0, payload, head.digest))
            # Anchor first. A crash or failed COMMIT leaves mismatch => HOLD.
            if anchor.reserve(store_id, head) is not True:
                raise RuntimeError("anchor reserve rejected")
            db.commit()
            self._disabled = False
            self.reason = ""
            if self.read() != Record(instance_id):
                raise RuntimeError("provision readback failed")
        except BaseException as exc:
            self._poison("provision_failed")
            if not isinstance(exc, Exception):
                raise
        finally:
            if db is not None:
                db.close()
        return self

    @classmethod
    def reopen(cls, path, store_id, anchor: TrustAnchor, clock):
        """Inspection/recovery only; never returns a launch-capable session."""
        self = cls(path, store_id, anchor, clock)
        db = None
        try:
            if not _uuid(store_id):
                raise ValueError("invalid store identity")
            db = self._connect("ro")
            db.execute("BEGIN")
            self._load(db)
            self._poison("restart_requires_manual_reconciliation")
        except BaseException as exc:
            self._poison("recovery_untrusted_or_missing")
            if not isinstance(exc, Exception):
                raise
        finally:
            if db is not None:
                db.close()
        return self

    def _load(self, db):
        # A lifecycle has a small bounded history. Never use an arbitrary
        # cached head or infer READY from missing/corrupt rows.
        rows = db.execute("SELECT seq,CASE WHEN length(payload)<=65536 THEN payload END,"
                          "CASE WHEN length(digest)=64 THEN digest END FROM events ORDER BY seq LIMIT 65").fetchall()
        if not 1 <= len(rows) <= 64:
            raise ValueError("invalid history length")
        previous = None
        instance_id = None
        for seq, payload, digest in rows:
            if type(payload) is not str or len(payload) > 65536 or digest != _digest(payload):
                raise ValueError("invalid event digest")
            state = json.loads(payload)
            if (seq != (0 if previous is None else previous.sequence + 1)
                    or state["seq"] != seq or state["store_id"] != self._id
                    or state["previous"] != (None if previous is None else previous.digest)
                    or _json(state) != payload):
                raise ValueError("history identity or chain mismatch")
            row = _record(state["record"])
            if not _uuid(row.instance_id) or (instance_id is not None and instance_id != row.instance_id):
                raise ValueError("instance identity mismatch")
            instance_id = row.instance_id
            previous = Head(seq, digest)
        if self._anchor.verify(self._id, previous) is not True:
            raise RuntimeError("external head or authority untrusted")
        return state, previous, row

    def _apply(self, event, change, limit=None, *, confirmation=False):
        """Single mutating transaction + independent head CAS + readback.

        change returns (new_state, result). Any denial/error latches globally;
        no automatic retry. limit checks do not bound SQLite's physical calls.
        """
        if self._disabled:
            return None
        db = None
        try:
            if limit is not None and (not _ms(limit) or self._now() >= limit):
                raise TimeoutError("deadline before transaction")
            db = self._connect()
            db.execute("BEGIN IMMEDIATE")
            state, head, row = self._load(db)
            updated, result = change(state, row)
            if limit is not None and self._now() >= limit:
                raise TimeoutError("deadline before append")
            updated = dict(updated, seq=head.sequence + 1, previous=head.digest, event=event)
            payload = _json(updated)
            if len(payload) > 65536 or updated["seq"] >= 64:
                raise ValueError("history limit")
            new = Head(updated["seq"], _digest(payload))
            db.execute("INSERT INTO events VALUES(?,?,?)", (new.sequence, payload, new.digest))
            if limit is not None and self._now() >= limit:
                raise TimeoutError("deadline before anchor advance")
            if self._anchor.advance(self._id, head, new) is not True:
                raise RuntimeError("anchor CAS rejected")
            if limit is not None and self._now() >= limit:
                raise TimeoutError("deadline before commit")
            db.commit()
            if limit is not None and self._now() >= limit:
                raise TimeoutError("late commit")
            db.execute("BEGIN")
            observed, observed_head, observed_record = self._load(db)
            if observed != json.loads(payload) or observed_head != new or self._disabled:
                raise RuntimeError("readback mismatch")
            confirmed_ms = self._now() if limit is not None else None
            if limit is not None and confirmed_ms >= limit:
                raise TimeoutError("late readback")
            if confirmation:
                if (observed_record.phase is not Phase.FINALIZED
                        or observed_record.completion is not None
                        or not self._live(observed, observed_record.fence)):
                    raise RuntimeError("finalized record or live fence mismatch")
                # Upper bound AFTER COMMIT and full anchored readback, not a
                # COMMIT timestamp. Never write this witness to SQLite.
                proof = Completion(observed_record.instance_id, observed_record.fence,
                                   observed_record.revision, confirmed_ms, limit,
                                   new.sequence, new.digest)
                receipt = FinalizationReceipt(observed_record, proof)
                self._pending_completion = receipt
                return receipt
            return result
        except BaseException as exc:
            self._poison(event + "_uncertain")
            if not isinstance(exc, Exception):
                raise
            return None
        finally:
            if db is not None:
                db.close()

    def read(self):
        if self._disabled:
            return None
        db = None
        try:
            db = self._connect("ro")
            db.execute("BEGIN")
            _, _, row = self._load(db)
            return row if not self._disabled else None
        except BaseException as exc:
            self._poison("read_untrusted")
            if not isinstance(exc, Exception):
                raise
            return None
        finally:
            if db is not None:
                db.close()

    def claim(self, instance_id):
        def change(state, row):
            if (state["admission"] != "AVAILABLE" or state["fence"] is not None
                    or state["slots"] or row != Record(instance_id)
                    or not _uuid(instance_id)):
                raise ValueError("single-use claim refused")
            fence = Fence(instance_id, str(uuid4()))
            if fence.token == instance_id:
                raise ValueError("identity collision")
            return dict(state, admission="CLAIMED", fence=asdict(fence)), fence
        return self._apply("claim", change)

    def latch_hold(self):
        def change(state, row):
            held = row if row.phase is Phase.HOLD else replace(
                row, phase=Phase.HOLD, revision=row.revision + 1, reason="global_hold")
            return dict(state, admission="HOLD", record=asdict(held)), True
        self._apply("hold", change)
        self._poison("global_hold")

    @staticmethod
    def _live(state, fence):
        return (type(fence) is Fence and _uuid(fence.instance_id) and _uuid(fence.token)
                and state["admission"] == "CLAIMED" and state["fence"] == asdict(fence))

    def compare_and_append(self, expected, new):
        def change(state, row):
            if (type(expected) is not Record or type(new) is not Record or row != expected
                    or type(new.revision) is not int or new.revision != row.revision + 1
                    or new.instance_id != row.instance_id):
                raise ValueError("stale CAS")
            # Only controller lifecycle transitions, with immutable pre-arm
            # invariants, are admissible. FINALIZED uses separate port.
            if new.phase is Phase.HOLD and type(new.reason) is str and new == replace(
                    row, phase=Phase.HOLD, revision=new.revision, reason=new.reason):
                return dict(state, admission="HOLD", record=asdict(new)), True
            if not self._live(state, new.fence):
                raise ValueError("fence not live")
            if row.phase is Phase.READY and new.phase is Phase.ARMED:
                if (type(new.config) is not RestrictedConfig or not new.config.approved()
                        or not all(_ms(v) for v in (new.armed_ms, new.work_until_ms,
                                                   new.stop_until_ms, new.deadline_ms))
                        or new.armed_ms > self._now()
                        or not new.armed_ms < new.work_until_ms < new.stop_until_ms < new.deadline_ms
                        or state["slots"]
                        or new.deadline_ms - new.armed_ms > 86_400_000
                        or new != replace(row, phase=Phase.ARMED, revision=new.revision,
                            fence=new.fence, config=new.config, armed_ms=new.armed_ms,
                            work_until_ms=new.work_until_ms, stop_until_ms=new.stop_until_ms,
                            deadline_ms=new.deadline_ms)):
                    raise ValueError("invalid arm")
            elif row.phase is Phase.ARMED and new.phase is Phase.RUNNING:
                if (state["slots"] != ["start"] or not self._command_bound(
                        new.start, Operation.START, new.start_dispatch_ms, row.work_until_ms, row)
                        or new != replace(row, phase=Phase.RUNNING, revision=new.revision,
                                           start=new.start, start_dispatch_ms=new.start_dispatch_ms)):
                    raise ValueError("invalid start checkpoint")
            elif row.phase is Phase.RUNNING and new.phase is Phase.STOPPING:
                if (state["slots"] != ["start"] or new.reason not in ("stop_requested", "work_cutoff")
                        or new != replace(row, phase=Phase.STOPPING, revision=new.revision, reason=new.reason)):
                    raise ValueError("invalid stop intent")
            elif row.phase is Phase.STOPPING and new.phase is Phase.CONFIRMING:
                if (state["slots"] != ["start", "stop"] or not self._command_bound(
                        new.stop, Operation.STOP, new.stop_dispatch_ms, row.stop_until_ms, row)
                        or new.stop_dispatch_ms < row.start.finished_ms
                        or new != replace(row, phase=Phase.CONFIRMING, revision=new.revision,
                                           stop=new.stop, stop_dispatch_ms=new.stop_dispatch_ms)):
                    raise ValueError("invalid stop checkpoint")
            else:
                raise ValueError("forbidden transition")
            return dict(state, record=asdict(new)), True
        # The controller checks time too; protect the journal on relevant transitions.
        limit = None
        if type(new) is Record:
            limit = {Phase.ARMED: new.work_until_ms, Phase.RUNNING: new.stop_until_ms,
                     Phase.STOPPING: new.stop_until_ms, Phase.CONFIRMING: new.deadline_ms}.get(new.phase)
        result = self._apply("cas", change, limit)
        if type(new) is Record and new.phase is Phase.HOLD:
            self._poison("global_hold")
        return result is True

    def _command_bound(self, cmd, op, dispatch, limit, row):
        return (type(cmd) is CommandEvidence and cmd.operation is op
                and cmd.instance_id == row.instance_id and cmd.accepted is True
                and _ms(dispatch) and _ms(cmd.finished_ms) and _ms(limit)
                and row.armed_ms <= dispatch <= cmd.finished_ms < limit
                and cmd.finished_ms <= self._now())

    def reserve_operation(self, fence: Fence, operation: Operation, deadline_ms: int):
        """Durable one-shot slot reservation, NOT an atomic OS effect fence."""
        def change(state, row):
            if (not self._live(state, fence) or row.fence != fence
                    or row.instance_id != fence.instance_id):
                raise ValueError("stale fence")
            phase, slots, limit = {
                Operation.START: (Phase.ARMED, [], row.work_until_ms),
                Operation.STOP: (Phase.STOPPING, ["start"], row.stop_until_ms),
                Operation.LIST: (Phase.CONFIRMING, ["start", "stop"], row.deadline_ms),
            }[operation]
            if (row.phase is not phase or state["slots"] != slots
                    or not _ms(deadline_ms) or deadline_ms != limit):
                raise ValueError("wrong operation, replay or deadline")
            return dict(state, slots=slots + [operation.value]), True
        return self._apply("slot", change, deadline_ms) is True

    def finalize_before(self, expected, proposed, deadline_ms):
        """Persist only FINALIZED_UNQUALIFIED; emit a volatile witness if the
        successful COMMIT and anchored readback were observed in time.
        No exact COMMIT timestamp or physical interruption guarantee.
        """
        def change(state, row):
            if (type(expected) is not Record or type(proposed) is not Record or expected != row
                    or row.phase is not Phase.CONFIRMING or not self._live(state, row.fence)
                    or state["slots"] != ["start", "stop", "list"] or deadline_ms != row.deadline_ms
                    or type(proposed.confirmation) is not ListEvidence or proposed.completion is not None
                    or proposed != replace(row, phase=Phase.FINALIZED, revision=row.revision + 1,
                                           confirmation=proposed.confirmation)):
                raise ValueError("untrusted finalization")
            evidence = proposed.confirmation
            obs = evidence.observation
            if (not self._command_bound(row.start, Operation.START,
                     row.start_dispatch_ms, row.work_until_ms, row)
                    or not self._command_bound(row.stop, Operation.STOP,
                     row.stop_dispatch_ms, row.stop_until_ms, row)
                    or row.stop_dispatch_ms < row.start.finished_ms
                    or not self._command_bound(evidence.command, Operation.LIST,
                     row.stop.finished_ms, deadline_ms, row)
                    or type(obs) is not Observation or obs.instance_id != row.instance_id
                    or not _ms(obs.observed_ms)
                    or not row.stop.finished_ms < obs.observed_ms <= evidence.command.finished_ms
                    or obs.observed_ms > self._now()
                    or obs.complete is not True or obs.independent_host is not True
                    or obs.explicitly_terminated is not True or obs.whole_tree_accounted is not True
                    or type(obs.remaining) is not int or obs.remaining != 0):
                raise ValueError("unconfirmed observation")
            return dict(state, record=asdict(proposed)), True
        try:
            receipt = self._apply("finalize_unqualified", change, deadline_ms, confirmation=True)
            if (type(receipt) is not FinalizationReceipt or self._disabled
                    or self._pending_completion is not receipt
                    or self._now() >= deadline_ms):
                self._poison("completion_proof_unavailable")
                return None
            return receipt
        except BaseException as exc:
            self._poison("completion_proof_unavailable")
            if not isinstance(exc, Exception):
                raise
            return None

    def verify_completion(self, receipt: FinalizationReceipt):
        """One-time live witness consumption, with a new anchored readback."""
        pending = self._pending_completion
        self._pending_completion = None
        db = None
        try:
            if self._disabled or pending is None or pending is not receipt:
                raise ValueError("lost, stale or replayed witness")
            proof = receipt.proof
            if self._now() >= proof.deadline_ms:
                raise TimeoutError("late witness verification")
            db = self._connect("ro")
            db.execute("BEGIN")
            state, head, row = self._load(db)
            if (row != receipt.record or row.completion is not None
                    or row.phase is not Phase.FINALIZED
                    or head != Head(proof.head_sequence, proof.head_digest)
                    or row.instance_id != proof.instance_id or row.revision != proof.revision
                    or row.deadline_ms != proof.deadline_ms or row.fence != proof.fence
                    or not self._live(state, proof.fence) or self._disabled
                    or self._now() >= proof.deadline_ms):
                raise ValueError("untrusted live completion witness")
            return True
        except BaseException as exc:
            self._poison("live_completion_witness_uncertain")
            if not isinstance(exc, Exception):
                raise
            return False
        finally:
            if db is not None:
                db.close()
