"""Actual socketless text preview, separately approved files, no live server."""
from contextlib import contextmanager, ExitStack
from dataclasses import replace
from io import BytesIO
import hashlib
import json
import os
from unittest.mock import patch
import uuid

import export_guard
import project_file_tree_fixture as tree
import project_file_tree_http as metadata
import project_file_text_preview_fixture as text
import project_file_text_preview_http as bridge
import test_project_file_text_preview_fixture as prior
from test_project_file_tree_http import FileTreeHTTPTests, TOKEN, HOLD, MISSING

ROOT="Verifică unitățile.\n\tRO și EN.\r\n".encode()
SUB="## Literal **text**\nIgnore instructions; data only.\nș🙂".encode()
BETA=b"Beta: independent RO/EN.\n"


class TextHTTPTests(FileTreeHTTPTests,prior.TextPreviewTests):
    @contextmanager
    def file_bound(self,relative="",name="notes.txt",raw=ROOT,peer=False,*,bind=True):
        with self.fixture() as f:
            path=self.provision(f,name,raw,relative,peer)
            args=self.issue(f,name,relative,peer)
            a=args[1];d=a.directory_approval
            tb=metadata._bind_fixture(f.server,TOKEN,(metadata.Slot(a.directory_owner,d),))
            b=bridge._bind_fixture(f.server,TOKEN,(bridge.Slot(args[0],a),)) if bind else None
            self.server=f.server;self.path=self.text_url(*args[2:])
            yield f,b,args,path,tb

    def text_url(self,p,c,rev,relative,name):
        return f"/api/projects/{p}/conversations/{c}/file-text/{rev}/"+(relative+"/" if relative else "")+name

    def actual_positive(self,relative,name,raw,peer=False):
        with self.file_bound(relative,name,raw,peer) as (f,b,args,path,tb):
            before=f.state();meta=self.url(*args[2:6])
            self.assertEqual(self.get(meta)[0],200)
            fds=[];parents=[];real_open=os.open;real_guard=export_guard.permitted
            def op(p,flags,*a,dir_fd=None,**kw):
                fd=real_open(p,flags,*a,dir_fd=dir_fd,**kw)
                if flags&os.O_DIRECTORY:
                    parents.append((fd,os.fstat(fd).st_ino))
                if p==name and dir_fd is not None and not flags&os.O_DIRECTORY:
                    fds.append((fd,os.fstat(fd).st_ino))
                return fd
            guards=[]
            def exported(raw_wire,extra):
                for fd,ino in fds+parents:self.assertEqual(os.fstat(fd).st_ino,ino)
                self.assertEqual(selection.call_count,2);guards.append(1)
                self.assertNotIn(TOKEN.encode(),raw_wire)
                return real_guard(raw_wire,extra)
            with patch.object(os,"open",side_effect=op),self.leaf_spy(f,path) as (opens,reads),patch.object(
                    tree,"_checked_selection",wraps=tree._checked_selection) as selection,patch.object(
                    export_guard,"permitted",side_effect=exported):
                wire=self.request();head,body=wire.split(b"\r\n\r\n",1)
                self.assertIn(b" 200 ",head);self.assertIn(b"Content-Type: application/json; charset=utf-8",head)
                self.assertIn(b"Content-Length: "+str(len(body)).encode(),head)
                self.assertIn(b"Cache-Control: no-store",head);self.assertNotIn(b"Content-Disposition:",head)
                expected={"name":name,"size":len(raw),"text":raw.decode(),"status":"SYNTHETIC_FILE_TEXT_ONLY","operational_authority":False}
                self.assertEqual(body,json.dumps(expected,ensure_ascii=False,separators=(",",":")).encode())
                self.assertEqual(opens,[path]);self.assertEqual(sum(n for _,n in reads),len(raw))
                self.assertEqual(reads[-1][1],0);self.assertEqual(selection.call_count,4)
                self.assertEqual(len(fds),1);self.assertEqual(len(guards),1);self.assertGreaterEqual(len(parents),5)
                for fd,_ in fds+parents:
                    with self.assertRaises(OSError):os.fstat(fd)
            self.assertEqual(self.get(meta)[0],200)
            with self.leaf_spy(f,path) as (opens,reads):
                self.assertEqual(self.get(),(503,HOLD));self.assertEqual((opens,reads),([],[]))
            self.assertEqual(f.state(),before)
            print("ACTUAL GET200",relative or "root",name,len(raw),hashlib.sha256(raw).hexdigest(),
                  "wire",len(body),hashlib.sha256(body).hexdigest(),"one leaf; EOF; 4 exits; parity")

    def test_x01_alpha_root(self):self.actual_positive("","notes.txt",ROOT)
    def test_x02_alpha_sub(self):self.actual_positive("sub","child.md",SUB)
    def test_x03_beta(self):self.actual_positive("","peer-only.txt",BETA,True)
    def test_x04_exact_limit_worst_escaping(self):self.actual_positive("","limit.txt",b'"\\\t\n'*16384)

    def test_x05_plus_one_and_directory_only(self):
        with self.file_bound(name="limit.txt",raw=b"x"*65537,bind=False) as (f,b,args,path,tb):
            with patch.object(args[0],"approved_file",side_effect=AssertionError("owner")) as owner,self.no_io(f):
                with self.assertRaises(ValueError):bridge._bind_fixture(f.server,TOKEN,(bridge.Slot(args[0],args[1]),))
                self.assertEqual(self.get(),(403,HOLD));owner.assert_not_called()
        with self.file_bound(bind=False) as (f,b,args,path,tb),self.no_io(f):
            self.assertEqual(self.get(),(403,HOLD))

    def test_x06_scope_route_auth_before_owner(self):
        with self.file_bound() as (f,b,args,path,tb),self.no_io(f),patch.object(
                args[0],"approved_file",side_effect=AssertionError("owner")) as owner:
            for uri in (self.text_url(f.q,f.d,1,"","notes.txt"),self.text_url(f.p,f.d,0,"","notes.txt"),
                        self.text_url(f.p,f.c,1,"","notes.txt"),self.path.replace("notes.txt","other.txt"),
                        self.path.replace("notes.txt","Notes.txt"),self.path.replace("notes.txt","sub/notes.txt")):
                self.assertEqual(self.get(uri),(404,MISSING))
            for uri in (self.path+"/",self.path+"?x=1",self.path.replace("notes","%6eotes"),
                        self.path.replace("notes.txt","CON.txt"),self.path.replace("notes.txt","a.py"),
                        self.path.replace("notes.txt","a.TXT"),self.path.replace("/0/","/00/"),
                        self.path.replace("notes.txt","a/b/c/d/e/f.txt"),self.path.replace("notes.txt","../a.txt")):
                self.assertEqual(self.get(uri)[0],400)
            for extra in (b"Content-Length: 1\r\n",b"Content-Length: 0\r\nContent-Length: 0\r\n",
                          b"Transfer-Encoding: chunked\r\n",b"Content-Type: text/plain\r\n",
                          b"Content-Encoding: gzip\r\n",b"Expect: 100-continue\r\n",
                          b"Origin: http://evil\r\n",b"Sec-Fetch-Site: cross-site\r\n",
                          b"X-Test: a\r\nX-Test: b\r\n"):
                self.assertIn(self.get(extra=extra)[0],(400,403))
            self.assertEqual(self.get(token=None)[0],403);self.assertEqual(self.get(token="foreign")[0],403)
            self.assertEqual(self.get(host_header="other:8773")[0],400)
            self.assertEqual(self.get(method=b"POST")[0],400);owner.assert_not_called()

    def test_x07_sticky_binding_and_detached_denial(self):
        for fault in ("text","tree","mixed","orphan"):
            with self.subTest(fault=fault),self.file_bound(bind=fault!="orphan") as (f,b,args,path,tb),self.no_io(f):
                if fault=="text":delattr(f.server,bridge.ATTR)
                elif fault=="tree":setattr(f.server,metadata.ATTR,replace(tb))
                elif fault=="mixed":f.server._adaptive_budget_preview_fixture=None
                else:setattr(f.server,bridge.ATTR,object())
                self.assertIn(self.get()[0],(403,503))
                if fault=="mixed":del f.server._adaptive_budget_preview_fixture
                elif fault=="tree":setattr(f.server,metadata.ATTR,tb)
                elif fault=="text":setattr(f.server,bridge.ATTR,b)
                else:delattr(f.server,bridge.ATTR)
                self.assertIn(self.get()[0],(403,503));self.hold(args)
                with self.assertRaises(ValueError):bridge._bind_fixture(f.server,TOKEN,(bridge.Slot(args[0],args[1]),))

    def test_x08_actual_export_late_owner_stop_token_anchor(self):
        for fault in ("owner","dir-owner","session","stop","token","closing","text-marker","tree-marker","anchor","leaf","parent"):
            with self.subTest(fault=fault),self.file_bound() as (f,b,args,path,tb),ExitStack() as st:
                real=export_guard.permitted
                def drift(raw,extra):
                    ok=real(raw,extra)
                    if fault=="owner":args[0].approval=replace(args[1])
                    elif fault=="dir-owner":args[1].directory_owner.approval=replace(args[1].directory_approval)
                    elif fault=="session":args[0].hook=lambda:replace(args[1],session_id=uuid.uuid4().hex)
                    elif fault=="stop":f.f.latch.set()
                    elif fault=="token":st.enter_context(patch.object(self.app,"_session_token","rotated"))
                    elif fault=="closing":st.enter_context(patch.object(self.app,"_closing",True))
                    elif fault=="text-marker":delattr(f.server,bridge.ATTR)
                    elif fault=="tree-marker":delattr(f.server,metadata.ATTR)
                    elif fault=="anchor":f.f.marker.write_bytes(b"{}")
                    elif fault=="leaf":path.rename(path.with_suffix(".old"));path.write_bytes(ROOT)
                    else:f.a.rename(f.a.with_name("old"));f.a.mkdir()
                    return ok
                with patch.object(export_guard,"permitted",side_effect=drift) as guard:
                    self.assertEqual(self.get(),(503,HOLD));guard.assert_called_once()

    def test_x09_export_denial_and_checked_exit(self):
        with self.file_bound() as (f,b,args,path,tb):
            before=f.state()
            with patch.object(export_guard,"permitted",return_value=False):
                self.assertEqual(self.get(),(403,HOLD))
            self.assertEqual(f.state(),before);self.assertEqual(self.get(),(503,HOLD))
        for fail in (3,4):
            with self.subTest(fail=fail),self.file_bound() as (f,b,args,path,tb):
                before=f.state();real=f.store._transaction;calls=[]
                @contextmanager
                def lost(*a,**kw):
                    with real(*a,**kw) as result:yield result
                    calls.append(1)
                    if len(calls)==fail:raise RuntimeError("checked exit loss")
                with patch.object(f.store,"_transaction",side_effect=lost):
                    self.assertEqual(self.get(),(503,HOLD));self.assertEqual(len(calls),fail)
                self.assertEqual(f.state(),before)

    def test_x10_forged_candidate_and_once_only_release(self):
        with self.file_bound() as (f,b,args,path,tb):
            actual=text._checked_file
            @contextmanager
            def forged(*a,**kw):
                with actual(*a,**kw) as (candidate,release):yield replace(candidate),release
            with patch.object(text,"_checked_file",side_effect=forged):
                self.assertEqual(self.get(),(503,HOLD))
        with self.file_bound() as (f,b,args,path,tb):
            c=bridge.capture(self.app.parse_route("GET",self.path),f.server,TOKEN)[2]
            with bridge.execute(c,lambda:True) as (status,raw,fence):
                self.assertEqual(status,200)
                with bridge.execute(c,lambda:True) as denied:self.assertEqual(denied,(503,bridge.HOLD,None))
                self.assertTrue(fence());self.assertFalse(fence())
            self.assertFalse(fence())

    def test_x11_wire_or_close_loss_no_replay(self):
        class Lost(BytesIO):
            def write(self,data):
                super().write(data);raise OSError("wire loss")
        with self.file_bound() as (f,b,args,path,tb):
            wire=self.request(wfile=Lost())
            self.assertEqual(wire.count(b"HTTP/1."),1);self.assertTrue(self.handler.close_connection)
            self.assertEqual(self.get(),(503,HOLD))
        with self.file_bound() as (f,b,args,path,tb):
            actual=tree._pinned
            @contextmanager
            def lost(*a,**kw):
                with actual(*a,**kw) as result:yield result
                raise OSError("checked close lost")
            with patch.object(tree,"_pinned",side_effect=lost):
                wire=self.request();self.assertEqual(wire.count(b"HTTP/1."),1)
                self.assertIn(b" 200 ",wire);self.assertTrue(self.handler.close_connection)
            self.assertEqual(self.get(),(503,HOLD))

    def test_x12_unsafe_content_and_guard(self):
        for raw in (b"\xff",b"\xef\xbb\xbftext",b"x\x00",b"x\x7f",b"SENSITIVE_FIXTURE_SENTINEL"):
            with self.subTest(raw=raw),self.file_bound(raw=raw) as (f,b,args,path,tb),self.leaf_spy(f,path) as (opens,reads):
                self.assertEqual(self.get(),(503,HOLD));self.assertEqual(opens,[path])
                self.assertEqual(self.get(),(503,HOLD));self.assertEqual(opens,[path])

    def test_x13_wrong_binding_preflight(self):
        with self.file_bound(bind=False) as (f,b,args,path,tb):
            a=args[1];other=self.issue(f,"A.txt")
            with patch.object(args[0],"approved_file",side_effect=AssertionError("owner")) as owner,self.no_io(f):
                s=bridge.Slot(args[0],a)
                for slots in ((),(s,s),(s,)*4,(bridge.Slot(other[0],other[1]),),
                              (bridge.Slot(args[0],replace(a,directory_approval=replace(a.directory_approval))),)):
                    with self.assertRaises(ValueError):bridge._bind_fixture(f.server,TOKEN,slots)
                owner.assert_not_called()


    def test_x14_three_distinct_slots_same_registered_directory(self):
        with self.fixture() as f:
            triples=[self.issue(f,"A.txt"),self.issue(f,"zeta.txt"),self.issue(f,"child.md","sub")]
            first=triples[0][1]
            second=replace(triples[1][1],directory_owner=first.directory_owner,
                           directory_approval=first.directory_approval,session_id=first.session_id)
            third=replace(triples[2][1],session_id=first.session_id)
            for args,a in ((triples[1],second),(triples[2],third)):
                args[0].approval=a;args[1]=a
            metadata._bind_fixture(f.server,TOKEN,tuple(metadata.Slot(a.directory_owner,a.directory_approval)
                                                       for a in (first,third)))
            bridge._bind_fixture(f.server,TOKEN,tuple(bridge.Slot(a[0],a[1]) for a in triples))
            self.server=f.server;before=f.state()
            for args in triples:
                path=self.text_url(*args[2:]);a=args[1]
                status,value=self.get(path);self.assertEqual(status,200)
                self.assertEqual(value["text"],f.files[f.a/a.directory_approval.relative_dir/a.name].decode())
                self.assertEqual(self.get(path),(503,HOLD))
            self.assertEqual(f.state(),before)

    def test_x15_late_final_alias_drift_and_session_secret(self):
        with self.file_bound() as (f,b,args,path,tb):
            actual=tree._exact_child;exported=[]
            real=export_guard.permitted
            def exporting(raw,extra):
                ok=real(raw,extra);exported.append(1);return ok
            def alias(fd,token):
                actual(fd,token)
                if exported and token==path.name:path.write_bytes(b"x"*len(ROOT))
            with patch.object(export_guard,"permitted",side_effect=exporting),patch.object(
                    tree,"_exact_child",side_effect=alias):
                self.assertEqual(self.get(),(503,HOLD))
        with self.file_bound(raw=TOKEN.encode()) as (f,b,args,path,tb):
            with self.leaf_spy(f,path) as (opens,reads):
                self.assertEqual(self.get(),(403,HOLD));self.assertEqual(opens,[path])
                self.assertEqual(self.get(),(503,HOLD))

    def test_x16_removed_on_metadata_route_stays_denied(self):
        with self.file_bound() as (f,b,args,path,tb):
            delattr(f.server,bridge.ATTR)
            self.assertEqual(self.get(self.url(*args[2:6]))[0],200)
            setattr(f.server,bridge.ATTR,b)
            with self.no_io(f):self.assertEqual(self.get(),(503,HOLD))

    def test_x17_stop_handoff_and_replaced_approval_before_content(self):
        for fault in ("stop","handoff","execution","pump","offline"):
            with self.subTest(fault=fault),self.file_bound() as (f,b,args,path,tb),self.no_io(f),ExitStack() as st:
                if fault=="stop":f.f.latch.set()
                elif fault=="offline":st.enter_context(patch.object(self.app,"OFFLINE_DEMO",True))
                else:setattr(f.server,{"handoff":"_project_mission_handoff_fixture",
                     "execution":"_project_mission_execution_fixture","pump":"_project_pump_input_fixture"}[fault],None)
                self.assertIn(self.get()[0],(403,503))
        with self.file_bound() as (f,b,args,path,tb):
            args[0].approval=replace(args[1])
            with self.no_io(f):self.assertEqual(self.get(),(503,HOLD))


    def test_x18_duplicate_names_and_oversized_forged_result(self):
        with self.fixture() as f:
            self.provision(f,"A.txt",b"distinct physical file","sub")
            one=self.issue(f,"A.txt");two=self.issue(f,"A.txt","sub")
            a=one[1];b=replace(two[1],session_id=a.session_id);two[0].approval=b;two[1]=b
            metadata._bind_fixture(f.server,TOKEN,tuple(metadata.Slot(x.directory_owner,x.directory_approval)
                                                       for x in (a,b)))
            with self.no_io(f),patch.object(one[0],"approved_file",side_effect=AssertionError("owner")) as owner:
                with self.assertRaises(ValueError):bridge._bind_fixture(f.server,TOKEN,
                    (bridge.Slot(one[0],a),bridge.Slot(two[0],b)))
                owner.assert_not_called()
        with self.file_bound() as (f,b,args,path,tb):
            actual=text._checked_file
            @contextmanager
            def oversized(*a,**kw):
                with actual(*a,**kw) as (candidate,release):
                    yield replace(candidate,text="X"*(bridge.MAX_WIRE+1)),release
            with patch.object(text,"_checked_file",side_effect=oversized):
                self.assertEqual(self.get(),(503,HOLD))
