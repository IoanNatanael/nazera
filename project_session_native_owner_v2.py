"""NZ762: private, disabled-default observation of existing Win32 mutex owner.

No production lifecycle is wired. No profile/DB access, session selection,
lock acquisition, retained duplicate, file identity, marker/ledger proof or
operational authority. A cooperating independently selected host must supply
one stable epoch. POSIX is a refusal, never a Windows-equivalent witness.
"""
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
import os
from pathlib import Path
import re
import sys
import threading
from types import ModuleType

VERSION = "project-session-native-owner-v2-mutex-only"


@dataclass(frozen=True, eq=False, repr=False)
class SelectedHostEpoch:
    """Private host lifecycle epoch. Not a request or proof by itself.

    Return the very same object while the independently approved host and
    selection are current. The host mints generation once, never from browser,
    model, path or pairing token. Its closing latch is sticky for this epoch.
    No concrete production lifecycle is provided or inferred here.
    """
    paths: object
    pid: int
    generation: str
    stop_latch: threading.Event
    closing_latch: threading.Event


class ReviewedHostLifecycle(ABC):
    """Cooperating, independently approved host selection; no default port.

    One observer attempt per lifecycle instance. A new approved selection is
    a new host lifecycle/epoch, not a way to retry a poisoned instance.
    Trusted in-process code only; not a boundary against arbitrary Python.
    """
    def __init__(self):
        self._native_attempt_lock = threading.Lock()
        self._native_attempted = False

    @abstractmethod
    def observe_epoch(self) -> SelectedHostEpoch:
        """Return exact existing selected epoch, or raise if no longer current."""

    def _claim_native_observer(self):
        # Called via this exact base method, never a subclass's override.
        with self._native_attempt_lock:
            if self._native_attempted is not False:
                return False
            self._native_attempted = True
            return True


@dataclass(frozen=True, repr=False)
class _WindowsMutexWitness:
    """Private retained registry key/handle/epoch, NOT a filesystem identity.

    A cooperating owner must keep original handles alive; this object neither
    owns nor extends their lifetime. Never serialize as a v1 FileIdentity.
    Native CompareObjectHandles is measured separately at each observation.
    """
    canonical_key: str
    retained_handle: int
    generation: str


@dataclass(frozen=True, eq=False, repr=False)
class _RegistrySnapshot:
    epoch: SelectedHostEpoch
    registry: dict = field(repr=False)
    witnesses: tuple[_WindowsMutexWitness, ...] = field(repr=False)


@dataclass(frozen=True)
class NativeOwnerObservation:
    """Status only; internal handle, path, generation and identity never leave."""
    status: str
    windows_mutex_observed: bool = False
    version: str = VERSION
    read_only: bool = True
    file_identity_measured: bool = False
    stop_marker_ledger_measured: bool = False
    metadata_measured: bool = False
    operational_authority: bool = False
    native_start_authorized: bool = False
    memory_enabled: bool = False


class _Refusal(RuntimeError):
    pass


_FIXED_REFUSALS = frozenset((
    "HOLD_EXISTING_HOST_MODULES_UNAVAILABLE", "HOLD_HOST_EPOCH_ALREADY_ATTEMPTED",
    "HOLD_HOST_EPOCH_CHANGED", "HOLD_HOST_EPOCH_INVALID",
    "HOLD_HOST_GENERATION_ALREADY_ATTEMPTED", "HOLD_HOST_GENERATION_LIMIT",
    "HOLD_INDEPENDENT_HOST_LIFECYCLE_REQUIRED", "HOLD_KNOWN_REHEARSAL_OR_OFFLINE_OWNER",
    "HOLD_HOST_LIFECYCLE_OBSERVATION_FAILED", "HOLD_MUTEX_REGISTRY_CHANGED",
    "HOLD_MUTEX_SCOPE_CHANGED", "HOLD_NATIVE_OWNER_POISONED",
    "HOLD_NATIVE_WINDOWS_REQUIRED", "HOLD_OWNER_PID_CHANGED",
    "HOLD_RETAINED_MUTEX_CHANGED", "HOLD_RETAINED_MUTEX_MISSING",
    "HOLD_SELECTED_PATHS_INVALID", "HOLD_SELECTION_CHANGED",
    "HOLD_STOP_LATCH_CHANGED", "HOLD_STOP_OR_CLOSING",
))


def _fixed_refusal(exc):
    # Never render an exception from a cooperating callback/native port.
    # Only the small fixed internal vocabulary can become a public status.
    if (type(exc) is _Refusal and len(exc.args) == 1
            and type(exc.args[0]) is str and exc.args[0] in _FIXED_REFUSALS):
        return exc.args[0]
    return "HOLD_NATIVE_OWNER_OBSERVATION_FAILED"


def _need(condition, reason):
    if not condition:
        raise _Refusal(reason)


def _windows():
    return os.name == "nt" and sys.platform == "win32"


def _epoch_header(epoch):
    _need(type(epoch) is SelectedHostEpoch and type(epoch.pid) is int
          and epoch.pid == os.getpid() and type(epoch.generation) is str
          and re.fullmatch(r"[a-f0-9]{32}", epoch.generation) is not None
          and epoch.generation != "0" * 32, "HOLD_HOST_EPOCH_INVALID")


class _EpochClaims:
    """Bounded process-local no-reclaim memory; retain no paths or handles."""
    def __init__(self):
        self._lock = threading.Lock()
        self._spent = set()

    def claim(self, epoch):
        _epoch_header(epoch)
        key = (epoch.pid, epoch.generation)
        with self._lock:
            _need(key not in self._spent, "HOLD_HOST_GENERATION_ALREADY_ATTEMPTED")
            _need(len(self._spent) < 4096, "HOLD_HOST_GENERATION_LIMIT")
            self._spent.add(key)


_generation_claims = _EpochClaims()


def _epoch_shape(epoch, storage, authority):
    _epoch_header(epoch)
    _need(type(epoch.stop_latch) is threading.Event
          and type(epoch.closing_latch) is threading.Event
          and epoch.stop_latch is authority._STOP
          and epoch.stop_latch is not epoch.closing_latch, "HOLD_STOP_LATCH_CHANGED")
    _need(not epoch.stop_latch.is_set() and not epoch.closing_latch.is_set(), "HOLD_STOP_OR_CLOSING")
    paths = epoch.paths
    _need(type(paths) is storage.StoragePaths and all(
          type(p) is type(Path()) and p.is_absolute() and p != Path(p.anchor)
          and ".." not in p.parts and len(str(p)) <= 4096
          and not p.drive.startswith("\\\\") for p in (paths.profile, paths.workspace))
          and paths.workspace in (paths.profile, paths.profile / "workspace"), "HOLD_SELECTED_PATHS_INVALID")
    return paths


class _EpochBinder:
    """Actual registry identity checks under existing lock order; no OS proof.

    The helper is deliberately separate so POSIX tests can exercise pure state
    transitions using inert synthetic selected entries without calling Win32 or
    manufacturing a positive NativeOwnerObservation. Caller holds storage.LOCK
    then profile_guard._LOCK. Every ambiguity poisons this binder permanently.
    """
    def __init__(self):
        self._snapshot = None
        self._poisoned = False

    def poison(self):
        self._poisoned = True
        self._snapshot = None

    def capture_locked(self, epoch, storage, guard, authority):
        _need(not self._poisoned, "HOLD_NATIVE_OWNER_POISONED")
        try:
            if self._snapshot is not None:
                _need(self._snapshot.epoch is epoch, "HOLD_HOST_EPOCH_CHANGED")
            paths = _epoch_shape(epoch, storage, authority)
            _need(guard._PID == os.getpid() == epoch.pid, "HOLD_OWNER_PID_CHANGED")
            _need(storage._session_paths is paths, "HOLD_SELECTION_CHANGED")
            # Never resolve/inspect a user path. Existing profile_guard keys
            # were normalized by the original approved selection/acquisition.
            keys = tuple(dict.fromkeys(os.path.normcase(str(p)) for p in (paths.profile, paths.workspace)))
            _need(len(keys) == (1 if paths.profile == paths.workspace else 2), "HOLD_MUTEX_SCOPE_CHANGED")
            registry = guard._HANDLES
            _need(type(registry) is dict, "HOLD_MUTEX_REGISTRY_CHANGED")
            witnesses = []
            for key in keys:
                handle = registry.get(key)
                _need(type(handle) is int and handle > 0, "HOLD_RETAINED_MUTEX_MISSING")
                witnesses.append(_WindowsMutexWitness(key, handle, epoch.generation))
            _need(len({w.retained_handle for w in witnesses}) == len(witnesses), "HOLD_MUTEX_SCOPE_CHANGED")
            snapshot = _RegistrySnapshot(epoch, registry, tuple(witnesses))
            if self._snapshot is not None:
                old = self._snapshot
                _need(old.epoch is epoch, "HOLD_HOST_EPOCH_CHANGED")
                _need(old.registry is registry, "HOLD_MUTEX_REGISTRY_CHANGED")
                _need(old.witnesses == snapshot.witnesses, "HOLD_RETAINED_MUTEX_CHANGED")
            else:
                self._snapshot = snapshot
            _need(not epoch.stop_latch.is_set() and not epoch.closing_latch.is_set(), "HOLD_STOP_OR_CLOSING")
            return snapshot
        except BaseException:
            self.poison()
            raise


def _observe_existing_windows_objects(binder, epoch):
    # Native implementation only. No fallback or dependency injection for
    # the comparator. Importing the fixture module does not construct its owner.
    _need(_windows(), "HOLD_NATIVE_WINDOWS_REQUIRED")
    # A missing host module is not a reason to create a fresh registry or
    # STOP Event. Only an already selected, independently bound host may
    # supply these actual objects.
    storage = sys.modules.get("storage_paths")
    guard = sys.modules.get("profile_guard")
    authority = sys.modules.get("execution_authority")
    _need(all(type(module) is ModuleType for module in (storage, guard, authority)),
          "HOLD_EXISTING_HOST_MODULES_UNAVAILABLE")
    _need(not _known_nonproduction_owner(authority), "HOLD_KNOWN_REHEARSAL_OR_OFFLINE_OWNER")
    _epoch_shape(epoch, storage, authority)
    from project_native_transaction_owner import _check_mutex

    # Same lock order as storage_paths.session_paths(), but no resolver call.
    # Actual comparison only opens existing named objects temporarily, never
    # waits/acquires or duplicates a retained handle. No host callbacks here.
    with storage.LOCK, guard._LOCK:
        before = binder.capture_locked(epoch, storage, guard, authority)
        for witness in before.witnesses:
            _need(not epoch.stop_latch.is_set() and not epoch.closing_latch.is_set(), "HOLD_STOP_OR_CLOSING")
            _check_mutex(witness.canonical_key, witness.retained_handle)
            binder.capture_locked(epoch, storage, guard, authority)


def _known_nonproduction_owner(authority):
    # Existing sticky R1 attempt and historical OFFLINE_DEMO mode cannot be
    # treated as production. Absence of these markers is NOT positive
    # production provenance; a separately approved lifecycle still must exist.
    rehearsal = sys.modules.get("project_file_import_rehearsal_fixture")
    return ((rehearsal is not None and getattr(rehearsal, "_ATTEMPTED", None) is not False)
            or getattr(authority.restricted_policy, "OFFLINE_DEMO", None) is not False)


def _read_lifecycle_epoch(lifecycle):
    try:
        return lifecycle.observe_epoch()
    except (KeyboardInterrupt, SystemExit):
        raise
    except BaseException:
        raise _Refusal("HOLD_HOST_LIFECYCLE_OBSERVATION_FAILED") from None


class _ObservationState:
    """Linearization of admission/poison/final status; no native callbacks."""
    def __init__(self):
        self._lock = threading.Lock()
        self._active = False
        self._poisoned = False

    def begin(self):
        with self._lock:
            if self._poisoned:
                return NativeOwnerObservation("HOLD_NATIVE_OWNER_POISONED")
            if self._active:
                self._poisoned = True
                return NativeOwnerObservation("HOLD_NATIVE_OWNER_BUSY_POISONED")
            self._active = True
            return None

    def finish(self, status, native_compared, epoch=None):
        with self._lock:
            # An overlapping invocation while work was active poisons the
            # outer result, including one ready to publish. Admission and
            # final result construction share this same short state lock.
            if self._poisoned or not self._active:
                status, native_compared = "HOLD_NATIVE_OWNER_POISONED", False
            elif native_compared:
                # Final fast STOP/closing observation at the same
                # linearization point. Only exact built-in Event objects and
                # the already-loaded authority module; no host callback.
                authority = sys.modules.get("execution_authority")
                if (type(epoch) is not SelectedHostEpoch or type(authority) is not ModuleType
                        or type(epoch.stop_latch) is not threading.Event
                        or type(epoch.closing_latch) is not threading.Event
                        or authority.__dict__.get("_STOP") is not epoch.stop_latch):
                    status, native_compared = "HOLD_STOP_LATCH_CHANGED", False
                elif epoch.stop_latch.is_set() or epoch.closing_latch.is_set():
                    status, native_compared = "HOLD_STOP_OR_CLOSING", False
                elif not _windows():
                    # The pure state seam is not a way to manufacture an
                    # observed native status on a non-Windows process.
                    status, native_compared = "HOLD_NATIVE_WINDOWS_REQUIRED", False
            if not native_compared:
                self._poisoned = True
            result = NativeOwnerObservation(status, windows_mutex_observed=native_compared)
            self._active = False
            return result


class NativeOwnerObserver:
    """Independent existing-mutex observation; disabled by default.

    Instantiate only in reviewed host-side code, not from an HTTP/model
    request. Native success is still HOLD: no files, marker or ledger read,
    no owner export, and no authority to open a project. No live lifecycle is
    wired at this source revision. An ambiguous instance cannot be retried.
    """
    def __init__(self, lifecycle=None, *, enabled=False):
        self._lifecycle = lifecycle
        self._enabled = enabled is True
        self._claimed = False
        self._epoch = None
        self._binder = _EpochBinder()
        self._state = _ObservationState()

    def observe(self):
        if not self._enabled:
            return NativeOwnerObservation("OFF")
        refusal = self._state.begin()
        if refusal is not None:
            return refusal
        status = "HOLD_NATIVE_OWNER_OBSERVATION_FAILED"
        compared = False
        fatal = None
        epoch = None
        try:
            _need(isinstance(self._lifecycle, ReviewedHostLifecycle), "HOLD_INDEPENDENT_HOST_LIFECYCLE_REQUIRED")
            _need(_windows(), "HOLD_NATIVE_WINDOWS_REQUIRED")
            if not self._claimed:
                _need(ReviewedHostLifecycle._claim_native_observer(self._lifecycle), "HOLD_HOST_EPOCH_ALREADY_ATTEMPTED")
                self._claimed = True
            # Call the cooperating owner only outside storage/registry locks.
            epoch = _read_lifecycle_epoch(self._lifecycle)
            _need(type(epoch) is SelectedHostEpoch, "HOLD_HOST_EPOCH_INVALID")
            if self._epoch is not None:
                _need(epoch is self._epoch, "HOLD_HOST_EPOCH_CHANGED")
            else:
                # Consume the host generation before the first native
                # observation. A different lifecycle instance must not retry
                # the same generation after a refusal/uncertainty.
                _generation_claims.claim(epoch)
                self._epoch = epoch
            _observe_existing_windows_objects(self._binder, epoch)
            _need(_read_lifecycle_epoch(self._lifecycle) is epoch, "HOLD_HOST_EPOCH_CHANGED")
            _observe_existing_windows_objects(self._binder, epoch)
            _need(not epoch.stop_latch.is_set() and not epoch.closing_latch.is_set(), "HOLD_STOP_OR_CLOSING")
            status, compared = "HOLD_NATIVE_MUTEX_OBSERVED_FILE_METADATA_UNAVAILABLE", True
        except _Refusal as exc:
            status = _fixed_refusal(exc)
            compared = False
        except BaseException as exc:
            status, compared = "HOLD_NATIVE_OWNER_OBSERVATION_FAILED", False
            if isinstance(exc, (KeyboardInterrupt, SystemExit)):
                fatal = exc
        finally:
            result = self._state.finish(status, compared, epoch)
            if not result.windows_mutex_observed:
                self._binder.poison()
        if fatal is not None:
            raise fatal
        return result
