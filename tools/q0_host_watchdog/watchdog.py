"""NZ361 host-only watchdog research candidate; no bundled native authority.

Run watch() inside an independently launched dedicated watchdog process.
No CLI, VM creation/start, native subprocess, or product integration. The
operator must supply separately trusted implementations of the ports below.
Default native port refuses before arming. Synthetic tests only.
"""
from abc import ABC, abstractmethod
from dataclasses import asdict, dataclass
import hashlib
import json
import re
import threading
import time
import uuid

NS = 1_000_000_000
MAX_SESSION = 60 * NS
MAX_WORK = 45 * NS
MAX_HEARTBEAT = 2 * NS
MAX_COMMAND = 5 * NS
LATCH_BUDGET = 250_000_000
POLL_NS = 10_000_000


class Hold(ValueError):
    pass


def need(ok, reason):
    if not ok:
        raise Hold(reason)


def digest(value):
    return hashlib.sha256(json.dumps(asdict(value), sort_keys=True,
        separators=(",", ":"), ensure_ascii=True, allow_nan=False).encode("ascii")).hexdigest()


def hexpin(value, size):
    return (type(value) is str and len(value) == size and
            re.fullmatch(r"[0-9a-f]+", value) is not None and value != "0"*size)


def guid(value):
    return (type(value) is str and len(value) == 36 and
            re.fullmatch(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}",value)
            is not None and value != "00000000-0000-0000-0000-000000000000")


@dataclass(frozen=True)
class Plan:
    vm_guid: str
    run_id: str
    fence_id: str
    approval_sha256: str
    source_sha256: str
    host_epoch_sha256: str
    controller_identity_sha256: str
    observer_identity_sha256: str
    backend_identity_sha256: str
    watchdog_identity_sha256: str
    controller_pid: int
    controller_creation_id: int
    armed_ns: int
    stop_deadline_ns: int
    confirm_deadline_ns: int
    heartbeat_ns: int
    command_ns: int

    def validate(self):
        need(type(self) is Plan and guid(self.vm_guid) and
             hexpin(self.run_id,32) and hexpin(self.fence_id,32) and
             self.run_id != self.fence_id, "plan_identity")
        pins=(self.approval_sha256,self.source_sha256,self.host_epoch_sha256,
              self.controller_identity_sha256,self.observer_identity_sha256,self.backend_identity_sha256,
              self.watchdog_identity_sha256)
        need(all(hexpin(p,64) for p in pins) and len(set(pins[-4:]))==4,"plan_pins")
        need(type(self.controller_pid) is int and 0<self.controller_pid<2**32
             and type(self.controller_creation_id) is int and 0<self.controller_creation_id<2**64,
             "controller_process")
        times=(self.armed_ns,self.stop_deadline_ns,self.confirm_deadline_ns,self.heartbeat_ns,self.command_ns)
        need(all(type(v) is int for v in times) and
             0 <= self.armed_ns < self.stop_deadline_ns <= self.armed_ns+MAX_WORK
             and self.stop_deadline_ns < self.confirm_deadline_ns <= self.armed_ns+MAX_SESSION and 0 < self.heartbeat_ns <= MAX_HEARTBEAT and
             0 < self.command_ns <= MAX_COMMAND, "plan_deadline")


@dataclass(frozen=True)
class Fence:
    plan_sha256: str
    challenge: str
    consumed_ns: int
    registry_record_sha256: str


@dataclass(frozen=True)
class Heartbeat:
    plan_sha256: str
    vm_guid: str
    run_id: str
    controller_identity_sha256: str
    observer_identity_sha256: str
    controller_pid: int
    controller_creation_id: int
    observed_ns: int
    controller: str
    collector: str
    stop: bool


@dataclass(frozen=True)
class StopLatch:
    plan_sha256: str
    fence_sha256: str
    vm_guid: str
    run_id: str
    reason: str
    latched_ns: int


@dataclass(frozen=True)
class StopCall:
    """The entire allowed host command. No command text/path/arguments from guest."""
    vm_guid: str
    run_id: str
    plan_sha256: str
    latch_sha256: str
    deadline_ns: int
    operation: str = "Stop-VM"
    mode: str = "TurnOff"


@dataclass(frozen=True)
class CommandResult:
    call_sha256: str
    vm_guid: str
    completed_ns: int
    outcome: str  # RETURNED_OK / FAILED / UNKNOWN


@dataclass(frozen=True)
class OffEvidence:
    call_sha256: str
    vm_guid: str
    run_id: str
    observer_identity_sha256: str
    observed_ns: int
    state: str
    management_operation: str
    match_count: int


class ProtectedAuthority(ABC):
    """External operator-owned port. No implementation here.

    claim atomically consumes externally approved exact plan/run/fence, unique
    across processes/restarts and unresolved GUID. The challenge is fresh.
    read_fence independently reads that exact durable consumed record; only
    the winner receives a receipt. No caller-provided hashes as authority.
    Authority verifies principal/process/session/epoch/source/ownership and
    immutable allowlist independently, prohibits boot before watchdog readiness.
    STOP is append-only sticky, closes admission for this fence. Neither STOP
    nor UNCERTAIN may release/reissue the fence, even after restart.
    """
    @abstractmethod
    def claim(self, plan, challenge): ...
    @abstractmethod
    def read_fence(self, plan, challenge): ...
    @abstractmethod
    def latch_stop(self, latch): ...
    @abstractmethod
    def read_stop(self, plan): ...


class HostBackend(ABC):
    """Exactly one Stop-VM TurnOff operation on the resolved exact GUID.

    Future native backend must independently fence ownership/identity before
    dispatch, resolve exactly one object by GUID, reject aliases or ambiguity,
    enforce absolute call deadline in independently supervised host process,
    and never target other VMs or start/retry. Python worker timeout alone
    does not terminate a host management operation.
    """
    @abstractmethod
    def stop_vm_turn_off(self, call): ...


class NativeUnavailable(HostBackend):
    def stop_vm_turn_off(self, call):
        raise Hold("native_backend_unavailable")


class IndependentObserver(ABC):
    """Separate trusted host reader, never uses command success as Off proof."""
    @abstractmethod
    def read_off(self, call): ...


class Mailbox:
    """Latest immutable observation from separately trusted host observer.

    No blocking pipe or controller call on watchdog loop. If the producer
    stalls/dies, last observation expires. Producer identity and process
    separation require external physical verification, not this object.
    STOP or death cannot be overwritten by a subsequent healthy observation.
    """
    def __init__(self, plan):
        need(type(plan) is Plan,"mailbox_plan")
        plan.validate()
        self.plan_sha256=digest(plan)
        self._plan=plan
        self._latest = None
        self._sticky = None
        self._lock = threading.Lock()

    def publish(self, observation):
        with self._lock:
            if self._sticky is not None:
                return
            p=self._plan
            if (type(observation) is not Heartbeat or observation.plan_sha256!=self.plan_sha256
                    or observation.vm_guid!=p.vm_guid or observation.run_id!=p.run_id
                    or observation.controller_identity_sha256!=p.controller_identity_sha256
                    or observation.observer_identity_sha256!=p.observer_identity_sha256
                    or type(observation.controller_pid) is not int or observation.controller_pid!=p.controller_pid
                    or type(observation.controller_creation_id) is not int
                    or observation.controller_creation_id!=p.controller_creation_id
                    or type(observation.observed_ns) is not int
                    or observation.observed_ns<p.armed_ns
                    or (self._latest is not None and observation.observed_ns<self._latest.observed_ns)):
                self._sticky=object()
                return
            if (observation.stop is not False or observation.controller != "ALIVE"
                    or observation.collector != "ALIVE"):
                self._sticky=observation
            self._latest=observation

    def snapshot(self):
        # No waiting on even this short in-process lock.
        if not self._lock.acquire(blocking=False):
            return None
        try:
            return self._sticky if self._sticky is not None else self._latest
        finally:
            self._lock.release()


@dataclass(frozen=True)
class Report:
    plan_sha256: str
    vm_guid: str
    run_id: str
    status: str
    reason: str
    fence_sha256: str
    latch_sha256: str
    latched_ns: int
    call_sha256: str
    command_deadline_ns: int
    confirm_deadline_ns: int
    stop_persisted: bool
    command: str
    command_result_sha256: str | None
    off: str
    off_evidence_sha256: str | None
    native_qualified: bool = False
    operational_authority: bool = False


def _reason(plan, observation, now):
    if now >= plan.stop_deadline_ns:
        return "DEADLINE"
    if observation is None:
        return "OBSERVATION_LOST" if now-plan.armed_ns >= plan.heartbeat_ns else None
    if (type(observation) is not Heartbeat or observation.plan_sha256 != digest(plan)
            or observation.vm_guid != plan.vm_guid or observation.run_id != plan.run_id
            or observation.controller_identity_sha256 != plan.controller_identity_sha256
            or observation.observer_identity_sha256 != plan.observer_identity_sha256
            or type(observation.controller_pid) is not int or observation.controller_pid!=plan.controller_pid
            or type(observation.controller_creation_id) is not int
            or observation.controller_creation_id!=plan.controller_creation_id
            or type(observation.observed_ns) is not int
            or not plan.armed_ns <= observation.observed_ns <= now
            or type(observation.stop) is not bool
            or observation.controller not in ("ALIVE","DEAD","UNKNOWN")
            or observation.collector not in ("ALIVE","DEAD","UNKNOWN")):
        return "OBSERVATION_INVALID"
    if observation.stop:
        return "STOP"
    if observation.controller == "DEAD":
        return "CONTROLLER_DEAD"
    if observation.controller != "ALIVE" or observation.collector != "ALIVE":
        return "OBSERVATION_LOST"
    if now-observation.observed_ns >= plan.heartbeat_ns:
        return "OBSERVATION_LOST"
    return None


def _bounded(action, deadline, clock, sleep):
    """One daemon worker, never join an unresponsive port. No native effects here.

    A real host adapter must provide independent process fencing; a stalled
    worker may still be alive after TIMEOUT. No cancellation/exit is inferred.
    """
    if clock() >= deadline:
        return "TIMEOUT",None
    done=threading.Event()
    outcome=[]
    def worker():
        try:
            if clock() >= deadline:
                outcome.append(("TIMEOUT",None))
            else:
                value=action()
                outcome.append(("RETURNED",value))
        except BaseException:
            outcome.append(("ERROR",None))
        finally:
            done.set()
    threading.Thread(target=worker,daemon=True,name="q0-watchdog-port").start()
    while clock() < deadline:
        if done.is_set():
            if clock() >= deadline:
                break
            return outcome[0]
        sleep(min(POLL_NS, max(0,deadline-clock()))/NS)
    return "TIMEOUT",None


def watch(plan, authority, mailbox, observer, backend=None, *,
          clock=time.monotonic_ns, sleep=time.sleep):
    """One-shot process main. No restart, boot, CLI, or native default.

    clock/sleep injection is for deterministic synthetic qualification only.
    An authorized host process must use monotonic_ns/sleep and verify its
    own launch independently before controller boot. Never run this beside
    an untrusted agent in its process.
    """
    need(type(plan) is Plan,"plan_type")
    plan.validate()
    backend=NativeUnavailable() if backend is None else backend
    need(isinstance(authority,ProtectedAuthority) and type(mailbox) is Mailbox
         and isinstance(observer,IndependentObserver) and isinstance(backend,HostBackend)
         and backend is not observer and mailbox.plan_sha256==digest(plan), "trusted_ports_required")
    need(type(backend) is not NativeUnavailable,"native_backend_unavailable")
    now=clock()
    need(plan.armed_ns <= now < plan.stop_deadline_ns,"arm_expired")
    challenge=uuid.uuid4().hex
    # Fence acquisition is bounded before any authorized operation.
    def claim():
        value=authority.claim(plan,challenge)
        return value,authority.read_fence(plan,challenge)
    state,pair=_bounded(claim,plan.stop_deadline_ns,clock,sleep)
    need(state=="RETURNED" and type(pair) is tuple and len(pair)==2,"fence_unavailable")
    receipt,readback=pair
    now=clock()
    need(type(receipt) is Fence and receipt==readback and type(readback) is Fence
         and receipt.plan_sha256==digest(plan) and receipt.challenge==challenge
         and type(receipt.consumed_ns) is int and plan.armed_ns<=receipt.consumed_ns<=now
         <plan.stop_deadline_ns and hexpin(receipt.registry_record_sha256,64),"fence_invalid")
    # External operator must observe this consumed fence and live process;
    # neither a Python return nor this receipt authorizes boot by itself.
    while True:
        now=clock()
        reason=_reason(plan,mailbox.snapshot(),now)
        if reason is not None:
            break
        sleep(min(POLL_NS,plan.stop_deadline_ns-now)/NS)
    latch=StopLatch(digest(plan),digest(receipt),plan.vm_guid,plan.run_id,reason,now)
    latch_sha=digest(latch)

    def persist():
        authority.latch_stop(latch)
        return authority.read_stop(plan)
    latch_cutoff=min(now+LATCH_BUDGET,now+max(1,plan.command_ns//4),plan.confirm_deadline_ns)
    latch_state,stored=_bounded(persist,latch_cutoff,clock,sleep)
    persisted=latch_state=="RETURNED" and type(stored) is StopLatch and stored==latch
    # Pre-consumed exact fence authorizes one emergency STOP even if evidence
    # storage fails. The failure remains UNCERTAIN forever; operator must
    # reconcile. This also avoids waiting on a blocked collector/ledger.
    call=StopCall(plan.vm_guid,plan.run_id,digest(plan),latch_sha,
                  min(now+plan.command_ns,plan.confirm_deadline_ns))
    command_started=clock()
    command_state,result=_bounded(lambda:backend.stop_vm_turn_off(call),
                                  call.deadline_ns,clock,sleep)
    command="TIMEOUT" if command_state=="TIMEOUT" else "UNKNOWN"
    command_pin=None
    if (command_state=="RETURNED" and type(result) is CommandResult
            and result.call_sha256==digest(call) and result.vm_guid==plan.vm_guid
            and type(result.completed_ns) is int
            and command_started<=result.completed_ns<call.deadline_ns
            and result.completed_ns<=clock()
            and result.outcome in ("RETURNED_OK","FAILED","UNKNOWN")):
        command=result.outcome
        command_pin=digest(result)
    # Separate independent readback, even after command failure if time remains.
    # An Off observation cannot erase UNKNOWN/TIMEOUT or failed durable latch.
    query_started=clock()
    obs_state,evidence=_bounded(lambda:observer.read_off(call),
                               plan.confirm_deadline_ns,clock,sleep)
    off="NOT_VERIFIED"
    off_pin=None
    if (obs_state=="RETURNED" and type(evidence) is OffEvidence
            and evidence.call_sha256==digest(call) and evidence.vm_guid==plan.vm_guid
            and evidence.run_id==plan.run_id
            and evidence.observer_identity_sha256==plan.observer_identity_sha256
            and type(evidence.observed_ns) is int
            and query_started<=evidence.observed_ns<plan.confirm_deadline_ns
            and evidence.observed_ns<=clock()
            and evidence.state=="Off" and evidence.management_operation=="COMPLETE"
            and type(evidence.match_count) is int and evidence.match_count==1):
        off="OFF_READBACK"
        off_pin=digest(evidence)
    status=("STOP_EVIDENCE_CONSISTENT" if persisted and command=="RETURNED_OK"
            and off=="OFF_READBACK" else "UNCERTAIN")
    return Report(digest(plan),plan.vm_guid,plan.run_id,status,reason,digest(receipt),latch_sha,
                  now,digest(call),call.deadline_ns,plan.confirm_deadline_ns,
                  persisted,command,command_pin,off,off_pin)
