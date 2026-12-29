"""Actual socketless Handler GET-only SOFTWARE fixture; no emitted execution."""
from contextlib import ExitStack,contextmanager
from dataclasses import replace
import hashlib,importlib.util,json,sys
from pathlib import Path
from unittest.mock import patch
import project_mission_software_http as bridge
import project_mission_execution as execution
import project_mission_handoff as hand
import security_state as host
import safe_artifacts as safe
import execution_authority as authority
from project_scope import ScopeError
from http_routes import parse
from test_selected_software_historical import SoftwareHistoricalTests,NAMES,EXPECTED as PINS

EXPECTED={'status':'ARTIFACTS_VERIFIED_CLI_HOLD','execution':'PAUSED_NO_FURTHER_DISPATCH','mode':'demo',
          'operational_authority':False,'events':7,'receipts':1,
          'used':{'steps':1,'tool':1,'local':0,'cloud':0},'artifacts':list(NAMES),'captured_files':6}

class SoftwareHTTPTests(SoftwareHistoricalTests):
    def issue(self,bind=True):
        self.fresh_closed()
        # Load the actual export guard source, not a favorable downloadable
        # mock. Its credential discovery seam is exclusively an independently
        # controlled in-memory synthetic set; no real registry or credential.
        path=Path(__file__).resolve().parents[1]/'export_guard.py'
        spec=importlib.util.spec_from_file_location('export_guard',path)
        guard=importlib.util.module_from_spec(spec);spec.loader.exec_module(guard)
        self.secrets={self.app._session_token,self.rp.read_id,self.original.claim.approval_id}
        self.stack.enter_context(patch.object(guard,'known_secrets',lambda:set(self.secrets)))
        self.stack.enter_context(patch.dict(sys.modules,{'export_guard':guard}))
        self.stack.enter_context(patch.object(self.app,'export_guard',guard))
        self.stack.enter_context(patch.object(self.ae,'export_guard',guard))
        self.guard=guard
        if bind:self.http=bridge._bind_fixture(self.server,self.reader,self.rp)
    def path(self,p=None,c=None,mid=None):
        return f'/api/projects/{p or self.p}/conversations/{c or self.c}/missions/{mid or self.mid}/software-result'
    def artifact(self,n):return self.path()+'/artifacts/'+n
    def held(self,path,**kw):
        status,headers,raw=self.response(path,**kw)
        self.assertIn(status,(400,403,404,503))
        self.assertNotIn(b'Content-Disposition:',headers)
        self.assertNotIn(b'ARTIFACTS_VERIFIED_CLI_HOLD',raw)
        return status
    def test_s01_actual_get_terminal_four_attachments(self):
        self.issue()
        with patch.object(execution,'run_software',side_effect=AssertionError('run')) as run, \
             patch.object(execution,'software_terminal',wraps=execution.software_terminal) as terminal, \
             patch.object(execution,'software_download',wraps=execution.software_download) as download:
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
                self.assertEqual((len(raw),hashlib.sha256(raw).hexdigest()),PINS[name])
                sample=Path(__file__).resolve().parents[1]/'docs/examples/nz521-selected-software'/name
                self.assertEqual(raw,sample.read_bytes());actual[name]=raw;self.unchanged()
            self.assertEqual(terminal.call_count,10);self.assertEqual(download.call_count,8)
            run.assert_not_called()
        for name in ('validator.py','test_validator.py'):
            self.assertFalse(self.guard.downloadable(name,actual[name]))
            self.assertFalse(self.guard.software_fixture_downloadable(None,name,actual[name],current=lambda:True))
            status,_,cap=bridge.capture(parse('GET',self.artifact(name)),self.server,self.app._session_token)
            self.assertEqual(status,200)
            self.assertFalse(self.guard.software_fixture_downloadable(cap,name,actual[name]+b'x',current=lambda:True))
            self.assertFalse(self.guard.software_fixture_downloadable(cap,'README.md',actual['README.md'],current=lambda:True))
        print('ACTUAL_HTTP',self.mid,self.rp.record_sha256,self.rp.terminal_pair,
              [(n,len(b),hashlib.sha256(b).hexdigest()) for n,b in actual.items()])
    def test_s02_foreign_and_malformed_before_owner_io(self):
        self.issue()
        with ExitStack() as st:
            spies=[st.enter_context(patch.object(obj,key,side_effect=AssertionError(key))) for obj,key in
              ((execution,'software_terminal'),(execution,'software_download'),(execution,'_software_read_approval'),
               (hand,'_read_permit'),(hand,'_selected'),(self.reader,'approved_artifacts'),
               (host,'read_transaction'),(host,'connect'),(safe,'read_snapshot'))]
            for path in (self.path(self.q,self.c),self.path(self.p,self.d),self.path(mid='a'*32)):
                self.assertEqual(self.held(path),404);self.assertEqual(self.held(path+'/artifacts/validator.py'),404)
            for suffix in ('?x=1','/','/artifacts/../validator.py','/artifacts/%76alidator.py','/artifacts/unknown','/artifacts/result.txt','/artifacts/action.json','/artifacts/README.MD'):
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
            for spy in spies:spy.assert_not_called()
        self.unchanged()
    def test_s03_default_forged_wrong_owner_orphan_and_legacy(self):
        self.issue(bind=False)
        self.assertEqual(self.held(self.path()),403)
        self.assertEqual(self.held('/'),403)
        self.assertEqual(self.held('/api/autonomous'),403)
        self.assertEqual(self.held(self.path().replace('software-result','offline-demo')),403)
        self.assertEqual(self.held(self.path().replace('software-result','offline-demo'),method=b'POST'),403)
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
        self.server._adaptive_budget_preview_fixture=None
        self.assertEqual(self.held(self.path()),403);del self.server._adaptive_budget_preview_fixture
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
        data=(self.artifacts/'validator.py').read_bytes()
        self.assertFalse(self.guard.downloadable('validator.py',data))
        self.secrets.add('def validate_csv_bytes')
        self.held(self.artifact('validator.py'))
        self.unchanged()
    def test_s05_late_nonselected_tamper(self):
        self.issue();actual=self.guard.software_fixture_downloadable
        def tamper(c,name,raw,*,current):
            allowed=actual(c,name,raw,current=current)
            if allowed:(self.artifacts/'result.txt').write_bytes(b'tampered after export')
            return allowed
        with patch.object(self.guard,'software_fixture_downloadable',tamper):
            self.held(self.artifact('validator.py'))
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
        self.assertEqual(self.held(self.artifact('README.md')),403)
        self.assertEqual(self.f.path.read_bytes(),self.initial[4])
    def test_s07_late_anchor_drift(self):
        self.issue();actual=self.guard.software_fixture_downloadable
        def drift(c,name,raw,*,current):
            allowed=actual(c,name,raw,current=current)
            if allowed:self.f.marker.write_bytes(b'changed')
            return allowed
        with patch.object(self.guard,'software_fixture_downloadable',drift):
            self.held(self.artifact('README.md'))
        self.assertEqual(self.f.path.read_bytes(),self.initial[4])
        self.assertEqual(self.f.marker.read_bytes(),b'changed')
    def test_s08_late_release_export_denial(self):
        self.issue();actual=self.guard.software_fixture_downloadable;calls=[]
        def refuse(c,name,raw,*,current):
            calls.append(name)
            return actual(c,name,raw,current=current) if len(calls)==1 else False
        with patch.object(self.guard,'software_fixture_downloadable',refuse):
            self.assertEqual(self.held(self.artifact('test_validator.py')),503)
        self.assertEqual(calls,['test_validator.py']*2);self.unchanged()
    def test_s09_late_owner_and_token_drift(self):
        self.issue();actual=self.guard.software_fixture_downloadable
        def drift(c,name,raw,*,current):
            allowed=actual(c,name,raw,current=current)
            if allowed:self.reader.p=replace(self.rp);self.app._session_token='rotated'
            return allowed
        with patch.object(self.guard,'software_fixture_downloadable',drift):
            self.held(self.artifact('validator.py'))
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

class SoftwareWrongPolicyTests(SelectedHTTPTests):
    def test_s11_actual_old_selected_policy_denied_before_io(self):
        self.issue();before=self.snap()
        path=self.path().replace('/offline-demo','/software-result')
        with ExitStack() as st:
            spies=[st.enter_context(patch.object(obj,key,side_effect=AssertionError(key))) for obj,key in
                   ((execution,'software_terminal'),(execution,'software_download'),(execution,'run_selected'),
                    (hand,'_read_permit'),(host,'read_transaction'),(safe,'read_snapshot'))]
            self.assertEqual(self.get(path),(403,{'error':'HOLD_DENIED'}))
            self.assertEqual(self.get(path+'/artifacts/validator.py'),(403,{'error':'HOLD_DENIED'}))
            for spy in spies:spy.assert_not_called()
        self.assertEqual(self.snap(),before)
        self.assertEqual((self.ro.calls,self.x.calls),(0,0))
