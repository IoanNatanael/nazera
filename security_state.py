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
