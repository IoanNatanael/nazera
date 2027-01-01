"""NZ135 focused STOP admission: fake sockets/clock, real temporary anchored ledger."""
from contextlib import contextmanager,closing
from concurrent.futures import ThreadPoolExecutor
from io import BytesIO
from pathlib import Path
from types import ModuleType
import importlib
import json
import sys
import tempfile
import threading
import time
import unittest
from unittest.mock import Mock,patch

import security_control as sc
import security_state
import storage_paths
import stop_signal
import execution_authority as authority


class FakeClock:
    def __init__(self):self.now=10.0
    def __call__(self):return self.now


class FakeSocket:
    def __init__(self,wire=b'',clock=None,step=0):
        self.input=BytesIO(wire);self.clock=clock;self.step=step;self.sent=[];self.timeouts=[]
    def settimeout(self,value):
        if not 0<value<=5:raise AssertionError('unbounded timeout')
        self.timeouts.append(value)
    def recv(self,n):
        if self.clock:self.clock.now+=self.step
        return self.input.read(n)
    def sendall(self,data):self.sent.append(data)


class StopAdmission(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup);self.root=Path(tmp.name)
        self.clock=FakeClock()
        names=('engine','autonomous_engine','engineering_execution','intelligence_lab','external_providers',
               'capacity','tool_ecosystem','specialist_tools','semantic_memory','data_engine','export_guard')
        stubs={n:ModuleType(n) for n in names}
        @contextmanager
        def conn():
            db=security_state.connect(self.root/'studio.sqlite')
            try:
                db.execute('CREATE TABLE IF NOT EXISTS missions (id TEXT PRIMARY KEY,payload TEXT NOT NULL)')
                with db:yield db
            finally:db.close()
        stubs['engine'].conn=conn;stubs['engine'].ACTIVE=set();stubs['autonomous_engine'].ACTIVE=set()
        stubs['export_guard'].register_secret=Mock()
        stubs['export_guard'].permitted=Mock(return_value=True)
        stubs['export_guard'].diagnostic=lambda _: 'synthetic diagnostic'
        p=patch.dict(sys.modules,stubs);p.start();self.addCleanup(p.stop)
        self.stubs=stubs
        for obj,key,val in ((storage_paths,'workspace_data',lambda:self.root),
                            (storage_paths,'_session_paths',None),
                            (authority,'_STOP',threading.Event()),(authority,'_STOP_FLIGHT',threading.Lock()),
                            (authority,'_STOP_COMPLETE',threading.Event()),
                            (authority,'_STOP_RESULT',None),(authority,'_LIVE',{}),(authority,'_OPERATOR_OWNERS',set())):
            p=patch.object(obj,key,val);p.start();self.addCleanup(p.stop)
        self.conn=conn
        with conn() as db:
            db.execute('BEGIN IMMEDIATE');sc.SecurityControl.in_transaction(db,install=True)
        sys.modules.pop('app',None)
        self.app=importlib.import_module('app')
        # Same authenticated fixture principal, now explicitly provisioned in memory.
        self.app._session_token='synthetic-stop-token'
        p=patch.object(self.app.time,'monotonic',self.clock);p.start();self.addCleanup(p.stop)
        self.server=self.app.LocalServer.__new__(self.app.LocalServer)
        self.server._request_slots=threading.BoundedSemaphore(self.app.MAX_HTTP_WORKERS)
        self.server._stop_slot=threading.BoundedSemaphore(1)
        self.server.shutdown_request=Mock()
        self.server.handle_error=Mock()

    def wire(self,body=b'{}',*,method=b'POST',path=b'/api/security/emergency-stop',
             token=b'synthetic-stop-token',host=b'localhost:8773',extra=b'',length=None):
        headers=b'Host: '+host+b'\r\n'
        if token is not None:headers+=b'X-Studio-Token: '+token+b'\r\n'
        headers+=b'Content-Type: application/json\r\nContent-Length: '+(str(len(body)).encode() if length is None else length)+b'\r\n'
        return method+b' '+path+b' HTTP/1.1\r\n'+headers+extra+b'\r\n'+body

    def fill(self):
        for _ in range(12):self.assertTrue(self.server._request_slots.acquire(False))
        self.assertFalse(self.server._request_slots.acquire(False))

    def reserved(self,wire,step=0):
        sock=FakeSocket(wire,self.clock,step)
        with patch.object(self.app.threading,'Thread') as worker:
            self.server.process_request(sock,('127.0.0.1',1))
            worker.assert_called_once()
            worker.return_value.start.assert_called_once()
            self.assertFalse(self.server._stop_slot.acquire(False))
            kwargs=worker.call_args.kwargs
        kwargs['target'](*kwargs['args'])
        self.assertTrue(self.server._stop_slot.acquire(False));self.server._stop_slot.release()
        self.server.shutdown_request.assert_called_with(sock)
        return b''.join(sock.sent)

    def rejected(self,wire,step=0):
        response=self.reserved(wire,step)
        self.assertNotIn(b'202 Accepted',response)
        self.assertFalse(authority._STOP.is_set())
        self.assertEqual(self.ledger().status(),{'stopped':False,'pending':0})

    def ledger(self):return authority.control()

    def stop_status(self):
        result=authority.request_emergency_stop()
        self.assertEqual(result['state'],'STOP_REQUESTED')
        self.assertEqual(result['persistence'],'PERSISTENCE_UNCONFIRMED')
        self.assertEqual(result['cleanup'],'UNCONFIRMED')
        return result

    def test_h02_01_saturated_ordinary_authenticated_stop(self):
        self.fill();r=self.reserved(self.wire()+self.wire(path=b'/api/security/revoke'))
        self.assertEqual(r.count(b'HTTP/1.1 '),1)
        self.assertIn(b'202 Accepted',r);self.assertIn(b'PERSISTENCE_UNCONFIRMED',r)
        self.assertTrue(authority.is_stopped())
        self.assertFalse(stop_signal.requested(self.root))
        self.assertFalse(self.ledger().status()['stopped'])
        self.assertFalse(self.server._request_slots.acquire(False))

    def test_h02_02_reserved_non_stop_never_dispatch(self):
        self.fill()
        with patch.object(self.app.Handler,'do_POST') as post,patch.object(self.app.Handler,'do_GET') as get:
            self.rejected(self.wire(path=b'/api/security/revoke'))
            self.rejected(self.wire(method=b'GET',path=b'/api/health'))
            self.rejected(self.wire(path=b'/api/security/emergency-stop?x=1'))
            post.assert_not_called();get.assert_not_called()

    def test_h02_03_missing_invalid_duplicate_auth(self):
        self.fill()
        for token in (None,b'bad'):
            self.rejected(self.wire(token=token))
        self.rejected(self.wire(extra=b'X-Studio-Token: synthetic-stop-token\r\n'))

    def test_h02_04_host_origin_cross_site(self):
        self.fill()
        for wire in (self.wire(host=b'other:8773'),self.wire(extra=b'Origin: https://other\r\n'),
                     self.wire(extra=b'Sec-Fetch-Site: cross-site\r\n'),self.wire(extra=b'Host: localhost:8773\r\n')):
            self.rejected(wire)

    def test_h02_05_framing_json_and_bounds(self):
        self.fill()
        for wire in (self.wire(length=b'3'),self.wire(length=b'-1'),self.wire(extra=b'Content-Length: 2\r\n'),
                     self.wire(extra=b'Transfer-Encoding: chunked\r\n'),self.wire(body=b'{"a":1,"a":2}'),
                     self.wire(body=b'[]'),self.wire(body=b'{"x": NaN}'),self.wire(body=b' '*255+b'{}'),
                     self.wire(extra=b'X-Large: '+b'x'*8192+b'\r\n'),
                     self.wire().replace(b' HTTP/1.1',b' '+b'x'*4096),
                     self.wire(extra=b'Expect: 100-continue\r\n'),
                     self.wire().replace(b'application/json',b'text/plain')):
            self.rejected(wire)

    def test_h02_06_fragmented_total_deadline_including_thread_delay(self):
        self.fill()
        self.rejected(self.wire(),step=.02)
        sock=FakeSocket(self.wire(),self.clock)
        with patch.object(self.app.threading,'Thread') as worker:
            self.server.process_request(sock,None);kw=worker.call_args.kwargs
        self.clock.now+=1.01;kw['target'](*kw['args'])
        self.assertFalse(authority._STOP.is_set());self.assertEqual(sock.sent,[])
        self.assertTrue(self.server._stop_slot.acquire(False));self.server._stop_slot.release()

    def test_h02_07_errors_release_slots_exactly_once(self):
        self.fill();sock=FakeSocket(self.wire(),self.clock)
        with patch.object(self.app.threading,'Thread') as worker:
            worker.return_value.start.side_effect=RuntimeError('synthetic thread start failure')
            with self.assertRaises(RuntimeError):self.server.process_request(sock,None)
        self.assertTrue(self.server._stop_slot.acquire(False))
        self.assertFalse(self.server._stop_slot.acquire(False));self.server._stop_slot.release()
        with patch.object(self.app,'_stop_exchange',side_effect=RuntimeError('synthetic worker error')):
            self.reserved(self.wire())
        self.server.handle_error.assert_called_once()
        with patch.object(self.app.ThreadingHTTPServer,'process_request_thread',side_effect=RuntimeError('ordinary failure')):
            with self.assertRaises(RuntimeError):self.server.process_request_thread(sock,None)
        self.assertTrue(self.server._request_slots.acquire(False))
        self.assertFalse(self.server._request_slots.acquire(False))

    def test_h02_08_latch_does_not_wait_gate_storage_or_cancel(self):
        self.fill()
        with patch.object(authority,'LAUNCH_GATE',side_effect=AssertionError('gate before reply')) as gate, \
             patch.object(stop_signal,'request',side_effect=AssertionError('marker before reply')) as marker, \
             patch.object(self.stubs['engine'],'conn',side_effect=AssertionError('DB before reply')) as conn, \
             patch.object(authority,'_cancel_callbacks',side_effect=AssertionError('cleanup before reply')) as cleanup:
            response=self.reserved(self.wire())
            self.assertIn(b'202 Accepted',response)
            gate.assert_not_called()
            marker.assert_not_called();conn.assert_not_called();cleanup.assert_not_called()
            self.assertTrue(authority.is_stopped())
            with self.assertRaisesRegex(sc.SecurityDenied,'emergency_stop'):authority.recheck()

    def test_h02_09_persistence_failure_sticky_no_retry(self):
        self.stop_status()
        with patch.object(stop_signal,'request',side_effect=OSError('synthetic marker failure')) as marker, \
             patch.object(self.stubs['engine'],'conn',side_effect=OSError('synthetic ledger failure')) as conn:
            state=authority.emergency_stop();self.assertEqual(state['persistence'],'PERSISTENCE_UNCONFIRMED')
            self.assertFalse(state['persisted']);self.assertTrue(authority.is_stopped())
            self.assertEqual(authority.emergency_stop(),state)
            marker.assert_called_once();conn.assert_called_once()
            self.assertEqual(authority.status()['persistence'],'PERSISTENCE_UNCONFIRMED')

    def test_h02_10_concurrent_stop_single_flight(self):
        entered=threading.Event();release=threading.Event()
        real=stop_signal.request
        def marker(root):
            entered.set()
            if not release.wait(3):raise AssertionError('fixture release missing')
            real(root)
        with patch.object(stop_signal,'request',side_effect=marker) as mark:
            with ThreadPoolExecutor(max_workers=2) as pool:
                first=pool.submit(authority.emergency_stop)
                try:
                    self.assertTrue(entered.wait(2))
                    second=pool.submit(authority.emergency_stop).result(timeout=2)
                    self.assertEqual(second['persistence'],'PERSISTENCE_UNCONFIRMED')
                finally:release.set()
                result=first.result(timeout=3)
            mark.assert_called_once()
        self.assertTrue(result['persisted']);self.assertEqual(result['cleanup'],'UNCONFIRMED')

    def test_h02_11_dispatched_effect_uncertain_no_replay(self):
        mid='synthetic-stop'
        with self.conn() as db:
            db.execute('BEGIN IMMEDIATE');ledger=sc.SecurityControl.in_transaction(db)
            ledger.register_grant(sc.MissionGrant(mid,frozenset({'delegate'}),frozenset({'local'}),4,4,100,60,time.time()+300,frozenset({'LOCAL'})))
            ledger.acquire_activity(mid,'classic')
            req=sc.ExecutionRequest.create(mid,'delegate',{'prompt':'synthetic'},destination='local',calls=1,tokens=10,seconds=5)
            lease=ledger.reserve(req);ledger.dispatch(lease,req)
        cb=Mock();authority._LIVE[lease.execution_id]=(mid,None,cb)
        self.stop_status()
        result=authority.emergency_stop();self.assertEqual(result['pending'],1)
        self.assertEqual(result['cleanup'],'UNCONFIRMED');cb.assert_called_once()
        self.assertEqual(self.ledger().finalize(lease.execution_id,sc.ExecutionOutcome('succeeded',True)),'uncertain')
        with self.assertRaises(sc.SecurityDenied):self.ledger().reserve(req)
        with self.assertRaises(sc.SecurityDenied):self.ledger().dispatch(lease,req)

    def test_h02_12_reserved_busy_refuses_without_thread(self):
        self.fill();self.assertTrue(self.server._stop_slot.acquire(False))
        sock=FakeSocket(self.wire(),self.clock)
        with patch.object(self.app.threading,'Thread') as worker:
            self.server.process_request(sock,None);worker.assert_not_called()
        self.assertIn(b'503 Service Unavailable',b''.join(sock.sent))
        self.assertFalse(authority._STOP.is_set());self.assertFalse(self.server._stop_slot.acquire(False))
        self.server._stop_slot.release()

    def test_h02_13_marker_independent_of_http(self):
        stop_signal.request(self.root)
        self.assertTrue(authority.is_stopped());self.assertFalse(authority._STOP.is_set())
        done=Mock();done.wait.return_value=False
        authority.watch_stop(done,self.root)
        self.assertTrue(authority._STOP.is_set());self.assertTrue(self.ledger().status()['stopped'])
        self.assertTrue(stop_signal.requested(self.root))

    def handler(self,wire):
        h=self.app.Handler.__new__(self.app.Handler)
        h.request=FakeSocket(wire,self.clock);h.rfile=h.request.input;h.wfile=BytesIO()
        h.client_address=('127.0.0.1',1);h.close_connection=True
        h.handle_one_request()
        return h,b''.join(h.request.sent)+h.wfile.getvalue()

    def test_h02_14_ordinary_route_and_ordinary_stop_parser(self):
        sock=FakeSocket()
        with patch.object(self.app.ThreadingHTTPServer,'process_request') as ordinary:
            self.server.process_request(sock,None);ordinary.assert_called_once_with(sock,None)
        self.assertTrue(self.server._stop_slot.acquire(False));self.server._stop_slot.release()
        h,response=self.handler(b'GET /api/health HTTP/1.1\r\nHost: localhost:8773\r\n\r\n')
        self.assertIn(b'200 OK',response);self.assertIn(b'"status": "ok"',response)
        self.assertFalse(authority._STOP.is_set())
        h,response=self.handler(self.wire())
        self.assertIn(b'202 Accepted',response);self.assertTrue(h.close_connection)
        self.assertTrue(authority.is_stopped())

    def test_h02_15_restart_marker_and_durable_ledger_only(self):
        stop_signal.request(self.root)
        authority.startup_recover();self.assertTrue(authority.is_stopped())
        # Model a fresh process with ledger stop intact and marker unavailable.
        (self.root/stop_signal.NAME).unlink()
        with patch.multiple(authority,_STOP=threading.Event(),_STOP_FLIGHT=threading.Lock(),_STOP_RESULT=None):
            authority.startup_recover();self.assertTrue(authority.is_stopped())
            self.assertTrue(self.ledger().status()['stopped'])

    def test_h02_16_no_callback_is_not_cleanup_proof(self):
        self.stop_status();done=Mock();done.wait.return_value=False
        authority.watch_stop(done,self.root)
        result=authority.status()
        self.assertEqual(result['state'],'STOP_REQUESTED');self.assertEqual(result['cleanup'],'UNCONFIRMED')
        self.assertTrue(result['persisted']);self.assertEqual(result['cleanup_errors'],0)

    def shutdown(self, watcher=None, timeout=2):
        done=threading.Event()
        if watcher is None:
            watcher=threading.Thread(target=authority.watch_stop,args=(done,self.root),daemon=True)
            done.set()  # deterministic first observation after shutdown notification
            watcher.start()
        self.app.close_server(Mock(),done,watcher,timeout)

    def test_h02_17_shutdown_before_watch(self):
        self.stop_status()
        callback=Mock()
        authority._LIVE['child']=('m','e',callback)
        self.shutdown()
        self.assertTrue(stop_signal.requested(self.root))
        self.assertTrue(self.ledger().status()['stopped'])
        callback.assert_called_once_with()

    def assert_warning(self, **kwargs):
        with patch('sys.stderr') as err, self.assertRaises(SystemExit) as caught:
            self.shutdown(**kwargs)
        self.assertEqual(caught.exception.code,1)
        self.assertIn('RECONCILIATION_UNCONFIRMED',str(err.write.call_args_list))

    def test_h02_18_shutdown_inflight_timeout(self):
        entered=threading.Event()
        release=threading.Event()
        def block(root):
            entered.set()
            release.wait(3)
            raise OSError()
        with patch.object(stop_signal,'request',side_effect=block) as marker:
            worker=threading.Thread(target=authority.emergency_stop,daemon=True)
            worker.start()
            try:
                self.assertTrue(entered.wait(1))
                self.assert_warning(watcher=worker,timeout=.02)
                self.assertFalse(authority._STOP_COMPLETE.is_set())
            finally:
                release.set()
                worker.join(2)
            self.assertFalse(worker.is_alive())
            marker.assert_called_once()

    def test_h02_19_shutdown_failed(self):
        self.stop_status()
        with patch.object(stop_signal,'request',side_effect=OSError()) as marker:
            self.assert_warning()
            marker.assert_called_once()
        self.assertTrue(authority._STOP_COMPLETE.is_set())

    def test_h02_20_shutdown_idle(self):
        self.shutdown()
        self.assertFalse(authority._STOP.is_set())
        self.assertFalse(stop_signal.requested(self.root))
        self.assertFalse(self.ledger().status()['stopped'])

    def test_h02_21_persistence_before_blocked_callback_is_not_completion(self):
        entered=threading.Event();release=threading.Event()
        def blocked():
            entered.set();release.wait(3)
        authority._LIVE['child']=('m','e',blocked)
        watcher=threading.Thread(target=authority.watch_stop,args=(threading.Event(),self.root),daemon=True)
        watcher.start()
        # Latch first, then let the existing worker persist and block in callback.
        authority.request_emergency_stop()
        try:
            self.assertTrue(entered.wait(1))
            self.assertTrue(authority.status()['persisted'])
            self.assertTrue(self.ledger().status()['stopped'])
            with patch('sys.stderr') as err, self.assertRaises(SystemExit) as caught:
                self.app.close_server(Mock(),threading.Event(),watcher,.02)
            self.assertEqual(caught.exception.code,1)
            self.assertIn('RECONCILIATION_UNCONFIRMED',str(err.write.call_args_list))
            self.assertTrue(authority.status()['persisted'])
            self.assertFalse(authority._STOP_COMPLETE.is_set())
        finally:
            release.set();watcher.join(2)

    def test_h02_22_closing_wake_checks_existing_marker_before_idle_exit(self):
        stop_signal.request(self.root)
        done=threading.Event();done.set()
        authority.watch_stop(done,self.root)
        self.assertTrue(authority._STOP.is_set())
        self.assertTrue(self.ledger().status()['stopped'])
        self.assertTrue(authority._STOP_COMPLETE.is_set())
