"""Fixed synthetic coding probe; results are graded as data, never executed."""
from __future__ import annotations

import json
from aml.executor_fixture import BASELINE, BASELINE_SHA256, FIXTURE_ID, grade

# No runtime workspace, prompt file, operator message or secret is incorporated.
FIXTURE_PROMPT = (
    'Synthetic Python arithmetic exercise. Do not execute code or use tools. '
    'Return exactly one JSON object, without Markdown.\n'
    f'fixture_id: {FIXTURE_ID}\nbaseline_sha256: {BASELINE_SHA256}\n'
    'Original source:\n' + BASELINE.decode('utf-8') + '\n'
    'Keys: fixture_id, baseline_sha256, observed, proposed_source, cases.\n'
    'observed: original total outputs for [2,3], [], [-4,1], in order.\n'
    'proposed_source: replacement Python text with only two simple functions: '
    'correct total(values) to sum(values); implement mean_or_zero(values) '
    'as arithmetic mean or zero for an empty list. Use sum and len, simple '
    'return or if/return. No imports, decorators or other effects.\n'
    'cases: six objects with function, values, expected: both functions for '
    'each of [2,3], [], [-4,1]. Return the supplied fixture ID and hash.'
)


def _unique(pairs):
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise ValueError('duplicate key')
        obj[key] = value
    return obj


def _constant(_):
    raise ValueError('nonfinite value')


def evaluate_response(raw: bytes) -> dict:
    """Accept only complete text responses; no raw provider text in output."""
    result = {'status': 'CODING_RESPONSE_INVALID', 'fixture_id': FIXTURE_ID,
              'static_grade': None, 'reported_usage': None}
    if type(raw) is not bytes or len(raw) > 65536:
        return result
    try:
        obj = json.loads(raw.decode('utf-8'), object_pairs_hook=_unique,
                         parse_constant=_constant)
        candidates = obj['candidates']
        if not isinstance(candidates, list) or len(candidates) != 1:
            return result
        candidate = candidates[0]
        if candidate.get('finishReason') != 'STOP':
            result['status'] = 'CODING_RESPONSE_INCOMPLETE'
            return result
        parts = candidate['content']['parts']
        if not isinstance(parts, list) or not parts:
            return result
        # Accept text and known thought metadata only; no tool calls, executable code,
        # binary attachments or unknown content types. Thought text is discarded.
        text_parts = []
        for p in parts:
            if not isinstance(p, dict) or set(p) - {'text','thought','thoughtSignature'}:
                return result
            if 'thought' in p and type(p['thought']) is not bool:
                return result
            if 'text' in p and not isinstance(p['text'], str):
                return result
            if not p.get('thought'):
                if 'text' not in p:
                    return result
                text_parts.append(p['text'])
        if not text_parts:
            return result
        evaluated = grade(''.join(text_parts).encode('utf-8'))
        result['static_grade'] = evaluated
        result['status'] = ('CODING_FIXTURE_STATIC_PASS' if evaluated['status'] == 'FIXTURE_STATIC_PASS'
                            else 'CODING_FIXTURE_STATIC_FAIL')
        usage = obj.get('usageMetadata')
        if isinstance(usage, dict):
            counts = {k: usage[k] for k in ('promptTokenCount','candidatesTokenCount',
                       'thoughtsTokenCount','totalTokenCount')
                      if type(usage.get(k)) is int and 0 <= usage[k] <= 10**9}
            result['reported_usage'] = counts or None
        return result
    except (ValueError, KeyError, TypeError, IndexError, AttributeError, RecursionError, UnicodeError):
        return result
