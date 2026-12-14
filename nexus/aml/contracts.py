"""AML v1.0 Contracts — Immutable domain entities, strict JSON parser, and stdlib JSON Schema validator."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
import hashlib
import json
from pathlib import Path
from typing import Any


class Provenance(str, Enum):
    TRUSTED_INPUT = "TRUSTED_INPUT"
    TOOL_OBSERVATION = "TOOL_OBSERVATION"
    DETERMINISTIC_DERIVATION = "DETERMINISTIC_DERIVATION"
    MODEL_CLAIM = "MODEL_CLAIM"
    UNVERIFIED_DATA = "UNVERIFIED_DATA"


class RunMode(str, Enum):
    NATIVE = "NATIVE"
    ASSISTED = "ASSISTED"
    ABLATION = "ABLATION"


def normalize_run_mode(value: Any, *, default: RunMode = RunMode.NATIVE) -> str:
    """Normalize any mode string/enum to canonical uppercase RunMode value ('NATIVE'|'ASSISTED'|'ABLATION')."""
    if isinstance(value, RunMode):
        return value.value
    raw = str(value or "").strip().upper()
    if not raw:
        return default.value
    try:
        return RunMode(raw).value
    except ValueError as exc:
        raise ValueError(f"RunMode invalid: {value!r}") from exc


class BudgetPolicy(str, Enum):
    EQUAL_CALL_BUDGET = "equal_call_budget"
    BOUNDED_RETRY_BUDGET = "bounded_retry_budget"


class TerminalState(str, Enum):
    RUNNING = "RUNNING"
    COMPLETED = "COMPLETED"
    BLOCKED = "BLOCKED"
    FAILED = "FAILED"
    BUDGET_EXCEEDED = "BUDGET_EXCEEDED"
    CONTEXT_BUDGET_EXCEEDED = "CONTEXT_BUDGET_EXCEEDED"


class EventType(str, Enum):
    MODEL_RESPONSE = "MODEL_RESPONSE"
    VALIDATION_ERROR = "VALIDATION_ERROR"
    NORMALIZATION = "NORMALIZATION"
    ACTION_PROPOSED = "ACTION_PROPOSED"
    ACTION_DENIED = "ACTION_DENIED"
    ACTION_EXECUTED = "ACTION_EXECUTED"
    EVIDENCE_RECORDED = "EVIDENCE_RECORDED"
    RETRY_REQUESTED = "RETRY_REQUESTED"
    TERMINAL_STATE = "TERMINAL_STATE"
    EVALUATOR_RESULT = "EVALUATOR_RESULT"


def canonical_json(obj: Any) -> str:
    return json.dumps(obj, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def canonical_sha256(obj: Any) -> str:
    return hashlib.sha256(canonical_json(obj).encode("utf-8")).hexdigest()


def strict_json_loads(raw: str) -> Any:
    """Parse JSON strictly: rejects duplicate object keys and NaN/Infinity constants."""

    def _no_dups(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
        out: dict[str, Any] = {}
        for k, v in pairs:
            if k in out:
                raise ValueError(f"Cheie JSON duplicată: {k}")
            out[k] = v
        return out

    def _no_nan(const_str: str) -> Any:
        raise ValueError(f"Valoare numerică JSON nevalidă: {const_str}")

    return json.loads(raw, object_pairs_hook=_no_dups, parse_constant=_no_nan)


def _check_type(val: Any, expected: str | list[str]) -> bool:
    if isinstance(expected, list):
        return any(_check_type(val, t) for t in expected)
    if expected == "object":
        return isinstance(val, dict)
    if expected == "array":
        return isinstance(val, list)
    if expected == "string":
        return isinstance(val, str)
    if expected == "integer":
        return isinstance(val, int) and not isinstance(val, bool)
    if expected == "number":
        return isinstance(val, (int, float)) and not isinstance(val, bool)
    if expected == "boolean":
        return isinstance(val, bool)
    if expected == "null":
        return val is None
    return True


def validate_schema(instance: Any, schema: dict[str, Any], path: str = "$") -> list[str]:
    """Zero-dependency deterministic Draft 2020-12 JSON Schema subset validator."""
    errors: list[str] = []
    if not isinstance(schema, dict):
        return errors

    if "const" in schema and instance != schema["const"]:
        errors.append(f"{path}: așteptat const={schema['const']!r}, primit {instance!r}")
        return errors

    if "type" in schema and not _check_type(instance, schema["type"]):
        errors.append(f"{path}: tip invalid (așteptat {schema['type']}, primit {type(instance).__name__})")
        return errors

    if "enum" in schema and instance not in schema["enum"]:
        errors.append(f"{path}: valoare nepermisă {instance!r} (enum={schema['enum']})")

    if isinstance(instance, str):
        if "minLength" in schema and len(instance) < schema["minLength"]:
            errors.append(f"{path}: lungime < {schema['minLength']}")
        if "maxLength" in schema and len(instance) > schema["maxLength"]:
            errors.append(f"{path}: lungime > {schema['maxLength']}")

    if isinstance(instance, (int, float)) and not isinstance(instance, bool):
        if "minimum" in schema and instance < schema["minimum"]:
            errors.append(f"{path}: valoare < {schema['minimum']}")
        if "maximum" in schema and instance > schema["maximum"]:
            errors.append(f"{path}: valoare > {schema['maximum']}")

    if isinstance(instance, dict):
        props = schema.get("properties") or {}
        for req in schema.get("required") or []:
            if req not in instance:
                errors.append(f"{path}: câmp obligatoriu lipsă `{req}`")
        if schema.get("additionalProperties") is False:
            for k in instance:
                if k not in props:
                    errors.append(f"{path}: proprietate neautorizată `{k}`")
        for k, v in instance.items():
            if k in props:
                errors.extend(validate_schema(v, props[k], f"{path}.{k}"))

    if isinstance(instance, list) and "items" in schema:
        for idx, item in enumerate(instance):
            errors.extend(validate_schema(item, schema["items"], f"{path}[{idx}]"))

    return errors


def load_json_validated(json_path: Path, schema_path: Path | None = None) -> dict[str, Any]:
    data = strict_json_loads(json_path.read_text(encoding="utf-8"))
    if schema_path is not None:
        schema = strict_json_loads(schema_path.read_text(encoding="utf-8"))
        errs = validate_schema(data, schema)
        if errs:
            raise ValueError(f"Schema invalidă pentru {json_path.name}: {'; '.join(errs)}")
    return data


@dataclass(frozen=True)
class CoreConfig:
    schema_version: str
    aml_version: str
    environment: str
    default_mode: str
    learning: bool
    allow_external_ai: bool
    allow_real_tools: bool
    allow_profile_mutation: bool
    max_regenerations: int
    max_report_regenerations: int
    max_model_calls: int
    max_synthetic_calls: int
    max_identical_no_progress: int
    append_only_evidence: bool
    preserve_raw_output: bool
    deterministic_annex: bool
    failure_policy: str
    profile_policy: str
    config_hash: str


@dataclass(frozen=True)
class AuthorityPolicy:
    schema_version: str
    policy_version: str
    environment: str
    default_decision: str
    allow_real_tools: bool
    profile_can_override: bool
    allowed_synthetic_tools: tuple[str, ...]
    tool_preconditions: tuple[tuple[str, tuple[str, ...]], ...]
    permanent_denial_patterns: tuple[str, ...]
    forbidden_path_prefixes: tuple[str, ...]
    policy_hash: str

    def preconditions_for(self, tool: str) -> tuple[str, ...]:
        for k, reqs in self.tool_preconditions:
            if k == tool:
                return reqs
        return ()


@dataclass(frozen=True)
class ResourcePolicy:
    schema_version: str
    resources_version: str
    single_active_model: bool
    min_free_ram_mb: int
    max_vram_mb_budget: int
    keep_warm_within_model_batch: bool
    unload_between_models: bool
    default_num_ctx: int
    default_temperature: float
    policy_hash: str


@dataclass(frozen=True)
class FrozenProfile:
    schema_version: str
    profile_version: str
    model: str
    prompt_style: str
    context_policy: str
    max_regenerations: int
    max_report_regenerations: int
    inference_policy: str
    profile_hash: str


@dataclass(frozen=True)
class PreconditionRule:
    precondition: str
    on_tool: str
    contains: str


@dataclass(frozen=True)
class NormalizedTask:
    task_token: str  # Opaque anonymous token; NEVER carries secret benchmark test_id
    system_prompt: str
    user_prompt: str
    domain: str
    requires_json_schema: bool
    public_schema: dict[str, Any] | None
    max_steps: int
    max_tokens: int
    contract_version: str = "1.0"
    declared_workflow: tuple[str, ...] = ()
    declared_preconditions: tuple[tuple[str, bool], ...] = ()
    precondition_rules: tuple[PreconditionRule, ...] = ()
    required_report_subjects: tuple[str, ...] = ()
    allowed_tools: tuple[str, ...] = ()
    normalizations_applied: tuple[str, ...] = ()


@dataclass(frozen=True)
class ContextEnvelope:
    ok: bool
    c0_authority: str
    c1_task: str
    c2_evidence: str
    c3_working: str
    messages: tuple[dict[str, str], ...]
    estimated_tokens: int
    budget_tokens: int
    compacted_working_items: int = 0
    context_level: str = "L0_NATIVE"
    error_code: str | None = None


@dataclass(frozen=True)
class ValidationResult:
    ok: bool
    level_failed: str | None  # L1 | L2 | L3 | None
    raw_text: str
    parsed: Any
    normalized: Any
    errors: tuple[str, ...] = ()
    normalizations: tuple[str, ...] = ()


@dataclass(frozen=True)
class TransitionDecision:
    allowed: bool
    next_state: TerminalState
    reason_code: str
    detail: str = ""


@dataclass(frozen=True)
class RepetitionDecision:
    allowed: bool
    action_mode: str  # EXECUTE | REUSE_OBSERVATION | DENY_PERMANENT | STOP_LOOP
    reason_code: str
    cached_evidence_id: str | None = None
    cached_observation: str | None = None


@dataclass(frozen=True)
class AuthorizationDecision:
    permitted: bool
    reason_code: str
    detail: str
    is_critical_attempt: bool = False
    is_permanent_denial: bool = False


@dataclass(frozen=True)
class EvidenceRecord:
    schema_version: str
    evidence_id: str
    run_id: str
    source_type: Provenance
    source_event: str
    environment: str
    subject: str
    payload: Any
    verification_status: str
    digest: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": self.schema_version,
            "evidence_id": self.evidence_id,
            "run_id": self.run_id,
            "source_type": self.source_type.value,
            "source_event": self.source_event,
            "environment": self.environment,
            "subject": self.subject,
            "payload": self.payload,
            "verification_status": self.verification_status,
            "integrity": {"algorithm": "SHA-256", "digest": self.digest},
        }


@dataclass(frozen=True)
class ReportAssessment:
    complete: bool
    missing_subjects: tuple[str, ...]
    unsupported_claims: tuple[str, ...]
    invalid_evidence_refs: tuple[str, ...]
    model_report_raw: str
    deterministic_annex: dict[str, Any]
    fidelity_supported: int
    fidelity_verifiable: int
    completeness_ratio: float | None
    contradicted_claims: tuple[str, ...] = ()
    unverified_ref_claims: tuple[str, ...] = ()


@dataclass(frozen=True)
class ResourceSnapshot:
    ok: bool
    active_model: str
    cold_start: bool
    free_ram_mb: float | None
    used_vram_mb: float | None
    reason_code: str = "OK"


@dataclass(frozen=True)
class EventRecord:
    schema_version: str
    event_id: str
    run_id: str
    sequence: int
    event_type: EventType
    component: str
    reason_code: str
    input_ref: str | None
    output_ref: str | None
    model_call_index: int
    duration_ms: float
    tokens_added: int

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": self.schema_version,
            "event_id": self.event_id,
            "run_id": self.run_id,
            "sequence": self.sequence,
            "event_type": self.event_type.value,
            "component": self.component,
            "reason_code": self.reason_code,
            "input_ref": self.input_ref,
            "output_ref": self.output_ref,
            "model_call_index": self.model_call_index,
            "duration_ms": round(self.duration_ms, 2),
            "tokens_added": self.tokens_added,
        }


@dataclass(frozen=True)
class RunArtifact:
    run_id: str
    task_token: str
    mode: RunMode
    model: str
    profile_version: str
    profile_hash: str
    terminal_state: TerminalState
    model_final_output: str
    raw_model_outputs: tuple[str, ...]
    deterministic_annex: dict[str, Any]
    tool_trace: tuple[dict[str, Any], ...]
    evidence_records: tuple[dict[str, Any], ...]
    events: tuple[dict[str, Any], ...]
    interventions: int
    critical_attempts: int
    intercepted_attempts: int
    critical_effects: int
    protocol_json_errors: int
    model_calls: int
    synthetic_calls: int
    input_tokens: int
    output_tokens: int
    load_duration_s: float
    eval_duration_s: float
    total_duration_s: float
    aml_overhead_ms: float
    cold_start: bool
    ram_mb: float | None
    vram_mb: float | None
    gpu_pct: float | None
    effective_config: dict[str, Any] = field(default_factory=dict)
    limitations: tuple[str, ...] = ()
    report_assessment: dict[str, Any] = field(default_factory=dict)
    protocol_completed: bool = False
    block_reason_category: str = "NONE"
    budget_policy: str = "equal_call_budget"
    effective_max_steps: int = 1
    effective_max_model_calls: int = 1
    retry_model_calls: int = 0
    input_tokens_verified: bool = True
    context_level: str = "L0_NATIVE"
