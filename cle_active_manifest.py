"""CP05 preparatory host primitives; no product entrypoint or Core admission.

Only trusted synthetic harness code may use these helpers under the existing
LAUNCH_GATE, operator session and anchored HostConnection transaction. They do
not create grants, open a provider, dispatch work or authorize a LearningEngine.
The CP05 Worker-I interface must be reconciled before engine adoption.
"""
from __future__ import annotations
from contextlib import contextmanager, closing
from contextvars import ContextVar
import hashlib
import json
import math
import os
from pathlib import Path, PurePosixPath
import re
import sqlite3
import sys
import tempfile
import time

import cle_budget as b

BASELINE = '8002d8f336132e177186b11fb781602f0957c020'
FORMAT = 'cle-active-profile/1.0'
TABLES = ('cle_active_profile', 'cle_active_admin')
SCHEMA = (
    "CREATE TABLE cle_active_profile (singleton INTEGER PRIMARY KEY CHECK(singleton=1), manifest TEXT NOT NULL)",
    "CREATE TABLE cle_active_admin (request_id TEXT PRIMARY KEY, kind TEXT NOT NULL, binding TEXT NOT NULL, body TEXT NOT NULL, state TEXT NOT NULL CHECK(state IN ('INTENT','COMMITTED','QUARANTINED')), receipt TEXT, CHECK((state='COMMITTED' AND receipt IS NOT NULL) OR (state<>'COMMITTED' AND receipt IS NULL)))",
)
_HARNESS = ContextVar('cle_cp05_preparatory_harness', default=None)
_PREFIX = 'nazera-cle-cp05-'
_ID = re.compile(r'[A-Za-z0-9][A-Za-z0-9_.:-]{0,127}\Z')
_SHA = re.compile(r'[0-9a-f]{40}\Z')
IDENTITY_FIELDS = frozenset(('experiment_id','candidate_sha','runtime_digest',
    'baseline_id','baseline_digest','nebs_baseline_id','nebs_baseline_digest',
    'profile_id','source_id','policy_digest','evaluator_digest','configuration_digest',
    'budget_id','envelope_id','envelope_digest','authorization_revision','deadline',
    'allocation','profile_path_digest','resume_digest'))
ADMIN_KINDS = frozenset(('initialize','register','revoke','propagate'))
CORE_DIMS = ('tokens','cost_micros','calls','checks','milliseconds')
_MAX_RUNTIME_FILES=4096
_MAX_RUNTIME_FILE=16*1024*1024
_MAX_RUNTIME_BYTES=128*1024*1024
_PATH_PART=re.compile(r'[A-Za-z0-9_.-]+\Z')


def _deny(reason='cle_active_manifest_invalid'):
    b.deny(reason)


def _id(x):
    if type(x) is not str or not _ID.fullmatch(x):_deny()
    return x


def _hash(x):
    if type(x) is not str or not b.HEX64.fullmatch(x):_deny()
    return x


def _deadline(x):
    if type(x) not in (int,float) or not math.isfinite(x) or x<=0:_deny()
    return x


def _canonical(value):
    try:return b.canonical(value)
    except (TypeError,ValueError,OverflowError):_deny()


def _object(raw):
    try:value=json.loads(raw)
    except (TypeError,ValueError):_deny()
    if type(value) is not dict or _canonical(value)!=raw:_deny()
    return value


def _allocation(v):
    if type(v) is not dict or set(v)!=set(CORE_DIMS):_deny('cle_active_budget_invalid')
    if any(type(n) is not int or not 0<=n<=b.MAX_AMOUNT for n in v.values()):_deny('cle_active_budget_invalid')
    if any(v[k] for k in ('tokens','cost_micros','calls')) or v['milliseconds']<=0:_deny('cle_active_budget_invalid')
    return v


def identity(value):
    """Strict shape, not verification of the live runtime or authority."""
    if type(value) is not dict or set(value)!=IDENTITY_FIELDS:_deny()
    for key in ('experiment_id','baseline_id','nebs_baseline_id','profile_id','budget_id'):_id(value[key])
    # Separate semantic fields, not artificially different identifier values.
    if type(value['candidate_sha']) is not str or not _SHA.fullmatch(value['candidate_sha']):_deny()
    for key in ('source_id','envelope_id'):
        if type(value[key]) is not str or not b.HEX32.fullmatch(value[key]):_deny()
    for key in ('runtime_digest','baseline_digest','nebs_baseline_digest','policy_digest','evaluator_digest','configuration_digest','envelope_digest','profile_path_digest','resume_digest'):_hash(value[key])
    if type(value['authorization_revision']) is not int or not 1<=value['authorization_revision']<=2**31-1:_deny()
    _deadline(value['deadline']);_allocation(value['allocation'])
    return json.loads(_canonical(value))



def _relative_runtime_path(value):
    if type(value) is not str or len(value)>512:_deny('cle_active_runtime_pin_invalid')
    parts=value.split('/')
    if any(part in ('','.','..') or not _PATH_PART.fullmatch(part) for part in parts):
        _deny('cle_active_runtime_pin_invalid')
    return PurePosixPath(value)


def _runtime_file(root, relative):
    """Measure an ordinary file within an independently selected checkout."""
    import learning_host as host
    path=root
    for part in relative.parts[:-1]:
        path=path/part;host._ordinary(path,directory=True)
    path=path/relative.name
    host._ordinary(path)
    def fingerprint(st):
        return st.st_dev,st.st_ino,st.st_size,st.st_mtime_ns,st.st_nlink
    prior=path.lstat();h=hashlib.sha256();size=0
    if prior.st_size>_MAX_RUNTIME_FILE:_deny('cle_active_runtime_limit')
    with path.open('rb') as stream:
        opened=os.fstat(stream.fileno())
        if fingerprint(opened)!=fingerprint(prior):_deny('cle_active_runtime_changed')
        while chunk:=stream.read(64*1024):
            size+=len(chunk)
            if size>_MAX_RUNTIME_FILE:_deny('cle_active_runtime_limit')
            h.update(chunk)
        after=os.fstat(stream.fileno())
    host._ordinary(path)
    final=path.lstat()
    # Windows path and open-handle stat can report different ctime fields.
    # Compare ctime within each sampling method and file identity across both.
    if (size!=prior.st_size or fingerprint(after)!=fingerprint(opened)
            or fingerprint(final)!=fingerprint(prior)
            or after.st_ctime_ns!=opened.st_ctime_ns
            or final.st_ctime_ns!=prior.st_ctime_ns):
        _deny('cle_active_runtime_changed')
    return h.hexdigest(),size


def measure_runtime_inputs(checkout, *, approved_pins, configuration):
    """Measure explicit approved source pins and interpreter/configuration identity.

    This is a preparatory helper, NOT an attestation of the loaded Python code,
    proof of a Git tree, or authorization. The trusted qualification harness must
    independently establish the full pin inventory from the approved candidate,
    select the evaluator subset and synthetic configuration, and remeasure on
    reauthorization. Never derive approved_pins from the profile being opened.
    No Git process, imports from the measured checkout, or personal storage.
    """
    import learning_host as host
    if type(approved_pins) is not dict or set(approved_pins)!={'candidate_sha','files','evaluator_paths','configuration_digest'}:
        _deny('cle_active_runtime_pin_invalid')
    pins=approved_pins['files'];evaluators=approved_pins['evaluator_paths'];sha=approved_pins['candidate_sha']
    if type(sha) is not str or not _SHA.fullmatch(sha):_deny('cle_active_runtime_pin_invalid')
    if type(pins) is not dict or not 1<=len(pins)<=_MAX_RUNTIME_FILES:_deny('cle_active_runtime_pin_invalid')
    for key,value in pins.items():_relative_runtime_path(key);_hash(value)
    if len({key.casefold() for key in pins})!=len(pins):_deny('cle_active_runtime_pin_invalid')
    if type(evaluators) is not list or not 1<=len(evaluators)<=len(pins) or any(type(key) is not str or key not in pins for key in evaluators) or len(set(evaluators))!=len(evaluators):
        _deny('cle_active_runtime_pin_invalid')
    if type(configuration) is not dict:_deny('cle_active_configuration_invalid')
    raw=_canonical(configuration)
    if len(raw.encode('ascii'))>65536:_deny('cle_active_configuration_invalid')
    configuration_digest=b.digest(configuration)
    if configuration_digest!=_hash(approved_pins['configuration_digest']):_deny('cle_active_configuration_changed')
    root=Path(checkout)
    try:
        if not root.is_absolute() or root.resolve(strict=True)!=root:_deny('cle_active_runtime_root_invalid')
        host._ordinary(root,directory=True)
        observed={};total=0
        for key in sorted(pins):
            actual,size=_runtime_file(root,_relative_runtime_path(key));total+=size
            if total>_MAX_RUNTIME_BYTES:_deny('cle_active_runtime_limit')
            if actual!=pins[key]:_deny('cle_active_runtime_pin_mismatch')
            observed[key]=actual
    except (OSError,ValueError,RuntimeError) as exc:
        from security_control import SecurityDenied
        if isinstance(exc,SecurityDenied):raise
        _deny('cle_active_runtime_unavailable')
    platform={'implementation':sys.implementation.name,'python':sys.version,'sqlite':sqlite3.sqlite_version,'platform':sys.platform}
    return {'candidate_sha':sha,'runtime_digest':b.digest({'candidate_sha':sha,'files':observed,'platform':platform}),
            'evaluator_digest':b.digest({key:observed[key] for key in sorted(evaluators)}),
            'configuration_digest':configuration_digest}


def verify_runtime_inputs(ident, checkout, *, approved_pins, configuration):
    """Compare a fresh measurement, not values copied from the stored manifest."""
    i=identity(ident)
    measured=measure_runtime_inputs(checkout,approved_pins=approved_pins,configuration=configuration)
    if any(i[key]!=value for key,value in measured.items()):_deny('cle_active_runtime_identity_changed')
    return measured

def manifest(value):
    if type(value) is not dict or set(value)!={'format','identity','scope','schema','database_digest','checkpoint','generation'}:_deny()
    if value['format']!=FORMAT or value['schema']!=3 or value['scope']!='ACTIVE':_deny()
    identity(value['identity']);_hash(value['database_digest'])
    cp=value['checkpoint']
    if type(cp) is not list or len(cp)!=2 or type(cp[0]) is not int or cp[0]<0:_deny()
    _hash(cp[1])
    if type(value['generation']) is not int or value['generation']<0:_deny()
    return json.loads(_canonical(value))


def resume_digest(token):
    return hashlib.sha256(b'nazera-cle-cp05-resume\0'+bytes.fromhex(_hash(token))).hexdigest()


@contextmanager
def synthetic_profile():
    """New temp root only. No path argument and no implicit profile adoption."""
    if _HARNESS.get() is not None:_deny('cle_active_nested_harness')
    with tempfile.TemporaryDirectory(prefix=_PREFIX) as td:
        root=Path(td).resolve();mark=_HARNESS.set(root)
        try:yield root
        finally:_HARNESS.reset(mark)


def _root(db):
    from security_state import HostConnection
    root=_HARNESS.get()
    if root is None or not isinstance(db,HostConnection) or not db.in_transaction or not db._checked or db.host_path!=root/'studio.sqlite':
        _deny('cle_active_anchored_harness_required')
    return root


def _tables(db):
    found={r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    present=found&set(TABLES)
    if 'cle_shadow_profile' in found or present and present!=set(TABLES):_deny('cle_active_profile_conflict')
    return bool(present)


def _operator(db,owner):
    root=_root(db)
    from cle_admission_registry import operator_check
    operator_check(db,owner,time.time())
    if not b.installed(db):_deny('cle_global_envelope_required')
    return root


def _live_identity(db, ident, root, *, expired=False):
    from security_control import POLICY
    i=identity(ident)
    env=b.envelope(db)
    if env is None or i['envelope_id']!=env[0] or i['envelope_digest']!=b.digest(list(env)):_deny('cle_active_envelope_changed')
    if i['deadline']>env[4] or not expired and time.time()>=i['deadline']:_deny('cle_active_expired')
    if any(v>env[3][k] for k,v in i['allocation'].items()) or any(env[1][k] for k in ('calls','tokens','cost_micros')):_deny('cle_active_budget_invalid')
    if i['profile_path_digest']!=b.digest(str(root)) or i['policy_digest']!=b.digest(POLICY.identity):_deny('cle_active_identity_changed')
    row=db.execute('SELECT source_id,schema_version FROM agent_journal_meta WHERE singleton=1').fetchone()
    if row is None or tuple(row)!=(i['source_id'],'1.0'):_deny('cle_active_source_changed')
    return i


def _record(db,request_id,kind,body):
    _id(request_id)
    if kind not in ADMIN_KINDS or type(body) is not dict:_deny('cle_active_admin_invalid')
    raw=_canonical(body)
    if len(raw.encode('ascii'))>16384:_deny('cle_active_admin_limit')
    return b.digest([kind,body]),raw


def _pending(db):
    return db.execute("SELECT 1 FROM cle_active_admin WHERE state<>'COMMITTED' LIMIT 1").fetchone() is not None


def begin_initialization(db, owner, request_id, ident):
    """Commit INTENT before a separate Core creation transaction. No replay.

    This is a preparatory primitive: the caller still owns verified runtime
    pins, the common gate, and fresh LearningStore creation under the real API.
    No Core is opened here. A stranded intent blocks the profile.
    """
    root=_operator(db,owner);i=_live_identity(db,ident,root)
    if b.unresolved(db) or _tables(db):_deny('cle_active_initialization_exists')
    # An ordinary empty directory is not an existing Learning database.
    # Reject all existing entries (including sidecars, links and foreign DBs).
    import learning_host as host
    directory=root/'learning'
    if host._ordinary(directory,directory=True,missing=True):
        if any(directory.iterdir()):_deny('cle_active_standalone_adoption_denied')
    binding,raw=_record(db,request_id,'initialize',i)
    for stmt in SCHEMA:db.execute(stmt)
    db.execute("INSERT INTO cle_active_admin VALUES(?, 'initialize', ?, ?, 'INTENT', NULL)",(request_id,binding,raw))
    return binding


def _intent(db,request_id,kind,body):
    binding,raw=_record(db,request_id,kind,body)
    row=db.execute('SELECT kind,binding,body,state,receipt FROM cle_active_admin WHERE request_id=?',(request_id,)).fetchone()
    if row is None or tuple(row[:4])!=(kind,binding,raw,'INTENT') or row[4] is not None:_deny('cle_active_admin_intent_required')
    return binding


def _inspect_fresh_store(path,i):
    """Real schema-3 inventory and existing epistemic history check, no engine."""
    import learning_host as host
    from learning_core import authorized,contract,budget as cb
    if not callable(getattr(authorized,'require_journal_history',None)):_deny('cle_semantic_contract_required')
    before=host._file_digest(path)
    with closing(sqlite3.connect(path.as_uri()+'?mode=ro',uri=True,timeout=1)) as c:
        c.execute('PRAGMA query_only=ON');c.execute('BEGIN')
        if (c.execute('PRAGMA user_version').fetchone()!=(3,) or c.execute('PRAGMA quick_check').fetchall()!=[('ok',)]
                or c.execute('PRAGMA foreign_key_check').fetchone() is not None or c.execute("SELECT value FROM meta WHERE name='format'").fetchone()!=('nazera.learning',)):_deny('cle_active_store_invalid')
        if c.execute('SELECT mode,baseline_id FROM learning_scope').fetchall()!=[('ACTIVE',i['baseline_id'])]:_deny('cle_active_scope_invalid')
        rows=c.execute('SELECT id,body,digest FROM baseline').fetchall()
        if len(rows)!=1 or rows[0][0]!=i['baseline_id']:_deny('cle_active_baseline_invalid')
        body=json.loads(rows[0][1]);digest=contract.digest(body)
        if digest!=rows[0][2] or digest!=i['baseline_digest'] or body.get('id')!=i['baseline_id'] or body.get('environment')!='synthetic' or body.get('learning_mode')!='OFF':_deny('cle_active_baseline_invalid')
        rows=c.execute('SELECT id,total,execution,learning,used,deadline FROM budgets').fetchall()
        if len(rows)!=1 or rows[0][0]!=i['budget_id']:_deny('cle_active_budget_invalid')
        _,total,execution,learning,used,deadline=rows[0]
        if cb.amounts(json.loads(total))!=i['allocation'] or cb.amounts(json.loads(learning))!=i['allocation'] or any(cb.amounts(json.loads(execution)).values()) or any(cb.amounts(json.loads(used)).values()) or deadline!=i['deadline']:_deny('cle_active_budget_invalid')
        # Initialization must be clean; the approved Core helper is mandatory.
        authorized.require_journal_history(c)
        for table in ('experience','evidence','lesson','opportunity','decision','reservation','cursors'):
            if c.execute('SELECT 1 FROM '+table+' LIMIT 1').fetchone():_deny('cle_active_bootstrap_not_empty')
    if host._file_digest(path)!=before:_deny('cle_active_store_changed')
    return before


def seal_initialization(db,owner,request_id,ident):
    """Seal a freshly created empty ACTIVE store after the persisted intent.

    No retry of initialization is authorized by this operation. The caller must
    create the store exactly once between the two common transactions. The
    common gate/OS profile lock are required for that entire sequence.
    """
    import learning_host as host
    root=_operator(db,owner);i=_live_identity(db,ident,root)
    if not _tables(db) or db.execute('SELECT 1 FROM cle_active_profile').fetchone():_deny('cle_active_initialization_exists')
    _intent(db,request_id,'initialize',i)
    # The intent must already be in the committed anchor, not inserted in
    # the current transaction. No Core creation in an uncommitted intent.
    _require_durable_admin_snapshot(db)
    if b.unresolved(db):_deny('cle_active_uncertain')
    host._ordinary(root/'learning',directory=True)
    path=root/'learning'/'active.sqlite'
    if any(p.name!='active.sqlite' for p in path.parent.iterdir()):_deny('cle_active_profile_conflict')
    digest=_inspect_fresh_store(path,i)
    def guard():_operator(db,owner)
    cp=host._source_checkpoint(root/'studio.sqlite',i['source_id'],None,guard)
    m=manifest({'format':FORMAT,'identity':i,'scope':'ACTIVE','schema':3,'database_digest':digest,'checkpoint':list(cp),'generation':0})
    guard();db.execute('INSERT INTO cle_active_profile VALUES(1,?)',(_canonical(m),))
    _commit_admin(db,request_id,'initialize',i,{'manifest_digest':b.digest(m),'generation':0})
    return m


def _commit_admin(db,request_id,kind,body,result):
    binding=_intent(db,request_id,kind,body)
    if type(result) is not dict:_deny('cle_active_admin_invalid')
    receipt={'request_id':request_id,'kind':kind,'binding':binding,'result':result}
    raw=_canonical(receipt)
    if len(raw.encode('ascii'))>16384:_deny('cle_active_admin_limit')
    if db.execute("UPDATE cle_active_admin SET state='COMMITTED',receipt=? WHERE request_id=? AND state='INTENT'",(raw,request_id)).rowcount!=1:_deny('cle_active_admin_conflict')
    return receipt


def historical_receipt(db,request_id,kind,body):
    """Historical evidence only. Does not confer a current grant or lease."""
    _root(db)
    if not _tables(db):_deny('cle_active_manifest_required')
    _require_durable_admin_snapshot(db)
    binding,raw=_record(db,request_id,kind,body)
    row=db.execute('SELECT kind,binding,body,state,receipt FROM cle_active_admin WHERE request_id=?',(request_id,)).fetchone()
    if row is None or tuple(row[:3])!=(kind,binding,raw):_deny('cle_active_admin_conflict')
    if row[3]!='COMMITTED':_deny('cle_active_uncertain')
    receipt=_object(row[4])
    if set(receipt)!={'request_id','kind','binding','result'} or receipt['request_id']!=request_id or receipt['kind']!=kind or receipt['binding']!=binding or type(receipt['result']) is not dict:_deny('cle_active_admin_conflict')
    return receipt



def _require_durable_admin_snapshot(db):
    from security_state import snapshot
    if db._before is None or snapshot(db)!=db._before:_deny('cle_active_durable_intent_required')


def pending_administration(db,owner):
    """Inspect committed pending/quarantined intents, no effect or replay.

    Administrative investigation is independent of Learning budget expiry.
    This does not resolve a profile, change a tombstone or bypass the operator
    and common anchor checks. No generic reset or auto-seal is supplied.
    """
    _operator(db,owner)
    if not _tables(db):return ()
    _require_durable_admin_snapshot(db)
    out=[]
    for req,kind,binding,raw,state,receipt in db.execute(
            "SELECT request_id,kind,binding,body,state,receipt FROM cle_active_admin WHERE state<>'COMMITTED' ORDER BY request_id"):
        expected,_=_record(db,req,kind,_object(raw))
        if binding!=expected or state not in ('INTENT','QUARANTINED') or receipt is not None:_deny('cle_active_admin_conflict')
        out.append({'request_id':req,'kind':kind,'binding':binding,'state':state})
    return tuple(out)

def quarantine_intent(db,owner,request_id,kind,body):
    """Monotonic INTENT -> QUARANTINED; never clears an uncertain operation."""
    _operator(db,owner)
    if not _tables(db):_deny('cle_active_manifest_required')
    _intent(db,request_id,kind,body)
    _require_durable_admin_snapshot(db)
    if db.execute("UPDATE cle_active_admin SET state='QUARANTINED' WHERE request_id=? AND state='INTENT'",(request_id,)).rowcount!=1:_deny('cle_active_admin_conflict')


def load(db, owner, expected_identity):
    """Check anchor, exact experiment binding and file integrity, NOT admission.

    expected_identity must be reconstructed from current trusted runtime and
    configuration by the future integrated harness, not from the stored row.
    This primitive intentionally supplies no reauthorization entrypoint.
    """
    import learning_host as host
    root=_operator(db,owner)
    if not _tables(db) or _pending(db) or b.unresolved(db):_deny('cle_active_uncertain')
    rows=db.execute('SELECT singleton,manifest FROM cle_active_profile').fetchall()
    if len(rows)!=1 or rows[0][0]!=1:_deny('cle_active_manifest_required')
    m=manifest(_object(rows[0][1]));i=_live_identity(db,expected_identity,root)
    if m['identity']!=i:_deny('cle_active_identity_changed')
    host._ordinary(root/'learning',directory=True)
    if any(p.name!='active.sqlite' for p in (root/'learning').iterdir()):_deny('cle_active_profile_conflict')
    if host._file_digest(root/'learning'/'active.sqlite')!=m['database_digest']:_deny('cle_active_store_changed')
    host._source_checkpoint(root/'studio.sqlite',i['source_id'],tuple(m['checkpoint']),lambda:_operator(db,owner))
    return m
