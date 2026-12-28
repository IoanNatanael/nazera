"""NZ459 marker only through actual socketless root presentation, no listener."""
from pathlib import Path
from unittest.mock import patch
import unittest
from dataclasses import replace
import test_project_fixture_create_conversation as previous
import project_fixture_create_conversation_http as create
import security_state as host

MARK=b'data-project-create-fixture="1"'

class MarkerTests(unittest.TestCase):
    wire=previous.CreateConversationTests.wire
    response=previous.CreateConversationTests.response
    get=previous.CreateConversationTests.get
    url=previous.CreateConversationTests.url
    snapshot=previous.CreateConversationTests.snapshot

    def setUp(self):
        previous.CreateConversationTests.setUp(self)
        self.stubs["engine"].ROOT=Path(__file__).resolve().parents[1]

    def root_page(self):
        status,_,body=self.response("/",token=None)
        self.assertEqual(status,200)
        return body

    def test_exact_presentation_default_readonly_and_offline(self):
        before=self.snapshot()
        with patch.object(host,"connect",side_effect=AssertionError("write connection")) as conn, \
                patch.object(host,"read_transaction",side_effect=AssertionError("project DB read")) as read:
            self.assertEqual(self.root_page().count(MARK),1)
            del self.server._project_create_conversation_fixture
            with patch.object(create,"_store",side_effect=AssertionError("adapter access")) as store:
                self.assertNotIn(MARK,self.root_page())  # read-only
                del self.server._project_read_only_fixture
                self.assertNotIn(MARK,self.root_page())  # ordinary
                store.assert_not_called()
            self.server._project_read_only_fixture=self.read
            self.server._project_create_conversation_fixture=self.binding
            with patch.object(self.app,"OFFLINE_DEMO",True), \
                    patch.object(create,"_store",side_effect=AssertionError("offline access")) as store:
                body=self.root_page()
                self.assertNotIn(MARK,body);self.assertIn(b'data-offline-demo="1"',body)
                store.assert_not_called()
            conn.assert_not_called();read.assert_not_called()
        self.assertEqual(self.snapshot(),before)

    def test_invalid_foreign_stopped_and_poisoned_not_marked(self):
        before=self.snapshot()
        with patch.object(host,"connect",side_effect=AssertionError("write connection")) as conn, \
                patch.object(host,"read_transaction",side_effect=AssertionError("project DB read")) as read:
            for candidate in (object(),self.read,create._FixtureCreateBinding(replace(self.read))):
                self.server._project_create_conversation_fixture=candidate
                self.assertNotIn(MARK,self.root_page())
            self.server._project_create_conversation_fixture=self.binding
            self.server._project_read_only_fixture=replace(self.read)
            self.assertNotIn(MARK,self.root_page())
            self.server._project_read_only_fixture=self.read
            self.f.latch.set();self.assertNotIn(MARK,self.root_page())
            conn.assert_not_called();read.assert_not_called()
        self.assertEqual(self.snapshot(),before)
        self.f.pin.poison();self.assertNotIn(MARK,self.root_page())
