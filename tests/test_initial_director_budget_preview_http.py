"""Actual socketless Handler and owned NZ418 fixture; no real listener."""
from contextlib import contextmanager, ExitStack
from dataclasses import replace
from io import BytesIO
from types import SimpleNamespace
import json
import threading
import unittest
from unittest.mock import Mock, patch

import app
import initial_director_budget_preview as initial
import initial_director_budget_preview_http as bridge
import adaptive_budget_snapshot as native
import adaptive_resource_budget as budget
import adaptive_budget_preview_http as continuation
import continuation_history_projection as history
import execution_authority as authority
import security_state as host
import security_control as sc
import storage_paths
import stop_signal
import test_initial_director_budget_preview as prior
import test_adaptive_budget_snapshot as fixture
import test_stop_admission as h02

TOKEN = b"synthetic-initial-token"
OTHER = "a"*32
MID = fixture.MID
HOLD = {"scope":"SYNTHETIC_FIXTURE","operational_authority":False,
        "status":"HOLD","reason":"UNCONFIRMED","preview":None}
P_ATTRS = ("_project_read_only_fixture","_project_create_conversation_fixture",
           "_project_append_note_fixture","_project_draft_fixture")


class InitialHTTPTests(unittest.TestCase):
    def setUp(self):
        self.server = SimpleNamespace()
        self.export = SimpleNamespace(permitted=Mock(return_value=True), diagnostic=lambda _: "synthetic diagnostic")
        for obj,key,value in ((app,"_session_token",TOKEN.decode()),(app,"export_guard",self.export),
                              (app,"_closing",False),(app,"OFFLINE_DEMO",False),
                              (authority,"_STOP",threading.Event())):
            p=patch.object(obj,key,value);p.start();self.addCleanup(p.stop)

    def bind(self, f=None):
        f = f or fixture.SnapshotTests.fixture(self)
        x = prior.InitialBudgetTests.binding(self,f)
        self.server._adaptive_budget_preview_fixture = x
        return f,x

    def request(self, mid=MID, *, token=TOKEN, path=None, host_header=b"localhost:8773", extra=b"", method=b"GET"):
        path = path or "/api/autonomous/"+mid+"/budget-preview"
        headers=b"Host: "+host_header+b"\r\n"
        if token is not None:headers+=b"X-Studio-Token: "+token+b"\r\n"
        wire=method+b" "+path.encode("ascii")+b" HTTP/1.1\r\n"+headers+extra+b"\r\n"
        h=app.Handler.__new__(app.Handler);h.request=h02.FakeSocket(wire)
        h.rfile=h.request.input;h.wfile=BytesIO();h.server=self.server
        h.client_address=("127.0.0.1",1);h.close_connection=True
        self.handler=h
        h.handle_one_request()
        raw=b"".join(h.request.sent)+h.wfile.getvalue()
        head,body=raw.split(b"\r\n\r\n",1)
        self.assertEqual(raw.count(b"HTTP/1."),1)
        self.assertIn(b"Content-Length: "+str(len(body)).encode()+b"\r\n",head+b"\r\n")
        return int(head.split(b" ",2)[1]),head,json.loads(body)

    @contextmanager
    def no_effect(self,f):
        before=f.state()
        with ExitStack() as stack:
            spies=[stack.enter_context(patch.object(obj,key,side_effect=AssertionError(key)))
                  for obj,key in ((host,"connect"),(host,"write_anchor"),(sc.SecurityControl,"reserve"),
                     (sc.SecurityControl,"dispatch"),(sc.SecurityControl,"register_grant"),
                     (storage_paths,"workspace_data"),(history,"project"))]
            yield
            for spy in spies:spy.assert_not_called()
        self.assertEqual(f.state(),before)

    def test_exact_initial_positive_real_once_and_no_effects(self):
        f,x=self.bind()
        with self.no_effect(f),patch.object(initial,"preview",wraps=initial.preview) as p, \
             patch.object(native,"project",wraps=native.project) as proj, \
             patch.object(budget,"evaluate",wraps=budget.evaluate) as ev:
            status,head,body=self.request(extra=b"Content-Length: 0\r\n")
            self.assertEqual(status,200)
            p.assert_called_once_with(x,mode="C_INITIAL",project_enabled=False,offline_demo=False,continuation_enabled=False)
            proj.assert_called_once();ev.assert_called_once()
        self.assertEqual(body,{"scope":"SYNTHETIC_FIXTURE","operational_authority":False,
            "status":"ADVISORY_CONTINUE","reason":"ADVISORY","preview":{
                "estimated_calls":1,"estimated_tokens":3208,"estimated_seconds":240,"soft_remaining":2,
                "hard_remaining":{"mission_steps":12,"mission_local":12,"mission_cloud":0,"mission_tool":10,
                "grant_actions":24,"grant_calls":12,"grant_tokens":393216,"project_steps":60,
                "project_local":60,"project_cloud":60,"project_tool":60,"project_actions":120,
                "project_calls":100,"project_tokens":3276800,"deadline_seconds":600}}})
        self.assertIn(b"Cache-Control: no-store",head)
        self.export.permitted.assert_called_once()
        encoded=json.dumps(body)
        for word in (MID,fixture.PROJECT,fixture.PRIVATE,str(f.path),x.permit.anchor_sha256,"route","account","window","snapshot","prompt","evidence"):
            self.assertNotIn(word,encoded)

    def test_default_unknown_wrong_mid_and_four_p_bindings(self):
        f,x=self.bind()
        with self.no_effect(f),patch.object(initial,"preview",side_effect=AssertionError("not allowed")) as p, \
             patch.object(native,"project",side_effect=AssertionError("not allowed")) as n:
            del self.server._adaptive_budget_preview_fixture
            self.assertEqual(self.request()[0],403)
            for bad in (None,object(),replace(x,permit=None)):
                self.server._adaptive_budget_preview_fixture=bad
                self.assertEqual(self.request()[0],403)
            self.server._adaptive_budget_preview_fixture=x
            self.assertEqual(self.request(OTHER)[0],404)
            for key in P_ATTRS:
                setattr(self.server,key,None)
                self.assertEqual(self.request()[0],403)
                delattr(self.server,key)
            p.assert_not_called();n.assert_not_called()

    def test_auth_origin_framing_offline_and_stop_before_projection(self):
        f,x=self.bind()
        with self.no_effect(f),patch.object(initial,"preview",side_effect=AssertionError("not allowed")) as p:
            with patch.object(app,"OFFLINE_DEMO",True):self.assertEqual(self.request()[0],403)
            with patch.object(app,"_closing",True):self.assertEqual(self.request()[0],503)
            for token in (None,b"wrong"):self.assertEqual(self.request(token=token)[0],403)
            self.assertEqual(self.request(host_header=b"other:8773")[0],400)
            for extra in (b"Origin: https://other\r\n",b"Sec-Fetch-Site: cross-site\r\n",
                          b"Content-Length: 1\r\n",b"Content-Length: 00\r\n",b"Content-Length: 0\r\nContent-Length: 0\r\n",
                          b"Transfer-Encoding:\r\n",b"Content-Encoding: gzip\r\n",b"Expect: 100-continue\r\n",
                          b"Content-Type: application/json\r\n",b"Host: localhost:8773\r\n",
                          b"Origin: http://localhost:8773\r\nOrigin: http://localhost:8773\r\n",
                          b"X-Studio-Token: synthetic-initial-token\r\n"):
                self.assertIn(self.request(extra=extra)[0],(400,403))
            for path in ("/api/autonomous/"+MID+"/budget-preview?x=1","/api/autonomous/"+OTHER.upper()+"/budget-preview"):
                self.assertEqual(self.request(path=path)[0],400)
            self.assertEqual(self.request(method=b"POST")[0],400)
            authority._STOP.set()
            status,_,body=self.request();self.assertEqual((status,body),(503,HOLD))
            p.assert_not_called()

    def test_foreign_stale_and_nonempty_real_history_hold_no_fallthrough(self):
        f,x=self.bind()
        other=fixture.SnapshotTests.fixture(self)
        stale=prior.InitialBudgetTests.binding(self,f,permit=replace(x.permit,now=fixture.NOW+31))
        for bad in (replace(x,owner=other),replace(x,proposal=replace(x.proposal,step=2)),stale):
            self.server._adaptive_budget_preview_fixture=bad
            with self.no_effect(f),patch.object(initial,"preview",wraps=initial.preview) as p, \
                 patch.object(native,"project",wraps=native.project) as n:
                status,_,body=self.request();self.assertEqual((status,body),(503,HOLD))
                p.assert_called_once();n.assert_not_called()
        f.seed_director();self.bind(f)
        with self.no_effect(f),patch.object(initial,"preview",wraps=initial.preview) as p, \
             patch.object(native,"project",wraps=native.project) as n,patch.object(budget,"evaluate",wraps=budget.evaluate) as ev:
            status,_,body=self.request();self.assertEqual((status,body),(503,HOLD))
            p.assert_called_once();n.assert_called_once();ev.assert_not_called()

    def test_malformed_adapter_result_all_counts_withheld(self):
        f,x=self.bind();actual=initial.preview
        for transform in (lambda r:dict(r,operational_authority=True),lambda r:dict(r,route="local"),
                lambda r:dict(r,preview=dict(r["preview"],soft_remaining=1)),
                lambda r:dict(r,preview=dict(r["preview"],estimated_tokens=True)),
                lambda r:dict(r,preview=dict(r["preview"],hard_remaining=dict(r["preview"]["hard_remaining"],mission_cloud=1))),
                lambda r:dict(r,preview=dict(r["preview"],hard_remaining=dict(r["preview"]["hard_remaining"],account=1)))):
            def bad(*a,**kw):
                result=actual(*a,**kw);self.assertEqual(result["status"],"ADVISORY_CONTINUE")
                return transform(result)
            with self.no_effect(f),patch.object(initial,"preview",side_effect=bad) as p, \
                 patch.object(budget,"evaluate",wraps=budget.evaluate) as ev:
                status,_,body=self.request();self.assertEqual((status,body),(503,HOLD))
                p.assert_called_once();ev.assert_called_once()

    def test_post_projection_binding_token_server_stop_drift(self):
        actual=initial.preview
        for kind in ("token","binding","server","stop","p","offline","closing"):
            with self.subTest(kind=kind),ExitStack() as stack:
                f,x=self.bind()
                def drift(*a,**kw):
                    r=actual(*a,**kw);self.assertEqual(r["status"],"ADVISORY_CONTINUE")
                    if kind=="token":stack.enter_context(patch.object(app,"_session_token","rotated"))
                    elif kind=="binding":self.server._adaptive_budget_preview_fixture=replace(x)
                    elif kind=="server":self.handler.server=SimpleNamespace(_adaptive_budget_preview_fixture=x)
                    elif kind=="stop":authority._STOP.set()
                    elif kind=="p":self.server._project_draft_fixture=None
                    elif kind=="offline":stack.enter_context(patch.object(app,"OFFLINE_DEMO",True))
                    elif kind=="closing":stack.enter_context(patch.object(app,"_closing",True))
                    return r
                try:
                    with self.no_effect(f),patch.object(initial,"preview",side_effect=drift) as p:
                        status,_,body=self.request();self.assertEqual((status,body),(503,HOLD));p.assert_called_once()
                finally:
                    authority._STOP.clear()
                    if hasattr(self.server,"_project_draft_fixture"):del self.server._project_draft_fixture

    def test_post_export_fence_and_existing_export_denial(self):
        for kind in ("token","binding","server","stop","p","marker","offline","closing","deny"):
            with self.subTest(kind=kind),ExitStack() as stack:
                f,x=self.bind()
                def export(data,extra):
                    self.assertIn(b'"estimated_tokens":3208',data)
                    if kind=="token":stack.enter_context(patch.object(app,"_session_token","rotated"))
                    elif kind=="binding":self.server._adaptive_budget_preview_fixture=replace(x)
                    elif kind=="server":self.handler.server=SimpleNamespace(_adaptive_budget_preview_fixture=x)
                    elif kind=="stop":authority._STOP.set()
                    elif kind=="p":self.server._project_read_only_fixture=None
                    elif kind=="marker":stop_signal.request(f.workspace)
                    elif kind=="offline":stack.enter_context(patch.object(app,"OFFLINE_DEMO",True))
                    elif kind=="closing":stack.enter_context(patch.object(app,"_closing",True))
                    return kind!="deny"
                spy=Mock(side_effect=export)
                stack.enter_context(patch.object(self.export,"permitted",spy))
                try:
                    with self.no_effect(f),patch.object(initial,"preview",wraps=initial.preview) as p:
                        status,_,body=self.request()
                        # Existing respond's post-export fence has a fixed
                        # error body; no positive bytes or partial counts.
                        if kind=="deny":self.assertEqual(status,403)
                        else:self.assertEqual((status,body),(503,{"error":"HOLD_DENIED"}))
                        self.assertNotIn("estimated_tokens",json.dumps(body))
                        spy.assert_called_once();p.assert_called_once()
                finally:
                    authority._STOP.clear()
                    if hasattr(self.server,"_project_read_only_fixture"):del self.server._project_read_only_fixture

if __name__=="__main__":
    unittest.main()
