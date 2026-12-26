"""NZ396 — offline evidence projection only, no Gitleaks execution or parser
for its raw output. Dependency: unchanged NZ380 product_security_gate.

This interface accepts ONLY pre-redacted, closed typed synthetic records and
separate trusted host-owned witnesses. There is deliberately no report-file,
stdout/stderr, Git, process, path/flag, scanner invocation, network, export,
review or admission API. Raw report sanitization and actual host witnessing
are future, separately approved work; a match here is not authenticity,
provenance, physical isolation, complete real history or cleanup proof.

The two candidate identity pins below are from GITLEAKS-8.30.1-ELIGIBILITY-LOCK:
reported Windows executable bytes and exact tagged TOML source respectively.
The archive digest is NOT an executable digest. No claim that the executable
was derived from that archive or its embedded rules equal the tagged TOML.
The synthetic independent RuleWitness must positively bind effective rules
to the exact approved source, with zero overrides/ignore/baseline controls.
Other binary/rule combinations are not eligible in this fixture.

Each finding uses an ordinal + local rule alias ONLY. The host-owned separate
OpaqueRegistry assigns independent opaque local identifiers and severity is
specified by the approved synthetic rule-alias inventory. No secret-derived
ID/fingerprint, filename, commit text, email, URI or scanner metadata accepted.
The report digest covers only closed redacted metadata, never raw evidence.
Matching typed receipts cannot prove independent real ID generation or that
a raw scanner report was safely transformed. No persistent consumed-run
registry: pure projection is repeatable and has no execution/replay effect.
"""
from dataclasses import asdict, dataclass
import hashlib
import json

import product_security_gate as gate

CHECK = "SECRETS"
TOOL = "GITLEAKS"
VERSION = "8.30.1"
SCOPE = "GIT_HISTORY"
CANDIDATE_EXE_SHA256 = "17157e2ee8b76fc8b1d8bee607a250e34b8a8023c8bc81822d4b5ee4d78fcb7c"
TAGGED_RULES_SHA256 = "e163e53b9e7e8a8511e77271e2b323ed057759542a6d988258afe3a1fa329caf"
OUTCOMES = ("COMPLETE","FAILED","UNAVAILABLE","TIMEOUT","STOPPED","UNKNOWN","NOT_RUN")
DIAGNOSTICS = frozenset(("INVALID_EVIDENCE","EVIDENCE_BINDING","LIMIT",
    "EXECUTION_UNKNOWN","TOOL_FAILURE","TOOL_UNAVAILABLE","TIMEOUT","STOPPED",
    "NOT_RUN","CLEANUP_UNKNOWN","COVERAGE_UNKNOWN","COVERAGE_INCOMPLETE",
    "RULES_UNVERIFIED","RULE_BINDING","IDENTIFIERS_UNVERIFIED","EXIT_CONTRADICTION",
    "ADMISSION_STOP","COMPLETE","FINDINGS"))


@dataclass(frozen=True, slots=True)
class Binding:
    schema: int
    run_id: str
    execution_id: str
    repository_id: str
    base_sha: str
    candidate_sha: str
    inventory_sha256: str
    manifest_sha256: str
    approval_id: str
    check_id: str
    tool: str
    version: str
    scope: str
    executable_sha256: str
    rules_sha256: str
    coverage_sha256: str


@dataclass(frozen=True, slots=True)
class RedactedFinding:
    ordinal: int
    rule_id: str


@dataclass(frozen=True, slots=True)
class RedactedResult:
    binding: Binding
    finding_count: int
    findings: tuple[RedactedFinding, ...]


@dataclass(frozen=True, slots=True)
class HostExecution:
    binding: Binding
    witness_id: str
    outcome: str
    start_state: str
    exit_code: int | None
    duration_ms: int | None
    rss_bytes: int | None
    output_bytes: int | None  # canonical safe metadata, not raw stdout/report
    redacted_sha256: str | None


@dataclass(frozen=True, slots=True)
class RuleAlias:
    rule_id: str
    severity: str


@dataclass(frozen=True, slots=True)
class RuleWitness:
    binding: Binding
    witness_id: str
    observed_version: str
    observed_executable_sha256: str
    effective_rules_sha256: str
    tagged_source_sha256: str
    source: str
    overrides: int | None
    ignores: int | None
    baselines: int | None
    diagnostics_enabled: bool | None
    aliases: tuple[RuleAlias, ...]


@dataclass(frozen=True, slots=True)
class HistoryWitness:
    binding: Binding
    witness_id: str
    observed_inventory_sha256: str | None
    observed_coverage_sha256: str | None
    units_checked: int | None
    bytes_checked: int | None
    all_approved_refs: bool | None
    shallow: bool | None
    partial: bool | None
    missing_units: int | None
    skipped_units: int | None
    lazy_fetch_disabled: bool | None
    git_config_locked: bool | None
    hooks_disabled: bool | None
    egress_denied: bool | None


@dataclass(frozen=True, slots=True)
class CleanupWitness:
    binding: Binding
    witness_id: str
    disposition: str  # VERIFIED_IDLE, NOT_CLEAN or UNKNOWN


@dataclass(frozen=True, slots=True)
class OpaqueEntry:
    ordinal: int
    rule_id: str
    local_id: str


@dataclass(frozen=True, slots=True)
class OpaqueRegistry:
    binding: Binding
    witness_id: str
    redacted_sha256: str
    source: str  # HOST_ASSIGNED_OPAQUE, asserted by separate trusted fixture
    entries: tuple[OpaqueEntry, ...]


@dataclass(frozen=True, slots=True)
class Projection:
    observation: gate.Observation
    diagnostic: str  # fixed small enum; not scanner text, not authority


class _Invalid(ValueError):
    def __init__(self, code):
        self.code = code if type(code) is str and code in DIAGNOSTICS else "INVALID_EVIDENCE"
        super().__init__(self.code)


def _require(ok, code="INVALID_EVIDENCE"):
    if not ok:
        raise _Invalid(code)


def _enum(value, choices):
    return type(value) is str and value in choices


def _integer(value, lo, hi):
    return type(value) is int and lo <= value <= hi


def _flag(value):
    return value is None or type(value) is bool


def _pin(value):
    return gate._pin(value)


def _id(value):
    return gate._identifier(value)


def _eq(value, expected):
    return type(value) is type(expected) and value == expected


def _binding_shape(b):
    _require(type(b) is Binding and type(b.schema) is int and b.schema == 1
        and all(_id(x) for x in (b.run_id,b.execution_id,b.repository_id,b.approval_id))
        and gate._hex(b.base_sha,40) and gate._hex(b.candidate_sha,40)
        and all(_pin(x) for x in (b.inventory_sha256,b.manifest_sha256,
                                 b.executable_sha256,b.rules_sha256,b.coverage_sha256))
        and _eq(b.check_id,CHECK) and _eq(b.tool,TOOL)
        and _eq(b.version,VERSION) and _eq(b.scope,SCOPE),"EVIDENCE_BINDING")


def _binding(manifest, digest, execution_id):
    s = manifest.checks[0]
    return Binding(1,manifest.run_id,execution_id,manifest.repository_id,
        manifest.base_sha,manifest.candidate_sha,manifest.inventory_sha256,
        digest,manifest.approval_id,s.check_id,s.tool,s.version,s.scope,
        s.executable_sha256,s.rules_or_advisory_sha256,s.coverage_sha256)


def _bound(b, expected):
    # Check every field's exact primitive type before equality; no duck types.
    _binding_shape(b)
    _require(b == expected,"EVIDENCE_BINDING")


def _witness(value, cls, expected, seen):
    _require(type(value) is cls,"INVALID_EVIDENCE")
    _bound(value.binding,expected)
    _require(_id(value.witness_id) and value.witness_id not in seen,
             "EVIDENCE_BINDING")
    seen.add(value.witness_id)


def _execution(value, limits):
    _require(_enum(value.outcome,OUTCOMES)
        and _enum(value.start_state,("STARTED","NOT_STARTED","UNKNOWN"))
        and (value.exit_code is None or _integer(value.exit_code,-2**31,2**31-1)))
    for n,cap in ((value.duration_ms,limits.per_check_ms),(value.rss_bytes,limits.rss_bytes),
                  (value.output_bytes,limits.output_bytes)):
        _require(n is None or _integer(n,0,cap),"LIMIT")
    _require(value.redacted_sha256 is None or _pin(value.redacted_sha256))
    if value.outcome == "COMPLETE":
        _require(value.start_state == "STARTED" and value.exit_code is not None
            and all(n is not None for n in (value.duration_ms,value.rss_bytes,value.output_bytes))
            and value.redacted_sha256 is not None,"EXIT_CONTRADICTION")
    elif value.outcome in ("UNAVAILABLE","NOT_RUN"):
        _require(value.start_state == "NOT_STARTED" and value.exit_code is None
            and value.redacted_sha256 is None,"EXIT_CONTRADICTION")
    elif value.outcome in ("TIMEOUT","STOPPED","FAILED"):
        # A stopped/timed-out attempt can be positively observed before or
        # after start. Unknown start cannot be normalized into known effects.
        _require(value.start_state in ("STARTED","NOT_STARTED"),"EXECUTION_UNKNOWN")
    else:
        _require(value.outcome == "UNKNOWN")
    if value.start_state == "NOT_STARTED":
        _require(value.exit_code is None and value.redacted_sha256 is None
                 and value.output_bytes in (None,0),"EXIT_CONTRADICTION")


def _rules(value, spec, expected, seen):
    _require(value is not None,"RULES_UNVERIFIED")
    _witness(value,RuleWitness,expected,seen)
    _require(_eq(value.observed_version,VERSION)
         and _eq(value.observed_executable_sha256,spec.executable_sha256)
         and _eq(value.effective_rules_sha256,spec.rules_or_advisory_sha256)
         and _eq(value.tagged_source_sha256,TAGGED_RULES_SHA256)
         and _eq(value.source,"EXACT_TAGGED_TOML"),"RULE_BINDING")
    _require(all(type(n) is int and n == 0 for n in (value.overrides,value.ignores,value.baselines))
             and value.diagnostics_enabled is False,"RULES_UNVERIFIED")
    _require(type(value.aliases) is tuple and len(value.aliases) == len(spec.rule_ids),
             "RULE_BINDING")
    severity={}
    for i,alias in enumerate(value.aliases):
        _require(type(alias) is RuleAlias and _eq(alias.rule_id,spec.rule_ids[i])
                 and _enum(alias.severity,gate.SEVERITIES),"RULE_BINDING")
        severity[alias.rule_id]=alias.severity
    return severity


def _coverage(value, manifest, expected, seen):
    s=manifest.checks[0]
    _require(value is not None,"COVERAGE_UNKNOWN")
    _witness(value,HistoryWitness,expected,seen)
    flags=(value.all_approved_refs,value.shallow,value.partial,value.lazy_fetch_disabled,
           value.git_config_locked,value.hooks_disabled,value.egress_denied)
    _require(all(_flag(x) for x in flags))
    nums=((value.units_checked,s.expected_units),(value.bytes_checked,s.expected_bytes),
          (value.missing_units,manifest.limits.files),(value.skipped_units,manifest.limits.files))
    _require(all(n is None or _integer(n,0,cap) for n,cap in nums),"COVERAGE_INCOMPLETE")
    _require(all(x is None or _pin(x) for x in
                 (value.observed_inventory_sha256,value.observed_coverage_sha256)))
    _require(all(x is not None for x in flags)
        and all(n is not None for n,_ in nums)
        and value.observed_inventory_sha256 is not None
        and value.observed_coverage_sha256 is not None,"COVERAGE_UNKNOWN")
    _require(value.observed_inventory_sha256 == manifest.inventory_sha256
        and value.observed_coverage_sha256 == s.coverage_sha256,"EVIDENCE_BINDING")
    _require(flags == (True,False,False,True,True,True,True)
        and value.units_checked == s.expected_units and value.bytes_checked == s.expected_bytes
        and value.missing_units == 0 and value.skipped_units == 0,"COVERAGE_INCOMPLETE")
    return gate.Coverage(s.coverage_sha256,value.units_checked,value.bytes_checked,None,None,None)


def _redacted(value, spec, limits, expected):
    _require(type(value) is RedactedResult)
    _bound(value.binding,expected)
    _require(_integer(value.finding_count,0,limits.findings),"LIMIT")
    _require(type(value.findings) is tuple and len(value.findings) == value.finding_count)
    aliases=frozenset(spec.rule_ids)
    for i,f in enumerate(value.findings,1):
        _require(type(f) is RedactedFinding and _eq(f.ordinal,i)
            and gate._rule(f.rule_id) and f.rule_id in aliases)
    # Only now serialize the bounded, exact typed safe metadata. No secret or
    # free-form string is ever deliberately serialized or hashed.
    raw=json.dumps(asdict(value),ensure_ascii=True,sort_keys=True,
                   separators=(",",":"),allow_nan=False).encode("ascii")
    _require(len(raw)<=limits.output_bytes,"LIMIT")
    return hashlib.sha256(raw).hexdigest(),len(raw)


def _local_ids(value, report, digest, severity, expected, seen):
    _require(value is not None,"IDENTIFIERS_UNVERIFIED")
    _witness(value,OpaqueRegistry,expected,seen)
    _require(_eq(value.source,"HOST_ASSIGNED_OPAQUE")
        and _eq(value.redacted_sha256,digest)
        and type(value.entries) is tuple and len(value.entries)==report.finding_count,
        "IDENTIFIERS_UNVERIFIED")
    found=set()
    out=[]
    for f,entry in zip(report.findings,value.entries):
        _require(type(entry) is OpaqueEntry and _eq(entry.ordinal,f.ordinal)
            and _eq(entry.rule_id,f.rule_id) and _id(entry.local_id)
            and entry.local_id not in found,"IDENTIFIERS_UNVERIFIED")
        found.add(entry.local_id)
        out.append(gate.Finding(entry.local_id,f.rule_id,severity[f.rule_id],"UNRESOLVED"))
    return tuple(sorted(out,key=lambda item:item.local_id))


def project(manifest, approval, admission, *, execution=None, result=None,
            rules=None, history=None, cleanup=None, identifiers=None):
    """Project one exact SECRETS observation; never run or authorize a scan.

    manifest, approval, admission and all witnesses except result are trusted
    independent synthetic fixture inputs. Result is untrusted typed metadata.
    Reject input shape before equality/serialization. An invalid manifest or
    detached admission raises NZ380's fixed GateError; no bindable observation
    exists in that case. All other failures return a bound incomplete
    observation (null count/coverage, no findings) and fixed diagnostic.
    Caller must still use NZ380 aggregate with the independent regression and
    any reviews; the output cannot confer authority or product coverage.
    """
    digest=gate.manifest_digest(manifest)
    spec=manifest.checks[0]
    def make(status,reason,code,*,host=None,clean=None,cov=None,findings=(),count=None):
        observation=gate.Observation(manifest.run_id,digest,manifest.candidate_sha,
            manifest.inventory_sha256,spec,status,reason,
            None if host is None else host.duration_ms,
            None if host is None else host.rss_bytes,
            None if host is None else host.output_bytes,
            clean,cov,count,findings)
        # Reuse actual accepted gate validator, including serialized output
        # limit. If a valid Observation cannot fit, propagate fixed GateError.
        gate._observation(manifest,digest,0,observation)
        return Projection(observation,code)

    try:
        gate._admission(manifest,digest,approval,admission)
    except gate.GateError as exc:
        if exc.reason != "STOP":
            raise
        # STOP before interpreting any report/witness; no idle proof inferred.
        return make("STOPPED" if admission.stop is True else "UNCERTAIN",
                    "STOP" if admission.stop is True else "EFFECT_UNKNOWN","ADMISSION_STOP")

    try:
        _require(_eq(spec.executable_sha256,CANDIDATE_EXE_SHA256)
            and _eq(spec.rules_or_advisory_sha256,TAGGED_RULES_SHA256),"RULE_BINDING")
        if execution is None:
            return make("UNCERTAIN","EFFECT_UNKNOWN","EXECUTION_UNKNOWN")
        _require(type(execution) is HostExecution)
        _binding_shape(execution.binding)
        expected=_binding(manifest,digest,execution.binding.execution_id)
        seen=set()
        _witness(execution,HostExecution,expected,seen)
        _execution(execution,manifest.limits)
        if execution.outcome == "UNKNOWN":
            return make("UNCERTAIN","EFFECT_UNKNOWN","EXECUTION_UNKNOWN",host=execution)
        if cleanup is None:
            return make("UNCERTAIN","CLEANUP_UNKNOWN","CLEANUP_UNKNOWN",host=execution)
        _witness(cleanup,CleanupWitness,expected,seen)
        _require(_enum(cleanup.disposition,("VERIFIED_IDLE","NOT_CLEAN","UNKNOWN")))
        if cleanup.disposition != "VERIFIED_IDLE":
            return make("UNCERTAIN","CLEANUP_UNKNOWN","CLEANUP_UNKNOWN",host=execution,
                        clean=False if cleanup.disposition=="NOT_CLEAN" else None)
        if execution.outcome != "COMPLETE":
            statuses={
                "FAILED":("INVALID","INVALID_EVIDENCE","TOOL_FAILURE"),
                "UNAVAILABLE":("UNAVAILABLE","TOOL_UNAVAILABLE","TOOL_UNAVAILABLE"),
                "TIMEOUT":("TIMEOUT","DEADLINE","TIMEOUT"),
                "STOPPED":("STOPPED","STOP","STOPPED"),
                "NOT_RUN":("NOT_RUN","NOT_RUN","NOT_RUN"),
            }
            # Never interpret a partial or failed output, even if supplied.
            return make(*statuses[execution.outcome],host=execution,clean=True)
        severity=_rules(rules,spec,expected,seen)
        coverage=_coverage(history,manifest,expected,seen)
        rdigest,size=_redacted(result,spec,manifest.limits,expected)
        _require(execution.redacted_sha256 == rdigest and execution.output_bytes == size,
                 "EVIDENCE_BINDING")
        # A default exit 1 can also be error; only the independently observed
        # COMPLETE terminal and complete rules/coverage/cleanup can admit it.
        count=result.finding_count
        _require(execution.exit_code == (1 if count else 0),"EXIT_CONTRADICTION")
        findings=_local_ids(identifiers,result,rdigest,severity,expected,seen)
        return make("FINDINGS" if count else "CLEAN","COMPLETE",
                    "FINDINGS" if count else "COMPLETE",host=execution,clean=True,
                    cov=coverage,findings=findings,count=count)
    except _Invalid as exc:
        if exc.code=="EXECUTION_UNKNOWN":
            return make("UNCERTAIN","EFFECT_UNKNOWN",exc.code)
        return make("INVALID","INVALID_EVIDENCE",exc.code)
    except gate.GateError as exc:
        # A completed Observation that exceeds NZ380's projection cap must not
        # escape as clean. The incomplete record must itself fit or raise HOLD.
        return make("INVALID","INVALID_EVIDENCE","LIMIT" if exc.reason=="LIMIT" else "INVALID_EVIDENCE")
