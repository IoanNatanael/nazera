"""CP05 synthetic ACTIVE profile adapter for the existing protected host.

No product entry point. Uses CP04's authority and the A2/D2 anchored manifest.
Only explicit trusted harnesses can bind an independently approved experiment.
"""
from contextlib import contextmanager, closing
from contextvars import ContextVar
import json, os, sqlite3, tempfile, time, sys
from pathlib import Path
import cle_active_manifest as m
import cle_budget as b

_APPROVAL = ContextVar('cle_active_approval', default=None)
_PROPAGATION = ContextVar('cle_active_propagation', default=None)
_ADMIN_ONLY = ContextVar('cle_active_admin_only', default=False)
_REQUIRED_RUNTIME={'learning_host.py','learning_admission_port.py','cle_active_manifest.py','cle_active_profile.py','cle_exact_host.py','cle_admission_registry.py','cle_budget.py','security_state.py','security_control.py','execution_authority.py','learning_authority_port.py','learning_evidence_adapter.py','experience_journal.py','storage_paths.py','profile_guard.py','learning_core/__init__.py','learning_core/authorized.py','learning_core/exact_use.py','learning_core/engine.py','learning_core/store.py','learning_core/budget.py','learning_core/contract.py','learning_core/policy.py','learning_core/semantic.py','learning_core/release_reader.py','engine.py','autonomous_engine.py','autonomous_tools.py','identity.py','experience_errors.py','evidence_integrity.py','safe_artifacts.py','export_guard.py','stop_signal.py'}
_REQUIRED_EVALUATOR={'learning_core/policy.py','learning_evidence_adapter.py'}
_PURPOSE = {'ingest':'ingest','admit':'authorized_admission','validate':'validate',
            'retrieve':'authorized_retrieve','consume_recheck':'authorized_consume_recheck'}


def require_semantic_contract():
    from learning_core import authorized, semantic, exact_use
    if (semantic.VERSION!='cle-semantic/1.0' or exact_use.VERSION!='cle-exact-use/1.0'
            or not callable(getattr(authorized,'require_journal_history',None))):
        b.deny('cle_active_contract_required')


def require_active_harness(*,administrative=False):
    root=m._HARNESS.get()
    if root is None or _APPROVAL.get() is None or os.environ.get('RSA_DATA')!=str(root) or _ADMIN_ONLY.get() and not administrative:b.deny('cle_active_harness_required')
    return root


def require_harness(paths,*,administrative=False):
    root=require_active_harness(administrative=administrative)
    if (paths.profile,paths.workspace)!=(root,root):b.deny('cle_active_harness_required')
    return root


def _identity():
    require_active_harness(administrative=True)
    return json.loads(_APPROVAL.get()[0])


def _measure():
    raw,checkout,pins,configuration=_APPROVAL.get()
    approved=json.loads(pins)
    if not _REQUIRED_RUNTIME<=set(approved.get('files',{})) or not _REQUIRED_EVALUATOR<=set(approved.get('evaluator_paths',())):b.deny('cle_active_runtime_inventory_incomplete')
    result=m.verify_runtime_inputs(json.loads(raw),checkout,approved_pins=approved,configuration=json.loads(configuration))
    # Cooperating-runtime check: imported modules must originate in the pinned
    # tree. It is not in-memory bytecode attestation or anti-malware protection.
    for relative in _REQUIRED_RUNTIME:
        name=relative.removesuffix('.py').replace('/','.')
        if name.endswith('.__init__'):name=name.removesuffix('.__init__')
        loaded=sys.modules.get(name)
        if loaded is not None and Path(getattr(loaded,'__file__','') or '').resolve()!=checkout/relative:b.deny('cle_active_loaded_runtime_changed')
    return result


@contextmanager
def bind_experiment(identity, *, checkout, approved_pins, configuration):
    """For a new synthetic root allocated by cle_active_manifest.synthetic_profile.

    Pins are independently approved by the caller, never read from the profile.
    No arbitrary path adoption or automatic reauthorization.
    """
    if m._HARNESS.get() is None or os.environ.get('RSA_DATA')!=str(m._HARNESS.get()) or _APPROVAL.get() is not None:b.deny('cle_active_harness_required')
    require_semantic_contract()
    i=m.identity(identity)
    t=_APPROVAL.set((b.canonical(i),Path(checkout),b.canonical(approved_pins),b.canonical(configuration)))
    try:
        _measure()
        yield
    finally:_APPROVAL.reset(t)


def _scope(i,root):
    return {'mode':'ACTIVE','baseline_id':i['baseline_id'],'budget_id':i['budget_id'],'store_path':str(root/'learning'/'active.sqlite')}


def _path(paths,scope):
    import learning_host as host
    root=require_harness(paths)
    if scope!=_scope(_identity(),root):b.deny('cle_active_scope_invalid')
    path=root/'learning'/'active.sqlite'
    host._ordinary(path.parent,directory=True);host._ordinary(path);host._no_sidecars(path)
    if any(p.name!='active.sqlite' for p in path.parent.iterdir()):b.deny('cle_active_profile_conflict')
    return path


def load(db):
    if not m._tables(db):b.deny('cle_active_uncertain')
    pending=db.execute("SELECT request_id,kind,binding,state FROM cle_active_admin WHERE state<>'COMMITTED'").fetchall()
    if pending and (len(pending)!=1 or tuple(pending[0])!=_PROPAGATION.get()):b.deny('cle_active_uncertain')
    m._root(db)
    rows=db.execute('SELECT singleton,manifest FROM cle_active_profile').fetchall()
    if len(rows)!=1 or rows[0][0]!=1:b.deny('cle_active_manifest_required')
    return m.manifest(m._object(rows[0][1]))


def _inventory(path,i):
    import learning_host as host
    from learning_core import authorized,contract,budget as cb
    before=host._file_digest(path)
    with closing(sqlite3.connect(path.as_uri()+'?mode=ro',uri=True,timeout=1)) as c:
        c.execute('PRAGMA query_only=ON');c.execute('BEGIN')
        if (c.execute('PRAGMA user_version').fetchone()!=(3,) or c.execute('PRAGMA quick_check').fetchall()!=[('ok',)]
                or c.execute('PRAGMA foreign_key_check').fetchone() is not None
                or c.execute("SELECT value FROM meta WHERE name='format'").fetchone()!=('nazera.learning',)):b.deny('cle_active_store_invalid')
        authorized.require_journal_history(c)
        if c.execute('SELECT mode,baseline_id FROM learning_scope').fetchall()!=[('ACTIVE',i['baseline_id'])]:b.deny('cle_active_scope_invalid')
        rows=c.execute('SELECT id,body,digest FROM baseline').fetchall()
        if len(rows)!=1 or rows[0][0]!=i['baseline_id']:b.deny('cle_active_baseline_invalid')
        body=json.loads(rows[0][1]);dg=contract.digest(body)
        if dg!=rows[0][2] or dg!=i['baseline_digest'] or body.get('environment')!='synthetic' or body.get('learning_mode')!='OFF':b.deny('cle_active_baseline_invalid')
        rows=c.execute('SELECT id,total,execution,learning,used,deadline FROM budgets').fetchall()
        if len(rows)!=1 or rows[0][0]!=i['budget_id']:b.deny('cle_active_budget_invalid')
        _,total,execution,learning,used,deadline=rows[0]
        total,execution,learning,used=(cb.amounts(json.loads(v)) for v in (total,execution,learning,used))
        if total!=i['allocation'] or learning!=total or any(execution.values()) or deadline!=i['deadline']:b.deny('cle_active_budget_invalid')
        reservations={};sums=cb.amounts({})
        for rid,bid,raw,purpose in c.execute('SELECT id,budget_id,amounts,purpose FROM reservation'):
            if bid!=i['budget_id'] or purpose not in _PURPOSE.values():b.deny('cle_active_reservation_invalid')
            amounts=cb.amounts(json.loads(raw));reservations[rid]=(amounts,purpose)
            for k,v in amounts.items():sums[k]+=v
        if sums!=used or any(used[k]>learning[k] for k in used):b.deny('cle_active_budget_invalid')
        if any(s[0]!=i['source_id'] for s in c.execute('SELECT source FROM cursors')):b.deny('cle_active_source_changed')
    if host._file_digest(path)!=before:b.deny('cle_active_store_changed')
    return {'digest':before,'reservations':reservations}


def _verify_links(db,reservations):
    linked=set()
    for op,rid,state,raw in db.execute("SELECT o.id,o.core_reservation,o.state,c.amounts FROM cle_operation o JOIN cle_charge c ON c.id=o.id WHERE o.purpose='evidence' AND o.core_reservation IS NOT NULL AND c.domain='learning'"):
        if state not in ('ADMITTED','COMMITTED'):b.deny('cle_active_reservation_link_state')
        if rid=='none:'+op:continue
        if rid not in reservations or rid in linked:b.deny('cle_active_reservation_link_invalid')
        amounts,purpose=reservations[rid];charge=b.amounts(json.loads(raw))
        if (purpose not in _PURPOSE.values() or any(v>charge[k] for k,v in amounts.items())
                or amounts['checks']!=charge['checks'] or amounts['milliseconds']<=0):b.deny('cle_active_reservation_link_invalid')
        linked.add(rid)
    if linked!=set(reservations):b.deny('cle_active_unlinked_reservation')


def _check_unresolved(db):
    rows=db.execute("SELECT owner,state FROM cle_operation WHERE state IN ('RESERVED','ADMITTED','UNCERTAIN')").fetchall()
    if rows:
        slot=db.execute('SELECT owner,kind FROM execution_activity').fetchone()
        if len(rows)!=1 or rows[0][1]=='UNCERTAIN' or slot is None or rows[0][0]!=slot[0]:b.deny('cle_active_uncertain')


def verify(db,paths,scope,guard,*,allow_expired=False):
    import learning_host as host
    guard();root=require_harness(paths);path=_path(paths,scope);_check_unresolved(db)
    i=m._live_identity(db,_identity(),root,expired=allow_expired);prior=load(db)
    if prior['identity']!=i:b.deny('cle_active_identity_changed')
    inv=_inventory(path,i)
    if inv['digest']!=prior['database_digest']:b.deny('cle_active_store_changed')
    _verify_links(db,inv['reservations'])
    cp=host._source_checkpoint(root/'studio.sqlite',i['source_id'],tuple(prior['checkpoint']),guard)
    guard()
    # Adapter for CP04's guarded port; persisted manifest remains exact CP05.
    return {**prior,'source':i['source_id']},inv,cp


def advance(db,paths,scope,prior,guard,*,allow_expired=False):
    import learning_host as host
    guard();root=require_harness(paths);path=_path(paths,scope);_check_unresolved(db)
    i=m._live_identity(db,_identity(),root,expired=allow_expired);old=load(db)
    if prior!={**old,'source':i['source_id']} or old['identity']!=i:b.deny('cle_active_manifest_changed')
    inv=_inventory(path,i);_verify_links(db,inv['reservations'])
    cp=host._source_checkpoint(root/'studio.sqlite',i['source_id'],tuple(old['checkpoint']),guard)
    updated=m.manifest({**old,'database_digest':inv['digest'],'checkpoint':list(cp),'generation':old['generation']+1})
    guard()
    if db.execute('UPDATE cle_active_profile SET manifest=? WHERE singleton=1 AND manifest=?',(b.canonical(updated),b.canonical(old))).rowcount!=1:b.deny('cle_active_manifest_changed')
    return {**updated,'source':i['source_id']},inv


def expected_reservation(context):
    from learning_core.budget import amounts
    from cle_admission_registry import CHECKS
    if context.operation not in _PURPOSE:return None
    return amounts({'checks':CHECKS[context.operation],'milliseconds':context.duration_ms}),_PURPOSE[context.operation]


def reconcile_reservation(db,lease_id,context,before,after,*,final=False):
    b.require_transaction(db)
    if not set(before)<=set(after) or any(after[k]!=v for k,v in before.items()):b.deny('cle_active_reservation_history_changed')
    added=set(after)-set(before);expected=expected_reservation(context)
    if expected is None:
        if added:b.deny('cle_active_unexpected_reservation')
        if final and lease_id is not None:
            if db.execute("UPDATE cle_operation SET core_reservation=? WHERE id=? AND state='ADMITTED' AND core_reservation IS NULL",('none:'+lease_id,lease_id)).rowcount!=1:b.deny('cle_active_reservation_link_conflict')
        return None
    if not added:
        if final:b.deny('cle_active_reservation_missing')
        return None
    if len(added)!=1:b.deny('cle_active_reservation_count')
    rid=next(iter(added))
    if after[rid]!=expected:b.deny('cle_active_reservation_mismatch')
    row=db.execute("SELECT core_reservation FROM cle_operation WHERE id=? AND state='ADMITTED'",(lease_id,)).fetchone()
    if row is None:b.deny('cle_active_operation_missing')
    if row[0] is None:
        if db.execute("UPDATE cle_operation SET core_reservation=? WHERE id=? AND state='ADMITTED' AND core_reservation IS NULL",(rid,lease_id)).rowcount!=1:b.deny('cle_active_reservation_link_conflict')
    elif row[0]!=rid:b.deny('cle_active_reservation_link_conflict')
    return rid


def initialize(baseline, *, request_id):
    """Durable intent precedes fresh Core creation. No implicit retry."""
    import learning_host as host
    from learning_core import LearningStore,LearningEngine,budget as cb,contract
    require_semantic_contract();root=require_active_harness();_measure();i=_identity()
    if contract.digest(baseline)!=i['baseline_digest'] or baseline.get('id')!=i['baseline_id'] or baseline.get('environment')!='synthetic' or baseline.get('learning_mode')!='OFF':b.deny('cle_active_baseline_invalid')
    authority,engine,_,paths,SC,_,gate=host._runtime();require_harness(paths)
    with authority.operator_session(set(),set(),1,0) as operator:
        def install():
            with engine.conn() as db:
                db.execute('BEGIN IMMEDIATE');SC.in_transaction(db)
                m.begin_initialization(db,operator.owner,request_id,i)
            if authority.is_stopped():b.deny('cle_active_stopped')
            directory=host._directory(root,'learning',create=True);path=directory/'active.sqlite'
            if any(directory.iterdir()):b.deny('cle_active_standalone_adoption_denied')
            store=LearningStore(path);LearningEngine.record_baseline(store,baseline)
            cb.initialize(store,i['budget_id'],total=i['allocation'],execution_reserved={},learning=i['allocation'],deadline=i['deadline'])
            store.bind_learning_scope('ACTIVE',i['baseline_id'])
            with engine.conn() as db:
                db.execute('BEGIN IMMEDIATE');SC.in_transaction(db)
                if authority.is_stopped():b.deny('cle_active_stopped')
                return m.seal_initialization(db,operator.owner,request_id,i)
        return authority.operator_mutation(operator,install)


@contextmanager
def reauthorize(root, identity, *, resume_token, checkout, approved_pins, configuration, administrative_only=False):
    """Explicit intact-profile reauthorization; no reset, restore or auto replay."""
    import learning_host as host
    import security_state
    root=Path(root);i=m.identity(identity)
    if type(administrative_only) is not bool:b.deny('cle_active_resume_denied')
    if (m._HARNESS.get() is not None or not root.is_absolute() or root.resolve()!=root
            or root.parent!=Path(tempfile.gettempdir()).resolve() or not root.name.startswith(m._PREFIX)
            or os.environ.get('RSA_DATA')!=str(root) or m.resume_digest(resume_token)!=i['resume_digest']
            or b.digest(str(root))!=i['profile_path_digest']):b.deny('cle_active_resume_denied')
    host._ordinary(root,directory=True);host._ordinary(root/'studio.sqlite');host._ordinary(security_state.anchor_path(root/'studio.sqlite'))
    mark=m._HARNESS.set(root)
    try:
        with bind_experiment(i,checkout=checkout,approved_pins=approved_pins,configuration=configuration):
            authority,engine,_,paths,SC,_,gate=host._runtime();require_harness(paths)
            with authority.operator_session(set(),set(),1,0) as operator:
                def check():
                    with engine.conn() as db:
                        db.execute('BEGIN IMMEDIATE');SC.in_transaction(db)
                        if administrative_only:
                            # Inspect only the anchored authority, even after
                            # expiry or uncertainty. Never adopt/open Core here.
                            m._operator(db,operator.owner)
                            _verify_admin_identity(db,root,i)
                            return
                        m.load(db,operator.owner,i)
                        def guard():
                            if authority.is_stopped():b.deny('cle_active_stopped')
                            m._operator(db,operator.owner)
                        verify(db,paths,_scope(i,root),guard)
                authority.operator_mutation(operator,check)
            admin=_ADMIN_ONLY.set(administrative_only)
            try:yield root
            finally:_ADMIN_ONLY.reset(admin)
    finally:m._HARNESS.reset(mark)


def _verify_admin_identity(db,root,identity):
    """Verify the anchored identity without opening an uncertain Core store."""
    if not m._tables(db):b.deny('cle_active_manifest_required')
    i=m._live_identity(db,identity,root,expired=True)
    row=db.execute('SELECT manifest FROM cle_active_profile WHERE singleton=1').fetchone()
    if row is not None:
        if m.manifest(m._object(row[0]))['identity']!=i:b.deny('cle_active_identity_changed')
    else:
        rows=db.execute("SELECT body,state FROM cle_active_admin WHERE kind='initialize'").fetchall()
        if len(rows)!=1 or rows[0][1] not in ('INTENT','QUARANTINED') or m._object(rows[0][0])!=i:b.deny('cle_active_identity_changed')
    return i


def _admin_operation(action):
    """Fixed local administrative operations only; no public arbitrary callback."""
    import learning_host as host
    require_active_harness(administrative=True);_measure()
    authority,engine,_,paths,SC,_,gate=host._runtime();root=require_harness(paths,administrative=True)
    with authority.operator_session(set(),set(),1,0) as operator:
        def execute():
            with engine.conn() as db:
                db.execute('BEGIN IMMEDIATE');SC.in_transaction(db)
                m._operator(db,operator.owner);_verify_admin_identity(db,root,_identity())
                return action(db,operator.owner)
        return authority.operator_mutation(operator,execute)


def pending_administration():
    return _admin_operation(m.pending_administration)


def quarantine_administration(request_id,kind,body):
    return _admin_operation(lambda db,owner:m.quarantine_intent(db,owner,request_id,kind,body))


def recover_administration(request_id,kind,body):
    return _admin_operation(lambda db,owner:{'historical':True,'authorization':False,'receipt':m.historical_receipt(db,request_id,kind,body)})
