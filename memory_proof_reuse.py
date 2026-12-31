"""Pure synthetic factual evidence policy; no authority or billing inference."""
from dataclasses import dataclass
import re


@dataclass(frozen=True, slots=True)
class Proof:
    account: str
    project: str
    proposition: str
    evidence_id: str
    checked: int
    expiry: int
    result: str
    provenance_verified: bool
    conflict: bool
    invalidated: bool


@dataclass(frozen=True, slots=True)
class Decision:
    state: str
    reason: str
    independent_count: int = 0
    operational_authority: bool = False
    billing_inference: bool = False


def _hold(reason):
    return Decision('REVERIFY_SPECIFIC', reason)


def _alias(value):
    return type(value) is str and re.fullmatch(r'[A-Za-z0-9_-]{1,64}', value) is not None


def _text(value):
    return type(value) is str and 0 < len(value) <= 4096 and bool(value.strip())


def _time(value):
    return type(value) is int and 0 <= value <= 2**63 - 1


def decide(account, project, proposition, proofs, *, now, stop, enabled):
    """Require two distinct verified evidence IDs for the exact proposition.

    Times are caller-supplied integer Unix seconds. Aliases and evidence IDs
    must be nonsecret synthetic labels. Provenance and independence are
    observations supplied by the caller, not authenticated by this helper.
    No clock, conversation history, persistence or operational checks.
    """
    if stop is not False or enabled is not True:
        return _hold('STOP_OR_OFF')
    if not (_alias(account) and _alias(project) and _text(proposition) and _time(now)):
        return _hold('INVALID_QUERY')
    if type(proofs) not in (tuple, list) or not 0 < len(proofs) <= 256:
        return _hold('MISSING_OR_INVALID_EVIDENCE')
    seen = {}
    valid = set()
    try:
        for p in proofs:
            if type(p) is not Proof or not (
                _alias(p.account) and _alias(p.project) and _text(p.proposition)
                and _alias(p.evidence_id) and _time(p.checked) and _time(p.expiry)
                and p.checked < p.expiry and type(p.result) is str
                and p.result in ('CONFIRMED', 'CONTRADICTED', 'UNKNOWN')
                and all(type(v) is bool for v in
                        (p.provenance_verified, p.conflict, p.invalidated))
            ):
                return _hold('INVALID_PROOF')
            if p.evidence_id in seen and seen[p.evidence_id] != p:
                return _hold('EVIDENCE_ID_CONFLICT')
            seen[p.evidence_id] = p
            if (p.account, p.project, p.proposition) != (account, project, proposition):
                continue
            if p.conflict or p.invalidated or p.result == 'CONTRADICTED':
                return _hold('CONFLICT_OR_INVALIDATION')
            if not p.provenance_verified or p.result != 'CONFIRMED':
                return _hold('UNVERIFIED_PROOF')
            if not p.checked <= now < p.expiry:
                return _hold('EXPIRED_OR_FUTURE_PROOF')
            valid.add(p.evidence_id)
    except (AttributeError, TypeError, ValueError):
        return _hold('INVALID_PROOF')
    if len(valid) < 2:
        return _hold('INSUFFICIENT_INDEPENDENT_EVIDENCE')
    return Decision('REUSE_FACT', 'EXACT_VERIFIED_PROOFS', len(valid))
