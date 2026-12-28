"""NZ460: protected disposable local-note append fixture, never AI send.

Requires separate trusted in-process injection and the exact existing read
binding, protected mode2 independent pin/lease and shared actual STOP latch.
The existing Store transaction is the sole writer; no live/default binding.
"""
from dataclasses import dataclass
import json
import threading

import execution_authority as authority
from http_routes import Route, parse
from project_read_only_http import _FixtureReadBinding, _checked_store, _encoded
from project_native_transaction_owner import ProtectedFixtureStore
from project_scope import ConversationSummary, ConversationView, Message, ScopeError, _revision, _text
import security_state as host

# 16 KiB UTF-8 note worst-case JSON escaping (six bytes per ASCII byte)
# plus exact metadata/framing fits this independent raw request bound.
MAX_BODY_BYTES = 100000


@dataclass(frozen=True, slots=True)
class _FixtureAppendBinding:
    read: _FixtureReadBinding


def _store(binding, read_binding):
    if (type(binding) is not _FixtureAppendBinding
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
    """Trusted in-process injection only, independent of create permission."""
    binding = _FixtureAppendBinding(read_binding)
    _store(binding, read_binding)
    return binding


def _error(code, uncertain=False):
    status = {"INVALID":400, "NOT_FOUND":404, "CONFLICT":409, "LIMIT":413}.get(code,503)
    value = {"error":code if status!=503 else "HOLD_DENIED"}
    if uncertain:
        value["outcome"]="UNCERTAIN"
    return status,_encoded(value)


def _unique(pairs):
    result={}
    for key,value in pairs:
        if key in result:
            raise ValueError("Duplicate key")
        result[key]=value
    return result


def _reject_constant(_):
    raise ValueError("Invalid constant")


def fixture_append(route, binding, read_binding, raw):
    """Exactly one scoped CAS attempt. No retry, repair, model or fallback."""
    if (type(route) is not Route or not route.private
            or route.parts[:2]!=("api","projects") or len(route.parts)!=6
            or route.parts[3]!="conversations" or route.parts[5]!="messages"):
        return _error("INVALID")
    try:
        if route!=parse("POST",route.path) or type(raw) is not bytes:
            return _error("INVALID")
        if len(raw)>MAX_BODY_BYTES:
            return _error("LIMIT")
        obj=json.loads(raw.decode("utf-8","strict"),object_pairs_hook=_unique,
                       parse_constant=_reject_constant)
        if type(obj) is not dict or set(obj)!={"expected_revision","text"}:
            return _error("INVALID")
        expected=_revision(obj["expected_revision"])
        note=obj["text"]
        _text(note,nonblank=True)
    except (ValueError,TypeError,RecursionError):
        return _error("INVALID")
    try:
        store=_store(binding,read_binding)
    except Exception:
        return _error("HOLD_DENIED")
    p,cid=route.parts[2],route.parts[4]
    try:
        updated,message=store.append_message(p,cid,expected,note)
    except ScopeError as exc:
        # Only known checked store refusals with unpoisoned pin are definite.
        if exc.code in ("INVALID","NOT_FOUND","CONFLICT","LIMIT") and not read_binding.pin._failed:
            return _error(exc.code)
        return _error("HOLD_DENIED",uncertain=True)
    except Exception:
        return _error("HOLD_DENIED",uncertain=True)
    try:
        _store(binding,read_binding)
        if (type(updated) is not ConversationView or updated.id!=cid or updated.project_id!=p
                or updated.revision!=expected+1 or updated.draft!=""
                or type(message) is not Message or type(message.seq) is not int
                or message.seq<1 or message.text!=note):
            return _error("HOLD_DENIED",uncertain=True)
        # Exact composite membership before root recheck and message access,
        # within the same protected read transaction, never project draft.
        with store._transaction():
            summary=store._owned(p,cid)
            store._scope(p)
            history=store._messages(p,cid)
            if (type(summary) is not ConversationSummary or summary.id!=cid
                    or summary.project_id!=p or summary.name!=updated.name
                    or summary.revision!=expected+1 or not history
                    or type(history[-1]) is not Message or history[-1].seq!=message.seq
                    or history[-1].text!=note):
                raise ScopeError("HOLD_CHANGED")
        _store(binding,read_binding)
        return 201,_encoded({"conversation":{"id":cid,"project_id":p,"name":summary.name,
                                              "revision":summary.revision},
                             "message":{"seq":message.seq}})
    except Exception:
        return _error("HOLD_DENIED",uncertain=True)
