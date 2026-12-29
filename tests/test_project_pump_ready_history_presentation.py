"""Private actual same-pin renderer, followed by separate authenticated GETs."""
from contextlib import ExitStack,contextmanager
from dataclasses import replace
from pathlib import Path
import hashlib,json,os,re
from unittest.mock import patch
from test_project_pump_ready_history_http import SamePinHTTPTests
from test_project_mission_pump_http import expected
from test_project_pump_ready_history import history,host,execution,authority,run_lane,recipe,GOLD,NAMES,CReader
import project_pump_ready_history_http as bridge
import project_mission_handoff as hand
import project_goal_preflight as goal
import project_mission_pump_http as old
import project_pump_input as api
import restricted_policy
import safe_artifacts as safe
from project_native_transaction_owner import ProtectedFixtureStore

class SamePinPresentationTests(SamePinHTTPTests):
    def bind_result(self):
        super().bind_result()
        self.app.e.ROOT=Path(__file__).resolve().parents[1]

    def render(self):return self.app._render_selected_pump_fixture(self.server)

    def spies(self,stack):
        return [stack.enter_context(patch.object(o,k,side_effect=AssertionError(k))) for o,k in
                ((history,'_verified'),(history,'current'),(history,'reader'),
                 (execution,'_pump_verified'),(execution,'pump_terminal'),(execution,'pump_download'),
                 (execution,'run_pump'),(hand,'_workspace'),(hand,'_read_fields'),(hand,'_selected'),
                 (hand,'prepare_ready'),(goal,'_read'),(host,'connect'),(host,'read_transaction'),
                 (ProtectedFixtureStore,'_scope'),(ProtectedFixtureStore,'_view'),(ProtectedFixtureStore,'_transaction'),
                 (safe,'read_snapshot'),(safe,'_directory'),(recipe,'reviewed_files'),(recipe,'source_identities'),
                 (recipe,'verify_bundle'),(self.runner,'consume_run'),(self.x,'consume_execution'))]

    def assert_page(self,page):
        self.assertIs(type(page),str)
        marker=re.search(r'<html [^>]+>',page).group()
        self.assertEqual(dict(re.findall(r'(data-selected-[\w-]+)="([^"]*)"',marker)),
                         {'data-selected-pump-fixture':'1','data-selected-pump-project':self.p,
                          'data-selected-pump-conversation':self.c,'data-selected-pump-mid':self.mid})
        for secret in (self.app._session_token,self.cp.original.read_id,self.cp.original.execution_id,
                       self.cp.original.action_id,self.cp.original.record_sha256,self.cp.original.anchor_sha256,
                       self.cp.original.original.claim.approval_id,self.cp.original.original.claim.draft_sha256,
                       self.cp.original.execution_binding.approval.consent_id,self.t.claim_digest,
                       self.q,self.d,str(self.f.workspace),str(self.f.path)):
            self.assertNotIn(secret,page)
        self.assertIn('id="selected-pump-panel" hidden inert',page)
        self.assertIn('id="selected-pump-input-panel" hidden inert',page)
        self.assertIn('Id="selected-pump-verify"'.lower(),page)
        self.assertIn('Verifică manual rezultatul',page)
        for k in ('curve','svg','report','verification'):
            self.assertRegex(page,rf'id="selected-pump-{k}"[^>]+disabled')
        self.assertNotIn('PUMP_ARTIFACTS_VERIFIED',page)

    def test_p01_actual_render_then_five_get(self):
        self.bind_result()
        with ExitStack() as st:
            spies=self.spies(st)
            with patch.object(self.guard,'permitted',side_effect=AssertionError('export during render')) as exp,patch.object(self.guard,'checked_bytes',side_effect=AssertionError('bytes during render')) as checked:
                page=self.render();self.assert_page(page)
                self.assertEqual(page,self.render())
                exp.assert_not_called();checked.assert_not_called()
            for path in ('/','/style.css','/ui.js','/api/autonomous','/api/projects','/api/security/status'):
                self.assertEqual(self.held(path),403)
            with self.assertRaises(RuntimeError):self.app.render_index(self.server)
            for name in ('_render_selected_pump_input_fixture','_render_selected_offline_fixture','_render_selected_software_fixture','_render_selected_research_fixture'):
                self.assertIsNone(getattr(self.app,name)(self.server))
            for spy in spies:spy.assert_not_called()
        self.unchanged()
        self.assertFalse(self.t.context.observing)
        self.assertNotIn(self.pin,history._APPROVED) # no historical permission enrollment during rendering
        out=Path(os.environ['TMPDIR']).parent/'returned'
        out.mkdir(mode=0o700)
        (out/'page.html').write_bytes(page.encode())
        print('ACTUAL_HTML',self.diameter,len(page.encode()),hashlib.sha256(page.encode()).hexdigest(),
              'markers fixture/project/conversation/mid only; panel hidden/inert',flush=True)
        with patch.object(history,'_verified',wraps=history._verified) as verified:
            status,headers,raw=self.response(self.result_path())
            print('GET terminal',status,len(raw),hashlib.sha256(raw).hexdigest(),flush=True)
            self.assertEqual((status,json.loads(raw)),(200,expected(self.diameter)))
            self.assertIn(b'Content-Type: application/json; charset=utf-8',headers)
            (out/'terminal.json').write_bytes(raw);self.unchanged()
            total=0
            for name in NAMES:
                status,headers,raw=self.response(self.artifact_path(name))
                print('GET',name,status,len(raw),hashlib.sha256(raw).hexdigest(),flush=True)
                self.assertEqual(status,200)
                self.assertIn(b'Content-Type: '+old.MIME[name].encode(),headers)
                self.assertIn(b'Content-Disposition: attachment; filename="'+name.encode()+b'"',headers)
                self.assertEqual((len(raw),hashlib.sha256(raw).hexdigest()),GOLD[self.diameter][name])
                sample=Path(__file__).resolve().parents[1]/'docs/examples/nz538-selected-pump'/('a' if self.diameter==25000 else 'b')/name
                self.assertEqual(raw,sample.read_bytes());self.assertEqual(raw,(self.artifacts/name).read_bytes())
                (out/name).write_bytes(raw);total+=len(raw);self.unchanged()
            self.assertEqual(verified.call_count,10)
            self.assertEqual(total,10358 if self.diameter==25000 else 10378)
        self.assert_page(self.render());self.unchanged()

    def test_p02_unbound_and_wrong_owner(self):
        self.completed();self.app.e.ROOT=Path(__file__).resolve().parents[1]
        with ExitStack() as st:
            spies=self.spies(st)
            self.assertIsNone(self.render())
            self.result_binding=bridge._bind_fixture(self.server,self.cr,self.cp)
            self.cr.p=replace(self.cp)
            self.assertIsNone(self.render())
            self.cr.p=self.cp
            with patch.object(self.cr,'observe_history',return_value=self.cp):self.assertIsNone(self.render())
            self.assert_page(self.render())
            for spy in spies:spy.assert_not_called()
        self.unchanged()

    def test_p03_removed_marker_private_renderer_sticky(self):
        self.bind_result();self.assert_page(self.render())
        with ExitStack() as st:
            spies=self.spies(st)
            spies.append(st.enter_context(patch.object(self.cr,'observe_history',side_effect=AssertionError('owner'))))
            delattr(self.server,bridge.READ_ATTR)
            self.assertIsNone(self.render())
            setattr(self.server,bridge.READ_ATTR,self.cp)
            self.assertIsNone(self.render());self.assertEqual(self.held(self.result_path()),403)
            for spy in spies:spy.assert_not_called()
        self.assertTrue(self.ctx.invalid);self.unchanged()

    def test_p04_replaced_on_unrelated_route(self):
        self.bind_result()
        with ExitStack() as st:
            spies=self.spies(st)
            spies.append(st.enter_context(patch.object(self.cr,'approved_history',side_effect=AssertionError('owner'))))
            setattr(self.server,bridge.ATTR,replace(self.result_binding))
            self.assertEqual(self.held('/'),403)
            setattr(self.server,bridge.ATTR,self.result_binding)
            self.assertIsNone(self.render())
            for spy in spies:spy.assert_not_called()
        self.assertTrue(self.ctx.invalid);self.unchanged()

    def test_p05_mixed_sibling(self):
        self.bind_result()
        with ExitStack() as st:
            spies=self.spies(st)
            spies.append(st.enter_context(patch.object(self.cr,'observe_history',side_effect=AssertionError('owner'))))
            setattr(self.server,'_project_mission_research_http_read_permit',None)
            self.assertIsNone(self.render())
            delattr(self.server,'_project_mission_research_http_read_permit')
            self.assertIsNone(self.render())
            for spy in spies:spy.assert_not_called()
        self.unchanged()

    def test_p06_orphan_before_bind(self):
        self.completed();self.app.e.ROOT=Path(__file__).resolve().parents[1]
        setattr(self.server,bridge.READ_ATTR,None)
        self.assertIsNone(self.render());delattr(self.server,bridge.READ_ATTR)
        self.assertIsNone(self.render());self.assertTrue(self.ctx.invalid);self.unchanged()

    def test_p07_session_modes_expiry_stop(self):
        self.bind_result()
        with ExitStack() as st:
            spies=self.spies(st)
            for obj,key,value in ((self.app,'_session_token','rotated'),(self.app,'_closing',True),
                                  (self.app,'OFFLINE_DEMO',True),(restricted_policy,'OFFLINE_DEMO',True),
                                  (restricted_policy,'RESTRICTED_SESSION',False)):
                with patch.object(obj,key,value):self.assertIsNone(self.render())
            self.cr.p=replace(self.cp,original=replace(self.cp.original,expires_ns=0))
            self.assertIsNone(self.render());self.cr.p=self.cp
            self.assert_page(self.render())
            authority._STOP.set();self.assertIsNone(self.render())
            for spy in spies:spy.assert_not_called()
        self.unchanged()

    def test_p14_pair_before_owner_even_direct_metadata_call(self):
        self.bind_result();session=self.app._session_token
        with ExitStack() as st:
            spies=self.spies(st)
            spies.append(st.enter_context(patch.object(self.cr,'approved_history',side_effect=AssertionError('owner'))))
            spies.append(st.enter_context(patch.object(self.cr,'observe_history',side_effect=AssertionError('owner'))))
            with patch.object(self.app,'_session_token','rotated'):
                self.assertIsNone(self.render())
                self.assertIsNone(bridge.presentation(self.server,session,lambda:True))
            with patch.object(restricted_policy,'RESTRICTED_SESSION',False):
                self.assertIsNone(bridge.presentation(self.server,session,lambda:True))
            for spy in spies:spy.assert_not_called()
        self.unchanged()

    def test_p08_anchor_drift(self):
        self.bind_result();self.f.marker.write_bytes(b'changed')
        with ExitStack() as st:
            spies=self.spies(st);self.assertIsNone(self.render())
            for spy in spies:spy.assert_not_called()
        self.assertEqual(self.f.path.read_bytes(),self.initial[1])

    def test_p09_late_owner_drift_on_template_read(self):
        self.bind_result();actual=Path.read_text
        def drift(path,*a,**kw):
            value=actual(path,*a,**kw)
            if path.name=='index.html':self.cr.p=replace(self.cp)
            return value
        with ExitStack() as st:
            spies=self.spies(st)
            with patch.object(Path,'read_text',drift):self.assertIsNone(self.render())
            for spy in spies:spy.assert_not_called()
        self.cr.p=self.cp;self.unchanged()

    def test_p10_late_marker_drift_on_template_read(self):
        self.bind_result();actual=Path.read_text
        def drift(path,*a,**kw):
            value=actual(path,*a,**kw)
            if path.name=='index.html':delattr(self.server,bridge.READ_ATTR)
            return value
        with ExitStack() as st:
            spies=self.spies(st)
            with patch.object(Path,'read_text',drift):self.assertIsNone(self.render())
            setattr(self.server,bridge.READ_ATTR,self.cp)
            self.assertIsNone(self.render())
            for spy in spies:spy.assert_not_called()
        self.assertTrue(self.ctx.invalid);self.unchanged()

    def test_p11_nested_callback_and_active_reader(self):
        self.bind_result()
        calls=[]
        def hook():
            calls.append(1)
            self.assertIsNone(self.render())
            self.assertIsNone(self.term())
        self.cr.hook=hook
        self.assert_page(self.render());self.assertTrue(calls)
        self.cr.hook=None
        orig=host.read_transaction;seen=[]
        @contextmanager
        def active(*a,**kw):
            with orig(*a,**kw) as db:
                seen.append(1);self.assertIsNone(self.render());yield db
        with patch.object(host,'read_transaction',active):self.assertIsNotNone(self.term())
        self.assertEqual(len(seen),2);self.assert_page(self.render());self.unchanged()

    def test_p12_uncertain_reader_exit_quarantine(self):
        self.bind_result();orig=host.read_transaction
        @contextmanager
        def lost(*a,**kw):
            with orig(*a,**kw) as db:yield db;raise RuntimeError('exit lost')
        with patch.object(host,'read_transaction',lost):self.assertIsNone(self.term())
        self.assertTrue(run_lane._READS.get(self.pin))
        with ExitStack() as st:
            spies=self.spies(st)
            spies.append(st.enter_context(patch.object(self.cr,'observe_history',side_effect=AssertionError('owner'))))
            self.assertIsNone(self.render())
            for spy in spies:spy.assert_not_called()
        self.unchanged()

    def test_p13_no_terminal_after_uncertain_run(self):
        self.setup_run()
        self.app.e.ROOT=Path(__file__).resolve().parents[1]
        with patch.object(self.runner,'consume_run',return_value=None):self.assertEqual(self.invoke(),execution.UNCERTAIN)
        self.assertNotIn(self.f.pin,history._TERMINALS)
        self.assertIsNone(self.render())

    def test_p15_renderer_file_content_opens_only_anchor_and_template(self):
        self.bind_result();allowed={host.anchor_path(self.f.path),self.app.e.ROOT/'static/index.html'}
        seen=[];actual=Path.open
        def checked(path,*args,**kwargs):
            self.assertIn(path,allowed)
            mode=args[0] if args else kwargs.get('mode','r')
            self.assertIn(mode,('r','rb'))
            seen.append(path);return actual(path,*args,**kwargs)
        with ExitStack() as st:
            spies=self.spies(st)
            with patch.object(Path,'open',checked),patch('builtins.open',side_effect=AssertionError('unexpected direct open')) as direct,patch('os.open',side_effect=AssertionError('unexpected fd open')) as fd:
                self.assert_page(self.render())
                direct.assert_not_called();fd.assert_not_called()
            for spy in spies:spy.assert_not_called()
        self.assertEqual(set(seen),allowed)
        self.assertEqual(seen.count(self.app.e.ROOT/'static/index.html'),1)
        self.unchanged()

class SamePinPresentationBTests(SamePinPresentationTests):
    diameter=32000
