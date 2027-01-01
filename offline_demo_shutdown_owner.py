"""Private, disabled shutdown ownership seam for a *future* demo host.

No import of app, listener creation, network, profile selection, STOP mutation,
or operational authority. A cooperating owner must register *every* thread
before starting it, including console and reserved STOP workers. The old
app lifecycle cannot be retroactively qualified by this module.
"""
from dataclasses import dataclass
import socket
import sys
import threading
import time

import execution_authority as authority

VERSION = "OFFLINE_DEMO_SHUTDOWN_OWNER_V1"
_MAX_WAIT_NS = 2_000_000_000
_MAX_THREADS = 128
_ROLES = ("watcher", "console", "http", "reserved_stop")


@dataclass(frozen=True)
class Observation:
    status: str
    listener_closed: bool = False
    serve_loop_exited: bool = False
    threads_exited: bool = False
    stop_latched: bool = False
    stop_flight_completed: bool = False
    persistence_historical: bool = False
    cancellation_no_errors: bool = False
    synthetic: bool = False
    version: str = VERSION
    operational_authority: bool = False
    native_start_authorized: bool = False


class _InertListener:
    """No OS handle: explicitly synthetic, never native cleanup evidence."""
    def __init__(self):
        self.open = True
        self.exited = threading.Event()

    def close(self):
        self.open = False


class FreshListenerCreation:
    """Private one-use marker to be installed by a future server constructor.

    The current pinned LocalServer has no constructor hook or class contract.
    A caller cannot qualify it merely by supplying a pre-existing server.
    This marker is a cooperating-code identity, not independent authority.
    """
    def __init__(self):
        self._stop = authority._STOP
        self._complete = authority._STOP_COMPLETE
        self._flight = authority._STOP_FLIGHT
        self._claimed = False
        self._lock = threading.Lock()

    def _claim(self):
        with self._lock:
            if (self._claimed or self._stop is not authority._STOP
                    or self._complete is not authority._STOP_COMPLETE
                    or self._flight is not authority._STOP_FLIGHT
                    or self._stop.is_set() or self._complete.is_set() or self._flight.locked()):
                raise ValueError("HOLD_LISTENER_CREATION")
            self._claimed = True


class DemoShutdownOwner:
    """One-use private lifecycle, not a way to attach to a running demo.

    The caller must exclusively own the already created server, route every
    thread start through this object, and keep the original handles. This is
    an in-process cooperating-code contract, not a hostile-code boundary.
    No current app path invokes it. Listener close is performed by its own
    host; the observer never runs a potentially unbounded server_close().
    """

    def __init__(self, server, *, creation=None, _synthetic=False):
        self._lock = threading.Lock()
        self._seal_lock = threading.Lock()
        self._closing = threading.Event()
        self._seal_busy = False
        self._threads = {}
        self._sealed = None
        self._consumed = False
        self._poisoned = False
        self._synthetic = _synthetic is True
        self._server = server
        self._stop = authority._STOP
        self._complete = authority._STOP_COMPLETE
        self._flight = authority._STOP_FLIGHT
        if self._synthetic:
            if creation is not None or type(server) is not _InertListener or not server.open or server.exited.is_set():
                raise ValueError("HOLD_LISTENER_OWNER")
            self._socket = None
            self._loop = server.exited
        else:
            app = sys.modules.get("app")
            if (type(creation) is not FreshListenerCreation
                    or getattr(type(server), "_demo_shutdown_contract", None) != VERSION
                    or getattr(server, "_demo_shutdown_creation", None) is not creation
                    or app is None or getattr(app, "OFFLINE_DEMO", None) is not True
                    or getattr(app, "_REHEARSAL", None) is not False
                    or getattr(app, "_closing", None) is not False
                    or type(server) is not getattr(app, "LocalServer", None)):
                raise ValueError("HOLD_LISTENER_OWNER")
            creation._claim()
            self._socket = getattr(server, "socket", None)
            self._loop = getattr(server, "_BaseServer__is_shut_down", None)
            if (type(self._socket) is not socket.socket or self._socket.fileno() < 0
                    or type(self._loop) is not threading.Event or self._loop.is_set()):
                raise ValueError("HOLD_LISTENER_OWNER")
        if (not self._stop_owner_current() or self._stop.is_set()
                or self._complete.is_set() or self._flight.locked()):
            raise ValueError("HOLD_STOP_ALREADY_LATCHED")

    @classmethod
    def synthetic(cls):
        """Actual Python thread lifecycle, inert listener, no native claim."""
        listener = _InertListener()
        return listener, cls(listener, _synthetic=True)

    def _stop_owner_current(self):
        return (authority._STOP is self._stop
                and authority._STOP_COMPLETE is self._complete
                and authority._STOP_FLIGHT is self._flight)

    def _start_fence(self):
        # Caller holds the exact registration lock. STOP ingress is lock-free;
        # this is a current cooperating-host check, not a STOP/OS atomicity claim.
        if not self._stop_owner_current():
            self._poisoned = True
            raise ValueError("HOLD_STOP_OWNER_CHANGED")
        if self._closing.is_set() or self._poisoned or self._stop.is_set():
            raise ValueError("HOLD_CLOSING")
        if self._complete.is_set() or self._flight.locked():
            self._poisoned = True
            raise ValueError("HOLD_STOP_FLIGHT_STATE")

    def start_registered(self, role, thread):
        """Retain exact trusted Thread before its existing owner starts it.

        No target or arguments accepted here. Future host must arrange its
        existing fixed worker target in the Thread. No caller/HTTP input.
        Registration and start share the closing fence. A failed start poisons
        the whole observation; there is no retry or silent deregistration.
        """
        with self._lock:
            self._start_fence()
            if (type(role) is not str or role not in _ROLES
                    or type(thread) is not threading.Thread or thread.ident is not None
                    or thread in self._threads or len(self._threads) >= _MAX_THREADS
                    or role in ("watcher", "console") and role in self._threads.values()):
                self._poisoned = True
                raise ValueError("HOLD_THREAD_OWNER")
            self._threads[thread] = role
            try:
                self._start_fence()
                threading.Thread.start(thread)
            except BaseException:
                self._poisoned = True
                raise

    def seal(self, wait_ns=_MAX_WAIT_NS):
        """One absolute monotonic deadline; new registrations are refused."""
        if type(wait_ns) is not int or not 1 <= wait_ns <= _MAX_WAIT_NS:
            raise ValueError("HOLD_DEADLINE")
        if not self._seal_lock.acquire(blocking=False):
            raise ValueError("HOLD_OWNER_BUSY")
        try:
            if self._sealed is not None:
                raise ValueError("HOLD_ALREADY_SEALED")
            self._closing.set()
            self._sealed = time.monotonic_ns() + wait_ns
            # A registration/start already in flight cannot be called clean.
            if not self._lock.acquire(blocking=False):
                self._seal_busy = True
            else:
                self._lock.release()
        finally:
            self._seal_lock.release()

    def _listener_observation(self):
        if self._synthetic:
            return (self._server.exited is self._loop and self._server.open is False,
                    self._server.exited is self._loop and self._loop.is_set())
        same = (getattr(self._server, "socket", None) is self._socket
                and getattr(self._server, "_BaseServer__is_shut_down", None) is self._loop)
        return (same and self._socket.fileno() == -1, same and self._loop.is_set())

    def observe(self):
        """Join only retained handles and within the original deadline.

        STOP persistence is a historical flight fact, not a fresh anchor or
        ledger read. Zero cancellation errors never proves process cleanup.
        Only the exact retained thread and listener lifecycle are observed.
        """
        if not self._seal_lock.acquire(blocking=False):
            return Observation("HOLD_OWNER_BUSY", synthetic=self._synthetic)
        try:
            if self._sealed is None or self._consumed:
                return Observation("HOLD_OWNER_NOT_SEALED_OR_CONSUMED", synthetic=self._synthetic)
            self._consumed = True
            deadline = self._sealed
            if self._seal_busy:
                return Observation("HOLD_OWNER_BUSY", synthetic=self._synthetic)
        finally:
            self._seal_lock.release()
        if not self._lock.acquire(blocking=False):
            return Observation("HOLD_OWNER_BUSY", synthetic=self._synthetic)
        try:
            threads = tuple(self._threads)
            complete_roles = {"watcher", "console"} <= set(self._threads.values())
            poisoned = self._poisoned
        finally:
            self._lock.release()

        try:
            for thread in threads:
                remaining = deadline - time.monotonic_ns()
                if remaining <= 0:
                    break
                if thread is threading.current_thread() or thread.ident is None:
                    poisoned = True
                    break
                threading.Thread.join(thread, remaining / 1e9)
            all_exited = (complete_roles and not poisoned and all(
                t.ident is not None and not threading.Thread.is_alive(t) for t in threads))
            listener, loop = self._listener_observation()
            result = authority._STOP_RESULT
            same_flight = (authority._STOP is self._stop and authority._STOP_COMPLETE is self._complete
                           and authority._STOP_FLIGHT is self._flight)
            stop = same_flight and self._stop.is_set()
            flight = stop and self._complete.is_set() and type(result) is authority._StopResult
            historical = (flight and result.get("persisted") is True
                          and result.get("marker_requested") is True
                          and result.get("persistence") == "PERSISTENCE_RECORDED")
            no_errors = (flight and type(result.get("cleanup_errors")) is int
                         and result["cleanup_errors"] == 0)
            clean_pending = flight and type(result.get("pending")) is int and result["pending"] == 0
            stable = (authority._STOP_RESULT is result and authority._STOP is self._stop
                      and authority._STOP_COMPLETE is self._complete and authority._STOP_FLIGHT is self._flight
                      and self._stop.is_set())
            if not stable:
                stop = flight = historical = no_errors = False
            if time.monotonic_ns() >= deadline:
                status = "HOLD_DEADLINE"
            elif not all_exited or not listener or not loop:
                status = "HOLD_CESSATION_UNCONFIRMED"
            elif not (stop and flight and historical and no_errors and clean_pending and stable):
                status = "HOLD_STOP_RECONCILIATION_UNCONFIRMED"
            else:
                status = "SYNTHETIC_OWNED_CESSATION_OBSERVED" if self._synthetic else "OWNED_CESSATION_OBSERVED_REVIEW_REQUIRED"
            return Observation(status, bool(listener), bool(loop), bool(all_exited),
                               bool(stop), bool(flight), bool(historical), bool(no_errors),
                               self._synthetic)
        except Exception:
            return Observation("HOLD_OBSERVATION_FAILED", synthetic=self._synthetic)
