"""Bounded offline extractor and host-controlled post-mission processing.

The extractor recognizes only a typed observation already exported by the
reader. It never invents a result or executes text. The protected policy in
policy.py independently computes the result during validation.
"""
from __future__ import annotations

from . import policy
from .contract import ContractError, digest, check_safe
from .engine import Mode, BudgetExhausted


class ReferenceObservationExtractor:
    """Optional offline candidate provider for bounded reference observations.

    This is a consumer-specific interpretation of an optional observations
    field, not a mandatory extension of the shared contract. Other observations
    are ignored. A real semantic provider can be installed by trusted host code.
    """
    live = False

    def propose(self, episode, evidence, opportunity, reservation):
        observations = episode.get('observations', [])
        if not isinstance(observations, list):
            return []
        proposals = []
        seen = set()
        for observation in observations:
            if not isinstance(observation, dict) or set(observation) != {'kind', 'claim'}:
                continue
            if observation['kind'] not in {'reported_arithmetic_result','reported_dc_resistor_result'}:
                continue
            claim = observation['claim']
            spec = policy.reference_spec(claim)
            if not spec or spec[0] != episode['context'].get('domain'):
                continue
            expected_kind = 'reported_arithmetic_result' if spec[0]=='mathematics' else 'reported_dc_resistor_result'
            if observation['kind'] != expected_kind: continue
            # Syntax/domain check only. Both true and false propositions must
            # be forwarded; the extractor has no promotion authority.
            if not spec[4](claim):
                continue
            target = digest(claim)
            if target in seen:
                continue
            refs = [{'id': e['id'], 'revision': e['revision']} for e in evidence
                    if e['claim_digest'] == target]
            if not refs:
                continue
            proposals.append({
                'memory_type': 'semantic', 'domain': spec[0], 'claim': claim,
                'applicability': {'assumptions': spec[1],
                                  'fixed': {}, 'varied': [], 'validated_points': [],
                                  'unknown': [], 'exclusions': [],
                                  'coverage': 'exact_proposition',
                                  'limits': ['ground_proposition_only']},
                'evidence_refs': refs, 'dependencies': [],
                'signals': {'novelty': 'unknown', 'reusability': 'low',
                            'uncertainty': 'unknown'},
            })
            seen.add(target)
            if len(proposals) == 30:
                break
        return proposals


# Backwards compatible local name from the initial iteration.
ArithmeticObservationExtractor = ReferenceObservationExtractor

def process_batch(engine, reader, provider, *, execution_idle, duration_ms,
                  page_limit=100, extraction_limit=10, validation_limit=30):
    """Explicit host call; bounded batch, no background worker or live AI.

    `execution_idle` is a host attestation, not a user/model-supplied value.
    A real host must hold its execution coordinator lock for this whole call.
    The standalone package cannot prove process/GPU/API isolation itself.
    An exhausted budget stops the batch; committed steps survive and pending
    opportunities/candidates remain available for the next authorized batch.
    """
    for value, maximum in ((page_limit, 500), (extraction_limit, 100),
                           (validation_limit, 100)):
        if type(value) is not int or not 1 <= value <= maximum:
            raise ContractError('invalid batch limit')
    if type(duration_ms) is not int or duration_ms <= 0:
        raise ContractError('invalid batch duration reservation')
    report = {'imported': 0, 'opportunities': 0, 'extraction_batches': 0,
              'proposals': 0, 'counterrecords': {'reviewed':0,'credible':0}, 'decisions': {}, 'stop': 'batch_limit'}
    if engine.mode is Mode.OFF:
        report['stop'] = 'off'
        return report
    if execution_idle is not True:
        raise PermissionError('post-mission processing requires idle execution')
    if provider.live is not False:
        raise PermissionError('offline batch does not accept live providers')
    try:
        report['imported'] = engine.ingest(reader, limit=page_limit, duration_ms=duration_ms)
        if engine.mode is Mode.OBSERVE:
            report['stop'] = 'observe_only'
            return report
        report['opportunities'] = engine.detect(duration_ms=duration_ms)
        for _ in range(extraction_limit):
            if not engine.store.pending_opportunities(limit=1):
                break
            keys = engine.extract(provider, request={'milliseconds': duration_ms})
            report['extraction_batches'] += 1
            report['proposals'] += len(keys)
        report['counterrecords'] = engine.review_counterrecords(duration_ms=duration_ms)
        # Also validate candidates saved by a previous interrupted/exhausted batch.
        for key in engine.store.pending_validation(limit=validation_limit):
            state = engine.validate(key, duration_ms=duration_ms)
            report['decisions'][state] = report['decisions'].get(state, 0) + 1
        if not engine.store.pending_opportunities(limit=1) and not engine.store.pending_validation(limit=1):
            report['stop'] = 'current_queue_drained'
    except BudgetExhausted:
        report['stop'] = 'budget_exhausted'
    check_safe(report)
    return report
