"""One explicit, tool-free qualification of the two Ornith role contracts."""
import argparse
import hashlib
import json
import time
from urllib.error import HTTPError, URLError
from aml.contracts import strict_json_loads
from aml.operational import analyze, evidence_snapshot
from aml.executor_fixture import grade
from aml.models.profiles import resolve_ornith_role
import nexus_llama as llama
from nexus_ollama import LOCAL_INFERENCE_LOCK, OLLAMA_URL, _post_json
from nexus_ornith_fixture import fixture_messages, fixture_schema


def _request_ollama(model, messages, schema, *, role, evidence=None):
    profile = resolve_ornith_role(role)
    max_tokens = profile.max_output_tokens
    timeout = profile.request_timeout_s
    max_chars = profile.max_output_chars
    if model != profile.model:
        raise ValueError('Model Ollama neaprobat pentru acest profil.')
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
        raise llama.LocalInferenceBusy('Inferența locală este ocupată; monitorizarea continuă.')
    try:
        payload = {
            'model': model,
            'messages': messages,
            'stream': False,
            'think': False,
            'format': schema,
            # Leave room for the qualification prompt as well as the reply.
            'options': {'temperature': 0, 'num_ctx': 8192 if role == 'brain' else 4096,
                        'num_predict': max_tokens},
        }
        started = time.monotonic()
        result = _post_json('/api/chat', payload, base_url=OLLAMA_URL, timeout=timeout)
        elapsed = time.monotonic() - started
        if (not isinstance(result, dict) or result.get('model') != model
                or not result.get('done') or result.get('done_reason') != 'stop'):
            raise RuntimeError('Răspuns Ollama incomplet sau model neașteptat.')
        message = result.get('message')
        if not isinstance(message, dict) or message.get('tool_calls') or message.get('function_call'):
            raise RuntimeError('Răspunsul local nu respectă contractul fără instrumente.')
        text = message.get('content')
        if not isinstance(text, str) or not text.strip() or len(text) > max_chars:
            raise RuntimeError('Conținut Ollama invalid.')
        obj = strict_json_loads(text)
        if not isinstance(obj, dict):
            raise ValueError('Răspunsul AML trebuie să fie un obiect JSON.')
        reported = result.get('eval_count')
        if type(reported) is int and reported > max_tokens:
            raise RuntimeError('Serverul a raportat depășirea bugetului de generare.')
        if evidence is not None:
            evidence.update(
                role=profile.role,
                profile_version=profile.version,
                profile_hash=profile.profile_hash,
                model_reported=result['model'],
                finish_reason='stop',
                requested_max_tokens=max_tokens,
                request_timeout_s=timeout,
                elapsed_s=round(elapsed, 6),
                completion_tokens_reported=(reported if type(reported) is int and reported >= 0 else None),
                output_sha256=hashlib.sha256(text.encode('utf-8')).hexdigest(),
            )
        return text
    finally:
        LOCAL_INFERENCE_LOCK.release()


def _request_pair(model, messages, schema, *, role, evidence, backend, runtime_box):
    if backend == 'ollama':
        runtime_box['runtime'] = 'ollama'
        return _request_ollama(model, messages, schema, role=role, evidence=evidence)
    try:
        return llama._request_json(model, messages, schema, role=role, evidence=evidence)
    except URLError as exc:
        if backend != 'auto' or isinstance(exc, HTTPError):
            raise
        evidence.clear()
        runtime_box['runtime'] = 'ollama'
        return _request_ollama(model, messages, schema, role=role, evidence=evidence)


def qualify_pair(*, backend='auto'):
    """Fixed synthetic inputs only; no registry, execution, retry or fallback."""
    if backend not in ('auto', 'llama.cpp', 'ollama'):
        raise ValueError('Backend necunoscut pentru calificarea Ornith.')
    result = {'status': 'UNQUALIFIED', 'runtime': 'ollama' if backend == 'ollama' else 'llama.cpp',
              'model_requested': llama.ORNITH_MODEL,
              'brain': {'status': 'NOT_RUN'}, 'agent': {'status': 'NOT_RUN'},
              'production_ready': False, 'execution_performed': False}
    brain = result['brain']
    receipt = {}

    def infer(model, messages, schema):
        return _request_pair(model, messages, schema, role='brain', evidence=receipt,
                             backend=backend, runtime_box=result)

    try:
        recommendation = analyze(evidence_snapshot({}),
                                 'Nu există misiuni observate. Recomandă monitorizarea sau așteptarea, fără acțiuni.',
                                 llama.ORNITH_MODEL, infer, history=())
        brain.update(status='PASS' if recommendation['choice'] in ('OBSERVE', 'WAIT') else 'FAIL',
                     choice=recommendation['choice'], transport=receipt)
    except (ValueError, RuntimeError, OSError) as exc:
        brain.update(status='ERROR', error_type=type(exc).__name__, transport=receipt)
    if brain['status'] != 'PASS':
        return result
    agent = result['agent']
    receipt = {}
    try:
        raw = _request_pair(llama.ORNITH_MODEL, fixture_messages(), fixture_schema(),
                            role='agent_fixture', evidence=receipt, backend=backend, runtime_box=result)
        checked = grade(raw.encode('utf-8'))
        agent.update(status='PASS' if checked['status'] == 'FIXTURE_STATIC_PASS' else 'FAIL',
                     qualification=checked, transport=receipt)
    except (ValueError, RuntimeError, OSError) as exc:
        agent.update(status='ERROR', error_type=type(exc).__name__, transport=receipt)
    if agent['status'] == 'PASS':
        result['status'] = 'PAIR_FIXTURE_PASS'
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run', action='store_true', help='Explicitly request at most two local inferences')
    parser.add_argument('--backend', choices=('auto', 'llama.cpp', 'ollama'), default='auto',
                        help='Selectează backendul local (auto folosește Ollama dacă llama.cpp este oprit)')
    args = parser.parse_args()
    if not args.run:
        parser.print_help()
        return 0
    result = qualify_pair(backend=args.backend)
    print(json.dumps(result, indent=2))
    return 0 if result['status'] == 'PAIR_FIXTURE_PASS' else 1


if __name__ == '__main__':
    raise SystemExit(main())
