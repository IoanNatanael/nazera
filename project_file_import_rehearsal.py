"""Private R1 socketless admission. No real listener or ordinary fallback.

All authorities originate in the cooperating host, not request data. The old
C bridge performs its original protected reads/publication/reconciliation.
"""
from dataclasses import dataclass
from email.message import Message
from html import escape
from pathlib import Path
import base64
import hashlib
import json
import os
import stat
import re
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
        s.phase="HOLD";raise


def _structural(s):
    # No owner callback/SQL while the pairing/STOP/bridge fences are held.
    a=_app()
    if (s is not _STATE or type(s.server) is not Server
            or getattr(s.server,ATTR,None) is not s or a._closing
            or time.monotonic()>=s.owned.plan.expires_at
            or getattr(s.server,"_project_read_only_fixture",None) is not s.owned.read
            or s.phase in ("HOLD","REVOKED")):
        s.phase="HOLD";return False
    try:
        imp._detached(s.slot.directory_approval)
        if imp.tree.hand.isolated_server(s.server) or any(hasattr(s.server,k) for k in imp.tree._MARKERS):
            s.phase="HOLD";return False
    except Exception:s.phase="HOLD";return False
    if s.binding is not None and (getattr(s.server,bridge.ATTR,None) is not s.binding
                                  or s.token!=a._session_token):
        s.phase="HOLD";return False
    if s.binding is None and hasattr(s.server,bridge.ATTR):
        # Only the precise original binding just registered by the one
        # ENROLLING operation can appear in the short return interval.
        b=getattr(s.server,bridge.ATTR,None)
        with bridge._LOCK:
            entry=bridge._BOUND.get(s.server)
            exact=(s.phase=="ENROLLING" and type(b) is bridge.Binding
                   and entry is not None and entry.ref() is b and b.server is s.server
                   and b.owner is s.owner and b.slot is s.slot and b.token==s.token
                   and b.read is s.owned.read)
        if not exact:s.phase="HOLD";return False
    return True


def _advance(s,expected,next_phase):
    with _LOCK:
        a=_app()
        need(s is _STATE and s.phase==expected and getattr(s.server,ATTR,None) is s
             and not a._closing and not a.authority._STOP.is_set()
             and time.monotonic()<s.owned.plan.expires_at)
        s.phase=next_phase


def token_current(value):
    s=_STATE
    return bool(s is not None and _structural(s) and s.phase in
            ("ENROLLING","ENROLLED_FRESH","SERVED") and value==s.token)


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
        need(not s.issued and not s.busy)
        s.issued=True
    code=_app()._issue_pair()
    try:
        need(code is not None and current(s) and port.interactive())
        port.publish(code)
    except BaseException:
        s.phase="HOLD";raise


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
    claimed=False;wire_attempted=False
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
            need(method=="GET" and ((s.phase=="LOCKED" and h.headers.get("X-Studio-Token") is None)
                 or (target==PAGE and s.phase=="ENROLLED_FRESH" and token_current(h.headers.get("X-Studio-Token")))))
        else:
            need(s.phase=="SERVED" and token_current(h.headers.get("X-Studio-Token")))
            route=h.validated_route()
            need(bridge.is_route(route,method=="POST"))
            d=s.slot.directory_approval
            exact=(d.project_id,d.conversation_id,str(d.revision),s.slot.slot_id)
            if (route.parts[2],route.parts[4],route.parts[6],route.parts[7])!=exact:
                wire_attempted=True
                h.respond(404,bridge.MISSING,handoff_wire=True);return
        with _LOCK:
            need(not s.busy);s.busy=True;claimed=True;s.handler=h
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
            a._stop_reply(reader.request,reader.deadline,200,{"token":token})
            return
        if target in (PAGE,CSS,JS) and method=="GET":
            auth=h.headers.get("X-Studio-Token")
            if target==PAGE and s.phase=="ENROLLED_FRESH":
                need(auth==s.token and token_current(auth))
                def enrolled():
                    first=_asset(s,"index.html")
                    original=presentation.render_import_fixture(s.binding)
                    need(original is not None and _asset(s,"index.html")==first)
                    return _assets(s,original).encode("utf-8")
                raw=enrolled();mime="text/html; charset=utf-8"
                expected="ENROLLED_FRESH";fresh=enrolled
                on_success=lambda:_advance(s,"ENROLLED_FRESH","SERVED")
            else:
                need(s.phase=="LOCKED" and auth is None)
                expected="LOCKED"
                if target==PAGE:
                    need(not s.page_sent);raw=locked_page(s);mime="text/html; charset=utf-8"
                    fresh=lambda:locked_page(s);on_success=lambda:setattr(s,"page_sent",True)
                else:
                    flag,name,mime=("css_sent","style.css","text/css; charset=utf-8") if target==CSS else (
                        "js_sent","project_file_import_ui.js","text/javascript; charset=utf-8")
                    need(s.page_sent and not getattr(s,flag))
                    raw=_asset(s,name);fresh=lambda:_asset(s,name);on_success=lambda:setattr(s,flag,True)
            released=False
            def fence():
                nonlocal released
                if released:return False
                released=current(s) and s.phase==expected and fresh()==raw and current(s) and _asset_metadata(s)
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
        if claimed:s.phase="HOLD"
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
        active=s.busy
    # Active core retains the original witnesses/locks until process disposal.
    return {"status":"STOP_REQUESTED","persistence":"UNCONFIRMED",
            "termination":"UNCONFIRMED","active":active}
