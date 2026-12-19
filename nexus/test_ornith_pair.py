"""Actual HTTP loopback with a simulated llama.cpp server; no model or external calls."""
import hashlib
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import threading
import unittest
from unittest.mock import patch
from test_executor_fixture import submission
import nexus_llama as llama
import nexus_ornith_qualification as pair


def reply(obj, tokens=25):
    return {'model': llama.ORNITH_MODEL, 'choices': [
        {'finish_reason': 'stop', 'message': {'content': json.dumps(obj)}}],
        'usage': {'completion_tokens': tokens}}


BRAIN = {'choice': 'WAIT', 'target': '', 'summary': 'Monitorizare fără acțiuni.'}


class PairTests(unittest.TestCase):
    def setUp(self):
        self.requests = []
        self.replies = []
        owner = self

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                payload = json.loads(self.rfile.read(int(self.headers['Content-Length'])))
                owner.requests.append((self.path, payload))
                code, body = owner.replies.pop(0)
                data = json.dumps(body).encode('utf-8')
                self.send_response(code)
                self.send_header('Content-Type', 'application/json')
                self.send_header('Content-Length', str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            def log_message(self, *_):
                pass

        server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
        thread = threading.Thread(target=server.serve_forever, kwargs={'poll_interval': .01}, daemon=True)
        thread.start()
        self.addCleanup(server.server_close)
        self.addCleanup(thread.join, 2)
        self.addCleanup(server.shutdown)
        patcher = patch.object(llama, 'LLAMA_URL', f'http://127.0.0.1:{server.server_port}')
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_pair_uses_two_distinct_real_http_requests(self):
        self.replies = [(200, reply(BRAIN)), (200, reply(submission(), 200))]
        res = pair.qualify_pair()
        self.assertEqual(res['status'], 'PAIR_FIXTURE_PASS')
        self.assertFalse(res['production_ready'] or res['execution_performed'])
        self.assertEqual(len(self.requests), 2)
        for (path, payload), role, cap, count in zip(self.requests, ('brain', 'agent'), (4096, 2048), (25, 200)):
            self.assertEqual(path, '/v1/chat/completions')
            self.assertEqual(payload['max_tokens'], cap)
            self.assertFalse(payload['cache_prompt'])
            self.assertNotIn('tools', payload)
            self.assertEqual(res[role]['transport']['completion_tokens_reported'], count)
            self.assertEqual(res[role]['transport']['requested_max_tokens'], cap)
        self.assertNotIn('nx-e2-arithmetic-v1', str(self.requests[0]))
        self.assertNotIn('recent_local_dialogue', str(self.requests[1]))
        self.assertEqual(res['brain']['transport']['output_sha256'], hashlib.sha256(json.dumps(BRAIN).encode()).hexdigest())

    def test_brain_error_prevents_second_request(self):
        self.replies = [(200, reply(dict(BRAIN, choice='SEND')))]
        res = pair.qualify_pair()
        self.assertEqual(res['brain']['status'], 'ERROR')
        self.assertEqual(res['agent']['status'], 'NOT_RUN')
        self.assertEqual(len(self.requests), 1)

    def test_agent_failure_preserves_brain_evidence(self):
        self.replies = [(200, reply(BRAIN)), (503, {})]
        res = pair.qualify_pair()
        self.assertEqual(res['status'], 'UNQUALIFIED')
        self.assertEqual(res['brain']['status'], 'PASS')
        self.assertEqual(res['agent']['status'], 'ERROR')
        self.assertEqual(len(self.requests), 2)

    def test_missing_usage_is_not_invented(self):
        response = reply(BRAIN)
        del response['usage']
        self.replies = [(200, response), (200, reply(submission()))]
        self.assertIsNone(pair.qualify_pair()['brain']['transport']['completion_tokens_reported'])

    def test_reported_budget_violation_rejected(self):
        self.replies = [(200, reply(BRAIN, 4097))]
        res = pair.qualify_pair()
        self.assertEqual(res['brain']['status'], 'ERROR')
        self.assertEqual(len(self.requests), 1)

    def test_nonfinite_json_rejected(self):
        self.replies = [(200, reply({'value': float('nan')}))]
        self.assertEqual(pair.qualify_pair()['brain']['status'], 'ERROR')
        self.assertEqual(len(self.requests), 1)

    def test_cli_default_does_not_infer(self):
        with patch('sys.argv', ['qualification']), patch.object(pair, 'qualify_pair') as run, patch('sys.stdout'):
            self.assertEqual(pair.main(), 0)
            run.assert_not_called()


if __name__ == '__main__':
    unittest.main()
