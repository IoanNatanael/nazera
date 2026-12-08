"""CP04-E01: derived identities for the two protected ground propositions.

This is not a validator, an equivalence solver, or an authority. In particular
it never replaces a claim digest, a record ID or an attestation reference.
"""
from fractions import Fraction
import json
from . import policy
from .contract import digest, ContractError

VERSION = 'cle-semantic/1.0'


def _parts(claim):
    spec = policy.reference_spec(claim)
    if not spec or not spec[4](claim):
        return None
    inputs = {k: claim[k] for k in spec[2]}
    if claim['kind'] == 'exact_arithmetic':
        if claim['op'] in ('add', 'mul'):
            inputs['a'], inputs['b'] = sorted((claim['a'], claim['b']))
        result = Fraction(claim['numerator'], claim['denominator'])
    else:
        result = Fraction(claim['current_ma_numerator'], claim['current_ma_denominator'])
    return spec, inputs, [result.numerator, result.denominator]


def claim_identity(claim):
    """Identity of the proposition, not the truth of the proposition."""
    parts = _parts(claim)
    if parts is None:
        return None
    spec, inputs, result = parts
    return 'semantic:' + digest({'version': VERSION, 'domain': spec[0],
        'assumptions': spec[1], 'inputs': inputs, 'result': result})


def lesson_identity(lesson):
    """Only exact propositions in the *existing* protected scope group."""
    if not policy.scope_supported(lesson):
        return None
    return claim_identity(lesson['claim'])


def reference_family(record):
    """Group the same protected reference computation across representations.

    This is derived accounting metadata, not a second independent origin or
    an independence attestation. The original reference_digest is unchanged.
    Called only on an already authenticated/reverified Boundary-01 record.
    """
    claim = json.loads(record['claim_json'])
    parts = _parts(claim)
    if parts is None:
        raise ContractError('unsupported semantic reference')
    spec, inputs, _ = parts
    scope = {'domain': spec[0], 'assumptions': spec[1],
             'coverage': 'exact_proposition', 'limits': ['ground_proposition_only']}
    expected = digest({'evaluator_digest': record['evaluator_digest'],
        'method_id': record['method_id'], 'criterion_id': record['criterion_id'],
        'scope': scope, 'inputs': {k: claim[k] for k in spec[2]}})
    if (record['reference_digest'] != expected
            or record['claim_digest'] != digest(claim)
            or json.loads(record['validation_scope_json']) != scope
            or list(record['semantic_origins']) != ['reference:' + expected]):
        raise ContractError('semantic reference binding mismatch')
    return 'reference-family:' + digest({'version': VERSION,
        'evaluator_digest': record['evaluator_digest'], 'method_id': record['method_id'],
        'criterion_id': record['criterion_id'], 'scope': scope, 'inputs': inputs})


def describe(lesson, record=None):
    """Derived, versioned metadata. No changes to the immutable lesson body."""
    result = {'version': VERSION, 'claim_digest': digest(lesson['claim']),
              'semantic_id': lesson_identity(lesson)}
    if record is not None:
        if record['claim_digest'] != result['claim_digest'] or result['semantic_id'] is None:
            raise ContractError('semantic claim binding mismatch')
        result.update(reference_origin='reference:' + record['reference_digest'],
                      reference_family=reference_family(record))
    return result
