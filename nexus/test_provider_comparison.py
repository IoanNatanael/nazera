import json
import tempfile
import unittest
from pathlib import Path
from aml.provider_comparison import compare, evaluate, evaluate_file, MAX_BYTES
from test_gemini_fixture import answer, body


def chat(content=None, *, finish='stop', role='assistant', extra=None, usage=None):
    message = {'role': role, 'content': json.dumps(answer()) if content is None else content}
    message.update(extra or {})
    return json.dumps({'choices': [{'finish_reason': finish, 'message': message}], 'usage': usage}).encode()


class ProviderComparisonTests(unittest.TestCase):
    def test_chat_formats_same_static_grade(self):
        for p in ('nvidia', 'groq', 'openrouter'):
            r = evaluate(p, chat())
            self.assertEqual(r['status'], 'CODING_FIXTURE_STATIC_PASS')
            self.assertEqual(r['static_grade']['score'], 5)
            for k in ('provider_verified','runtime_tested','billing_verified','executor_qualified','operational_routing'):
                self.assertFalse(r[k])

    def test_gemini_reuses_evaluator(self):
        self.assertEqual(evaluate('gemini', body())['static_grade']['score'], 5)

    def test_raw_fixture_formats(self):
        for p in ('codex', 'opencode', 'ollama'):
            self.assertEqual(evaluate(p, json.dumps(answer()).encode())['status'], 'FIXTURE_STATIC_PASS')

    def test_incomplete(self):
        self.assertEqual(evaluate('groq', chat(finish='length'))['status'], 'CODING_RESPONSE_INCOMPLETE')

    def test_refusal_and_tool_calls(self):
        for extra in ({'tool_calls':[{}]}, {'function_call':{}}, {'refusal':'no'}, {'audio':{}}, {'tool_calls':False}):
            self.assertEqual(evaluate('nvidia', chat(extra=extra))['status'], 'CODING_RESPONSE_INVALID')

    def test_reasoning_discarded(self):
        r = evaluate('nvidia', chat(extra={'reasoning_content':'SECRET_MARKER'}))
        self.assertNotIn('SECRET_MARKER', str(r))
        self.assertEqual(r['status'], 'CODING_FIXTURE_STATIC_PASS')

    def test_usage_numeric_only(self):
        r = evaluate('openrouter', chat(usage={'prompt_tokens':2,'completion_tokens':True,'total_tokens':'private'}))
        self.assertEqual(r['reported_usage'], {'prompt_tokens':2})

    def test_invalid_shapes(self):
        for raw in (b'[]', b'\xff', b'{"choices":[],"choices":[]}', b'{"choices":null}', chat(role='user'), chat(content=[{}])):
            self.assertEqual(evaluate('groq', raw)['status'], 'CODING_RESPONSE_INVALID')

    def test_wrong_code_never_executes(self):
        a = answer(); a['proposed_source'] = 'raise RuntimeError("never executed")'
        self.assertEqual(evaluate('nvidia', chat(content=json.dumps(a)))['status'], 'CODING_FIXTURE_STATIC_FAIL')

    def test_bounded_input(self):
        self.assertEqual(evaluate('gemini', b'x'*(MAX_BYTES+1))['status'], 'INPUT_INVALID')
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'oversize.json';p.write_bytes(b'x'*(MAX_BYTES+1))
            self.assertEqual(evaluate_file('groq', p)['status'], 'INPUT_INVALID')
            self.assertEqual(evaluate_file('groq', Path(d)/'missing')['status'], 'INPUT_INVALID')

    def test_compare_does_not_promote(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'response.json';p.write_bytes(chat())
            r=compare([('nvidia',p),('groq',p)])
            self.assertEqual(r['static_pass_count'],2)
            self.assertEqual(r['operationally_qualified_count'],0)
            self.assertFalse(r['automatic_selection'])
            self.assertEqual(r['results'][0]['input_sha256'],r['results'][1]['input_sha256'])

    def test_bad_labels_or_duplicates(self):
        with self.assertRaises(ValueError): evaluate('unknown', chat())
        with self.assertRaises(ValueError): compare([('groq',Path('x')),('groq',Path('y'))])
        with self.assertRaises(ValueError): compare([])

if __name__ == '__main__': unittest.main()
