"""CLE-I3-BOUNDARY-01: isolated host-owned admission boundary.

No authority is granted by this module. The port is installed only by trusted
host code; it must hold the common authority/exclusion fence across the whole
context, including SQLite commit. Never expose the port, handle registry or
engine methods as agent tools. No general attestation deserialization.
"""
from __future__ import annotations

from dataclasses import dataclass
from contextlib import contextmanager
from typing import Protocol, ContextManager, TYPE_CHECKING
import json
import re
from . import policy, semantic
from .contract import ContractError, canonical, digest, identifier, check_safe
from .release_reader import _evidence_key

if TYPE_CHECKING:
    from .exact_use import ExactUseContext
    from learning_evidence_adapter import (AuthorizedEvidenceAdapter, EvidenceRequest,
                                          AuthorityDecision)

VERSION = 'cle-admission/1.0'
PREFIX = 'authorized-ev:'
_HANDLE = re.compile(r'obs-ref:[0-9a-f]{64}\Z')

def validate_handle(handle):
    if type(handle) is not str or not _HANDLE.fullmatch(handle):
        raise ContractError('invalid authorized observation reference')
    return identifier(handle)

@dataclass(frozen=True)
class AdmissionContext:
    operation: str
    mode: str
    baseline_id: str
    budget_id: str
    store_path: str
    duration_ms: int | None = None
    limit: int | None = None

@dataclass(frozen=True)
class AdmissionGrant:
    """Trusted registry resolution, not an externally deserialized request."""
    adapter: AuthorizedEvidenceAdapter
    request: EvidenceRequest
    claim_json: str

class AdmissionSession(Protocol):
    def resolve(self, handle: str) -> AdmissionGrant | None: ...
    def check(self, handle: str, stage: str) -> AuthorityDecision: ...

class AdmissionPort(Protocol):
    def session(self, context: AdmissionContext | ExactUseContext) -> ContextManager[AdmissionSession]: ...

@contextmanager
def scope(engine, operation, *, duration_ms=None, limit=None):
    if duration_ms is not None and (type(duration_ms) is not int or not 1<=duration_ms<=2**53-1):
        raise ContractError('invalid authorized operation duration')
    # Absence of port disables only the auxiliary path. Historic offline
    # fixtures retain their own preexisting (non-product) contract.
    if engine._admission_port is None or engine.mode.value not in ('SHADOW','ACTIVE'):
        yield None
        return
    context = AdmissionContext(operation,engine.mode.value,engine.baseline_id,
                               engine.budget_id,str(engine.store.path),duration_ms,limit)
    with engine._admission_port.session(context) as session:
        yield session


def require(session, handle, stage):
    from learning_evidence_adapter import AuthorityDecision
    validate_handle(handle)
    try:
        allowed=session is not None and session.check(handle,stage) is AuthorityDecision.ALLOW
    except Exception:
        allowed=False
    if not allowed:
        raise PermissionError('authorized_observation_unavailable')


def verify(session, handle):
    from learning_evidence_adapter import (AuthorizedEvidenceAdapter, EvidenceRequest,
                                          Verdict, Attestation, Decision)
    require(session,handle,'resolve')
    try:
        grant=session.resolve(handle)
    except Exception:
        raise PermissionError('authorized_observation_unavailable') from None
    if (type(grant) is not AdmissionGrant or type(grant.adapter) is not AuthorizedEvidenceAdapter
            or type(grant.request) is not EvidenceRequest or type(grant.claim_json) is not str):
        raise PermissionError('authorized_observation_unavailable')
    require(session,handle,'verify')
    claim=json.loads(grant.claim_json)
    if canonical(claim)!=grant.claim_json: raise ContractError('noncanonical authorized claim')
    decision=grant.adapter.verify(grant.request,claim)
    if type(decision) is not Decision: raise PermissionError('authorized_attestation_unavailable')
    a=decision.attestation
    if (type(a) is not Attestation or not (decision.verdict is Verdict.PASS or decision.verdict is Verdict.FAIL)
            or decision.verdict.value!=a.observed_result or not decision.integrity_verified
            or not decision.content_authorized or a.claim_json!=grant.claim_json
            or a.original_independence!='UNKNOWN' or a.reference_independence!='CONFIRMED'):
        raise PermissionError('authorized_attestation_unavailable')
    require(session,handle,'verified')
    record=json.loads(canonical(a.as_record()))
    check_safe(record)
    semantic.reference_family(record)
    return record


def stable(record):
    # Lease, verification time and receipt binding are per verification. The
    # immutable terminal event identity is NOT excluded.
    return {k:v for k,v in record.items() if k not in
            {'attestation_id','binding_digest','terminal_receipt_digest','verification_time_ns'}}


def identity(record):
    return PREFIX+digest([record['source_id'],record['experience_id'],record['experience_revision'],
                         record['evidence_ref'],record['claim_digest']])


def evidence(record, handle):
    check_safe(record); validate_handle(handle)
    if record.get('interface_version')!='cle-evidence/1.1':
        raise ContractError('unsupported auxiliary attestation version')
    aid=record['attestation_id']
    if aid!='attestation:'+digest({k:v for k,v in record.items() if k not in {'attestation_id','verification_time_ns'}}):
        raise ContractError('attestation identity mismatch')
    terminal={'binding_digest':record['binding_digest'],'source_id':record['source_id'],
              'mission_id':record['mission_id'],'experience_digest':record['experience_digest'],
              'terminal_event_seq':record['terminal_event_seq'],'terminal_event_digest':record['terminal_event_digest'],
              'operational_status':record['terminal_status']}
    if digest(terminal)!=record['terminal_receipt_digest'] or digest(json.loads(record['claim_json']))!=record['claim_digest']:
        raise ContractError('attestation receipt or claim binding mismatch')
    orig={'id':_evidence_key(record['source_id'],record['evidence_ref']['id']),'revision':record['evidence_ref']['revision']}
    body={'id':identity(record),'revision':1,'kind':'MATHEMATICAL',
          'access_class':'LEARNING_REDACTED','semantic_origins':record['semantic_origins'],
          'dependencies':[orig],'lesson_dependencies':[],'provenance':'KNOWN',
          'independence':'CONFIRMED','integrity_digest':record['artifact_digest'],
          'integrity_verified':True,'claim_digest':record['claim_digest'],
          'method_id':record['method_id'],'criterion_id':record['criterion_id'],
          'verification_records':[{'verifier_id':record['verifier_id'],'method_id':record['method_id'],
              'criterion_id':record['criterion_id'],'outcome':record['observed_result'],
              'independence':'CONFIRMED','policy_version':record['policy_version']}],
          'authorized_observation':{'version':VERSION,'handle':handle,'attestation':record,'state':'admitted'}}
    check_safe(body)
    return body


def proposal(body):
    a=body['authorized_observation']['attestation']; claim=json.loads(a['claim_json'])
    spec=policy.reference_spec(claim)
    if not spec or not spec[4](claim): raise ContractError('unsupported authorized claim')
    return {'memory_type':'semantic','domain':spec[0],'claim':claim,
            'applicability':{'assumptions':spec[1],'fixed':{},'varied':[],'validated_points':[],
                'unknown':[],'exclusions':[],'coverage':'exact_proposition','limits':['ground_proposition_only']},
            'evidence_refs':[{'id':body['id'],'revision':body['revision']}],'dependencies':[],
            'signals':{'novelty':'unknown','reusability':'low','uncertainty':'unknown'}}


def check_original(store,c,record):
    """Match immutable imported observations, never upgrade their status."""
    expkey=(record['experience_id'],record['experience_revision'])
    exp=store._get(c,'experience',expkey)
    origkey=(_evidence_key(record['source_id'],record['evidence_ref']['id']),record['evidence_ref']['revision'])
    orig=store._get(c,'evidence',origkey)
    if (exp is None or orig is None or store._latest(c,'experience',expkey[0])!=expkey[1]
            or store._latest(c,'evidence',origkey[0])!=origkey[1]
            or exp.get('source_id')!=record['source_id'] or exp.get('mission_id')!=record['mission_id']
            or exp.get('access_class')!='metadata_only' or exp.get('mission_status')!='UNKNOWN'
            or exp.get('epistemic_status')!='UNVERIFIED' or exp.get('action_status')!='SUCCEEDED'
            or exp.get('legacy') or not exp.get('complete') or exp.get('unresolved_evidence_ids')
            or exp.get('evidence_refs')!=[{'id':origkey[0],'revision':origkey[1]}]
            or exp.get('release_projection',{}).get('integrity_digest')!=record['experience_digest']
            or orig.get('release_source_id')!=record['source_id'] or orig.get('access_class')!='metadata_only'
            or orig.get('integrity_verified') is not False or orig.get('independence')!='UNKNOWN'
            or orig.get('claim_digest') is not None or orig.get('verification_records')!=[]
            or orig.get('semantic_origins')!=record['original_semantic_origins']
            or orig.get('integrity_digest')!=record['artifact_digest']
            or orig.get('unresolved_evidence_ids') or orig.get('dependencies') or orig.get('lesson_dependencies')
            or digest(orig.get('release_projection'))!=record['evidence_metadata_digest']):
        raise ContractError('authorized original mismatch or stale revision')
    return expkey,origkey


def current(store,c,body,session):
    envelope=body['authorized_observation']; record=envelope['attestation']; handle=envelope['handle']
    if envelope.get('state')!='admitted' or envelope.get('version')!=VERSION:
        raise PermissionError('authorized observation revoked')
    if body['revision']!=1 or store._latest(c,'evidence',body['id'])!=1:
        raise PermissionError('authorized observation stale or revoked')
    if canonical(body)!=canonical(evidence(record,handle)):
        raise ContractError('authorized record mismatch')
    live=verify(session,handle)
    if stable(live)!=stable(record): raise ContractError('authorized verification changed')
    expkey,origkey=check_original(store,c,live)
    require(session,handle,'eligible')
    return expkey,origkey,handle


def is_aux(body):
    return 'authorized_observation' in body or body.get('id','').startswith(PREFIX)


def require_journal_history(c):
    """Structural prerequisite for authorized profile use, not proof of adoption.

    Must execute under the host's protected read/transaction. The host still
    owns provenance, registered path/scope, integrity anchor and exclusivity.
    Existing fixture databases remain untouched and standalone-only.
    """
    if (c.execute("SELECT 1 FROM experience WHERE COALESCE(json_type(body,'$.release_projection'),'')<>'object' LIMIT 1").fetchone()
            or c.execute("SELECT 1 FROM evidence WHERE COALESCE(json_type(body,'$.release_projection'),'')<>'object' AND COALESCE(json_type(body,'$.authorized_observation'),'')<>'object' LIMIT 1").fetchone()
            or c.execute("""SELECT 1 FROM lesson l WHERE
                COALESCE(json_array_length(l.body,'$.evidence_refs'),-1)<>1
                OR NOT EXISTS(SELECT 1 FROM lesson_evidence le JOIN evidence e ON e.id=le.ev_id AND e.rev=le.ev_rev
                    WHERE le.id=l.id AND le.rev=l.rev AND substr(e.id,1,14)='authorized-ev:'
                    AND json_type(e.body,'$.authorized_observation')='object')
                OR NOT EXISTS(SELECT 1 FROM lesson_experience lx JOIN experience x ON x.id=lx.exp_id AND x.rev=lx.exp_rev
                    WHERE lx.id=l.id AND lx.rev=l.rev AND json_type(x.body,'$.release_projection')='object')
                LIMIT 1""").fetchone()):
        raise ContractError('fixture history forbidden in authorized admission store')
