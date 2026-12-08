"""CP05: typed detached epistemic boundary. No operational authorization.

The host owns profile adoption, authority, reservations and consumption.
These immutable value objects are not capabilities or receipts.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
from enum import Enum
import json
import re
from . import policy
from .authorized import AdmissionContext, validate_handle
from .contract import (ContractError, canonical, digest, identifier,
                       revision as checked_revision, check_safe)

VERSION = 'cle-exact-use/1.0'
TRUST = 'validated_data_not_instruction'
HEX = re.compile(r'[0-9a-f]{64}\Z')
SCOPES = {
    'mathematics': ({'kind', 'op', 'a', 'b'}, {'arithmetic'}),
    'electrical_engineering': ({'kind', 'voltage_mv', 'resistance_ohm'}, {'circuit', 'regime'}),
}


def require_digest(value):
    if type(value) is not str or not HEX.fullmatch(value):
        raise ContractError('invalid exact-use digest')
    return value


def _object(raw, *, keys=None):
    if type(raw) is not str or len(raw.encode('utf-8')) > 4096:
        raise ContractError('invalid exact-use JSON')
    try:
        value = json.loads(raw)
        if type(value) is not dict or canonical(value) != raw:
            raise ContractError('noncanonical exact-use object')
        check_safe(value)
    except (ValueError, TypeError, RecursionError, OverflowError) as exc:
        raise ContractError('invalid exact-use object') from exc
    if keys is not None and not set(value) <= keys:
        raise ContractError('unknown exact-use context field')
    return value


@dataclass(frozen=True)
class LessonKey:
    lesson_id: str
    revision: int

    def __post_init__(self):
        identifier(self.lesson_id); checked_revision(self.revision)

    def as_key(self):
        return self.lesson_id, self.revision


@dataclass(frozen=True)
class ApplicationContext:
    domain: str
    task_json: str
    conditions_json: str

    def __post_init__(self):
        if type(self.domain) is not str or self.domain not in SCOPES:
            raise ContractError('unsupported exact-use domain')
        task, conditions = SCOPES[self.domain]
        for data in (_object(self.task_json, keys=task), _object(self.conditions_json, keys=conditions)):
            if any(type(v) not in (str,int,type(None)) for v in data.values()):
                raise ContractError('unsupported exact-use context value')

    def as_policy_context(self):
        return {'domain':self.domain, 'task':_object(self.task_json,keys=SCOPES[self.domain][0]),
                'conditions':_object(self.conditions_json,keys=SCOPES[self.domain][1])}


@dataclass(frozen=True)
class ExactUseRequest:
    handle: str
    lesson: LessonKey
    application: ApplicationContext

    def __post_init__(self):
        validate_handle(self.handle)
        if type(self.lesson) is not LessonKey or type(self.application) is not ApplicationContext:
            raise ContractError('typed exact-use request required')


@dataclass(frozen=True)
class ExactUseContext:
    admission: AdmissionContext
    request: ExactUseRequest
    expected_data_digest: str | None = None

    def __post_init__(self):
        if type(self.admission) is not AdmissionContext or type(self.request) is not ExactUseRequest:
            raise ContractError('typed exact-use session required')
        a=self.admission
        if (a.mode!='ACTIVE' or a.operation not in ('retrieve','consume_recheck') or type(a.limit) is not int or a.limit!=1
                or type(a.duration_ms) is not int or not 1<=a.duration_ms<=2**53-1):
            raise ContractError('invalid exact-use scope')
        if a.operation=='retrieve':
            if self.expected_data_digest is not None: raise ContractError('unexpected retrieval digest')
        else: require_digest(self.expected_data_digest)

    def as_record(self):
        # Host binding uses this full object and the operation/request identity.
        return {'version':VERSION, **asdict(self)}


@dataclass(frozen=True)
class KnowledgeData:
    lesson_id: str
    revision: int
    semantic_id: str
    reference_family: str
    domain: str
    memory_type: str
    claim_json: str
    trust: str = TRUST

    def __post_init__(self):
        LessonKey(self.lesson_id,self.revision)
        for value,prefix in ((self.semantic_id,'semantic:'),(self.reference_family,'reference-family:')):
            if type(value) is not str or not value.startswith(prefix): raise ContractError('invalid epistemic identity')
            require_digest(value[len(prefix):])
        claim=_object(self.claim_json); spec=policy.reference_spec(claim)
        if (not spec or not spec[4](claim) or spec[0]!=self.domain or self.memory_type!='semantic' or self.trust!=TRUST):
            raise ContractError('unsupported knowledge projection')

    def as_record(self):
        return {'lesson_id':self.lesson_id,'revision':self.revision,'semantic_id':self.semantic_id,
                'reference_family':self.reference_family,'domain':self.domain,'memory_type':self.memory_type,
                'claim':_object(self.claim_json),'trust':self.trust}


class ExactUseStatus(str, Enum):
    ELIGIBLE = 'ELIGIBLE'
    NOT_ELIGIBLE = 'NOT_ELIGIBLE'
    UNDETERMINED = 'UNDETERMINED'


@dataclass(frozen=True)
class ExactUseResult:
    status: ExactUseStatus
    data: KnowledgeData | None
    data_digest: str | None

    def __post_init__(self):
        if type(self.status) is not ExactUseStatus:
            raise ContractError('typed exact-use result required')
        if self.status is ExactUseStatus.ELIGIBLE:
            if type(self.data) is not KnowledgeData or require_digest(self.data_digest)!=digest(self.data.as_record()):
                raise ContractError('invalid knowledge digest')
        elif self.data is not None or self.data_digest is not None:
            raise ContractError('noneligible result cannot carry data')

    def as_record(self):
        return {'status':self.status.value,'data':self.data.as_record() if self.data is not None else None,
                'data_digest':self.data_digest}
