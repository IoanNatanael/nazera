"""NZ482: real protected disposable mode2 store, actual socketless HTTP wire."""
from contextlib import ExitStack
from dataclasses import replace
import json
from io import BytesIO
from pathlib import Path
import tempfile
import threading
import unittest
from unittest.mock import patch

import test_stop_admission as h02
import test_project_read_only_http as fixtures
from test_project_metadata_bounds import BoundedFixture
from project_scope import RootProof, ScopeError, Store, MAX_PROJECTS
from project_native_transaction_owner import ProtectedFixtureStore
import project_read_only_http as read_http
import project_fixture_register_http as register
import security_state as host
import execution_authority as authority
import restricted_policy

TOKEN = fixtures.TOKEN.decode()
SLOT = "8"*32
GEN = "7"*32

def entry(key,oid=None,parents=("volume",),ids=("v:root",)):
    return register.RootEntry(object(),RootProof("synthetic:"+key,key,oid or "v:"+key,parents,ids,"VERIFIED"))


class Owner(register.RegistrationOwner):
    """Independently observed synthetic host state, no browser-derived proof."""
    def __init__(self,test,read,verifier,exclusions,selected):
        super().__init__()
        self.test=test
        self.read=read
        self.verifier=verifier
        self.exclusions=exclusions
        self.selected=selected
        self.generation=GEN
        self.slot=SLOT
        self.token=TOKEN
        self.server=test.server
        self.approval=self.observe()

    def approved(self):
        return self.approval

    def observe(self):
        return register.Selection(self,self.server,self.token,self.generation,self.read,
            self.read.store._lease,self.test.f.observe(),self.verifier,self.verifier.entries,
            self.exclusions,self.selected,self.slot)


class RegistrationTests(unittest.TestCase):
    wire=fixtures.ProjectReadOnlyTests.wire
    response=fixtures.ProjectReadOnlyTests.response
    get=fixtures.ProjectReadOnlyTests.get
    snapshot=fixtures.ProjectReadOnlyTests.snapshot

    def setUp(self):
        h02.StopAdmission.setUp(self)
        self.addCleanup(__import__("sys").modules.pop,"app",None)
        self.tmp=tempfile.TemporaryDirectory(prefix="nz411-")
        self.f=BoundedFixture(Path(self.tmp.name))
        def clean():
            self.f.close();self.tmp.cleanup();host.retire_bounded_fixture(self.f.pin)
        self.addCleanup(clean)
        self.f.enable()
        p=patch.object(authority,"_STOP",self.f.latch);p.start();self.addCleanup(p.stop)

    def bind(self,case="normal",count=2):
        a,b=entry("alpha"),entry("beta")
        excl=entry("excluded")
        r=entry("fresh")
        if case=="peer":r=entry("alias",a.proof.object_identity)
        if case=="ancestor":r=entry("alpha/child",parents=("volume","alpha"),ids=("v:root","v:alpha"))
        if case=="excluded":r=entry("excluded/child",parents=("volume","excluded"),ids=("v:root","v:excluded"))
        if case=="duplicate":r=a
        others=(a,b)+tuple(entry("extra"+str(i)) for i in range(count-2))
        entries=others+((r,) if r is not a else ())+(excl,)
        self.fresh=tuple(x.proof for x in entries)
        self.root_reads=0
        def observations():
            self.root_reads+=1
            return self.fresh
        verifier=register.FixedFixtureVerifier(entries,observations)
        exclusions=(excl.proof,)
        self.store=ProtectedFixtureStore(self.f.pin,verifier,exclusions)
        for i,x in enumerate(others):
            self.store.create_project("Same name" if i==0 else "Peer",x.selection)
        self.read=read_http._bind_fixture(self.store)
        self.server._project_read_only_fixture=self.read
        self.owner=Owner(self,self.read,verifier,exclusions,r)
        self.binding=register._bind_fixture(self.owner,self.read,self.server,TOKEN)
        self.server._project_register_fixture=self.binding
        self.r=r

    def post(self,body=None,extra=None,path="/api/projects",**kw):
        if body is None:body=json.dumps({"name":" Same name ","slot":SLOT}).encode()
        if extra is None:extra=b"Content-Type: application/json\r\nContent-Length: "+str(len(body)).encode()+b"\r\n"
        status,_,raw=self.response(path,method=b"POST",body=body,extra=extra,**kw)
        return status,json.loads(raw)

    def slot(self,**kw):
        return self.get(register.SLOT_PATH,**kw)

    def test_01_positive_exact_readback_no_query_get(self):
        self.bind()
        before=self.snapshot();reads=self.root_reads
        with patch.object(host,"read_transaction",side_effect=AssertionError("GET DB")) as rd, \
             patch.object(host,"connect",side_effect=AssertionError("GET writer")) as wr:
            self.assertEqual(self.slot(),(200,{"slots":[{"slot":SLOT,"label":register.LABEL}]}))
            rd.assert_not_called();wr.assert_not_called()
        self.assertEqual(self.root_reads,reads)
        orig=Store.create_project
        with patch.object(Store,"create_project",autospec=True,side_effect=orig) as write:
            status,j=self.post()
            self.assertEqual(status,200)
            write.assert_called_once_with(self.store,"Same name",self.r.selection)
        p=j["project"]
        self.assertEqual(set(p),{"id","name","root_status"})
        self.assertEqual(p["name"],"Same name")
        self.assertEqual(p["root_status"],"VERIFIED")
        after=self.snapshot()
        self.assertEqual(before[1].ledger_sha256,after[1].ledger_sha256)
        self.assertNotEqual(before[1].metadata_sha256,after[1].metadata_sha256)
        self.assertEqual(set(after[2][1])-set(before[2][1]),{(p["id"],p["name"],self.r.proof.canonical_path,self.r.proof.canonical_key,self.r.proof.object_identity)})
        self.assertEqual(before[2][2:],after[2][2:])
        self.assertEqual(self.get("/api/projects/"+p["id"]),(200,j))
        self.assertEqual(self.get("/api/projects/"+p["id"]+"/conversations"),(200,{"conversations":[]}))
        self.assertEqual(self.slot(),(200,{"slots":[]}))
        self.assertEqual(self.post(),(409,{"error":"CONFLICT"}))

    def test_02_modes_auth_framing_no_effect(self):
        self.bind();before=self.snapshot()
        with patch.object(Store,"create_project",side_effect=AssertionError("writer")) as write, \
             patch.object(host,"read_transaction",side_effect=AssertionError("DB")) as rd:
            for x in (None,self.read,object(),replace(self.binding)):
                self.server._project_register_fixture=x
                self.assertEqual(self.post()[0],403)
            self.server._project_register_fixture=self.binding
            # Actual mode1 pin cannot be used even if a stale prior binding is present.
            with patch.object(self.f.pin,"_mode",1):
                self.assertEqual(self.post()[0],403)
            with patch.object(self.store,"_verifier",object()):
                self.assertEqual(self.post()[0],403)
            with patch.object(self.store,"_exclusions",()):
                self.assertEqual(self.post()[0],403)
            self.server._project_read_only_fixture=replace(self.read)
            self.assertEqual(self.post()[0],403)
            self.server._project_read_only_fixture=self.read
            self.server._adaptive_budget_preview_fixture=None
            self.assertEqual(self.post()[0],403);self.assertEqual(self.slot()[0],403)
            self.assertEqual(self.get("/api/autonomous/"+("1"*32)+"/budget-preview")[0],403)
            # Orphan registration attribute alone still blocks C GET and marker.
            del self.server._project_read_only_fixture
            self.server._project_register_fixture=None
            self.assertEqual(self.get("/api/autonomous/"+("1"*32)+"/budget-preview")[0],403)
            self.stubs["engine"].ROOT=Path(__file__).resolve().parents[1]
            self.assertNotIn('data-budget-preview-fixture=',self.app.render_index(self.server))
            self.server._project_read_only_fixture=self.read
            self.server._project_register_fixture=self.binding
            del self.server._adaptive_budget_preview_fixture
            for obj,key in ((self.app,"OFFLINE_DEMO"),(self.app,"_closing")):
                with patch.object(obj,key,True):self.assertEqual(self.post()[0],403)
            with patch.object(restricted_policy,"RESTRICTED_SESSION",False):self.assertEqual(self.post()[0],403)
            for token in (None,b"wrong"):self.assertEqual(self.post(token=token)[0],403)
            self.assertEqual(self.post(host_header=b"other:8773")[0],400)
            for extra in (b"Content-Length: 01\r\n",b"Content-Length: 9999\r\nContent-Type: application/json\r\n",
                          b"Content-Length: 1\r\nContent-Length: 1\r\n",b"Content-Length: 1\r\nTransfer-Encoding:\r\n",
                          b"Content-Length: 1\r\nContent-Encoding: gzip\r\n",b"Expect: 100-continue\r\n"):
                self.assertIn(self.post(extra=extra)[0],(400,413))
            for extra in (b"Content-Length: 1\r\n",b"Content-Type: application/json\r\n",b"Transfer-Encoding:\r\n"):
                self.assertEqual(self.slot(extra=extra)[0],400)
            for path in ("/api/projects?x=1","/api/projects/","/api/projects/registration-slot"):
                self.assertEqual(self.post(path=path)[0],400)
            write.assert_not_called();rd.assert_not_called()
        self.assertEqual(self.snapshot(),before)

    def test_03_foreign_stale_invalid_before_roots(self):
        self.bind();before=self.snapshot();reads=self.root_reads
        with patch.object(host,"read_transaction",side_effect=AssertionError("DB")) as rd:
            self.assertEqual(self.post(json.dumps({"name":"x","slot":"9"*32}).encode()),(404,{"error":"NOT_FOUND"}))
            for raw in (b'{"name":"x","slot":"'+SLOT.encode()+b'","path":"bad"}',b'{"name":"x","name":"y"}',
                        b'{"name":true,"slot":"'+SLOT.encode()+b'"}',b'[]',b'\xff',b'{"name":NaN}',
                        b'{"name":" ","slot":"'+SLOT.encode()+b'"}'):
                self.assertEqual(self.post(raw),(400,{"error":"INVALID"}))
            self.owner.generation="9"*32
            self.assertEqual(self.post()[0],403)
            self.owner.generation=GEN
            with patch.object(self.app,"_session_token","new-token"):
                self.assertEqual(self.post(token=b"new-token")[0],403)
            rd.assert_not_called()
        self.assertEqual(self.root_reads,reads);self.assertEqual(self.snapshot(),before)

    def test_04_overlap_root_failure_and_duplicate(self):
        # Independent fresh disposable owners for each one-shot attempt.
        # Overlap aliases and ancestor/exclusion cases use the actual verifier/Store.
        for case in ("peer","ancestor","excluded","duplicate","missing","changed"):
            with self.subTest(case=case):
                if case!="peer":
                    self.f.close();self.tmp.cleanup();host.retire_bounded_fixture(self.f.pin)
                    self.tmp=tempfile.TemporaryDirectory(prefix="nz411-")
                    self.f=BoundedFixture(Path(self.tmp.name));self.f.enable()
                    authority._STOP=self.f.latch
                self.bind(case if case in ("peer","ancestor","excluded","duplicate") else "normal")
                before=self.snapshot()
                if case in ("missing","changed"):
                    i=self.owner.verifier.entries.index(self.r)
                    values=list(self.fresh);values[i]="MISSING" if case=="missing" else replace(self.r.proof,object_identity="other")
                    self.fresh=tuple(values)
                status,j=self.post()
                self.assertEqual(status,409 if case in ("peer","ancestor","duplicate") else 503)
                self.assertEqual(self.snapshot(),before)
                self.assertEqual(self.slot(),(200,{"slots":[]}))
                self.assertEqual(self.post()[0],409)

    def test_05_actual_cap_and_protected_parity(self):
        self.bind(count=MAX_PROJECTS);before=self.snapshot()
        self.assertEqual(self.post(),(413,{"error":"LIMIT"}))
        self.assertEqual(self.snapshot(),before)
        self.assertFalse(self.f.pin._failed)
        self.assertEqual(self.slot(),(200,{"slots":[]}))

    def test_06_real_stop_preclaim_prewrite_and_precommit(self):
        self.bind();before=self.snapshot()
        self.f.latch.set()
        with patch.object(Store,"create_project") as write:
            self.assertEqual(self.post()[0],403);write.assert_not_called()
        self.assertEqual(self.snapshot(),before)
        # Fresh owner fixture, never reset STOP in the same fixture.
        self.f.close();self.tmp.cleanup();host.retire_bounded_fixture(self.f.pin)
        self.tmp=tempfile.TemporaryDirectory(prefix="nz411-");self.f=BoundedFixture(Path(self.tmp.name));self.f.enable()
        authority._STOP=self.f.latch;self.bind();before=self.snapshot()
        orig=register._parity
        def parity(s):
            value=orig(s);self.f.latch.set();return value
        with patch.object(register,"_parity",side_effect=parity),patch.object(Store,"create_project") as write:
            self.assertEqual(self.post()[0],503);write.assert_not_called()
        self.assertEqual(self.snapshot(),before)
        self.f.close();self.tmp.cleanup();host.retire_bounded_fixture(self.f.pin)
        self.tmp=tempfile.TemporaryDirectory(prefix="nz411-");self.f=BoundedFixture(Path(self.tmp.name));self.f.enable()
        authority._STOP=self.f.latch;self.bind();before=self.snapshot()
        original=host.metadata_digest
        def stop(db):
            result=original(db)
            if db._component=="metadata" and db.execute("SELECT count(*) FROM projects").fetchone()==(3,):self.f.latch.set()
            return result
        with patch.object(host,"metadata_digest",side_effect=stop):
            status,j=self.post()
        self.assertEqual((status,j),(503,{"error":"HOLD_DENIED","outcome":"UNCERTAIN"}))
        self.assertEqual(self.f.rows(),before[2]);self.assertEqual(self.f.marker.read_bytes(),before[0])

    def test_07_competing_claim_and_reconstructed_binding(self):
        self.bind();before=self.snapshot();orig=Store.create_project
        entered=threading.Event();release=threading.Event();result=[]
        def delayed(store,*args):
            entered.set()
            if not release.wait(2):raise AssertionError("bounded wait")
            return orig(store,*args)
        with patch.object(Store,"create_project",autospec=True,side_effect=delayed) as writer:
            t=threading.Thread(target=lambda:result.append(self.post()))
            t.start()
            try:
                self.assertTrue(entered.wait(2))
                self.assertEqual(self.post(),(409,{"error":"CONFLICT"}))
                with self.assertRaises(ScopeError):register._bind_fixture(self.owner,self.read,self.server,TOKEN)
            finally:release.set();t.join(3)
            self.assertFalse(t.is_alive());writer.assert_called_once()
        self.assertEqual(result[0][0],200)
        self.assertEqual(len(self.snapshot()[2][1]),len(before[2][1])+1)
        self.assertEqual(self.post()[0],409)

    def test_08_postcommit_readback_export_and_drift_loss(self):
        for case in ("readback","export","drift","wire","parity"):
            with self.subTest(case=case):
                if case!="readback":
                    self.f.close();self.tmp.cleanup();host.retire_bounded_fixture(self.f.pin)
                    self.tmp=tempfile.TemporaryDirectory(prefix="nz411-");self.f=BoundedFixture(Path(self.tmp.name));self.f.enable()
                    authority._STOP=self.f.latch
                self.bind("duplicate" if case=="parity" else "normal");before=self.snapshot()
                with ExitStack() as stack:
                    if case=="readback":
                        stack.enter_context(patch.object(Store,"_scope",side_effect=RuntimeError("readback lost")))
                    elif case=="export":
                        stack.enter_context(patch.object(self.stubs["export_guard"],"permitted",return_value=False))
                    elif case=="wire":
                        class LostBody(BytesIO):
                            calls=0
                            def write(self,data):
                                self.calls+=1
                                if self.calls==2:raise OSError("synthetic response loss")
                                if self.calls>2:raise AssertionError("second response")
                                return super().write(data)
                        stack.enter_context(patch.object(fixtures,"BytesIO",LostBody))
                    elif case=="parity":
                        initial=register._parity(self.store)
                        stack.enter_context(patch.object(register,"_parity",side_effect=[initial,RuntimeError("observation lost")]))
                    else:
                        def drift(*a,**k):
                            self.owner.generation="9"*32
                            return True
                        stack.enter_context(patch.object(self.stubs["export_guard"],"permitted",side_effect=drift))
                    if case=="wire":
                        body=json.dumps({"name":"Wire","slot":SLOT}).encode()
                        result=self.response("/api/projects",method=b"POST",body=body,
                            extra=b"Content-Type: application/json\r\nContent-Length: "+str(len(body)).encode()+b"\r\n")
                        self.assertEqual(result[2],b"") # headers are not a receipt
                    else:self.assertEqual(self.post(),(503,{"error":"HOLD_DENIED","outcome":"UNCERTAIN"}))
                after=self.snapshot()
                self.assertEqual(len(after[2][1]),len(before[2][1])+(case!="parity"))
                self.assertEqual(before[1].ledger_sha256,after[1].ledger_sha256)
                self.assertIn(self.post()[0],(403,409))
                self.assertEqual(self.snapshot(),after)


if __name__=="__main__":
    unittest.main()
