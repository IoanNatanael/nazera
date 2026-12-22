"""NZ-051: deterministic WSB CLI protocol adapter, no executable launcher.

Only a separately authenticated, independently bounded, atomic-fenced gateway
could implement the effect port. This module supplies neither that gateway nor
a production verifier. CLI observations never prove whole-instance teardown.
"""
from dataclasses import dataclass
import json
from threading import RLock
from typing import Protocol
from uuid import UUID

from tools.wsb_host_controller import (
    CommandEvidence, Fence, ListEvidence, Operation, RestrictedConfig,
)


MAX_STDOUT = 16_384
MAX_STDERR = 4_096
MAX_IDS = 128
MAX_PROOF = 4_096
OBSERVED_VERSION = "0.8.114.0"
RESTRICTED_XML = (
    "<Configuration>"
    "<vGPU>Disable</vGPU>"
    "<Networking>Disable</Networking>"
    "<ClipboardRedirection>Disable</ClipboardRedirection>"
    "<AudioInput>Disable</AudioInput>"
    "<VideoInput>Disable</VideoInput>"
    "<PrinterRedirection>Disable</PrinterRedirection>"
    "<ProtectedClient>Enable</ProtectedClient>"
    "</Configuration>"
)


class TransportRefused(RuntimeError):
    """No qualifying command evidence; caller must remain fail-closed."""


@dataclass(frozen=True)
class ExecutableIdentity:
    # Independently provisioned expected image identity; never a search path.
    package: str
    version: str
    sha256: str
    volume_serial: int
    file_id: str


@dataclass(frozen=True)
class CliRequest:
    operation: Operation
    instance_id: str
    fence: Fence
    deadline_ms: int
    executable: ExecutableIdentity
    args: tuple[str, ...]
    stdout_limit: int = MAX_STDOUT
    stderr_limit: int = MAX_STDERR


@dataclass(frozen=True)
class GatewayAttestation:
    request: CliRequest
    gateway_id: str
    executable: ExecutableIdentity
    valid_until_ms: int
    bounded_io: bool
    atomic_fence: bool
    proof: bytes  # opaque, verified by independently trusted verifier


@dataclass(frozen=True)
class DispatchPermit:
    attestation: GatewayAttestation
    proof: bytes


@dataclass(frozen=True)
class GatewayReceipt:
    request: CliRequest
    permit: DispatchPermit
    gateway_id: str
    executable: ExecutableIdentity
    started_ms: int
    finished_ms: int
    exit_code: int
    stdout: bytes
    stderr: bytes
    stdout_complete: bool
    stderr_complete: bool
    timed_out: bool
    slot_consumed_at_effect: bool
    proof: bytes


class Gateway(Protocol):
    """Trusted effect boundary contract, not implemented here.

    attest is read-only, scoped, and bounded by request.deadline_ms.
    dispatch MUST independently authenticate the permit and pin/revalidate
    the exact trusted executable, operation, args, identity, fence, and exact
    persisted cutoff, atomically consume the single operation slot at the
    effect boundary. Invalid/stale permit, fence, image, slot or deadline =>
    zero CLI effects. No shell, path lookup, arbitrary execution or retry.
    It must enforce the absolute deadline even if its own native calls stall,
    bound stdout/stderr while capturing (not only after return), and return
    authenticated evidence. Missing physical capability MUST refuse before
    dispatch. LIST's request is scoped to the instance even though its CLI
    args contain no --id; inventory is not exposed to the caller.
    """
    def attest(self, request: CliRequest) -> GatewayAttestation | None: ...
    def dispatch(self, request: CliRequest, permit: DispatchPermit) -> GatewayReceipt: ...


class GatewayVerifier(Protocol):
    """Separately trusted, read-only qualification/provenance verifier.

    Never trust gateway-supplied booleans, a hash or a proof blob by itself.
    Verify authentic exact executable/gateway identity and independently
    established bounded atomic-fenced capability; authorize exactly this
    request/attestation, and validate completion provenance. Both methods
    must themselves be bounded and non-effecting. No implementation here.
    """
    def authorize(self, gateway: Gateway, request: CliRequest,
                  attestation: GatewayAttestation) -> DispatchPermit | None: ...
    def verify_receipt(self, gateway: Gateway, request: CliRequest,
                       permit: DispatchPermit, receipt: GatewayReceipt) -> bool: ...


def _time(value):
    return type(value) is int and 0 <= value <= (1 << 63)-1


def _canonical_uuid(value):
    try:
        if type(value) is not str or len(value) != 36:
            return None
        parsed = UUID(value)
        canonical = str(parsed)
        return canonical if parsed.int and canonical == value.lower() else None
    except (ValueError, AttributeError, TypeError):
        return None


def _strict_uuid(value):
    return _canonical_uuid(value) == value and type(value) is str


def _hex(value, size):
    return (type(value) is str and len(value) == size
            and all(c in "0123456789abcdef" for c in value))


def _identity(value):
    return (type(value) is ExecutableIdentity and type(value.version) is str and value.version == OBSERVED_VERSION
            and type(value.package) is str and 1 <= len(value.package) <= 256
            and all(c.isascii() and (c.isalnum() or c in "._-") for c in value.package)
            and _hex(value.sha256, 64) and type(value.volume_serial) is int
            and 0 <= value.volume_serial < 2**64 and _hex(value.file_id, 32)
            and value.file_id != "0"*32)


def _proof(value):
    return type(value) is bytes and 1 <= len(value) <= MAX_PROOF


def _args(operation, instance_id, config):
    if operation is Operation.START:
        if type(config) is not RestrictedConfig or not config.approved():
            raise TransportRefused("restricted config required")
        return ("start", "--id", instance_id, "--config", RESTRICTED_XML, "--raw")
    if operation is Operation.STOP and config is None:
        return ("stop", "--id", instance_id, "--raw")
    if operation is Operation.LIST and config is None:
        return ("list", "--raw")
    raise TransportRefused("unsupported operation")


def _pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate key")
        result[key] = value
    return result


def _reject_constant(_value):
    raise ValueError("nonfinite JSON value")


def _json(raw):
    if type(raw) is not bytes or not 1 <= len(raw) <= MAX_STDOUT:
        raise TransportRefused("missing or oversized JSON")
    try:
        return json.loads(raw.decode("utf-8", "strict"), object_pairs_hook=_pairs,
                          parse_constant=_reject_constant)
    except (ValueError, UnicodeError, RecursionError, OverflowError) as exc:
        raise TransportRefused("malformed CLI JSON") from exc


def _parse_cli(operation, instance_id, raw):
    """Only NZ-036's exact observed shapes. Never positive Observation."""
    if operation is Operation.STOP:
        if type(raw) is not bytes or raw != b"":
            raise TransportRefused("unexpected stop output")
        return
    result = _json(raw)
    if operation is Operation.START:
        if (type(result) is not dict or set(result) != {"Id"}
                or _canonical_uuid(result["Id"]) != instance_id):
            raise TransportRefused("start identity/schema mismatch")
        return
    if operation is Operation.LIST:
        if type(result) is not dict or set(result) != {"WindowsSandboxEnvironments"}:
            raise TransportRefused("unknown list envelope")
        rows = result["WindowsSandboxEnvironments"]
        if type(rows) is not list or len(rows) > MAX_IDS:
            raise TransportRefused("invalid inventory")
        ids = set()
        for row in rows:
            if type(row) is not dict or set(row) != {"Id"}:
                raise TransportRefused("unknown inventory row")
            value = _canonical_uuid(row["Id"])
            if value is None or value in ids:
                raise TransportRefused("invalid or duplicate inventory identity")
            ids.add(value)
        # Present, absent and empty are equally insufficient for termination.
        # No inventory contents are returned to the caller.
        return
    raise TransportRefused("unsupported operation")


class WsbCliTransport:
    """HostTransport implementation with injected ports only; single-use.

    No native dispatch path exists in this module. A valid CLI acknowledgement
    is just CommandEvidence, never config/containment/termination attestation.
    Any refusal latches this adapter before return; no fallback or retry.
    """
    def __init__(self, clock, executable: ExecutableIdentity, gateway: Gateway | None = None,
                 verifier: GatewayVerifier | None = None):
        self._clock, self._executable = clock, executable
        self._gateway, self._verifier = gateway, verifier
        self._lock = RLock()
        self._last = None
        self._next = Operation.START
        self._binding = None
        self._busy = False
        self._held = False

    @property
    def held(self):
        with self._lock:
            return self._held

    def _now(self):
        now = self._clock()
        if not _time(now) or (self._last is not None and now < self._last):
            raise TransportRefused("untrusted monotonic clock")
        self._last = now
        return now

    def _before(self, deadline):
        now = self._now()
        if not _time(deadline) or now >= deadline or self._held:
            raise TransportRefused("deadline or authority unavailable")
        return now

    def _call(self, operation, instance_id, fence, deadline_ms, config=None):
        with self._lock:
            try:
                if (self._held or self._busy or operation is not self._next
                        or self._gateway is None or self._verifier is None
                        or not _identity(self._executable)
                        or not _strict_uuid(instance_id) or type(fence) is not Fence
                        or fence.instance_id != instance_id or not _strict_uuid(fence.token)
                        or fence.token == instance_id):
                    raise TransportRefused("unqualified port or operation")
                self._busy = True
                self._before(deadline_ms)
                binding = (instance_id, fence)
                if self._binding is not None and self._binding != binding:
                    raise TransportRefused("instance/fence changed")
                self._binding = binding
                request = CliRequest(operation, instance_id, fence, deadline_ms,
                                     self._executable, _args(operation, instance_id, config))
                # All effects are in dispatch only; attestation/verifier
                # ports must themselves have no effects. No default gateway.
                att = self._gateway.attest(request)
                now = self._before(deadline_ms)
                if (type(att) is not GatewayAttestation or type(att.request) is not CliRequest
                        or att.request != request
                        or att.executable != request.executable or not _identity(att.executable)
                        or not _strict_uuid(att.gateway_id) or not _time(att.valid_until_ms)
                        or not now < deadline_ms <= att.valid_until_ms
                        or att.bounded_io is not True or att.atomic_fence is not True
                        or not _proof(att.proof)):
                    raise TransportRefused("gateway attestation insufficient")
                permit = self._verifier.authorize(self._gateway, request, att)
                sent = self._before(deadline_ms)
                if (type(permit) is not DispatchPermit or permit.attestation is not att
                        or not _proof(permit.proof)
                        or request != CliRequest(operation, instance_id, fence, deadline_ms,
                                                self._executable, _args(operation, instance_id, config))):
                    raise TransportRefused("independent gateway authorization absent")
                # The gateway, not this earlier check, must enforce atomic
                # live fence/slot/deadline and image identity at effect.
                receipt = self._gateway.dispatch(request, permit)
                received = self._before(deadline_ms)
                if (type(receipt) is not GatewayReceipt or type(receipt.request) is not CliRequest
                        or receipt.request != request
                        or request != CliRequest(operation, instance_id, fence, deadline_ms,
                                                self._executable, _args(operation, instance_id, config))
                        or receipt.permit is not permit or receipt.gateway_id != att.gateway_id
                        or receipt.executable != request.executable or not _identity(receipt.executable)
                        or receipt.slot_consumed_at_effect is not True
                        or not _time(receipt.started_ms) or not _time(receipt.finished_ms)
                        or not sent <= receipt.started_ms <= receipt.finished_ms <= received
                        or type(receipt.exit_code) is not int or receipt.exit_code != 0
                        or receipt.timed_out is not False
                        or receipt.stdout_complete is not True or receipt.stderr_complete is not True
                        or type(receipt.stdout) is not bytes or len(receipt.stdout) > request.stdout_limit
                        or type(receipt.stderr) is not bytes or len(receipt.stderr) > request.stderr_limit
                        or receipt.stderr != b"" or not _proof(receipt.proof)):
                    raise TransportRefused("uncertain command receipt")
                if self._verifier.verify_receipt(self._gateway, request, permit, receipt) is not True:
                    raise TransportRefused("command provenance unverified")
                self._before(deadline_ms)
                _parse_cli(operation, instance_id, receipt.stdout)
                self._before(deadline_ms)
                evidence = CommandEvidence(operation, instance_id, receipt.finished_ms, True)
                self._next = {Operation.START: Operation.STOP,
                              Operation.STOP: Operation.LIST, Operation.LIST: None}[operation]
                return ListEvidence(evidence, None) if operation is Operation.LIST else evidence
            except BaseException as exc:
                self._held = True
                if not isinstance(exc, Exception):
                    raise
                # No CLI stderr/stdout, identifiers or proof material in errors.
                raise TransportRefused("WSB command unavailable or uncertain") from None
            finally:
                self._busy = False

    def start(self, instance_id, fence, config, deadline_ms) -> CommandEvidence:
        return self._call(Operation.START, instance_id, fence, deadline_ms, config)

    def stop(self, instance_id, fence, deadline_ms) -> CommandEvidence:
        return self._call(Operation.STOP, instance_id, fence, deadline_ms)

    def list(self, instance_id, fence, deadline_ms) -> ListEvidence:
        return self._call(Operation.LIST, instance_id, fence, deadline_ms)
