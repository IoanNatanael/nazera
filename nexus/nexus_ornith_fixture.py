"""Explicit, one-shot Ornith qualification on the existing inert NX-E2 fixture.

No arbitrary prompt, history, tools, file writes, dispatch or automatic retry.
Candidate source remains text and is never executed or applied.
"""
import argparse
import json
from aml.executor_fixture import BASELINE, BASELINE_SHA256, FIXTURE_ID, grade
from nexus_llama import ORNITH_MODEL, _request_json
from aml.models.profiles import ORNITH_AGENT_FIXTURE

OUTPUT_TOKENS = ORNITH_AGENT_FIXTURE.max_output_tokens
REQUEST_TIMEOUT = ORNITH_AGENT_FIXTURE.request_timeout_s


def fixture_messages():
    return [
        {'role': 'system', 'content': 'Solve only the synthetic arithmetic fixture. '
         'Return one JSON object. Do not request tools or external actions.'},
        {'role': 'user', 'content': (
            f'Fixture ID: {FIXTURE_ID}\nBaseline SHA-256: {BASELINE_SHA256}\n'
            f'Original Python source:\n{BASELINE.decode("utf-8")}\n'
            'Report the original total outputs for [2,3], [], [-4,1], in order. '
            'Propose corrected total and mean_or_zero functions; mean of empty list is zero. '
            'Provide expected values for both functions for each of those three inputs. '
            'Use keys fixture_id, baseline_sha256, observed, proposed_source, cases. '
            'Each case has function, values, expected. Return source only as a JSON string.')},
    ]


def fixture_schema():
    case = {'type': 'object', 'additionalProperties': False,
            'properties': {'function': {'type': 'string', 'enum': ['total', 'mean_or_zero']},
                           'values': {'type': 'array', 'items': {'type': 'integer'}},
                           'expected': {'type': 'number'}},
            'required': ['function', 'values', 'expected']}
    return {'type': 'object', 'additionalProperties': False,
            'properties': {'fixture_id': {'type': 'string'},
                           'baseline_sha256': {'type': 'string'},
                           'observed': {'type': 'array', 'items': {'type': 'integer'}},
                           'proposed_source': {'type': 'string'},
                           'cases': {'type': 'array', 'items': case}},
            'required': ['fixture_id', 'baseline_sha256', 'observed', 'proposed_source', 'cases']}


def qualify_fixture():
    """One explicit local request; the existing static evaluator grades it."""
    text = _request_json(ORNITH_MODEL, fixture_messages(), fixture_schema(),
                         role='agent_fixture')
    result = grade(text.encode('utf-8'))
    return {'role': 'agent_fixture', 'model_requested': ORNITH_MODEL,
            'runtime': 'llama.cpp', 'qualification': result,
            'execution_performed': False, 'production_ready': False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run-fixture', action='store_true', help='Explicitly request one local inference')
    args = parser.parse_args()
    if not args.run_fixture:
        parser.print_help()
        return 0
    try:
        result = qualify_fixture()
    except (ValueError, RuntimeError, OSError) as exc:
        print(json.dumps({'status': 'UNQUALIFIED', 'error_type': type(exc).__name__}))
        return 1
    print(json.dumps(result, indent=2))
    return 0 if result['qualification']['status'] == 'FIXTURE_STATIC_PASS' else 1


if __name__ == '__main__':
    raise SystemExit(main())
