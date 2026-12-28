"""Actual socketless Handler -> selected protected full offline closure."""
from contextlib import ExitStack
from dataclasses import replace
import hashlib,json,unittest
from unittest.mock import patch
import project_mission_execution as execution
import project_mission_execution_http as bridge
import project_mission_handoff as hand
import project_mission_execution_schema as schema
import project_goal_preflight as goal
import security_state as host
import safe_artifacts as safe
import execution_authority as authority
import stop_signal
from project_scope import ScopeError
from http_routes import parse
from test_project_mission_execution_closure import SelectedClosureTests
from test_project_read_only_http import ProjectReadOnlyTests
from test_nazent_actual_offline_demo import numeric

HOLD={'error':'HOLD_DENIED'}
UNCERTAIN={'error':'HOLD_DENIED','outcome':'UNCERTAIN'}
MISSING={'error':'NOT_FOUND'}
EXPECTED={'status':'completed_unreviewed','execution':'TERMINAL_NO_FURTHER_DISPATCH','mode':'demo',
          'operational_authority':False,'events':15,'receipts':3,
          'used':{'steps':3,'tool':2,'local':0,'cloud':0},'artifacts':['parameters.json','wind.csv','report.md']}

class SelectedHTTPTests(unittest.TestCase):
    snap=SelectedClosureTests.snap
    prepared=SelectedClosureTests.prepared
    wire=ProjectReadOnlyTests.wire
    response=ProjectReadOnlyTests.response
    get=ProjectReadOnlyTests.get

    def setUp(self):
        SelectedClosureTests.setUp(self)
        # Existing isolated synthetic export seam; no actual registry access.
        guard=self.app.export_guard
        guard.downloadable=lambda name,raw,extra=():name in bridge.MIME and guard.permitted(raw,extra=extra) and guard.permitted(name.encode(),extra=extra)
        original=guard.diagnostic
        guard.diagnostic=lambda x:original(str(x))

    def issue(self,bind=True):
        ready=SelectedClosureTests.issue(self)
        if bind:self.http=bridge._bind_fixture(self.server,self.ro,self.ra,self.a.permit)
        return ready

    def path(self,p=None,c=None,mid=None):
        return f'/api/projects/{p or self.p}/conversations/{c or self.c}/missions/{mid or self.o.a.mission_id}/offline-demo'

    def body(self):
        return json.dumps({'consent_handle':self.ra.consent_id},separators=(',',':')).encode()

    def post(self,path=None,raw=None,extra=None,**kw):
        raw=self.body() if raw is None else raw
        if extra is None:extra=b'Content-Type: application/json\r\nContent-Length: '+str(len(raw)).encode()+b'\r\n'
        return self.get(path or self.path(),method=b'POST',body=raw,extra=extra,**kw)

    def state(self):
        with host.read_transaction(self.f.path,fixture=self.f.pin) as db:
            return schema.state(db,self.f.pin)

    def new_permit(self):
        p=self.o.read(self.a.claim)
        setattr(self.server,bridge.READ_ATTR,p)
        return p

    def test_01_actual_post_terminal_get_and_three_downloads(self):
        ready=self.issue();before=self.snap()
        with patch.object(execution,'run_selected',wraps=execution.run_selected) as run:
            status,headers,raw=self.response(self.path(),method=b'POST',body=self.body(),
                extra=b'Content-Type: application/json\r\nContent-Length: '+str(len(self.body())).encode()+b'\r\n')
            self.assertEqual(status,200);self.assertEqual(json.loads(raw),EXPECTED)
            self.assertIn(b'Cache-Control: no-store',headers);self.assertIn(b'X-Content-Type-Options: nosniff',headers)
            for x in (self.ra.consent_id,self.o.a.mission_id,self.p,self.c,self.app._session_token,str(self.folder)):
                self.assertNotIn(x.encode(),raw)
            self.assertEqual(self.post(),(503,UNCERTAIN))
            run.assert_called_once_with(self.ro,self.ra)
        after=self.snap();self.assertEqual(before[1],after[1]);self.assertEqual(before[2][1],after[2][1]);self.assertEqual(before[2][4],after[2][4])
        self.assertEqual(schema.phase(after[2]),'complete')
        self.assertEqual((self.ro.calls,self.x.calls),(1,1))
        with host.read_transaction(self.f.path,fixture=self.f.pin) as db:
            m=json.loads(db.execute('SELECT payload FROM agent_missions').fetchone()[0])
            self.assertEqual((m['id'],m['status'],m['used'],m['uncertain']),(ready.mission_id,'completed_unreviewed',EXPECTED['used'],[]))
            self.assertEqual(db.execute('SELECT action,state,calls,tokens,cleanup FROM executions ORDER BY action').fetchall(),
                [('calculate','failed',0,0,1),('finish','succeeded',0,0,1),('isa','succeeded',0,0,1)])
            self.assertEqual(db.execute('SELECT revoked FROM grants').fetchall(),[(1,)])
            self.assertEqual(db.execute('SELECT owner FROM execution_activity').fetchall(),[])
            self.assertEqual(db.execute('SELECT count(*) FROM agent_events').fetchone(),(15,))
        self.new_permit()
        self.assertEqual(self.get(self.path()),(200,EXPECTED))
        files={}
        for name in EXPECTED['artifacts']:
            status,headers,data=self.response(self.path()+'/artifacts/'+name)
            self.assertEqual(status,200)
            self.assertIn(b'Content-Disposition: attachment; filename="'+name.encode()+b'"',headers)
            self.assertIn(b'Content-Security-Policy: '+self.app.DOWNLOAD_CSP.encode(),headers)
            self.assertIn(b'Content-Type: '+bridge.MIME[name].encode(),headers)
            files[name]=data
        print('ACTUAL_HTTP closure',EXPECTED,'numeric',numeric(files),'pins',
              {k:(len(v),hashlib.sha256(v).hexdigest()) for k,v in files.items()},flush=True)
        self.assertEqual(self.snap(),after)
        self.assertEqual(self.post(),(503,UNCERTAIN));self.assertEqual(self.snap(),after)

    def test_02_wrong_scope_handle_canonical_framing_before_owner(self):
        self.issue();before=self.snap()
        with ExitStack() as st:
            spies=[st.enter_context(patch.object(obj,key,side_effect=AssertionError(key))) for obj,key in
                ((execution,'_run_approval'),(execution,'run_selected'),(hand,'_read_permit'),(hand,'_selected'),
                 (self.ro,'approved_run'),(self.ro,'observe_run'),(self.o,'approved_read'),
                 (host,'read_transaction'),(host,'connect'),(safe,'read_snapshot'))]
            for path in (self.path(self.q,self.c),self.path(self.p,self.d),self.path(mid='d'*32)):
                self.assertEqual(self.post(path),(404,MISSING));self.assertEqual(self.get(path),(404,MISSING))
                self.assertEqual(self.get(path+'/artifacts/report.md'),(404,MISSING))
            self.assertEqual(self.post(raw=b'{"consent_handle":"dddddddddddddddddddddddddddddddd"}'),(403,HOLD))
            for raw in (b'{}',b'[]',b'{"consent_handle":true}',b'{"consent_handle":NaN}',b'\xff',
                        b'{"consent_handle":"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa","consent_handle":"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"}',
                        b'{"consent_handle":"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa","action":"finish"}'):
                self.assertEqual(self.post(raw=raw),(400,{'error':'INVALID'}))
            self.assertEqual(self.post(raw=b'x'*257)[0],413)
            for extra in (b'',b'Content-Type: application/json\r\nContent-Length: 0\r\n',
                          b'Content-Type: application/json\r\nContent-Length: 9\r\nContent-Length: 9\r\n',
                          b'Transfer-Encoding: chunked\r\nContent-Length: 9\r\n',
                          b'Expect: 100-continue\r\nContent-Length: 9\r\n'):
                self.assertEqual(self.post(extra=extra)[0],400)
            for extra in (b'Content-Length: 1\r\n',b'Content-Type: application/json\r\n',b'Content-Length: 0\r\nContent-Length: 0\r\n'):
                self.assertEqual(self.get(self.path(),extra=extra)[0],400)
            for suffix in ('?x=1','/','/artifacts/../wind.csv','/artifacts/%77ind.csv','/artifacts/unknown','/artifacts/report.md?x=1'):
                with self.assertRaises(ValueError):parse('GET',self.path()+suffix)
                self.assertEqual(self.get(self.path()+suffix)[0],400)
            self.assertEqual(self.post(token=None)[0],403)
            self.assertEqual(self.post(host_header=b'evil.invalid')[0],400)
            self.assertEqual(self.get('/api/autonomous')[0],403)
            for spy in spies:spy.assert_not_called()
        self.assertEqual(self.snap(),before);self.assertEqual((self.ro.calls,self.x.calls),(0,0))

    def test_03_default_orphan_wrong_permit_and_modes(self):
        self.issue(bind=False);before=self.snap()
        with patch.object(execution,'run_selected',side_effect=AssertionError('run')) as run:
            self.assertEqual(self.post(),(403,HOLD))
            for recipe in ('CALCULATE_FAILURE_ONLY',execution.FULL_RECIPE):
                with self.assertRaises(ScopeError):bridge._bind_fixture(self.server,self.ro,replace(self.ra,recipe=recipe),self.a.permit)
            self.http=bridge._bind_fixture(self.server,self.ro,self.ra,self.a.permit)
            good=self.a.permit
            setattr(self.server,bridge.READ_ATTR,replace(good))
            self.assertEqual(self.post(),(503,HOLD))
            setattr(self.server,bridge.READ_ATTR,good)
            self.server._adaptive_budget_preview_fixture=None
            self.assertEqual(self.post(),(403,HOLD));del self.server._adaptive_budget_preview_fixture
            with patch.object(self.app,'OFFLINE_DEMO',True):self.assertEqual(self.post(),(403,HOLD))
            with patch.object(self.app,'_closing',True):self.assertEqual(self.post(),(403,HOLD))
            delattr(self.server,bridge.ATTR)
            self.assertEqual(self.post(),(403,HOLD));self.assertEqual(self.get('/api/autonomous')[0],403)
            run.assert_not_called()
        self.assertEqual(self.snap(),before)

    def test_04_stop_after_actual_isa_effect_no_replay(self):
        self.issue();actual=self.ae.tools.research_tools.wind
        def stop(params,folder):
            result=actual(params,folder)
            self.assertTrue((folder/'wind.csv').is_file())
            stop_signal.request(self.f.workspace);authority.request_emergency_stop()
            return result
        with patch.object(self.ae.tools.research_tools,'wind',side_effect=stop) as wind,patch.object(execution,'run_selected',wraps=execution.run_selected) as run:
            self.assertEqual(self.post(),(503,UNCERTAIN))
            self.assertEqual(self.post(),(403,HOLD));wind.assert_called_once();run.assert_called_once()
        with host.read_transaction(self.f.path,fixture=self.f.pin) as db:
            self.assertEqual(db.execute('SELECT action,state FROM executions ORDER BY action').fetchall(),
                             [('calculate','failed'),('isa','started')])
        self.assertEqual(self.get(self.path()),(403,HOLD))

    def test_05_stop_during_positive_export_after_real_closure(self):
        self.issue();actual=self.app.export_guard.permitted;observed=[]
        def stop(raw,extra=()):
            result=actual(raw,extra=extra)
            try:obj=json.loads(raw)
            except (ValueError,TypeError):return result
            if obj==EXPECTED:
                observed.append(True);stop_signal.request(self.f.workspace);authority.request_emergency_stop()
            return result
        with patch.object(self.app.export_guard,'permitted',side_effect=stop),patch.object(execution,'run_selected',wraps=execution.run_selected) as run:
            self.assertEqual(self.post(),(503,UNCERTAIN));self.assertEqual(self.post(),(403,HOLD));run.assert_called_once()
        self.assertEqual(observed,[True]);self.assertEqual(schema.phase(self.state()),'complete')
        self.assertEqual(self.get(self.path()),(403,HOLD))

    def _tamper(self,name,*,late=False):
        self.issue();self.assertEqual(self.post(),(200,EXPECTED));self.new_permit()
        self.assertEqual(self.get(self.path()),(200,EXPECTED))
        self.assertEqual(self.response(self.path()+'/artifacts/'+name)[0],200)
        after=self.snap()
        with host.read_transaction(self.f.path,fixture=self.f.pin) as db:
            m=json.loads(db.execute('SELECT payload FROM agent_missions').fetchone()[0])
        path=m['report']['path'] if name=='report.md' else next(x['path'] for x in m['evidence'][0]['files'] if x['path'].endswith('/wind.csv'))
        if late:
            actual=self.app.export_guard.downloadable
            def drift(artifact,raw,extra=()):
                result=actual(artifact,raw,extra=extra)
                self.assertIs(result,True)
                (self.folder/path).write_bytes(b'synthetic late tamper')
                return result
            with patch.object(self.app.export_guard,'downloadable',side_effect=drift) as export:
                status,headers,raw=self.response(self.path()+'/artifacts/'+name)
                self.assertEqual((status,json.loads(raw)),(503,HOLD))
                self.assertNotIn(b'Content-Disposition:',headers)
                export.assert_called_once()
        else:(self.folder/path).write_bytes(b'synthetic tamper')
        self.assertEqual(self.get(self.path()),(503,HOLD))
        for artifact in EXPECTED['artifacts']:
            status,headers,raw=self.response(self.path()+'/artifacts/'+artifact)
            self.assertEqual((status,json.loads(raw)),(503,HOLD));self.assertNotIn(b'Content-Disposition:',headers)
        self.assertEqual(self.post(),(503,UNCERTAIN));self.assertEqual(self.snap(),after)

    def test_06_csv_dependency_tamper(self):self._tamper('wind.csv')
    def test_07_report_tamper(self):self._tamper('report.md',late=True)
