"""Private metadata marker, actual old/new CAS and historical A F01 sibling."""
from contextlib import ExitStack
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch
import project_pump_input_http as bridge
import project_pump_input as api
import security_state as host
import execution_authority as authority
import project_mission_handoff as hand
import project_mission_pump_http as historical
import project_mission_execution as execution
import project_goal_preflight as goal
import pump_delivery_fixture as recipe
import test_project_pump_input_http as fixtures
import test_project_mission_pump_presentation as old
from http_routes import parse

class _PresentationFixture(fixtures._InputHTTPFixture):
    def setUp(self):
        super().setUp();self.app.e.ROOT=Path(__file__).resolve().parents[1]
    def page(self,phase):
        page=self.app._render_selected_pump_input_fixture(self.server)
        if phase is None:self.assertIsNone(page);return
        self.assertIs(type(page),str)
        for k,v in (('fixture','1'),('project',self.p),('conversation',self.c),('phase',phase)):
            self.assertEqual(page.count('data-selected-pump-input-'+k+'="'+v+'"'),1)
        for private in (self.s.consent_id,self.r.read_id,self.nr.read_id,self.req.goal_sha256,self.req.body_sha256,
                        self.owner.generation,self.owner.session.token,str(self.f.workspace)):
            self.assertNotIn(private,page)
        self.assertNotIn('data-selected-pump-mid=',page)
        self.assertIn('id="selected-pump-input-panel" hidden inert',page)
    def spies(self,st):
        return [st.enter_context(patch.object(o,k,side_effect=AssertionError(k))) for o,k in
                ((api,'read_slot'),(api,'save_input'),(bridge,'_read'),(host,'connect'),(host,'read_transaction'),
                 (self.store,'_view'),(self.store,'_scope'),(self.store,'_transaction'),(self.store,'save_draft'),
                 (self.saver,'consume_save'),(goal,'_read'),(hand,'prepare_ready'),(recipe,'verify_bundle'),(recipe,'verify_pure'))]
    def test_p01_actual_old_new_metadata(self):
        self.bind_http();before=self.snapshot()
        with ExitStack() as st:
            spies=self.spies(st);self.page('OLD')
            for path in ('/','/style.css','/ui.js','/api/projects','/api/security/status'):
                self.assertEqual(self.response(path)[0],403)
            with self.assertRaises(RuntimeError):self.app.render_index(self.server)
            self.assertIsNone(self.app._render_selected_pump_fixture(self.server))
            for spy in spies:spy.assert_not_called()
        self.assertEqual(before,self.snapshot())
        self.assertEqual(self.response(self.path())[0],200)
        with ExitStack() as st:
            dml=self.dml(st)
            self.assertEqual(self.post()[0],200)
            self.assertEqual(len(dml),1)
        after=self.snapshot()
        with ExitStack() as st:
            spies=self.spies(st);self.page('NEW')
            for spy in spies:spy.assert_not_called()
        self.assertEqual(after,self.snapshot());self.assertEqual(self.response(self.path())[0],200)
        self.assertEqual(self.post()[0],403);self.assertEqual(self.saver.calls,1)
        self.assertEqual(before[0][0].ledger_sha256,after[0][0].ledger_sha256)
        self.assertEqual(before[0][2],after[0][2]);self.assertEqual(after[0][2][1:],((),(),(),(),(),()))
        print('ACTUAL_PRESENTATION_PHASES',self.diameter,self.req.goal_sha256)
    def test_p02_phase_lock_and_expiry(self):
        self.bind_http();before=self.snapshot()
        state=bridge._BOUND[self.server]
        with ExitStack() as st:
            spies=self.spies(st)
            state.lock.acquire()
            try:self.page(None)
            finally:state.lock.release()
            for phase in ('PENDING','HOLD','UNKNOWN'):
                state.phase=phase;self.page(None)
            state.phase='OLD'
            with patch.object(self.reader,'observe_read',return_value=replace(self.r,expires_ns=0)):self.page(None)
            with patch.object(self.app,'_session_token','rotated'):self.page(None)
            with patch.object(self.app,'_closing',True):self.page(None)
            self.page('OLD')
            for spy in spies:spy.assert_not_called()
        self.assertEqual(before,self.snapshot())
    def test_p03_orphan_and_mixed_sticky(self):
        self.bind_http();before=self.snapshot()
        with ExitStack() as st:
            spies=self.spies(st);self.page('OLD')
            setattr(self.server,historical.READ_ATTR,None)
            self.page(None);delattr(self.server,historical.READ_ATTR);self.page(None)
            for spy in spies:spy.assert_not_called()
        self.assertEqual(before,self.snapshot())
    def test_p04_late_pair_drift_after_template(self):
        self.bind_http();before=self.snapshot();actual=Path.read_text
        def drift(path,*a,**kw):
            value=actual(path,*a,**kw)
            if path.name=='index.html':self.app._session_token='rotated'
            return value
        with ExitStack() as st:
            spies=self.spies(st)
            with patch.object(Path,'read_text',drift):self.page(None)
            for spy in spies:spy.assert_not_called()
        self.assertEqual(before,self.snapshot())
    def test_p05_anchor_stop_no_content(self):
        self.bind_http();before=self.snapshot()
        with ExitStack() as st:
            spies=self.spies(st);self.page('OLD')
            self.f.marker.write_bytes(b'changed');self.page(None)
            authority._STOP.set();self.page(None)
            for spy in spies:spy.assert_not_called()
        self.assertEqual(self.f.path.read_bytes(),before[1]);self.assertEqual(self.f.marker.read_bytes(),b'changed')

class InputPresentationTests(_PresentationFixture):pass
class InputPresentationBTests(_PresentationFixture):
    diameter=32000

class SiblingResultTests(old.PumpPresentationTests):
    def test_f01_input_orphan_denies_result_before_owner(self):
        self.issue();self.page(True)
        status,_,cap=historical.capture(parse('GET',self.path()),self.server,self.app._session_token)
        self.assertEqual(status,200)
        with ExitStack() as st:
            spies=self.spies(st)
            for k in ('approved_artifacts','observe_artifacts'):
                spies.append(st.enter_context(patch.object(self.reader,k,side_effect=AssertionError(k))))
            setattr(self.server,bridge.READ_ATTR,None)
            for _ in range(2):
                self.page(False)
                self.assertIsNone(historical.presentation(self.server,self.app._session_token,lambda:True))
                self.assertFalse(historical.pinned(cap))
                self.assertEqual(historical.capture(parse('GET',self.path()),self.server,self.app._session_token)[0],403)
                self.assertEqual(historical.execute(cap,lambda:True)[0],503)
                if hasattr(self.server,bridge.READ_ATTR):delattr(self.server,bridge.READ_ATTR)
            for spy in spies:spy.assert_not_called()
        self.unchanged()
