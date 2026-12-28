"""Actual socketless Handler => protected NZ491 consent/file/SQLite handoff."""
from contextlib import closing, ExitStack
from dataclasses import asdict, replace
from io import BytesIO
import json
import sqlite3
import unittest
from unittest.mock import patch

import test_project_mission_handoff as journey
import test_stop_admission as h02
import project_mission_handoff as hand
import project_mission_handoff_http as bridge
import project_mission_handoff_schema as mh
import security_state as host
import safe_artifacts as safe
from http_routes import parse
from test_project_mission_handoff_host import GOAL, sha, canon

UNCERTAIN={"error":"HOLD_DENIED","outcome":"UNCERTAIN"}
HOLD={"error":"HOLD_DENIED"}

class HTTPTests(unittest.TestCase):
    setUp=journey.JourneyTests.setUp
    bind_goal=journey.JourneyTests.bind_goal
    wire=journey.JourneyTests.wire
    response=journey.JourneyTests.response
    get=journey.JourneyTests.get
    snap=journey.JourneyTests.snap
    claim=journey.JourneyTests.claim

    def issue(self):
        # Independent exact read permit BEFORE invocation, from trusted
        # fixture owner and the already approved immutable parameters. No
        # server route, post-response mint, or call to hand._claim.
        a=self.o.a;s=self.selected
        pd=sha(canon(asdict(self.f.pin.identity)))
        consent=sha(canon([a.approval_id,a.mission_id,s.project_id,s.conversation_id,
                   s.revision,s.draft_sha256,s.category,self.g.approval.generation,pd,
                   a.root_identity,a.root_binding_sha256,a.expires_ns,a.limits,
                   a.parent_identity,a.workspace_exclusion.object_identity]))
        c=mh.Claim(a.approval_id,a.mission_id,s.project_id,s.conversation_id,s.revision,
                   s.draft_sha256,self.g.approval.generation,pd,consent,a.root_identity,a.root_binding_sha256)
        p=self.o.read(c)
        setattr(self.server,bridge.READ_ATTR,p)
        return p

    def path(self,p=None,c=None,mid=None):
        value=f'/api/projects/{p or self.p}/conversations/{c or self.c}/mission-preparation'
        return value+('/'+mid if mid else '')

    def body(self):
        return json.dumps({'consent_handle':self.o.a.approval_id},separators=(',',':')).encode()

    def post(self,path=None,raw=None,extra=None,**kwargs):
        raw=self.body() if raw is None else raw
        extra=(b'Content-Type: application/json\r\nContent-Length: '+str(len(raw)).encode()+b'\r\n') if extra is None else extra
        return self.get(path or self.path(),method=b'POST',body=raw,extra=extra,**kwargs)

    def expected(self):
        return {'status':'READY','execution':'HOLD_NOT_STARTED','operational_authority':False,
                'mission_id':self.o.a.mission_id,'project_id':self.p,'conversation_id':self.c,
                'saved_revision':self.rev,'mode':'demo','used':{'steps':0,'local':0,'cloud':0,'tool':0}}

    def rows(self):
        with closing(sqlite3.connect(self.f.path)) as db:
            return tuple(db.execute('SELECT count(*) FROM '+tab).fetchone()[0] for tab in
                         ('project_agent_claims','agent_missions','agent_events','project_agent_ready'))

    def test_actual_post_get_and_exact_wire(self):
        permit=self.issue();before=self.snap()
        with patch.object(hand,'prepare_ready',wraps=hand.prepare_ready) as prep, patch.object(hand,'verify_current_ready',wraps=hand.verify_current_ready) as fence:
            status,headers,raw=self.response(self.path(),method=b'POST',body=self.body(),
                       extra=b'Content-Type: application/json\r\nContent-Length: '+str(len(self.body())).encode()+b'\r\n')
            self.assertEqual(status,200)
            self.assertEqual(json.loads(raw),self.expected())
            self.assertEqual(raw,json.dumps(self.expected(),separators=(',',':')).encode('ascii'))
            self.assertIn(b'Cache-Control: no-store',headers)
            self.assertIn(b'X-Content-Type-Options: nosniff',headers)
            self.assertLessEqual(len(raw),4096)
            for forbidden in (GOAL,self.o.a.approval_id,permit.claim.draft_sha256,str(self.folder),'synthetic-stop-token'):
                self.assertNotIn(forbidden.encode(),raw)
            prep.assert_called_once_with(self.b,self.o.a)
            fence.assert_called_once_with(self.b,self.o.a,permit,self.o.a.mission_id)
        self.assertEqual(self.o.calls,1)
        self.assertEqual(self.rows(),(1,1,1,1))
        self.assertEqual((self.folder/'mission.md').read_bytes(),GOAL.encode())
        self.assertEqual(before[0].ledger_sha256,self.snap()[0].ledger_sha256)
        with patch.object(hand,'read_ready',wraps=hand.read_ready) as read,patch.object(hand,'prepare_ready',side_effect=AssertionError('GET mutation')) as prep:
            self.assertEqual(self.get(self.path(mid=self.o.a.mission_id)),(200,self.expected()))
            self.assertEqual(read.call_count,2);prep.assert_not_called()
        self.assertEqual(self.o.calls,1)

    def test_mismatched_pair_mid_handle_before_any_owner_or_io(self):
        self.issue();before=self.snap()
        with ExitStack() as stack:
            spies=[stack.enter_context(patch.object(obj,name,side_effect=AssertionError(name)))
                   for obj,name in ((self.o,'approved_handoff'),(self.o,'observe_handoff'),(self.o,'approved_read'),
                                    (self.o,'observe_read'),(self.o,'observe_session'),(hand,'_approval'),
                                    (hand,'_read_permit'),(hand,'_selected'),(host,'connect'),(host,'read_transaction'),
                                    (safe,'read_snapshot'),(safe,'write_text'),(hand,'prepare_ready'))]
            for p,c in ((self.q,self.c),(self.p,self.d),('c'*32,self.c)):
                self.assertEqual(self.post(self.path(p,c)),(404,{'error':'NOT_FOUND'}))
                self.assertEqual(self.get(self.path(p,c,self.o.a.mission_id)),(404,{'error':'NOT_FOUND'}))
            self.assertEqual(self.get(self.path(mid='d'*32)),(404,{'error':'NOT_FOUND'}))
            self.assertEqual(self.post(raw=b'{"consent_handle":"dddddddddddddddddddddddddddddddd"}'),(403,HOLD))
            for spy in spies:spy.assert_not_called()
        self.assertEqual(self.snap(),before);self.assertEqual(self.o.calls,0);self.assertFalse(self.folder.exists())

    def test_canonical_parser_framing_body_and_auth(self):
        self.issue();before=self.snap();path=self.path();mid=self.o.a.mission_id
        for method,url in (('POST',path),('GET',path+'/'+mid)):
            r=parse(method,url);self.assertTrue(r.private);self.assertEqual(r.path,url)
        for method,url in (('GET',path),('POST',path+'/'+mid),('GET',path+'/'+mid+'?x=1'),
                           ('POST',path+'/'),('POST',path.replace('/mission-preparation','/%6dission-preparation')),
                           ('GET',path+'/'+mid.upper()),('POST',path+'?handle=x')):
            with self.assertRaises(ValueError):parse(method,url)
        with patch.object(hand,'prepare_ready',side_effect=AssertionError('prepare')) as prep:
            for raw in (b'{}',b'[]',b'{"consent_handle":true}',b'{"consent_handle":"A"*32}',
                        b'{"consent_handle":"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa","consent_handle":"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"}',
                        b'{"consent_handle":"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa","goal":"x"}',
                        b'{"consent_handle":NaN}',b'\xff',b'{"consent_handle":"\\ud800"}'):
                self.assertEqual(self.post(raw=raw),(400,{'error':'INVALID'}))
            self.assertEqual(self.post(raw=b'x'*257)[0],413)
            for extra in (b'',b'Content-Type: application/json\r\nContent-Length: 0\r\n',
                          b'Content-Type: application/json\r\nContent-Length: 9\r\nContent-Length: 9\r\n',
                          b'Transfer-Encoding: chunked\r\nContent-Type: application/json\r\nContent-Length: 9\r\n',
                          b'Content-Encoding: gzip\r\nContent-Type: application/json\r\nContent-Length: 9\r\n',
                          b'Expect: 100-continue\r\nContent-Type: application/json\r\nContent-Length: 9\r\n'):
                self.assertEqual(self.post(extra=extra)[0],400)
            for extra in (b'Content-Length: 1\r\n',b'Content-Type: application/json\r\n',
                          b'Transfer-Encoding: chunked\r\n',b'Content-Length: 0\r\nContent-Length: 0\r\n'):
                self.assertEqual(self.get(path+'/'+mid,extra=extra)[0],400)
            self.assertEqual(self.post(token=None)[0],403)
            self.assertEqual(self.post(host_header=b'evil.invalid')[0],400)
            prep.assert_not_called()
        self.assertEqual(self.snap(),before)

    def test_independent_permit_required_and_owner_stale(self):
        before=self.snap()
        with patch.object(hand,'prepare_ready',side_effect=AssertionError('mutation')) as prep:
            self.assertEqual(self.post(),(403,HOLD))
            permit=self.issue()
            setattr(self.server,bridge.READ_ATTR,replace(permit))
            self.assertEqual(self.post(),(503,HOLD))
            setattr(self.server,bridge.READ_ATTR,permit)
            with patch.object(self.o,'observe_read',return_value=permit):
                self.assertEqual(self.post(),(503,HOLD))
            self.server._adaptive_budget_preview_fixture=None
            self.assertEqual(self.post(),(403,HOLD));del self.server._adaptive_budget_preview_fixture
            with patch.object(self.app,'OFFLINE_DEMO',True):self.assertEqual(self.post(),(403,HOLD))
            with patch.object(self.app,'_closing',True):self.assertEqual(self.post(),(403,HOLD))
            prep.assert_not_called()
        self.assertEqual(self.snap(),before);self.assertEqual(self.o.calls,0)
        self.f.latch.set()
        self.assertEqual(self.post(),(403,HOLD));self.assertFalse(self.folder.exists())

    def test_hold_after_invocation_never_repeat_even_no_effect(self):
        permit=self.issue();before=self.snap()
        status,_,captured=bridge.capture(parse('POST',self.path()),self.server,True,self.body())
        self.assertEqual(status,200)
        receipt=hand.Receipt('READY',mission_id=permit.claim.mission_id,project_id=self.p,
                             conversation_id=self.c,saved_revision=self.rev)
        for malformed in (replace(receipt,used=hand.Used(steps=False)),replace(receipt,saved_revision=True),
                          replace(receipt,operational_authority=0),replace(receipt,mission_id='c'*32),
                          replace(receipt,status='running'),replace(receipt,used=hand.Used(cloud=1))):
            with self.assertRaises(ValueError):bridge.encoded(malformed,captured)
        with patch.object(hand,'prepare_ready',return_value=hand.HOLD) as prep:
            self.assertEqual(self.post(),(503,UNCERTAIN))
            self.assertEqual(self.post(),(503,UNCERTAIN))
            prep.assert_called_once_with(self.b,self.o.a)
        self.assertEqual(self.snap(),before);self.assertEqual(self.o.calls,0)

    def test_actual_collision_then_no_replay(self):
        self.issue()
        self.folder.mkdir();(self.folder/'mission.md').write_bytes(b'collision')
        with patch.object(hand,'prepare_ready',wraps=hand.prepare_ready) as prep:
            self.assertEqual(self.post(),(503,UNCERTAIN))
            self.assertEqual(self.post(),(503,UNCERTAIN))
            prep.assert_called_once_with(self.b,self.o.a)
        self.assertEqual(self.rows(),(1,0,0,0));self.assertEqual(self.o.calls,1)
        self.assertEqual((self.folder/'mission.md').read_bytes(),b'collision')
        self.assertEqual(self.get(self.path(mid=self.o.a.mission_id)),(503,HOLD))

    def test_export_refusal_after_actual_effect(self):
        self.issue()
        with patch.object(self.stubs['export_guard'],'permitted',return_value=False),patch.object(hand,'verify_current_ready',wraps=hand.verify_current_ready) as fence:
            self.assertEqual(self.post(),(503,UNCERTAIN));fence.assert_not_called()
        self.assertEqual(self.rows(),(1,1,1,1))
        self.assertEqual(self.post(),(503,UNCERTAIN))
        self.assertEqual(self.get(self.path(mid=self.o.a.mission_id)),(200,self.expected()))

    def test_post_export_current_revision_fence_and_historical_get(self):
        self.issue()
        def drift(raw,**kwargs):
            if json.loads(raw).get('status')=='READY':
                self.store.save_draft(self.p,self.c,self.rev,'later local draft')
            return True
        with patch.object(self.stubs['export_guard'],'permitted',side_effect=drift):
            self.assertEqual(self.post(),(503,UNCERTAIN))
        self.assertEqual(self.rows(),(1,1,1,1))
        self.assertEqual(self.get(self.path(mid=self.o.a.mission_id)),(200,self.expected()))
        def tamper(raw,**kwargs):
            if json.loads(raw).get('status')=='READY':(self.folder/'mission.md').write_bytes(b'changed')
            return True
        with patch.object(self.stubs['export_guard'],'permitted',side_effect=tamper):
            self.assertEqual(self.get(self.path(mid=self.o.a.mission_id)),(503,HOLD))
        self.assertEqual(self.get(self.path(mid=self.o.a.mission_id)),(503,HOLD))

    def test_token_and_stop_late_fence(self):
        self.issue()
        def drift(raw,**kwargs):
            if json.loads(raw).get('status')=='READY':
                self.app._session_token='rotated';self.f.latch.set()
            return True
        with patch.object(self.stubs['export_guard'],'permitted',side_effect=drift):
            self.assertEqual(self.post(),(503,UNCERTAIN))
        self.assertEqual(self.rows(),(1,1,1,1))
        self.assertEqual(self.o.calls,1)
        self.assertEqual(self.post(token=b'rotated'),(403,HOLD))

    def test_lost_wire_and_sticky_legacy_fences(self):
        permit=self.issue()
        class Lost(BytesIO):
            def write(self,data):
                if b'"status":"READY"' in data:raise OSError('synthetic lost receipt')
                return super().write(data)
        h=self.app.Handler.__new__(self.app.Handler)
        raw=self.body()
        h.request=h02.FakeSocket(self.wire(self.path(),method=b'POST',body=raw,
            extra=b'Content-Type: application/json\r\nContent-Length: '+str(len(raw)).encode()+b'\r\n'),self.clock)
        h.rfile=h.request.input;h.wfile=Lost();h.server=self.server
        h.client_address=('127.0.0.1',1);h.close_connection=True
        with patch.object(hand,'prepare_ready',wraps=hand.prepare_ready) as prep:
            h.handle_one_request()
            self.assertNotIn(b'"status":"READY"',h.wfile.getvalue())
            self.assertEqual(self.post(),(503,UNCERTAIN))
            prep.assert_called_once()
        self.assertEqual(self.rows(),(1,1,1,1))
        self.assertEqual(self.get(self.path(mid=self.o.a.mission_id)),(200,self.expected()))
        # Future/read-only binding loss must not reopen any legacy route.
        for key in (hand._ATTR,'_project_read_only_fixture','_project_draft_fixture'):delattr(self.server,key)
        mid=self.o.a.mission_id
        for url in ('/api/autonomous','/api/autonomous/options','/api/autonomous/'+mid,
                    '/api/autonomous/'+mid+'/files/mission.md','/api/autonomous/'+mid+'/budget-preview','/api/missions'):
            self.assertEqual(self.get(url)[0],403)
        delattr(self.server,bridge.READ_ATTR)
        self.assertEqual(self.get('/api/autonomous')[0],403)
        self.assertEqual(self.get(self.path(mid=mid)),(403,HOLD))
