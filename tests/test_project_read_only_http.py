"""NZ433 actual bounded POSIX fixture + existing socketless Handler harness.

Only unrelated app services and existing export_guard boundary are stubbed,
as in NZ135/NZ147. Actual route parser, Handler auth/guard/respond, SQLite
integrity, owner, root verifier, and project projection are exercised.
No listener, provider/credentials, real profile, or native proof.
"""
from contextlib import contextmanager, closing
from io import BytesIO
from pathlib import Path
from types import SimpleNamespace
import importlib
import json
import sqlite3
import sys
import tempfile
import threading
import unittest
from unittest.mock import Mock, patch

import test_stop_admission as h02
from test_project_metadata_bounds import BoundedFixture
from test_project_metadata_integrity import Fixture, Roots
from project_native_transaction_owner import ProtectedFixtureStore
import project_read_only_http as read_http
from http_routes import parse
import project_scope as scope
import security_state as host
import storage_paths
import profile_guard
import security_control

TOKEN=b"synthetic-stop-token"
MISSING="a"*32


class ToggleRoots(Roots):
    def __init__(self):
        self.missing=set()
        self.seen=[]
        self.broken=False

    def recheck(self,proof):
        self.seen.append(proof.canonical_key)
        if self.broken:raise RuntimeError("PRIVATE_RAW_ROOT_EXCEPTION")
        if proof.canonical_key in self.missing:return "MISSING"
        return super().recheck(proof)


class ProjectReadOnlyTests(unittest.TestCase):
    def setUp(self):
        # Reuse precise existing fake Handler/STOP harness without inheriting
        # or re-entering any of its test methods.
        h02.StopAdmission.setUp(self)
        self.addCleanup(sys.modules.pop,"app",None)
        self.roots=ToggleRoots()
        tmp=tempfile.TemporaryDirectory(prefix="nz411-")
        self.f=BoundedFixture(Path(tmp.name))
        def clean():
            self.f.close();tmp.cleanup();host.retire_bounded_fixture(self.f.pin)
        self.addCleanup(clean)
        self.f.enable()
        self.store=ProtectedFixtureStore(self.f.pin,self.roots,(self.roots.verify("excluded"),))
        self.p=self.store.create_project("Alpha","private-alpha-root").id
        self.q=self.store.create_project("Beta","private-beta-root").id
        self.c=self.store.create_conversation(self.p,"Same name").id
        self.d=self.store.create_conversation(self.q,"Same name").id
        self.empty=self.store.create_conversation(self.p,"Empty").id
        self.store.append_message(self.p,self.c,0,"FIRST selected ș🙂")
        self.store.append_message(self.p,self.c,1,"SECOND selected")
        self.store.save_draft(self.p,self.c,2,"PRIVATE_DRAFT_A")
        self.store.append_message(self.q,self.d,0,"FOREIGN_MESSAGE_B")
        self.store.save_draft(self.q,self.d,1,"PRIVATE_DRAFT_B")
        self.server._project_read_only_fixture=read_http._bind_fixture(self.store)
        # Any path-based global lookup during a project GET is an error.
        self.guard_path=patch.object(storage_paths,"workspace_data",
                                     side_effect=AssertionError("global workspace lookup"))
        self.guard_path.start();self.addCleanup(self.guard_path.stop)

    def wire(self,path,*,token=TOKEN,host_header=b"localhost:8773",extra=b"",method=b"GET",body=b""):
        if isinstance(path,str):path=path.encode("ascii")
        headers=b"Host: "+host_header+b"\r\n" if host_header is not None else b""
        if token is not None:headers+=b"X-Studio-Token: "+token+b"\r\n"
        return method+b" "+path+b" HTTP/1.1\r\n"+headers+extra+b"\r\n"+body

    def response(self,path,**kwargs):
        h=self.app.Handler.__new__(self.app.Handler)
        h.request=h02.FakeSocket(self.wire(path,**kwargs),self.clock)
        h.rfile=h.request.input;h.wfile=BytesIO();h.server=self.server
        h.client_address=("127.0.0.1",1);h.close_connection=True
        h.handle_one_request()
        raw=b"".join(h.request.sent)+h.wfile.getvalue()
        head,body=raw.split(b"\r\n\r\n",1)
        status=int(head.split(b" ",2)[1])
        return status,head,body

    def get(self,path,**kwargs):
        status,headers,raw=self.response(path,**kwargs)
        return status,json.loads(raw)

    def url(self,p=None,c=None):
        s="/api/projects"
        if p is not None:s+="/"+p+"/conversations"
        if c is not None:s+="/"+c
        return s

    def snapshot(self):
        return self.f.marker.read_bytes(),self.f.pair(),self.f.rows(),self.f.path.read_bytes()

    def assert_private_headers(self,head,body):
        self.assertIn(b"Cache-Control: no-store",head)
        self.assertIn(b"Content-Security-Policy: "+self.app.PAGE_CSP.encode(),head)
        self.assertIn(b"X-Content-Type-Options: nosniff",head)
        self.assertIn(b"Referrer-Policy: no-referrer",head)
        self.assertIn(b"Content-Type: application/json; charset=utf-8",head)
        self.assertIn(b"Content-Length: "+str(len(body)).encode(),head)

    def test_exact_project_inventory_and_detail_no_root_metadata(self):
        status,head,body=self.response("/api/projects")
        self.assertEqual(status,200);self.assert_private_headers(head,body)
        self.assertEqual(json.loads(body),{"projects":sorted([
            {"id":self.p,"name":"Alpha","root_status":"VERIFIED"},
            {"id":self.q,"name":"Beta","root_status":"VERIFIED"}],key=lambda x:x["id"])})
        self.assertEqual(self.get("/api/projects/"+self.p),(200,{"project":{
            "id":self.p,"name":"Alpha","root_status":"VERIFIED"}}))
        for forbidden in (b"private-alpha-root",b"object:",b"PRIVATE_DRAFT",b"FOREIGN_MESSAGE",b"root_path"):
            self.assertNotIn(forbidden,body)

    def test_exact_conversation_inventory_scoped_duplicate_names_and_empty(self):
        status,obj=self.get(self.url(self.p))
        self.assertEqual(status,200);self.assertEqual(obj,{"conversations":sorted([
            {"id":self.c,"project_id":self.p,"name":"Same name","revision":3},
            {"id":self.empty,"project_id":self.p,"name":"Empty","revision":0}],key=lambda x:x["id"])})
        self.assertEqual(self.get(self.url(self.p,self.empty)),
            (200,{"conversation":{"id":self.empty,"project_id":self.p,"name":"Empty","revision":0},"messages":[]}))

    def test_exact_selected_messages_no_draft_read_or_foreign_data(self):
        with patch.object(ProtectedFixtureStore,"_view",side_effect=AssertionError("draft materialized")) as draft:
            status,head,body=self.response(self.url(self.p,self.c))
            draft.assert_not_called()
        self.assertEqual(status,200);self.assert_private_headers(head,body)
        self.assertEqual(json.loads(body),{"conversation":{"id":self.c,"project_id":self.p,
            "name":"Same name","revision":3},"messages":[{"seq":1,"text":"FIRST selected ș🙂"},
            {"seq":2,"text":"SECOND selected"}]})
        for forbidden in (b"PRIVATE_DRAFT",b"FOREIGN_MESSAGE",self.q.encode(),self.d.encode(),b"root_identity"):
            self.assertNotIn(forbidden,body)

    def test_not_found_same_fixed_body_for_wrong_project_unknown_conversation_and_project(self):
        with patch.object(ProtectedFixtureStore,"_messages",side_effect=AssertionError("content lookup")) as messages:
            cases=(self.url(self.p,self.d),self.url(self.q,self.c),self.url(self.p,MISSING),
                   self.url(MISSING,self.c),self.url(MISSING),"/api/projects/"+MISSING)
            results=[self.response(x) for x in cases]
            messages.assert_not_called()
        for status,head,body in results:
            self.assertEqual(status,404);self.assertEqual(json.loads(body),{"error":"NOT_FOUND"})
            self.assert_private_headers(head,body)
        self.assertEqual(len({body for _,_,body in results}),1)

    def test_missing_root_status_and_scoped_hold_no_content_or_foreign_root_oracle(self):
        self.roots.missing.add("private-alpha-root")
        with patch.object(ProtectedFixtureStore,"_messages",side_effect=AssertionError("content lookup")) as messages:
            self.assertEqual(self.get(self.url(self.p,self.c)),(409,{"error":"HOLD_MISSING"}))
            self.assertEqual(self.get(self.url(self.p)),(409,{"error":"HOLD_MISSING"}))
            self.assertEqual(self.get("/api/projects/"+self.p),(409,{"error":"HOLD_MISSING"}))
            self.assertEqual(self.get(self.url(self.p,self.d)),(404,{"error":"NOT_FOUND"}))
            messages.assert_not_called()
        status,obj=self.get("/api/projects")
        self.assertEqual(status,200)
        self.assertEqual({v["root_status"] for v in obj["projects"]},{"HOLD_MISSING"})

    def test_root_verifier_exception_sanitized_no_echo(self):
        self.roots.broken=True
        status,_,body=self.response(self.url(self.p,self.c))
        self.assertEqual(status,409);self.assertEqual(json.loads(body),{"error":"HOLD_DENIED"})
        self.assertNotIn(b"PRIVATE_RAW_ROOT_EXCEPTION",body)

    def test_default_off_and_untrusted_injection_no_database_access(self):
        binding=self.server._project_read_only_fixture
        del self.server._project_read_only_fixture
        with patch.object(host,"read_transaction",side_effect=AssertionError("DB touched")) as tx:
            self.assertEqual(self.get("/api/projects"),(403,{"error":"HOLD_DENIED"}))
            self.server._project_read_only_fixture=self.store # actual store, but no explicit binding
            self.assertEqual(self.get("/api/projects"),(409,{"error":"HOLD_DENIED"}))
            self.server._project_read_only_fixture=SimpleNamespace(store=self.store,pin=self.f.pin)
            self.assertEqual(self.get("/api/projects"),(409,{"error":"HOLD_DENIED"}))
            tx.assert_not_called()
        self.server._project_read_only_fixture=binding

    def test_unbounded_mode2_and_mode1_rejected_before_projection(self):
        with tempfile.TemporaryDirectory(prefix="nz393-") as root:
            f=Fixture(Path(root))
            try:
                legacy=f.enable()
                with self.assertRaises(scope.ScopeError):read_http._bind_fixture(legacy)
            finally:f.close()
        with tempfile.TemporaryDirectory(prefix="nz411-") as root:
            f=BoundedFixture(Path(root))
            try:
                with self.assertRaises(scope.ScopeError):read_http._bind_fixture(f.store())
            finally:f.close()
        host.retire_bounded_fixture(f.pin)

    def test_poisoned_binding_denies(self):
        self.f.pin.poison()
        self.assertEqual(self.get(self.url(self.p,self.c)),(409,{"error":"HOLD_DENIED"}))

    def test_invalid_missing_duplicate_tokens_refused_before_any_fixture_call(self):
        with patch.object(host,"read_transaction",side_effect=AssertionError("DB touched")) as tx:
            for kw in ({"token":None},{"token":b"wrong"},{"extra":b"X-Studio-Token: "+TOKEN+b"\r\n"}):
                self.assertEqual(self.response("/api/projects",**kw)[0],403)
            tx.assert_not_called()

    def test_host_origin_fetch_site_and_ambiguous_headers_rejected(self):
        with patch.object(host,"read_transaction",side_effect=AssertionError("DB touched")) as tx:
            cases=({"host_header":None},{"host_header":b"example.invalid:8773"},
                   {"extra":b"Origin: https://example.invalid\r\n"},
                   {"extra":b"Sec-Fetch-Site: cross-site\r\n"},
                   {"extra":b"Host: example.invalid\r\n"},
                   {"extra":b"Origin: http://localhost:8773\r\nOrigin: https://example.invalid\r\n"},
                   {"extra":b"Sec-Fetch-Site: same-origin\r\nSec-Fetch-Site: cross-site\r\n"})
            for kw in cases:self.assertEqual(self.response("/api/projects",**kw)[0],400)
            tx.assert_not_called()
        self.assertEqual(self.response("/api/projects",extra=b"Origin: http://localhost:8773\r\n")[0],200)

    def test_exact_route_allowlist_no_encoding_queries_or_extra_routes(self):
        variants=("/api/projects?x=1","/api/projects?","/api/projects/","/api/%70rojects",
                  "/api/projects/"+self.p.upper(),"/api/projects/"+("%"+format(ord(self.p[0]),"02X")+self.p[1:]),
                  self.url(self.p,self.c)+"/files",self.url(self.p,self.c)+"/export",
                  self.url(self.p)+"/../"+self.c,"//api/projects","/api/projects/x","/api/projects/"+self.p+"/draft")
        with patch.object(host,"read_transaction",side_effect=AssertionError("DB touched")) as tx:
            for path in variants:
                with self.subTest(path=path):
                    with self.assertRaises(ValueError):parse("GET",path)
                    status,_,body=self.response(path)
                    self.assertIn(status,(400,501))
                    self.assertNotIn(path.encode(),body)
            tx.assert_not_called()

    def test_get_body_transfer_encoding_and_post_denied_without_mutation(self):
        before=self.snapshot()
        with patch.object(host,"read_transaction",side_effect=AssertionError("DB touched")) as tx:
            # NZ458 and NZ482 admit exact private collection routes at the
            # parser only; an otherwise valid write is still denied unless
            # its separate trusted mutation binding is present.
            for path,body in (
                    ("/api/projects",json.dumps({"name":"New","slot":"8"*32}).encode()),
                    (self.url(self.p),json.dumps({"name":"New"}).encode())):
                route=parse("POST",path)
                self.assertTrue(route.private)
                self.assertEqual(route.path,path)
                extra=b"Content-Length: "+str(len(body)).encode()+b"\r\nContent-Type: application/json\r\n"
                status,_,raw=self.response(path,method=b"POST",extra=extra,body=body)
                self.assertEqual((status,json.loads(raw)),(403,{"error":"HOLD_DENIED"}))
            for path in ("/api/projects/"+self.p,self.url(self.p,self.c)):
                with self.assertRaises(ValueError):parse("POST",path)
                self.assertEqual(self.response(path,method=b"POST",extra=b"Content-Length: 2\r\nContent-Type: application/json\r\n",body=b"{}")[0],400)
            for extra in (b"Content-Length: 1\r\n",b"Transfer-Encoding: chunked\r\n",b"Content-Length: 0\r\nContent-Length: 0\r\n"):
                self.assertEqual(self.response("/api/projects",extra=extra)[0],400)
            tx.assert_not_called()
        self.assertEqual(self.snapshot(),before)

    def test_exact_encoded_256k_cap_and_overflow_no_partial_response(self):
        # Build independent expected encoded JSON, including multibyte and
        # escaped characters, then seed only trusted temp fixture rows.
        texts=['ș'*8191+'"' for _ in range(15)]+[""]
        obj={"conversation":{"id":self.empty,"project_id":self.p,"name":"Empty","revision":16},
             "messages":[{"seq":i,"text":v} for i,v in enumerate(texts,1)]}
        def encoded(v):return json.dumps(v,ensure_ascii=False).encode("utf-8")
        fill=262144-len(encoded(obj))
        self.assertGreater(fill,0);self.assertLessEqual(fill,16384)
        texts[-1]="x"*fill;obj["messages"][-1]["text"]=texts[-1]
        self.assertEqual(len(encoded(obj)),262144)
        with self.f.writer("metadata",2) as db:
            db.execute("UPDATE conversations SET revision=16 WHERE project_id=? AND id=?",(self.p,self.empty))
            db.executemany("INSERT INTO conversation_messages VALUES(?,?,?,?)",
                ((self.p,self.empty,i,v) for i,v in enumerate(texts,1)));db.commit()
        status,head,body=self.response(self.url(self.p,self.empty))
        self.assertEqual((status,body),(200,encoded(obj)));self.assert_private_headers(head,body)
        self.store.append_message(self.p,self.empty,16,"x")
        before=self.snapshot()
        status,head,body=self.response(self.url(self.p,self.empty))
        self.assertEqual((status,json.loads(body)),(413,{"error":"LIMIT"}))
        self.assertLess(len(body),100);self.assert_private_headers(head,body)
        self.assertEqual(self.snapshot(),before)

    def test_actual_export_boundary_called_with_exact_bytes_and_token_refusal(self):
        guard=self.stubs["export_guard"].permitted
        guard.reset_mock()
        status,head,body=self.response(self.url(self.p,self.c))
        self.assertEqual(status,200)
        guard.assert_called_once_with(body,extra=(TOKEN.decode(),))
        guard.return_value=False
        status,head,body=self.response(self.url(self.p,self.c))
        self.assertEqual(status,403);self.assertNotIn(b"FIRST selected",body)
        self.assert_private_headers(head,body)

    def test_reads_keep_anchor_exact_db_rows_and_ledger_no_mutation(self):
        before=self.snapshot()
        with patch.object(host,"write_anchor",side_effect=AssertionError("anchor publication")) as write, \
             patch.object(host,"connect",side_effect=AssertionError("writable connection")) as connect:
            for path in ("/api/projects","/api/projects/"+self.p,self.url(self.p),self.url(self.p,self.c)):
                self.assertEqual(self.response(path)[0],200)
            write.assert_not_called();connect.assert_not_called()
        self.assertEqual(self.snapshot(),before)

    def test_anchor_tamper_fixed_hold_no_data_and_no_repair(self):
        marker=self.f.marker.read_bytes()
        # Replace exact existing metadata digest with intentional invalid pin.
        record=json.loads(marker);record["metadata_sha256"]="0"*64
        tampered=json.dumps(record).encode()
        self.f.marker.write_bytes(tampered)
        before=self.f.marker.read_bytes()
        status,_,body=self.response(self.url(self.p,self.c))
        self.assertEqual(status,503);self.assertEqual(json.loads(body),{"error":"HOLD_DENIED"})
        self.assertNotIn(b"FIRST selected",body)
        self.assertEqual(self.f.marker.read_bytes(),before)

    def test_pairing_stop_latch_and_globals_unchanged(self):
        # New read neither resets global STOP nor accesses global services.
        h02.authority._STOP.set();self.f.latch.set()
        before=self.snapshot()
        self.assertEqual(self.response(self.url(self.p,self.c))[0],200)
        self.assertTrue(h02.authority._STOP.is_set());self.assertTrue(self.f.latch.is_set())
        self.assertEqual(self.snapshot(),before)
        engine=self.stubs["engine"]
        engine.public_missions=Mock(return_value=[{"id":"legacy-neutral"}])
        self.assertEqual(self.get("/api/missions"),(200,[{"id":"legacy-neutral"}]))
        engine.public_missions.assert_called_once_with()

    def test_owner_lock_loss_checked_before_read_and_no_other_store(self):
        key=str(self.f.profile)
        with profile_guard._LOCK:
            fd=profile_guard._HANDLES.pop(key)
        try:
            with patch.object(host,"read_transaction",side_effect=AssertionError("DB touched")) as tx:
                status,_,body=self.response(self.url(self.p,self.c))
                self.assertEqual((status,json.loads(body)),(503,{"error":"HOLD_DENIED"}))
                tx.assert_not_called()
            self.assertTrue(self.f.pin._failed)
        finally:
            with profile_guard._LOCK:profile_guard._HANDLES[key]=fd

    def test_protected_read_exit_failure_no_success_bytes_or_repair(self):
        before=self.snapshot();real=host.read_transaction
        @contextmanager
        def fail_after_read(*args,**kwargs):
            with real(*args,**kwargs) as db:yield db
            raise security_control.SecurityDenied("PRIVATE_READBACK_AMBIGUITY")
        with patch.object(host,"read_transaction",fail_after_read):
            status,_,body=self.response(self.url(self.p,self.c))
        self.assertEqual((status,json.loads(body)),(503,{"error":"HOLD_DENIED"}))
        self.assertNotIn(b"FIRST selected",body)
        self.assertNotIn(b"PRIVATE_READBACK_AMBIGUITY",body)
        self.assertEqual(self.snapshot(),before)
