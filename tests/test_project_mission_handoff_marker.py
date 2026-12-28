"""Current independently preissued owner+permit, actual HTML, no selected IO."""
from contextlib import ExitStack
from dataclasses import replace
from pathlib import Path
import unittest
from unittest.mock import patch

import test_project_mission_handoff_http as prior
import project_mission_handoff as hand
import project_mission_handoff_http as bridge
import project_goal_preflight as goal
import security_state as host
import safe_artifacts as safe
import restricted_policy
from project_native_transaction_owner import ProtectedFixtureStore

MARK=b'data-project-mission-handoff-fixture="1"'

class MarkerTests(unittest.TestCase):
    setUp=prior.HTTPTests.setUp
    bind_goal=prior.HTTPTests.bind_goal
    wire=prior.HTTPTests.wire
    response=prior.HTTPTests.response
    get=prior.HTTPTests.get
    snap=prior.HTTPTests.snap
    issue=prior.HTTPTests.issue
    def page(self,expected):
        self.stubs['engine'].ROOT=Path(__file__).resolve().parents[1]
        status,_,raw=self.response('/')
        self.assertEqual(status,200)
        self.assertEqual(raw.count(MARK),int(expected))
        for value in (self.p,self.c,self.o.a.approval_id,self.o.a.mission_id,self.selected.draft_sha256,
                      str(self.f.workspace),'synthetic-stop-token'):
            self.assertNotIn(value.encode(),raw)
        return raw
    def spies(self,stack):
        return [stack.enter_context(patch.object(obj,key,side_effect=AssertionError(key)))
                for obj,key in ((hand,'_approval'),(hand,'_read_permit'),(hand,'_workspace'),
                                (hand,'prepare_ready'),(hand,'read_ready'),(hand,'verify_current_ready'),
                                (self.o,'consume_handoff'),(goal,'_read'),(goal,'_selected'),
                                (host,'connect'),(host,'read_transaction'),(host,'write_anchor'),
                                (ProtectedFixtureStore,'_scope'),(ProtectedFixtureStore,'_view'),
                                (safe,'read_snapshot'),(safe,'write_text'))]
    def test_exact_positive_without_content(self):
        self.issue();before=self.snap();self.roots.seen.clear()
        with ExitStack() as stack:
            spies=self.spies(stack)
            self.page(True)
            for spy in spies:spy.assert_not_called()
        self.assertEqual(self.roots.seen,[]);self.assertEqual(self.snap(),before)
        self.assertEqual(self.o.calls,0);self.assertFalse(self.folder.exists())
        # Revised status contract: fixture clearance is not execution permission.
        self.assertEqual(self.get('/api/security/status'),(200,{'stopped':True,'available':False,'pending':None,
                          'fixture':'READY_ONLY','fixture_stop_clear':True,'operational_authority':False}))
    def test_missing_orphan_forged_and_modes(self):
        permit=self.issue();before=self.snap()
        with ExitStack() as stack:
            spies=self.spies(stack)
            for key,original in ((hand._ATTR,self.b),(bridge.READ_ATTR,permit)):
                delattr(self.server,key);self.page(False)
                setattr(self.server,key,replace(original));self.page(False)
                setattr(self.server,key,original)
            for obj,key,value in ((self.app,'_session_token',None),(self.app,'_closing',True),
                                  (self.app,'OFFLINE_DEMO',True),(restricted_policy,'OFFLINE_DEMO',True)):
                with patch.object(obj,key,value):self.page(False)
            self.server._adaptive_budget_preview_fixture=None
            self.page(False);del self.server._adaptive_budget_preview_fixture
            self.f.latch.set();self.page(False)
            for spy in spies:spy.assert_not_called()
        self.assertEqual(self.o.calls,0)
    def test_late_session_and_owner_drift(self):
        self.issue();actual=self.o.observe_read
        with ExitStack() as stack:
            spies=self.spies(stack)
            def rotate():
                result=actual();self.app._session_token='rotated';return result
            with patch.object(self.o,'observe_read',side_effect=rotate):self.page(False)
            self.app._session_token='synthetic-stop-token'
            with patch.object(self.o,'observe_read',return_value=self.o.r):self.page(False)
            self.page(True)
            for spy in spies:spy.assert_not_called()
