"""One explicit, tool-free qualification of the two Ornith role contracts."""
import argparse
import json
from aml.operational import analyze, evidence_snapshot
from aml.executor_fixture import grade
import nexus_llama as llama
from nexus_ornith_fixture import fixture_messages, fixture_schema, OUTPUT_TOKENS, REQUEST_TIMEOUT


def qualify_pair():
    """Fixed synthetic inputs only; no registry, execution, retry or fallback."""
    result = {'status': 'UNQUALIFIED', 'runtime': 'llama.cpp', 'model_requested': llama.ORNITH_MODEL,
              'brain': {'status': 'NOT_RUN'}, 'agent': {'status': 'NOT_RUN'},
              'production_ready': False, 'execution_performed': False}
    brain = result['brain']
    receipt = {}

    def infer(model, messages, schema):
        return llama._request_json(model, messages, schema, max_tokens=llama.MAX_OUTPUT_TOKENS,
                                  timeout=120, max_chars=8000, evidence=receipt)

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
        raw = llama._request_json(llama.ORNITH_MODEL, fixture_messages(), fixture_schema(),
                                  max_tokens=OUTPUT_TOKENS, timeout=REQUEST_TIMEOUT,
                                  max_chars=16000, evidence=receipt)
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
    args = parser.parse_args()
    if not args.run:
        parser.print_help()
        return 0
    result = qualify_pair()
    print(json.dumps(result, indent=2))
    return 0 if result['status'] == 'PAIR_FIXTURE_PASS' else 1


if __name__ == '__main__':
    raise SystemExit(main())
