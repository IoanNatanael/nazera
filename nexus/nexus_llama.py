"""Bounded, tool-free Ornith transport for local advice and fixture qualification."""
import hashlib
import subprocess
import socket
import threading
from pathlib import Path
from urllib.error import URLError
import time
from aml.contracts import strict_json_loads
from aml.models.profiles import ORNITH_BRAIN, resolve_ornith_role
from nexus_ollama import LOCAL_INFERENCE_LOCK, _post_json

LLAMA_URL = 'http://127.0.0.1:8080'
ORNITH_MODEL = ORNITH_BRAIN.model
MAX_OUTPUT_TOKENS = ORNITH_BRAIN.max_output_tokens


class LocalInferenceBusy(RuntimeError):
    """The process-local inference lock is held by another thread."""


def operational_advice(model, messages, schema):
    """One bounded Brain call; no tools or fallback."""
    return _request_json(model, messages, schema, role='brain')


def _request_json(model, messages, schema, *, role, evidence=None):
    """Shared internal transport; limits are resolved from a frozen role."""
    profile = resolve_ornith_role(role)
    max_tokens = profile.max_output_tokens
    timeout = profile.request_timeout_s
    max_chars = profile.max_output_chars
    if model != profile.model:
        raise ValueError('Model llama.cpp neaprobat pentru acest profil.')
    if (not isinstance(messages, list) or not messages or
            not all(isinstance(m, dict) and set(m) == {'role', 'content'}
                    and m['role'] in ('system', 'user', 'assistant')
                    and isinstance(m['content'], str) for m in messages)):
        raise ValueError('Mesaje text invalide.')
    if sum(len(m['content'].encode('utf-8')) for m in messages) > profile.max_input_bytes:
        raise ValueError('Context prea mare pentru profilul local de diagnostic.')
    if not isinstance(schema, dict) or schema.get('type') != 'object':
        raise ValueError('Schema de diagnostic invalidă.')
    if not LOCAL_INFERENCE_LOCK.acquire(blocking=False):
        raise LocalInferenceBusy('Inferența locală este ocupată; monitorizarea continuă.')
    try:
        payload = {'model': model, 'messages': messages, 'stream': False,
                   'temperature': 0, 'seed': 42, 'max_tokens': max_tokens,
                   'cache_prompt': False,
                   'response_format': {'type': 'json_object', 'schema': schema}}
        started = time.monotonic()
        result = _post_json('/v1/chat/completions', payload, base_url=LLAMA_URL, timeout=timeout)
        elapsed = time.monotonic() - started
        if not isinstance(result, dict) or result.get('model') != model:
            raise RuntimeError('Identitatea raportată a modelului llama.cpp nu corespunde.')
        choices = result.get('choices')
        if (isinstance(choices, list) and len(choices) == 1 and isinstance(choices[0], dict)
                and choices[0].get('finish_reason') == 'length'):
            # No partial JSON, reasoning text or raw provider output in diagnostics.
            raise RuntimeError(f'Răspuns llama.cpp trunchiat (finish_reason=length, max_tokens={max_tokens}).')
        if (not isinstance(choices, list) or len(choices) != 1
                or not isinstance(choices[0], dict) or choices[0].get('finish_reason') != 'stop'):
            raise RuntimeError('Răspuns llama.cpp incomplet sau neașteptat.')
        message = choices[0].get('message')
        if not isinstance(message, dict) or message.get('tool_calls') or message.get('function_call'):
            raise RuntimeError('Răspunsul local nu respectă contractul fără instrumente.')
        text = message.get('content')
        if not isinstance(text, str) or not text.strip() or len(text) > max_chars:
            raise RuntimeError('Conținut llama.cpp invalid.')
        obj = strict_json_loads(text)
        if not isinstance(obj, dict):
            raise ValueError('Răspunsul AML trebuie să fie un obiect JSON.')
        usage = result.get('usage')
        reported = usage.get('completion_tokens') if isinstance(usage, dict) else None
        if type(reported) is int and reported > max_tokens:
            raise RuntimeError('Serverul a raportat depășirea bugetului de generare.')
        if evidence is not None:
            evidence.update(role=profile.role, profile_version=profile.version,
                            profile_hash=profile.profile_hash,
                            model_reported=result['model'], finish_reason='stop',
                            requested_max_tokens=max_tokens, request_timeout_s=timeout,
                            elapsed_s=round(elapsed, 6),
                            completion_tokens_reported=(reported if type(reported) is int and reported >= 0 else None),
                            output_sha256=hashlib.sha256(text.encode('utf-8')).hexdigest())
        return text  # Role-specific validation remains with the caller.
    finally:
        LOCAL_INFERENCE_LOCK.release()

_SERVER_LOCK = threading.Lock()
_server = None
_next_start = 0.0


def ensure_q4_server():
    """Start the fixed local Q4-128 profile only when the port refuses connections."""
    global _server, _next_start
    from nexus_ornith_status import diagnose_runtime, _get_status
    with _SERVER_LOCK:
        try:
            _get_status('/health')
        except URLError as exc:
            if not isinstance(exc.reason, (ConnectionRefusedError, TimeoutError)):
                return False
            try:
                with socket.socket() as check:
                    check.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
                    check.bind(('127.0.0.1', 8080))
            except OSError:
                return False
            if _server is not None and _server.poll() is None:
                return False
            if time.monotonic() < _next_start:
                return False
            _next_start = time.monotonic() + 60
            folder = Path.home() / 'llama.cpp'
            binary = folder / 'llama-server.exe'
            model = Path.home() / '.ollama/models/blobs/sha256-af63361d2ac3ba2cb454f440842e345b926a50fe89cbdbe6a55160f32fc28e93'
            if not binary.is_file() or not model.is_file():
                return False
            args = [str(binary), '-m', str(model), '--alias', ORNITH_MODEL,
                    '--ctx-size', '16384', '--gpu-layers', 'auto', '--fit', 'on',
                    '--fit-target', '128', '--cache-type-k', 'q4_0', '--cache-type-v', 'q4_0',
                    '--parallel', '1', '--flash-attn', 'on', '--host', '127.0.0.1', '--port', '8080']
            _server = subprocess.Popen(args, cwd=folder, stdin=subprocess.DEVNULL,
                                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                       creationflags=subprocess.CREATE_NO_WINDOW)
        except (OSError, ValueError):
            return False
        for _ in range(60):
            status = diagnose_runtime()
            if status['status'] == 'SERVER_REPORTED_READY':
                return True
            if _server is None or _server.poll() is not None or status['health_http_status'] == 200:
                return False
            time.sleep(0.5)
        return False

def primary_ready():
    from nexus_ornith_status import diagnose_runtime
    return diagnose_runtime()['status'] == 'SERVER_REPORTED_READY'


def local_completion(payload, timeout):
    """Adapt local text requests to llama.cpp while preserving the caller's result shape."""
    options = payload.get('options', {})
    budget = min(4096, max(1, int(options.get('num_predict', 2048))))
    body = dict(model=ORNITH_MODEL, messages=payload['messages'], stream=False,
                temperature=options.get('temperature', 0), max_tokens=budget,
                chat_template_kwargs={'enable_thinking': False})
    schema = payload.get('format')
    if schema:
        body['response_format'] = {'type': 'json_object'}
        if isinstance(schema, dict):
            body['response_format']['schema'] = schema
    response = _post_json('/v1/chat/completions', body, base_url=LLAMA_URL, timeout=timeout)
    choices = response.get('choices') or []
    if response.get('model') != ORNITH_MODEL or len(choices) != 1 or choices[0].get('finish_reason') != 'stop':
        raise ValueError('Răspuns Ornith incomplet sau model neașteptat.')
    message = choices[0]['message']
    if message.get('tool_calls') or message.get('function_call') or not isinstance(message.get('content'), str):
        raise ValueError('Răspuns Ornith nevalid.')
    usage = response.get('usage') or {}
    return dict(model=ORNITH_MODEL, message=message, done=True, done_reason='stop',
                prompt_eval_count=usage.get('prompt_tokens', 0), eval_count=usage.get('completion_tokens', 0))
