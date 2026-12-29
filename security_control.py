"""Deterministic execution authority (v0.12.4, WP-01).

Trusted application/operator code owns the ledger. AI output is data, never a
grant, policy or lease. This module is not an OS sandbox. Callers must bind
requests to the actual arguments and consume leases at the effect boundary.
No implicit profile selection, model inference, or credential access.
"""
from contextlib import contextmanager
from dataclasses import dataclass, asdict
import hashlib
import json
import math
import os
from pathlib import Path
import sqlite3
import time
import threading
import uuid
from urllib.parse import urlencode
import cle_budget

# Serialize admission/actual nonblocking launch and revocation in the trusted
# host process. SQLite remains the durable cross-thread authority.
LAUNCH_GATE = threading.RLock()

POLICY_VERSION = "execution/1.0"
# Capability names, minimum required reservation and maximum per-operation
# limits. Extra or unknown capabilities are never interpreted as permission.
CAPABILITIES = frozenset({
    "calculate", "isa", "inspect", "finish", "stop",
    "research", "data", "lab", "simulate", "director", "delegate", "review",
    "local_model", "memory", "metadata",
})
MODEL_CALLS = frozenset({"director", "delegate", "review", "local_model", "memory"})
EXTERNAL = frozenset({"research", "data", "metadata"})
CLASSES = frozenset({"PUBLIC", "LOCAL", "SENSITIVE", "SECRET"})
MAX_ACTIONS = 1000
MAX_CALLS = 200
MAX_TOKENS = 2_000_000
MAX_SECONDS = 86400
MAX_LEASE_SECONDS = 30
MAX_OPERATION_SECONDS = 480
MAX_OPERATION_TOKENS = 32768
MAX_ARGUMENT_BYTES = 512 * 1024
ACTIVE = ("started", "cancel_requested")
CHARGED = ("reserved", "started", "cancel_requested", "succeeded", "failed", "cancelled", "uncertain")


CROSSREF_HOST="api.crossref.org"
CROSSREF_TTL=300
CROSSREF_MAX_APPROVALS=64


def crossref_wire(query):
    """One exact query and HTTP request-line constructor; no silent truncation."""
    if (type(query) is not str or not query.strip() or len(query)>500
            or any(ord(c)<32 or 127<=ord(c)<=159 for c in query)):
        raise SecurityDenied("crossref_query_denied")
    try:
        target="/works?"+urlencode({"query.bibliographic":query,"rows":8,
                                  "select":"DOI,title,author,published,URL,type"})
        line=("GET "+target+" HTTP/1.1\r\n").encode("ascii")
        qhash=hashlib.sha256(query.encode("utf-8")).hexdigest()
        whash=hashlib.sha256(line).hexdigest()
    except (UnicodeError,ValueError):
        raise SecurityDenied("crossref_query_denied") from None
    return "https://"+CROSSREF_HOST+target,line,qhash,whash


def _crossref_query(request):
    if request.action!="research" or request.destination!="crossref":
        raise SecurityDenied("crossref_route_denied")
    args=json.loads(request.arguments)
    args=args.get("args",args)
    if type(args) is not dict:
        raise SecurityDenied("crossref_query_denied")
    return args.get("query")


class SecurityDenied(RuntimeError):
    """Fixed diagnostic codes; never includes request data."""


_SCANNER_ACTION="scanner_native_v1"
_SCANNER_PREFIX="scanner:"


def _scanner_reserved(owner=None,action=None):
    return ((isinstance(owner,str) and str.startswith(owner,_SCANNER_PREFIX))
            or (isinstance(action,str) and str.startswith(action,"scanner_")))


def _deny_scanner(owner=None,action=None):
    if _scanner_reserved(owner,action):
        raise SecurityDenied("scanner_namespace_reserved")


def _identifier(value):
    return isinstance(value, str) and 0 < len(value) <= 256 and not any(ord(c) < 32 for c in value)


def _integer(value, low, high):
    return type(value) is int and low <= value <= high


def _number(value):
    return type(value) in (float, int) and math.isfinite(value)


def _json(value):
    try:
        # Only the JSON data model, no custom encoders or nonfinite values.
        def check(obj, depth=0):
            if depth > 32:
                raise ValueError()
            if isinstance(obj, dict):
                if any(type(k) is not str for k in obj):
                    raise ValueError()
                for v in obj.values():
                    check(v, depth+1)
            elif isinstance(obj, list):
                for v in obj:
                    check(v, depth+1)
            elif obj is not None and type(obj) not in (str, bool, int, float):
                raise ValueError()
        check(value)
        encoded = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False)
        if len(encoded.encode("ascii")) > MAX_ARGUMENT_BYTES:
            raise ValueError()
        return encoded
    except (ValueError, TypeError, RecursionError, OverflowError) as exc:
        raise SecurityDenied("invalid_arguments") from None


@dataclass(frozen=True)
class SecurityPolicy:
    version: str = POLICY_VERSION
    capabilities: frozenset = CAPABILITIES
    max_actions: int = MAX_ACTIONS
    max_calls: int = MAX_CALLS
    max_tokens: int = MAX_TOKENS
    max_seconds: int = MAX_SECONDS

    @property
    def identity(self):
        return hashlib.sha256(_json({
            "version": self.version, "capabilities": sorted(self.capabilities),
            "limits": [self.max_actions, self.max_calls, self.max_tokens, self.max_seconds],
            "operation_limits": [MAX_OPERATION_SECONDS, MAX_OPERATION_TOKENS, MAX_LEASE_SECONDS],
            "model_calls": sorted(MODEL_CALLS), "external": sorted(EXTERNAL),
            "classes": sorted(CLASSES),
        }).encode("ascii")).hexdigest()


POLICY = SecurityPolicy()


@dataclass(frozen=True)
class MissionGrant:
    mission_id: str
    capabilities: frozenset
    routes: frozenset
    actions: int
    calls: int
    tokens: int
    seconds: int
    deadline: float
    cloud_data: frozenset = frozenset({"PUBLIC"})
    policy_version: str = POLICY_VERSION


@dataclass(frozen=True)
class ExecutionRequest:
    mission_id: str
    action: str
    arguments: str  # canonical JSON, captured before authorization
    destination: str = ""
    references: tuple = ()
    data_class: str = "LOCAL"
    calls: int = 0
    tokens: int = 0
    seconds: int = 1

    @classmethod
    def create(cls, mission_id, action, arguments, **kwargs):
        if not isinstance(arguments, dict):
            raise SecurityDenied("invalid_arguments")
        return cls(mission_id, action, _json(arguments), **kwargs)

    def validate(self):
        if not _identifier(self.mission_id) or not _identifier(self.action):
            raise SecurityDenied("invalid_request")
        if type(self.arguments) is not str:
            raise SecurityDenied("invalid_arguments")
        try:
            if len(self.arguments) > MAX_ARGUMENT_BYTES:
                raise ValueError()
            decoded = json.loads(self.arguments)
        except (ValueError, RecursionError):
            raise SecurityDenied("invalid_arguments") from None
        if not isinstance(decoded, dict) or _json(decoded) != self.arguments:
            raise SecurityDenied("invalid_arguments")
        if self.destination != "" and not _identifier(self.destination):
            raise SecurityDenied("invalid_destination")
        if type(self.references) is not tuple or len(self.references) > 256 or not all(_identifier(v) for v in self.references):
            raise SecurityDenied("invalid_references")
        if type(self.data_class) is not str or self.data_class not in CLASSES:
            raise SecurityDenied("unknown_data_class")
        if not _integer(self.calls, 0, 1) or not _integer(self.tokens, 0, MAX_OPERATION_TOKENS) or not _integer(self.seconds, 1, MAX_OPERATION_SECONDS):
            raise SecurityDenied("invalid_reservation")
        if self.action in MODEL_CALLS:
            if self.calls != 1 or self.tokens < 1 or not self.destination:
                raise SecurityDenied("missing_model_reservation")
        elif self.calls or self.tokens:
            raise SecurityDenied("invalid_reservation")

    @property
    def fingerprint(self):
        self.validate()
        return hashlib.sha256(_json({
            "mission": self.mission_id, "action": self.action,
            "arguments": json.loads(self.arguments), "destination": self.destination,
            "references": list(self.references), "data_class": self.data_class,
        }).encode("ascii")).hexdigest()

    @property
    def binding(self):
        return hashlib.sha256(_json({
            "fingerprint": self.fingerprint, "calls": self.calls,
            "tokens": self.tokens, "seconds": self.seconds,
        }).encode("ascii")).hexdigest()


@dataclass(frozen=True)
class AuthorizationDecision:
    verdict: str
    reason: str
    policy_identity: str
    limits: tuple = ()


@dataclass(frozen=True)
class ExecutionLease:
    execution_id: str
    mission_id: str
    binding: str
    expires_at: float


@dataclass(frozen=True)
class ExecutionOutcome:
    state: str
    cleanup_verified: bool
    effects_uncertain: bool = False
    observed_calls: int = 0
    observed_tokens: int = 0


_SCHEMA = """
CREATE TABLE control (
    singleton INTEGER PRIMARY KEY CHECK(singleton=1),
    policy TEXT NOT NULL, stopped INTEGER NOT NULL CHECK(stopped IN (0,1))
);
CREATE TABLE grants (
    mission TEXT PRIMARY KEY, policy TEXT NOT NULL, revoked INTEGER NOT NULL DEFAULT 0,
    capabilities TEXT NOT NULL, routes TEXT NOT NULL, cloud_data TEXT NOT NULL,
    actions INTEGER NOT NULL, calls INTEGER NOT NULL, tokens INTEGER NOT NULL,
    seconds INTEGER NOT NULL, deadline REAL NOT NULL,
    crossref_approvals TEXT NOT NULL DEFAULT '[]'
);
CREATE TABLE executions (
    id TEXT PRIMARY KEY, mission TEXT NOT NULL REFERENCES grants(mission),
    policy TEXT NOT NULL, fingerprint TEXT NOT NULL, binding TEXT NOT NULL,
    action TEXT NOT NULL, destination TEXT NOT NULL, calls INTEGER NOT NULL, tokens INTEGER NOT NULL,
    seconds INTEGER NOT NULL, expiry REAL NOT NULL, operation_deadline REAL,
    effect_binding TEXT, effect_identity TEXT, quota_receipt TEXT, transport_started INTEGER NOT NULL DEFAULT 0,
    state TEXT NOT NULL
       CHECK(state IN ('reserved','started','cancel_requested','revoked',
                       'succeeded','failed','cancelled','uncertain')),
    cleanup INTEGER, observed_calls INTEGER, observed_tokens INTEGER
);
CREATE INDEX execution_mission ON executions(mission,state);
CREATE INDEX execution_replay ON executions(mission,fingerprint,state);
CREATE INDEX execution_effect_replay ON executions(destination,effect_identity,state);
CREATE TABLE execution_activity (
    singleton INTEGER PRIMARY KEY CHECK(singleton=1),
    owner TEXT NOT NULL, kind TEXT NOT NULL CHECK(kind IN ('autonomous','classic','shadow','operator'))
);
"""


def _result_hex(value,length):
    return type(value) is str and len(value)==length and all(c in "0123456789abcdef" for c in value)


def result_record_digest(record):
    encoded=_json(record).encode("ascii")
    if len(encoded)>MAX_ARGUMENT_BYTES:raise SecurityDenied("result_record_limit")
    return hashlib.sha256(encoded).hexdigest()


def _validate_result_receipt(r):
    from safe_artifacts import parts
    if (type(r) is not dict or set(r)!={"mission_id","execution_id","action_id","kind","binding",
            "terminal_state","role","record_sha256","files","folder_dev","folder_ino","checkpoint_sha256"}
            or not all(_result_hex(r.get(k),32) for k in ("mission_id","execution_id","action_id"))
            or not _result_hex(r.get("binding"),64) or not _result_hex(r.get("record_sha256"),64) or not _result_hex(r.get("checkpoint_sha256"),64)
            or not _identifier(r.get("kind"))
            or not _integer(r.get("folder_dev"),0,2**64-1) or not _integer(r.get("folder_ino"),1,2**64-1)):
        raise SecurityDenied("result_receipt_denied")
    state,role=r["terminal_state"],r["role"]
    expected={"review":"review","finish":"report","stop":"stop"}.get(r["kind"],"evidence")
    if not ((state=="succeeded" and role==expected) or (state in ("failed","uncertain") and role=="diagnostic")):
        raise SecurityDenied("result_role_denied")
    files=r["files"]
    if type(files) is not list or not 1<=len(files)<=40:
        raise SecurityDenied("result_manifest_denied")
    prefix="steps/"+r["action_id"]+"/"
    total=0;last="";identities=set()
    for entry in files:
        if (type(entry) is not dict or set(entry)!={"path","size","sha256","role","dev","ino"}
                or type(entry["path"]) is not str or len(entry["path"])>512
                or not entry["path"].startswith(prefix) or entry["path"]<=last
                or not _integer(entry["size"],0,16*1024*1024) or not _result_hex(entry["sha256"],64)
                or not _integer(entry["dev"],0,2**64-1) or not _integer(entry["ino"],1,2**64-1)):
            raise SecurityDenied("result_manifest_denied")
        try:parts(entry["path"])
        except ValueError:raise SecurityDenied("result_manifest_denied") from None
        if entry["role"]!=("action" if entry["path"]==prefix+"action.json" and role!="diagnostic" else role):
            raise SecurityDenied("result_role_denied")
        identity=(entry["dev"],entry["ino"])
        if identity in identities:raise SecurityDenied("result_manifest_denied")
        identities.add(identity);last=entry["path"];total+=entry["size"]
    required=prefix+("report.md" if role=="report" else "result.txt")
    if (total>40*1024*1024 or role in ("evidence","review","report") and required not in {x["path"] for x in files}
            or prefix+"action.json" not in {x["path"] for x in files}):
        raise SecurityDenied("result_manifest_denied")


def classic_task_digest(task):
    return result_record_digest({k:task.get(k) for k in
        ("id","classic_attempt","provider","title","prompt","deps","params","kind","role","feedback")})


def classic_prefix(task,attempt,execution):
    import re
    if (type(task) is not str or not re.fullmatch(r"[a-z0-9_-]{1,24}",task)
            or not _result_hex(attempt,32) or not _result_hex(execution,32)):
        raise SecurityDenied("classic_result_identity")
    return "classic-results/"+task+"/"+attempt+"/"+execution


def classic_input_path(mid,tid,attempt):
    import re
    if (not _result_hex(mid,12) or type(tid) is not str or not re.fullmatch(r"[a-z0-9_-]{1,24}",tid)
            or not _result_hex(attempt,32)):
        raise SecurityDenied("classic_input_identity")
    return f"classic-inputs/{mid}/{tid}/{attempt}.txt"


def validate_classic_input(row):
    if (type(row) is not dict or set(row)!={"type","mission_id","task_id","attempt","task_sha256",
            "path","size","sha256","dev","ino"} or row["type"]!="INPUT_ONLY"
            or row["path"]!=classic_input_path(row["mission_id"],row["task_id"],row["attempt"])
            or not _integer(row["size"],1,1200000) or not _integer(row["dev"],0,2**64-1)
            or not _integer(row["ino"],1,2**128-1)
            or not all(_result_hex(row[k],64) for k in ("sha256","task_sha256"))):
        raise SecurityDenied("classic_input_hold")


def validate_classic_sources(binding):
    """Bounded exact ordered direct-source witness, not a standalone grant."""
    if type(binding) is dict and set(binding)=={"sources","prompt_sha256","revision"}:
        rev=binding["revision"]
        if (type(rev) is not dict or set(rev)!={"revision_id","edge_sha256","role"}
                or not _result_hex(rev["revision_id"],32) or not _result_hex(rev["edge_sha256"],64)
                or rev["role"] not in ("work","review") or not _result_hex(binding["prompt_sha256"],64)):
            raise SecurityDenied("classic_source_binding")
        binding={k:v for k,v in binding.items() if k!="revision"}
    if (type(binding) is not dict or set(binding)!={"sources","prompt_sha256"}
            or binding["prompt_sha256"] is not None and not _result_hex(binding["prompt_sha256"],64)
            or type(binding["sources"]) is not list or len(binding["sources"])>23):
        raise SecurityDenied("classic_source_binding")
    seen=set()
    for item in binding["sources"]:
        if type(item) is dict and "input" in item:
            row=item["input"]
            validate_classic_input(row)
            if (set(item)!={"task_id","input","fragment_chars","fragment_size","fragment_sha256","rendered_sha256"}
                    or item["task_id"]!=row["task_id"] or item["task_id"] in seen
                    or not _integer(item["fragment_chars"],1,6000)
                    or not _integer(item["fragment_size"],1,min(24000,row["size"]))
                    or not all(_result_hex(item[k],64) for k in ("fragment_sha256","rendered_sha256"))):
                raise SecurityDenied("classic_source_binding")
            seen.add(item["task_id"])
            continue
        if (type(item) is not dict or set(item)!={"task_id","attempt","execution_id","path",
                "receipt_sha256","size","sha256","fragment_chars","fragment_size","fragment_sha256","rendered_sha256"}
                or item["path"]!=classic_prefix(item["task_id"],item["attempt"],item["execution_id"])+"/result.md"
                or item["task_id"] in seen or not all(_result_hex(item[k],64) for k in
                    ("receipt_sha256","sha256","fragment_sha256","rendered_sha256"))
                or not _integer(item["size"],1,16*1024*1024)
                or not _integer(item["fragment_chars"],0,6000)
                or not _integer(item["fragment_size"],0,min(24000,item["size"]))):
            raise SecurityDenied("classic_source_binding")
        seen.add(item["task_id"])
    if binding["sources"] and binding["prompt_sha256"] is None:
        raise SecurityDenied("classic_source_binding")
    result_record_digest(binding)


def _validate_classic_receipt(r):
    if (type(r) is not dict or set(r)!={"version","mission_id","task_id","attempt","execution_id",
            "kind","route","binding","task_sha256","terminal_state","role","files","folder_dev",
            "folder_ino","text_sha256","selected","superseded","source_binding"} or r["version"] not in ("classic_v1","classic_v2")
            or not _result_hex(r["mission_id"],12) or not _result_hex(r["binding"],64)
            or not _result_hex(r["task_sha256"],64) or not _identifier(r["kind"])
            or type(r["route"]) is not str or (r["route"] and not _identifier(r["route"]))
            or type(r["selected"]) is not bool or type(r["superseded"]) is not bool):
        raise SecurityDenied("classic_result_identity")
    validate_classic_sources(r["source_binding"])
    if ("revision" in r["source_binding"])!=(r["version"]=="classic_v2"):
        raise SecurityDenied("classic_result_identity")
    prefix=classic_prefix(r["task_id"],r["attempt"],r["execution_id"])+"/"
    state=r["terminal_state"];success=state=="succeeded"
    if state not in ("succeeded","failed","uncertain") or r["role"]!=("output" if success else "diagnostic"):
        raise SecurityDenied("classic_result_state")
    if not success and (r["selected"] or r["text_sha256"] is not None):
        raise SecurityDenied("classic_result_state")
    if not _integer(r["folder_dev"],0,2**64-1) or not _integer(r["folder_ino"],1,2**64-1):
        raise SecurityDenied("classic_result_folder")
    files=r["files"]
    if type(files) is not list or not 1<=len(files)<=40:
        raise SecurityDenied("classic_result_manifest")
    allowed={"local_model":{"result.md"},"delegate":{"result.md"},
             "calculate":{"result.md"},"research":{"result.md","sources.json"},
             "isa":{"result.md","wind.csv","parameters.json"}}.get(r["kind"],set())
    total=0;last="";identities=set();primary=None
    for entry in files:
        if (type(entry) is not dict or set(entry)!={"path","size","sha256","role","dev","ino"}
                or type(entry["path"]) is not str or not entry["path"].startswith(prefix)
                or entry["path"]<=last or entry["path"][len(prefix):] not in allowed
                or not _integer(entry["size"],0,16*1024*1024) or not _result_hex(entry["sha256"],64)
                or not _integer(entry["dev"],0,2**64-1) or not _integer(entry["ino"],1,2**64-1)):
            raise SecurityDenied("classic_result_manifest")
        leaf=entry["path"][len(prefix):]
        if entry["role"]!=("diagnostic" if not success else "primary" if leaf=="result.md" else "artifact"):
            raise SecurityDenied("classic_result_role")
        if leaf=="result.md":primary=entry
        identity=(entry["dev"],entry["ino"])
        if identity in identities:raise SecurityDenied("classic_result_manifest")
        identities.add(identity);last=entry["path"];total+=entry["size"]
    if total>40*1024*1024 or (success and (primary is None or primary["size"]<=0
            or primary["sha256"]!=r["text_sha256"] or not _result_hex(r["text_sha256"],64))):
        raise SecurityDenied("classic_result_manifest")


# NZ426 isolated identity fixture. No qualification writer or live admission.
_CONT_ADMISSION={"version","mission_id","execution_id","action_id","decision_id","decision_execution_id",
    "role","work_id","ordinal","step","started_event_seq","started_event_sha256","payload_sha256","action_sha256",
    "fingerprint","request_binding_sha256","destination","data_class","references_sha256","grant_sha256",
    "policy_sha256","original_deadline","original_hard_cap","reservation","checkpoint_sha256","approval_sha256"}
_CONT_TERMINAL={"state","cleanup","observed_calls","observed_tokens","metrics_complete","result_sha256",
    "result_receipt_sha256","terminal_event_seq","terminal_event_sha256"}


def _continuation_hash(v):
    return hashlib.sha256(_json(v).encode("ascii")).hexdigest()


def _continuation_deny():
    return SecurityDenied("continuation_fixture_hold")


def _continuation_reservation_valid(role,calls,tokens):
    """Only this new-only fixture uses full fixed model liability."""
    expected=(1,MAX_OPERATION_TOKENS) if role in MODEL_CALLS else (0,0)
    return type(calls) is int and type(tokens) is int and (calls,tokens)==expected


_PARTIAL_QUALIFICATION={"version","qualification_id","verifier_id","mission_id","execution_id","action_id",
    "decision_id","work_id","ordinal","admission_sha256","terminal_sha256","result_sha256","result_receipt_sha256",
    "artifact_inventory_sha256","acceptance_spec_sha256","verified_checkpoint_sha256","verified_journal_sha256",
    "verified_at","partial"}


def _continuation_partial_record(q,a,t):
    """Persisted historical fixture evidence, never current receipt verification."""
    if (type(q) is not dict or set(q)!=_PARTIAL_QUALIFICATION or q["version"]!="partial_v1"
        or q["partial"] is not True or a["role"]!="delegate" or not _integer(a["ordinal"],1,2)
        or type(t) is not dict or t["state"]!="succeeded" or t["cleanup"]!=1 or t["metrics_complete"] is not True
        or not _integer(t["observed_calls"],1,a["reservation"]["calls"])
        or not _integer(t["observed_tokens"],1,a["reservation"]["tokens"])
        or not all(_result_hex(q[k],32) for k in ("qualification_id","verifier_id","mission_id","execution_id","action_id","decision_id","work_id"))
        or q["qualification_id"]==q["verifier_id"]
        or q["verifier_id"] in (a["execution_id"],a["action_id"],a["decision_id"],a["decision_execution_id"])
        or not all(_result_hex(q[k],64) for k in ("admission_sha256","terminal_sha256","result_sha256","result_receipt_sha256",
            "artifact_inventory_sha256","acceptance_spec_sha256","verified_checkpoint_sha256","verified_journal_sha256"))
        or any(q[k]!=a[k] for k in ("mission_id","execution_id","action_id","decision_id","work_id","ordinal"))
        or not _integer(q["ordinal"],1,2)
        or q["admission_sha256"]!=_continuation_hash(a) or q["terminal_sha256"]!=_continuation_hash(t)
        or q["result_sha256"]!=t["result_sha256"] or q["result_receipt_sha256"]!=t["result_receipt_sha256"]
        or not _integer(q["verified_at"],1,2**53) or q["verified_at"]>=a["original_deadline"]):raise _continuation_deny()


def _continuation_record(raw,row=None):
    """Canonical exact schema; append-only qualification is fixture history."""
    try:
        if type(raw) is not str or len(raw)>32768 or not raw.isascii():raise ValueError()
        v=json.loads(raw)
        if type(v) is not dict or set(v)!={"admission","terminal","qualification"} or _json(v)!=raw:raise ValueError()
        a=v["admission"];t=v["terminal"]
        if type(a) is not dict or set(a)!=_CONT_ADMISSION or a["version"]!="continuation_v1":raise ValueError()
        if not all(_result_hex(a[k],32) for k in ("mission_id","execution_id","action_id","decision_id")):raise ValueError()
        if not all(_result_hex(a[k],64) for k in ("started_event_sha256","payload_sha256","fingerprint",
            "request_binding_sha256","references_sha256","grant_sha256","policy_sha256","checkpoint_sha256","approval_sha256")):raise ValueError()
        if a["policy_sha256"]!=POLICY.identity or not _integer(a["step"],1,40) or not _integer(a["started_event_seq"],1,2**63-1):raise ValueError()
        if a["role"] not in POLICY.capabilities or type(a["destination"]) is not str or len(a["destination"])>160 or a["data_class"] not in CLASSES:raise ValueError()
        if a["role"]=="director":
            if a["decision_id"]!=a["action_id"] or any(a[k] is not None for k in ("decision_execution_id","action_sha256","work_id","ordinal")):raise ValueError()
        else:
            if a["decision_id"]==a["action_id"] or not _result_hex(a["decision_execution_id"],32) or not _result_hex(a["action_sha256"],64):raise ValueError()
            if a["role"] in ("delegate","review"):
                if not _result_hex(a["work_id"],32) or not _integer(a["ordinal"],1,4):raise ValueError()
            elif a["work_id"] is not None or a["ordinal"] is not None:raise ValueError()
        cap=a["original_hard_cap"];res=a["reservation"]
        if (type(cap) is not dict or set(cap)!={"mission","grant","deadline"} or
            type(cap["mission"]) is not dict or set(cap["mission"])!={"steps","local","cloud","tool","seconds"} or
            type(cap["grant"]) is not dict or set(cap["grant"])!={"actions","calls","tokens","seconds"} or
            not all(_integer(n,0,MAX_TOKENS) for n in (*cap["mission"].values(),*cap["grant"].values())) or
            not _number(a["original_deadline"]) or a["original_deadline"]<=0 or type(cap["deadline"]) not in (int,float) or cap["deadline"]!=a["original_deadline"] or
            type(res) is not dict or set(res)!={"calls","tokens","seconds"} or
            not _continuation_reservation_valid(a["role"],res["calls"],res["tokens"])
            or not _integer(res["seconds"],1,MAX_OPERATION_SECONDS)):raise ValueError()
        if t is not None:
            if type(t) is not dict or set(t)!=_CONT_TERMINAL or t["state"] not in ("succeeded","failed","cancelled","uncertain","revoked") or type(t["metrics_complete"]) is not bool:raise ValueError()
            if t["cleanup"] is not None and not _integer(t["cleanup"],0,1):raise ValueError()
            for k,lim in (("observed_calls",MAX_CALLS),("observed_tokens",MAX_TOKENS)):
                if t[k] is not None and not _integer(t[k],0,lim):raise ValueError()
            if t["metrics_complete"]!=(t["observed_calls"] is not None and t["observed_tokens"] is not None):raise ValueError()
            for k in ("result_sha256","result_receipt_sha256","terminal_event_sha256"):
                if t[k] is not None and not _result_hex(t[k],64):raise ValueError()
            if (t["terminal_event_seq"] is None)!=(t["terminal_event_sha256"] is None) or t["terminal_event_seq"] is not None and not _integer(t["terminal_event_seq"],a["started_event_seq"]+1,2**63-1):raise ValueError()
            if t["state"]!="succeeded" and (t["result_sha256"] is not None or t["result_receipt_sha256"] is not None):raise ValueError()
            if t["state"]=="succeeded" and (t["cleanup"]!=1 or t["result_sha256"] is None or t["terminal_event_seq"] is None or (t["result_receipt_sha256"] is None)!=(a["role"]=="director")):raise ValueError()
        if v["qualification"] is not None:_continuation_partial_record(v["qualification"],a,t)
        if row is not None:
            if (tuple(row[k] for k in ("id","mission","policy","fingerprint","binding","action","destination","calls","tokens","seconds"))!=
                (a["execution_id"],a["mission_id"],a["policy_sha256"],a["fingerprint"],a["request_binding_sha256"],a["role"],a["destination"],res["calls"],res["tokens"],res["seconds"])):raise ValueError()
            if (row["effect_binding"] is not None or row["effect_identity"] is not None or row["quota_receipt"] is not None
                or type(row["transport_started"]) is not int or row["transport_started"]!=0
                or not _number(row["expiry"]) or row["expiry"]>a["original_deadline"]
                or row["operation_deadline"] is not None and (not _number(row["operation_deadline"]) or row["operation_deadline"]>a["original_deadline"])):raise ValueError()
            if row["state"] in ("reserved","started","cancel_requested"):
                if t is not None:raise ValueError()
            elif t is None or any(t[k]!=row[k] for k in ("state","cleanup","observed_calls","observed_tokens")):raise ValueError()
            if t and t["result_receipt_sha256"] is not None:
                receipt=json.loads(row["result_binding"]);_validate_result_receipt(receipt)
                if _continuation_hash(receipt)!=t["result_receipt_sha256"] or receipt["record_sha256"]!=t["result_sha256"]:raise ValueError()
                if v["qualification"] is not None and (row["result_binding"]!=_json(receipt)
                    or any(receipt[k]!=a[k] for k in ("mission_id","execution_id","action_id"))
                    or receipt["kind"]!="delegate" or receipt["binding"]!=a["request_binding_sha256"]
                    or receipt["terminal_state"]!="succeeded" or receipt["role"]!="evidence"):raise ValueError()
        return v
    except (ValueError,TypeError,KeyError,IndexError,RecursionError,OverflowError,SecurityDenied):raise _continuation_deny() from None


def _continuation_enabled(db):
    from security_state import _continuation_schema
    return _continuation_schema(db)


def _continuation_generic_deny(db):
    if _continuation_enabled(db):raise _continuation_deny()


def _continuation_private_required(db):
    from security_state import HostConnection,_continuation_scope
    if (type(db) is not HostConnection or not db._checked or db._before is None or not db.in_transaction
        or db.execute("PRAGMA query_only").fetchone()[0]!=0
        or not _continuation_enabled(db)):raise _continuation_deny()
    _continuation_scope(db,getattr(db,"_continuation_private",None))


def _continuation_terminal_conservative(db):
    """Common STOP/revoke/recover: only newly terminal bound records; no
    invented result, cleanup, event or observed usage."""
    if not _continuation_enabled(db):return
    rows=db.execute("SELECT id,continuation_binding,state,cleanup,observed_calls,observed_tokens FROM executions LIMIT 257").fetchall()
    if len(rows)>256:raise _continuation_deny()
    for eid,raw,state,cleanup,calls,tokens in rows:
        v=_continuation_record(raw)
        if state in ("revoked","uncertain") and v["terminal"] is None:
            v["terminal"]={"state":state,"cleanup":cleanup,"observed_calls":calls,"observed_tokens":tokens,
                "metrics_complete":calls is not None and tokens is not None,"result_sha256":None,"result_receipt_sha256":None,
                "terminal_event_seq":None,"terminal_event_sha256":None}
            db.execute("UPDATE executions SET continuation_binding=? WHERE id=?",(_json(v),eid))

# NZ422 Slice A. Private offline fixture records only. No live ingress,
# process, arbitrary callback or physical proof verifier exists.
@dataclass(frozen=True,slots=True)
class _ScannerApproval:
    version:str
    decision_id:str
    operator_id:str
    manifest_sha256:str
    host_session_id:str
    egress_evidence_sha256:str
    policy_identity:str
    expires_at_ms:int
    purpose:str


@dataclass(frozen=True,slots=True)
class _ScannerFixture:
    scope:str
    database:str
    root_identity:tuple
    database_identity:tuple
    host_session_id:str
    egress_evidence_sha256:str
    approved_at_ms:int


@dataclass(frozen=True,slots=True)
class _ScannerPlan:
    fixture:_ScannerFixture
    approval:_ScannerApproval
    manifest:object
    started_wall_ms:int
    started_monotonic_ns:int


@dataclass(frozen=True,slots=True)
class _ScannerCleanup:
    approval_sha256:str
    manifest_sha256:str
    egress_evidence_sha256:str
    host_session_id:str
    execution_id:str
    binding_sha256:str
    cleanup_evidence_sha256:str
    report:object
    exit_code:int|None
    root_exit:bool|None
    active_count:int|None
    active_observed_before_close:bool|None
    stdout_eof:bool|None
    stderr_eof:bool|None
    job_close:bool|None
    input_readback:bool|None
    manifest_readback:bool|None
    host_readback:bool|None


def _scanner_hex(value,n):
    return _result_hex(value,n) and value!="0"*n


def _scanner_digest(value):
    return hashlib.sha256(_json(value).encode("ascii")).hexdigest()


def _scanner_fixture_path(fixture):
    # Private cooperating fixture boundary, NOT native OS isolation. No
    # caller-selected live profile, no creation, no migration, no Windows.
    import stat
    if (type(fixture) is not _ScannerFixture or fixture.scope!="OFFLINE_SCANNER_FIXTURE"
            or os.name!="posix" or type(fixture.database) is not str
            or not _scanner_hex(fixture.host_session_id,32)
            or not _scanner_hex(fixture.egress_evidence_sha256,64)
            or not _integer(fixture.approved_at_ms,1,2**53)):
        raise SecurityDenied("scanner_fixture_denied")
    path=Path(fixture.database)
    from security_state import anchor_path
    def ident(p,directory):
        q=p.lstat()
        if (p.is_symlink() or p.resolve(strict=True)!=p or q.st_uid!=os.getuid()
                or stat.S_IMODE(q.st_mode)&0o077
                or not (stat.S_ISDIR(q.st_mode) if directory else stat.S_ISREG(q.st_mode) and q.st_nlink==1)):
            raise SecurityDenied("scanner_fixture_denied")
        return q.st_dev,q.st_ino,q.st_uid
    try:
        if (path.name!="studio.sqlite" or not path.parent.name.startswith("nz425-")
                or ident(path.parent,True)!=fixture.root_identity
                or ident(path,False)!=fixture.database_identity):
            raise SecurityDenied("scanner_fixture_denied")
        ident(anchor_path(path),False)
    except (OSError,ValueError,TypeError):
        raise SecurityDenied("scanner_fixture_denied") from None
    return path


def _scanner_approval_pin(approval):
    if (type(approval) is not _ScannerApproval or approval.version!="scanner_approval_v1"
            or approval.purpose!="synthetic_repo_only" or approval.policy_identity!=POLICY.identity
            or not _scanner_hex(approval.decision_id,32) or not _scanner_hex(approval.operator_id,32)
            or not _scanner_hex(approval.host_session_id,32)
            or not _scanner_hex(approval.manifest_sha256,64)
            or not _scanner_hex(approval.egress_evidence_sha256,64)
            or not _integer(approval.expires_at_ms,1,2**53)):
        raise SecurityDenied("scanner_approval_denied")
    return _scanner_digest(asdict(approval))


def _scanner_request(approval):
    pin=_scanner_approval_pin(approval)
    return ExecutionRequest.create(_SCANNER_PREFIX+pin,_SCANNER_ACTION,
        {"version":_SCANNER_ACTION,"approval_sha256":pin,"manifest_sha256":approval.manifest_sha256,
         "egress_evidence_sha256":approval.egress_evidence_sha256},destination="local",
        references=(),data_class="LOCAL",calls=0,tokens=0,seconds=90)


def _scanner_plan_validate(plan):
    if type(plan) is not _ScannerPlan:raise SecurityDenied("scanner_fixture_denied")
    path=_scanner_fixture_path(plan.fixture)
    approval=plan.approval
    pin=_scanner_approval_pin(approval)
    # Exact NZ414 manifest parser/validator, not a caller digest or argv.
    from tools import gitleaks_effective_rules as parser
    try:
        parser._manifest_check(plan.manifest)
        if (len(json.dumps(asdict(plan.manifest),sort_keys=True,ensure_ascii=True,allow_nan=False,separators=(",",":")).encode("ascii"))>128*1024
                or plan.manifest.manifest_sha256!=approval.manifest_sha256):
            raise SecurityDenied("scanner_manifest_denied")
    except (ValueError,TypeError,AttributeError,RecursionError):
        raise SecurityDenied("scanner_manifest_denied") from None
    f=plan.fixture
    if (f.host_session_id!=approval.host_session_id
            or f.egress_evidence_sha256!=approval.egress_evidence_sha256
            or not _integer(plan.started_wall_ms,f.approved_at_ms,f.approved_at_ms+120000)
            or not _integer(plan.started_monotonic_ns,0,2**63-90000000001)
            or not plan.started_wall_ms+90000<approval.expires_at_ms<=f.approved_at_ms+120000):
        raise SecurityDenied("scanner_approval_denied")
    return path,_scanner_request(approval),pin


def _scanner_manifest_identity(plan):
    return _scanner_digest({"domain":"scanner_manifest_v1","manifest_sha256":plan.approval.manifest_sha256})


def _scanner_plan_identity(plan):
    # Bind original absolute deadline and private fixture identity once, at
    # reservation. No raw path, manifest, evidence or approval persisted.
    return _scanner_digest({"domain":"scanner_plan_v1","approval_sha256":_scanner_approval_pin(plan.approval),
        "fixture_sha256":_scanner_digest({**asdict(plan.fixture),"root_identity":list(plan.fixture.root_identity),"database_identity":list(plan.fixture.database_identity)}),
        "started_wall_ms":plan.started_wall_ms,"started_monotonic_ns":plan.started_monotonic_ns})


def _scanner_grant(plan):
    return MissionGrant(_scanner_request(plan.approval).mission_id,frozenset({_SCANNER_ACTION}),
        frozenset({"local"}),1,0,0,90,plan.approval.expires_at_ms/1000,frozenset())


class SecurityControl:
    """SQLite ledger. Creation is explicit; opening an absent ledger fails closed.

    The caller must enforce one application instance before recovery. This is
    an in-process trusted-code boundary, not protection against same-user malware.
    """
    def __init__(self, path, *, clock=time.time, anchored=False):
        self.path = Path(path).absolute()
        from security_state import _software_pin_for_path
        if _software_pin_for_path(self.path) is not None:raise SecurityDenied('software_bootstrap_only')
        from security_state import _research_pin_for_path
        if _research_pin_for_path(self.path) is not None:raise SecurityDenied('research_bootstrap_only')
        from security_state import _pump_pin_for_path
        if _pump_pin_for_path(self.path) is not None:raise SecurityDenied('pump_bootstrap_only')
        self.clock = clock
        self._connection = None
        from security_state import anchor_path
        self.anchored = anchored or anchor_path(self.path).exists()
        with self._tx() as db:
            self._policy(db, allow_stopped=True)

    @classmethod
    def initialize(cls, path, *, clock=time.time):
        path = Path(path).absolute()
        from security_state import _software_pin_for_path
        if _software_pin_for_path(path) is not None:raise SecurityDenied('software_bootstrap_only')
        from security_state import _research_pin_for_path
        if _research_pin_for_path(path) is not None:raise SecurityDenied('research_bootstrap_only')
        from security_state import _pump_pin_for_path
        if _pump_pin_for_path(path) is not None:raise SecurityDenied('pump_bootstrap_only')
        # Exclusive create; never silently replace an existing/corrupt ledger.
        fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        os.close(fd)
        db = sqlite3.connect(path)
        try:
            db.executescript(_SCHEMA)
            db.execute("INSERT INTO control VALUES(1,?,0)", (POLICY.identity,))
            db.commit()
        finally:
            db.close()
        return cls(path, clock=clock)

    @classmethod
    def in_transaction(cls, db, *, install=False, clock=time.time):
        """Join an existing host transaction; never commit or rollback its work.

        Installation is allowed only at the trusted first-use boundary. All
        tables must be absent, or all must be present. No automatic repair.
        """
        if not db.in_transaction:
            raise SecurityDenied("transaction_required")
        from security_state import _software_db_pin, _software_install_scope, _software_catalog, _software_join_scope
        software=_software_db_pin(db)
        if software is not None:
            if software.mode==1:
                if install is not True:raise SecurityDenied('software_bootstrap_only')
                _software_install_scope(db);_software_catalog(db,initial=True)
            else:
                if install is not False:raise SecurityDenied('software_claim_only')
                _software_join_scope(db)
        from security_state import _research_db_pin, _research_install_scope, _research_catalog, _research_join_scope
        research=_research_db_pin(db)
        if research is not None:
            if research.mode==1:
                if install is not True:raise SecurityDenied('research_bootstrap_only')
                _research_install_scope(db);_research_catalog(db,initial=True)
            else:
                if install is not False:raise SecurityDenied('research_claim_only')
                _research_join_scope(db)
        from security_state import _pump_db_pin, _pump_install_scope, _pump_catalog, _pump_join_scope
        pump=_pump_db_pin(db)
        if pump is not None:
            if pump.mode==1:
                if install is not True:raise SecurityDenied('pump_bootstrap_only')
                _pump_install_scope(db);_pump_catalog(db,initial=True)
            else:
                if install is not False:raise SecurityDenied('pump_claim_only')
                _pump_join_scope(db)
        expected = {"control", "grants", "executions", "execution_activity"}
        found = {row[0] for row in db.execute(
            "SELECT name FROM sqlite_master WHERE type='table'"
        )} & expected
        if not found and install:
            for stmt in _SCHEMA.split(";"):
                if stmt.strip():
                    if (software is not None or research is not None or pump is not None) and stmt.strip().startswith('CREATE TABLE executions ('):
                        stmt=stmt.strip()[:-1]+', result_binding TEXT)'
                    db.execute(stmt)
            if software is not None:
                from software_execution_policy import IDENTITY
                identity=IDENTITY
            elif research is not None:
                from research_execution_policy import IDENTITY
                identity=IDENTITY
            elif pump is not None:
                from pump_execution_policy import IDENTITY
                identity=IDENTITY
            else:identity=POLICY.identity
            db.execute("INSERT INTO control VALUES(1,?,0)", (identity,))
        elif found != expected:
            raise SecurityDenied("ledger_unavailable")
        obj = cls.__new__(cls)
        obj.path = None
        obj.clock = clock
        obj._connection = db
        if software is not None:
            if software.mode==1:_software_catalog(db)
            old=db.row_factory
            try:
                db.row_factory=sqlite3.Row
                obj._policy(db)
            finally:db.row_factory=old
        elif research is not None:
            if research.mode==1:_research_catalog(db)
            old=db.row_factory
            try:
                db.row_factory=sqlite3.Row
                obj._policy(db)
            finally:db.row_factory=old
        elif pump is not None:
            if pump.mode==1:_pump_catalog(db)
            old=db.row_factory
            try:
                db.row_factory=sqlite3.Row
                obj._policy(db)
            finally:db.row_factory=old
        else:
            with obj._tx() as tx:
                obj._policy(tx, allow_stopped=True)
        return obj

    @contextmanager
    def _tx(self,*,_software_op=None):
        if self._connection is not None:
            db = self._connection
            from security_state import _software_db_pin,_software_claim_scope,_software_runtime_scope
            if _software_db_pin(db) is not None:
                if _software_op in ('register_grant','acquire_activity'):_software_claim_scope(db)
                else:_software_runtime_scope(db,_software_op)
            from security_state import _research_db_pin,_research_claim_scope,_research_runtime_scope
            if _research_db_pin(db) is not None:
                if _software_op in ('register_grant','acquire_activity'):_research_claim_scope(db)
                else:_research_runtime_scope(db,_software_op)
            from security_state import _pump_db_pin,_pump_claim_scope,_pump_runtime_scope
            if _pump_db_pin(db) is not None:
                if _software_op in ('register_grant','acquire_activity'):_pump_claim_scope(db)
                else:_pump_runtime_scope(db,_software_op)
            if not db.in_transaction:
                raise SecurityDenied("transaction_required")
            old = db.row_factory
            db.row_factory = sqlite3.Row
            try:
                yield db
            except sqlite3.Error:
                raise SecurityDenied("ledger_unavailable") from None
            finally:
                db.row_factory = old
            return
        db = None
        try:
            from security_state import _software_pin_for_path
            if _software_pin_for_path(self.path) is not None:raise SecurityDenied('software_bootstrap_only')
            from security_state import _research_pin_for_path
            if _research_pin_for_path(self.path) is not None:raise SecurityDenied('research_bootstrap_only')
            from security_state import _pump_pin_for_path
            if _pump_pin_for_path(self.path) is not None:raise SecurityDenied('pump_bootstrap_only')
            if not self.path.is_file() or self.path.is_symlink():
                raise SecurityDenied("ledger_unavailable")
            if self.anchored:
                from security_state import connect
                db=connect(self.path,timeout=5,isolation_level=None,must_exist=True)
            else:
                db = sqlite3.connect(self.path.as_uri()+"?mode=rw", uri=True, timeout=5, isolation_level=None)
            db.row_factory = sqlite3.Row
            db.execute("PRAGMA foreign_keys=ON")
            db.execute("BEGIN IMMEDIATE")
            yield db
            db.commit()
        except sqlite3.Error:
            if db is not None and db.in_transaction:
                db.rollback()
            raise SecurityDenied("ledger_unavailable") from None
        except BaseException:
            if db is not None and db.in_transaction:
                db.rollback()
            raise
        finally:
            if db is not None:
                db.close()

    def _now(self):
        now = self.clock()
        if not _number(now):
            raise SecurityDenied("clock_unavailable")
        return now

    def _policy(self, db, *, allow_stopped=False):
        from security_state import _software_db_pin, _software_install_scope,_software_join_scope
        software=_software_db_pin(db)
        if software is not None:
            if software.mode==1:_software_install_scope(db)
            else:_software_join_scope(db)
            from software_execution_policy import IDENTITY
            identity=IDENTITY
        from security_state import _research_db_pin, _research_install_scope,_research_join_scope
        research=_research_db_pin(db)
        if research is not None:
            if research.mode==1:_research_install_scope(db)
            else:_research_join_scope(db)
            from research_execution_policy import IDENTITY
            identity=IDENTITY
        from security_state import _pump_db_pin,_pump_install_scope,_pump_join_scope
        pump=_pump_db_pin(db)
        if pump is not None:
            if pump.mode==1:_pump_install_scope(db)
            else:_pump_join_scope(db)
            from pump_execution_policy import IDENTITY
            identity=IDENTITY
        elif software is None and research is None:identity=POLICY.identity
        row = db.execute("SELECT policy,stopped FROM control WHERE singleton=1").fetchone()
        if row is None or row["policy"] != identity or row["stopped"] not in (0,1):
            raise SecurityDenied("policy_unavailable")
        if row["stopped"] and not allow_stopped:
            raise SecurityDenied("emergency_stop")
        return row

    def grant_exists(self, mission_id):
        _deny_scanner(mission_id)
        with self._tx() as db:
            self._policy(db)
            row = db.execute("SELECT revoked,policy FROM grants WHERE mission=?", (mission_id,)).fetchone()
            if row is None:
                return False
            if row["revoked"] or row["policy"] != POLICY.identity:
                raise SecurityDenied("grant_unavailable")
            return True

    def acquire_activity(self, owner, kind):
        """Exclusive host slot. No Learning Engine is started by this method."""
        _deny_scanner(owner)
        if not _identifier(owner) or kind not in ("autonomous", "classic", "shadow", "operator"):
            raise SecurityDenied("invalid_activity")
        with self._tx(_software_op='acquire_activity') as db:
            _continuation_generic_deny(db)
            self._policy(db)
            from security_state import _software_db_pin,_software_claim_scope
            if _software_db_pin(db) is not None:
                _,mid=_software_claim_scope(db)
                from software_execution_policy import IDENTITY
                row=db.execute('SELECT mission,policy,revoked FROM grants WHERE mission=?',(mid,)).fetchone()
                if owner!=mid or kind!='autonomous' or row is None or tuple(row)!=(mid,IDENTITY,0):raise SecurityDenied('software_claim_denied')
            from security_state import _research_db_pin,_research_claim_scope
            if _research_db_pin(db) is not None:
                _,mid=_research_claim_scope(db)
                from research_execution_policy import IDENTITY
                row=db.execute('SELECT mission,policy,revoked FROM grants WHERE mission=?',(mid,)).fetchone()
                if owner!=mid or kind!='autonomous' or row is None or tuple(row)!=(mid,IDENTITY,0):raise SecurityDenied('research_claim_denied')
            from security_state import _pump_db_pin,_pump_claim_scope
            if _pump_db_pin(db) is not None:
                _,mid=_pump_claim_scope(db)
                from pump_execution_policy import IDENTITY
                row=db.execute('SELECT mission,policy,revoked FROM grants WHERE mission=?',(mid,)).fetchone()
                if owner!=mid or kind!='autonomous' or row is None or tuple(row)!=(mid,IDENTITY,0):raise SecurityDenied('pump_claim_denied')
            if db.execute("SELECT 1 FROM execution_activity").fetchone():
                raise SecurityDenied("activity_busy")
            db.execute("INSERT INTO execution_activity VALUES(1,?,?)", (owner,kind))

    def release_activity(self, owner):
        _deny_scanner(owner)
        with self._tx(_software_op='release_activity') as db:
            from security_state import _software_db_pin,_software_runtime_scope
            if _software_db_pin(db) is not None and owner!=_software_runtime_scope(db,'release_activity').mid:raise SecurityDenied('software_scope_denied')
            from security_state import _research_db_pin,_research_runtime_scope
            if _research_db_pin(db) is not None and owner!=_research_runtime_scope(db,'release_activity').mid:raise SecurityDenied('research_scope_denied')
            from security_state import _pump_db_pin,_pump_runtime_scope
            if _pump_db_pin(db) is not None and owner!=_pump_runtime_scope(db,'release_activity').mid:raise SecurityDenied('pump_scope_denied')
            self._policy(db, allow_stopped=True)
            row = db.execute("SELECT owner FROM execution_activity").fetchone()
            if row is not None and row["owner"] != owner:
                raise SecurityDenied("activity_owner_mismatch")
            if db.execute("SELECT 1 FROM executions WHERE mission=? AND state IN ('started','cancel_requested')",
                          (owner,)).fetchone():
                raise SecurityDenied("activity_inflight")
            db.execute("DELETE FROM execution_activity WHERE owner=?", (owner,))

    def activity(self):
        with self._tx(_software_op='activity') as db:
            self._policy(db, allow_stopped=True)
            row = db.execute("SELECT owner,kind FROM execution_activity").fetchone()
            return None if row is None else (row["owner"],row["kind"])

    def status(self):
        with self._tx() as db:
            self._policy(db,allow_stopped=True)
            row=db.execute("SELECT stopped FROM control WHERE singleton=1").fetchone()
            return {"stopped":bool(row[0]),"pending":db.execute("SELECT COUNT(*) FROM executions WHERE state IN ('started','cancel_requested')").fetchone()[0]}

    def register_grant(self, grant):
        """Trusted operator/application entry point, never a model action."""
        if type(grant) is MissionGrant:
            _deny_scanner(grant.mission_id)
            if type(grant.capabilities) is frozenset:
                for cap in grant.capabilities:_deny_scanner(action=cap)
        now = self._now()
        from security_state import _software_db_pin,_software_claim_scope
        if self._connection is not None and _software_db_pin(self._connection) is not None:
            with self._tx(_software_op='register_grant') as db:
                self._policy(db)
                _,mid=_software_claim_scope(db)
                if (type(grant) is not MissionGrant or grant.mission_id!=mid or type(grant.policy_version) is not str
                        or grant.policy_version!='execution/software-csv-fixture/1.0'
                        or type(grant.capabilities) is not frozenset or grant.capabilities!=frozenset(('software_publish_v1',))
                        or type(grant.routes) is not frozenset or grant.routes
                        or type(grant.cloud_data) is not frozenset or grant.cloud_data
                        or not all(type(v) is int for v in (grant.actions,grant.calls,grant.tokens,grant.seconds))
                        or (grant.actions,grant.calls,grant.tokens,grant.seconds)!=(1,0,0,180)
                        or not _number(grant.deadline) or not now<grant.deadline<=now+180):
                    raise SecurityDenied('software_grant_denied')
                self._software_registration=grant
                try:self._insert_grant(db,grant)
                finally:self._software_registration=None
            return
        from security_state import _research_db_pin,_research_claim_scope
        if self._connection is not None and _research_db_pin(self._connection) is not None:
            with self._tx(_software_op='register_grant') as db:
                self._policy(db)
                _,mid=_research_claim_scope(db)
                if (type(grant) is not MissionGrant or grant.mission_id!=mid or type(grant.policy_version) is not str
                        or grant.policy_version!='execution/research-bibliography-fixture/1.0'
                        or type(grant.capabilities) is not frozenset or grant.capabilities!=frozenset(('research_publish_v1',))
                        or type(grant.routes) is not frozenset or grant.routes
                        or type(grant.cloud_data) is not frozenset or grant.cloud_data
                        or not all(type(v) is int for v in (grant.actions,grant.calls,grant.tokens,grant.seconds))
                        or (grant.actions,grant.calls,grant.tokens,grant.seconds)!=(1,0,0,180)
                        or not _number(grant.deadline) or not now<grant.deadline<=now+180):
                    raise SecurityDenied('research_grant_denied')
                self._research_registration=grant
                try:self._insert_grant(db,grant)
                finally:self._research_registration=None
            return
        from security_state import _pump_db_pin,_pump_claim_scope
        if self._connection is not None and _pump_db_pin(self._connection) is not None:
            with self._tx(_software_op='register_grant') as db:
                self._policy(db)
                _,mid=_pump_claim_scope(db)
                if (type(grant) is not MissionGrant or grant.mission_id!=mid or type(grant.policy_version) is not str
                        or grant.policy_version!='execution/pump-demand-fixture/1.0'
                        or type(grant.capabilities) is not frozenset or grant.capabilities!=frozenset(('pump_publish_v1',))
                        or type(grant.routes) is not frozenset or grant.routes
                        or type(grant.cloud_data) is not frozenset or grant.cloud_data
                        or not all(type(v) is int for v in (grant.actions,grant.calls,grant.tokens,grant.seconds))
                        or (grant.actions,grant.calls,grant.tokens,grant.seconds)!=(1,0,0,180)
                        or not _number(grant.deadline) or not now<grant.deadline<=now+180):
                    raise SecurityDenied('pump_grant_denied')
                self._pump_registration=grant
                try:self._insert_grant(db,grant)
                finally:self._pump_registration=None
            return
        if (type(grant) is not MissionGrant or not _identifier(grant.mission_id)
                or grant.policy_version != POLICY.version
                or type(grant.capabilities) is not frozenset or not grant.capabilities <= POLICY.capabilities
                or type(grant.routes) is not frozenset or not all(_identifier(r) for r in grant.routes)
                or type(grant.cloud_data) is not frozenset or not grant.cloud_data <= {"PUBLIC", "LOCAL", "SENSITIVE"}
                or not _integer(grant.actions, 1, POLICY.max_actions)
                or not _integer(grant.calls, 0, POLICY.max_calls)
                or not _integer(grant.tokens, 0, POLICY.max_tokens)
                or not _integer(grant.seconds, 1, POLICY.max_seconds)
                or not _number(grant.deadline) or not now < grant.deadline <= now + POLICY.max_seconds):
            raise SecurityDenied("invalid_grant")
        with self._tx() as db:
            _continuation_generic_deny(db)
            self._policy(db)
            self._insert_grant(db,grant)

    def _insert_grant(self,db,grant):
        from security_state import _software_db_pin,_software_claim_scope
        if _software_db_pin(db) is not None:
            _,mid=_software_claim_scope(db)
            if self._connection is not db or getattr(self,'_software_registration',None) is not grant or grant.mission_id!=mid:raise SecurityDenied('software_grant_denied')
            from software_execution_policy import IDENTITY
            identity=IDENTITY
        from security_state import _research_db_pin,_research_claim_scope
        if _research_db_pin(db) is not None:
            _,mid=_research_claim_scope(db)
            if self._connection is not db or getattr(self,'_research_registration',None) is not grant or grant.mission_id!=mid:raise SecurityDenied('research_grant_denied')
            from research_execution_policy import IDENTITY
            identity=IDENTITY
        from security_state import _pump_db_pin,_pump_claim_scope
        if _pump_db_pin(db) is not None:
            _,mid=_pump_claim_scope(db)
            if self._connection is not db or getattr(self,'_pump_registration',None) is not grant or grant.mission_id!=mid:raise SecurityDenied('pump_grant_denied')
            from pump_execution_policy import IDENTITY
            identity=IDENTITY
        elif _software_db_pin(db) is None and _research_db_pin(db) is None:identity=POLICY.identity
        if db.execute("SELECT 1 FROM grants WHERE mission=?", (grant.mission_id,)).fetchone():
            raise SecurityDenied("grant_exists")
        db.execute("INSERT INTO grants(mission,policy,revoked,capabilities,routes,cloud_data,actions,calls,tokens,seconds,deadline) VALUES(?,?,0,?,?,?,?,?,?,?,?)", (
            grant.mission_id, identity, _json(sorted(grant.capabilities)),
            _json(sorted(grant.routes)), _json(sorted(grant.cloud_data)),
            grant.actions, grant.calls, grant.tokens, grant.seconds, grant.deadline,
        ))

    def _crossref_rows(self, db, mission):
        _deny_scanner(mission)
        grant=db.execute("SELECT * FROM grants WHERE mission=?",(mission,)).fetchone()
        if (grant is None or grant["revoked"] or grant["policy"]!=POLICY.identity
                or self._now()>=grant["deadline"]):
            raise SecurityDenied("crossref_grant_denied")
        try:
            rows=json.loads(grant["crossref_approvals"])
            if type(rows) is not list or len(rows)>CROSSREF_MAX_APPROVALS:
                raise ValueError()
            seen=set()
            executions=set()
            for item in rows:
                if (type(item) is not dict or set(item)!={"id","mission","action","destination",
                        "query_sha256","wire_sha256","deadline","execution_id","consumed"}
                        or item["mission"]!=mission or item["action"]!="research" or item["destination"]!="crossref"
                        or type(item["id"]) is not str or len(item["id"])!=32 or item["id"] in seen
                        or any(type(item[k]) is not str or len(item[k])!=64
                               or any(c not in "0123456789abcdef" for c in item[k])
                               for k in ("query_sha256","wire_sha256"))
                        or not _number(item["deadline"]) or item["deadline"]>grant["deadline"]
                        or type(item["consumed"]) is not bool
                        or (item["execution_id"] is not None and
                            (type(item["execution_id"]) is not str or len(item["execution_id"])!=32
                             or item["execution_id"] in executions))
                        or (item["consumed"] and item["execution_id"] is None)):
                    raise ValueError()
                seen.add(item["id"])
                if item["execution_id"] is not None:executions.add(item["execution_id"])
        except (ValueError,TypeError,KeyError,IndexError):
            raise SecurityDenied("crossref_disclosure_unavailable") from None
        return grant,rows

    def _write_crossref(self,db,mission,rows):
        db.execute("UPDATE grants SET crossref_approvals=? WHERE mission=?",(_json(rows),mission))

    def approve_crossref(self, mission, query):
        """Trusted operator entry only. No agent-supplied receipt or boolean."""
        url,_,qh,wh=crossref_wire(query)
        if not isinstance(mission,str) or len(mission) not in (12,32) or any(c not in "0123456789abcdef" for c in mission):
            raise SecurityDenied("crossref_mission_denied")
        with self._tx() as db:
            _continuation_generic_deny(db)
            self._policy(db)
            grant=db.execute("SELECT * FROM grants WHERE mission=?",(mission,)).fetchone()
            if (grant is None or grant["revoked"] or grant["policy"]!=POLICY.identity
                    or self._now()>=grant["deadline"]
                    or "research" not in json.loads(grant["capabilities"])
                    or "crossref" not in json.loads(grant["routes"])):
                raise SecurityDenied("crossref_grant_denied")
            # Explicit, additive upgrade only at approval. grants is already
            # included in the existing anchored schema/row digest.
            if "crossref_approvals" not in grant.keys():
                db.execute("ALTER TABLE grants ADD COLUMN crossref_approvals TEXT NOT NULL DEFAULT '[]'")
            grant,rows=self._crossref_rows(db,mission)
            if len(rows)>=CROSSREF_MAX_APPROVALS or any(r["query_sha256"]==qh for r in rows):
                raise SecurityDenied("crossref_approval_replay_or_limit")
            deadline=min(self._now()+CROSSREF_TTL,grant["deadline"])
            if deadline<=self._now():raise SecurityDenied("crossref_approval_expired")
            receipt={"id":uuid.uuid4().hex,"mission":mission,"action":"research","destination":"crossref",
                     "query_sha256":qh,"wire_sha256":wh,"deadline":deadline,
                     "execution_id":None,"consumed":False}
            rows.append(receipt);self._write_crossref(db,mission,rows)
            return dict(receipt,query=query,url=url)

    def _crossref_check(self, db, mission, query, execution_id=None):
        _,_,qh,wh=crossref_wire(query)
        _,rows=self._crossref_rows(db,mission)
        matches=[r for r in rows if r["query_sha256"]==qh and r["wire_sha256"]==wh]
        if (len(matches)!=1 or matches[0]["execution_id"]!=execution_id
                or matches[0]["consumed"] or self._now()>=matches[0]["deadline"]):
            raise SecurityDenied("crossref_disclosure_denied")
        return rows,matches[0]

    def check_crossref(self, execution_id, mission, query):
        """Recheck bound approval + exact effect while transport has not begun."""
        with self._tx() as db:
            _continuation_generic_deny(db)
            self._policy(db)
            row=db.execute("SELECT * FROM executions WHERE id=?",(execution_id,)).fetchone()
            if (row is None or row["mission"]!=mission or row["action"]!="research"
                    or row["destination"]!="crossref" or row["state"]!="started"
                    or row["transport_started"] or row["operation_deadline"] is None
                    or self._now()>=row["operation_deadline"]
                    or row["effect_binding"]!=hashlib.sha256(_json({"query":query}).encode("ascii")).hexdigest()):
                raise SecurityDenied("crossref_disclosure_denied")
            self._crossref_check(db,mission,query,execution_id)

    def _check(self, db, request, *, check_budget=True):
        if type(request) is not ExecutionRequest:
            raise SecurityDenied("invalid_request")
        _deny_scanner(request.mission_id,request.action)
        request.validate()
        if _continuation_enabled(db):
            _continuation_private_required(db)
            if not _continuation_reservation_valid(request.action,request.calls,request.tokens):raise _continuation_deny()
        self._policy(db)
        from security_state import _software_db_pin,_software_runtime_scope
        if _software_db_pin(db) is not None:
            run=_software_runtime_scope(db,'reserve' if check_budget else 'dispatch')
            from project_mission_software_schema import action
            from software_execution_policy import IDENTITY
            expected=ExecutionRequest.create(run.mid,'software_publish_v1',action(),seconds=request.seconds)
            if request!=expected or not 1<=request.seconds<=5:raise SecurityDenied('software_request_denied')
            grant=db.execute("SELECT * FROM grants WHERE mission=?",(run.mid,)).fetchone()
            if (grant is None or grant['revoked'] or grant['policy']!=IDENTITY
                    or self._now()+request.seconds>grant['deadline'] or grant['actions']!=1
                    or grant['calls'] or grant['tokens'] or grant['capabilities']!='["software_publish_v1"]'
                    or grant['routes']!='[]' or grant['cloud_data']!='[]'
                    or check_budget and db.execute('SELECT 1 FROM executions LIMIT 1').fetchone()):raise SecurityDenied('software_request_denied')
            return grant
        from security_state import _research_db_pin,_research_runtime_scope
        if _research_db_pin(db) is not None:
            run=_research_runtime_scope(db,'reserve' if check_budget else 'dispatch')
            from project_mission_research_schema import action
            from research_execution_policy import IDENTITY
            expected=ExecutionRequest.create(run.mid,'research_publish_v1',action(),seconds=request.seconds)
            if request!=expected or not 1<=request.seconds<=5:raise SecurityDenied('research_request_denied')
            grant=db.execute("SELECT * FROM grants WHERE mission=?",(run.mid,)).fetchone()
            if (grant is None or grant['revoked'] or grant['policy']!=IDENTITY
                    or self._now()+request.seconds>grant['deadline'] or grant['actions']!=1
                    or grant['calls'] or grant['tokens'] or grant['capabilities']!='["research_publish_v1"]'
                    or grant['routes']!='[]' or grant['cloud_data']!='[]'
                    or check_budget and db.execute('SELECT 1 FROM executions LIMIT 1').fetchone()):raise SecurityDenied('research_request_denied')
            return grant
        from security_state import _pump_db_pin,_pump_runtime_scope
        if _pump_db_pin(db) is not None:
            run=_pump_runtime_scope(db,'reserve' if check_budget else 'dispatch')
            from project_mission_pump_schema import action
            from pump_execution_policy import IDENTITY
            expected=ExecutionRequest.create(run.mid,'pump_publish_v1',action(run.approval.binding.approval.binding.approval.parameters),seconds=request.seconds)
            if request!=expected or not 1<=request.seconds<=5:raise SecurityDenied('pump_request_denied')
            grant=db.execute("SELECT * FROM grants WHERE mission=?",(run.mid,)).fetchone()
            if (grant is None or grant['revoked'] or grant['policy']!=IDENTITY
                    or self._now()+request.seconds>grant['deadline'] or grant['actions']!=1
                    or grant['calls'] or grant['tokens'] or grant['capabilities']!='["pump_publish_v1"]'
                    or grant['routes']!='[]' or grant['cloud_data']!='[]'
                    or check_budget and db.execute('SELECT 1 FROM executions LIMIT 1').fetchone()):raise SecurityDenied('pump_request_denied')
            return grant
        now = self._now()
        grant = db.execute("SELECT * FROM grants WHERE mission=?", (request.mission_id,)).fetchone()
        if grant is None or grant["revoked"] or grant["policy"] != POLICY.identity:
            raise SecurityDenied("grant_unavailable")
        if now + request.seconds > grant["deadline"] or request.seconds > grant["seconds"]:
            raise SecurityDenied("deadline")
        if request.action not in POLICY.capabilities or request.action not in json.loads(grant["capabilities"]):
            raise SecurityDenied("capability_denied")
        if request.destination and request.destination not in json.loads(grant["routes"]):
            raise SecurityDenied("route_denied")
        if request.action in EXTERNAL and not request.destination:
            raise SecurityDenied("route_denied")
        if request.data_class == "SECRET":
            raise SecurityDenied("secret_denied")
        if request.destination and request.destination != "local" and request.data_class not in json.loads(grant["cloud_data"]):
            raise SecurityDenied("disclosure_denied")
        if request.destination=="crossref":
            query=_crossref_query(request)
            if check_budget:self._crossref_check(db,request.mission_id,query)
        from security_state import revision_for
        edge=revision_for(db,request.mission_id)
        if edge:
            if edge['successor']!=request.mission_id or request.action!='delegate':
                raise SecurityDenied('classic_revision_authority')
            p=edge['proposal']
            if request.destination not in p['routes'] or grant['deadline']!=p['limits']['deadline']:
                raise SecurityDenied('classic_revision_authority')
            if check_budget:
                used=db.execute("SELECT COUNT(*),COALESCE(SUM(calls),0),COALESCE(SUM(tokens),0),COALESCE(SUM(seconds),0) FROM executions WHERE mission IN (?,?)",
                    (edge['predecessor'],edge['successor'])).fetchone()
                if any(a+b>p['limits'][key] for a,b,key in zip(used,(1,request.calls,request.tokens,request.seconds),('actions','calls','tokens','seconds'))):
                    raise SecurityDenied('classic_revision_budget')
        if check_budget:self._check_budget(db,request,grant,now)
        return grant

    def _check_budget(self,db,request,grant,now):
        # Expired reservations never reached dispatch; safe to revoke.
        db.execute("UPDATE executions SET state='revoked' WHERE state='reserved' AND expiry<=?", (now,))
        _continuation_terminal_conservative(db)
        replay_states=("reserved","started","cancel_requested","uncertain")
        if request.action in MODEL_CALLS | EXTERNAL:
            replay_states+=("succeeded",)
        placeholders=",".join("?" for _ in replay_states)
        if db.execute("SELECT 1 FROM executions WHERE mission=? AND fingerprint=? AND state IN ("+placeholders+")",
                      (request.mission_id,request.fingerprint,*replay_states)).fetchone():
            raise SecurityDenied("replay_or_inflight")
        used = db.execute(
            "SELECT COUNT(*),COALESCE(SUM(calls),0),COALESCE(SUM(tokens),0) "
            "FROM executions WHERE mission=? AND state!='revoked'", (request.mission_id,)).fetchone()
        # Wall-clock budget is a deadline and per-operation ceiling, not
        # the sum of maximum timeouts of sequential operations.
        for current, needed, limit in zip(used, (1,request.calls,request.tokens),
                                           (grant["actions"],grant["calls"],grant["tokens"])):
            if current + needed > limit:
                raise SecurityDenied("budget_exhausted")

    def authorize(self, request):
        """Informational only. reserve() repeats every check atomically."""
        from security_state import _software_db_pin
        if self._connection is not None and _software_db_pin(self._connection) is not None:
            raise SecurityDenied('software_bootstrap_only')
        from security_state import _research_db_pin
        if self._connection is not None and _research_db_pin(self._connection) is not None:raise SecurityDenied('research_claim_only')
        from security_state import _pump_db_pin
        if self._connection is not None and _pump_db_pin(self._connection) is not None:raise SecurityDenied('pump_ready_only')
        try:
            if type(request) is ExecutionRequest:_deny_scanner(request.mission_id,request.action)
            with self._tx() as db:
                grant = self._check(db, request)
                return AuthorizationDecision("ALLOW", "authorized", POLICY.identity,
                                             tuple(grant[k] for k in ("actions","calls","tokens","seconds")))
        except SecurityDenied as exc:
            return AuthorizationDecision("DENY", str(exc), POLICY.identity)
        except (ValueError, TypeError, KeyError):
            return AuthorizationDecision("DENY", "policy_unavailable", POLICY.identity)

    def reserve(self, request, *, ttl=MAX_LEASE_SECONDS):
        if type(request) is ExecutionRequest:_deny_scanner(request.mission_id,request.action)
        if not _integer(ttl, 1, MAX_LEASE_SECONDS):
            raise SecurityDenied("invalid_lease_ttl")
        with self._tx(_software_op='reserve') as db:
            from security_state import _software_db_pin
            if _software_db_pin(db) is not None and ttl>5:raise SecurityDenied('software_lease_ttl')
            grant = self._check(db, request)
            return self._reserve_checked(db,request,grant,ttl)

    def _reserve_checked(self,db,request,grant,ttl):
        from security_state import _research_db_pin
        from security_state import _software_db_pin
        if _software_db_pin(db) is not None:
            if not _integer(ttl,1,5) or self._check(db,request)!=grant:raise SecurityDenied('software_reserve_denied')
            from software_execution_policy import IDENTITY
            policy=IDENTITY
        elif _research_db_pin(db) is not None:
            if not _integer(ttl,1,5) or self._check(db,request)!=grant:raise SecurityDenied('research_reserve_denied')
            from research_execution_policy import IDENTITY
            policy=IDENTITY
        elif __import__('security_state')._pump_db_pin(db) is not None:
            if not _integer(ttl,1,5) or self._check(db,request)!=grant:raise SecurityDenied('pump_reserve_denied')
            from pump_execution_policy import IDENTITY
            policy=IDENTITY
        else:policy=POLICY.identity
        ident = uuid.uuid4().hex
        expiry = min(self._now()+ttl, grant["deadline"]-request.seconds)
        if expiry <= self._now():
            raise SecurityDenied("deadline")
        if request.destination=="crossref":
            rows,approval=self._crossref_check(db,request.mission_id,_crossref_query(request))
            approval["execution_id"]=ident
            self._write_crossref(db,request.mission_id,rows)
        cle_budget.reserve_execution(db,ident,request,self._now())
        db.execute("INSERT INTO executions(id,mission,policy,fingerprint,binding,action,destination,calls,tokens,seconds,expiry,state) "
                   "VALUES(?,?,?,?,?,?,?,?,?,?,?,'reserved')",
                   (ident,request.mission_id,policy,request.fingerprint,request.binding,
                    request.action,request.destination,request.calls,request.tokens,request.seconds,expiry))
        return ExecutionLease(ident, request.mission_id, request.binding, expiry)

    def dispatch(self, lease, request):
        """Consume once, at the actual effect boundary, using the actual request."""
        if type(lease) is not ExecutionLease:
            raise SecurityDenied("lease_required")
        _deny_scanner(lease.mission_id)
        if type(request) is ExecutionRequest:_deny_scanner(request.mission_id,request.action)
        with self._tx(_software_op='dispatch') as db:
            self._check(db, request, check_budget=False)
            return self._dispatch_checked(db,lease,request)

    def _dispatch_checked(self,db,lease,request):
        from security_state import _research_db_pin
        from security_state import _software_db_pin
        if _software_db_pin(db) is not None:
            self._check(db,request,check_budget=False)
            from software_execution_policy import IDENTITY
            policy=IDENTITY
        elif _research_db_pin(db) is not None:
            self._check(db,request,check_budget=False)
            from research_execution_policy import IDENTITY
            policy=IDENTITY
        elif __import__('security_state')._pump_db_pin(db) is not None:
            self._check(db,request,check_budget=False)
            from pump_execution_policy import IDENTITY
            policy=IDENTITY
        else:policy=POLICY.identity
        row = db.execute("SELECT * FROM executions WHERE id=?", (lease.execution_id,)).fetchone()
        if (row is None or row["state"] != "reserved" or row["policy"] != policy
                or row["mission"] != request.mission_id or row["mission"] != lease.mission_id
                or row["binding"] != request.binding or row["binding"] != lease.binding
                or row["expiry"] != lease.expires_at or row["expiry"] <= self._now()):
            raise SecurityDenied("invalid_or_consumed_lease")
        if _continuation_enabled(db):
            self._continuation_dispatch_check(db,lease,request,row)
        if request.destination=="crossref":
            self._crossref_check(db,request.mission_id,_crossref_query(request),lease.execution_id)
        cle_budget.check_execution(db,lease.execution_id,request,self._now())
        db.execute("UPDATE executions SET state='started',operation_deadline=? WHERE id=?",
                   (self._now()+request.seconds,lease.execution_id))
        if _research_db_pin(db) is not None:
            from security_state import _research_runtime_scope
            run=_research_runtime_scope(db,'dispatch')
            if run.eid is not None:raise SecurityDenied('research_execution_replay')
            run.eid=lease.execution_id
        if __import__('security_state')._pump_db_pin(db) is not None:
            from security_state import _pump_runtime_scope
            run=_pump_runtime_scope(db,'dispatch')
            if run.eid is not None:raise SecurityDenied('pump_execution_replay')
            run.eid=lease.execution_id
        return lease.execution_id

    def check_running(self, execution_id, mission_id, *, binding=None):
        """Recheck the live grant immediately before each subsidiary launch."""
        _deny_scanner(mission_id)
        with self._tx(_software_op='check_running') as db:
            _continuation_generic_deny(db)
            row=db.execute("SELECT mission,action FROM executions WHERE id=?",(execution_id,)).fetchone()
            if row is not None:_deny_scanner(row[0],row[1])
            return self._check_running_checked(db,execution_id,mission_id,binding)

    def _check_running_checked(self,db,execution_id,mission_id,binding):
        from security_state import _software_db_pin,_software_runtime_scope
        if _software_db_pin(db) is not None:
            run=_software_runtime_scope(db,'check_running')
            if mission_id!=run.mid or not _result_hex(binding,64):raise SecurityDenied('software_scope_denied')
        from security_state import _research_db_pin,_research_runtime_scope
        if _research_db_pin(db) is not None:
            run=_research_runtime_scope(db,'check_running')
            if execution_id!=run.eid or mission_id!=run.mid or not _result_hex(binding,64):raise SecurityDenied('research_scope_denied')
        from security_state import _pump_db_pin,_pump_runtime_scope
        if _pump_db_pin(db) is not None:
            run=_pump_runtime_scope(db,'check_running')
            if execution_id!=run.eid or mission_id!=run.mid or not _result_hex(binding,64):raise SecurityDenied('pump_scope_denied')
        policy=self._policy(db)['policy']
        row = db.execute("SELECT e.state,e.mission,e.binding,e.operation_deadline,g.revoked,g.deadline,g.policy "
                         "FROM executions e JOIN grants g ON e.mission=g.mission WHERE e.id=?",
                         (execution_id,)).fetchone()
        if (row is None or row["mission"] != mission_id or row["state"] != "started"
                or row["revoked"] or row["policy"] != policy
                or (binding is not None and row["binding"]!=binding)
                or row["operation_deadline"] is None
                or self._now() >= min(row["deadline"],row["operation_deadline"])):
            raise SecurityDenied("execution_inactive")
        cle_budget.check_running_execution(db,execution_id,mission_id,self._now())
        return True

    def bind_effect(self, execution_id, mission_id, destination, effect, identity=None):
        """One irreversible network effect per execution; stores only a digest."""
        _deny_scanner(mission_id)
        binding=hashlib.sha256(_json(effect).encode("ascii")).hexdigest()
        identity=hashlib.sha256(_json(effect if identity is None else identity).encode("ascii")).hexdigest()
        with self._tx() as db:
            _continuation_generic_deny(db)
            self._policy(db)
            row=db.execute("SELECT e.*,g.revoked,g.deadline AS mission_deadline,g.policy AS grant_policy "
                           "FROM executions e JOIN grants g ON e.mission=g.mission WHERE e.id=?",(execution_id,)).fetchone()
            slot=db.execute("SELECT owner FROM execution_activity").fetchone()
            if row is not None:_deny_scanner(row["mission"],row["action"])
            if (row is None or slot is None or slot[0]!=mission_id or row["mission"]!=mission_id
                    or row["state"]!="started" or row["revoked"] or row["grant_policy"]!=POLICY.identity
                    or row["destination"]!=destination or row["effect_binding"] is not None
                    or row["operation_deadline"] is None
                    or self._now()>=min(row["mission_deadline"],row["operation_deadline"])):
                raise SecurityDenied("effect_not_authorized")
            if destination=="crossref":
                if row["action"]!="research" or type(effect) is not dict or set(effect)!={"query"}:
                    raise SecurityDenied("crossref_disclosure_denied")
                self._crossref_check(db,mission_id,effect["query"],execution_id)
            # Conservative exact-effect exclusion across missions and restarts.
            if destination and db.execute(
                "SELECT 1 FROM executions WHERE destination=? AND effect_identity=? AND id!=? "
                "AND state IN ('started','cancel_requested','uncertain')",
                (destination,identity,execution_id)).fetchone():
                raise SecurityDenied("unresolved_effect")
            db.execute("UPDATE executions SET effect_binding=?,effect_identity=? WHERE id=?",
                       (binding,identity,execution_id))
        return binding

    def verify_effect(self,execution_id,effect):
        binding=hashlib.sha256(_json(effect).encode('ascii')).hexdigest()
        with self._tx() as db:
            _continuation_generic_deny(db)
            self._policy(db)
            row=db.execute('SELECT effect_binding,mission,action FROM executions WHERE id=?',(execution_id,)).fetchone()
            if row is not None:_deny_scanner(row[1],row[2])
            if row is None or row[0]!=binding:raise SecurityDenied('effect_binding_mismatch')

    def record_quota(self, execution_id, mission_id, receipt):
        _deny_scanner(mission_id)
        if not _identifier(receipt):
            raise SecurityDenied("invalid_quota_receipt")
        with self._tx() as db:
            _continuation_generic_deny(db)
            self._policy(db)
            row=db.execute("SELECT mission,state,effect_binding,quota_receipt,transport_started,action FROM executions WHERE id=?",(execution_id,)).fetchone()
            if row is not None:_deny_scanner(row["mission"],row["action"])
            if (row is None or row["mission"]!=mission_id or row["state"]!="started"
                    or row["effect_binding"] is None or row["quota_receipt"] is not None or row["transport_started"]):
                raise SecurityDenied("quota_binding_denied")
            db.execute("UPDATE executions SET quota_receipt=? WHERE id=?",(receipt,execution_id))

    def quota_receipt(self,execution_id):
        with self._tx() as db:
            _continuation_generic_deny(db)
            self._policy(db)
            row=db.execute('SELECT quota_receipt,mission,action FROM executions WHERE id=?',(execution_id,)).fetchone()
            if row is not None:_deny_scanner(row[1],row[2])
            if row is None:raise SecurityDenied('quota_binding_denied')
            return row[0]

    def begin_transport(self, execution_id, mission_id, destination, quota_required, *, crossref_query=None):
        """One irreversible transport claim. Called under LAUNCH_GATE at first send."""
        _deny_scanner(mission_id)
        with self._tx() as db:
            _continuation_generic_deny(db)
            self._policy(db)
            row=db.execute("SELECT e.*,g.revoked,g.deadline AS mission_deadline,g.policy AS grant_policy "
                           "FROM executions e JOIN grants g ON e.mission=g.mission WHERE e.id=?",(execution_id,)).fetchone()
            slot=db.execute("SELECT owner FROM execution_activity").fetchone()
            if row is not None:_deny_scanner(row["mission"],row["action"])
            if (row is None or slot is None or slot[0]!=mission_id or row["mission"]!=mission_id
                    or row["state"]!="started" or row["revoked"] or row["grant_policy"]!=POLICY.identity
                    or row["destination"]!=destination or row["effect_binding"] is None or row["transport_started"]
                    or (quota_required and row["quota_receipt"] is None)
                    or row["operation_deadline"] is None
                    or self._now()>=min(row["mission_deadline"],row["operation_deadline"])):
                raise SecurityDenied("transport_not_authorized")
            if destination=="crossref":
                if (row["action"]!="research" or row["effect_binding"]!=hashlib.sha256(
                        _json({"query":crossref_query}).encode("ascii")).hexdigest()):
                    raise SecurityDenied("crossref_disclosure_denied")
                rows,approval=self._crossref_check(db,mission_id,crossref_query,execution_id)
                approval["consumed"]=True
                self._write_crossref(db,mission_id,rows)
            db.execute("UPDATE executions SET transport_started=1 WHERE id=?",(execution_id,))

    def interrupt_mission(self, mission_id):
        """Retain charges of any possibly dispatched work, release unused leases."""
        with self._tx() as db:
            self._policy(db, allow_stopped=True)
            db.execute("UPDATE executions SET state='revoked' WHERE mission=? AND state='reserved'", (mission_id,))
            db.execute("UPDATE executions SET state='uncertain',cleanup=0 WHERE mission=? AND state IN ('started','cancel_requested')", (mission_id,))
            _continuation_terminal_conservative(db)

    def cancel(self, execution_id):
        with self._tx() as db:
            self._policy(db, allow_stopped=True)
            row = db.execute("SELECT state FROM executions WHERE id=?", (execution_id,)).fetchone()
            if row is None:
                raise SecurityDenied("unknown_execution")
            state = {"reserved":"revoked","started":"cancel_requested"}.get(row[0], row[0])
            db.execute("UPDATE executions SET state=? WHERE id=?", (state,execution_id))
            _continuation_terminal_conservative(db)
            return state

    def finalize(self, execution_id, outcome):
        if (type(outcome) is not ExecutionOutcome or outcome.state not in ("succeeded","failed","cancelled","uncertain")
                or type(outcome.cleanup_verified) is not bool or type(outcome.effects_uncertain) is not bool
                or not _integer(outcome.observed_calls,0,MAX_CALLS)
                or not _integer(outcome.observed_tokens,0,MAX_TOKENS)):
            raise SecurityDenied("invalid_outcome")
        with self._tx(_software_op='finalize') as db:
            if _continuation_enabled(db):_continuation_private_required(db)
            self._policy(db, allow_stopped=True)
            row=db.execute("SELECT mission,action FROM executions WHERE id=?",(execution_id,)).fetchone()
            if row is not None:_deny_scanner(row[0],row[1])
            return self._finalize_checked(db,execution_id,outcome)

    def _finalize_checked(self,db,execution_id,outcome):
        from security_state import _software_db_pin,_software_runtime_scope
        if _software_db_pin(db) is not None:
            run=_software_runtime_scope(db,'finalize')
            if (type(outcome) is not ExecutionOutcome or outcome!=ExecutionOutcome('succeeded',True,False,0,0) or
                    db.execute('SELECT mission,state FROM executions WHERE id=? AND operation_deadline>?',(execution_id,self._now())).fetchone() is None
                    or db.execute('SELECT mission FROM executions WHERE id=?',(execution_id,)).fetchone()[0]!=run.mid):raise SecurityDenied('software_finalize_denied')
        from security_state import _research_db_pin,_research_runtime_scope
        if _research_db_pin(db) is not None:
            run=_research_runtime_scope(db,'finalize')
            if (execution_id!=run.eid or type(outcome) is not ExecutionOutcome or outcome!=ExecutionOutcome('succeeded',True,False,0,0) or
                    db.execute('SELECT mission,state FROM executions WHERE id=? AND operation_deadline>?',(execution_id,self._now())).fetchone() is None
                    or db.execute('SELECT mission FROM executions WHERE id=?',(execution_id,)).fetchone()[0]!=run.mid):raise SecurityDenied('research_finalize_denied')
        from security_state import _pump_db_pin,_pump_runtime_scope
        if _pump_db_pin(db) is not None:
            run=_pump_runtime_scope(db,'finalize')
            if (execution_id!=run.eid or type(outcome) is not ExecutionOutcome or outcome!=ExecutionOutcome('succeeded',True,False,0,0) or
                    db.execute('SELECT mission,state FROM executions WHERE id=? AND operation_deadline>?',(execution_id,self._now())).fetchone() is None
                    or db.execute('SELECT mission FROM executions WHERE id=?',(execution_id,)).fetchone()[0]!=run.mid):raise SecurityDenied('pump_finalize_denied')
        row = db.execute("SELECT state,calls,tokens FROM executions WHERE id=?", (execution_id,)).fetchone()
        if row is None or row["state"] not in ACTIVE:
            raise SecurityDenied("invalid_execution_state")
        state = outcome.state
        if (not outcome.cleanup_verified or outcome.effects_uncertain
                or row["state"] == "cancel_requested"
                or outcome.observed_calls > row["calls"] or outcome.observed_tokens > row["tokens"]):
            state = "uncertain"
        db.execute("UPDATE executions SET state=?,cleanup=?,observed_calls=?,observed_tokens=? WHERE id=?",
                   (state,int(outcome.cleanup_verified),outcome.observed_calls,outcome.observed_tokens,execution_id))
        return state

    def revoke_mission(self, mission_id):
        with LAUNCH_GATE,self._tx(_software_op='revoke_mission') as db:
            from security_state import _software_db_pin,_software_runtime_scope
            if _software_db_pin(db) is not None and mission_id!=_software_runtime_scope(db,'revoke_mission').mid:raise SecurityDenied('software_scope_denied')
            from security_state import _research_db_pin,_research_runtime_scope
            if _research_db_pin(db) is not None and mission_id!=_research_runtime_scope(db,'revoke_mission').mid:raise SecurityDenied('research_scope_denied')
            from security_state import _pump_db_pin,_pump_runtime_scope
            if _pump_db_pin(db) is not None and mission_id!=_pump_runtime_scope(db,'revoke_mission').mid:raise SecurityDenied('pump_scope_denied')
            self._policy(db, allow_stopped=True)
            cle_budget.revoke(db,mission_id)
            db.execute("UPDATE grants SET revoked=1 WHERE mission=?", (mission_id,))
            db.execute("UPDATE executions SET state='revoked' WHERE mission=? AND state='reserved'", (mission_id,))
            db.execute("UPDATE executions SET state='cancel_requested' WHERE mission=? AND state='started'", (mission_id,))
            _continuation_terminal_conservative(db)
            return tuple(row[0] for row in db.execute("SELECT id FROM executions WHERE mission=? AND state='cancel_requested'", (mission_id,)))

    def emergency_stop(self):
        """Persist stop and revoke outstanding leases; host owns runtime cleanup."""
        with LAUNCH_GATE,self._tx() as db:
            self._policy(db, allow_stopped=True)
            cle_budget.revoke(db)
            db.execute("UPDATE control SET stopped=1 WHERE singleton=1")
            db.execute("UPDATE grants SET revoked=1")
            db.execute("UPDATE executions SET state='revoked' WHERE state='reserved'")
            db.execute("UPDATE executions SET state='cancel_requested' WHERE state='started'")
            _continuation_terminal_conservative(db)
            return tuple(row[0] for row in db.execute("SELECT id FROM executions WHERE state='cancel_requested'"))

    def recover(self):
        """After exclusive application startup only: never re-dispatch in-flight work."""
        with self._tx() as db:
            self._policy(db, allow_stopped=True)
            db.execute("UPDATE executions SET state='revoked' WHERE state='reserved'")
            db.execute("UPDATE executions SET state='uncertain',cleanup=0 WHERE state IN ('started','cancel_requested')")
            cle_budget.recover(db)
            db.execute("DELETE FROM execution_activity")
            _continuation_terminal_conservative(db)


    def _continuation_dispatch_check(self,db,lease,request,row):
        _continuation_private_required(db)
        v=_continuation_record(row["continuation_binding"],dict(row));a=v["admission"]
        from security_state import _continuation_rows
        _continuation_rows(db)
        from autonomous_engine import _continuation_observed
        m,checkpoint,event,grant,cap=_continuation_observed(db,request.mission_id,a["started_event_seq"])
        if (v["terminal"] is not None or a["checkpoint_sha256"]!=checkpoint or a["started_event_sha256"]!=event
                or a["grant_sha256"]!=grant or a["original_hard_cap"]!=cap or a["original_deadline"]!=m["deadline"]
                or self.activity()!=(request.mission_id,"autonomous")
                or a["payload_sha256"]!=hashlib.sha256(request.arguments.encode("ascii")).hexdigest()
                or a["data_class"]!=request.data_class or a["references_sha256"]!=_continuation_hash(list(request.references))):
            raise _continuation_deny()

    def bind_continuation_reserved(self,lease,request,admission):
        """Private checked inert fixture transaction only; precedes dispatch."""
        with self._tx() as db:
            _continuation_private_required(db)
            row=db.execute("SELECT * FROM executions WHERE id=?",(lease.execution_id,)).fetchone()
            if (type(lease) is not ExecutionLease or type(request) is not ExecutionRequest or row is None
                or row["state"]!="reserved" or row["continuation_binding"] is not None
                or row["mission"]!=lease.mission_id or row["binding"]!=lease.binding
                or row["expiry"]!=lease.expires_at or request.binding!=lease.binding):raise _continuation_deny()
            v={"admission":admission,"terminal":None,"qualification":None}
            raw=_json(v);_continuation_record(raw,dict(row))
            # Validate exact stored pre-admission checkpoint, event and grant.
            db.execute("UPDATE executions SET continuation_binding=? WHERE id=?",(raw,lease.execution_id))
            self._continuation_dispatch_check(db,lease,request,db.execute("SELECT * FROM executions WHERE id=?",(lease.execution_id,)).fetchone())

    def _continuation_seal(self,eid,event_seq,result_digest,receipt_digest,metrics_complete):
        with self._tx() as db:
            _continuation_private_required(db)
            row=db.execute("SELECT * FROM executions WHERE id=?",(eid,)).fetchone()
            if row is None:raise _continuation_deny()
            v=_continuation_record(row["continuation_binding"])
            if v["terminal"] is not None:raise _continuation_deny()
            from autonomous_engine import _continuation_event_sha
            ev=_continuation_event_sha(db,row["mission"],event_seq) if event_seq is not None else None
            if not metrics_complete:
                db.execute("UPDATE executions SET observed_calls=NULL,observed_tokens=NULL WHERE id=?",(eid,))
            row=db.execute("SELECT * FROM executions WHERE id=?",(eid,)).fetchone()
            v["terminal"]={"state":row["state"],"cleanup":row["cleanup"],"observed_calls":row["observed_calls"],
                "observed_tokens":row["observed_tokens"],"metrics_complete":metrics_complete,"result_sha256":result_digest,
                "result_receipt_sha256":receipt_digest,"terminal_event_seq":event_seq,"terminal_event_sha256":ev}
            raw=_json(v);_continuation_record(raw,dict(row))
            db.execute("UPDATE executions SET continuation_binding=? WHERE id=?",(raw,eid))

    def _scanner_catalog(self,db):
        # Exact isolated fixture variant, optional actual common CLE envelope.
        # No DDL, migrations, optional revision/active/unknown relations.
        rows=db.execute("SELECT type,name,tbl_name,sql FROM sqlite_schema LIMIT 80").fetchall()
        tables={r[1]:r[3] for r in rows if r[0]=="table"}
        expected={"missions":"CREATE TABLE missions (id TEXT PRIMARY KEY, payload TEXT NOT NULL)"}
        explicit={}
        for stmt in _SCHEMA.split(";"):
            sql=stmt.strip()
            if sql:
                _,kind,name,*_=sql.split()
                (expected if kind=="TABLE" else explicit)[name]=sql
        if set(tables)&set(cle_budget.TABLES):
            for sql in cle_budget.SCHEMA:expected[sql.split()[2]]=sql
        if tables!=expected or len(rows)>=80 or any(r[0] not in ("table","index") for r in rows):
            raise SecurityDenied("scanner_schema_denied")
        indexes={r[1]:r[3] for r in rows if r[0]=="index" and r[3] is not None}
        if indexes!=explicit or any(r[0]=="index" and r[3] is None
                                  and (not r[1].startswith("sqlite_autoindex_") or r[2] not in tables)
                                  for r in rows):
            raise SecurityDenied("scanner_schema_denied")

    def _scanner_joined(self,db,plan,*,write):
        from security_state import HostConnection, _require_policy_owner
        path,request,_=_scanner_plan_validate(plan)
        if (self._connection is not db or type(db) is not HostConnection
                or db.host_path!=path or not db.in_transaction or not db._checked
                or type(db._before) is not str or getattr(db,"_fixture",None) is not None
                or db.execute("PRAGMA query_only").fetchone()[0]!=int(not write)):
            raise SecurityDenied("scanner_fixture_denied")
        _require_policy_owner(path,None)
        self._scanner_catalog(db)
        return request

    def _scanner_time(self,plan,monotonic_ns,*,full=False):
        now=self._now()
        if (not _integer(monotonic_ns,plan.started_monotonic_ns,plan.started_monotonic_ns+90000000000-1)
                or not plan.started_wall_ms/1000<=now<min((plan.started_wall_ms+90000)/1000,plan.approval.expires_at_ms/1000)
                or full and now+90>=plan.approval.expires_at_ms/1000):
            raise SecurityDenied("scanner_deadline")
        return now

    def _scanner_exact_grant(self,db,plan,*,allow_revoked=False):
        expected=_scanner_grant(plan)
        row=db.execute("SELECT * FROM grants WHERE mission=?",(expected.mission_id,)).fetchone()
        if (row is None or row["policy"]!=POLICY.identity or row["revoked"] not in ((0,1) if allow_revoked else (0,))
                or row["capabilities"]!=_json([_SCANNER_ACTION]) or row["routes"]!=_json(["local"])
                or row["cloud_data"]!=_json([]) or row["crossref_approvals"]!="[]"
                or tuple(row[k] for k in ("actions","calls","tokens","seconds","deadline"))!=(1,0,0,90,expected.deadline)):
            raise SecurityDenied("scanner_grant_denied")
        return row

    def _scanner_slot(self,db,owner):
        slot=db.execute("SELECT owner,kind FROM execution_activity").fetchall()
        if [tuple(r) for r in slot]!=[(owner,"operator")]:
            raise SecurityDenied("scanner_activity_denied")

    def _scanner_row(self,db,plan,lease,*,allow_revoked=False,require_slot=True):
        expected=_scanner_request(plan.approval)
        if (type(lease) is not ExecutionLease or lease.mission_id!=expected.mission_id
                or lease.binding!=expected.binding or not _scanner_hex(lease.execution_id,32)):
            raise SecurityDenied("scanner_lease_denied")
        grant=self._scanner_exact_grant(db,plan,allow_revoked=allow_revoked)
        row=db.execute("SELECT * FROM executions WHERE id=?",(lease.execution_id,)).fetchone()
        if (row is None or row["mission"]!=expected.mission_id or row["policy"]!=POLICY.identity
                or row["action"]!=_SCANNER_ACTION or row["destination"]!="local"
                or row["fingerprint"]!=expected.fingerprint or row["binding"]!=expected.binding
                or tuple(row[k] for k in ("calls","tokens","seconds"))!=(0,0,90)
                or row["expiry"]!=lease.expires_at or row["effect_identity"]!=_scanner_manifest_identity(plan)
                or row["effect_binding"]!=_scanner_plan_identity(plan)
                or row["quota_receipt"] is not None or row["transport_started"]!=0
                or db.execute("SELECT COUNT(*) FROM executions WHERE mission=?",(expected.mission_id,)).fetchone()[0]!=1):
            raise SecurityDenied("scanner_lease_denied")
        if require_slot:self._scanner_slot(db,expected.mission_id)
        return row,grant

    def _scanner_admit_fixture(self,plan,monotonic_ns):
        """Joined transaction only; owning fixture wrapper must commit/readback.
        No generic capability membership exception or callback."""
        if self._connection is None:raise SecurityDenied("scanner_fixture_denied")
        with self._tx() as db:
            request=self._scanner_joined(db,plan,write=True)
            self._policy(db)
            now=self._scanner_time(plan,monotonic_ns,full=True)
            if db.execute("SELECT 1 FROM grants WHERE mission=?",(request.mission_id,)).fetchone():
                raise SecurityDenied("scanner_approval_consumed")
            if db.execute("SELECT 1 FROM execution_activity LIMIT 1").fetchone():
                raise SecurityDenied("activity_busy")
            if db.execute("SELECT 1 FROM executions WHERE (substr(mission,1,8)='scanner:' OR action=?) "
                          "AND state IN ('reserved','started','cancel_requested','uncertain') LIMIT 1",(_SCANNER_ACTION,)).fetchone():
                raise SecurityDenied("scanner_unresolved")
            from security_state import revision_for
            if revision_for(db,request.mission_id):raise SecurityDenied("scanner_revision_denied")
            tables={r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            if "missions" not in tables:raise SecurityDenied("scanner_schema_denied")
            for table in ("missions","agent_missions"):
                if table in tables:
                    for raw, in db.execute("SELECT payload FROM "+table):
                        if json.loads(raw)["status"] in ("running","planning"):raise SecurityDenied("activity_busy")
            self._insert_grant(db,_scanner_grant(plan))
            db.execute("INSERT INTO execution_activity VALUES(1,?,?)",(request.mission_id,"operator"))
            grant=self._scanner_exact_grant(db,plan)
            self._scanner_slot(db,request.mission_id)
            self._check_budget(db,request,grant,now)
            lease=self._reserve_checked(db,request,grant,MAX_LEASE_SECONDS)
            db.execute("UPDATE executions SET effect_identity=?,effect_binding=? WHERE id=?",
                (_scanner_manifest_identity(plan),_scanner_plan_identity(plan),lease.execution_id))
            self._scanner_row(db,plan,lease)
            return lease

    def _scanner_dispatch_fixture(self,plan,lease,request,monotonic_ns):
        if self._connection is None:raise SecurityDenied("scanner_fixture_denied")
        with self._tx() as db:
            expected=self._scanner_joined(db,plan,write=True)
            self._policy(db);self._scanner_time(plan,monotonic_ns,full=True)
            if type(request) is not ExecutionRequest or request!=expected:
                raise SecurityDenied("scanner_request_denied")
            self._scanner_row(db,plan,lease)
            execution_id=self._dispatch_checked(db,lease,request)
            # Charge stays 90000ms. Unlike generic dispatch, scanner work
            # cannot restart the overall deadline; only shorten ceilings.
            deadline=min((plan.started_wall_ms+90000)/1000,plan.approval.expires_at_ms/1000)
            db.execute("UPDATE executions SET operation_deadline=min(operation_deadline,?) WHERE id=?",
                       (deadline,execution_id))
            if cle_budget.installed(db):
                db.execute("UPDATE cle_charge SET deadline=min(deadline,?) WHERE id=?",(deadline,execution_id))
            return execution_id

    def _scanner_recheck_fixture(self,plan,lease,request,monotonic_ns):
        if self._connection is None:raise SecurityDenied("scanner_fixture_denied")
        with self._tx() as db:
            expected=self._scanner_joined(db,plan,write=False)
            self._policy(db);self._scanner_time(plan,monotonic_ns)
            if type(request) is not ExecutionRequest or request!=expected:
                raise SecurityDenied("scanner_request_denied")
            self._scanner_row(db,plan,lease)
            return self._check_running_checked(db,lease.execution_id,expected.mission_id,expected.binding)

    def _scanner_terminal_fixture(self,plan,lease,cleanup,monotonic_ns,*,stopped):
        if self._connection is None:raise SecurityDenied("scanner_fixture_denied")
        with self._tx() as db:
            request=self._scanner_joined(db,plan,write=True)
            policy=self._policy(db,allow_stopped=True)
            row,grant=self._scanner_row(db,plan,lease,allow_revoked=True)
            if row["state"] not in ACTIVE:raise SecurityDenied("invalid_execution_state")
            # A missing or malformed observation is uncertain. A known
            # mismatched identity cannot finalize another execution.
            known=type(cleanup) is _ScannerCleanup
            if known and (cleanup.approval_sha256!=_scanner_approval_pin(plan.approval)
                or cleanup.manifest_sha256!=plan.approval.manifest_sha256
                or cleanup.egress_evidence_sha256!=plan.approval.egress_evidence_sha256
                or cleanup.host_session_id!=plan.approval.host_session_id
                or cleanup.execution_id!=lease.execution_id or cleanup.binding_sha256!=request.binding):
                raise SecurityDenied("scanner_cleanup_binding")
            idle=(known and _scanner_hex(cleanup.cleanup_evidence_sha256,64)
                and cleanup.root_exit is True and type(cleanup.active_count) is int and cleanup.active_count==0
                and all(x is True for x in (cleanup.active_observed_before_close,cleanup.stdout_eof,
                                           cleanup.stderr_eof,cleanup.job_close)))
            positive=False
            if idle and all(x is True for x in (cleanup.input_readback,cleanup.manifest_readback,cleanup.host_readback)):
                from tools import gitleaks_effective_rules as parser
                report=cleanup.report
                expected=tuple(parser.FindingEvidence(
                    parser.digest(list(parser._identity_key(f)))[:32],f.rule_id)
                    for f in plan.manifest.fixture.findings)
                positive=(type(report) is parser.ReportEvidence and report.status=="SYNTHETIC_MATCH"
                    and report.reason=="SYNTHETIC_MATCH" and report.parser_match is True
                    and report.operational_authority is False and report.real_execution_verified is False
                    and type(report.finding_count) is int and report.finding_count==len(expected)
                    and report.rule_inventory_sha256==parser.RULE_ID_SHA256 and report.findings==expected
                    and type(cleanup.exit_code) is int and cleanup.exit_code==(42 if expected else 0))
            try:
                now=self._scanner_time(plan,monotonic_ns)
                timely=row["operation_deadline"] is not None and now<row["operation_deadline"]
            except SecurityDenied:timely=False
            success=(positive and timely and stopped is False and not policy["stopped"]
                     and not grant["revoked"] and row["state"]=="started")
            outcome=ExecutionOutcome("succeeded" if success else "uncertain",idle,not success)
            state=self._finalize_checked(db,lease.execution_id,outcome)
            db.execute("UPDATE grants SET revoked=1 WHERE mission=?",(request.mission_id,))
            if idle:
                self._scanner_slot(db,request.mission_id)
                db.execute("DELETE FROM execution_activity WHERE owner=? AND kind='operator'",(request.mission_id,))
            return state,idle

    def _scanner_uncertain_before_commit(self,plan,lease):
        if self._connection is None:raise SecurityDenied("scanner_fixture_denied")
        with self._tx() as db:
            self._scanner_joined(db,plan,write=True)
            row,grant=self._scanner_row(db,plan,lease,allow_revoked=True,require_slot=False)
            if row["state"]!="succeeded" or grant["revoked"]!=1 or row["cleanup"]!=1:
                raise SecurityDenied("scanner_readback_unconfirmed")
            db.execute("UPDATE executions SET state='uncertain' WHERE id=?",(lease.execution_id,))

    def _scanner_readback_fixture(self,plan,lease,state,cleanup=None):
        if self._connection is None:raise SecurityDenied("scanner_fixture_denied")
        with self._tx() as db:
            self._scanner_joined(db,plan,write=False)
            self._policy(db,allow_stopped=True)
            terminal=state in ("succeeded","uncertain")
            row,grant=self._scanner_row(db,plan,lease,allow_revoked=terminal,require_slot=not terminal or not cleanup)
            if (row["state"]!=state or (terminal and (grant["revoked"]!=1 or row["cleanup"]!=int(cleanup)))
                    or (not terminal and grant["revoked"]!=0)):
                raise SecurityDenied("scanner_readback_unconfirmed")
            if terminal:
                if row["observed_calls"]!=0 or row["observed_tokens"]!=0:raise SecurityDenied("scanner_readback_unconfirmed")
            else:
                deadline=min((plan.started_wall_ms+90000)/1000,plan.approval.expires_at_ms/1000)
                if (row["cleanup"] is not None or row["observed_calls"] is not None or row["observed_tokens"] is not None
                    or row["operation_deadline"]!=(None if state=="reserved" else deadline)):
                    raise SecurityDenied("scanner_readback_unconfirmed")
            if terminal and cleanup and db.execute("SELECT 1 FROM execution_activity WHERE owner=?",(lease.mission_id,)).fetchone():
                raise SecurityDenied("scanner_readback_unconfirmed")
            return True

    def _result_host_transaction(self, db):
        from security_state import HostConnection, RELATED
        if (self._connection is not db or not isinstance(db, HostConnection)
                or db.host_path.name in RELATED or not db._checked or db._before is None):
            raise SecurityDenied("result_anchor_required")

    def bind_autonomous_action(self, execution_id, mission_id, action_id, action, binding, checkpoint):
        """Trusted admission only; reserve the exact action identity before effects."""
        if not all(_result_hex(v,32) for v in (execution_id,mission_id,action_id)) or not _result_hex(binding,64):
            raise SecurityDenied("result_identity_denied")
        with self._tx(_software_op='bind_autonomous_action') as db:
            from security_state import _software_db_pin,_software_runtime_scope
            if _software_db_pin(db) is not None:
                run=_software_runtime_scope(db,'bind_autonomous_action')
                if mission_id!=run.mid or action_id!=run.action or action!='software_publish_v1':raise SecurityDenied('software_scope_denied')
            from security_state import _research_db_pin,_research_runtime_scope
            if _research_db_pin(db) is not None:
                run=_research_runtime_scope(db,'bind_autonomous_action')
                if execution_id!=run.eid or mission_id!=run.mid or action_id!=run.action or action!='research_publish_v1':raise SecurityDenied('research_scope_denied')
            from security_state import _pump_db_pin,_pump_runtime_scope
            if _pump_db_pin(db) is not None:
                run=_pump_runtime_scope(db,'bind_autonomous_action')
                if execution_id!=run.eid or mission_id!=run.mid or action_id!=run.action or action!='pump_publish_v1':raise SecurityDenied('pump_scope_denied')
            if _continuation_enabled(db):_continuation_private_required(db)
            self._result_host_transaction(db)
            self._policy(db)
            if self.activity()!=(mission_id,"autonomous"):
                raise SecurityDenied("result_identity_denied")
            if "result_binding" not in {r[1] for r in db.execute("PRAGMA table_info(executions)")}:
                db.execute("ALTER TABLE executions ADD COLUMN result_binding TEXT")
            row=db.execute("SELECT * FROM executions WHERE id=?",(execution_id,)).fetchone()
            if (row is None or row["mission"]!=mission_id or row["action"]!=action
                    or row["binding"]!=binding or row["state"]!="started" or row["result_binding"] is not None):
                raise SecurityDenied("result_identity_denied")
            # No action id may be reused, even by a later execution.
            for old, in db.execute("SELECT result_binding FROM executions WHERE mission=? AND result_binding IS NOT NULL",(mission_id,)):
                if json.loads(old).get("action_id")==action_id:
                    raise SecurityDenied("result_action_replay")
            pending={"mission_id":mission_id,"execution_id":execution_id,"action_id":action_id,
                     "kind":action,"binding":binding,"checkpoint_sha256":result_record_digest(checkpoint),"terminal_state":"started"}
            db.execute("UPDATE executions SET result_binding=? WHERE id=?",(_json(pending),execution_id))

    def seal_autonomous_result(self, mission_id, execution_id, action_id, kind, state, role, record, entries, folder_identity, checkpoint):
        """Only in the existing anchored finalization/checkpoint transaction."""
        with self._tx(_software_op='seal_autonomous_result') as db:
            from security_state import _software_db_pin,_software_runtime_scope
            if _software_db_pin(db) is not None:
                run=_software_runtime_scope(db,'seal_autonomous_result')
                if (mission_id!=run.mid or action_id!=run.action or kind!='software_publish_v1' or state!='succeeded' or role!='evidence' or run.report_pin is None or entries!=run.report_pin[2]):raise SecurityDenied('software_scope_denied')
            from security_state import _research_db_pin,_research_runtime_scope
            if _research_db_pin(db) is not None:
                run=_research_runtime_scope(db,'seal_autonomous_result')
                if (execution_id!=run.eid or mission_id!=run.mid or action_id!=run.action or kind!='research_publish_v1' or state!='succeeded' or role!='evidence' or run.report_pin is None or entries!=run.report_pin[2]):raise SecurityDenied('research_scope_denied')
            from security_state import _pump_db_pin,_pump_runtime_scope
            if _pump_db_pin(db) is not None:
                run=_pump_runtime_scope(db,'seal_autonomous_result')
                if (execution_id!=run.eid or mission_id!=run.mid or action_id!=run.action or kind!='pump_publish_v1' or state!='succeeded' or role!='evidence' or run.report_pin is None or entries!=run.report_pin[2]):raise SecurityDenied('pump_scope_denied')
            if _continuation_enabled(db):_continuation_private_required(db)
            self._result_host_transaction(db)
            self._policy(db,allow_stopped=True)
            row=db.execute("SELECT * FROM executions WHERE id=?",(execution_id,)).fetchone()
            pending={"mission_id":mission_id,"execution_id":execution_id,"action_id":action_id,
                     "kind":kind,"binding":row["binding"] if row else None,"checkpoint_sha256":result_record_digest(checkpoint),"terminal_state":"started"}
            if (row is None or row["mission"]!=mission_id or row["action"]!=kind or row["state"]!=state
                    or row["result_binding"]!=_json(pending)):
                raise SecurityDenied("result_identity_denied")
            receipt={**pending,"terminal_state":state,"role":role,
                     "record_sha256":result_record_digest(record),"files":entries,
                     "folder_dev":folder_identity[0],"folder_ino":folder_identity[1]}
            _validate_result_receipt(receipt)
            if (record.get("id")!=action_id or record.get("execution_id")!=execution_id
                    or record.get("files")!=[{"path":r["path"],"bytes":r["size"],"sha256":r["sha256"]} for r in entries]):
                raise SecurityDenied("result_record_mismatch")
            db.execute("UPDATE executions SET result_binding=? WHERE id=?",(_json(receipt),execution_id))

    def result_receipt(self, mission_id, execution_id, action_id, role):
        """Read only a canonical, terminal receipt from the original anchored ledger."""
        with self._tx(_software_op='result_receipt') as db:
            historical=None
            from security_state import _software_db_pin,_software_runtime_scope
            if _software_db_pin(db) is not None:
                run=_software_runtime_scope(db,'result_receipt')
                if mission_id!=run.mid or action_id!=run.action or role!='evidence':raise SecurityDenied('software_scope_denied')
                from project_mission_execution import _HistoricalSoftware
                if type(run) is _HistoricalSoftware:
                    historical=run.permit
                    if execution_id!=historical.execution_id:raise SecurityDenied('software_scope_denied')
            from security_state import _research_db_pin,_research_runtime_scope
            if _research_db_pin(db) is not None:
                run=_research_runtime_scope(db,'result_receipt')
                if execution_id!=run.eid or mission_id!=run.mid or action_id!=run.action or role!='evidence':raise SecurityDenied('research_scope_denied')
                from project_mission_execution import _HistoricalResearch
                if type(run) is _HistoricalResearch:historical=run.permit
            from security_state import _pump_db_pin,_pump_runtime_scope
            if _pump_db_pin(db) is not None:
                run=_pump_runtime_scope(db,'result_receipt')
                if execution_id!=run.eid or mission_id!=run.mid or action_id!=run.action or role!='evidence':raise SecurityDenied('pump_scope_denied')
                from project_mission_execution import _HistoricalPump
                if type(run) is _HistoricalPump:historical=run.permit
            if self._connection is not None:
                self._result_host_transaction(db)
            elif not self.anchored:
                raise SecurityDenied("result_anchor_required")
            self._policy(db,allow_stopped=True)
            if "result_binding" not in {r[1] for r in db.execute("PRAGMA table_info(executions)")}:
                raise SecurityDenied("result_unconfirmed")
            row=db.execute("SELECT * FROM executions WHERE id=?",(execution_id,)).fetchone()
            if row is None or not row["result_binding"]:
                raise SecurityDenied("result_unconfirmed")
            try:
                receipt=json.loads(row["result_binding"])
                _validate_result_receipt(receipt)
                if historical is not None and (receipt['record_sha256']!=historical.record_sha256 or receipt['terminal_state']!='succeeded'):
                    raise ValueError('pump historical receipt mismatch' if _pump_db_pin(db) is not None else 'software historical receipt mismatch' if _software_db_pin(db) is not None else 'research historical receipt mismatch')
                if (row["result_binding"]!=_json(receipt) or row["mission"]!=mission_id
                        or receipt["mission_id"]!=mission_id or receipt["execution_id"]!=execution_id
                        or receipt["action_id"]!=action_id or receipt["role"]!=role
                        or receipt["terminal_state"]!=row["state"] or receipt["kind"]!=row["action"]
                        or receipt["binding"]!=row["binding"]
                        or row["state"]=="succeeded" and row["cleanup"]!=1):
                    raise ValueError()
                return receipt
            except (ValueError,TypeError,KeyError,RecursionError):
                raise SecurityDenied("result_unconfirmed") from None

    def _classic_revision_receipt(self,db,mission_id,task,source_binding,route):
        from security_state import revision_for,revision_digest
        edge=revision_for(db,mission_id)
        if edge and edge['predecessor']==mission_id:
            if 'revision' in source_binding:raise SecurityDenied('classic_revision_receipt')
            return
        if edge is None:
            if 'revision' in source_binding:raise SecurityDenied('classic_revision_receipt')
            return
        i=int(task.get('kind')=='review');p=edge['proposal']
        if (p['plan']['tasks'][i]!=dict(id=task['id'],kind=task['kind'],attempt=task['classic_attempt'],digest=classic_task_digest(task))
                or route!=p['routes'][i] or source_binding.get('revision')!=dict(revision_id=edge['revision_id'],edge_sha256=revision_digest(edge),role=task['kind'])):
            raise SecurityDenied('classic_revision_receipt')

    def bind_classic_leaf(self,execution_id,mission_id,task,request,source_binding):
        validate_classic_sources(source_binding)
        if [r["task_id"] for r in source_binding["sources"]]!=task.get("deps"):
            raise SecurityDenied("classic_source_binding")
        prefix=classic_prefix(task["id"],task["classic_attempt"],execution_id)
        if not _result_hex(mission_id,12) or type(request) is not ExecutionRequest:
            raise SecurityDenied("classic_result_identity")
        with self._tx() as db:
            _continuation_generic_deny(db)
            self._result_host_transaction(db)
            self._policy(db)
            self._classic_revision_receipt(db,mission_id,task,source_binding,request.destination)
            if self.activity()!=(mission_id,"classic"):
                raise SecurityDenied("classic_result_identity")
            if "result_binding" not in {r[1] for r in db.execute("PRAGMA table_info(executions)")}:
                db.execute("ALTER TABLE executions ADD COLUMN result_binding TEXT")
            row=db.execute("SELECT * FROM executions WHERE id=?",(execution_id,)).fetchone()
            if (row is None or row["mission"]!=mission_id or row["state"]!="started"
                    or row["binding"]!=request.binding or row["action"]!=request.action
                    or row["destination"]!=request.destination or row["result_binding"] is not None):
                raise SecurityDenied("classic_result_identity")
            # Never admit a new leaf after an unresolved effect for this task.
            previous=[]
            for old_id,status,raw in db.execute("SELECT id,state,result_binding FROM executions WHERE mission=? AND result_binding IS NOT NULL",(mission_id,)):
                prior=json.loads(raw)
                if prior.get("version") in ("classic_v1","classic_v2") and prior.get("task_id")==task["id"]:
                    previous.append((old_id,status,prior))
            selected_attempts={prior["attempt"] for _,status,prior in previous if status=="succeeded" and prior.get("selected") is True}
            if (task["classic_attempt"] in selected_attempts or any(prior["attempt"]==task["classic_attempt"] and prior.get("superseded") for _,_,prior in previous) or any(
                    status in ("started","cancel_requested","uncertain") or
                    status=="succeeded" and prior["attempt"]!=task["classic_attempt"] and prior["attempt"] not in selected_attempts
                    for _,status,prior in previous)):
                raise SecurityDenied("classic_result_reconciliation_required")
            for old_id,status,prior in previous:
                if prior["attempt"]!=task["classic_attempt"] and not prior.get("superseded"):
                    prior["superseded"]=True
                    db.execute("UPDATE executions SET result_binding=? WHERE id=?",(_json(prior),old_id))
            pending={"version":"classic_v2" if "revision" in source_binding else "classic_v1","mission_id":mission_id,"task_id":task["id"],
                     "attempt":task["classic_attempt"],"execution_id":execution_id,"kind":request.action,
                     "route":request.destination,"binding":request.binding,"task_sha256":classic_task_digest(task),
                     "terminal_state":"started","superseded":False,"source_binding":source_binding}
            db.execute("UPDATE executions SET result_binding=? WHERE id=?",(_json(pending),execution_id))
            return pending

    def seal_classic_leaf(self,pending,state,entries,folder_identity,text_sha256):
        with self._tx() as db:
            _continuation_generic_deny(db)
            self._result_host_transaction(db)
            self._policy(db,allow_stopped=True)
            ident=pending["execution_id"]
            row=db.execute("SELECT * FROM executions WHERE id=?",(ident,)).fetchone()
            if (row is None or row["result_binding"]!=_json(pending) or row["state"]!=state
                    or row["mission"]!=pending["mission_id"] or row["action"]!=pending["kind"]
                    or row["binding"]!=pending["binding"] or row["destination"]!=pending["route"]
                    or state=="succeeded" and row["cleanup"]!=1):
                raise SecurityDenied("classic_result_unconfirmed")
            receipt={**pending,"terminal_state":state,"role":"output" if state=="succeeded" else "diagnostic",
                     "files":entries,"folder_dev":folder_identity[0],"folder_ino":folder_identity[1],
                     "text_sha256":text_sha256,"selected":False}
            _validate_classic_receipt(receipt)
            db.execute("UPDATE executions SET result_binding=? WHERE id=?",(_json(receipt),ident))

    def classic_result_receipt(self,mission_id,task,execution_id,*,selected=True,diagnostic=False):
        with self._tx() as db:
            if self._connection is not None:self._result_host_transaction(db)
            elif not self.anchored:raise SecurityDenied("result_anchor_required")
            self._policy(db,allow_stopped=True)
            if "result_binding" not in {r[1] for r in db.execute("PRAGMA table_info(executions)")}:
                raise SecurityDenied("classic_result_unconfirmed")
            row=db.execute("SELECT * FROM executions WHERE id=?",(execution_id,)).fetchone()
            if row is None or not row["result_binding"]:raise SecurityDenied("classic_result_unconfirmed")
            try:
                receipt=json.loads(row["result_binding"])
                _validate_classic_receipt(receipt)
                self._classic_revision_receipt(db,mission_id,task,receipt["source_binding"],receipt["route"])
                if (row["result_binding"]!=_json(receipt) or row["mission"]!=mission_id
                        or receipt["mission_id"]!=mission_id or receipt["execution_id"]!=execution_id
                        or receipt["task_id"]!=task["id"] or receipt["attempt"]!=task["classic_attempt"]
                        or receipt["task_sha256"]!=classic_task_digest(task)
                        or [r["task_id"] for r in receipt["source_binding"]["sources"]]!=task.get("deps")
                        or receipt["terminal_state"]!=row["state"] or receipt["kind"]!=row["action"]
                        or receipt["route"]!=row["destination"] or receipt["binding"]!=row["binding"]
                        or receipt["role"]!=("diagnostic" if diagnostic else "output")
                        or not diagnostic and (row["cleanup"]!=1 or receipt["superseded"] or receipt["selected"] is not selected)):
                    raise ValueError()
                return receipt
            except (ValueError,TypeError,KeyError,RecursionError):
                raise SecurityDenied("classic_result_unconfirmed") from None

    def check_latest_classic_review(self,mission_id,task_id,execution_id):
        # Row order is not an anchored chronology. Ambiguous attempts,
        # including unselected or diagnostic receipts, veto fallback.
        with self._tx() as db:
            self._result_host_transaction(db)
            rows=db.execute("""SELECT result_binding FROM executions WHERE mission=?
                AND id<>?
                AND action IN ('delegate','local_model','review')""",
                (mission_id,execution_id))
            for row in rows:
                if not row[0] or json.loads(row[0]).get('task_id')==task_id:
                    raise SecurityDenied("classic_review_not_current")

    def select_classic_leaf(self,mission_id,task,execution_id):
        """One selected producer per attempt; called only with the task checkpoint write."""
        with self._tx() as db:
            _continuation_generic_deny(db)
            self._result_host_transaction(db)
            self._policy(db)
            if self.activity()!=(mission_id,"classic"):raise SecurityDenied("classic_result_identity")
            receipt=self.classic_result_receipt(mission_id,task,execution_id,selected=False)
            for raw, in db.execute("SELECT result_binding FROM executions WHERE mission=? AND result_binding IS NOT NULL",(mission_id,)):
                prev=json.loads(raw)
                if (prev.get("version") in ("classic_v1","classic_v2") and prev.get("task_id")==task["id"]
                        and prev.get("attempt")==task["classic_attempt"] and prev.get("selected") is True):
                    raise SecurityDenied("classic_result_already_selected")
            receipt["selected"]=True
            _validate_classic_receipt(receipt)
            db.execute("UPDATE executions SET result_binding=? WHERE id=?",(_json(receipt),execution_id))
            return receipt

    def state(self, execution_id):
        with self._tx() as db:
            self._policy(db, allow_stopped=True)
            row = db.execute("SELECT state FROM executions WHERE id=?", (execution_id,)).fetchone()
            if row is None:
                raise SecurityDenied("unknown_execution")
            return row[0]
