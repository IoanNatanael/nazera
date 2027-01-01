"""Concrete worker-start hooks for an unwired, versioned offline D host.

No product import, listener construction, source/receipt issuer, policy arm,
or invocation from the historical app. Public admission is fail-closed.
"""
from dataclasses import dataclass
import threading
import time
from types import MethodType


@dataclass(frozen=True)
class HostAdmission:
    status: str
    listener_created: bool = False
    launch_authorized: bool = False
    operational_authority: bool = False


def offline_demo_host_v2(*, enabled=False):
    return HostAdmission("HOLD_REVIEWED_NATIVE_ISSUER_AND_HOST_CONSTRUCTOR_REQUIRED"
                         if enabled is True else "OFF")


class _WorkerHooks:
    """Actual thread ownership port for LocalServer's fixed worker methods.

    This candidate can be exercised only with a real synthetic shutdown owner
    and inert server. A later exact V2 constructor must install a non-synthetic
    owner before bind, after independent native receipt consumption. The
    historical app.LocalServer is not that constructor. No caller-supplied
    receipt, class marker, flag, or mock can change public admission.
    """
    def __init__(self, server, lifecycle):
        from offline_demo_shutdown_owner import DemoShutdownOwner
        if (type(lifecycle) is not DemoShutdownOwner or lifecycle._synthetic is not True
                or hasattr(server, "socket") or hasattr(server, "server_address")):
            raise ValueError("HOLD_V2_HOST_CONSTRUCTOR_UNAVAILABLE")
        self._server = self._initial_server = server
        self._owner = self._initial_owner = lifecycle
        self._listener = lifecycle._server
        self._normal_slot = server._request_slots
        self._reserved_slot = server._stop_slot
        self._normal_target = server.process_request_thread
        self._reserved_target = server._stop_request_thread
        if (type(self._normal_slot) is not threading.BoundedSemaphore
                or type(self._reserved_slot) is not threading.BoundedSemaphore
                or self._normal_slot is self._reserved_slot
                or not self._same_method(self._normal_target, self._normal_target, server)
                or not self._same_method(self._reserved_target, self._reserved_target, server)):
            raise ValueError("HOLD_V2_WORKER_TARGET_SHAPE")
        self._done = threading.Event()
        self._watcher = None
        self._console = None
        self._lock = threading.Lock()
        self._failed = False

    @staticmethod
    def _same_method(current, retained, server):
        return (type(current) is MethodType and type(retained) is MethodType
                and current.__self__ is retained.__self__ is server
                and current.__func__ is retained.__func__)

    def _current(self):
        # Cooperating synthetic owner only. Captured bound targets, rather
        # than dynamic lookups, are the only ones ever submitted to Thread.
        try:
            server, owner = self._server, self._owner
            same = (server is self._initial_server and owner is self._initial_owner
                    and owner._synthetic is True and owner._server is self._listener
                    and self._listener.open is True and owner._loop is self._listener.exited
                    and not owner._loop.is_set() and owner._stop_owner_current() and not owner._poisoned
                    and not owner._closing.is_set() and not owner._stop.is_set()
                    and not hasattr(server, "socket") and not hasattr(server, "server_address")
                    and server._request_slots is self._normal_slot
                    and server._stop_slot is self._reserved_slot
                    and self._same_method(server.process_request_thread, self._normal_target, server)
                    and self._same_method(server._stop_request_thread, self._reserved_target, server))
        except Exception:
            same = False
        if not same:
            self._failed = True
            self._done.set()
            self._initial_owner._poisoned = True
        return same

    def _thread(self, role, target, args):
        # Never route through ThreadingMixIn.process_request or legacy
        # start_pair_console: both create an unretained Thread internally.
        t = threading.Thread(target=target, args=args, daemon=True)
        if not self._current():
            raise ValueError("HOLD_V2_WORKER_OWNER_DRIFT")
        self._owner.start_registered(role, t)
        return t

    def start_watcher(self, target, workspace):
        # Future exact constructor supplies authority.watch_stop, never a
        # browser/model callback. The target receives this same done event.
        with self._lock:
            if self._failed or self._watcher is not None or self._done.is_set() or not self._current():
                raise ValueError("HOLD_WATCHER_START")
            try:
                self._watcher = self._thread("watcher", target, (self._done, workspace))
            except BaseException:
                self._failed = True
                self._done.set()
                raise

    def start_console(self, target, port):
        # Same fixed reader signature as app._console_pair_reader. Do not
        # retain a lock while waiting for the barrier or performing console IO.
        with self._lock:
            if (self._failed or self._watcher is None or self._console is not None
                    or self._done.is_set() or not self._current()):
                raise ValueError("HOLD_CONSOLE_START")
            startup = threading.Barrier(2)
            try:
                self._console = self._thread("console", target, (port, self._done, startup))
            except BaseException:
                self._failed = True
                self._done.set()
                raise
        try:
            startup.wait(timeout=2)
            if self._done.is_set() or self._owner._closing.is_set():
                raise ValueError("HOLD_CONSOLE_START")
        except BaseException:
            self._done.set()
            self._failed = True
            raise

    def start_request(self, request, client_address):
        """Own normal or reserved STOP worker before its start.

        LocalServer's existing two fixed thread methods release their own slots
        in finally; a pre-start failure returns the slot but is never replayed.
        Saturation returns BUSY: future host must close that request itself.
        No network write/shutdown is performed here. A Thread.start exception
        can leave uncertain execution; never release a slot on an unproven
        start, and require shutdown reconciliation instead.
        """
        server = self._server
        with self._lock:
            if self._failed or self._done.is_set() or not self._current():
                return "HOLD"
            if self._normal_slot.acquire(blocking=False):
                role, slot = "http", self._normal_slot
            elif self._reserved_slot.acquire(blocking=False):
                role, slot = "reserved_stop", self._reserved_slot
            else:
                return "BUSY"
            t = None
            try:
                if role == "http":
                    target, args = self._normal_target, (request, client_address)
                else:
                    target, args = self._reserved_target, (request, time.monotonic() + 1.0)
                t = threading.Thread(target=target, args=args, daemon=True)
                if not self._current():
                    raise ValueError("HOLD_V2_WORKER_OWNER_DRIFT")
                self._owner.start_registered(role, t)
            except BaseException:
                self._failed = True
                self._done.set()
                # Only absence from the actual owner registry proves start was
                # not attempted (it registers before calling Thread.start).
                # Do not touch request here; caller must reconcile ownership.
                if t is None or t not in self._owner._threads:
                    slot.release()
                raise
            return "OWNED_NORMAL" if role == "http" else "OWNED_RESERVED_STOP"

    def seal(self, wait_ns=2_000_000_000):
        # No join, user callback or server_close while holding worker lock.
        # STOP flight and exact listener/serve-loop closure remain a separate
        # future host supervisor step; do not infer them from done or seal.
        self._done.set()
        self._owner.seal(wait_ns)

    def observe(self):
        return self._owner.observe()
