"""Private R1 socketless admission. No real listener or ordinary fallback.

All authorities originate in the cooperating host, not request data. The old
C bridge performs its original protected reads/publication/reconciliation.
"""
from dataclasses import dataclass, field
from email.message import Message
from html import escape
from pathlib import Path
import base64
import hashlib
import json
import os
import stat
import re
import secrets
import sys
import threading
import time

import project_file_import_rehearsal_fixture as fixture
import project_file_import_http as bridge
import project_file_import_presentation as presentation
import project_file_import_fixture as imp

ATTR="_operator_import_rehearsal"
ORIGIN="http://127.0.0.1:8773"
PAGE="/rehearsal/import"
CSS=PAGE+"/style.css"
JS=PAGE+"/controller.js"
PAIR=PAGE+"/pair"
CSP=("default-src 'none'; script-src 'self'; style-src 'self'; connect-src 'self'; "
     "img-src 'none'; font-src 'none'; object-src 'none'; base-uri 'none'; "
     "form-action 'none'; frame-src 'none'; frame-ancestors 'none'; worker-src 'none'")
_LOCK=threading.Lock()
_STATE=None
need=fixture.need


class Server:
    """Exact socketless R1 server identity; no socket allocation."""
    pass


@dataclass
class State:
    owned: fixture.Owned
    server: Server
    owner: object=None
    slot: object=None
    binding: object=None
    phase: str="LOCKED"
    busy: bool=False
    issued: bool=False
    page_sent: bool=False
    css_sent: bool=False
    js_sent: bool=False
    token: str|None=None
    handler: object=None
    route: object=None
    headers: tuple|None=None
    # Fixed LOCKED resource lanes only; never authority for pair or C.
    locked_claims: set=field(default_factory=set,repr=False)
    locked_active: dict=field(default_factory=dict,repr=False)
    page_finished: threading.Event=field(default_factory=threading.Event,repr=False)
    pair_reply_attempted: bool=False
    pair_released: bool=False


@dataclass(frozen=True)
class _LockedTicket:
    target: str
    handler: object=field(repr=False)
    deadline: float
    headers: tuple=field(repr=False)


def _app():
    return sys.modules["app"]


def register(owned):
    global _STATE
    need(_app()._REHEARSAL and owned.current())
    server=Server()
    s=State(owned,server)
    with _LOCK:
        need(_STATE is None)
        _STATE=s;setattr(server,ATTR,s)
    try:
        s.owner,s.slot=fixture.prepare_slot(owned,server)
        return s
    except BaseException:
        _hold(s);raise


def _hold_locked(s):
    if s.phase!="REVOKED":s.phase="HOLD"
    s.page_finished.set()


def _hold(s):
    # All sticky terminal transitions use the same short lock as advance.
    # No owner, I/O or callbacks under it; wake dependent asset waiters.
    with _LOCK:_hold_locked(s)


def _structural_locked(s):
    # Caller holds _LOCK; field checks only, no owner or original registry.
    a=_app()
    return (s is _STATE and type(s.server) is Server
            and getattr(s.server,ATTR,None) is s and not a._closing
            and not a.authority._STOP.is_set()
            and not (s.phase=="LOCKED" and (a._session_token is not None
                                           or s.token is not None or s.binding is not None))
            and time.monotonic()<s.owned.plan.expires_at
            and getattr(s.server,"_project_read_only_fixture",None) is s.owned.read
            and s.phase not in ("HOLD","REVOKED"))


def _structural(s):
    # Snapshot phase and token together: a legitimate concurrent enrollment
    # cannot be mistaken for an unexpected token in a stale LOCKED snapshot.
    with _LOCK:
        if not _structural_locked(s):_hold_locked(s);return False
    try:
        imp._detached(s.slot.directory_approval)
        if imp.tree.hand.isolated_server(s.server) or any(hasattr(s.server,k) for k in imp.tree._MARKERS):
            _hold(s);return False
    except Exception:_hold(s);return False
    with _LOCK:
        if not _structural_locked(s):_hold_locked(s);return False
        if s.binding is not None:
            exact=(getattr(s.server,bridge.ATTR,None) is s.binding
                   and s.token is _app()._session_token)
            if not exact:_hold_locked(s)
            return exact
        if not hasattr(s.server,bridge.ATTR):return True
        b=getattr(s.server,bridge.ATTR,None)
        token=s.token
        if s.phase!="ENROLLING":_hold_locked(s);return False
    # Only the precise original binding just registered by the one ENROLLING
    # operation can appear in the short return interval. Never nest locks.
    with bridge._LOCK:
        entry=bridge._BOUND.get(s.server)
        exact=(type(b) is bridge.Binding and entry is not None and entry.ref() is b
               and b.server is s.server and b.owner is s.owner and b.slot is s.slot
               and b.token is token and b.read is s.owned.read)
    with _LOCK:
        exact=(exact and _structural_locked(s) and getattr(s.server,bridge.ATTR,None) is b
               and s.token is token and token is _app()._session_token
               and ((s.binding is None and s.phase=="ENROLLING") or
                    (s.binding is b and s.phase in ("ENROLLING","ENROLLED_FRESH","SERVED"))))
        if not exact:_hold_locked(s)
        return exact


def _advance(s,expected,next_phase):
    with _LOCK:
        a=_app()
        need(s is _STATE and s.phase==expected and getattr(s.server,ATTR,None) is s
             and not a._closing and not a.authority._STOP.is_set()
             and time.monotonic()<s.owned.plan.expires_at)
        s.phase=next_phase


def _bearer(value):
    return type(value) is str and len(value)==43 and value.isascii()


def token_current(value):
    s=_STATE
    return bool(s is not None and _bearer(value) and _bearer(s.token)
            and _structural(s) and s.phase in ("ENROLLING","ENROLLED_FRESH","SERVED")
            and secrets.compare_digest(value,s.token))


_LOCKED_FLAGS={PAGE:"page_sent",CSS:"css_sent",JS:"js_sent"}


def _ready_locked(s):
    # Caller holds _LOCK. Only the three exact resource claims can finish.
    return (set(s.locked_claims)==set(_LOCKED_FLAGS) and not s.locked_active
            and s.page_sent and s.css_sent and s.js_sent)


def _locked_claim(s,target,h,deadline):
    with _LOCK:
        need(s is _STATE and s.phase=="LOCKED" and not s.busy
             and target in _LOCKED_FLAGS and target not in s.locked_claims
             and (target==PAGE or PAGE in s.locked_claims)
             and getattr(s.server,ATTR,None) is s
             and not _app().authority._STOP.is_set() and time.monotonic()<deadline)
        t=_LockedTicket(target,h,deadline,tuple(h.headers.items()))
        s.locked_claims.add(target);s.locked_active[target]=t
        return t


def _locked_current(s,t):
    # Metadata/ticket only, no owner callback under registry lock.
    if not _structural(s):return False
    with _LOCK:
        return (s is _STATE and s.phase=="LOCKED" and not s.busy
                and t.target in s.locked_claims and s.locked_active.get(t.target) is t
                and getattr(s.server,ATTR,None) is s and t.handler.server is s.server
                and type(t.handler) is _app().Handler and t.handler.command=="GET"
                and t.handler.path==t.target and tuple(t.handler.headers.items())==t.headers
                and not _app().authority._STOP.is_set()
                and time.monotonic()<min(t.deadline,s.owned.plan.expires_at)
                and (t.target==PAGE or s.page_sent))


def _locked_wait(s,t):
    # Both assets may arrive after page headers but before the page's actual
    # response/checked release returns. One bounded wait, never under _LOCK.
    if t.target!=PAGE:
        need(s.page_finished.wait(_app()._remaining(t.deadline)))
    need(_locked_current(s,t))


def _locked_finish(s,t):
    # Called only after the actual response returned and its release succeeded.
    need(current(s) and _asset_metadata(s) and _locked_current(s,t))
    with _LOCK:
        need(s.phase=="LOCKED" and getattr(s.server,ATTR,None) is s
             and s.locked_active.get(t.target) is t and not _app().authority._STOP.is_set()
             and not _app()._closing and time.monotonic()<min(t.deadline,s.owned.plan.expires_at))
        setattr(s,_LOCKED_FLAGS[t.target],True)
        del s.locked_active[t.target]
        if t.target==PAGE:s.page_finished.set()


def _locked_fail(s,t):
    with _LOCK:
        if s.locked_active.get(t.target) is t:
            del s.locked_active[t.target]
        if s.phase!="REVOKED":s.phase="HOLD"
        s.page_finished.set()


def _pair_prewrite(s,h,token,deadline,seen):
    # Same exact enrolled binding and independent metadata/owner observations
    # as the renderer, no selected DB transaction, content or mutation.
    need(current(s) and token_current(token) and s.phase=="ENROLLED_FRESH"
         and s.handler is h and s.busy and s.binding is not None
         and bridge._registered(s.server)[0] is s.binding)
    presentation._observe(s.binding,seen)
    need(current(s) and _asset_metadata(s) and token_current(token))
    with _LOCK:
        need(s is _STATE and s.phase=="ENROLLED_FRESH" and s.handler is h
             and s.busy and s.pair_reply_attempted and not s.pair_released
             and h.server is s.server and type(h) is _app().Handler
             and h.command=="POST" and h.path==PAIR and tuple(h.headers.items())==s.headers
             and _ready_locked(s) and getattr(s.server,ATTR,None) is s
             and getattr(s.server,bridge.ATTR,None) is s.binding
             and s.token is _app()._session_token and not _app().authority._STOP.is_set()
             and not _app()._closing and time.monotonic()<min(deadline,s.owned.plan.expires_at))


def _pair_reply(s,h,reader,token):
    # Dedicated success wire only; old app._stop_reply and STOP untouched.
    # Spend before callbacks, retain on every failure, no retry after possible
    # write. Serialization/timeouts precede the very last independent fence.
    with _LOCK:
        need(s.phase=="ENROLLED_FRESH" and s.handler is h and s.busy
             and _ready_locked(s) and not s.pair_reply_attempted)
        s.pair_reply_attempted=True
    need(reader.request is h.request and _bearer(token) and token_current(token))
    raw=json.dumps({"token":token},ensure_ascii=True,separators=(",",":")).encode("ascii")
    header=(f"HTTP/1.1 200 OK\r\nConnection: close\r\n"
            f"Content-Length: {len(raw)}\r\nContent-Type: application/json; charset=utf-8\r\n"
            "Cache-Control: no-store\r\nX-Content-Type-Options: nosniff\r\n"
            "Referrer-Policy: no-referrer\r\nContent-Security-Policy: "+_app().PAGE_CSP+"\r\n\r\n").encode("ascii")
    seen=[]
    _pair_prewrite(s,h,token,reader.deadline,seen)
    reader.request.settimeout(_app()._remaining(reader.deadline))
    _pair_prewrite(s,h,token,reader.deadline,seen)
    # No lock held across first wire. Last observed check, not physical atomicity.
    reader.request.sendall(header+raw)
    need(_structural(s))
    with _LOCK:
        need(s.phase=="ENROLLED_FRESH" and s.handler is h
             and getattr(s.server,ATTR,None) is s and s.token is _app()._session_token
             and not _app().authority._STOP.is_set() and not _app()._closing
             and time.monotonic()<min(reader.deadline,s.owned.plan.expires_at))
        s.pair_released=True


def c_request_current(handler,route,write):
    s=_STATE
    return (s is not None and _structural(s) and s.phase=="SERVED" and s.busy
            and s.handler is handler and s.route is route
            and handler.server is s.server and type(handler) is _app().Handler
            and tuple(handler.headers.items())==s.headers and bridge.is_route(route,write)
            and token_current(_app()._header_token(handler.headers)))


def current(s):
    return (_structural(s) and s.owned.current() and not _app().authority._STOP.is_set())


def issue_challenge(s,port):
    """One explicit host console operation, never HTTP nor automatic reissue."""
    need(current(s) and s.phase=="LOCKED" and port.interactive())
    with _LOCK:
        need(not s.issued and not s.busy and s.phase=="LOCKED")
        s.issued=True
    code=_app()._issue_pair()
    try:
        need(code is not None and current(s) and port.interactive())
        port.publish(code)
    except BaseException:
        _hold(s);raise


def _asset(s,name):
    path=fixture._SOURCE/"static"/name
    rel=path.relative_to(fixture._SOURCE).as_posix()
    row=next(x for x in s.owned.plan.manifest if x[0]==rel)
    expected=s.owned.source_identities[rel]
    def fp(st):return (st.st_dev,st.st_ino,st.st_size,st.st_mtime_ns,st.st_ctime_ns,st.st_mode)
    need(fp(path.lstat())==expected)
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    try:
        need(fp(os.fstat(fd))==expected and stat.S_ISREG(os.fstat(fd).st_mode))
        maximum=131072 if name=="index.html" else 262144
        raw=bytearray()
        while len(raw)<=maximum:
            chunk=os.read(fd,min(65536,maximum+1-len(raw)))
            if not chunk:break
            raw.extend(chunk)
        raw=bytes(raw)
        need(fp(os.fstat(fd))==expected and fp(path.lstat())==expected)
    finally:os.close(fd)
    need(len(raw)<=(131072 if name=="index.html" else 262144) and fixture.sha(raw)==row[2])
    return raw


def _asset_metadata(s):
    for name in ("index.html","style.css","project_file_import_ui.js"):
        rel="static/"+name;path=fixture._SOURCE/rel;st=path.lstat()
        need((st.st_dev,st.st_ino,st.st_size,st.st_mtime_ns,st.st_ctime_ns,st.st_mode)
             ==s.owned.source_identities[rel])
    return _structural(s)


def _assets(s,page):
    css=_asset(s,"style.css");js=_asset(s,"project_file_import_ui.js")
    def sri(raw):return "sha256-"+base64.b64encode(hashlib.sha256(raw).digest()).decode("ascii")
    need(page.count('href="/style.css"')==1 and page.count('src="/project_file_import_ui.js"')==1)
    return page.replace('href="/style.css"',f'href="{CSS}" integrity="{sri(css)}"').replace(
        'src="/project_file_import_ui.js"',f'src="{JS}" integrity="{sri(js)}"')


def locked_page(s):
    page=_asset(s,"index.html").decode("utf-8")
    shell=presentation._Shell(page);shell.feed(page);shell.close();page=shell.result()
    # Same original isolated shell, but no selected marker and no active panel.
    page=page.replace('<aside>','<aside hidden inert>',1).replace('<main>','<main hidden inert>',1)
    need('<aside hidden inert>' in page and '<main hidden inert>' in page)
    page=page.replace('<section id="pairing-panel" aria-label="Asociere operator" hidden inert data-import-isolated-hidden="1">',
                      '<section id="pairing-panel" aria-label="Asociere operator">',1)
    page=page.replace("După reload, închiderea browserului sau restart, cere un cod nou.",
                      "O singură asociere. Nu reîncărca și nu relua după pierderea sesiunii.")
    a=_app()
    for key,value in {"PROJECT_NAME":a.PROJECT_NAME,"PROJECT_MARK":a.PROJECT_NAME[0],
                      "AGENT_NAME":a.AGENT_NAME,"APP_VERSION":a.VERSION,
                      "SLOGAN":a.SLOGAN,"ORIGIN_SLOGAN":a.ORIGIN_SLOGAN}.items():
        page=page.replace(f"__{key}__",escape(value))
    need("data-project-file-import-fixture" not in page and "data-project-file-import-route" not in page)
    return _assets(s,page).encode("utf-8")


@dataclass(frozen=True)
class PrivateRoute:
    private: bool=True


def _parse(reader,prefix,h):
    line=reader.line(4096,prefix)
    match=re.fullmatch(rb"(GET|POST) (/[^ \r\n]*) HTTP/1\.1\r\n",line)
    need(match is not None)
    method,target=(x.decode("ascii") for x in match.groups())
    need(not any(x in target for x in ("?","%","\\","#","//")))
    headers=Message();seen=set();total=0
    while True:
        raw=reader.line(8192-total);total+=len(raw)
        if raw==b"\r\n":break
        name,sep,value=raw[:-2].partition(b":")
        need(sep and re.fullmatch(rb"[!#$%&'*+.^_`|~0-9A-Za-z-]+",name)
             and all(32<=c<=126 for c in value))
        key=name.decode("ascii").lower()
        need(key not in seen)
        seen.add(key);headers[key]=value.decode("ascii").strip(" ")
    need(h.client_address[0]=="127.0.0.1" and headers.get("Host")=="127.0.0.1:8773"
         and headers.get("Origin") in (None,ORIGIN)
         and not seen.intersection({"cookie","authorization","proxy-authorization","forwarded",
             "x-forwarded-for","x-forwarded-host","x-forwarded-proto","transfer-encoding","content-encoding","expect"}))
    site=headers.get("Sec-Fetch-Site");mode=headers.get("Sec-Fetch-Mode");dest=headers.get("Sec-Fetch-Dest")
    if target==PAGE and headers.get("X-Studio-Token") is None:
        need(site in ("none","same-origin") and mode=="navigate" and dest=="document")
    elif target in (CSS,JS):
        need(site=="same-origin" and mode in ("no-cors","cors") and dest==("style" if target==CSS else "script"))
    else:
        need(site=="same-origin" and mode in ("cors","same-origin") and dest=="empty")
    if method=="GET":need(headers.get("Content-Length") in (None,"0") and headers.get("Content-Type") is None)
    else:need(headers.get("Origin")==ORIGIN and headers.get("Content-Type")=="application/json"
             and headers.get("Content-Length") in ("33","16"))
    h.command=method;h.path=target;h.requestline=line[:-2].decode("ascii");h.request_version="HTTP/1.1"
    h.headers=headers;h.route=PrivateRoute()
    return method,target


def handle(h):
    a=_app()
    h.close_connection=True
    reader=a._StopReader(h.request,h.rfile.read,time.monotonic()+a.STOP_SECONDS)
    s=_STATE
    claimed=False;wire_attempted=False;locked_ticket=None;locked_offer=False
    try:
        prefix=reader.prefix(ordinary=True)
        if prefix==a.STOP_PREFIX:
            # Same actual latch-first parser; no owner or database call.
            if h.client_address[0]=="127.0.0.1":a._stop_exchange(reader,prefix)
            return
        need(s is not None and h.server is s.server and _structural(s))
        method,target=_parse(reader,prefix,h)
        # Exact route, phase and header identity before any owner, anchor,
        # protected read or asset acquisition. Wrong scope has no effect.
        if target==PAIR:
            need(method=="POST" and s.phase=="LOCKED" and s.issued
                 and s.page_sent and s.css_sent and s.js_sent
                 and h.headers.get("X-Studio-Token") is None
                 and h.headers["Content-Length"]=="33")
        elif target in (PAGE,CSS,JS):
            locked_offer=(s.phase=="LOCKED" and h.headers.get("X-Studio-Token") is None)
            need(method=="GET" and (locked_offer
                 or (target==PAGE and s.phase=="ENROLLED_FRESH" and s.pair_released
                     and token_current(h.headers.get("X-Studio-Token")))))
        else:
            need(s.phase=="SERVED" and token_current(h.headers.get("X-Studio-Token")))
            route=h.validated_route()
            need(bridge.is_route(route,method=="POST"))
            d=s.slot.directory_approval
            exact=(d.project_id,d.conversation_id,str(d.revision),s.slot.slot_id)
            if (route.parts[2],route.parts[4],route.parts[6],route.parts[7])!=exact:
                wire_attempted=True
                h.respond(404,bridge.MISSING,handoff_wire=True);return
        if locked_offer:
            locked_ticket=_locked_claim(s,target,h,reader.deadline)
            _locked_wait(s,locked_ticket)
        else:
            with _LOCK:
                need(not s.busy and not s.locked_active)
                if target==PAIR:need(s.phase=="LOCKED" and _ready_locked(s))
                elif target in _LOCKED_FLAGS:need(target==PAGE and s.phase=="ENROLLED_FRESH" and s.pair_released)
                else:need(s.phase=="SERVED")
                s.busy=True;claimed=True;s.handler=h
                if target==PAIR:s.headers=tuple(h.headers.items())
        need(current(s))
        if target==PAIR and method=="POST":
            need(s.phase=="LOCKED" and s.issued and s.page_sent and s.css_sent and s.js_sent
                 and h.headers.get("X-Studio-Token") is None and h.headers["Content-Length"]=="33")
            raw=reader.body(33);m=re.fullmatch(rb'\{"code":"([A-Za-z0-9_-]{22})"\}',raw)
            need(m is not None)
            _advance(s,"LOCKED","REDEEMING")
            token=a._consume_pair(m[1].decode("ascii"),reader.deadline)
            if token is None:
                _advance(s,"REDEEMING","LOCKED" if a._pair_pending is not None else "HOLD")
                wire_attempted=True
                a._stop_reply(reader.request,reader.deadline,403,{"error":"Pairing rejected"});return
            s.token=token;_advance(s,"REDEEMING","ENROLLING")
            s.binding=bridge._bind_fixture(s.server,token,s.owner,s.slot)
            need(current(s) and bridge._registered(s.server)[0] is s.binding)
            _advance(s,"ENROLLING","ENROLLED_FRESH")
            wire_attempted=True
            _pair_reply(s,h,reader,token)
            return
        if target in (PAGE,CSS,JS) and method=="GET":
            auth=h.headers.get("X-Studio-Token")
            if target==PAGE and s.phase=="ENROLLED_FRESH":
                need(s.pair_released and token_current(auth))
                def enrolled():
                    first=_asset(s,"index.html")
                    original=presentation.render_import_fixture(s.binding)
                    need(original is not None and _asset(s,"index.html")==first)
                    return _assets(s,original).encode("utf-8")
                raw=enrolled();mime="text/html; charset=utf-8"
                expected="ENROLLED_FRESH";fresh=enrolled
                on_success=lambda:_advance(s,"ENROLLED_FRESH","SERVED")
            else:
                need(s.phase=="LOCKED" and auth is None and _locked_current(s,locked_ticket))
                expected="LOCKED";on_success=lambda:_locked_finish(s,locked_ticket)
                if target==PAGE:
                    raw=locked_page(s);mime="text/html; charset=utf-8"
                    fresh=lambda:locked_page(s)
                else:
                    name,mime=("style.css","text/css; charset=utf-8") if target==CSS else (
                        "project_file_import_ui.js","text/javascript; charset=utf-8")
                    raw=_asset(s,name);fresh=lambda:_asset(s,name)
            released=False
            def fence():
                nonlocal released
                if released:return False
                released=(time.monotonic()<reader.deadline and current(s) and s.phase==expected
                          and (locked_ticket is None or _locked_current(s,locked_ticket))
                          and fresh()==raw and current(s) and _asset_metadata(s)
                          and (locked_ticket is None or _locked_current(s,locked_ticket))
                          and time.monotonic()<reader.deadline)
                return released
            wire_attempted=True
            h.respond(200,raw,mime,extra={"Connection":"close"},csp=CSP,draft_fence=fence,handoff_wire=True)
            need(released);on_success()
            return
        need(s.phase=="SERVED" and token_current(h.headers.get("X-Studio-Token")))
        route=h.validated_route()
        need(bridge.is_route(route,method=="POST"))
        s.route=route;s.headers=tuple(h.headers.items())
        wire_attempted=True
        h._file_import_request(route,write=method=="POST")
    except Exception:
        # Never a second wire after a possible effect or partial response.
        if locked_ticket is not None:_locked_fail(s,locked_ticket)
        if claimed:_hold(s)
        if not wire_attempted:
            try:a._stop_reply(reader.request,reader.deadline,403,{"error":"HOLD_DENIED"})
            except Exception:pass
        return
    finally:
        if claimed:
            with _LOCK:s.busy=False;s.handler=None;s.route=None;s.headers=None


def shutdown(s):
    """Latch first and revoke, never run the ordinary engine watcher.

    Retain the disposable fixture and any uncertain publication. No deletion,
    reset, repair or restart claim. No physical listener exists in R1.
    """
    a=_app()
    need(s is _STATE)
    result=a.authority.request_emergency_stop()
    with a._pair_lock:
        a._pair_pending=None
        with a._stop_admission:
            a._session_token=None
            a._closing=True
    with _LOCK:
        s.phase="REVOKED"
        active=s.busy or bool(s.locked_active)
        s.page_finished.set()
    # Active core retains the original witnesses/locks until process disposal.
    return {"status":"STOP_REQUESTED","persistence":"UNCONFIRMED",
            "termination":"UNCONFIRMED","active":active}
