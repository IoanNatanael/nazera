import http.client
import json
import threading
import unittest
from pathlib import Path
from unittest.mock import patch
from http.server import ThreadingHTTPServer
import app

class HTTPTest(unittest.TestCase):
    def test_html_on_legacy_windows_encoding(self):
        original = Path.read_text
        def legacy_read(path, *args, **kwargs):
            if not args and not kwargs.get('encoding'):
                kwargs['encoding'] = 'cp1250'
            return original(path, *args, **kwargs)
        with patch.object(Path, 'read_text', legacy_read):
            with ThreadingHTTPServer(('127.0.0.1', 0), app.Handler) as server:
                port = server.server_address[1]
                with patch.object(app, 'PORT', port):
                    thread = threading.Thread(target=server.serve_forever, daemon=True)
                    thread.start()
                    try:
                        c = http.client.HTTPConnection('127.0.0.1', port, timeout=5)
                        c.request('GET', '/')
                        r = c.getresponse(); body = r.read().decode('utf-8')
                        self.assertEqual(r.status, 200)
                        self.assertIn('Misiune nouă', body)
                        self.assertIn('0.10.0', body)
                        self.assertNotIn('__TOKEN__', body)
                        c.close()
                        c = http.client.HTTPConnection('127.0.0.1', port, timeout=5)
                        c.request('GET', '/api/health')
                        r = c.getresponse(); self.assertEqual(r.status, 200)
                        self.assertEqual(json.loads(r.read())['version'], '0.10.0')
                        c.close()
                    finally:
                        server.shutdown(); thread.join()
