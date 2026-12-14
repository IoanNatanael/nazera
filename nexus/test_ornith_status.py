"""Local simulated HTTP responses; never call a live model or external server."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import threading
import unittest
from unittest.mock import patch

import nexus_ornith_status as diag


class OrnithStatusTests(unittest.TestCase):
    def setUp(self):
        self.requests = []
        self.replies = []
        owner = self

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                owner.requests.append(self.path)
                code, body, headers = owner.replies.pop(0)
                self.send_response(code)
                for key, value in headers.items():
                    self.send_header(key, value)
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, *_):
                pass

        server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
        thread = threading.Thread(target=server.serve_forever, kwargs={'poll_interval': .01}, daemon=True)
        thread.start()
        self.addCleanup(server.server_close)
        self.addCleanup(thread.join, 2)
        self.addCleanup(server.shutdown)
        patcher = patch.object(diag, 'LLAMA_URL', f'http://127.0.0.1:{server.server_port}')
        patcher.start()
        self.addCleanup(patcher.stop)

    def reply(self, body, code=200, headers=None):
        self.replies.append((code, json.dumps(body).encode(), headers or {}))

    def healthy(self):
        self.reply({'status': 'ok'})

    def test_ready_does_not_assert_slot_or_model_identity(self):
        self.healthy()
        self.reply({'data': [{'id': diag.ORNITH_MODEL}]})
        result = diag.diagnose_runtime()
        self.assertEqual(result['status'], 'SERVER_REPORTED_READY')
        self.assertTrue(result['model_alias_listed'])
        self.assertIsNone(result['slot_available'])
        self.assertFalse(result['model_identity_verified'] or result['inference_performed'])
        self.assertEqual(self.requests, ['/health', '/v1/models'])

    def test_loading_stops_before_model_list(self):
        self.reply({'status': 'loading model'}, code=503)
        result = diag.diagnose_runtime()
        self.assertEqual(result['status'], 'NOT_READY')
        self.assertEqual(result['health_http_status'], 503)
        self.assertEqual(self.requests, ['/health'])

    def test_missing_alias(self):
        self.healthy()
        self.reply({'data': [{'id': 'other'}]})
        result = diag.diagnose_runtime()
        self.assertEqual(result['reason'], 'ALIAS_NOT_LISTED')
        self.assertFalse(result['model_alias_listed'])

    def test_duplicate_alias_not_ready(self):
        self.healthy()
        self.reply({'data': [{'id': diag.ORNITH_MODEL}]*2})
        self.assertEqual(diag.diagnose_runtime()['reason'], 'AMBIGUOUS_MODEL_ALIAS')

    def test_invalid_model_list(self):
        self.healthy()
        self.reply({'data': [{'id': None}]})
        self.assertEqual(diag.diagnose_runtime()['reason'], 'INVALID_MODEL_LIST')

    def test_redirect_is_not_followed(self):
        self.reply({}, code=302, headers={'Location': '/unexpected'})
        result = diag.diagnose_runtime()
        self.assertEqual(result['status'], 'UNKNOWN')
        self.assertEqual(result['health_http_status'], 302)
        self.assertEqual(self.requests, ['/health'])

    def test_oversized_response_rejected(self):
        self.reply({'status': 'ok', 'padding': 'x' * 65536})
        self.assertEqual(diag.diagnose_runtime()['reason'], 'DIAGNOSTIC_REQUEST_FAILED')
        self.assertEqual(self.requests, ['/health'])

    def test_duplicate_json_key_rejected(self):
        self.replies.append((200, b'{"status":"loading","status":"ok"}', {}))
        self.assertEqual(diag.diagnose_runtime()['reason'], 'DIAGNOSTIC_REQUEST_FAILED')
        self.assertEqual(self.requests, ['/health'])

    def test_transport_failure_is_unknown(self):
        with patch.object(diag, '_get_status', side_effect=TimeoutError):
            self.assertEqual(diag.diagnose_runtime()['status'], 'UNKNOWN')
        self.assertEqual(self.requests, [])

    def test_default_cli_does_not_contact_server(self):
        with patch('sys.argv', ['status']), patch('sys.stdout'):
            self.assertEqual(diag.main(), 0)
        self.assertEqual(self.requests, [])


if __name__ == '__main__':
    unittest.main()
