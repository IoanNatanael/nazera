"""NZ-023: deterministic synthetic lifecycle, not a Windows transport."""
import json
from dataclasses import dataclass, replace
from enum import Enum
from typing import Protocol
from uuid import UUID

from tools.external_boundary_contract import validate as validate_boundary


class Phase(Enum):
    READY = "READY"
    ARMED = "ARMED"
    RUNNING = "RUNNING"
    STOPPING = "STOPPING"
    CONFIRMING = "CONFIRMING"
    FINALIZED = "FINALIZED_UNQUALIFIED"
    TERMINATED = "TERMINATED"
    HOLD = "UNCERTAIN/HOLD"


class Operation(Enum):
    START = "start"
    STOP = "stop"
    LIST = "list"


@dataclass(frozen=True)
class RestrictedConfig:
    networking: bool = False
    clipboard: bool = False
    mapped_folders: tuple = ()
    logon_command: str | None = None
    vgpu: bool = False
    audio_input: bool = False
    video_input: bool = False
    printer_redirection: bool = False
    protected_client: bool = True

    def approved(self):
        return (
            type(self) is RestrictedConfig
            and all(value is False for value in (
                self.networking, self.clipboard, self.vgpu, self.audio_input,
                self.video_input, self.printer_redirection))
            and type(self.mapped_folders) is tuple and not self.mapped_folders
            and self.logon_command is None and self.protected_client is True
        )


@dataclass(frozen=True)
class Budget:
    total_ms: int
    stop_ms: int
    confirm_ms: int

    def approved(self):
        return (all(type(v) is int and 0 < v <= 86_400_000 for v in
                    (self.total_ms, self.stop_ms, self.confirm_ms))
                and self.stop_ms + self.confirm_ms < self.total_ms)


@dataclass(frozen=True)
class CommandEvidence:
    operation: Operation
    instance_id: str
    finished_ms: int
    accepted: bool


@dataclass(frozen=True)
class Observation:
    instance_id: str
    observed_ms: int
    complete: bool
    independent_host: bool
    explicitly_terminated: bool
    whole_tree_accounted: bool
    remaining: int


@dataclass(frozen=True)
class ListEvidence:
    command: CommandEvidence
    observation: Observation | None


@dataclass(frozen=True)
class Fence:
    instance_id: str
    token: str


@dataclass(frozen=True)
class Completion:
    instance_id: str
    fence: Fence
    revision: int
    confirmed_ms: int
    deadline_ms: int
    head_sequence: int
    head_digest: str


@dataclass(frozen=True)
class Record:
    # READY is provisioned explicitly by the operator/journal, never invented.
    instance_id: str
    phase: Phase = Phase.READY
    revision: int = 0
    armed_ms: int | None = None
    deadline_ms: int | None = None
    work_until_ms: int | None = None
    stop_until_ms: int | None = None
    config: RestrictedConfig | None = None
    fence: Fence | None = None
    start_dispatch_ms: int | None = None
    stop_dispatch_ms: int | None = None
    completion: Completion | None = None
    start: CommandEvidence | None = None
    stop: CommandEvidence | None = None
    confirmation: ListEvidence | None = None
    reason: str = ""


@dataclass(frozen=True)
class FinalizationReceipt:
    """Live-session witness, never embedded in the durable Record."""
    record: Record
    proof: Completion


class Clock(Protocol):
    def __call__(self) -> int: ...


class AdmissionAuthority(Protocol):
    """Independent global, single-use admission authority.

    Claim atomically consumes the only admission before journal ARMED. Lost,
    unavailable, stale or uncertain authority must refuse all further claims;
    there is no reset. A crash or journal failure never restores admission.
    An actual implementation must protect against rollback of both stores.
    """
    def claim(self, instance_id: str) -> Fence | None: ...
    def latch_hold(self) -> None:
        """Globally invalidate any owner; failure remains non-admissible."""
        ...


class HostTransport(Protocol):
    """Trusted typed port; no raw commands, guest execution or generic effects.

    Each call must return by its absolute monotonic deadline. A real adapter
    must independently enforce this even when its own native calls hang.
    This controller cannot interrupt a blocking implementation of this port.
    """
    # Each operation must atomically validate and consume its operation slot
    # for the live, unique fence at the effect boundary, not at a prior read.
    # No effect on missing/revoked/uncertain fence, repeated operation,
    # or exhausted absolute deadline, even if the caller checked earlier.
    def start(self, instance_id: str, fence: Fence, config: RestrictedConfig,
              deadline_ms: int) -> CommandEvidence: ...
    def stop(self, instance_id: str, fence: Fence, deadline_ms: int) -> CommandEvidence: ...
    def list(self, instance_id: str, fence: Fence, deadline_ms: int) -> ListEvidence: ...


class HostJournal(Protocol):
    """Trusted host-side durable latch, including an append-only event history.

    CAS must atomically persist the new record AND its event before returning
    True and reject stale revisions. read must return the durable latest record,
    not a cache. READY identity reservation is enforced independently by the
    admission authority; the journal alone cannot authorize an effect.
    No automatic reset/reconciliation or READY creation is exposed here.
    """
    def read(self) -> Record | None: ...
    def compare_and_append(self, expected: Record, new: Record) -> bool: ...
    def finalize_before(self, expected: Record, proposed: Record,
                        deadline_ms: int) -> FinalizationReceipt | None:
        """CAS and append FINALIZED_UNQUALIFIED without a durable proof.

        After successful commit, exact readback and live head/fence verification,
        return a session-local witness with the monotonic upper bound of that
        confirmation, strictly before deadline. No exact COMMIT timestamp or
        interruption guarantee. No proof on uncertainty or after restart.
        """
        ...
    def verify_completion(self, receipt: FinalizationReceipt) -> bool:
        """Consume the exact volatile witness once, verify live head/fence,
        exact durable record and deadline; refuse replay or uncertainty."""
        ...


def _valid_id(value):
    try:
        return type(value) is str and str(UUID(value)) == value and UUID(value).int != 0
    except (ValueError, AttributeError, TypeError):
        return False


def _time(value):
    return type(value) is int and 0 <= value <= (1 << 63) - 1


class Controller:
    """Single-use, single-owner synthetic controller; calls are serialized.

    A new object accepts only an explicit pristine READY record plus a
    fresh, single-use independent admission claim. An interrupted
    sequence is never resumed automatically. The caller must schedule tick()
    no later than work_until_ms using an independent control plane.
    """
    def __init__(self, clock: Clock, transport: HostTransport, journal: HostJournal,
                 authority: AdmissionAuthority):
        self._clock, self._port, self._journal = clock, transport, journal
        self._authority, self._fence = authority, None
        self._last = None
        self._record = None
        self._phase = Phase.HOLD
        self.reason = "startup_missing_or_uncertain"
        self._busy = False
        self.hold_persisted = False
        try:
            row = journal.read()
            if (type(row) is Record and _valid_id(row.instance_id)
                    and row == Record(row.instance_id)
                    and type(row.revision) is int):
                self._record = row
                self._phase, self.reason = Phase.READY, ""
            elif type(row) is Record:
                self._record = row
                # A non-READY snapshot is never a launch capability.
                if row.phase is Phase.HOLD:
                    self.hold_persisted = True
                self._hold("restart_requires_manual_reconciliation")
            else:
                self._hold("startup_missing_or_uncertain")
        except Exception:
            self._hold("startup_missing_or_uncertain")

    @property
    def phase(self):
        return self._phase

    @property
    def record(self):
        return self._record

    def _now(self):
        value = self._clock()
        if not _time(value) or (self._last is not None and value < self._last):
            raise ValueError("invalid monotonic clock")
        self._last = value
        return value

    def _persist(self, phase, **fields):
        old = self._record
        if old is None or phase in (Phase.FINALIZED, Phase.TERMINATED):
            raise RuntimeError("invalid generic journal transition")
        new = replace(old, phase=phase, revision=old.revision + 1, **fields)
        if self._journal.compare_and_append(old, new) is not True:
            raise RuntimeError("journal CAS rejected")
        self._record = new
        if self._journal.read() != new:
            raise RuntimeError("journal readback mismatch")
        self._phase = phase

    def _hold(self, reason):
        self._phase, self.reason = Phase.HOLD, reason
        try:
            self._authority.latch_hold()
        except Exception:
            # Consumed admission cannot be restored by a latch failure.
            # An unavailable authority itself must deny any future claim.
            pass
        try:
            # Even a failed HOLD write leaves the pre-effect ARMED/STOPPING
            # marker non-admissible on restart. Never report a durable write
            # unless CAS and readback both succeeded.
            if self._record is not None and self._record.phase is not Phase.HOLD:
                self._persist(Phase.HOLD, reason=reason)
                self.hold_persisted = True
        except Exception:
            pass
        self._phase = Phase.HOLD
        return self._phase

    def _before(self, limit):
        now = self._now()
        if now >= limit:
            raise TimeoutError("no remaining budget")
        return now

    def _command(self, value, operation, sent, limit):
        received = self._now()
        if (type(value) is not CommandEvidence or value.operation is not operation
                or value.instance_id != self._record.instance_id
                or value.accepted is not True or not _time(value.finished_ms)
                or not sent <= value.finished_ms <= received < limit):
            raise ValueError("missing, mismatched, rejected or late command evidence")
        return value

    def start(self, config: RestrictedConfig, budget: Budget):
        if self._phase is not Phase.READY or self._busy:
            return self._phase
        self._busy = True
        try:
            if (type(config) is not RestrictedConfig or not config.approved()
                    or type(budget) is not Budget or not budget.approved()):
                return self._hold("configuration_or_budget_rejected")
            armed = self._now()
            end = armed + budget.total_ms
            if not _time(end):
                return self._hold("deadline_overflow")
            stop_until = end - budget.confirm_ms
            work_until = stop_until - budget.stop_ms
            fence = self._authority.claim(self._record.instance_id)
            if (type(fence) is not Fence or fence.instance_id != self._record.instance_id
                    or not _valid_id(fence.token) or fence.token == fence.instance_id):
                return self._hold("admission_authority_unavailable")
            self._fence = fence
            self._persist(Phase.ARMED, config=config, armed_ms=armed, fence=fence,
                          deadline_ms=end, work_until_ms=work_until,
                          stop_until_ms=stop_until)
            sent = self._before(work_until)
            ev = self._command(self._port.start(self._record.instance_id, fence, config,
                                                 work_until),
                               Operation.START, sent, work_until)
            self._persist(Phase.RUNNING, start=ev, start_dispatch_ms=sent)
            if self._now() >= work_until:
                # A known start that used the work allowance still gets its
                # reserved stop/confirmation window; no deadline is extended.
                self._busy = False
                return self.stop()
            return self._phase
        except Exception:
            return self._hold("start_uncertain_or_persistence_failure")
        finally:
            self._busy = False

    def tick(self):
        if self._phase is not Phase.RUNNING or self._busy:
            return self._phase
        try:
            if self._now() < self._record.work_until_ms:
                return self._phase
        except Exception:
            return self._hold("clock_uncertain")
        return self.stop()

    def stop(self):
        if self._phase is not Phase.RUNNING or self._busy:
            return self._phase
        self._busy = True
        try:
            row = self._record
            self._before(row.stop_until_ms)
            self._persist(Phase.STOPPING, reason=("work_cutoff" if self._last >= row.work_until_ms else "stop_requested"))
            sent = self._before(row.stop_until_ms)
            ev = self._command(self._port.stop(row.instance_id, self._fence, row.stop_until_ms),
                               Operation.STOP, sent, row.stop_until_ms)
            self._persist(Phase.CONFIRMING, stop=ev, stop_dispatch_ms=sent)
            sent = self._before(row.deadline_ms)
            result = self._port.list(row.instance_id, self._fence, row.deadline_ms)
            if type(result) is not ListEvidence:
                return self._hold("confirmation_missing")
            self._command(result.command, Operation.LIST, sent, row.deadline_ms)
            obs = result.observation
            if (type(obs) is not Observation or obs.instance_id != row.instance_id
                    or not _time(obs.observed_ms)
                    or not sent <= obs.observed_ms <= result.command.finished_ms
                    or obs.observed_ms <= ev.finished_ms
                    or obs.complete is not True or obs.independent_host is not True
                    or obs.explicitly_terminated is not True
                    or obs.whole_tree_accounted is not True
                    or type(obs.remaining) is not int or obs.remaining != 0):
                return self._hold("termination_not_positively_confirmed")
            expected = self._record
            proposed = replace(expected, phase=Phase.FINALIZED,
                               revision=expected.revision + 1, confirmation=result)
            verified_after = self._before(row.deadline_ms)
            receipt = self._journal.finalize_before(expected, proposed, row.deadline_ms)
            received = self._now()
            proof = receipt.proof if type(receipt) is FinalizationReceipt else None
            if (type(proof) is not Completion
                    or proof.instance_id != row.instance_id or proof.fence != self._fence
                    or type(proof.revision) is not int or proof.revision != proposed.revision
                    or type(proof.deadline_ms) is not int or proof.deadline_ms != row.deadline_ms
                    or type(proof.head_sequence) is not int or proof.head_sequence < 0
                    or type(proof.head_digest) is not str or len(proof.head_digest) != 64
                    or any(c not in "0123456789abcdef" for c in proof.head_digest)
                    or not _time(proof.confirmed_ms)
                    or not verified_after <= proof.confirmed_ms <= received < row.deadline_ms
                    or receipt.record != proposed):
                return self._hold("live_finalization_unconfirmed")
            self._record = receipt.record
            if self._journal.read() != receipt.record:
                return self._hold("finalization_readback_mismatch")
            self._before(row.deadline_ms)
            if self._journal.verify_completion(receipt) is not True:
                return self._hold("live_finalization_witness_rejected")
            self._before(row.deadline_ms)
            self._phase = Phase.TERMINATED
            return self._phase
        except Exception:
            return self._hold("stop_or_confirmation_uncertain")
        finally:
            self._busy = False

    def synthetic_evidence(self, expected, receipt_bytes, artifacts):
        """Delegate NZ-015 integrity/fixture checks; never grant admission.

        For this candidate the instance UUID must be the NZ-015 run_id.
        A lifecycle confirmation alone is not a fixture or evidence PASS.
        """
        result = validate_boundary(expected, receipt_bytes, artifacts)
        bound = (self._phase is Phase.TERMINATED and type(expected) is dict
                 and expected.get("run_id") == self._record.instance_id
                 and self._record.reason == "stop_requested")
        if bound and result["verdict"] == "PASS_SYNTHETIC":
            row = self._record
            deadline = json.loads(receipt_bytes)["deadline"]
            accounting = json.loads(artifacts["tree-accounting.json"])
            bound = (deadline["armed_ms"] == row.armed_ms
                     and deadline["deadline_ms"] == row.deadline_ms
                     and row.start_dispatch_ms <= deadline["launch_ms"] <= row.start.finished_ms
                     and row.stop_dispatch_ms <= deadline["teardown_ms"] <= row.confirmation.observation.observed_ms
                     and accounting["checked_ms"] == row.confirmation.observation.observed_ms)
        return {
            "verdict": ("PASS_SYNTHETIC" if bound and
                        result["verdict"] == "PASS_SYNTHETIC" else "HOLD"),
            "lifecycle": self._phase.value,
            "nz015": result,
            "mode": "SYNTHETIC_ONLY",
            "native_admission": "NO_NATIVE_ADMISSION",
            "physical_boundary": "HOLD_EXTERNAL_BOUNDARY",
        }
