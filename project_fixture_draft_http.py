"""NZ470: explicitly bound protected local draft, never message or model send."""
from dataclasses import dataclass
import json
import threading

import execution_authority as authority
from http_routes import Route, parse
from project_native_transaction_owner import ProtectedFixtureStore
from project_read_only_http import _FixtureReadBinding, _checked_store, _conversation, _encoded
from project_scope import ConversationSummary, ConversationView, ScopeError, _revision, _text
import security_state as host

# 16 KiB UTF-8 with maximal JSON escaping (six bytes per ASCII byte)
# and bounded summary/framing fit under this independent wire cap.
MAX_BODY_BYTES = 100000
MAX_RESPONSE_BYTES = 100000


@dataclass(frozen=True, slots=True)
class _FixtureDraftBinding:
    read: _FixtureReadBinding
    lease: object = None


def _store(binding, read_binding):
    if (type(binding) is not _FixtureDraftBinding
            or type(read_binding) is not _FixtureReadBinding
            or binding.read is not read_binding
            or type(read_binding.store) is not ProtectedFixtureStore
            or binding.lease is not read_binding.store._lease
            or type(read_binding.pin) is not host.FixturePin
            or read_binding.pin._failed
            or type(read_binding.pin._stop_latch) is not threading.Event
            or read_binding.pin._stop_latch is not authority._STOP
            or authority._STOP.is_set()
            or read_binding.pin.metadata_stop_observed()):
        raise ScopeError("HOLD_DENIED")
    store = _checked_store(read_binding)
    if authority._STOP.is_set() or read_binding.pin.metadata_stop_observed():
        raise ScopeError("HOLD_DENIED")
    return store


def _bind_fixture(read_binding):
    """Trusted in-process injection only; separate from create/append/read."""
    if type(read_binding) is not _FixtureReadBinding or type(read_binding.store) is not ProtectedFixtureStore:
        raise ScopeError("HOLD_DENIED")
    binding = _FixtureDraftBinding(read_binding,read_binding.store._lease)
    _store(binding, read_binding)
    return binding


def _error(code, uncertain=False):
    status = {"INVALID":400, "NOT_FOUND":404, "CONFLICT":409, "LIMIT":413}.get(code,503)
    value = {"error":code if status!=503 else "HOLD_DENIED"}
    if uncertain:
        value["outcome"]="UNCERTAIN"
    return status,_encoded(value)


def _route(route, method):
    try:
        return (type(route) is Route and route.private
                and route.parts[:2]==("api","projects") and len(route.parts)==6
                and route.parts[3]=="conversations" and route.parts[5]=="draft"
                and route==parse(method,route.path))
    except (ValueError,TypeError):
        return False


def _selected(store, p, cid):
    # No draft, root proof or history lookup for a nonexistent composite owner.
    # This is one existing protected read transaction, with positive exit.
    with store._transaction():
        summary=store._owned(p,cid)
        store._scope(p)
        view=store._view(summary)
        if (type(summary) is not ConversationSummary or type(view) is not ConversationView
                or summary.id!=cid or summary.project_id!=p or view.id!=cid
                or view.project_id!=p or view.name!=summary.name
                or view.revision!=summary.revision):
            raise ScopeError("HOLD_CHANGED")
        _revision(view.revision)
        _text(view.draft)
    return summary,view


def fixture_get(route,binding,read_binding):
    try:
        if not _route(route,"GET"):
            return _error("INVALID")
        store=_store(binding,read_binding)
        p,cid=route.parts[2],route.parts[4]
        summary,view=_selected(store,p,cid)
        _store(binding,read_binding)
        raw=_encoded({"conversation":_conversation(summary),"draft":view.draft})
        if len(raw)>MAX_RESPONSE_BYTES:
            return _error("LIMIT")
        return 200,raw
    except ScopeError as exc:
        # A foreign/absent pair is indistinguishable; no root status or
        # corrupted content in the error. All other failures are fixed HOLD.
        return _error(exc.code if exc.code=="NOT_FOUND" else "HOLD_DENIED")
    except Exception:
        return _error("HOLD_DENIED")


def _unique(pairs):
    result={}
    for key,value in pairs:
        if key in result:
            raise ValueError("Duplicate key")
        result[key]=value
    return result


def _reject_constant(_):
    raise ValueError("Invalid constant")


def fixture_save(route,binding,read_binding,raw):
    """One exact existing CAS writer attempt; never retry or reconstruct."""
    try:
        if not _route(route,"POST") or type(raw) is not bytes:
            return _error("INVALID")
        if len(raw)>MAX_BODY_BYTES:
            return _error("LIMIT")
        obj=json.loads(raw.decode("utf-8","strict"),object_pairs_hook=_unique,
                       parse_constant=_reject_constant)
        if type(obj) is not dict or set(obj)!={"expected_revision","text"}:
            return _error("INVALID")
        expected=_revision(obj["expected_revision"])
        text=obj["text"]
        _text(text)  # empty is an explicit discard/save, not message append
    except (ValueError,TypeError,RecursionError):
        return _error("INVALID")
    try:
        store=_store(binding,read_binding)
    except Exception:
        return _error("HOLD_DENIED")
    p,cid=route.parts[2],route.parts[4]
    try:
        updated=store.save_draft(p,cid,expected,text)
    except ScopeError as exc:
        if exc.code in ("INVALID","NOT_FOUND","CONFLICT","LIMIT") and not read_binding.pin._failed:
            return _error(exc.code)
        return _error("HOLD_DENIED",uncertain=True)
    except Exception:
        return _error("HOLD_DENIED",uncertain=True)
    try:
        _store(binding,read_binding)
        if (type(updated) is not ConversationView or updated.id!=cid or updated.project_id!=p
                or updated.revision!=expected+1 or updated.draft!=text):
            raise ScopeError("HOLD_CHANGED")
        summary,view=_selected(store,p,cid)
        if summary.name!=updated.name or view!=updated:
            raise ScopeError("HOLD_CHANGED")
        _store(binding,read_binding)
        # A mutation receipt never echoes draft text or the conversation name.
        return 200,_encoded({"conversation":{"id":cid,"project_id":p,"revision":view.revision}})
    except Exception:
        return _error("HOLD_DENIED",uncertain=True)
