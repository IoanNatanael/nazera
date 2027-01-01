"""NZ821 private D launch receipt state candidate. No issuer or bind authority.

The historical handoff returns StoragePaths but does not publish retained
directory handle ownership or a launch-specific consent receipt. This module
cannot turn an arbitrary callback, typed record, or OFFLINE_DEMO into proof.
Its private binder is for inert state regression and future reviewed wiring.
"""
from dataclasses import dataclass, field
import os
from pathlib import Path
import re
import threading

VERSION = "D_LAUNCH_RECEIPT_V2_STATE_ONLY"
MAX_AGE_NS = 2_000_000_000
MAX_LIFETIME_NS = 300_000_000_000


@dataclass(frozen=True)
class LaunchAdmission:
    status: str
    native_evidence_measured: bool = False
    launch_authorized: bool = False
    operational_authority: bool = False
    listener_created: bool = False
    cleanup_qualified: bool = False


def launch_admission(*, enabled=False):
    """No production issuer exists; never accepts a caller's evidence."""
    return LaunchAdmission("HOLD_NATIVE_LAUNCH_RECEIPT_ISSUER_UNAVAILABLE"
                           if enabled is True else "OFF")


class _Refusal(RuntimeError):
    pass


def _need(ok, reason):
    if not ok:
        raise _Refusal(reason)


def _hex(value, width):
    return (type(value) is str and re.fullmatch(r"[a-f0-9]{%d}" % width, value) is not None
            and value != "0" * width)


@dataclass(frozen=True, repr=False)
class _SourcePin:
    # Must be supplied by an independently approved future source checker;
    # neither HEAD nor the candidate source can approve its own pin.
    commit: str
    tree: str
    manifest_sha256: str


@dataclass(frozen=True, eq=False, repr=False)
class _RetainedPair:
    # In a future issuer these must be the actual retained directory handles
    # and identities from the *same* private native handoff, not reopened paths.
    # This record alone is not native evidence.
    root: Path
    profile: Path
    root_id: tuple
    profile_id: tuple
    root_handle: int
    profile_handle: int
    registry: dict = field(repr=False)
    mutex: int


@dataclass(frozen=True, eq=False, repr=False)
class _Epoch:
    pin: _SourcePin
    session: object
    pid: int
    retained: _RetainedPair
    challenge_sha256: str
    action: str
    consent_ns: int
    expires_ns: int
    stop_latch: threading.Event
    closing_latch: threading.Event


@dataclass(frozen=True, eq=False, repr=False)
class _Observation:
    epoch: _Epoch
    retained: _RetainedPair
    observed_ns: int


def _ordinary_path(path):
    return (type(path) is type(Path()) and path.is_absolute()
            and path != Path(path.anchor) and ".." not in path.parts
            and not str(path).startswith("\\\\") and len(str(path)) <= 4096
            and re.fullmatch(r"NZ379-[a-f0-9]{32}", path.name) is not None)


def _directory_id(value):
    return type(value) is tuple and len(value) == 2 and all(type(n) is int and n > 0 for n in value)


def _readback(pin, epoch, observed, now_ns, storage, guard, authority):
    # Pure state readback under the existing lock order. No native calls or
    # path resolution, no path reads, no selection/acquisition or DACL claim.
    _need(type(pin) is _SourcePin and _hex(pin.commit, 40) and _hex(pin.tree, 40)
          and _hex(pin.manifest_sha256, 64), "HOLD_INDEPENDENT_SOURCE_PIN")
    _need(type(epoch) is _Epoch and epoch.pin is pin
          and type(observed) is _Observation and observed.epoch is epoch,
          "HOLD_FOREIGN_EPOCH")
    _need(type(epoch.action) is str and epoch.action == "START OFFLINE" and _hex(epoch.challenge_sha256, 64),
          "HOLD_LAUNCH_CONSENT")
    _need(all(type(n) is int for n in (now_ns, epoch.consent_ns, epoch.expires_ns, observed.observed_ns))
          and 0 <= epoch.consent_ns <= observed.observed_ns <= now_ns < epoch.expires_ns
          and 0 < epoch.expires_ns - epoch.consent_ns <= MAX_LIFETIME_NS
          and now_ns - observed.observed_ns <= MAX_AGE_NS,
          "HOLD_STALE_OR_EXPIRED")
    _need(type(epoch.pid) is int and epoch.pid == os.getpid() == guard._PID,
          "HOLD_FOREIGN_PROCESS")
    _need(type(epoch.stop_latch) is threading.Event and type(epoch.closing_latch) is threading.Event
          and epoch.stop_latch is authority._STOP and epoch.stop_latch is not epoch.closing_latch
          and not epoch.stop_latch.is_set() and not epoch.closing_latch.is_set(),
          "HOLD_STOP_OR_CLOSING")
    session, pair = epoch.session, epoch.retained
    _need(type(session) is storage.StoragePaths and storage._session_paths is session
          and type(pair) is _RetainedPair and observed.retained is pair
          and session.profile is pair.profile and session.workspace is pair.profile
          and _ordinary_path(pair.root) and _ordinary_path(pair.profile)
          and str(pair.profile.parent) == str(pair.root),
          "HOLD_SELECTED_SCOPE_CHANGED")
    _need(_directory_id(pair.root_id) and _directory_id(pair.profile_id)
          and pair.root_id != pair.profile_id and pair.root_id[0] == pair.profile_id[0]
          and all(type(h) is int and h > 0 for h in
                  (pair.root_handle, pair.profile_handle, pair.mutex))
          and len({pair.root_handle, pair.profile_handle, pair.mutex}) == 3,
          "HOLD_RETAINED_IDENTITY")
    key = os.path.normcase(str(pair.profile))
    _need(type(pair.registry) is dict and guard._HANDLES is pair.registry
          and pair.registry == {key: pair.mutex},
          "HOLD_RETAINED_MUTEX_CHANGED")


class _ReceiptState:
    """One-use inert receipt state, not a production issuer or native witness.

    The caller of these private regression helpers supplies only synthetic
    observations. Future native issuance must be separately reviewed and
    must create its evidence inside the actual consent/retained-handle owner.
    No successful method returns permission, a capability, or a token.
    """
    def __init__(self, independently_pinned_source):
        self._pin = independently_pinned_source
        self._lock = threading.Lock()
        self._epoch = None
        self._observation_ns = None
        self._checked_now_ns = None
        self._spent = False

    def _check(self, epoch, observation, now_ns, storage, guard, authority):
        _readback(self._pin, epoch, observation, now_ns, storage, guard, authority)
        _need(self._epoch is None or self._epoch is epoch, "HOLD_FOREIGN_EPOCH")
        _need(self._observation_ns is None or observation.observed_ns > self._observation_ns,
              "HOLD_REPLAYED_OBSERVATION")
        _need(self._checked_now_ns is None or
              (now_ns >= self._checked_now_ns and observation.observed_ns >= self._checked_now_ns),
              "HOLD_MONOTONIC_REGRESSION")

    def capture(self, epoch, observation, now_ns, storage, guard, authority):
        with storage.LOCK, guard._LOCK, self._lock:
            _need(not self._spent, "HOLD_RECEIPT_SPENT")
            try:
                _need(self._epoch is None, "HOLD_RECEIPT_ALREADY_CAPTURED")
                self._check(epoch, observation, now_ns, storage, guard, authority)
                self._epoch = epoch
                self._observation_ns = observation.observed_ns
                self._checked_now_ns = now_ns
                _need(not epoch.stop_latch.is_set() and not epoch.closing_latch.is_set(),
                      "HOLD_STOP_OR_CLOSING")
                return LaunchAdmission("HOLD_SYNTHETIC_RECEIPT_CAPTURED_NO_NATIVE_PROOF")
            except BaseException:
                self._spent = True
                self._epoch = None
                raise

    def consume(self, epoch, observation, now_ns, storage, guard, authority):
        with storage.LOCK, guard._LOCK, self._lock:
            _need(not self._spent, "HOLD_RECEIPT_SPENT")
            self._spent = True  # never retry, including an uncertain attempt
            try:
                _need(self._epoch is not None, "HOLD_RECEIPT_NOT_CAPTURED")
                self._check(epoch, observation, now_ns, storage, guard, authority)
                _need(not epoch.stop_latch.is_set() and not epoch.closing_latch.is_set(),
                      "HOLD_STOP_OR_CLOSING")
                return LaunchAdmission("HOLD_SYNTHETIC_RECEIPT_CONSUMED_NO_NATIVE_PROOF")
            finally:
                self._epoch = None
