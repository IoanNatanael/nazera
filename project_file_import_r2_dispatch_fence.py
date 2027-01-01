"""NZ683 socketless R2 dispatch classification behind NZ676 prebind.

Actual R1 pure request parser and existing import route shape reused. No
handler call, pairing authority, response, asset/DB lookup, import, native
listener or ordinary fallback. Synthetic session approval is not live consent.
"""
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
import hashlib
import hmac
from pathlib import Path
import re
import stat
import threading
import time

import project_file_import_r2_admission as pre

VERSION="R2_SOCKETLESS_DISPATCH_V1"
ATTR="_operator_import_r2_dispatch"
STOP="/api/security/emergency-stop"
ROOT=Path(__file__).resolve().parent
PINS={"http_routes.py":"738c74195c0b7a35b70b9142528f1c5cfe1549c9897ff0aa42c8903e661478cc",
      "project_file_import_http.py":"5e0d21337295c4c14aa561d3f71e9a8c9ad122d2ca2d709c79f62fbfb8663860"}
MAX_LINE=4096
MAX_HEADERS=8192
MAX_BODY=256
MAX_RAW=MAX_LINE+MAX_HEADERS+MAX_BODY
CHECKS=("prebind_current","source_current","scope_current","session_consent","stop_clear")


@dataclass(frozen=True,slots=True)
class Scope:
    project_id:str
    conversation_id:str
    revision:int
    slot_id:str


@dataclass(frozen=True,slots=True)
class SessionPlan:
    version:str
    server:object=field(repr=False)
    prebind_generation:str
    session_id:str
    approval_id:str
    scope:Scope
    issued_ns:int
    expires_ns:int
    challenge:str=field(repr=False)
    token:str=field(repr=False)


@dataclass(frozen=True,slots=True)
class Observation:
    plan:SessionPlan=field(repr=False)
    scope:Scope
    observed_ns:int
    checks:tuple[pre.Evidence,...]


@dataclass(frozen=True,slots=True)
class Receipt:
    plan:SessionPlan=field(repr=False)
    approval_id:str
    consumed_ns:int
    status:str


class Authority(ABC):
    @abstractmethod
    def approved_session(self): ...
    @abstractmethod
    def observe_session(self): ...
    @abstractmethod
    def consume_session(self,plan): ...


@dataclass(frozen=True,slots=True)
class Decision:
    status:str
    route:str
    reason:str
    operational_authority:bool=False
    live_dispatch_allowed:bool=False
    wire_response:bool=False
    synthetic_only:bool=True


@dataclass
class _Session:
    plan:SessionPlan
    owner:Authority
    prebind_record:object
    marker:object
    phase:str="CLASSIFIED"
    busy:bool=True
    paired:bool=False
    assets:set=field(default_factory=set)
    attempts:int=0
    preview_seen:bool=False
    observations:list=field(default_factory=list,repr=False)
    receipt:Receipt|None=field(default=None,repr=False)


def need(ok):
    if not ok:raise ValueError("HOLD")


def _scope(s):
    return (type(s) is Scope and all(pre._hex(v,32) for v in
            (s.project_id,s.conversation_id,s.slot_id)) and len({s.project_id,s.conversation_id,s.slot_id})==3
            and type(s.revision) is int and 0<=s.revision<=2**63-1)


def _lexical(value,width):
    return type(value) is str and re.fullmatch(r"[A-Za-z0-9_-]{%d}"%width,value) is not None


def _plan(p,record,now):
    if type(p) is not SessionPlan or record is None:return False
    old=record.plan
    return (type(p.version) is str and p.version==VERSION and p.server is record.server
            and type(p.prebind_generation) is str and p.prebind_generation==old.generation
            and pre._hex(p.session_id,32) and pre._hex(p.approval_id,32) and _scope(p.scope)
            and len({p.session_id,p.approval_id,old.generation,old.approval_id,
                     old.identity.profile_id,old.identity.browser_session_id,
                     p.scope.project_id,p.scope.conversation_id,p.scope.slot_id})==9
            and type(p.issued_ns) is int and type(p.expires_ns) is int
            and old.issued_ns<=p.issued_ns<=now<p.expires_ns<=old.expires_ns
            and p.expires_ns<=p.issued_ns+120_000_000_000
            and _lexical(p.challenge,22) and _lexical(p.token,43))


def _parser_parity():
    if not pre._seam_parity():return False
    try:
        for name,digest in PINS.items():
            path=ROOT/name;before=path.lstat()
            need(path.resolve()==path and stat.S_ISREG(before.st_mode)
                 and before.st_nlink==1 and 0<before.st_size<=1024*1024)
            with path.open("rb") as f:raw=f.read(before.st_size+1)
            key=lambda s:(s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns,s.st_mode,s.st_nlink)
            need(key(path.lstat())==key(before) and len(raw)==before.st_size
                 and hashlib.sha256(raw).hexdigest()==digest)
        return True
    except Exception:return False


class _Reader:
    """Bounded immutable bytes, not a socket or live _StopReader."""
    def __init__(self,raw):
        need(type(raw) is bytes and 0<len(raw)<=MAX_RAW)
        self.raw=raw;self.pos=0
    def line(self,limit,prefix=b""):
        need(type(limit) is int and limit>0 and prefix==b"")
        end=self.raw.find(b"\n",self.pos,self.pos+limit)
        need(end>=0)
        data=self.raw[self.pos:end+1];self.pos=end+1
        need(data.endswith(b"\r\n") and len(data)<=limit)
        return data
    def body(self,count):
        need(type(count) is int and 0<=count<=MAX_BODY and self.pos+count==len(self.raw))
        data=self.raw[self.pos:];self.pos=len(self.raw)
        return data
    def ended(self):return self.pos==len(self.raw)


class _Holder:
    client_address=("127.0.0.1",1)


def _normal(raw):
    # Reuse actual R1 pure parser; never call handle(), app pairing or bridge
    # binding since current R1 accepts only its exact socketless Server.
    import project_file_import_rehearsal as r1
    from http_routes import parse
    from project_file_import_http import is_route
    r=_Reader(raw);h=_Holder()
    method,target=r1._parse(r,b"",h)
    token=h.headers.get("X-Studio-Token")
    if target in (r1.PAGE,r1.CSS,r1.JS):
        need(method=="GET" and r.ended())
        return ({r1.PAGE:"PAGE",r1.CSS:"CSS",r1.JS:"JS"}[target],token,None,None)
    if target==r1.PAIR:
        need(method=="POST" and token is None and h.headers["Content-Length"]=="33")
        body=r.body(33);match=re.fullmatch(rb'\{"code":"([A-Za-z0-9_-]{22})"\}',body)
        need(match is not None)
        return ("PAIR",None,None,match[1].decode("ascii"))
    route=parse(method,target)
    need(is_route(route,method=="POST"))
    if method=="POST":
        need(h.headers["Content-Length"]=="16" and r.body(16)==b'{"confirm":true}')
    else:need(r.ended())
    scope=Scope(route.parts[2],route.parts[4],int(route.parts[6]),route.parts[7])
    need(_scope(scope))
    return (route.parts[8].upper(),token,scope,None)


def _stop(raw):
    # Strict canonical subset of actual app STOP contract. We cannot invoke
    # app._stop_exchange: it latches actual app authority and replies on wire.
    # This pure subset accepts only HTTP/1.1 + exact {} (2 <= original cap 256).
    r=_Reader(raw)
    need(r.line(MAX_LINE)==b"POST /api/security/emergency-stop HTTP/1.1\r\n")
    seen={};total=0
    while True:
        line=r.line(MAX_HEADERS-total);total+=len(line)
        if line==b"\r\n":break
        name,sep,value=line[:-2].partition(b":")
        need(sep and re.fullmatch(rb"[!#$%&'*+.^_`|~0-9A-Za-z-]+",name)
             and all(32<=c<=126 for c in value))
        key=name.decode("ascii").lower()
        need(key not in seen);seen[key]=value.decode("ascii").strip(" ")
    need(seen.get("host")=="127.0.0.1:8773"
         and seen.get("origin") in (None,pre.ORIGIN)
         and seen.get("sec-fetch-site") in (None,"same-origin","none")
         and not set(seen)&{"cookie","authorization","proxy-authorization","forwarded","x-forwarded-for",
                           "x-forwarded-host","x-forwarded-proto","transfer-encoding","content-encoding","expect"}
         and seen.get("content-type")=="application/json"
         and seen.get("content-length")=="2" and r.body(2)==b"{}")
    return seen.get("x-studio-token")


def _token(actual,expected):
    return _lexical(actual,43) and hmac.compare_digest(actual,expected)


class Registry:
    def __init__(self,prebind):
        need(type(prebind) is pre.Registry)
        self.prebind=prebind
        self._lock=threading.Lock();self._states={};self._used=set();self._orphans={}
        self._used_secrets=set();self._saturated=False

    def _pre_record(self,server):
        with self.prebind._lock:
            record=self.prebind._records.get(id(server))
            if (record is not None and record.server is server and record.phase=="PREBIND_READY"
                    and not record.busy and self.prebind._live(record)
                    and type(record.receipt) is pre.ConsentReceipt):
                return record
        return None

    def classify(self,server):
        with self._lock:
            if id(server) in self._states:
                return "R2_DISPATCH_HOLD_NATIVE_UNQUALIFIED"
            try:present=ATTR in object.__getattribute__(server,"__dict__")
            except (TypeError,AttributeError):present=False
            if id(server) in self._orphans or present:
                if len(self._orphans)<pre.MAX_RECORDS:self._orphans[id(server)]=server
                else:self._saturated=True
                return "R2_ORPHAN_HOLD"
            if self._saturated:return "R2_CLASSIFICATION_HOLD"
            if type(server) is pre.PrebindServer:return "R2_DISPATCH_HOLD_NATIVE_UNQUALIFIED"
        return self.prebind.classify(server)

    def _local(self,s):
        try:
            need(self._pre_record(s.plan.server) is s.prebind_record)
            with self._lock:
                need(self._states.get(id(s.plan.server)) is s
                     and getattr(s.plan.server,ATTR,None) is s.marker
                     and s.phase not in ("HOLD","REVOKED") and s.busy
                     and (s.phase=="CLASSIFIED" or (type(s.receipt) is Receipt
                          and s.receipt.plan is s.plan and s.receipt.approval_id==s.plan.approval_id
                          and s.receipt.status=="CONSUMED"))
                     and _plan(s.plan,s.prebind_record,time.monotonic_ns()))
            return True
        except Exception:return False

    def _hold(self,s):
        with self._lock:
            if s.phase!="REVOKED":s.phase="HOLD"
            s.busy=False

    def _observe(self,s):
        need(self._local(s) and s.owner.approved_session() is s.plan and self._local(s))
        observation=s.owner.observe_session();now=time.monotonic_ns()
        need(type(observation) is Observation and observation.plan is s.plan
             and _scope(observation.scope) and observation.scope==s.plan.scope
             and observation.scope is not s.plan.scope
             and type(observation.observed_ns) is int and s.plan.issued_ns<=observation.observed_ns<=now
             and now-observation.observed_ns<=pre.MAX_OBSERVATION_NS
             and type(observation.checks) is tuple and len(observation.checks)==len(CHECKS)
             and all(type(v) is pre.Evidence and v is pre.Evidence.VERIFIED for v in observation.checks))
        need(self._local(s))
        with self._lock:
            need(s.busy and s.phase not in ("HOLD","REVOKED") and len(s.observations)<32
                 and all(observation is not x and observation.scope is not x.scope
                         and observation.observed_ns>=x.observed_ns for x in s.observations))
            s.observations.append(observation)

    def attach(self,server,pre_owner,owner,plan):
        record=self._pre_record(server)
        if (record is None or record.owner is not pre_owner or not isinstance(owner,Authority)
                or not _plan(plan,record,time.monotonic_ns())):
            return Decision("HOLD","NONE","PREBIND_OR_PLAN_INVALID")
        with self._lock:
            keys={plan.session_id,plan.approval_id}
            secrets={hashlib.sha256(plan.challenge.encode("ascii")).digest(),
                     hashlib.sha256(plan.token.encode("ascii")).digest()}
            if id(server) not in self._states and hasattr(server,ATTR):
                if len(self._orphans)<pre.MAX_RECORDS:self._orphans[id(server)]=server
                else:self._saturated=True
            if (id(server) in self._states or id(server) in self._orphans or self._saturated
                    or len(self._states)>=pre.MAX_RECORDS or not self._used.isdisjoint(keys)
                    or not self._used_secrets.isdisjoint(secrets)):
                return Decision("HOLD","NONE","REPLAY_OR_MARKER")
            self._used.update(keys);self._used_secrets.update(secrets)
            state=_Session(plan,owner,record,object())
            setattr(server,ATTR,state.marker);self._states[id(server)]=state
        try:
            need(_parser_parity() and self.prebind.recheck(server,pre_owner).status=="PREBIND_READY_ONLY")
            self._observe(state)
            need(self._local(state));start=time.monotonic_ns()
            receipt=owner.consume_session(plan);end=time.monotonic_ns()
            need(type(receipt) is Receipt and receipt.plan is plan and type(receipt.approval_id) is str
                 and receipt.approval_id==plan.approval_id and type(receipt.status) is str
                 and receipt.status=="CONSUMED" and type(receipt.consumed_ns) is int
                 and start<=receipt.consumed_ns<=end<plan.expires_ns)
            self._observe(state)
            need(self._local(state))
            with self._lock:
                need(state.busy and state.phase=="CLASSIFIED" and getattr(server,ATTR,None) is state.marker
                     and not record.plan.stop_latch.is_set())
                state.receipt=receipt
                state.phase="LOCKED";state.busy=False
            return Decision("READY_SOCKETLESS_ONLY","NONE","NO_NATIVE_DISPATCH")
        except (Exception,KeyboardInterrupt):
            self._hold(state);return Decision("HOLD","NONE","SESSION_CONSENT_OR_CURRENTNESS")

    def dispatch(self,server,raw,peer="127.0.0.1"):
        # Classify first, never process an ordinary/foreign wire.
        if (self.classify(server)!="R2_DISPATCH_HOLD_NATIVE_UNQUALIFIED"
                or type(peer) is not str or peer!="127.0.0.1"):
            return Decision("HOLD","NONE","NO_FALLBACK")
        with self._lock:
            state=self._states.get(id(server))
            if state is None or state.plan.server is not server:
                return Decision("HOLD","NONE","UNREGISTERED")
        if type(raw) is bytes and raw.startswith(b"POST /api/security/emergency-stop "):
            # STOP is owner-independent and no effect other than private latch.
            try:token=_stop(raw)
            except Exception:return Decision("HOLD","STOP","INVALID_SHAPE")
            with self._lock:
                if not state.paired or not _token(token,state.plan.token):
                    return Decision("HOLD","STOP","AUTH_REQUIRED")
                if state.phase=="REVOKED":
                    return Decision("HOLD","STOP","PREBIND_STOP_ALREADY_LATCHED")
                state.prebind_record.plan.stop_latch.set()
                state.phase="REVOKED";state.busy=False
            self.prebind.request_stop(server)
            return Decision("HOLD","STOP","PREBIND_STOP_LATCHED_NO_LIVE_STOP_PROOF")
        with self._lock:
            if state.busy or state.phase in ("CLASSIFIED","HOLD","REVOKED"):
                return Decision("HOLD","NONE","STATE_NOT_CURRENT")
            state.busy=True
        try:
            if not self._local(state) or not _parser_parity():
                self._hold(state);return Decision("HOLD","NONE","CURRENTNESS_LOST")
            try:route,token,scope,challenge=_normal(raw)
            except Exception:return Decision("HOLD","NONE","INVALID_OR_UNSCOPED_ROUTE")
            phase=state.phase
            if route in ("PAGE","CSS","JS") and phase=="LOCKED":
                if token is not None or route in state.assets or (route!="PAGE" and "PAGE" not in state.assets):
                    return Decision("HOLD",route,"LOCKED_ROUTE_ORDER")
            elif route=="PAIR":
                if phase!="LOCKED" or state.assets!={"PAGE","CSS","JS"}:
                    return Decision("HOLD",route,"PAIR_NOT_READY")
                if not hmac.compare_digest(challenge,state.plan.challenge):
                    with self._lock:
                        state.attempts+=1
                        if state.attempts>=5:state.phase="HOLD"
                    return Decision("HOLD",route,"PAIR_REJECTED")
            elif route=="PAGE" and phase=="PAIRED":
                if not _token(token,state.plan.token):return Decision("HOLD",route,"AUTH_REQUIRED")
            elif route in ("PREVIEW","CONFIRM","RECONCILE") and phase=="SERVED":
                if not _token(token,state.plan.token) or scope!=state.plan.scope:
                    return Decision("HOLD",route,"AUTH_OR_SCOPE")
                if route!="PREVIEW":
                    # No real preview witness/consent/reconciliation permit
                    # exists in a classification-only lane.
                    return Decision("HOLD",route,"ORIGINAL_IMPORT_WITNESS_AND_PERMIT_REQUIRED")
                if state.preview_seen:return Decision("HOLD",route,"REPLAY")
            else:return Decision("HOLD",route,"PHASE_DENIED")
            try:self._observe(state)
            except Exception:
                self._hold(state);return Decision("HOLD",route,"CURRENTNESS_LOST")
            need(self._local(state))
            with self._lock:
                need(state.busy and state.phase==phase and getattr(server,ATTR,None) is state.marker
                     and pre._marker(server) is state.prebind_record.marker
                     and not state.prebind_record.plan.stop_latch.is_set()
                     and time.monotonic_ns()<state.plan.expires_ns)
                if route in ("PAGE","CSS","JS") and phase=="LOCKED":
                    state.assets.add(route)
                elif route=="PAIR":
                    state.paired=True;state.phase="PAIRED"
                elif route=="PAGE":
                    state.phase="SERVED"
                elif route=="PREVIEW":
                    state.preview_seen=True
            return Decision("CLASSIFIED_SOCKETLESS_ONLY",route,"NO_NATIVE_DISPATCH")
        except (Exception,KeyboardInterrupt):
            self._hold(state);return Decision("HOLD","NONE","CURRENTNESS_OR_RACE")
        finally:
            with self._lock:state.busy=False
