"""Fresh actual same-pin protected input through C-only socketless HTTP."""
from contextlib import ExitStack,contextmanager
from dataclasses import replace
from io import BytesIO
from pathlib import Path
import hashlib,json,os
from unittest.mock import patch
from test_project_pump_ready_history import HistoryTests,CReader,GOLD,NAMES,history,host,execution,authority,run_lane
from test_project_mission_pump_http import expected
from test_stop_admission import FakeSocket
from project_scope import ScopeError
import project_pump_ready_history_http as http
import project_mission_pump_http as old

class SamePinHTTPTests(HistoryTests):
    def bind_result(self):
        self.completed()
        self.secrets.update((self.cp.original.read_id,self.cp.original.original.claim.approval_id,
                             self.cp.original.execution_binding.approval.consent_id))
        self.result_binding=http._bind_fixture(self.server,self.cr,self.cp)

    def result_path(self,p=None,c=None,mid=None):
        return f'/api/projects/{p or self.p}/conversations/{c or self.c}/missions/{mid or self.mid}/pump-result'

    def artifact_path(self,n):return self.result_path()+'/artifacts/'+n

    def held(self,path,**kw):
        status,headers,raw=self.response(path,**kw)
        self.assertIn(status,(400,403,404,503))
        self.assertNotIn(b'Content-Disposition:',headers)
        self.assertNotIn(b'PUMP_ARTIFACTS_VERIFIED',raw)
        return status

    def test_s01_actual_same_pin_five_get(self):
        self.bind_result()
        with patch.object(history,'_verified',wraps=history._verified) as verified:
            status,headers,raw=self.response(self.result_path())
            print('GET terminal',status,len(raw),hashlib.sha256(raw).hexdigest(),flush=True)
            self.assertEqual((status,json.loads(raw)),(200,expected(self.diameter)))
            for value in (self.p,self.c,self.mid,self.cp.original.read_id,self.cp.original.execution_id,
                          self.cp.original.record_sha256,self.app._session_token,str(self.folder)):
                self.assertNotIn(value.encode(),raw)
            self.assertIn(b'Content-Type: application/json; charset=utf-8',headers)
            self.unchanged();self.assertEqual(verified.call_count,2)
            result={}
            for name in NAMES:
                status,headers,raw=self.response(self.artifact_path(name))
                print('GET',name,status,len(raw),hashlib.sha256(raw).hexdigest(),flush=True)
                self.assertEqual(status,200)
                for header in (b'Content-Disposition: attachment; filename="'+name.encode()+b'"',
                               b'Content-Type: '+old.MIME[name].encode(),
                               b'Content-Security-Policy: '+self.app.DOWNLOAD_CSP.encode(),
                               b'Cache-Control: no-store',b'X-Content-Type-Options: nosniff',
                               b'Referrer-Policy: no-referrer',b'Content-Length: '+str(len(raw)).encode()):
                    self.assertIn(header,headers)
                self.assertEqual((len(raw),hashlib.sha256(raw).hexdigest()),GOLD[self.diameter][name])
                sample=Path(__file__).resolve().parents[1]/'docs/examples/nz538-selected-pump'/('a' if self.diameter==25000 else 'b')/name
                self.assertEqual(raw,sample.read_bytes());self.assertEqual(raw,(self.artifacts/name).read_bytes())
                result[name]=raw;self.unchanged()
            self.assertEqual(verified.call_count,10)
        self.assertFalse(self.guard.downloadable('curve.svg',result['curve.svg']))
        out=Path(os.environ['TMPDIR']).parent/'returned'
        out.mkdir(mode=0o700)
        for name,raw in result.items():(out/name).write_bytes(raw)
        self.assertEqual(sum(map(len,result.values())),10358 if self.diameter==25000 else 10378)

    def test_s02_foreign_auth_framing_routes_before_io(self):
        self.bind_result()
        with ExitStack() as st:
            spies=[st.enter_context(patch.object(o,k,side_effect=AssertionError(k))) for o,k in
                   ((self.cr,'approved_history'),(history,'_verified'),(host,'read_transaction'),(host,'connect'))]
            for path in (self.result_path(self.q,self.c),self.result_path(self.p,self.d),self.result_path(mid='a'*32)):
                self.assertEqual(self.held(path),404);self.assertEqual(self.held(path+'/artifacts/curve.csv'),404)
            for suffix in ('?x=1','/','/artifacts/../curve.csv','/artifacts/%63urve.csv','/artifacts/action.json','/artifacts/result.txt'):
                self.assertEqual(self.held(self.result_path()+suffix),400)
            for extra in (b'Content-Length: 1\r\n',b'Content-Length: 0\r\nContent-Length: 0\r\n',
                          b'Content-Type: application/json\r\n',b'Content-Encoding: gzip\r\n',
                          b'Transfer-Encoding: chunked\r\n',b'Expect: 100-continue\r\n',
                          b'Host: localhost:8773\r\n',b'Origin: http://127.0.0.1:8773\r\n',
                          b'X-Extra: one\r\nX-Extra: two\r\n'):
                self.assertEqual(self.held(self.result_path(),extra=extra),400)
            for token in (None,b'bad'):self.assertEqual(self.held(self.result_path(),token=token),403)
            self.assertEqual(self.held(self.result_path(),method=b'HEAD'),400)
            self.assertEqual(self.held(self.result_path(),method=b'POST'),400)
            for path in ('/','/api/autonomous',self.path(),self.result_path().replace('pump-result','offline-demo')):
                self.assertEqual(self.held(path),403)
            for spy in spies:spy.assert_not_called()
        self.unchanged()

    def test_s03_no_binding_old_and_forged(self):
        self.completed()
        self.assertEqual(self.held(self.result_path()),403)
        with self.assertRaises(ScopeError):old._bind_fixture(self.server,self.cr,self.cp.original)
        with self.assertRaises(ScopeError):http._bind_fixture(self.server,self.runner,self.cp)
        self.assertIsNotNone(self.term())
        with self.assertRaises(ScopeError):http._bind_fixture(self.server,CReader(self.cp),self.cp)
        self.result_binding=http._bind_fixture(self.server,self.cr,self.cp)
        with self.assertRaises(ScopeError):http._bind_fixture(self.server,self.cr,self.cp)
        self.assertIsNone(self.term(owner=CReader(self.cp)))
        self.assertIsNone(execution.pump_terminal(self.cr,self.cp.original.binding,self.cp.original,self.p,self.c,self.mid))
        self.assertEqual(self.response(self.result_path())[0],200)
        self.unchanged()

    def test_s04_removed_on_unrelated_route_sticky(self):
        self.bind_result()
        delattr(self.server,http.READ_ATTR)
        with patch.object(self.cr,'approved_history',side_effect=AssertionError('owner')) as own,patch.object(host,'read_transaction',side_effect=AssertionError('SQL')) as sql:
            self.assertEqual(self.held('/'),403)
            setattr(self.server,http.READ_ATTR,self.cp)
            self.assertEqual(self.held(self.result_path()),403)
            self.assertIsNone(self.term())
            own.assert_not_called();sql.assert_not_called()
        self.assertTrue(self.ctx.invalid);self.unchanged()

    def test_s05_replacement_and_restoration(self):
        self.bind_result()
        setattr(self.server,http.ATTR,replace(self.result_binding))
        self.assertEqual(self.held(self.path()),403)
        setattr(self.server,http.ATTR,self.result_binding)
        self.assertEqual(self.held(self.result_path()),403);self.assertIsNone(self.term())
        self.unchanged()

    def test_s06_orphan_and_mixed(self):
        self.completed()
        setattr(self.server,http.READ_ATTR,None)
        self.assertEqual(self.held('/'),403)
        delattr(self.server,http.READ_ATTR)
        with self.assertRaises(ScopeError):http._bind_fixture(self.server,self.cr,self.cp)
        self.assertIsNone(self.term());self.unchanged()

    def test_s07_mixed_after_binding(self):
        self.bind_result()
        setattr(self.server,'_project_mission_research_http_fixture',None)
        self.assertEqual(self.held('/api/autonomous'),403)
        delattr(self.server,'_project_mission_research_http_fixture')
        self.assertEqual(self.held(self.result_path()),403);self.unchanged()

    def test_s08_late_nonselected_tamper(self):
        self.bind_result();orig=http.downloadable
        def tamper(c,n,raw,current):
            ok=orig(c,n,raw,current)
            if ok:(self.artifacts/'result.txt').write_bytes(b'tampered after export')
            return ok
        with patch.object(http,'downloadable',tamper):self.held(self.artifact_path('curve.csv'))
        self.assertEqual(self.held(self.result_path()),503)
        self.assertEqual(self.parity()[:5],self.initial[:5])

    def test_s09_stopped_during_export(self):
        self.bind_result();orig=self.guard.permitted
        def stop(raw,extra=()):
            ok=orig(raw,extra)
            if b'PUMP_ARTIFACTS_VERIFIED' in raw:authority._STOP.set()
            return ok
        with patch.object(self.guard,'permitted',stop):self.held(self.result_path())
        self.assertEqual(self.held(self.artifact_path('curve.svg')),403);self.unchanged()

    def test_s10_late_owner_expiry(self):
        self.bind_result();orig=http.downloadable
        def change(c,n,raw,current):
            ok=orig(c,n,raw,current)
            if ok:self.cr.p=replace(self.cp,original=replace(self.cp.original,expires_ns=0))
            return ok
        with patch.object(http,'downloadable',change):self.held(self.artifact_path('report.md'))
        self.unchanged()

    def test_s11_late_pair_rotation(self):
        self.bind_result();orig=http.downloadable
        def change(c,n,raw,current):
            ok=orig(c,n,raw,current)
            if ok:self.app._session_token='rotated-synthetic-token'
            return ok
        with patch.object(http,'downloadable',change):self.held(self.artifact_path('report.md'))
        self.unchanged()

    def test_s12_export_refusal(self):
        self.bind_result()
        self.secrets.add('q_m3_h')
        self.held(self.artifact_path('curve.csv'));self.unchanged()

    def test_s13_late_release_checked_exit_loss(self):
        self.bind_result();orig=host.read_transaction;calls=0
        @contextmanager
        def lose(*a,**kw):
            nonlocal calls
            calls+=1
            with orig(*a,**kw) as db:yield db
            if calls==4:raise RuntimeError('release checked return lost')
        with patch.object(host,'read_transaction',lose):self.held(self.artifact_path('report.md'))
        self.assertEqual(calls,4);self.assertTrue(run_lane._READS.get(self.pin))
        self.held(self.result_path());self.unchanged()

    def test_s14_wire_loss_no_second_response(self):
        self.bind_result()
        class Lost(BytesIO):
            def __init__(self):super().__init__();self.calls=0
            def write(self,raw):self.calls+=1;raise BrokenPipeError('synthetic write lost')
        h=self.app.Handler.__new__(self.app.Handler)
        h.request=FakeSocket(self.wire(self.artifact_path('report.md')),self.clock)
        h.rfile=h.request.input;h.wfile=Lost();h.server=self.server
        h.client_address=('127.0.0.1',1);h.close_connection=True
        with patch.object(history,'_verified',wraps=history._verified) as v:
            h.handle_one_request();self.assertEqual(v.call_count,2)
        self.assertEqual(h.wfile.calls,1);self.assertTrue(h.close_connection);self.unchanged()

    def test_s15_actual_stop_before_owner(self):
        self.bind_result()
        self.assertEqual(self.response(self.result_path())[0],200)
        with patch.object(self.cr,'approved_history',side_effect=AssertionError('owner')) as own,patch.object(host,'read_transaction',side_effect=AssertionError('SQL')) as sql:
            status,reply=self.get('/api/security/emergency-stop',method=b'POST',body=b'{}',
                                  extra=b'Content-Type: application/json\r\nContent-Length: 2\r\n')
            self.assertEqual((status,reply['state'],reply['persistence']),(202,'STOP_REQUESTED','PERSISTENCE_UNCONFIRMED'))
            self.assertTrue(authority._STOP.is_set())
            self.assertEqual(self.held(self.result_path()),403);own.assert_not_called();sql.assert_not_called()
        self.unchanged()

    def test_s16_anchor_drift_after_export(self):
        self.bind_result();orig=http.downloadable
        def drift(c,n,raw,current):
            ok=orig(c,n,raw,current)
            if ok:self.f.marker.write_bytes(b'changed')
            return ok
        with patch.object(http,'downloadable',drift):self.held(self.artifact_path('curve.csv'))
        self.assertEqual(self.f.path.read_bytes(),self.initial[1])

    def test_s17_source_drift(self):
        from test_project_pump_ready_history import recipe
        self.bind_result();ids=recipe.source_identities()
        changed=(tuple(x+1 for x in ids[0]),ids[1])
        with patch.object(recipe,'source_identities',return_value=changed):self.held(self.result_path())
        self.unchanged()

    def test_s18_inventory_missing(self):
        self.bind_result();(self.artifacts/'action.json').unlink()
        self.held(self.artifact_path('curve.svg'));self.assertEqual(self.parity()[:5],self.initial[:5])

    def test_s19_inventory_extra(self):
        self.bind_result();(self.artifacts/'extra.txt').write_bytes(b'extra')
        self.held(self.result_path());self.assertEqual(self.parity()[:5],self.initial[:5])

    def test_s20_inventory_inode(self):
        self.bind_result();f=self.artifacts/'action.json';raw=f.read_bytes()
        f.rename(self.artifacts/'old');f.write_bytes(raw);(self.artifacts/'old').unlink()
        self.held(self.artifact_path('report.md'));self.assertEqual(self.parity()[:5],self.initial[:5])

    def test_s21_first_host_exit_loss(self):
        self.bind_result();orig=host.read_transaction
        @contextmanager
        def lose(*a,**kw):
            with orig(*a,**kw) as db:yield db;raise RuntimeError('host exit lost')
        with patch.object(host,'read_transaction',lose):self.held(self.result_path())
        self.assertTrue(run_lane._READS.get(self.pin));self.held(self.result_path());self.unchanged()

    def test_s22_store_exit_loss(self):
        self.bind_result();original=self.store._lease.check
        def lose():
            op=history._ACTIVE.get(self.pin)
            if op and op.ticket and op.ticket.host_closed:raise RuntimeError('lease exit lost')
            return original()
        with patch.object(self.store._lease,'check',lose):self.held(self.artifact_path('report.md'))
        self.assertTrue(run_lane._READS.get(self.pin));self.held(self.result_path());self.unchanged()

    def test_s23_late_marker_change_at_export(self):
        self.bind_result();orig=http.downloadable
        def change(c,n,raw,current):
            ok=orig(c,n,raw,current)
            if ok:delattr(self.server,http.READ_ATTR)
            return ok
        with patch.object(http,'downloadable',change):self.held(self.artifact_path('report.md'))
        setattr(self.server,http.READ_ATTR,self.cp)
        self.assertEqual(self.held(self.result_path()),403);self.unchanged()

    def test_s24_retired_input_post_start_and_old_bridge_denied(self):
        from http_routes import parse
        self.bind_result()
        with ExitStack() as st:
            spies=[st.enter_context(patch.object(o,k,side_effect=AssertionError(k))) for o,k in
                   ((self.cr,'approved_history'),(history,'_verified'),(host,'read_transaction'),
                    (host,'connect'),(self.store,'save_draft'),(self.saver,'consume_save'))]
            self.assertEqual(self.post()[0],403)
            self.assertEqual(self.held('/api/autonomous/'+self.mid+'/start',method=b'POST',body=b'{}',
                                       extra=b'Content-Type: application/json\r\nContent-Length: 2\r\n'),403)
            self.assertEqual(self.held(self.result_path().replace('pump-result','offline-demo'),method=b'POST'),403)
            self.assertEqual(self.held(self.result_path(),extra=b'X-Studio-Token: synthetic-duplicate\r\n'),403)
            self.assertEqual(old.capture(parse('GET',self.result_path()),self.server,self.app._session_token)[0],403)
            for spy in spies:spy.assert_not_called()
        self.unchanged()

    def test_s25_uncertain_has_no_http_terminal(self):
        self.setup_run()
        def lose(approval):self.runner.calls+=1;return None
        with patch.object(self.runner,'consume_run',lose):
            self.assertEqual(self.invoke(),execution.UNCERTAIN)
        self.assertNotIn(self.f.pin,history._TERMINALS)
        self.assertTrue(self.f.pin._failed)
        with self.assertRaises(ScopeError):http._bind_fixture(self.server,CReader(None),None)
        with patch.object(history,'_verified',side_effect=AssertionError('history')) as verified,patch.object(host,'read_transaction',side_effect=AssertionError('SQL')) as sql:
            self.assertEqual(self.held(self.result_path(mid=self.o.a.mission_id)),403)
            verified.assert_not_called();sql.assert_not_called()
        self.assertEqual((self.runner.calls,self.x.calls),(1,0))
        self.assertEqual(self.f.marker.read_bytes(),self.anchor)
        self.assertFalse((self.folder/'steps').exists())

class SamePinHTTPBTests(SamePinHTTPTests):
    diameter=32000
