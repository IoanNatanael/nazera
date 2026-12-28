"""Private in-process actual presentation, no selected IO or listener relaxation."""
from contextlib import ExitStack
from dataclasses import replace
import unittest
from unittest.mock import patch
from test_project_mission_execution_http import SelectedHTTPTests
import project_mission_execution_http as bridge
import project_mission_execution as execution
import project_mission_handoff as hand
import project_goal_preflight as goal
import security_state as host
import safe_artifacts as safe
import restricted_policy
from project_native_transaction_owner import ProtectedFixtureStore

MARK='data-selected-offline-fixture="1"'

class MarkerTests(unittest.TestCase):
    setUp=SelectedHTTPTests.setUp
    prepared=SelectedHTTPTests.prepared
    snap=SelectedHTTPTests.snap
    issue=SelectedHTTPTests.issue
    wire=SelectedHTTPTests.wire
    response=SelectedHTTPTests.response
    get=SelectedHTTPTests.get
    path=SelectedHTTPTests.path
    def page(self,positive):
        page=self.app._render_selected_offline_fixture(self.server)
        if not positive:self.assertIsNone(page);return
        self.assertIs(type(page),str);self.assertEqual(page.count(MARK),1)
        for k,v in (('project',self.p),('conversation',self.c),('mid',self.o.a.mission_id)):
            self.assertEqual(page.count('data-selected-offline-'+k+'="'+v+'"'),1)
        for secret in (self.ra.consent_id,self.a.consent_id,self.o.a.approval_id,self.selected.draft_sha256,
                       str(self.f.workspace),self.app._session_token):
            self.assertNotIn(secret,page)
        self.assertIn('id="selected-offline-panel" hidden inert',page)
    def spies(self,stack):
        return [stack.enter_context(patch.object(obj,key,side_effect=AssertionError(key)))
                for obj,key in ((execution,'_run_approval'),(execution,'run_selected'),(execution,'terminal_selected'),
                                (execution,'download_selected'),(hand,'_approval'),(hand,'_read_permit'),(hand,'_workspace'),
                                (hand,'prepare_ready'),(goal,'_read'),(host,'connect'),(host,'read_transaction'),
                                (ProtectedFixtureStore,'_scope'),(ProtectedFixtureStore,'_view'),
                                (safe,'read_snapshot'),(self.ro,'consume_run'),(self.x,'consume_execution'))]
    def test_01_actual_private_renderer_no_selected_content_public_denied(self):
        self.issue();before=self.snap()
        with ExitStack() as st:
            spies=self.spies(st);self.page(True)
            for path in ('/','/style.css','/ui.js','/api/autonomous','/api/projects','/api/security/status'):
                self.assertEqual(self.get(path)[0],403)
            with self.assertRaises(RuntimeError):self.app.render_index(self.server)
            for spy in spies:spy.assert_not_called()
        self.assertEqual(self.snap(),before);self.assertEqual(self.ro.calls,0);self.assertEqual(self.x.calls,0)
    def test_02_default_orphan_modes_read_and_stop(self):
        self.issue(bind=False);self.page(False)
        self.http=bridge._bind_fixture(self.server,self.ro,self.ra,self.a.permit)
        before=self.snap()
        with ExitStack() as st:
            spies=self.spies(st)
            for key,original in ((bridge.ATTR,self.http),(bridge.READ_ATTR,self.a.permit),(execution._ATTR,self.eb)):
                delattr(self.server,key);self.page(False);setattr(self.server,key,replace(original));self.page(False);setattr(self.server,key,original)
            for obj,key,value in ((self.app,'_session_token',None),(self.app,'_closing',True),
                                  (self.app,'OFFLINE_DEMO',True),(restricted_policy,'OFFLINE_DEMO',True)):
                with patch.object(obj,key,value):self.page(False)
            self.server._adaptive_budget_preview_fixture=None;self.page(False);del self.server._adaptive_budget_preview_fixture
            self.page(True);self.f.pin._stop_latch.set();self.page(False)
            for spy in spies:spy.assert_not_called()
        self.assertEqual(self.snap(),before);self.assertEqual(self.ro.calls,0)
    def test_03_stale_observation_pair_and_attempt(self):
        self.issue()
        with ExitStack() as st:
            spies=self.spies(st)
            actual=self.ro.observe_run
            def rotate():
                r=actual();self.app._session_token='rotated';return r
            with patch.object(self.ro,'observe_run',side_effect=rotate):self.page(False)
            self.app._session_token='synthetic-stop-token'
            with patch.object(self.ro,'observe_run',return_value=self.ra):self.page(False)
            with patch.object(self.o,'observe_read',return_value=replace(self.o.r,session=hand.Session('foreign'))):self.page(False)
            self.page(True)
            with bridge._LOCK:bridge._ATTEMPTED.add(self.f.pin)
            self.page(False)
            for spy in spies:spy.assert_not_called()
