"""Socketless actual READY_ONLY status through protected owner and STOP ingress."""
from contextlib import ExitStack
from dataclasses import replace
import json
import threading
import time
import unittest
from unittest.mock import patch

import test_project_mission_handoff_http as prior
import project_mission_handoff as hand
import project_mission_handoff_http as bridge
import project_goal_preflight as goal
import security_state as host
import execution_authority as authority
import restricted_policy
import storage_paths
import stop_signal
import safe_artifacts as safe
from project_native_transaction_owner import ProtectedFixtureStore
from test_project_mission_handoff_host import GOAL

STATUS='/api/security/status'
STOP='/api/security/emergency-stop'


def expected(clear):
    return {'stopped':True,'available':False,'pending':None,'fixture':'READY_ONLY',
            'fixture_stop_clear':clear,'operational_authority':False}


class StatusTests(unittest.TestCase):
    setUp=prior.HTTPTests.setUp
    bind_goal=prior.HTTPTests.bind_goal
    wire=prior.HTTPTests.wire
    response=prior.HTTPTests.response
    get=prior.HTTPTests.get
    snap=prior.HTTPTests.snap
    issue=prior.HTTPTests.issue
    path=prior.HTTPTests.path
    body=prior.HTTPTests.body
    post=prior.HTTPTests.post
    expected=prior.HTTPTests.expected
    rows=prior.HTTPTests.rows

    def blocked(self):
        self.assertEqual(self.get(STATUS),(200,expected(False)))

    def forbid(self,stack,*,content=True):
        targets=[(authority,'status'),(authority,'control'),(authority,'is_stopped'),
                 (storage_paths,'workspace_data'),(self.stubs['engine'],'conn'),
                 (authority,'emergency_stop'),(stop_signal,'request')]
        if content:
            targets += [(hand,'_workspace'),(hand,'_approval'),(hand,'_read_permit'),
                        (goal,'_read'),(goal,'_selected'),(ProtectedFixtureStore,'_scope'),
                        (ProtectedFixtureStore,'_view'),(safe,'read_snapshot'),(safe,'write_text'),
                        (host,'connect'),(host,'write_anchor'),(self.o,'consume_handoff')]
        return [stack.enter_context(patch.object(obj,key,side_effect=AssertionError(key)))
                for obj,key in targets]

    def test_exact_status_one_protected_reader_no_selected_io(self):
        self.issue();before=self.snap();raw=self.f.path.read_bytes();anchor=self.f.marker.read_bytes()
        self.roots.seen.clear()
        with ExitStack() as stack:
            spies=self.forbid(stack)
            read=stack.enter_context(patch.object(host,'read_transaction',wraps=host.read_transaction))
            status,headers,body=self.response(STATUS)
            self.assertEqual(status,200)
            self.assertEqual(body,json.dumps(expected(True),separators=(',',':')).encode())
            self.assertIn(b'Cache-Control: no-store',headers)
            read.assert_called_once_with(self.f.path,fixture=self.f.pin)
            for spy in spies:spy.assert_not_called()
        self.assertEqual(self.roots.seen,[])
        self.assertEqual(self.snap(),before);self.assertEqual(self.f.path.read_bytes(),raw)
        self.assertEqual(self.f.marker.read_bytes(),anchor);self.assertEqual(self.o.calls,0)

    def test_status_to_project_draft_prepare_receipt_then_real_fake_socket_stop(self):
        self.issue();old=self.f.rows();before=self.snap()
        p='/api/projects/'+self.p;c=p+'/conversations/'+self.c
        with ExitStack() as stack:
            spies=self.forbid(stack,content=False)
            prep=stack.enter_context(patch.object(hand,'prepare_ready',wraps=hand.prepare_ready))
            self.assertEqual(self.get(STATUS),(200,expected(True)))
            self.assertEqual(self.get('/api/projects')[0],200)
            self.assertEqual(self.get(p)[1]['project']['id'],self.p)
            self.assertEqual(self.get(p+'/conversations')[1]['conversations'][0]['id'],self.c)
            self.assertEqual(self.get(c)[1]['messages'],[])
            self.assertEqual(self.get(c+'/draft')[1]['draft'],GOAL)
            self.assertEqual(self.post(),(200,self.expected()))
            self.assertEqual(self.get(self.path(mid=self.o.a.mission_id)),(200,self.expected()))
            self.assertEqual(self.get(STATUS),(200,expected(True)))
            after=self.snap();raw=self.f.path.read_bytes();anchor=self.f.marker.read_bytes()
            status,reply=self.get(STOP,method=b'POST',body=b'{}',
                                  extra=b'Content-Type: application/json\r\nContent-Length: 2\r\n')
            self.assertEqual((status,reply['state'],reply['persistence']),(202,'STOP_REQUESTED','PERSISTENCE_UNCONFIRMED'))
            self.assertTrue(self.f.latch.is_set())
            self.blocked()
            self.assertEqual(self.post()[0],403)
            self.assertEqual(self.get(self.path(mid=self.o.a.mission_id))[0],403)
            self.assertEqual(self.get(c+'/draft')[0],403)
            self.assertEqual(self.get('/api/autonomous')[0],403)
            prep.assert_called_once()
            for spy in spies:spy.assert_not_called()
        self.assertEqual(self.f.rows(),old);self.assertEqual(before[0].ledger_sha256,after[0].ledger_sha256)
        self.assertEqual(self.f.path.read_bytes(),raw);self.assertEqual(self.f.marker.read_bytes(),anchor)
        self.assertEqual(self.rows(),(1,1,1,1));self.assertEqual(self.o.calls,1)

    def test_auth_bodyless_and_mode_refusal_before_read(self):
        self.issue()
        with patch.object(host,'read_transaction',side_effect=AssertionError('unexpected reader')) as read:
            self.assertEqual(self.get(STATUS,token=None)[0],403)
            self.assertEqual(self.get(STATUS,host_header=b'foreign.invalid')[0],400)
            for extra in (b'Content-Length: 1\r\n',b'Content-Length: 0\r\nContent-Length: 0\r\n',
                          b'Transfer-Encoding: chunked\r\n',b'Content-Type: application/json\r\n',
                          b'Content-Encoding: gzip\r\n',b'Expect: 100-continue\r\n',b'Host: localhost:8773\r\n'):
                self.assertEqual(self.get(STATUS,extra=extra),(400,expected(False)))
            for obj,key,value in ((self.app,'OFFLINE_DEMO',True),(self.app,'_closing',True),
                                  (restricted_policy,'OFFLINE_DEMO',True),(authority,'_STOP',threading.Event())):
                with patch.object(obj,key,value):self.blocked()
            self.server._adaptive_budget_preview_fixture=None
            self.blocked();del self.server._adaptive_budget_preview_fixture
            read.assert_not_called()

    def test_orphan_foreign_stale_and_expired_permit_before_reader(self):
        permit=self.issue()
        with patch.object(host,'read_transaction',side_effect=AssertionError('reader')) as read:
            for attr,val in ((hand._ATTR,self.b),(bridge.READ_ATTR,permit)):
                delattr(self.server,attr);self.blocked()
                setattr(self.server,attr,replace(val));self.blocked();setattr(self.server,attr,val)
            foreign=replace(permit,claim=replace(permit.claim,project_id=self.q))
            with patch.object(self.o,'approved_read',return_value=foreign),patch.object(self.o,'observe_read',return_value=replace(foreign)):
                setattr(self.server,bridge.READ_ATTR,foreign);self.blocked()
            setattr(self.server,bridge.READ_ATTR,permit)
            with patch.object(self.o,'observe_read',return_value=permit):self.blocked()
            expired=replace(permit,expires_ns=time.monotonic_ns()-1)
            with patch.object(self.o,'approved_read',return_value=expired),patch.object(self.o,'observe_read',return_value=replace(expired)):
                setattr(self.server,bridge.READ_ATTR,expired);self.blocked()
            read.assert_not_called()
        self.assertEqual(self.o.calls,0)

    def test_poisoned_pin_and_invalid_anchor(self):
        self.issue()
        self.f.marker.write_bytes(b'{}')
        self.blocked();self.assertEqual(self.f.marker.read_bytes(),b'{}')
        self.f.pin.poison()
        with patch.object(host,'read_transaction',side_effect=AssertionError('poisoned reader')) as read:
            self.blocked();read.assert_not_called()

    def test_export_refusal_and_after_reader_anchor_drift(self):
        self.issue()
        for result in (False,RuntimeError('export uncertainty')):
            with patch.object(self.stubs['export_guard'],'permitted',side_effect=result if isinstance(result,Exception) else None,
                              return_value=result):self.blocked()
        def drift(raw,**kwargs):
            if json.loads(raw)==expected(True):self.store.save_draft(self.p,self.c,self.rev,'later')
            return True
        with patch.object(self.stubs['export_guard'],'permitted',side_effect=drift):self.blocked()
        self.assertEqual(self.o.calls,0)

    def test_export_owner_token_and_stop_drift(self):
        permit=self.issue()
        def rotate(raw,**kwargs):
            self.app._session_token='rotated';return True
        with patch.object(self.stubs['export_guard'],'permitted',side_effect=rotate):self.blocked()
        self.app._session_token='synthetic-stop-token'
        def orphan(raw,**kwargs):
            delattr(self.server,bridge.READ_ATTR);return True
        with patch.object(self.stubs['export_guard'],'permitted',side_effect=orphan):self.blocked()
        setattr(self.server,bridge.READ_ATTR,permit)
        def stop(raw,**kwargs):
            self.f.latch.set();return True
        with patch.object(self.stubs['export_guard'],'permitted',side_effect=stop):self.blocked()
        self.assertTrue(self.f.pin.metadata_stop_observed());self.blocked()
        self.assertEqual(self.o.calls,0)

    def test_ordinary_status_unchanged(self):
        # A separate ordinary server, not reuse/downgrade of a sticky fixture.
        self.server=self.app.LocalServer.__new__(self.app.LocalServer)
        value={'stopped':False,'available':True,'pending':0}
        with patch.object(authority,'status',return_value=value) as legacy:
            self.assertEqual(self.get(STATUS),(200,value));legacy.assert_called_once_with()
