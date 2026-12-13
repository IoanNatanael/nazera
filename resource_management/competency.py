"""Pure scoring of explicitly supplied, approved, exact-version profiles."""
from dataclasses import dataclass
from fractions import Fraction
from enum import Enum
from .contracts import (ContractError, ResourceKey, MODEL_KINDS, KnowledgeState,
                        MAX_SCORE, identifier, integer, hex_digest, require,
                        tuple_of, digest, ResourceDescriptor, ResourceVersion,
                        Observation, Unit, ReasonCode, VERSION, _identifiers,
                        _observation)


class ApprovalStatus(str, Enum):
    APPROVED = 'APPROVED'
    UNAPPROVED = 'UNAPPROVED'
    REVOKED = 'REVOKED'
    UNKNOWN = 'UNKNOWN'


class Compatibility(str, Enum):
    COMPATIBLE = 'COMPATIBLE'
    INCOMPATIBLE = 'INCOMPATIBLE'
    UNKNOWN = 'UNKNOWN'


@dataclass(frozen=True, slots=True)
class EvaluationSuite:
    suite_id: str
    version: str

    def __post_init__(self):
        identifier(self.suite_id, 'suite identity')
        identifier(self.version, 'suite version')


def _samples(items):
    tuple_of(items, tuple, 'sample counts')
    names = set()
    for item in items:
        if len(item) != 2:
            raise ContractError('sample count pair')
        name, count = item
        identifier(name, 'sample dimension')
        integer(count, 'sample count', 1)
        if name in names:
            raise ContractError('duplicate sample dimension')
        names.add(name)
    return tuple(sorted(items))


def _uncertainty(items):
    tuple_of(items, tuple, 'uncertainty observations')
    names = set()
    for item in items:
        if len(item) != 2:
            raise ContractError('uncertainty pair')
        name, observation = item
        identifier(name, 'uncertainty dimension')
        _observation(observation, Unit.BASIS_POINTS, 'uncertainty')
        if observation.knowledge_state not in (KnowledgeState.KNOWN, KnowledgeState.UNKNOWN):
            raise ContractError('uncertainty must be known or explicit UNKNOWN')
        if name in names:
            raise ContractError('duplicate uncertainty dimension')
        names.add(name)
    return tuple(sorted(items))


@dataclass(frozen=True, slots=True)
class CompetencyProfile:
    model: ResourceKey
    resource_version: ResourceVersion
    evaluation_suite: EvaluationSuite
    settings_digest: str
    profile_id: str
    scores: tuple[tuple[str, int], ...]
    sample_counts: tuple[tuple[str, int], ...]
    uncertainty: tuple[tuple[str, Observation], ...]
    approval_status: ApprovalStatus
    approval_ref: str | None
    evidence_references: tuple[str, ...]

    def __post_init__(self):
        require(self.model, ResourceKey, 'model')
        if self.model.kind not in MODEL_KINDS:
            raise ContractError('competency is model-specific')
        require(self.resource_version, ResourceVersion, 'resource version')
        require(self.evaluation_suite, EvaluationSuite, 'evaluation suite')
        hex_digest(self.settings_digest, 'settings digest')
        identifier(self.profile_id, 'profile id')
        require(self.approval_status, ApprovalStatus, 'approval status')
        if self.approval_ref is not None:
            identifier(self.approval_ref, 'approval reference')
        if self.approval_status in (ApprovalStatus.APPROVED, ApprovalStatus.REVOKED) and self.approval_ref is None:
            raise ContractError('approval reference required')
        object.__setattr__(self, 'scores', _dimensions(self.scores, False))
        object.__setattr__(self, 'sample_counts', _samples(self.sample_counts))
        object.__setattr__(self, 'uncertainty', _uncertainty(self.uncertainty))
        dimensions = {name for name, _ in self.scores}
        if dimensions != {name for name, _ in self.sample_counts} or dimensions != {name for name, _ in self.uncertainty}:
            raise ContractError('each scored dimension requires sample count and uncertainty')
        evidence = _identifiers(self.evidence_references, 'evidence references')
        if dimensions and not evidence:
            raise ContractError('original evaluation references required')
        object.__setattr__(self, 'evidence_references', evidence)

    def record(self):
        return {'version': VERSION, 'model': self.model,
                'resource_version': self.resource_version,
                'evaluation_suite': {'suite_id': self.evaluation_suite.suite_id,
                                     'version': self.evaluation_suite.version},
                'settings_digest': self.settings_digest, 'profile_id': self.profile_id,
                'scores': self.scores, 'sample_counts': self.sample_counts,
                'uncertainty': self.uncertainty, 'approval_status': self.approval_status.value,
                'approval_ref': self.approval_ref, 'evidence_references': self.evidence_references}

    def fingerprint(self):
        return digest(self.record())


def compatibility(profile, descriptor, required_suite):
    """Identity/configuration/suite compatibility only; not service eligibility."""
    require(profile, CompetencyProfile, 'profile')
    require(descriptor, ResourceDescriptor, 'descriptor')
    if required_suite is not KnowledgeState.UNKNOWN:
        require(required_suite, EvaluationSuite, 'required evaluation suite')
    if profile.model != descriptor.key:
        return Compatibility.INCOMPATIBLE
    if required_suite is not KnowledgeState.UNKNOWN and profile.evaluation_suite != required_suite:
        return Compatibility.INCOMPATIBLE
    if (descriptor.resource_version is not KnowledgeState.UNKNOWN and
            profile.resource_version != descriptor.resource_version):
        return Compatibility.INCOMPATIBLE
    if (descriptor.config_digest is not KnowledgeState.UNKNOWN and
            profile.resource_version.config_digest != descriptor.config_digest):
        return Compatibility.INCOMPATIBLE
    if (descriptor.settings_digest is not KnowledgeState.UNKNOWN and
            profile.settings_digest != descriptor.settings_digest):
        return Compatibility.INCOMPATIBLE
    if (required_suite is KnowledgeState.UNKNOWN or
            descriptor.resource_version is KnowledgeState.UNKNOWN or
            descriptor.config_digest is KnowledgeState.UNKNOWN or
            descriptor.settings_digest is KnowledgeState.UNKNOWN or
            descriptor.settings_revision is KnowledgeState.UNKNOWN):
        return Compatibility.UNKNOWN
    return Compatibility.COMPATIBLE


def _dimensions(items, weights):
    tuple_of(items, tuple, 'dimensions')
    seen = set()
    for item in items:
        if len(item) != 2:
            raise ContractError('dimension pair')
        name, value = item
        identifier(name, 'dimension')
        integer(value, 'weight/score basis points', 1 if weights else 0, MAX_SCORE)
        if name in seen:
            raise ContractError('duplicate dimension')
        seen.add(name)
    if weights and sum(v for _, v in items) != MAX_SCORE:
        raise ContractError('weights must total 10000 basis points')
    return tuple(sorted(items))


@dataclass(frozen=True, slots=True)
class WeightedScore:
    state: KnowledgeState
    numerator: int | None
    denominator: int | None
    reason: ReasonCode

    def __post_init__(self):
        require(self.state, KnowledgeState, 'score state')
        require(self.reason, ReasonCode, 'score reason')
        if self.state is KnowledgeState.KNOWN:
            if self.reason is not ReasonCode.APPROVED_EXACT_PROFILE:
                raise ContractError('known score reason')
            integer(self.numerator, 'numerator', high=MAX_SCORE**2)
            integer(self.denominator, 'denominator', 1, MAX_SCORE)
            if self.numerator > MAX_SCORE * self.denominator or Fraction(self.numerator, self.denominator).denominator != self.denominator:
                raise ContractError('invalid exact score')
        elif (self.state is not KnowledgeState.UNKNOWN or self.numerator is not None or self.denominator is not None
              or self.reason not in (ReasonCode.UNAPPROVED, ReasonCode.IDENTITY_MISMATCH, ReasonCode.SUITE_MISMATCH,
                                     ReasonCode.COMPATIBILITY_UNKNOWN, ReasonCode.MISSING_DIMENSION)):
            raise ContractError('unknown score must have no value and explicit reason')


def weighted_score(profile, descriptor, weights, *, required_suite, approved_profile_digests):
    """Exact rational score in basis points; approval set is host-supplied data.

    Does not authenticate the approval set or authorize a service. Missing scores,
    identity mismatch, and missing approval are UNKNOWN, never invented zero.
    """
    require(profile, CompetencyProfile, 'profile')
    require(descriptor, ResourceDescriptor, 'descriptor')
    weights = _dimensions(weights, True)
    tuple_of(approved_profile_digests, str, 'approved profile digests')
    for h in approved_profile_digests:
        hex_digest(h, 'approved digest')
    def unknown(reason):
        return WeightedScore(KnowledgeState.UNKNOWN, None, None, reason)
    result = compatibility(profile, descriptor, required_suite)
    if profile.approval_status is not ApprovalStatus.APPROVED or profile.fingerprint() not in approved_profile_digests:
        return unknown(ReasonCode.UNAPPROVED)
    if result is Compatibility.UNKNOWN:
        return unknown(ReasonCode.COMPATIBILITY_UNKNOWN)
    if result is Compatibility.INCOMPATIBLE:
        if required_suite is not KnowledgeState.UNKNOWN and profile.evaluation_suite != required_suite:
            return unknown(ReasonCode.SUITE_MISMATCH)
        return unknown(ReasonCode.IDENTITY_MISMATCH)
    scores = dict(profile.scores)
    if any(k not in scores for k, _ in weights):
        return unknown(ReasonCode.MISSING_DIMENSION)
    score = Fraction(sum(scores[k]*w for k, w in weights), MAX_SCORE)
    return WeightedScore(KnowledgeState.KNOWN, score.numerator, score.denominator, ReasonCode.APPROVED_EXACT_PROFILE)
