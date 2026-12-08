"""Trusted Learning Host Adapter, CLE-I2/I4. No automatic activation.

OBSERVE is an explicit, bounded, one-page host operation. The shared ledger is
its authority, not a boolean idle attestation. No inference, scheduling,
retrieval, candidate generation or epistemic promotion exists here.
"""
from __future__ import annotations
from contextlib import contextmanager, closing
from dataclasses import dataclass, field
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import stat
import threading
import time
import uuid

import cle_budget as budget

MAX_DB = 32*1024*1024
MAX_JOURNAL = 64*1024*1024
MAX_EVENTS = 100_000
MAX_BACKUPS = 4
MAX_PAGE = 100
MAX_DURATION = 60_000
MIN_DURATION = 4_000

_STATUS_LOCK=threading.RLock()
_STATUS={'mode':'OFF','running':False,'shadow':'BLOCKED','active':'UNAVAILABLE','last_operation':None,'last_result':None}


def status():
    """Volatile, read-only status. OFF never opens the producer or Learning DB."""
    with _STATUS_LOCK:
        return json.loads(json.dumps(_STATUS))


def _status(**changes):
    with _STATUS_LOCK:
        _STATUS.update(changes)


def _deny(reason):
    budget.deny(reason)


def _runtime():
    import execution_authority as authority
    import engine
    import autonomous_engine
    import storage_paths
    import profile_guard
    from security_control import SecurityControl, MissionGrant, LAUNCH_GATE
    paths=storage_paths.session_paths()
    # Also recheck the PID even if the storage session was already cached.
    profile_guard.acquire(paths.profile)
    profile_guard.acquire(paths.workspace)
    return authority,engine,autonomous_engine,paths,SecurityControl,MissionGrant,LAUNCH_GATE


def _ordinary(path, *, directory=False, missing=False):
    try:
        s=path.lstat()
    except FileNotFoundError:
        if missing:return False
        raise
    if (stat.S_ISLNK(s.st_mode) or getattr(s,'st_file_attributes',0)&getattr(stat,'FILE_ATTRIBUTE_REPARSE_POINT',0x400)
            or (not stat.S_ISDIR(s.st_mode) if directory else (not stat.S_ISREG(s.st_mode) or s.st_nlink!=1))):
        _deny('cle_unsafe_storage_path')
    return True


def _directory(root, name, *, create=False):
    _ordinary(root,directory=True)
    path=root/name
    if not _ordinary(path,directory=True,missing=True):
        if not create:return path
        path.mkdir(mode=0o700)
        _ordinary(path,directory=True)
    return path


def _no_sidecars(path):
    for suffix in ('-wal','-shm','-journal'):
        sidecar=Path(str(path)+suffix)
        if sidecar.exists() or sidecar.is_symlink():
            _deny('cle_database_requires_reconciliation')


def _file_digest(path):
    _ordinary(path)
    _no_sidecars(path)
    h=hashlib.sha256(); size=0
    with path.open('rb') as f:
        before=os.fstat(f.fileno())
        if before.st_size<=0 or before.st_size>MAX_DB:_deny('cle_storage_limit')
        while chunk:=f.read(64*1024):
            size+=len(chunk)
            if size>MAX_DB:_deny('cle_storage_limit')
            h.update(chunk)
        after=os.fstat(f.fileno())
    if (size!=before.st_size or before.st_size!=after.st_size or before.st_mtime_ns!=after.st_mtime_ns
            or before.st_ino!=after.st_ino or after.st_nlink!=1):_deny('cle_database_changed')
    return h.hexdigest()


def _source_checkpoint(path, source, prior=None, guard=lambda:None):
    """Consumer treats cursor as opaque. Independently hash bounded journal prefix.

    This is a rollback/change check for cooperating hosts, not external attestation.
    A coordinated restore of old data and old anchors remains outside its guarantee.
    """
    _ordinary(path)
    h=hashlib.sha256(); head=0; size=0; matched=prior is None
    if prior and prior[0]==0:matched=prior[1]==h.hexdigest()
    with closing(sqlite3.connect(path.as_uri()+'?mode=ro',uri=True,timeout=1)) as c:
        c.execute('PRAGMA query_only=ON');c.execute('BEGIN')
        row=c.execute('SELECT source_id,schema_version FROM agent_journal_meta WHERE singleton=1').fetchone()
        if row!=(source,'1.0'):_deny('cle_source_changed')
        for n,row in enumerate(c.execute('SELECT seq,mission,created,kind,payload FROM agent_events ORDER BY seq'),1):
            if n>MAX_EVENTS:_deny('cle_journal_limit')
            if n%128==0:guard()
            seq=row[0]
            if type(seq) is not int or seq<=head:_deny('cle_journal_sequence')
            raw=budget.canonical(list(row)).encode('ascii')+b'\n'
            size+=len(raw)
            if size>MAX_JOURNAL:_deny('cle_journal_limit')
            h.update(raw);head=seq
            if prior and head==prior[0]:matched=h.hexdigest()==prior[1]
        if not matched:_deny('cle_source_checkpoint_mismatch')
    guard()
    return head,h.hexdigest()


def _core_inventory(path):
    _file_digest(path)
    with closing(sqlite3.connect(path.as_uri()+'?mode=ro',uri=True,timeout=1)) as c:
        c.execute('PRAGMA query_only=ON')
        if (c.execute('PRAGMA user_version').fetchone()!=(3,) or c.execute('PRAGMA quick_check').fetchall()!=[('ok',)]
                or c.execute('PRAGMA foreign_key_check').fetchone() is not None
                or c.execute("SELECT value FROM meta WHERE name='format'").fetchone()!=('nazera.learning',)):
            _deny('cle_database_invalid')
        for table in ('lesson','opportunity','decision','learning_scope','baseline'):
            if c.execute(f'SELECT 1 FROM {table} LIMIT 1').fetchone():_deny('cle_observe_scope_invalid')
        counts={t:c.execute(f'SELECT COUNT(*) FROM {t}').fetchone()[0] for t in ('experience','evidence','reservation')}
        sources=c.execute('SELECT source,cursor FROM cursors ORDER BY source').fetchall()
        if len(sources)>1:_deny('cle_source_changed')
    return counts,sources


def _check_idle(db, ledger):
    if ledger.activity() is not None:_deny('activity_busy')
    tables={r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    for table in ('missions','agent_missions'):
        if table in tables and any(json.loads(r[0])['status'] in ('running','planning') for r in db.execute('SELECT payload FROM '+table)):
            _deny('activity_busy')


def configure_envelope(*, total, execution, learning, deadline):
    """Trusted operator-only setup; no HTTP/model endpoint, no automatic budget.

    One explicit epoch per profile, with no reset/rollover. Do not configure a
    production profile before acceptance. Existing operator authority serializes
    setup. No LearningStore/ExperienceReader opened here.
    """
    authority,engine,_,paths,SC,_,gate=_runtime()
    with authority.operator_session(set(),set(),1,0) as session:
        def install():
            with engine.conn() as db:
                db.execute('BEGIN IMMEDIATE')
                ledger=SC.in_transaction(db)
                if ledger.activity()!=(session.owner,'operator') or authority.is_stopped():_deny('cle_setup_denied')
                return budget.activate(db,total=total,execution=execution,learning=learning,deadline=deadline)
        return authority.operator_mutation(session,install)


@contextmanager
def _bounded_gate(gate, deadline):
    remaining=deadline-time.monotonic()
    if remaining<=0 or not gate.acquire(timeout=remaining):_deny('cle_operation_revoked_or_expired')
    try:yield
    finally:gate.release()


@dataclass(frozen=True)
class _Session:
    owner: str
    id: str
    purpose: str
    binding: str
    duration_ms: int
    deadline_mono: float
    profile: Path
    workspace: Path
    request_id: str = ''
    effect: list = field(default_factory=lambda:[False], compare=False, repr=False)
    slot_kind: str = 'shadow'
    consumer_lease: object = None
    consumer_request: object = None

    def mark_effect(self):
        # Conservative boundary: subsequent error cannot prove absence.
        self.effect[0]=True

    def _check(self, db):
        import execution_authority as authority
        if authority.is_stopped() or time.monotonic()>=self.deadline_mono:_deny('cle_operation_revoked_or_expired')
        return budget.check_operation(db,self.id,self.owner,self.purpose,self.binding,time.time(),**({'slot_kind':self.slot_kind} if self.slot_kind!='shadow' else {}))

    def guard(self):
        authority,engine,_,paths,SC,_,gate=_runtime()
        if (paths.profile,paths.workspace)!=(self.profile,self.workspace):_deny('cle_profile_changed')
        with _bounded_gate(gate,self.deadline_mono),engine.conn() as db:
            db.execute('BEGIN IMMEDIATE');SC.in_transaction(db)
            return self._check(db)

    def check_fast(self):
        # Used only as a progress/cancellation check inside a local SQLite call.
        import execution_authority as authority
        return int(authority.is_stopped() or time.monotonic()>=self.deadline_mono)


@dataclass(frozen=True)
class _Replay:
    report: dict


def _status_for(ident, **changes):
    with _STATUS_LOCK:
        if _STATUS['last_operation']==ident:
            _STATUS.update(changes)


@contextmanager
def _session(purpose, binding, duration_ms, request_id=None, *, admission=None, consumer=None):
    if type(duration_ms) is not int or not MIN_DURATION<=duration_ms<=MAX_DURATION:_deny('cle_invalid_duration')
    if request_id is None:request_id=uuid.uuid4().hex
    if type(request_id) is not str or not budget.HEX32.fullmatch(request_id):_deny('cle_invalid_request_id')
    if consumer is not None:
        import cle_active_profile as active
        active.require_active_harness()
        if (type(consumer) is not dict or set(consumer)!={'mission_id','payload_digest','invocation_digest'} or purpose!='evidence' or not admission or admission[0].mode!='ACTIVE' or admission[0].operation!='consume_recheck' or consumer['invocation_digest']!=admission[2]):_deny('cle_active_consumer_denied')
    elif admission and admission[0].operation=='consume_recheck':_deny('cle_active_consumer_required')
    authority,engine,ae,paths,SC,Grant,gate=_runtime()
    if authority.current() is not None:_deny('cle_admission_denied')
    owner='learning:'+uuid.uuid4().hex
    if not budget.HEX64.fullmatch(binding):_deny('cle_invalid_binding')
    started=time.monotonic()
    replay=None;ident=None;consumer_lease=None;consumer_request=None
    slot_kind='operator' if consumer is not None else 'shadow'
    with _bounded_gate(gate,started+duration_ms/1000):
        with engine.conn() as db:
            db.execute('BEGIN IMMEDIATE')
            ledger=SC.in_transaction(db)
            if time.monotonic()>=started+duration_ms/1000:_deny('cle_operation_revoked_or_expired')
            replay=budget.request_record(db,request_id,purpose,binding)
            if replay is None:
                if authority.is_stopped() or engine.ACTIVE or ae.ACTIVE:_deny('activity_busy')
                _check_idle(db,ledger)
                info=budget.envelope(db)
                if info is None:_deny('cle_global_envelope_required')
                now=time.time()
                if now+duration_ms/1000>info[4]:_deny('cle_global_deadline')
                ledger.register_grant(Grant(owner,frozenset({'calculate'}) if consumer is not None else frozenset(),frozenset(),1,0,0,
                                            (duration_ms+999)//1000,now+duration_ms/1000,frozenset({'LOCAL'})))
                ledger.acquire_activity(owner,slot_kind)
                if admission is None:
                    ident=budget.operation(db,owner,purpose,binding,budget.vector(actions=1,milliseconds=duration_ms),now)
                else:
                    from cle_admission_registry import reserve,CHECKS
                    if len(admission)==2:context,handle=admission;invocation=None
                    elif len(admission)==3:context,handle,invocation=admission
                    else:_deny('cle_admission_context_denied')
                    if purpose!='evidence':_deny('cle_admission_context_denied')
                    ident=reserve(db,owner,context,handle,binding,budget.vector(actions=1,checks=CHECKS[context.operation],milliseconds=duration_ms),now,invocation=invocation)
                if consumer is not None:
                    from security_control import ExecutionRequest
                    consumer_request=ExecutionRequest.create(owner,'calculate',{'cle_consumer':consumer,'learning_operation':ident},seconds=1)
                    consumer_lease=ledger.reserve(consumer_request)
                budget.bind_request(db,request_id,ident)
        if replay is None:
            authority._OPERATOR_OWNERS.add(owner)
            _status(mode='OBSERVE' if purpose=='observe' else 'OFF',running=True,last_operation=ident,
                    last_result={'operation':ident,'purpose':purpose,'state':'RESERVED'})
    if replay is not None:
        yield _Replay(replay)
        return
    session=_Session(owner,ident,purpose,binding,duration_ms,started+duration_ms/1000,paths.profile,paths.workspace,request_id,slot_kind=slot_kind,consumer_lease=consumer_lease,consumer_request=consumer_request)
    try:
        with _bounded_gate(gate,session.deadline_mono),engine.conn() as db:
            db.execute('BEGIN IMMEDIATE');SC.in_transaction(db)
            if session.check_fast():_deny('cle_operation_revoked_or_expired')
            budget.check_operation(db,ident,owner,purpose,binding,time.time(),states=('RESERVED',),**({'slot_kind':slot_kind} if slot_kind!='shadow' else {}))
            db.execute("UPDATE cle_operation SET state='ADMITTED' WHERE id=? AND state='RESERVED'",(ident,))
        _status_for(ident,last_result={'operation':ident,'purpose':purpose,'state':'ADMITTED'})
        yield session
    finally:
        state='UNCERTAIN';receipt=None
        try:
            with gate,engine.conn() as db:
                db.execute('BEGIN IMMEDIATE');ledger=SC.in_transaction(db)
                row=db.execute('SELECT state FROM cle_operation WHERE id=?',(ident,)).fetchone()
                if row is None:_deny('cle_operation_missing')
                state=row[0]
                if state=='COMMITTED':receipt=budget.request_record(db,request_id,purpose,binding)
                if state in ('RESERVED','ADMITTED'):
                    state='UNCERTAIN' if session.effect[0] else 'CANCELLED'
                    db.execute("UPDATE cle_operation SET state=? WHERE id=? AND state IN ('RESERVED','ADMITTED')",(state,ident))
                ledger.interrupt_mission(owner)
                ledger.release_activity(owner)
                db.execute('UPDATE grants SET revoked=1 WHERE mission=?',(owner,))
        except BaseException:
            state='UNCERTAIN'
            raise
        finally:
            authority._OPERATOR_OWNERS.discard(owner)
            if state=='COMMITTED' and receipt is not None:
                summary={'operation':ident,'purpose':purpose,'state':'COMMITTED','reserved_milliseconds':duration_ms}
                for key in ('counts','checks_reserved'):
                    if key in receipt:summary[key]=receipt[key]
                _status_for(ident,mode='OFF',running=False,last_result=summary)
            else:
                _status_for(ident,mode='OFF',running=False,last_result={'operation':ident,'purpose':purpose,'state':state})


def _profile(session, *, restore=False):
    """Resolve fixed profile only after durable admission; never adopt stray DBs."""
    from experience_journal import ExperienceReader
    import engine
    from security_control import LAUNCH_GATE,SecurityControl
    session.guard()
    source_path=session.workspace/'studio.sqlite'
    _ordinary(source_path)
    try:
        reader=ExperienceReader(source_path)
    except sqlite3.Error:
        _deny('cle_source_unavailable')
    if not budget.HEX32.fullmatch(reader.source_id):_deny('cle_source_invalid')
    with LAUNCH_GATE,engine.conn() as db:
        db.execute('BEGIN IMMEDIATE');SecurityControl.in_transaction(db);session._check(db)
        existing=db.execute('SELECT source,head_seq,head_digest,database_digest FROM cle_profile WHERE singleton=1').fetchone()
        existing=tuple(existing) if existing else None
    if existing is not None and existing[0]!=reader.source_id:_deny('cle_source_changed')
    prior=existing[1:3] if existing else None
    checkpoint=_source_checkpoint(source_path,reader.source_id,prior,session.guard)
    import storage_paths
    relative=Path(storage_paths.LEARNING_DATABASES['OBSERVE'])
    if relative.as_posix()!='learning/observe.sqlite':_deny('cle_profile_layout_changed')
    directory=_directory(session.profile,relative.parts[0],create=existing is None and not restore)
    path=directory/relative.name
    exists=_ordinary(path,missing=True)
    _no_sidecars(path)
    if existing is None:
        if exists or restore:_deny('cle_unregistered_database')
    elif not exists:
        if not restore:_deny('cle_database_missing')
    elif restore or _file_digest(path)!=existing[3]:
        _deny('cle_database_reconciliation_required')
    if exists:
        _,sources=_core_inventory(path)
        if any(s[0]!=reader.source_id for s in sources):_deny('cle_source_changed')
    return reader,path,existing,checkpoint


def _finish(session, reader, path, prior, checkpoint, result, *, restore=False, backup=None):
    import engine
    from security_control import SecurityControl,LAUNCH_GATE,POLICY
    actual=_source_checkpoint(reader.path,reader.source_id,checkpoint,session.guard)
    if actual!=checkpoint:_deny('cle_source_changed_during_operation')
    file_hash=_file_digest(path)
    counts,sources=_core_inventory(path)
    if any(s[0]!=reader.source_id for s in sources):_deny('cle_source_changed')
    with LAUNCH_GATE,engine.conn() as db:
        db.execute('BEGIN IMMEDIATE');SecurityControl.in_transaction(db);session._check(db)
        # BEGIN IMMEDIATE prevents the producer from changing while the final
        # prefix is checked. Do not open a nested authority transaction.
        if _source_checkpoint(reader.path,reader.source_id,checkpoint,lambda:session._check(db))!=checkpoint:
            _deny('cle_source_changed_during_operation')
        previous=db.execute('SELECT source,head_seq,head_digest,database_digest FROM cle_profile WHERE singleton=1').fetchone()
        if (tuple(previous) if previous else None)!=prior:_deny('cle_profile_changed')
        # Preserve the last imported journal checkpoint for backup/restore.
        head,head_hash=checkpoint if session.purpose=='observe' else prior[1:3]
        db.execute('INSERT INTO cle_profile VALUES(1,?,?,?,?) ON CONFLICT(singleton) DO UPDATE SET head_seq=excluded.head_seq,head_digest=excluded.head_digest,database_digest=excluded.database_digest',
                   (reader.source_id,head,head_hash,file_hash))
        if backup:
            # Hash current authority/budget metadata, not raw credentials/artifacts.
            import security_state
            authority_digest=budget.digest({'security':security_state.snapshot(db),'budget':budget.usage(db)})
            db.execute('INSERT INTO cle_backup VALUES(?,?,?,?,?,?,?,?)',(backup[0],reader.source_id,head,head_hash,file_hash,backup[1],POLICY.identity,authority_digest))
        report={**result,'counts':counts,'checkpoint':head,'operation':session.id,'request_id':session.request_id,'mode':'OFF'}
        budget.commit_request(db,session.id,report)
    _status_for(session.id,last_result={'operation':session.id,'purpose':session.purpose,'state':'COMMITTED','counts':counts,'reserved_milliseconds':session.duration_ms})
    return report


def _guarded_core(session, path, reader, limit, core_ms):
    """Core remains byte-identical. Host guards the existing transaction/API.

    No generated code can choose a reader/store/provider or call this boundary.
    """
    from learning_core import LearningStore,LearningEngine,Mode,budget as core_budget
    import engine
    import export_guard
    from security_control import LAUNCH_GATE,SecurityControl

    class Store(LearningStore):
        @contextmanager
        def transaction(self):
            session.guard()
            with closing(sqlite3.connect(self.path,timeout=1,isolation_level=None)) as c:
                c.execute('PRAGMA foreign_keys=ON')
                page_size=c.execute('PRAGMA page_size').fetchone()[0]
                cap=MAX_DB//page_size
                if c.execute(f'PRAGMA max_page_count={cap}').fetchone()[0]>cap:_deny('cle_storage_limit')
                c.set_progress_handler(session.check_fast,1000)
                c.execute('BEGIN IMMEDIATE')
                try:
                    yield c
                    # The existing launch/revoke gate serializes commit admission.
                    # No network/inference or long host task runs under this gate.
                    with LAUNCH_GATE:
                        session.guard()
                        if session.check_fast():_deny('cle_operation_revoked_or_expired')
                        c.commit()
                except BaseException:
                    c.rollback();raise
        @contextmanager
        def read(self):
            session.guard()
            with super().read() as c:
                c.set_progress_handler(session.check_fast,1000)
                yield c
            session.guard()

    class Observer(LearningEngine):
        def _reserve(self,purpose,request):
            if purpose!='ingest' or request!={'milliseconds':core_ms}:_deny('cle_observe_only')
            session.guard()
            result=super()._reserve(purpose,request)
            with LAUNCH_GATE,engine.conn() as db:
                db.execute('BEGIN IMMEDIATE');SecurityControl.in_transaction(db);session._check(db)
                n=db.execute("UPDATE cle_operation SET core_reservation=? WHERE id=? AND state='ADMITTED' AND core_reservation IS NULL",(result['id'],session.id)).rowcount
                if n!=1:_deny('cle_core_reservation_replay')
            return result
        def _check_deadline(self,reservation):
            session.guard();super()._check_deadline(reservation)

    class Reader:
        source_id=reader.source_id
        def read_after(self,cursor=None,limit=100):
            session.guard()
            page=reader.read_after(cursor,limit)
            export_guard.checked_record(page)
            session.guard();return page
        def get_evidence(self,evidence_id,revision=1):
            session.guard()
            item=reader.get_evidence(evidence_id,revision)
            export_guard.checked_record(item)
            session.guard();return item

    store=Store(path)
    allocation={'milliseconds':core_ms}
    # One local reservation underneath one prior global charge. Local amounts
    # are not added a second time to the aggregate. Deadline is shorter than
    # the enclosing host operation to account for setup/finalization overhead.
    session.guard()
    remaining=session.deadline_mono-time.monotonic()
    if remaining<=core_ms/1000:_deny('cle_insufficient_time')
    core_budget.initialize(store,session.id,total=allocation,execution_reserved={},learning=allocation,deadline=time.time()+remaining)
    observer=Observer(store,mode=Mode.OBSERVE,budget_id=session.id)
    count=observer.ingest(Reader(),limit=limit,duration_ms=core_ms)
    session.guard()
    return count


def observe(*, limit=MAX_PAGE,duration_ms=20_000,request_id=None):
    """Trusted explicit operator call, not a model tool or scheduled action."""
    if type(limit) is not int or not 1<=limit<=MAX_PAGE:_deny('cle_invalid_page_limit')
    binding=budget.digest({'operation':'observe','limit':limit,'duration_ms':duration_ms})
    with _session('observe',binding,duration_ms,request_id) as session:
        if isinstance(session,_Replay):return session.report
        reader,path,prior,checkpoint=_profile(session)
        session.mark_effect()
        imported=_guarded_core(session,path,reader,limit,duration_ms//2)
        return _finish(session,reader,path,prior,checkpoint,{'imported':imported})


def backup(*,duration_ms=20_000,request_id=None):
    """SQLite backup of OBSERVE only, never raw mission/credential backup."""
    binding=budget.digest({'operation':'backup','duration_ms':duration_ms})
    with _session('backup',binding,duration_ms,request_id) as session:
        if isinstance(session,_Replay):return session.report
        reader,path,prior,checkpoint=_profile(session)
        if prior is None:_deny('cle_database_missing')
        directory=_directory(path.parent,'backups',create=True)
        if len(list(directory.iterdir()))>=MAX_BACKUPS:_deny('cle_backup_storage_limit')
        ident=uuid.uuid4().hex;target=directory/(ident+'.sqlite')
        session.mark_effect()
        with target.open('xb'):pass
        with closing(sqlite3.connect(path.as_uri()+'?mode=ro',uri=True,timeout=1)) as src,closing(sqlite3.connect(target,timeout=1)) as dst:
            def progress(*_):session.guard()
            src.backup(dst,pages=64,progress=progress,sleep=.01)
        with target.open('r+b') as f:os.fsync(f.fileno())
        h=_file_digest(target);_core_inventory(target)
        return _finish(session,reader,path,prior,checkpoint,{'backup_id':ident},backup=(ident,h))


def restore(backup_id, *, duration_ms=20_000,request_id=None):
    """Restore only the exact current checkpoint into a MISSING observe DB.

    Never rolls back global budgets, security state, journal or old history.
    Existing destination, mismatched source or unresolved operation blocks.
    """
    if not isinstance(backup_id,str) or not budget.HEX32.fullmatch(backup_id):_deny('cle_invalid_backup_id')
    binding=budget.digest({'operation':'restore','backup':backup_id,'duration_ms':duration_ms})
    with _session('restore',binding,duration_ms,request_id) as session:
        if isinstance(session,_Replay):return session.report
        import engine
        from security_control import SecurityControl,LAUNCH_GATE,POLICY
        reader,path,prior,checkpoint=_profile(session,restore=True)
        with LAUNCH_GATE,engine.conn() as db:
            db.execute('BEGIN IMMEDIATE');SecurityControl.in_transaction(db);session._check(db)
            record=db.execute('SELECT source,head_seq,head_digest,original_digest,backup_digest,policy FROM cle_backup WHERE id=?',(backup_id,)).fetchone()
        if record is None or tuple(record[:4])!=prior or record[5]!=POLICY.identity:_deny('cle_backup_not_current')
        source=_directory(path.parent,'backups')/(backup_id+'.sqlite')
        if _file_digest(source)!=record[4]:_deny('cle_backup_integrity')
        _core_inventory(source)
        session.guard()
        # Exclusive destination; a partial copy after a crash is deliberately
        # not removed/replaced automatically, and the admission stays uncertain.
        session.mark_effect()
        with source.open('rb') as src,path.open('xb') as dst:
            while chunk:=src.read(64*1024):
                session.guard();dst.write(chunk)
            dst.flush();os.fsync(dst.fileno())
        if os.name!='nt':
            fd=os.open(path.parent,os.O_RDONLY|os.O_DIRECTORY)
            try:os.fsync(fd)
            finally:os.close(fd)
        if _file_digest(path)!=record[4]:_deny('cle_restore_integrity')
        return _finish(session,reader,path,prior,checkpoint,{'restored_backup':backup_id},restore=True)


def audit_summary():
    """Explicit trusted audit; no Learning DB, payload or secret is opened."""
    authority,engine,_,paths,SC,_,gate=_runtime()
    with gate,engine.conn() as db:
        db.execute('BEGIN IMMEDIATE');SC.in_transaction(db)
        info=budget.usage(db)
        if info is None:return {'configured':False,'mode':'OFF'}
        # Do not expose owner IDs, raw bindings, artifact paths or contents.
        states=dict(db.execute('SELECT state,COUNT(*) FROM cle_operation GROUP BY state'))
        checkpoint=db.execute('SELECT head_seq FROM cle_profile WHERE singleton=1').fetchone()
        pending=db.execute('SELECT COUNT(*) FROM cle_observation WHERE propagation_pending=1').fetchone()[0]
        return {'configured':True,'mode':status()['mode'],'budget':info,'operations':states,'revocations_pending':pending,
                'checkpoint':checkpoint[0] if checkpoint else None,'reconciliation_required':budget.unresolved(db)}


@dataclass(frozen=True)
class ShadowPlan:
    """Inert post-mission plan for review; does not create a lease or database."""
    mission_id: str
    baseline_id: str
    page_limit: int
    extraction_limit: int
    validation_limit: int
    duration_ms: int
    state: str='BLOCKED'


def prepare_shadow_plan(mission_id, baseline_id, *, page_limit=100,
                        extraction_limit=10, validation_limit=20, duration_ms=60_000):
    if (not isinstance(mission_id,str) or not budget.HEX32.fullmatch(mission_id)
            or not isinstance(baseline_id,str) or not 1<=len(baseline_id)<=128
            or any(ord(c)<32 for c in baseline_id)
            or type(page_limit) is not int or not 1<=page_limit<=100
            or type(extraction_limit) is not int or not 1<=extraction_limit<=10
            or type(validation_limit) is not int or not 1<=validation_limit<=20
            or type(duration_ms) is not int or not MIN_DURATION<=duration_ms<=MAX_DURATION):
        _deny('cle_shadow_plan_invalid')
    # No read, scheduler, process_batch, allocation or authority is implied.
    return ShadowPlan(mission_id,baseline_id,page_limit,extraction_limit,validation_limit,duration_ms)


def shadow(*args,**kwargs):
    """Explicit hard stop; CLE-I3 reconciliation and Project Control required."""
    _deny('cle_shadow_not_authorized')
