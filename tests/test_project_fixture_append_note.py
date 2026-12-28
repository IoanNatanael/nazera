"""NZ460: eight focused actual socketless, disposable local-note oracles."""
import json
from dataclasses import replace
from io import BytesIO
import unittest
from unittest.mock import patch

import test_project_fixture_create_conversation as previous
import test_stop_admission as h02
import project_fixture_append_note_http as append
from project_native_transaction_owner import ProtectedFixtureStore
from project_scope import ScopeError
import security_state as host
import execution_authority as authority

MISSING="a"*32


class AppendNoteTests(unittest.TestCase):
    wire=previous.CreateConversationTests.wire
    response=previous.CreateConversationTests.response
    get=previous.CreateConversationTests.get
    url=previous.CreateConversationTests.url
    snapshot=previous.CreateConversationTests.snapshot

    def setUp(self):
        previous.CreateConversationTests.setUp(self)
        self.append_binding=append._bind_fixture(self.read)
        self.server._project_append_note_fixture=self.append_binding

    def path(self,p=None,c=None):
        return self.url(p or self.p,c or self.c)+"/messages"

    def body(self,revision=3,text="Local note ș🙂"):
        return json.dumps({"expected_revision":revision,"text":text},ensure_ascii=True).encode()

    def post(self,p=None,c=None,body=None,extra=None,**kwargs):
        if body is None:body=self.body()
        if extra is None:extra=b"Content-Type: application/json\r\nContent-Length: "+str(len(body)).encode()+b"\r\n"
        status,_,raw=self.response(self.path(p,c),method=b"POST",extra=extra,body=body,**kwargs)
        return status,json.loads(raw)

    def test_exact_append_and_scope_readback(self):
        del self.server._project_create_conversation_fixture
        before=self.snapshot()
        status,val=self.post()
        self.assertEqual(status,201)
        summary={"id":self.c,"project_id":self.p,"name":"Same name","revision":4}
        self.assertEqual(val,{"conversation":summary,"message":{"seq":3}})
        self.assertNotIn("Local note",json.dumps(val))
        self.assertNotIn("draft",json.dumps(val))
        self.assertEqual(self.get(self.url(self.p,self.c)),(200,{"conversation":summary,"messages":[
            {"seq":1,"text":"FIRST selected ș🙂"},{"seq":2,"text":"SECOND selected"},
            {"seq":3,"text":"Local note ș🙂"}]}))
        after=self.snapshot()
        self.assertEqual(after[1].ledger_sha256,before[1].ledger_sha256)
        self.assertNotEqual(after[1].metadata_sha256,before[1].metadata_sha256)
        self.assertEqual(len(after[2][3]),len(before[2][3])+1)
        self.assertEqual(after[2][:2],before[2][:2])
        row=next(r for r in after[2][2] if r[0]==self.c)
        self.assertEqual((row[4],row[5]),(4,""))
        self.assertEqual([r for r in before[2][2] if r[0]!=self.c],
                         [r for r in after[2][2] if r[0]!=self.c])
        self.assertEqual(self.get(self.url(self.q,self.c)),(404,{"error":"NOT_FOUND"}))

    def test_stale_cas_no_second_effect_and_save_draft_regression(self):
        self.assertEqual(self.post()[0],201)
        before=self.snapshot()
        self.assertEqual(self.post(),(409,{"error":"CONFLICT"}))
        self.assertEqual(self.snapshot(),before)
        draft=self.store.save_draft(self.p,self.c,4,"SYNTHETIC_DRAFT")
        self.assertEqual((draft.revision,draft.draft),(5,"SYNTHETIC_DRAFT"))
        after=self.snapshot()
        self.assertEqual(after[2][3],before[2][3])
        self.assertEqual(after[1].ledger_sha256,before[1].ledger_sha256)
        self.assertEqual(self.post(body=self.body(4)),(409,{"error":"CONFLICT"}))
        self.assertEqual(self.snapshot(),after)

    def test_wrong_pair_before_root_draft_or_messages_even_missing_root(self):
        before=self.snapshot()
        self.roots.missing.add("private-alpha-root")
        self.roots.seen.clear()
        with patch.object(ProtectedFixtureStore,"_scope",side_effect=AssertionError("root recheck")) as root, \
                patch.object(ProtectedFixtureStore,"_view",side_effect=AssertionError("draft access")) as draft, \
                patch.object(ProtectedFixtureStore,"_messages",side_effect=AssertionError("message access")) as history:
            for p,c in ((self.p,self.d),(self.p,MISSING),(MISSING,self.c),(self.q,self.c)):
                self.assertEqual(self.post(p,c),(404,{"error":"NOT_FOUND"}))
                with self.assertRaises(ScopeError) as err:self.store.save_draft(p,c,0,"not written")
                self.assertEqual(err.exception.code,"NOT_FOUND")
            root.assert_not_called();draft.assert_not_called();history.assert_not_called()
        self.assertEqual(self.roots.seen,[])
        self.assertEqual(self.snapshot(),before)
        self.assertEqual(self.post()[0],503)
        self.assertEqual(self.snapshot(),before)

    def test_strict_json_revision_note_and_maximum_escaped_payload(self):
        before=self.snapshot()
        invalid=(b'{"expected_revision":true,"text":"x"}',b'{"expected_revision":3.0,"text":"x"}',
                 b'{"expected_revision":-1,"text":"x"}',b'{"expected_revision":9223372036854775808,"text":"x"}',
                 b'{"expected_revision":3,"text":"x","text":"y"}',b'{"expected_revision":3,"text":"x","project_id":"y"}',
                 b'{"expected_revision":3,"text":"x","conversation_id":"y"}',b'{"expected_revision":3,"text":null}',
                 b'{"expected_revision":3,"text":" "}',b'{"expected_revision":3,"text":"\\u0000"}',
                 b'{"expected_revision":3,"text":"\\ud800"}',b'{"expected_revision":3,"text":"\xff"}',
                 b'{"expected_revision":NaN,"text":"x"}',b'[]',self.body(text="x"*16385),self.body(text="ș"*8193))
        with patch.object(ProtectedFixtureStore,"append_message",side_effect=AssertionError("write entered")) as write:
            for raw in invalid:self.assertEqual(self.post(body=raw),(400,{"error":"INVALID"}))
            write.assert_not_called()
        self.assertEqual(self.snapshot(),before)
        note="\x01"*16384
        raw=self.body(text=note)
        self.assertGreater(len(raw),98000);self.assertLessEqual(len(raw),append.MAX_BODY_BYTES)
        status,result=self.post(body=raw)
        self.assertEqual((status,result["message"]["seq"]),(201,3))
        self.assertEqual(self.get(self.url(self.p,self.c))[1]["messages"][-1],{"seq":3,"text":note})

    def test_framing_offline_auth_and_canonical_route(self):
        before=self.snapshot()
        with patch.object(append,"fixture_append",side_effect=AssertionError("adapter entered")) as call:
            with patch.object(self.app,"OFFLINE_DEMO",True):self.assertEqual(self.post()[0],403)
            for token in (None,b"wrong"):self.assertEqual(self.post(token=token)[0],403)
            self.assertEqual(self.post(host_header=b"other:8773")[0],400)
            self.assertEqual(self.post(extra=b"Content-Type: application/json\r\nContent-Length: 100001\r\n"),(413,{"error":"LIMIT"}))
            for extra in (b"Content-Type: application/json\r\nContent-Length: 01\r\n",
                          b"Content-Type: application/json\r\nContent-Length: 1\r\nContent-Length: 1\r\n",
                          b"Content-Type: application/json\r\nContent-Length: 1\r\nTransfer-Encoding:\r\n",
                          b"Content-Type: application/json\r\nContent-Length: 1\r\nContent-Encoding: gzip\r\n",
                          b"Content-Type: application/json\r\nContent-Length: 1\r\nExpect: 100-continue\r\n",
                          b"Content-Type: application/json\r\nContent-Type: application/json\r\nContent-Length: 1\r\n"):
                self.assertIn(self.post(extra=extra)[0],(400,413))
            self.assertEqual(self.post(body=b"{}",extra=b"Content-Type: application/json\r\nContent-Length: 100\r\n")[0],400)
            for path in (self.path()+"?x=1",self.path()+"/",self.path().replace(self.p,self.p.upper()),
                         self.url(self.p,self.c)+"/draft",self.path().replace("/messages","/send")):
                self.assertEqual(self.response(path,method=b"POST")[0],400)
            call.assert_not_called()
        self.assertEqual(self.snapshot(),before)

    def test_separate_binding_absent_create_read_foreign_stop(self):
        before=self.snapshot()
        with patch.object(host,"connect",side_effect=AssertionError("write connection")) as tx:
            for b in (None,self.read,self.binding,object(),append._FixtureAppendBinding(replace(self.read))):
                self.server._project_append_note_fixture=b
                self.assertIn(self.post()[0],(403,503))
            self.server._project_append_note_fixture=self.append_binding
            self.server._project_read_only_fixture=replace(self.read)
            self.assertEqual(self.post()[0],503)
            self.server._project_read_only_fixture=self.read
            self.f.latch.set();self.assertEqual(self.post()[0],503)
            self.assertTrue(authority._STOP.is_set())
            tx.assert_not_called()
        self.assertEqual(self.snapshot(),before)
        self.f.pin.poison();self.assertEqual(self.post()[0],503)

    def test_stop_during_cas_rolls_back_and_no_create_permission_needed(self):
        before=self.snapshot()
        del self.server._project_create_conversation_fixture
        original=ProtectedFixtureStore._view
        def stop_after_view(store,summary):
            view=original(store,summary)
            self.f.latch.set()
            return view
        with patch.object(ProtectedFixtureStore,"_view",stop_after_view):
            self.assertEqual(self.post()[0],503)
        self.assertTrue(authority._STOP.is_set())
        self.assertEqual(self.snapshot(),before)

    def test_postcommit_uncertainty_readback_export_and_wire_loss(self):
        before=self.snapshot()
        with patch.object(ProtectedFixtureStore,"_messages",side_effect=RuntimeError("readback lost")):
            self.assertEqual(self.post(),(503,{"error":"HOLD_DENIED","outcome":"UNCERTAIN"}))
        after1=self.snapshot()
        self.assertEqual(len(after1[2][3]),len(before[2][3])+1)
        with patch.object(self.stubs["export_guard"],"permitted",return_value=False):
            self.assertEqual(self.post(body=self.body(4,"Second local note")),(503,{"error":"HOLD_DENIED","outcome":"UNCERTAIN"}))
        after2=self.snapshot()
        self.assertEqual(len(after2[2][3]),len(after1[2][3])+1)
        raw=self.body(5,"Third local note")
        headers=b"Content-Type: application/json\r\nContent-Length: "+str(len(raw)).encode()+b"\r\n"
        h=self.app.Handler.__new__(self.app.Handler)
        h.request=h02.FakeSocket(self.wire(self.path(),method=b"POST",extra=headers,body=raw),self.clock)
        h.rfile=h.request.input;h.wfile=BytesIO();h.server=self.server
        h.client_address=("127.0.0.1",1);h.close_connection=True
        with patch.object(self.app.Handler,"respond",side_effect=OSError("wire lost")) as respond:
            h.handle_one_request()
            respond.assert_called_once()
            self.assertEqual(respond.call_args.args[0],201)
        self.assertTrue(h.close_connection)
        self.assertEqual(h.wfile.getvalue(),b"")
        end=self.snapshot()
        self.assertEqual(len(end[2][3]),len(after2[2][3])+1)
        self.assertEqual(end[1].ledger_sha256,before[1].ledger_sha256)
        current=[r for r in end[2][3] if r[0]==self.p and r[1]==self.c]
        self.assertEqual(sorted(r[2] for r in current),[1,2,3,4,5])
