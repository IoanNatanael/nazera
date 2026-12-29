"""Authenticated socketless input bridge: actual guarded CAS and receipts."""
from contextlib import ExitStack,contextmanager
from dataclasses import replace,asdict
from io import BytesIO
import importlib.util
import json
from pathlib import Path
import sys
import unittest
from types import ModuleType
from unittest.mock import patch

import project_pump_input as api
import project_pump_input_http as bridge
import project_mission_handoff as hand
import security_state as host
import execution_authority as authority
import test_project_pump_input_cas as cas
import test_project_pump_input as fixtures
from test_project_pump_input import raw,parameters,A,B
import test_project_read_only_http as read_fixtures
from test_stop_admission import FakeSocket,FakeClock

class _InputHTTPFixture(unittest.TestCase):
    diameter=25000
    issue=cas.CASTests.issue
    dml=cas.CASTests.dml
    committed_evidence=cas.CASTests.committed_evidence
    snap=fixtures.InputTests.snap
    snapshot=fixtures.InputTests.snapshot
    def setUp(self):
        fixtures.InputTests.setUp(self)
        self.stack=ExitStack();self.addCleanup(self.stack.close)
        names=('engine','autonomous_engine','engineering_execution','intelligence_lab','external_providers',
               'capacity','tool_ecosystem','specialist_tools','semantic_memory','data_engine')
        stubs={n:ModuleType(n) for n in names}
        def forbidden(*a,**kw):raise AssertionError('unrelated effect')
        for m in stubs.values():m.invoke=forbidden
        stubs['engine'].conn=forbidden
        # The real export scanner, with only synthetic known-secret discovery.
        path=Path(__file__).resolve().parents[1]/'export_guard.py'
        spec=importlib.util.spec_from_file_location('export_guard',path)
        guard=importlib.util.module_from_spec(spec);spec.loader.exec_module(guard)
        self.secrets={self.owner.session.token}
        guard.known_secrets=lambda:self.secrets
        stubs['export_guard']=guard
        self.stack.enter_context(patch.dict(sys.modules,stubs))
        sys.modules.pop('app',None);self.addCleanup(sys.modules.pop,'app',None)
        import app
        self.app=app;self.guard=guard
        self.app._session_token=self.owner.session.token;self.app._closing=False
        self.clock=FakeClock()
        self.issue()
        self.secrets.update((self.r.read_id,self.nr.read_id,self.s.consent_id))
        self.http=None
    def bind_http(self):
        self.http=bridge._bind_fixture(self.b,self.reader,self.r,self.saver,self.s,self.new_reader,self.nr)
    def wire(self,path,**kw):
        kw.setdefault('token',self.owner.session.token.encode())
        return read_fixtures.ProjectReadOnlyTests.wire(self,path,**kw)
    response=read_fixtures.ProjectReadOnlyTests.response
    get=read_fixtures.ProjectReadOnlyTests.get
    def path(self,p=None,c=None):
        return f'/api/projects/{p or self.p}/conversations/{c or self.c}/pump-input'
    def post(self,body=None,extra=None,path=None,**kw):
        if body is None:body=raw(parameters(self.diameter))
        if extra is None:extra=b'Content-Type: application/json\r\nContent-Length: '+str(len(body)).encode()+b'\r\n'
        return self.response(path or self.path(),method=b'POST',body=body,extra=extra,**kw)
    def object(self,reply):
        status,head,body=reply
        self.assertIn(b'Cache-Control: no-store',head)
        self.assertIn(b'X-Content-Type-Options: nosniff',head)
        self.assertIn(b'Content-Length: '+str(len(body)).encode(),head)
        for value in (self.p,self.c,self.q,self.d,self.r.read_id,self.nr.read_id,self.s.consent_id,self.owner.session.token,str(self.f.workspace),'peer private'):
            self.assertNotIn(value.encode(),body)
        return status,json.loads(body)
    def expected(self,new):
        return {'revision':int(new),'draft_sha256':self.req.goal_sha256 if new else self.r.old_sha256,
                'parameters':asdict(self.req.parameters) if new else None,'operational_authority':False}
    def denied(self,reply,code,uncertain=False):
        status,obj=self.object(reply);self.assertEqual(status,code)
        self.assertNotIn('revision',obj);self.assertNotIn('parameters',obj);self.assertNotIn('draft_sha256',obj)
        if uncertain:self.assertEqual(obj,bridge.UNCERTAIN)
    def no_io(self,stack):
        return [stack.enter_context(patch.object(o,k,side_effect=AssertionError(k))) for o,k in
                ((self.owner,'observe_slot'),(self.reader,'approved_read'),(self.new_reader,'approved_read'),
                 (self.saver,'approved_save'),(self.saver,'consume_save'),(host,'connect'),(host,'read_transaction'),
                 (self.store,'_view'),(self.store,'_scope'),(self.store,'save_draft'))]
class InputHTTPTests(_InputHTTPFixture):
    def test_h01_actual_get_post_get(self):
        self.bind_http();before=self.snap();inode=self.f.path.stat().st_ino;inventory=self.snapshot()[3]
        with ExitStack() as st:
            dml=self.dml(st)
            writer=st.enter_context(patch.object(self.store,'save_draft',wraps=self.store.save_draft))
            save=st.enter_context(patch.object(api,'save_input',wraps=api.save_input))
            self.assertEqual(self.object(self.response(self.path())),(200,self.expected(False)))
            self.assertEqual(self.snapshot()[0],before)
            self.assertEqual(self.object(self.post()),(200,{'status':'INPUT_SAVED','revision':1,
                 'draft_sha256':self.req.goal_sha256,'operational_authority':False}))
            self.assertEqual(self.object(self.response(self.path())),(200,self.expected(True)))
            self.denied(self.post(),403);self.assertEqual((len(dml),writer.call_count,save.call_count,self.saver.calls),(1,1,1,1))
        after=self.snap();self.assertEqual(after[0].ledger_sha256,before[0].ledger_sha256)
        self.assertNotEqual(after[0].metadata_sha256,before[0].metadata_sha256)
        self.assertEqual(after[2],before[2]);self.assertEqual(after[2][1:],((),(),(),(),(),()))
        self.assertEqual((before[1][0],before[1][2]),(after[1][0],after[1][2]))
        old={r[0]:r for r in before[1][1]};new={r[0]:r for r in after[1][1]}
        row=old.pop(self.c);self.assertEqual(new.pop(self.c),(*row[:4],1,self.req.goal));self.assertEqual(old,new)
        self.assertEqual(self.f.path.stat().st_ino,inode);self.assertEqual(self.snapshot()[3],inventory)
        self.assertEqual(self.req.goal_sha256,A if self.diameter==25000 else B)
        self.assertNotIn(self.f.pin,api._ACTIVE)
        print('ACTUAL_HTTP_INPUT',self.diameter,self.req.goal_sha256,after[0])
    def test_h02_invalid_foreign_before_io(self):
        self.bind_http();before=self.snapshot()
        with ExitStack() as st:
            spies=self.no_io(st)
            for body in (b'{}',raw(parameters())+b'\n',raw(parameters()).replace(b'25000',b'true',1),b' '*2049):
                self.denied(self.post(body),400)
            for path in (self.path(self.q,self.c),self.path(self.p,self.d)):
                self.denied(self.response(path),404);self.denied(self.post(path=path),404)
            for path in (self.path()+'?x=1',self.path()+'/',self.path().replace(self.p,'A'*32),self.path().replace('/pump-input','/%70ump-input')):
                self.denied(self.response(path),400);self.denied(self.post(path=path),400)
            for spy in spies:spy.assert_not_called()
        self.assertEqual(before,self.snapshot())
    def test_h03_auth_framing_stop_before_io(self):
        self.bind_http();before=self.snapshot()
        with ExitStack() as st:
            spies=self.no_io(st)
            for token in (None,b'bad'):
                self.denied(self.response(self.path(),token=token),403);self.denied(self.post(token=token),403)
            self.denied(self.response(self.path(),host_header=b'bad:8773'),400)
            for extra in (b'Content-Length: 1\r\n',b'Content-Length: 00\r\n',b'Content-Length: 0\r\nContent-Length: 0\r\n',
                          b'Content-Type: application/json\r\n',b'Expect: 100-continue\r\n',b'Sec-Fetch-Site: same-origin\r\nSec-Fetch-Site: same-origin\r\n',
                          b'Origin: http://127.0.0.1:8773\r\n',b'Transfer-Encoding: chunked\r\n'):
                self.denied(self.response(self.path(),extra=extra),400)
            for extra in (b'Content-Type: application/json\r\nContent-Length: 01\r\n',b'Content-Type: application/json\r\nContent-Length: 1000\r\n',
                          b'Content-Type: application/json\r\nContent-Length: 2\r\nContent-Encoding: gzip\r\n',
                          b'Content-Type: text/plain\r\nContent-Length: 2\r\n'):
                self.denied(self.post(extra=extra),400)
            self.assertEqual(self.get('/api/security/emergency-stop',method=b'POST',body=b'{}',extra=b'Content-Type: application/json\r\nContent-Length: 2\r\n')[0],202)
            self.assertTrue(authority._STOP.is_set())
            self.denied(self.response(self.path()),403);self.denied(self.post(),403)
            for spy in spies:spy.assert_not_called()
        self.assertEqual((self.f.path.read_bytes(),self.f.marker.read_bytes()),before[1:3])
    def test_h04_binding_orphan_and_legacy_denial(self):
        before=self.snapshot()
        self.denied(self.response(self.path()),403);self.denied(self.post(),403)
        self.bind_http()
        with ExitStack() as st:
            spies=self.no_io(st)
            for path in ('/','/ui.js','/api/projects',self.path().replace('pump-input','draft')):
                self.assertEqual(self.response(path)[0],403)
            delattr(self.server,bridge.READ_ATTR)
            self.denied(self.response(self.path()),403)
            setattr(self.server,bridge.READ_ATTR,self.r)
            self.denied(self.post(),403)
            for spy in spies:spy.assert_not_called()
        self.assertEqual(before,self.snapshot())
    def test_h05_wrong_body_revision_and_permission(self):
        self.bind_http();before=self.snapshot()
        with patch.object(self.store,'save_draft',side_effect=AssertionError('writer')) as writer:
            self.denied(self.post(raw(parameters(self.diameter),1)),409)
            self.denied(self.post(raw(parameters(31000))),403)
            self.new_reader.p=replace(self.nr,old_sha256='0'*64)
            self.denied(self.post(),403);writer.assert_not_called()
        self.assertEqual(self.saver.calls,0);self.assertEqual(before,self.snapshot())
    def test_h06_mixed_sticky(self):
        self.bind_http();before=self.snapshot()
        with ExitStack() as st:
            spies=self.no_io(st)
            self.server._adaptive_budget_preview_fixture=None
            self.assertEqual(self.response('/api/projects')[0],403)
            del self.server._adaptive_budget_preview_fixture
            self.denied(self.response(self.path()),403)
            self.denied(self.post(),403)
            for spy in spies:spy.assert_not_called()
        self.assertEqual(before,self.snapshot())
    def test_h13_same_revision_conflict_before_dml(self):
        self.bind_http();before=self.snapshot();actual=self.store._view
        def drift(summary):
            v=actual(summary)
            if self.store._conn._component=='metadata':return replace(v,draft='unconfirmed synthetic')
            return v
        with ExitStack() as st:
            dml=self.dml(st)
            st.enter_context(patch.object(self.store,'_view',side_effect=drift))
            self.denied(self.post(),409)
            self.assertEqual(dml,[])
        self.assertEqual(self.saver.calls,1);self.assertEqual(before,self.snapshot())
        self.denied(self.post(),503)

    def test_h14_marker_removed_on_other_route_stays_denied(self):
        self.bind_http();before=self.snapshot()
        with ExitStack() as st:
            spies=self.no_io(st)
            delattr(self.server,bridge.ATTR)
            self.assertEqual(self.response('/api/projects')[0],403)
            setattr(self.server,bridge.ATTR,self.http)
            self.denied(self.response(self.path()),403);self.denied(self.post(),403)
            for spy in spies:spy.assert_not_called()
        self.assertEqual(before,self.snapshot())

    def test_h15_late_pair_rotation_after_commit(self):
        self.bind_http();actual=self.guard.permitted
        def rotate(data,extra=()):
            if b'INPUT_SAVED' in data:self.app._session_token='rotated-synthetic-session'
            return actual(data,extra)
        with patch.object(self.guard,'permitted',side_effect=rotate):
            self.denied(self.post(),503,True)
        self.after_loss()

    def after_loss(self):
        self.assertTrue(self.f.pin._failed)
        self.assertEqual(self.saver.calls,1);self.committed_evidence()
        with patch.object(self.store,'save_draft',side_effect=AssertionError('replay')) as w:
            self.denied(self.response(self.path()),403);self.denied(self.post(),403);w.assert_not_called()
    def test_h07_export_refusal_after_commit(self):
        self.bind_http()
        actual=self.guard.permitted
        def deny(data,extra=()):
            return False if b'INPUT_SAVED' in data else actual(data,extra)
        with patch.object(self.guard,'permitted',side_effect=deny):
            self.denied(self.post(),503,True)
        self.after_loss()
    def test_h08_late_owner_drift_after_commit(self):
        self.bind_http();actual=self.guard.permitted
        def drift(data,extra=()):
            if b'INPUT_SAVED' in data:self.owner.generation='f'*32
            return actual(data,extra)
        with patch.object(self.guard,'permitted',side_effect=drift):
            self.denied(self.post(),503,True)
        self.after_loss()
    def test_h09_late_stop_after_commit(self):
        self.bind_http();actual=self.guard.permitted
        def stop(data,extra=()):
            if b'INPUT_SAVED' in data:authority.request_emergency_stop()
            return actual(data,extra)
        with patch.object(self.guard,'permitted',side_effect=stop):
            self.denied(self.post(),503,True)
        self.after_loss()
    def test_h10_commit_return_loss(self):
        self.bind_http();actual=host.HostConnection.commit
        def lose(db):
            actual(db)
            if db._fixture is self.f.pin and db._component=='metadata':raise OSError('return loss')
        with patch.object(host.HostConnection,'commit',lose):
            self.denied(self.post(),503,True)
        self.after_loss()
    def test_h11_release_checked_read_exit_loss(self):
        self.bind_http();actual=self.guard.permitted;read=host.read_transaction;armed=[]
        def arm(data,extra=()):
            if b'INPUT_SAVED' in data:armed.append(1)
            return actual(data,extra)
        @contextmanager
        def lose(*args,**kw):
            with read(*args,**kw) as db:
                yield db
                if armed and kw.get('fixture') is self.f.pin and kw.get('reference') is None:
                    raise OSError('release checked exit loss')
        with patch.object(self.guard,'permitted',side_effect=arm),patch.object(host,'read_transaction',lose):
            self.denied(self.post(),503,True)
        self.assertTrue(armed);self.after_loss()
    def test_h12_actual_wire_loss_no_second_response(self):
        self.bind_http();body=raw(parameters(self.diameter))
        h=self.app.Handler.__new__(self.app.Handler)
        h.request=FakeSocket(self.wire(self.path(),method=b'POST',body=body,
            extra=b'Content-Type: application/json\r\nContent-Length: '+str(len(body)).encode()+b'\r\n'),self.clock)
        h.rfile=h.request.input;h.server=self.server;h.client_address=('127.0.0.1',1);h.close_connection=True
        class Lost(BytesIO):
            def write(self,data):raise OSError('synthetic wire loss')
        h.wfile=Lost()
        with patch.object(api,'save_input',wraps=api.save_input) as save:
            h.handle_one_request();self.assertTrue(h.close_connection);self.assertEqual(h.wfile.getvalue(),b'')
            self.denied(self.post(),403);self.assertEqual(save.call_count,1)
        self.committed_evidence()
        self.assertEqual(self.object(self.response(self.path())),(200,self.expected(True)))

    def test_h16_old_get_late_export_stop_no_write(self):
        self.bind_http();before=self.snapshot();actual=self.guard.permitted
        def stop(data,extra=()):
            if b'draft_sha256' in data:authority.request_emergency_stop()
            return actual(data,extra)
        with patch.object(self.guard,'permitted',side_effect=stop),patch.object(self.store,'save_draft',side_effect=AssertionError('writer')) as w:
            self.denied(self.response(self.path()),503);self.denied(self.post(),403);w.assert_not_called()
        self.assertEqual(self.saver.calls,0)
        self.assertEqual((self.f.path.read_bytes(),self.f.marker.read_bytes()),before[1:3])

    def test_h17_unbound_ordinary_and_http_orphan(self):
        before=self.snapshot();server=self.server
        with ExitStack() as st:
            spies=self.no_io(st)
            self.server=fixtures.Server()
            self.denied(self.response(self.path()),404);self.denied(self.post(),404)
            self.server=server
            setattr(server,bridge.READ_ATTR,None)
            self.denied(self.response(self.path()),403)
            delattr(server,bridge.READ_ATTR)
            self.denied(self.post(),403)
            with self.assertRaises(api.ScopeError):self.bind_http()
            for spy in spies:spy.assert_not_called()
        self.assertEqual(before,self.snapshot())

class InputHTTPBTests(_InputHTTPFixture):
    diameter=32000
    test_h01_actual_get_post_get=InputHTTPTests.test_h01_actual_get_post_get
