"""CLE-I3: detached, read-only authorized evidence verification.

This is NOT a promotion API. Only a trusted host may construct the adapter and
its authority port. No caller-supplied attestation, permission flag, path,
validator, reference result or SQL is accepted. No runtime wiring here.
"""
from __future__ import annotations

from dataclasses import dataclass, asdict
from decimal import Decimal
from enum import Enum
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import re
import time
from typing import Protocol

from learning_core import policy
from learning_core import contract

INTERFACE_VERSION = 'cle-evidence/1.1'
BASELINE = 'bf6d369644ca9bf98db0dbe5349542a062b5ea77'
# Canonical Git checkout bytes; CRLF checkout is explicitly permitted, with
# the actual file digest still recorded and compared to policy.POLICY_DIGEST.
_POLICY_LF_SHA256 = '18f7d9c70ff3fdf22f4f380f838f3e148669dcd22baaaf4ce9801e0793995697'
_POLICY_IDENTITY = ('exact_rational_reference', '1.1.0', '0.13.0-core.2')
_MAX_BYTES = 4096
_MAX_REFS = 64
_MAX_DEPTH = 24
_HEX = re.compile(r'[0-9a-f]{64}\Z')
_EID = re.compile(r'[0-9a-f]{32}\Z')
_EXPR = re.compile(r'\s*([+-]?[0-9]{1,13})\s*([+*/-])\s*([+-]?[0-9]{1,13})\s*\Z', re.ASCII)
_LIMITATION = 'Numeric inputs and unit label supplied by agent; dimensional validity not checked.'


class Access(str, Enum):
    METADATA_ONLY = 'METADATA_ONLY'
    CONTENT_AUTHORIZED = 'CONTENT_AUTHORIZED'
    INTEGRITY_VERIFIED = 'INTEGRITY_VERIFIED'
    VALIDATION_ELIGIBLE = 'VALIDATION_ELIGIBLE'
    UNAVAILABLE = 'UNAVAILABLE'
    REVOKED = 'REVOKED'


class AuthorityDecision(str, Enum):
    ALLOW = 'ALLOW'
    DENY = 'DENY'
    REVOKED = 'REVOKED'


class Verdict(str, Enum):
    PASS = 'PASS'
    FAIL = 'FAIL'
    BLOCKED = 'BLOCKED'


@dataclass(frozen=True)
class EvidenceRef:
    id: str
    revision: int


@dataclass(frozen=True)
class EvidenceRequest:
    source_id: str
    mission_id: str
    experience_id: str
    experience_revision: int
    evidence: EvidenceRef


@dataclass(frozen=True)
class Binding:
    interface_version: str
    lease_id: str
    request: EvidenceRequest
    claim_json: str
    claim_digest: str
    policy_id: str
    policy_version: str
    evaluator_digest: str
    validator_version: str

    @property
    def digest(self):
        return contract.digest(asdict(self))


@dataclass(frozen=True)
class TerminalReceipt:
    """Host-owned proof of operational closure; never synthesized from reader."""
    binding_digest: str
    source_id: str
    mission_id: str
    experience_digest: str
    terminal_event_seq: int
    terminal_event_digest: str
    operational_status: str


class AuthorityPort(Protocol):
    """Trusted HOST service, NOT a model-facing or deserialization interface.

    check must revalidate exact lease/session, operation, source, reference,
    claim, policy approval, current revocation, deadline, resource reservation
    and permitted local destination. The host owns exclusion/atomic commit.
    read_result must resolve only the bound result.txt via a trusted manifest,
    use the product's safe_artifacts.read_snapshot with expected digest/size,
    and enforce export_guard/classification. No paths arrive from the adapter.
    terminal_receipt must be derived from trusted committed mission lifecycle.
    A returned object is not proof of these properties outside this boundary.
    """
    def check(self, binding: Binding, operation: str,
              reference: EvidenceRef | None = None) -> AuthorityDecision: ...
    def terminal_receipt(self, binding: Binding) -> TerminalReceipt | None: ...
    def read_result(self, binding: Binding, expected_digest: str,
                    expected_size: int) -> bytes | None: ...


@dataclass(frozen=True)
class Attestation:
    """Read-only result of the actual bounded oracle, not a Core evidence row."""
    attestation_id: str
    interface_version: str
    binding_digest: str
    source_id: str
    mission_id: str
    experience_id: str
    experience_revision: int
    experience_digest: str
    evidence_ref: EvidenceRef
    evidence_metadata_digest: str
    claim_digest: str
    claim_json: str
    artifact_digest: str
    artifact_bytes: int
    method_id: str
    verifier_id: str
    evaluator_digest: str
    reference_digest: str
    criterion_id: str
    validation_scope_json: str
    original_semantic_origins: tuple[str, ...]
    semantic_origins: tuple[str, ...]
    dependency_refs: tuple[EvidenceRef, ...]
    observed_result: str
    original_independence: str
    reference_independence: str
    policy_id: str
    policy_version: str
    validator_version: str
    terminal_receipt_digest: str
    terminal_event_seq: int
    terminal_event_digest: str
    terminal_status: str
    verification_time_ns: int

    def as_record(self):
        """Serialization for protected audit ONLY. It conveys no authority."""
        return asdict(self)


@dataclass(frozen=True)
class Decision:
    verdict: Verdict
    access: Access
    reason: str
    content_authorized: bool = False
    integrity_verified: bool = False
    validation_eligible: bool = False
    attestation: Attestation | None = None
    # No public method in frozen Core accepts authorized attestations.
    core_ingestion_available: bool = False
    promotion_authorized: bool = False
    source_access_class: str | None = None


class _Reject(Exception):
    def __init__(self, verdict, reason, access=None):
        self.verdict, self.reason, self.access = verdict, reason, access


def _fail(reason):
    raise _Reject(Verdict.FAIL, reason)


def _block(reason, access=None):
    raise _Reject(Verdict.BLOCKED, reason, access)


def _sha(raw):
    return hashlib.sha256(raw).hexdigest()


def _policy_identity():
    """Verify installed source identity, not merely a supplied verifier label.

    Trusted Python process/module loading is a host precondition. Hashing a
    file cannot detect arbitrary monkeypatching or a compromised interpreter.
    """
    raw = Path(policy.__file__).read_bytes()
    actual = _sha(raw)
    if (_sha(raw.replace(b'\r\n', b'\n')) != _POLICY_LF_SHA256
            or (policy.POLICY_ID, policy.POLICY_VERSION, policy.VALIDATOR_VERSION) != _POLICY_IDENTITY
            or policy.POLICY_DIGEST != actual
            or policy.POLICY != (policy.POLICY_ID, policy.POLICY_VERSION, actual, policy.VALIDATOR_VERSION)):
        _block('evaluator_identity_unapproved')
    return policy.POLICY


def _request_valid(request):
    if type(request) is not EvidenceRequest or type(request.evidence) is not EvidenceRef:
        _fail('invalid_request')
    contract.identifier(request.source_id)
    if not _EID.fullmatch(request.source_id):
        _fail('invalid_source_identity')
    contract.identifier(request.experience_id)
    if not isinstance(request.mission_id, str) or not _EID.fullmatch(request.mission_id):
        _fail('invalid_mission_identity')
    if not isinstance(request.evidence.id, str) or not _EID.fullmatch(request.evidence.id):
        _fail('invalid_evidence_identity')
    contract.revision(request.experience_revision)
    contract.revision(request.evidence.revision)
    if request.evidence.revision != 1:
        _block('evidence_revision_unsupported', Access.UNAVAILABLE)


def _strict_json(raw):
    def pairs(items):
        result = {}
        for k, v in items:
            if k in result:
                raise ValueError('duplicate key')
            result[k] = v
        return result
    def reject(_):
        raise ValueError('nonfinite')
    return json.loads(raw.decode('utf-8'), object_pairs_hook=pairs,
                      parse_float=Decimal, parse_constant=reject)


def _number(value):
    # Avoid unbounded integer expansion from malicious Decimal exponent.
    if type(value) is int:
        if abs(value) > 10**12:
            _block('numeric_out_of_scope')
        return Fraction(value)
    if type(value) is float:
        value = Decimal(str(value))
    if type(value) is not Decimal or not value.is_finite():
        _fail('invalid_numeric_observation')
    parts = value.as_tuple()
    if len(parts.digits) > 40 or abs(parts.exponent) > 40 or abs(value) > 10**12:
        _block('numeric_out_of_scope')
    return Fraction(value)


def _literal_inputs(claim):
    if claim['kind'] == 'exact_arithmetic':
        return (claim['a'], {'add':'+','sub':'-','mul':'*','div':'/'}[claim['op']], claim['b'],
                Fraction(claim['numerator'], claim['denominator']), '1')
    return (claim['voltage_mv'], '/', claim['resistance_ohm'],
            Fraction(claim['current_ma_numerator'], claim['current_ma_denominator']), 'mA')


def _action_context(exp):
    context = exp['context']
    action = context.get('input_action')
    goal = context.get('goal_reference')
    if (not isinstance(goal, dict) or goal != {'kind':'local_mission','mission_id':exp['mission_id'],'access_class':'restricted'}
            or not isinstance(context.get('tool_identity'),dict) or context['tool_identity'].get('kind') != 'calculate'):
        _fail('action_context_binding_mismatch')
    if not isinstance(action, dict) or not isinstance(action.get('args'), dict):
        _block('action_context_unavailable')
    if (action.get('kind') != 'calculate' or action.get('fingerprint') != exp['action_fingerprint']
            or action.get('evidence') != exp['input_evidence_ids'] or action.get('route') is not None
            or set(action['args']) != {'expression'} or action.get('omitted_args') != ['unit']):
        _fail('artifact_action_binding_mismatch')
    return action


def _bind_claim(exp, raw, claim):
    """Bind exact literal inputs AND reported result, never infer physical facts."""
    try:
        value = _strict_json(raw)
    except (ValueError, UnicodeError, RecursionError, ArithmeticError):
        _fail('artifact_format_invalid')
    if not isinstance(value, dict) or set(value) != {'expression','value','unit_label','limitation'}:
        _fail('artifact_format_invalid')
    expr = value['expression']
    action = _action_context(exp)
    if action['args']['expression'] != expr or value['limitation'] != _LIMITATION:
        _fail('artifact_action_binding_mismatch')
    if not isinstance(expr, str) or len(expr) > 400 or not isinstance(value['unit_label'], str):
        _fail('artifact_expression_invalid')
    # The producer's action fingerprint also binds the omitted unit argument.
    # It uses sorted-key JSON with the default separators (not contract.digest).
    fingerprint = _sha(json.dumps({'kind':'calculate',
        'args':{'expression':expr,'unit':value['unit_label']},
        'evidence':sorted(exp['input_evidence_ids'])},ensure_ascii=False,allow_nan=False,sort_keys=True).encode())
    if fingerprint != exp['action_fingerprint']:
        _fail('action_fingerprint_mismatch')
    match = _EXPR.fullmatch(expr)
    if match is None:
        _block('expression_out_of_scope')
    a, op, b, answer, unit = _literal_inputs(claim)
    if (int(match[1]), match[2], int(match[3])) != (a, op, b) or value['unit_label'] != unit:
        _fail('claim_input_or_unit_mismatch')
    reported = _number(value['value'])
    summary = exp['result_summary']
    if not isinstance(summary, dict) or set(summary) != {'value','unit_verified'} or summary['unit_verified'] is not False:
        _block('result_summary_unavailable')
    if _number(summary['value']) != reported:
        _fail('artifact_summary_mismatch')
    # No tolerance or rounding upgrade of a binary float to a rational claim.
    if reported != answer:
        _block('exact_reported_claim_not_bound')


class AuthorizedEvidenceAdapter:
    """Detached verifier; returns an attestation only after real recomputation.

    Construct only in trusted host code, with an authorized reader and port.
    No store writes, cursor mutation, model invocation, retrieval or promotion.
    Without a port no read is attempted, including metadata. No runtime
    entrypoint imports this module in CLE-I3.
    """
    def __init__(self, reader, *, source_id: str, lease_id: str, authority: AuthorityPort | None = None):
        self._reader = reader
        self._source = contract.identifier(source_id)
        self._lease = contract.identifier(lease_id)
        self._authority = authority

    def _check(self, binding, operation, reference=None):
        if self._authority is None:
            _block('authority_unavailable', Access.UNAVAILABLE)
        decision = self._authority.check(binding, operation, reference)
        if decision is AuthorityDecision.REVOKED:
            _block('authority_revoked', Access.REVOKED)
        if decision is not AuthorityDecision.ALLOW:
            _block('authority_denied', Access.UNAVAILABLE)
        if self._reader.source_id != self._source or binding.request.source_id != self._source:
            _fail('source_identity_mismatch')

    def _experience(self, binding):
        req = binding.request
        self._check(binding, 'experience_metadata')
        exact = self._reader.get_experience(req.experience_id, revision=req.experience_revision)
        self._check(binding, 'experience_metadata')
        latest = self._reader.get_experience(req.experience_id, revision=None)
        self._check(binding, 'experience_metadata')
        if exact is None or latest is None:
            _block('experience_unavailable', Access.UNAVAILABLE)
        contract.validate_experience(exact, self._source)
        contract.validate_experience(latest, self._source)
        if (exact.get('schema_version') != '1.0' or exact['experience_id'] != req.experience_id
                or exact['revision'] != req.experience_revision or exact['mission_id'] != req.mission_id
                or latest['experience_id'] != req.experience_id or latest['mission_id'] != req.mission_id):
            _fail('experience_identity_mismatch')
        if latest['revision'] != req.experience_revision:
            _block('experience_revision_stale')
        if contract.digest(exact) != contract.digest(latest):
            _fail('experience_revision_conflict')
        return json.loads(contract.canonical(exact))

    def _closure(self, binding, exp):
        req = binding.request
        root = req.evidence.id
        if exp['output_evidence_id'] != root:
            _fail('evidence_not_experience_output')
        rows = {}
        visiting = set()
        missing = set()
        def visit(eid):
            if not isinstance(eid, str) or not _EID.fullmatch(eid):
                _fail('evidence_identity_invalid')
            if eid in visiting:
                _fail('evidence_dependency_cycle')
            if eid in rows or eid in missing:
                return
            if len(rows)+len(visiting)+len(missing) >= _MAX_REFS or len(visiting) >= _MAX_DEPTH:
                _block('evidence_closure_limit')
            ref = EvidenceRef(eid, 1)
            self._check(binding, 'evidence_metadata', ref)
            raw = self._reader.get_evidence(eid, revision=1)
            self._check(binding, 'evidence_metadata', ref)
            if raw is None:
                # Continue only through separately authorized references so a
                # confirmed cycle/invalid record is not hidden by a missing sibling.
                missing.add(eid)
                return
            contract.validate_evidence(raw)
            if raw.get('schema_version') != '1.0' or raw['evidence_id'] != eid:
                _fail('evidence_identity_mismatch')
            # Reader 1.0 exposes only revision 1. The absence of a revision
            # field does not confer any other revision or access class.
            if raw.get('revision', 1) != 1:
                _fail('evidence_revision_mismatch')
            raw = json.loads(contract.canonical(raw))
            visiting.add(eid)
            for dep in sorted(set(raw['dependency_evidence_ids']) | set(raw['observed_reuse_evidence_ids'])):
                visit(dep)
            visiting.remove(eid)
            rows[eid] = raw
        for eid in [root, *exp['input_evidence_ids']]:
            visit(eid)
        if missing:
            _block('evidence_reference_unavailable', Access.UNAVAILABLE)
        return rows

    def _terminal(self, binding, exp):
        self._check(binding, 'mission_terminal')
        receipt = self._authority.terminal_receipt(binding)
        self._check(binding, 'mission_terminal')
        if receipt is None:
            _block('mission_terminal_unavailable')
        if type(receipt) is not TerminalReceipt:
            _fail('terminal_receipt_invalid')
        req = binding.request
        if (receipt.binding_digest != binding.digest or receipt.source_id != req.source_id
                or receipt.mission_id != req.mission_id or receipt.experience_digest != exp['integrity_digest']
                or type(receipt.terminal_event_seq) is not int or receipt.terminal_event_seq <= exp['terminal_event_seq']
                or not isinstance(receipt.terminal_event_digest, str) or not _HEX.fullmatch(receipt.terminal_event_digest)):
            _fail('terminal_receipt_binding_mismatch')
        if receipt.operational_status not in {'completed','completed_unreviewed'}:
            _block('mission_not_completed')
        return receipt

    def verify(self, request: EvidenceRequest, claim: dict) -> Decision:
        access = Access.UNAVAILABLE
        content = integrity = False
        source_class = None
        try:
            _request_valid(request)
            if request.source_id != self._source:
                _fail('source_identity_mismatch')
            if self._authority is None:
                _block('authority_unavailable', Access.UNAVAILABLE)
            contract.check_safe(claim)
            claim = json.loads(contract.canonical(claim))
            pid, pversion, pdigest, validator = _policy_identity()
            spec = policy.reference_spec(claim)
            if not spec or not spec[4](claim):
                _block('unsupported_claim')
            binding = Binding(INTERFACE_VERSION, self._lease, request, contract.canonical(claim),
                              contract.digest(claim), pid, pversion, pdigest, validator)
            exp = self._experience(binding)
            access = Access.METADATA_ONLY
            # Unknown or incomplete experience may be imported by OBSERVE; no
            # verification/promotion pathway is created for it here.
            if (exp['legacy'] or exp['incomplete'] or exp['operational_status'] != 'succeeded'
                    or exp['phase'] != 'action' or exp['context'] is None
                    or exp['epistemic_status'] != 'not_assessed'
                    or exp['started_event_seq'] is None):
                _block('experience_not_eligible')
            rows = self._closure(binding, exp)
            meta = rows[request.evidence.id]
            source_class = meta['access_class']
            if (meta['legacy'] or meta['incomplete'] or meta['provenance_status'] != 'observed'
                    or meta['epistemic_status'] != 'not_assessed'):
                _block('evidence_provenance_unresolved')
            # Only exact ground computations, not dependent/reused results or
            # AI/self-authored reviews. No invented semantic origin of input.
            if len(rows) != 1 or exp['input_evidence_ids'] or meta['dependency_evidence_ids'] or meta['observed_reuse_evidence_ids']:
                _block('dependent_evidence_not_eligible')
            producer = meta['producer']
            if (meta['evidence_kind'] != 'calculation' or exp['action_kind'] != 'calculate'
                    or exp['action_id'] != request.evidence.id or not isinstance(producer, dict)
                    or set(producer) != {'tool','provider','model','model_version','tool_version','runtime_id'}
                    or producer['tool'] != 'bounded_arithmetic'
                    or any(producer[k] is not None for k in ('provider','model','model_version','tool_version','runtime_id'))
                    or meta['review_context'] is not None or meta['source_period'] is not None):
                _block('unsupported_evidence_producer')
            if {(v['method'],v['status']) for v in meta['verification_records']} != {
                    ('evaluated_numeric_expression','observed'), ('recorded_artifact_digest','recorded')}:
                _block('producer_observations_incomplete')
            if meta['semantic_origin_ids']:
                _block('external_origin_not_qualified')
            if not isinstance(exp['action_fingerprint'], str) or not _HEX.fullmatch(exp['action_fingerprint']):
                _block('action_identity_unavailable')
            _action_context(exp)
            if not meta['integrity_digest']:
                _block('artifact_digest_unavailable')
            artifact_digest = meta['integrity_digest'][7:]
            matches = [r for r in exp['artifact_digests'] if isinstance(r,dict) and r.get('sha256') == artifact_digest]
            if len(matches) != 1 or set(matches[0]) != {'sha256','bytes'} or type(matches[0]['bytes']) is not int:
                _block('artifact_manifest_unresolved')
            size = matches[0]['bytes']
            if not 0 < size <= _MAX_BYTES:
                _block('artifact_size_out_of_scope')
            receipt = self._terminal(binding, exp)
            self._check(binding, 'read_result', request.evidence)
            content = True
            access = Access.CONTENT_AUTHORIZED
            raw = self._authority.read_result(binding, artifact_digest, size)
            self._check(binding, 'read_result', request.evidence)
            if raw is None:
                _block('artifact_unavailable', Access.UNAVAILABLE)
            if type(raw) is not bytes or len(raw) != size or len(raw) > _MAX_BYTES or _sha(raw) != artifact_digest:
                _fail('artifact_integrity_mismatch')
            integrity = True
            access = Access.INTEGRITY_VERIFIED
            _bind_claim(exp, raw, claim)
            self._check(binding, 'evaluate_reference', request.evidence)
            if _policy_identity() != (pid, pversion, pdigest, validator):
                _block('evaluator_identity_changed')
            truth = spec[3](claim)
            if type(truth) is not bool:
                _block('reference_unavailable')
            self._check(binding, 'evaluate_reference', request.evidence)
            # Re-read identity/revision/closure and terminal receipt before
            # returning. This is not a transactional check at eventual use.
            if contract.digest(self._experience(binding)) != contract.digest(exp):
                _fail('experience_changed_during_verification')
            if contract.digest(self._closure(binding, exp)) != contract.digest(rows):
                _fail('evidence_changed_during_verification')
            if self._terminal(binding, exp) != receipt:
                _block('terminal_receipt_changed')
            self._check(binding, 'issue_attestation', request.evidence)
            if _policy_identity() != (pid, pversion, pdigest, validator):
                _block('evaluator_identity_changed')
            scope = {'domain':spec[0], 'assumptions':spec[1], 'coverage':'exact_proposition',
                     'limits':['ground_proposition_only']}
            # This digest identifies the independent reference METHOD and
            # its exact inputs; it is not the digest of a second artifact.
            reference_digest = contract.digest({'evaluator_digest':pdigest, 'method_id':policy.METHOD_ID,
                'criterion_id':policy.CRITERION_ID, 'scope':scope, 'inputs':{k:claim[k] for k in spec[2]}})
            # New origin belongs solely to the protected recomputation, NOT
            # to the original evidence or the user's numeric premises.
            origin = 'reference:'+reference_digest
            body = dict(interface_version=INTERFACE_VERSION, binding_digest=binding.digest, source_id=request.source_id, mission_id=request.mission_id,
                experience_id=request.experience_id, experience_revision=request.experience_revision,
                experience_digest=exp['integrity_digest'], evidence_ref=request.evidence,
                evidence_metadata_digest=contract.digest(meta), claim_digest=binding.claim_digest, claim_json=binding.claim_json,
                artifact_digest=artifact_digest, artifact_bytes=size, method_id=policy.METHOD_ID, verifier_id=policy.VERIFIER_ID,
                evaluator_digest=pdigest, reference_digest=reference_digest, criterion_id=policy.CRITERION_ID,
                validation_scope_json=contract.canonical(scope), original_semantic_origins=tuple(meta['semantic_origin_ids']),
                semantic_origins=(origin,), dependency_refs=(), observed_result='PASS' if truth else 'FAIL',
                original_independence='UNKNOWN', reference_independence='CONFIRMED', policy_id=pid,
                policy_version=pversion, validator_version=validator, terminal_receipt_digest=contract.digest(asdict(receipt)),
                terminal_event_seq=receipt.terminal_event_seq, terminal_event_digest=receipt.terminal_event_digest,
                terminal_status=receipt.operational_status)
            # Stable proof identity; verification time is an observation, not
            # an authority or a new independent result. Host deduplicates IDs.
            aid = 'attestation:'+contract.digest({**body, 'evidence_ref':asdict(request.evidence)})
            attestation = Attestation(attestation_id=aid, verification_time_ns=time.time_ns(), **body)
            if truth:
                return Decision(Verdict.PASS, Access.VALIDATION_ELIGIBLE, 'exact_reference_verified',
                                True, True, True, attestation, source_access_class=source_class)
            return Decision(Verdict.FAIL, Access.INTEGRITY_VERIFIED, 'independent_reference_counterexample',
                            True, True, False, attestation, source_access_class=source_class)
        except _Reject as exc:
            state = exc.access or access
            return Decision(exc.verdict, state, exc.reason, content and state is not Access.REVOKED,
                            integrity, source_access_class=source_class)
        except contract.ContractError:
            return Decision(Verdict.FAIL, access, 'contract_invalid', content, integrity, source_access_class=source_class)
        except Exception:
            # No exception text, untrusted artifact, prompt, or secret in result.
            return Decision(Verdict.BLOCKED, Access.UNAVAILABLE, 'trusted_service_unavailable', False, integrity,
                            source_access_class=source_class)
