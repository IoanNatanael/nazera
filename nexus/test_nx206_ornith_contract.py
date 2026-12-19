"""NX-206 F03: Ornith backend selection (Ollama fallback) and explicit done status contract."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from urllib.error import HTTPError, URLError

from nexus_local_agent import run_ollama_local_agent
import nexus_ornith_qualification as pair
from test_executor_fixture import submission
from test_local_agent_mission import MissionOllama


BRAIN_REPLY = {'choice': 'WAIT', 'target': '', 'summary': 'Monitorizare fără acțiuni.'}


def ollama_ok(obj, tokens=20):
    return {
        'model': pair.llama.ORNITH_MODEL,
        'done': True,
        'done_reason': 'stop',
        'message': {'content': json.dumps(obj)},
        'eval_count': tokens,
    }


class OrnithContractTests(unittest.TestCase):
    def test_qualify_pair_falls_back_to_ollama_on_unreachable_llama(self):
        with patch.object(pair.llama, '_request_json', side_effect=URLError(ConnectionRefusedError('refused'))), patch.object(
            pair, '_post_json', side_effect=[ollama_ok(BRAIN_REPLY), ollama_ok(submission(), 180)]
        ) as ollama_post:
            res = pair.qualify_pair()
        self.assertEqual(res['status'], 'PAIR_FIXTURE_PASS')
        self.assertEqual(res['runtime'], 'ollama')
        self.assertEqual(ollama_post.call_count, 2)
        for call, context, limit in zip(ollama_post.call_args_list, (8192, 4096), (4096, 2048)):
            options = call.args[1]['options']
            self.assertEqual((options['num_ctx'], options['num_predict']), (context, limit))
        self.assertEqual(res['brain']['transport']['completion_tokens_reported'], 20)
        self.assertEqual(res['agent']['transport']['completion_tokens_reported'], 180)

    def test_qualify_pair_never_falls_back_on_http_error(self):
        http_err = HTTPError('http://127.0.0.1:8080/v1/chat/completions', 503, 'Busy', {}, None)
        self.addCleanup(http_err.close)
        with patch.object(pair.llama, '_request_json', side_effect=http_err), patch.object(
            pair, '_post_json'
        ) as ollama_post:
            res = pair.qualify_pair()
        self.assertEqual(res['status'], 'UNQUALIFIED')
        self.assertEqual(res['brain']['status'], 'ERROR')
        ollama_post.assert_not_called()

    def test_missing_status_retries_and_never_auto_promotes_invalid_report(self):
        with tempfile.TemporaryDirectory(dir=Path(__file__).resolve().parent) as tmp:
            Path(tmp, 'note.txt').write_text('NX206_VAL\n', encoding='utf-8')
            recovering = MissionOllama([
                {'tool': 'read_file', 'path': 'note.txt', 'start_line': 1, 'end_line': 5},
                {'tool': 'done', 'summary': 'Citit fără status.'},
                {'tool': 'done', 'summary': 'Valoarea este NX206_VAL.', 'status': 'COMPLETED'},
            ])
            ok_res = run_ollama_local_agent(
                'Citește note.txt.',
                workspace=tmp, sandbox='workspace-write',
                mission_execution=True, mission_requirements_prompt='Citește note.txt.',
                max_mission_steps=10, opener=recovering,
            )
            self.assertTrue(ok_res['ok'], ok_res.get('error'))
            self.assertIn('NX206_VAL', ok_res['response'])
            self.assertEqual(len(recovering.requests), 3)

            persistent_invalid = MissionOllama([
                {'tool': 'done', 'summary': 'Lipsește status 1.'},
                {'tool': 'done', 'summary': 'Lipsește status 2.'},
                {'tool': 'done', 'summary': 'Lipsește status 3.'},
            ])
            bad_res = run_ollama_local_agent(
                'Citește note.txt.',
                workspace=tmp, sandbox='workspace-write',
                mission_execution=True, mission_requirements_prompt='Citește note.txt.',
                max_mission_steps=10, opener=persistent_invalid,
            )
            self.assertFalse(bad_res['ok'])
            self.assertEqual(bad_res['state'], 'BLOCKED')
            self.assertEqual(bad_res['error'], 'Raportul misiunii nu conține un status final explicit.')
            self.assertEqual(len(persistent_invalid.requests), 3)


if __name__ == '__main__':
    unittest.main()
