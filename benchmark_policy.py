"""Benchmark delivery outcomes and resource policy, independent of model ability."""
import re
from collections import Counter

POLICY = 'benchmark-reliability-1'
BASE_OUTPUT = 4096
EXTENDED_OUTPUT = 8192
MAX_ATTEMPTS = 2
# Heuristics only. These names do not prove a model has a particular reasoning API.
SLOW_FAMILIES = re.compile(r'nemotron|reasoning|kimi|glm|deepseek|minimax|thinking', re.I)
DELIVERED = {'scored', 'needs_lab', 'invalid_format'}
RETRYABLE = {'truncated', 'no_final_text', 'timeout', 'connection', 'server_error', 'rate_limited', 'local_quota', 'provider_error'}

def settings(provider, model, input_reserve=0, ceilings=(), output_limit=None):
    if provider == 'codex':
        return {'policy': POLICY, 'fresh_context': True, 'model': 'CLI default',
                'reasoning': 'CLI default', 'retries': 0}
    extended = provider in ('nvidia', 'openrouter') and bool(SLOW_FAMILIES.search(model))
    out = EXTENDED_OUTPUT if extended else BASE_OUTPUT
    if extended and any(type(v) is int and v > 0 and input_reserve + out > v for v in ceilings):
        out = BASE_OUTPUT
    if type(output_limit) is int and output_limit > 0:
        out = min(out, output_limit)
    timeout = 300 if provider == 'ollama' else 240 if extended or provider == 'nvidia' else 180 if provider == 'gemini' else 120
    return {'policy': POLICY, 'temperature': .1, 'max_output_tokens': out,
            'timeout_seconds': timeout, 'fresh_context': True,
            'reasoning': 'provider default', 'retries': 0}

def delivery(answer, usage, error):
    """Classify transport and termination before any intellectual scoring."""
    reason = str((usage or {}).get('finishReason', '')).strip().lower().replace('-', '_')
    message = str(error or '').lower()
    http = re.search(r'\bhttp\s+(\d{3})\b', message)
    if 'cost neașteptat' in message or 'model diferit' in message:
        return 'policy_blocked'
    if http:
        code = int(http.group(1))
        if code == 429:
            return 'rate_limited'
        if code in (401, 403):
            return 'access_denied'
        if code == 404:
            return 'model_unavailable'
        if 500 <= code <= 599:
            return 'server_error'
        return 'provider_error'
    if error:
        if 'timeout' in message or 'timed out' in message or 'timp de răspuns' in message:
            return 'timeout'
        if 'conexiune' in message or 'connection' in message:
            return 'connection'
        if any(x in message for x in ('limită','cotă','cota','quota','buget','pauză','cooldown')):
            return 'local_quota'
        if 'neautorizat' in message or 'free tier' in message or 'configurează' in message:
            return 'access_denied'
        if 'model retras' in message or 'catalogul api' in message:
            return 'model_unavailable'
    if reason in ('length', 'max_tokens', 'max_output_tokens', 'max_completion_tokens',
                  'max_tokens_exceeded', 'token_limit', 'model_length'):
        return 'truncated'
    if reason in ('safety', 'content_filter', 'blocked', 'recitation', 'prohibited_content',
                  'spii', 'refusal', 'blocklist'):
        return 'policy_blocked'
    if not isinstance(answer, str) or not answer.strip():
        if not error or any(x in message for x in ('text absent', 'fără text final', 'no final', 'empty response')):
            return 'no_final_text'
    return 'provider_error' if error else 'delivered'

def outcome(record):
    if record.get('outcome'):
        return record['outcome']
    status = delivery(record.get('answer', ''), record.get('usage', {}), record.get('error'))
    if status != 'delivered':
        return status
    return (record.get('evaluation') or {}).get('state', 'provider_error')

def campaign_state(rows, version, expected):
    """Exact endpoint, suite and settings; no cross-provider or historical credit.
    A delivered answer is never regenerated just because manual/Docker evaluation
    is pending. Rechecks are local. Failed deliveries may be retried on a later
    explicitly authorized campaign, at most MAX_ATTEMPTS per exact configuration.
    """
    attempts = Counter()
    done, halted = set(), set()
    for r in rows:
        key = (r['provider'], r['model'], r['test'])
        if r['suite'] != version or r.get('settings') != expected.get(key[:2]):
            continue
        if r.get('settings', {}).get('source') == 'external/manual':
            continue
        state = outcome(r)
        if state in DELIVERED:
            done.add(key)
        elif state in RETRYABLE:
            # Even a preflight failure is bounded per explicit campaign.
            attempts[key] += 1
        else:
            halted.add(key)
    exhausted = {k for k, n in attempts.items() if n >= MAX_ATTEMPTS}
    return done, (exhausted | halted) - done
