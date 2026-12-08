"""CP04 synthetic-only SHADOW profile and common-ledger manifest.

No product import, startup hook, inference, or standalone adoption. The
manifest is part of the existing authority snapshot, not an external seal.
"""
from contextlib import contextmanager, closing
from contextvars import ContextVar
import hashlib
import hmac
import json
import os
from pathlib import Path
import sqlite3
import tempfile
import time
import cle_budget as b

TABLE = 'cle_shadow_profile'
SCHEMA = """CREATE TABLE cle_shadow_profile (
 singleton INTEGER PRIMARY KEY CHECK(singleton=1), manifest TEXT NOT NULL
)"""
VERSION = 'cle-shadow-profile/1.0'
BASELINE_COMMIT = '37999df815934f50abebdc26f4cdf5b0257c71c9'
_HARNESS = ContextVar('cle_synthetic_profile', default=None)
_RESUME_DIGEST = ContextVar('cle_synthetic_resume_digest', default=None)
_TEMP_PREFIX = 'nazera-cle-cp04-'


@contextmanager
def synthetic_profile(*, resume_token=None):
    """The caller must bind this freshly allocated root via isolated_storage.

    A trusted test caller may opt in to explicit process reauthorization at
    creation. Only a digest of its random token is persisted in the anchor.
    """
    if _HARNESS.get() is not None:b.deny('cle_shadow_nested_harness')
    digest = None if resume_token is None else _resume_digest(resume_token)
    with tempfile.TemporaryDirectory(prefix=_TEMP_PREFIX) as td:
        root=Path(td).resolve()
        token=_HARNESS.set(root)
        resume=_RESUME_DIGEST.set(digest)
        try:yield root
        finally:
            _RESUME_DIGEST.reset(resume)
            _HARNESS.reset(token)


def _resume_digest(token):
    if type(token) is not str or not b.HEX64.fullmatch(token):
        b.deny('cle_shadow_resume_denied')
    return hashlib.sha256(b'nazera-cle-cp04-resume\0' + bytes.fromhex(token)).hexdigest()


def require_semantic_contract():
    from learning_core import authorized, semantic
    if semantic.VERSION != 'cle-semantic/1.0' or not callable(getattr(authorized, 'require_journal_history', None)):
        b.deny('cle_semantic_contract_required')


@contextmanager
def reauthorize_synthetic_profile(root, context, *, resume_token):
    """Reauthorize an opted-in temporary profile under the common authority."""
    import cle_admission_registry as registry
    import learning_host as host
    import security_state
    import storage_paths

    if _HARNESS.get() is not None:
        b.deny('cle_shadow_nested_harness')
    require_semantic_contract()
    digest = _resume_digest(resume_token)
    root = Path(root)
    scope = json.loads(registry.scope(context))
    if (root.parent != Path(tempfile.gettempdir()).resolve()
            or not root.name.startswith(_TEMP_PREFIX)
            or scope['store_path'] != str(root / 'learning' / 'shadow.sqlite')
            or os.environ.get('RSA_DATA') != str(root)):
        b.deny('cle_shadow_resume_denied')
    host._ordinary(root, directory=True)
    studio = root / 'studio.sqlite'
    host._ordinary(studio)
    host._ordinary(security_state.anchor_path(studio))
    paths = storage_paths.session_paths()  # Acquires the normal exclusive process lock.
    if (paths.profile, paths.workspace) != (root, root):
        b.deny('cle_shadow_resume_denied')
    authority, engine, _, _, SC, _, gate = host._runtime()
    deadline = time.monotonic() + 10
    def guard():
        if authority.is_stopped() or time.monotonic() >= deadline:
            b.deny('cle_operation_revoked_or_expired')

    with host._bounded_gate(gate, deadline), engine.conn() as db:
        db.execute('BEGIN IMMEDIATE')
        ledger = SC.in_transaction(db)
        guard()
        if authority.current() is not None or ledger.status()['stopped']:
            b.deny('cle_shadow_resume_denied')
        host._check_idle(db, ledger)
        expected = load(db)['resume_digest']
        if expected is None or not hmac.compare_digest(expected, digest) or b.unresolved(db):
            b.deny('cle_shadow_resume_denied')
        harness = _HARNESS.set(root)
        try:
            verify(db, paths, scope, guard, allow_expired=context.operation == 'revoke')
        finally:
            _HARNESS.reset(harness)
    harness = _HARNESS.set(root)
    try:
        yield root
    finally:
        _HARNESS.reset(harness)


def require_active_harness():
    root=_HARNESS.get()
    if root is None:b.deny('cle_shadow_synthetic_harness_required')
    return root

def require_harness(paths):
    root=require_active_harness()
    if root is None or (paths.profile,paths.workspace)!=(root,root):
        b.deny('cle_shadow_synthetic_harness_required')
    return root


def _exists(db):
    return db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?",(TABLE,)).fetchone() is not None


def load(db):
    b.require_transaction(db)
    if not b.installed(db) or not _exists(db):b.deny('cle_shadow_manifest_required')
    rows=db.execute('SELECT singleton,manifest FROM cle_shadow_profile').fetchall()
    if len(rows)!=1 or rows[0][0]!=1:b.deny('cle_shadow_manifest_invalid')
    raw=rows[0][1]; m=json.loads(raw)
    if (b.canonical(m)!=raw or type(m) is not dict or set(m)!={'format','source','baseline','baseline_digest','scope','budget','envelope','schema','database_digest','checkpoint','generation','revocations','resume_digest'}
            or m['format']!=VERSION or m['schema']!=3
            or m['resume_digest'] is not None and (type(m['resume_digest']) is not str or not b.HEX64.fullmatch(m['resume_digest']))
            or type(m['checkpoint']) is not list or len(m['checkpoint'])!=2 or type(m['checkpoint'][0]) is not int or m['checkpoint'][0]<0 or not b.HEX64.fullmatch(m['checkpoint'][1])
            or type(m['revocations']) is not dict or any(type(k) is not str or not k.startswith('obs-ref:') or v not in ('PROPAGATED','NO_ADMISSION') for k,v in m['revocations'].items()) or type(m['generation']) is not int or m['generation']<0
            or not b.HEX32.fullmatch(m['source']) or not b.HEX64.fullmatch(m['baseline_digest']) or not b.HEX64.fullmatch(m['database_digest'])):
        b.deny('cle_shadow_manifest_invalid')
    return m


def _inventory(path,scope,baseline_digest=None):
    import learning_host as host
    from learning_core import contract, budget as core_budget
    filehash=host._file_digest(path)
    with closing(sqlite3.connect(path.as_uri()+'?mode=ro',uri=True,timeout=1)) as c:
        c.execute('PRAGMA query_only=ON');c.execute('BEGIN')
        if (c.execute('PRAGMA user_version').fetchone()!=(3,) or c.execute('PRAGMA quick_check').fetchall()!=[('ok',)]
            or c.execute('PRAGMA foreign_key_check').fetchone() is not None or c.execute("SELECT value FROM meta WHERE name='format'").fetchone()!=('nazera.learning',)):
            b.deny('cle_shadow_database_invalid')
        if c.execute('SELECT mode,baseline_id FROM learning_scope WHERE singleton=1').fetchone()!=('SHADOW',scope['baseline_id']):b.deny('cle_shadow_scope_changed')
        row=c.execute('SELECT body,digest FROM baseline WHERE id=?',(scope['baseline_id'],)).fetchone()
        if row is None:b.deny('cle_shadow_baseline_missing')
        body=json.loads(row[0]); digest=contract.digest(body)
        if (digest!=row[1] or baseline_digest is not None and digest!=baseline_digest or body.get('id')!=scope['baseline_id']
                or body.get('environment')!='synthetic' or body.get('learning_mode')!='OFF' or body.get('commit')!=BASELINE_COMMIT):
            b.deny('cle_shadow_baseline_invalid')
        budgets=c.execute('SELECT id,total,execution,learning,used,deadline FROM budgets').fetchall()
        if len(budgets)!=1 or budgets[0][0]!=scope['budget_id']:b.deny('cle_shadow_budget_changed')
        _,total,execution,learning,used,deadline=budgets[0]
        total,execution,learning,used=[core_budget.amounts(json.loads(x)) for x in (total,execution,learning,used)]
        if any(execution.values()) or total!=learning or any(learning[k] for k in ('tokens','calls','cost_micros')) or any(used[k]>learning[k] for k in learning):b.deny('cle_shadow_budget_invalid')
        rs=c.execute('SELECT id,budget_id,amounts,purpose FROM reservation ORDER BY id').fetchall()
        sums=core_budget.amounts({}); reservations={}
        for rid,bid,raw,purpose in rs:
            if bid!=scope['budget_id']:b.deny('cle_shadow_reservation_invalid')
            a=core_budget.amounts(json.loads(raw));reservations[rid]=(a,purpose)
            for k in sums:sums[k]+=a[k]
        if sums!=used:b.deny('cle_shadow_reservation_integrity')
        sources={r[0] for r in c.execute('SELECT source FROM cursors')}
    if host._file_digest(path)!=filehash:b.deny('cle_shadow_database_changed')
    return {'digest':filehash,'baseline_digest':digest,'budget':{'limit':learning,'deadline':deadline},'reservations':reservations,'sources':sources}


def _check_budget(db, info, *, allow_expired=False):
    env=b.envelope(db)
    if env is None:b.deny('cle_global_envelope_required')
    ident,_,_,limit,deadline=env
    if (type(info['deadline']) not in (int,float) or not info['deadline']<=deadline or not allow_expired and not time.time()<info['deadline']
            or any(v>limit[k] for k,v in info['limit'].items())):b.deny('cle_shadow_budget_invalid')
    return ident


def _path(paths,scope):
    import learning_host as host
    root=require_harness(paths)
    path=root/'learning'/'shadow.sqlite'
    if scope['mode']!='SHADOW' or scope['store_path']!=str(path):b.deny('cle_shadow_scope_changed')
    host._ordinary(path.parent,directory=True)
    host._ordinary(path)
    return path


def verify(db,paths,scope,guard,*,allow_expired=False):
    import learning_host as host
    m=load(db); path=_path(paths,scope)
    if m['scope']!=scope or m['baseline']!=scope['baseline_id']:b.deny('cle_shadow_scope_changed')
    inv=_inventory(path,scope,m['baseline_digest'])
    if (inv['digest']!=m['database_digest'] or inv['budget']!=m['budget'] or _check_budget(db,inv['budget'],allow_expired=allow_expired)!=m['envelope']
            or inv['sources']-{m['source']}):b.deny('cle_shadow_reconciliation_required')
    _verify_links(db,inv['reservations'])
    cp=host._source_checkpoint(paths.workspace/'studio.sqlite',m['source'],tuple(m['checkpoint']),guard)
    return m,inv,cp


def advance(db,paths,scope,prior,guard,*,allow_expired=False):
    """Called only after a Core commit while the common transaction is held.

    A crash/rollback before common commit leaves the old digest and denies
    adoption. No distributed transaction or automatic repair is claimed.
    """
    import learning_host as host
    if load(db)!=prior:b.deny('cle_shadow_manifest_changed')
    path=_path(paths,scope);inv=_inventory(path,scope,prior['baseline_digest'])
    if inv['budget']!=prior['budget'] or _check_budget(db,inv['budget'],allow_expired=allow_expired)!=prior['envelope'] or inv['sources']-{prior['source']}:
        b.deny('cle_shadow_reconciliation_required')
    _verify_links(db,inv['reservations'])
    cp=host._source_checkpoint(paths.workspace/'studio.sqlite',prior['source'],tuple(prior['checkpoint']),guard)
    new={**prior,'database_digest':inv['digest'],'checkpoint':list(cp),'generation':prior['generation']+1}
    guard()
    if db.execute('UPDATE cle_shadow_profile SET manifest=? WHERE singleton=1 AND manifest=?',(b.canonical(new),b.canonical(prior))).rowcount!=1:b.deny('cle_shadow_manifest_changed')
    return new,inv


def initialize(context,baseline,allocation,deadline):
    """Fresh synthetic DB only, exclusive operator fence, no unbound engine."""
    import learning_host as host
    import cle_admission_registry as registry
    from learning_core import LearningStore,LearningEngine,budget as core_budget,authorized
    from experience_journal import ExperienceReader
    require_semantic_contract()
    require_active_harness()
    scope=json.loads(registry.scope(context));authority,engine,_,paths,SC,_,_=host._runtime()
    root=require_harness(paths)
    if scope['store_path']!=str(root/'learning'/'shadow.sqlite') or context.operation!='admit' or baseline.get('id')!=context.baseline_id or baseline.get('environment')!='synthetic' or baseline.get('commit')!=BASELINE_COMMIT:b.deny('cle_shadow_setup_denied')
    if type(allocation) is not dict:b.deny('cle_shadow_budget_invalid')
    allocation=core_budget.amounts(allocation)
    if any(allocation[k] for k in ('tokens','calls','cost_micros')) or not allocation['milliseconds']:b.deny('cle_shadow_budget_invalid')
    with authority.operator_session(set(),set(),1,0) as operator:
        def install():
            with engine.conn() as db:
                db.execute('BEGIN IMMEDIATE');SC.in_transaction(db)
                def guard():
                    if authority.is_stopped():b.deny('cle_operation_revoked_or_expired')
                    registry.operator_check(db,operator.owner,time.time())
                guard()
                if _exists(db) or b.unresolved(db):b.deny('cle_shadow_setup_denied')
                env=_check_budget(db,{'limit':allocation,'deadline':deadline})
                reader=ExperienceReader(paths.workspace/'studio.sqlite')
                cp=host._source_checkpoint(reader.path,reader.source_id,None,guard)
                directory=host._directory(root,'learning',create=True);path=directory/'shadow.sqlite'
                if host._ordinary(path,missing=True):b.deny('cle_shadow_standalone_adoption_denied')
                host._no_sidecars(path)
                # No engine without AdmissionPort. Only static setup helpers.
                store=LearningStore(path)
                LearningEngine.record_baseline(store,baseline)
                core_budget.initialize(store,context.budget_id,total=allocation,execution_reserved={},learning=allocation,deadline=deadline)
                store.bind_learning_scope('SHADOW',context.baseline_id)
                with store.read() as c:
                    authorized.require_journal_history(c)
                inv=_inventory(path,scope)
                m={'format':VERSION,'source':reader.source_id,'baseline':context.baseline_id,'baseline_digest':inv['baseline_digest'],'scope':scope,'budget':inv['budget'],'envelope':env,'schema':3,'database_digest':inv['digest'],'checkpoint':list(cp),'generation':0,'revocations':{},'resume_digest':_RESUME_DIGEST.get()}
                guard();db.execute(SCHEMA);db.execute('INSERT INTO cle_shadow_profile VALUES(1,?)',(b.canonical(m),))
                return m
        return authority.operator_mutation(operator,install)

# Core reservation accounting is subordinate to the already charged operation.
# Neither this helper nor manifest advancement creates a second cle_charge.
_RESERVATION_PURPOSE={'ingest':'ingest','admit':'authorized_admission','validate':'validate'}


def _verify_links(db,reservations):
    linked={}
    for ident,rid,state,raw in db.execute("SELECT o.id,o.core_reservation,o.state,c.amounts FROM cle_operation o JOIN cle_charge c ON c.id=o.id WHERE o.purpose='evidence' AND o.core_reservation IS NOT NULL AND c.domain='learning'"):
        if state not in ('ADMITTED','COMMITTED'):b.deny('cle_shadow_reservation_link_state')
        if rid=='none:'+ident:continue
        if rid not in reservations or rid in linked:b.deny('cle_shadow_reservation_link_integrity')
        amounts,purpose=reservations[rid];charge=b.amounts(json.loads(raw))
        if (purpose not in _RESERVATION_PURPOSE.values() or any(amounts[k]>charge[k] for k in amounts)
                or amounts['checks']!=charge['checks'] or amounts['milliseconds']<=0):b.deny('cle_shadow_reservation_link_integrity')
        linked[rid]=ident
    if set(linked)!=set(reservations):b.deny('cle_shadow_unlinked_reservation')



def expected_reservation(context):
    if context.operation not in _RESERVATION_PURPOSE:return None
    import cle_admission_registry as registry
    from learning_core.budget import amounts
    return (amounts({'checks':registry.CHECKS[context.operation],'milliseconds':context.duration_ms}),_RESERVATION_PURPOSE[context.operation])


def reconcile_reservation(db,lease_id,context,before,after,*,final=False):
    b.require_transaction(db)
    if not set(before)<=set(after) or any(after[k]!=v for k,v in before.items()):b.deny('cle_shadow_reservation_history_changed')
    added=set(after)-set(before)
    expected=expected_reservation(context)
    if expected is None:
        if added:b.deny('cle_shadow_unexpected_reservation')
        if final and lease_id is not None:
            if db.execute("UPDATE cle_operation SET core_reservation=? WHERE id=? AND state='ADMITTED' AND core_reservation IS NULL",('none:'+lease_id,lease_id)).rowcount!=1:b.deny('cle_shadow_reservation_link_conflict')
        return None
    if not added:
        if final:b.deny('cle_shadow_reservation_missing')
        return None
    if len(added)!=1:b.deny('cle_shadow_reservation_count')
    rid=next(iter(added))
    if after[rid]!=expected:b.deny('cle_shadow_reservation_mismatch')
    row=db.execute("SELECT core_reservation FROM cle_operation WHERE id=? AND state='ADMITTED'",(lease_id,)).fetchone()
    if row is None:b.deny('cle_shadow_operation_missing')
    if row[0] is None:
        if db.execute("UPDATE cle_operation SET core_reservation=? WHERE id=? AND state='ADMITTED' AND core_reservation IS NULL",(rid,lease_id)).rowcount!=1:b.deny('cle_shadow_reservation_link_conflict')
    elif row[0]!=rid:b.deny('cle_shadow_reservation_link_conflict')
    return rid
