"""NZ458: explicitly bound protected disposable conversation-create fixture.

Not a live authority, registration or default LocalServer binding. Exactly
the same read binding, independent mode2 pin and latched STOP event; the
existing Store/HostConnection owns the only write transaction.
"""
from dataclasses import dataclass
import json
import threading

import execution_authority as authority
from http_routes import Route, parse
from project_read_only_http import _FixtureReadBinding, _checked_store, _encoded
from project_native_transaction_owner import ProtectedFixtureStore
from project_scope import ConversationSummary, ConversationView, ScopeError, _name
import security_state as host

MAX_BODY_BYTES = 1024


@dataclass(frozen=True, slots=True)
class _FixtureCreateBinding:
    read: _FixtureReadBinding


def _store(binding, read_binding):
    # Identity, not equality, is deliberate: no alternative same-shaped
    # binding, store, pin, or implicit reconstruction.
    if (type(binding) is not _FixtureCreateBinding
            or type(read_binding) is not _FixtureReadBinding
            or binding.read is not read_binding
            or type(read_binding.store) is not ProtectedFixtureStore
            or type(read_binding.pin) is not host.FixturePin
            or read_binding.pin._failed
            or type(read_binding.pin._stop_latch) is not threading.Event
            or read_binding.pin._stop_latch is not authority._STOP):
        raise ScopeError("HOLD_DENIED")
    if read_binding.pin.metadata_stop_observed():
        raise ScopeError("HOLD_DENIED")
    return _checked_store(read_binding)


def _bind_fixture(read_binding):
    """Trusted in-process injection; never called by ordinary server setup."""
    binding = _FixtureCreateBinding(read_binding)
    _store(binding, read_binding)
    return binding


def _error(code, uncertain=False):
    status = {"INVALID":400, "NOT_FOUND":404, "CONFLICT":409, "LIMIT":413}.get(code,503)
    value = {"error":code if status!=503 else "HOLD_DENIED"}
    if uncertain:
        value["outcome"] = "UNCERTAIN"
    return status,_encoded(value)


def _unique(pairs):
    result = {}
    for key,value in pairs:
        if key in result:
            raise ValueError("Duplicate key")
        result[key] = value
    return result


def _reject_constant(_):
    raise ValueError("Invalid constant")


def fixture_create(route, binding, read_binding, raw):
    """One bounded attempt. No production path, retry, repair or fallback."""
    if (type(route) is not Route or not route.private
            or route.parts[:2]!=("api","projects") or len(route.parts)!=4
            or route.parts[3]!="conversations"):
        return _error("INVALID")
    try:
        if route!=parse("POST",route.path) or type(raw) is not bytes:
            return _error("INVALID")
        if len(raw)>MAX_BODY_BYTES:
            return _error("LIMIT")
        obj=json.loads(raw.decode("utf-8","strict"),object_pairs_hook=_unique,
                       parse_constant=_reject_constant)
        if type(obj) is not dict or set(obj)!={"name"} or type(obj["name"]) is not str:
            return _error("INVALID")
        name,_=_name(obj["name"])
    except (ValueError,TypeError,RecursionError):
        return _error("INVALID")
    try:
        store=_store(binding,read_binding)
    except Exception:
        return _error("HOLD_DENIED")
    try:
        created=store.create_conversation(route.parts[2],name)
    except ScopeError as exc:
        # Store owns rollback/capacity readback. Unexpected/ambiguous outcomes
        # are never represented as a retryable conflict.
        if exc.code in ("INVALID","NOT_FOUND","CONFLICT","LIMIT") and not read_binding.pin._failed:
            return _error(exc.code)
        return _error("HOLD_DENIED",uncertain=True)
    except Exception:
        return _error("HOLD_DENIED",uncertain=True)
    try:
        # Positive post-commit readback of exactly the new summary. STOP or
        # owner drift after commit is HOLD, not a second write.
        _store(binding,read_binding)
        if (type(created) is not ConversationView or created.project_id!=route.parts[2]
                or created.name!=name or created.revision!=0 or created.draft!=""):
            return _error("HOLD_DENIED",uncertain=True)
        summary=tuple(v for v in store.list_conversations(route.parts[2]) if v.id==created.id)
        if (len(summary)!=1 or type(summary[0]) is not ConversationSummary
                or summary[0].project_id!=created.project_id
                or summary[0].name!=name or summary[0].revision!=0):
            return _error("HOLD_DENIED",uncertain=True)
        _store(binding,read_binding)
        return 201,_encoded({"conversation":{"id":created.id,"project_id":created.project_id,
                                             "name":name,"revision":0}})
    except Exception:
        return _error("HOLD_DENIED",uncertain=True)
