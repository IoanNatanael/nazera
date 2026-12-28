"""NZ458 focused socketless fixture-only mutation. No inherited test bodies."""
import json
import unittest
from unittest.mock import patch
from dataclasses import replace

import test_project_read_only_http as fixtures
from test_project_read_only_http import MISSING
import project_fixture_create_conversation_http as create
from project_native_transaction_owner import ProtectedFixtureStore
import security_state as host
import execution_authority as authority


class CreateConversationTests(unittest.TestCase):
    # Reuse actual established restricted setup and fake wire, not its tests.
    wire=fixtures.ProjectReadOnlyTests.wire
    response=fixtures.ProjectReadOnlyTests.response
    get=fixtures.ProjectReadOnlyTests.get
    url=fixtures.ProjectReadOnlyTests.url
    snapshot=fixtures.ProjectReadOnlyTests.snapshot

    def setUp(self):
        fixtures.ProjectReadOnlyTests.setUp(self)
        # Exact already independently pinned latch, not a second STOP switch.
        latch=patch.object(authority,"_STOP",self.f.latch)
        latch.start(); self.addCleanup(latch.stop)
        self.read=self.server._project_read_only_fixture
        self.binding=create._bind_fixture(self.read)
        self.server._project_create_conversation_fixture=self.binding

    def post(self,p=None,body=b'{"name":"New chat"}',extra=None,**kwargs):
        if extra is None:
            extra=b"Content-Type: application/json\r\nContent-Length: "+str(len(body)).encode()+b"\r\n"
        status,_,raw=self.response(self.url(p or self.p),method=b"POST",extra=extra,body=body,**kwargs)
        return status,json.loads(raw)

    def test_create_and_exact_get(self):
        before=self.snapshot()
        status,val=self.post(body='{"name":"  Jurnal ș  "}'.encode())
        self.assertEqual(status,201)
        summary=val["conversation"]
        self.assertEqual(set(summary),{"id","project_id","name","revision"})
        self.assertRegex(summary["id"],r"^[a-f0-9]{32}$")
        self.assertEqual((summary["project_id"],summary["name"],summary["revision"]),(self.p,"Jurnal ș",0))
        self.assertEqual(self.get(self.url(self.p,summary["id"])),(200,{"conversation":summary,"messages":[]}))
        self.assertEqual(self.get(self.url(self.q,summary["id"])),(404,{"error":"NOT_FOUND"}))
        after=self.snapshot()
        self.assertEqual(after[1].ledger_sha256,before[1].ledger_sha256)
        self.assertNotEqual(after[1].metadata_sha256,before[1].metadata_sha256)
        self.assertEqual(len(after[2][2]),len(before[2][2])+1)
        self.assertEqual(after[2][0:2],before[2][0:2]);self.assertEqual(after[2][3],before[2][3])

    def test_duplicate_normalized_same_name_other_project_and_missing(self):
        before=self.snapshot()
        self.assertEqual(self.post(body=b'{"name":" same NAME "}'),(409,{"error":"CONFLICT"}))
        self.assertEqual(self.post(p=MISSING),(404,{"error":"NOT_FOUND"}))
        self.assertEqual(self.snapshot(),before)
        a=self.post(body=b'{"name":"Unique"}'); b=self.post(p=self.q,body=b'{"name":"unique"}')
        self.assertEqual((a[0],b[0]),(201,201))
        self.assertNotEqual(a[1]["conversation"]["id"],b[1]["conversation"]["id"])

    def test_missing_readonly_forged_and_foreign_binding(self):
        before=self.snapshot()
        with patch.object(host,"connect",side_effect=AssertionError("write connection")) as tx:
            for candidate in (None,self.read,object(),create._FixtureCreateBinding(replace(self.read))):
                self.server._project_create_conversation_fixture=candidate
                self.assertIn(self.post()[0],(403,503))
            self.server._project_create_conversation_fixture=self.binding
            self.server._project_read_only_fixture=replace(self.read)
            self.assertEqual(self.post()[0],503)
            self.server._project_read_only_fixture=self.read
            tx.assert_not_called()
        self.assertEqual(self.snapshot(),before)

    def test_anchor_drift_never_repairs(self):
        before=self.snapshot(); self.f.marker.write_bytes(b"0"*64)
        marker=self.f.marker.read_bytes()
        result=self.post()
        self.assertEqual(result[0],503)
        self.assertEqual(self.f.marker.read_bytes(),marker)
        self.assertEqual(self.f.rows(),before[2])
        self.assertEqual(self.f.path.read_bytes(),before[3])

    def test_actual_stop_latch_before_writer(self):
        before=self.snapshot();self.f.latch.set()
        with patch.object(host,"connect",side_effect=AssertionError("write connection")) as tx:
            self.assertEqual(self.post()[0],503);tx.assert_not_called()
        self.assertTrue(authority._STOP.is_set())
        self.assertEqual(self.snapshot(),before)

    def test_offline_auth_and_framing_before_effect(self):
        before=self.snapshot()
        with patch.object(create,"fixture_create",side_effect=AssertionError("adapter called")) as call:
            with patch.object(self.app,"OFFLINE_DEMO",True):
                self.assertEqual(self.post()[0],403)
            for token in (None,b"wrong"):
                self.assertEqual(self.post(token=token)[0],403)
            self.assertEqual(self.post(host_header=b"other:8773")[0],400)
            for extra in (b"Content-Type: application/json\r\nContent-Length: 1025\r\n",
                          b"Content-Type: application/json\r\nContent-Length: 01\r\n",
                          b"Content-Type: application/json\r\nContent-Length: 1\r\nContent-Length: 1\r\n",
                          b"Content-Type: application/json\r\nContent-Length: 1\r\nTransfer-Encoding:\r\n",
                          b"Content-Type: application/json\r\nContent-Length: 1\r\nContent-Encoding: gzip\r\n"):
                self.assertIn(self.post(extra=extra)[0],(400,413))
            self.assertEqual(self.post(extra=b"Content-Type: application/json\r\nContent-Length: 25\r\n",body=b"{}")[0],400)
            for target in (self.url(self.p)+"?x=1",self.url(self.p)+"/",self.url(self.p).replace(self.p,self.p.upper())):
                self.assertEqual(self.response(target,method=b"POST")[0],400)
            call.assert_not_called()
        self.assertEqual(self.snapshot(),before)

    def test_strict_json_and_root_denial(self):
        before=self.snapshot()
        for body in (b'{"name":"x","name":"y"}',b'{"name":"x","project_id":"y"}',b'{"name":true}',
                     b'{"name":null}',b'[]',b'{"name":"\\ud800"}',b'{"name":"\xff"}',
                     b'{"name":" "}',b'{"name":"x","draft":""}',b'{"name":NaN}'):
            self.assertEqual(self.post(body=body),(400,{"error":"INVALID"}))
        self.roots.missing.add("private-alpha-root")
        self.assertEqual(self.post()[0],503)
        self.assertEqual(self.snapshot(),before)

    def test_postcommit_uncertainty_no_retry(self):
        before=self.snapshot()
        with patch.object(ProtectedFixtureStore,"list_conversations",side_effect=RuntimeError("readback lost")):
            self.assertEqual(self.post(),(503,{"error":"HOLD_DENIED","outcome":"UNCERTAIN"}))
        middle=self.snapshot()
        self.assertEqual(len(middle[2][2]),len(before[2][2])+1)
        with patch.object(self.stubs["export_guard"],"permitted",return_value=False):
            self.assertEqual(self.post(body=b'{"name":"Export denied"}'),(503,{"error":"HOLD_DENIED","outcome":"UNCERTAIN"}))
        with patch.object(ProtectedFixtureStore,"list_conversations",side_effect=RuntimeError("readback lost")), \
                patch.object(self.stubs["export_guard"],"permitted",side_effect=RuntimeError("export lost")):
            self.assertEqual(self.post(body=b'{"name":"Both lost"}'),(503,{"error":"HOLD_DENIED","outcome":"UNCERTAIN"}))
        after=self.snapshot()
        self.assertEqual(len(after[2][2]),len(middle[2][2])+2)
        self.assertEqual(after[1].ledger_sha256,before[1].ledger_sha256)
