"""NZ443: read-only projection of an exact new-only continuation fixture.

No runtime entry/activation, writer, schema, native quota, grant, reservation,
dispatch or resume. The unchanged NZ413 evaluator may advise exactly one next
director preview. A durable historical qualification alone proves nothing
about current artifact bytes or current authority. Independent fixture
references, current protected read, sealed descriptors and current byte
verification are required. The fixture trust premise is cooperating
same-user POSIX, not hostile-user isolation, external identity attestation or
physical antirollback/STOP proof.
"""
from contextlib import ExitStack
from dataclasses import asdict,dataclass
import math
import re
import sqlite3

import adaptive_budget_snapshot as native
import adaptive_resource_budget as budget
import continuation_partial_qualification as partial
import security_control as sc
import security_state as host
import stop_signal


_SCOPE="INDEPENDENT_CURRENT_SYNTHETIC_V1"
_REASONS=frozenset(("STALE","FIXTURE_IDENTITY","ANCHOR","SCHEMA","CHECKPOINT","JOURNAL",
    "GRANT","STOP","INFLIGHT","UNCERTAIN","USAGE_UNKNOWN","INVENTORY","RECEIPT",
    "ARTIFACT","BINDING","PROJECT_ACCOUNT_UNVERIFIED","READBACK","PREVIEW_SCOPE",
    "CONTINUATION","NATIVE_IDENTITY_GAP","HARD_CAP","DEADLINE","AUTHORITY"))


class _Hold(Exception):
    def __init__(self,reason):
        self.reason=reason if reason in _REASONS else "READBACK"
        super().__init__(self.reason)


def _need(value,reason):
    if not value:raise _Hold(reason)


@dataclass(frozen=True,slots=True)
class CurrentReceiptWitness:
    version:str
    verifier_id:str
    permit_sha256:str
    qualification_sha256:str
    execution_id:str
    work_id:str
    ordinal:int
    acceptance_spec_sha256:str
    artifact_inventory_sha256:str
    acceptance:partial.AcceptanceSpec
    as_of:int
    expires_at:int


@dataclass(frozen=True,slots=True)
class PreviewApproval:
    version:str
    approval_id:str
    verifier_id:str
    permit_sha256:str
    witnesses_sha256:str
    observations_sha256:str
    proposal_sha256:str
    work_id:str
    expires_at:int


@dataclass(frozen=True,slots=True)
class CurrentVerifier:
    """Independent trusted fixture input, never a caller/model flag.

    The externally provisioned immutable reference pins the full current
    permit, separate current witnesses and new preview approval. Its scope
    asserts the trusted cooperating fixture only. Distinct producer identity
    is supplied by the independent fixture authority, not native attestation.
    """
    scope:str
    identity:native.FixtureIdentity
    verifier_id:str
    producer_id:str
    permit_sha256:str
    witnesses_sha256:str
    preview_sha256:str


@dataclass(frozen=True,slots=True)
class Projection:
    status:str
    reason:str
    snapshot:budget.Snapshot|None
    decision:budget.Decision|None
    operational_authority:bool=False


def _digest(obj):
    return native.digest(obj)


def _stop(path):
    import execution_authority
    _need(not execution_authority._STOP.is_set() and not stop_signal.requested(path.parent),"STOP")


def _spec(spec):
    _need(type(spec) is partial.AcceptanceSpec and type(spec.version) is str and spec.version=="fixture_counts_v1"
          and budget.ident(spec.work_id) and budget.pin(spec.payload_sha256)
          and type(spec.expected) is tuple and 2<=len(spec.expected)<=8,"RECEIPT")
    prev=""
    for item in spec.expected:
        _need(type(item) is tuple and len(item)==2 and type(item[0]) is str
              and re.fullmatch(r"[a-z][a-z0-9_]{0,15}",item[0]) is not None
              and item[0]>prev and budget.integer(item[1],0,1000000),"RECEIPT")
        prev=item[0]


def _authority_inputs(permit,verifier,witnesses,approval,observations,proposal):
    _need(type(permit) is native.FixturePermit and partial._identity_shape(permit.identity)
          and all(budget.pin(v) for v in (permit.anchor_sha256,permit.ledger_sha256,permit.checkpoint_sha256,permit.journal_sha256))
          and budget.integer(permit.as_of,1,2**53) and budget.integer(permit.now,permit.as_of,2**53)
          and permit.now-permit.as_of<=budget.MAX_AGE,"STALE")
    _need(type(verifier) is CurrentVerifier and type(verifier.scope) is str and verifier.scope==_SCOPE
          and partial._identity_shape(verifier.identity) and verifier.identity==permit.identity
          and budget.ident(verifier.verifier_id) and budget.ident(verifier.producer_id)
          and verifier.verifier_id!=verifier.producer_id
          and all(budget.pin(v) for v in (verifier.permit_sha256,verifier.witnesses_sha256,verifier.preview_sha256))
          and verifier.permit_sha256==_digest(asdict(permit)),"AUTHORITY")
    _need(type(witnesses) is tuple and 1<=len(witnesses)<=2,"RECEIPT")
    for w in witnesses:
        _need(type(w) is CurrentReceiptWitness and type(w.version) is str and w.version=="current_partial_v1"
              and budget.ident(w.verifier_id) and w.verifier_id==verifier.verifier_id
              and budget.ident(w.execution_id) and budget.ident(w.work_id) and budget.integer(w.ordinal,1,2)
              and all(budget.pin(v) for v in (w.permit_sha256,w.qualification_sha256,w.acceptance_spec_sha256,w.artifact_inventory_sha256))
              and w.permit_sha256==verifier.permit_sha256,"RECEIPT")
        _need(type(w.as_of) is int and w.as_of==permit.as_of and budget.integer(w.expires_at,permit.now+1,permit.now+120),"STALE")
        _spec(w.acceptance)
        _need(w.acceptance.work_id==w.work_id and _digest(asdict(w.acceptance))==w.acceptance_spec_sha256,"RECEIPT")
    _need(tuple(w.ordinal for w in witnesses)==tuple(range(1,len(witnesses)+1))
          and len({w.execution_id for w in witnesses})==len(witnesses)
          and len({w.qualification_sha256 for w in witnesses})==len(witnesses),"RECEIPT")
    _need(verifier.witnesses_sha256==_digest([asdict(w) for w in witnesses]),"AUTHORITY")
    _need(type(approval) is PreviewApproval and type(approval.version) is str and approval.version=="continuation_preview_v1"
          and budget.ident(approval.approval_id) and approval.approval_id not in (verifier.verifier_id,verifier.producer_id)
          and budget.ident(approval.verifier_id) and approval.verifier_id==verifier.verifier_id
          and budget.ident(approval.work_id)
          and all(budget.pin(v) for v in (approval.permit_sha256,approval.witnesses_sha256,
                                          approval.observations_sha256,approval.proposal_sha256))
          and approval.permit_sha256==verifier.permit_sha256 and approval.witnesses_sha256==verifier.witnesses_sha256
          and budget.integer(approval.expires_at,permit.now+1,permit.now+120)
          and verifier.preview_sha256==_digest(asdict(approval)),"AUTHORITY")
    # Use exact existing typed shape validator before hashing nested inputs.
    try:
        budget._shape(observations,native.SyntheticObservations)
        budget._shape(proposal,budget.Proposal)
    except budget._Hold:raise _Hold("PROJECT_ACCOUNT_UNVERIFIED") from None
    o=observations;p=proposal
    _need(o.scope=="ISOLATED_SYNTHETIC" and o.fixture_generation==permit.identity.generation
          and o.checkpoint_sha256==permit.checkpoint_sha256 and o.journal_sha256==permit.journal_sha256
          and o.ledger_sha256==permit.ledger_sha256 and o.as_of==permit.as_of
          and o.project_complete is True and budget.ident(o.project_id) and budget.pin(o.project_binding_sha256)
          and o.learning_off is True and o.pro_enabled is False and o.decision2 is False,"PROJECT_ACCOUNT_UNVERIFIED")
    _need(approval.observations_sha256==_digest(asdict(o)) and approval.proposal_sha256==_digest(asdict(p))
          and o.approved_next==p and o.work_id==p.work_id==approval.work_id
          and all(w.work_id==p.work_id for w in witnesses)
          and p.mission_id==permit.identity.mission_id and p.checkpoint_sha256==permit.checkpoint_sha256
          and p.snapshot_as_of==permit.as_of,"BINDING")
    # Explicitly no delegate execution, review or resume projection in this
    # slice. The existing evaluator handles the budget/route arithmetic.
    _need(p.role=="director" and p.resume_ack is False
          and p.ordinal==len(witnesses)+1 and p.continuation==(len(witnesses)==2),"PREVIEW_SCOPE")


class _ContinuationCatalog:
    """Same exact legacy catalog, except the already validated one column."""
    class _Rows(list):
        def fetchall(self):return self
    def __init__(self,db):self.db=db
    def execute(self,sql,params=()):
        rows=self.db.execute(sql,params).fetchall()
        return self._Rows([tuple(r[:3])+(r[3].replace(", continuation_binding TEXT",""),)
                           if r[0]=="table" and r[1]=="executions" else tuple(r) for r in rows])


def _header(db,owner,permit,path):
    _need(type(db) is host.HostConnection and db.host_path==path and db._checked
          and db.in_transaction and db._before==permit.ledger_sha256
          and db.execute("PRAGMA query_only").fetchone()==(1,),"READBACK")
    _need(native._owner(owner,permit.identity)==path,"FIXTURE_IDENTITY")
    native._anchor(path,permit)
    _stop(path)
    _need(host._continuation_schema(db),"SCHEMA")
    native._catalog(_ContinuationCatalog(db))
    mid=permit.identity.mission_id
    _need(db.execute("SELECT id FROM agent_missions LIMIT 2").fetchall()==[(mid,)]
          and db.execute("SELECT 1 FROM missions LIMIT 1").fetchone() is None
          and db.execute("SELECT mission FROM grants LIMIT 2").fetchall()==[(mid,)]
          and db.execute("SELECT 1 FROM agent_events WHERE mission<>? LIMIT 1",(mid,)).fetchone() is None
          and db.execute("SELECT source_id,schema_version FROM agent_journal_meta").fetchall()==[(permit.identity.source_id,"1.0")],"INVENTORY")
    db.create_function("nz418_sha",1,native._sha,deterministic=True)
    db.create_function("nz418_record",1,native._record_hash,deterministic=True)


def _receipt(control,a,t):
    # Existing checked anchored receipt lookup; never synthesize bytes/path
    # from a missing result. Native result hash is distinct from partial digest.
    r=control.result_receipt(a["mission_id"],a["execution_id"],a["action_id"],"evidence")
    _need(_digest(r)==t["result_receipt_sha256"] and r["record_sha256"]==t["result_sha256"],"RECEIPT")
    return r


def _verify_artifact(path,permit,fence,receipt,w,a):
    _stop(path)
    try:
        # Exact NZ439 fence/checker. It compares current inventory against the
        # independently pinned CURRENT witness; receipt binds original folder,
        # file identities, size, bytes, SHA and original acceptance spec.
        # A legitimate sealed parent update can change its stamp between
        # qualifications. This is a new current check, never historical proof.
        partial._verify_bytes(fence,receipt,w,w.acceptance,a)
    except (sc.SecurityDenied,OSError,ValueError,TypeError,KeyError,RecursionError):
        _stop(path)
        raise _Hold("ARTIFACT") from None
    _stop(path)


def _read(db,owner,permit,verifier,witnesses,approval,o,p,path,stack,fences):
    _header(db,owner,permit,path)
    mid=permit.identity.mission_id
    m,limits,used,approved,pause,counts,inflight=native._checkpoint(db,permit)
    events=native._events(db,permit)
    control=sc.SecurityControl.in_transaction(db,clock=lambda:permit.now)
    status=control.status()
    _need(not status["stopped"],"STOP")
    _need(m["status"]=="running" and not pause,"CHECKPOINT")
    _need(inflight is None and not status["pending"],"INFLIGHT")
    _need(control.activity()==(mid,"autonomous"),"AUTHORITY")
    _need(not counts["uncertain"],"UNCERTAIN")
    _need(not any(counts[k] for k in ("reviews","diagnostics","observations","report","engineering_models")),"NATIVE_IDENTITY_GAP")
    g=native._grant(db,mid,m,limits,approved)
    _need(g.revoked is False,"GRANT")
    _need(permit.now<m["deadline"] and permit.now<approval.expires_at<=m["deadline"]
          and all(w.expires_at<=m["deadline"] for w in witnesses),"DEADLINE")
    cap={"mission":asdict(limits),"grant":{"actions":g.actions,"calls":g.calls,"tokens":g.tokens,"seconds":g.seconds},"deadline":m["deadline"]}
    values=host._continuation_rows(db)  # includes exact all-state F05/F06
    _need(type(values) is dict and bool(values),"NATIVE_IDENTITY_GAP")
    _need(all(v["terminal"] is not None for v in values.values()),"INFLIGHT")
    _need(not any(v["terminal"]["state"] in ("uncertain","revoked","cancelled") for v in values.values()),"UNCERTAIN")
    _need(len(events)>=2 and tuple(e.kind for e in events[:2])==("created","started"),"JOURNAL")
    event_map={e.seq:e for e in events}
    matched={events[0].seq,events[1].seq}
    delegates={v["admission"]["execution_id"] for v in values.values() if v["admission"]["role"]=="delegate"}
    by_id={w.execution_id:w for w in witnesses}
    _need(delegates==set(by_id),"RECEIPT")
    _need(counts["attempts"]==sum(v["admission"]["role"]!="director" for v in values.values())
          and counts["evidence"]==sum(v["admission"]["role"]!="director" and v["terminal"]["state"]=="succeeded"
                                    for v in values.values()),"INVENTORY")
    rows=[];artifacts=[]
    for v in sorted(values.values(),key=lambda x:x["admission"]["started_event_seq"]):
        a=v["admission"];t=v["terminal"];q=v["qualification"]
        role=a["role"];r=a["reservation"]
        _need(a["mission_id"]==mid and a["grant_sha256"]==g.grant_sha256 and a["original_hard_cap"]==cap
              and a["original_deadline"]==m["deadline"],"GRANT")
        _need(t["state"] in ("succeeded","failed") and t["cleanup"]==1,"UNCERTAIN")
        _need(t["metrics_complete"] is True and type(t["observed_calls"]) is int and type(t["observed_tokens"]) is int
              and t["observed_calls"]==r["calls"] and 0<=t["observed_tokens"]<=r["tokens"]
              and (r["calls"]==0 or t["observed_tokens"]>0),"USAGE_UNKNOWN")
        _need(a["request_binding_sha256"]==budget._request_binding(a["fingerprint"],r["calls"],r["tokens"],r["seconds"]),"INVENTORY")
        start=a["started_event_seq"];terminal=t["terminal_event_seq"]
        start_kind="decision_started" if role=="director" else "action_started"
        terminal_kind=("decision_accepted" if t["state"]=="succeeded" else "decision_rejected") if role=="director" else (
                       "action_finished" if t["state"]=="succeeded" else "action_failed")
        _need(start in event_map and terminal in event_map and start not in matched and terminal not in matched and start!=terminal
              and event_map[start].kind==start_kind and event_map[terminal].kind==terminal_kind
              and event_map[start].created<=event_map[terminal].created<=permit.now,"JOURNAL")
        matched.update((start,terminal))
        receipt_sha=None;receipt_verified=None;is_partial=None
        route=a["destination"]
        if role=="director":
            _need(q is None and a["work_id"] is None and a["ordinal"] is None and route==m["director"],"INVENTORY")
        elif role=="delegate":
            w=by_id[a["execution_id"]]
            _need(q is not None and t["state"]=="succeeded" and a["work_id"]==w.work_id==p.work_id
                  and a["ordinal"]==w.ordinal and q["ordinal"]==w.ordinal
                  and q["verifier_id"]==w.verifier_id==verifier.verifier_id
                  and verifier.verifier_id not in (a["execution_id"],a["action_id"],a["decision_id"],a["decision_execution_id"])
                  and q["verified_at"]<=permit.as_of
                  and q["qualification_id"]!=approval.approval_id
                  and _digest(q)==w.qualification_sha256
                  and q["acceptance_spec_sha256"]==w.acceptance_spec_sha256
                  and w.acceptance.payload_sha256==a["payload_sha256"],"RECEIPT")
            receipt=_receipt(control,a,t)
            if a["execution_id"] not in fences:
                try:fences[a["execution_id"]]=stack.enter_context(partial._artifact_fence(path.parent,permit.identity,receipt))
                except (sc.SecurityDenied,OSError,ValueError,TypeError):raise _Hold("ARTIFACT") from None
            fence=fences[a["execution_id"]]
            _verify_artifact(path,permit,fence,receipt,w,a)
            receipt_sha=w.qualification_sha256;receipt_verified=True;is_partial=True
            artifacts.append((fence,receipt,w,a))
        elif role in budget.TOOL_ROLES:
            _need(q is None and a["work_id"] is None and a["ordinal"] is None,"INVENTORY")
            # Core encodes native empty destination as 'none' for tools.
            route=route or "none"
            if t["state"]=="succeeded":
                # Ordinary receipt metadata, NOT qualified partial evidence.
                _receipt(control,a,t);receipt_sha=t["result_receipt_sha256"]
        else:raise _Hold("NATIVE_IDENTITY_GAP")
        rows.append(budget.Execution(mid,a["execution_id"],a["action_id"],a["step"],role,route,
            a["fingerprint"],a["request_binding_sha256"],a["payload_sha256"],t["state"],
            r["calls"],r["tokens"],r["seconds"],t["observed_calls"],t["observed_tokens"],t["metrics_complete"],
            a["work_id"],a["ordinal"],receipt_sha,receipt_verified,is_partial))
    _need(matched==set(event_map),"JOURNAL")
    missions=(budget.MissionUsage(mid,o.project_id,used),)
    rows=tuple(rows)
    inv=budget._inventory_pin(missions,rows)
    _need(p.inventory_sha256==inv and p.grant_sha256==g.grant_sha256
          and p.step==used.steps+1,"BINDING")
    snap=budget.Snapshot(1,"ISOLATED_SYNTHETIC",o.project_id,o.project_binding_sha256,True,inv,True,
        mid,permit.checkpoint_sha256,g,p.work_id,permit.as_of,permit.now,math.floor(m["deadline"]),m["status"],
        False,True,o.learning_off,o.pro_enabled,o.decision2,limits,used,m["director"],approved,o.excluded_families,
        o.project_limit,missions,rows,o.accounts,o.routes,2,o.approved_next)
    try:budget._shape(snap,budget.Snapshot)
    except budget._Hold:raise _Hold("INVENTORY") from None
    _need(native._owner(owner,permit.identity)==path,"FIXTURE_IDENTITY")
    _stop(path)
    return snap,tuple(artifacts)


def project(owner,permit,verifier,witnesses,approval,observations,proposal):
    """Only independent current verified partials can reach the unchanged
    evaluator, after two protected read contexts exit positively. One final
    protected read checks current pins before release, including partial HOLD.
    A readback or STOP failure withholds the entire snapshot/decision.
    Point-in-time observation only, not atomic with later admission. No retry.
    """
    try:
        _authority_inputs(permit,verifier,witnesses,approval,observations,proposal)
        path=native._owner(owner,permit.identity)
        _stop(path);native._anchor(path,permit)
        with ExitStack() as stack:
            fences={}
            with host.read_transaction(path) as db:
                candidate,artifacts=_read(db,owner,permit,verifier,witnesses,approval,observations,proposal,path,stack,fences)
            # If first verification failed, no second transaction or evaluator.
            _need(native._owner(owner,permit.identity)==path,"FIXTURE_IDENTITY")
            _stop(path);native._anchor(path,permit)
            with host.read_transaction(path) as db:
                confirmed,again=_read(db,owner,permit,verifier,witnesses,approval,observations,proposal,path,stack,fences)
                _need(confirmed==candidate and again==artifacts,"READBACK")
            # Existing read context has verified its anchor on exit. Repeat
            # current exact artifact/owner evidence with the same held handles.
            _need(native._owner(owner,permit.identity)==path,"FIXTURE_IDENTITY")
            native._anchor(path,permit);_stop(path)
            for fence,r,w,a in artifacts:_verify_artifact(path,permit,fence,r,w,a)
            _authority_inputs(permit,verifier,witnesses,approval,observations,proposal)
            _stop(path)
            decision=budget.evaluate(candidate,proposal)
            _need(native._owner(owner,permit.identity)==path,"FIXTURE_IDENTITY")
            native._anchor(path,permit);_stop(path)
            # Checkpoint and journal pins are independent of the ledger anchor.
            # A cooperating writer can change either during evaluation without
            # changing the anchor. Reuse the complete protected reader once,
            # even for PARTIAL_HOLD, and require its positive exit before release.
            _authority_inputs(permit,verifier,witnesses,approval,observations,proposal)
            with host.read_transaction(path) as db:
                final,final_artifacts=_read(db,owner,permit,verifier,witnesses,approval,observations,proposal,path,stack,fences)
                _need(final==candidate and final_artifacts==artifacts,"READBACK")
            _need(native._owner(owner,permit.identity)==path,"FIXTURE_IDENTITY")
            native._anchor(path,permit);_stop(path)
            for fence,r,w,a in artifacts:_verify_artifact(path,permit,fence,r,w,a)
            _stop(path)
            return Projection(decision.status,decision.reason,candidate if decision.status=="ADVISORY_CONTINUE" else None,decision)
    except _Hold as exc:return Projection("HOLD",exc.reason,None,None)
    except native._Denied as exc:
        return Projection("HOLD",exc.reason if exc.reason in _REASONS else "READBACK",None,None)
    except (sc.SecurityDenied,sqlite3.Error,OSError,ValueError,TypeError,KeyError,AttributeError,RecursionError,OverflowError):
        return Projection("HOLD","READBACK",None,None)
