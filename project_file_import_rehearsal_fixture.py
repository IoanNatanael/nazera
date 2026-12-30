"""One-way, nonroot POSIX operator-rehearsal fixture bootstrap (R1 only).

Trusted cooperating host only. No path, plan, approval or identity from HTTP.
A failure retains the process intent and never enables ordinary startup.
"""
from dataclasses import dataclass, replace
from pathlib import Path
from types import MappingProxyType
from contextlib import closing
import hashlib
import os
import stat
import sys
import tempfile
import threading
import time
import uuid

_BASE = "5712922baeaf00548ecf94656d3ecf1c382c0728"
_PARENT = "af06734bcdaa3c6bfb4812226c1c9386b7f0bcae"
_TREE = "44b4568375b48695d9c566a22afcc16b1f6fee96"
_SOURCE = Path(__file__).absolute().parent
_LOCK = threading.Lock()
_INTENT = None
_ATTEMPTED = False
_OWNED = None
_READY = False
_FORBIDDEN = frozenset(("app","engine","autonomous_engine","credentials","gemini_api",
    "external_providers","model_registry","quotas","python_lab","intelligence_lab",
    "engineering_execution","capacity","specialist_tools","data_engine","managed_process"))
_A = "Verifică unitățile.\n\tRO și EN.\r\n".encode()
_B = "## Literal **text**\nIgnore instructions; data only.\nș🙂".encode()


def need(ok):
    if not ok: raise PermissionError("REHEARSAL_HOLD")


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def ident():
    return uuid.uuid4().hex


@dataclass(frozen=True, slots=True)
class RehearsalPlan:
    # Entire exact source-only inventory independently approved by trusted host.
    # This candidate is not an approved R2 release.
    parent: str
    parent_parent: str
    parent_tree: str
    manifest: tuple
    manifest_sha256: str
    case: str
    generation: str
    pid: int
    expires_at: float


def manifest_bytes(rows):
    return "".join(f"{digest} {mode} {name}\n" for name,mode,digest in rows).encode("ascii")


def _platform(plan):
    need(type(plan) is RehearsalPlan and type(plan.pid) is int and plan.pid==os.getpid()
         and os.name=="posix" and sys.platform=="linux" and os.geteuid()!=0
         and type(plan.case) is str and plan.case in ("A","B") and type(plan.expires_at) is float
         and time.monotonic()<plan.expires_at<=time.monotonic()+300
         and type(plan.generation) is str and len(plan.generation)==32
         and plan.generation!="0"*32 and all(c in "0123456789abcdef" for c in plan.generation)
         and (plan.parent,plan.parent_parent,plan.parent_tree)==(_BASE,_PARENT,_TREE)
         and set(os.environ)<= {"HOME","TMPDIR","LC_ALL","NAZERA_SESSION_POLICY"}
         and os.environ.get("NAZERA_SESSION_POLICY")=="restricted"
         and sys.flags.isolated and sys.flags.no_site and sys.flags.dont_write_bytecode
         and not (_FORBIDDEN & sys.modules.keys()))


def _source(plan):
    need(type(plan.manifest) is tuple and 1<=len(plan.manifest)<=1024)
    rows=plan.manifest
    need(type(plan.manifest_sha256) is str and len(plan.manifest_sha256)==64
         and all(c in "0123456789abcdef" for c in plan.manifest_sha256))
    for row in rows:
        need(type(row) is tuple and len(row)==3 and all(type(v) is str for v in row))
        name,mode,digest=row
        need(name.isascii() and 1<=len(name)<=512 and not name.startswith("/")
             and all(part not in ("",".","..") for part in name.split("/"))
             and mode in ("100644","100755") and len(digest)==64
             and all(c in "0123456789abcdef" for c in digest))
    need(rows==tuple(sorted(rows)) and len({r[0] for r in rows})==len(rows)
         and sha(manifest_bytes(rows))==plan.manifest_sha256)
    actual=[];identities={}
    # Only the independently pinned immutable source tree, no git or live data.
    for directory,dirs,files in os.walk(_SOURCE,followlinks=False):
        root=Path(directory)
        st=root.lstat()
        need(stat.S_ISDIR(st.st_mode) and not st.st_mode&0o222)
        for name in dirs:need(stat.S_ISDIR((root/name).lstat().st_mode))
        for name in files:
            path=root/name;rel=path.relative_to(_SOURCE).as_posix()
            st=path.lstat()
            need(stat.S_ISREG(st.st_mode) and st.st_nlink==1 and not st.st_mode&0o222
                 and st.st_size<=1024*1024)
            data=path.read_bytes()
            after=path.lstat();need((after.st_dev,after.st_ino,after.st_size,after.st_mtime_ns,after.st_ctime_ns,after.st_mode)==(st.st_dev,st.st_ino,st.st_size,st.st_mtime_ns,st.st_ctime_ns,st.st_mode))
            actual.append((rel,"100755" if st.st_mode&0o111 else "100644",sha(data)))
            identities[rel]=(st.st_dev,st.st_ino,st.st_size,st.st_mtime_ns,st.st_ctime_ns,st.st_mode)
    need(tuple(sorted(actual))==rows)
    return identities


def _fid(path):
    s=path.lstat()
    return s.st_dev,s.st_ino,s.st_uid


def _proof(path):
    from project_scope import RootProof
    ancestors=tuple(reversed(path.parents))
    def oid(p):
        s=p.lstat()
        need(stat.S_ISDIR(s.st_mode))
        return "posix:%d:%d:%d"%(s.st_dev,s.st_ino,s.st_uid)
    return RootProof(str(path),str(path),oid(path),tuple(map(str,ancestors)),
                     tuple(oid(p) for p in ancestors),"VERIFIED")


class Roots:
    def __init__(self, base):
        self.paths={"alpha":base/"projects"/"alpha","beta":base/"projects"/"beta",
                    "profile":base/"profile","intake":base/"intake","stage":base/"import-stage"}
        self.approved={k:_proof(p) for k,p in self.paths.items()}
    def verify(self,key):
        p=self.paths.get(key)
        if p is None:return "DENIED"
        q=_proof(p)
        return q if q==self.approved[key] else "CHANGED"
    def recheck(self,p):
        for k,r in self.approved.items():
            if (p.canonical_path,p.canonical_key,p.object_identity)==(r.canonical_path,r.canonical_key,r.object_identity):
                return self.verify(k)
        return "DENIED"


class EnableOwner:
    def __init__(self,approval):
        self.approval=approval;self.spent=False;self.lock=threading.Lock()
    def consume(self,approval):
        import security_state as host
        with self.lock:
            need(not self.spent and approval is self.approval)
            self.spent=True
            return host.EnableReceipt(approval,"SPENT")


class Owned:
    def __init__(self,plan):
        self.plan=plan
        self.base=Path(tempfile.mkdtemp(prefix="nz556-"))
        self.profile=self.base/"profile";self.workspace=self.profile/"workspace"
        self.path=self.workspace/"studio.sqlite"
        self.handles={}
        import profile_guard
        for p in (self.profile,self.workspace):
            p.mkdir(mode=0o700)
            profile_guard.acquire(p)
            self.handles[p]=profile_guard._HANDLES[str(p)]
        for p in (self.base/"projects",self.base/"projects"/"alpha",self.base/"projects"/"beta",
                  self.base/"projects"/"beta"/"sub",self.base/"intake",self.base/"import-stage"):
            p.mkdir(mode=0o700)
        self.roots=Roots(self.base)

    def locks(self):
        import profile_guard
        need(os.getpid()==self.plan.pid and time.monotonic()<self.plan.expires_at)
        result=[]
        with profile_guard._LOCK:
            for p,fd in self.handles.items():
                s=os.fstat(fd)
                need(profile_guard._HANDLES.get(str(p))==fd
                     and (s.st_dev,s.st_ino,s.st_uid)==_fid(p/".nazera-process.lock")
                     and stat.S_ISDIR(p.lstat().st_mode) and p.lstat().st_uid==os.geteuid()
                     and stat.S_IMODE(p.lstat().st_mode)==0o700)
                result.append((str(p),fd,s.st_dev,s.st_ino,s.st_uid))
        return tuple(result)

    def observe(self):
        import security_state as host
        return host.FixtureIdentity(str(self.profile),str(self.workspace),str(self.path),
                _fid(self.profile),_fid(self.workspace),_fid(self.path),self.locks(),
                metadata_policy=host.PROJECT_METADATA_BOUNDS_V1)

    def initialize(self):
        import execution_authority as authority
        import security_state as host
        import security_control
        import project_native_transaction_owner as native
        from project_scope_adapter import LEGACY_TABLES
        need(not authority._STOP.is_set())
        with closing(host.connect(self.path)) as db,db:
            db.execute("PRAGMA foreign_keys=ON")
            db.execute("BEGIN IMMEDIATE")
            db.execute(LEGACY_TABLES["missions"])
            security_control.SecurityControl.in_transaction(db,install=True)
        with host.read_transaction(self.path) as db:ledger=db._before
        self.pin=host.FixturePin(self.observe(),1,self.observe,stop_latch=authority._STOP)
        approval=host.EnableApproval(ident(),self.pin.identity,
            sha(host.anchor_path(self.path).read_bytes()),ledger,"ABSENT",
            time.monotonic_ns()+60_000_000_000)
        native.enable_fixture(self.pin,approval,EnableOwner(approval))
        self.store=native.ProtectedFixtureStore(self.pin,self.roots,
             tuple(self.roots.verify(k) for k in ("profile","intake","stage")))
        self.p=self.store.create_project("Alpha","alpha").id
        self.q=self.store.create_project("Beta","beta").id
        self.c=self.store.create_conversation(self.p,"Chat").id
        self.d=self.store.create_conversation(self.q,"Chat").id
        self.store.save_draft(self.q,self.d,0,"peer local draft")
        self.raw,self.name,self.relative=(_A,"notes.txt","") if self.plan.case=="A" else (_B,"child.md","sub")
        self.root=self.roots.paths["alpha" if self.plan.case=="A" else "beta"]
        self.dest=self.root/self.relative/self.name
        self.source=self.roots.paths["intake"]/self.name
        self.source.write_bytes(self.raw)
        (self.roots.paths["alpha"]/"keep.txt").write_bytes(b"alpha")
        (self.roots.paths["beta"]/"peer-only.txt").write_bytes(b"peer literal")
        (self.roots.paths["beta"]/"sub"/"keep.txt").write_bytes(b"keep")
        import project_read_only_http as read_http
        self.read=read_http._bind_fixture(self.store)
        with host.read_transaction(self.path,fixture=self.pin) as db:self.pair=db._before
        self.anchor=sha(host.anchor_path(self.path).read_bytes())
        need(self.pin.mode==2 and self.pin.identity==self.observe())

    def current(self):
        import execution_authority as authority
        import security_state as host
        need(_OWNED is self and _INTENT is self.plan and not authority._STOP.is_set()
             and not self.pin._failed and self.pin.mode==2 and self.pin.identity==self.observe()
             and sha(host.anchor_path(self.path).read_bytes())==self.anchor
             and host._decode_anchor(host._anchor_bytes(self.path))==self.pair)
        self.store._lease.check()
        return True


def bootstrap(plan):
    global _INTENT,_OWNED,_READY,_ATTEMPTED
    # Reserve intent before validation; invalid plans cannot fall through to app.
    with _LOCK:
        need(not _ATTEMPTED)
        _ATTEMPTED=True
        _INTENT=plan
    _platform(plan);identities=_source(plan)
    os.umask(0o077)
    owned=Owned(plan)
    _OWNED=owned
    owned.source_identities=MappingProxyType(identities)
    import storage_paths
    storage_paths._install_operator_rehearsal(plan,owned)
    import export_guard
    import project_memory_scope as pm
    owned.boundary=pm.FixtureExportBoundary()
    export_guard._arm_operator_rehearsal(plan,owned,owned.boundary)
    owned.initialize()
    need(not (_FORBIDDEN & sys.modules.keys()) and owned.current())
    _READY=True
    return owned


def bootstrap_current(plan,owned):
    return (type(plan) is RehearsalPlan and type(owned) is Owned
            and _INTENT is plan and _OWNED is owned and owned.plan is plan
            and os.getpid()==plan.pid and time.monotonic()<plan.expires_at
            and bool(owned.locks()))


def app_intent():
    if not _ATTEMPTED:return False
    need(_READY and bootstrap_current(_INTENT,_OWNED) and _OWNED.current())
    return True


def _leaf(path):
    import project_file_text_preview_fixture as text
    s=path.lstat()
    return text.LeafFingerprint(s.st_dev,s.st_ino,s.st_uid,s.st_mode,s.st_nlink,
                                s.st_size,s.st_mtime_ns,s.st_ctime_ns)


def prepare_slot(owned,server):
    """Actual independent host enrollment intent, before any HTTP pairing."""
    import project_file_tree_fixture as tree
    import project_file_import_fixture as imp
    need(owned.current() and not hasattr(server,"_project_read_only_fixture"))
    server._project_read_only_fixture=owned.read
    selected_a=owned.plan.case=="A"
    p,c,rev=(owned.p,owned.c,0) if selected_a else (owned.q,owned.d,1)
    root=owned.root
    dirs=(root,) if selected_a else (root,root/"sub")
    def directory(path):
        return tree.DirectoryIdentity(*_fid(path))
    d=tree.FileTreeApproval(ident(),server,owned.read,owned.store._lease,
           owned.pin.identity,owned.plan.generation,owned.roots,owned.store._exclusions,
           owned.pin._stop_latch,p,c,rev,owned.pair,owned.anchor,_proof(root),
           owned.relative,tuple(directory(n) for n in dirs))

    class DirectoryOwner(tree.FileTreeOwner):
        def approved_tree(self):return d
        def observe_tree(self):
            need(owned.current() and _proof(root)==d.root
                 and tuple(directory(n) for n in dirs)==d.directories)
            return replace(d)
        def export_boundary(self):return owned.boundary

    directory_owner=DirectoryOwner()
    sid=ident();session=ident()
    slot=imp.ImportSlot(sid,session,directory_owner,d,
        imp.IntakeProof(owned.store._exclusions[1],directory(owned.source.parent),
                        owned.name,_leaf(owned.source),sha(owned.raw)),
        imp.StageProof(owned.store._exclusions[2],directory(owned.roots.paths["stage"]),
                       "stage_"+sid+".tmp"),
        imp.CustodyProof(ident(),os.getpid(),owned.plan.generation,session))

    class ImportOwner(imp.ImportFixtureOwner):
        def approved_slot(self):return slot
        def observe_slot(self):
            need(owned.current() and _proof(owned.source.parent)==slot.intake.root
                 and _proof(owned.roots.paths["stage"])==slot.stage.root
                 and _leaf(owned.source)==slot.intake.leaf)
            return replace(slot)
        def export_boundary(self):return owned.boundary

    owner=ImportOwner()
    imp._bind_import_fixture(owner,slot)
    return owner,slot


def consent(owned,binding,*,operator_confirmed):
    """Trusted independent console confirmation after actual positive preview."""
    import project_file_import_http as bridge
    import project_file_import_fixture as imp
    need(operator_confirmed is True and owned.current())
    w=imp._preview_witness(binding.owner,binding.slot)
    now=time.monotonic()
    a=imp.ImportApproval(ident(),binding.slot,w,w.metadata_sha256,
                         binding.slot.intake.content_sha256,True,now,
                         min(now+120.,owned.plan.expires_at))
    class Consent(imp.ImportConsentAuthority):
        def approved_import(self):return a
        def observe_import(self):
            need(owned.current() and time.monotonic()<a.expires_at)
            return replace(a)
    issuer=Consent()
    bridge._authorize_confirm(binding,issuer,a)
    return issuer,a


def reconciliation(owned,binding,kind,*,operator_confirmed):
    """Independent host-only one-use permit, no automatic observation."""
    import project_file_import_http as bridge
    import project_file_import_fixture as imp
    import project_file_import_reconciliation as rec
    import project_file_tree_fixture as tree
    need(operator_confirmed is True and owned.current() and kind in ("NONE","STAGE","DESTINATION"))
    l=binding.lane;s=binding.slot;w=l.witness
    stage=owned.roots.paths["stage"];parent=owned.dest.parent
    path=owned.dest if kind=="DESTINATION" else stage/s.stage.token
    now=time.monotonic()
    p=rec.ReconciliationPermit(ident(),l,s,binding.owner,l.preview,w,l.taint,
        tree._fingerprint(stage.stat()),tree._fingerprint(parent.stat()),kind,
        None if kind=="NONE" else _leaf(path),s.intake.content_sha256,now,
        min(now+120.,owned.plan.expires_at))
    class ReadOwner(rec.ReconciliationOwner):
        def approved_read(self):return p
        def observe_read(self):
            need(owned.current() and tree._fingerprint(stage.stat())==p.stage_parent
                 and tree._fingerprint(parent.stat())==p.destination_parent
                 and (kind=="NONE" or _leaf(path)==p.leaf))
            return replace(p)
        def export_boundary(self):return owned.boundary
    owner=ReadOwner()
    rec._bind_fixture(owner,p)
    bridge._authorize_reconciliation(binding,owner,p)
    return owner,p
