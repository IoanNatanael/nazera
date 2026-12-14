"""One explicitly requested Gemini text probe, fixed public toy fixture only.
No shell, repo access, tools, retry, fallback, or persistent credentials.
"""
from __future__ import annotations
import argparse
import json
import os
import time
from urllib.error import HTTPError, URLError
from urllib.request import Request, HTTPRedirectHandler, build_opener
from aml.provider_qualification import GEMINI_MODELS, candidate_inventory
from aml.gemini_fixture import FIXTURE_PROMPT, evaluate_response
from aml.provider_budget import ProbeBudget, default_budget_path, MAX_BATCH

FIXTURE = ('Given this Python function: def total(xs): return sum(xs). '
           'For inputs [2,3], [], and [-4,1], return only a JSON object '
           'with key results and the three integer outputs in order.')
EXPECTED = [5, 0, -3]
MAX_RESPONSE = 65536


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def _status(name, *, attempted=False, elapsed_ms=None, model=None):
    return {'status': name, 'attempted': attempted, 'elapsed_ms': elapsed_ms,
            'model': model, 'scope': 'FIXED_SYNTHETIC_TEXT_ONLY',
            'executor_qualified': False, 'billing_verified': False}


def _verify(body):
    try:
        obj = json.loads(body)
        candidates = obj['candidates']
        if len(candidates) != 1 or candidates[0].get('finishReason') != 'STOP':
            return False
        parts = candidates[0]['content']['parts']
        if any('functionCall' in p or 'executableCode' in p for p in parts):
            return False
        text = ''.join(p.get('text', '') for p in parts if not p.get('thought'))
        result = json.loads(text)
        values = result['results']
        return (set(result) == {'results'} and isinstance(values, list)
                and all(type(v) is int for v in values) and values == EXPECTED)
    except (ValueError, KeyError, TypeError, IndexError, AttributeError):
        return False


def probe(model, *, confirmed_free_project=False, remaining=None, reserve=None,
          environ=None, opener=None, coding_fixture=False, budget=None):
    """At most one HTTPS request after explicit confirmation and supplied quota."""
    if model not in GEMINI_MODELS:
        return _status('MODEL_NOT_ALLOWED')
    if confirmed_free_project is not True:
        return _status('FREE_PROJECT_CONFIRMATION_REQUIRED', model=model)
    if type(remaining) is not int or type(reserve) is not int or reserve < 0 or remaining <= reserve:
        return _status('QUOTA_UNKNOWN_OR_RESERVED', model=model)
    env = os.environ if environ is None else environ
    key = str(env.get('GEMINI_API_KEY', '')).strip()
    if not key or '\r' in key or '\n' in key:
        return _status('KEY_MISSING_OR_INVALID', model=model)
    if type(coding_fixture) is not bool:
        return _status('INVALID_FIXTURE_SELECTION', model=model)
    payload = {'contents': [{'parts': [{'text': FIXTURE_PROMPT if coding_fixture else FIXTURE}]}],
               'generationConfig': {'maxOutputTokens': 4096 if coding_fixture else 256, 'responseMimeType': 'application/json'}}
    req = Request('https://generativelanguage.googleapis.com/v1beta/models/' + model + ':generateContent',
                  data=json.dumps(payload).encode('utf-8'), method='POST',
                  headers={'x-goog-api-key': key, 'Content-Type': 'application/json'})
    # Reserve durably before any external request. No refund on failure.
    if budget is None:
        return _status('BUDGET_REQUIRED', model=model)
    # Conservative local estimate for these fixed ASCII fixtures only.
    reservation = budget.reserve_attempt(remaining=remaining, reserve=reserve, model=model,
                                         tokens=len(req.data) + payload['generationConfig']['maxOutputTokens'])
    if reservation['status'] != 'ATTEMPT_RESERVED':
        return _status(reservation['status'], model=model)
    start = time.monotonic()
    def done(status):
        result = _status(status, attempted=True, elapsed_ms=round((time.monotonic()-start)*1000), model=model)
        result['local_budget'] = reservation
        if coding_fixture:
            result['scope'] = 'FIXED_SYNTHETIC_CODING_ONLY'
        return result
    try:
        transport = opener if opener is not None else build_opener(NoRedirect()).open
        with transport(req, timeout=30) as resp:
            raw = resp.read(MAX_RESPONSE + 1)
        if len(raw) > MAX_RESPONSE:
            return done('RESPONSE_TOO_LARGE')
        if coding_fixture:
            evaluated = evaluate_response(raw)
            result = done(evaluated['status'])
            result.update(evaluated)
            return result
        return done('TEXT_PROBE_PASS' if _verify(raw) else 'TEXT_PROBE_FAIL')
    except HTTPError as exc:
        return done({400:'REQUEST_REJECTED',401:'AUTH_ERROR',403:'ACCESS_DENIED',404:'MODEL_UNAVAILABLE',429:'QUOTA_OR_RATE_LIMIT'}.get(exc.code,'HTTP_ERROR'))
    except (URLError, OSError, ValueError):
        return done('TRANSPORT_ERROR')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--probe', action='store_true', help='Send one fixed synthetic request to Google')
    mode.add_argument('--budget-init', action='store_true', help='Authorize one local batch after checking free tier and actual quota')
    mode.add_argument('--budget-status', action='store_true', help='Inspect local allowance without a provider request')
    parser.add_argument('--budget-limit', type=int, help=f'Batch size (1–{MAX_BATCH}); expires after one hour')
    parser.add_argument('--coding-fixture', action='store_true', help='Use fixed NX-E2 coding fixture instead of arithmetic probe')
    parser.add_argument('--model', choices=GEMINI_MODELS, default=GEMINI_MODELS[0])
    parser.add_argument('--confirm-free-project', action='store_true', help='Confirm you checked that billing is disabled')
    parser.add_argument('--remaining', type=int, help='Current remaining project calls, checked in AI Studio')
    parser.add_argument('--reserve', type=int, help='Calls to preserve for NAZERA and other usage')
    args = parser.parse_args()
    if args.coding_fixture and not args.probe:
        parser.error('--coding-fixture requires --probe')
    if args.budget_limit is not None and not args.budget_init:
        parser.error('--budget-limit requires --budget-init')
    if not (args.probe or args.budget_init or args.budget_status):
        print(json.dumps(candidate_inventory(), indent=2))
        return 0
    try:
        budget = ProbeBudget(default_budget_path())
    except (OSError, ValueError):
        print(json.dumps(_status('BUDGET_UNAVAILABLE'), indent=2))
        return 1
    if args.budget_status:
        print(json.dumps(budget.status(), indent=2))
        return 0
    if args.budget_init:
        result = budget.authorize(confirmed_free_project=args.confirm_free_project,
                                  remaining=args.remaining, reserve=args.reserve, limit=args.budget_limit)
        print(json.dumps(result, indent=2))
        return 0 if result['status'] == 'BUDGET_AUTHORIZED' else 1
    result = probe(args.model, confirmed_free_project=args.confirm_free_project,
                   remaining=args.remaining, reserve=args.reserve, coding_fixture=args.coding_fixture, budget=budget)
    print(json.dumps(result, indent=2))
    return 0 if result['status'] in {'TEXT_PROBE_PASS', 'CODING_FIXTURE_STATIC_PASS'} else 1


if __name__ == '__main__':
    raise SystemExit(main())
