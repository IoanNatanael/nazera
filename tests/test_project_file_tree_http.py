"""Actual socketless private Handler, real selected NZ556 synthetic roots."""
from contextlib import contextmanager, ExitStack
from dataclasses import replace
from io import BytesIO
import builtins
import io
import json
import os
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

import export_guard
import project_file_tree_fixture as tree
import project_file_tree_http as bridge
import project_memory_scope as pm
import execution_authority as authority
import security_state as host
import test_project_file_tree_fixture as prior
import test_stop_admission as h02

TOKEN="synthetic-stop-token"
MISSING={"error":"NOT_FOUND"}
HOLD={"error":"HOLD_DENIED"}


class FileTreeHTTPTests(prior.FileTreeTests):
    def setUp(self):
        super().setUp()
        h02.StopAdmission.setUp(self)
        self.addCleanup(sys.modules.pop,"app",None)
        self.enterContext(patch.object(self.app,"export_guard",export_guard))
        self.enterContext(patch.object(export_guard,"known_secrets",return_value={
            "SYNTHETIC_KNOWN_SECRET","SENSITIVE_FIXTURE_SENTINEL"}))

    @contextmanager
    def bound(self,count=None,peer=False):
        with self.fixture(count) as f:
            directories=("",) if peer or count is not None else ("","sub","empty")
            approved=tuple(f.issue(d,peer=peer) for d in directories)
            slots=tuple(bridge.Slot(a[0],a[1]) for a in approved)
            b=bridge._bind_fixture(f.server,TOKEN,slots)
            self.f=f;self.binding=b;self.server=f.server
            self.path=self.url(approved[0][2],approved[0][3],approved[0][4])
            yield f,b,approved

    def url(self,p,c,rev=0,relative=""):
        return f"/api/projects/{p}/conversations/{c}/file-tree/{rev}"+("/"+relative if relative else "")

    def request(self,path=None,*,token=TOKEN,host_header="localhost:8773",extra=b"",method=b"GET",wfile=None):
        target=(self.path if path is None else path).encode("ascii")
        headers=b"Host: "+host_header.encode()+b"\r\n" if host_header is not None else b""
        if token is not None:headers+=b"X-Studio-Token: "+token.encode()+b"\r\n"
        wire=method+b" "+target+b" HTTP/1.1\r\n"+headers+extra+b"\r\n"
        h=self.app.Handler.__new__(self.app.Handler);h.request=h02.FakeSocket(wire,self.clock)
        h.rfile=h.request.input;h.wfile=BytesIO() if wfile is None else wfile;h.server=self.server
        h.client_address=("127.0.0.1",1);h.close_connection=True;self.handler=h
        h.handle_one_request()
        return b"".join(h.request.sent)+h.wfile.getvalue()

    def response(self,*a,**kw):
        raw=self.request(*a,**kw)
        self.assertEqual(raw.count(b"HTTP/1."),1)
        head,body=raw.split(b"\r\n\r\n",1)
        status=int(head.split(b" ",2)[1])
        self.assertIn(b"Content-Length: "+str(len(body)).encode()+b"\r\n",head+b"\r\n")
        return status,head,json.loads(body)

    def get(self,*a,**kw):
        status,_,body=self.response(*a,**kw);return status,body

    def expected(self,entries):
        return {"status":"SYNTHETIC_FILE_METADATA_ONLY","operational_authority":False,
                "entries":[dict(name=n,kind=k,size=s) for n,k,s in entries]}

    @contextmanager
    def no_io(self,f):
        with ExitStack() as stack:
            spies=[stack.enter_context(patch.object(mod,n,side_effect=AssertionError(n))) for mod,n in
                   ((f.roots,"recheck"),(host,"read_transaction"),(os,"scandir"),(tree,"_checked_tree"))]
            yield
            for spy in spies:spy.assert_not_called()

    def test_h01_actual_get_root_child_empty_same_descriptors(self):
        with self.bound() as (f,b,approved):
            before=f.state();scans=[];pins=[];actual_scan=os.scandir;actual=tree._pinned
            actual_export=export_guard.permitted
            @contextmanager
            def tracked(*a,**kw):
                with actual(*a,**kw) as (fd,recheck):
                    pins.append((fd,os.fstat(fd).st_ino,len(scans)))
                    yield fd,recheck
            def scan(fd):
                self.assertIs(type(fd),int);scans.append((fd,os.readlink(f"/proc/self/fd/{fd}")))
                return actual_scan(fd)
            seen=[]
            def exported(raw,extra):
                fd,ino,initial=pins[-1]
                self.assertEqual(os.fstat(fd).st_ino,ino)
                # First target scan occurred, second has not. Parent name-only
                # checks may also be present before entering target.
                self.assertEqual(sum(x[0]==fd for x in scans[initial:]),1)
                self.assertEqual(read.call_count,4*len(seen)+2)
                seen.append((fd,ino))
                self.assertNotIn(TOKEN.encode(),raw)
                return actual_export(raw,extra)
            real_open=os.open;real_builtin=builtins.open;real_io=io.open
            def no_content(x):
                if not isinstance(x,int):
                    p=Path(os.fsdecode(x))
                    if (f.base/"projects") in p.parents:raise AssertionError("file content")
            def plain(x,*a,**kw):no_content(x);return real_builtin(x,*a,**kw)
            def stream(x,*a,**kw):no_content(x);return real_io(x,*a,**kw)
            def op(x,flags,*a,dir_fd=None,**kw):
                p=Path(os.fsdecode(x))
                if dir_fd is not None:p=Path(os.readlink(f"/proc/self/fd/{dir_fd}"))/p
                if p==f.base/"projects" or (f.base/"projects") in p.parents:
                    self.assertTrue(flags&os.O_DIRECTORY and flags&os.O_NOFOLLOW)
                    self.assertFalse(flags&(os.O_WRONLY|os.O_RDWR|os.O_CREAT|os.O_TRUNC))
                return real_open(x,flags,*a,dir_fd=dir_fd,**kw)
            with ExitStack() as st:
                for mod,name,fn in ((tree,"_pinned",tracked),(os,"scandir",scan),(os,"open",op),
                                    (builtins,"open",plain),(io,"open",stream),(export_guard,"permitted",exported)):
                    st.enter_context(patch.object(mod,name,side_effect=fn))
                writer=st.enter_context(patch.object(host,"connect",side_effect=AssertionError("writer")))
                draft=st.enter_context(patch.object(f.store,"_view",side_effect=AssertionError("draft")))
                messages=st.enter_context(patch.object(f.store,"_messages",side_effect=AssertionError("messages")))
                read=st.enter_context(patch.object(tree,"_checked_selection",wraps=tree._checked_selection))
                for suffix,expected in (("",[("A.txt","FILE",3),("empty","DIRECTORY",0),("sub","DIRECTORY",0),("zeta.txt","FILE",6)]),
                                        ("/sub",[("child.md","FILE",5)]),("/empty",[])):
                    status,headers,body=self.response(self.path+suffix,extra=b"Content-Length: 0\r\n")
                    self.assertEqual((status,body),(200,self.expected(expected)))
                    self.assertIn(b"Cache-Control: no-store",headers);self.assertNotIn(b"Content-Disposition:",headers)
                    fd,ino=seen[-1]
                    with self.assertRaises(OSError):os.fstat(fd)
                self.assertEqual(read.call_count,12);writer.assert_not_called();draft.assert_not_called();messages.assert_not_called()
            self.assertEqual(len(seen),3);self.assertEqual(len(pins),3)
            self.assertNotIn(str(f.b),[p for _,p in scans])
            self.assertEqual(f.state(),before)
            print("ACTUAL HTTP 200 root4/sub1/empty0, 3 exports with original fd open, 12 checked exits, parity True")

    def test_h02_peer_scope_before_owner_and_fresh_peer(self):
        with self.bound() as (f,b,approved):
            with self.no_io(f),ExitStack() as st:
                ports=[st.enter_context(patch.object(slot.owner,"approved_tree",side_effect=AssertionError("owner"))) for slot in b.slots]
                for path in (self.url(f.q,f.d,1),self.url(f.p,f.d),self.url(f.p,f.c,1),
                             self.path+"/missing",self.path+"/SUB"):
                    self.assertEqual(self.get(path),(404,MISSING))
                for spy in ports:spy.assert_not_called()
        with self.bound(peer=True) as (f,b,approved):
            self.assertEqual(self.get(),(200,self.expected([("peer-only.txt","FILE",12)])))

    def test_h03_auth_route_and_framing_before_io(self):
        with self.bound() as (f,b,approved),self.no_io(f):
            for token in (None,"bad"):self.assertEqual(self.get(token=token)[0],403)
            extras=(b"Origin: http://other\r\n",b"Origin: http://127.0.0.1:8773\r\n",
                    b"Sec-Fetch-Site: cross-site\r\n",b"Sec-Fetch-Site: bogus\r\n",
                    b"Content-Length: 1\r\n",b"Content-Length: 00\r\n",
                    b"Content-Length: 0\r\nContent-Length: 0\r\n",b"Transfer-Encoding: chunked\r\n",
                    b"Content-Encoding: gzip\r\n",b"Expect: 100-continue\r\n",b"Content-Type: x\r\n",
                    b"Host: localhost:8773\r\n",b"X-Studio-Token: synthetic-stop-token\r\n",
                    b"X-Test: a\r\nX-Test: b\r\n")
            for extra in extras:self.assertIn(self.get(extra=extra)[0],(400,403))
            self.assertEqual(self.get(host_header="other:8773")[0],400)
            for path in (self.path+"/",self.path+"?x=1",self.path+"/%73ub",self.path+"/../sub",
                         self.path+"//sub",self.path+"/CON",self.path+"/a.",self.path+"/a/b/c/d/e/f",
                         self.url(f.p,f.c,"00"),self.url(f.p,f.c,"-1"),self.url(f.p,f.c,2**63)):
                self.assertEqual(self.get(path)[0],400)
            self.assertEqual(self.get(method=b"POST")[0],400)

    def test_h04_binding_replacement_orphan_and_mixed(self):
        with self.bound() as (f,b,approved),self.no_io(f):
            setattr(f.server,bridge.ATTR,replace(b))
            self.assertEqual(self.get(),(503,HOLD))
            setattr(f.server,bridge.ATTR,b);self.assertEqual(self.get(),(503,HOLD))
        with self.fixture() as f:
            self.server=f.server;self.path=self.url(f.p,f.c)
            with self.no_io(f):
                self.assertEqual(self.get(),(403,HOLD))
                setattr(f.server,bridge.ATTR,object());self.assertEqual(self.get(),(403,HOLD))
        with self.bound() as (f,b,approved),self.no_io(f):
            f.server._adaptive_budget_preview_fixture=None
            self.assertEqual(self.get(),(403,HOLD))
            del f.server._adaptive_budget_preview_fixture
            with patch.object(self.app,"OFFLINE_DEMO",True):self.assertEqual(self.get(),(403,HOLD))
            with patch.object(self.app,"_closing",True):self.assertEqual(self.get(),(503,HOLD))

    def test_h05_128_and_129(self):
        with self.bound(128) as (f,b,approved):
            before=f.state();status,body=self.get()
            self.assertEqual(status,200);self.assertEqual(len(body["entries"]),128);self.assertEqual(f.state(),before)
        with self.bound(129) as (f,b,approved):
            before=f.state();self.assertEqual(self.get(),(503,HOLD));self.assertEqual(f.state(),before)

    def test_h06_actual_export_late_inode_root_child_drift(self):
        for fault in ("entry","root","child"):
            with self.subTest(fault=fault),self.bound() as (f,b,approved):
                real=export_guard.permitted
                def drift(raw,extra):
                    ok=real(raw,extra)
                    if fault=="entry":
                        p=f.a/"A.txt";p.rename(f.a/"old");p.write_bytes(b"123");(f.a/"old").unlink()
                    elif fault=="root":f.a.rename(f.a.with_name("old"));f.a.mkdir()
                    else:(f.a/"sub").rename(f.a/"old");(f.a/"sub").mkdir()
                    return ok
                with patch.object(export_guard,"permitted",side_effect=drift) as export:
                    self.assertEqual(self.get(self.path+("/sub" if fault=="child" else "")),(503,HOLD))
                    export.assert_called_once()

    def test_h07_actual_export_session_owner_stop_marker_drift(self):
        for fault in ("token","stop","owner","closing","slot","read","server","mixed"):
            with self.subTest(fault=fault),self.bound() as (f,b,approved),ExitStack() as st:
                real=export_guard.permitted
                def drift(raw,extra):
                    ok=real(raw,extra)
                    if fault=="token":st.enter_context(patch.object(self.app,"_session_token","rotated"))
                    elif fault=="stop":f.f.latch.set()
                    elif fault=="owner":approved[0][0].approval=replace(approved[0][1])
                    elif fault=="closing":st.enter_context(patch.object(self.app,"_closing",True))
                    elif fault=="slot":setattr(f.server,bridge.ATTR,replace(b))
                    elif fault=="read":f.server._project_read_only_fixture=replace(f.read)
                    elif fault=="server":self.handler.server=prior.Server()
                    else:f.server._adaptive_budget_preview_fixture=None
                    return ok
                with patch.object(export_guard,"permitted",side_effect=drift) as export:
                    self.assertEqual(self.get(),(503,HOLD));export.assert_called_once()

    def test_h08_actual_export_denial_and_final_reader_exit(self):
        with self.bound() as (f,b,approved):
            with patch.object(export_guard,"permitted",return_value=False) as export,patch.object(
                    tree,"_checked_selection",wraps=tree._checked_selection) as read:
                self.assertEqual(self.get(),(403,HOLD));export.assert_called_once();self.assertEqual(read.call_count,2)
        for fail in (3,4):
            with self.subTest(fail=fail),self.bound() as (f,b,approved):
                before=f.state();real=f.store._transaction;calls=[]
                @contextmanager
                def lost(*a,**kw):
                    with real(*a,**kw) as result:yield result
                    calls.append(1)
                    if len(calls)==fail:raise RuntimeError("checked exit loss")
                with patch.object(f.store,"_transaction",side_effect=lost):
                    self.assertEqual(self.get(),(503,HOLD));self.assertEqual(len(calls),fail)
                self.assertEqual(f.state(),before)

    def test_h09_forged_entry_candidate_cannot_release(self):
        for fault in ("valid-looking","bad-bool","duplicate"):
            with self.subTest(fault=fault),self.bound() as (f,b,approved):
                actual=tree._checked_tree
                @contextmanager
                def changed(*a,**kw):
                    with actual(*a,**kw) as (result,release):
                        rows=result.entries
                        if fault=="valid-looking":rows=(replace(rows[0],size=99),*rows[1:])
                        elif fault=="bad-bool":rows=(replace(rows[0],size=True),*rows[1:])
                        else:rows=(rows[0],*rows)
                        yield replace(result,entries=rows),release
                with patch.object(tree,"_checked_tree",side_effect=changed):
                    self.assertEqual(self.get(),(503,HOLD))

    def test_h10_wire_and_cleanup_loss_no_second_response(self):
        class Lost(BytesIO):
            def write(self,data):
                super().write(data)
                raise OSError("wire loss")
        with self.bound() as (f,b,approved):
            raw=self.request(wfile=Lost())
            self.assertEqual(raw.count(b"HTTP/1."),1);self.assertTrue(self.handler.close_connection)
            self.assertNotIn(b'"entries"',raw)
        with self.bound() as (f,b,approved):
            actual=tree._pinned
            @contextmanager
            def lost(*a,**kw):
                with actual(*a,**kw) as result:yield result
                raise OSError("checked close lost")
            with patch.object(tree,"_pinned",side_effect=lost):
                raw=self.request()
                self.assertEqual(raw.count(b"HTTP/1."),1);self.assertTrue(self.handler.close_connection)
                self.assertIn(b" 200 ",raw);self.assertIn(b'"entries"',raw)

    def test_h11_release_once_and_after_exit_denied(self):
        with self.bound() as (f,b,approved):
            a=approved[0];r=bridge.capture(self.app.parse_route("GET",self.path),f.server,TOKEN)[2]
            with bridge.execute(r,lambda:True) as (status,raw,fence):
                self.assertEqual(status,200);self.assertTrue(fence());self.assertFalse(fence())
            self.assertFalse(fence())

    def test_h12_stop_before_io_and_orphan_c_exclusion(self):
        with self.bound() as (f,b,approved),self.no_io(f):
            f.f.latch.set();self.assertEqual(self.get(),(503,HOLD))
        with self.fixture() as f:
            self.server=f.server
            del self.server._project_read_only_fixture
            self.server._project_file_tree_fixture=None
            self.server._adaptive_budget_preview_fixture=object()
            self.assertEqual(self.get("/api/autonomous/"+"a"*32+"/budget-preview"),(403,HOLD))

    def test_h13_invalid_independent_binding_before_owner(self):
        with self.fixture() as f:
            a=f.issue();b=f.issue(peer=True)
            selected=bridge.Slot(a[0],a[1]);foreign=bridge.Slot(b[0],b[1])
            with patch.object(a[0],"approved_tree",side_effect=AssertionError("owner")) as owner:
                for slots in ((selected,selected),(selected,foreign),(),(selected,)*4,(object(),)):
                    with self.assertRaises(ValueError):bridge._bind_fixture(f.server,TOKEN,slots)
                owner.assert_not_called()
            self.assertFalse(hasattr(f.server,bridge.ATTR))
            binding=bridge._bind_fixture(f.server,TOKEN,(selected,))
            self.assertIs(getattr(f.server,bridge.ATTR),binding)

    def test_h14_entry_drift_after_final_scan_before_wire(self):
        with self.bound() as (f,b,approved):
            actual=tree._entries;calls=[]
            def drift(fd):
                rows=actual(fd);calls.append(1)
                if len(calls)==2:(f.a/"A.txt").write_bytes(b"456")
                return rows
            with patch.object(tree,"_entries",side_effect=drift):
                self.assertEqual(self.get(),(503,HOLD));self.assertEqual(len(calls),2)
