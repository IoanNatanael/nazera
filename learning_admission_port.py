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
import cle_shadow_profile as profile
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
    profile.require_active_harness()
    authority,engine,_,paths,SC,_,gate=host._runtime()
    profile.require_harness(paths)
    _fixed_path(paths,context)
    with authority.operator_session(set(),set(),1,0) as operator:
        def register():
            with engine.conn() as db:
                db.execute('BEGIN IMMEDIATE');SC.in_transaction(db)
                def guard():
                    registry.operator_check(db,operator.owner,time.time())
                    if authority.is_stopped():_deny('cle_operation_revoked_or_expired')
                manifest,_,_=profile.verify(db,paths,json.loads(registry.scope(context)),guard)
                if manifest['source']!=request.source_id:_deny('cle_source_changed')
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
                guard()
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
        if self._context.operation=='ingest':return None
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
        if self._context.operation=='ingest':return None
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
    """Explicit synthetic-only port. A harness owns the outer common fence.

    Core's exact session(context) borrows that fence once. The result is
    captured before the common transaction commits. Direct engine calls outside
    the harness cannot enter a protected session or write the guarded store.
    """
    def __init__(self,context,handle):
        from learning_core.authorized import validate_handle
        profile.require_active_harness()
        if context.operation=='ingest':
            if handle is not None:_deny('cle_admission_context_denied')
        else:validate_handle(handle)
        self._scope=registry.scope(context);self._handle=handle;self._initial_operation=context.operation
        self._active=ContextVar('cle_admission_session',default=None)
        self._bootstrap=ContextVar('cle_admission_bootstrap',default=False)
        self._store=None;self._engine=None

    def _wrap(self,path):
        from learning_core import LearningStore,authorized
        port=self
        class GuardedStore(LearningStore):
            def __init__(self):raise TypeError('use explicit trusted adoption')
            def bind_learning_scope(self,mode,baseline_id):
                # Constructor must validate a preexisting, anchored scope;
                # it must not write or silently adopt a legacy DB.
                if not port._bootstrap.get() or (mode,baseline_id)!=('SHADOW',json.loads(port._scope)['baseline_id']):_deny('cle_admission_scope_denied')
                with self.read() as c:
                    if c.execute('SELECT mode,baseline_id FROM learning_scope WHERE singleton=1').fetchone()!=(mode,baseline_id):_deny('cle_admission_scope_denied')
            @contextmanager
            def transaction(self):
                s=port._current();s.guard()
                profile.verify(s._db,s._paths,json.loads(port._scope),s.guard,allow_expired=s._context.operation=='revoke')
                if s._context.operation=='applicability':_deny('cle_shadow_read_only_operation')
                with closing(sqlite3.connect(self.path.as_uri()+'?mode=rw',uri=True,timeout=1,isolation_level=None)) as c:
                    c.execute('PRAGMA foreign_keys=ON');c.set_progress_handler(s.fast,1000)
                    if c.execute('PRAGMA user_version').fetchone()!=(3,):_deny('cle_admission_schema_denied')
                    size=c.execute('PRAGMA page_size').fetchone()[0]
                    cap=host.MAX_DB//size
                    if c.execute(f'PRAGMA max_page_count={cap}').fetchone()[0]>cap:_deny('cle_storage_limit')
                    c.execute('BEGIN IMMEDIATE')
                    try:
                        authorized.require_journal_history(c)
                        yield c
                        s.guard()
                        if s.fast():_deny('cle_operation_revoked_or_expired')
                        # Verify local reservation identity before commit, not
                        # by guessing a last row after releasing the fence.
                        from learning_core.budget import amounts
                        rows=c.execute('SELECT id,budget_id,amounts,purpose FROM reservation').fetchall()
                        after={}
                        for rid,bid,raw,purpose in rows:
                            if bid!=s._context.budget_id:_deny('cle_shadow_reservation_invalid')
                            after[rid]=(amounts(json.loads(raw)),purpose)
                        linked=profile.reconcile_reservation(s._db,s._lease.id if s._lease else None,s._context,s._before_reservations,after)
                        if profile.expected_reservation(s._context) is not None and linked is None:_deny('cle_shadow_reservation_missing')
                        if s.fast():_deny('cle_operation_revoked_or_expired')
                        if s._lease:s._lease.mark_effect()
                        c.commit()
                    except BaseException:
                        c.rollback();raise
                s._manifest,s._inventory=profile.advance(s._db,s._paths,json.loads(port._scope),s._manifest,s.guard,allow_expired=s._context.operation=='revoke')
            @contextmanager
            def read(self):
                s=port._active.get()
                if s is None:
                    # No data access outside the guarded operation, except the
                    # exact constructor's two SELECTs under verified bootstrap.
                    if not port._bootstrap.get():_deny('cle_admission_session_required')
                    class ScopeOnly:
                        def __init__(self,connection):self._connection=connection
                        def execute(self,sql,parameters=()):
                            allowed=(sql=='SELECT mode,baseline_id FROM learning_scope WHERE singleton=1' and parameters==()) or (sql=='SELECT body,digest FROM baseline WHERE id=?' and parameters==(json.loads(port._scope)['baseline_id'],))
                            if not allowed:_deny('cle_admission_session_required')
                            return self._connection.execute(sql,parameters)
                    host._ordinary(self.path)
                    with closing(sqlite3.connect(self.path.as_uri()+'?mode=ro',uri=True,timeout=1,isolation_level=None)) as c:
                        c.execute('PRAGMA query_only=ON');c.execute('BEGIN')
                        authorized.require_journal_history(c)
                        yield ScopeOnly(c)
                    return
                s.guard()
                profile.verify(s._db,s._paths,json.loads(port._scope),s.guard,allow_expired=s._context.operation=='revoke')
                with closing(sqlite3.connect(self.path.as_uri()+'?mode=ro',uri=True,timeout=1,isolation_level=None)) as c:
                    c.execute('PRAGMA query_only=ON');c.set_progress_handler(s.fast,1000);c.execute('BEGIN')
                    if c.execute('PRAGMA user_version').fetchone()!=(3,):_deny('cle_admission_schema_denied')
                    authorized.require_journal_history(c)
                    yield c
                s.guard()
        wrapped=object.__new__(GuardedStore);wrapped.path=path
        return wrapped

    def adopt_engine(self):
        """Only construct an engine with the real port and verified store."""
        from learning_core import LearningEngine,Mode
        profile.require_semantic_contract()
        if self._store is not None:_deny('cle_admission_store_denied')
        profile.require_active_harness()
        authority,engine,_,paths,SC,_,gate=host._runtime()
        scope=json.loads(self._scope);profile.require_harness(paths)
        deadline=time.monotonic()+10
        with host._bounded_gate(gate,deadline),engine.conn() as db:
            db.execute('BEGIN IMMEDIATE');ledger=SC.in_transaction(db)
            if authority.current() is not None:_deny('cle_admission_denied')
            host._check_idle(db,ledger)
            def guard():
                if authority.is_stopped() or time.monotonic()>=deadline:_deny('cle_operation_revoked_or_expired')
            guard();profile.verify(db,paths,scope,guard,allow_expired=self._initial_operation=='revoke')
            self._store=self._wrap(Path(scope['store_path']))
            token=self._bootstrap.set(True)
            try:
                self._engine=LearningEngine(self._store,mode=Mode.SHADOW,budget_id=scope['budget_id'],baseline_id=scope['baseline_id'],isolated_experiment=True,admission_port=self)
            except BaseException:
                self._store=None;raise
            finally:self._bootstrap.reset(token)
            guard();return self._engine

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
        # Exactly one Core borrow of the outer fence, no nested execution.
        s=self._current()
        if context!=s._context or s._borrowed or context.operation=='ingest':_deny('cle_admission_context_denied')
        s._borrowed=True;s.guard()
        yield s
        s.guard()

    def _invocation(self,context,key,application):
        from learning_core import contract
        if context.operation in ('validate','applicability'):
            if type(key) is not tuple or len(key)!=2:_deny('cle_admission_invocation_denied')
            contract.identifier(key[0]);contract.revision(key[1])
        elif context.operation=='revoke':
            if key is not None:contract.identifier(key)
        elif key is not None:_deny('cle_admission_invocation_denied')
        if context.operation=='applicability':
            if type(application) is not dict:_deny('cle_admission_invocation_denied')
            contract.check_safe(application)
            if len(b.canonical(application))>4096:_deny('cle_admission_invocation_denied')
        elif application is not None:_deny('cle_admission_invocation_denied')
        return b.digest({'key':key,'application':application})

    def run(self,context,*,key=None,application=None,request_id=None):
        """Fixed synthetic harness entrypoints; no arbitrary callback or tool."""
        if self._engine is None or registry.scope(context)!=self._scope or self._active.get() is not None:_deny('cle_admission_context_denied')
        if (context.operation=='ingest')!=(self._handle is None):_deny('cle_admission_context_denied')
        invocation=self._invocation(context,key,application)
        if context.operation=='revoke' and request_id is not None:_deny('cle_admission_invocation_denied')
        with self._owned_session(context,invocation,request_id) as s:
            e=self._engine
            if context.operation=='ingest':
                from experience_journal import ExperienceReader
                import export_guard
                reader=ExperienceReader(s._paths.workspace/'studio.sqlite')
                if reader.source_id!=s._manifest['source']:_deny('cle_source_changed')
                class Reader:
                    source_id=reader.source_id
                    def read_after(self,cursor=None,limit=100):
                        s.guard();page=reader.read_after(cursor,limit);export_guard.checked_record(page);s.guard();return page
                    def get_evidence(self,evidence_id,revision=1):
                        s.guard();item=reader.get_evidence(evidence_id,revision);export_guard.checked_record(item);s.guard();return item
                value=e.ingest(Reader(),limit=host.MAX_PAGE,duration_ms=context.duration_ms)
            elif context.operation=='admit':value=e.admit_authorized_observation(self._handle,duration_ms=context.duration_ms)
            elif context.operation=='validate':value=e.validate(key,duration_ms=context.duration_ms)
            elif context.operation=='applicability':value=e.evaluate_applicability(key,application)
            elif context.operation=='revoke':
                with self._store.read() as c:
                    ids=c.execute("SELECT id FROM evidence WHERE rev=1 AND json_extract(body,'$.authorized_observation.handle')=?",(self._handle,)).fetchall()
                if not ids:
                    # Verified anchored absence is not successful propagation.
                    # A mismatch/uncertain operation cannot reach this branch.
                    if b.unresolved(s._db):_deny('cle_shadow_reconciliation_required')
                    s._absence=True;value='NO_ADMISSION'
                else:
                    if len(ids)!=1 or key!=ids[0][0]:_deny('cle_shadow_revocation_identity')
                    value=e.revoke_authorized_observation(key)
            else:_deny('cle_admission_context_denied')
            if context.operation not in ('ingest','revoke') and not s._borrowed:_deny('cle_admission_session_required')
            if context.operation=='revoke' and not s._absence and not s._borrowed:_deny('cle_admission_session_required')
            if context.operation=='ingest' and (type(value) is not int or not 0<=value<=host.MAX_PAGE):_deny('cle_shadow_result_invalid')
            if context.operation=='admit':
                from learning_core import contract
                if type(value) is not tuple or len(value)!=2:_deny('cle_shadow_result_invalid')
                contract.identifier(value[0]);contract.revision(value[1])
            if context.operation=='validate' and value not in ('validated','refuted','uncertain','contested','superseded'):_deny('cle_shadow_result_invalid')
            if context.operation=='applicability' and value not in ('applicable','not_applicable','undetermined'):_deny('cle_shadow_result_invalid')
            if context.operation=='revoke' and not (type(value) is int and value>=0 or s._absence and value=='NO_ADMISSION'):_deny('cle_shadow_result_invalid')
            s._result={'value':value,'key':key,'application_digest':b.digest(application) if application is not None else None}
        return value

    def recover_receipt(self,context,request_id,*,key=None,application=None):
        """Historical receipt only: never a current eligibility or reuse grant."""
        profile.require_active_harness()
        if registry.scope(context)!=self._scope or context.operation not in registry.CHECKS or self._active.get() is not None:_deny('cle_admission_context_denied')
        invocation=self._invocation(context,key,application)
        binding=registry.operation_binding(context,self._handle,invocation)
        _,engine,_,paths,SC,_,gate=host._runtime();profile.require_harness(paths)
        deadline=time.monotonic()+10
        with host._bounded_gate(gate,deadline),engine.conn() as db:
            db.execute('BEGIN IMMEDIATE');SC.in_transaction(db)
            result=b.request_record(db,request_id,'evidence',binding)
            if result is None or result.get('invocation_digest')!=invocation:_deny('cle_shadow_receipt_unavailable')
            return {'historical':True,'authorization':False,'receipt':result}

    def _bind_manifest(self,s):
        s._manifest,s._inventory,_=profile.verify(s._db,s._paths,json.loads(self._scope),s.guard,allow_expired=s._context.operation=='revoke')
        s._before_reservations=s._inventory['reservations'];s._borrowed=False;s._result=None;s._absence=False

    @contextmanager
    def _owned_session(self,context,invocation,request_id):
        profile.require_active_harness()
        authority,engine,_,paths,SC,_,gate=host._runtime()
        profile.require_harness(paths)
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
        binding=registry.operation_binding(context,self._handle,invocation)
        with host._session('evidence',binding,duration,request_id,admission=(context,self._handle,invocation)) as lease:
            if type(lease) is host._Replay:_deny('cle_shadow_receipt_already_committed')
            if type(lease) is not host._Session:_deny('cle_admission_lease_denied')
            with host._bounded_gate(gate,lease.deadline_mono),engine.conn() as db:
                db.execute('BEGIN IMMEDIATE');SC.in_transaction(db)
                def guard():
                    amount=lease._check(db)
                    if amount['checks']!=registry.CHECKS[context.operation] or amount['milliseconds']!=duration:_deny('cle_admission_charge_denied')
                    current=host._runtime()[3]
                    if (current.profile,current.workspace)!=(paths.profile,paths.workspace):_deny('cle_profile_changed')
                s=AdmissionSession(db,context,self._handle,paths,guard,lease)
                self._bind_manifest(s)
                with self._fence(s):
                    yield s
                    s.guard()
                    manifest,inv,_=profile.verify(db,paths,json.loads(self._scope),s.guard)
                    linked=profile.reconcile_reservation(db,lease.id,context,s._before_reservations,inv['reservations'],final=True)
                    if s._result is None:_deny('cle_shadow_result_missing')
                    result={'operation':lease.id,'request_id':lease.request_id,'mode':'OFF','purpose':context.operation,'stages':list(s._stages),'checks_reserved':registry.CHECKS[context.operation],'checks_attempted':s._checks,'core_reservation':linked,'core_reservation_required':linked is not None,'core_result':s._result,'invocation_digest':invocation,'profile_generation':manifest['generation']}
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
                s._admin_deadline=deadline;self._bind_manifest(s)
                with self._fence(s):
                    yield s
                    s.guard()
                    from learning_core import contract
                    with self._store.read() as c:
                        rows=c.execute("SELECT id,body,digest FROM evidence WHERE rev=2 AND json_extract(body,'$.authorized_observation.handle')=?",(self._handle,)).fetchall()
                        disposition=None
                        if len(rows)==1:
                            ident,raw,expected=rows[0];body=json.loads(raw)
                            if (contract.digest(body)==expected and body.get('id')==ident and body.get('revision')==2
                                    and body.get('authorized_observation',{}).get('state')=='revoked'
                                    and c.execute('SELECT MAX(rev) FROM evidence WHERE id=?',(ident,)).fetchone()==(2,)):
                                disposition='PROPAGATED'
                        elif s._absence and not rows and not b.unresolved(db) and not c.execute("SELECT 1 FROM evidence WHERE json_extract(body,'$.authorized_observation.handle')=?",(self._handle,)).fetchone():
                            disposition='NO_ADMISSION'
                    if disposition is None:_deny('cle_shadow_revocation_pending')
                    # Persist distinct resolution reason within the same common anchor.
                    prior=profile.load(db);new={**prior,'revocations':{**prior['revocations'],self._handle:disposition}}
                    if db.execute('UPDATE cle_shadow_profile SET manifest=? WHERE singleton=1 AND manifest=?',(b.canonical(new),b.canonical(prior))).rowcount!=1:_deny('cle_shadow_manifest_changed')
                    db.execute('UPDATE cle_observation SET propagation_pending=0 WHERE handle=? AND revoked=1',(self._handle,))
