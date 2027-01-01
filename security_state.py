"""Independent recovery anchor for the shared host execution ledger.

A precommit anchor is durable before the corresponding SQLite commit. A crash
between them deliberately requires reconciliation, never automatic reset. The
anchor detects missing/older/incompletely restored security tables, including
operator-only history. It is not a trusted external backup or anti-malware seal.
"""
from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import tempfile

TABLES=('control','grants','executions','execution_activity')
ANCHOR='.nazera-security-state.json'
_OPERATOR_BUSY_MS=100
_DEFAULT_BUSY_MS=20000
RELATED={
    'quota.sqlite':('.nazera-quota-state.json',('calls','external_calls','quota_execution_links','cooldown'),'quota_execution_links'),
    'providers.sqlite':('.nazera-provider-state.json',('config','usage','usage_execution_links','telemetry'),'usage_execution_links'),
}

def deny():
    from security_control import SecurityDenied
    return SecurityDenied('security_state_reconciliation_required')

def anchor_path(path):
    path=Path(path)
    return path.parent/RELATED.get(path.name,(ANCHOR,TABLES,None))[0]

# Strict optional B+ relation. It is included only in the common host anchor.
REVISION_TABLE='classic_revision_edges'
REVISION_SCHEMA="""CREATE TABLE classic_revision_edges (
    revision_id TEXT PRIMARY KEY NOT NULL,
    predecessor TEXT NOT NULL UNIQUE,
    successor TEXT NOT NULL UNIQUE,
    proposal_sha256 TEXT NOT NULL UNIQUE,
    decision_id TEXT NOT NULL UNIQUE,
    payload TEXT NOT NULL,
    CHECK(predecessor<>successor)
)"""
REVISION_LIMIT=256*1024

def revision_json(value):
    return json.dumps(value,ensure_ascii=True,sort_keys=True,allow_nan=False,separators=(',',':'))

def revision_digest(value):
    raw=revision_json(value).encode('ascii')
    if len(raw)>REVISION_LIMIT:raise deny()
    return hashlib.sha256(raw).hexdigest()

def _hex(value,size):
    return type(value) is str and len(value)==size and all(c in '0123456789abcdef' for c in value)

def revision_exists(db):
    schema=db.execute("SELECT sql FROM sqlite_master WHERE type='table' AND name=?",(REVISION_TABLE,)).fetchone()
    if schema is not None:
        if schema[0]!=REVISION_SCHEMA:raise deny()
        # Reject any extra index/trigger or changed uniqueness definition.
        indexes=db.execute("PRAGMA index_list(classic_revision_edges)").fetchall()
        cols=set()
        for row in indexes:
            if row[2]!=1 or row[3] not in ('u','pk') or row[4]!=0:raise deny()
            expected=db.execute("SELECT name FROM pragma_index_info(?)",(row[1],)).fetchall()
            if len(expected)!=1:raise deny()
            cols.add(expected[0][0])
        if len(indexes)!=5 or cols!={'revision_id','predecessor','successor','proposal_sha256','decision_id'}:
            raise deny()
        if db.execute("SELECT 1 FROM sqlite_master WHERE type='trigger' AND tbl_name=?",(REVISION_TABLE,)).fetchone():raise deny()
    return schema is not None

def revision_payload(row):
    rid,old,new,proposal,decision,raw=tuple(row)
    if not (_hex(rid,32) and _hex(old,12) and _hex(new,12) and old!=new
            and _hex(proposal,64) and _hex(decision,32) and type(raw) is str and len(raw)<=REVISION_LIMIT):
        raise deny()
    try:
        v=json.loads(raw)
        if (type(v) is not dict or set(v)!={'version','revision_id','predecessor','successor','proposal_sha256','decision_id','proposal'}
                or v['version']!='classic_revision_bplus_v1' or revision_json(v)!=raw
                or (v['revision_id'],v['predecessor'],v['successor'],v['proposal_sha256'],v['decision_id'])!=(rid,old,new,proposal,decision)
                or revision_digest(v['proposal'])!=proposal
                or v['proposal']['predecessor']!=old or v['proposal']['successor']!=new):
            raise deny()
        p=v['proposal']
        if set(p)!={'predecessor','successor','checkpoint_sha256','receipts','historical_families','new_families','routes','limits','grant','quota_links','plan'} or not _hex(p['checkpoint_sha256'],64):
            raise deny()
        from security_control import _validate_classic_receipt
        if type(p['receipts']) is not list or len(p['receipts'])!=2:raise deny()
        for r in p['receipts']:
            _validate_classic_receipt(r)
            if r['mission_id']!=old or r['version']!='classic_v1' or r['kind']!='delegate' or not r['selected'] or r['superseded'] or r['terminal_state']!='succeeded':
                raise deny()
        if (type(p['historical_families']) is not list or len(p['historical_families'])!=2
                or any(type(f) is not str or not 1<=len(f)<=160 for f in p['historical_families'])
                or p['historical_families'][0]==p['historical_families'][1]
                or type(p['routes']) is not list or len(p['routes'])!=2 or len(set(p['routes']))!=2
                or any(type(r) is not str or not r.startswith('gemini:') or not 8<=len(r)<=160 for r in p['routes'])):raise deny()
        families=p['new_families']
        if type(families) is not list or len(families)!=2 or any(type(f) is not str or not 1<=len(f)<=160 for f in families) or families[1] in (*p['historical_families'],families[0]):raise deny()
        links=p['quota_links']
        if type(links) is not list or len(links)!=2:raise deny()
        for link,receipt in zip(links,p['receipts']):
            if (set(link)!={'execution_id','model','row_id'} or link['execution_id']!=receipt['execution_id'] or link['model']!=receipt['route'][7:]
                    or type(link['row_id']) is not int or not 0<link['row_id']<10**18):raise deny()
        if links[0]['row_id']==links[1]['row_id']:raise deny()
        g=p['grant'];limits=p['limits'];plan=p['plan']
        dims={'actions','calls','tokens','seconds','deadline'}
        if set(limits)!=dims or set(g)!=dims|{'policy','revoked','capabilities','routes','cloud_data'} or g['revoked']!=0:
            raise deny()
        if any(type(limits[k]) is not int or not 0<limits[k]<=g[k] for k in dims-{'deadline'}) or limits['deadline']!=g['deadline']:
            raise deny()
        if not set(p['routes'])<=set(json.loads(g['routes'])) or 'delegate' not in json.loads(g['capabilities']) or 'LOCAL' not in json.loads(g['cloud_data']):
            raise deny()
        if (set(plan)!={'id','goal','title','mode','providers','models','external_routes','profile','budget','security_deadline','advisor','tasks'}
                or plan['id']!=new or plan['mode']!='live' or plan['providers']!=['gemini'] or plan['models']!=sorted(r[7:] for r in p['routes'])
                or plan['external_routes']!=[] or plan['advisor'] is not False or plan['budget']!=limits['calls']
                or plan['security_deadline']!=limits['deadline'] or type(plan['tasks']) is not list or len(plan['tasks'])!=2):
            raise deny()
        for task,kind in zip(plan['tasks'],('work','review')):
            if (set(task)!={'id','kind','attempt','digest'} or task['kind']!=kind
                    or type(task['id']) is not str or not task['id'].startswith('r') or not _hex(task['id'][1:],20)
                    or not _hex(task['attempt'],32) or not _hex(task['digest'],64)):
                raise deny()
        if plan['tasks'][0]['id']==plan['tasks'][1]['id'] or plan['tasks'][0]['attempt']==plan['tasks'][1]['attempt']:raise deny()
        return v
    except (ValueError,TypeError,KeyError,RecursionError):raise deny() from None

def revision_for(db,mid):
    if not revision_exists(db):return None
    if not getattr(db,'_checked',False) or not db.in_transaction:raise deny()
    rows=db.execute("SELECT * FROM classic_revision_edges WHERE predecessor=? OR successor=?",(mid,mid)).fetchall()
    if len(rows)>1:raise deny()
    return revision_payload(rows[0]) if rows else None

def append_revision(db,value):
    if not getattr(db,'_checked',False) or not db.in_transaction or not db._before:raise deny()
    if not revision_exists(db):db.execute(REVISION_SCHEMA)
    old,new=value['predecessor'],value['successor']
    if revision_for(db,old) or revision_for(db,new):raise deny()
    row=(value['revision_id'],old,new,value['proposal_sha256'],value['decision_id'],revision_json(value))
    revision_payload(row)
    db.execute("INSERT INTO classic_revision_edges VALUES(?,?,?,?,?,?)",row)

# NZ426 Slice A: exact optional column, only enabled in independently pinned
# disposable NZ418 owner fixture. No change to legacy digest or anchor format.
def _project_metadata_present(db):
    return db.execute("SELECT 1 FROM sqlite_master WHERE lower(name) IN "
                      "('project_scope_version','projects','conversations','conversation_messages') LIMIT 1").fetchone() is not None


def _continuation_schema(db):
    from security_control import _SCHEMA
    base=next(q.strip() for q in _SCHEMA.split(';') if q.strip().startswith('CREATE TABLE executions ('))
    row=db.execute("SELECT sql FROM sqlite_master WHERE type='table' AND name='executions'").fetchone()
    if row is None:return False
    sql=row[0]
    if type(sql) is not str:raise deny()
    if 'continuation_binding' not in sql.lower():return False
    variants={base[:-1]+', continuation_binding TEXT)',base[:-1]+', result_binding TEXT, continuation_binding TEXT)',
              base[:-1]+', continuation_binding TEXT, result_binding TEXT)'}
    if (sql not in variants or getattr(db,'_fixture',None) is not None
            or str(getattr(db,'host_path',None)) in _BOUNDED_FIXTURES
            or _project_metadata_present(db)):raise deny()
    return True


def _continuation_event_sha(db,mid,seq):
    row=db.execute("SELECT seq,mission,created,kind,payload FROM agent_events WHERE seq=? AND mission=?",(seq,mid)).fetchone()
    import math
    if (row is None or type(seq) is not int or not 1<=seq<2**63 or type(row[2]) not in (int,float)
        or not math.isfinite(row[2]) or type(row[3]) is not str or len(row[3])>80
        or type(row[4]) is not str or len(row[4].encode("utf8"))>256*1024):raise deny()
    raw=revision_json([row[0],row[1],float(row[2]),row[3],hashlib.sha256(row[4].encode("utf8")).hexdigest()])
    return hashlib.sha256(raw.encode("ascii")).hexdigest()


def _continuation_rows(db):
    if not _continuation_schema(db):return None
    from security_control import _continuation_record
    rows=db.execute("SELECT * FROM executions ORDER BY id LIMIT 257").fetchall()
    if len(rows)>256:raise deny()
    names=[r[1] for r in db.execute("PRAGMA table_info(executions)")]
    out={};actions=set();fingerprints=set();ordinals=set();decisions=set();qualifications=set()
    for values in rows:
        row=dict(zip(names,values));v=_continuation_record(row['continuation_binding'],row)
        a=v['admission'];mid=a['mission_id'];t=v['terminal'];q=v['qualification']
        if q is not None:
            qid=q['qualification_id']
            if qid in qualifications:raise deny()
            qualifications.add(qid)
            event=db.execute("SELECT created FROM agent_events WHERE seq=? AND mission=?",(t['terminal_event_seq'],mid)).fetchone()
            if event is None or type(event[0]) not in (int,float) or not event[0]<=q['verified_at']:raise deny()
        if _continuation_event_sha(db,mid,a['started_event_seq'])!=a['started_event_sha256']:raise deny()
        if t and t['terminal_event_seq'] is not None:
            if _continuation_event_sha(db,mid,t['terminal_event_seq'])!=t['terminal_event_sha256']:raise deny()
        if t and t['state']=='succeeded' and a['role']!='director':
            from security_control import result_record_digest
            cp=db.execute('SELECT payload FROM agent_missions WHERE id=?',(mid,)).fetchone()
            if cp is None or type(cp[0]) is not str or len(cp[0].encode('utf8'))>1024*1024:raise deny()
            try:
                m=json.loads(cp[0]);records=m['evidence']
                if type(records) is not list or len(records)>256:raise deny()
                matches=[x for x in records if type(x) is dict and x.get('id')==a['action_id'] and x.get('execution_id')==a['execution_id']]
                if len(matches)!=1 or result_record_digest(matches[0])!=t['result_sha256']:raise deny()
            except (ValueError,TypeError,KeyError,RecursionError):raise deny() from None
        action=(mid,a['action_id']);fp=(mid,a['fingerprint'])
        if action in actions or fp in fingerprints:raise deny()
        actions.add(action);fingerprints.add(fp)
        if a['role']=='director':
            if a['decision_id'] in decisions:raise deny()
            decisions.add(a['decision_id'])
        if a['role']=='delegate':
            key=(mid,a['work_id'],a['ordinal'])
            if key in ordinals:raise deny()
            ordinals.add(key)
        out[row['id']]=v
    for v in out.values():
        a=v['admission']
        if a['role']=='director':continue
        parent=out.get(a['decision_execution_id'])
        if parent is None:raise deny()
        pa=parent['admission'];pt=parent['terminal']
        if (pa['role']!='director' or pa['mission_id']!=a['mission_id'] or pa['decision_id']!=a['decision_id']
                or pa['step']!=a['step'] or pt is None or pt['state']!='succeeded'
                or pt['cleanup']!=1 or pt['result_sha256']!=a['action_sha256']):raise deny()
    _continuation_reconcile(db,out)
    return out


def _continuation_reconcile(db,records):
    """All-state admission charges are a consistency oracle, never a refund.
    This runs only for the explicit continuation schema, including the empty
    enabled fixture; legacy checkpoint/ledger semantics are untouched.
    """
    from adaptive_budget_snapshot import _pairs,MAX_CHECKPOINT
    # The optional schema is single-mission, new-only. Do not silently adopt
    # a missing checkpoint or an unrelated mission even with a fresh pin.
    rows=db.execute("""SELECT id,CASE WHEN typeof(payload)='text'
        AND length(CAST(payload AS BLOB))<=? THEN payload END
        FROM agent_missions LIMIT 2""",(MAX_CHECKPOINT,)).fetchall()
    if len(rows)!=1 or not _hex(rows[0][0],32) or type(rows[0][1]) is not str:raise deny()
    mid,raw=rows[0]
    keys=("steps","local","cloud","tool")
    counts=dict.fromkeys(keys,0);directors=[];children=set()
    try:
        m=json.loads(raw,object_pairs_hook=_pairs)
        if (type(m) is not dict or m.get("id")!=mid or type(m.get("used")) is not dict
            or set(m["used"])!=set(keys) or type(m.get("limits")) is not dict
            or set(m["limits"])!=set(keys)|{"seconds"} or type(m.get("routes")) is not list
            or len(m["routes"])>40 or any(type(r) is not str for r in m["routes"])
            or any(type(m["used"][k]) is not int or type(m["limits"][k]) is not int
                   or not 0<=m["used"][k]<=m["limits"][k] for k in keys)):raise deny()
        for v in records.values():
            a=v["admission"];role=a["role"];route=a["destination"]
            if a["mission_id"]!=mid:raise deny()
            if role=="director":
                counts["steps"]+=1
                directors.append((a["started_event_seq"],a["step"]))
            else:
                parent=a["decision_execution_id"]
                if parent in children:raise deny()
                children.add(parent)
            # Same charge semantics as begin_decision/begin_action: director
            # is both one step and one model route; stop/finish are not tools.
            if role in ("director","delegate","review"):
                if route=="local":counts["local"]+=1
                elif route and route in m["routes"]:counts["cloud"]+=1
                else:raise deny()
            elif role in ("calculate","isa","inspect","research","data","lab","simulate"):
                counts["tool"]+=1
            elif role not in ("stop","finish"):raise deny()
        directors.sort()
        if (len({seq for seq,_ in directors})!=len(directors)
            or [step for _,step in directors]!=list(range(1,counts["steps"]+1))
            or counts!=m["used"]):raise deny()
        # Even a newly re-pinned checkpoint cannot enlarge the original cap.
        # Compare with every immutable admission, not only the active row.
        for v in records.values():
            limits=v["admission"]["original_hard_cap"]["mission"]
            if any(counts[k]>limits[k] for k in keys):raise deny()
    except (ValueError,TypeError,KeyError,RecursionError,OverflowError):raise deny() from None


from dataclasses import dataclass as _ContinuationDataclass

@_ContinuationDataclass(frozen=True,slots=True)
class _ContinuationWriterScope:
    db:object
    owner:object
    permit:object


def _continuation_scope(db,scope):
    import adaptive_budget_snapshot as native
    if (getattr(db,'_fixture',None) is not None or type(db._before) is not str
            or _project_metadata_present(db)
            or type(scope) is not _ContinuationWriterScope or scope.db is not db
            or type(scope.permit) is not native.FixturePermit or scope.permit.ledger_sha256!=db._before
            or native._owner(scope.owner,scope.permit.identity)!=db.host_path):raise deny()
    _require_policy_owner(db.host_path,None)
    native._anchor(db.host_path,scope.permit)
    return scope


def _continuation_fixture_check(db,owner,permit,*,enabled):
    """Reuse exact independent NZ418 owner/anchor/checkpoint/journal ports.
    No live path selector; caller must already own the checked writer."""
    import adaptive_budget_snapshot as native
    try:
        if (type(db) is not HostConnection or not db.in_transaction or not db._checked
                or getattr(db,'_fixture',None) is not None or type(db._before) is not str
                or _project_metadata_present(db) or db.execute('PRAGMA query_only').fetchone()[0]!=0
                or type(permit) is not native.FixturePermit
                or not all(_hex(v,64) for v in (permit.anchor_sha256,permit.ledger_sha256,permit.checkpoint_sha256,permit.journal_sha256))
                or not native.integer(permit.as_of,1,2**53) or not native.integer(permit.now,permit.as_of,2**53)
                or permit.now-permit.as_of>native.budget.MAX_AGE):raise deny()
        _require_policy_owner(db.host_path,None)
        path=native._owner(owner,permit.identity)
        if path!=db.host_path or db._before!=permit.ledger_sha256:raise deny()
        native._anchor(path,permit)
        mode=_continuation_schema(db)
        if mode!=enabled:raise deny()
        if not enabled:native._catalog(db)
        else:
            # Compare exact catalog against the accepted legacy inventory, with
            # only one of the two allowed additive column orders.
            class _Rows(list):
                def fetchall(self):return self
            class _CatalogView:
                def execute(self,sql,params=()):
                    rows=db.execute(sql,params).fetchall()
                    return _Rows([tuple(r[:3])+(r[3].replace(', continuation_binding TEXT',''),)
                            if r[1]=='executions' and r[0]=='table' else tuple(r) for r in rows])
            native._catalog(_CatalogView())
        mid=permit.identity.mission_id
        if (db.execute('SELECT id FROM agent_missions LIMIT 2').fetchall()!=[(mid,)]
                or db.execute('SELECT 1 FROM missions LIMIT 1').fetchone()
                or db.execute('SELECT mission FROM grants LIMIT 2').fetchall()!=[(mid,)]
                or db.execute('SELECT 1 FROM agent_events WHERE mission<>? LIMIT 1',(mid,)).fetchone()
                or db.execute('SELECT source_id,schema_version FROM agent_journal_meta').fetchall()!=[(permit.identity.source_id,'1.0')]):raise deny()
        db.create_function('nz418_sha',1,native._sha,deterministic=True)
        db.create_function('nz418_record',1,native._record_hash,deterministic=True)
        if not enabled:
            data,limits,used,approved,pause,counts,inflight=native._checkpoint(db,permit)
            native._grant(db,mid,data,limits,approved)
            if inflight is not None or any(getattr(used,k) for k in ('steps','local','cloud','tool')):raise deny()
            if any(counts.values()) or db.execute('SELECT 1 FROM executions LIMIT 1').fetchone():raise deny()
        else:
            raw=db.execute('SELECT payload FROM agent_missions WHERE id=?',(mid,)).fetchone()[0]
            if native._sha(raw.encode('utf8'))!=permit.checkpoint_sha256:raise deny()
        native._events(db,permit)
        return mid
    except Exception:raise deny() from None


def _enable_continuation_fixture(db,owner,permit):
    # Explicit, one-use DDL in existing checked transaction; no creation or
    # repair. Owner must verify the new anchor independently after commit.
    _continuation_fixture_check(db,owner,permit,enabled=False)
    if db.execute('SELECT stopped FROM control').fetchone()[0]!=0:raise deny()
    import stop_signal
    if stop_signal.requested(db.host_path.parent):raise deny()
    db.execute('ALTER TABLE executions ADD COLUMN continuation_binding TEXT')
    if not _continuation_schema(db):raise deny()
    db._continuation_transition=_ContinuationWriterScope(db,owner,permit)


def _continuation_commit_guard(db):
    before=getattr(db,'_continuation_before',None)
    after=_continuation_rows(db)
    if before is None:
        if after is not None:
            if after:raise deny()
            _continuation_scope(db,getattr(db,'_continuation_transition',None))
    else:
        if after is None or not set(before)<=set(after):raise deny()
        qualified=[]
        for key,old in before.items():
            new=after[key]
            if old['admission']!=new['admission'] or old['terminal'] is not None and old['terminal']!=new['terminal']:raise deny()
            if old['qualification']!=new['qualification']:
                if old['qualification'] is not None or new['qualification'] is None or old['terminal'] is None:raise deny()
                qualified.append(key)
            t=new['terminal']
            if old['terminal'] is None and t is not None:
                # The only terminal additions without a verified private
                # writer are common STOP/revocation/recovery uncertainty.
                conservative=(t['state'] in ('revoked','uncertain') and
                    all(t[k] is None for k in ('result_sha256','result_receipt_sha256','terminal_event_seq','terminal_event_sha256'))
                    and t['cleanup'] in (None,0) and not t['metrics_complete'])
                if not conservative:_continuation_scope(db,getattr(db,'_continuation_private',None))
        added=set(after)-set(before)
        if added:_continuation_scope(db,getattr(db,'_continuation_private',None))
        # A qualification cannot be smuggled into a newly bound execution or
        # combined with a terminal/admission change. A distinct exact scope
        # revalidates the original anchored ledger, owner and actual bytes.
        if any(after[k]['qualification'] is not None for k in added):raise deny()
        scope=getattr(db,'_continuation_qualification',None)
        if qualified or scope:
            if len(qualified)!=1 or added:raise deny()
            from continuation_partial_qualification import _commit_check
            _commit_check(db,scope,before,after,qualified[0])
    return after

def snapshot(db):
    found={r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    _,tables,activation=RELATED.get(db.host_path.name,(ANCHOR,TABLES,None))
    # Optional CLE envelope is anchored in the SAME snapshot as the existing
    # common authority. The old digest is byte-identical while CLE is absent.
    if db.host_path.name not in RELATED:
        from cle_budget import TABLES as CLE_TABLES
        cle_present=set(CLE_TABLES)&found
        if cle_present:
            if cle_present!=set(CLE_TABLES) or not set(tables)<=found:raise deny()
            tables=(*tables,*CLE_TABLES)
        # Optional SHADOW manifest is additive. Absence preserves CP03 digest;
        # removing an existing manifest changes the expected anchored digest.
        if 'cle_shadow_profile' in found:
            if cle_present!=set(CLE_TABLES):raise deny()
            tables=(*tables,'cle_shadow_profile')
        # CP05 experimental administrative journal and manifest are one group.
        # Do not silently adopt a partial installation or combine SHADOW and ACTIVE.
        active=('cle_active_profile','cle_active_admin')
        active_present=set(active)&found
        if active_present:
            if active_present!=set(active) or cle_present!=set(CLE_TABLES) or 'cle_shadow_profile' in found:
                raise deny()
            tables=(*tables,*active)
        if REVISION_TABLE in found:
            if not set(TABLES)<=found or not revision_exists(db):raise deny()
            ids=set()
            for row in db.execute("SELECT * FROM classic_revision_edges ORDER BY revision_id"):
                e=revision_payload(row)
                pair={e['predecessor'],e['successor']}
                if ids & pair:raise deny()
                ids.update(pair)
            tables=(*tables,REVISION_TABLE)
    present=set(tables)&found
    if not present or activation is not None and activation not in found:return None
    if present!=set(tables):raise deny()
    if 'executions' in tables and _continuation_schema(db):_continuation_rows(db)
    h=hashlib.sha256()
    for table in tables:
        schema=db.execute("SELECT sql FROM sqlite_master WHERE name=?",(table,)).fetchone()
        h.update(json.dumps(tuple(schema),ensure_ascii=True).encode()+b'\n')
        query=('SELECT rowid,* FROM '+table+' ORDER BY rowid' if activation else 'SELECT * FROM '+table+' ORDER BY 1')
        for row in db.execute(query):
            h.update(json.dumps(tuple(row),ensure_ascii=True,allow_nan=False,separators=(',',':')).encode()+b'\n')
    return h.hexdigest()

# NZ393 fixture-only protected mode. Legacy snapshot is deliberately untouched.
ledger_v1 = snapshot

from dataclasses import dataclass
import time
import threading


@dataclass(frozen=True)
class SnapshotPair:
    ledger_sha256: str
    metadata_sha256: str


@dataclass(frozen=True)
class FixtureIdentity:
    # Trusted fixture owner's independent observations. Not native attestation.
    profile: str
    workspace: str
    database: str
    profile_identity: tuple
    workspace_identity: tuple
    database_identity: tuple
    lock_identities: tuple
    # Assigned once by fixture construction and freshly observed by its owner.
    metadata_policy: str | None = None


PROJECT_METADATA_BOUNDS_V1 = 'PROJECT_METADATA_BOUNDS_V1'
PROJECT_MISSION_HANDOFF_V1 = 'PROJECT_MISSION_HANDOFF_V1'
PROJECT_MISSION_DEMO_EXECUTION_V1 = 'PROJECT_MISSION_DEMO_EXECUTION_V1'
PROJECT_MISSION_LOCAL_TURN_V1 = 'PROJECT_MISSION_LOCAL_TURN_V1'
PROJECT_MISSION_GEMINI_TURN_V1 = 'PROJECT_MISSION_GEMINI_TURN_V1'
from software_execution_policy import POLICY_NAME as PROJECT_MISSION_SOFTWARE_DELIVERY_V1
from research_execution_policy import POLICY_NAME as PROJECT_MISSION_RESEARCH_DELIVERY_V1
from pump_execution_policy import POLICY_NAME as PROJECT_MISSION_PUMP_DEMAND_V1
_RESEARCH_PHASES=('research_decision','research_action','research_dispatch','research_close')
_PUMP_PHASES=('pump_decision','pump_action','pump_dispatch','pump_close')
_SOFTWARE_PHASES=('software_decision','software_action','software_dispatch','software_close')
_LOCAL_PHASES=('local_decision','local_director_dispatch','local_effect','local_transport','local_action','local_tool_dispatch','local_close')
_GEMINI_PHASES=('gemini_decision','gemini_dispatch','gemini_effect','gemini_quota','gemini_transport','gemini_action','gemini_tool_dispatch','gemini_close')
_EXECUTION_POLICIES = (PROJECT_MISSION_DEMO_EXECUTION_V1,PROJECT_MISSION_LOCAL_TURN_V1,PROJECT_MISSION_GEMINI_TURN_V1,PROJECT_MISSION_SOFTWARE_DELIVERY_V1,PROJECT_MISSION_RESEARCH_DELIVERY_V1,PROJECT_MISSION_PUMP_DEMAND_V1)
_HANDOFF_POLICIES = (PROJECT_MISSION_HANDOFF_V1,*_EXECUTION_POLICIES)
_PROJECT_POLICIES = (PROJECT_METADATA_BOUNDS_V1,*_HANDOFF_POLICIES)
_BOUNDS_TEXT_CAP = 4194304
_BOUNDS_STREAM_CAP = 4812154
_BOUNDS_CONVERSATIONS = 16
_BOUNDS_MESSAGES = 4096
# In-process lifetime identity of newly constructed bounded fixtures. Uses
# the existing fixture ownership lock only at registration/retirement;
# no persistent state, no new lock, no lookup lock in any transaction.
_BOUNDED_FIXTURES = {}


def _software_pin_for_path(path):
    pins=tuple(p for p in _BOUNDED_FIXTURES.values()
               if p.metadata_policy==PROJECT_MISSION_SOFTWARE_DELIVERY_V1)
    if not pins:return None
    resolved=Path(path).absolute().resolve()
    for pin in pins:
        if resolved==Path(pin.identity.database):return pin
    # Deny a moved/hard-link alias of a registered inode too; never use
    # this lookup as a policy selector without the exact canonical pin.
    try:info=resolved.stat()
    except FileNotFoundError:return None
    for pin in pins:
        if (info.st_dev,info.st_ino,info.st_uid)==pin.identity.database_identity:return pin
    return None


def deny_software_workspace(workspace):
    if _software_pin_for_path(Path(workspace)/'studio.sqlite') is not None:raise deny()


def _software_db_pin(db):
    # Raw connection paths are used only to DENY, never to select a policy.
    if not any(p.metadata_policy==PROJECT_MISSION_SOFTWARE_DELIVERY_V1
               for p in _BOUNDED_FIXTURES.values()):return None
    rows=db.execute('PRAGMA database_list').fetchall()
    actual=[_software_pin_for_path(row[2]) for row in rows if row[2]]
    actual=[pin for pin in actual if pin is not None]
    if type(db) is HostConnection:
        attached=getattr(db,'_fixture',None)
        pin=_software_pin_for_path(db.host_path)
        if (actual or pin is not None or
                (type(attached) is FixturePin and attached.metadata_policy==PROJECT_MISSION_SOFTWARE_DELIVERY_V1)):
            if (pin is None or attached is not pin or actual!=[pin]
                    or str(db.host_path)!=pin.identity.database):raise deny()
            return pin
    elif actual:raise deny()
    return None


def _research_pin_for_path(path):
    pins=tuple(p for p in _BOUNDED_FIXTURES.values()
               if p.metadata_policy==PROJECT_MISSION_RESEARCH_DELIVERY_V1)
    if not pins:return None
    resolved=Path(path).absolute().resolve()
    for pin in pins:
        if resolved==Path(pin.identity.database):return pin
    # Deny a moved/hard-link alias of a registered inode too; never use
    # this lookup as a policy selector without the exact canonical pin.
    try:info=resolved.stat()
    except FileNotFoundError:return None
    for pin in pins:
        if (info.st_dev,info.st_ino,info.st_uid)==pin.identity.database_identity:return pin
    return None


def deny_research_workspace(workspace):
    if _research_pin_for_path(Path(workspace)/'studio.sqlite') is not None:raise deny()


def _research_db_pin(db):
    # Raw connection paths are used only to DENY, never to select a policy.
    if not any(p.metadata_policy==PROJECT_MISSION_RESEARCH_DELIVERY_V1
               for p in _BOUNDED_FIXTURES.values()):return None
    rows=db.execute('PRAGMA database_list').fetchall()
    actual=[_research_pin_for_path(row[2]) for row in rows if row[2]]
    actual=[pin for pin in actual if pin is not None]
    if type(db) is HostConnection:
        attached=getattr(db,'_fixture',None)
        pin=_research_pin_for_path(db.host_path)
        if (actual or pin is not None or
                (type(attached) is FixturePin and attached.metadata_policy==PROJECT_MISSION_RESEARCH_DELIVERY_V1)):
            if (pin is None or attached is not pin or actual!=[pin]
                    or str(db.host_path)!=pin.identity.database):raise deny()
            return pin
    elif actual:raise deny()
    return None


def _pump_pin_for_path(path):
    pins=tuple(p for p in _BOUNDED_FIXTURES.values()
               if p.metadata_policy==PROJECT_MISSION_PUMP_DEMAND_V1)
    if not pins:return None
    resolved=Path(path).absolute().resolve()
    for pin in pins:
        if resolved==Path(pin.identity.database):return pin
    # Deny a moved/hard-link alias of a registered inode too; never use
    # this lookup as a policy selector without the exact canonical pin.
    try:info=resolved.stat()
    except FileNotFoundError:return None
    for pin in pins:
        if (info.st_dev,info.st_ino,info.st_uid)==pin.identity.database_identity:return pin
    return None


def deny_pump_workspace(workspace):
    if _pump_pin_for_path(Path(workspace)/'studio.sqlite') is not None:raise deny()


def _pump_db_pin(db):
    # Raw connection paths are used only to DENY, never to select a policy.
    if not any(p.metadata_policy==PROJECT_MISSION_PUMP_DEMAND_V1
               for p in _BOUNDED_FIXTURES.values()):return None
    rows=db.execute('PRAGMA database_list').fetchall()
    actual=[_pump_pin_for_path(row[2]) for row in rows if row[2]]
    actual=[pin for pin in actual if pin is not None]
    if type(db) is HostConnection:
        attached=getattr(db,'_fixture',None)
        pin=_pump_pin_for_path(db.host_path)
        if (actual or pin is not None or
                (type(attached) is FixturePin and attached.metadata_policy==PROJECT_MISSION_PUMP_DEMAND_V1)):
            if (pin is None or attached is not pin or actual!=[pin]
                    or str(db.host_path)!=pin.identity.database):raise deny()
            return pin
    elif actual:raise deny()
    return None


def _require_policy_owner(path,pin):
    pump_pin=_pump_pin_for_path(path)
    if pump_pin is not None and (pin is not pump_pin or str(path)!=pump_pin.identity.database):raise deny()
    research_pin=_research_pin_for_path(path)
    if research_pin is not None and (pin is not research_pin or str(path)!=research_pin.identity.database):raise deny()
    software=_software_pin_for_path(path)
    if software is not None and (pin is not software or str(path)!=software.identity.database):raise deny()
    if pin is not None and type(pin) is not FixturePin:raise deny()
    selected=_BOUNDED_FIXTURES.get(str(path))
    if selected is not None:
        if pin is not selected or pin.metadata_policy not in _PROJECT_POLICIES:raise deny()
    elif pin is not None and pin.metadata_policy is not None:
        raise deny()


def retire_bounded_fixture(pin):
    """Trusted teardown only, after the disposable DB has actually gone."""
    import profile_guard
    if type(pin) is not FixturePin or not pin._failed:raise deny()
    path=Path(pin.identity.database)
    with profile_guard._LOCK:
        if _BOUNDED_FIXTURES.get(str(path)) is not pin:raise deny()
        try:path.lstat()
        except FileNotFoundError:del _BOUNDED_FIXTURES[str(path)]
        else:raise deny()


class FixturePin:
    """Internal, cooperating fixture owner capability. No ambient authority.

    The owner supplies a separately pinned identity and observes real fixture
    locks/identity again on every use. No caller/model input or native proof.
    A poisoned lease may not be reopened, repaired, or reused.
    """
    def __init__(self, identity, expected_mode, observe, *, stop_latch=None):
        if type(identity) is FixtureIdentity and identity.metadata_policy in (PROJECT_MISSION_SOFTWARE_DELIVERY_V1,PROJECT_MISSION_RESEARCH_DELIVERY_V1,PROJECT_MISSION_PUMP_DEMAND_V1):raise deny()
        if (type(identity) is not FixtureIdentity or type(expected_mode) is not int
                or expected_mode not in (1, 2) or not callable(observe)):
            raise deny()
        # Historical fixtures retain the original constructor behavior.
        # Bounded selection comes from the independently observed immutable
        # fixture identity, never from Store/connect or a caller mode flag.
        if (identity.metadata_policy is not None and
                (type(identity.metadata_policy) is not str or identity.metadata_policy not in _PROJECT_POLICIES
                 or expected_mode!=1)):
            raise deny()
        if stop_latch is not None and (identity.metadata_policy not in _PROJECT_POLICIES
                                       or type(stop_latch) is not threading.Event):
            raise deny()
        self._identity = identity
        self._stop_latch = stop_latch
        self._stop_seen = False
        self._mode = expected_mode
        self._observe = observe
        self._failed = False
        self._enable_spent = False
        self._enable_lock = threading.Lock()
        if identity.metadata_policy in _HANDOFF_POLICIES and stop_latch is None:raise deny()
        self._handoff_source=None
        if identity.metadata_policy in _PROJECT_POLICIES:
            import profile_guard
            path=Path(identity.database)
            try:
                # Refuse continuation before registering a project owner.
                # This is an existing protected read at explicit fixture
                # construction, outside the profile lock, not a STOP scan.
                # It conveys no grant; enable still checks the exact catalog.
                if str(path) in _BOUNDED_FIXTURES or path.name!='studio.sqlite':raise deny()
                fresh=observe()
                if type(fresh) is not FixtureIdentity or fresh!=identity:raise deny()
                raw=_anchor_bytes(path)
                if raw is None or type(_decode_anchor(raw)) is not str:raise deny()
                with read_transaction(path,timeout=.1) as read:
                    if read._before!=_decode_anchor(raw) or _continuation_schema(read):raise deny()
                    if identity.metadata_policy in _HANDOFF_POLICIES:
                        from project_native_transaction_owner import _CLASSIC
                        from project_mission_handoff_schema import empty_ledger
                        if identity.metadata_policy in _EXECUTION_POLICIES:
                            # Only a private POSIX disposable host can select this
                            # policy, never a native or ambient workspace.
                            import stat
                            if os.name!='posix' or os.geteuid()==0:raise deny()
                            profile,workspace=Path(identity.profile),Path(identity.workspace)
                            if workspace!=profile/'workspace' or path!=workspace/'studio.sqlite':raise deny()
                            for obj,expected,directory in ((profile,identity.profile_identity,True),
                                    (workspace,identity.workspace_identity,True),(path,identity.database_identity,False)):
                                info=obj.lstat()
                                if (obj.resolve(strict=True)!=obj or info.st_uid!=os.geteuid()
                                        or info.st_mode&0o077 or (info.st_dev,info.st_ino,info.st_uid)!=expected
                                        or not (stat.S_ISDIR(info.st_mode) if directory else
                                                stat.S_ISREG(info.st_mode) and info.st_nlink==1)):raise deny()
                            from project_mission_execution_schema import bootstrap_check
                            bootstrap_check(read)
                        else:_catalog(read,_CLASSIC);empty_ledger(read)
                with profile_guard._LOCK:
                    if str(path) in _BOUNDED_FIXTURES or path.name!='studio.sqlite':raise deny()
                    fresh=observe()
                    if type(fresh) is not FixtureIdentity or fresh!=identity:raise deny()
                    # A changed anchor cannot be adopted during registration.
                    # Both enable paths revalidate under the checked writer.
                    if _anchor_bytes(path)!=raw:raise deny()
                    _BOUNDED_FIXTURES[str(path)]=self
            except Exception:
                raise deny() from None

    @property
    def identity(self):
        return self._identity

    @property
    def metadata_policy(self):
        return self._identity.metadata_policy

    def metadata_stop_observed(self):
        # Optional already-owned in-memory fixture latch, not a new STOP
        # dependency. No marker IO or lock, no reset, never used by ledger.
        if (self.metadata_policy in _EXECUTION_POLICIES
                and __import__('stop_signal').requested(Path(self.identity.workspace))):
            self._stop_seen=True
        if self._stop_latch is not None and self._stop_latch.is_set():
            self._stop_seen=True
        return self._stop_seen

    @property
    def mode(self):
        return self._mode

    def poison(self):
        self._failed = True

    def check(self, path):
        if self.metadata_policy==PROJECT_MISSION_PUMP_DEMAND_V1 and self.mode==2:
            from project_pump_ready_run import callback_guard
            with callback_guard(self):return self._check_path(path)
        return self._check_path(path)

    def _check_path(self,path):
        try:
            _require_policy_owner(path,self)
            if (self._failed or str(path) != self.identity.database
                    or Path(path).name != 'studio.sqlite'
                    or type(self.identity.lock_identities) is not tuple
                    or len(self.identity.lock_identities) != 2):
                raise deny()
            fresh = self._observe()
            if type(fresh) is not FixtureIdentity or fresh != self.identity:
                raise deny()
            if self.metadata_policy==PROJECT_MISSION_SOFTWARE_DELIVERY_V1:_software_current(self)
            elif self.metadata_policy==PROJECT_MISSION_RESEARCH_DELIVERY_V1:_research_current(self)
            elif self.metadata_policy==PROJECT_MISSION_PUMP_DEMAND_V1:_pump_current(self)
        except Exception:
            self.poison()
            raise deny() from None


@dataclass(frozen=True)
class SoftwareBootstrapApproval:
    approval_id: str
    identity: FixtureIdentity
    policy_sha256: str
    catalogue_sha256: str
    expires_ns: int
    stop_latch: object


@dataclass(frozen=True)
class SoftwareBootstrapSpent:
    approval: SoftwareBootstrapApproval
    disposition: str


@dataclass(frozen=True)
class SoftwareBootstrapReceipt:
    pin: FixturePin
    policy_sha256: str
    ledger_sha256: str
    anchor_sha256: str
    status: str = 'SOFTWARE_IDENTITY_BOOTSTRAP_VERIFIED'
    operational_status: str = 'HOLD_NO_ENABLE_NO_CLAIM'


class SoftwareBootstrapOwner:
    """Independent synthetic issuance/observation port; no SQL or callback."""
    def approved_bootstrap(self):raise NotImplementedError
    def observe_bootstrap(self):raise NotImplementedError
    def observe_identity(self):raise NotImplementedError
    def consume_bootstrap(self,approval):raise NotImplementedError


def _software_current(pin):
    import stat
    import profile_guard
    import execution_authority as authority
    import restricted_policy
    from software_execution_policy import IDENTITY
    from project_mission_execution_schema import CLASSIC
    catalogue=hashlib.sha256(revision_json(sorted(CLASSIC,key=lambda r:r[:3])).encode('ascii')).hexdigest()
    a=pin._software_approval;owner=pin._software_owner;i=pin.identity
    observed=owner.observe_bootstrap()
    if (type(a) is not SoftwareBootstrapApproval or a.identity is not i
            or not isinstance(owner,SoftwareBootstrapOwner) or owner.approved_bootstrap() is not a
            or type(observed) is not SoftwareBootstrapApproval or observed is a or observed!=a
            or a.policy_sha256!=IDENTITY or a.catalogue_sha256!=catalogue or not _hex(a.approval_id,32)
            or restricted_policy.RESTRICTED_SESSION is not True or restricted_policy.OFFLINE_DEMO is not False
            or type(a.expires_ns) is not int or not time.monotonic_ns()<a.expires_ns<=time.monotonic_ns()+300_000_000_000
            or a.stop_latch is not authority._STOP or pin._stop_latch is not a.stop_latch
            or os.name!='posix' or os.geteuid()==0 or profile_guard._PID!=os.getpid() or pin.metadata_stop_observed()):raise deny()
    fresh=owner.observe_identity()
    if type(fresh) is not FixtureIdentity or fresh is i or fresh!=i:raise deny()
    profile,workspace,path=map(Path,(i.profile,i.workspace,i.database))
    if workspace!=profile/'workspace' or path!=workspace/'studio.sqlite':raise deny()
    for obj,expected,directory in ((profile,i.profile_identity,True),(workspace,i.workspace_identity,True),(path,i.database_identity,False)):
        st=obj.lstat()
        if (obj.resolve(strict=True)!=obj or st.st_uid!=os.geteuid() or st.st_mode&0o077
                or (st.st_dev,st.st_ino,st.st_uid)!=expected
                or not (stat.S_ISDIR(st.st_mode) if directory else stat.S_ISREG(st.st_mode) and st.st_nlink==1)):raise deny()
    if type(i.lock_identities) is not tuple or len(i.lock_identities)!=2:raise deny()
    for obj,entry in zip((profile,workspace),i.lock_identities,strict=True):
        if type(entry) is not tuple or len(entry)!=5 or entry[0]!=str(obj) or type(entry[1]) is not int:raise deny()
        fd=entry[1]
        if profile_guard._HANDLES.get(str(obj))!=fd:raise deny()
        st=os.fstat(fd);named=(obj/'.nazera-process.lock').lstat()
        if ((st.st_dev,st.st_ino,st.st_uid)!=entry[2:] or (named.st_dev,named.st_ino,named.st_uid)!=entry[2:]
                or not stat.S_ISREG(named.st_mode) or named.st_nlink!=1 or named.st_mode&0o077):raise deny()
    return a


class SoftwareEnableOwner:
    """Distinct independent immutable enable approval, not bootstrap owner."""
    def approved_enable(self):raise NotImplementedError
    def observe_enable(self):raise NotImplementedError
    def consume(self,approval):raise NotImplementedError


def _software_enable_current(pin):
    a,owner=getattr(pin,'_software_enable',(None,None))
    if (type(a) is not EnableApproval or not isinstance(owner,SoftwareEnableOwner)
            or owner is pin._software_owner or owner.approved_enable() is not a
            or a.identity is not pin.identity or a.approval_id==pin._software_approval.approval_id
            or type(a.expires_ns) is not int or a.expires_ns<=time.monotonic_ns()):raise deny()
    seen=owner.observe_enable()
    if type(seen) is not EnableApproval or seen is a or seen!=a or seen.identity is not a.identity:raise deny()
    pin.check(Path(pin.identity.database))
    return a,owner


def _software_join_scope(db):
    pin=_software_db_pin(db)
    if (pin is None or type(db) is not HostConnection or db._fixture is not pin
            or pin.mode!=2 or pin._software_stage!='enabled' or not db._checked
            or not db.in_transaction or type(db._before) is not SnapshotPair
            or db._component not in ('read','metadata','handoff_claim','handoff_publish','software_claim',*_SOFTWARE_PHASES)):raise deny()
    pin.check(db.host_path)
    return pin


def _software_claim_scope(db):
    pin=_software_join_scope(db)
    from project_mission_execution import _release_fence,SoftwareClaimBinding,_Admission
    a=db._selected_admission
    if (db._component!='software_claim' or not db._handoff_sql or type(a) is not _Admission
            or type(a.binding) is not SoftwareClaimBinding):raise deny()
    _release_fence(db,a)
    return pin,a.binding.approval.claim.mission_id


def _software_runtime_scope(db,op):
    pin=_software_join_scope(db)
    from project_mission_execution import _RUNS,SoftwareRun,_run_current,_phase_fence,_run_root,_historical_software_scope
    if db._component=='read' and op=='result_receipt' and pin not in _RUNS:
        return _historical_software_scope(db,pin)
    run=_RUNS.get(pin)
    if type(run) is not SoftwareRun:raise deny()
    st=_run_current(run)
    if st._conn is not db or db._before!=run.expected or _anchor_bytes(st._lease.db)!=run.anchor:raise deny()
    c=db._component
    allowed={'software_dispatch':('activity','reserve','dispatch','bind_autonomous_action'),
             'software_close':('finalize','seal_autonomous_result','activity','revoke_mission','release_activity'),
             'read':('activity','check_running','result_receipt')}
    if op not in allowed.get(c,()):raise deny()
    if c=='read':
        if op=='result_receipt' and run.phase!='closed' or op=='check_running' and run.phase!='tool':raise deny()
        _run_root(run)
    else:
        if not db._handoff_sql or db._selected_run is not run:raise deny()
        _phase_fence(db,run)
    return run

def _software_catalog(db,*,initial=False):
    from project_native_transaction_owner import _CLASSIC
    from project_mission_execution_schema import CLASSIC
    from software_execution_policy import IDENTITY
    if initial:
        _catalog(db,frozenset(r for r in _CLASSIC if r[2]=='missions'))
        return
    _catalog(db,CLASSIC)
    if [tuple(r) for r in db.execute('SELECT singleton,policy,stopped FROM control LIMIT 2')]!=[(1,IDENTITY,0)]:raise deny()
    for name in ('missions','grants','executions','execution_activity'):
        if db.execute('SELECT 1 FROM '+name+' LIMIT 1').fetchone() is not None:raise deny()


def _software_install_scope(db):
    pin=_software_db_pin(db)
    if (pin is None or type(db) is not HostConnection or db._fixture is not pin
            or pin._software_stage!='active' or db._component!='software_bootstrap'
            or pin._software_connection is not db or not db.in_transaction or not db._checked or db._before is not None
            or db._anchor_before is not None or not db._software_sql):raise deny()
    pin.check(db.host_path)
    return pin


def bootstrap_software(owner,approval):
    """One exact private A0 attempt, before any SQLite bootstrap."""
    import profile_guard
    from contextlib import closing
    from project_scope_adapter import LEGACY_TABLES
    from security_control import SecurityControl, LAUNCH_GATE
    from software_execution_policy import IDENTITY
    if (not isinstance(owner,SoftwareBootstrapOwner) or type(approval) is not SoftwareBootstrapApproval
            or type(approval.identity) is not FixtureIdentity
            or approval.identity.metadata_policy!=PROJECT_MISSION_SOFTWARE_DELIVERY_V1):raise deny()
    i=approval.identity;path=Path(i.database)
    pin=FixturePin.__new__(FixturePin)
    pin._identity=i;pin._mode=1;pin._observe=owner.observe_identity
    pin._failed=False;pin._stop_latch=approval.stop_latch;pin._stop_seen=False
    pin._enable_spent=False;pin._enable_lock=threading.Lock();pin._handoff_source=None
    pin._software_owner=owner;pin._software_approval=approval;pin._software_stage='registered'
    pin._software_expected=None;pin._software_connection=None
    # Owner observation outside profile lock; the actual held lock descriptors
    # and empty inode are rechecked at every stage, never adopted.
    _software_current(pin)
    with profile_guard._LOCK:
        if (str(path) in _BOUNDED_FIXTURES or path.stat().st_size!=0 or _anchor_bytes(path) is not None
                or set(p.name for p in path.parent.iterdir())!={path.name,'.nazera-process.lock'}
                or set(p.name for p in path.parent.parent.iterdir())!={'workspace','.nazera-process.lock'}):raise deny()
        _BOUNDED_FIXTURES[str(path)]=pin
    try:
        pin.check(path)
        # Registration is sticky before invoking the independent one-shot port.
        pin._software_stage='consuming'
        spent=owner.consume_bootstrap(approval)
        if type(spent) is not SoftwareBootstrapSpent or spent.approval is not approval or spent.disposition!='SPENT':raise deny()
        pin._software_stage='active'
        pin.check(path)
        with LAUNCH_GATE,closing(connect(path,must_exist=True,timeout=.1,fixture=pin,component='software_bootstrap')) as db:
            pin._software_connection=db
            try:
                db.execute('PRAGMA foreign_keys=ON');db.execute('BEGIN IMMEDIATE')
                db._software_sql=True
                try:
                    db.execute(LEGACY_TABLES['missions'])
                    SecurityControl.in_transaction(db,install=True)
                finally:db._software_sql=False
                db.commit()
            finally:pin._software_connection=None
        pin.check(path)
        if pin._software_stage!='ready':raise deny()
        ledger,raw=pin._software_expected
        if _anchor_bytes(path)!=raw:raise deny()
        return SoftwareBootstrapReceipt(pin,IDENTITY,ledger,hashlib.sha256(raw).hexdigest())
    except BaseException:
        pin.poison()
        raise deny() from None


@dataclass(frozen=True)
class ResearchBootstrapApproval:
    approval_id: str
    identity: FixtureIdentity
    policy_sha256: str
    catalogue_sha256: str
    expires_ns: int
    stop_latch: object


@dataclass(frozen=True)
class ResearchBootstrapSpent:
    approval: ResearchBootstrapApproval
    disposition: str


@dataclass(frozen=True)
class ResearchBootstrapReceipt:
    pin: FixturePin
    policy_sha256: str
    ledger_sha256: str
    anchor_sha256: str
    status: str = 'RESEARCH_IDENTITY_BOOTSTRAP_VERIFIED'
    operational_status: str = 'HOLD_NO_ENABLE_NO_CLAIM'


class ResearchBootstrapOwner:
    """Independent synthetic issuance/observation port; no SQL or callback."""
    def approved_bootstrap(self):raise NotImplementedError
    def observe_bootstrap(self):raise NotImplementedError
    def observe_identity(self):raise NotImplementedError
    def consume_bootstrap(self,approval):raise NotImplementedError


def _research_current(pin):
    import stat
    import profile_guard
    import execution_authority as authority
    import restricted_policy
    from research_execution_policy import IDENTITY
    from project_mission_execution_schema import CLASSIC
    catalogue=hashlib.sha256(revision_json(sorted(CLASSIC,key=lambda r:r[:3])).encode('ascii')).hexdigest()
    a=pin._research_approval;owner=pin._research_owner;i=pin.identity
    observed=owner.observe_bootstrap()
    if (type(a) is not ResearchBootstrapApproval or a.identity is not i
            or not isinstance(owner,ResearchBootstrapOwner) or owner.approved_bootstrap() is not a
            or type(observed) is not ResearchBootstrapApproval or observed is a or observed!=a
            or a.policy_sha256!=IDENTITY or a.catalogue_sha256!=catalogue or not _hex(a.approval_id,32)
            or restricted_policy.RESTRICTED_SESSION is not True or restricted_policy.OFFLINE_DEMO is not False
            or type(a.expires_ns) is not int or not time.monotonic_ns()<a.expires_ns<=time.monotonic_ns()+300_000_000_000
            or a.stop_latch is not authority._STOP or pin._stop_latch is not a.stop_latch
            or os.name!='posix' or os.geteuid()==0 or profile_guard._PID!=os.getpid() or pin.metadata_stop_observed()):raise deny()
    fresh=owner.observe_identity()
    if type(fresh) is not FixtureIdentity or fresh is i or fresh!=i:raise deny()
    profile,workspace,path=map(Path,(i.profile,i.workspace,i.database))
    if workspace!=profile/'workspace' or path!=workspace/'studio.sqlite':raise deny()
    for obj,expected,directory in ((profile,i.profile_identity,True),(workspace,i.workspace_identity,True),(path,i.database_identity,False)):
        st=obj.lstat()
        if (obj.resolve(strict=True)!=obj or st.st_uid!=os.geteuid() or st.st_mode&0o077
                or (st.st_dev,st.st_ino,st.st_uid)!=expected
                or not (stat.S_ISDIR(st.st_mode) if directory else stat.S_ISREG(st.st_mode) and st.st_nlink==1)):raise deny()
    if type(i.lock_identities) is not tuple or len(i.lock_identities)!=2:raise deny()
    for obj,entry in zip((profile,workspace),i.lock_identities,strict=True):
        if type(entry) is not tuple or len(entry)!=5 or entry[0]!=str(obj) or type(entry[1]) is not int:raise deny()
        fd=entry[1]
        if profile_guard._HANDLES.get(str(obj))!=fd:raise deny()
        st=os.fstat(fd);named=(obj/'.nazera-process.lock').lstat()
        if ((st.st_dev,st.st_ino,st.st_uid)!=entry[2:] or (named.st_dev,named.st_ino,named.st_uid)!=entry[2:]
                or not stat.S_ISREG(named.st_mode) or named.st_nlink!=1 or named.st_mode&0o077):raise deny()
    return a


class ResearchEnableOwner:
    """Distinct independent immutable enable approval, not bootstrap owner."""
    def approved_enable(self):raise NotImplementedError
    def observe_enable(self):raise NotImplementedError
    def consume(self,approval):raise NotImplementedError


def _research_enable_current(pin):
    a,owner=getattr(pin,'_research_enable',(None,None))
    if (type(a) is not EnableApproval or not isinstance(owner,ResearchEnableOwner)
            or owner is pin._research_owner or owner.approved_enable() is not a
            or a.identity is not pin.identity or a.approval_id==pin._research_approval.approval_id
            or type(a.expires_ns) is not int or a.expires_ns<=time.monotonic_ns()):raise deny()
    seen=owner.observe_enable()
    if type(seen) is not EnableApproval or seen is a or seen!=a or seen.identity is not a.identity:raise deny()
    pin.check(Path(pin.identity.database))
    return a,owner


def _research_join_scope(db):
    pin=_research_db_pin(db)
    if (pin is None or type(db) is not HostConnection or db._fixture is not pin
            or pin.mode!=2 or pin._research_stage!='enabled' or not db._checked
            or not db.in_transaction or type(db._before) is not SnapshotPair
            or db._component not in ('read','metadata','handoff_claim','handoff_publish','research_claim',*_RESEARCH_PHASES)):raise deny()
    pin.check(db.host_path)
    return pin


def _research_claim_scope(db):
    pin=_research_join_scope(db)
    from project_mission_execution import _release_fence,ResearchClaimBinding,ResearchPublicationClaimBinding,_Admission
    a=db._selected_admission
    if (db._component!='research_claim' or not db._handoff_sql or type(a) is not _Admission
            or type(a.binding) not in (ResearchClaimBinding,ResearchPublicationClaimBinding)):raise deny()
    _release_fence(db,a)
    return pin,a.binding.approval.claim.mission_id


def _research_runtime_scope(db,op):
    pin=_research_join_scope(db)
    from project_mission_execution import _RUNS,ResearchRun,_run_current,_phase_fence,_run_root,_historical_research_scope
    if db._component=='read' and op=='result_receipt' and pin not in _RUNS:
        return _historical_research_scope(db,pin)
    run=_RUNS.get(pin)
    if type(run) is not ResearchRun:raise deny()
    st=_run_current(run)
    if st._conn is not db or db._before!=run.expected or _anchor_bytes(st._lease.db)!=run.anchor:raise deny()
    c=db._component
    allowed={'research_dispatch':('activity','reserve','dispatch','bind_autonomous_action'),
             'research_close':('finalize','seal_autonomous_result','activity','revoke_mission','release_activity'),
             'read':('activity','check_running','result_receipt')}
    if op not in allowed.get(c,()):raise deny()
    if c=='read':
        if op=='result_receipt' and run.phase!='closed' or op=='check_running' and run.phase!='tool':raise deny()
        _run_root(run)
    else:
        if not db._handoff_sql or db._selected_run is not run:raise deny()
        _phase_fence(db,run)
    return run

def _research_catalog(db,*,initial=False):
    from project_native_transaction_owner import _CLASSIC
    from project_mission_execution_schema import CLASSIC
    from research_execution_policy import IDENTITY
    if initial:
        _catalog(db,frozenset(r for r in _CLASSIC if r[2]=='missions'))
        return
    _catalog(db,CLASSIC)
    if [tuple(r) for r in db.execute('SELECT singleton,policy,stopped FROM control LIMIT 2')]!=[(1,IDENTITY,0)]:raise deny()
    for name in ('missions','grants','executions','execution_activity'):
        if db.execute('SELECT 1 FROM '+name+' LIMIT 1').fetchone() is not None:raise deny()


def _research_install_scope(db):
    pin=_research_db_pin(db)
    if (pin is None or type(db) is not HostConnection or db._fixture is not pin
            or pin._research_stage!='active' or db._component!='research_bootstrap'
            or pin._research_connection is not db or not db.in_transaction or not db._checked or db._before is not None
            or db._anchor_before is not None or not db._research_sql):raise deny()
    pin.check(db.host_path)
    return pin


def bootstrap_research(owner,approval):
    """One exact private A0 attempt, before any SQLite bootstrap."""
    import profile_guard
    from contextlib import closing
    from project_scope_adapter import LEGACY_TABLES
    from security_control import SecurityControl, LAUNCH_GATE
    from research_execution_policy import IDENTITY
    if (not isinstance(owner,ResearchBootstrapOwner) or type(approval) is not ResearchBootstrapApproval
            or type(approval.identity) is not FixtureIdentity
            or approval.identity.metadata_policy!=PROJECT_MISSION_RESEARCH_DELIVERY_V1):raise deny()
    i=approval.identity;path=Path(i.database)
    pin=FixturePin.__new__(FixturePin)
    pin._identity=i;pin._mode=1;pin._observe=owner.observe_identity
    pin._failed=False;pin._stop_latch=approval.stop_latch;pin._stop_seen=False
    pin._enable_spent=False;pin._enable_lock=threading.Lock();pin._handoff_source=None
    pin._research_owner=owner;pin._research_approval=approval;pin._research_stage='registered'
    pin._research_expected=None;pin._research_connection=None
    # Owner observation outside profile lock; the actual held lock descriptors
    # and empty inode are rechecked at every stage, never adopted.
    _research_current(pin)
    with profile_guard._LOCK:
        if (str(path) in _BOUNDED_FIXTURES or path.stat().st_size!=0 or _anchor_bytes(path) is not None
                or set(p.name for p in path.parent.iterdir())!={path.name,'.nazera-process.lock'}
                or set(p.name for p in path.parent.parent.iterdir())!={'workspace','.nazera-process.lock'}):raise deny()
        _BOUNDED_FIXTURES[str(path)]=pin
    try:
        pin.check(path)
        # Registration is sticky before invoking the independent one-shot port.
        pin._research_stage='consuming'
        spent=owner.consume_bootstrap(approval)
        if type(spent) is not ResearchBootstrapSpent or spent.approval is not approval or spent.disposition!='SPENT':raise deny()
        pin._research_stage='active'
        pin.check(path)
        if (path.stat().st_size!=0 or _anchor_bytes(path) is not None
                or set(p.name for p in path.parent.iterdir())!={path.name,'.nazera-process.lock'}):raise deny()
        with LAUNCH_GATE,closing(connect(path,must_exist=True,timeout=.1,fixture=pin,component='research_bootstrap')) as db:
            pin._research_connection=db
            try:
                db.execute('PRAGMA foreign_keys=ON');db.execute('BEGIN IMMEDIATE')
                db._research_sql=True
                try:
                    db.execute(LEGACY_TABLES['missions'])
                    SecurityControl.in_transaction(db,install=True)
                finally:db._research_sql=False
                db.commit()
            finally:pin._research_connection=None
        pin.check(path)
        if pin._research_stage!='ready':raise deny()
        ledger,raw=pin._research_expected
        if _anchor_bytes(path)!=raw:raise deny()
        return ResearchBootstrapReceipt(pin,IDENTITY,ledger,hashlib.sha256(raw).hexdigest())
    except BaseException:
        pin.poison()
        raise deny() from None


@dataclass(frozen=True)
class PumpBootstrapApproval:
    approval_id: str
    identity: FixtureIdentity
    policy_sha256: str
    catalogue_sha256: str
    expires_ns: int
    stop_latch: object


@dataclass(frozen=True)
class PumpBootstrapSpent:
    approval: PumpBootstrapApproval
    disposition: str


@dataclass(frozen=True)
class PumpBootstrapReceipt:
    pin: FixturePin
    policy_sha256: str
    ledger_sha256: str
    anchor_sha256: str
    status: str = 'PUMP_IDENTITY_BOOTSTRAP_VERIFIED'
    operational_status: str = 'HOLD_NO_ENABLE_NO_CLAIM'


class PumpBootstrapOwner:
    """Independent synthetic issuance/observation port; no SQL or callback."""
    def approved_bootstrap(self):raise NotImplementedError
    def observe_bootstrap(self):raise NotImplementedError
    def observe_identity(self):raise NotImplementedError
    def consume_bootstrap(self,approval):raise NotImplementedError


def _pump_current(pin):
    import stat
    import profile_guard
    import execution_authority as authority
    import restricted_policy
    from pump_execution_policy import IDENTITY
    from project_mission_execution_schema import CLASSIC
    catalogue=hashlib.sha256(revision_json(sorted(CLASSIC,key=lambda r:r[:3])).encode('ascii')).hexdigest()
    a=pin._pump_approval;owner=pin._pump_owner;i=pin.identity
    observed=owner.observe_bootstrap()
    if (type(a) is not PumpBootstrapApproval or a.identity is not i
            or not isinstance(owner,PumpBootstrapOwner) or owner.approved_bootstrap() is not a
            or type(observed) is not PumpBootstrapApproval or observed is a or observed!=a
            or a.policy_sha256!=IDENTITY or a.catalogue_sha256!=catalogue or not _hex(a.approval_id,32)
            or restricted_policy.RESTRICTED_SESSION is not True or restricted_policy.OFFLINE_DEMO is not False
            or type(a.expires_ns) is not int or not time.monotonic_ns()<a.expires_ns<=time.monotonic_ns()+300_000_000_000
            or a.stop_latch is not authority._STOP or pin._stop_latch is not a.stop_latch
            or os.name!='posix' or os.geteuid()==0 or profile_guard._PID!=os.getpid() or pin.metadata_stop_observed()):raise deny()
    fresh=owner.observe_identity()
    if type(fresh) is not FixtureIdentity or fresh is i or fresh!=i:raise deny()
    profile,workspace,path=map(Path,(i.profile,i.workspace,i.database))
    if workspace!=profile/'workspace' or path!=workspace/'studio.sqlite':raise deny()
    for obj,expected,directory in ((profile,i.profile_identity,True),(workspace,i.workspace_identity,True),(path,i.database_identity,False)):
        st=obj.lstat()
        if (obj.resolve(strict=True)!=obj or st.st_uid!=os.geteuid() or st.st_mode&0o077
                or (st.st_dev,st.st_ino,st.st_uid)!=expected
                or not (stat.S_ISDIR(st.st_mode) if directory else stat.S_ISREG(st.st_mode) and st.st_nlink==1)):raise deny()
    if type(i.lock_identities) is not tuple or len(i.lock_identities)!=2:raise deny()
    for obj,entry in zip((profile,workspace),i.lock_identities,strict=True):
        if type(entry) is not tuple or len(entry)!=5 or entry[0]!=str(obj) or type(entry[1]) is not int:raise deny()
        fd=entry[1]
        if profile_guard._HANDLES.get(str(obj))!=fd:raise deny()
        st=os.fstat(fd);named=(obj/'.nazera-process.lock').lstat()
        if ((st.st_dev,st.st_ino,st.st_uid)!=entry[2:] or (named.st_dev,named.st_ino,named.st_uid)!=entry[2:]
                or not stat.S_ISREG(named.st_mode) or named.st_nlink!=1 or named.st_mode&0o077):raise deny()
    return a


class PumpEnableOwner:
    """Distinct independent immutable enable approval, not bootstrap owner."""
    def approved_enable(self):raise NotImplementedError
    def observe_enable(self):raise NotImplementedError
    def consume(self,approval):raise NotImplementedError


def _pump_enable_current(pin):
    a,owner=getattr(pin,'_pump_enable',(None,None))
    if (type(a) is not EnableApproval or not isinstance(owner,PumpEnableOwner)
            or owner is pin._pump_owner or owner.approved_enable() is not a
            or a.identity is not pin.identity or a.approval_id==pin._pump_approval.approval_id
            or type(a.expires_ns) is not int or a.expires_ns<=time.monotonic_ns()):raise deny()
    seen=owner.observe_enable()
    if type(seen) is not EnableApproval or seen is a or seen!=a or seen.identity is not a.identity:raise deny()
    pin.check(Path(pin.identity.database))
    return a,owner


def _pump_join_scope(db):
    pin=_pump_db_pin(db)
    if (pin is None or type(db) is not HostConnection or db._fixture is not pin
            or pin.mode!=2 or pin._pump_stage!='enabled' or not db._checked
            or not db.in_transaction or type(db._before) is not SnapshotPair
            or db._component not in ('read','metadata','handoff_claim','handoff_publish','pump_claim',*_PUMP_PHASES)):raise deny()
    from project_pump_ready_run import checked_scope
    checked_scope(db)
    pin.check(db.host_path)
    return pin


def _pump_claim_scope(db):
    pin=_pump_join_scope(db)
    from project_pump_ready_run import checked_scope
    checked_scope(db,runtime=True)
    from project_mission_execution import _release_fence,PumpPublicationClaimBinding,_Admission
    a=db._selected_admission
    if (db._component!='pump_claim' or not db._handoff_sql or type(a) is not _Admission
            or type(a.binding) not in (PumpPublicationClaimBinding,)):raise deny()
    _release_fence(db,a)
    return pin,a.binding.approval.claim.mission_id


def _pump_runtime_scope(db,op):
    pin=_pump_join_scope(db)
    from project_pump_ready_run import checked_scope,_PREFLIGHT
    ctx=_PREFLIGHT.get(pin)
    if ctx is not None and ctx.phase=='PAUSED_NO_FURTHER_DISPATCH' and op!='result_receipt':raise deny()
    checked_scope(db,runtime=True)
    from project_mission_execution import _RUNS,PumpRun,_run_current,_phase_fence,_run_root,_historical_pump_scope
    if db._component=="read" and op=="result_receipt" and pin not in _RUNS:
        return _historical_pump_scope(db,pin)
    run=_RUNS.get(pin)
    if type(run) is not PumpRun:raise deny()
    st=_run_current(run)
    if st._conn is not db or db._before!=run.expected or _anchor_bytes(st._lease.db)!=run.anchor:raise deny()
    c=db._component
    allowed={'pump_dispatch':('activity','reserve','dispatch','bind_autonomous_action'),
             'pump_close':('finalize','seal_autonomous_result','activity','revoke_mission','release_activity'),
             'read':('activity','check_running','result_receipt')}
    if op not in allowed.get(c,()):raise deny()
    if c=='read':
        if op=='result_receipt' and run.phase!='closed' or op=='check_running' and run.phase!='tool':raise deny()
        _run_root(run)
    else:
        if not db._handoff_sql or db._selected_run is not run:raise deny()
        _phase_fence(db,run)
    return run

def _pump_catalog(db,*,initial=False):
    from project_native_transaction_owner import _CLASSIC
    from project_mission_execution_schema import CLASSIC
    from pump_execution_policy import IDENTITY
    if initial:
        _catalog(db,frozenset(r for r in _CLASSIC if r[2]=='missions'))
        return
    _catalog(db,CLASSIC)
    if [tuple(r) for r in db.execute('SELECT singleton,policy,stopped FROM control LIMIT 2')]!=[(1,IDENTITY,0)]:raise deny()
    for name in ('missions','grants','executions','execution_activity'):
        if db.execute('SELECT 1 FROM '+name+' LIMIT 1').fetchone() is not None:raise deny()


def _pump_install_scope(db):
    pin=_pump_db_pin(db)
    if (pin is None or type(db) is not HostConnection or db._fixture is not pin
            or pin._pump_stage!='active' or db._component!='pump_bootstrap'
            or pin._pump_connection is not db or not db.in_transaction or not db._checked or db._before is not None
            or db._anchor_before is not None or not db._pump_sql):raise deny()
    pin.check(db.host_path)
    return pin


def bootstrap_pump(owner,approval):
    """One exact private A0 attempt, before any SQLite bootstrap."""
    import profile_guard
    from contextlib import closing
    from project_scope_adapter import LEGACY_TABLES
    from security_control import SecurityControl, LAUNCH_GATE
    from pump_execution_policy import IDENTITY
    if (not isinstance(owner,PumpBootstrapOwner) or type(approval) is not PumpBootstrapApproval
            or type(approval.identity) is not FixtureIdentity
            or approval.identity.metadata_policy!=PROJECT_MISSION_PUMP_DEMAND_V1):raise deny()
    i=approval.identity;path=Path(i.database)
    pin=FixturePin.__new__(FixturePin)
    pin._identity=i;pin._mode=1;pin._observe=owner.observe_identity
    pin._failed=False;pin._stop_latch=approval.stop_latch;pin._stop_seen=False
    pin._enable_spent=False;pin._enable_lock=threading.Lock();pin._handoff_source=None
    pin._pump_owner=owner;pin._pump_approval=approval;pin._pump_stage='registered'
    pin._pump_expected=None;pin._pump_connection=None
    # Owner observation outside profile lock; the actual held lock descriptors
    # and empty inode are rechecked at every stage, never adopted.
    _pump_current(pin)
    with profile_guard._LOCK:
        if (str(path) in _BOUNDED_FIXTURES or path.stat().st_size!=0 or _anchor_bytes(path) is not None
                or set(p.name for p in path.parent.iterdir())!={path.name,'.nazera-process.lock'}
                or set(p.name for p in path.parent.parent.iterdir())!={'workspace','.nazera-process.lock'}):raise deny()
        _BOUNDED_FIXTURES[str(path)]=pin
    try:
        pin.check(path)
        # Registration is sticky before invoking the independent one-shot port.
        pin._pump_stage='consuming'
        spent=owner.consume_bootstrap(approval)
        if type(spent) is not PumpBootstrapSpent or spent.approval is not approval or spent.disposition!='SPENT':raise deny()
        pin._pump_stage='active'
        pin.check(path)
        if (path.stat().st_size!=0 or _anchor_bytes(path) is not None
                or set(p.name for p in path.parent.iterdir())!={path.name,'.nazera-process.lock'}):raise deny()
        with LAUNCH_GATE,closing(connect(path,must_exist=True,timeout=.1,fixture=pin,component='pump_bootstrap')) as db:
            pin._pump_connection=db
            try:
                db.execute('PRAGMA foreign_keys=ON');db.execute('BEGIN IMMEDIATE')
                db._pump_sql=True
                try:
                    db.execute(LEGACY_TABLES['missions'])
                    SecurityControl.in_transaction(db,install=True)
                finally:db._pump_sql=False
                db.commit()
            finally:pin._pump_connection=None
        pin.check(path)
        if pin._pump_stage!='ready':raise deny()
        ledger,raw=pin._pump_expected
        if _anchor_bytes(path)!=raw:raise deny()
        return PumpBootstrapReceipt(pin,IDENTITY,ledger,hashlib.sha256(raw).hexdigest())
    except BaseException:
        pin.poison()
        raise deny() from None


@dataclass(frozen=True)
class EnableApproval:
    approval_id: str
    identity: FixtureIdentity
    old_anchor_sha256: str
    ledger_sha256: str
    metadata: str
    expires_ns: int


@dataclass(frozen=True)
class EnableReceipt:
    approval: EnableApproval
    disposition: str


_METADATA_PREFIX = b'NAZERA/project-metadata/1\n'
_METADATA_STREAM_CAP = 1024**3
_METADATA_TEXT_CAP = 128*1024**2


class _MetadataCapacity(ValueError):
    """Only overflow of the trusted bounded fixture envelope, internal."""
    def __init__(self):
        super().__init__('LIMIT')


def _catalog(db, expected):
    # Bound before materializing schema strings, including unexpected objects.
    fields = ('type', 'name', 'tbl_name', 'sql')
    expr = ','.join("CASE WHEN %s IS NULL OR length(CAST(%s AS BLOB))<=8192 THEN %s ELSE '__oversize__' END"%(f,f,f)
                    for f in fields)
    rows = db.execute("SELECT "+expr+" FROM main.sqlite_schema LIMIT ?",
                      (len(expected)+1,)).fetchall()
    if len(rows) != len(expected) or frozenset(rows) != expected:
        raise deny()
    dbs = db.execute("PRAGMA database_list").fetchall()
    if ([r[1] for r in dbs] not in (['main'], ['main','temp'])
            or Path(dbs[0][2]) != db.host_path
            or db.execute("SELECT 1 FROM temp.sqlite_schema LIMIT 1").fetchone()
            or db.execute("PRAGMA journal_mode").fetchone() != ('delete',)
            or db.execute("PRAGMA encoding").fetchone() != ('UTF-8',)
            or db.row_factory is not None or db.text_factory is not str):
        raise deny()


def _bounded_rows(db, table, columns, order, maximum, *, capacity=False):
    # No unbounded text or BLOB is materialized in Python. Storage-class
    # mismatches and byte cap violations become NULL, which is never allowed.
    items = []
    for field, cap in columns:
        if cap is None:
            items.append("CASE WHEN typeof(%s)='integer' THEN %s END"%(field,field))
        else:
            items.append("CASE WHEN typeof(%s)='text' AND length(CAST(%s AS BLOB))<=%d THEN %s END"%
                         (field,field,cap,field))
    for n,row in enumerate(db.execute("SELECT "+','.join(items)+" FROM main."+table+
                                      " ORDER BY "+order+" LIMIT ?", (maximum+1,)),1):
        if any(v is None for v in row) or (n>maximum and not capacity):
            raise deny()
        yield row


def _metadata_catalog_contract(db):
    """Select and validate the existing exact host catalog before framing.

    No caller-supplied catalog or production-mode inference. Expanded
    production-shaped catalogs remain unqualified. The active HostConnection
    transaction remains the only context for the canonical metadata stream;
    its anchor/fixture policy is decided by the existing host owner.
    """
    from project_native_transaction_owner import _FULL
    if type(db) is not HostConnection or not db.in_transaction:raise deny()
    pin=getattr(db,'_fixture',None)
    _require_policy_owner(db.host_path,pin)
    bounded=pin is not None and pin.metadata_policy in _PROJECT_POLICIES
    handoff=pin is not None and pin.metadata_policy in _HANDOFF_POLICIES
    if handoff:
        import project_mission_handoff_schema as mh
    demo=handoff and pin.metadata_policy in _EXECUTION_POLICIES
    if pin is not None and pin.metadata_policy==PROJECT_MISSION_PUMP_DEMAND_V1:
        import project_mission_pump_schema as ex
    elif pin is not None and pin.metadata_policy==PROJECT_MISSION_RESEARCH_DELIVERY_V1:
        import project_mission_research_schema as ex
    elif pin is not None and pin.metadata_policy==PROJECT_MISSION_SOFTWARE_DELIVERY_V1:
        import project_mission_software_schema as ex
    elif pin is not None and pin.metadata_policy==PROJECT_MISSION_GEMINI_TURN_V1:
        import project_mission_gemini_turn_schema as ex
    elif pin is not None and pin.metadata_policy==PROJECT_MISSION_LOCAL_TURN_V1:
        import project_mission_local_turn_schema as ex
    elif demo:
        import project_mission_execution_schema as ex
    schema=(ex if demo else mh) if handoff else None
    _catalog(db,ex.FULL if demo else _FULL | mh.CATALOG if handoff else _FULL)
    return pin,bounded,schema


def _metadata_parts(db):
    """Exact selected host catalog, then one bounded typed canonical stream."""
    from project_scope_adapter import PROJECT_CATALOG
    from project_scope import (Store, _id, _text,
                               MAX_PROJECTS, MAX_CONVERSATIONS, MAX_MESSAGES,
                               MAX_TEXT, MAX_PROJECT_TEXT)
    try:
        pin,bounded,schema=_metadata_catalog_contract(db)
        stream_cap=_BOUNDS_STREAM_CAP if bounded else _METADATA_STREAM_CAP
        text_cap=_BOUNDS_TEXT_CAP if bounded else _METADATA_TEXT_CAP
        conv_cap=_BOUNDS_CONVERSATIONS if bounded else MAX_PROJECTS*MAX_CONVERSATIONS
        msg_cap=_BOUNDS_MESSAGES if bounded else MAX_PROJECTS*MAX_CONVERSATIONS*MAX_MESSAGES
        def overflow():
            if bounded:raise _MetadataCapacity()
            raise deny()
        h=hashlib.sha256(_METADATA_PREFIX)
        new=hashlib.sha256(schema.DOMAIN+_METADATA_PREFIX) if schema is not None else None
        size=len(_METADATA_PREFIX)
        def record(kind,table,row):
            nonlocal size
            values=[['null',None] if v is None else
                    ['integer',v] if type(v) is int else ['text',v] for v in row]
            raw=json.dumps([kind,table,values],ensure_ascii=True,allow_nan=False,
                           separators=(',',':')).encode('ascii')+b'\n'
            size+=len(raw)
            if size>stream_cap:overflow()
            h.update(raw)
            if new is not None:new.update(raw)
        for row in sorted(PROJECT_CATALOG,key=lambda r:r[:3]):
            record('schema',row[2],row)
        version=list(_bounded_rows(db,'project_scope_version',(('version',None),),'version',1))
        if version != [(1,)]:raise deny()
        record('row','project_scope_version',version[0])
        projects={}
        root_keys=set()
        root_ids=set()
        for row in _bounded_rows(db,'projects',(('id',32),('name',320),('root_path',4096),
                                    ('root_key',4096),('root_identity',256)), 'id COLLATE BINARY',MAX_PROJECTS,capacity=bounded):
            Store._stored_project(row)
            pid,_,_,key,oid=row
            if pid in projects or key in root_keys or oid in root_ids:raise deny()
            if bounded and len(projects)>=MAX_PROJECTS:overflow()
            root_keys.add(key);root_ids.add(oid)
            projects[pid]=[0,0]
            record('row','projects',row)
        conversations={}
        names=set()
        conv_ids=set()
        total=0
        for row in _bounded_rows(db,'conversations',(('id',32),('project_id',32),('name',320),
                                     ('name_key',1280),('revision',None),('draft',MAX_TEXT)),
                                     'project_id COLLATE BINARY,id COLLATE BINARY',conv_cap,capacity=bounded):
            cid,pid,name,key,rev,draft=row
            Store._stored_summary((cid,pid,name,rev,key))
            n=_text(draft)
            if pid not in projects or cid in conv_ids or (pid,key) in names:raise deny()
            conv_ids.add(cid);names.add((pid,key))
            projects[pid][0]+=1
            projects[pid][1]+=n
            total+=n
            if projects[pid][0]>MAX_CONVERSATIONS or projects[pid][1]>MAX_PROJECT_TEXT:raise deny()
            if total>text_cap:overflow()
            if bounded and len(conversations)>=conv_cap:overflow()
            conversations[(pid,cid)]=[rev,0]
            record('row','conversations',row)
        messages=0
        for row in _bounded_rows(db,'conversation_messages',(('project_id',32),('conversation_id',32),
                   ('seq',None),('text',MAX_TEXT)), 'project_id COLLATE BINARY,conversation_id COLLATE BINARY,seq',
                   msg_cap,capacity=bounded):
            pid,cid,seq,body=row
            _id(pid);_id(cid)
            n=_text(body,True)
            conv=conversations.get((pid,cid))
            if conv is None or seq!=conv[1]+1 or seq>MAX_MESSAGES or seq>conv[0]:raise deny()
            conv[1]=seq
            projects[pid][1]+=n
            total+=n
            if projects[pid][1]>MAX_PROJECT_TEXT:raise deny()
            if total>text_cap:overflow()
            messages+=1
            if bounded and messages>msg_cap:overflow()
            record('row','conversation_messages',row)
        if db.execute("PRAGMA foreign_key_check").fetchone() is not None:raise deny()
        project=h.hexdigest()
        if schema is not None:
            state=schema.state(db,pin)
            schema.frame(new,state)
            return new.hexdigest(),project,state
        return project,project,None
    except _MetadataCapacity:
        raise
    except Exception:
        raise deny() from None


def metadata_digest(db):
    return _metadata_parts(db)[0]

def _strict_object(pairs):
    out={}
    for k,v in pairs:
        if k in out:raise ValueError('duplicate')
        out[k]=v
    return out


def _anchor_bytes(path):
    marker=anchor_path(path)
    if marker.is_symlink():raise deny()
    if not marker.exists():return None
    if not marker.is_file() or marker.stat().st_size>1024:raise deny()
    with marker.open('rb') as stream:
        raw=stream.read(1025)
    if len(raw)>1024:raise deny()
    return raw


def _decode_anchor(raw):
    obj=json.loads(raw.decode('ascii'),object_pairs_hook=_strict_object)
    if type(obj) is not dict or type(obj.get('schema')) is not int:raise deny()
    if obj['schema']==1 and set(obj)=={'schema','sha256'} and _hex(obj['sha256'],64):
        return obj['sha256']
    if (obj['schema']==2 and set(obj)=={'schema','ledger_sha256','metadata_sha256'}
            and _hex(obj['ledger_sha256'],64) and _hex(obj['metadata_sha256'],64)):
        return SnapshotPair(obj['ledger_sha256'],obj['metadata_sha256'])
    raise deny()


def _fixture_mode(db, path):
    pin=getattr(db,'_fixture',None)
    _require_policy_owner(path,pin)
    if pin is None:return 1
    if type(pin) is not FixturePin:raise deny()
    pin.check(path)
    return pin.mode


def _validate_pair(db,path):
    mode=_fixture_mode(db,path)
    pin=getattr(db,'_fixture',None)
    if pin is not None and pin.metadata_policy==PROJECT_MISSION_SOFTWARE_DELIVERY_V1 and mode==1:
        if pin._software_stage=='active' and db._component=='software_bootstrap':
            _catalog(db,frozenset())
            if _anchor_bytes(path) is not None:raise deny()
            return None,None
        if pin._software_stage=='ready' and db._component=='enable':_software_enable_current(pin)
        elif pin._software_stage!='readback' or db._component!='read':raise deny()
        _software_catalog(db)
        raw=_anchor_bytes(path);ledger=ledger_v1(db)
        if pin._software_expected!=(ledger,raw) or raw is None or _decode_anchor(raw)!=ledger:raise deny()
        pin.check(path)
        return ledger,raw
    if pin is not None and pin.metadata_policy==PROJECT_MISSION_RESEARCH_DELIVERY_V1 and mode==1:
        if pin._research_stage=='active' and db._component=='research_bootstrap':
            _catalog(db,frozenset())
            if _anchor_bytes(path) is not None:raise deny()
            return None,None
        if pin._research_stage=='ready' and db._component=='enable':_research_enable_current(pin)
        elif pin._research_stage!='readback' or db._component!='read':raise deny()
        _research_catalog(db)
        raw=_anchor_bytes(path);ledger=ledger_v1(db)
        if pin._research_expected!=(ledger,raw) or raw is None or _decode_anchor(raw)!=ledger:raise deny()
        pin.check(path)
        return ledger,raw
    if pin is not None and pin.metadata_policy==PROJECT_MISSION_PUMP_DEMAND_V1 and mode==1:
        if pin._pump_stage=='active' and db._component=='pump_bootstrap':
            _catalog(db,frozenset())
            if _anchor_bytes(path) is not None:raise deny()
            return None,None
        if pin._pump_stage=='ready' and db._component=='enable':_pump_enable_current(pin)
        elif pin._pump_stage!='readback' or db._component!='read':raise deny()
        _pump_catalog(db)
        raw=_anchor_bytes(path);ledger=ledger_v1(db)
        if pin._pump_expected!=(ledger,raw) or raw is None or _decode_anchor(raw)!=ledger:raise deny()
        pin.check(path)
        return ledger,raw
    # Any explicitly selected project fixture rejects the continuation
    # column before project metadata or the old anchor can be accepted.
    if getattr(db,'_fixture',None) is not None and _continuation_schema(db):raise deny()
    if mode==2:
        meta=metadata_digest(db)
        ledger=ledger_v1(db)
        raw=_anchor_bytes(path)
        if ledger is None or raw is None:raise deny()
        current=SnapshotPair(ledger,meta)
        if _decode_anchor(raw)!=current:raise deny()
    else:
        current=snapshot(db)
        raw=_anchor_bytes(path)
        if raw is not None:
            if current is None or _decode_anchor(raw)!=current:raise deny()
        elif current is not None:raise deny()
    _fixture_mode(db,path)
    return current,raw


def validate(db,path):
    try:
        return _validate_pair(db,path)[0]
    except (OSError,ValueError,TypeError,sqlite3.Error,RecursionError):
        raise deny() from None


def enable_project_metadata(db, approval, authority):
    """Explicit fixture-only classic empty-host enable under real writer lock.

    authority.consume(approval) is a trusted independent, atomic one-use
    approval port, not an implementation of native authorization. A matching
    positive typed receipt is required. Failure is permanently spent locally.
    """
    from project_native_transaction_owner import _CLASSIC
    from project_scope import SCHEMA
    pin=getattr(db,'_fixture',None)
    if (type(db) is not HostConnection or type(pin) is not FixturePin
            or pin.mode!=1 or db._component!='enable' or not db._checked
            or not db.in_transaction or type(db._before) is not str
            or _continuation_schema(db)):
        raise deny()
    with pin._enable_lock:
        if pin._enable_spent:raise deny()
        pin._enable_spent=True
        try:
            pin.check(db.host_path)
            demo=pin.metadata_policy in _EXECUTION_POLICIES
            if pin.metadata_policy==PROJECT_MISSION_SOFTWARE_DELIVERY_V1:
                current,issuer=_software_enable_current(pin)
                if current is not approval or issuer is not authority:raise deny()
                from project_mission_software_schema import bootstrap_check, DDL as execution_ddl
                bootstrap_check(db)
            elif pin.metadata_policy==PROJECT_MISSION_RESEARCH_DELIVERY_V1:
                current,issuer=_research_enable_current(pin)
                if current is not approval or issuer is not authority:raise deny()
                from project_mission_research_schema import bootstrap_check, DDL as execution_ddl
                bootstrap_check(db)
            elif pin.metadata_policy==PROJECT_MISSION_PUMP_DEMAND_V1:
                current,issuer=_pump_enable_current(pin)
                if current is not approval or issuer is not authority:raise deny()
                from project_mission_pump_schema import bootstrap_check, DDL as execution_ddl
                bootstrap_check(db)
            elif demo:
                from project_mission_execution_schema import bootstrap_check, DDL as execution_ddl
                bootstrap_check(db)
            else:_catalog(db,_CLASSIC)
            raw=db._anchor_before
            if (type(approval) is not EnableApproval or raw is None
                    or approval.identity!=pin.identity or not _hex(approval.approval_id,32)
                    or approval.old_anchor_sha256!=hashlib.sha256(raw).hexdigest()
                    or approval.ledger_sha256!=db._before or approval.metadata!='ABSENT'
                    or type(approval.expires_ns) is not int or approval.expires_ns<=time.monotonic_ns()
                    or _validate_pair(db,db.host_path)!=(db._before,raw)):
                raise deny()
            handoff=pin.metadata_policy in _HANDOFF_POLICIES
            if handoff:
                import project_mission_handoff_schema as mh
                mh.empty_ledger(db)
                if pin.metadata_stop_observed():raise deny()
            receipt=authority.consume(approval)
            if (type(receipt) is not EnableReceipt or receipt!=EnableReceipt(approval,'SPENT')
                    or approval.expires_ns<=time.monotonic_ns()):raise deny()
            pin.check(db.host_path)
            if handoff and pin.metadata_stop_observed():raise deny()
            db._handoff_sql=handoff
            try:
                for sql in SCHEMA:db.execute(sql)
                db.execute("INSERT INTO project_scope_version VALUES (1)")
                if handoff:
                    for sql in mh.DDL:db.execute(sql)
                    if demo:db.execute(execution_ddl)
                    # Independently issued enable approval supplies the fixed
                    # source identity; no autonomous/journal initialization.
                    pin._handoff_source=approval.approval_id
                    db.execute("INSERT INTO agent_journal_meta VALUES (1,?,'1.0')",(pin._handoff_source,))
            finally:db._handoff_sql=False
            db._enable_pair=SnapshotPair(ledger_v1(db),metadata_digest(db))
            db._enable_expires=approval.expires_ns
            if db._enable_pair.ledger_sha256!=db._before:raise deny()
        except BaseException:
            pin.poison()
            raise

def write_anchor(path,digest):
    marker=anchor_path(path)
    temp=None
    try:
        with tempfile.NamedTemporaryFile(mode='w',encoding='ascii',dir=marker.parent,delete=False) as out:
            temp=Path(out.name)
            record=({'schema':2,'ledger_sha256':digest.ledger_sha256,
                      'metadata_sha256':digest.metadata_sha256}
                    if type(digest) is SnapshotPair else {'schema':1,'sha256':digest})
            json.dump(record,out,sort_keys=True)
            out.flush();os.fsync(out.fileno())
        os.replace(temp,marker)
        if os.name!='nt':
            fd=os.open(marker.parent,os.O_RDONLY|os.O_DIRECTORY)
            try:os.fsync(fd)
            finally:os.close(fd)
    except OSError:
        raise deny() from None
    finally:
        if temp is not None:temp.unlink(missing_ok=True)

def _sqlite_writer_busy(exc):
    # SQLite's primary code is the low byte of an extended error code.
    # Do not infer contention from localized messages or an arbitrary error.
    code=getattr(exc,'sqlite_errorcode',None)
    return (isinstance(exc,sqlite3.OperationalError) and type(code) is int
            and code & 0xff in (sqlite3.SQLITE_BUSY,sqlite3.SQLITE_LOCKED))

class HostConnection(sqlite3.Connection):
    """SQLite transaction owner. Only explicit BEGIN IMMEDIATE may change authority."""
    _checked=False
    _before=None
    _fixture=None
    _component=None
    _anchor_before=None
    _enable_pair=None
    _enable_expires=None
    _transaction_sql=False
    _handoff_sql=False
    _handoff_before=None
    _selected_admission=None
    _selected_run=None
    _software_sql=False
    _pump_sql=False
    _research_sql=False

    def _fixture_guard(self, action, arg1, arg2, database, trigger):
        # Defense in depth for the cooperating fixture API, including Cursor.
        # Not a sandbox against Python code able to remove the authorizer.
        ok=sqlite3.SQLITE_OK
        no=sqlite3.SQLITE_DENY
        if (getattr(self,'_ready_run_writer',None) is not None and action in
                (sqlite3.SQLITE_INSERT,sqlite3.SQLITE_UPDATE,sqlite3.SQLITE_DELETE)):
            from project_pump_ready_run import writer_allowed
            if not writer_allowed(self):return no
        if action==sqlite3.SQLITE_TRANSACTION:
            return ok if self._transaction_sql else no
        if action in (sqlite3.SQLITE_ATTACH,sqlite3.SQLITE_DETACH,sqlite3.SQLITE_SAVEPOINT):
            return no
        if self._fixture.metadata_policy==PROJECT_MISSION_SOFTWARE_DELIVERY_V1 and self._component=='software_bootstrap':
            if action in (sqlite3.SQLITE_INSERT,sqlite3.SQLITE_UPDATE,sqlite3.SQLITE_DELETE,
                          sqlite3.SQLITE_CREATE_TABLE,sqlite3.SQLITE_CREATE_INDEX,sqlite3.SQLITE_REINDEX):
                if (self._component!='software_bootstrap' or not self._software_sql or not self._checked
                        or self._fixture._software_stage!='active' or self._fixture._software_connection is not self
                        or database!='main' or trigger is not None):return no
                if action==sqlite3.SQLITE_CREATE_TABLE:return ok if arg1 in (*TABLES,'missions') else no
                indexes={'execution_mission','execution_replay','execution_effect_replay',
                         'sqlite_autoindex_missions_1','sqlite_autoindex_grants_1','sqlite_autoindex_executions_1'}
                if action==sqlite3.SQLITE_CREATE_INDEX:return ok if arg1 in indexes and arg2 in (*TABLES,'missions') else no
                if action==sqlite3.SQLITE_REINDEX:return ok if arg1 in indexes else no
                if action==sqlite3.SQLITE_INSERT:return ok if arg1 in ('sqlite_master','sqlite_schema','control') else no
                if action==sqlite3.SQLITE_UPDATE:return ok if arg1 in ('sqlite_master','sqlite_schema') and arg2 in ('type','name','tbl_name','rootpage','sql') else no
                return no
        if self._fixture.metadata_policy==PROJECT_MISSION_RESEARCH_DELIVERY_V1 and self._component=='research_bootstrap':
            if action in (sqlite3.SQLITE_INSERT,sqlite3.SQLITE_UPDATE,sqlite3.SQLITE_DELETE,
                          sqlite3.SQLITE_CREATE_TABLE,sqlite3.SQLITE_CREATE_INDEX,sqlite3.SQLITE_REINDEX):
                if (self._component!='research_bootstrap' or not self._research_sql or not self._checked
                        or self._fixture._research_stage!='active' or self._fixture._research_connection is not self
                        or database!='main' or trigger is not None):return no
                if action==sqlite3.SQLITE_CREATE_TABLE:return ok if arg1 in (*TABLES,'missions') else no
                indexes={'execution_mission','execution_replay','execution_effect_replay',
                         'sqlite_autoindex_missions_1','sqlite_autoindex_grants_1','sqlite_autoindex_executions_1'}
                if action==sqlite3.SQLITE_CREATE_INDEX:return ok if arg1 in indexes and arg2 in (*TABLES,'missions') else no
                if action==sqlite3.SQLITE_REINDEX:return ok if arg1 in indexes else no
                if action==sqlite3.SQLITE_INSERT:return ok if arg1 in ('sqlite_master','sqlite_schema','control') else no
                if action==sqlite3.SQLITE_UPDATE:return ok if arg1 in ('sqlite_master','sqlite_schema') and arg2 in ('type','name','tbl_name','rootpage','sql') else no
                return no
        if self._fixture.metadata_policy==PROJECT_MISSION_PUMP_DEMAND_V1 and self._component=='pump_bootstrap':
            if action in (sqlite3.SQLITE_INSERT,sqlite3.SQLITE_UPDATE,sqlite3.SQLITE_DELETE,
                          sqlite3.SQLITE_CREATE_TABLE,sqlite3.SQLITE_CREATE_INDEX,sqlite3.SQLITE_REINDEX):
                if (self._component!='pump_bootstrap' or not self._pump_sql or not self._checked
                        or self._fixture._pump_stage!='active' or self._fixture._pump_connection is not self
                        or database!='main' or trigger is not None):return no
                if action==sqlite3.SQLITE_CREATE_TABLE:return ok if arg1 in (*TABLES,'missions') else no
                indexes={'execution_mission','execution_replay','execution_effect_replay',
                         'sqlite_autoindex_missions_1','sqlite_autoindex_grants_1','sqlite_autoindex_executions_1'}
                if action==sqlite3.SQLITE_CREATE_INDEX:return ok if arg1 in indexes and arg2 in (*TABLES,'missions') else no
                if action==sqlite3.SQLITE_REINDEX:return ok if arg1 in indexes else no
                if action==sqlite3.SQLITE_INSERT:return ok if arg1 in ('sqlite_master','sqlite_schema','control') else no
                if action==sqlite3.SQLITE_UPDATE:return ok if arg1 in ('sqlite_master','sqlite_schema') and arg2 in ('type','name','tbl_name','rootpage','sql') else no
                return no
        handoff=self._fixture.metadata_policy in _HANDOFF_POLICIES
        demo=handoff and self._fixture.metadata_policy==PROJECT_MISSION_DEMO_EXECUTION_V1
        local_turn=handoff and self._fixture.metadata_policy==PROJECT_MISSION_LOCAL_TURN_V1
        gemini_turn=handoff and self._fixture.metadata_policy==PROJECT_MISSION_GEMINI_TURN_V1
        research_claim=handoff and self._fixture.metadata_policy==PROJECT_MISSION_RESEARCH_DELIVERY_V1
        pump_claim=handoff and self._fixture.metadata_policy==PROJECT_MISSION_PUMP_DEMAND_V1
        software=handoff and self._fixture.metadata_policy==PROJECT_MISSION_SOFTWARE_DELIVERY_V1
        if software and self._component in _SOFTWARE_PHASES:
            if action in (sqlite3.SQLITE_INSERT,sqlite3.SQLITE_UPDATE,sqlite3.SQLITE_DELETE):
                if self._selected_run is None or not self._handoff_sql or not self._checked or database!='main' or trigger is not None:return no
                c=self._component
                if action==sqlite3.SQLITE_UPDATE and arg1=='agent_missions' and arg2=='payload':return ok
                if action==sqlite3.SQLITE_INSERT and arg1=='agent_events' and c!='software_dispatch':return ok
                if arg1=='executions':
                    if c=='software_dispatch' and action==sqlite3.SQLITE_INSERT:return ok
                    cols={'software_dispatch':('state','operation_deadline','result_binding'),'software_close':('state','cleanup','observed_calls','observed_tokens','result_binding')}
                    if action==sqlite3.SQLITE_UPDATE and arg2 in cols.get(c,()):return ok
                if c=='software_close':
                    if action==sqlite3.SQLITE_UPDATE and arg1=='grants' and arg2=='revoked':return ok
                    if action==sqlite3.SQLITE_DELETE and arg1=='execution_activity':return ok
                return no
            if action==sqlite3.SQLITE_PRAGMA and arg1=='table_info' and arg2=='executions' and self._selected_run is not None and self._handoff_sql and self._checked:return ok
        if research_claim and self._component in _RESEARCH_PHASES:
            if action in (sqlite3.SQLITE_INSERT,sqlite3.SQLITE_UPDATE,sqlite3.SQLITE_DELETE):
                if self._selected_run is None or not self._handoff_sql or not self._checked or database!='main' or trigger is not None:return no
                c=self._component
                if action==sqlite3.SQLITE_UPDATE and arg1=='agent_missions' and arg2=='payload':return ok
                if action==sqlite3.SQLITE_INSERT and arg1=='agent_events' and c!='research_dispatch':return ok
                if arg1=='executions':
                    if c=='research_dispatch' and action==sqlite3.SQLITE_INSERT:return ok
                    cols={'research_dispatch':('state','operation_deadline','result_binding'),'research_close':('state','cleanup','observed_calls','observed_tokens','result_binding')}
                    if action==sqlite3.SQLITE_UPDATE and arg2 in cols.get(c,()):return ok
                if c=='research_close':
                    if action==sqlite3.SQLITE_UPDATE and arg1=='grants' and arg2=='revoked':return ok
                    if action==sqlite3.SQLITE_DELETE and arg1=='execution_activity':return ok
                return no
            if action==sqlite3.SQLITE_PRAGMA and arg1=='table_info' and arg2=='executions' and self._selected_run is not None and self._handoff_sql and self._checked:return ok
        if pump_claim and self._component in _PUMP_PHASES:
            if action in (sqlite3.SQLITE_INSERT,sqlite3.SQLITE_UPDATE,sqlite3.SQLITE_DELETE):
                if self._selected_run is None or not self._handoff_sql or not self._checked or database!='main' or trigger is not None:return no
                c=self._component
                if action==sqlite3.SQLITE_UPDATE and arg1=='agent_missions' and arg2=='payload':return ok
                if action==sqlite3.SQLITE_INSERT and arg1=='agent_events' and c!='pump_dispatch':return ok
                if arg1=='executions':
                    if c=='pump_dispatch' and action==sqlite3.SQLITE_INSERT:return ok
                    cols={'pump_dispatch':('state','operation_deadline','result_binding'),'pump_close':('state','cleanup','observed_calls','observed_tokens','result_binding')}
                    if action==sqlite3.SQLITE_UPDATE and arg2 in cols.get(c,()):return ok
                if c=='pump_close':
                    if action==sqlite3.SQLITE_UPDATE and arg1=='grants' and arg2=='revoked':return ok
                    if action==sqlite3.SQLITE_DELETE and arg1=='execution_activity':return ok
                return no
            if action==sqlite3.SQLITE_PRAGMA and arg1=='table_info' and arg2=='executions' and self._selected_run is not None and self._handoff_sql and self._checked:return ok
        if gemini_turn and self._component in _GEMINI_PHASES:
            if action in (sqlite3.SQLITE_INSERT,sqlite3.SQLITE_UPDATE,sqlite3.SQLITE_DELETE):
                if self._selected_run is None or not self._handoff_sql or not self._checked or database!='main' or trigger is not None:return no
                c=self._component
                if c in ('gemini_decision','gemini_dispatch','gemini_action','gemini_tool_dispatch','gemini_close') and action==sqlite3.SQLITE_UPDATE and arg1=='agent_missions' and arg2=='payload':return ok
                if c in ('gemini_decision','gemini_action','gemini_close') and action==sqlite3.SQLITE_INSERT and arg1=='agent_events':return ok
                if arg1=='executions':
                    if c in ('gemini_dispatch','gemini_tool_dispatch') and action==sqlite3.SQLITE_INSERT:return ok
                    cols={'gemini_dispatch':('state','operation_deadline'),'gemini_effect':('effect_binding','effect_identity'),
                          'gemini_quota':('quota_receipt',),'gemini_transport':('transport_started',),
                          'gemini_action':('state','cleanup','observed_calls','observed_tokens'),
                          'gemini_tool_dispatch':('state','operation_deadline','result_binding'),
                          'gemini_close':('state','cleanup','observed_calls','observed_tokens','result_binding')}
                    if action==sqlite3.SQLITE_UPDATE and arg2 in cols.get(c,()):return ok
                if c=='gemini_close':
                    if action==sqlite3.SQLITE_UPDATE and arg1=='grants' and arg2=='revoked':return ok
                    if action==sqlite3.SQLITE_DELETE and arg1=='execution_activity':return ok
                return no
            if (action==sqlite3.SQLITE_PRAGMA and arg1=='table_info' and arg2=='executions'
                    and self._selected_run is not None and self._handoff_sql and self._checked):return ok
        if local_turn and self._component in _LOCAL_PHASES:
            if action in (sqlite3.SQLITE_INSERT,sqlite3.SQLITE_UPDATE,sqlite3.SQLITE_DELETE):
                if self._selected_run is None or not self._handoff_sql or not self._checked or database!='main' or trigger is not None:return no
                c=self._component
                if action==sqlite3.SQLITE_UPDATE and arg1=='agent_missions' and arg2=='payload' and c not in ('local_effect','local_transport'):return ok
                if action==sqlite3.SQLITE_INSERT and arg1=='agent_events' and c in ('local_decision','local_action','local_close'):return ok
                if c in ('local_director_dispatch','local_tool_dispatch') and arg1=='executions':
                    if action==sqlite3.SQLITE_INSERT:return ok
                    if action==sqlite3.SQLITE_UPDATE and arg2 in ('state','operation_deadline','result_binding'):return ok
                if action==sqlite3.SQLITE_UPDATE and arg1=='executions':
                    cols={'local_effect':('effect_binding','effect_identity'),'local_transport':('transport_started',),
                          'local_action':('state','cleanup','observed_calls','observed_tokens'),
                          'local_close':('state','cleanup','observed_calls','observed_tokens','result_binding')}
                    if arg2 in cols.get(c,()):return ok
                if c=='local_close':
                    if action==sqlite3.SQLITE_UPDATE and arg1=='grants' and arg2=='revoked':return ok
                    if action==sqlite3.SQLITE_DELETE and arg1=='execution_activity':return ok
                return no
            if (action==sqlite3.SQLITE_PRAGMA and arg1=='table_info' and arg2=='executions'
                    and self._selected_run is not None and self._handoff_sql and self._checked):return ok
        if demo and self._component in ('demo_decision','demo_action','demo_dispatch','demo_failed','demo_close'):
            if action in (sqlite3.SQLITE_INSERT,sqlite3.SQLITE_UPDATE,sqlite3.SQLITE_DELETE):
                if (self._selected_run is None or not self._handoff_sql or not self._checked
                        or database!='main' or trigger is not None):return no
                if action==sqlite3.SQLITE_UPDATE and arg1=='agent_missions' and arg2=='payload':return ok
                if self._component!='demo_dispatch' and action==sqlite3.SQLITE_INSERT and arg1=='agent_events':return ok
                if self._component=='demo_dispatch':
                    if action==sqlite3.SQLITE_INSERT and arg1=='executions':return ok
                    if action==sqlite3.SQLITE_UPDATE and arg1=='executions' and arg2 in ('state','operation_deadline','result_binding'):return ok
                if self._component in ('demo_failed','demo_close') and action==sqlite3.SQLITE_UPDATE and arg1=='executions' and arg2 in ('state','cleanup','observed_calls','observed_tokens','result_binding'):return ok
                if self._component=='demo_close':
                    if action==sqlite3.SQLITE_UPDATE and arg1=='grants' and arg2=='revoked':return ok
                    if action==sqlite3.SQLITE_DELETE and arg1=='execution_activity':return ok
                return no
            if (action==sqlite3.SQLITE_PRAGMA and arg1=='table_info' and arg2=='executions'
                    and self._selected_run is not None and self._handoff_sql and self._checked):return ok
        if ((demo and self._component=='selected_claim') or (local_turn and self._component=='local_claim') or (gemini_turn and self._component=='gemini_claim') or (software and self._component=='software_claim') or (research_claim and self._component=='research_claim') or (pump_claim and self._component=='pump_claim')) and action in (sqlite3.SQLITE_INSERT,sqlite3.SQLITE_UPDATE,sqlite3.SQLITE_DELETE):
            if not self._handoff_sql or not self._checked or database!='main' or trigger is not None or ((local_turn or gemini_turn or software or research_claim or pump_claim) and self._selected_admission is None):return no
            if action==sqlite3.SQLITE_INSERT:return ok if arg1 in ('grants','execution_activity','agent_events','project_agent_execution_claim') else no
            if action==sqlite3.SQLITE_UPDATE:return ok if arg1=='agent_missions' and arg2=='payload' else no
            return no
        if (demo or local_turn or gemini_turn or software or research_claim or pump_claim) and self._component=='read' and action==sqlite3.SQLITE_PRAGMA and arg1=='table_info' and arg2=='executions' and self._checked:return ok
        if handoff and action==sqlite3.SQLITE_REINDEX:
            # SQLite emits REINDEX while building this one fixed new index.
            return ok if (self._component=='enable' and self._handoff_sql and self._checked
                          and database=='main' and trigger is None and arg1=='agent_events_mission') else no
        if handoff and action in (sqlite3.SQLITE_INSERT,sqlite3.SQLITE_UPDATE,sqlite3.SQLITE_DELETE,
                                  sqlite3.SQLITE_CREATE_TABLE,sqlite3.SQLITE_CREATE_INDEX):
            if self._component!='metadata':
                if not self._handoff_sql or not self._checked or database!='main' or trigger is not None:return no
                import project_mission_handoff_schema as mh
                from project_scope import SCHEMA_MAP
                if self._component=='enable':
                    if action in (sqlite3.SQLITE_CREATE_TABLE,sqlite3.SQLITE_CREATE_INDEX):
                        name=arg1 if action==sqlite3.SQLITE_CREATE_TABLE else arg2
                        return ok if name in (*SCHEMA_MAP,*mh.TABLE_NAMES,*(['project_agent_execution_claim'] if demo or local_turn or gemini_turn or software or research_claim or self._fixture.metadata_policy==PROJECT_MISSION_PUMP_DEMAND_V1 else [])) else no
                    return ok if arg1 in (*SCHEMA_MAP,'agent_journal_meta','sqlite_master','sqlite_schema') else no
                if action!=sqlite3.SQLITE_INSERT:return no
                allowed={'handoff_claim':(mh.CLAIM_TABLE,),
                         'handoff_publish':('agent_missions','agent_events',mh.READY_TABLE)}
                return ok if arg1 in allowed.get(self._component,()) else no
        if action in (sqlite3.SQLITE_INSERT,sqlite3.SQLITE_UPDATE,sqlite3.SQLITE_DELETE):
            if not self._checked or database!='main' or trigger is not None:return no
            if self._fixture.metadata_policy==PROJECT_MISSION_PUMP_DEMAND_V1 and self._component=='metadata':
                from project_pump_input_ready import metadata_allowed
                if not metadata_allowed(self):return no
            from project_scope import SCHEMA_MAP
            if self._component=='metadata':
                if (demo or local_turn or gemini_turn or software or research_claim) and self._handoff_before is not None and self._handoff_before[2][6]:return no
                if self._fixture.metadata_policy==PROJECT_MISSION_PUMP_DEMAND_V1 and self._handoff_before is not None and self._handoff_before[2][1]:return no
                return ok if arg1 in SCHEMA_MAP else no
            if self._component=='ledger':return ok if arg1 in (*TABLES,'missions') else no
            if self._component=='enable':return ok if arg1 in (*SCHEMA_MAP,'sqlite_master','sqlite_schema') else no
            return no
        if action in (sqlite3.SQLITE_CREATE_TABLE,sqlite3.SQLITE_CREATE_INDEX):
            from project_scope import SCHEMA_MAP
            name=arg1 if action==sqlite3.SQLITE_CREATE_TABLE else arg2
            return ok if self._component=='enable' and self._checked and database=='main' and name in SCHEMA_MAP else no
        if action==sqlite3.SQLITE_PRAGMA:
            if arg2 is None and arg1 in ('database_list','journal_mode','encoding','foreign_key_check',
                                         'foreign_keys','query_only','quick_check','busy_timeout'):
                return ok
            if not self.in_transaction and arg1 in ('foreign_keys','query_only') and arg2=='ON':
                return ok
            if arg1=='quick_check' and arg2=='1':return ok
            return no
        if action in (sqlite3.SQLITE_SELECT,sqlite3.SQLITE_READ,sqlite3.SQLITE_FUNCTION,sqlite3.SQLITE_RECURSIVE):
            return ok
        return no

    def _install_fixture(self,pin,component):
        if type(pin) is not FixturePin:raise deny()
        pin.check(self.host_path)
        self._fixture=pin
        self._component=component
        self.set_authorizer(self._fixture_guard)

    def _control(self,method,*args):
        self._transaction_sql=True
        try:return method(*args)
        finally:self._transaction_sql=False

    def _begin_immediate(self,sql,parameters,*,operator_existing=None):
        # Only the actual SQLite writer reservation in the explicitly scoped
        # operator path gets the short busy wait and typed contention refusal.
        if self._fixture is not None and self._fixture.metadata_policy in _HANDOFF_POLICIES:
            self._fixture.check(self.host_path)
            if self._fixture.metadata_stop_observed():raise deny()
        if self._fixture is not None and self._fixture.metadata_policy==PROJECT_MISSION_PUMP_DEMAND_V1 and self._fixture.mode==2:
            from project_pump_input_ready import metadata_begin,begin_ticket
            metadata_begin(self)
            if getattr(self,'_ready_run_writer',None) is not None:
                from project_pump_ready_run import writer_begin
                writer_begin(self)
            else:begin_ticket(self)
        if operator_existing is not None:
            super().execute(f'PRAGMA busy_timeout={_OPERATOR_BUSY_MS}')
        try:
            cursor=self._control(super().execute,sql,parameters)
        except sqlite3.OperationalError as exc:
            if (operator_existing is True and _sqlite_writer_busy(exc)
                    and not self.in_transaction and not self._checked and self._before is None):
                from security_control import SecurityDenied
                raise SecurityDenied('operator_admission_busy') from None
            raise
        try:
            # Once reservation succeeded, restore the normal writer timeout
            # before anchor verification, DDL, subsequent writes or commit.
            if operator_existing is not None:
                super().execute(f'PRAGMA busy_timeout={_DEFAULT_BUSY_MS}')
            if self._fixture is None:
                self._before=validate(self,self.host_path)
            else:
                try:self._before,self._anchor_before=_validate_pair(self,self.host_path)
                except Exception:raise deny() from None
            self._continuation_before=(_continuation_rows(self) if self._fixture is None
                                       and self.host_path.name not in RELATED else None)
            if self._fixture is not None and self._fixture.metadata_policy in _HANDOFF_POLICIES:
                if self._fixture.metadata_stop_observed():raise deny()
                if self._fixture.mode==2:self._handoff_before=_metadata_parts(self)
            self._checked=True
            if getattr(self,'_input_ready_ticket',None) is not None:
                from project_pump_input_ready import check_begin
                check_begin(self)
            if getattr(self,'_ready_run_writer',None) is not None:
                from project_pump_ready_run import writer_checked
                writer_checked(self)
        except BaseException:
            if self._fixture is not None and self._fixture.metadata_policy in _HANDOFF_POLICIES:
                self._fixture.poison()
            self._control(super().rollback)
            raise
        return cursor

    def begin_operator_admission(self,*,existing):
        if type(existing) is not bool or self.in_transaction or self._checked or self._before is not None:
            raise deny()
        return self._begin_immediate('BEGIN IMMEDIATE',(),operator_existing=existing)

    def execute(self,sql,parameters=()):
        if self._fixture is not None and self._fixture._failed:raise deny()
        if sql.strip().upper()=='BEGIN IMMEDIATE':
            if self._fixture is not None and self._component=='read':raise deny()
            return self._begin_immediate(sql,parameters)
        self._start_write(sql)
        return super().execute(sql,parameters)

    def _start_write(self,sql):
        if sql.lstrip().split(None,1)[0].upper() in ('INSERT','REPLACE','UPDATE','DELETE') and not self._checked:
            if self.in_transaction:raise deny()
            self.execute('BEGIN IMMEDIATE')

    def executemany(self,sql,parameters):
        self._start_write(sql)
        return super().executemany(sql,parameters)

    def commit(self):
        if self._fixture is not None:
            if self._fixture.metadata_policy==PROJECT_MISSION_SOFTWARE_DELIVERY_V1 and self._component=='software_bootstrap':return self._software_commit()
            if self._fixture.metadata_policy==PROJECT_MISSION_RESEARCH_DELIVERY_V1 and self._component=='research_bootstrap':return self._research_commit()
            if self._fixture.metadata_policy==PROJECT_MISSION_PUMP_DEMAND_V1 and self._component=='pump_bootstrap':return self._pump_commit()
            result=self._fixture_commit()
            if getattr(self,"_pump_metadata_ticket",None) is not None:
                from project_pump_input_ready import metadata_end
                metadata_end(self)
            return result
        if self._checked:
            if self.host_path.name not in RELATED:_continuation_commit_guard(self)
            after=snapshot(self)
            if after!=self._before:
                if after is None:raise deny()
                # Persist the new expectation BEFORE allowing SQLite to commit.
                # If commit then fails, keep the anchor: fail closed.
                write_anchor(self.host_path,after)
        try:
            super().commit()
        finally:
            self._checked=False
            self._before=None
            self._continuation_before=None;self._continuation_transition=False;self._continuation_private=False;self._continuation_qualification=None

    def _software_commit(self):
        pin=self._fixture
        try:
            if (self._component!='software_bootstrap' or pin._software_stage!='active'
                    or pin._software_connection is not self or not self._checked or not self.in_transaction or self._before is not None
                    or self._anchor_before is not None or self._software_sql
                    or self.execute('PRAGMA foreign_keys').fetchone()!=(1,)):raise deny()
            pin.check(self.host_path);_software_catalog(self)
            after=ledger_v1(self)
            if after is None or _anchor_bytes(self.host_path) is not None:raise deny()
            pin.check(self.host_path)
            write_anchor(self.host_path,after)
            raw=_anchor_bytes(self.host_path)
            if raw is None or _decode_anchor(raw)!=after:raise deny()
            pin.check(self.host_path)
            self._control(super().commit)
            pin._software_expected=(after,raw)
            pin._software_stage='readback'
            with read_transaction(self.host_path,fixture=pin) as reader:
                if reader._before!=after:raise deny()
            pin.check(self.host_path)
            if _anchor_bytes(self.host_path)!=raw:raise deny()
            pin._software_stage='ready'
        except BaseException:
            pin.poison()
            try:self._control(super().rollback)
            except Exception:pass
            raise deny() from None
        finally:
            self._checked=False;self._before=None;self._anchor_before=None
            self._software_sql=False

    def _research_commit(self):
        pin=self._fixture
        try:
            if (self._component!='research_bootstrap' or pin._research_stage!='active'
                    or pin._research_connection is not self or not self._checked or not self.in_transaction or self._before is not None
                    or self._anchor_before is not None or self._research_sql
                    or self.execute('PRAGMA foreign_keys').fetchone()!=(1,)):raise deny()
            pin.check(self.host_path);_research_catalog(self)
            after=ledger_v1(self)
            if after is None or _anchor_bytes(self.host_path) is not None:raise deny()
            pin.check(self.host_path)
            write_anchor(self.host_path,after)
            raw=_anchor_bytes(self.host_path)
            if raw is None or _decode_anchor(raw)!=after:raise deny()
            pin.check(self.host_path)
            self._control(super().commit)
            pin._research_expected=(after,raw)
            pin._research_stage='readback'
            with read_transaction(self.host_path,fixture=pin) as reader:
                if reader._before!=after:raise deny()
            pin.check(self.host_path)
            if _anchor_bytes(self.host_path)!=raw:raise deny()
            pin._research_stage='ready'
        except BaseException:
            pin.poison()
            try:self._control(super().rollback)
            except Exception:pass
            raise deny() from None
        finally:
            self._checked=False;self._before=None;self._anchor_before=None
            self._research_sql=False

    def _pump_commit(self):
        pin=self._fixture
        try:
            if (self._component!='pump_bootstrap' or pin._pump_stage!='active'
                    or pin._pump_connection is not self or not self._checked or not self.in_transaction or self._before is not None
                    or self._anchor_before is not None or self._pump_sql
                    or self.execute('PRAGMA foreign_keys').fetchone()!=(1,)):raise deny()
            pin.check(self.host_path);_pump_catalog(self)
            after=ledger_v1(self)
            if after is None or _anchor_bytes(self.host_path) is not None:raise deny()
            pin.check(self.host_path)
            write_anchor(self.host_path,after)
            raw=_anchor_bytes(self.host_path)
            if raw is None or _decode_anchor(raw)!=after:raise deny()
            pin.check(self.host_path)
            self._control(super().commit)
            pin._pump_expected=(after,raw)
            pin._pump_stage='readback'
            with read_transaction(self.host_path,fixture=pin) as reader:
                if reader._before!=after:raise deny()
            pin.check(self.host_path)
            if _anchor_bytes(self.host_path)!=raw:raise deny()
            pin._pump_stage='ready'
        except BaseException:
            pin.poison()
            try:self._control(super().rollback)
            except Exception:pass
            raise deny() from None
        finally:
            self._checked=False;self._before=None;self._anchor_before=None
            self._pump_sql=False

    def _fixture_commit(self):
        pin=self._fixture
        rt=getattr(self,'_ready_run_writer',None)
        if rt is not None:from project_pump_ready_run import writer_fence,child_reader
        try:
            pin.check(self.host_path)
            if pin.metadata_policy==PROJECT_MISSION_PUMP_DEMAND_V1 and self._component=="metadata":
                from project_pump_input_ready import metadata_allowed
                if not metadata_allowed(self):raise deny()
            if (not self._checked or not self.in_transaction or self._component=='read'
                    or self.execute('PRAGMA foreign_keys').fetchone()!=(1,)):
                raise deny()
            if _anchor_bytes(self.host_path)!=self._anchor_before:raise deny()
            before=self._before
            if _continuation_schema(self):raise deny()
            handoff=pin.metadata_policy in _HANDOFF_POLICIES
            demo=handoff and pin.metadata_policy==PROJECT_MISSION_DEMO_EXECUTION_V1
            local_turn=handoff and pin.metadata_policy==PROJECT_MISSION_LOCAL_TURN_V1
            gemini_turn=handoff and pin.metadata_policy==PROJECT_MISSION_GEMINI_TURN_V1
            research_claim=handoff and pin.metadata_policy==PROJECT_MISSION_RESEARCH_DELIVERY_V1
            pump_claim=handoff and pin.metadata_policy==PROJECT_MISSION_PUMP_DEMAND_V1
            software=handoff and pin.metadata_policy==PROJECT_MISSION_SOFTWARE_DELIVERY_V1
            claim_only=(demo and self._component=='selected_claim' or local_turn and self._component=='local_claim' or gemini_turn and self._component=='gemini_claim' or software and self._component=='software_claim' or research_claim and self._component=='research_claim' or pump_claim and self._component=='pump_claim')
            scoped=(demo and self._component in ('demo_decision','demo_action','demo_dispatch','demo_failed','demo_close') or local_turn and self._component in _LOCAL_PHASES or gemini_turn and self._component in _GEMINI_PHASES or software and self._component in _SOFTWARE_PHASES or research_claim and self._component in _RESEARCH_PHASES or pump_claim and self._component in _PUMP_PHASES)
            if handoff:meta,project,state=_metadata_parts(self)
            else:meta=metadata_digest(self)
            after=SnapshotPair(ledger_v1(self),meta)
            if handoff:
                import project_mission_handoff_schema as mh
                if pin.metadata_stop_observed():raise deny()
                if self._component!='enable':
                    old_meta,old_project,old_state=self._handoff_before
                    if old_meta!=before.metadata_sha256:raise deny()
                    if not (claim_only or demo and self._component in ('demo_dispatch','demo_failed','demo_close') or local_turn and self._component in _LOCAL_PHASES and self._component!='local_decision' or gemini_turn and self._component in _GEMINI_PHASES and self._component!='gemini_decision' or software and self._component in ('software_dispatch','software_close') or research_claim and self._component in ('research_dispatch','research_close') or pump_claim and self._component in ('pump_dispatch','pump_close')) and after.ledger_sha256!=before.ledger_sha256:raise deny()
                    if (claim_only or demo and self._component in ('demo_dispatch','demo_failed','demo_close') or local_turn and self._component in _LOCAL_PHASES and self._component!='local_decision' or gemini_turn and self._component in _GEMINI_PHASES and self._component!='gemini_decision' or software and self._component in ('software_dispatch','software_close') or research_claim and self._component in ('research_dispatch','research_close') or pump_claim and self._component in ('pump_dispatch','pump_close')) and after.ledger_sha256==before.ledger_sha256:raise deny()
                    if self._component!='metadata' and project!=old_project:raise deny()
                    if pin.metadata_policy==PROJECT_MISSION_PUMP_DEMAND_V1:
                        from project_mission_pump_schema import transition
                        transition(self,pin,self._component,old_state,state)
                    elif research_claim:
                        from project_mission_research_schema import transition
                        transition(self,pin,self._component,old_state,state)
                    elif software:
                        from project_mission_software_schema import transition
                        transition(self,pin,self._component,old_state,state)
                    elif gemini_turn:
                        from project_mission_gemini_turn_schema import transition
                        transition(self,pin,self._component,old_state,state)
                    elif local_turn:
                        from project_mission_local_turn_schema import transition
                        transition(self,pin,self._component,old_state,state)
                    elif demo:
                        from project_mission_execution_schema import transition
                        transition(self,pin,self._component,old_state,state)
                    else:mh.transition(self,pin,self._component,old_state,state)
            if self._component=='enable':
                if (pin.mode!=1 or self._enable_pair!=after or before!=after.ledger_sha256
                        or type(self._enable_expires) is not int
                        or time.monotonic_ns()>=self._enable_expires):
                    raise deny()
            elif type(before) is not SnapshotPair or pin.mode!=2:
                raise deny()
            elif self._component=='metadata':
                if after.ledger_sha256!=before.ledger_sha256:raise deny()
            elif self._component=='ledger':
                if after.metadata_sha256!=before.metadata_sha256:raise deny()
            elif not (handoff and self._component in ('handoff_claim','handoff_publish') or claim_only or scoped):raise deny()
            pin.check(self.host_path)
            if claim_only:
                from project_mission_execution import _release_fence
                _release_fence(self,self._selected_admission)
            if scoped:
                from project_mission_execution import _phase_fence
                _phase_fence(self,self._selected_run)
            if _anchor_bytes(self.host_path)!=self._anchor_before:raise deny()
            if (pin.metadata_policy==PROJECT_METADATA_BOUNDS_V1 and self._component=='metadata'
                    and pin.metadata_stop_observed()):raise deny()
            if handoff and pin.metadata_stop_observed():raise deny()
            if pin.metadata_policy==PROJECT_MISSION_PUMP_DEMAND_V1 and self._component in ('handoff_claim','handoff_publish'):
                from project_mission_handoff import _pump_writer_check
                _pump_writer_check(self,pin,mh.Claim(*state[1][0]),stage="before",after=after)
            if pin.metadata_policy==PROJECT_MISSION_PUMP_DEMAND_V1 and self._component=='enable':_pump_enable_current(pin)
            if research_claim and self._component=='enable':_research_enable_current(pin)
            if software and self._component=='enable':_software_enable_current(pin)
            if rt is not None:writer_fence(self,'before',after)
            if after!=before:
                write_anchor(self.host_path,after)
            if handoff and pin.metadata_stop_observed():raise deny()
            if pin.metadata_policy==PROJECT_MISSION_PUMP_DEMAND_V1 and self._component in ('handoff_claim','handoff_publish'):
                from project_mission_handoff import _pump_writer_check
                _pump_writer_check(self,pin,mh.Claim(*state[1][0]),stage="anchored",after=after)
            if pin.metadata_policy==PROJECT_MISSION_PUMP_DEMAND_V1 and self._component=='enable':_pump_enable_current(pin)
            if research_claim and self._component=='enable':_research_enable_current(pin)
            if software and self._component=='enable':_software_enable_current(pin)
            if rt is not None:writer_fence(self,'anchored',after)
            if claim_only:_release_fence(self,self._selected_admission)
            if scoped:_phase_fence(self,self._selected_run)
            # Never restore the anchor if the following commit or readback
            # fails. A failed publication may already have replaced it.
            self._control(super().commit)
            if self._component=='enable':
                pin._mode=2
                if software:pin._software_stage='enabled'
                if research_claim:pin._research_stage='enabled'
                if pin.metadata_policy==PROJECT_MISSION_PUMP_DEMAND_V1:pin._pump_stage='enabled'
            with (child_reader(self,'commit') if rt is not None else read_transaction(self.host_path,fixture=pin,reference=after,
                                  require_reference=True)) as reader:
                if reader._before!=after:raise deny()
            pin.check(self.host_path)
            if handoff and pin.metadata_stop_observed():raise deny()
            if pin.metadata_policy==PROJECT_MISSION_PUMP_DEMAND_V1 and self._component in ('handoff_claim','handoff_publish'):
                from project_mission_handoff import _pump_writer_check
                _pump_writer_check(self,pin,mh.Claim(*state[1][0]),stage="committed",after=after)
            if pin.metadata_policy==PROJECT_MISSION_PUMP_DEMAND_V1 and self._component=='enable':_pump_enable_current(pin)
            if research_claim and self._component=='enable':_research_enable_current(pin)
            if software and self._component=='enable':_software_enable_current(pin)
            if claim_only:_release_fence(self,self._selected_admission)
            if scoped:_phase_fence(self,self._selected_run)
            if rt is not None:writer_fence(self,'committed',after)
            if pump_claim and self._component=='enable':
                # Retain exact independently checked enable identity solely
                # as provenance for a later same-pin READY preflight. The
                # temporary active enable pointer is still cleared normally.
                if getattr(pin,'_pump_enable_proof',None) is not None:raise deny()
                pin._pump_enable_proof=pin._pump_enable
        except BaseException:
            pin.poison()
            # SQLite rollback only. A committed DB cannot be undone here.
            try:self._control(super().rollback)
            except Exception:pass
            raise deny() from None
        finally:
            self._checked=False
            self._before=None
            self._anchor_before=None
            self._enable_pair=None
            self._enable_expires=None
            self._handoff_before=None;self._handoff_sql=False;self._selected_admission=None
            self._continuation_before=None;self._continuation_transition=False;self._continuation_private=False;self._continuation_qualification=None

    def rollback(self):
        try:
            self._control(super().rollback)
            if getattr(self,'_ready_run_writer',None) is not None:
                from project_pump_ready_run import writer_rollback
                writer_rollback(self)
            if getattr(self,"_pump_metadata_ticket",None) is not None:
                from project_pump_input_ready import metadata_end
                metadata_end(self)
        finally:
            self._checked=False;self._before=None
            self._anchor_before=None;self._enable_pair=None;self._enable_expires=None
            self._handoff_before=None;self._handoff_sql=False;self._selected_admission=None
            self._continuation_before=None;self._continuation_transition=False;self._continuation_private=False;self._continuation_qualification=None

    def close(self):
        super().close()
        if getattr(self,'_ready_run_writer',None) is not None:
            from project_pump_ready_run import writer_closed
            writer_closed(self)
        if getattr(self,"_pump_metadata_ticket",None) is not None:
            from project_pump_input_ready import metadata_end
            metadata_end(self)

    def __exit__(self,typ,value,tb):
        if typ is None:
            try:self.commit()
            except BaseException:
                self.rollback()
                raise
        else:self.rollback()
        return False

def _handoff_writer(db,component):
    pin=getattr(db,'_fixture',None)
    if (type(db) is not HostConnection or type(pin) is not FixturePin
            or pin.metadata_policy not in _HANDOFF_POLICIES or pin.mode!=2
            or db._component!=component or not db._checked or not db.in_transaction
            or db._handoff_sql or db.execute('PRAGMA foreign_keys').fetchone()!=(1,)):
        raise deny()
    pin.check(db.host_path)
    if pin.metadata_stop_observed():raise deny()
    return pin

def handoff_claim(db,claim):
    """Fixed SQL only; durable effect requires subsequent HostConnection.commit."""
    import project_mission_handoff_schema as mh
    pin=_handoff_writer(db,'handoff_claim')
    if pin.metadata_policy==PROJECT_MISSION_PUMP_DEMAND_V1:
        from project_mission_handoff import _pump_writer_check
        _pump_writer_check(db,pin,claim)
    if any(mh.state(db,pin)[1:]):raise deny()
    mh.selected(db,claim,pin,current=True)
    if pin.metadata_stop_observed():raise deny()
    db._handoff_sql=True
    try:
        db.execute("INSERT INTO project_agent_claims VALUES (?,?,?,?,?,?,?,?,?,?,?)",claim.row())
    finally:db._handoff_sql=False

def handoff_publish(db,claim,checkpoint,event_created,association):
    """Fixed atomic trio; synthetic file fields only, no READY receipt."""
    import project_mission_handoff_schema as mh
    pin=_handoff_writer(db,'handoff_publish')
    if pin.metadata_policy==PROJECT_MISSION_PUMP_DEMAND_V1:
        from project_mission_handoff import _pump_writer_check
        _pump_writer_check(db,pin,claim)
    state=mh.state(db,pin)
    if type(claim) is not mh.Claim or state[1]!=(claim.row(),) or any(state[2:]):raise deny()
    mh.selected(db,claim,pin,current=True)
    from autonomous_ready import created_payload, fixture_checkpoint
    # The canonical checkpoint is validated by mh.association below.
    event=(1,claim.mission_id,event_created,'created',
           created_payload(fixture_checkpoint(claim.mission_id,event_created,policy=pin.metadata_policy,parameters=__import__('project_mission_pump_schema').parse_goal(__import__('json').loads(checkpoint)['goal']) if pin.metadata_policy==PROJECT_MISSION_PUMP_DEMAND_V1 else None)))
    mh.association(claim,checkpoint,event,association,pin=pin)
    if pin.metadata_stop_observed():raise deny()
    db._handoff_sql=True
    try:
        db.execute("INSERT INTO agent_missions VALUES (?,?)",(claim.mission_id,checkpoint))
        cur=db.execute("INSERT INTO agent_events(mission,created,kind,payload) VALUES(?,?,?,?)",event[1:])
        if cur.lastrowid!=1:raise deny()
        db.execute("INSERT INTO project_agent_ready VALUES (?,?,?,?,?,?,?,?)",association.row())
    finally:db._handoff_sql=False


def selected_claim(db,admission):
    from project_mission_execution import _writer_admission, _finish_admission
    from project_mission_execution_schema import ExecutionClaim
    import project_mission_handoff_schema as mh
    pin=getattr(db,'_fixture',None)
    if type(pin) is not FixturePin or pin.metadata_policy not in _EXECUTION_POLICIES :raise deny()
    component={PROJECT_MISSION_LOCAL_TURN_V1:'local_claim',PROJECT_MISSION_GEMINI_TURN_V1:'gemini_claim',
               PROJECT_MISSION_DEMO_EXECUTION_V1:'selected_claim',PROJECT_MISSION_SOFTWARE_DELIVERY_V1:'software_claim',PROJECT_MISSION_RESEARCH_DELIVERY_V1:'research_claim',PROJECT_MISSION_PUMP_DEMAND_V1:'pump_claim'}[pin.metadata_policy]
    pin=_handoff_writer(db,component)
    claim,association,consent_id,consent_digest=_writer_admission(db,admission)
    db._selected_admission=admission
    import autonomous_engine as ae
    from security_control import SecurityControl
    m=ae.load(db,claim.mission_id)
    if m['status']!='ready' or pin.metadata_stop_observed():raise deny()
    db._handoff_sql=True
    try:
        # Fixed actual shared claim core, joined ledger, no DDL or ambient STOP.
        ae._claim_body(db,m,claim.mission_id,False,
                       _selected_control=SecurityControl.in_transaction(db,install=False),
                       _selected_pin=pin)
        ae.save(db,m)
        ex=ExecutionClaim(claim.mission_id,consent_id,mh.digest(mh.canonical(claim.row())),
                          association.checkpoint_sha256,consent_digest,m['deadline'])
        db.execute("INSERT INTO project_agent_execution_claim VALUES (?,?,?,?,?,?)",ex.row())
    finally:db._handoff_sql=False
    _finish_admission(db,admission)
    return ex


def connect(path,*,timeout=20,isolation_level='DEFERRED',must_exist=False,_operator_existing=None,
            fixture=None,component=None,_run=None,_input_ready_ticket=None,_ready_run_ticket=None):
    if _operator_existing is not None and (type(_operator_existing) is not bool or _operator_existing!=must_exist):
        raise deny()
    path=Path(path).absolute()
    marker=anchor_path(path)
    _require_policy_owner(path,fixture)
    if fixture is not None and fixture.metadata_policy==PROJECT_MISSION_PUMP_DEMAND_V1:
        from project_pump_input_ready import connect_ticket
        if _ready_run_ticket is not None:
            if _input_ready_ticket is not None:raise deny()
            from project_pump_ready_run import writer_connect
            writer_connect(fixture,path,component,_ready_run_ticket)
        else:connect_ticket(fixture,path,component,_input_ready_ticket)
    elif _input_ready_ticket is not None or _ready_run_ticket is not None:raise deny()
    phase=component in ('demo_decision','demo_action','demo_dispatch','demo_failed','demo_close',*_LOCAL_PHASES,*_GEMINI_PHASES,*_SOFTWARE_PHASES,*_RESEARCH_PHASES,*_PUMP_PHASES)
    if phase:
        if fixture is None or fixture.metadata_policy!=(PROJECT_MISSION_PUMP_DEMAND_V1 if component in _PUMP_PHASES else PROJECT_MISSION_RESEARCH_DELIVERY_V1 if component in _RESEARCH_PHASES else PROJECT_MISSION_SOFTWARE_DELIVERY_V1 if component in _SOFTWARE_PHASES else PROJECT_MISSION_GEMINI_TURN_V1 if component in _GEMINI_PHASES else PROJECT_MISSION_LOCAL_TURN_V1 if component in _LOCAL_PHASES else PROJECT_MISSION_DEMO_EXECUTION_V1):raise deny()
        from project_mission_execution import _run_connect,PumpRun
        if component in _PUMP_PHASES and type(_run) is not PumpRun:raise deny()
        _run_connect(_run,path,component,fixture)
    elif _run is not None:raise deny()
    if fixture is not None and fixture.metadata_policy==PROJECT_MISSION_SOFTWARE_DELIVERY_V1:
        if (type(fixture) is not FixturePin or not must_exist or _operator_existing is not None
                or not (fixture.mode==1 and ((component=='software_bootstrap' and fixture._software_stage=='active')
                                     or (component=='enable' and fixture._software_stage=='ready' and getattr(fixture,'_software_enable',None) is not None))
                        or fixture.mode==2 and fixture._software_stage=='enabled'
                        and component in ('metadata','handoff_claim','handoff_publish','software_claim',*_SOFTWARE_PHASES))):raise deny()
        if component=='enable':_software_enable_current(fixture)
        fixture.check(path)
    elif fixture is not None and fixture.metadata_policy==PROJECT_MISSION_RESEARCH_DELIVERY_V1:
        if (type(fixture) is not FixturePin or not must_exist or _operator_existing is not None
                or not (fixture.mode==1 and ((component=='research_bootstrap' and fixture._research_stage=='active')
                                     or (component=='enable' and fixture._research_stage=='ready' and getattr(fixture,'_research_enable',None) is not None))
                        or fixture.mode==2 and fixture._research_stage=='enabled'
                        and component in ('metadata','handoff_claim','handoff_publish','research_claim',*_RESEARCH_PHASES))):raise deny()
        if component=='enable':_research_enable_current(fixture)
        fixture.check(path)
    elif fixture is not None and fixture.metadata_policy==PROJECT_MISSION_PUMP_DEMAND_V1:
        if (type(fixture) is not FixturePin or not must_exist or _operator_existing is not None
                or not (fixture.mode==1 and ((component=='pump_bootstrap' and fixture._pump_stage=='active')
                                     or (component=='enable' and fixture._pump_stage=='ready' and getattr(fixture,'_pump_enable',None) is not None))
                        or fixture.mode==2 and fixture._pump_stage=='enabled'
                        and component in ('metadata','handoff_claim','handoff_publish','pump_claim',*_PUMP_PHASES))):raise deny()
        if component=='enable':_pump_enable_current(fixture)
        if component=='pump_claim':
            from project_mission_execution import _PUMP_PENDING,_pump_approval,_Admission
            pending=_PUMP_PENDING.get(fixture)
            if pending is None or type(pending[1].binding.owner._active) is not _Admission or _pump_approval(*pending,**({'_ready_run':_ready_run_ticket.ctx} if _ready_run_ticket is not None else {}))._lease.integrity is not fixture:raise deny()
        fixture.check(path)
    elif fixture is not None:
        if (type(fixture) is not FixturePin or not must_exist or _operator_existing is not None
                or (fixture.mode==1 and component!='enable')
                or (fixture.mode==2 and component not in (('metadata','handoff_claim','handoff_publish','selected_claim','demo_decision','demo_action','demo_dispatch','demo_failed','demo_close')
                     if fixture.metadata_policy==PROJECT_MISSION_DEMO_EXECUTION_V1 else
                     ('metadata','handoff_claim','handoff_publish','local_claim',*_LOCAL_PHASES) if fixture.metadata_policy==PROJECT_MISSION_LOCAL_TURN_V1 else
                     ('metadata','handoff_claim','handoff_publish','gemini_claim',*_GEMINI_PHASES) if fixture.metadata_policy==PROJECT_MISSION_GEMINI_TURN_V1 else
                     ('metadata','handoff_claim','handoff_publish') if fixture.metadata_policy==PROJECT_MISSION_HANDOFF_V1 else ('ledger','metadata')))):raise deny()
        fixture.check(path)
        if fixture.metadata_policy in _HANDOFF_POLICIES and fixture.metadata_stop_observed():raise deny()
    elif component is not None:raise deny()
    if path.is_symlink() or marker.is_symlink() or ((must_exist or marker.exists()) and not path.is_file()):
        raise deny()
    db=sqlite3.connect(path.as_uri()+('?mode=rw' if must_exist or marker.exists() else '?mode=rwc'),
                       uri=True,timeout=timeout,isolation_level=isolation_level,factory=HostConnection,
                       **({'cached_statements':0} if fixture is not None else {}))
    db.host_path=path
    try:
        if fixture is not None:db._install_fixture(fixture,component)
        if _input_ready_ticket is not None:
            from project_pump_input_ready import bind_db
            bind_db(_input_ready_ticket,db)
        if _ready_run_ticket is not None:
            from project_pump_ready_run import bind_writer
            bind_writer(_ready_run_ticket,db)
        if phase:db._selected_run=_run
        # Validate before any DDL, using the same serialized snapshot.
        if _operator_existing is None:db.execute('BEGIN IMMEDIATE')
        else:db.begin_operator_admission(existing=_operator_existing)
        if (fixture is not None and fixture.metadata_policy in _EXECUTION_POLICIES
                and fixture.mode==2 and db._handoff_before[2][6] and not phase):
            db.rollback();raise deny()
        db.rollback()
        return db
    except BaseException:
        db.close()
        raise

@contextmanager
def operator_admission(path):
    """Existing operator admission only: short SQLite writer acquisition.

    Preserve anchor preflight and first transaction, but do not perform any
    schema write between them. For a first-use store, creation itself may
    have effects; do not describe a contention exception as no-effect.
    No timeout change to the generic connection or post-admission cleanup.
    """
    path=Path(path).absolute()
    existing=path.is_file()
    db=connect(path,timeout=_OPERATOR_BUSY_MS/1000,must_exist=existing,
               _operator_existing=existing)
    try:
        db.execute('PRAGMA foreign_keys=ON')
        with db:
            db.begin_operator_admission(existing=existing)
            # Same legitimate first-use table, now inside the acquired and
            # validated transaction, never before the actual reservation.
            db.execute('CREATE TABLE IF NOT EXISTS missions (id TEXT PRIMARY KEY, payload TEXT NOT NULL)')
            yield db
    finally:
        db.close()

@contextmanager
def read_transaction(path,*,timeout=0.1,fixture=None,reference=None,require_reference=False,_pump_ready_reader=None):
    """Existing host store only; coherent, anchored DELETE-journal read.

    No writer reservation, creation, DDL or anchor publication. The actual
    shared reader can still delay a rollback-journal writer's COMMIT. A lock
    timeout is not a wall-clock bound on SQL, hashing or filesystem I/O.
    """
    path=Path(path).absolute()
    marker=anchor_path(path)
    _require_policy_owner(path,fixture)
    if type(require_reference) is not bool:raise deny()
    if fixture is not None:
        if type(fixture) is not FixturePin:raise deny()
        if fixture.metadata_policy==PROJECT_MISSION_SOFTWARE_DELIVERY_V1:
            if not (fixture.mode==1 and fixture._software_stage=='readback' and reference is None and not require_reference
                    or fixture.mode==2 and fixture._software_stage=='enabled'):raise deny()
        elif fixture.metadata_policy==PROJECT_MISSION_RESEARCH_DELIVERY_V1:
            if not (fixture.mode==1 and fixture._research_stage=='readback' and reference is None and not require_reference
                    or fixture.mode==2 and fixture._research_stage=='enabled'):raise deny()
        elif fixture.metadata_policy==PROJECT_MISSION_PUMP_DEMAND_V1:
            if not (fixture.mode==1 and fixture._pump_stage=='readback' and reference is None and not require_reference
                    or fixture.mode==2 and fixture._pump_stage=='enabled'):raise deny()
        elif fixture.mode!=2:raise deny()
        if fixture.metadata_policy!=PROJECT_MISSION_PUMP_DEMAND_V1:fixture.check(path)
    if (require_reference and reference is None or
            reference is not None and (fixture is None or type(reference) is not SnapshotPair
                or not _hex(reference.ledger_sha256,64) or not _hex(reference.metadata_sha256,64))):
        raise deny()
    if path.is_symlink() or marker.is_symlink() or not path.is_file():
        raise deny()
    # All definite argument/stage/path refusals above are zero-entry.
    # Reserve atomically before any fixture validation callback or SQLite
    # access. Unknown validation/connection/exit retains quarantine.
    reservation=None
    db=None;positive=False
    try:
        if (_pump_ready_reader is not None or (type(fixture) is FixturePin and fixture.mode==2
                and fixture.metadata_policy==PROJECT_MISSION_PUMP_DEMAND_V1)):
            from project_pump_ready_run import host_read_enter,host_read_exit
            reservation=host_read_enter(fixture,path,_pump_ready_reader,reference,require_reference)
        if fixture is not None and fixture.metadata_policy==PROJECT_MISSION_PUMP_DEMAND_V1:fixture.check(path)
        # Keep the existing HostConnection anchor contract for receipt checks.
        # SQLite mode=ro enforces read-only even for an accidental DML call.
        db=sqlite3.connect(path.as_uri()+'?mode=ro',uri=True,timeout=timeout,
                           isolation_level=None,factory=HostConnection,
                           **({'cached_statements':0} if fixture is not None else {}))
        db.host_path=path
        if fixture is not None:db._install_fixture(fixture,'read')
        db.execute('PRAGMA query_only=ON')
        if db.execute('PRAGMA query_only').fetchone()!=(1,):
            raise deny()
        db._control(db.execute,'BEGIN')
        # DELETE rollback-journal semantics keep the DB checkpoint and ledger
        # snapshot stable until the read exits. Do not silently use WAL or
        # change the journal policy; its concurrency contract is not qualified.
        if db.execute('PRAGMA journal_mode').fetchone()!=('delete',):
            raise deny()
        before=validate(db,path)
        if reference is not None and before!=reference:raise deny()
        db._before=before
        db._checked=True
        if _pump_ready_reader is not None:
            from project_pump_ready_run import checked_reader
            checked_reader(_pump_ready_reader,db)
        yield db
        # A writer may have published its precommit anchor while this reader
        # still holds the old DB snapshot. Refuse that ambiguous result rather
        # than accepting an old anchor or waiting for the writer.
        if not db.in_transaction or validate(db,path)!=before:
            raise deny()
        positive=True
    except sqlite3.Error:
        raise deny() from None
    finally:
        if db is not None:
            try:db.rollback()
            finally:db.close()
        if reservation is not None:
            host_read_exit(reservation,positive)
