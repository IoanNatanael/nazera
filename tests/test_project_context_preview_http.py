"""Actual socketless Handler with NZ464 independent context fixture."""
from contextlib import contextmanager, ExitStack
from dataclasses import replace
from io import BytesIO
from types import SimpleNamespace
import json
import unittest
from unittest.mock import Mock, patch

import app
import execution_authority as authority
import export_guard
import project_context_packet as cp
import project_context_preview_http as bridge
import project_memory_scope as pm
import project_read_only_http as read_http
import security_state as host
import skill_registry as reg
import test_project_context_packet as prior
from test_stop_admission import FakeSocket

TOKEN=b"synthetic-context-token"
HOLD={"scope":"SYNTHETIC_FIXTURE","operational_authority":False,"status":"HOLD",
      "actual_token_count":"UNKNOWN","preview":None}


class ContextHTTPTests(unittest.TestCase):
    def setUp(self):
        self.h=prior.PacketTests("test_exact_project_hits_one_reviewed_skill_and_budget")
        self.h.setUp()
        self.addCleanup(self.h.doCleanups);self.addCleanup(self.h.tearDown)
        self.server=SimpleNamespace()
        self.export=Mock(side_effect=lambda raw,extra=():not export_guard.contains_secret(raw,set(extra)|{
            "SENSITIVE_FIXTURE_SENTINEL","SYNTHETIC_KNOWN_SECRET"}))
        for obj,key,value in ((app,"_session_token",TOKEN.decode()),(app,"_closing",False),
                             (app,"OFFLINE_DEMO",False),(export_guard,"permitted",self.export),
                             (export_guard,"diagnostic",lambda _: "synthetic diagnostic")):
            p=patch.object(obj,key,value);p.start();self.addCleanup(p.stop)

    @contextmanager
    def fixture(self):
        with self.h.h.fixture() as o,patch.object(authority,"_STOP",o.f.latch):
            args,entries=self.h.prepared(o)
            read=read_http._bind_fixture(o.store)
            x=bridge._bind_fixture(read,*args)
            self.server._project_read_only_fixture=read
            self.server._project_context_preview_fixture=x
            yield o,x,args,entries

    def request(self,p=None,c=None,*,path=None,token=TOKEN,host_header=b"localhost:8773",extra=b"",method=b"GET",raw_html=False):
        path=path or "/api/projects/"+p+"/conversations/"+c+"/context-preview"
        headers=b"Host: "+host_header+b"\r\n"
        if token is not None:headers+=b"X-Studio-Token: "+token+b"\r\n"
        wire=method+b" "+path.encode("ascii")+b" HTTP/1.1\r\n"+headers+extra+b"\r\n"
        h=app.Handler.__new__(app.Handler);h.request=FakeSocket(wire)
        h.rfile=h.request.input;h.wfile=BytesIO();h.server=self.server
        h.client_address=("127.0.0.1",1);h.close_connection=True;self.handler=h
        h.handle_one_request()
        raw=b"".join(h.request.sent)+h.wfile.getvalue()
        head,body=raw.split(b"\r\n\r\n",1)
        self.assertEqual(raw.count(b"HTTP/1."),1)
        self.assertIn(b"Content-Length: "+str(len(body)).encode()+b"\r\n",head+b"\r\n")
        return int(head.split(b" ",2)[1]),head,body if raw_html else json.loads(body)

    @contextmanager
    def no_effect(self,o):
        before=o.state()
        with ExitStack() as stack:
            spies=[stack.enter_context(patch.object(obj,key,side_effect=AssertionError(key)))
                  for obj,key in ((host,"connect"),(host,"write_anchor"),(o.store,"_view"),
                                  (o.store,"_messages"),(o.store,"save_draft"),(o.store,"append_message"))]
            yield
            for spy in spies:spy.assert_not_called()
        self.assertEqual(o.state(),before)

    def test_exact_positive_only_public_metadata_and_no_effects(self):
        with self.fixture() as (o,x,args,entries):
            with self.no_effect(o),patch.object(cp,"compose",wraps=cp.compose) as compose, \
                 patch.object(pm,"project_memory_search",wraps=pm.project_memory_search) as search, \
                 patch.object(reg,"select",wraps=reg.select) as select:
                status,head,body=self.request(o.p,o.c,extra=b"Content-Length: 0\r\n")
                self.assertEqual(status,200)
                compose.assert_called_once();search.assert_called_once();select.assert_called_once()
                self.assertEqual(compose.call_args.args,tuple(args))
            self.assertIn(b"Cache-Control: no-store",head)
            self.assertEqual(body,{"scope":"SYNTHETIC_FIXTURE","operational_authority":False,
                "status":"SYNTHETIC_DATA_ONLY","actual_token_count":"UNKNOWN","preview":{
                    "memory_hit_count":3,"skill_id":"evidence-validation","memory_token_upper_bound":192,
                    "skill_token_upper_bound":96,"context_window":1024,"occupied":256,"generation_reserve":128,
                    "framing_reserve":16,"combined_token_upper_bound":688,"fits_context_window":True}})
            raw=json.dumps(body)
            for hidden in (o.p,o.c,o.q,o.d,str(o.path),x.permit.memory_file_sha256,args[4],
                           "same approved text","tie selected","FOREIGN_PRIVATE_SENTINEL","content_sha256","score",
                           prior.ENTRY["text"],TOKEN.decode()):
                self.assertNotIn(hidden,raw)
            self.export.assert_called_once()

    def test_wrong_route_target_before_owner_and_actual_wrong_composite_before_content(self):
        with self.fixture() as (o,x,args,entries):
            with self.no_effect(o),patch.object(o,"project_store",side_effect=AssertionError("owner")) as owner, \
                 patch.object(cp,"compose",side_effect=AssertionError("compose")) as compose, \
                 patch.object(o.roots,"recheck",side_effect=AssertionError("root")) as root:
                for p,c in ((o.q,o.c),(o.p,o.d),("f"*32,o.c),(o.p,"f"*32)):
                    self.assertEqual(self.request(p,c)[0],404)
                owner.assert_not_called();compose.assert_not_called();root.assert_not_called()
            p=o.permit(o.p,entries,o.d)
            wrong=prior.issued(o,p)
            self.server._project_context_preview_fixture=bridge._bind_fixture(x.read,*wrong)
            with self.no_effect(o),patch.object(o.roots,"recheck",side_effect=AssertionError("root")) as root, \
                 patch.object(pm,"_memory_path",side_effect=AssertionError("memory")) as mem, \
                 patch.object(cp,"compose",side_effect=AssertionError("compose")) as compose:
                self.assertEqual(self.request(o.p,o.d)[0],404)
                root.assert_not_called();mem.assert_not_called();compose.assert_not_called()

    def test_default_mismatched_read_owner_stop_offline_and_c_orphans(self):
        with self.fixture() as (o,x,args,entries),self.h.h.fixture() as other:
            with self.no_effect(o),patch.object(cp,"compose",side_effect=AssertionError("compose")) as compose:
                del self.server._project_context_preview_fixture;self.assertEqual(self.request(o.p,o.c)[0],403)
                for bad in (None,object(),replace(x,permit=None)):
                    self.server._project_context_preview_fixture=bad;self.assertEqual(self.request(o.p,o.c)[0],403)
                self.server._project_context_preview_fixture=x
                self.server._project_read_only_fixture=replace(x.read)
                self.assertEqual(self.request(o.p,o.c)[0],503)
                self.server._project_read_only_fixture=x.read
                self.server._project_context_preview_fixture=replace(x,owner=other)
                self.assertEqual(self.request(o.p,o.c)[0],503)
                self.server._project_context_preview_fixture=x
                self.server._adaptive_budget_preview_fixture=None
                self.assertEqual(self.request(o.p,o.c)[0],403)
                del self.server._adaptive_budget_preview_fixture
                with patch.object(app,"OFFLINE_DEMO",True):self.assertEqual(self.request(o.p,o.c)[0],403)
                with patch.object(app,"_closing",True):self.assertEqual(self.request(o.p,o.c)[0],503)
                authority._STOP.set();self.assertEqual(self.request(o.p,o.c)[0],503);authority._STOP.clear()
                # Orphan context attribute, including None, independently excludes all C.
                del self.server._project_read_only_fixture;self.server._project_context_preview_fixture=None
                self.server._adaptive_budget_preview_fixture=object()
                self.assertEqual(self.request(path="/api/autonomous/"+"a"*32+"/budget-preview")[0],403)
                _,_,html=self.request(path="/",token=None,raw_html=True)
                self.assertNotIn(b'data-budget-preview-fixture="1"',html)
                compose.assert_not_called()

    def test_wire_auth_and_framing_before_compose(self):
        with self.fixture() as (o,x,args,entries):
            with self.no_effect(o),patch.object(cp,"compose",side_effect=AssertionError("compose")) as compose:
                for token in (None,b"wrong"):self.assertEqual(self.request(o.p,o.c,token=token)[0],403)
                self.assertEqual(self.request(o.p,o.c,host_header=b"other:8773")[0],400)
                for extra in (b"Origin: https://other\r\n",b"Sec-Fetch-Site: cross-site\r\n",
                    b"Content-Length: 1\r\n",b"Content-Length: 00\r\n",b"Content-Length: 0\r\nContent-Length: 0\r\n",
                    b"Transfer-Encoding:\r\n",b"Content-Encoding: gzip\r\n",b"Expect: 100-continue\r\n",
                    b"Content-Type: application/json\r\n",b"Host: localhost:8773\r\n",
                    b"Origin: http://localhost:8773\r\nOrigin: http://localhost:8773\r\n",
                    b"X-Studio-Token: synthetic-context-token\r\n"):
                    self.assertIn(self.request(o.p,o.c,extra=extra)[0],(400,403))
                path="/api/projects/"+o.p+"/conversations/"+o.c+"/context-preview"
                for bad in (path+"?q=anything",path+"/",path.replace(o.c,o.c.upper())):
                    self.assertEqual(self.request(path=bad)[0],400)
                self.assertEqual(self.request(o.p,o.c,method=b"POST")[0],400)
                compose.assert_not_called()

    def test_malformed_overbound_result_and_no_fallback(self):
        with self.fixture() as (o,x,args,entries):
            actual=cp.compose
            for transform in (lambda r:replace(r,operational_authority=True),
                lambda r:replace(r,memory_token_upper_bound=True),lambda r:replace(r,context_window=512),
                lambda r:replace(r,occupied=900),lambda r:replace(r,skill=replace(r.skill,skill_id="python-review")),
                lambda r:replace(r,memory=replace(r.memory,hits=(r.memory.hits[0],)*3)),
                lambda r:replace(r,memory=replace(r.memory,hits=(replace(r.memory.hits[0],text="different"),*r.memory.hits[1:]))),
                lambda r:cp.ContextHold()):
                def bad(*a):
                    result=actual(*a);self.assertIs(type(result),cp.ContextPacket);return transform(result)
                with self.no_effect(o),patch.object(cp,"compose",side_effect=bad) as compose, \
                     patch.object(pm,"project_memory_search",wraps=pm.project_memory_search) as search, \
                     patch.object(reg,"select",wraps=reg.select) as select:
                    status,_,body=self.request(o.p,o.c);self.assertEqual((status,body),(503,HOLD))
                    compose.assert_called_once();search.assert_called_once();select.assert_called_once()

    def test_post_compose_session_owner_pin_stop_drift(self):
        actual=cp.compose
        for kind in ("token","binding","read","server","stop","approval","owner","root","c"):
            with self.subTest(kind=kind),self.fixture() as (o,x,args,entries),ExitStack() as stack:
                def drift(*a):
                    result=actual(*a);self.assertIs(type(result),cp.ContextPacket)
                    if kind=="token":stack.enter_context(patch.object(app,"_session_token","rotated"))
                    elif kind=="binding":self.server._project_context_preview_fixture=replace(x)
                    elif kind=="read":self.server._project_read_only_fixture=replace(x.read)
                    elif kind=="server":self.handler.server=SimpleNamespace(_project_read_only_fixture=x.read,_project_context_preview_fixture=x)
                    elif kind=="stop":authority._STOP.set()
                    elif kind=="approval":args[0].approval=replace(args[2],approval_id="f"*32)
                    elif kind=="owner":o.approved=None
                    elif kind=="root":o.roots.missing=True
                    elif kind=="c":self.server._adaptive_budget_preview_fixture=None
                    return result
                try:
                    with self.no_effect(o),patch.object(cp,"compose",side_effect=drift) as compose, \
                         patch.object(pm,"project_memory_search",wraps=pm.project_memory_search) as search:
                        status,_,body=self.request(o.p,o.c)
                        self.assertEqual((status,body),(503,HOLD));compose.assert_called_once();search.assert_called_once()
                finally:
                    authority._STOP.clear()
                    if hasattr(self.server,"_adaptive_budget_preview_fixture"):del self.server._adaptive_budget_preview_fixture

    def test_after_http_export_final_fence_and_existing_denial(self):
        for kind in ("token","binding","read","stop","approval","root","c","deny"):
            with self.subTest(kind=kind),self.fixture() as (o,x,args,entries),ExitStack() as stack:
                def export(raw,extra):
                    self.assertIn(b'"combined_token_upper_bound":688',raw)
                    self.assertNotIn(b"same approved text",raw)
                    if kind=="token":stack.enter_context(patch.object(app,"_session_token","rotated"))
                    elif kind=="binding":self.server._project_context_preview_fixture=replace(x)
                    elif kind=="read":self.server._project_read_only_fixture=replace(x.read)
                    elif kind=="stop":authority._STOP.set()
                    elif kind=="approval":args[0].approval=replace(args[2],approval_id="f"*32)
                    elif kind=="root":o.roots.missing=True
                    elif kind=="c":self.server._adaptive_budget_preview_fixture=None
                    return kind!="deny"
                spy=Mock(side_effect=export)
                stack.enter_context(patch.object(export_guard,"permitted",spy))
                try:
                    with self.no_effect(o),patch.object(cp,"compose",wraps=cp.compose) as compose, \
                         patch.object(pm,"project_memory_search",wraps=pm.project_memory_search) as search:
                        status,_,body=self.request(o.p,o.c)
                        if kind=="deny":self.assertEqual(status,403)
                        else:self.assertEqual((status,body),(503,{"error":"HOLD_DENIED"}))
                        self.assertNotIn("preview",body);compose.assert_called_once();search.assert_called_once()
                        spy.assert_called_once()
                finally:
                    authority._STOP.clear()
                    if hasattr(self.server,"_adaptive_budget_preview_fixture"):del self.server._adaptive_budget_preview_fixture


if __name__=="__main__":
    unittest.main()
