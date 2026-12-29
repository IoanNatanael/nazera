"""Actual private PUMP presentation; no historical read or launcher."""
from contextlib import ExitStack
from dataclasses import replace
from unittest.mock import patch
import project_mission_pump_http as bridge
import project_mission_execution as execution
import project_mission_handoff as hand
import project_goal_preflight as goal
import security_state as host
import safe_artifacts as safe
import pump_delivery_fixture as recipe
import restricted_policy
import project_mission_pump_schema as pump_schema
from pathlib import Path
from project_native_transaction_owner import ProtectedFixtureStore
from test_project_mission_pump_http import PumpHTTPTests
from http_routes import parse
import project_mission_research_http as research_bridge
from test_project_mission_research_presentation import ResearchPresentationTests

MARK='data-selected-pump-fixture="1"'

class PumpPresentationTests(PumpHTTPTests):
    def page(self,positive):
        page=self.app._render_selected_pump_fixture(self.server)
        if not positive:self.assertIsNone(page);return
        self.assertIs(type(page),str);self.assertEqual(page.count(MARK),1)
        for k,v in (('project',self.p),('conversation',self.c),('mid',self.mid)):
            self.assertEqual(page.count('data-selected-pump-'+k+'="'+v+'"'),1)
        for secret in (self.ra.consent_id,self.eb.approval.consent_id,self.rp.read_id,self.rp.execution_id,self.rp.action_id,
                       self.rp.record_sha256,self.rp.anchor_sha256,self.original.claim.draft_sha256,
                       self.b.approval.approval_id,str(self.f.workspace),self.app._session_token):
            self.assertNotIn(secret,page)
        self.assertIn('id="selected-pump-panel" hidden inert',page)
        self.assertNotIn('data-selected-offline-fixture="1"',page)
    def spies(self,stack):
        return [stack.enter_context(patch.object(obj,key,side_effect=AssertionError(key)))
                for obj,key in ((execution,'_pump_read_approval'),(execution,'run_pump'),
                                (execution,'pump_terminal'),(execution,'pump_download'),
                                (hand,'_approval'),(hand,'_read_permit'),(hand,'_workspace'),
                                (hand,'prepare_ready'),(goal,'_read'),(host,'connect'),(host,'read_transaction'),
                                (ProtectedFixtureStore,'_scope'),(ProtectedFixtureStore,'_view'),
                                (safe,'read_snapshot'),(safe,'_directory'),(recipe,'reviewed_files'),(recipe,'source_identities'),
                                (recipe,'verify_bundle'),(recipe,'verify_pure'),(hand,'_common'),
                                (ProtectedFixtureStore,'_transaction'),(self.ro,'consume_run'),(self.x,'consume_execution'))]
    def test_p01_actual_private_renderer_no_selected_content_public_denied(self):
        self.issue()
        with ExitStack() as st:
            spies=self.spies(st);self.page(True)
            for path in ('/','/style.css','/ui.js','/api/autonomous','/api/projects','/api/security/status'):
                self.assertEqual(self.get(path)[0],403)
            with self.assertRaises(RuntimeError):self.app.render_index(self.server)
            self.assertIsNone(self.app._render_selected_offline_fixture(self.server))
            self.assertIsNone(self.app._render_selected_software_fixture(self.server))
            for spy in spies:spy.assert_not_called()
        self.unchanged()
    def test_p02_orphan_wrong_modes_and_owner_drift(self):
        self.issue(bind=False);self.page(False)
        self.http=bridge._bind_fixture(self.server,self.reader,self.rp)
        with ExitStack() as st:
            spies=self.spies(st)
            for key,original in ((bridge.ATTR,self.http),(bridge.READ_ATTR,self.rp),(hand._ATTR,self.b),(execution._ATTR,self.eb)):
                delattr(self.server,key);self.page(False);setattr(self.server,key,replace(original));self.page(False);setattr(self.server,key,original)
            for obj,key,value in ((self.app,'_session_token',None),(self.app,'_closing',True),
                                  (self.app,'OFFLINE_DEMO',True),(restricted_policy,'OFFLINE_DEMO',True)):
                with patch.object(obj,key,value):self.page(False)
            for key in ('_adaptive_budget_preview_fixture','_project_mission_software_http_fixture','_project_mission_execution_http_read_permit'):
                setattr(self.server,key,None);self.page(False);delattr(self.server,key)
            self.reader.p=replace(self.rp);self.page(False);self.reader.p=self.rp
            with patch.object(self.reader,'observe_artifacts',return_value=self.rp):self.page(False)
            actual=self.reader.p
            self.reader.p=replace(self.rp,expires_ns=0);self.page(False);self.reader.p=actual
            self.page(True)
            for spy in spies:spy.assert_not_called()
        self.unchanged()
    def test_p03_pair_rotation_and_stop(self):
        self.issue()
        with ExitStack() as st:
            spies=self.spies(st)
            actual=self.reader.observe_artifacts
            def rotate():
                r=actual();self.app._session_token='rotated';return r
            with patch.object(self.reader,'observe_artifacts',side_effect=rotate):self.page(False)
            self.app._session_token='synthetic-stop-token';self.page(True)
            session=self.o.observe_session()
            current=self.o.observe_session;calls=[]
            def session_drift():
                calls.append(1)
                return replace(session,closing=True) if len(calls)>=2 else current()
            with patch.object(self.o,'observe_session',side_effect=session_drift):self.page(False)
            self.f.pin._stop_latch.set();self.page(False)
            for spy in spies:spy.assert_not_called()
        self.assertEqual(self.f.path.read_bytes(),self.initial[4])
        self.assertEqual(self.f.marker.read_bytes(),self.initial[3])
    def test_p04_anchor_drift_marker_denied(self):
        self.issue();self.f.marker.write_bytes(b'changed')
        with ExitStack() as st:
            spies=self.spies(st);self.page(False)
            for spy in spies:spy.assert_not_called()
        self.assertEqual(self.f.path.read_bytes(),self.initial[4]);self.assertEqual(self.f.marker.read_bytes(),b'changed')

    def test_p05_late_drift_after_actual_html_read(self):
        self.issue()
        actual=Path.read_text
        def drift(path,*a,**kw):
            value=actual(path,*a,**kw)
            if path.name=='index.html':self.reader.p=replace(self.rp)
            return value
        with ExitStack() as st:
            spies=self.spies(st)
            with patch.object(Path,'read_text',drift):self.page(False)
            for spy in spies:spy.assert_not_called()
        self.reader.p=self.rp;self.unchanged()


    def test_p06_research_orphan_is_sticky_before_owner(self):
        self.issue();self.page(True)
        status,_,cap=bridge.capture(parse('GET',self.path()),self.server,self.app._session_token)
        self.assertEqual(status,200)
        with ExitStack() as st:
            spies=self.spies(st)
            for key in ('approved_artifacts','observe_artifacts'):
                spies.append(st.enter_context(patch.object(self.reader,key,side_effect=AssertionError(key))))
            setattr(self.server,research_bridge.READ_ATTR,None)
            for _ in range(2):
                self.page(False)
                self.assertFalse(bridge.pinned(cap))
                self.assertEqual(bridge.capture(parse('GET',self.path()),self.server,self.app._session_token)[0],403)
                self.assertEqual(bridge.execute(cap,lambda:True)[0],503)
                if hasattr(self.server,research_bridge.READ_ATTR):delattr(self.server,research_bridge.READ_ATTR)
            for spy in spies:spy.assert_not_called()
        self.unchanged()

class PumpPresentationBTests(PumpPresentationTests):
    diameter=32000

class SiblingResearchTests(ResearchPresentationTests):
    def test_p07_pump_orphan_is_sticky_before_owner(self):
        self.issue();self.page(True)
        status,_,cap=research_bridge.capture(parse('GET',self.path()),self.server,self.app._session_token)
        self.assertEqual(status,200)
        with ExitStack() as st:
            spies=self.spies(st)
            for key in ('approved_artifacts','observe_artifacts'):
                spies.append(st.enter_context(patch.object(self.reader,key,side_effect=AssertionError(key))))
            setattr(self.server,bridge.READ_ATTR,None)
            for _ in range(2):
                self.page(False)
                self.assertFalse(research_bridge.pinned(cap))
                self.assertEqual(research_bridge.capture(parse('GET',self.path()),self.server,self.app._session_token)[0],403)
                self.assertEqual(research_bridge.execute(cap,lambda:True)[0],503)
                if hasattr(self.server,bridge.READ_ATTR):delattr(self.server,bridge.READ_ATTR)
            for spy in spies:spy.assert_not_called()
        self.unchanged()
