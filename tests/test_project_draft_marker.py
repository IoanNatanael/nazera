"""NZ471 actual root HTML socketless non-content marker, no writer or read."""
from pathlib import Path
from unittest.mock import patch
from dataclasses import replace
import unittest

import test_project_fixture_draft_http as prior
import project_fixture_draft_http as draft
import project_fixture_append_note_http as append
import execution_authority as authority
import security_state as host
from project_native_transaction_owner import ProtectedFixtureStore

DRAFT=b'data-project-draft-fixture="1"'
CREATE=b'data-project-create-fixture="1"'
APPEND=b'data-project-append-fixture="1"'
BUDGET=b'data-budget-preview-fixture="1"'


class MarkerTests(unittest.TestCase):
    wire=prior.DraftTests.wire
    response=prior.DraftTests.response
    get=prior.DraftTests.get
    url=prior.DraftTests.url
    snapshot=prior.DraftTests.snapshot

    def setUp(self):
        prior.DraftTests.setUp(self)
        self.stubs["engine"].ROOT=Path(__file__).resolve().parents[1]

    def root_page(self):
        status,_,body=self.response("/",token=None)
        self.assertEqual(status,200)
        for value in (b"PRIVATE_DRAFT_A",b"PRIVATE_DRAFT_B",b"private-alpha-root",b"synthetic-stop-token"):
            self.assertNotIn(value,body)
        return body

    def test_exact_independent_marker_default_offline_c_pairing(self):
        before=self.snapshot()
        a=append._bind_fixture(self.read)
        self.server._project_append_note_fixture=a
        with patch.object(host,"connect",side_effect=AssertionError("writer")) as conn, \
                patch.object(host,"read_transaction",side_effect=AssertionError("content read")) as read:
            b=self.root_page()
            self.assertEqual((b.count(DRAFT),b.count(CREATE),b.count(APPEND)),(1,1,1))
            del self.server._project_create_conversation_fixture
            del self.server._project_append_note_fixture
            self.assertEqual(self.root_page().count(DRAFT),1)
            only=self.root_page();self.assertNotIn(CREATE,only);self.assertNotIn(APPEND,only)
            with patch.object(self.app,"_session_token",None):
                self.assertNotIn(DRAFT,self.root_page())
            with patch.object(self.app,"_closing",True):
                self.assertNotIn(DRAFT,self.root_page())
            with patch.object(self.app,"OFFLINE_DEMO",True), \
                 patch.object(draft,"_store",side_effect=AssertionError("offline")) as store:
                page=self.root_page();self.assertNotIn(DRAFT,page);self.assertIn(b'data-offline-demo="1"',page)
                store.assert_not_called()
            self.server._adaptive_budget_preview_fixture=None
            with patch.object(draft,"_store",side_effect=AssertionError("C")) as store:
                page=self.root_page();self.assertNotIn(DRAFT,page);self.assertNotIn(BUDGET,page)
                store.assert_not_called()
            del self.server._adaptive_budget_preview_fixture
            del self.server._project_draft_fixture
            with patch.object(draft,"_store",side_effect=AssertionError("default")) as store:
                self.assertNotIn(DRAFT,self.root_page());del self.server._project_read_only_fixture
                self.assertNotIn(DRAFT,self.root_page());store.assert_not_called()
            self.server._project_read_only_fixture=self.read
            self.server._project_draft_fixture=self.draft_binding
            self.f.latch.set();self.assertTrue(authority._STOP.is_set())
            self.assertNotIn(DRAFT,self.root_page())
            conn.assert_not_called();read.assert_not_called()
        self.assertEqual(self.snapshot(),before)

    def test_mismatch_lease_and_poison_never_marker(self):
        before=self.snapshot()
        new=ProtectedFixtureStore(self.f.pin,self.roots,(self.roots.verify("excluded"),))
        with patch.object(host,"connect",side_effect=AssertionError("writer")) as conn, \
                patch.object(host,"read_transaction",side_effect=AssertionError("content read")) as read:
            for b in (None,object(),self.binding,self.read,draft._FixtureDraftBinding(replace(self.read))):
                self.server._project_draft_fixture=b;self.assertNotIn(DRAFT,self.root_page())
            self.server._project_draft_fixture=self.draft_binding
            self.server._project_read_only_fixture=replace(self.read)
            self.assertNotIn(DRAFT,self.root_page())
            self.server._project_read_only_fixture=self.read
            with patch.object(self.store,"_lease",new._lease):
                self.assertNotIn(DRAFT,self.root_page())
            conn.assert_not_called();read.assert_not_called()
        self.assertEqual(self.snapshot(),before)
        self.f.pin.poison();self.assertNotIn(DRAFT,self.root_page())
