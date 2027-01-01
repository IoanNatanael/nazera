"""Read-only boundary between the operational journal and continuous learning.

The reader is trusted application code, not an LLM/tool response. The journal
owns redaction and immutable source IDs; this consumer rejects unsafe projections.
"""
from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass
from typing import Protocol

# Legacy offline fixture vocabulary; never the production wire schema.
SCHEMA = 'nazera.experience/1.0'
WIRE_SCHEMA = '1.0'
ERROR_TYPES = frozenset('REASONING_ERROR CALCULATION_ERROR TOOL_FAILURE INVALID_INPUT DATA_UNAVAILABLE PROVIDER_FAILURE RESOURCE_LIMIT VALIDATION_FAILURE ORCHESTRATION_ERROR POLICY_RESTRICTION UNKNOWN'.split())
ACTION_STATES = frozenset('SUCCEEDED FAILED UNKNOWN CANCELLED'.split())
MISSION_STATES = frozenset('COMPLETED PARTIAL FAILED ABORTED RUNNING UNKNOWN'.split())
EPISTEMIC_STATES = frozenset('UNVERIFIED SUPPORTED VALIDATED INCONCLUSIVE CONTESTED INVALIDATED'.split())
EVIDENCE_KINDS = frozenset('INSTRUMENTAL MATHEMATICAL EXPERIMENTAL DOCUMENTARY INDEPENDENT_VERIFICATION AI_OPINION HUMAN_OBSERVATION UNKNOWN'.split())
MEMORY_TYPES = frozenset('episodic semantic procedural negative metacognitive'.split())
ACCESS = frozenset({'LEARNING_REDACTED', 'RESTRICTED', 'UNKNOWN'})
PROVENANCE = frozenset({'KNOWN', 'PARTIAL', 'UNKNOWN'})
INDEPENDENCE = frozenset({'CONFIRMED', 'PARTIAL', 'DEPENDENT', 'UNKNOWN'})
ID = re.compile(r'[A-Za-z0-9][A-Za-z0-9_.:-]{0,159}\Z')
HEX = re.compile(r'[0-9a-f]{64}\Z')
# Defense in depth, NOT a complete secret/PII detector. No raw artifacts/prompt
# fields are accepted. Producer must authorize/redact every exported value.
# Explicit provider-token shapes, conservatively length-bounded to preserve
# ordinary short labels; underscore is a separator for composite IDs.
SECRET = re.compile(r'(?i)(?:\b(?:api[_ -]?key|authorization|password|access[_ -]?token|client[_ -]?secret|credential)\s*[:=]\s*\S+|\bbearer\s+\S+|\bsk-[a-z0-9_-]{12,}|\bAIza[a-z0-9_-]{20,}|\bgh[pousr]_[a-z0-9]{15,}|-----BEGIN [A-Z ]*PRIVATE KEY-----|'
                    r'(?<![a-z0-9])(?:nvapi-[a-z0-9_-]{20,}|gsk_[a-z0-9]{20,}|hf_[a-z0-9]{20,}|xapp-[a-z0-9-]{20,}))')
FORBIDDEN_KEYS = frozenset({'raw_prompt','prompt','raw_output','headers','authorization','api_key','password','credentials','token','secret','artifact_path','path','command','code'})

class ContractError(ValueError):
    pass


def canonical(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False, allow_nan=False, separators=(',', ':'))


def digest(value):
    return hashlib.sha256(canonical(value).encode('utf-8')).hexdigest()


def identifier(value):
    if not isinstance(value, str) or not ID.fullmatch(value) or SECRET.search(value):
        raise ContractError('invalid identifier')
    return value


def revision(value):
    if type(value) is not int or not 1 <= value <= 2**31-1:
        raise ContractError('invalid revision')
    return value


def ref(value):
    if not isinstance(value, dict) or set(value) != {'id','revision'}:
        raise ContractError('invalid revision reference')
    return identifier(value['id']), revision(value['revision'])


def check_safe(value, *, depth=0):
    if depth > 12:
        raise ContractError('projection too deep')
    if isinstance(value, dict):
        if len(value) > 100:
            raise ContractError('projection too wide')
        for k, v in value.items():
            if not isinstance(k,str) or len(k)>160 or k.lower() in FORBIDDEN_KEYS or SECRET.search(k):
                raise ContractError('unsafe projection field')
            check_safe(v, depth=depth+1)
    elif isinstance(value,list):
        if len(value)>500:
            raise ContractError('projection too long')
        for v in value:
            check_safe(v,depth=depth+1)
    elif isinstance(value,str):
        if len(value)>8000 or SECRET.search(value):
            raise ContractError('unsafe projection value')
    elif value is not None and type(value) not in (int,float,bool):
        raise ContractError('not JSON')
    try:
        encoded=canonical(value)
    except (ValueError,TypeError,OverflowError) as exc:
        raise ContractError('invalid JSON') from exc
    if len(encoded.encode('utf-8')) > 256_000:
        raise ContractError('projection too large')


def fields(obj, required, optional=()):
    if not isinstance(obj,dict) or not set(required)<=set(obj) or set(obj)-set(required)-set(optional):
        raise ContractError('missing or unknown fields')


def enum(v, values):
    if not isinstance(v,str) or v not in values:
        raise ContractError('unknown enumeration')


def list_refs(items):
    if not isinstance(items,list):
        raise ContractError('references must be a list')
    values=[ref(x) for x in items]
    if len(set(values))!=len(values):
        raise ContractError('duplicate references')
    return values


def experience_id(source_id, mission_id, started_event_seq):
    identifier(source_id); identifier(mission_id)
    if type(started_event_seq) is not int or started_event_seq<1:
        raise ContractError('invalid start sequence')
    return 'exp:'+digest([source_id,mission_id,started_event_seq])


def _validate_fixture_evidence(e):
    check_safe(e)
    fields(e, ('id','revision','kind','access_class','semantic_origins','dependencies','lesson_dependencies','provenance','independence','integrity_digest','integrity_verified','claim_digest','method_id','criterion_id','verification_records'), ('physical_origin','artifact_ref','source_data_ids','producer_id','created_at'))
    identifier(e['id']); revision(e['revision']); enum(e['kind'],EVIDENCE_KINDS); enum(e['access_class'],ACCESS)
    if e['access_class']!='LEARNING_REDACTED':
        raise ContractError('evidence not authorized for learning')
    enum(e['provenance'],PROVENANCE); enum(e['independence'],INDEPENDENCE)
    for key in ('semantic_origins','source_data_ids'):
        if key not in e: continue
        if not isinstance(e[key],list) or len(set(map(identifier,e[key])))!=len(e[key]):
            raise ContractError('invalid origin list')
    list_refs(e['dependencies']); list_refs(e['lesson_dependencies'])
    for key in ('integrity_digest','claim_digest'):
        if e[key] is not None and (not isinstance(e[key],str) or not HEX.fullmatch(e[key])):
            raise ContractError('invalid digest')
    if type(e['integrity_verified']) is not bool or e['integrity_verified'] and e['integrity_digest'] is None:
        raise ContractError('invalid integrity declaration')
    for key in ('physical_origin','artifact_ref','producer_id','method_id','criterion_id'):
        if e.get(key) is not None: identifier(e[key])
    if not isinstance(e['verification_records'],list):
        raise ContractError('invalid verification records')
    for v in e['verification_records']:
        fields(v,('verifier_id','method_id','criterion_id','outcome','independence'),('policy_version','artifact_ref'))
        for k in ('verifier_id','method_id','criterion_id'): identifier(v[k])
        enum(v['outcome'], {'PASS','FAIL','UNKNOWN'}); enum(v['independence'],INDEPENDENCE)
    return e


def _validate_fixture_experience(e, source_id):
    check_safe(e)
    fields(e, ('schema_version','source_id','mission_id','id','revision','started_event_seq','terminal_event_seq','action_status','mission_status','epistemic_status','causes','legacy','complete','access_class','evidence_refs','context','execution','resources'), ('created_at','action_id','action_fingerprint','observations','contradiction_refs','supersedes'))
    if e['schema_version']!=SCHEMA or e['source_id']!=source_id:
        raise ContractError('incompatible schema or source')
    if e['id']!=experience_id(source_id,e['mission_id'],e['started_event_seq']):
        raise ContractError('experience identity mismatch')
    revision(e['revision'])
    seq=e['terminal_event_seq']
    if seq is not None and (type(seq) is not int or seq<=e['started_event_seq']):
        raise ContractError('invalid terminal event')
    if seq is None and e['action_status']!='UNKNOWN':
        raise ContractError('no terminal event for resolved action')
    enum(e['action_status'],ACTION_STATES); enum(e['mission_status'],MISSION_STATES); enum(e['epistemic_status'],EPISTEMIC_STATES)
    if type(e['legacy']) is not bool or type(e['complete']) is not bool:
        raise ContractError('invalid completeness flag')
    if e['access_class']!='LEARNING_REDACTED':
        raise ContractError('experience not authorized for learning')
    if not isinstance(e['causes'],list): raise ContractError('invalid causes')
    for c in e['causes']:
        fields(c,('type','certainty'),('original_error_id','detail_code'))
        enum(c['type'],ERROR_TYPES); enum(c['certainty'],{'CONFIRMED','PROBABLE','UNKNOWN'})
        for k in ('original_error_id','detail_code'):
            if c.get(k) is not None: identifier(c[k])
    list_refs(e['evidence_refs'])
    for key in ('context','execution','resources'):
        if not isinstance(e[key],dict): raise ContractError('invalid context')
    for key in ('action_id','action_fingerprint'):
        if e.get(key) is not None: identifier(e[key])
    return e


def validate_evidence(e):
    """Validate the public release projection or the legacy offline fixture."""
    if isinstance(e,dict) and ('evidence_id' in e or 'schema_version' in e):
        from .release_reader import _raw_evidence
        _raw_evidence(e,identifier(e.get('evidence_id')))
        return e
    return _validate_fixture_evidence(e)


def validate_experience(e,source_id):
    """Validate wire schema 1.0 without inventing fields absent in the producer."""
    if isinstance(e,dict) and ('experience_id' in e or e.get('schema_version')==WIRE_SCHEMA):
        from .release_reader import _raw_experience
        _raw_experience(e,source_id)
        return e
    return _validate_fixture_experience(e,source_id)


@dataclass(frozen=True)
class Page:
    """Internal/offline fixture page; not the Shared Experience Contract wire format."""
    source_id: str
    after: str | None
    next_cursor: str | None
    experiences: tuple[dict,...]
    evidence: tuple[dict,...] = ()


class ExperienceReader(Protocol):
    """Public v0.12.3 reader. Opaque cursor; evidence resolved separately."""
    source_id: str
    def read_after(self, cursor: str | None = None, limit: int = 100) -> dict: ...
    def get_experience(self, experience_id: str, revision: int | None = None) -> dict | None: ...
    def get_evidence(self, evidence_id: str, revision: int = 1) -> dict | None: ...
