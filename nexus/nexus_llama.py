"""Bounded, tool-free Ornith transport for local advice and fixture qualification."""
import json
from nexus_ollama import LOCAL_INFERENCE_LOCK, _post_json

LLAMA_URL = 'http://127.0.0.1:8080'
ORNITH_MODEL = 'ornith:9b'
MAX_OUTPUT_TOKENS = 768


def _unique_object(pairs):
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise ValueError('Duplicate JSON key')
        obj[key] = value
    return obj


def operational_advice(model, messages, schema):
    """One bounded Brain call; no tools or fallback."""
    return _request_json(model, messages, schema, max_tokens=MAX_OUTPUT_TOKENS,
                         timeout=120, max_chars=8000)


def _request_json(model, messages, schema, *, max_tokens, timeout, max_chars):
    """Shared internal transport; caller fixes the role's budget and schema."""
    if model != ORNITH_MODEL:
        raise ValueError('Model llama.cpp neaprobat pentru acest profil.')
    if (not isinstance(messages, list) or not messages or
            not all(isinstance(m, dict) and set(m) == {'role', 'content'}
                    and m['role'] in ('system', 'user', 'assistant')
                    and isinstance(m['content'], str) for m in messages)):
        raise ValueError('Mesaje text invalide.')
    if sum(len(m['content'].encode('utf-8')) for m in messages) > 40000:
        raise ValueError('Context prea mare pentru profilul local de diagnostic.')
    if not isinstance(schema, dict) or schema.get('type') != 'object':
        raise ValueError('Schema de diagnostic invalidă.')
    if not LOCAL_INFERENCE_LOCK.acquire(blocking=False):
        raise RuntimeError('Inferența locală este ocupată; monitorizarea continuă.')
    try:
        payload = {'model': model, 'messages': messages, 'stream': False,
                   'temperature': 0, 'seed': 42, 'max_tokens': max_tokens,
                   'cache_prompt': False,
                   'response_format': {'type': 'json_object', 'schema': schema}}
        result = _post_json('/v1/chat/completions', payload, base_url=LLAMA_URL, timeout=timeout)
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
        obj = json.loads(text, object_pairs_hook=_unique_object)
        if not isinstance(obj, dict):
            raise ValueError('Răspunsul AML trebuie să fie un obiect JSON.')
        return text  # Role-specific validation remains with the caller.
    finally:
        LOCAL_INFERENCE_LOCK.release()
