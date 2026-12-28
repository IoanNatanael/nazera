"""NZ470: actual protected mode2 fixtures, socketless wire only."""
from dataclasses import replace
from io import BytesIO
import json
import unittest
from unittest.mock import patch

import test_project_fixture_create_conversation as previous
import test_stop_admission as h02
import test_project_read_only_http as read_fixtures
import project_fixture_append_note_http as append
import project_fixture_draft_http as draft
from project_native_transaction_owner import ProtectedFixtureStore
import security_state as host
import execution_authority as authority

MISSING="a"*32


class DraftTests(unittest.TestCase):
    wire=previous.CreateConversationTests.wire
    response=previous.CreateConversationTests.response
    get=previous.CreateConversationTests.get
    url=previous.CreateConversationTests.url
    snapshot=previous.CreateConversationTests.snapshot
    assert_private_headers=read_fixtures.ProjectReadOnlyTests.assert_private_headers

    def setUp(self):
        previous.CreateConversationTests.setUp(self)
        self.draft_binding=draft._bind_fixture(self.read)
        self.server._project_draft_fixture=self.draft_binding

    def path(self,p=None,c=None):
        return self.url(p or self.p,c or self.c)+"/draft"

    def body(self,revision=3,text="Jurnal local ș🙂"):
        return json.dumps({"expected_revision":revision,"text":text},ensure_ascii=True).encode()

    def post(self,p=None,c=None,body=None,extra=None,**kwargs):
        if body is None:body=self.body()
        if extra is None:extra=b"Content-Type: application/json\r\nContent-Length: "+str(len(body)).encode()+b"\r\n"
        status,_,raw=self.response(self.path(p,c),method=b"POST",extra=extra,body=body,**kwargs)
        return status,json.loads(raw)

    def test_selected_save_reopen_empty_and_unchanged_old_projection(self):
        del self.server._project_create_conversation_fixture
        before=self.snapshot()
        status,head,raw=self.response(self.path())
        self.assert_private_headers(head,raw)
        self.assertEqual((status,json.loads(raw)),(200,{"conversation":{
            "id":self.c,"project_id":self.p,"name":"Same name","revision":3},"draft":"PRIVATE_DRAFT_A"}))
        self.assertNotIn(b"FOREIGN_MESSAGE_B",raw);self.assertNotIn(b"PRIVATE_DRAFT_B",raw)
        self.assertNotIn(b"FIRST selected",raw);self.assertNotIn(b"private-alpha-root",raw)
        self.assertEqual(self.get(self.path(self.q,self.d))[1]["draft"],"PRIVATE_DRAFT_B")
        self.assertEqual(self.get(self.path(self.p,self.empty))[1]["draft"],"")
        self.assertEqual(self.snapshot(),before)
        real=ProtectedFixtureStore.save_draft
        with patch.object(ProtectedFixtureStore,"save_draft",autospec=True,side_effect=real) as writer:
            self.assertEqual(self.post(),(200,{"conversation":{"id":self.c,"project_id":self.p,"revision":4}}))
            writer.assert_called_once_with(self.store,self.p,self.c,3,"Jurnal local ș🙂")
        after=self.snapshot()
        self.assertEqual(after[1].ledger_sha256,before[1].ledger_sha256)
        self.assertNotEqual(after[1].metadata_sha256,before[1].metadata_sha256)
        self.assertEqual(after[2][:2],before[2][:2]);self.assertEqual(after[2][3],before[2][3])
        self.assertEqual([x for x in after[2][2] if x[0]!=self.c],[x for x in before[2][2] if x[0]!=self.c])
        # Fresh protected Store object on same independent existing pin;
        # new trusted read+draft bindings, no live database or profile reopen.
        new=ProtectedFixtureStore(self.f.pin,self.roots,(self.roots.verify("excluded"),))
        import project_read_only_http as read_http
        new_read=read_http._bind_fixture(new)
        self.server._project_read_only_fixture=new_read
        self.server._project_draft_fixture=draft._bind_fixture(new_read)
        self.assertEqual(self.get(self.path())[1]["draft"],"Jurnal local ș🙂")
        self.assertEqual(self.get(self.path(self.q,self.d))[1]["draft"],"PRIVATE_DRAFT_B")
        with patch.object(ProtectedFixtureStore,"_view",side_effect=AssertionError("draft materialized")) as view:
            old=self.get(self.url(self.p,self.c))
            view.assert_not_called()
        self.assertEqual(old,(200,{"conversation":{"id":self.c,"project_id":self.p,"name":"Same name","revision":4},
                                  "messages":[{"seq":1,"text":"FIRST selected ș🙂"},{"seq":2,"text":"SECOND selected"}]}))
        self.assertEqual(self.post(body=self.body(4,"")),(200,{"conversation":{"id":self.c,"project_id":self.p,"revision":5}}))
        self.assertEqual(self.get(self.path())[1]["draft"],"")
        self.assertEqual(self.snapshot()[2][3],before[2][3])

    def test_wrong_pair_and_stale_before_content_or_root(self):
        before=self.snapshot();self.roots.missing.add("private-alpha-root");self.roots.seen.clear()
        with patch.object(ProtectedFixtureStore,"_scope",side_effect=AssertionError("root")) as root,              patch.object(ProtectedFixtureStore,"_view",side_effect=AssertionError("draft")) as view,              patch.object(ProtectedFixtureStore,"_messages",side_effect=AssertionError("history")) as history:
            for p,c in ((self.p,self.d),(self.q,self.c),(self.p,MISSING),(MISSING,self.c)):
                self.assertEqual(self.get(self.path(p,c)),(404,{"error":"NOT_FOUND"}))
                self.assertEqual(self.post(p,c),(404,{"error":"NOT_FOUND"}))
            root.assert_not_called();view.assert_not_called();history.assert_not_called()
        self.assertEqual(self.roots.seen,[]);self.assertEqual(self.snapshot(),before)
        self.assertEqual(self.get(self.path()),(503,{"error":"HOLD_DENIED"}))
        self.roots.missing.clear()
        with patch.object(ProtectedFixtureStore,"_view",side_effect=AssertionError("stale draft access")) as view:
            self.assertEqual(self.post(body=self.body(2)),(409,{"error":"CONFLICT"}));view.assert_not_called()
        self.assertEqual(self.snapshot(),before)

    def test_strict_json_bounded_maximum_and_empty(self):
        before=self.snapshot()
        invalid=(b'{"expected_revision":true,"text":"x"}',b'{"expected_revision":3.0,"text":"x"}',
                 b'{"expected_revision":-1,"text":"x"}',b'{"expected_revision":9223372036854775808,"text":"x"}',
                 b'{"expected_revision":3,"text":"x","text":"y"}',b'{"expected_revision":3,"text":"x","project_id":"y"}',
                 b'{"expected_revision":3,"text":null}',b'{"expected_revision":3,"text":"\\u0000"}',
                 b'{"expected_revision":3,"text":"\\ud800"}',b'{"expected_revision":3,"text":"\xff"}',
                 b'{"expected_revision":NaN,"text":"x"}',b'[]',self.body(text="x"*16385),self.body(text="ș"*8193))
        with patch.object(ProtectedFixtureStore,"save_draft",side_effect=AssertionError("writer")) as writer:
            for raw in invalid:self.assertEqual(self.post(body=raw),(400,{"error":"INVALID"}))
            writer.assert_not_called()
        self.assertEqual(self.snapshot(),before)
        text="\x01"*16384;raw=self.body(text=text)
        self.assertGreater(len(raw),98000);self.assertLess(len(raw),draft.MAX_BODY_BYTES)
        self.assertEqual(self.post(body=raw)[0],200)
        status,head,data=self.response(self.path())
        self.assertEqual(status,200);self.assert_private_headers(head,data)
        self.assertLessEqual(len(data),draft.MAX_RESPONSE_BYTES)
        self.assertEqual(json.loads(data)["draft"],text)
        self.assertEqual(self.snapshot()[2][3],before[2][3])

    def test_framing_offline_auth_and_canonical_route(self):
        before=self.snapshot()
        with patch.object(draft,"fixture_get",side_effect=AssertionError("GET adapter")) as g,              patch.object(draft,"fixture_save",side_effect=AssertionError("POST adapter")) as w:
            with patch.object(self.app,"OFFLINE_DEMO",True):
                self.assertEqual(self.get(self.path())[0],403);self.assertEqual(self.post()[0],403)
            for token in (None,b"wrong"):
                self.assertEqual(self.get(self.path(),token=token)[0],403);self.assertEqual(self.post(token=token)[0],403)
            self.assertEqual(self.get(self.path(),host_header=b"other:8773")[0],400)
            for extra in (b"Content-Length: 1\r\n",b"Content-Length: 00\r\n",b"Content-Length: 0\r\nContent-Length: 0\r\n",
                          b"Transfer-Encoding:\r\n",b"Content-Encoding: gzip\r\n",b"Expect: 100-continue\r\n",
                          b"Content-Type: application/json\r\n"):
                self.assertEqual(self.get(self.path(),extra=extra)[0],400)
            self.assertEqual(self.post(extra=b"Content-Type: application/json\r\nContent-Length: 100001\r\n"),(413,{"error":"LIMIT"}))
            for extra in (b"Content-Type: application/json\r\nContent-Length: 01\r\n",
                          b"Content-Type: application/json\r\nContent-Length: 1\r\nContent-Length: 1\r\n",
                          b"Content-Type: application/json\r\nContent-Length: 1\r\nTransfer-Encoding:\r\n",
                          b"Content-Type: application/json\r\nContent-Length: 1\r\nContent-Encoding: gzip\r\n",
                          b"Content-Type: application/json\r\nContent-Length: 1\r\nExpect: 100-continue\r\n",
                          b"Content-Type: application/json\r\nContent-Type: application/json\r\nContent-Length: 1\r\n"):
                self.assertEqual(self.post(extra=extra)[0],400)
            self.assertEqual(self.post(body=b"{}",extra=b"Content-Type: application/json\r\nContent-Length: 100\r\n")[0],400)
            for path in (self.path()+"?x=1",self.path()+"/",self.path().replace(self.p,"A"*32),
                         self.path().replace("/draft","/Draft")):
                self.assertEqual(self.response(path)[0],400);self.assertEqual(self.response(path,method=b"POST")[0],400)
            g.assert_not_called();w.assert_not_called()
        self.assertEqual(self.snapshot(),before)

    def test_independent_binding_stop_and_c_exclusion(self):
        before=self.snapshot()
        with patch.object(host,"connect",side_effect=AssertionError("writer")) as tx,              patch.object(host,"read_transaction",side_effect=AssertionError("reader")) as reader:
            for b in (None,self.read,self.binding,object(),draft._FixtureDraftBinding(replace(self.read))):
                self.server._project_draft_fixture=b
                self.assertIn(self.get(self.path())[0],(403,503));self.assertIn(self.post()[0],(403,503))
            self.server._project_draft_fixture=self.draft_binding
            self.server._project_read_only_fixture=replace(self.read)
            self.assertEqual(self.get(self.path())[0],503);self.assertEqual(self.post()[0],503)
            self.server._project_read_only_fixture=self.read
            new=ProtectedFixtureStore(self.f.pin,self.roots,(self.roots.verify("excluded"),))
            with patch.object(self.store,"_lease",new._lease):
                self.assertEqual(self.get(self.path())[0],503);self.assertEqual(self.post()[0],503)
            self.server._adaptive_budget_preview_fixture=None
            self.assertEqual(self.get(self.path())[0],403);self.assertEqual(self.post()[0],403)
            # Even a draft attr alone blocks C, before C adapter import.
            del self.server._project_read_only_fixture
            del self.server._project_create_conversation_fixture
            self.server._adaptive_budget_preview_fixture=object()
            self.assertEqual(self.get("/api/autonomous/"+"a"*32+"/budget-preview"),(403,{"error":"HOLD_DENIED"}))
            del self.server._adaptive_budget_preview_fixture
            self.server._project_read_only_fixture=self.read
            tx.assert_not_called();reader.assert_not_called()
        self.assertEqual(self.snapshot(),before)
        self.f.pin.poison()
        with patch.object(host,"connect",side_effect=AssertionError("writer")) as tx, \
             patch.object(host,"read_transaction",side_effect=AssertionError("reader")) as reader:
            self.assertEqual(self.get(self.path())[0],503);self.assertEqual(self.post()[0],503)
            tx.assert_not_called();reader.assert_not_called()

    def test_stop_before_commit(self):
        before=self.snapshot();original=ProtectedFixtureStore._view
        def stop_after_view(store,summary):
            view=original(store,summary);self.f.latch.set();return view
        with patch.object(ProtectedFixtureStore,"_view",stop_after_view):
            self.assertEqual(self.post()[0],503)
        self.assertTrue(self.f.latch.is_set());self.assertEqual(self.snapshot(),before)
        with patch.object(host,"connect",side_effect=AssertionError("writer")) as tx, \
             patch.object(host,"read_transaction",side_effect=AssertionError("reader")) as reader:
            self.assertEqual(self.get(self.path())[0],503);self.assertEqual(self.post()[0],503)
            tx.assert_not_called();reader.assert_not_called()

    def test_get_export_stop_fence(self):
        before=self.snapshot()
        def rotate_on_export(*args,**kwargs):
            self.app._session_token="synthetic-rotated";return True
        with patch.object(self.app,"_session_token",self.app._session_token), \
             patch.object(self.stubs["export_guard"],"permitted",side_effect=rotate_on_export):
            self.assertEqual(self.get(self.path()),(503,{"error":"HOLD_DENIED"}))
        def revoke_on_export(*args,**kwargs):
            self.f.latch.set();return True
        with patch.object(self.stubs["export_guard"],"permitted",side_effect=revoke_on_export):
            self.assertEqual(self.get(self.path()),(503,{"error":"HOLD_DENIED"}))
        self.assertEqual(self.snapshot(),before)

    def test_postcommit_uncertainty_no_retry_and_previous_contracts(self):
        before=self.snapshot()
        with patch.object(draft,"_selected",side_effect=RuntimeError("readback lost")):
            self.assertEqual(self.post(),(503,{"error":"HOLD_DENIED","outcome":"UNCERTAIN"}))
        after=self.snapshot()
        self.assertEqual(self.get(self.path())[1]["draft"],"Jurnal local ș🙂")
        self.assertEqual(self.post(),(409,{"error":"CONFLICT"}));self.assertEqual(self.snapshot(),after)
        with patch.object(self.stubs["export_guard"],"permitted",return_value=False):
            self.assertEqual(self.post(body=self.body(4,"second")),(503,{"error":"HOLD_DENIED","outcome":"UNCERTAIN"}))
        def switch_on_export(*args,**kwargs):
            self.server._project_draft_fixture=None;return True
        with patch.object(self.stubs["export_guard"],"permitted",side_effect=switch_on_export):
            self.assertEqual(self.post(body=self.body(5,"third")),(503,{"error":"HOLD_DENIED","outcome":"UNCERTAIN"}))
        self.server._project_draft_fixture=self.draft_binding
        self.assertEqual(self.get(self.path())[1]["draft"],"third")
        raw=self.body(6,"wire lost");extra=b"Content-Type: application/json\r\nContent-Length: "+str(len(raw)).encode()+b"\r\n"
        h=self.app.Handler.__new__(self.app.Handler)
        h.request=h02.FakeSocket(self.wire(self.path(),method=b"POST",extra=extra,body=raw),self.clock)
        h.rfile=h.request.input;h.wfile=BytesIO();h.server=self.server;h.client_address=("127.0.0.1",1);h.close_connection=True
        with patch.object(self.app.Handler,"respond",side_effect=OSError("wire lost")) as respond:
            h.handle_one_request();respond.assert_called_once();self.assertEqual(respond.call_args.args[0],200)
        self.assertTrue(h.close_connection);self.assertEqual(h.wfile.getvalue(),b"")
        end=self.snapshot();self.assertEqual(end[2][3],before[2][3]);self.assertEqual(end[1].ledger_sha256,before[1].ledger_sha256)
        self.assertEqual(self.get(self.path())[1]["draft"],"wire lost")
        # Existing create and local note contracts on the same fixtures, not a
        # broad campaign or old-route test edit.
        status,obj=previous.CreateConversationTests.post(self,body=b'{"name":"New chat"}')
        self.assertEqual(status,201);self.assertEqual(obj["conversation"]["revision"],0)
        self.server._project_append_note_fixture=append._bind_fixture(self.read)
        status,_,raw=self.response(self.url(self.p,self.c)+"/messages",method=b"POST",
            extra=b"Content-Type: application/json\r\nContent-Length: 43\r\n",
            body=b'{"expected_revision":7,"text":"Local note"}')
        self.assertEqual(status,201)
        self.assertEqual(json.loads(raw)["message"],{"seq":3})
        self.assertEqual(self.get(self.path())[1]["draft"],"")
