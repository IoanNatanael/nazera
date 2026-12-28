"""NZ147 synthetic pairing: exact HTTP parser, fake console/socket/clock, no real input."""
import json
import secrets
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import Mock,patch

import test_stop_admission as h02

CODE='A'*22
OTHER='B'*22
SESSION='C'*43
NEW='D'*43


class Pairing(h02.StopAdmission):
    def setUp(self):
        super().setUp()
        # Inherited STOP methods retain their authenticated setUp principal.
        if self._testMethodName in Pairing.__dict__:
            self.app._session_token=None
        self.stubs['engine'].ROOT=Path(__file__).resolve().parents[1]

    def issue(self,code=CODE):
        with patch.object(secrets,'token_urlsafe',return_value=code) as random:
            self.assertEqual(self.app._issue_pair(),code)
            random.assert_called_once_with(16)

    def pair_wire(self,code=CODE,**kwargs):
        raw=kwargs.pop('body',json.dumps({'code':code}).encode())
        extra=kwargs.pop('extra',b'Origin: http://localhost:8773\r\n')
        return self.wire(raw,path=kwargs.pop('path',b'/api/security/pair'),
                         token=kwargs.pop('token',None),extra=extra,**kwargs)

    def exchange(self,wire=None,token=SESSION):
        with patch.object(secrets,'token_urlsafe',return_value=token):
            _,raw=self.handler(self.pair_wire() if wire is None else wire)
        return raw

    def paired(self,code=CODE,token=SESSION):
        self.issue(code)
        r=self.exchange(self.pair_wire(code),token)
        self.assertIn(b'200 OK',r)
        self.assertIn(b'Cache-Control: no-store',r)
        self.assertEqual(json.loads(r.split(b'\r\n\r\n',1)[1]),{'token':token})
        self.assertTrue(self.app._valid_token(token))
        return r

    def port(self,wire,interactive=True):
        port=Mock()
        port.interactive.return_value=interactive
        port.read.side_effect=[bytes([b]) for b in wire]+[b'']
        return port

    def test_p01_public_bootstrap_no_secret(self):
        self.paired()
        for path in (b'/',b'/ui.js'):
            _,raw=self.handler(b'GET '+path+b' HTTP/1.1\r\nHost: localhost:8773\r\n\r\n')
            self.assertIn(b'200 OK',raw)
            for value in (CODE,SESSION,'__TOKEN__','studio-token'):
                self.assertNotIn(value.encode(),raw)
        self.assertIn('inert hidden',self.app.render_index())
        _,raw=self.handler(b'GET /api/security/status HTTP/1.1\r\nHost: localhost:8773\r\n\r\n')
        self.assertIn(b'403',raw)

    def test_p02_exact_manual_console_command(self):
        port=self.port(b'pairx\nlongpair\nPAIR\npair\npair\r\n')
        with patch.object(secrets,'token_urlsafe',side_effect=[CODE,OTHER]) as r:
            self.app._console_pair_reader(port,threading.Event())
        self.assertEqual(r.call_count,2)
        self.assertEqual([x.args for x in port.publish.call_args_list],[(CODE,),(OTHER,)])
        self.assertEqual(self.app._pair_pending[0],OTHER)
        self.assertFalse(self.app._valid_token(CODE))

    def test_p03_headless_redirect_and_publish_failure(self):
        port=self.port(b'pair\n',False)
        self.app._console_pair_reader(port,threading.Event())
        port.read.assert_not_called();port.publish.assert_not_called()
        self.assertIsNone(self.app._pair_pending)
        stdin=Mock();stdout=Mock();stdin.isatty.return_value=False
        with patch.object(self.app.os,'isatty',return_value=False),patch.object(self.app.threading,'Thread') as worker:
            self.assertFalse(self.app.start_pair_console(stdin,stdout,threading.Event()))
            worker.assert_not_called()
        port=self.port(b'pair\n');port.publish.side_effect=OSError('synthetic')
        with patch.object(secrets,'token_urlsafe',return_value=CODE):
            self.app._console_pair_reader(port,threading.Event())
        self.assertIsNone(self.app._pair_pending)

    def test_p04_invalid_and_constant_time(self):
        self.issue()
        with patch.object(secrets,'compare_digest',wraps=secrets.compare_digest) as compare:
            self.assertIn(b'403',self.exchange(self.pair_wire(OTHER)))
            compare.assert_called_with(OTHER,CODE)
        self.assertIsNone(self.app._session_token)
        self.assertEqual(self.app._pair_pending[2],4)
        self.assertIn(b'200',self.exchange())

    def test_p05_expiry_exact_boundary(self):
        self.issue();self.clock.now+=120
        self.assertIn(b'403',self.exchange())
        self.assertIsNone(self.app._pair_pending);self.assertIsNone(self.app._session_token)

    def test_p06_replay_and_distinct_session(self):
        self.issue()
        with patch.object(secrets,'token_urlsafe',return_value=SESSION) as random:
            _,raw=self.handler(self.pair_wire())
            self.assertIn(b'200',raw);random.assert_called_once_with(32)
        self.assertIn(b'403',self.exchange())
        self.assertFalse(self.app._valid_token(CODE))
        self.assertTrue(self.app._valid_token(SESSION))

    def test_p07_concurrent_one_winner(self):
        self.issue()
        barrier=threading.Barrier(2)
        def consume():
            barrier.wait(2)
            return self.app._consume_pair(CODE,self.clock.now+1)
        with patch.object(secrets,'token_urlsafe',return_value=SESSION):
            with ThreadPoolExecutor(max_workers=2) as pool:
                tasks=[pool.submit(consume) for _ in range(2)]
                result=[f.result(timeout=3) for f in tasks]
        self.assertEqual(result.count(SESSION),1);self.assertEqual(result.count(None),1)

    def test_p08_global_five_attempts_manual_reissue(self):
        self.issue()
        for _ in range(5):self.assertIn(b'403',self.exchange(self.pair_wire(OTHER)))
        self.assertIsNone(self.app._pair_pending)
        self.assertIn(b'403',self.exchange())
        self.paired(OTHER,NEW)

    def test_p09_lost_response_no_replay(self):
        self.issue();sock=h02.FakeSocket(self.pair_wire(),self.clock)
        reader=self.app._StopReader(sock,sock.recv,self.clock.now+1)
        sock.sendall=Mock(side_effect=OSError('lost'))
        with patch.object(secrets,'token_urlsafe',return_value=SESSION):
            self.app._pair_exchange(reader,reader.prefix(ordinary=True))
        sock.sendall.assert_called_once()
        self.assertTrue(self.app._valid_token(SESSION))
        self.assertIn(b'403',self.exchange())
        self.paired(OTHER,NEW)

    def test_p10_restart_reload_no_bootstrap_fallback(self):
        self.paired()
        self.app._session_token=None  # model fresh process: no recovered credential
        self.assertIn(b'403',self.exchange())
        self.assertFalse(self.app._valid_token(SESSION))
        self.assertIn(b'403',self.handler(self.wire(token=SESSION.encode()))[1])
        self.assertFalse(h02.authority._STOP.is_set())

    def test_p11_origin_framing_schema_and_deadline(self):
        self.issue()
        for wire in (
            self.pair_wire(host=b'other:8773'),
            self.pair_wire(extra=b''),
            self.pair_wire(extra=b'Origin: http://127.0.0.1:8773\r\n'),
            self.pair_wire(extra=b'Origin: http://localhost:8773\r\nSec-Fetch-Site: cross-site\r\n'),
            self.pair_wire(extra=b'Origin: http://localhost:8773\r\nHost: localhost:8773\r\n'),
            self.pair_wire(extra=b'Origin: http://localhost:8773\r\nTransfer-Encoding: chunked\r\n'),
            self.pair_wire(extra=b'Origin: http://localhost:8773\r\nExpect: 100-continue\r\n'),
            self.pair_wire(body=b'{"code":"x","code":"y"}'),
            self.pair_wire(body=b'{"code":true}'),
            self.pair_wire(body=b' '*255+b'{}'),
            self.pair_wire(token=b'anything'),
            self.pair_wire().replace(b'application/json',b'text/plain'),
            self.pair_wire(path=b'/api/security/pair?code=x')):
            r=self.exchange(wire)
            self.assertNotIn(b'200 OK',r)
            self.assertIsNone(self.app._session_token)
        sock=h02.FakeSocket(self.pair_wire(),self.clock,.1)
        reader=self.app._StopReader(sock,sock.recv,self.clock.now+1)
        with self.assertRaises(TimeoutError):reader.prefix(ordinary=True)
        self.assertIsNone(self.app._session_token)

    def test_p12_rotation_old_token_and_stop_fence(self):
        self.paired();self.issue(OTHER)
        self.assertTrue(self.app._valid_token(SESSION))
        self.assertIn(b'403',self.exchange(self.pair_wire('X'*22)))
        self.assertTrue(self.app._valid_token(SESSION))
        self.assertIn(b'200',self.exchange(self.pair_wire(OTHER),NEW))
        self.assertFalse(self.app._valid_token(SESSION))
        self.assertTrue(self.app._valid_token(NEW))
        self.assertIn(b'403',self.handler(self.wire(token=SESSION.encode()))[1])
        # Rotation between first token check and STOP's latch: recheck denies.
        lock=Mock()
        def acquire(**_):
            self.app._session_token=SESSION
            return True
        lock.acquire.side_effect=acquire
        with patch.object(self.app,'_stop_admission',lock):
            self.assertIn(b'403',self.handler(self.wire(token=NEW.encode()))[1])
        self.assertFalse(h02.authority._STOP.is_set())

    def test_p13_reserved_pair_never_dispatch_stop_independent(self):
        self.paired();self.issue(OTHER);self.fill()
        with patch.object(self.app,'_pair_exchange') as pair:
            r=self.reserved(self.pair_wire(OTHER));pair.assert_not_called()
            self.assertNotIn(b'200 OK',r)
        with self.app._pair_lock:
            r=self.reserved(self.wire(token=SESSION.encode()))
        self.assertIn(b'202 Accepted',r);self.assertTrue(h02.authority._STOP.is_set())

    def test_p14_pair_after_stop_no_reset(self):
        h02.authority.request_emergency_stop()
        self.paired()
        self.assertTrue(h02.authority._STOP.is_set())
        self.assertEqual(h02.authority.status()['cleanup'],'UNCONFIRMED')

    def test_p15_shutdown_blocked_reader_no_late_issue(self):
        port=Mock();port.interactive.return_value=True
        entered=threading.Event();release=threading.Event();done=threading.Event()
        def read():
            entered.set();release.wait(2);return b'p'
        port.read.side_effect=read
        worker=threading.Thread(target=self.app._console_pair_reader,args=(port,done),daemon=True)
        worker.start()
        try:
            self.assertTrue(entered.wait(1))
            self.shutdown()
            self.assertTrue(self.app._closing)
            self.assertIsNone(self.app._issue_pair())
        finally:
            done.set();release.set();worker.join(2)
        self.assertFalse(worker.is_alive())
        port.publish.assert_not_called()

    def test_p16_marker_ctrl_c_shutdown_unchanged(self):
        h02.stop_signal.request(self.root)
        h02.authority.startup_recover();self.paired()
        self.shutdown()
        self.assertTrue(h02.authority._STOP.is_set())
        self.assertFalse(self.app._valid_token(CODE))
        # Main handler still latches directly even without a paired browser.
        raw=(self.stubs['engine'].ROOT/'app.py').read_text()
        self.assertIn('except KeyboardInterrupt:authority.request_emergency_stop()',raw)

    def test_p18_late_publish_cannot_authorize_after_shutdown(self):
        port=self.port(b'pair\n')
        entered=threading.Event();release=threading.Event();published=[]
        def publish(code):
            entered.set()
            if release.wait(5):published.append(code)
        port.publish.side_effect=publish
        done=threading.Event()
        worker=threading.Thread(target=self.app._console_pair_reader,args=(port,done),daemon=True)
        with patch.object(secrets,'token_urlsafe',return_value=CODE):
            worker.start()
            try:
                self.assertTrue(entered.wait(1))
                self.assertEqual(self.app._pair_pending[0],CODE)
                self.shutdown()
                self.assertTrue(self.app._closing)
                self.assertIsNone(self.app._pair_pending)
                self.assertEqual(published,[])
            finally:
                done.set();release.set();worker.join(2)
        self.assertFalse(worker.is_alive())
        self.assertEqual(published,[CODE])
        self.assertIn(b'403',self.exchange(self.pair_wire(published[0])))
        self.assertIsNone(self.app._session_token)

    def test_p17_secret_registration_no_logging_or_persistence(self):
        before=list(self.root.iterdir())
        self.paired()
        register=self.stubs['export_guard'].register_secret
        self.assertEqual([c.args for c in register.call_args_list],[(CODE,),(SESSION,)])
        self.assertEqual(before,list(self.root.iterdir()))
        self.assertNotIn(SESSION,self.app.render_index())
        h=self.app.Handler.__new__(self.app.Handler)
        with patch('sys.stderr') as err:
            h.log_message('%s',SESSION);self.app.LocalServer.handle_error(None,None,None)
            err.write.assert_not_called()
        ui=(self.stubs['engine'].ROOT/'static/ui.js').read_text()
        for forbidden in ('localStorage','sessionStorage','document.cookie','meta[name=studio-token]'):
            self.assertNotIn(forbidden,ui)
        # Existing manual prompt/benchmark/result clipboard actions are not
        # session credentials. Require the exact three unchanged base lines.
        self.assertEqual([line for line in ui.splitlines() if 'navigator.clipboard' in line],[
            "$('copy-prompt').onclick=async()=>{try{await navigator.clipboard.writeText($('manual-prompt').value)}catch(e){$('manual-prompt').select();err(Error('Copiază cu Ctrl+C.'))}};",
            "$('benchmark-copy').onclick=()=>navigator.clipboard.writeText($('benchmark-result').textContent).catch(()=>err(Error('Selectează textul și copiază manual.')));",
            "$('il-provider').onchange=ilModels;$('il-model').oninput=ilQuota;$('il-test').onchange=ilPrompt;$('il-copy').onclick=()=>navigator.clipboard.writeText($('il-prompt').textContent).catch(()=>err(Error('Copiază textul manual.')));",
        ])
        self.assertIn("if(!token||polling||!selected)return",ui)
        self.assertIn("if(!token||agentPolling",ui)
