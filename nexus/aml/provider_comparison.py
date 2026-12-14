"""Offline comparison of manually supplied responses to the fixed NX-E2 fixture.

Provider labels and usage are self-reported, not authenticated. No requests,
agent launches, workspace access, source execution or routing decisions.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

from aml.executor_fixture import FIXTURE_ID, grade
from aml.gemini_fixture import evaluate_response

MAX_BYTES = 65536
FORMATS = {
    'gemini': 'gemini-json',
    'nvidia': 'chat-completions-json',
    'groq': 'chat-completions-json',
    'openrouter': 'chat-completions-json',
    'ollama': 'fixture-json',
    'opencode': 'fixture-json',
    'codex': 'fixture-json',
}


def _unique(pairs):
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise ValueError('duplicate key')
        obj[key] = value
    return obj


def _nonfinite(_):
    raise ValueError('nonfinite number')


def _chat_grade(raw):
    result = {'status': 'CODING_RESPONSE_INVALID', 'static_grade': None,
              'reported_usage': None}
    try:
        obj = json.loads(raw.decode('utf-8'), object_pairs_hook=_unique,
                         parse_constant=_nonfinite)
        if not isinstance(obj, dict) or obj.get('error') is not None:
            return result
        choices = obj['choices']
        if not isinstance(choices, list) or len(choices) != 1:
            return result
        choice = choices[0]
        if choice.get('finish_reason') != 'stop':
            result['status'] = 'CODING_RESPONSE_INCOMPLETE'
            return result
        message = choice['message']
        if not isinstance(message, dict) or message.get('role') != 'assistant':
            return result
        # Reject tool-bearing, refusal or mixed-content responses; discard reasoning.
        if set(message) - {'role', 'content', 'reasoning', 'reasoning_content',
                           'refusal', 'tool_calls', 'function_call'}:
            return result
        if message.get('tool_calls') not in (None, []) or message.get('function_call') is not None or message.get('refusal') is not None:
            return result
        content = message.get('content')
        if not isinstance(content, str):
            return result
        evaluated = grade(content.encode('utf-8'))
        result['static_grade'] = evaluated
        result['status'] = ('CODING_FIXTURE_STATIC_PASS' if evaluated['status'] == 'FIXTURE_STATIC_PASS'
                            else 'CODING_FIXTURE_STATIC_FAIL')
        usage = obj.get('usage')
        if isinstance(usage, dict):
            counts = {k: usage[k] for k in ('prompt_tokens', 'completion_tokens', 'total_tokens')
                      if type(usage.get(k)) is int and 0 <= usage[k] <= 10**9}
            result['reported_usage'] = counts or None
        return result
    except (ValueError, KeyError, TypeError, IndexError, AttributeError, RecursionError, UnicodeError):
        return result


def evaluate(provider: str, raw: bytes) -> dict:
    if provider not in FORMATS:
        raise ValueError('unsupported provider label')
    result = {'provider_label': provider, 'format': FORMATS[provider],
              'fixture_id': FIXTURE_ID, 'status': 'INPUT_INVALID',
              'static_grade': None, 'reported_usage': None,
              'input_sha256': None, 'provider_verified': False,
              'runtime_tested': False, 'billing_verified': False,
              'executor_qualified': False, 'operational_routing': False}
    if type(raw) is not bytes or len(raw) > MAX_BYTES:
        return result
    result['input_sha256'] = hashlib.sha256(raw).hexdigest()
    if provider == 'gemini':
        evaluated = evaluate_response(raw)
    elif FORMATS[provider] == 'chat-completions-json':
        evaluated = _chat_grade(raw)
    else:
        scored = grade(raw)
        evaluated = {'status': scored['status'], 'static_grade': scored, 'reported_usage': None}
    result.update({k: evaluated[k] for k in ('status', 'static_grade', 'reported_usage')})
    return result


def evaluate_file(provider: str, path: Path) -> dict:
    """Explicit file only; bounded read, no search or persistence."""
    p = Path(path)
    try:
        if not p.is_symlink() and p.is_file():
            with p.open('rb') as f:
                return evaluate(provider, f.read(MAX_BYTES + 1))
    except OSError:
        pass
    return evaluate(provider, None)


def compare(submissions):
    """No automatic ranking or operational recommendation from a single fixture."""
    rows = []
    seen = set()
    for provider, path in submissions:
        if provider in seen:
            raise ValueError('duplicate provider label')
        seen.add(provider)
        rows.append(evaluate_file(provider, path))
    if not rows:
        raise ValueError('no submissions')
    return {'fixture_id': FIXTURE_ID, 'scope': 'manual_offline_static_only',
            'results': rows, 'static_pass_count': sum(
                r['status'] in {'FIXTURE_STATIC_PASS','CODING_FIXTURE_STATIC_PASS'} for r in rows),
            'operationally_qualified_count': 0, 'automatic_selection': False}
