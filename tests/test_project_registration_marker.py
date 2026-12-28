"""Actual socketless paired registration marker; no project/root query."""
from dataclasses import replace
from pathlib import Path
import unittest
from unittest.mock import patch

import test_project_fixture_register_http as registration
import security_state as host
from project_scope import Store
import restricted_policy

MARK=b'data-project-register-fixture="1"'

class MarkerTests(unittest.TestCase):
    wire=registration.RegistrationTests.wire
    bind=registration.RegistrationTests.bind
    response=registration.RegistrationTests.response

    def setUp(self):
        registration.RegistrationTests.setUp(self)
        self.stubs["engine"].ROOT=Path(__file__).resolve().parents[1]
        registration.RegistrationTests.bind(self)

    def root_body(self):
        status,_,body=self.response("/")
        self.assertEqual(status,200)
        return body

    def test_exact_paired_marker_no_db_or_roots(self):
        reads=self.root_reads
        with patch.object(host,"read_transaction",side_effect=AssertionError("DB")) as rd, \
             patch.object(host,"connect",side_effect=AssertionError("writer")) as wr, \
             patch.object(Store,"create_project",side_effect=AssertionError("write")) as create:
            self.assertEqual(self.root_body().count(MARK),1)
            rd.assert_not_called();wr.assert_not_called();create.assert_not_called()
        self.assertEqual(self.root_reads,reads)
        self.assertNotIn(registration.SLOT.encode(),self.root_body())

    def test_unavailable_default_prepaired_stop_c_and_stale(self):
        reads=self.root_reads
        with patch.object(host,"read_transaction",side_effect=AssertionError("DB")) as rd:
            for b in (None,self.read,replace(self.binding),object()):
                self.server._project_register_fixture=b
                self.assertNotIn(MARK,self.root_body())
            self.server._project_register_fixture=self.binding
            for obj,k,v in ((self.app,"_session_token",None),(self.app,"_session_token","rotated"),
                            (self.app,"OFFLINE_DEMO",True),(self.app,"_closing",True),
                            (restricted_policy,"RESTRICTED_SESSION",False)):
                with patch.object(obj,k,v):self.assertNotIn(MARK,self.root_body())
            self.server._adaptive_budget_preview_fixture=None
            self.assertNotIn(MARK,self.root_body());del self.server._adaptive_budget_preview_fixture
            self.owner.generation="9"*32
            self.assertNotIn(MARK,self.root_body());self.owner.generation=registration.GEN
            self.server._project_read_only_fixture=replace(self.read)
            self.assertNotIn(MARK,self.root_body());self.server._project_read_only_fixture=self.read
            self.f.latch.set();self.assertNotIn(MARK,self.root_body())
            rd.assert_not_called()
        self.assertEqual(self.root_reads,reads)

if __name__=="__main__":unittest.main()
