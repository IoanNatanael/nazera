"""NZ462 actual C fixture projector through fake-wire private GET. No live port."""
from contextlib import contextmanager, ExitStack
from dataclasses import replace
from io import BytesIO
from types import SimpleNamespace
import json
import threading
import unittest
from unittest.mock import Mock, patch

import app
import adaptive_budget_preview_http as preview
import adaptive_resource_budget as b
import adaptive_budget_snapshot as native
import continuation_history_projection as ch
import security_control as sc
import security_state as host
import execution_authority as authority
import storage_paths
import test_continuation_history_projection as prior
import test_stop_admission as h02
from test_adaptive_budget_snapshot import MID,NOW,END

TOKEN=b"synthetic-budget-token"
OTHER="a"*32


class PreviewTests(unittest.TestCase):
    def setUp(self):
        self.h=prior.HistoryProjectionTests("test_C01_one_current_partial_next_director_exact_mapping_and_charges")
        self.h.setUp()
        self.server=SimpleNamespace()
        self.export=SimpleNamespace(permitted=Mock(return_value=True),diagnostic=lambda _: "synthetic diagnostic")
        for obj,key,value in ((app,"_session_token",TOKEN.decode()),(app,"export_guard",self.export),
                              (authority,"_STOP",threading.Event()),(app,"OFFLINE_DEMO",False)):
            p=patch.object(obj,key,value);p.start();self.addCleanup(p.stop)

    def bind(self,f,args):
        binding=preview._bind_fixture(f,*args)
        self.server._adaptive_budget_preview_fixture=binding
        return binding

    def request(self,mid=MID,*,token=TOKEN,path=None,host_header=b"localhost:8773",extra=b"",method=b"GET"):
        path=path or "/api/autonomous/"+mid+"/budget-preview"
        headers=b"Host: "+host_header+b"\r\n"
        if token is not None:headers+=b"X-Studio-Token: "+token+b"\r\n"
        wire=method+b" "+path.encode("ascii")+b" HTTP/1.1\r\n"+headers+extra+b"\r\n"
        h=app.Handler.__new__(app.Handler);h.request=h02.FakeSocket(wire)
        h.rfile=h.request.input;h.wfile=BytesIO();h.server=self.server
        h.client_address=("127.0.0.1",1);h.close_connection=True
        h.handle_one_request()
        raw=b"".join(h.request.sent)+h.wfile.getvalue()
        head,body=raw.split(b"\r\n\r\n",1)
        return int(head.split(b" ",2)[1]),head,json.loads(body)

    @contextmanager
    def no_effect(self,f):
        before=f.state()
        with ExitStack() as stack:
            spies=[]
            for obj,name in ((host,"connect"),(host,"write_anchor"),(sc.SecurityControl,"reserve"),
                (sc.SecurityControl,"dispatch"),(sc.SecurityControl,"register_grant"),
                (storage_paths,"workspace_data")):
                spies.append(stack.enter_context(patch.object(obj,name,side_effect=AssertionError("forbidden effect"))))
            yield
            for spy in spies:spy.assert_not_called()
        self.assertEqual(f.state(),before)

    def check_shape(self,body):
        self.assertEqual(set(body),{"scope","operational_authority","status","reason","preview"})
        self.assertEqual(body["scope"],"SYNTHETIC_FIXTURE")
        self.assertIs(body["operational_authority"],False)
        if body["preview"] is not None:
            v=body["preview"]
            self.assertEqual(set(v),{"estimated_calls","estimated_tokens","estimated_seconds","soft_remaining","hard_remaining"})
            self.assertEqual(set(v["hard_remaining"]),{f[0] for f in preview._HARD_FIELDS})
            for value in v["hard_remaining"].values():self.assertIs(type(value),int)
        raw=json.dumps(body)
        for word in (MID,"synthetic-model","route","account","window","sha256","evidence_refs","prompt","artifact","checkpoint","PRIVATE","local-model","fixture-a"):
            self.assertNotIn(word,raw)

    def test_one_partial_exact_estimate_and_residual(self):
        with self.h.fixture() as f:
            args,_=self.h.inputs(f,[self.h.add(f,1)]);self.bind(f,args)
            with self.no_effect(f),patch.object(ch,"project",wraps=ch.project) as proj, \
                    patch.object(b,"evaluate",wraps=b.evaluate) as ev,patch.object(host,"read_transaction",wraps=host.read_transaction) as reads:
                status,head,body=self.request()
                self.assertEqual(status,200);proj.assert_called_once_with(f,*args);self.assertEqual(ev.call_count,1);self.assertEqual(reads.call_count,3)
            self.check_shape(body);self.assertEqual((body["status"],body["reason"]),("ADVISORY_CONTINUE","ADVISORY"))
            v=body["preview"];p=args[-1]
            self.assertEqual((v["estimated_calls"],v["estimated_tokens"],v["estimated_seconds"],v["soft_remaining"]),
                (1,max(1,(p.input_bytes*2+4)//5+64)+3000+p.overhead_tokens,240,1))
            self.assertEqual(v["hard_remaining"],{"mission_steps":11,"mission_local":10,"mission_cloud":0,"mission_tool":10,
                "grant_actions":22,"grant_calls":10,"grant_tokens":10*32768,"project_steps":11,"project_local":10,
                "project_cloud":0,"project_tool":10,"project_actions":22,"project_calls":10,"project_tokens":10*32768,"deadline_seconds":END-NOW})
            self.assertIn(b"Cache-Control: no-store",head);self.export.permitted.assert_called_once()

    def test_two_partials_director_overhead_soft_zero(self):
        with self.h.fixture() as f:
            args,_=self.h.inputs(f,[self.h.add(f,1),self.h.add(f,2)]);self.bind(f,args)
            with self.no_effect(f),patch.object(ch,"project",wraps=ch.project) as proj,patch.object(b,"evaluate",wraps=b.evaluate) as ev:
                status,_,body=self.request();self.assertEqual(status,200);proj.assert_called_once();ev.assert_called_once()
            self.check_shape(body);v=body["preview"];self.assertEqual(body["status"],"ADVISORY_CONTINUE")
            self.assertEqual(v["soft_remaining"],0);self.assertEqual(v["estimated_calls"],1)
            h=v["hard_remaining"];self.assertEqual((h["mission_steps"],h["mission_local"],h["grant_actions"],h["grant_calls"],h["grant_tokens"],
                h["project_actions"],h["project_calls"],h["project_tokens"]),(10,8,20,8,8*32768,20,8,8*32768))

    def test_hard_cap_partial_hold_counts_no_actionable_estimate(self):
        with self.h.fixture() as f:
            items=[self.h.add(f,1),self.h.add(f,2)]
            cap=b.ProjectLimit(12,4,0,10,24,4,4*32768,600,END)
            args,_=self.h.inputs(f,items,project_limit=cap);self.bind(f,args)
            with self.no_effect(f),patch.object(ch,"project",wraps=ch.project) as proj,patch.object(b,"evaluate",wraps=b.evaluate) as ev:
                status,_,body=self.request();self.assertEqual(status,200);proj.assert_called_once();ev.assert_called_once()
            self.check_shape(body);self.assertEqual((body["status"],body["reason"]),("PARTIAL_HOLD","HARD_CAP"))
            v=body["preview"];self.assertEqual((v["estimated_calls"],v["estimated_tokens"],v["estimated_seconds"],v["soft_remaining"]),(None,None,None,0))
            self.assertEqual(v["hard_remaining"]["project_calls"],0);self.assertEqual(v["hard_remaining"]["project_tokens"],0)

    def test_default_wrong_foreign_binding_and_project_mode_before_projection(self):
        with self.h.fixture() as f:
            args,_=self.h.inputs(f,[self.h.add(f,1)]);binding=self.bind(f,args)
            with self.no_effect(f),patch.object(ch,"project",side_effect=AssertionError("projector entered")) as proj, \
                 patch.object(host,"read_transaction",side_effect=AssertionError("protected read")) as read:
                for candidate in (None,object(),replace(binding,mission_id=OTHER),replace(binding,owner=object())):
                    self.server._adaptive_budget_preview_fixture=candidate
                    self.assertEqual(self.request()[0],403)
                self.server._adaptive_budget_preview_fixture=binding
                self.assertEqual(self.request(OTHER)[0],404)
                for key in ("_project_read_only_fixture","_project_create_conversation_fixture","_project_append_note_fixture"):
                    setattr(self.server,key,object());self.assertEqual(self.request()[0],403);delattr(self.server,key)
                proj.assert_not_called();read.assert_not_called()
            # A different real cooperating fixture owner cannot reuse the
            # first fixture's independent permit, even with same mission ID.
            with self.h.fixture() as other:
                other_before=other.state()
                self.server._adaptive_budget_preview_fixture=replace(binding,owner=other)
                with self.no_effect(f),patch.object(ch,"project",wraps=ch.project) as proj, \
                        patch.object(host,"read_transaction",side_effect=AssertionError("foreign protected read")) as read:
                    status,_,body=self.request();proj.assert_called_once();read.assert_not_called()
                self.assertEqual((status,body["reason"],body["preview"]),(503,"FIXTURE_IDENTITY",None))
                self.assertEqual(other.state(),other_before)

    def test_framing_offline_auth_and_stop_before_and_after(self):
        with self.h.fixture() as f:
            args,_=self.h.inputs(f,[self.h.add(f,1)]);self.bind(f,args)
            with self.no_effect(f),patch.object(ch,"project",side_effect=AssertionError("projector entered")) as proj:
                with patch.object(app,"OFFLINE_DEMO",True):self.assertEqual(self.request()[0],403)
                for token in (None,b"wrong"):self.assertEqual(self.request(token=token)[0],403)
                self.assertEqual(self.request(host_header=b"other:8773")[0],400)
                for extra in (b"Content-Length: 1\r\n",b"Content-Length: 00\r\n",b"Content-Length: 0\r\nContent-Length: 0\r\n",
                    b"Transfer-Encoding:\r\n",b"Content-Encoding: gzip\r\n",b"Expect: 100-continue\r\n",b"Content-Type: application/json\r\n",
                    b"Host: localhost:8773\r\n",b"Origin: http://localhost:8773\r\nOrigin: http://localhost:8773\r\n",
                    b"X-Studio-Token: synthetic-budget-token\r\n"):
                    self.assertIn(self.request(extra=extra)[0],(400,403))
                for path in ("/api/autonomous/"+MID+"/budget-preview?x=1","/api/autonomous/"+OTHER.upper()+"/budget-preview"):
                    self.assertEqual(self.request(path=path)[0],400)
                self.assertEqual(self.request(method=b"POST")[0],400)
                authority._STOP.set();status,_,body=self.request()
                self.assertEqual((status,body["reason"],body["preview"]),(503,"STOP",None));proj.assert_not_called()
        # Separate real fixture with a fresh actual event: STOP after projector.
        with patch.object(authority,"_STOP",threading.Event()),self.h.fixture() as f:
            args,_=self.h.inputs(f,[self.h.add(f,1)]);self.bind(f,args)
            actual=ch.project
            def stop_after(*a):
                result=actual(*a);authority._STOP.set();return result
            with self.no_effect(f),patch.object(ch,"project",side_effect=stop_after) as proj:
                status,_,body=self.request();proj.assert_called_once()
            self.assertEqual((status,body["reason"],body["preview"]),(503,"STOP",None))

    def test_stale_receipt_and_final_readback_hold_null(self):
        with self.h.fixture() as f:
            items=[self.h.add(f,1)]
            args,_=self.h.inputs(f,items,permit=f.permit(as_of=NOW-31));self.bind(f,args)
            with self.no_effect(f),patch.object(ch,"project",wraps=ch.project) as proj,patch.object(b,"evaluate",wraps=b.evaluate) as ev:
                status,_,body=self.request();proj.assert_called_once();ev.assert_not_called()
            self.assertEqual((status,body["reason"],body["preview"]),(503,"STALE",None));self.check_shape(body)
            args,_=self.h.inputs(f,items,witnesses_change=lambda ws:(replace(ws[0],artifact_inventory_sha256="b"*64),))
            self.bind(f,args)
            with self.no_effect(f),patch.object(ch,"project",wraps=ch.project) as proj,patch.object(b,"evaluate",wraps=b.evaluate) as ev:
                status,_,body=self.request();proj.assert_called_once();ev.assert_not_called()
            self.assertEqual((status,body["reason"],body["preview"]),(503,"ARTIFACT",None));self.check_shape(body)
            args,_=self.h.inputs(f,items);self.bind(f,args)
            real=host.read_transaction;calls=[]
            @contextmanager
            def lose_final(*a,**kw):
                calls.append(1)
                if len(calls)==3:raise sc.SecurityDenied("synthetic readback loss")
                with real(*a,**kw) as db:yield db
            with self.no_effect(f),patch.object(host,"read_transaction",lose_final),patch.object(ch,"project",wraps=ch.project) as proj:
                status,_,body=self.request();proj.assert_called_once()
            self.assertEqual(len(calls),3)
            self.assertEqual((status,body["reason"],body["preview"]),(503,"READBACK",None));self.check_shape(body)

    def test_malformed_result_withholds_all_counts(self):
        with self.h.fixture() as f:
            args,_=self.h.inputs(f,[self.h.add(f,1)]);self.bind(f,args);actual=ch.project
            def malformed(*a):
                result=actual(*a);return replace(result,decision=replace(result.decision,estimated_tokens=True))
            with self.no_effect(f),patch.object(ch,"project",side_effect=malformed) as proj:
                status,_,body=self.request();proj.assert_called_once()
            self.assertEqual((status,body["status"],body["preview"]),(503,"HOLD",None));self.check_shape(body)
