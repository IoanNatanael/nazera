"""NZ426 Slice B: one historical partial qualification in a trusted, disposable
POSIX fixture. No verifier default, live root selection, inference, resume,
provider, grant or NZ413 mapping. The independent fixture authority supplies
the exact immutable approval and separately fixed acceptance specification.
Python types and cooperating held owner locks are NOT an operating-system
authorization, signature, independent actor attestation or antirollback proof.
"""
from contextlib import ExitStack, closing, contextmanager
from dataclasses import asdict, dataclass
import json
import os
from pathlib import Path
import re
import stat

import adaptive_budget_snapshot as native
import security_control as sc
import security_state as host
import safe_artifacts as safe
import stop_signal


MAX_ARTIFACT=16384
_SCOPE="INDEPENDENT_SYNTHETIC_PARTIAL_V1"


def _hold():
    return sc.SecurityDenied("continuation_partial_hold")


@dataclass(frozen=True,slots=True)
class AcceptanceSpec:
    """Independent predetermined synthetic answers; not a model verdict."""
    version:str
    work_id:str
    payload_sha256:str
    expected:tuple[tuple[str,int],...]


@dataclass(frozen=True,slots=True)
class PartialApproval:
    version:str
    qualification_id:str
    verifier_id:str
    producer_id:str
    permit_sha256:str
    mission_id:str
    execution_id:str
    action_id:str
    decision_id:str
    work_id:str
    ordinal:int
    admission_sha256:str
    terminal_sha256:str
    result_sha256:str
    result_receipt_sha256:str
    artifact_inventory_sha256:str
    acceptance_spec_sha256:str
    expires_at:int


@dataclass(frozen=True,slots=True)
class FixtureVerifier:
    """Externally provisioned, independent trusted synthetic fixture reference.

    The caller of qualify_fixture cannot substitute an approval not pinned
    here. This port deliberately has no public/producer callback, verifier
    lookup or live provisioner. Distinct producer identity is supplied by the
    trusted fixture authority; the old native ledger has no actor attestation.
    """
    scope:str
    identity:native.FixtureIdentity
    verifier_id:str
    producer_id:str
    approval_sha256:str
    acceptance:AcceptanceSpec


@dataclass(frozen=True,slots=True)
class QualificationReceipt:
    qualification_sha256:str
    status:str="FIXTURE_PARTIAL_RECORDED"
    operational_authority:bool=False


def _hash(value):
    return sc._continuation_hash(value)


def _identity_shape(identity):
    if type(identity) is not native.FixtureIdentity:return False
    if (type(identity.scope) is not str or identity.scope!="ISOLATED_SYNTHETIC"
        or not all(sc._result_hex(x,32) for x in (identity.generation,identity.mission_id,identity.source_id))
        or not all(type(x) is str and 0<len(x)<=4096 for x in (identity.profile,identity.workspace,identity.database))
        or not sc._integer(identity.owner_pid,1,2**63-1)):return False
    if not all(type(v) is tuple and len(v)==3 and all(sc._integer(x,0,2**64-1) for x in v)
               for v in (identity.profile_id,identity.workspace_id,identity.database_id)):return False
    return (type(identity.locks) is tuple and len(identity.locks)==2 and
            all(type(v) is tuple and len(v)==5 and type(v[0]) is str and 0<len(v[0])<=4096
                and all(sc._integer(x,0,2**64-1) for x in v[1:]) for v in identity.locks))


def _approval(permit,verifier,approval):
    if (type(permit) is not native.FixturePermit or not _identity_shape(permit.identity)
        or type(verifier) is not FixtureVerifier or type(verifier.scope) is not str or verifier.scope!=_SCOPE
        or not _identity_shape(verifier.identity) or verifier.identity!=permit.identity or type(approval) is not PartialApproval
        or type(approval.version) is not str or approval.version!="partial_approval_v1"
        or not all(sc._result_hex(x,32) for x in (approval.qualification_id,approval.verifier_id,approval.producer_id,
            approval.mission_id,approval.execution_id,approval.action_id,approval.decision_id,approval.work_id))
        or not sc._result_hex(verifier.verifier_id,32) or not sc._result_hex(verifier.producer_id,32)
        or approval.verifier_id!=verifier.verifier_id or approval.producer_id!=verifier.producer_id
        or approval.verifier_id==approval.producer_id or approval.qualification_id in (approval.verifier_id,approval.producer_id)
        or approval.mission_id!=permit.identity.mission_id or not sc._integer(approval.ordinal,1,2)
        or not sc._integer(permit.as_of,1,2**53) or not sc._integer(permit.now,permit.as_of,2**53)
        or permit.now-permit.as_of>native.budget.MAX_AGE
        or not sc._integer(approval.expires_at,permit.now+1,permit.now+120)
        or not all(sc._result_hex(x,64) for x in (approval.permit_sha256,approval.admission_sha256,
            approval.terminal_sha256,approval.result_sha256,approval.result_receipt_sha256,approval.artifact_inventory_sha256,
            approval.acceptance_spec_sha256,verifier.approval_sha256,permit.anchor_sha256,permit.ledger_sha256,
            permit.checkpoint_sha256,permit.journal_sha256))):raise _hold()
    # Full pinned approval, including the independent checkpoint/journal,
    # ledger/anchor, fixture owner identity and bounded fixture timestamps.
    if approval.permit_sha256!=native.digest(asdict(permit)) or verifier.approval_sha256!=_hash(asdict(approval)):raise _hold()
    spec=verifier.acceptance
    if (type(spec) is not AcceptanceSpec or type(spec.version) is not str or spec.version!="fixture_counts_v1"
        or not sc._result_hex(spec.work_id,32) or spec.work_id!=approval.work_id
        or not sc._result_hex(spec.payload_sha256,64) or type(spec.expected) is not tuple
        or not 2<=len(spec.expected)<=8):raise _hold()
    previous=""
    for item in spec.expected:
        if (type(item) is not tuple or len(item)!=2 or type(item[0]) is not str
            or not re.fullmatch(r"[a-z][a-z0-9_]{0,15}",item[0]) or item[0]<=previous
            or not sc._integer(item[1],0,1000000)):raise _hold()
        previous=item[0]
    if native.digest(asdict(spec))!=approval.acceptance_spec_sha256:raise _hold()
    return spec


def _stop(path):
    # Same process and sticky host marker as Slice A; not physical STOP proof.
    import execution_authority
    if execution_authority._STOP.is_set() or stop_signal.requested(path.parent):raise _hold()


def _verify_current(db,owner,permit,verifier,approval,*,qualified):
    spec=_approval(permit,verifier,approval)
    path=native._owner(owner,permit.identity)
    if path!=db.host_path or not db.in_transaction or not db._checked:raise _hold()
    _stop(path)
    db.create_function("nz418_sha",1,native._sha,deterministic=True)
    db.create_function("nz418_record",1,native._record_hash,deterministic=True)
    # Read the actual pinned checkpoint/journal using the existing NZ418
    # validation; this is not the NZ418 history projection or a new ledger.
    m,limits,used,approved,pause,counts,inflight=native._checkpoint(db,permit)
    native._events(db,permit)
    mid=permit.identity.mission_id
    grant=native._grant(db,mid,m,limits,approved)
    control=sc.SecurityControl.in_transaction(db,clock=lambda:permit.now)
    if (grant.revoked or control.status()["stopped"] or control.activity()!=(mid,"autonomous")
        or m["status"]!="running" or pause or inflight is not None
        or not permit.now<approval.expires_at<=m["deadline"]):raise _hold()
    records=host._continuation_rows(db)
    if records is None or any(v["terminal"] is None or v["terminal"]["state"] in ("uncertain","revoked") for v in records.values()):raise _hold()
    v=records.get(approval.execution_id)
    if v is None or (v["qualification"] is not None)!=qualified:raise _hold()
    a=v["admission"];t=v["terminal"]
    cap={"mission":asdict(limits),"grant":{"actions":grant.actions,"calls":grant.calls,"tokens":grant.tokens,"seconds":grant.seconds},"deadline":m["deadline"]}
    if (a["role"]!="delegate" or not sc._integer(a["ordinal"],1,2) or a["mission_id"]!=mid
        or any(getattr(approval,k)!=a[k] for k in ("execution_id","action_id","decision_id","work_id","ordinal"))
        or a["grant_sha256"]!=grant.grant_sha256 or a["original_hard_cap"]!=cap
        or a["payload_sha256"]!=spec.payload_sha256
        or verifier.verifier_id in (a["execution_id"],a["action_id"],a["decision_id"],a["decision_execution_id"])
        or t["state"]!="succeeded" or t["cleanup"]!=1 or t["metrics_complete"] is not True
        or not sc._integer(t["observed_calls"],1,a["reservation"]["calls"])
        or not sc._integer(t["observed_tokens"],1,a["reservation"]["tokens"])
        or approval.admission_sha256!=_hash(a) or approval.terminal_sha256!=_hash(t)
        or approval.result_sha256!=t["result_sha256"] or approval.result_receipt_sha256!=t["result_receipt_sha256"]):raise _hold()
    if any(x["qualification"] is not None and x["qualification"]["qualification_id"]==approval.qualification_id
            and k!=approval.execution_id for k,x in records.items()):raise _hold()
    event=db.execute("SELECT kind,created FROM agent_events WHERE seq=? AND mission=?",(t["terminal_event_seq"],mid)).fetchone()
    if event is None or event[0]!="action_finished" or not event[1]<=permit.now:raise _hold()
    receipt=control.result_receipt(mid,a["execution_id"],a["action_id"],"evidence")
    if _hash(receipt)!=approval.result_receipt_sha256 or receipt["record_sha256"]!=approval.result_sha256:raise _hold()
    q={"version":"partial_v1","qualification_id":approval.qualification_id,"verifier_id":verifier.verifier_id,
        **{k:a[k] for k in ("mission_id","execution_id","action_id","decision_id","work_id","ordinal")},
        "admission_sha256":approval.admission_sha256,"terminal_sha256":approval.terminal_sha256,
        "result_sha256":approval.result_sha256,"result_receipt_sha256":approval.result_receipt_sha256,
        "artifact_inventory_sha256":approval.artifact_inventory_sha256,"acceptance_spec_sha256":approval.acceptance_spec_sha256,
        "verified_checkpoint_sha256":permit.checkpoint_sha256,"verified_journal_sha256":permit.journal_sha256,
        "verified_at":permit.now,"partial":True}
    sc._continuation_partial_record(q,a,t)
    if qualified and v["qualification"]!=q:raise _hold()
    _stop(path)
    return v,receipt,q


def _stamp(st,*,directory):
    # A fixture authority must seal private files/directories before approval.
    # This POSIX mode/identity check is not immunity to same-user/root mutation.
    if (st.st_uid!=os.getuid() or st.st_ino<=0 or
        (not stat.S_ISDIR(st.st_mode) if directory else not stat.S_ISREG(st.st_mode) or st.st_nlink!=1)
        or stat.S_IMODE(st.st_mode)!=(0o500 if directory else 0o400)):raise _hold()
    return (st.st_dev,st.st_ino,st.st_uid,stat.S_IMODE(st.st_mode),st.st_nlink,st.st_size,st.st_mtime_ns,st.st_ctime_ns)


@dataclass(frozen=True,slots=True)
class _ArtifactFence:
    root:Path
    prefix:str
    rootfd:int
    stepsfd:int
    folderfd:int
    descriptors:tuple[int,...]
    workspace_id:tuple[int,int,int]


def _exact_files(receipt):
    prefix="steps/"+receipt["action_id"]
    files=receipt["files"]
    if ([e["path"] for e in files]!=[prefix+"/action.json",prefix+"/result.txt"]
        or any(not 1<=e["size"]<=MAX_ARTIFACT for e in files)):raise _hold()
    return prefix,files


@contextmanager
def _artifact_fence(root,identity,receipt):
    prefix,files=_exact_files(receipt)
    with ExitStack() as stack:
        _,rootfd=stack.enter_context(safe._directory(root))
        _,stepsfd=stack.enter_context(safe._directory(root,("steps",)))
        _,folderfd=stack.enter_context(safe._directory(root,tuple(prefix.split("/"))))
        fds=tuple(stack.enter_context(safe.open_source(root,e["path"])).fileno() for e in files)
        fence=_ArtifactFence(root,prefix,rootfd,stepsfd,folderfd,fds,identity.workspace_id)
        yield fence


def _inventory(fence,receipt):
    prefix,files=_exact_files(receipt)
    if type(fence) is not _ArtifactFence or fence.prefix!=prefix or len(fence.descriptors)!=len(files):raise _hold()
    root=os.fstat(fence.rootfd)
    if ((root.st_dev,root.st_ino,root.st_uid)!=fence.workspace_id or not stat.S_ISDIR(root.st_mode)
        or stat.S_IMODE(root.st_mode)&0o077):raise _hold()
    steps=_stamp(os.fstat(fence.stepsfd),directory=True)
    folder=_stamp(os.fstat(fence.folderfd),directory=True)
    if (_stamp(os.stat("steps",dir_fd=fence.rootfd,follow_symlinks=False),directory=True)!=steps
        or _stamp(os.stat(receipt["action_id"],dir_fd=fence.stepsfd,follow_symlinks=False),directory=True)!=folder
        or folder[:2]!=(receipt["folder_dev"],receipt["folder_ino"])
        or safe.result_folder_identity(fence.root,prefix)!=folder[:2]
        or steps[0]!=root.st_dev or folder[0]!=root.st_dev
        or safe.list_files(fence.root,prefix,depth=0,maximum=2,strict=True)!=[e["path"] for e in files]):raise _hold()
    observed=[]
    for fd,entry in zip(fence.descriptors,files):
        stamp=_stamp(os.fstat(fd),directory=False)
        if (stamp[:2]!=(entry["dev"],entry["ino"]) or stamp[0]!=root.st_dev or stamp[5]!=entry["size"]
            or _stamp(os.stat(entry["path"].split("/")[-1],dir_fd=fence.folderfd,follow_symlinks=False),directory=False)!=stamp):raise _hold()
        observed.append({"entry":entry,"stamp":list(stamp)})
    return {"steps":list(steps),"folder":list(folder),"files":observed}


def _verify_bytes(fence,receipt,approval,spec,admission):
    _stop(fence.root/"studio.sqlite")
    observed=_inventory(fence,receipt)
    if _hash(observed)!=approval.artifact_inventory_sha256:raise _hold()
    raw=[]
    for e in receipt["files"]:
        _stop(fence.root/"studio.sqlite")
        raw.append(safe.read_snapshot(fence.root,e["path"],MAX_ARTIFACT,size=e["size"],digest=e["sha256"],
                                      identity=(e["dev"],e["ino"])))
    _stop(fence.root/"studio.sqlite")
    if _inventory(fence,receipt)!=observed:raise _hold()
    # Exact harmless fixture-only schema. Action marker binds actual admitted
    # identity/digest. Independent expected observations must match a nonempty
    # proper subset; a producer's asserted "partial" flag is never accepted.
    action={"version":"fixture_action_v1",**{k:admission[k] for k in ("execution_id","action_id","work_id","ordinal","payload_sha256")}}
    if raw[0]!=sc._json(action).encode("ascii"):raise _hold()
    result=json.loads(raw[1].decode("ascii"),object_pairs_hook=native._pairs)
    if (type(result) is not dict or set(result)!={"version","action_id","work_id","ordinal","observations"}
        or result["version"]!="fixture_counts_v1" or result["action_id"]!=admission["action_id"]
        or result["work_id"]!=spec.work_id or type(result["ordinal"]) is not int or result["ordinal"]!=admission["ordinal"]
        or sc._json(result).encode("ascii")!=raw[1] or type(result["observations"]) is not list
        or not 1<=len(result["observations"])<len(spec.expected)):raise _hold()
    expected=dict(spec.expected);previous=""
    for item in result["observations"]:
        if (type(item) is not dict or set(item)!={"key","value"} or type(item["key"]) is not str
            or item["key"]<=previous or item["key"] not in expected or type(item["value"]) is not int
            or item["value"]!=expected[item["key"]]):raise _hold()
        previous=item["key"]


@dataclass(frozen=True,slots=True)
class _QualificationWriterScope:
    db:object
    owner:object
    permit:native.FixturePermit
    verifier:FixtureVerifier
    approval:PartialApproval
    fence:_ArtifactFence
    old_raw:str
    new_raw:str


class _OriginalBindingView:
    """Use the SAME host snapshot traversal, replacing only the one old
    continuation cell in its hashing query. Everything else must still hash
    to the old independently pinned ledger; no SQL write or second ledger."""
    def __init__(self,db,eid,old):
        self.db=db;self.eid=eid;self.old=old;self.host_path=db.host_path
    def execute(self,sql,parameters=()):
        rows=self.db.execute(sql,parameters)
        if sql!="SELECT * FROM executions ORDER BY 1":return rows
        names=[r[1] for r in self.db.execute("PRAGMA table_info(executions)")]
        index=names.index("continuation_binding");id_index=names.index("id")
        def original():
            for row in rows:
                if row[id_index]==self.eid:
                    value=list(row);value[index]=self.old;yield tuple(value)
                else:yield row
        return original()


def _commit_check(db,scope,before,after,eid):
    """Called from existing HostConnection commit guard, not a caller callback."""
    if (type(scope) is not _QualificationWriterScope or scope.db is not db
        or type(db) is not host.HostConnection or not db.in_transaction or not db._checked
        or getattr(db,"_continuation_private",None) or getattr(db,"_continuation_transition",None)
        or scope.approval.execution_id!=eid or set(before)!=set(after)
        or any(before[k]!=after[k] for k in before if k!=eid)
        or sc._json(before[eid])!=scope.old_raw or sc._json(after[eid])!=scope.new_raw):raise _hold()
    host._continuation_fixture_check(db,scope.owner,scope.permit,enabled=True)
    v,r,q=_verify_current(db,scope.owner,scope.permit,scope.verifier,scope.approval,qualified=True)
    # Full old anchored ledger must match under substitution of ONLY this
    # one field. No grant/activity/receipt/counter change can accompany it.
    if host.snapshot(_OriginalBindingView(db,eid,scope.old_raw))!=scope.permit.ledger_sha256:raise _hold()
    _verify_bytes(scope.fence,r,scope.approval,scope.verifier.acceptance,v["admission"])
    _stop(db.host_path)


def qualify_fixture(owner,permit,verifier,approval):
    """Append once, exact CAS, no inference/retry. Return only historical digest
    after actual anchored positive readback and independent artifact recheck.
    A published anchor/commit or lost acknowledgment is never repaired.
    """
    try:
        _approval(permit,verifier,approval)
        path=native._owner(owner,permit.identity)
        _stop(path)
        with sc.LAUNCH_GATE,closing(host.connect(path,must_exist=True,timeout=.1)) as db:
            db.execute("PRAGMA foreign_keys=ON");db.execute("BEGIN IMMEDIATE")
            with ExitStack() as stack:
                try:
                    host._continuation_fixture_check(db,owner,permit,enabled=True)
                    v,r,q=_verify_current(db,owner,permit,verifier,approval,qualified=False)
                    fence=stack.enter_context(_artifact_fence(path.parent,permit.identity,r))
                    _verify_bytes(fence,r,approval,verifier.acceptance,v["admission"])
                    old=sc._json(v);new=sc._json({**v,"qualification":q})
                    db._continuation_qualification=_QualificationWriterScope(db,owner,permit,verifier,approval,fence,old,new)
                    _stop(path)
                    changed=db.execute("UPDATE executions SET continuation_binding=? WHERE id=? AND continuation_binding=? AND result_binding=?",
                        (new,approval.execution_id,old,sc._json(r)))
                    if changed.rowcount!=1:raise _hold()
                    expected=host.snapshot(db)
                    db.commit()  # Existing guard revalidates exact scope, pins and bytes.
                except BaseException:
                    if db.in_transaction:db.rollback()
                    raise
                with host.read_transaction(path) as read:
                    if host.snapshot(read)!=expected:raise _hold()
                    current,receipt,confirmed=_verify_current(read,owner,permit,verifier,approval,qualified=True)
                    if sc._json(current)!=new or receipt!=r or confirmed!=q:raise _hold()
                    _verify_bytes(fence,receipt,approval,verifier.acceptance,current["admission"])
                native._owner(owner,permit.identity)
                _verify_bytes(fence,r,approval,verifier.acceptance,v["admission"])
                _stop(path)
                return QualificationReceipt(_hash(q))
    except Exception:
        raise _hold() from None
