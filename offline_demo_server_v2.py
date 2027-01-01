"""Fixed V2 worker bodies, private inert constructor only. No listener/app."""
from dataclasses import dataclass
from enum import Enum
import offline_stop_wire_v2 as _wire
import threading
import time

# Same fixed bounds as historical app.LocalServer, no runtime policy change.
MAX_HTTP_WORKERS = 12
RESERVED_STOP_WORKERS = 1
STOP_SECONDS = 1.0
_INERT_WAIT = 2.0
_ADDRESS = ("127.0.0.1", 1)  # synthetic value only, never bound


@dataclass(frozen=True)
class ServerAdmission:
    status: str
    listener_created: bool = False
    launch_authorized: bool = False
    operational_authority: bool = False


def offline_demo_server_v2(*, enabled=False):
    """No receipt/handler/socket/factory input; no import or native effect."""
    return ServerAdmission("HOLD_V2_NATIVE_CONSTRUCTOR_AND_PARSER_REQUIRED" if enabled is True else "OFF")


class _WireCase(Enum):
    VALID = 0
    WRONG_TOKEN = 1
    PAIR = 2
    BAD_JSON = 3


# Closed fixture vocabulary; no raw request bytes or real token input.
_WIRE_HEAD=(b"POST /api/security/emergency-stop HTTP/1.1\r\n"
            b"Host: 127.0.0.1:8773\r\n"
            b"X-Studio-Token: synthetic-stop-token-v2\r\n"
            b"Content-Type: application/json\r\n")
_FIXED_WIRES=(_WIRE_HEAD+b"Content-Length: 2\r\n\r\n{}",
              _WIRE_HEAD.replace(b"synthetic-stop-token-v2",b"wrong-synthetic-token")+b"Content-Length: 2\r\n\r\n{}",
              _WIRE_HEAD.replace(b"/api/security/emergency-stop",b"/api/security/pair")+b"Content-Length: 2\r\n\r\n{}",
              _WIRE_HEAD+b'Content-Length: 7\r\n\r\n{"x":1}')
_FIXED_INSPECT=_wire.inspect_frame


class _InertRequest:
    """Fixed synthetic work handshake, not a socket or HTTP request."""
    __slots__=("started","release","closed","_submitted","_owner","_slots","_wire_case","_claimed_wire_case","_claim_lock","_fail","status","errors")
    def __init__(self, *, blocked=False, fail=False, wire_case=None):
        if (type(blocked) is not bool or type(fail) is not bool
                or wire_case is not None and type(wire_case) is not _WireCase):raise ValueError("HOLD_INERT_REQUEST")
        self.started=threading.Event()
        self.release=threading.Event()
        self.closed=threading.Event()
        if not blocked:self.release.set()
        self._submitted=False
        self._owner=None
        self._slots=None
        self._wire_case=wire_case
        self._claimed_wire_case=None
        self._claim_lock=threading.Lock()
        self._fail=fail
        self.status="NOT_SUBMITTED"
        self.errors=0


class _InertConsole:
    """No console descriptors, pairing code, commands or terminal writes."""
    __slots__=("ready","exited")
    def __init__(self):
        self.ready=threading.Event()
        self.exited=threading.Event()


class _FixedWorkerMethods:
    """Concrete fixed worker lifecycle; no construction/bind/HTTP parser.

    Preserve stdlib ThreadingMixIn's finish/error/shutdown order, but call
    exactly captured class bodies. Its ordinary implementation dynamically
    dispatches instance methods, which would let a late replacement run.
    The historical STOP parser remains unavailable; no new auth authority.
    """
    def process_request_thread(self,request,client_address):
        slot=request._slots[0]
        try:
            try:
                if _worker_fence(self,request):
                    _FIXED_FINISH(self,request,client_address)
            except Exception:
                if _worker_fence(self,request):
                    _FIXED_ERROR(self,request,client_address)
            finally:
                _worker_fence(self,request)
                _FIXED_SHUTDOWN(self,request)
        finally:
            slot.release()

    def _stop_request_thread(self,request,deadline):
        slot=request._slots[1]
        try:
            if _worker_fence(self,request):
                _FIXED_RESERVED(self,request,deadline)
        except (OSError,ValueError):
            pass
        except Exception:
            if _worker_fence(self,request):
                _FIXED_ERROR(self,request,None)
        finally:
            try:
                _worker_fence(self,request)
                _FIXED_SHUTDOWN(self,request)
            finally:
                slot.release()


class _FixedInertServer(_FixedWorkerMethods):
    """No arguments, no subclasses/foreign socket/factory/receipt.

    Tests use real threads through the existing _WorkerHooks and actual
    synthetic shutdown owner; no concrete native server is constructed.
    """
    def __init__(self):
        if type(self) is not _FixedInertServer:raise ValueError("HOLD_V2_SERVER_TYPE")
        from offline_demo_shutdown_owner import DemoShutdownOwner
        from offline_demo_host_v2 import _WorkerHooks
        self._request_slots=threading.BoundedSemaphore(MAX_HTTP_WORKERS)
        self._stop_slot=threading.BoundedSemaphore(RESERVED_STOP_WORKERS)
        self._worker_slots=(self._request_slots,self._stop_slot)
        self._listener,self._lifecycle=DemoShutdownOwner.synthetic()
        self._console=_InertConsole()
        self._hooks=_WorkerHooks(self,self._lifecycle)
        import execution_authority as authority
        self._watch_target=authority.watch_stop
        self._console_target=self._console_worker

    def submit(self,request):
        """One synthetic request; existing hooks own registration and slots."""
        if type(request) is not _InertRequest:raise ValueError("HOLD_INERT_REQUEST")
        with request._claim_lock:
            if request._submitted or request.closed.is_set():
                raise ValueError("HOLD_REQUEST_REPLAY")
            request._submitted=True
            request._owner=self
            request._slots=self._worker_slots
            request._claimed_wire_case=request._wire_case
            # An exception may be indeterminate after registration. Do not
            # close, free the slot or replay it here; the existing owner holds.
            if not _worker_fence(self,request):
                _FIXED_SHUTDOWN(self,request)
                return "HOLD"
            status=self._hooks.start_request(request,_ADDRESS)
            if status in ("BUSY","HOLD"):
                request.status=status
                _FIXED_SHUTDOWN(self,request)
            return status

    def finish_request(self,request,client_address):
        # The fixed worker body invokes this exact inert handler.
        if type(request) is not _InertRequest or request._owner is not self or client_address!=_ADDRESS:
            raise ValueError("HOLD_INERT_REQUEST")
        request.started.set()
        if not request.release.wait(_INERT_WAIT):
            request.status="HOLD_INERT_TIMEOUT"
            raise TimeoutError("HOLD_INERT_TIMEOUT")
        if request._fail:
            request.status="HOLD_INERT_HANDLER"
            raise RuntimeError("HOLD_INERT_HANDLER")
        request.status="HOLD_RESERVED_ONLY" if request._claimed_wire_case is not None else "HOLD_NO_HTTP_HANDLER"

    def _reserved_stop_exchange(self,request,deadline):
        # No auth/HTTP parser has been independently wired. This reserved
        # slot can only record fixed HOLD, never dispatch or latch STOP.
        if type(request) is not _InertRequest or request._owner is not self or type(deadline) is not float:
            raise ValueError("HOLD_INERT_REQUEST")
        request.started.set()
        remaining=deadline-time.monotonic()
        if remaining<=0 or not request.release.wait(min(remaining,STOP_SECONDS)):
            request.status="HOLD_RESERVED_DEADLINE"
            return
        if time.monotonic()>=deadline:
            request.status="HOLD_RESERVED_DEADLINE"
            return
        case=request._claimed_wire_case
        if case is None:
            request.status="HOLD_STOP_PARSER_UNAVAILABLE"
            return
        if not _worker_fence(self,request):return
        verdict=_FIXED_INSPECT(_FIXED_WIRES[case.value],port=8773,rehearsal=True)
        if not _worker_fence(self,request):return
        # The inert classifier has its own bounded byte checks. This outer
        # absolute reserved-slot deadline is never extended for a result.
        if time.monotonic()>=deadline:
            request.status="HOLD_RESERVED_DEADLINE"
            return
        request.status="FRAME_VALID_ONLY" if verdict=="FRAME_VALID_ONLY" else "HOLD"

    def handle_error(self,request,client_address):
        # No arbitrary diagnostic/reflection. Only a fixed synthetic counter.
        if type(request) is _InertRequest and request._owner is self:request.errors+=1

    def shutdown_request(self,request):
        # No socket methods; exactly one inert closure observation.
        if type(request) is not _InertRequest or request._owner is not self:
            raise ValueError("HOLD_INERT_REQUEST")
        request.closed.set()

    def _console_worker(self,port,done,barrier):
        # Same fixed reader signature consumed by existing hooks; no pairing.
        if (port is not self._console or type(port) is not _InertConsole
                or done is not self._hooks._done or type(barrier) is not threading.Barrier):
            self._lifecycle._poisoned=True;done.set();return
        try:
            port.ready.set()
            barrier.wait(timeout=2)
            if not done.wait(_INERT_WAIT):
                self._lifecycle._poisoned=True;done.set()
        except BaseException:
            self._lifecycle._poisoned=True;done.set()
            raise
        finally:port.exited.set()

    def _start_fixture_workers(self,workspace):
        """Exact existing watcher, private local test workspace only."""
        import os
        from pathlib import Path
        import stat
        import sys
        from types import FunctionType,ModuleType
        import execution_authority as authority
        import storage_paths
        # The existing STOP watcher can consult the selected workspace via
        # the engine. Refuse a real module/resolver before any such lookup.
        engine=sys.modules.get("engine")
        selector=storage_paths.workspace_data
        if ("app" in sys.modules or type(engine) is not ModuleType
                or engine.__spec__ is not None or hasattr(engine,"__file__")
                or storage_paths._session_paths is not None
                or type(selector) is not FunctionType or selector.__module__=="storage_paths"
                or authority.watch_stop is not self._watch_target
                or not self._hooks._same_method(self._console_worker,self._console_target,self)):
            raise ValueError("HOLD_PRIVATE_FIXTURE_OWNER")
        base=Path(os.environ["TMPDIR"])
        if (type(workspace) is not type(Path()) or not base.is_absolute()
                or base.resolve()!=base or not workspace.is_relative_to(base)
                or workspace==base or workspace.resolve()!=workspace):
            raise ValueError("HOLD_PRIVATE_FIXTURE_WORKSPACE")
        info=workspace.lstat()
        if not stat.S_ISDIR(info.st_mode) or info.st_uid!=os.getuid() or info.st_mode&0o777!=0o700:
            raise ValueError("HOLD_PRIVATE_FIXTURE_WORKSPACE")
        if selector() is not workspace:raise ValueError("HOLD_PRIVATE_FIXTURE_OWNER")
        self._hooks.start_watcher(self._watch_target,workspace)
        self._hooks.start_console(self._console_target,self._console)

    def _seal(self,wait_ns=2_000_000_000):
        self._hooks.seal(wait_ns)

    def _observe_inert(self):
        # Explicit inert listener close/loop only. Actual native listener,
        # parser, handler, pairing and supervisor remain qualification HOLD.
        if self._lifecycle._sealed is not None:
            self._listener.close()
            self._listener.exited.set()
        return self._hooks.observe()


# Capture exact fixed function identities once. A trusted cooperating host
# can observe drift; this is not a boundary against arbitrary Python code.
_FIXED_FINISH=_FixedInertServer.finish_request
_FIXED_ERROR=_FixedInertServer.handle_error
_FIXED_SHUTDOWN=_FixedInertServer.shutdown_request
_FIXED_RESERVED=_FixedInertServer._reserved_stop_exchange
_DELEGATES=(("finish_request",_FIXED_FINISH),("handle_error",_FIXED_ERROR),
            ("shutdown_request",_FIXED_SHUTDOWN),("_reserved_stop_exchange",_FIXED_RESERVED))


def _worker_fence(server,request):
    from types import MethodType
    try:
        same=(type(server) is _FixedInertServer
              and type(request) is _InertRequest and request._owner is server
              and request._slots is server._worker_slots
              and request._wire_case is request._claimed_wire_case
              and (request._wire_case is None or type(request._wire_case) is _WireCase)
              and _wire.inspect_frame is _FIXED_INSPECT
              and server._worker_slots[0] is server._request_slots is server._hooks._normal_slot
              and server._worker_slots[1] is server._stop_slot is server._hooks._reserved_slot
              and not server._lifecycle._poisoned and not server._hooks._failed
              and all(type(method) is MethodType and method.__self__ is server
                      and method.__func__ is expected
                      for name,expected in _DELEGATES for method in (getattr(server,name),)))
    except Exception:
        same=False
    if not same:
        server._lifecycle._poisoned=True
        server._hooks._failed=True
        server._hooks._done.set()
        if type(request) is _InertRequest and request._owner is server:
            request.status="HOLD_WORKER_DELEGATE_DRIFT"
    return same
