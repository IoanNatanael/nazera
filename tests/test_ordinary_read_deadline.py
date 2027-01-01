"""Pure fake-clock/in-memory transport qualification of ordinary input only."""
import io
import threading
import unittest
from unittest.mock import Mock, patch

import test_stop_admission as h02


class ClockRaw(io.RawIOBase):
    def __init__(self, chunks, clock):
        super().__init__();self.chunks=list(chunks);self.clock=clock;self.calls=0
    def readable(self):return True
    def readinto(self, target):
        self.calls+=1
        if not self.chunks:return 0
        value,step=self.chunks.pop(0);count=min(len(value),len(target));target[:count]=value[:count]
        if count<len(value):self.chunks.insert(0,(value[count:],0))
        self.clock.now+=step
        return count


class Wire:
    def __init__(self,raw):self.raw=raw;self.timeouts=[]
    def makefile(self,mode,buffering):
        if (mode,buffering)!=('rb',0):raise AssertionError('raw reader required')
        return self.raw
    def settimeout(self,value):
        if not 0<value<=5:raise AssertionError('inactive or oversized timeout')
        self.timeouts.append(value)
    def sendall(self,raw):raise AssertionError('No socket writes')


class OrdinaryReadDeadline(unittest.TestCase):
    def setUp(self):
        h02.StopAdmission.setUp(self)
        import sys
        self.addCleanup(sys.modules.pop,'app',None)

    def handler(self,chunks):
        h=self.app.Handler.__new__(self.app.Handler)
        raw=ClockRaw(chunks,self.clock);h.request=Wire(raw);h.server=self.server
        h.client_address=('127.0.0.1',1);h.close_connection=True
        h.setup();h.wfile=io.BytesIO()
        self.addCleanup(h.rfile.close);self.addCleanup(h.wfile.close)
        return h,raw

    def get(self):return b'GET /api/health HTTP/1.1\r\nHost: localhost:8773\r\n\r\n'

    def post(self,body):
        return (b'POST /api/security/revoke HTTP/1.1\r\nHost: localhost:8773\r\n'
               b'X-Studio-Token: synthetic-stop-token\r\nContent-Type: application/json\r\nContent-Length: '+
               str(len(body)).encode()+b'\r\n\r\n')

    def test_complete_real_handler_read(self):
        h,raw=self.handler([(self.get(),0)])
        h.handle_one_request()
        self.assertIn(b'200 OK',h.wfile.getvalue());self.assertIsNone(h.rfile.raw.deadline)
        self.assertEqual(raw.calls,1);self.assertEqual(h.request.timeouts[-1],5)

    def test_expiry_during_buffered_request_line(self):
        # Fake clock moves during a successful raw read; no real waits or IO.
        h,raw=self.handler([(b'G',0),(self.get()[1:],31)])
        h.do_GET=Mock(side_effect=AssertionError('dispatch forbidden'))
        h.handle_one_request();h.do_GET.assert_not_called();self.assertTrue(h.close_connection)
        self.assertEqual(raw.calls,2);self.assertEqual(h.wfile.getvalue(),b'')
        self.assertIsNone(h.rfile.raw.deadline)

    def test_expiry_during_buffered_header(self):
        first,rest=self.get().split(b'Host:',1)
        h,raw=self.handler([(first,0),(b'Host:'+rest,31)])
        h.do_GET=Mock(side_effect=AssertionError('dispatch forbidden'))
        h.handle_one_request();h.do_GET.assert_not_called();self.assertTrue(h.close_connection)
        self.assertEqual(raw.calls,2);self.assertEqual(h.wfile.getvalue(),b'')

    def test_expiry_during_body_no_effect(self):
        body=b'{"mission":"dummy"}'
        h,raw=self.handler([(self.post(body),0),(body[:5],29),(body[5:],2)])
        with patch.object(self.app.authority,'revoke_mission',side_effect=AssertionError('effect forbidden')) as effect:
            h.handle_one_request();effect.assert_not_called()
        self.assertGreaterEqual(raw.calls,3);self.assertNotIn(b'200 OK',h.wfile.getvalue())
        self.assertIn(1,h.request.timeouts);self.assertIsNone(h.rfile.raw.deadline)
        self.assertTrue(h.close_connection)

    def test_complete_body_reaches_only_mock_effect(self):
        body=b'{"mission":"dummy"}';h,raw=self.handler([(self.post(body),0),(body,1)])
        with patch.object(self.app.authority,'revoke_mission',return_value={'synthetic':True}) as effect:
            h.handle_one_request();effect.assert_called_once_with('dummy')
        self.assertIn(b'200 OK',h.wfile.getvalue());self.assertIsNone(h.rfile.raw.deadline)

    def test_prefetched_exact_bytes_still_expire(self):
        raw=ClockRaw([(b'abcdef',0)],self.clock);wire=Wire(raw)
        with self.app._OrdinaryInput(raw,wire) as buf:
            buf.begin(self.clock.now+1);self.assertEqual(buf.read(1),b'a');self.clock.now+=1
            with self.assertRaises(TimeoutError):buf.read(1)
            self.assertEqual(raw.calls,1)

    def test_existing_worker_finally_releases_after_expiry(self):
        h,raw=self.handler([(b'G',0),(self.get()[1:],31)])
        slots=threading.BoundedSemaphore(1);self.assertTrue(slots.acquire(False));self.server._request_slots=slots
        h.do_GET=Mock(side_effect=AssertionError('dispatch forbidden'))
        # Existing server wrapper, base mocked: no accept/socket/thread.
        def fake_parent(*args):h.handle_one_request()
        with patch.object(self.app.ThreadingHTTPServer,'process_request_thread',side_effect=fake_parent):
            self.server.process_request_thread(None,None)
        self.assertTrue(slots.acquire(False));slots.release();h.do_GET.assert_not_called()

    def test_reserved_canonical_wire_remains_inactive(self):
        h02.StopAdmission.fill(self)
        response=h02.StopAdmission.reserved(self,h02.StopAdmission.wire(self,token=None))
        self.assertNotIn(b'202 Accepted',response)
        self.assertFalse(self.app.authority._STOP.is_set())
        self.assertTrue(self.server._stop_slot.acquire(False));self.server._stop_slot.release()

    def test_canonical_pair_classification_uses_original_reader(self):
        h,raw=self.handler([(b'POST /api/security/pair HTTP/1.1\r\n',0)])
        def pair(reader,prefix):
            self.assertEqual(prefix,self.app.PAIR_PREFIX);self.assertIsNone(h.rfile.raw.deadline)
            self.assertEqual(reader.deadline,self.clock.now+1)
        with patch.object(self.app,'_pair_exchange',side_effect=pair) as op:
            h.handle_one_request();op.assert_called_once()
        self.assertIsNone(h.rfile.raw.deadline)
