"""NZ377: actual synthetic SQLite coexistence/ownership test campaign.

Only disposable local studio.sqlite; frozen project_scope and profile_guard
are the actual modules. No engine/app/storage_paths/security_state imports.
This fixture owner is not a native Windows or production authority port.
"""
from contextlib import closing
from dataclasses import replace
import fcntl
import hashlib
import os
from pathlib import Path
import sqlite3
import stat
import tempfile
import threading
import unittest
import uuid

import profile_guard
from project_scope import Store, RootProof, ScopeError, ConversationSummary
from project_scope_adapter import FixtureAdapter, FixtureBinding, FixtureOwner

# Oracle source: exact SQL call arguments from engine.conn/autonomous_engine.db
# and experience_journal.initialize. Independent of adapter catalog constants.
LEGACY_DDL=(
    "CREATE TABLE IF NOT EXISTS missions (id TEXT PRIMARY KEY, payload TEXT NOT NULL)",
    "CREATE TABLE IF NOT EXISTS agent_missions (id TEXT PRIMARY KEY, payload TEXT NOT NULL)",
    "CREATE TABLE IF NOT EXISTS agent_events (seq INTEGER PRIMARY KEY AUTOINCREMENT, mission TEXT NOT NULL REFERENCES agent_missions(id), created REAL NOT NULL, kind TEXT NOT NULL, payload TEXT NOT NULL)",
    "CREATE INDEX IF NOT EXISTS agent_events_mission ON agent_events(mission,seq)",
    "CREATE TABLE IF NOT EXISTS agent_journal_meta (singleton INTEGER PRIMARY KEY CHECK(singleton=1), source_id TEXT NOT NULL, schema_version TEXT NOT NULL)",
)
LEGACY_NAMES=("missions","agent_missions","agent_events","agent_journal_meta","sqlite_sequence")
EXCLUDE=RootProof("synthetic:protected","protected","v:p",("volume",),("v:root",),"VERIFIED")
A=RootProof("synthetic:a","a","v:a",("volume",),("v:root",),"VERIFIED")
B=RootProof("synthetic:b","b","v:b",("volume",),("v:root",),"VERIFIED")


class Roots:
    def __init__(self):
        self.by_key={p.canonical_key:p for p in (A,B,EXCLUDE)}
        self.on_recheck=lambda:None
        self.calls=0

    def verify(self,selection):
        return self.by_key.get(selection,"DENIED")

    def recheck(self,anchor):
        assert anchor.status=="ANCHOR_ONLY" and not anchor.ancestor_keys and not anchor.ancestor_identities
        self.calls+=1
        self.on_recheck()
        return self.by_key.get(anchor.canonical_key,"MISSING")


def ident(st):
    return st.st_dev,st.st_ino,st.st_uid


def file_identity(path,directory=False):
    st=path.lstat()
    assert (stat.S_ISDIR(st.st_mode) if directory else stat.S_ISREG(st.st_mode))
    assert st.st_uid==os.geteuid() and not st.st_mode&0o077
    if not directory:assert st.st_nlink==1
    assert path.resolve(strict=True)==path
    return ident(st)


class OwnedFixture(FixtureOwner):
    """Independent explicit test setup; actual cooperating profile_guard locks.

    Register only connections opened by this fixture. Actual handle checks
    plus a separate nonblocking flock probe, not mock favorable booleans.
    Lock lifecycle belongs to test setup; profile_guard has no release API,
    so test cleanup closes ONLY its own staged handles, never product locks.
    """
    def __init__(self,root,same=False,reopen=False):
        self.root=root
        self.profile=root/"profile"
        if not reopen:self.profile.mkdir(mode=0o700)
        self.workspace=self.profile if same else self.profile/"workspace"
        if not same and not reopen:self.workspace.mkdir(mode=0o700)
        self.db=self.workspace/"studio.sqlite"
        self.generation=uuid.uuid4().hex
        self.pid=os.getpid()
        self.conns={}
        self.calls=0
        self.mutex=threading.RLock()
        self.paths=tuple(dict.fromkeys((self.profile,self.workspace)))
        self.handles={}
        try:
            for path in self.paths:
                profile_guard.acquire(path)
                self.handles[path]=profile_guard._HANDLES[os.path.normcase(str(path))]
        except BaseException:
            self.release()
            raise
        self.profile_id=file_identity(self.profile,True)
        self.workspace_id=file_identity(self.workspace,True)
        if reopen:self.db_id=file_identity(self.db)

    def seed(self):
        # The independent fixture expects a private database. SQLite creates
        # new files using the ambient umask, so provision the fixture-owned
        # path exclusively at mode 0600 before opening the existing file.
        fd=os.open(self.db,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
        os.close(fd)
        c=sqlite3.connect(self.db.as_uri()+"?mode=rw",uri=True,timeout=2)
        try:
            c.execute("PRAGMA foreign_keys=ON")
            for sql in LEGACY_DDL:c.execute(sql)
            c.execute("INSERT INTO missions VALUES (?,?)",("1"*12,'{"fixture":"café", "status":"waiting"}'))
            c.execute("INSERT INTO agent_missions VALUES (?,?)",("2"*32,'{"schema":1,"fixture":"agent"}'))
            c.execute("INSERT INTO agent_events(mission,created,kind,payload) VALUES (?,?,?,?)",
                      ("2"*32,123.5,"fixture_event",'{"fixture":"î","n":7}'))
            c.execute("INSERT INTO agent_journal_meta VALUES (1,?,?)",("3"*32,"1.0"))
            c.commit()
            self.db_id=file_identity(self.db)
            self.conns[id(c)]=c
            return c
        except BaseException:
            c.close();raise

    def connect(self,timeout=2,**opts):
        c=sqlite3.connect(self.db.as_uri()+"?mode=rw",uri=True,timeout=timeout,**opts)
        with self.mutex:self.conns[id(c)]=c
        return c

    def close(self,c):
        with self.mutex:
            self.conns.pop(id(c),None)
            c.close()

    def _lock_id(self,path):
        key=os.path.normcase(str(path))
        fd=self.handles[path]
        with profile_guard._LOCK:
            if (os.getpid()!=profile_guard._PID or os.getpid()!=self.pid
                    or profile_guard._HANDLES.get(key)!=fd):
                raise RuntimeError("owner lost")
            lock=path/".nazera-process.lock"
            current=file_identity(lock)
            if ident(os.fstat(fd))!=current:raise RuntimeError("lock rebound")
            probe=os.open(lock,os.O_RDWR|os.O_NOFOLLOW)
            try:
                try:fcntl.flock(probe,fcntl.LOCK_EX|fcntl.LOCK_NB)
                except BlockingIOError:pass
                else:
                    fcntl.flock(probe,fcntl.LOCK_UN)
                    raise RuntimeError("lock not held")
            finally:os.close(probe)
            return current

    def observe(self,connection):
        with self.mutex:
            self.calls+=1
            if type(connection) is not sqlite3.Connection or self.conns.get(id(connection)) is not connection:
                raise RuntimeError("not a registered connection")
            if (file_identity(self.profile,True)!=self.profile_id or
                file_identity(self.workspace,True)!=self.workspace_id or
                file_identity(self.db)!=self.db_id):
                raise RuntimeError("fixture identity drift")
            marker=self.workspace/".nazera-security-state.json"
            if os.path.lexists(marker):raise RuntimeError("anchored store not admitted")
            for suffix in ("-wal","-shm"):
                if os.path.lexists(str(self.db)+suffix):raise RuntimeError("unqualified journal")
            # A positive observation on the current thread's own connection
            # suffices for the existing any-active-transaction journal check.
            # Never wait on a competing connection's SQLite mutex while the
            # current transaction needs to commit to release its writer lock.
            if (os.path.lexists(str(self.db)+"-journal") and
                    not connection.in_transaction and
                    not any(c.in_transaction for c in self.conns.values()
                            if c is not connection)):
                raise RuntimeError("unresolved journal")
            if connection.execute("PRAGMA database_list").fetchone()[2]!=str(self.db):
                raise RuntimeError("connection rebound")
            p_lock=self._lock_id(self.profile)
            w_lock=p_lock if self.workspace==self.profile else self._lock_id(self.workspace)
            return FixtureBinding(self.generation,self.pid,id(connection),str(self.profile),
                str(self.workspace),str(self.db),self.profile_id,self.workspace_id,self.db_id,
                p_lock,w_lock)

    def release(self):
        with profile_guard._LOCK:
            for path,fd in tuple(self.handles.items()):
                key=os.path.normcase(str(path))
                if profile_guard._HANDLES.get(key)==fd:
                    profile_guard._HANDLES.pop(key)
                    os.close(fd)
            self.handles.clear()


def legacy_snapshot(c):
    # Independent records and exact stored UTF-8 bytes, not just row counts.
    data=tuple((name,tuple(c.execute("SELECT rowid,* FROM "+name+" ORDER BY rowid").fetchall()))
                 for name in LEGACY_NAMES)
    raw=tuple(tuple(c.execute(sql).fetchall()) for sql in (
        "SELECT id,CAST(payload AS BLOB) FROM missions ORDER BY id",
        "SELECT id,CAST(payload AS BLOB) FROM agent_missions ORDER BY id",
        "SELECT seq,CAST(kind AS BLOB),CAST(payload AS BLOB) FROM agent_events ORDER BY seq",
        "SELECT singleton,CAST(source_id AS BLOB),CAST(schema_version AS BLOB) FROM agent_journal_meta",
    ))
    schema=tuple(c.execute("SELECT type,name,tbl_name,rootpage,sql FROM sqlite_schema WHERE tbl_name IN (?,?,?,?,?) ORDER BY name",LEGACY_NAMES).fetchall())
    return data,raw,schema


def legacy_root_pages(c,path):
    # In this small fixture each legacy tree fits its root page. Compare bytes
    # directly, excluding SQLite header/schema page 1. No physical durability
    # claim, and the whole DB necessarily changes after adding metadata.
    pages=tuple(c.execute("SELECT name,rootpage FROM sqlite_schema WHERE tbl_name IN (?,?,?,?,?) AND rootpage>1 ORDER BY name",LEGACY_NAMES).fetchall())
    size=c.execute("PRAGMA page_size").fetchone()[0]
    content=path.read_bytes()
    return tuple((name,number,hashlib.sha256(content[(number-1)*size:number*size]).hexdigest()) for name,number in pages)


class Tests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(prefix="nz377-")
        self.addCleanup(self.tmp.cleanup)
        self.owner=OwnedFixture(Path(self.tmp.name).resolve())
        self.addCleanup(self.owner.release)
        self.c=self.owner.seed()
        self.addCleanup(self.owner.close,self.c)
        self.roots=Roots()
        self.expected=self.owner.observe(self.c)
        self.s=FixtureAdapter(self.c,self.owner,self.expected,self.roots,(EXCLUDE,))

    def deny(self,code,func,*args):
        with self.assertRaises(ScopeError) as ctx:func(*args)
        self.assertEqual((ctx.exception.code,str(ctx.exception)),(code,code))
        self.assertIsNone(ctx.exception.__cause__)

    def reopen(self,timeout=2,**opts):
        c=self.owner.connect(timeout=timeout,**opts)
        self.addCleanup(self.owner.close,c)
        s=FixtureAdapter(c,self.owner,self.owner.observe(c),self.roots,(EXCLUDE,))
        return c,s

    def seed_scope(self):
        self.s.initialize()
        p=self.s.create_project("P","a")
        q=self.s.create_project("Q","b")
        c=self.s.create_conversation(p.id,"Chat")
        d=self.s.create_conversation(q.id,"Chat")
        return p,q,c,d

    def test_existing_schema_coexists_populated_exact_row_bytes_and_root_pages(self):
        before=legacy_snapshot(self.c)
        pages=legacy_root_pages(self.c,self.owner.db)
        self.assertGreater(len(pages),4)
        a,b,c,d=self.seed_scope()
        v=self.s.save_draft(a.id,c.id,0,"pending")
        v,m=self.s.append_message(a.id,c.id,v.revision,"note")
        self.s.save_draft(b.id,d.id,0,"other")
        self.assertEqual(self.s.read_conversation(a.id,c.id),(v,(m,)))
        self.assertEqual(legacy_snapshot(self.c),before)
        self.assertEqual(legacy_root_pages(self.c,self.owner.db),pages)
        self.assertEqual(self.c.execute("SELECT version FROM project_scope_version").fetchall(),[(1,)])
        self.assertEqual(self.c.execute("PRAGMA foreign_keys").fetchone(),(1,))
        self.assertEqual(self.c.execute("PRAGMA foreign_key_check").fetchall(),[])

    def test_restart_reopen_same_database_exact_history_and_idempotent_init(self):
        a,b,c,d=self.seed_scope()
        v,m=self.s.append_message(a.id,c.id,0,"note")
        v=self.s.save_draft(a.id,c.id,v.revision,"pending")
        w=self.s.save_draft(b.id,d.id,0,"other")
        before=legacy_snapshot(self.c)
        # Reopen through another exact fixture-owned connection; never copy DB.
        self.owner.close(self.c)
        conn,r=self.reopen()
        r.initialize()
        self.assertEqual(r.read_conversation(a.id,c.id),(v,(m,)))
        self.assertEqual(r.read_conversation(b.id,d.id),(w,()))
        self.assertEqual(legacy_snapshot(conn),before)

    def test_explicit_new_fixture_owner_reacquires_same_db_no_reset(self):
        a,b,c,d=self.seed_scope()
        v,m=self.s.append_message(a.id,c.id,0,"note")
        v=self.s.save_draft(a.id,c.id,1,"unsent")
        legacy=legacy_snapshot(self.c)
        old_generation=self.owner.generation
        old_db=self.owner.db_id
        self.owner.close(self.c);self.owner.release()
        new=OwnedFixture(self.owner.root,reopen=True)
        conn=new.connect()
        try:
            self.assertNotEqual(new.generation,old_generation)
            self.assertEqual(new.db_id,old_db)
            expected=new.observe(conn)
            r=FixtureAdapter(conn,new,expected,self.roots,(EXCLUDE,))
            r.initialize()
            self.assertEqual(r.read_conversation(a.id,c.id),(v,(m,)))
            self.assertEqual(legacy_snapshot(conn),legacy)
            stale=FixtureAdapter(conn,new,replace(expected,generation=old_generation),self.roots,(EXCLUDE,))
            self.deny("HOLD_CHANGED",stale.list_projects)
        finally:new.close(conn);new.release()

    def test_existing_cooperative_writer_then_metadata_no_legacy_projection(self):
        a,b,c,d=self.seed_scope()
        initial=self.s.read_conversation(a.id,c.id)
        # Separate actual connection simulates existing mission journal write
        # while relying on the exact same fixture ownership and database.
        conn,r=self.reopen()
        conn.execute("PRAGMA foreign_keys=ON")
        conn.execute("INSERT INTO agent_events(mission,created,kind,payload) VALUES (?,?,?,?)",
                     ("2"*32,124.5,"fixture_event",'{"fixture":"second"}'))
        conn.commit()
        self.assertEqual(self.s.read_conversation(a.id,c.id),initial)
        legacy=legacy_snapshot(self.c)
        reads=[]
        def auth(code,name,col,db,tr):
            if code in (sqlite3.SQLITE_READ,sqlite3.SQLITE_INSERT,sqlite3.SQLITE_UPDATE,sqlite3.SQLITE_DELETE):
                reads.append((code,name,col))
            return sqlite3.SQLITE_OK
        self.c.set_authorizer(auth)
        try:
            v=self.s.save_draft(a.id,c.id,0,"draft")
            v,m=self.s.append_message(a.id,c.id,1,"note")
            self.assertEqual(self.s.read_conversation(a.id,c.id),(v,(m,)))
            self.assertFalse(any(name in LEGACY_NAMES for _,name,_ in reads))
        finally:self.c.set_authorizer(None)
        self.assertEqual(legacy_snapshot(self.c),legacy)
        self.assertEqual(self.c.execute("SELECT seq FROM sqlite_sequence WHERE name='agent_events'").fetchone(),(2,))

    def test_inherited_public_methods_and_base_store_not_relaxed(self):
        methods={k for k in dir(Store) if not k.startswith("_")}
        self.assertEqual({k for k in dir(FixtureAdapter) if not k.startswith("_")},methods)
        for k in methods:self.assertIs(getattr(FixtureAdapter,k),getattr(Store,k))
        self.deny("HOLD_UNSUPPORTED",Store(self.c,self.roots,(EXCLUDE,)).initialize)
        self.s.initialize()
        self.deny("HOLD_UNSUPPORTED",Store(self.c,self.roots,(EXCLUDE,)).initialize)

    def test_no_implicit_install_before_explicit_initializer(self):
        before=self.owner.db.read_bytes()
        self.deny("HOLD_UNSUPPORTED",self.s.list_projects)
        self.deny("HOLD_UNSUPPORTED",self.s.create_project,"P","a")
        self.assertEqual(self.owner.db.read_bytes(),before)
        self.assertIsNone(self.c.execute("SELECT name FROM sqlite_schema WHERE name='projects'").fetchone())

    def test_partial_schema_and_unknown_trigger_refused_no_repair(self):
        self.c.execute("CREATE TABLE projects(id TEXT)")
        before=self.owner.db.read_bytes()
        self.deny("HOLD_UNSUPPORTED",self.s.initialize)
        self.assertEqual(self.owner.db.read_bytes(),before)
        self.c.execute("DROP TABLE projects")
        self.s.initialize()
        self.c.execute("CREATE TRIGGER extra AFTER INSERT ON projects BEGIN SELECT 1; END")
        before=self.owner.db.read_bytes()
        self.deny("HOLD_UNSUPPORTED",self.s.initialize)
        self.deny("HOLD_UNSUPPORTED",self.s.create_project,"P","a")
        self.assertEqual(self.owner.db.read_bytes(),before)

    def test_existing_legacy_constraint_drift_refused(self):
        self.c.execute("ALTER TABLE missions ADD COLUMN drift TEXT")
        before=self.owner.db.read_bytes()
        self.deny("HOLD_UNSUPPORTED",self.s.initialize)
        self.assertEqual(self.owner.db.read_bytes(),before)

    def test_unknown_execution_ledger_and_marker_refuse_before_metadata(self):
        self.c.execute("CREATE TABLE control (singleton INTEGER PRIMARY KEY CHECK(singleton=1), policy TEXT NOT NULL, stopped INTEGER NOT NULL CHECK(stopped IN (0,1)))")
        before=self.owner.db.read_bytes()
        self.deny("HOLD_UNSUPPORTED",self.s.initialize)
        self.assertEqual(self.owner.db.read_bytes(),before)
        self.c.execute("DROP TABLE control")
        marker=self.owner.workspace/".nazera-security-state.json"
        marker.write_bytes(b'{"schema":1,"sha256":"synthetic"}')
        before=self.owner.db.read_bytes()
        self.deny("HOLD_DENIED",self.s.initialize)
        self.assertEqual(self.owner.db.read_bytes(),before)
        self.assertEqual(marker.read_bytes(),b'{"schema":1,"sha256":"synthetic"}')

    def test_hostconnection_subclass_refused_before_any_owner_or_schema(self):
        class HostLike(sqlite3.Connection):pass
        c=self.owner.connect(factory=HostLike)
        try:
            calls=self.owner.calls
            self.deny("HOLD_UNSUPPORTED",FixtureAdapter(c,self.owner,self.expected,self.roots,(EXCLUDE,)).initialize)
            self.assertEqual(self.owner.calls,calls)
        finally:self.owner.close(c)

    def test_default_missing_owner_or_unregistered_connection_denied(self):
        before=self.owner.db.read_bytes()
        self.deny("HOLD_DENIED",FixtureAdapter(self.c,None,self.expected,self.roots,(EXCLUDE,)).initialize)
        self.deny("HOLD_DENIED",FixtureAdapter(self.c,self.owner,None,self.roots,(EXCLUDE,)).initialize)
        self.deny("HOLD_DENIED",FixtureAdapter(self.c,True,self.expected,self.roots,(EXCLUDE,)).initialize)
        with closing(sqlite3.connect(self.owner.db.as_uri()+"?mode=rw",uri=True)) as unregistered:
            e=replace(self.expected,connection_id=id(unregistered))
            self.deny("HOLD_DENIED",FixtureAdapter(unregistered,self.owner,e,self.roots,(EXCLUDE,)).initialize)
        self.assertEqual(self.owner.db.read_bytes(),before)

    def test_wrong_profile_generation_database_and_connection_pins(self):
        before=self.owner.db.read_bytes()
        for delta,code in (
            ({"owner_pid":os.getpid()+1},"HOLD_DENIED"),
            ({"connection_id":id(self.c)+1},"HOLD_DENIED"),
            ({"generation":"e"*32},"HOLD_CHANGED"),
            ({"profile_identity":(1,2,3)},"HOLD_CHANGED"),
            ({"database_identity":(1,3,4)},"HOLD_CHANGED"),
            ({"workspace_lock_identity":(1,7,9)},"HOLD_CHANGED")):
            with self.subTest(delta=delta):
                r=FixtureAdapter(self.c,self.owner,replace(self.expected,**delta),self.roots,(EXCLUDE,))
                self.deny(code,r.initialize)
        self.assertEqual(self.owner.db.read_bytes(),before)

    def test_actual_lock_held_for_both_profile_and_workspace(self):
        for path in self.owner.paths:
            fd=os.open(path/".nazera-process.lock",os.O_RDWR|os.O_NOFOLLOW)
            try:
                with self.assertRaises(BlockingIOError):fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
            finally:os.close(fd)
        self.s.initialize()
        self.assertEqual(self.s.list_projects(),())

    def test_actual_lost_lock_refused_even_when_handle_still_registered(self):
        self.s.initialize()
        before=self.owner.db.read_bytes()
        fd=self.owner.handles[self.owner.workspace]
        fcntl.flock(fd,fcntl.LOCK_UN)
        self.deny("HOLD_DENIED",self.s.create_project,"P","a")
        self.assertEqual(self.owner.db.read_bytes(),before)

    def test_same_profile_workspace_single_lock_exact_fixture(self):
        with tempfile.TemporaryDirectory(prefix="nz377-") as root:
            own=OwnedFixture(Path(root).resolve(),same=True)
            c=own.seed()
            try:
                self.assertEqual(len(own.handles),1)
                r=FixtureAdapter(c,own,own.observe(c),self.roots,(EXCLUDE,))
                before=legacy_snapshot(c)
                r.initialize()
                self.assertEqual(r.create_project("P","a").name,"P")
                self.assertEqual(legacy_snapshot(c),before)
            finally:own.close(c);own.release()

    def test_mid_transaction_lock_loss_rolls_back_metadata_and_legacy(self):
        a,b,c,d=self.seed_scope()
        self.s.save_draft(a.id,c.id,0,"unsent")
        before=self.owner.db.read_bytes()
        legacy=legacy_snapshot(self.c)
        self.roots.on_recheck=lambda:fcntl.flock(self.owner.handles[self.owner.workspace],fcntl.LOCK_UN)
        events=[]
        self.c.set_trace_callback(lambda sql:events.append(sql.split(" ",1)[0].upper()))
        try:self.deny("HOLD_DENIED",self.s.append_message,a.id,c.id,1,"note")
        finally:self.c.set_trace_callback(None)
        self.assertIn("INSERT",events);self.assertIn("UPDATE",events);self.assertIn("ROLLBACK",events)
        self.assertFalse(self.c.in_transaction)
        self.assertEqual(self.owner.db.read_bytes(),before)
        self.assertEqual(legacy_snapshot(self.c),legacy)
        self.assertEqual(self.c.execute("SELECT revision,draft FROM conversations WHERE id=?",(c.id,)).fetchone(),(1,"unsent"))
        self.assertEqual(self.c.execute("SELECT count(*) FROM conversation_messages").fetchone(),(0,))

    def test_initializer_failure_rolls_back_all_project_tables_existing_bytes(self):
        before=self.owner.db.read_bytes();legacy=legacy_snapshot(self.c)
        events=[]
        def auth(code,name,col,db,tr):
            if code==sqlite3.SQLITE_CREATE_TABLE:
                events.append(name)
                if name=="conversations":return sqlite3.SQLITE_DENY
            return sqlite3.SQLITE_OK
        self.c.set_authorizer(auth)
        try:self.deny("STORE_ERROR",self.s.initialize)
        finally:self.c.set_authorizer(None)
        self.assertEqual(events,["project_scope_version","projects","conversations"])
        self.assertEqual(self.owner.db.read_bytes(),before)
        self.assertEqual(legacy_snapshot(self.c),legacy)
        self.assertFalse(self.c.in_transaction)

    def test_metadata_append_update_failure_rollback_no_legacy_effect(self):
        a,b,c,d=self.seed_scope();self.s.save_draft(a.id,c.id,0,"pending")
        before=self.owner.db.read_bytes();legacy=legacy_snapshot(self.c)
        events=[]
        def auth(code,name,col,db,tr):
            if code==sqlite3.SQLITE_INSERT and name=="conversation_messages":events.append("insert")
            if code==sqlite3.SQLITE_UPDATE and name=="conversations":
                events.append("deny_update");return sqlite3.SQLITE_DENY
            return sqlite3.SQLITE_OK
        self.c.set_authorizer(auth)
        try:self.deny("STORE_ERROR",self.s.append_message,a.id,c.id,1,"note")
        finally:self.c.set_authorizer(None)
        self.assertEqual(events[:2],["insert","deny_update"])
        self.assertEqual(self.owner.db.read_bytes(),before)
        self.assertEqual(legacy_snapshot(self.c),legacy)
        self.assertEqual(self.s.read_conversation(a.id,c.id)[0].draft,"pending")

    def test_commit_denial_one_attempt_rollback_even_autocommit(self):
        a,b,c,d=self.seed_scope()
        before=self.owner.db.read_bytes()
        opts={"autocommit":True} if hasattr(sqlite3,"LEGACY_TRANSACTION_CONTROL") else {"isolation_level":None}
        conn,s=self.reopen(**opts);s.initialize()
        events=[]
        def auth(code,name,col,db,tr):
            if code==sqlite3.SQLITE_TRANSACTION and name=="COMMIT":
                events.append(name);return sqlite3.SQLITE_DENY
            return sqlite3.SQLITE_OK
        conn.set_authorizer(auth)
        try:self.deny("STORE_ERROR",s.save_draft,a.id,c.id,0,"note")
        finally:conn.set_authorizer(None)
        self.assertEqual(events,["COMMIT"])
        self.assertFalse(conn.in_transaction)
        self.assertEqual(self.owner.db.read_bytes(),before)

    def test_cross_project_wrong_missing_pair_no_foreign_or_legacy_content_read(self):
        a,b,c,d=self.seed_scope()
        self.s.save_draft(b.id,d.id,0,"private")
        before=self.owner.db.read_bytes()
        reads=[]
        def auth(code,name,col,db,tr):
            if code==sqlite3.SQLITE_READ:reads.append((name,col))
            return sqlite3.SQLITE_OK
        self.c.set_authorizer(auth)
        try:
            for cid in (d.id,"e"*32):
                self.deny("NOT_FOUND",self.s.read_conversation,a.id,cid)
                self.deny("NOT_FOUND",self.s.save_draft,a.id,cid,0,"x")
                self.deny("NOT_FOUND",self.s.append_message,a.id,cid,0,"x")
            self.assertFalse(any(t in LEGACY_NAMES for t,_ in reads))
            self.assertNotIn(("conversations","draft"),reads)
            self.assertFalse(any(t=="conversation_messages" for t,_ in reads))
        finally:self.c.set_authorizer(None)
        self.assertEqual(self.owner.db.read_bytes(),before)
        self.assertEqual(self.s.list_conversations(a.id),(ConversationSummary(c.id,a.id,"Chat",0),))

    def _race(self,actions,expected):
        barrier=threading.Barrier(len(actions));outcomes=[]
        def run(action):
            conn=None
            try:
                conn=self.owner.connect()
                s=FixtureAdapter(conn,self.owner,self.owner.observe(conn),self.roots,(EXCLUDE,))
                s.initialize()
                barrier.wait(timeout=3)
                try:outcomes.append(("OK",action(s)))
                except ScopeError as e:outcomes.append((e.code,None))
            except BaseException as e:outcomes.append(("HARNESS_ERROR",type(e).__name__))
            finally:
                if conn is not None:self.owner.close(conn)
        ts=[threading.Thread(target=run,args=(action,)) for action in actions]
        for t in ts:t.start()
        for t in ts:t.join(5)
        self.assertFalse(any(t.is_alive() for t in ts))
        self.assertEqual(sorted(x[0] for x in outcomes),sorted(expected))
        return outcomes

    def test_competing_metadata_cas_and_legacy_bytes_same(self):
        a,b,c,d=self.seed_scope()
        legacy=legacy_snapshot(self.c)
        self.s.save_draft(a.id,c.id,0,"unsent")
        out=self._race([lambda s:s.append_message(a.id,c.id,1,"one"),
                        lambda s:s.append_message(a.id,c.id,1,"two")],["OK","CONFLICT"])
        v,m=next(x[1] for x in out if x[0]=="OK")
        self.assertEqual((v.revision,v.draft,m.seq),(2,"",1))
        self.assertEqual(self.s.read_conversation(a.id,c.id),(v,(m,)))
        self.assertEqual(legacy_snapshot(self.c),legacy)

    def test_competing_metadata_duplicate_root_one_winner(self):
        self.s.initialize()
        legacy=legacy_snapshot(self.c)
        self._race([lambda s:s.create_project("P","a"),lambda s:s.create_project("Q","a")],["OK","CONFLICT"])
        self.assertEqual(len(self.s.list_projects()),1)
        self.assertEqual(legacy_snapshot(self.c),legacy)

    def test_fixture_journal_requires_actual_active_transaction(self):
        self.s.initialize()
        conn,s=self.reopen();s.initialize()
        expected=self.owner.observe(conn)
        journal=Path(str(self.owner.db)+"-journal")
        before=self.owner.db.read_bytes()
        # A real rollback journal from an actual registered transaction is
        # allowed, including when observed on a different idle connection
        # in this thread. Current-connection short circuit does not drop
        # the previous independent any-active-transaction requirement.
        self.c.execute("BEGIN IMMEDIATE")
        try:
            self.c.execute("UPDATE missions SET payload=?",("synthetic pending",))
            self.assertTrue(journal.is_file())
            self.assertTrue(self.c.in_transaction)
            self.assertFalse(conn.in_transaction)
            self.assertEqual(self.owner.observe(self.c),self.expected)
            self.assertEqual(self.owner.observe(conn),expected)
        finally:self.c.rollback()
        self.assertFalse(journal.exists())
        self.assertEqual(self.owner.db.read_bytes(),before)
        # No active transaction: never authorize an unresolved sidecar.
        fd=os.open(journal,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
        try:
            os.close(fd)
            self.assertFalse(self.c.in_transaction)
            self.assertFalse(conn.in_transaction)
            with self.assertRaisesRegex(RuntimeError,"^unresolved journal$"):
                self.owner.observe(conn)
            self.deny("HOLD_DENIED",s.list_projects)
        finally:journal.unlink()
        self.assertEqual(self.owner.db.read_bytes(),before)
        self.assertEqual(s.list_projects(),())

    def test_competing_existing_writer_refuses_busy_no_retry_or_change(self):
        a,b,c,d=self.seed_scope()
        conn,s=self.reopen(timeout=.05);s.initialize()
        before=self.owner.db.read_bytes()
        self.c.execute("BEGIN IMMEDIATE")
        try:
            self.deny("STORE_ERROR",s.save_draft,a.id,c.id,0,"x")
            self.assertFalse(conn.in_transaction)
        finally:self.c.rollback()
        self.assertEqual(self.owner.db.read_bytes(),before)

    def test_root_drift_denial_and_same_legacy_records(self):
        a,b,c,d=self.seed_scope()
        before=self.owner.db.read_bytes()
        self.roots.by_key["b"]="MISSING"
        self.deny("HOLD_MISSING",self.s.save_draft,a.id,c.id,0,"x")
        self.assertEqual(self.owner.db.read_bytes(),before)

    def test_metadata_version_drift_refused(self):
        self.s.initialize()
        self.c.execute("DELETE FROM project_scope_version")
        self.c.commit()
        before=self.owner.db.read_bytes()
        self.deny("HOLD_UNSUPPORTED",self.s.initialize)
        self.deny("HOLD_UNSUPPORTED",self.s.list_projects)
        self.assertEqual(self.owner.db.read_bytes(),before)

    def test_temp_shadow_and_nested_transactions_refused(self):
        self.s.initialize()
        before=self.owner.db.read_bytes()
        self.c.execute("CREATE TEMP TABLE projects(id TEXT)")
        self.deny("HOLD_UNSUPPORTED",self.s.list_projects)
        self.c.execute("DROP TABLE temp.projects")
        self.c.execute("BEGIN")
        self.deny("STORE_ERROR",self.s.list_projects)
        self.assertTrue(self.c.in_transaction)
        self.c.rollback()
        self.assertEqual(self.owner.db.read_bytes(),before)


if __name__=="__main__":
    unittest.main()
