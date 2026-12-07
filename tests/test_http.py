import http.client
import json
import os
import threading
import unittest
from pathlib import Path
from urllib.parse import quote
from unittest.mock import patch
import app
from identity import AGENT_NAME, ORIGIN_SLOGAN, PROJECT_NAME, RELEASE, SLOGAN, VERSION

class HTTPTest(unittest.TestCase):
    def test_html_on_legacy_windows_encoding(self):
        original = Path.read_text
        def legacy_read(path, *args, **kwargs):
            if not args and not kwargs.get('encoding'):
                kwargs['encoding'] = 'cp1250'
            return original(path, *args, **kwargs)
        with patch.object(Path, 'read_text', legacy_read):
            with app.LocalServer(('127.0.0.1', 0), app.Handler) as server:
                port = server.server_address[1]
                with patch.object(app, 'PORT', port):
                    thread = threading.Thread(target=server.serve_forever, daemon=True)
                    thread.start()
                    try:
                        c = http.client.HTTPConnection('127.0.0.1', port, timeout=5)
                        c.request('GET', '/')
                        r = c.getresponse(); body = r.read().decode('utf-8')
                        self.assertEqual(r.status, 200)
                        self.assertEqual(r.getheader('Cache-Control'),'no-store')
                        self.assertIn("base-uri 'none'",r.getheader('Content-Security-Policy'))
                        self.assertIn("form-action 'self'",r.getheader('Content-Security-Policy'))
                        self.assertIn('Misiune nouă', body)
                        self.assertIn(f'<title>{PROJECT_NAME} · {AGENT_NAME}</title>', body)
                        self.assertIn(f'Versiunea {VERSION}', body)
                        self.assertIn(SLOGAN, body)
                        self.assertIn(ORIGIN_SLOGAN, body)
                        self.assertNotRegex(body, r'__[A-Z_]+__')
                        c.close()
                        c = http.client.HTTPConnection('127.0.0.1', port, timeout=5)
                        c.request('GET', '/api/health')
                        r = c.getresponse(); self.assertEqual(r.status, 200)
                        self.assertEqual(json.loads(r.read()), {
                            'project': PROJECT_NAME, 'agent': AGENT_NAME,
                            'version': VERSION, 'release': RELEASE, 'port': port, 'status': 'ok',
                        })
                        c.close()
                    finally:
                        server.shutdown(); thread.join()

    def test_artifacts_are_downloads_with_inert_http_headers(self):
        body=b'<p>Synthetic report</p>'
        name='output/Rezultat măsurat.txt'
        route='/api/autonomous/'+32*'1'+'/files/'+quote(name,safe='')
        with app.LocalServer(('127.0.0.1',0),app.Handler) as server:
            port=server.server_address[1]
            with patch.object(app,'PORT',port),patch.object(app.ae,'download',return_value=body),patch.object(app.export_guard,'known_secrets',return_value=set()):
                thread=threading.Thread(target=server.serve_forever,daemon=True)
                thread.start()
                try:
                    c=http.client.HTTPConnection('127.0.0.1',port,timeout=5)
                    self.addCleanup(c.close)
                    c.request('GET',route)
                    r=c.getresponse();self.assertEqual(r.status,403);r.read()
                    c.request('GET',route,headers={'X-Studio-Token':app.TOKEN})
                    r=c.getresponse()
                    self.assertEqual(r.status,200)
                    self.assertEqual(r.getheader('Content-Type'),'application/octet-stream')
                    self.assertEqual(r.getheader('X-Content-Type-Options'),'nosniff')
                    self.assertIn('sandbox',r.getheader('Content-Security-Policy'))
                    self.assertEqual(r.getheader('Content-Disposition'),
                                     'attachment; filename="Rezultat m_surat.txt"; '
                                     "filename*=UTF-8''Rezultat%20m%C4%83surat.txt")
                    self.assertEqual(r.read(),body)
                finally:
                    server.shutdown();thread.join()

    def test_text_export_is_available_at_actual_download_boundary(self):
        payload='{"result":"fixture"}'
        with app.LocalServer(('127.0.0.1',0),app.Handler) as server:
            port=server.server_address[1]
            with patch.object(app,'PORT',port),patch.object(app.il,'export',return_value=payload),patch.object(app.export_guard,'known_secrets',return_value=set()):
                thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
                try:
                    c=http.client.HTTPConnection('127.0.0.1',port,timeout=5)
                    c.request('GET','/api/intelligence/export/json',headers={'X-Studio-Token':app.TOKEN})
                    r=c.getresponse();self.assertEqual(r.status,200);self.assertEqual(r.read(),payload.encode());c.close()
                finally:server.shutdown();thread.join()

    def test_known_secret_is_blocked_at_actual_download_boundary(self):
        marker='fixture-only-credential'
        route='/api/intelligence/export/json'
        with app.LocalServer(('127.0.0.1',0),app.Handler) as server:
            port=server.server_address[1]
            with patch.object(app,'PORT',port),patch.object(app.il,'export',return_value=('result='+marker).encode()),patch.object(app.export_guard,'known_secrets',return_value={marker}):
                thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
                try:
                    c=http.client.HTTPConnection('127.0.0.1',port,timeout=5)
                    c.request('GET',route,headers={'X-Studio-Token':app.TOKEN})
                    r=c.getresponse();self.assertEqual(r.status,403);self.assertNotIn(marker.encode(),r.read());c.close()
                finally:server.shutdown();thread.join()

    def test_overload_is_bounded_and_recovers(self):
        import socket
        import time
        with patch.object(app,'MAX_HTTP_WORKERS',1),app.LocalServer(('127.0.0.1',0),app.Handler) as server:
            port=server.server_address[1]
            with patch.object(app,'PORT',port):
                thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
                slow=socket.create_connection(('127.0.0.1',port),timeout=2)
                try:
                    slow.sendall(b'GET / HTTP/1.1\r\n')
                    until=time.monotonic()+2
                    while server._request_slots._value and time.monotonic()<until:time.sleep(.01)
                    self.assertEqual(server._request_slots._value,0)
                    # Admission precedes HTTP parsing. Do not send unread bytes that
                    # make Winsock reset the connection rather than deliver 503.
                    with socket.create_connection(('127.0.0.1',port),timeout=5) as refused:
                        refused.shutdown(socket.SHUT_WR)
                        self.assertTrue(refused.recv(1024).startswith(b'HTTP/1.1 503'))
                    slow.close()
                    until=time.monotonic()+2
                    while not server._request_slots._value and time.monotonic()<until:time.sleep(.01)
                    c=http.client.HTTPConnection('127.0.0.1',port,timeout=2)
                    c.request('GET','/api/health');r=c.getresponse();self.assertEqual(r.status,200);r.read();c.close()
                finally:slow.close();server.shutdown();thread.join()

    @unittest.skipUnless(os.name == 'nt', 'Windows exclusive bind')
    def test_only_one_windows_server_can_bind(self):
        with app.LocalServer(('127.0.0.1', 0), app.Handler) as server:
            with self.assertRaises(OSError):
                with app.LocalServer(server.server_address, app.Handler):
                    self.fail('Duplicate binding to the same port')

    def test_noncanonical_request_rejected_before_data_access(self):
        import socket
        mid='1'*12
        with app.LocalServer(('127.0.0.1',0),app.Handler) as server:
            port=server.server_address[1]
            with patch.object(app,'PORT',port),patch.object(app.e,'get',return_value={'id':mid,'goal':'synthetic'}) as get,patch.object(app.e,'artifacts',return_value=[]),patch.object(app.export_guard,'known_secrets',return_value=set()):
                thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
                try:
                    for target in ('api/missions/'+mid,'//api/missions/'+mid,'/api/missions/'+mid+'/',
                                   '/api/missions/'+mid+'/unknown','http://localhost/api/missions/'+mid,
                                   '/api/missions/'+mid+'?ignored=1','/api/%6dissions/'+mid):
                        with self.subTest(target=target),socket.create_connection(('127.0.0.1',port),timeout=5) as sock:
                            sock.sendall(('GET '+target+' HTTP/1.1\r\nHost: 127.0.0.1:'+str(port)+'\r\nConnection: close\r\n\r\n').encode())
                            raw=b''
                            while True:
                                block=sock.recv(4096)
                                if not block:break
                                raw+=block
                            self.assertIn(b' 400 ',raw.split(b'\r\n')[0])
                    get.assert_not_called()
                    c=http.client.HTTPConnection('127.0.0.1',port,timeout=5)
                    c.request('GET','/api/missions/'+mid)
                    r=c.getresponse();self.assertEqual(r.status,403);r.read()
                    get.assert_not_called()
                    c.request('GET','/api/missions/'+mid,headers={'X-Studio-Token':app.TOKEN})
                    r=c.getresponse();self.assertEqual(r.status,200);self.assertEqual(json.loads(r.read())['goal'],'synthetic')
                    get.assert_called_once_with(mid);c.close()
                finally:server.shutdown();thread.join()

    def test_validated_route_controls_secret_filter_even_on_error(self):
        mid='1'*12
        marker='fixture-only-credential'
        with app.LocalServer(('127.0.0.1',0),app.Handler) as server:
            port=server.server_address[1]
            with patch.object(app,'PORT',port),patch.object(app.e,'get',return_value={'id':mid,'goal':marker}),patch.object(app.e,'artifacts',return_value=[]),patch.object(app.export_guard,'known_secrets',return_value={marker}):
                thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
                try:
                    c=http.client.HTTPConnection('127.0.0.1',port,timeout=5)
                    c.request('GET','/api/missions/'+mid,headers={'X-Studio-Token':app.TOKEN})
                    r=c.getresponse();self.assertEqual(r.status,403);self.assertNotIn(marker.encode(),r.read());c.close()
                finally:server.shutdown();thread.join()

    def test_independent_stop_signal_with_http_slots_saturated(self):
        import socket,subprocess,sys,tempfile,time
        from storage_fixtures import isolated_storage
        with tempfile.TemporaryDirectory() as td,isolated_storage(td),patch.object(app,'MAX_HTTP_WORKERS',1),app.LocalServer(('127.0.0.1',0),app.Handler) as server:
            app.authority.startup_recover()
            port=server.server_address[1]
            done=threading.Event()
            watcher=threading.Thread(target=app.authority.watch_stop,args=(done,Path(td)),daemon=True)
            watcher.start()
            thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
            slow=socket.create_connection(('127.0.0.1',port),timeout=2)
            try:
                slow.sendall(b'GET / HTTP/1.1\r\n')
                until=time.monotonic()+2
                while server._request_slots._value and time.monotonic()<until:time.sleep(.01)
                self.assertEqual(server._request_slots._value,0)
                result=subprocess.run([sys.executable,'-B','-X','utf8','stop_signal.py','--workspace',str(Path(td).resolve())],capture_output=True,text=True,timeout=10)
                self.assertEqual(result.returncode,0,result.stderr)
                watcher.join(5);self.assertFalse(watcher.is_alive())
                self.assertTrue(app.authority.control().status()['stopped'])
                from security_control import SecurityDenied
                with self.assertRaises(SecurityDenied):
                    app.authority.operator_call('calculate',{},lambda:self.fail('unexpected'))
            finally:done.set();watcher.join(2);slow.close();server.shutdown();thread.join()
