"""Actual socketless Handler on fresh independent A1/A2 fixtures."""
from contextlib import contextmanager, ExitStack
from dataclasses import replace
from io import BytesIO
import json
import hashlib
import os
import sys
import time
from unittest.mock import patch

import export_guard
import project_file_import_fixture as imp
import project_file_import_reconciliation as rec
import project_file_import_http as bridge
import project_file_tree_fixture as tree
import security_state as host
import test_project_file_import_reconciliation as prior
import test_project_file_tree_http as wire
import test_stop_admission as h02

TOKEN=wire.TOKEN


class ImportHTTPTests(prior.ReconciliationTests):
    def setUp(self):
        super().setUp()
        real_clock=time.monotonic
        h02.StopAdmission.setUp(self)
        self.enterContext(patch.object(time,"monotonic",real_clock))
        self.addCleanup(sys.modules.pop,"app",None)
        self.enterContext(patch.object(self.app,"export_guard",export_guard))
        self.enterContext(patch.object(export_guard,"known_secrets",return_value={
            "SYNTHETIC_KNOWN_SECRET","SENSITIVE_FIXTURE_SENTINEL"}))

    @contextmanager
    def bound(self,*args,**kwargs):
        with self.fixture(*args,**kwargs) as (f,o,s,scope):
            self.server=f.server
            b=bridge._bind_fixture(f.server,TOKEN,o,s)
            d=s.directory_approval
            self.path=f"/api/projects/{d.project_id}/conversations/{d.conversation_id}/file-import/{d.revision}/{s.slot_id}"
            yield f,o,s,scope,b

    def request(self,stage="preview",*,path=None,token=TOKEN,method=None,body=None,
                extra=b"",host_header="localhost:8773",wfile=None):
        target=(self.path+"/"+stage if path is None else path).encode("ascii")
        if method is None:method=b"POST" if stage=="confirm" else b"GET"
        if body is None:body=bridge.CONFIRM if method==b"POST" else b""
        headers=b"Host: "+host_header.encode()+b"\r\n" if host_header is not None else b""
        if token is not None:headers+=b"X-Studio-Token: "+token.encode()+b"\r\n"
        if method==b"POST":headers+=b"Content-Type: application/json\r\nContent-Length: "+str(len(body)).encode()+b"\r\n"
        raw=method+b" "+target+b" HTTP/1.1\r\n"+headers+extra+b"\r\n"+body
        h=self.app.Handler.__new__(self.app.Handler);h.request=h02.FakeSocket(raw,None)
        h.rfile=h.request.input;h.wfile=BytesIO() if wfile is None else wfile;h.server=self.server
        h.client_address=("127.0.0.1",1);h.close_connection=True;self.handler=h
        h.handle_one_request()
        return b"".join(h.request.sent)+h.wfile.getvalue()

    def response(self,*args,**kw):
        raw=self.request(*args,**kw)
        self.assertEqual(raw.count(b"HTTP/1."),1)
        head,body=raw.split(b"\r\n\r\n",1)
        self.assertIn(b"Content-Length: "+str(len(body)).encode()+b"\r\n",head+b"\r\n")
        self.assertIn(b"Cache-Control: no-store",head)
        return int(head.split(b" ",2)[1]),json.loads(body)

    def enroll_consent(self,f,o,s,b):
        before=self.state(f)
        with self.audit_ops(f) as ops,patch.object(tree,"_checked_selection",wraps=tree._checked_selection) as checks:
            status,out=self.response()
            self.assertEqual(checks.call_count,3)
        self.assertEqual((status,out),(200,{"name":s.intake.name,"size":len(f.raw),
            "relative_dir":s.directory_approval.relative_dir,"collision":False,
            "status":"PREVIEW_READY","operational_authority":False}))
        self.assertEqual(ops[:6],([],[],[],[],[],[]));self.assertEqual(self.state(f),before)
        self.assertFalse(b.lane.spent)
        issuer,a=self.approval(o,s);bridge._authorize_confirm(b,issuer,a)
        return issuer,a

    def readback(self,f,o,s,b,kind,status):
        owner,p=self.issue(f,o,s,kind);bridge._authorize_reconciliation(b,owner,p)
        before=self.state(f);original=self.original(f)
        path=f.destination if kind=="DESTINATION" else f.stage/s.stage.token if kind=="STAGE" else None
        with self.read_only(f,path) as ops,patch.object(tree,"_checked_selection",wraps=tree._checked_selection) as checks:
            self.assertEqual(self.response("reconcile"),(200,{"status":status,"operational_authority":False}))
            self.assertEqual(checks.call_count,3)
            self.assertEqual(len(ops[0]),0 if path is None else 1)
            self.assertEqual(sum(ops[1]),0 if path is None else len(f.raw))
            if path is not None:self.assertEqual(ops[1][-1],0);self.assertEqual(ops[2],ops[0])
        self.assertEqual(self.response("reconcile")[0],403)
        self.assert_original(f,original);self.assertEqual(self.state(f),before)

    def journey(self,raw=prior.A,name="notes.txt",peer=False):
        with self.bound(raw,name,peer=peer) as (f,o,s,args,b):
            baseline=f.parity();issuer,a=self.enroll_consent(f,o,s,b)
            with self.audit_ops(f) as ops,patch.object(tree,"_checked_selection",wraps=tree._checked_selection) as checks:
                self.assertEqual(self.response("confirm"),(200,{"name":name,"size":len(raw),
                    "status":"IMPORTED_VERIFIED","operational_authority":False}))
                self.assertEqual(checks.call_count,4)
                opens,reads,writes,links,unlinks,syncs,closes=ops
                self.assertEqual([x[0].parent for x in opens],[f.intake,f.stage])
                self.assertEqual([n for p,_,n in reads if p==f.source],[len(raw),0])
                self.assertEqual([n for p,_,n in reads if p.parent==f.stage],[len(raw),0,len(raw),0])
                self.assertEqual(writes,[len(raw)]);self.assertEqual(links,[(s.stage.token,name)])
                self.assertEqual(unlinks,[s.stage.token]);self.assertEqual(len(syncs),6)
            self.assertEqual(f.destination.read_bytes(),raw)
            digest=hashlib.sha256(f.destination.read_bytes()).hexdigest()
            self.assertEqual(digest,("38d16e223bf3ba6b2b23744f0130974b1a84736112c7484c077d095b908761d8" if peer
               else "cb16757a81849979f43220d9a56a37669f83daa1aeaeb595281acd4dc1581c03"))
            self.assertEqual(f.destination.stat().st_nlink,1)
            self.assertEqual(f.parity(),baseline)
            self.assertEqual(self.response("confirm")[0],403)
            self.assertEqual(self.response("preview")[0],403)
            self.assertEqual(self.response("reconcile")[0],403)
            self.assertEqual(b.lane.witness.phase,"IMPORTED_VERIFIED")
            self.readback(f,o,s,b,"DESTINATION","OBSERVED_VERIFIED_PUBLICATION")
            print("ACTUAL preview200 confirm200 reconciliation200 bytes",len(raw),"sha256",digest,"nlink1 parity; checked exits 3/4/3; opens2+1; 1 write/link/unlink,6 fsync")

    def test_c01_alpha_actual(self):self.journey()
    def test_c02_beta_actual(self):self.journey(prior.B,"child.md",True)

    def test_c03_scope_and_framing_before_io(self):
        with self.bound() as (f,o,s,args,b),ExitStack() as st:
            spies=[st.enter_context(patch.object(m,k,side_effect=AssertionError(k))) for m,k in
                   ((o,"approved_slot"),(host,"read_transaction"),(os,"open"),(os,"scandir"))]
            foreign=self.path.replace(f.p,f.q,1)
            self.assertEqual(self.response(path=foreign+"/preview")[0],404)
            self.assertEqual(self.response(path=self.path.replace(s.slot_id,"a"*32)+"/preview")[0],404)
            for path in (self.path+"/preview?x=1",self.path+"/%70review",
                         self.path.replace("/0/","/00/")+"/preview",self.path+"/preview/"):
                self.assertEqual(self.response(path=path)[0],400)
            for extra in (b"Origin: http://other\r\n",b"Host: localhost:8773\r\n",
                          b"X-Studio-Token: synthetic-stop-token\r\n",b"Content-Length: 1\r\n",
                          b"Transfer-Encoding: chunked\r\n",b"Content-Encoding: gzip\r\n",
                          b"Content-Type: application/json\r\n",b"X-Test: a\r\nX-Test: b\r\n"):
                self.assertIn(self.response(extra=extra)[0],(400,403))
            self.assertEqual(self.response(token="bad")[0],403)
            self.assertEqual(self.response("confirm",body=b'{"confirm":true,"confirm":true}')[0],400)
            self.assertEqual(self.response("confirm")[0],403)
            self.assertEqual(self.response("reconcile")[0],403)
            for spy in spies:spy.assert_not_called()

    def test_c04_sticky_orphan_and_mixed_no_fallback(self):
        for fault in ("remove","replace","mixed"):
            with self.subTest(fault=fault),self.bound() as (f,o,s,args,b):
                if fault=="remove":delattr(f.server,bridge.ATTR)
                elif fault=="replace":setattr(f.server,bridge.ATTR,replace(b))
                else:f.server._project_file_tree_fixture=object()
                with patch.object(host,"read_transaction",side_effect=AssertionError("SQL")) as read:
                    self.assertEqual(self.response(path="/api/projects")[0],403)
                    setattr(f.server,bridge.ATTR,b)
                    if fault=="mixed":del f.server._project_file_tree_fixture
                    self.assertEqual(self.response()[0],403)
                    read.assert_not_called()

    def test_c05_direct_core_and_reentrant_denial(self):
        with self.bound() as (f,o,s,args,b):
            self.assertIs(type(imp.preview_import(o,s,*args)),imp.ImportHold)
            self.assertFalse(b.lane.spent)
            issuer,a=self.enroll_consent(f,o,s,b)
            self.assertIs(type(imp.commit_import(o,s,issuer,a,*args)),imp.ImportHold)
            real=o.observe_slot;calls=[]
            def nested():
                o.hook=None
                try:
                    calls.append(self.response("confirm")[0])
                    return real()
                finally:o.hook=nested
            o.hook=nested
            # Reentrant socketless Handler cannot replace the captured outer
            # ticket or enter a second core attempt.
            self.assertEqual(self.response("confirm")[0],200)
            self.assertTrue(calls and all(x==403 for x in calls))

    def test_c06_actual_link_then_raise_and_manual_partial(self):
        with self.bound() as (f,o,s,args,b):
            self.enroll_consent(f,o,s,b);real=os.link;calls=[]
            def lost(*a,**kw):
                real(*a,**kw);calls.append(1);raise OSError("lost completion")
            with patch.object(os,"link",side_effect=lost):
                self.assertEqual(self.response("confirm"),(503,json.loads(bridge.UNCERTAIN)))
            self.assertEqual(calls,[1]);self.assertEqual(f.destination.stat().st_nlink,2)
            self.assertEqual(b.lane.witness.phase,"UNCERTAIN")
            self.readback(f,o,s,b,"STAGE","OBSERVED_PARTIAL_PUBLICATION")
            self.assertEqual(f.destination.stat().st_nlink,2)

    def test_c07_token_or_owner_loss_after_real_source_read(self):
        for fault in ("token","owner","stop"):
            with self.subTest(fault=fault),self.bound() as (f,o,s,args,b):
                self.enroll_consent(f,o,s,b);real=os.read;seen=[]
                def lost(fd,n):
                    data=real(fd,n)
                    if data and os.readlink(f"/proc/self/fd/{fd}")==str(f.source):
                        seen.append(len(data))
                        if fault=="token":self.app._session_token="rotated"
                        elif fault=="owner":o.slot=replace(s)
                        else:f.f.latch.set()
                    return data
                with patch.object(os,"read",side_effect=lost),patch.object(os,"link",wraps=os.link) as linked:
                    self.assertEqual(self.response("confirm")[0],503);linked.assert_not_called()
                self.assertEqual(seen,[36]);self.assertTrue(b.lane.spent and b.lane.taint)
                self.assertEqual(b.lane.witness.phase,"UNCERTAIN");self.assertFalse(f.destination.exists())
                self.app._session_token=TOKEN

    def test_c08_postcommit_export_or_late_token_loss_no_replay(self):
        for fault in ("export","token","owner"):
            with self.subTest(fault=fault),self.bound() as (f,o,s,args,b):
                self.enroll_consent(f,o,s,b);real=export_guard.permitted
                def guard(raw,extra):
                    if b"IMPORTED_VERIFIED" in raw:
                        if fault=="export":return False
                        if fault=="token":self.app._session_token="rotated"
                        else:o.slot=replace(s)
                    return real(raw,extra=extra)
                with patch.object(export_guard,"permitted",side_effect=guard):
                    self.assertEqual(self.response("confirm"),(503,json.loads(bridge.UNCERTAIN)))
                self.assertEqual(b.lane.witness.phase,"IMPORTED_VERIFIED")
                self.assertEqual(f.destination.read_bytes(),f.raw);self.app._session_token=TOKEN
                self.assertEqual(self.response("confirm")[0],403)

    def test_c09_wire_failure_no_second_response(self):
        class Lost(BytesIO):
            def write(self,data):
                super().write(data[:min(10,len(data))]);raise OSError("wire lost")
        with self.bound() as (f,o,s,args,b):
            self.enroll_consent(f,o,s,b)
            result=self.request("confirm",wfile=Lost())
            self.assertLessEqual(result.count(b"HTTP/1."),1)
            self.assertEqual(b.lane.witness.phase,"IMPORTED_VERIFIED")
            self.assertEqual(f.destination.read_bytes(),f.raw)
            self.assertEqual(self.response("confirm")[0],403)

    def test_c10_a2_release_loss_no_replay(self):
        with self.bound() as (f,o,s,args,b):
            self.enroll_consent(f,o,s,b);self.assertEqual(self.response("confirm")[0],200)
            owner,p=self.issue(f,o,s,"DESTINATION");bridge._authorize_reconciliation(b,owner,p)
            before=self.state(f);original=self.original(f);real=export_guard.permitted
            def guard(raw,extra):
                if b"OBSERVED_VERIFIED_PUBLICATION" in raw:owner.p=replace(p)
                return real(raw,extra=extra)
            with patch.object(export_guard,"permitted",side_effect=guard):
                self.assertEqual(self.response("reconcile")[0],503)
            self.assertEqual(self.response("reconcile")[0],403)
            self.assert_original(f,original);self.assertEqual(self.state(f),before)

    def test_c11_preview_release_loss_blocks_consent(self):
        with self.bound() as (f,o,s,args,b):
            real=export_guard.permitted
            def guard(raw,extra):
                if b"PREVIEW_READY" in raw:o.slot=replace(s)
                return real(raw,extra=extra)
            with patch.object(export_guard,"permitted",side_effect=guard):
                self.assertEqual(self.response()[0],503)
            o.slot=s
            issuer,a=self.approval(o,s)
            with self.assertRaises(ValueError):bridge._authorize_confirm(b,issuer,a)
            self.assertEqual(self.response("confirm")[0],403)
            self.assertFalse(b.lane.spent);self.assertFalse(f.destination.exists())

    def test_c12_definite_collision_and_actual_eexist(self):
        def setup(f): (f.a/f.source.name).write_bytes(b"existing")
        with self.bound(setup=setup) as (f,o,s,args,b):
            baseline=self.state(f)
            self.assertEqual(self.response(),(409,{"status":"HOLD_COLLISION","operational_authority":False}))
            self.assertEqual(self.state(f),baseline);self.assertFalse(b.lane.spent)
            self.assertEqual(self.response("confirm")[0],403)
        with self.bound() as (f,o,s,args,b):
            self.enroll_consent(f,o,s,b);real=os.link;observed=[]
            def conflict(src,dst,**kw):
                f.destination.write_bytes(b"foreign")
                observed.append(f.destination.stat().st_ino)
                return real(src,dst,**kw)
            with patch.object(os,"link",side_effect=conflict):
                self.assertEqual(self.response("confirm"),(503,json.loads(bridge.UNCERTAIN)))
            self.assertEqual(b.lane.witness.phase,"HOLD_CONFIRMED")
            self.assertFalse(b.lane.taint);self.assertTrue(b.lane.spent)
            self.assertEqual(f.destination.read_bytes(),b"foreign")
            self.assertEqual([f.destination.stat().st_ino],observed);self.assertEqual(list(f.stage.iterdir()),[])
            self.assertEqual(self.response("confirm")[0],403)

    def test_c13_checked_exit_loss_before_and_after_publication(self):
        for where in (1,3):
            with self.subTest(where=where),self.bound() as (f,o,s,args,b):
                self.enroll_consent(f,o,s,b);real=tree._checked_selection;calls=[]
                def lost(*a,**kw):
                    result=real(*a,**kw);calls.append(1)
                    if len(calls)==where:raise OSError("checked exit acknowledgment lost")
                    return result
                with patch.object(tree,"_checked_selection",side_effect=lost):
                    self.assertEqual(self.response("confirm"),(503,json.loads(bridge.UNCERTAIN)))
                self.assertEqual(len(calls),where)
                self.assertEqual(f.destination.exists(),where==3)
                if where==3:
                    self.assertTrue(b.lane.spent and b.lane.taint)
                    self.assertEqual(b.lane.witness.phase,"UNCERTAIN")
                self.assertEqual(self.response("confirm")[0],403)

    def test_c14_actual_stop_and_private_isolation(self):
        with self.bound() as (f,o,s,args,b):
            self.enroll_consent(f,o,s,b)
            for path in ("/","/ui.js","/api/projects","/api/security/status",
                         f"/api/projects/{f.p}/conversations/{f.c}/draft"):
                self.assertEqual(self.response(path=path)[0],403)
            with self.assertRaises(RuntimeError):self.app.render_index(f.server)
            raw=self.request(path="/api/security/emergency-stop",method=b"POST",body=b"{}")
            self.assertIn(b"202 Accepted",raw);self.assertTrue(f.f.latch.is_set())
            with patch.object(o,"approved_slot",side_effect=AssertionError("owner")) as owner,patch.object(
                    os,"open",side_effect=AssertionError("open")) as opened:
                self.assertEqual(self.response("confirm")[0],503)
                owner.assert_not_called();opened.assert_not_called()
            self.assertFalse(f.destination.exists());self.assertFalse(b.lane.spent)

    def test_c15_short_body_and_wrong_method(self):
        with self.bound() as (f,o,s,args,b):
            self.enroll_consent(f,o,s,b)
            # Fake transport declares more bytes than arrive; a canonical
            # prefix alone is not a complete request.
            target=(self.path+"/confirm").encode()
            raw=b"POST "+target+b" HTTP/1.1\r\nHost: localhost:8773\r\nX-Studio-Token: "+TOKEN.encode()+b"\r\nContent-Type: application/json\r\nContent-Length: 1024\r\n\r\n"+bridge.CONFIRM
            h=self.app.Handler.__new__(self.app.Handler);h.request=h02.FakeSocket(raw,None)
            h.rfile=h.request.input;h.wfile=BytesIO();h.server=self.server;h.client_address=("127.0.0.1",1);h.close_connection=True
            with patch.object(imp,"commit_import",side_effect=AssertionError("commit")) as call:
                h.handle_one_request();self.assertIn(b"400 Bad Request",h.wfile.getvalue())
                self.assertEqual(self.response("confirm",method=b"GET")[0],400)
                self.assertEqual(self.response("confirm",extra=b"Expect: 100-continue\r\n")[0],400)
                call.assert_not_called()
            self.assertEqual(self.response("confirm")[0],200)

    def test_c16_late_final_physical_token_loss_before_link(self):
        with self.bound() as (f,o,s,args,b):
            self.enroll_consent(f,o,s,b);actual=imp._missing;lost=[]
            def late(fd,name):
                result=actual(fd,name)
                w=b.lane.witness
                if w is not None and w.phase=="STAGED_VERIFIED" and name==s.intake.name:
                    lost.append(1);self.app._session_token="late-rotation"
                return result
            with patch.object(imp,"_missing",side_effect=late),patch.object(os,"link",wraps=os.link) as linked:
                self.assertEqual(self.response("confirm"),(503,json.loads(bridge.UNCERTAIN)))
                linked.assert_not_called()
            self.assertTrue(lost);self.assertTrue(b.lane.taint and b.lane.spent)
            self.assertFalse(f.destination.exists());self.assertEqual((f.stage/s.stage.token).stat().st_nlink,1)
            self.app._session_token=TOKEN
            self.assertEqual(self.response("confirm")[0],403)

    def test_c17_direct_a2_denied_and_post_export_inode_drift(self):
        with self.bound() as (f,o,s,args,b):
            self.enroll_consent(f,o,s,b);self.assertEqual(self.response("confirm")[0],200)
            owner,p=self.issue(f,o,s,"DESTINATION");bridge._authorize_reconciliation(b,owner,p)
            self.assertEqual(rec.reconcile(owner,p,*args),rec.ReconciliationHold())
            self.assertFalse(rec._BOUND[f.read.pin].spent)
            actual=export_guard.permitted;before=self.original(f)
            def guard(raw,extra):
                if b"OBSERVED_VERIFIED_PUBLICATION" in raw:
                    # Independent synthetic namespace fault, not product write.
                    swap=f.destination.parent/"substitute.tmp"
                    swap.write_bytes(f.raw);os.replace(swap,f.destination)
                return actual(raw,extra=extra)
            with patch.object(export_guard,"permitted",side_effect=guard):
                self.assertEqual(self.response("reconcile")[0],503)
            self.assert_original(f,before);self.assertTrue(rec._BOUND[f.read.pin].spent)
            self.assertEqual(self.response("reconcile")[0],403)
