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
    h=hashlib.sha256()
    for table in tables:
        schema=db.execute("SELECT sql FROM sqlite_master WHERE name=?",(table,)).fetchone()
        h.update(json.dumps(tuple(schema),ensure_ascii=True).encode()+b'\n')
        query=('SELECT rowid,* FROM '+table+' ORDER BY rowid' if activation else 'SELECT * FROM '+table+' ORDER BY 1')
        for row in db.execute(query):
            h.update(json.dumps(tuple(row),ensure_ascii=True,allow_nan=False,separators=(',',':')).encode()+b'\n')
    return h.hexdigest()

def validate(db,path):
    marker=anchor_path(path)
    try:
        if marker.is_symlink():raise deny()
        current=snapshot(db)
        if marker.exists():
            if marker.stat().st_size>1024:raise deny()
            record=json.loads(marker.read_text(encoding='ascii'))
            if (not isinstance(record,dict) or record.get('schema')!=1
                    or current is None or record!={'schema':1,'sha256':current}):
                raise deny()
        elif current is not None:
            # Existing unanchored draft ledgers cannot be silently adopted.
            raise deny()
        return current
    except (OSError,ValueError,TypeError,sqlite3.Error) as exc:
        raise deny() from None

def write_anchor(path,digest):
    marker=anchor_path(path)
    temp=None
    try:
        with tempfile.NamedTemporaryFile(mode='w',encoding='ascii',dir=marker.parent,delete=False) as out:
            temp=Path(out.name)
            json.dump({'schema':1,'sha256':digest},out,sort_keys=True)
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

    def _begin_immediate(self,sql,parameters,*,operator_existing=None):
        # Only the actual SQLite writer reservation in the explicitly scoped
        # operator path gets the short busy wait and typed contention refusal.
        if operator_existing is not None:
            super().execute(f'PRAGMA busy_timeout={_OPERATOR_BUSY_MS}')
        try:
            cursor=super().execute(sql,parameters)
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
            self._before=validate(self,self.host_path)
            self._checked=True
        except BaseException:
            super().rollback()
            raise
        return cursor

    def begin_operator_admission(self,*,existing):
        if type(existing) is not bool or self.in_transaction or self._checked or self._before is not None:
            raise deny()
        return self._begin_immediate('BEGIN IMMEDIATE',(),operator_existing=existing)

    def execute(self,sql,parameters=()):
        if sql.strip().upper()=='BEGIN IMMEDIATE':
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
        if self._checked:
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

    def rollback(self):
        try:super().rollback()
        finally:self._checked=False;self._before=None

    def __exit__(self,typ,value,tb):
        if typ is None:
            try:self.commit()
            except BaseException:
                self.rollback()
                raise
        else:self.rollback()
        return False

def connect(path,*,timeout=20,isolation_level='DEFERRED',must_exist=False,_operator_existing=None):
    if _operator_existing is not None and (type(_operator_existing) is not bool or _operator_existing!=must_exist):
        raise deny()
    path=Path(path).absolute()
    marker=anchor_path(path)
    if path.is_symlink() or marker.is_symlink() or ((must_exist or marker.exists()) and not path.is_file()):
        raise deny()
    db=sqlite3.connect(path.as_uri()+('?mode=rw' if must_exist or marker.exists() else '?mode=rwc'),
                       uri=True,timeout=timeout,isolation_level=isolation_level,factory=HostConnection)
    db.host_path=path
    try:
        # Validate before any DDL, using the same serialized snapshot.
        if _operator_existing is None:db.execute('BEGIN IMMEDIATE')
        else:db.begin_operator_admission(existing=_operator_existing)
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
def read_transaction(path,*,timeout=0.1):
    """Existing host store only; coherent, anchored DELETE-journal read.

    No writer reservation, creation, DDL or anchor publication. The actual
    shared reader can still delay a rollback-journal writer's COMMIT. A lock
    timeout is not a wall-clock bound on SQL, hashing or filesystem I/O.
    """
    path=Path(path).absolute()
    marker=anchor_path(path)
    if path.is_symlink() or marker.is_symlink() or not path.is_file():
        raise deny()
    db=None
    try:
        # Keep the existing HostConnection anchor contract for receipt checks.
        # SQLite mode=ro enforces read-only even for an accidental DML call.
        db=sqlite3.connect(path.as_uri()+'?mode=ro',uri=True,timeout=timeout,
                           isolation_level=None,factory=HostConnection)
        db.host_path=path
        db.execute('PRAGMA query_only=ON')
        if db.execute('PRAGMA query_only').fetchone()!=(1,):
            raise deny()
        db.execute('BEGIN')
        # DELETE rollback-journal semantics keep the DB checkpoint and ledger
        # snapshot stable until the read exits. Do not silently use WAL or
        # change the journal policy; its concurrency contract is not qualified.
        if db.execute('PRAGMA journal_mode').fetchone()!=('delete',):
            raise deny()
        before=validate(db,path)
        db._before=before
        db._checked=True
        yield db
        # A writer may have published its precommit anchor while this reader
        # still holds the old DB snapshot. Refuse that ambiguous result rather
        # than accepting an old anchor or waiting for the writer.
        if not db.in_transaction or validate(db,path)!=before:
            raise deny()
    except sqlite3.Error:
        raise deny() from None
    finally:
        if db is not None:
            try:db.rollback()
            finally:db.close()
