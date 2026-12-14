"""Explicit read-only status checks of the local Ornith and Gemma servers."""
import argparse
import json
from http.client import HTTPException
from urllib.error import HTTPError
from urllib.request import Request

from aml.contracts import strict_json_loads
from nexus_llama import LLAMA_URL, ORNITH_MODEL
from nexus_ollama import _local_opener

GEMMA_CPU_URL = "http://127.0.0.1:8081"
GEMMA_CPU_MODEL = "gemma4:e4b"

_TIMEOUT = 2.0
_MAX_BYTES = 65536


def _get_status(path, *, base_url=None):
    """Fixed local diagnostic paths; no redirects, proxy, retry or inference."""
    req = Request((LLAMA_URL if base_url is None else base_url) + path, method='GET')
    try:
        with _local_opener().open(req, timeout=_TIMEOUT) as response:
            status = response.status
            if status != 200:
                return status, None
            data = response.read(_MAX_BYTES + 1)
            if len(data) > _MAX_BYTES:
                raise ValueError('Oversized diagnostic response')
            return status, strict_json_loads(data.decode('utf-8'))
    except HTTPError as exc:
        try:
            return exc.code, None
        finally:
            exc.close()


def _diagnose(get_status, alias):
    result = {'status': 'UNKNOWN', 'reason': None, 'model_reference': alias,
              'health_http_status': None, 'models_http_status': None,
              'model_alias_listed': None, 'slot_available': None,
              'model_identity_verified': False, 'inference_performed': False}
    try:
        code, health = get_status('/health')
        result['health_http_status'] = code
        if code != 200:
            result.update(status='NOT_READY' if code == 503 else 'UNKNOWN', reason='HEALTH_HTTP_STATUS')
            return result
        if not isinstance(health, dict) or health.get('status') != 'ok':
            result.update(reason='HEALTH_NOT_CONFIRMED')
            return result
        code, models = get_status('/v1/models')
        result['models_http_status'] = code
        if code != 200:
            result.update(reason='MODELS_HTTP_STATUS')
            return result
        entries = models.get('data') if isinstance(models, dict) else None
        if not isinstance(entries, list) or not all(isinstance(e, dict) and isinstance(e.get('id'), str) for e in entries):
            result.update(reason='INVALID_MODEL_LIST')
            return result
        count = sum(e['id'] == alias for e in entries)
        result['model_alias_listed'] = count > 0
        if count == 1:
            result.update(status='SERVER_REPORTED_READY', reason='ALIAS_LISTED')
        elif count == 0:
            result.update(status='NOT_READY', reason='ALIAS_NOT_LISTED')
        else:
            result.update(reason='AMBIGUOUS_MODEL_ALIAS')
    except (OSError, ValueError, RecursionError, HTTPException):
        result.update(reason='DIAGNOSTIC_REQUEST_FAILED')
    return result


def diagnose_runtime():
    return _diagnose(_get_status, ORNITH_MODEL)


def diagnose_gemma_cpu():
    """Check only the candidate endpoint; never select it for execution."""
    result = _diagnose(lambda path: _get_status(path, base_url=GEMMA_CPU_URL), GEMMA_CPU_MODEL)
    result.update(candidate_only=True, cpu_placement_verified=False,
                  fallback_activated=False, production_ready=False)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--check', action='store_true', help='Query Ornith status once')
    mode.add_argument('--check-gemma', action='store_true', help='Query the Gemma CPU candidate status once')
    args = parser.parse_args()
    if not (args.check or args.check_gemma):
        parser.print_help()
        return 0
    result = diagnose_gemma_cpu() if args.check_gemma else diagnose_runtime()
    print(json.dumps(result, indent=2, allow_nan=False))
    return 0 if result['status'] == 'SERVER_REPORTED_READY' else 1


if __name__ == '__main__':
    raise SystemExit(main())
