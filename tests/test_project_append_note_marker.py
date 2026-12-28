"""NZ461 actual socketless root presentation, independent append marker."""
from pathlib import Path
from unittest.mock import patch
from dataclasses import replace
import unittest

import test_project_fixture_append_note as prior
import project_fixture_append_note_http as append
import project_fixture_create_conversation_http as create
import execution_authority as authority
import security_state as host

APPEND=b'data-project-append-fixture="1"'
CREATE=b'data-project-create-fixture="1"'


class MarkerTests(unittest.TestCase):
    wire=prior.AppendNoteTests.wire
    response=prior.AppendNoteTests.response
    get=prior.AppendNoteTests.get
    url=prior.AppendNoteTests.url
    snapshot=prior.AppendNoteTests.snapshot

    def setUp(self):
        prior.AppendNoteTests.setUp(self)
        self.stubs["engine"].ROOT=Path(__file__).resolve().parents[1]

    def root_page(self):
        status,_,body=self.response("/",token=None)
        self.assertEqual(status,200)
        return body

    def test_exact_append_only_both_create_only_readonly_default_offline(self):
        before=self.snapshot()
        with patch.object(host,"connect",side_effect=AssertionError("writer")) as conn, \
                patch.object(host,"read_transaction",side_effect=AssertionError("content read")) as read:
            body=self.root_page()
            self.assertEqual((body.count(APPEND),body.count(CREATE)),(1,1))
            del self.server._project_create_conversation_fixture
            body=self.root_page()
            self.assertEqual((body.count(APPEND),body.count(CREATE)),(1,0))
            self.server._project_create_conversation_fixture=self.binding
            del self.server._project_append_note_fixture
            with patch.object(append,"_store",side_effect=AssertionError("append access")) as store:
                body=self.root_page()
                self.assertEqual((body.count(APPEND),body.count(CREATE)),(0,1))
                del self.server._project_create_conversation_fixture
                self.assertNotIn(APPEND,self.root_page())
                del self.server._project_read_only_fixture
                self.assertNotIn(APPEND,self.root_page())
                store.assert_not_called()
            self.server._project_read_only_fixture=self.read
            self.server._project_create_conversation_fixture=self.binding
            self.server._project_append_note_fixture=self.append_binding
            with patch.object(self.app,"OFFLINE_DEMO",True), \
                    patch.object(append,"_store",side_effect=AssertionError("offline append")) as a, \
                    patch.object(create,"_store",side_effect=AssertionError("offline create")) as c:
                body=self.root_page()
                self.assertNotIn(APPEND,body);self.assertNotIn(CREATE,body)
                self.assertIn(b'data-offline-demo="1"',body)
                a.assert_not_called();c.assert_not_called()
            conn.assert_not_called();read.assert_not_called()
        self.assertEqual(self.snapshot(),before)

    def test_invalid_foreign_stop_poisoned_not_marked(self):
        before=self.snapshot()
        with patch.object(host,"connect",side_effect=AssertionError("writer")) as conn, \
                patch.object(host,"read_transaction",side_effect=AssertionError("content read")) as read:
            for candidate in (object(),self.binding,self.read,append._FixtureAppendBinding(replace(self.read))):
                self.server._project_append_note_fixture=candidate
                body=self.root_page()
                self.assertNotIn(APPEND,body);self.assertIn(CREATE,body)
            self.server._project_append_note_fixture=self.append_binding
            self.server._project_read_only_fixture=replace(self.read)
            self.assertNotIn(APPEND,self.root_page())
            self.server._project_read_only_fixture=self.read
            self.f.latch.set();self.assertTrue(authority._STOP.is_set())
            body=self.root_page();self.assertNotIn(APPEND,body);self.assertNotIn(CREATE,body)
            conn.assert_not_called();read.assert_not_called()
        self.assertEqual(self.snapshot(),before)
        self.f.pin.poison();self.assertNotIn(APPEND,self.root_page())
