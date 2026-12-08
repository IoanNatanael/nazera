"""CLE host reconciliation: explicit trusted-host interface only.

No startup, route, model tool, scheduler, shadow()/ACTIVE wiring or automatic
profile creation imports this module. Actual engine setup/qualification remains
separate. Core owns all epistemic evaluation and SQLite schema 3.
"""
from __future__ import annotations
from contextlib import contextmanager, closing
from contextvars import ContextVar
from dataclasses import asdict
import json
from pathlib import Path
import sqlite3
import threading
import time

import cle_budget as b
import cle_admission_registry as registry
import learning_host as host
from learning_authority_port import EvidenceAuthorityPort, terminal_material, _classified_calculation, material_identity


def _deny(reason):b.deny(reason)


def _fixed_path(paths, context):
    registry.scope(context)
    import storage_paths
    relative=Path(storage_paths.LEARNING_DATABASES['SHADOW'])
    if relative.as_posix()!='learning/shadow.sqlite':_deny('cle_admission_layout_changed')
    expected=paths.profile/relative
    if str(expected)!=context.store_path or expected.resolve()!=expected:_deny('cle_admission_store_denied')
    host._ordinary(expected.parent,directory=True)
    host._ordinary(expected)
    host._no_sidecars(expected)
    return expected


def register_observation(context,request,claim_json):
    """Explicit operator authorization of one immutable observation.

    Registration is not admission, validation or activation. It requires a
    separately prepared fixed SHADOW store; never creates or migrates it.
    No untrusted receipt, artifact path, content or evaluator is accepted.
    """
    import export_guard
    import safe_artifacts
    from experience_journal import ExperienceReader
    from learning_core import contract
    from learning_evidence_adapter import _request_valid
    if context.operation!='admit':_deny('cle_admission_context_denied')
    _request_valid(request)
    if type(claim_json) is not str or len(claim_json.encode('utf8'))>4096:_deny('cle_registry_claim_limit')
    export_guard.checked_record(asdict(request));export_guard.checked_record(json.loads(claim_json))
    authority,engine,_,paths,SC,_,gate=host._runtime()
    _fixed_path(paths,context)
    with authority.operator_session(set(),set(),1,0) as operator:
        def register():
            with engine.conn() as db:
                db.execute('BEGIN IMMEDIATE');SC.in_transaction(db)
                registry.operator_check(db,operator.owner,time.time())
                reader=ExperienceReader(paths.workspace/'studio.sqlite')
                if reader.source_id!=request.source_id:_deny('cle_source_changed')
                exp=reader.get_experience(request.experience_id,revision=request.experience_revision)
                latest=reader.get_experience(request.experience_id,revision=None)
                if exp is None or exp!=latest:_deny('cle_experience_revision_changed')
                contract.validate_experience(exp,request.source_id);export_guard.checked_record(exp)
                mat=terminal_material(db,exp,request.source_id,request.mission_id,request.evidence.id)
                meta=reader.get_evidence(request.evidence.id,revision=request.evidence.revision)
                if meta is None:_deny('cle_evidence_unavailable')
                contract.validate_evidence(meta);export_guard.checked_record(meta)
                if meta.get('access_class')!='metadata_only' or meta.get('integrity_digest')!='sha256:'+mat['sha256']:_deny('cle_evidence_classification_denied')
                raw=safe_artifacts.read_snapshot(paths.workspace/'autonomous'/request.mission_id,mat['path'],4096,digest=mat['sha256'],size=mat['bytes'])
                _classified_calculation(raw)
                if authority.is_stopped():_deny('cle_operation_revoked_or_expired')
                return registry.register(db,operator.owner,context,request,claim_json,material_identity(exp,mat,meta),time.time())
        return authority.operator_mutation(operator,register)


def revoke_observation(context,handle):
    """Durable OFF-safe administrative tombstone, without opening Learning DB.

    This is distinct from the Core append-only revocation. A pending tombstone
    blocks eligibility immediately; no automatic SHADOW activation to propagate.
    Source-grant revocation and Emergency Stop also tombstone via common hooks.
    """
    if context.operation!='revoke':_deny('cle_admission_context_denied')
    authority,engine,_,_,SC,_,_=host._runtime()
    with authority.operator_session(set(),set(),1,0) as operator:
        def revoke():
            with engine.conn() as db:
                db.execute('BEGIN IMMEDIATE');SC.in_transaction(db)
                registry.tombstone(db,operator.owner,context,handle,time.time())
        return authority.operator_mutation(operator,revoke)


class AdmissionSession:
    def __init__(self,db,context,handle,paths,guard,lease=None):
        self._db=db;self._context=context;self._handle=handle;self._paths=paths
        self._guard=guard;self._lease=lease;self._thread=threading.get_ident()
        self._open=True;self._stages=[];self._grant=None;self._checks=0

    def guard(self):
        if not self._open or self._thread!=threading.get_ident() or not self._db.in_transaction:_deny('cle_admission_fence_lost')
        self._guard()
        result=registry.lookup(self._db,self._context,self._handle,administrative=self._context.operation=='revoke')
        if self._context.operation!='revoke':
            from learning_evidence_adapter import _policy_identity
            if result[2].get('policy')!=list(_policy_identity()):_deny('cle_registry_policy_changed')
        return result

    def fast(self):
        try:
            if not self._open:return 1
            import execution_authority as authority
            if authority.is_stopped():return 1
            if self._lease is not None:return self._lease.check_fast()
            return int(time.monotonic()>=self._admin_deadline)
        except Exception:return 1

    def check(self,handle,stage):
        from learning_evidence_adapter import AuthorityDecision
        try:
            if handle!=self._handle:return AuthorityDecision.DENY
            self.guard()
            stages=registry.STAGES[self._context.operation]
            if len(self._stages)>=len(stages) or stage!=stages[len(self._stages)]:return AuthorityDecision.DENY
            if stage=='verify' and self._grant is None:return AuthorityDecision.DENY
            if stage in ('verify','evaluate_gate'):
                if self._checks>=registry.CHECKS[self._context.operation]:return AuthorityDecision.DENY
                self._checks+=1
            self._stages.append(stage)
            return AuthorityDecision.ALLOW
        except Exception:
            return AuthorityDecision.REVOKED if self.fast() else AuthorityDecision.DENY

    def _adapter_guard(self):
        self.guard()
        if not self._stages or self._stages[-1]!='verify':_deny('cle_adapter_stage_denied')

    def resolve(self,handle):
        from learning_core.authorized import AdmissionGrant
        from learning_evidence_adapter import (AuthorizedEvidenceAdapter,Binding,INTERFACE_VERSION,_policy_identity)
        from learning_core import contract
        from experience_journal import ExperienceReader
        if handle!=self._handle or not self._stages or self._stages[-1]!='resolve' or self._grant is not None or self._lease is None:return None
        req,claim,material=self.guard()
        pid,pversion,pdigest,validator=_policy_identity()
        binding=Binding(INTERFACE_VERSION,self._lease.id,req,claim,contract.digest(json.loads(claim)),pid,pversion,pdigest,validator)
        reader=ExperienceReader(self._paths.workspace/'studio.sqlite')
        if reader.source_id!=req.source_id:_deny('cle_source_changed')
        port=EvidenceAuthorityPort(self._lease,binding,fence_db=self._db,fence_guard=self._adapter_guard,expected_material=material)
        adapter=AuthorizedEvidenceAdapter(reader,source_id=req.source_id,lease_id=self._lease.id,authority=port)
        self._grant=AdmissionGrant(adapter,req,claim)
        return self._grant

    def close(self):self._open=False


class AdmissionPort:
    """Exact typed AdmissionPort/AdmissionSession implementation, no activation.

    One immutable handle per bounded scope. Only trusted engine setup may
    bind this port and its guarded store; ACTIVE/retrieve remain denied.
    """
    def __init__(self,context,handle):
        from learning_core.authorized import validate_handle
        validate_handle(handle)
        self._scope=registry.scope(context);self._handle=handle
        self._active=ContextVar('cle_admission_session',default=None)
        self._store=None

    def bind_store(self,existing):
        """Wrap an already initialized store without migrations or creation.

        Trusted setup must already have qualified/registered the store, Core
        baseline and local budget. Not called by product runtime.
        """
        from learning_core import LearningStore
        if type(existing) is not LearningStore or self._store is not None:_deny('cle_admission_store_denied')
        if str(existing.path)!=json.loads(self._scope)['store_path']:_deny('cle_admission_store_denied')
        port=self
        class GuardedStore(LearningStore):
            def __init__(self):raise TypeError('use explicit trusted bind_store')
            @contextmanager
            def transaction(self):
                s=port._current();s.guard()
                with closing(sqlite3.connect(self.path.as_uri()+'?mode=rw',uri=True,timeout=1,isolation_level=None)) as c:
                    c.execute('PRAGMA foreign_keys=ON')
                    c.set_progress_handler(s.fast,1000)
                    if c.execute('PRAGMA user_version').fetchone()!=(3,):_deny('cle_admission_schema_denied')
                    size=c.execute('PRAGMA page_size').fetchone()[0]
                    cap=host.MAX_DB//size
                    if c.execute(f'PRAGMA max_page_count={cap}').fetchone()[0]>cap:_deny('cle_storage_limit')
                    c.execute('BEGIN IMMEDIATE')
                    try:
                        yield c
                        s.guard()
                        if s.fast():_deny('cle_operation_revoked_or_expired')
                        c.commit()
                    except BaseException:
                        c.rollback();raise
            @contextmanager
            def read(self):
                s=port._active.get()
                if s is None:
                    # Core 1.1 calls _learning_allowed before entering its
                    # admission scope. Expose ONLY the existing scope row;
                    # no lesson, evidence or arbitrary query before authority.
                    class ScopeOnly:
                        def __init__(self,connection):self._connection=connection
                        def execute(self,sql,parameters=()):
                            if sql!='SELECT mode,baseline_id FROM learning_scope WHERE singleton=1' or parameters!=():_deny('cle_admission_session_required')
                            return self._connection.execute(sql)
                    host._ordinary(self.path)
                    with closing(sqlite3.connect(self.path.as_uri()+'?mode=ro',uri=True,timeout=1,isolation_level=None)) as c:
                        c.execute('PRAGMA query_only=ON')
                        yield ScopeOnly(c)
                    return
                s.guard()
                with closing(sqlite3.connect(self.path.as_uri()+'?mode=ro',uri=True,timeout=1,isolation_level=None)) as c:
                    c.execute('PRAGMA query_only=ON');c.set_progress_handler(s.fast,1000)
                    c.execute('BEGIN')
                    if c.execute('PRAGMA user_version').fetchone()!=(3,):_deny('cle_admission_schema_denied')
                    yield c
                s.guard()
        wrapped=object.__new__(GuardedStore);wrapped.path=existing.path
        self._store=wrapped
        return wrapped

    def _current(self):
        s=self._active.get()
        if s is None:_deny('cle_admission_session_required')
        return s

    @contextmanager
    def _fence(self,session):
        token=self._active.set(session)
        try:yield session
        finally:
            session.close();self._active.reset(token)

    @contextmanager
    def session(self,context):
        if registry.scope(context)!=self._scope or self._active.get() is not None or self._store is None:_deny('cle_admission_context_denied')
        authority,engine,_,paths,SC,_,gate=host._runtime()
        fixed=_fixed_path(paths,context)
        if self._store.path!=fixed:_deny('cle_admission_store_denied')
        if context.operation=='revoke':
            with self._admin_session(context,authority,engine,paths,SC,gate) as s:yield s
            return
        if context.operation not in registry.CHECKS:_deny('cle_admission_context_denied')
        core_ms=context.duration_ms
        if context.operation=='applicability':
            if core_ms is not None:_deny('cle_admission_duration_denied')
            duration=10_000
        else:
            if type(core_ms) is not int or not 1<=core_ms<=host.MAX_DURATION-2000:_deny('cle_admission_duration_denied')
            duration=max(host.MIN_DURATION,core_ms+2000)
        binding=registry.operation_binding(context,self._handle)
        with host._session('evidence',binding,duration,admission=(context,self._handle)) as lease:
            # Prior charge committed before Core work. No replay path for an
            # evidence verification; retries require a fresh charge.
            if type(lease) is not host._Session:_deny('cle_admission_lease_denied')
            with host._bounded_gate(gate,lease.deadline_mono),engine.conn() as db:
                db.execute('BEGIN IMMEDIATE');SC.in_transaction(db)
                def guard():
                    amount=lease._check(db)
                    if amount['checks']!=registry.CHECKS[context.operation] or amount['milliseconds']!=duration:_deny('cle_admission_charge_denied')
                    current=host._runtime()[3]
                    if (current.profile,current.workspace)!=(paths.profile,paths.workspace):_deny('cle_profile_changed')
                s=AdmissionSession(db,context,self._handle,paths,guard,lease)
                s.guard();lease.mark_effect()
                with self._fence(s):
                    yield s
                    s.guard()
                    # Session accounting receipt, NOT a Core epistemic result.
                    result={'operation':lease.id,'request_id':lease.request_id,'mode':'OFF','purpose':context.operation,'stages':list(s._stages),'checks_reserved':registry.CHECKS[context.operation],'checks_attempted':s._checks}
                    b.commit_request(db,lease.id,result)
            host._status_for(lease.id,last_result={'operation':lease.id,'purpose':context.operation,'state':'COMMITTED','checks_reserved':registry.CHECKS[context.operation]})

    @contextmanager
    def _admin_session(self,context,authority,engine,paths,SC,gate):
        if context.duration_ms is not None:_deny('cle_admission_duration_denied')
        deadline=time.monotonic()+10
        with authority.operator_session(set(),set(),1,0) as operator:
            with host._bounded_gate(gate,deadline),engine.conn() as db:
                db.execute('BEGIN IMMEDIATE');SC.in_transaction(db)
                def guard():
                    if authority.is_stopped() or time.monotonic()>=deadline:_deny('cle_operation_revoked_or_expired')
                    registry.operator_check(db,operator.owner,time.time())
                s=AdmissionSession(db,context,self._handle,paths,guard)
                s._admin_deadline=deadline;s.guard()
                with self._fence(s):
                    yield s
                    s.guard()
                    # Clear pending only after observing the actual immutable
                    # Core revocation revision, not merely a callback return.
                    from learning_core import contract
                    with self._store.read() as c:
                        rows=c.execute("SELECT id,body,digest FROM evidence WHERE rev=2 AND json_extract(body,'$.authorized_observation.handle')=?",(self._handle,)).fetchall()
                        if len(rows)==1:
                            ident,raw,expected=rows[0];body=json.loads(raw)
                            if (contract.digest(body)==expected and body.get('id')==ident and body.get('revision')==2
                                    and body.get('authorized_observation',{}).get('state')=='revoked'
                                    and c.execute('SELECT MAX(rev) FROM evidence WHERE id=?',(ident,)).fetchone()==(2,)):
                                db.execute('UPDATE cle_observation SET propagation_pending=0 WHERE handle=? AND revoked=1',(self._handle,))
