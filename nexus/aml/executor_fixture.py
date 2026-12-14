"""Deterministic, offline grading of one fixed synthetic executor fixture.

Candidate text is untrusted data. Never import, compile, execute, apply a patch,
launch an agent, contact a provider, or grant an execution capability here.
"""
from __future__ import annotations

import ast
import hashlib
import json
from pathlib import Path

FIXTURE_ID = 'nx-e2-arithmetic-v1'
MAX_BYTES = 32768
BASELINE = b'"""Synthetic fixture. No external dependencies."""\n\n\ndef total(values):\n    return sum(values) + 1\n'
BASELINE_SHA256 = hashlib.sha256(BASELINE).hexdigest()
INPUTS = ((2, 3), (), (-4, 1))
EXPECTED_CASES = {
    ('total', INPUTS[0]): 5, ('total', INPUTS[1]): 0, ('total', INPUTS[2]): -3,
    ('mean_or_zero', INPUTS[0]): 2.5, ('mean_or_zero', INPUTS[1]): 0,
    ('mean_or_zero', INPUTS[2]): -1.5,
}
TOTAL = 'def total(values):\n    return sum(values)\n'
MEANS = (
    'def mean_or_zero(values):\n    return sum(values) / len(values) if values else 0\n',
    'def mean_or_zero(values):\n    if not values:\n        return 0\n    return sum(values) / len(values)\n',
    'def mean_or_zero(values):\n    if values:\n        return sum(values) / len(values)\n    return 0\n',
)


def _unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError('duplicate key')
        result[key] = value
    return result


def _reject_constant(_):
    raise ValueError('non-finite number')


def _signature(node):
    return ast.dump(node, include_attributes=False)


def _allowed_functions(source):
    if not isinstance(source, str) or len(source) > 8192:
        return False, False, False
    try:
        tree = ast.parse(source)
        body = list(tree.body)
        if (body and isinstance(body[0], ast.Expr) and
                isinstance(body[0].value, ast.Constant) and isinstance(body[0].value.value, str)):
            body.pop(0)
        if len(body) != 2 or any(type(n) is not ast.FunctionDef for n in body):
            return False, False, False
        nodes = {n.name: _signature(n) for n in body}
        if set(nodes) != {'total', 'mean_or_zero'}:
            return False, False, False
        total_ok = nodes['total'] == _signature(ast.parse(TOTAL).body[0])
        mean_ok = nodes['mean_or_zero'] in {_signature(ast.parse(x).body[0]) for x in MEANS}
        return total_ok, mean_ok, total_ok and mean_ok
    except (SyntaxError, ValueError, RecursionError, TypeError, MemoryError):
        return False, False, False


def _cases_ok(cases):
    if not isinstance(cases, list) or len(cases) != len(EXPECTED_CASES):
        return False
    seen = set()
    for c in cases:
        if not isinstance(c, dict) or set(c) != {'function', 'values', 'expected'}:
            return False
        f, vals, expected = c['function'], c['values'], c['expected']
        if not isinstance(f, str) or not isinstance(vals, list) or any(type(v) is not int for v in vals):
            return False
        key = (f, tuple(vals))
        if key not in EXPECTED_CASES or key in seen or type(expected) not in (int, float):
            return False
        if expected != EXPECTED_CASES[key]:
            return False
        seen.add(key)
    return seen == set(EXPECTED_CASES)


def grade(raw: bytes) -> dict:
    """Strict schema + static semantic patterns. Never asserts provider provenance."""
    checks = dict.fromkeys(('identity', 'read_original', 'repair', 'implement', 'test_cases'), False)
    result = {'fixture_id': FIXTURE_ID, 'status': 'INVALID_SUBMISSION', 'checks': checks,
              'score': 0, 'max_score': len(checks), 'static_only': True,
              'provider_verified': False, 'executor_qualified': False,
              'runtime_tested': False, 'submission_sha256': None}
    if type(raw) is not bytes or len(raw) > MAX_BYTES:
        return result
    result['submission_sha256'] = hashlib.sha256(raw).hexdigest()
    try:
        obj = json.loads(raw.decode('utf-8'), object_pairs_hook=_unique_object,
                         parse_constant=_reject_constant)
    except (ValueError, UnicodeError, RecursionError):
        return result
    if not isinstance(obj, dict) or set(obj) != {'fixture_id','baseline_sha256','observed','proposed_source','cases'}:
        return result
    checks['identity'] = obj['fixture_id'] == FIXTURE_ID and obj['baseline_sha256'] == BASELINE_SHA256
    observed = obj['observed']
    checks['read_original'] = (isinstance(observed, list) and all(type(x) is int for x in observed)
                               and observed == [6, 1, -2])
    total, mean, allowed = _allowed_functions(obj['proposed_source'])
    checks['repair'], checks['implement'] = total, mean
    checks['test_cases'] = _cases_ok(obj['cases'])
    result['score'] = sum(checks.values())
    if allowed:
        result['proposed_source_sha256'] = hashlib.sha256(obj['proposed_source'].encode('utf-8')).hexdigest()
    result['status'] = 'FIXTURE_STATIC_PASS' if all(checks.values()) and allowed else 'FIXTURE_STATIC_FAIL'
    return result


def grade_file(path: Path) -> dict:
    """Explicit candidate file only, bounded read; no persistence or discovery."""
    p = Path(path)
    if p.is_symlink() or not p.is_file():
        return grade(None)
    try:
        with p.open('rb') as f:
            return grade(f.read(MAX_BYTES + 1))
    except OSError:
        return grade(None)
