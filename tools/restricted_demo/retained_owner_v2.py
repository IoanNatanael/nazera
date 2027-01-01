"""NZ841 private D retained owner candidate; no production issuer or START.

Historical NZ390 handoff is unchanged. The native branch is deliberately
unwired until independently qualified source/console/owner integration.
"""
from abc import ABC, abstractmethod
from contextlib import contextmanager, ExitStack
from dataclasses import dataclass
import hashlib
import os
from pathlib import Path
import secrets
import sys
import threading
import time

from . import launch_receipt_v2 as receipt

ROOT = Path(__file__).resolve().parents[2]
_NATIVE_ISSUER_WIRED = False  # no runtime flag, caller or source can enable it


def retained_owner_admission(*, enabled=False):
    return receipt.LaunchAdmission("HOLD_NATIVE_RETAINED_OWNER_ISSUER_UNAVAILABLE"
                                   if enabled is True else "OFF")


class _Hold(RuntimeError):
    pass


def _need(ok, reason="HOLD_RETAINED_OWNER"):
    if not ok:
        raise _Hold(reason)


def _windows():
    return os.name == "nt" and sys.platform == "win32"


class _ReviewedSourceOwner(ABC):
    """Future independently qualified source checker, no concrete issuer here.

    Must re-observe the independently pinned complete source; the returned
    pin is an identity only, not a proof or a grant. No caller path argument.
    """
    @abstractmethod
    def observe_source(self): ...


@dataclass(frozen=True, repr=False)
class _ConsumedChallenge:
    digest: str
    consent_ns: int
    expires_ns: int


class _LaunchChallenge:
    """One-use challenge state. Only native console reading may bind it later."""
    def __init__(self, issued_ns):
        _need(type(issued_ns) is int and issued_ns >= 0)
        self._text = secrets.token_hex(16)
        self._issued = issued_ns
        self._expires = issued_ns + receipt.MAX_LIFETIME_NS
        self._spent = False
        self._lock = threading.Lock()

    def prompt(self):
        with self._lock:
            _need(not self._spent, "HOLD_CHALLENGE_SPENT")
            return "START OFFLINE " + self._text

    def consume_line(self, line, now_ns):
        with self._lock:
            _need(not self._spent, "HOLD_CHALLENGE_SPENT")
            self._spent = True
            try:
                _need(type(now_ns) is int and self._issued <= now_ns < self._expires
                      and type(line) is str and line.isascii()
                      and secrets.compare_digest(line, "START OFFLINE " + self._text + "\n"),
                      "HOLD_LAUNCH_CHALLENGE")
                return _ConsumedChallenge(hashlib.sha256(self._text.encode("ascii")).hexdigest(),
                                          now_ns, self._expires)
            finally:
                self._text = None


def _native_preconditions(source_owner,pin,profile,parent_id,owned_id):
    # The actual constructor, not just its context wrapper, must refuse
    # before any native import or opening a path.
    _need(_windows(), "HOLD_NATIVE_WINDOWS_REQUIRED")
    _need(_NATIVE_ISSUER_WIRED, "HOLD_NATIVE_RETAINED_OWNER_ISSUER_UNAVAILABLE")
    _need(isinstance(source_owner,_ReviewedSourceOwner) and type(pin) is receipt._SourcePin
          and receipt._hex(pin.commit,40) and receipt._hex(pin.tree,40)
          and receipt._hex(pin.manifest_sha256,64) and source_owner.observe_source() is pin)
    _need(receipt._ordinary_path(profile) and receipt._ordinary_path(profile.parent)
          and str(profile.parent.parent) == str(ROOT.parent)
          and receipt._directory_id(parent_id) and receipt._directory_id(owned_id)
          and parent_id != owned_id and parent_id[0] == owned_id[0])
    _need(sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode
          and threading.active_count()==1
          and not {"app","engine","storage_paths","profile_guard","execution_authority",
                   "project_file_import_rehearsal_fixture"} & sys.modules.keys())
    _need(set(map(str.upper,os.environ)) == {"SYSTEMROOT","RSA_DATA"}
          and os.environ.get("RSA_DATA")==str(profile))


class _PrivateRetainedOwner:
    """Owns the exact native directory handles and selected fixture mutex.

    No handle or receipt is exported to a UI/model. The only possible output
    is a private observation for the future independently reviewed issuer.
    A context close or uncertainty permanently closes this owner; no retry.
    """
    def __init__(self, stack, pin, source_owner, profile, parent_id, owned_id):
        # Actual branch only; this class is not a public constructor/port.
        _native_preconditions(source_owner,pin,profile,parent_id,owned_id)
        _need(type(stack) is ExitStack)
        from . import native, run_demo as legacy
        import project_session_native_file_identity_v2 as file_id
        self._stack = stack
        self._source_owner = source_owner
        self._pin = pin
        self._pid = os.getpid()
        self._closing = threading.Event()
        self._stop = None
        self._epoch = None
        self._consent = None
        self._confirm_attempted = False
        self._confirm_lock = threading.Lock()
        self._root, self._profile = profile.parent, profile
        self._ids = (parent_id, owned_id)
        self._native, self._legacy, self._file_id = native, legacy, file_id
        self._api = file_id._Win32ReadOnly()
        self._native_paths = tuple(file_id._canonical_local(p) for p in (self._root, self._profile))
        self._mapping = file_id._drive_mapping(self._api, self._native_paths[0])
        self._handles = tuple(stack.enter_context(native.locked(p)) for p in (self._root, self._profile))
        self._native_ids = self._identities()
        self._verify_empty()

    def _alive(self):
        _need(self._pid == os.getpid() and not self._closing.is_set()
              and (self._stop is None or not self._stop.is_set()), "HOLD_OWNER_STOP_OR_CLOSING")
        if self._consent is not None:
            _need(time.monotonic_ns() < self._consent.expires_ns, "HOLD_OWNER_EXPIRED")

    def _source(self):
        self._alive()
        _need(self._source_owner.observe_source() is self._pin, "HOLD_SOURCE_OBSERVATION_CHANGED")

    def _identities(self):
        # Query the exact retained handles, not new opens/reacquisitions.
        f = self._file_id
        _need(f._drive_mapping(self._api, self._native_paths[0]) == self._mapping)
        ids = tuple(f._query_identity(self._api,h,"\\\\?\\"+str(p),True,p,self._mapping)
                    for h,p in zip(self._handles,self._native_paths))
        _need(ids[0] != ids[1] and ids[0].volume == ids[1].volume)
        return ids

    def _verify_retained(self):
        self._alive()
        _need(self._identities() == self._native_ids
              and all(self._native.private(h) for h in self._handles)
              and tuple(self._legacy.directory_id(p) for p in (self._root,self._profile)) == self._ids,
              "HOLD_RETAINED_OWNER_CHANGED")
        self._alive()

    def _verify_empty(self):
        self._verify_retained()
        expected = {k.upper():v for k,v in self._legacy.child_env(os.environ["SystemRoot"],self._profile).items()}
        _need(dict(os.environ) == expected, "HOLD_HANDOFF_ENVIRONMENT")
        self._legacy.verify_empty(self._profile,*self._ids)
        _need(list(self._root.iterdir()) == [self._profile], "HOLD_PROFILE_CONTENTS")

    def _confirm_and_select(self):
        try:
            with self._confirm_lock:
                _need(not self._confirm_attempted and not self._closing.is_set(),
                      "HOLD_CONFIRM_ATTEMPT_SPENT")
                self._confirm_attempted = True
            return self._confirm_once()
        except BaseException:
            self._closing.set()
            raise

    def _confirm_once(self):
        # Future host invokes only after its independent source admission.
        # This is real console consent, not acquisition-only CONFIRM OFFLINE.
        self._source()
        self._verify_empty()
        self._legacy.require_console()
        challenge = _LaunchChallenge(time.monotonic_ns())
        print("Supervised OFFLINE demo consent (separate launch gate required) | Restricted | Free-only | Learning OFF\n"
              f"{self._pin.commit} | {self._pin.tree} | {self._pin.manifest_sha256}\n"
              f"{self._profile} | {self._ids} | 127.0.0.1:8773",file=sys.stdout,flush=True)
        print(challenge.prompt(),file=sys.stdout,flush=True)
        accepted = challenge.consume_line(sys.stdin.readline(),time.monotonic_ns())
        self._consent = accepted
        self._legacy.require_console()
        self._source()
        self._verify_empty()
        _need(time.monotonic_ns() < accepted.expires_ns,"HOLD_OWNER_EXPIRED")
        import storage_paths as storage
        import profile_guard as guard
        with storage.LOCK,guard._LOCK:
            _need(storage._session_paths is None and not guard._HANDLES and guard._PID == self._pid,
                  "HOLD_PREEXISTING_SELECTION")
        # Existing actual resolver and mutex acquisition, verified fresh on
        # both sides. No manual assignment or legacy profile fallback.
        session=storage.session_paths(verify_fresh=self._verify_empty)
        _need(session.profile == self._profile and session.workspace is session.profile,
              "HOLD_SELECTED_SCOPE_CHANGED")
        import execution_authority as authority
        self._stop=authority._STOP
        key=os.path.normcase(str(session.profile))
        with storage.LOCK,guard._LOCK:
            registry=guard._HANDLES;mutex=registry.get(key)
            _need(type(mutex) is int and mutex>0 and registry=={key:mutex},
                  "HOLD_RETAINED_MUTEX_CHANGED")
            # Resolver returns a new canonical Path object. The exact actual
            # selected object, not the original proposal, belongs in receipt.
            pair=receipt._RetainedPair(self._root,session.profile,*self._ids,*self._handles,registry,mutex)
            self._epoch=receipt._Epoch(self._pin,session,self._pid,pair,accepted.digest,
                                       "START OFFLINE",accepted.consent_ns,accepted.expires_ns,
                                       self._stop,self._closing)
        return self.observe()

    def observe(self):
        try:
            self._source()
            self._verify_retained()
            from project_native_transaction_owner import _check_mutex
            import storage_paths as storage
            import profile_guard as guard
            import execution_authority as authority
            epoch=self._epoch
            _need(type(epoch) is receipt._Epoch)
            with storage.LOCK,guard._LOCK:
                now=time.monotonic_ns()
                observed=receipt._Observation(epoch,epoch.retained,now)
                receipt._readback(self._pin,epoch,observed,now,storage,guard,authority)
                _check_mutex(os.path.normcase(str(epoch.session.profile)),epoch.retained.mutex)
                receipt._readback(self._pin,epoch,observed,time.monotonic_ns(),storage,guard,authority)
            self._verify_retained()
            self._source()
            with storage.LOCK,guard._LOCK:
                receipt._readback(self._pin,epoch,observed,time.monotonic_ns(),storage,guard,authority)
            self._alive()
            return observed  # private observation only; never a launch receipt
        except BaseException:
            self._closing.set()
            raise


@contextmanager
def _native_retention(source_owner, pin, profile, parent_id, owned_id):
    """Future internal seam only; no callable production issuer exists today.

    Future exact standalone source/consent host supplies its own freshly
    reserved historical NZ379 plan; no public command or arbitrary path input.
    """
    with ExitStack() as stack:
        owner=_PrivateRetainedOwner(stack,pin,source_owner,profile,parent_id,owned_id)
        try:
            owner._confirm_and_select()
            yield owner
        finally:
            # No production use after context close. Actual directory handles
            # close through this owner ExitStack. Profile mutex/selection
            # remain process-lifetime; future standalone host must exit.
            owner._closing.set()
