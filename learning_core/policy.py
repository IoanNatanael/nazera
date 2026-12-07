"""Protected, bounded reference policy; no model-supplied executable criteria.

This policy verifies exact binary rational arithmetic and an ideal DC resistor. A successful tool
run, review, similarity score or evidence count does not prove a proposition.
Unsupported claim types deliberately remain uncertain.
"""
from __future__ import annotations

from fractions import Fraction
from pathlib import Path
import hashlib

from .contract import digest, canonical

VALIDATOR_VERSION='0.13.0-core.2'
POLICY_ID='exact_rational_reference'
POLICY_VERSION='1.1.0'
POLICY_DIGEST=hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
POLICY=(POLICY_ID,POLICY_VERSION,POLICY_DIGEST,VALIDATOR_VERSION)
VERIFIER_ID='nazera.reference.exact_rational'
CRITERION_ID='exact_fraction_equality_v1'
METHOD_ID='stdlib_fraction_recompute_v1'


def arithmetic_supported(claim):
    if not isinstance(claim,dict) or set(claim)!={'kind','op','a','b','numerator','denominator'}:
        return False
    if claim['kind']!='exact_arithmetic' or claim['op'] not in ('add','sub','mul','div'):
        return False
    if any(type(claim[k]) is not int or abs(claim[k])>10**12 for k in ('a','b','numerator','denominator')):
        return False
    return claim['denominator']>0 and not (claim['op']=='div' and claim['b']==0)


def evaluate_arithmetic(claim):
    """Return True/False for an in-scope, exact proposition; None otherwise."""
    if not arithmetic_supported(claim): return None
    a,b=Fraction(claim['a']),Fraction(claim['b'])
    if claim['op']=='add': expected=a+b
    elif claim['op']=='sub': expected=a-b
    elif claim['op']=='mul': expected=a*b
    else: expected=a/b
    return expected==Fraction(claim['numerator'],claim['denominator'])


def resistor_supported(claim):
    keys={'kind','voltage_mv','resistance_ohm','current_ma_numerator','current_ma_denominator'}
    if not isinstance(claim,dict) or set(claim)!=keys or claim['kind']!='ideal_dc_resistor': return False
    if any(type(claim[k]) is not int or abs(claim[k])>10**12 for k in keys-{'kind'}): return False
    return claim['resistance_ohm']>0 and claim['current_ma_denominator']>0


def evaluate_dc_resistor(claim):
    """Check I = V/R for one ideal linear resistor at DC steady state.

    Inputs are integer millivolts and ohms, output rational milliamperes.
    No generalization to real components, AC, thermal or transient behavior.
    """
    if not resistor_supported(claim): return None
    # Cross multiplication gives an exact reference without floating tolerances.
    return claim['voltage_mv']*claim['current_ma_denominator']==claim['resistance_ohm']*claim['current_ma_numerator']


def reference_spec(claim):
    """Static approved policy scope. No model-supplied policy selectors."""
    if not isinstance(claim,dict): return None
    if claim.get('kind')=='exact_arithmetic':
        return ('mathematics',{'arithmetic':'exact_rational'},('kind','op','a','b'),evaluate_arithmetic,arithmetic_supported)
    if claim.get('kind')=='ideal_dc_resistor':
        return ('electrical_engineering',{'circuit':'single_ideal_linear_resistor','regime':'dc_steady_state'},
                ('kind','voltage_mv','resistance_ohm'),evaluate_dc_resistor,resistor_supported)
    return None


def scope_supported(lesson):
    # The protected oracle proves a particular ground proposition, not a
    # procedure, model ability, physical law or a generalized range.
    scope=lesson['applicability']; spec=reference_spec(lesson['claim'])
    return bool(spec and lesson['memory_type']=='semantic' and lesson['domain']==spec[0]
            and scope['assumptions']==spec[1]
            and scope['fixed']=={} and scope['varied']==[] and scope['validated_points']==[]
            and scope['unknown']==[] and scope['coverage']=='exact_proposition'
            and scope['exclusions']==[] and scope['limits']==['ground_proposition_only'])


def evaluate(lesson, evidence, *, blocked=False):
    """Policy decision is deterministic; evidence is a trusted read projection.

    An independent arithmetic oracle verifies the actual claim. We still
    require relevant, intact, known-provenance experience evidence as an anchor;
    it cannot be merely an AI opinion or a tool execution with unrelated claim.
    The oracle is not a general scientific validator.
    """
    if not scope_supported(lesson):
        return 'uncertain','unsupported_policy_scope'
    truth=reference_spec(lesson['claim'])[3](lesson['claim'])
    if truth is False: return 'refuted','independent_reference_counterexample'
    if truth is None: return 'uncertain','unsupported_claim'
    if blocked: return 'uncertain','unresolved_dependency_or_provenance'
    target=digest(lesson['claim'])
    anchors=[e for e in evidence if e['kind'] in {'MATHEMATICAL','INDEPENDENT_VERIFICATION'}
             and e['claim_digest']==target and e['integrity_verified'] and e['provenance']=='KNOWN'
             and e['semantic_origins'] and e['method_id'] and e['criterion_id']]
    if not anchors:
        return 'uncertain','no_relevant_intact_anchor'
    # UNKNOWN independence gets no credit. Here the independent evidence is
    # the protected reference computation itself, not a count of anchors.
    return 'validated','exact_reference_verified'


def is_credible_counterrecord(lesson, evidence):
    """A *trusted journal* attestation triggers suspension, not truth promotion.

    IDs here identify the installed trusted checker, not a model's proposed
    verifier name. v0.12.3 adapter must guarantee that records are system-owned.
    A conflicting certified record is investigated even if the current oracle
    disagrees; no record can directly mark a lesson refuted.
    """
    if not scope_supported(lesson): return False
    if not (evidence['kind']=='INDEPENDENT_VERIFICATION' and evidence['claim_digest']==digest(lesson['claim'])
            and evidence['integrity_verified'] and evidence['provenance']=='KNOWN'
            and evidence['independence']=='CONFIRMED' and evidence['semantic_origins']): return False
    return any(v['verifier_id']==VERIFIER_ID and v['criterion_id']==CRITERION_ID
               and v['method_id']==METHOD_ID and v['outcome']=='FAIL'
               and v['independence']=='CONFIRMED' and v.get('policy_version')==POLICY_VERSION
               for v in evidence['verification_records'])


def same(a,b):
    # Do not let Python's True == 1 satisfy a numeric condition.
    return canonical(a)==canonical(b)


def applicability(lesson, context):
    """Elementary exact matching. No inferred interpolation/extrapolation."""
    if not isinstance(context,dict) or context.get('domain') is None: return 'undetermined'
    if not same(lesson['domain'],context['domain']): return 'not_applicable'
    scope=lesson['applicability']; actual=context.get('conditions',{})
    if scope_supported(lesson):
        task=context.get('task')
        expected={k:lesson['claim'][k] for k in reference_spec(lesson['claim'])[2]}
        if not isinstance(task,dict) or any(task.get(k) is None for k in expected): return 'undetermined'
        if not all(same(task[k],v) for k,v in expected.items()): return 'not_applicable'
    if not isinstance(actual,dict): return 'undetermined'
    missing=bool(scope['unknown'])
    for key,expected in {**scope['assumptions'],**scope['fixed']}.items():
        if expected is None or actual.get(key) is None: missing=True
        elif not same(actual[key],expected): return 'not_applicable'
    for exclusion in scope['exclusions']:
        key=exclusion['key']
        if actual.get(key) is None: missing=True
        elif same(actual[key],exclusion['value']): return 'not_applicable'
    if scope['coverage']=='unknown': return 'undetermined'
    if scope['varied']:
        values={k:actual.get(k) for k in scope['varied']}
        if any(v is None for v in values.values()): missing=True
        elif not any(same(values,p) for p in scope['validated_points']): return 'not_applicable'
    return 'undetermined' if missing else 'applicable'
