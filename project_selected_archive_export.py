"""One host-only synthetic archive export across the actual selected C seam."""
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from io import BytesIO
import os
import stat
import sys
import threading
import time

import project_archive_shelf as shelf
import project_pump_input as api
import project_pump_input_ready as ready
import project_pump_ready_run as lane
import project_pump_ready_history as history
import project_pump_ready_history_http as http
import project_mission_execution as execution
import project_mission_handoff as hand
import security_state as host
import execution_authority as authority
import restricted_policy

need=shelf.need

@dataclass(frozen=True,slots=True)
class CreationLabels:
    project: str=field(repr=False)
    conversation: str=field(repr=False)
    project_label: str='Atlas'
    conversation_label: str='Same name'

@dataclass(frozen=True,slots=True)
class SyntheticSecrets:
    """Independent harness binds this exact method to the real original guard.

    Never arm ordinary credential discovery or change the guard here.
    """
    values: tuple=field(repr=False)
    def known_secrets(self):return set(self.values)

@dataclass(frozen=True,slots=True)
class ArchiveExportApproval:
    original: http.Binding=field(repr=False)
    labels: CreationLabels=field(repr=False)
    package: shelf.PackagePin
    stage: shelf.DirectorySlot=field(repr=False)
    guard: SyntheticSecrets=field(repr=False)
    export_id: str=field(repr=False)
    pid: int
    expires_ns: int
    # Independently supplied same selected original pin/lease/DB identity and
    # terminal anchor; retain exact pointers rather than serializing them.
    identity: object=field(repr=False)
    lease: object=field(repr=False)
    terminal: history.TerminalPublication=field(repr=False)
    witness: object=field(repr=False)
    pair: host.SnapshotPair=field(repr=False)
    raw_anchor: bytes=field(repr=False)

class ArchiveExportOwner(ABC):
    def __init__(self,p):self._approval=p
    @abstractmethod
    def observe_export(self):...

@dataclass(frozen=True,slots=True)
class ArchiveResult:
    status: str
    operational_authority: bool=False
    package: shelf.PackagePin|None=None

_LOCK=threading.Lock()
_SLOTS={} # strong non-evicting per process, one attempt per original pin
_IDS=set()


def _shape(owner,p,project,conversation,mid):
    need(type(p) is ArchiveExportApproval and type(p.original) is http.Binding
         and type(p.original.permit) is history.HistoryPermit and type(p.terminal) is history.TerminalPublication)
    t=p.terminal;x=t.envelope.proof;b=p.original;ctx=t.context;pin=b.pin;c=x.claim
    need(all(type(v) is str for v in (project,conversation,mid)) and
         (project,conversation,mid)==(c.project_id,c.conversation_id,c.mission_id))
    need(isinstance(owner,ArchiveExportOwner) and owner._approval is p and not isinstance(owner,
         (history.HistoryOwner,execution.Owner,execution.RunOwner,execution.PumpArtifactReadOwner,
          lane.ReadyRunReadOwner,hand.Owner,api.InputSlotOwner,api.InputReadOwner,api.InputSaveOwner,
          host.PumpBootstrapOwner,host.PumpEnableOwner,hand.goal.GoalFixtureOwner)))
    old=x.permit; prior=(b.owner,ctx.owner,t.envelope.reader,t.envelope.binding.owner,
          old.bridge.slot.owner,old.bridge.reader,old.bridge.new_reader,old.bridge.writer,
          x.context.owner,old.approval.goal.owner,pin._pump_owner,x.enable_proof[1])
    need(all(owner is not o for o in prior) and b.permit.terminal is t and ctx.pin is pin
         and p.identity is t.identity is pin.identity and p.lease is ctx.store._lease
         and p.witness is t.witness and p.pair is t.pair and p.raw_anchor is t.raw
         and type(p.labels) is CreationLabels and (p.labels.project,p.labels.conversation)==(project,conversation)
         and (p.labels.project_label,p.labels.conversation_label)==('Atlas','Same name')
         and type(c.saved_revision) is int and c.saved_revision==1 and p.package.diameter_um==x.binding.approval.parameters.diameter_um
         and type(p.guard) is SyntheticSecrets and type(p.guard.values) is tuple
         and len(p.guard.values)<=32 and all(type(v) is str and 0<len(v)<=512 for v in p.guard.values)
         and type(p.pid) is int and p.pid==os.getpid() and shelf.hexstr(p.export_id,32) and p.export_id!='0'*32
         and p.export_id not in (b.permit.original.read_id,c.approval_id,c.mission_id,t.envelope.run.consent_id,t.envelope.binding.approval.consent_id)
         and shelf._expiry(p.expires_ns) and p.expires_ns<=b.permit.original.expires_ns)
    shelf.pin_shape(p.package);shelf.slot_shape(p.stage)
    # Stage must be distinct from original profile/workspace/project roots; the
    # independently provisioned synthetic directory is not a request path.
    root=p.stage.root;private=(p.identity.database,p.identity.workspace,p.identity.profile)
    for value in private:
        base=str(value);need(os.path.commonpath((root,base)) not in (root,base))
    return ctx,c


def _pure(owner,p,ctx):
    t=p.terminal;pin=ctx.pin;b=p.original;app=sys.modules.get('app')
    need(app is not None and owner._approval is p and p.pid==os.getpid() and shelf._expiry(p.expires_ns)
         and not authority._STOP.is_set() and not pin._failed and pin.mode==2 and not app._closing
         and restricted_policy.RESTRICTED_SESSION is True and restricted_policy.OFFLINE_DEMO is False
         and app.OFFLINE_DEMO is False and app._session_token==b.permit.original.original.session.token
         and not getattr(b.permit.original.original.session,'closing',True)
         and ctx.phase=='PAUSED_NO_FURTHER_DISPATCH' and ctx.pair is p.pair and ctx.raw is p.raw_anchor
         and ctx.witness is p.witness and ctx.store._lease is p.lease and pin.identity is p.identity
         and not ctx.observing and ctx.ticket is None and ctx.writer is None)
    guard=getattr(app,'export_guard',None);method=getattr(guard,'known_secrets',None)
    need(guard is sys.modules.get('export_guard') and getattr(method,'__self__',None) is p.guard
         and getattr(method,'__func__',None) is SyntheticSecrets.known_secrets)
    with api._LOCK:
        need(http._BOUND.get(b.server) is b and history._TERMINALS.get(pin) is t
             and ready._registered_locked(t.envelope.proof.context) and http.registered_locked(t.envelope.proof.context,b.owner,b.permit)
             and pin not in history._ACTIVE and pin not in execution._HISTORICAL_PUMP
             and pin not in execution._RUNS and pin not in execution._PUMP_PENDING and not lane._READS.get(pin))
    return app


def _current(owner,p,ctx,c):
    _pure(owner,p,ctx)
    b=p.original;t=p.terminal
    history._shape(b.owner,b.permit,c.project_id,c.conversation_id,c.mission_id)
    history._structural(t,registered=True)
    with lane.callback_guard(ctx.pin):
        seen=owner.observe_export()
        need(type(seen) is ArchiveExportApproval and seen is not p and seen==p and
             all(getattr(seen,k) is getattr(p,k) for k in ('original','labels','package','stage','guard','identity','lease','terminal','witness','pair','raw_anchor')))
    history._structural(t,registered=True)
    return _pure(owner,p,ctx)


class _BoundedBuffer(BytesIO):
    def write(self,data):
        need(type(data) is bytes and self.tell()+len(data)<=32768)
        return super().write(data)

class _MemoryWire:
    def __init__(self,raw):self.input=BytesIO(raw);self.sent=_BoundedBuffer()
    def settimeout(self,n):need(type(n) in (float,int) and 0<n<=5)
    def recv(self,n):return self.input.read(n)
    def sendall(self,b):self.sent.write(b)


def _get(app,b,c,name):
    # No injected response callback, no socket construction; actual original
    # exact Handler receives one canonical paired GET using its existing seam.
    path=f'/api/projects/{c.project_id}/conversations/{c.conversation_id}/missions/{c.mission_id}/pump-result'
    if name!='terminal.json':need(name in shelf.NAMES[1:]);path+='/artifacts/'+name
    token=b.permit.original.original.session.token
    need(type(token) is str and token.isascii() and 0<len(token)<=128 and '\r' not in token and '\n' not in token)
    wire=f'GET {path} HTTP/1.1\r\nHost: localhost:{app.PORT}\r\nX-Studio-Token: {token}\r\n\r\n'.encode('ascii')
    h=app.Handler.__new__(app.Handler);h.request=_MemoryWire(wire);h.rfile=h.request.input;h.wfile=_BoundedBuffer()
    h.server=b.server;h.client_address=('127.0.0.1',1);h.close_connection=True
    h.handle_one_request()
    raw=h.request.sent.getvalue()+h.wfile.getvalue();head,body=raw.split(b'\r\n\r\n',1)
    lines=head.split(b'\r\n');need(lines[0].split(b' ',2)[1]==b'200')
    headers={}
    for line in lines[1:]:
        k,v=line.split(b': ',1);k=k.lower();need(k not in headers);headers[k]=v
    mime='application/json; charset=utf-8' if name=='terminal.json' else http.MIME[name]
    need(headers.get(b'content-type')==mime.encode('ascii') and headers.get(b'content-length')==str(len(body)).encode('ascii')
         and headers.get(b'cache-control')==b'no-store' and headers.get(b'x-content-type-options')==b'nosniff'
         and headers.get(b'referrer-policy')==b'no-referrer' and not any(k in headers for k in (b'content-encoding',b'transfer-encoding',b'location')))
    if name!='terminal.json':
        need(headers.get(b'content-disposition')==f'attachment; filename="{name}"'.encode('ascii')
             and headers.get(b'content-security-policy')==app.DOWNLOAD_CSP.encode('ascii'))
    else:need(b'content-disposition' not in headers and headers.get(b'content-security-policy')==app.PAGE_CSP.encode('ascii'))
    return body


def _stage(p,raw,deadline):
    with shelf.pinned_dir(p.stage) as (d,check):
        shelf.inventory(d,())
        f=os.open(shelf.FILE,os.O_RDWR|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW|os.O_NONBLOCK,0o600,dir_fd=d)
        try:
            st=os.fstat(f);need(stat.S_ISREG(st.st_mode) and st.st_nlink==1 and st.st_uid==os.geteuid()
                                and st.st_dev==p.stage.chain[-1][0] and st.st_mode==stat.S_IFREG|0o600 and st.st_size==0)
            before=(st.st_dev,st.st_ino);pos=0
            while pos<len(raw):
                need(time.monotonic()<deadline and not authority._STOP.is_set())
                n=os.write(f,raw[pos:]);need(type(n) is int and 0<n<=len(raw)-pos);pos+=n
            os.fsync(f);os.lseek(f,0,os.SEEK_SET)
            identity=shelf.leaf_identity(os.fstat(f));need(identity[:2]==before and identity[4:6]==(1,len(raw)))
            need(shelf.read_leaf(f,identity)==raw);os.fsync(d)
            check();shelf.inventory(d,(shelf.FILE,));need(shelf.leaf_identity(os.stat(shelf.FILE,dir_fd=d,follow_symlinks=False))==identity)
        finally:os.close(f)
    return identity


def export(owner,p,project,conversation,mid):
    """One attempt, exact binding. No retry/repair on any ambiguous loss."""
    ctx=None;spent=False;staged=False
    try:
        ctx,c=_shape(owner,p,project,conversation,mid)
        _pure(owner,p,ctx)
        with _LOCK:
            need(ctx.pin not in _SLOTS and p.export_id not in _IDS and len(_SLOTS)<32)
            _SLOTS[ctx.pin]='SPENT';_IDS.add(p.export_id);spent=True
        _current(owner,p,ctx,c)
        # Check stage custody before acquiring content; no mutation at this point.
        with shelf.pinned_dir(p.stage) as (d,check):shelf.inventory(d,());check()
        # Actual five distinct positive original GETs including original response fence.
        bodies=[]
        for name,m in zip(shelf.NAMES,p.package.members,strict=True):
            app=_current(owner,p,ctx,c);body=_get(app,p.original,c,name)
            need((len(body),shelf.sha(body))==(m.size,m.digest));bodies.append(body)
            _current(owner,p,ctx,c)
        bodies=tuple(bodies);raw=shelf.pack(p.package,bodies);_,term,v=shelf.verified(p.package,raw)
        need(v['goal_sha256']==c.draft_sha256)
        q=p.original.permit.original
        extras=tuple(set(p.guard.values+(project,conversation,mid,q.read_id,q.execution_id,q.action_id,
                     c.approval_id,q.execution_binding.approval.consent_id,q.original.session.token)))
        shelf.literal_guard(raw,bodies,extras)
        _current(owner,p,ctx,c);staged=True
        deadline=time.monotonic()+5
        identity=_stage(p,raw,deadline)
        _current(owner,p,ctx,c)
        # One more actual checked C terminal, after guard + successful stage close;
        # no additional download, no producer, no SQL outside original C.
        proof=history.terminal(p.original.owner,p.original.permit,project,conversation,mid)
        cap=http.Capture(p.original,None,q.original.session.token)
        need(proof is not None and http.shared.encoded(proof,cap)==bodies[0])
        _current(owner,p,ctx,c)
        with shelf.pinned_dir(p.stage) as (d,check):
            shelf.inventory(d,(shelf.FILE,));check();need(shelf.leaf_identity(os.stat(shelf.FILE,dir_fd=d,follow_symlinks=False))==identity)
        _pure(owner,p,ctx);need(time.monotonic()<deadline)
        with _LOCK:
            need(_SLOTS.get(ctx.pin)=='SPENT' and owner._approval is p and not authority._STOP.is_set())
            _SLOTS[ctx.pin]='EXPORTED'
        return ArchiveResult('ARCHIVE_EXPORTED_SYNTHETIC',False,p.package)
    except Exception:
        if spent:
            with _LOCK:_SLOTS[ctx.pin]='QUARANTINED' if staged else 'SPENT_HOLD'
        return ArchiveResult('ARCHIVE_UNCERTAIN' if staged else 'HOLD_ARCHIVE_EXPORT')
