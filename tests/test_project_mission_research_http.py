"""Actual socketless Handler GET-only RESEARCH fixture; no emitted execution."""
from contextlib import ExitStack,contextmanager
from dataclasses import replace
import hashlib,importlib.util,json,sys
from pathlib import Path
from unittest.mock import patch
import project_mission_research_http as bridge
import project_mission_execution as execution
import project_mission_handoff as hand
import security_state as host
import safe_artifacts as safe
import execution_authority as authority
from project_scope import ScopeError
from http_routes import parse
from test_selected_research_historical import ResearchHistoricalTests,NAMES,EXPECTED as PINS

EXPECTED={'status':'BIBLIOGRAPHIC_ARTIFACTS_VERIFIED','execution':'PAUSED_NO_FURTHER_DISPATCH','mode':'demo',
          'operational_authority':False,'evidence_status':'UNVERIFIED_METADATA','scientific_validation':'UNCONFIRMED','events':7,'receipts':1,
          'used':{'steps':1,'tool':1,'local':0,'cloud':0},'artifacts':list(NAMES),'captured_files':6}

class ResearchHTTPTests(ResearchHistoricalTests):
    def issue(self,bind=True):
        self.fresh_closed()
        # Actual C already installs the real export guard with synthetic
        # credential discovery. Share that exact module with the Handler.
        self.secrets.update((self.app._session_token,self.rp.read_id,self.original.claim.approval_id))
        self.stack.enter_context(patch.object(self.app,'export_guard',self.guard))
        if bind:self.http=bridge._bind_fixture(self.server,self.reader,self.rp)
    def path(self,p=None,c=None,mid=None):
        return f'/api/projects/{p or self.p}/conversations/{c or self.c}/missions/{mid or self.mid}/research-result'
    def artifact(self,n):return self.path()+'/artifacts/'+n
    def held(self,path,**kw):
        status,headers,raw=self.response(path,**kw)
        self.assertIn(status,(400,403,404,503))
        self.assertNotIn(b'Content-Disposition:',headers)
        self.assertNotIn(b'BIBLIOGRAPHIC_ARTIFACTS_VERIFIED',raw)
        return status
    def test_s01_actual_get_terminal_four_attachments(self):
        self.issue()
        with patch.object(execution,'run_research',side_effect=AssertionError('run')) as run, \
             patch.object(execution,'research_terminal',wraps=execution.research_terminal) as terminal, \
             patch.object(execution,'research_download',wraps=execution.research_download) as download:
            status,headers,raw=self.response(self.path())
            self.assertEqual((status,json.loads(raw)),(200,EXPECTED))
            self.assertIn(b'Cache-Control: no-store',headers);self.assertIn(b'X-Content-Type-Options: nosniff',headers)
            for x in (self.p,self.c,self.mid,self.rp.read_id,self.rp.execution_id,self.rp.record_sha256,self.app._session_token,str(self.folder)):
                self.assertNotIn(x.encode(),raw)
            self.unchanged()
            actual={}
            for name in NAMES:
                status,headers,raw=self.response(self.artifact(name))
                self.assertEqual(status,200)
                self.assertIn(b'Content-Disposition: attachment; filename="'+name.encode()+b'"',headers)
                self.assertIn(b'Content-Type: '+bridge.MIME[name].encode(),headers)
                self.assertIn(b'Content-Security-Policy: '+self.app.DOWNLOAD_CSP.encode(),headers)
                self.assertIn(b'Cache-Control: no-store',headers)
                self.assertIn(b'X-Content-Type-Options: nosniff',headers)
                self.assertIn(b'Referrer-Policy: no-referrer',headers)
                self.assertEqual((len(raw),hashlib.sha256(raw).hexdigest()),PINS[name])
                sample=Path(__file__).resolve().parents[1]/'docs/examples/nz527-selected-research'/name
                self.assertEqual(raw,sample.read_bytes());actual[name]=raw;self.unchanged()
            self.assertEqual(terminal.call_count,10);self.assertEqual(download.call_count,8)
            run.assert_not_called()
        for name in NAMES:
            status,_,cap=bridge.capture(parse('GET',self.artifact(name)),self.server,self.app._session_token)
            self.assertEqual(status,200)
            self.assertFalse(bridge.downloadable(cap,name,actual[name]+b'x',lambda:True))
            self.assertFalse(bridge.downloadable(cap,'action.json',actual[name],lambda:True))
        print('ACTUAL_HTTP',self.mid,self.rp.record_sha256,self.rp.terminal_pair,
              [(n,len(b),hashlib.sha256(b).hexdigest()) for n,b in actual.items()])
    def test_s02_foreign_and_malformed_before_owner_io(self):
        self.issue()
        with ExitStack() as st:
            spies=[st.enter_context(patch.object(obj,key,side_effect=AssertionError(key))) for obj,key in
              ((execution,'research_terminal'),(execution,'research_download'),(execution,'_research_read_approval'),
               (hand,'_read_permit'),(hand,'_selected'),(self.reader,'approved_artifacts'),
               (host,'read_transaction'),(host,'connect'),(safe,'read_snapshot'))]
            for path in (self.path(self.q,self.c),self.path(self.p,self.d),self.path(mid='a'*32)):
                self.assertEqual(self.held(path),404);self.assertEqual(self.held(path+'/artifacts/sources.json'),404)
            for suffix in ('?x=1','/','/artifacts/../sources.json','/artifacts/%73ources.json','/artifacts/unknown','/artifacts/result.txt','/artifacts/action.json','/artifacts/REPORT.MD'):
                with self.assertRaises(ValueError):parse('GET',self.path()+suffix)
                self.assertEqual(self.held(self.path()+suffix),400)
            for extra in (b'Content-Length: 1\r\n',b'Content-Length: 0\r\nContent-Length: 0\r\n',
                          b'Content-Type: application/json\r\n',b'Content-Encoding: gzip\r\n',b'Transfer-Encoding: chunked\r\n',
                          b'Expect: 100-continue\r\n',b'Host: localhost:8773\r\n',
                          b'Origin: http://localhost:8773\r\nOrigin: http://localhost:8773\r\n'):
                self.assertEqual(self.held(self.path(),extra=extra),400)
            self.assertEqual(self.held(self.path(),token=None),403)
            self.assertEqual(self.held(self.path(),token=b'wrong'),403)
            self.assertEqual(self.held(self.path(),host_header=b'evil.invalid'),400)
            self.assertEqual(self.held(self.path(),extra=b'X-Studio-Token: synthetic-stop-token\r\n'),403)
            self.assertEqual(self.held(self.path(),method=b'POST'),400)
            self.assertEqual(self.held(self.path(),method=b'HEAD'),400)
            self.assertEqual(self.held(self.path(),extra=b'Sec-Fetch-Site: same-origin\r\nSec-Fetch-Site: same-origin\r\n'),400)
            self.assertEqual(self.held(self.path(),extra=b'Origin: http://127.0.0.1:8773\r\n'),400)
            self.assertEqual(self.held(self.path(),extra=b'X-Extra: one\r\nX-Extra: two\r\n'),400)
            for spy in spies:spy.assert_not_called()
        self.unchanged()
    def test_s03_default_forged_wrong_owner_orphan_and_legacy(self):
        self.issue(bind=False)
        self.assertEqual(self.held(self.path()),403)
        self.assertEqual(self.held('/'),403)
        self.assertEqual(self.held('/api/autonomous'),403)
        self.assertEqual(self.held(self.path().replace('research-result','offline-demo')),403)
        self.assertEqual(self.held(self.path().replace('research-result','offline-demo'),method=b'POST'),403)
        with self.assertRaises(ScopeError):bridge._bind_fixture(self.server,self.ro,self.rp)
        self.http=bridge._bind_fixture(self.server,self.reader,self.rp)
        setattr(self.server,bridge.ATTR,replace(self.http))
        self.assertEqual(self.held(self.path()),403)
        setattr(self.server,bridge.ATTR,self.http)
        setattr(self.server,bridge.READ_ATTR,replace(self.rp))
        self.assertEqual(self.held(self.path()),403)
        setattr(self.server,bridge.READ_ATTR,self.rp)
        self.reader.p=replace(self.rp)
        self.assertEqual(self.held(self.path()),503)
        self.reader.p=self.rp
        for key in ('_adaptive_budget_preview_fixture','_project_mission_software_http_fixture',
                    '_project_mission_execution_http_read_permit','_project_goal_preflight_fixture','_project_mission_handoff_read_permit'):
            setattr(self.server,key,None)
            self.assertEqual(self.held(self.path()),403)
            delattr(self.server,key)
        with patch.object(self.app,'OFFLINE_DEMO',True):self.assertEqual(self.held(self.path()),403)
        with patch.object(self.app,'_closing',True):self.assertEqual(self.held(self.path()),403)
        delattr(self.server,bridge.ATTR);delattr(self.server,bridge.READ_ATTR)
        # Even with original read marker removed the observed server remains isolated.
        old=self.server._project_read_only_fixture;del self.server._project_read_only_fixture
        try:
            self.assertEqual(self.held(self.path()),403)
            self.assertEqual(self.held('/'),403)
            self.assertEqual(self.held('/api/autonomous'),403)
        finally:self.server._project_read_only_fixture=old
        self.unchanged()
    def test_s04_export_known_secret_and_generic_py_denial(self):
        self.issue()
        data=(self.artifacts/'sources.json').read_bytes()
        self.assertFalse(self.guard.downloadable('untrusted.py',data))
        self.secrets.add('UNVERIFIED_METADATA')
        self.held(self.artifact('sources.json'))
        self.unchanged()
    def test_s05_late_nonselected_tamper(self):
        self.issue();actual=self.guard.downloadable
        def tamper(name,raw,extra=()):
            allowed=actual(name,raw,extra=extra)
            if allowed:(self.artifacts/'result.txt').write_bytes(b'tampered after export')
            return allowed
        with patch.object(self.guard,'downloadable',tamper):
            self.held(self.artifact('sources.json'))
        self.assertEqual(self.held(self.path()),503)
        self.assertEqual(self.f.path.read_bytes(),self.initial[4])
        self.assertEqual(self.f.marker.read_bytes(),self.initial[3])
    def test_s06_late_stop_during_terminal_export(self):
        self.issue();actual=self.guard.permitted
        def stop(raw,extra=()):
            result=actual(raw,extra)
            try:data=json.loads(raw)
            except (TypeError,ValueError):return result
            if data==EXPECTED:authority._STOP.set()
            return result
        with patch.object(self.guard,'permitted',stop):
            self.held(self.path())
        self.assertEqual(self.held(self.artifact('report.md')),403)
        self.assertEqual(self.f.path.read_bytes(),self.initial[4])
    def test_s07_late_anchor_drift(self):
        self.issue();actual=self.guard.downloadable
        def drift(name,raw,extra=()):
            allowed=actual(name,raw,extra=extra)
            if allowed:self.f.marker.write_bytes(b'changed')
            return allowed
        with patch.object(self.guard,'downloadable',drift):
            self.held(self.artifact('report.md'))
        self.assertEqual(self.f.path.read_bytes(),self.initial[4])
        self.assertEqual(self.f.marker.read_bytes(),b'changed')
    def test_s08_late_release_export_denial(self):
        self.issue();actual=self.guard.downloadable;calls=[]
        def refuse(name,raw,extra=()):
            calls.append(name)
            return actual(name,raw,extra=extra) if len(calls)==1 else False
        with patch.object(self.guard,'downloadable',refuse):
            self.assertEqual(self.held(self.artifact('fixture-response.json')),503)
        self.assertEqual(calls,['fixture-response.json']*2);self.unchanged()
    def test_s09_late_owner_and_token_drift(self):
        self.issue();actual=self.guard.downloadable
        def drift(name,raw,extra=()):
            allowed=actual(name,raw,extra=extra)
            if allowed:self.reader.p=replace(self.rp);self.app._session_token='rotated'
            return allowed
        with patch.object(self.guard,'downloadable',drift):
            self.held(self.artifact('sources.json'))
        self.assertEqual(self.f.path.read_bytes(),self.initial[4])
        self.assertEqual(self.f.marker.read_bytes(),self.initial[3])
    def test_s10_negative_checked_read_exit(self):
        self.issue();actual=host.read_transaction
        @contextmanager
        def lost(*a,**kw):
            with actual(*a,**kw) as db:yield db
            raise OSError('synthetic checked read lost')
        with patch.object(host,'read_transaction',lost):
            self.assertEqual(self.held(self.artifact('verification.json')),503)
        self.unchanged()


from test_project_mission_execution_http import SelectedHTTPTests

class ResearchWrongPolicyTests(SelectedHTTPTests):
    def test_s11_actual_old_selected_policy_denied_before_io(self):
        self.issue();before=self.snap()
        path=self.path().replace('/offline-demo','/research-result')
        with ExitStack() as st:
            spies=[st.enter_context(patch.object(obj,key,side_effect=AssertionError(key))) for obj,key in
                   ((execution,'research_terminal'),(execution,'research_download'),(execution,'run_selected'),
                    (hand,'_read_permit'),(host,'read_transaction'),(safe,'read_snapshot'))]
            self.assertEqual(self.get(path),(403,{'error':'HOLD_DENIED'}))
            self.assertEqual(self.get(path+'/artifacts/sources.json'),(403,{'error':'HOLD_DENIED'}))
            for spy in spies:spy.assert_not_called()
        self.assertEqual(self.snap(),before)
        self.assertEqual((self.ro.calls,self.x.calls),(0,0))

    def test_s12_old_selected_mixed_orphan_sticky(self):
        self.issue();before=self.snap()
        setattr(self.server,bridge.READ_ATTR,None)
        import project_mission_execution_http as old_offline
        import project_mission_software_http as old_software
        with patch.object(old_offline,'presentation',side_effect=AssertionError('old presentation')) as offline, \
             patch.object(old_software,'presentation',side_effect=AssertionError('old presentation')) as software:
            self.assertIsNone(self.app._render_selected_offline_fixture(self.server))
            self.assertIsNone(self.app._render_selected_software_fixture(self.server))
            self.assertEqual(self.get('/api/autonomous'),(403,{'error':'HOLD_DENIED'}))
            delattr(self.server,bridge.READ_ATTR)
            self.assertIsNone(self.app._render_selected_offline_fixture(self.server))
            self.assertIsNone(self.app._render_selected_software_fixture(self.server))
            offline.assert_not_called();software.assert_not_called()
        self.assertTrue(hand.research_isolated(self.server))
        self.assertEqual(self.get(self.path()),(403,{'error':'HOLD_DENIED'}))
        self.assertEqual(self.snap(),before)

from test_project_read_only_http import ProjectReadOnlyTests

class ResearchOrphanTests(ProjectReadOnlyTests):
    def test_s13_orphan_first_seen_on_head_and_pairing(self):
        self.assertFalse(hand.research_isolated(self.server))
        setattr(self.server,bridge.ATTR,None)
        self.assertEqual(self.response('/api/projects',method=b'HEAD')[0],400)
        delattr(self.server,bridge.ATTR)
        self.assertTrue(hand.research_isolated(self.server))
        self.assertTrue(hand.execution_isolated(self.server))
        with patch.object(self.app,'render_index',side_effect=AssertionError('ordinary render')) as render, \
             patch.object(self.app,'_consume_pair',side_effect=AssertionError('mint')) as mint:
            self.assertEqual(self.response('/')[0],403)
            self.assertEqual(self.response('/api/security/pair',method=b'POST',token=None)[0],403)
            render.assert_not_called();mint.assert_not_called()

class ResearchWireTests(ResearchHTTPTests):
    def test_s14_wire_loss_no_second_response(self):
        self.issue()
        from io import BytesIO
        from test_stop_admission import FakeSocket
        class Lost(BytesIO):
            def __init__(self):super().__init__();self.calls=0
            def write(self,raw):
                self.calls+=1
                raise BrokenPipeError('synthetic write lost')
        h=self.app.Handler.__new__(self.app.Handler)
        h.request=FakeSocket(self.wire(self.artifact('report.md')),self.clock)
        h.rfile=h.request.input;h.wfile=Lost();h.server=self.server
        h.client_address=('127.0.0.1',1);h.close_connection=True
        with patch.object(execution,'research_terminal',wraps=execution.research_terminal) as terminal, \
             patch.object(execution,'research_download',wraps=execution.research_download) as download:
            h.handle_one_request()
            self.assertEqual((terminal.call_count,download.call_count),(2,2))
        self.assertEqual(h.wfile.calls,1);self.assertTrue(h.close_connection)
        self.unchanged()

    def test_s15_late_permit_expiry(self):
        self.issue();actual=self.guard.downloadable
        def expire(name,raw,extra=()):
            allowed=actual(name,raw,extra=extra)
            if allowed:self.reader.p=replace(self.rp,expires_ns=0)
            return allowed
        with patch.object(self.guard,'downloadable',expire):
            self.held(self.artifact('report.md'))
        self.assertEqual(self.f.path.read_bytes(),self.initial[4])
        self.assertEqual(self.f.marker.read_bytes(),self.initial[3])

    def test_s16_strict_projection_and_claim_pointer(self):
        self.issue()
        proof=execution.research_terminal(*bridge._args(bridge.capture(parse('GET',self.path()),self.server,self.app._session_token)[2]))
        for bad in (replace(proof,used=(True,1,0,0)),replace(proof,events=True),
                    replace(proof,scientific_validation='VERIFIED'),replace(proof,evidence_status='CONFIRMED'),
                    replace(proof,operational_authority=True),replace(proof,artifacts=5)):
            with self.assertRaises(ScopeError):bridge.encoded(bad)
        old=getattr(self.server,execution._ATTR)
        setattr(self.server,execution._ATTR,None)
        try:
            self.assertEqual(self.held(self.path()),403)
            self.assertEqual(self.held(self.artifact('sources.json')),403)
        finally:setattr(self.server,execution._ATTR,old)
        self.unchanged()
