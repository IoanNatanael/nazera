"""One host-approved synthetic root slot. No native/root-path or ordinary binding.

A cooperating disposable fixture owner supplies independent observations;
this is not a principal boundary against hostile in-process code.
"""
from abc import ABC, abstractmethod
from dataclasses import dataclass
import json
import re
import threading

import execution_authority as authority
import restricted_policy
import security_state as host
from http_routes import Route, parse
from project_scope import RootProof, ProjectView, ScopeError, _anchor, _proof, _name, _id
from project_read_only_http import _FixtureReadBinding, _checked_store, _encoded
from project_native_transaction_owner import ProtectedFixtureStore, _ProtectedLease

LABEL = "Rădăcină demo disponibilă"
MAX_BODY_BYTES = 1024
SLOT_PATH = "/api/projects/registration-slot"
CREATE_PATH = "/api/projects"


def _deny():
    raise ScopeError("HOLD_DENIED")


@dataclass(frozen=True, slots=True)
class RootEntry:
    selection: object
    proof: RootProof


@dataclass(frozen=True, slots=True)
class FixedFixtureVerifier:
    """Finite host inventory; fresh observations supplied independently.
    Never derive a proof from a request, a key or an unknown selection.
    Paths are synthetic labels, not filesystem objects.
    """
    entries: tuple
    observe: object

    def __post_init__(self):
        if type(self.entries) is not tuple or not 1 <= len(self.entries) <= 161 or not callable(self.observe):
            _deny()
        seen = set()
        for e in self.entries:
            if type(e) is not RootEntry or type(e.selection) is not object:
                _deny()
            p = _proof(e.proof)
            if p.canonical_path != "synthetic:" + p.canonical_key or _anchor(p) in seen:
                _deny()
            seen.add(_anchor(p))
        if len({id(e.selection) for e in self.entries}) != len(self.entries):
            _deny()

    def _fresh(self, index):
        values = self.observe()
        if type(values) is not tuple or len(values) != len(self.entries):
            return "DENIED"
        got = values[index]
        if type(got) is str and got in ("MISSING", "DENIED", "CHANGED", "UNSUPPORTED"):
            return got
        if type(got) is not RootProof or got != self.entries[index].proof:
            return "CHANGED"
        return got

    def verify(self, selection):
        for i, e in enumerate(self.entries):
            if selection is e.selection:
                return self._fresh(i)
        return "DENIED"

    def recheck(self, proof):
        if type(proof) is not RootProof or proof.status != "ANCHOR_ONLY" or proof.ancestor_keys or proof.ancestor_identities:
            return "DENIED"
        for i, e in enumerate(self.entries):
            if _anchor(e.proof) == proof:
                return self._fresh(i)
        return "DENIED"


@dataclass(frozen=True, slots=True)
class Selection:
    owner: object
    server: object
    token: str
    generation: str
    read: _FixtureReadBinding
    lease: object
    pin_identity: host.FixtureIdentity
    verifier: FixedFixtureVerifier
    inventory: tuple
    exclusions: tuple
    selected: RootEntry
    slot: str


class RegistrationOwner(ABC):
    """External trusted fixture issuer; no production implementation.
    One approval/generation and one binding/claim for this owner's lifetime.
    The immutable approval is distinct from a fresh host observation.
    """
    def __init__(self):
        self._lock = threading.Lock()
        self._binding = None
        self._spent = None

    @abstractmethod
    def approved(self) -> Selection: ...
    @abstractmethod
    def observe(self) -> Selection: ...

    def bind(self, binding):
        if not self._lock.acquire(False):
            _deny()
        try:
            if self._binding is not None or self._spent is not None:
                _deny()
            self._binding = binding
        finally:
            self._lock.release()

    def claim(self, binding):
        if not self._lock.acquire(False):
            return None
        try:
            if self._binding is not binding or self._spent is not None:
                return None
            self._spent = object()  # terminal; no release or reissue on any outcome
            return self._spent
        finally:
            self._lock.release()


@dataclass(frozen=True, slots=True)
class _FixtureRegisterBinding:
    owner: RegistrationOwner
    approval: Selection


def _same(a, b):
    return (type(a) is Selection and type(b) is Selection and a is not b
            and type(a.pin_identity) is host.FixtureIdentity and type(b.pin_identity) is host.FixtureIdentity
            and all(getattr(a, k) is getattr(b, k) for k in
                    ("owner","server","read","lease","verifier","inventory","exclusions","selected"))
            and a.pin_identity == b.pin_identity and a.token == b.token
            and a.generation == b.generation and a.slot == b.slot)


def _check(binding, read, server, token, *, bound=True):
    if (type(binding) is not _FixtureRegisterBinding
            or not isinstance(binding.owner, RegistrationOwner)
            or type(read) is not _FixtureReadBinding):
        _deny()
    owner, a = binding.owner, binding.approval
    if (type(a) is not Selection or a.owner is not owner or a.read is not read
            or a.server is not server or type(token) is not str or token != a.token
            or not token or len(token)>128 or not token.isascii()
            or type(a.generation) is not str or not re.fullmatch(r"[a-f0-9]{32}",a.generation)
            or type(a.slot) is not str or not re.fullmatch(r"[a-f0-9]{32}",a.slot)
            or a.generation=="0"*32 or a.slot=="0"*32
            or owner.approved() is not a or (bound and owner._binding is not binding)
            or not _same(a,owner.observe())
            or not restricted_policy.RESTRICTED_SESSION or restricted_policy.OFFLINE_DEMO or hasattr(server,"_adaptive_budget_preview_fixture")
            or type(read.store) is not ProtectedFixtureStore or type(read.pin) is not host.FixturePin
            or type(a.lease) is not _ProtectedLease or read.store._lease is not a.lease
            or a.lease.integrity is not read.pin or read.pin.identity != a.pin_identity
            or read.pin._stop_latch is not authority._STOP
            or type(authority._STOP) is not threading.Event or read.pin.metadata_stop_observed()
            or type(a.verifier) is not FixedFixtureVerifier or read.store._verifier is not a.verifier
            or a.inventory is not a.verifier.entries or read.store._exclusions is not a.exclusions
            or type(a.exclusions) is not tuple or not 1<=len(a.exclusions)<=128
            or type(a.selected) is not RootEntry or not any(e is a.selected for e in a.inventory)
            or any(not any(e.proof is x for e in a.inventory) for x in a.exclusions)):
        _deny()
    store = _checked_store(read)
    if owner.approved() is not a or not _same(a, owner.observe()) or read.pin.metadata_stop_observed():
        _deny()
    return store


def _bind_fixture(owner, read, server, token):
    """Only explicit trusted in-process fixture setup; no default caller."""
    if not isinstance(owner, RegistrationOwner):
        _deny()
    b = _FixtureRegisterBinding(owner, owner.approved())
    _check(b, read, server, token, bound=False)
    owner.bind(b)
    _check(b, read, server, token)
    return b


def current_binding(binding, read, server, token, current, claim=None):
    if not current():
        _deny()
    store = _check(binding, read, server, token)
    if claim is not None and binding.owner._spent is not claim:
        _deny()
    if not current():
        _deny()
    return store


def _error(code="HOLD_DENIED", uncertain=False):
    status = {"INVALID":400,"NOT_FOUND":404,"CONFLICT":409,"LIMIT":413,"FORBIDDEN":403}.get(code,503)
    result = {"error":code if status in (400,404,409,413) else "HOLD_DENIED"}
    if uncertain:
        return 503, _encoded({"error":"HOLD_DENIED","outcome":"UNCERTAIN"})
    return status, _encoded(result)


def _unique(items):
    result = {}
    for key,value in items:
        if key in result:
            raise ValueError("duplicate")
        result[key] = value
    return result


def _constant(_):
    raise ValueError("constant")


def _request(route, method, path):
    return type(route) is Route and route.private and route.path == path and route == parse(method,path)


def _body(raw):
    if type(raw) is not bytes or not 1<=len(raw)<=MAX_BODY_BYTES:
        raise ScopeError("LIMIT" if type(raw) is bytes and len(raw)>MAX_BODY_BYTES else "INVALID")
    try:
        value = json.loads(raw.decode("utf-8","strict"),object_pairs_hook=_unique,parse_constant=_constant)
        if type(value) is not dict or set(value)!={"name","slot"}:
            raise ValueError
        name,_ = _name(value["name"])
        slot = _id(value["slot"])
        return name,slot
    except (ValueError,TypeError,RecursionError):
        raise ScopeError("INVALID") from None


def fixture_slot(route,binding,read,server,token,current):
    try:
        if not _request(route,"GET",SLOT_PATH):
            return _error("INVALID")
        current_binding(binding,read,server,token,current)
        slots = [] if binding.owner._spent is not None else [{"slot":binding.approval.slot,"label":LABEL}]
        current_binding(binding,read,server,token,current)
        # Re-observe claim state even if the GET raced a claim.
        if binding.owner._spent is not None:
            slots = []
        return 200,_encoded({"slots":slots})
    except Exception:
        return _error("FORBIDDEN")


def _parity(store):
    """Independent protected ledger+metadata and exact anchor observation."""
    lease = store._lease
    lease.check()
    raw = host._anchor_bytes(lease.db)
    with host.read_transaction(lease.db,fixture=lease.integrity) as db:
        pair = db._before
        if type(pair) is not host.SnapshotPair or host._decode_anchor(raw)!=pair:
            _deny()
    lease.check()
    if host._anchor_bytes(lease.db)!=raw:
        _deny()
    return raw,pair


def fixture_register(route,binding,read,server,token,current,raw):
    """Returns status, bytes, claim. A claimed slot is permanently spent."""
    def error(code="HOLD_DENIED",uncertain=False,claim=None):
        return (*_error(code,uncertain),claim)
    try:
        if not _request(route,"POST",CREATE_PATH):
            return error("INVALID")
        name,slot = _body(raw)
    except ScopeError as e:
        return error(e.code)
    try:
        store = current_binding(binding,read,server,token,current)
        a = binding.approval
        if slot != a.slot:
            return error("NOT_FOUND")
        claim = binding.owner.claim(binding)
        if claim is None:
            return error("CONFLICT")
    except Exception:
        return error("FORBIDDEN")
    try:
        current_binding(binding,read,server,token,current,claim)
        before = _parity(store)
        current_binding(binding,read,server,token,current,claim)
    except Exception:
        return error(claim=claim)
    try:
        created = store.create_project(name,a.selected.selection)
    except ScopeError as e:
        try:
            current_binding(binding,read,server,token,current,claim)
            same = _parity(store)==before
            current_binding(binding,read,server,token,current,claim)
            if same and e.code in ("CONFLICT","LIMIT"):
                return error(e.code,claim=claim)
        except Exception:
            pass
        return error(uncertain=True,claim=claim)
    except Exception:
        return error(uncertain=True,claim=claim)
    try:
        current_binding(binding,read,server,token,current,claim)
        if type(created) is not ProjectView or created.name!=name or created.root_status!="VERIFIED":
            _deny()
        pid = _id(created.id)
        p = a.selected.proof
        with store._transaction():
            pair = store._conn._before
            if (type(pair) is not host.SnapshotPair or pair.ledger_sha256!=before[1].ledger_sha256
                    or pair.metadata_sha256==before[1].metadata_sha256):
                _deny()
            row = store._scope(pid)
            if row!=(pid,name,p.canonical_path,p.canonical_key,p.object_identity):
                _deny()
            if store._conn.execute("SELECT 1 FROM conversations WHERE project_id=? LIMIT 1",(pid,)).fetchone() is not None:
                _deny()
        current_binding(binding,read,server,token,current,claim)
        result = _encoded({"project":{"id":pid,"name":name,"root_status":"VERIFIED"}})
        if len(result)>4096:
            _deny()
        return 200,result,claim
    except Exception:
        return error(uncertain=True,claim=claim)
