"""NZ375 Phase 1, typed synthetic gate ONLY (NZ380).

No scanner executable, command, path, filesystem, network, provider, or
production entrypoint. Host-owned approval/admission/reviews/regression are
separate trusted fixture inputs; matching hashes/typed witnesses do NOT
authenticate real authorities, entitlement, isolation, coverage or cleanup.
No raw tool output, snippets, paths, local rationale text, or finding IDs
in the aggregate projection. No implicit export. Opaque rule/finding IDs
must be independently assigned, never derived from secrets.
A FakeGateRun is one-shot within its own process/object only; no durable
registry, native deadline, cancellation, physical STOP or launch authority.
"""
from abc import ABC, abstractmethod
from dataclasses import asdict, dataclass, replace
import hashlib
import json
import re
import threading

CHECKS=("SECRETS","SAST","DEPENDENCIES")
TOOLS=("GITLEAKS","SEMGREP","PIP_AUDIT")
SCOPES=("GIT_HISTORY","CANDIDATE_SNAPSHOT","REFERENCE_AND_DECLARATIONS")
WEEK=7*24*60*60
MAX_EPOCH=2**63-1
MAX_MANIFEST=64*1024
MAX_REVIEW_COUNT=3000
STATUS_REASON={
    "CLEAN":("COMPLETE",), "FINDINGS":("COMPLETE",),
    "UNAVAILABLE":("TOOL_UNAVAILABLE",), "INVALID":("INVALID_EVIDENCE",),
    "TIMEOUT":("DEADLINE",), "STOPPED":("STOP",),
    "UNCERTAIN":("EFFECT_UNKNOWN","CLEANUP_UNKNOWN"),
    "NOT_RUN":("NOT_RUN",),
}
COMPLETED=("CLEAN","FINDINGS")
SEVERITIES=("INFO","LOW","MEDIUM","HIGH","CRITICAL")
DISPOSITIONS=("UNRESOLVED","CONFIRMED","FALSE_POSITIVE")
RATIONALES=("NON_SECRET","NOT_REACHABLE","SAFE_WRAPPER","TEST_ONLY","NOT_APPLICABLE","CONFIRMED")
REASONS=frozenset(("MANIFEST","LIMIT","APPROVAL","EXPIRED","ADVISORY_STALE",
    "ADMISSION","FREE_UNKNOWN","ISOLATION_UNKNOWN","ENFORCEMENT_UNKNOWN","STOP",
    "REGRESSION","CHECK_INVENTORY","EVIDENCE_BINDING","INVALID_EVIDENCE","COVERAGE",
    "REVIEW","FINDINGS","CHECK_INCOMPLETE","AGGREGATE_LIMIT","ADAPTER_UNAVAILABLE",
    "EFFECT_UNKNOWN","CLEANUP_UNKNOWN","REPLAY","NOT_RUN","COMPLETE","TOOL_UNAVAILABLE",
    "DEADLINE"))


class GateError(ValueError):
    def __init__(self,reason):
        self.reason=reason if type(reason) is str and reason in REASONS else "INVALID_EVIDENCE"
        super().__init__(self.reason)


def need(ok,reason):
    if not ok:raise GateError(reason)


def _enum(x,values):
    return type(x) is str and x in values


def _integer(x,lo,hi):
    return type(x) is int and lo<=x<=hi


def _hex(x,n):
    return (type(x) is str and len(x)==n and x!="0"*n
            and re.fullmatch(r"[a-f0-9]+",x) is not None)


def _pin(x):
    return _hex(x,64)


def _identifier(x):
    return _hex(x,32)


def _epoch(x):
    return _integer(x,1,MAX_EPOCH)


def _flag(x):
    return x is None or type(x) is bool


def _rule(x):
    # Local synthetic registry alias, not free-form scanner text.
    return type(x) is str and re.fullmatch(r"R[0-9]{4}",x) is not None


def _version(x):
    return type(x) is str and re.fullmatch(r"[0-9]{1,3}\.[0-9]{1,3}\.[0-9]{1,3}",x) is not None


def _canonical(value):
    # Called only after shape/length/type validation; no arbitrary raw data.
    return json.dumps(asdict(value),sort_keys=True,separators=(",",":"),
                      ensure_ascii=True,allow_nan=False).encode("ascii")


def _digest(value):
    return hashlib.sha256(_canonical(value)).hexdigest()


@dataclass(frozen=True,slots=True)
class Limits:
    parallel:int=1
    per_check_ms:int=120000
    aggregate_ms:int=360000
    rss_bytes:int=512*1024*1024
    input_bytes:int=256*1024*1024
    files:int=10000
    output_bytes:int=1024*1024
    findings:int=1000


@dataclass(frozen=True,slots=True)
class CheckSpec:
    check_id:str
    tool:str
    version:str
    executable_sha256:str
    rules_or_advisory_sha256:str
    advisory_as_of:int|None
    scope:str
    coverage_sha256:str
    expected_units:int
    expected_bytes:int
    reference_units:int|None
    declaration_units:int|None
    rule_ids:tuple[str,...]


@dataclass(frozen=True,slots=True)
class Manifest:
    schema:int
    run_id:str
    repository_id:str
    base_sha:str
    candidate_sha:str
    inventory_sha256:str
    required_check_ids:tuple[str,...]
    checks:tuple[CheckSpec,...]
    approval_id:str
    expiry:int
    limits:Limits
    free_verified:bool|None
    isolation_verified:bool|None


@dataclass(frozen=True,slots=True)
class Approval:
    """Independent host-owned, detached exact manifest acceptance witness."""
    approval_id:str
    manifest_sha256:str
    operator_id:str
    issued_at:int
    expiry:int
    accepted:bool


@dataclass(frozen=True,slots=True)
class Admission:
    """Fresh trusted observation, checked before each synthetic callback."""
    manifest_sha256:str
    run_id:str
    candidate_sha:str
    inventory_sha256:str
    approval_id:str
    now:int
    stop:bool|None
    free_verified:bool|None
    isolation_verified:bool|None
    enforcement_verified:bool|None


@dataclass(frozen=True,slots=True)
class Regression:
    manifest_sha256:str
    candidate_sha:str
    inventory_sha256:str
    reference_id:str
    evidence_sha256:str
    reviewer_id:str
    accepted_at:int
    status:str   # ACCEPTED_RELEVANT


@dataclass(frozen=True,slots=True)
class Coverage:
    coverage_sha256:str
    units_checked:int
    bytes_checked:int
    references_checked:int|None
    declarations_checked:int|None
    unresolved_dependencies:int|None


@dataclass(frozen=True,slots=True)
class Finding:
    local_id:str
    rule_id:str
    severity:str
    disposition:str   # untrusted proposal, never authoritative by itself


@dataclass(frozen=True,slots=True)
class Review:
    manifest_sha256:str
    candidate_sha:str
    inventory_sha256:str
    check_id:str
    rules_or_advisory_sha256:str
    finding_id:str
    rule_id:str
    finding_sha256:str
    reviewer_id:str
    review_id:str
    decision:str
    rationale_code:str
    rationale_ref_sha256:str  # trusted local rationale reference, not text
    reviewed_at:int
    accepted:bool


@dataclass(frozen=True,slots=True)
class Request:
    run_id:str
    manifest_sha256:str
    candidate_sha:str
    inventory_sha256:str
    check:CheckSpec
    limits:Limits


@dataclass(frozen=True,slots=True)
class Observation:
    run_id:str
    manifest_sha256:str
    candidate_sha:str
    inventory_sha256:str
    check:CheckSpec
    status:str
    reason:str
    duration_ms:int|None
    rss_bytes:int|None
    output_bytes:int|None
    cleanup_verified:bool|None
    coverage:Coverage|None
    finding_count:int|None
    findings:tuple[Finding,...]


@dataclass(frozen=True,slots=True)
class CheckSummary:
    check_id:str
    status:str
    reason:str
    duration_ms:int|None=None
    coverage_units:int|None=None
    coverage_bytes:int|None=None
    reference_units:int|None=None
    declaration_units:int|None=None
    finding_count:int|None=None
    unresolved:int|None=None
    confirmed:int|None=None
    reviewed_false_positive:int|None=None
    expected_tool:str|None=None
    expected_version:str|None=None
    expected_executable_sha256:str|None=None
    expected_rules_or_advisory_sha256:str|None=None
    expected_advisory_as_of:int|None=None
    expected_scope:str|None=None
    expected_coverage_sha256:str|None=None


@dataclass(frozen=True,slots=True)
class Report:
    status:str
    reason:str
    run_id:str|None
    manifest_sha256:str|None
    candidate_sha:str|None
    inventory_sha256:str|None
    checks:tuple[CheckSummary,...]
    regression_reference_id:str|None
    synthetic_only:bool=True
    product_coverage_verified:bool=False
    operational_authority:bool=False


def _limits(x):
    need(type(x) is Limits,"LIMIT")
    maxes=Limits()
    for k in ("parallel","per_check_ms","aggregate_ms","rss_bytes","input_bytes","files","output_bytes","findings"):
        need(_integer(getattr(x,k),1,getattr(maxes,k)),"LIMIT")
    need(x.parallel==1 and x.per_check_ms<=x.aggregate_ms,"LIMIT")


def _spec(s,index,l):
    need(type(s) is CheckSpec and _enum(s.check_id,CHECKS) and s.check_id==CHECKS[index]
         and _enum(s.tool,TOOLS) and s.tool==TOOLS[index]
         and _enum(s.scope,SCOPES) and s.scope==SCOPES[index]
         and _version(s.version) and _pin(s.executable_sha256)
         and _pin(s.rules_or_advisory_sha256) and _pin(s.coverage_sha256),"MANIFEST")
    if index==0:need(s.version=="8.30.1","MANIFEST")
    need(_integer(s.expected_units,1,l.files) and _integer(s.expected_bytes,1,l.input_bytes),"LIMIT")
    need(type(s.rule_ids) is tuple and 1<=len(s.rule_ids)<=1000 and all(_rule(x) for x in s.rule_ids)
         and tuple(sorted(set(s.rule_ids)))==s.rule_ids,"MANIFEST")
    if index==2:
        need(_epoch(s.advisory_as_of) and _integer(s.reference_units,1,l.files)
             and _integer(s.declaration_units,0,l.files)
             and s.reference_units+s.declaration_units==s.expected_units,"MANIFEST")
    else:
        need(s.advisory_as_of is None and s.reference_units is None and s.declaration_units is None,"MANIFEST")


def manifest_digest(m):
    need(type(m) is Manifest and type(m.schema) is int and m.schema==1
         and _identifier(m.run_id) and _identifier(m.repository_id) and _identifier(m.approval_id)
         and _hex(m.base_sha,40) and _hex(m.candidate_sha,40)
         and _pin(m.inventory_sha256) and _epoch(m.expiry)
         and _flag(m.free_verified) and _flag(m.isolation_verified),"MANIFEST")
    need(type(m.required_check_ids) is tuple and len(m.required_check_ids)==3
         and all(type(x) is str for x in m.required_check_ids)
         and m.required_check_ids==CHECKS and type(m.checks) is tuple and len(m.checks)==3,"CHECK_INVENTORY")
    _limits(m.limits)
    for i,s in enumerate(m.checks):_spec(s,i,m.limits)
    # Conservatively count all approved scope units/bytes, including overlap;
    # never silently truncate history or claim exact physical deduplication.
    need(sum(s.expected_units for s in m.checks)<=m.limits.files
         and sum(s.expected_bytes for s in m.checks)<=m.limits.input_bytes,"LIMIT")
    raw=_canonical(m)
    need(len(raw)<=MAX_MANIFEST,"LIMIT")
    return hashlib.sha256(raw).hexdigest()


def _approval(m,h,a):
    need(type(a) is Approval and _identifier(a.approval_id) and a.approval_id==m.approval_id
         and _pin(a.manifest_sha256) and a.manifest_sha256==h and _identifier(a.operator_id)
         and _epoch(a.issued_at) and _epoch(a.expiry) and a.expiry==m.expiry
         and a.issued_at<a.expiry and a.accepted is True,"APPROVAL")


def _admission(m,h,a,s):
    _approval(m,h,a)
    need(type(s) is Admission and _pin(s.manifest_sha256) and s.manifest_sha256==h
         and _identifier(s.run_id) and s.run_id==m.run_id
         and _hex(s.candidate_sha,40) and s.candidate_sha==m.candidate_sha
         and _pin(s.inventory_sha256) and s.inventory_sha256==m.inventory_sha256
         and _identifier(s.approval_id) and s.approval_id==a.approval_id
         and _epoch(s.now),"ADMISSION")
    need(a.issued_at<=s.now<a.expiry,"EXPIRED")
    need(s.stop is False,"STOP")
    need(m.free_verified is True and s.free_verified is True,"FREE_UNKNOWN")
    need(m.isolation_verified is True and s.isolation_verified is True,"ISOLATION_UNKNOWN")
    need(s.enforcement_verified is True,"ENFORCEMENT_UNKNOWN")
    need(0<=s.now-m.checks[2].advisory_as_of<=WEEK,"ADVISORY_STALE")


def _regression(m,h,r,now):
    need(type(r) is Regression and _pin(r.manifest_sha256) and r.manifest_sha256==h
         and _hex(r.candidate_sha,40) and r.candidate_sha==m.candidate_sha
         and _pin(r.inventory_sha256) and r.inventory_sha256==m.inventory_sha256
         and _identifier(r.reference_id) and _pin(r.evidence_sha256)
         and _identifier(r.reviewer_id) and _epoch(r.accepted_at) and r.accepted_at<=now
         and _enum(r.status,("ACCEPTED_RELEVANT",)),"REGRESSION")


def finding_digest(f):
    need(type(f) is Finding and _identifier(f.local_id) and _rule(f.rule_id)
         and _enum(f.severity,SEVERITIES) and _enum(f.disposition,DISPOSITIONS),"INVALID_EVIDENCE")
    return _digest(f)


def _coverage(c,s):
    need(type(c) is Coverage and _pin(c.coverage_sha256) and c.coverage_sha256==s.coverage_sha256
         and _integer(c.units_checked,0,s.expected_units) and c.units_checked==s.expected_units
         and _integer(c.bytes_checked,0,s.expected_bytes) and c.bytes_checked==s.expected_bytes,"COVERAGE")
    if s.check_id=="DEPENDENCIES":
        need(_integer(c.references_checked,0,s.reference_units) and c.references_checked==s.reference_units
             and _integer(c.declarations_checked,0,s.declaration_units) and c.declarations_checked==s.declaration_units
             and type(c.unresolved_dependencies) is int and c.unresolved_dependencies==0,"COVERAGE")
    else:
        need(c.references_checked is None and c.declarations_checked is None and c.unresolved_dependencies is None,"COVERAGE")


def _observation(m,h,i,o):
    s=m.checks[i]
    need(type(o) is Observation and _identifier(o.run_id) and o.run_id==m.run_id
         and _pin(o.manifest_sha256) and o.manifest_sha256==h
         and _hex(o.candidate_sha,40) and o.candidate_sha==m.candidate_sha
         and _pin(o.inventory_sha256) and o.inventory_sha256==m.inventory_sha256,"EVIDENCE_BINDING")
    _spec(o.check,i,m.limits)
    need(o.check==s,"EVIDENCE_BINDING")
    need(_enum(o.status,STATUS_REASON) and _enum(o.reason,STATUS_REASON[o.status])
         and _flag(o.cleanup_verified) and type(o.findings) is tuple,"INVALID_EVIDENCE")
    for x,cap in ((o.duration_ms,m.limits.per_check_ms),(o.rss_bytes,m.limits.rss_bytes),
                  (o.output_bytes,m.limits.output_bytes)):
        need(x is None or _integer(x,0,cap),"LIMIT")
    if o.status in COMPLETED:
        need(o.cleanup_verified is True,"CLEANUP_UNKNOWN")
        need(o.duration_ms is not None and o.rss_bytes is not None and o.output_bytes is not None,"INVALID_EVIDENCE")
        _coverage(o.coverage,s)
        need(_integer(o.finding_count,0,m.limits.findings) and len(o.findings)==o.finding_count,"INVALID_EVIDENCE")
        need((o.finding_count==0)==(o.status=="CLEAN"),"INVALID_EVIDENCE")
        ids=[]
        for f in o.findings:
            finding_digest(f)
            need(f.rule_id in s.rule_ids,"EVIDENCE_BINDING")
            ids.append(f.local_id)
        need(ids==sorted(set(ids)),"INVALID_EVIDENCE")
    else:
        need(o.finding_count is None and o.coverage is None and not o.findings,"INVALID_EVIDENCE")
    need(len(_canonical(o))<=m.limits.output_bytes,"LIMIT")


def _review_shapes(m,h,reviews,now):
    need(type(reviews) is tuple and len(reviews)<=MAX_REVIEW_COUNT,"REVIEW")
    keys=[]; ids=set()
    for r in reviews:
        need(type(r) is Review and _pin(r.manifest_sha256) and r.manifest_sha256==h
             and _hex(r.candidate_sha,40) and r.candidate_sha==m.candidate_sha
             and _pin(r.inventory_sha256) and r.inventory_sha256==m.inventory_sha256
             and _enum(r.check_id,CHECKS) and _pin(r.rules_or_advisory_sha256)
             and r.rules_or_advisory_sha256==m.checks[CHECKS.index(r.check_id)].rules_or_advisory_sha256
             and _identifier(r.finding_id) and _rule(r.rule_id) and _pin(r.finding_sha256)
             and _identifier(r.reviewer_id) and _identifier(r.review_id) and r.review_id not in ids
             and _enum(r.decision,("FALSE_POSITIVE","CONFIRMED"))
             and _enum(r.rationale_code,RATIONALES) and _pin(r.rationale_ref_sha256)
             and _epoch(r.reviewed_at) and r.reviewed_at<=now and r.accepted is True,"REVIEW")
        need((r.decision=="CONFIRMED")== (r.rationale_code=="CONFIRMED"),"REVIEW")
        ids.add(r.review_id)
        keys.append((CHECKS.index(r.check_id),r.finding_id))
    need(keys==sorted(set(keys)),"REVIEW")


def _summary(o,review_map=None):
    if o.status not in COMPLETED:
        status,reason=o.status,o.reason
        if status in ("TIMEOUT","STOPPED") and o.cleanup_verified is not True:
            status,reason="UNCERTAIN","CLEANUP_UNKNOWN"
        return CheckSummary(o.check.check_id,status,reason,o.duration_ms)
    counts={d:0 for d in DISPOSITIONS}
    for f in o.findings:
        r=None if review_map is None else review_map.get((o.check.check_id,f.local_id))
        # Never honor the scanner's self-disposition as reviewer authority.
        counts[r.decision if r is not None else "UNRESOLVED"]+=1
    c=o.coverage
    return CheckSummary(o.check.check_id,o.status,o.reason,o.duration_ms,c.units_checked,c.bytes_checked,
        c.references_checked,c.declarations_checked,o.finding_count,counts["UNRESOLVED"],
        counts["CONFIRMED"],counts["FALSE_POSITIVE"])


def _report(m,h,reason,summaries=(),ref=None):
    # Never echo an unvalidated manifest or untrusted adapter text.
    valid=m is not None and h is not None
    all_s=tuple(summaries)+tuple(CheckSummary(k,"NOT_RUN","NOT_RUN") for k in CHECKS[len(summaries):])
    if valid:
        # These are manifest EXPECTATIONS, not observed tool execution.
        all_s=tuple(replace(x,expected_tool=s.tool,expected_version=s.version,
          expected_executable_sha256=s.executable_sha256,
          expected_rules_or_advisory_sha256=s.rules_or_advisory_sha256,
          expected_advisory_as_of=s.advisory_as_of,expected_scope=s.scope,
          expected_coverage_sha256=s.coverage_sha256) for x,s in zip(all_s,m.checks))
    return Report("PASS_SCOPED" if reason=="COMPLETE" else "HOLD",reason,
                  m.run_id if valid else None,h,m.candidate_sha if valid else None,
                  m.inventory_sha256 if valid else None,all_s,ref)


def _invalid_summary(i,reason):
    return CheckSummary(CHECKS[i],"UNCERTAIN" if reason in ("EFFECT_UNKNOWN","CLEANUP_UNKNOWN") else "INVALID",reason)


def aggregate(manifest,approval,state,observations,reviews=(),regression=None):
    """Pure aggregation of trusted fixture inputs; never dispatch."""
    m=manifest;h=None
    try:
        h=manifest_digest(m)
        _admission(m,h,approval,state)
        _regression(m,h,regression,state.now)
        need(type(observations) is tuple and len(observations)==3,"CHECK_INVENTORY")
    except GateError as e:return _report(m,h,e.reason)
    summaries=[];found={};seen=set()
    for i,o in enumerate(observations):
        try:
            _observation(m,h,i,o)
            need(not any(f.local_id in seen for f in o.findings),"INVALID_EVIDENCE")
        except GateError as e:return _report(m,h,e.reason,tuple(summaries)+(_invalid_summary(i,e.reason),),regression.reference_id)
        summaries.append(_summary(o))
        for f in o.findings:
            seen.add(f.local_id)
            found[(o.check.check_id,f.local_id)]=f
    mapping={}
    try:
        _review_shapes(m,h,reviews,state.now)
        for r in reviews:
            key=(r.check_id,r.finding_id);f=found.get(key)
            need(f is not None and f.rule_id==r.rule_id and finding_digest(f)==r.finding_sha256,"REVIEW")
            mapping[key]=r
    except GateError as e:return _report(m,h,e.reason,summaries,regression.reference_id)
    summaries=tuple(_summary(o,mapping) for o in observations)
    known=sum(s.duration_ms for s in summaries if s.duration_ms is not None)
    if known>m.limits.aggregate_ms:return _report(m,h,"AGGREGATE_LIMIT",summaries,regression.reference_id)
    if any(s.status not in COMPLETED for s in summaries):
        return _report(m,h,"CHECK_INCOMPLETE",summaries,regression.reference_id)
    if any(s.unresolved or s.confirmed for s in summaries):
        return _report(m,h,"FINDINGS",summaries,regression.reference_id)
    return _report(m,h,"COMPLETE",summaries,regression.reference_id)


class SyntheticAdapter(ABC):
    """Only fake adapter interface. No implementation or production route."""
    @abstractmethod
    def observe(self,request:Request)->Observation: ...


class AdmissionReader(ABC):
    """Trusted synthetic host observation port, never model-provided."""
    @abstractmethod
    def snapshot(self)->Admission: ...


class FakeGateRun:
    """One local synthetic attempt: no resumption, no retry/fallback.
    Real host needs separate durable consumed-run admission (absent here).
    """
    def __init__(self):
        self._lock=threading.Lock()
        self._attempted=False

    def run(self,manifest,approval,reader,adapter,reviews=(),regression=None):
        with self._lock:
            if self._attempted:return _report(None,None,"REPLAY")
            self._attempted=True
        m=manifest;h=None;observed=[];summaries=[];last_now=None;seen=set()
        def state():
            nonlocal last_now
            try:s=reader.snapshot()
            except Exception:raise GateError("ADMISSION") from None
            _admission(m,h,approval,s)
            need(last_now is None or s.now>=last_now,"ADMISSION")
            last_now=s.now
            _regression(m,h,regression,s.now)
            _review_shapes(m,h,reviews,s.now)
            return s
        try:
            h=manifest_digest(m)
            _approval(m,h,approval)
            need(isinstance(reader,AdmissionReader) and isinstance(adapter,SyntheticAdapter),"ADAPTER_UNAVAILABLE")
            s=state()
        except GateError as e:return _report(m,h,e.reason)
        for i,spec in enumerate(m.checks):
            if i:
                try:s=state()
                except GateError as e:return _report(m,h,e.reason,summaries,regression.reference_id)
            # Do not enter a new check if its full declared time budget no
            # longer fits; no deadline extension or partial silent run.
            elapsed=sum(x.duration_ms for x in summaries if x.duration_ms is not None)
            if elapsed+m.limits.per_check_ms>m.limits.aggregate_ms:
                return _report(m,h,"AGGREGATE_LIMIT",summaries,regression.reference_id)
            try:o=adapter.observe(Request(m.run_id,h,m.candidate_sha,m.inventory_sha256,spec,m.limits))
            except Exception:
                return _report(m,h,"EFFECT_UNKNOWN",tuple(summaries)+(_invalid_summary(i,"EFFECT_UNKNOWN"),),regression.reference_id)
            try:
                _observation(m,h,i,o)
                need(not any(f.local_id in seen for f in o.findings),"INVALID_EVIDENCE")
            except GateError as e:
                return _report(m,h,e.reason,tuple(summaries)+(_invalid_summary(i,e.reason),),regression.reference_id)
            seen.update(f.local_id for f in o.findings)
            observed.append(o);summaries.append(_summary(o))
            if summaries[-1].status not in COMPLETED:
                return _report(m,h,"CHECK_INCOMPLETE",summaries,regression.reference_id)
        # Recheck STOP/expiry/drift after last observation before projection.
        try:s=state()
        except GateError as e:return _report(m,h,e.reason,summaries,regression.reference_id)
        return aggregate(m,approval,s,tuple(observed),reviews,regression)
