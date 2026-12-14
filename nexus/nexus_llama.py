"""Bounded, tool-free Ornith transport for local advice and fixture qualification."""
import hashlib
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
