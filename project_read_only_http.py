"""NZ433 first project navigation HTTP slice, fixture only.

The ordinary Handler must first validate the request line, Host/Origin and
paired private token. Only explicitly injected, already enabled bounded
NativeFixtureStore or ProtectedFixtureStore may read. This module never
chooses a workspace, opens a path, provisions, migrates, mutates, exports,
or calls a model. Python fixture ownership is not a physical boundary.

Response schema (GET only):
  /api/projects                         {"projects":[Project]}
  /api/projects/{p}                     {"project":Project}
  /api/projects/{p}/conversations       {"conversations":[Conversation]}
  /api/projects/{p}/conversations/{c}   {"conversation":Conversation,"messages":[Message]}
Only project id/name/root_status, conversation id/project_id/name/revision,
and selected message seq/text are projected. Draft and root anchors are
never projected. Exact encoded UTF-8 bytes are bounded before Handler.respond
runs the existing export boundary. No truncation or continuation route.
"""
from dataclasses import dataclass
import json

from http_routes import Route, parse
from project_scope import ConversationSummary, Message, ProjectView, ScopeError
from project_native_transaction_owner import (
    NativeFixtureStore, ProtectedFixtureStore, _Lease, _ProtectedLease,
)
import security_state as host

MAX_RESPONSE_BYTES = 256 * 1024
_ROOT_STATUS = frozenset(("VERIFIED", "HOLD_MISSING", "HOLD_DENIED",
                          "HOLD_CHANGED", "HOLD_UNSUPPORTED"))


@dataclass(frozen=True, slots=True)
class _FixtureReadBinding:
    store: object
    pin: object


def _checked_store(binding):
    if type(binding) is not _FixtureReadBinding:
        raise ScopeError("HOLD_DENIED")
    store, pin = binding.store, binding.pin
    if type(store) is NativeFixtureStore:
        expected_lease = _Lease
    elif type(store) is ProtectedFixtureStore:
        expected_lease = _ProtectedLease
    else:
        raise ScopeError("HOLD_DENIED")
    lease = store._lease
    if (type(lease) is not expected_lease or type(pin) is not host.FixturePin
            or lease.integrity is not pin or type(pin.mode) is not int
            or pin.mode != 2 or not (pin.metadata_policy == host.PROJECT_METADATA_BOUNDS_V1
                or (type(store) is ProtectedFixtureStore and pin.metadata_policy in host._HANDOFF_POLICIES))
            or pin._failed):
        raise ScopeError("HOLD_DENIED")
    # Independent existing owner and actual registered bounded fixture pin.
    # No path from HTTP, configuration, environment, or ordinary app.
    host._require_policy_owner(lease.db, pin)
    lease.check()
    return store


def _bind_fixture(store):
    """Trusted in-process fixture owner injection only. No default binding.

    Assign returned binding to the *fixture server's*
    _project_read_only_fixture attribute. Ordinary LocalServer never sets it.
    """
    if type(store) not in (NativeFixtureStore, ProtectedFixtureStore):
        raise ScopeError("HOLD_DENIED")
    binding = _FixtureReadBinding(store, store._lease.integrity)
    _checked_store(binding)
    return binding


def _project(view):
    if type(view) is not ProjectView or view.root_status not in _ROOT_STATUS:
        raise ScopeError("HOLD_UNSUPPORTED")
    return {"id": view.id, "name": view.name, "root_status": view.root_status}


def _conversation(view):
    if type(view) is not ConversationSummary:
        raise ScopeError("HOLD_UNSUPPORTED")
    return {"id": view.id, "project_id": view.project_id,
            "name": view.name, "revision": view.revision}


def _message(view):
    if type(view) is not Message:
        raise ScopeError("HOLD_UNSUPPORTED")
    return {"seq": view.seq, "text": view.text}


def _selected_conversation(store, project_id, conversation_id):
    # Existing exact bounded store read transaction / schema and root verifier.
    # Scope membership BEFORE root check for the specific conversation: an
    # unknown or cross-project conversation never exposes a foreign name/root
    # or creates a root-status oracle for that nonexistent association.
    # Unlike Store.read_conversation(), do not read the draft column into the
    # HTTP projection. The protected anchor validation still verifies all
    # bounded metadata internally, without disclosing it.
    with store._transaction():
        summary = store._owned(project_id, conversation_id)
        store._scope(project_id)
        messages = store._messages(project_id, conversation_id)
        return {"conversation": _conversation(summary),
                "messages": [_message(m) for m in messages]}


def _encoded(value):
    return json.dumps(value, ensure_ascii=False, allow_nan=False).encode("utf-8")


def _error(code):
    if code == "NOT_FOUND":
        return 404, _encoded({"error": "NOT_FOUND"})
    if code == "LIMIT":
        return 413, _encoded({"error": "LIMIT"})
    if code in _ROOT_STATUS and code != "VERIFIED":
        return 409, _encoded({"error": code})
    return 503, _encoded({"error": "HOLD_DENIED"})


def fixture_get(route, binding):
    """Return status + exact bytes, always through existing Handler.respond.

    All failures are fixed sanitized codes, never an exception or an ID echo.
    No alternative store, global mission list, or fallback on HOLD.
    """
    try:
        if (type(route) is not Route or not route.private
                or route != parse("GET", route.path)
                or route.parts[:2] != ("api", "projects")):
            return 400, _encoded({"error": "INVALID"})
        if binding is None:
            return 403, _encoded({"error": "HOLD_DENIED"})
        if (type(binding) is _FixtureReadBinding and type(binding.pin) is host.FixturePin
                and binding.pin.metadata_policy==host.PROJECT_MISSION_GEMINI_TURN_V1):
            raise ScopeError("HOLD_DENIED")
        store = _checked_store(binding)
        if binding.pin.metadata_policy in host._EXECUTION_POLICIES:
            raise ScopeError("HOLD_DENIED")
        parts = route.parts
        if len(parts) == 2:
            value = {"projects": [_project(v) for v in store.list_projects()]}
        elif len(parts) == 3:
            view = store.open_project(parts[2])
            if view.root_status != "VERIFIED":
                return _error(view.root_status)
            value = {"project": _project(view)}
        elif len(parts) == 4:
            value = {"conversations": [_conversation(v) for v in store.list_conversations(parts[2])]}
        elif len(parts) == 5:
            value = _selected_conversation(store, parts[2], parts[4])
        else:
            return 400, _encoded({"error": "INVALID"})
        # Preserve positive owner readback after protected transaction exit.
        _checked_store(binding)
        raw = _encoded(value)
        if len(raw) > MAX_RESPONSE_BYTES:
            return _error("LIMIT")
        return 200, raw
    except ScopeError as exc:
        return _error(exc.code)
    except Exception:
        return _error("STORE_ERROR")
