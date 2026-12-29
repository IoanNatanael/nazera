"""Actual socketless Handler GET-only PUMP fixture; no emitted execution."""
from contextlib import ExitStack,contextmanager
from dataclasses import replace
import hashlib,importlib.util,json,sys
from pathlib import Path
from unittest.mock import patch
import project_mission_pump_http as bridge
import project_mission_execution as execution
import project_mission_handoff as hand
import security_state as host
import safe_artifacts as safe
import execution_authority as authority
from project_scope import ScopeError
from http_routes import parse
from test_selected_pump_historical import PumpHistoricalTests,NAMES,GOLD

def expected(d):
    last=(10.2849896312,55.9410871032,86.063210928) if d==25000 else (8.69162028856,47.2745919115,72.7301414023)
    return {'status':'PUMP_ARTIFACTS_VERIFIED','execution':'PAUSED_NO_FURTHER_DISPATCH','mode':'demo',
          'operational_authority':False,'evidence_status':'MODEL_ASSUMPTIONS_NOT_MEASURED','measured':False,
          'events':7,'receipts':1,'used':{'steps':1,'tool':1,'local':0,'cloud':0},
          'last':dict(zip(('head_m','hydraulic_w','shaft_w'),last)),
          'artifacts':[{'name':n,'bytes':GOLD[d][n][0],'sha256':GOLD[d][n][1]} for n in NAMES],
          'captured_files':6}

class PumpHTTPTests(PumpHistoricalTests):
    def issue(self,bind=True):
        self.fresh_closed()
        # Actual C already installs the real export guard with synthetic
        # credential discovery. Share that exact module with the Handler.
        self.secrets.update((self.app._session_token,self.rp.read_id,self.original.claim.approval_id))
        self.stack.enter_context(patch.object(self.app,'export_guard',self.guard))
        if bind:self.http=bridge._bind_fixture(self.server,self.reader,self.rp)
    def path(self,p=None,c=None,mid=None):
        return f'/api/projects/{p or self.p}/conversations/{c or self.c}/missions/{mid or self.mid}/pump-result'
    def artifact(self,n):return self.path()+'/artifacts/'+n
    def held(self,path,**kw):
        status,headers,raw=self.response(path,**kw)
        self.assertIn(status,(400,403,404,503))
        self.assertNotIn(b'Content-Disposition:',headers)
        self.assertNotIn(b'PUMP_ARTIFACTS_VERIFIED',raw)
        return status
    def test_s01_actual_get_terminal_four_attachments(self):
        self.issue()
        with patch.object(execution,'run_pump',side_effect=AssertionError('run')) as run, \
             patch.object(execution,'pump_terminal',wraps=execution.pump_terminal) as terminal, \
             patch.object(execution,'pump_download',wraps=execution.pump_download) as download:
            status,headers,raw=self.response(self.path())
            self.assertEqual((status,json.loads(raw)),(200,expected(self.diameter)))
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
                self.assertEqual((len(raw),hashlib.sha256(raw).hexdigest()),GOLD[self.diameter][name])
                sample=Path(__file__).resolve().parents[1]/'docs/examples/nz538-selected-pump'/('a' if self.diameter==25000 else 'b')/name
                self.assertEqual(raw,sample.read_bytes());self.assertEqual(raw,(self.artifacts/name).read_bytes());actual[name]=raw;self.unchanged()
            self.assertEqual(terminal.call_count,10);self.assertEqual(download.call_count,8)
            run.assert_not_called()
            self.assertEqual(sum(map(len,actual.values())),10358 if self.diameter==25000 else 10378)
            self.assertFalse(self.guard.downloadable("curve.svg",actual["curve.svg"]))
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
              ((execution,'pump_terminal'),(execution,'pump_download'),(execution,'_pump_read_approval'),
               (hand,'_read_permit'),(hand,'_selected'),(self.reader,'approved_artifacts'),
               (host,'read_transaction'),(host,'connect'),(safe,'read_snapshot'))]
            for path in (self.path(self.q,self.c),self.path(self.p,self.d),self.path(mid='a'*32)):
                self.assertEqual(self.held(path),404);self.assertEqual(self.held(path+'/artifacts/curve.csv'),404)
            for suffix in ('?x=1','/','/artifacts/../curve.csv','/artifacts/%63urve.csv','/artifacts/unknown','/artifacts/result.txt','/artifacts/action.json','/artifacts/REPORT.MD'):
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
            self.assertEqual(self.held(self.path(),method=b'POST'),403)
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
        self.assertEqual(self.held(self.path().replace('pump-result','offline-demo')),403)
        self.assertEqual(self.held(self.path().replace('pump-result','offline-demo'),method=b'POST'),403)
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
    def test_s04_export_known_secret_and_generic_svg_denial(self):
        self.issue()
        data=(self.artifacts/'curve.csv').read_bytes()
        self.assertFalse(self.guard.downloadable('curve.svg',(self.artifacts/'curve.svg').read_bytes()))
        self.secrets.add('q_m3_h')
        self.held(self.artifact('curve.csv'))
        self.unchanged()
    def test_s05_late_nonselected_tamper(self):
        self.issue();actual=bridge.downloadable
        def tamper(c,name,raw,current):
            allowed=actual(c,name,raw,current)
            if allowed:(self.artifacts/'result.txt').write_bytes(b'tampered after export')
            return allowed
        with patch.object(bridge,'downloadable',tamper):
            self.held(self.artifact('curve.csv'))
        self.assertEqual(self.held(self.path()),503)
        self.assertEqual(self.f.path.read_bytes(),self.initial[4])
        self.assertEqual(self.f.marker.read_bytes(),self.initial[3])
    def test_s06_late_stop_during_terminal_export(self):
        self.issue();actual=self.guard.permitted
        def stop(raw,extra=()):
            result=actual(raw,extra)
            try:data=json.loads(raw)
            except (TypeError,ValueError):return result
            if data==expected(self.diameter):authority._STOP.set()
            return result
        with patch.object(self.guard,'permitted',stop):
            self.held(self.path())
        self.assertEqual(self.held(self.artifact('report.md')),403)
        self.assertEqual(self.f.path.read_bytes(),self.initial[4])
    def test_s07_late_anchor_drift(self):
        self.issue();actual=bridge.downloadable
        def drift(c,name,raw,current):
            allowed=actual(c,name,raw,current)
            if allowed:self.f.marker.write_bytes(b'changed')
            return allowed
        with patch.object(bridge,'downloadable',drift):
            self.held(self.artifact('report.md'))
        self.assertEqual(self.f.path.read_bytes(),self.initial[4])
        self.assertEqual(self.f.marker.read_bytes(),b'changed')
    def test_s08_late_release_export_denial(self):
        self.issue();actual=bridge.downloadable;calls=[]
        def refuse(c,name,raw,current):
            calls.append(name)
            return actual(c,name,raw,current) if len(calls)==1 else False
        with patch.object(bridge,'downloadable',refuse):
            self.assertEqual(self.held(self.artifact('curve.svg')),503)
        self.assertEqual(calls,['curve.svg']*2);self.unchanged()
    def test_s09_late_owner_and_token_drift(self):
        self.issue();actual=bridge.downloadable
        def drift(c,name,raw,current):
            allowed=actual(c,name,raw,current)
            if allowed:self.reader.p=replace(self.rp);self.app._session_token='rotated'
            return allowed
        with patch.object(bridge,'downloadable',drift):
            self.held(self.artifact('curve.csv'))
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

class PumpWrongPolicyTests(SelectedHTTPTests):
    def test_s11_actual_old_selected_policy_denied_before_io(self):
        self.issue();before=self.snap()
        path=self.path().replace('/offline-demo','/pump-result')
        with ExitStack() as st:
            spies=[st.enter_context(patch.object(obj,key,side_effect=AssertionError(key))) for obj,key in
                   ((execution,'pump_terminal'),(execution,'pump_download'),(execution,'run_selected'),
                    (hand,'_read_permit'),(host,'read_transaction'),(safe,'read_snapshot'))]
            self.assertEqual(self.get(path),(403,{'error':'HOLD_DENIED'}))
            self.assertEqual(self.get(path+'/artifacts/curve.csv'),(403,{'error':'HOLD_DENIED'}))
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
        self.assertTrue(hand.pump_isolated(self.server))
        self.assertEqual(self.get(self.path()),(403,{'error':'HOLD_DENIED'}))
        self.assertEqual(self.snap(),before)

from test_project_read_only_http import ProjectReadOnlyTests

class PumpOrphanTests(ProjectReadOnlyTests):
    def test_s13_orphan_first_seen_on_head_and_pairing(self):
        self.assertFalse(hand.pump_isolated(self.server))
        setattr(self.server,bridge.ATTR,None)
        self.assertEqual(self.response('/api/projects',method=b'HEAD')[0],400)
        delattr(self.server,bridge.ATTR)
        self.assertTrue(hand.pump_isolated(self.server))
        self.assertTrue(hand.execution_isolated(self.server))
        with patch.object(self.app,'render_index',side_effect=AssertionError('ordinary render')) as render, \
             patch.object(self.app,'_consume_pair',side_effect=AssertionError('mint')) as mint:
            self.assertEqual(self.response('/')[0],403)
            self.assertEqual(self.response('/api/security/pair',method=b'POST',token=None)[0],403)
            render.assert_not_called();mint.assert_not_called()

class PumpWireTests(PumpHTTPTests):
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
        with patch.object(execution,'pump_terminal',wraps=execution.pump_terminal) as terminal, \
             patch.object(execution,'pump_download',wraps=execution.pump_download) as download:
            h.handle_one_request()
            self.assertEqual((terminal.call_count,download.call_count),(2,2))
        self.assertEqual(h.wfile.calls,1);self.assertTrue(h.close_connection)
        self.unchanged()

    def test_s15_late_permit_expiry(self):
        self.issue();actual=bridge.downloadable
        def expire(c,name,raw,current):
            allowed=actual(c,name,raw,current)
            if allowed:self.reader.p=replace(self.rp,expires_ns=0)
            return allowed
        with patch.object(bridge,'downloadable',expire):
            self.held(self.artifact('report.md'))
        self.assertEqual(self.f.path.read_bytes(),self.initial[4])
        self.assertEqual(self.f.marker.read_bytes(),self.initial[3])

    def test_s16_strict_projection_and_claim_pointer(self):
        self.issue()
        proof=execution.pump_terminal(*bridge._args(bridge.capture(parse('GET',self.path()),self.server,self.app._session_token)[2]))
        for bad in (replace(proof,used=(True,1,0,0)),replace(proof,events=True),
                    replace(proof,measured=True),replace(proof,evidence_status='CONFIRMED'),replace(proof,head_m=float('nan')),
                    replace(proof,operational_authority=True),replace(proof,artifacts=5)):
            with self.assertRaises(ScopeError):bridge.encoded(bad,bridge.capture(parse("GET",self.path()),self.server,self.app._session_token)[2])
        old=getattr(self.server,execution._ATTR)
        setattr(self.server,execution._ATTR,None)
        try:
            self.assertEqual(self.held(self.path()),403)
            self.assertEqual(self.held(self.artifact('curve.csv')),403)
        finally:setattr(self.server,execution._ATTR,old)
        self.unchanged()

    def test_s17_late_second_protected_read_exit_loss(self):
        self.issue();actual=execution.pump_terminal;read=host.read_transaction;calls=[]
        @contextmanager
        def lost(*a,**kw):
            with read(*a,**kw) as db:yield db
            raise OSError('synthetic release read exit lost')
        def terminal(*a,**kw):
            calls.append(1)
            if len(calls)==2:
                with patch.object(host,'read_transaction',lost):return actual(*a,**kw)
            return actual(*a,**kw)
        with patch.object(execution,'pump_terminal',terminal):
            self.assertEqual(self.held(self.artifact('curve.svg')),503)
        self.assertEqual(calls,[1,1]);self.unchanged()

    def test_s18_canonical_stop_latch_before_owner(self):
        self.issue()
        self.assertEqual(self.response(self.path())[0],200)
        with ExitStack() as st:
            spies=[st.enter_context(patch.object(obj,key,side_effect=AssertionError(key))) for obj,key in
                   ((execution,'_pump_read_approval'),(execution,'pump_terminal'),(execution,'pump_download'),
                    (self.reader,'approved_artifacts'),(host,'read_transaction'),(safe,'read_snapshot'))]
            status,reply=self.get('/api/security/emergency-stop',method=b'POST',body=b'{}',
                                  extra=b'Content-Type: application/json\r\nContent-Length: 2\r\n')
            self.assertEqual((status,reply['state'],reply['persistence']),(202,'STOP_REQUESTED','PERSISTENCE_UNCONFIRMED'))
            self.assertTrue(authority._STOP.is_set())
            self.assertEqual(self.held(self.path()),403)
            self.assertEqual(self.held(self.artifact('curve.svg')),403)
            for spy in spies:spy.assert_not_called()
        self.assertEqual(self.f.path.read_bytes(),self.initial[4])
        self.assertEqual(self.f.marker.read_bytes(),self.initial[3])

    def test_s19_http_marker_identity_and_witness_drift(self):
        self.issue()
        old=self.f.pin._pump_result_witness
        self.f.pin._pump_result_witness=replace(old)
        with patch.object(self.reader,'approved_artifacts',side_effect=AssertionError('owner consulted')) as owner:
            self.assertEqual(self.held(self.path()),403)
            self.assertEqual(self.held(self.artifact('curve.svg')),403)
            owner.assert_not_called()
        self.f.pin._pump_result_witness=old
        setattr(self.server,bridge.ATTR,replace(self.http))
        with patch.object(self.reader,'approved_artifacts',side_effect=AssertionError('owner consulted')) as owner:
            self.assertIsNone(self.terminal())
            self.assertIsNone(self.download('curve.svg'))
            with self.assertRaises(ScopeError):bridge._bind_fixture(self.server,self.reader,self.rp)
            owner.assert_not_called()
        setattr(self.server,bridge.ATTR,self.http)
        self.unchanged()

class PumpHTTPBTests(PumpHTTPTests):
    diameter=32000
