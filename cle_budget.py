"""Optional aggregate envelope, owned by the existing anchored execution ledger.

No configuration is implicit. No new capability is granted. All accepted
reservations are charged conservatively, including revoked/uncertain work.
No rollover, credit refund, cost estimation or automatic recovery in I2/I4.
"""
from __future__ import annotations
import hashlib
import json
import math
import re
import time
import uuid

DIMS = ('actions', 'calls', 'tokens', 'cost_micros', 'checks', 'milliseconds')
TABLES = ('cle_envelope', 'cle_charge', 'cle_operation', 'cle_profile',
          'cle_backup', 'cle_action_receipt', 'cle_request', 'cle_observation')
SCHEMA = (
    "CREATE TABLE cle_envelope (singleton INTEGER PRIMARY KEY CHECK(singleton=1), id TEXT NOT NULL UNIQUE, total TEXT NOT NULL, execution TEXT NOT NULL, learning TEXT NOT NULL, deadline REAL NOT NULL)",
    "CREATE TABLE cle_charge (id TEXT PRIMARY KEY, envelope TEXT NOT NULL REFERENCES cle_envelope(id), domain TEXT NOT NULL CHECK(domain IN ('execution','learning')), amounts TEXT NOT NULL, deadline REAL NOT NULL)",
    "CREATE TABLE cle_operation (id TEXT PRIMARY KEY REFERENCES cle_charge(id), owner TEXT NOT NULL REFERENCES grants(mission), purpose TEXT NOT NULL CHECK(purpose IN ('observe','backup','restore','evidence')), binding TEXT NOT NULL, state TEXT NOT NULL CHECK(state IN ('RESERVED','ADMITTED','COMMITTED','UNCERTAIN','CANCELLED')), core_reservation TEXT UNIQUE, result_digest TEXT)",
    "CREATE TABLE cle_profile (singleton INTEGER PRIMARY KEY CHECK(singleton=1), source TEXT NOT NULL, head_seq INTEGER NOT NULL, head_digest TEXT NOT NULL, database_digest TEXT)",
    "CREATE TABLE cle_backup (id TEXT PRIMARY KEY, source TEXT NOT NULL, head_seq INTEGER NOT NULL, head_digest TEXT NOT NULL, original_digest TEXT NOT NULL, backup_digest TEXT NOT NULL, policy TEXT NOT NULL, authority_digest TEXT NOT NULL)",
    "CREATE TABLE cle_request (request_id TEXT PRIMARY KEY, operation_id TEXT NOT NULL UNIQUE REFERENCES cle_operation(id), result_json TEXT)",
    "CREATE TABLE cle_observation (handle TEXT PRIMARY KEY, proof TEXT NOT NULL UNIQUE, mission TEXT NOT NULL REFERENCES grants(mission), scope TEXT NOT NULL, request TEXT NOT NULL, claim TEXT NOT NULL, material TEXT NOT NULL, revoked INTEGER NOT NULL DEFAULT 0 CHECK(revoked IN (0,1)), propagation_pending INTEGER NOT NULL DEFAULT 0 CHECK(propagation_pending IN (0,1)))",
    "CREATE TABLE cle_action_receipt (action_id TEXT PRIMARY KEY, mission TEXT NOT NULL REFERENCES grants(mission), execution_id TEXT NOT NULL UNIQUE REFERENCES executions(id), event_seq INTEGER NOT NULL UNIQUE, event_digest TEXT NOT NULL, source TEXT NOT NULL, kind TEXT NOT NULL CHECK(kind IN ('calculate','finish')), closure_seq INTEGER, closure_digest TEXT)",
)
MAX_AMOUNT = 2**53-1
MAX_GLOBAL_ACTIONS = 1000
HEX32 = re.compile(r'[0-9a-f]{32}\Z')
HEX64 = re.compile(r'[0-9a-f]{64}\Z')


def deny(code):
    from security_control import SecurityDenied
    raise SecurityDenied(code)


def canonical(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=True, separators=(',', ':'), allow_nan=False)


def digest(value):
    return hashlib.sha256(canonical(value).encode('ascii')).hexdigest()


def amounts(value):
    if type(value) is not dict or set(value) != set(DIMS):
        deny('cle_invalid_budget_dimensions')
    if any(type(n) is not int or not 0 <= n <= MAX_AMOUNT for n in value.values()):
        deny('cle_invalid_budget_amount')
    return dict(value)


def vector(**kw):
    return amounts({k: kw.get(k, 0) for k in DIMS})


def installed(db):
    found = {r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")} & set(TABLES)
    if found and found != set(TABLES):
        deny('cle_ledger_incomplete')
    return bool(found)


def require_transaction(db):
    if not db.in_transaction:
        deny('cle_transaction_required')


def activate(db, *, total, execution, learning, deadline, now=None):
    """Trusted, one-time offline envelope; no replacement or new grant IDs.

    Call only in the common authority transaction after acquiring its slot.
    Existing execution history is not retroactively included: the epoch starts
    here, after all prior operations are terminal. Unknown old work blocks.
    """
    require_transaction(db)
    now = time.time() if now is None else now
    t, e, l = map(amounts, (total, execution, learning))
    if any(e[k]+l[k]>t[k] for k in DIMS) or not 1<=t['actions']<=MAX_GLOBAL_ACTIONS:
        deny('cle_budget_overallocated')
    if any(v['cost_micros'] for v in (t,e,l)) or any(l[k] for k in ('calls','tokens')):
        deny('cle_only_zero_cost_offline_learning')
    if type(deadline) not in (int,float) or not math.isfinite(deadline) or not now<deadline<=now+86400:
        deny('cle_invalid_deadline')
    if installed(db):
        deny('cle_envelope_already_exists')
    if db.execute("SELECT 1 FROM executions WHERE state IN ('reserved','started','cancel_requested','uncertain') LIMIT 1").fetchone():
        deny('cle_prior_execution_unresolved')
    for stmt in SCHEMA:
        db.execute(stmt)
    ident = uuid.uuid4().hex
    db.execute('INSERT INTO cle_envelope VALUES(1,?,?,?,?,?)', (ident,canonical(t),canonical(e),canonical(l),deadline))
    return ident


def envelope(db):
    if not installed(db):
        return None
    row = db.execute('SELECT id,total,execution,learning,deadline FROM cle_envelope WHERE singleton=1').fetchone()
    if row is None:
        deny('cle_envelope_missing')
    ident,t,e,l,deadline = tuple(row)
    if not HEX32.fullmatch(ident) or type(deadline) not in (int,float) or not math.isfinite(deadline):
        deny('cle_envelope_invalid')
    t,e,l = (amounts(json.loads(v)) for v in (t,e,l))
    if any(e[k]+l[k]>t[k] for k in DIMS) or not 1<=t['actions']<=MAX_GLOBAL_ACTIONS:
        deny('cle_envelope_invalid')
    return ident,t,e,l,deadline


def usage(db):
    env = envelope(db)
    if env is None:
        return None
    ident,t,e,l,deadline = env
    spent = {d:vector() for d in ('execution','learning')}
    for epoch,domain,raw,end in db.execute('SELECT envelope,domain,amounts,deadline FROM cle_charge'):
        if epoch!=ident or domain not in spent or end>deadline:
            deny('cle_charge_invalid')
        a=amounts(json.loads(raw))
        for k in DIMS: spent[domain][k]+=a[k]
    if any(spent['execution'][k]>e[k] or spent['learning'][k]>l[k] or
           spent['execution'][k]+spent['learning'][k]>t[k] for k in DIMS):
        deny('cle_budget_integrity')
    return {'id':ident,'total':t,'execution':e,'learning':l,'charged':spent,'deadline':deadline}


def reserve(db, ident, domain, requested, now):
    require_transaction(db)
    info=usage(db)
    if info is None:
        deny('cle_global_envelope_required')
    req=amounts(requested)
    if domain not in ('execution','learning') or not HEX32.fullmatch(ident) or req['actions']<1 or req['milliseconds']<1:
        deny('cle_invalid_charge')
    end=now+req['milliseconds']/1000
    if end>info['deadline'] or any(info['charged'][domain][k]+req[k]>info[domain][k] or
            sum(v[k] for v in info['charged'].values())+req[k]>info['total'][k] for k in DIMS):
        deny('cle_global_budget_exhausted')
    db.execute('INSERT INTO cle_charge VALUES(?,?,?,?,?)',(ident,info['id'],domain,canonical(req),end))
    return end


def execution_amounts(request):
    # No tariff inference: this first envelope refuses network destinations and
    # all unknown financial exposure. Restricted policy remains independently in force.
    if request.destination not in ('','local'):
        deny('cle_unpriced_destination_denied')
    return vector(actions=1,calls=request.calls,tokens=request.tokens,milliseconds=request.seconds*1000)


def execution_slot(db, owner):
    slot=db.execute('SELECT owner,kind FROM execution_activity').fetchone()
    if slot is None or slot[0]!=owner or slot[1] not in ('classic','autonomous','operator'):
        deny('cle_execution_activity_denied')


def reserve_execution(db, ident, request, now):
    if installed(db):
        execution_slot(db,request.mission_id)
        reserve(db,ident,'execution',execution_amounts(request),now)


def check_execution(db, ident, request, now):
    if not installed(db):
        return
    execution_slot(db,request.mission_id)
    row=db.execute('SELECT domain,amounts,deadline FROM cle_charge WHERE id=?',(ident,)).fetchone()
    if row is None or row[0]!='execution' or amounts(json.loads(row[1]))!=execution_amounts(request):
        deny('cle_execution_charge_missing')
    # For executions the base authority's reservation TTL is distinct from
    # the effect deadline, which starts at dispatch. Preserve full duration
    # from dispatch, while never exceeding the common envelope. This hook is
    # called only by SecurityControl.dispatch before its RESERVED->STARTED.
    end=now+request.seconds
    if end>envelope(db)[4]:
        deny('cle_global_deadline')
    require_transaction(db)
    db.execute('UPDATE cle_charge SET deadline=? WHERE id=?',(end,ident))


def check_running_execution(db, ident, owner, now):
    if installed(db):
        execution_slot(db,owner)
        row=db.execute('SELECT domain,envelope,deadline FROM cle_charge WHERE id=?',(ident,)).fetchone()
        env=envelope(db)
        if row is None or tuple(row[:2])!=('execution',env[0]) or now>=min(env[4],row[2]):
            deny('cle_execution_charge_missing_or_expired')


def unresolved(db):
    return installed(db) and bool(db.execute("SELECT 1 FROM cle_operation WHERE state IN ('RESERVED','ADMITTED','UNCERTAIN') LIMIT 1").fetchone())


def recover(db):
    """Only called by the existing exclusive startup recovery transaction."""
    if installed(db):
        db.execute("UPDATE cle_operation SET state='UNCERTAIN' WHERE state IN ('RESERVED','ADMITTED')")


def revoke(db, owner=None):
    if installed(db):
        query="UPDATE cle_operation SET state='UNCERTAIN' WHERE state IN ('RESERVED','ADMITTED')"
        db.execute(query+(' AND owner=?' if owner is not None else ''), (owner,) if owner is not None else ())
        # Revocation is authoritative even in OFF or if Learning DB is absent.
        # Emergency Stop conservatively tombstones all registered proofs.
        q='UPDATE cle_observation SET revoked=1, propagation_pending=1 WHERE revoked=0'
        db.execute(q+(' AND mission=?' if owner is not None else ''), (owner,) if owner is not None else ())


def operation(db, owner, purpose, binding, requested, now):
    require_transaction(db)
    if unresolved(db):
        deny('cle_reconciliation_required')
    if purpose not in ('observe','backup','restore','evidence') or not HEX64.fullmatch(binding):
        deny('cle_invalid_operation')
    if purpose=='evidence':
        # No SHADOW admission in this delivery. Port is prepared separately.
        deny('cle_shadow_not_authorized')
    from security_control import POLICY
    slot=db.execute('SELECT owner,kind FROM execution_activity').fetchone()
    ctl=db.execute('SELECT policy,stopped FROM control WHERE singleton=1').fetchone()
    grant=db.execute('SELECT policy,revoked,deadline FROM grants WHERE mission=?',(owner,)).fetchone()
    req=amounts(requested)
    if (slot is None or tuple(slot)!=(owner,'shadow') or ctl is None or tuple(ctl)!=(POLICY.identity,0)
            or grant is None or tuple(grant[:2])!=(POLICY.identity,0) or now+req['milliseconds']/1000>grant[2]
            or req['actions']!=1 or any(req[k] for k in ('calls','tokens','cost_micros','checks'))):
        deny('cle_operation_admission_denied')
    ident=uuid.uuid4().hex
    reserve(db,ident,'learning',requested,now)
    db.execute("INSERT INTO cle_operation VALUES(?,?,?,?,'RESERVED',NULL,NULL)",(ident,owner,purpose,binding))
    return ident


def check_operation(db, ident, owner, purpose, binding, now, *, states=('ADMITTED',), slot_kind='shadow'):
    from security_control import POLICY
    info=envelope(db)
    if info is None:
        deny('cle_global_envelope_required')
    if slot_kind!='shadow':
        if slot_kind!='operator' or purpose!='evidence' or not db.execute("SELECT 1 FROM sqlite_master WHERE name='cle_active_profile' AND type='table'").fetchone():deny('cle_operation_inactive')
        import cle_active_profile as active
        active.require_active_harness()
    slot=db.execute('SELECT owner,kind FROM execution_activity').fetchone()
    ctl=db.execute('SELECT policy,stopped FROM control WHERE singleton=1').fetchone()
    grant=db.execute('SELECT policy,revoked,deadline FROM grants WHERE mission=?',(owner,)).fetchone()
    row=db.execute('SELECT o.owner,o.purpose,o.binding,o.state,c.domain,c.deadline,c.amounts,c.envelope FROM cle_operation o JOIN cle_charge c ON c.id=o.id WHERE o.id=?',(ident,)).fetchone()
    if ctl is None or tuple(ctl)!=(POLICY.identity,0) or grant is None or grant[0]!=POLICY.identity or grant[1] or slot is None or tuple(slot)!=(owner,slot_kind) or row is None or tuple(row[:3])!=(owner,purpose,binding) or row[3] not in states or row[4]!='learning' or row[7]!=info[0] or now>=min(grant[2],row[5],info[4]):
        deny('cle_operation_inactive')
    return amounts(json.loads(row[6]))


def record_action(db, mission, action, execution, seq, kind, closure_seq=None):
    """Operational receipt, not Learning evidence. Only in an explicit envelope.

    Called in the SAME transaction as successful action + checkpoint commit.
    Old missions without exact links remain unavailable for evidence admission.
    """
    if not installed(db) or kind not in ('calculate','finish'):
        return
    require_transaction(db)
    if not all(isinstance(v,str) and HEX32.fullmatch(v) for v in (mission,action,execution)):
        deny('cle_receipt_identity')
    ledger=db.execute('SELECT mission,action,state,cleanup FROM executions WHERE id=?',(execution,)).fetchone()
    row=db.execute('SELECT mission,created,kind,payload FROM agent_events WHERE seq=?',(seq,)).fetchone()
    source=db.execute('SELECT source_id FROM agent_journal_meta WHERE singleton=1').fetchone()
    if ledger is None or tuple(ledger)!=(mission,kind,'succeeded',1) or row is None or row[0]!=mission or row[2]!='action_finished' or source is None or not HEX32.fullmatch(source[0]):
        deny('cle_receipt_unconfirmed')
    payload=json.loads(row[3])
    if payload.get('id')!=action or payload.get('kind')!=kind or payload.get('journal',{}).get('operational_status')!='succeeded':
        deny('cle_receipt_unconfirmed')
    charge=db.execute('SELECT domain FROM cle_charge WHERE id=?',(execution,)).fetchone()
    if charge is None or charge[0]!='execution':deny('cle_receipt_uncharged')
    closure_digest=None
    if kind=='finish':
        closure=db.execute('SELECT mission,created,kind,payload FROM agent_events WHERE seq=?',(closure_seq,)).fetchone()
        if (type(closure_seq) is not int or closure_seq<=seq or closure is None or closure[0]!=mission
                or closure[2] not in ('completed','completed_unreviewed') or payload.get('status')!=closure[2]):
            deny('cle_closure_unconfirmed')
        closure_digest=event_digest(closure_seq,closure)
    elif closure_seq is not None:deny('cle_closure_unexpected')
    db.execute('INSERT INTO cle_action_receipt VALUES(?,?,?,?,?,?,?,?,?)',(action,mission,execution,seq,event_digest(seq,row),source[0],kind,closure_seq,closure_digest))


def event_digest(seq,row):
    return digest([seq,*tuple(row)])


def request_record(db, request_id, purpose, binding):
    """Exact replay of committed receipt only. Never replay a pending effect."""
    if type(request_id) is not str or not HEX32.fullmatch(request_id):
        deny('cle_invalid_request_id')
    if not installed(db):
        return None
    row=db.execute("SELECT o.id,o.purpose,o.binding,o.state,o.result_digest,r.result_json FROM cle_request r JOIN cle_operation o ON o.id=r.operation_id WHERE r.request_id=?",(request_id,)).fetchone()
    if row is None:
        return None
    ident,p,b,state,expected,raw=tuple(row)
    if (p,b)!=(purpose,binding):deny('cle_request_binding_conflict')
    if state!='COMMITTED':deny('cle_request_'+state.lower())
    if raw is None:deny('cle_request_receipt_missing')
    result=json.loads(raw)
    if (canonical(result)!=raw or type(result) is not dict or result.get('operation')!=ident
            or result.get('request_id')!=request_id or digest(result)!=expected):
        deny('cle_request_receipt_invalid')
    return result


def bind_request(db, request_id, ident):
    require_transaction(db)
    if type(request_id) is not str or not HEX32.fullmatch(request_id):deny('cle_invalid_request_id')
    db.execute('INSERT INTO cle_request VALUES(?,?,NULL)',(request_id,ident))


def commit_request(db, ident, result):
    require_transaction(db)
    if result.get('operation')!=ident:deny('cle_request_receipt_invalid')
    raw=canonical(result)
    if len(raw)>16384:deny('cle_request_receipt_limit')
    if db.execute('UPDATE cle_request SET result_json=? WHERE operation_id=? AND request_id=? AND result_json IS NULL',(raw,ident,result.get('request_id'))).rowcount!=1:
        deny('cle_request_receipt_conflict')
    if db.execute("UPDATE cle_operation SET state='COMMITTED',result_digest=? WHERE id=? AND state='ADMITTED'",(digest(result),ident)).rowcount!=1:
        deny('cle_request_commit_conflict')
