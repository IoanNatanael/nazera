"""NZ442: explicit, disposable, socketless fixture demonstration.

Run only as an offline checker in a fresh POSIX Python process. No caller path,
model, listener, launcher, real pairing or native/physical authority. Uses
existing independently pinned synthetic owner and actual NZ433 Handler/store.
Only unrelated dashboard modules and the credential-based export boundary
are replaced by a closed synthetic harness, as in the accepted NZ433 tests.
"""
from contextlib import contextmanager, closing, ExitStack
from dataclasses import dataclass, asdict
import hashlib
from io import BytesIO
import importlib
import json
import os
from pathlib import Path
import stat
import sys
import tempfile
import threading
from types import ModuleType
from unittest.mock import Mock, patch

# Exact checkout's already accepted fixture helpers. No discovery, install,
# environment-selected module path or real profile.
_ROOT=Path(__file__).resolve().parents[1]
if __name__=="__main__":
    sys.path[:0]=[str(_ROOT),str(_ROOT/"tests")]

import execution_authority as authority
import profile_guard
import project_read_only_http as read_http
from project_native_transaction_owner import ProtectedFixtureStore, _CLASSIC
from project_scope import ScopeError
import security_control as sc
import security_state as host
import storage_paths
import stop_signal
from test_project_metadata_bounds import BoundedFixture, oracle
from test_project_metadata_integrity import Roots, reference_v1
from test_stop_admission import FakeSocket, FakeClock

_NAMES=("Proiect Atlas · Demo","Proiect Lumen · Demo")
_CHAT="Jurnal de lucru"
_EMPTY="Conversație goală"
_ROOT_KEYS=("demo-atlas","demo-lumen")
_MESSAGES=(("Atlas: am verificat lista sintetică.","Atlas: următorul pas este revizuirea offline."),
           ("Lumen: am notat ideile pentru exemplu.","Lumen: istoricul rămâne separat."))
_TOKEN="synthetic-stop-token"  # fixed, never a real pairing credential
_MISSING="0"*32
_BASE="/api/projects"


class DemoHold(RuntimeError):
    def __init__(self):super().__init__("HOLD_PROJECT_FIXTURE_DEMO")


def _need(condition):
    if not condition:raise DemoHold()


def _sha(data):
    return hashlib.sha256(data).hexdigest()


def _json(obj):
    return json.dumps(obj,ensure_ascii=False).encode("utf-8")


class _FixedRoots(Roots):
    """Accepted Roots verifier, restricted to three synthetic selection IDs.
    These are labels, never filesystem paths or a native root proof."""
    def verify(self,key):
        if type(key) is not str or key not in (*_ROOT_KEYS,"excluded"):raise ScopeError("HOLD_DENIED")
        return super().verify(key)


@dataclass(frozen=True,slots=True)
class _FixtureData:
    p:str
    q:str
    c:str
    d:str
    empty:str

    def projects(self):
        return sorted([{"id":self.p,"name":_NAMES[0],"root_status":"VERIFIED"},
                       {"id":self.q,"name":_NAMES[1],"root_status":"VERIFIED"}],key=lambda x:x["id"])

    def conversation(self,key):
        if key=="atlas":return {"id":self.c,"project_id":self.p,"name":_CHAT,"revision":2}
        if key=="lumen":return {"id":self.d,"project_id":self.q,"name":_CHAT,"revision":2}
        if key=="empty":return {"id":self.empty,"project_id":self.p,"name":_EMPTY,"revision":0}
        raise DemoHold()

    def detail(self,key):
        texts=_MESSAGES[0] if key=="atlas" else _MESSAGES[1] if key=="lumen" else ()
        return {"conversation":self.conversation(key),
                "messages":[{"seq":i,"text":v} for i,v in enumerate(texts,1)]}

    def routes(self):
        p,q,c,d,e=self.p,self.q,self.c,self.d,self.empty
        project={v["id"]:v for v in self.projects()}
        return {
            "projects":(_BASE,{"projects":self.projects()}),
            "atlas_project":(_BASE+"/"+p,{"project":project[p]}),
            "lumen_project":(_BASE+"/"+q,{"project":project[q]}),
            "atlas_conversations":(_BASE+"/"+p+"/conversations",{"conversations":sorted(
                [self.conversation("atlas"),self.conversation("empty")],key=lambda x:x["id"])}),
            "lumen_conversations":(_BASE+"/"+q+"/conversations",{"conversations":[self.conversation("lumen")]}),
            "atlas":(_BASE+"/"+p+"/conversations/"+c,self.detail("atlas")),
            "lumen":(_BASE+"/"+q+"/conversations/"+d,self.detail("lumen")),
            "empty":(_BASE+"/"+p+"/conversations/"+e,self.detail("empty")),
            "cross_atlas":(_BASE+"/"+p+"/conversations/"+d,{"error":"NOT_FOUND"}),
            "cross_lumen":(_BASE+"/"+q+"/conversations/"+c,{"error":"NOT_FOUND"}),
            "unknown_chat":(_BASE+"/"+p+"/conversations/"+_MISSING,{"error":"NOT_FOUND"}),
            "unknown_project":(_BASE+"/"+_MISSING,{"error":"NOT_FOUND"}),
        }


@dataclass(frozen=True,slots=True)
class _Snapshot:
    ledger_sha256:str
    metadata_sha256:str
    anchor_sha256:str
    db_sha256:str
    canonical_bytes:int
    text_bytes:int
    counts:tuple[int,int,int]
    stopped:bool


def _snapshot(f,data=None):
    f.pin.check(f.path)
    with host.read_transaction(f.path,fixture=f.pin) as db:
        pair=db._before
        _need(type(pair) is host.SnapshotPair and db.execute("PRAGMA query_only").fetchone()==(1,)
              and db.execute("PRAGMA foreign_key_check").fetchone() is None)
        size,text,counts,meta=oracle(db)
        _need(meta==pair.metadata_sha256 and reference_v1(db,host.TABLES)==pair.ledger_sha256
              and 0<size<=4812154 and 0<=text<=4194304
              and counts[0]<=32 and counts[1]<=16 and counts[2]<=4096
              and all(db.execute("SELECT COUNT(*) FROM "+t).fetchone()==(0,)
                      for t in ("missions","grants","executions","execution_activity")))
        stopped=db.execute("SELECT stopped FROM control").fetchone()
        _need(stopped in ((0,),(1,)))
        raw=f.marker.read_bytes()
        _need(raw==json.dumps({"schema":2,**asdict(pair)},sort_keys=True).encode("ascii"))
        if data is not None:
            _need(counts==(2,3,4) and text==sum(len(v.encode("utf-8")) for group in _MESSAGES for v in group))
            _need(db.execute("SELECT id,name FROM projects ORDER BY id").fetchall()==
                  sorted([(data.p,_NAMES[0]),(data.q,_NAMES[1])]))
            _need(db.execute("SELECT id,project_id,name,revision,draft FROM conversations ORDER BY id").fetchall()==
                  sorted([(data.c,data.p,_CHAT,2,""),(data.d,data.q,_CHAT,2,""),(data.empty,data.p,_EMPTY,0,"")]))
            _need(db.execute("SELECT project_id,conversation_id,seq,text FROM conversation_messages ORDER BY project_id,conversation_id,seq").fetchall()==
                  sorted([(p,c,i,v) for p,c,group in ((data.p,data.c,_MESSAGES[0]),(data.q,data.d,_MESSAGES[1])) for i,v in enumerate(group,1)]))
    f.pin.check(f.path)
    _need(f.marker.read_bytes()==raw and f.path.stat().st_size<=1024*1024)
    return _Snapshot(pair.ledger_sha256,pair.metadata_sha256,_sha(raw),_sha(f.path.read_bytes()),size,text,counts,bool(stopped[0]))


def _enable(f):
    # Pre-enable mode1 cannot use the bounded external reader; use the exact
    # already-owned checked enable reservation, compare the independent old
    # catalog/ledger/anchor, and roll it back before single real enable.
    raw=f.marker.read_bytes()
    with closing(host.connect(f.path,must_exist=True,timeout=.1,fixture=f.pin,component="enable")) as db:
        db.execute("PRAGMA foreign_keys=ON");db.execute("BEGIN IMMEDIATE")
        host._catalog(db,_CLASSIC)
        _need(db._before==f.ledger==reference_v1(db,host.TABLES)
              and db._anchor_before==raw and db.execute("SELECT stopped FROM control").fetchone()==(0,))
        _need(raw==json.dumps({"schema":1,"sha256":f.ledger},sort_keys=True).encode("ascii"))
        db.rollback();_need(not db.in_transaction and not db._checked and db._before is None)
    _need(f.marker.read_bytes()==raw and f.pin.mode==1 and not f.owner.spent)
    f.enable()  # exact existing independent one-shot approval and owner
    _need(f.pin.mode==2 and f.pin.metadata_policy==host.PROJECT_METADATA_BOUNDS_V1
          and f.pin._enable_spent and f.owner.spent and f.owner.calls==1 and not f.pin._failed)
    empty=_snapshot(f)
    _need(empty.counts==(0,0,0) and empty.text_bytes==0 and empty.ledger_sha256==f.ledger and not empty.stopped)
    return empty


def _seed(f,roots):
    store=ProtectedFixtureStore(f.pin,roots,(roots.verify("excluded"),))
    p=store.create_project(_NAMES[0],_ROOT_KEYS[0]).id
    q=store.create_project(_NAMES[1],_ROOT_KEYS[1]).id
    c=store.create_conversation(p,_CHAT).id
    d=store.create_conversation(q,_CHAT).id
    empty=store.create_conversation(p,_EMPTY).id
    for pid,cid,texts in ((p,c,_MESSAGES[0]),(q,d,_MESSAGES[1])):
        for rev,text in enumerate(texts):store.append_message(pid,cid,rev,text)
    ids=(p,q,c,d,empty)
    _need(len(set(ids))==5 and _MISSING not in ids and all(type(x) is str and len(x)==32 and all(ch in "0123456789abcdef" for ch in x) for x in ids))
    data=_FixtureData(*ids)
    seeded=_snapshot(f,data)
    _need(seeded.ledger_sha256==f.ledger and not seeded.stopped)
    return store,data,seeded


def _stop_status():
    return {"state":"STOP_REQUESTED","stopped":True,"persisted":True,
            "persistence":"PERSISTENCE_RECORDED","pending":0,"cleanup":"UNCONFIRMED",
            "marker_requested":True,"cleanup_errors":0,
            "note":"Remote in-flight effects may be uncertain; no automatic replay.","available":True}


class _Session:
    """Private offline harness only. All request labels resolve to fixed routes;
    no arbitrary wire input or public launcher/path selection."""
    def __init__(self,f,store,data,app,server,clock,roots,guard,phase):
        self.f=f;self.store=store;self.data=data;self.app=app;self.server=server
        self.clock=clock;self.roots=roots;self.guard=guard;self.phase=phase
        self.closed=False;self.stop_attempted=False

    def _response(self,label,*,auth="valid"):
        _need(not self.closed and auth in ("valid","missing","wrong"))
        if label=="stop":
            _need(self.phase["stop"] and not self.stop_attempted)
            self.stop_attempted=True
            method=b"POST";path=b"/api/security/emergency-stop"
            extra=b"Content-Type: application/json\r\nContent-Length: 2\r\n";body=b"{}"
        elif label=="status":
            _need(self.phase["stop"])
            method=b"GET";path=b"/api/security/status";extra=body=b""
        else:
            _need(label in self.data.routes())
            method=b"GET";path=self.data.routes()[label][0].encode("ascii");extra=body=b""
        token={"valid":_TOKEN,"missing":None,"wrong":"wrong-synthetic-token"}[auth]
        wire=method+b" "+path+b" HTTP/1.1\r\nHost: localhost:8773\r\n"
        if token is not None:wire+=b"X-Studio-Token: "+token.encode("ascii")+b"\r\n"
        wire+=extra+b"\r\n"+body
        h=self.app.Handler.__new__(self.app.Handler)
        h.request=FakeSocket(wire,self.clock);h.rfile=h.request.input;h.wfile=BytesIO()
        h.server=self.server;h.client_address=("127.0.0.1",1);h.close_connection=True
        h.handle_one_request()
        raw=b"".join(h.request.sent)+h.wfile.getvalue()
        head,body=raw.split(b"\r\n\r\n",1)
        status=int(head.split(b" ",2)[1])
        lines=head.split(b"\r\n")[1:]
        required=(b"Cache-Control: no-store",b"Content-Security-Policy: "+self.app.PAGE_CSP.encode(),
                  b"X-Content-Type-Options: nosniff",b"Referrer-Policy: no-referrer",
                  b"Content-Length: "+str(len(body)).encode(),b"Content-Type: application/json; charset=utf-8")
        _need(len(body)<=262144 and all(lines.count(line)==1 for line in required)
              and sum(line.lower().startswith(b"content-length:") for line in lines)==1
              and _TOKEN.encode() not in body)
        return status,json.loads(body)

    def verify_off(self):
        _need(not hasattr(self.server,"_project_read_only_fixture"))
        with patch.object(host,"read_transaction",side_effect=AssertionError("unexpected project read")) as read:
            _need(self._response("projects")== (403,{"error":"HOLD_DENIED"}))
            _need(self._response("projects",auth="wrong")== (403,{"error":"Token invalid"}))
            read.assert_not_called()

    def bind(self):
        _need(not hasattr(self.server,"_project_read_only_fixture"))
        self.server._project_read_only_fixture=read_http._bind_fixture(self.store)

    def verify_reads(self):
        before=_snapshot(self.f,self.data)
        with patch.object(host,"connect",side_effect=AssertionError("unexpected writable connect")) as write, \
             patch.object(host,"write_anchor",side_effect=AssertionError("unexpected anchor write")) as anchor, \
             patch.object(ProtectedFixtureStore,"_view",side_effect=AssertionError("draft materialized")) as draft:
            for label,(_,expected) in self.data.routes().items():
                if label.startswith("cross_") or label.startswith("unknown_"):continue
                _need(self._response(label)==(200,expected))
            with patch.object(ProtectedFixtureStore,"_messages",side_effect=AssertionError("foreign content lookup")) as content:
                for label in ("cross_atlas","cross_lumen","unknown_chat","unknown_project"):
                    _need(self._response(label)==(404,{"error":"NOT_FOUND"}))
                content.assert_not_called()
            write.assert_not_called();anchor.assert_not_called();draft.assert_not_called()
        _need(_snapshot(self.f,self.data)==before)

    def verify_root_hold(self):
        # Synthetic root observation loss, not an OS filesystem probe.
        before=_snapshot(self.f,self.data);real=self.roots.recheck
        def missing(proof):
            return "MISSING" if proof.canonical_key==_ROOT_KEYS[0] else real(proof)
        with patch.object(self.roots,"recheck",missing), \
             patch.object(ProtectedFixtureStore,"_messages",side_effect=AssertionError("root HOLD content")) as content:
            _need(self._response("atlas")== (409,{"error":"HOLD_MISSING"}))
            _need(self._response("cross_atlas")== (404,{"error":"NOT_FOUND"}))
            content.assert_not_called()
        _need(_snapshot(self.f,self.data)==before)

    def verify_stop(self):
        before=_snapshot(self.f,self.data);self.phase["stop"]=True
        _need(not self.f.latch.is_set() and not before.stopped and not stop_signal.requested(self.f.workspace))
        ack={"state":"STOP_REQUESTED","stopped":True,"persisted":False,
             "persistence":"PERSISTENCE_UNCONFIRMED","pending":None,"cleanup":"UNCONFIRMED"}
        _need(self._response("stop")== (202,ack))
        _need(self.f.latch.is_set() and self.f.pin.metadata_stop_observed()
              and not stop_signal.requested(self.f.workspace) and _snapshot(self.f,self.data)==before)
        # One explicit invocation of the existing reconciliation worker, not a
        # watchdog or thread. Its fixture-only engine.conn uses this SAME DB.
        result=authority.emergency_stop()
        expected=_stop_status()
        _need(result=={k:v for k,v in expected.items() if k!="available"})
        _need(self._response("status")== (200,expected))
        after=_snapshot(self.f,self.data)
        _need(after.stopped and after.ledger_sha256!=before.ledger_sha256
              and after.metadata_sha256==before.metadata_sha256
              and (self.f.workspace/stop_signal.NAME).read_bytes()==b"STOP\n")
        # Accepted NZ433 is read-only even with STOP latched. No resume.
        _need(self._response("atlas")== (200,self.data.detail("atlas")))
        _need(self._response("lumen")== (200,self.data.detail("lumen")))
        # Actual existing metadata owner rejects even a benign synthetic edit.
        # This is a rollback oracle only, not an HTTP mutation route.
        try:
            self.store.save_draft(self.data.p,self.data.empty,0,"never saved")
        except ScopeError as e:_need(e.code=="HOLD_DENIED")
        else:raise DemoHold()
        _need(_snapshot(self.f,self.data)==after and self.f.latch.is_set())
        return after


@contextmanager
def _handler(f,store,data,roots):
    # Exact socketless harness pattern from NZ135/NZ433; no real server
    # construction, context startup, console or listener. A fixture-only
    # export spy accepts ONLY exact predetermined synthetic bytes.
    _need("app" not in sys.modules and storage_paths._session_paths is None)
    phase={"stop":False}
    expected={_json(v) for _,v in data.routes().values()}
    expected.update(_json({"error":v}) for v in ("HOLD_DENIED","HOLD_MISSING","HOLD_CHANGED","HOLD_UNSUPPORTED","NOT_FOUND","Token invalid","LIMIT"))
    expected.add(_json(_stop_status()))
    def permitted(raw,*,extra):
        return type(raw) is bytes and extra==(_TOKEN,) and raw in expected
    guard=Mock(side_effect=permitted)
    names=("engine","autonomous_engine","engineering_execution","intelligence_lab","external_providers",
           "capacity","tool_ecosystem","specialist_tools","semantic_memory","data_engine","export_guard")
    stubs={name:ModuleType(name) for name in names}
    @contextmanager
    def conn():
        _need(phase["stop"] and f.latch.is_set())
        with closing(host.connect(f.path,must_exist=True,timeout=.1,fixture=f.pin,component="ledger")) as db,db:
            db.execute("PRAGMA foreign_keys=ON");yield db
    def workspace():
        _need(phase["stop"] and f.latch.is_set())
        return f.workspace
    stubs["engine"].conn=conn;stubs["engine"].ACTIVE=set();stubs["autonomous_engine"].ACTIVE=set()
    stubs["export_guard"].register_secret=Mock(side_effect=AssertionError("real pairing forbidden"))
    stubs["export_guard"].permitted=guard
    stubs["export_guard"].diagnostic=lambda _: "synthetic diagnostic"
    with ExitStack() as stack:
        stack.enter_context(patch.dict(sys.modules,stubs))
        for obj,key,value in ((storage_paths,"workspace_data",workspace),(authority,"_STOP",f.latch),
            (authority,"_STOP_FLIGHT",threading.Lock()),(authority,"_STOP_COMPLETE",threading.Event()),
            (authority,"_STOP_RESULT",None),(authority,"_LIVE",{}),(authority,"_OPERATOR_OWNERS",set())):
            stack.enter_context(patch.object(obj,key,value))
        app=importlib.import_module("app")
        app._session_token=_TOKEN
        clock=FakeClock();stack.enter_context(patch.object(app.time,"monotonic",clock))
        server=app.LocalServer.__new__(app.LocalServer)  # intentionally no __init__/bind
        session=_Session(f,store,data,app,server,clock,roots,guard,phase)
        try:yield session
        finally:
            session.closed=True;app._session_token=None;app._pair_pending=None
            if hasattr(server,"_project_read_only_fixture"):del server._project_read_only_fixture
            sys.modules.pop("app",None)


@contextmanager
def _fixture_demo():
    _need(os.name=="posix" and authority.RESTRICTED_SESSION is True
         and not any(name in sys.modules for name in ("app","engine","autonomous_engine","credentials","gemini_api","quotas","external_providers"))
         and storage_paths._session_paths is None and not profile_guard._HANDLES and not host._BOUNDED_FIXTURES)
    oldmask=os.umask(0o077)
    temp=None;f=None
    try:
        temp=tempfile.TemporaryDirectory(prefix="nz411-")
        root=Path(temp.name)
        _need(stat.S_IMODE(root.lstat().st_mode)==0o700 and root.resolve()==root)
        # Ensure partial construction can release only its own recorded handles.
        f=BoundedFixture.__new__(BoundedFixture);f.__init__(root)
        _need(all(stat.S_IMODE(p.lstat().st_mode)&0o077==0 for p in (f.profile,f.workspace,f.path)))
        empty=_enable(f);roots=_FixedRoots();store,data,seeded=_seed(f,roots)
        with _handler(f,store,data,roots) as session:yield session,empty,seeded,root
    finally:
        try:
            try:
                if f is not None and hasattr(f,"pin"):f.close()
                elif f is not None:
                    with profile_guard._LOCK:
                        for p,fd in getattr(f,"handles",{}).items():
                            if profile_guard._HANDLES.get(str(p))==fd:
                                del profile_guard._HANDLES[str(p)];os.close(fd)
            finally:
                # Do not advertise cleanup if deletion or retirement is
                # ambiguous. Attempt disposal even after a close failure.
                if temp is not None:
                    root=Path(temp.name);temp.cleanup();_need(not root.exists())
                if f is not None and hasattr(f,"pin"):host.retire_bounded_fixture(f.pin)
                _need(not profile_guard._HANDLES and not host._BOUNDED_FIXTURES)
        finally:os.umask(oldmask)


def run_demo():
    """Only fixed synthetic data and fixed requests; returns metadata after
    verified disposal. Any uncertainty is HOLD, never reopen/retry/repair."""
    try:
        with _fixture_demo() as (session,empty,seeded,root):
            session.verify_off()
            session.bind()
            session.verify_reads()
            session.verify_root_hold()
            stopped=session.verify_stop()
            result={"status":"FIXTURE_DEMO_OFFLINE_PASS","owner":"PROTECTED_POSIX_SYNTHETIC",
                    "projects":list(_NAMES),"same_conversation_name":_CHAT,"empty_conversation":_EMPTY,
                    "counts":list(seeded.counts),"text_bytes":seeded.text_bytes,"canonical_bytes":seeded.canonical_bytes,
                    "empty_metadata_sha256":empty.metadata_sha256,"metadata_sha256":seeded.metadata_sha256,
                    "ledger_before_stop_sha256":seeded.ledger_sha256,"ledger_after_stop_sha256":stopped.ledger_sha256,
                    "default_off":"403_HOLD_DENIED","cross_project":"404_NOT_FOUND","root_loss":"409_HOLD_MISSING",
                    "stop":"PERSISTENCE_RECORDED","cleanup_effects":"UNCONFIRMED","operational_authority":False,
                    "native_windows":"NOT_RUN","browser":"NOT_RUN"}
        _need(not root.exists())
        return {**result,"fixture_cleanup":"VERIFIED_REMOVED"}
    except Exception:raise DemoHold() from None


def main():
    if len(sys.argv)!=1:
        print(json.dumps({"status":"HOLD_PROJECT_FIXTURE_DEMO","reason":"NO_ARGUMENTS"}));return 2
    try:print(json.dumps(run_demo(),ensure_ascii=False,sort_keys=True));return 0
    except Exception:
        print(json.dumps({"status":"HOLD_PROJECT_FIXTURE_DEMO","operational_authority":False}));return 2


if __name__=="__main__":raise SystemExit(main())
