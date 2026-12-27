"""NZ418: protected native read-only checkpoint/ledger projection, fixture only.

Uses exact existing security_state.read_transaction/HostConnection and
SecurityControl.in_transaction, never session_paths/workspace_data, a writable
connection, admission, reserve, dispatch, recovery or a new ledger. The owner
is trusted fixture provisioning code, not a model/caller path selector.
Only an independently pinned disposable POSIX single-mission host is admitted;
Windows ownership and live profile selection are NOT qualified.

The existing schema-1 anchor covers authority tables, NOT agent_missions or
agent_events. Require separately pinned exact checkpoint bytes, journal
inventory, source/fixture/DB/lock identities and anchor bytes. Hash bounded
opaque synthetic checkpoint/event bytes in a connection-local pure SQL
function; only allowlisted metadata comes back to the reader. No goal, raw
prompt, context, evidence text, artifact path, account secret or other
mission data is returned. Receipt verification here is anchored metadata
only, NOT artifact content/disk identity verification.

Native gaps are deliberate HOLD: a finalized director loses its inflight
security_execution link, terminal journal has step/start-event but no durable
director execution ID/action ID or full request payload digest; historical
delegate result_binding has action ID/checkpoint/record digest but not
specialist work ID/ordinal/partial decision, original full action payload
digest or actual artifact verification. Never assign them from order,
fingerprint aliases, synthetic route inputs or guessed grouping. Return the
native observed liabilities with nullable facts, but do not construct
NZ413.Execution for incomplete rows. Only the exact empty-history running
checkpoint supports a full NZ413.Snapshot today, with *separately supplied*
trusted synthetic project/account/route/context/next-work observation. The
unchanged NZ413 evaluate owns any residual calculation; no duplicate budget
algorithm here. Advisory only; no authority or live admission.
"""
from abc import ABC, abstractmethod
from dataclasses import dataclass, replace, asdict
import hashlib
import json
import math
import os
from pathlib import Path
import sqlite3
import stat

import adaptive_resource_budget as budget
import profile_guard
import security_control
import security_state as host
import stop_signal

MAX_DB=16*1024*1024
MAX_CHECKPOINT=1024*1024
MAX_EVENT=256*1024
MAX_EVENT_TOTAL=4*1024*1024
MAX_EVENTS=512
MAX_RECEIPT=256*1024
REASONS=frozenset(("FIXTURE_IDENTITY","SCHEMA","SCOPE","STOP","ANCHOR",
    "CHECKPOINT","JOURNAL","GRANT","LEDGER","DUPLICATE","RECEIPT_MISMATCH",
    "UNRECONCILED","INFLIGHT","UNCERTAIN","REVOKED_UNCONFIRMED","NATIVE_IDENTITY_GAP",
    "PROJECT_ACCOUNT_UNVERIFIED","READBACK","STALE","ADVISORY","INVALID"))
CHECKPOINT_KEYS={
    "schema","id","title","goal","mode","director","local_model","routes",
    "cloud_confirmed","public_network","lab","require_review","engineering_models",
    "limits","used","status","created","updated","deadline","pause_requested",
    "inflight","invalid","attempts","evidence","reviews","observations",
    "uncertain","diagnostics","report","reason","security_granted"}
STATES=("ready","running","paused","interrupted","completed","completed_unreviewed",
        "inconclusive","budget_exhausted")
EVENT_KINDS=("created","started","decision_started","decision_accepted",
    "decision_rejected","decision_cancelled","action_started","action_rejected",
    "action_finished","action_failed","uncertain","interrupted","paused",
    "pause_requested","budget_exhausted","completed","completed_unreviewed",
    "inconclusive","experience_revised")


class _Denied(ValueError):
    def __init__(self,reason):
        self.reason=reason if type(reason) is str and reason in REASONS else "INVALID"
        super().__init__(self.reason)


def require(ok,reason):
    if not ok:raise _Denied(reason)


def integer(x,lo,hi):return type(x) is int and lo<=x<=hi


def number(x):
    return type(x) in (float,int) and math.isfinite(x) and 0<x<=2**53


def hx(x,n):return budget.ident(x) if n==32 else budget.pin(x)


def canonical(obj):
    return json.dumps(obj,ensure_ascii=True,sort_keys=True,allow_nan=False,
                      separators=(",",":")).encode("ascii")


def digest(obj):return hashlib.sha256(canonical(obj)).hexdigest()


def _sha(raw):
    # Local-only opaque digest UDF, never decodes goal/prompt/event contents.
    return hashlib.sha256(raw).hexdigest() if type(raw) is bytes and len(raw)<=MAX_CHECKPOINT else None


def _pairs(pairs):
    out={}
    for k,v in pairs:
        if k in out:raise ValueError("duplicate")
        out[k]=v
    return out


def _record_hash(raw):
    # Trusted fixture record bytes are used solely to recompute the existing
    # native receipt digest; no record text, file path or context is returned.
    try:
        if type(raw) is not str or len(raw)>MAX_RECEIPT:return None
        obj=json.loads(raw,object_pairs_hook=_pairs)
        if type(obj) is not dict:return None
        return security_control.result_record_digest(obj)
    except Exception:return None


@dataclass(frozen=True,slots=True)
class FixtureIdentity:
    scope:str
    generation:str
    mission_id:str
    source_id:str
    profile:str
    workspace:str
    database:str
    profile_id:tuple[int,int,int]
    workspace_id:tuple[int,int,int]
    database_id:tuple[int,int,int]
    locks:tuple[tuple[str,int,int,int,int],...]
    owner_pid:int


@dataclass(frozen=True,slots=True)
class FixturePermit:
    identity:FixtureIdentity
    anchor_sha256:str
    ledger_sha256:str
    checkpoint_sha256:str
    journal_sha256:str
    as_of:int
    now:int


class FixtureOwner(ABC):
    """Trusted independent fixture provisioning/observation port.

    Only actual POSIX held handles and identity are checked below; the
    separately approved fixture owner must observe completeness, held locks,
    synthetic scope and independent exact checkpoint/journal references.
    No default implementation, executable selection or live session path.
    """
    @abstractmethod
    def observe(self)->FixtureIdentity: ...


@dataclass(frozen=True,slots=True)
class SyntheticObservations:
    scope:str
    fixture_generation:str
    checkpoint_sha256:str
    journal_sha256:str
    ledger_sha256:str
    as_of:int
    project_id:str
    project_binding_sha256:str
    project_complete:bool|None
    project_limit:budget.ProjectLimit
    accounts:tuple[budget.Account,...]
    routes:tuple[budget.Route,...]
    excluded_families:tuple[str,...]
    work_id:str
    learning_off:bool
    pro_enabled:bool
    decision2:bool
    approved_next:budget.Proposal


@dataclass(frozen=True,slots=True)
class Event:
    seq:int
    kind:str
    created:float
    payload_sha256:str


@dataclass(frozen=True,slots=True)
class Inflight:
    phase:str
    step:int
    started_event_seq:int
    action_id:str|None
    action_kind:str|None
    route:str|None
    fingerprint:str|None   # native action fingerprint, not SecurityControl fingerprint
    security_execution:str|None
    security_seconds:int|None
    action_payload_sha256:str|None
    action_checkpoint_sha256:str|None


@dataclass(frozen=True,slots=True)
class ReceiptMetadata:
    action_id:str
    checkpoint_sha256:str
    record_sha256:str|None
    receipt_sha256:str
    terminal_state:str
    anchored_metadata_match:bool
    artifact_content_verified:bool=False


@dataclass(frozen=True,slots=True)
class NativeExecution:
    execution_id:str
    mission_id:str
    role:str
    destination:str
    fingerprint:str
    binding_sha256:str
    state:str
    reserved_calls:int
    reserved_tokens:int
    reserved_seconds:int
    expiry:float
    operation_deadline:float|None
    cleanup:int|None
    observed_calls:int|None
    observed_tokens:int|None
    transport_started:bool
    effect_bound:bool
    quota_receipt_present:bool
    revoked_no_start:bool
    action_id:str|None
    step:int|None
    payload_sha256:str|None
    receipt:ReceiptMetadata|None
    # These are not persisted in the native execution schema.
    work_id:None=None
    ordinal:None=None
    partial:None=None


@dataclass(frozen=True,slots=True)
class NativeSnapshot:
    fixture_generation:str
    mission_id:str
    source_id:str
    checkpoint_sha256:str
    journal_sha256:str
    ledger_sha256:str
    anchor_sha256:str
    as_of:int
    now:int
    status:str
    original_deadline:float
    director_route:str
    approved_routes:tuple[str,...]
    limits:budget.MissionLimits
    used:budget.Counters
    grant:budget.Grant
    activity:tuple[str,str]|None
    stopped:bool
    pause_requested:bool
    inflight:Inflight|None
    attempts:int
    evidence_count:int
    review_count:int
    diagnostic_count:int
    uncertain_count:int
    observations_count:int
    events:tuple[Event,...]
    executions:tuple[NativeExecution,...]
    # Complete native fixture inventory, not live project/account identity.
    scope:str="SINGLE_SYNTHETIC_FIXTURE"
    native_inventory_complete:bool=True


@dataclass(frozen=True,slots=True)
class Projection:
    status:str
    reason:str
    native:NativeSnapshot|None
    snapshot:budget.Snapshot|None
    decision:budget.Decision|None
    operational_authority:bool=False


def _file_id(path,*,directory=False):
    st=path.lstat()
    require((stat.S_ISDIR(st.st_mode) if directory else stat.S_ISREG(st.st_mode)
             and st.st_nlink==1) and not path.is_symlink() and path.resolve(strict=True)==path
             and st.st_uid==os.getuid() and stat.S_IMODE(st.st_mode)&0o077==0,"FIXTURE_IDENTITY")
    return st.st_dev,st.st_ino,st.st_uid


def _owner(owner,identity):
    require(os.name=="posix" and isinstance(owner,FixtureOwner) and type(identity) is FixtureIdentity
        and identity.scope=="ISOLATED_SYNTHETIC" and hx(identity.generation,32)
        and hx(identity.mission_id,32) and hx(identity.source_id,32)
        and identity.owner_pid==os.getpid()==profile_guard._PID,"FIXTURE_IDENTITY")
    try:fresh=owner.observe()
    except Exception:raise _Denied("FIXTURE_IDENTITY") from None
    require(type(fresh) is FixtureIdentity and fresh==identity,"FIXTURE_IDENTITY")
    profile,workspace,path=map(Path,(identity.profile,identity.workspace,identity.database))
    # No arbitrary caller path or active profile; only a new trusted fixture
    # layout. Root identity/ownership still comes from the independent owner.
    root=profile.parent
    require(root.name.startswith("nz418-") and profile.name=="profile"
        and workspace==profile/"workspace" and path==workspace/"studio.sqlite",
        "FIXTURE_IDENTITY")
    _file_id(root,directory=True)
    require(_file_id(profile,directory=True)==identity.profile_id
        and _file_id(workspace,directory=True)==identity.workspace_id
        and _file_id(path)==identity.database_id and path.stat().st_size<=MAX_DB,"FIXTURE_IDENTITY")
    with profile_guard._LOCK:
        require(type(identity.locks) is tuple and len(identity.locks)==2,"FIXTURE_IDENTITY")
        for p,lock in zip((profile,workspace),identity.locks):
            require(type(lock) is tuple and len(lock)==5 and lock[0]==str(p)
                and type(lock[1]) is int and profile_guard._HANDLES.get(str(p))==lock[1],"FIXTURE_IDENTITY")
            st=os.fstat(lock[1]);actual=(st.st_dev,st.st_ino,st.st_uid)
            require(actual==lock[2:]==_file_id(p/".nazera-process.lock"),"FIXTURE_IDENTITY")
    return path


def _anchor(path,permit):
    marker=host.anchor_path(path)
    _file_id(marker)
    require(marker.stat().st_size<=1024,"ANCHOR")
    with marker.open("rb") as stream:raw=stream.read(1025)
    require(len(raw)<=1024 and _sha(raw)==permit.anchor_sha256,"ANCHOR")
    try:obj=json.loads(raw.decode("ascii"),object_pairs_hook=_pairs)
    except (ValueError,TypeError,UnicodeError):raise _Denied("ANCHOR") from None
    require(type(obj) is dict and type(obj.get("schema")) is int
        and obj=={"schema":1,"sha256":permit.ledger_sha256},"ANCHOR")


def _catalog(db):
    catalog={
        ("table","missions","missions","CREATE TABLE missions (id TEXT PRIMARY KEY, payload TEXT NOT NULL)"),
        ("table","agent_missions","agent_missions","CREATE TABLE agent_missions (id TEXT PRIMARY KEY, payload TEXT NOT NULL)"),
        ("table","agent_events","agent_events","CREATE TABLE agent_events (seq INTEGER PRIMARY KEY AUTOINCREMENT, mission TEXT NOT NULL REFERENCES agent_missions(id), created REAL NOT NULL, kind TEXT NOT NULL, payload TEXT NOT NULL)"),
        ("index","agent_events_mission","agent_events","CREATE INDEX agent_events_mission ON agent_events(mission,seq)"),
        ("table","agent_journal_meta","agent_journal_meta","CREATE TABLE agent_journal_meta (singleton INTEGER PRIMARY KEY CHECK(singleton=1), source_id TEXT NOT NULL, schema_version TEXT NOT NULL)"),
        ("table","sqlite_sequence","sqlite_sequence","CREATE TABLE sqlite_sequence(name,seq)")}
    for name in ("missions","agent_missions","grants","executions"):
        catalog.add(("index","sqlite_autoindex_"+name+"_1",name,None))
    for stmt in security_control._SCHEMA.split(";"):
        sql=stmt.strip()
        if sql:
            _,kind,name,*_=sql.split()
            catalog.add((kind.lower(),name,name if kind=="TABLE" else "executions",sql))
    rows=db.execute("SELECT type,name,tbl_name,CASE WHEN sql IS NULL OR length(CAST(sql AS BLOB))<=8192 THEN sql ELSE '__oversize__' END FROM sqlite_schema LIMIT ?",(len(catalog)+1,)).fetchall()
    got=frozenset(rows)
    require(len(rows)==len(got),"SCHEMA")
    if got==catalog:return False
    execution=next(row for row in catalog if row[:3]==("table","executions","executions"))
    altered=execution[:3]+(execution[3][:-1]+", result_binding TEXT)",)
    require(got==(catalog-{execution}|{altered}),"SCHEMA")
    return True


def _json_fields(db,mid,path,expected):
    rows=db.execute("SELECT key,type FROM json_each((SELECT payload FROM agent_missions WHERE id=?),?) LIMIT ?",
                    (mid,path,len(expected)+1)).fetchall()
    require(len(rows)==len(expected) and {r[0] for r in rows}==set(expected),"CHECKPOINT")
    return dict(rows)


def _values(db,mid,path,expected):
    types=_json_fields(db,mid,path,expected)
    require(all(t=="integer" for t in types.values()),"CHECKPOINT")
    rows=db.execute("SELECT key,value FROM json_each((SELECT payload FROM agent_missions WHERE id=?),?)",
                    (mid,path)).fetchall()
    vals=dict(rows)
    require(all(type(v) is int for v in vals.values()),"CHECKPOINT")
    return vals


def _flag(value,kind):
    require(kind in ("true","false") and type(value) is int and value==int(kind=="true"),"CHECKPOINT")
    return bool(value)


def _checkpoint(db,permit):
    mid=permit.identity.mission_id
    row=db.execute("""SELECT typeof(payload),length(CAST(payload AS BLOB)),
        CASE WHEN typeof(payload)='text' AND length(CAST(payload AS BLOB))<=?
             THEN nz418_sha(CAST(payload AS BLOB)) END,json_valid(payload)
        FROM agent_missions WHERE id=?""",(MAX_CHECKPOINT,mid)).fetchone()
    require(row is not None and row[0]=="text" and integer(row[1],1,MAX_CHECKPOINT)
        and row[2]==permit.checkpoint_sha256 and row[3]==1,"CHECKPOINT")
    types=_json_fields(db,mid,"$",CHECKPOINT_KEYS)
    wanted=("schema","id","mode","status","deadline","director","cloud_confirmed","public_network",
            "lab","require_review","security_granted","pause_requested","invalid")
    sql="SELECT "+",".join("json_extract(payload,'$."+k+"')" for k in wanted)+" FROM agent_missions WHERE id=?"
    data=dict(zip(wanted,db.execute(sql,(mid,)).fetchone()))
    require(data["schema"]==1 and types["schema"]=="integer" and data["id"]==mid
        and data["mode"]=="live" and data["status"] in STATES and number(data["deadline"])
        and budget.route_name(data["director"]) and integer(data["invalid"],0,3),"CHECKPOINT")
    cloud=_flag(data["cloud_confirmed"],types["cloud_confirmed"])
    require(_flag(data["security_granted"],types["security_granted"])
        and not _flag(data["public_network"],types["public_network"])
        and not _flag(data["lab"],types["lab"]),"CHECKPOINT")
    pause=_flag(data["pause_requested"],types["pause_requested"])
    require(types["routes"]=="array" and types["engineering_models"]=="array","CHECKPOINT")
    routes=db.execute("SELECT value,type FROM json_each((SELECT payload FROM agent_missions WHERE id=?),'$.routes') LIMIT 41",(mid,)).fetchall()
    require(len(routes)<=40 and all(t=="text" and budget.route_name(r) and r!="local" for r,t in routes),"CHECKPOINT")
    routes=tuple(r for r,_ in routes)
    require(len(set(routes))==len(routes),"CHECKPOINT")
    vals=_values(db,mid,"$.limits",("steps","local","cloud","tool","seconds"))
    limits=budget.MissionLimits(**vals)
    require(integer(limits.steps,4,40) and integer(limits.local,0,40) and integer(limits.cloud,0,30)
         and integer(limits.tool,1,24) and integer(limits.seconds,60,7200),"CHECKPOINT")
    u=_values(db,mid,"$.used",("steps","local","cloud","tool"));used=budget.Counters(**u)
    require(all(integer(u[k],0,vals[k]) for k in u),"CHECKPOINT")
    require((not limits.cloud and not routes or limits.cloud>0 and cloud and bool(routes))
        and (data["director"] in routes or data["director"]=="local" and limits.local>0),"CHECKPOINT")
    approved=routes+(("local",) if limits.local else ())
    counts={}
    for k in ("engineering_models","evidence","reviews","diagnostics","uncertain","observations"):
        require(types[k]=="array","CHECKPOINT")
        n=db.execute("SELECT json_array_length(payload,'$."+k+"') FROM agent_missions WHERE id=?",(mid,)).fetchone()[0]
        require(integer(n,0,256),"CHECKPOINT");counts[k]=n
    require(counts["engineering_models"]==0 and types["attempts"]=="object","CHECKPOINT")
    ar=db.execute("SELECT key,type FROM json_each((SELECT payload FROM agent_missions WHERE id=?),'$.attempts') LIMIT 257",(mid,)).fetchall()
    require(len(ar)<=256 and len({r[0] for r in ar})==len(ar)
        and all(hx(k,64) and t=="array" for k,t in ar),"CHECKPOINT")
    counts["attempts"]=len(ar)
    require(types["report"] in ("null","object"),"CHECKPOINT")
    counts["report"]=int(types["report"]=="object")
    inflight=None
    if types["inflight"]!="null":
        require(types["inflight"]=="object","CHECKPOINT")
        phase=db.execute("SELECT json_extract(payload,'$.inflight.phase') FROM agent_missions WHERE id=?",(mid,)).fetchone()[0]
        require(phase in ("action","decision"),"CHECKPOINT")
        ir=db.execute("SELECT key,type FROM json_each((SELECT payload FROM agent_missions WHERE id=?),'$.inflight') LIMIT 12",(mid,)).fetchall()
        names={r[0] for r in ir}
        expected={"phase","step","started_event_seq"}|({"route"} if phase=="decision" else {"id","action","security_action_binding"})
        require(len(ir)==len(names) and names in (expected,expected|{"security_execution","security_seconds"}),"CHECKPOINT")
        fields=("step","started_event_seq","id","action.kind","route" if phase=="decision" else "action.route",
                "action.fingerprint","security_execution","security_seconds","security_action_binding")
        v=db.execute("SELECT "+",".join("json_extract(payload,'$.inflight."+k+"')" for k in fields)+" FROM agent_missions WHERE id=?",(mid,)).fetchone()
        require(integer(v[0],1,used.steps) and v[0]==used.steps and integer(v[1],1,2**63-1)
            and (v[6] is None or hx(v[6],32)) and (v[7] is None or integer(v[7],1,480))
            and (v[6] is None)==(v[7] is None),"CHECKPOINT")
        if phase=="decision":
            require(v[4]==data["director"] and all(x is None for x in (v[2],v[3],v[5],v[8])),"CHECKPOINT")
        else:
            _json_fields(db,mid,"$.inflight.action",("kind","route","evidence","fingerprint"))
            require(hx(v[2],32) and v[3] in (*budget.ROLES,*budget.TOOL_ROLES)
                and (v[4]=="" or budget.route_name(v[4])) and hx(v[5],64) and hx(v[8],64),"CHECKPOINT")
        action_hash=None
        if phase=="action":
            action_hash=db.execute("SELECT nz418_record(json_extract(payload,'$.inflight.action')) "
                                   "FROM agent_missions WHERE id=?",(mid,)).fetchone()[0]
            require(hx(action_hash,64),"CHECKPOINT")
        inflight=Inflight(phase,*v,action_hash)
    return data,limits,used,approved,pause,counts,inflight


def _grant(db,mid,data,limits,approved):
    sql="""SELECT mission,policy,revoked,capabilities,routes,cloud_data,actions,calls,tokens,seconds,deadline,crossref_approvals
           FROM grants WHERE mission=?"""
    row=db.execute(sql,(mid,)).fetchone()
    require(row is not None and row[0]==mid and row[1]==security_control.POLICY.identity==budget.POLICY_SHA256
        and integer(row[2],0,1) and number(row[10]) and row[10]==data["deadline"]
        and row[11]=="[]","GRANT")
    items=[]
    for raw in row[3:6]:
        require(type(raw) is str and len(raw)<=12000,"GRANT")
        try:v=json.loads(raw,object_pairs_hook=_pairs)
        except (ValueError,TypeError):raise _Denied("GRANT") from None
        require(type(v) is list and len(v)<=40 and all(type(x) is str and len(x)<=200 for x in v)
            and v==sorted(set(v)),"GRANT")
        items.append(tuple(v))
    caps,routes,classes=items
    require(set(caps)=={"calculate","isa","finish","stop","inspect","director","delegate","review"}
        and set(routes)==set(approved) and set(classes)==({"PUBLIC","LOCAL"} if data["cloud_confirmed"] else {"PUBLIC"})
        and integer(row[6],1,limits.steps*2) and integer(row[7],0,limits.local+limits.cloud)
        and integer(row[8],0,min(2000000,row[7]*32768)) and integer(row[9],1,limits.seconds),"GRANT")
    g=budget.Grant(mid,"0"*64,row[1],bool(row[2]),row[6],row[7],row[8],row[9],math.floor(row[10]),caps,routes,classes)
    return replace(g,grant_sha256=budget._grant_pin(g))


def _events(db,permit):
    mid=permit.identity.mission_id
    rows=db.execute("""SELECT seq,kind,created,length(CAST(payload AS BLOB)),
        CASE WHEN typeof(payload)='text' AND length(CAST(payload AS BLOB))<=?
             THEN nz418_sha(CAST(payload AS BLOB)) END,json_valid(payload)
        FROM agent_events WHERE mission=? ORDER BY seq LIMIT ?""",(MAX_EVENT,mid,MAX_EVENTS+1)).fetchall()
    require(len(rows)<=MAX_EVENTS and sum(r[3] or 0 for r in rows)<=MAX_EVENT_TOTAL,"JOURNAL")
    events=[];seqs=set()
    for seq,kind,created,size,sha,valid in rows:
        require(integer(seq,1,2**63-1) and seq not in seqs and kind in EVENT_KINDS
                and number(created) and integer(size,1,MAX_EVENT) and hx(sha,64) and valid==1,"JOURNAL")
        seqs.add(seq);events.append(Event(seq,kind,float(created),sha))
    require(digest([asdict(e) for e in events])==permit.journal_sha256,"JOURNAL")
    return tuple(events)


def _receipt(db,control,mid,eid,role,state,binding,raw,counts):
    if raw is None:return None
    require(type(raw) is str and len(raw)<=MAX_RECEIPT,"RECEIPT_MISMATCH")
    try:r=json.loads(raw,object_pairs_hook=_pairs)
    except (ValueError,TypeError):raise _Denied("RECEIPT_MISMATCH") from None
    require(type(r) is dict and hx(r.get("action_id"),32) and hx(r.get("checkpoint_sha256"),64)
        and r.get("mission_id")==mid and r.get("execution_id")==eid
        and r.get("kind")==role and r.get("binding")==binding
        and security_control._json(r)==raw,"RECEIPT_MISMATCH")
    rh=hashlib.sha256(raw.encode("ascii")).hexdigest()
    if r.get("terminal_state")=="started":
        require(set(r)=={"mission_id","execution_id","action_id","kind","binding","checkpoint_sha256","terminal_state"}
            and state in ("started","cancel_requested","uncertain","failed","cancelled"),"RECEIPT_MISMATCH")
        return ReceiptMetadata(r["action_id"],r["checkpoint_sha256"],None,rh,"started",False)
    receipt=control.result_receipt(mid,eid,r["action_id"],r.get("role"))
    require(receipt==r and hx(r.get("record_sha256"),64),"RECEIPT_MISMATCH")
    # Only authorized fixture checkpoint record identities and canonical digest
    # are projected. Do NOT open artifact paths or read contents.
    key={"evidence":"evidence","review":"reviews","diagnostic":"diagnostics"}.get(r["role"])
    require(key is not None,"RECEIPT_MISMATCH")
    rows=db.execute("""SELECT CASE WHEN length(CAST(value AS BLOB))<=?
                THEN nz418_record(value) END
        FROM json_each((SELECT payload FROM agent_missions WHERE id=?),?)
        WHERE json_extract(value,'$.id')=? AND json_extract(value,'$.execution_id')=? LIMIT 2""",
        (MAX_RECEIPT,mid,"$."+key,r["action_id"],eid)).fetchall()
    require(rows==[(r["record_sha256"],)],"RECEIPT_MISMATCH")
    return ReceiptMetadata(r["action_id"],r["checkpoint_sha256"],r["record_sha256"],rh,state,True)


def _executions(db,control,permit,has_receipts,counts,inflight):
    mid=permit.identity.mission_id
    ids=db.execute("SELECT id,mission FROM executions ORDER BY id LIMIT 257").fetchall()
    require(len(ids)<=budget.MAX_RECEIPTS and all(hx(e,32) and m==mid for e,m in ids)
            and len({e for e,_ in ids})==len(ids),"SCOPE")
    suffix=",CASE WHEN result_binding IS NULL OR length(CAST(result_binding AS BLOB))<=262144 THEN result_binding ELSE '__oversize__' END" if has_receipts else ",NULL"
    sql="""SELECT id,mission,policy,action,destination,fingerprint,binding,state,calls,tokens,seconds,
        expiry,operation_deadline,cleanup,observed_calls,observed_tokens,transport_started,
        effect_binding IS NOT NULL,effect_identity IS NOT NULL,quota_receipt IS NOT NULL"""+suffix+        " FROM executions WHERE mission=? ORDER BY id LIMIT 257"
    rows=db.execute(sql,(mid,)).fetchall()
    require(len(rows)==len(ids),"LEDGER")
    out=[];actions=set();fingerprints=set()
    for (eid,mission,policy,role,route,fp,bind,state,calls,tokens,seconds,expiry,operation,
         clean,oc,ot,transport,effect,effect_identity,quota,raw_receipt) in rows:
        require(policy==budget.POLICY_SHA256 and role in (*budget.ROLES,*budget.TOOL_ROLES)
            and (budget.route_name(route) if role in budget.ROLES else route in ("","local","crossref","nasa_power"))
            and hx(fp,64) and hx(bind,64) and state in budget.STATES and integer(calls,0,1)
            and tokens==(32768 if role in budget.ROLES else 0) and calls==int(role in budget.ROLES)
            and integer(seconds,1,480) and bind==budget._request_binding(fp,calls,tokens,seconds)
            and number(expiry) and (operation is None or number(operation))
            and (clean is None or integer(clean,0,1))
            and (oc is None or integer(oc,0,calls)) and (ot is None or integer(ot,0,tokens))
            and all(integer(x,0,1) for x in (transport,effect,effect_identity,quota)),"LEDGER")
        if state!="revoked" and role in budget.ROLES:
            require(fp not in fingerprints,"DUPLICATE");fingerprints.add(fp)
        if state in ("succeeded","failed","cancelled"):
            require(operation is not None and clean==1,"LEDGER")
        if state in ("started","cancel_requested"):
            require(operation is not None and clean is None and oc is None and ot is None,"LEDGER")
        if state=="reserved":
            require(operation is None and clean is None and oc is None and ot is None
                and not any((transport,effect,effect_identity,quota)) and raw_receipt is None,"LEDGER")
        revoked=state=="revoked"
        proof=revoked and operation is None and clean is None and oc is None and ot is None and not any(
            (transport,effect,effect_identity,quota)) and raw_receipt is None
        require(not revoked or proof,"REVOKED_UNCONFIRMED")
        if role=="director":require(raw_receipt is None,"RECEIPT_MISMATCH")
        receipt=_receipt(db,control,mid,eid,role,state,bind,raw_receipt,counts)
        if role!="director" and state=="succeeded":
            require(receipt is not None and receipt.anchored_metadata_match,"RECEIPT_MISMATCH")
        aid=receipt.action_id if receipt else None;step=None;payload=None
        if inflight and inflight.security_execution==eid:
            require(role==(inflight.action_kind if inflight.phase=="action" else "director")
                and seconds==inflight.security_seconds
                and (inflight.route==route or inflight.route=="" and role not in budget.ROLES),"CHECKPOINT")
            step=inflight.step
            if inflight.phase=="action":
                require(receipt is not None and aid==inflight.action_id
                    and receipt.checkpoint_sha256==inflight.action_checkpoint_sha256,"RECEIPT_MISMATCH")
                payload=inflight.action_payload_sha256
        if aid is not None:
            require(aid not in actions,"DUPLICATE");actions.add(aid)
        out.append(NativeExecution(eid,mission,role,route,fp,bind,state,calls,tokens,seconds,expiry,
             operation,clean,oc,ot,bool(transport),bool(effect),bool(quota),proof,aid,step,payload,receipt))
    if inflight and inflight.security_execution is not None:
        require(any(e.execution_id==inflight.security_execution for e in out),"UNRECONCILED")
    return tuple(out)


def _native(db,permit):
    require(type(db) is host.HostConnection and db.in_transaction and db._checked
        and db._before==permit.ledger_sha256 and db.execute("PRAGMA query_only").fetchone()==(1,),
        "ANCHOR")
    require(db.execute("PRAGMA encoding").fetchone()==("UTF-8",),"SCHEMA")
    receipts=_catalog(db)
    mid=permit.identity.mission_id
    require(db.execute("SELECT id FROM missions LIMIT 1").fetchone() is None
        and db.execute("SELECT id FROM agent_missions LIMIT 2").fetchall()==[(mid,)]
        and db.execute("SELECT mission FROM grants LIMIT 2").fetchall()==[(mid,)]
        and db.execute("SELECT mission FROM agent_events WHERE mission<>? LIMIT 1",(mid,)).fetchone() is None,
        "SCOPE")
    require(db.execute("SELECT singleton,source_id,schema_version FROM agent_journal_meta LIMIT 2").fetchall()
        ==[(1,permit.identity.source_id,"1.0")],"SCHEMA")
    db.create_function("nz418_sha",1,_sha,deterministic=True)
    db.create_function("nz418_record",1,_record_hash,deterministic=True)
    data,limits,used,approved,pause,counts,inflight=_checkpoint(db,permit)
    grant=_grant(db,mid,data,limits,approved)
    control=security_control.SecurityControl.in_transaction(db)
    activity=control.activity();state=control.status()
    require(activity in (None,(mid,"autonomous")) and
            (data["status"]=="running")== (activity==(mid,"autonomous")),"UNRECONCILED")
    events=_events(db,permit)
    rows=_executions(db,control,permit,receipts,counts,inflight)
    require(state["pending"]==sum(e.state in ("started","cancel_requested") for e in rows),"UNRECONCILED")
    if inflight:
        require(any(e.seq==inflight.started_event_seq and e.kind==("decision_started" if inflight.phase=="decision" else "action_started")
                    for e in events),"UNRECONCILED")
    return NativeSnapshot(permit.identity.generation,mid,permit.identity.source_id,
        permit.checkpoint_sha256,permit.journal_sha256,permit.ledger_sha256,permit.anchor_sha256,
        permit.as_of,permit.now,data["status"],data["deadline"],data["director"],approved,limits,used,grant,
        activity,state["stopped"],pause,inflight,counts["attempts"],counts["evidence"],counts["reviews"],
        counts["diagnostics"],counts["uncertain"],counts["observations"],events,rows),counts["report"]


def _core(native,report_count,observations,proposal):
    if native.stopped or native.pause_requested:return "STOP",None,None
    if native.grant.revoked:return "GRANT",None,None
    if native.inflight is not None or any(e.state in ("reserved","started","cancel_requested") for e in native.executions):
        return "INFLIGHT",None,None
    if native.uncertain_count or any(e.state=="uncertain" for e in native.executions):return "UNCERTAIN",None,None
    # Native counter/ledger consistency checks, NOT a remaining-budget
    # calculation. Missing reservations/attempts cannot be reclassified as
    # no effect. Any history that cannot reconcile stays HOLD.
    if (sum(e.reserved_calls for e in native.executions if e.destination=="local")>native.used.local
        or sum(e.reserved_calls for e in native.executions if e.destination!="local")>native.used.cloud
        or sum(e.role=="director" for e in native.executions)>native.used.steps
        or sum(e.kind=="decision_started" for e in native.events)!=native.used.steps):
        return "UNRECONCILED",None,None
    # No native historical action ID for director; no native grouping/partial
    # or complete request payload digest for historical delegate; NO mapping.
    if native.executions:return "NATIVE_IDENTITY_GAP",None,None
    if (native.used!=budget.Counters(0,0,0,0) or native.attempts or native.evidence_count
        or native.review_count or native.diagnostic_count or native.observations_count or report_count):
        return "UNRECONCILED",None,None
    if native.status!="running" or tuple(e.kind for e in native.events)!=("created","started"):
        return "CHECKPOINT",None,None
    if (type(observations) is not SyntheticObservations or observations.scope!="ISOLATED_SYNTHETIC"
        or observations.fixture_generation!=native.fixture_generation
        or observations.checkpoint_sha256!=native.checkpoint_sha256
        or observations.journal_sha256!=native.journal_sha256 or observations.ledger_sha256!=native.ledger_sha256
        or type(observations.as_of) is not int or observations.as_of!=native.as_of
        or not hx(observations.project_id,32) or not hx(observations.project_binding_sha256,64)
        or observations.project_complete is not True):
        return "PROJECT_ACCOUNT_UNVERIFIED",None,None
    o=observations
    missions=(budget.MissionUsage(native.mission_id,o.project_id,native.used),)
    inv=budget._inventory_pin(missions,())
    snap=budget.Snapshot(1,"ISOLATED_SYNTHETIC",o.project_id,o.project_binding_sha256,True,inv,True,
        native.mission_id,native.checkpoint_sha256,native.grant,o.work_id,native.as_of,native.now,
        math.floor(native.original_deadline),native.status,False,True,o.learning_off,o.pro_enabled,o.decision2,
        native.limits,native.used,native.director_route,native.approved_routes,o.excluded_families,o.project_limit,
        missions,(),o.accounts,o.routes,2,o.approved_next)
    # Strict shape before returning an immutable core snapshot; even an
    # invalid proposal cannot smuggle a mutable/private object into output.
    try:
        budget._shape(snap,budget.Snapshot)
        budget._shape(proposal,budget.Proposal)
    except budget._Hold:
        return "PROJECT_ACCOUNT_UNVERIFIED",None,None
    decision=budget.evaluate(snap,proposal)
    # Do not publish external snapshot inputs if not actually admitted by
    # NZ413 (e.g. unknown quota or invalid route); preserve decision metadata.
    return decision.reason,snap if decision.status=="ADVISORY_CONTINUE" else None,decision


def project(owner,permit,observations=None,proposal=None):
    """Protected fixture read, withhold projection until read EXIT succeeds."""
    native=None
    try:
        require(type(permit) is FixturePermit and all(hx(v,64) for v in
            (permit.anchor_sha256,permit.ledger_sha256,permit.checkpoint_sha256,permit.journal_sha256))
            and integer(permit.as_of,1,2**53) and integer(permit.now,permit.as_of,2**53)
            and permit.now-permit.as_of<=budget.MAX_AGE,"STALE")
        path=_owner(owner,permit.identity)
        if stop_signal.requested(path.parent):return Projection("HOLD","STOP",None,None,None)
        _anchor(path,permit)
        with host.read_transaction(path) as db:
            _owner(owner,permit.identity)
            candidate,report_count=_native(db,permit)
            _owner(owner,permit.identity)
        # Exact protected read context has verified old anchor at its exit.
        # Independently pin actual raw bytes and owner after exit too.
        _owner(owner,permit.identity)
        _anchor(path,permit)
        if stop_signal.requested(path.parent):return Projection("HOLD","STOP",None,None,None)
        native=candidate
        reason,snapshot,decision=_core(native,report_count,observations,proposal)
        status=decision.status if decision is not None else "HOLD"
        return Projection(status,reason,native,snapshot,decision)
    except _Denied as exc:
        return Projection("HOLD",exc.reason,None,None,None)
    except (security_control.SecurityDenied,sqlite3.Error,OSError,ValueError,TypeError,
            RecursionError,AttributeError,KeyError,OverflowError):
        return Projection("HOLD","READBACK",None,None,None)
