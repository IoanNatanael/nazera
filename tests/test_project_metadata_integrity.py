"""NZ393 independently scoped, disposable POSIX fixture tests.

No Win32, real profile, model, provider or root access. The fixture owner
observes actual private temp directories, DB and held profile_guard locks.
A synthetic external owner consumes exact approval once. Independent pinned
pair is outside the restored fixture bytes, not a physical antirollback proof.
"""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing,contextmanager
from dataclasses import replace
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import tempfile
import threading
import time
import unittest
from unittest.mock import patch

import cle_budget
import profile_guard
import security_control
import security_state as host
from project_scope import RootProof,ScopeError,SCHEMA
from project_native_transaction_owner import ProtectedFixtureStore,enable_fixture
from project_scope_adapter import LEGACY_TABLES,PROJECT_CATALOG


class Roots:
    def verify(self,key):
        return RootProof("synthetic:"+key,key,"object:"+key,("root",),("object:root",),"VERIFIED")
    def recheck(self,proof):
        return self.verify(proof.canonical_key)


class ApprovalOwner:
    """Independent synthetic issuance/consume port, shared across calls."""
    def __init__(self,approval):
        self.approval=approval
        self.spent=False
        self.calls=0
        self.lock=threading.Lock()
    def consume(self,approval):
        with self.lock:
            self.calls+=1
            if self.spent or approval!=self.approval:
                raise RuntimeError("denied")
            self.spent=True
            return host.EnableReceipt(approval,"SPENT")


def fid(path):
    s=path.lstat()
    return s.st_dev,s.st_ino,s.st_uid


class Fixture:
    def __init__(self,root):
        self.profile=root/"profile"
        self.workspace=self.profile/"workspace"
        self.path=self.workspace/"studio.sqlite"
        self.marker=host.anchor_path(self.path)
        self.handles={}
        for p in (self.profile,self.workspace):
            p.mkdir()
            profile_guard.acquire(p)
            self.handles[p]=profile_guard._HANDLES[str(p)]
        with closing(host.connect(self.path)) as db,db:
            db.execute("PRAGMA foreign_keys=ON")
            db.execute("BEGIN IMMEDIATE")
            db.execute(LEGACY_TABLES["missions"])
            security_control.SecurityControl.in_transaction(db,install=True)
        self.identity=self.observe()
        self.pin=host.FixturePin(self.identity,1,self.observe)
        with host.read_transaction(self.path) as db:
            self.ledger=db._before
        self.approval=host.EnableApproval("1"*32,self.identity,
                                  hashlib.sha256(self.marker.read_bytes()).hexdigest(),
                                  self.ledger,"ABSENT",time.monotonic_ns()+60_000_000_000)
        self.owner=ApprovalOwner(self.approval)

    def observe(self):
        locks=[]
        with profile_guard._LOCK:
            for p,fd in self.handles.items():
                if profile_guard._HANDLES.get(str(p))!=fd:
                    raise RuntimeError("lock missing")
                st=os.fstat(fd)
                lock=p/".nazera-process.lock"
                if (st.st_dev,st.st_ino,st.st_uid)!=fid(lock):
                    raise RuntimeError("lock changed")
                locks.append((str(p),fd,st.st_dev,st.st_ino,st.st_uid))
        return host.FixtureIdentity(str(self.profile),str(self.workspace),str(self.path),
                                    fid(self.profile),fid(self.workspace),fid(self.path),tuple(locks))

    def close(self):
        self.pin.poison()
        with profile_guard._LOCK:
            for p,fd in self.handles.items():
                if profile_guard._HANDLES.get(str(p))==fd:
                    del profile_guard._HANDLES[str(p)]
                    os.close(fd)

    def enable(self):
        enable_fixture(self.pin,self.approval,self.owner)
        return self.store()

    def store(self,pin=None):
        return ProtectedFixtureStore(pin or self.pin,Roots(),(Roots().verify("excluded"),))

    def pair(self,pin=None,**kwargs):
        with host.read_transaction(self.path,fixture=pin or self.pin,**kwargs) as db:
            return db._before

    @contextmanager
    def writer(self,component="ledger",timeout=.4):
        with closing(host.connect(self.path,must_exist=True,timeout=timeout,
                                  fixture=self.pin,component=component)) as db:
            db.execute("PRAGMA foreign_keys=ON")
            db.execute("BEGIN IMMEDIATE")
            try:yield db
            finally:
                if db.in_transaction:db.rollback()

    def raw(self,sql,params=()):
        # Deliberately unauthorized raw connection only to disposable tamper
        # fixture. Never passes this handle to Store or HostConnection.
        with closing(sqlite3.connect(self.path)) as db,db:
            db.execute(sql,params)

    def rows(self):
        with closing(sqlite3.connect(self.path)) as db:
            return tuple(tuple(db.execute("SELECT * FROM "+t+" ORDER BY 1"))
                         for t in ("project_scope_version","projects","conversations","conversation_messages"))


def reference_v1(db,tables,related=False):
    """Independent historical framing oracle, including legacy rowid rule."""
    h=hashlib.sha256()
    for t in tables:
        schema=db.execute("SELECT sql FROM sqlite_master WHERE name=?",(t,)).fetchone()
        h.update(json.dumps(tuple(schema),ensure_ascii=True).encode()+b"\n")
        cmd="SELECT rowid,* FROM "+t+" ORDER BY rowid" if related else "SELECT * FROM "+t+" ORDER BY 1"
        for row in db.execute(cmd):
            h.update(json.dumps(tuple(row),ensure_ascii=True,allow_nan=False,
                                separators=(",",":")).encode()+b"\n")
    return h.hexdigest()


class IntegrityTests(unittest.TestCase):
    def fixture(self):
        root=Path(self.enterContext(tempfile.TemporaryDirectory(prefix="nz393-")))
        f=Fixture(root)
        self.addCleanup(f.close)
        return f

    def populated(self):
        f=self.fixture()
        s=f.enable()
        p=s.create_project("Alpha","alpha").id
        c=s.create_conversation(p,"Chat").id
        s.append_message(p,c,0,"first")
        s.save_draft(p,c,1,"draft")
        return f,s,p,c

    def denied(self,call,*args,**kwargs):
        with self.assertRaises((ScopeError,security_control.SecurityDenied)) as caught:
            call(*args,**kwargs)
        self.assertIn(str(caught.exception),("STORE_ERROR","HOLD_DENIED","HOLD_CHANGED",
                     "HOLD_UNSUPPORTED","security_state_reconciliation_required","NOT_FOUND"))

    def assert_tamper(self,f,s,p,c,sql,params=()):
        prior=f.marker.read_bytes()
        f.raw(sql,params)
        self.denied(s.read_conversation,p,c)
        self.denied(s.save_draft,p,c,2,"new")
        self.assertEqual(f.marker.read_bytes(),prior)

    # G1 legacy parity and explicit migration
    def test_g1_schema1_exact_bytes_and_legacy_digest(self):
        f=self.fixture()
        with host.read_transaction(f.path) as db:
            self.assertEqual(db._before,reference_v1(db,host.TABLES))
            self.assertEqual(f.marker.read_bytes(),json.dumps(
                {"schema":1,"sha256":db._before},sort_keys=True).encode("ascii"))
        with closing(host.connect(f.path,must_exist=True)) as db,db:
            db.execute("BEGIN IMMEDIATE")
            db.execute("INSERT INTO execution_activity VALUES(1,'synthetic','classic')")
        with host.read_transaction(f.path) as db:
            self.assertEqual(db._before,reference_v1(db,host.TABLES))
            self.assertNotEqual(db._before,f.ledger)

    def test_g1_related_quota_provider_rowid_and_unactivated(self):
        f=self.fixture()
        schemas={
            "quota.sqlite":(
                "CREATE TABLE calls (id INTEGER PRIMARY KEY, model TEXT, ts REAL, tokens INTEGER, mission TEXT)",
                "CREATE TABLE external_calls (mission TEXT, ts REAL)",
                "CREATE TABLE quota_execution_links (execution_id TEXT PRIMARY KEY, ledger TEXT NOT NULL, row_id INTEGER NOT NULL, UNIQUE(ledger,row_id))",
                "CREATE TABLE cooldown (model TEXT PRIMARY KEY, until REAL, reason TEXT)"),
            "providers.sqlite":(
                "CREATE TABLE config (provider TEXT PRIMARY KEY, payload TEXT NOT NULL)",
                "CREATE TABLE usage (provider TEXT, model TEXT, ts REAL, tokens INTEGER, neurons INTEGER)",
                "CREATE TABLE usage_execution_links (execution_id TEXT PRIMARY KEY, usage_id INTEGER NOT NULL UNIQUE)",
                "CREATE TABLE telemetry (provider TEXT, model TEXT, payload TEXT, PRIMARY KEY(provider,model))")}
        for name,stmts in schemas.items():
            path=f.workspace/name
            with closing(host.connect(path)) as db,db:
                db.execute("BEGIN IMMEDIATE")
                db.execute(stmts[0])
                self.assertIsNone(host.ledger_v1(db))
                for stmt in stmts[1:]:db.execute(stmt)
                if name=="quota.sqlite":
                    db.execute("INSERT INTO external_calls VALUES('z',1.0),('a',2.0)")
                else:
                    db.execute("INSERT INTO usage VALUES('z','a',1.0,2,3),('a','z',2.0,3,4)")
            with host.read_transaction(path) as db:
                expect=reference_v1(db,host.RELATED[name][1],True)
                self.assertEqual(db._before,expect)
                self.assertEqual(host.anchor_path(path).read_bytes(),
                                 json.dumps({"schema":1,"sha256":expect},sort_keys=True).encode())

    def test_g1_optional_cle_shadow_active_and_revision_digest(self):
        for kind in ("base","shadow","active","revision"):
            with self.subTest(kind=kind):
                f=self.fixture()
                with closing(host.connect(f.path)) as db,db:
                    db.execute("BEGIN IMMEDIATE")
                    for stmt in cle_budget.SCHEMA:db.execute(stmt)
                    tables=(*host.TABLES,*cle_budget.TABLES)
                    if kind=="shadow":
                        db.execute("CREATE TABLE cle_shadow_profile (\n singleton INTEGER PRIMARY KEY CHECK(singleton=1), manifest TEXT NOT NULL\n)")
                        db.execute("INSERT INTO cle_shadow_profile VALUES(1,'{}')")
                        tables+=("cle_shadow_profile",)
                    if kind=="active":
                        db.execute("CREATE TABLE cle_active_profile (singleton INTEGER PRIMARY KEY CHECK(singleton=1), manifest TEXT NOT NULL)")
                        db.execute("CREATE TABLE cle_active_admin (request_id TEXT PRIMARY KEY, kind TEXT NOT NULL, binding TEXT NOT NULL, body TEXT NOT NULL, state TEXT NOT NULL CHECK(state IN ('INTENT','COMMITTED','QUARANTINED')), receipt TEXT, CHECK((state='COMMITTED' AND receipt IS NOT NULL) OR (state<>'COMMITTED' AND receipt IS NULL)))")
                        db.execute("INSERT INTO cle_active_profile VALUES(1,'{}')")
                        tables+=("cle_active_profile","cle_active_admin")
                    if kind=="revision":
                        db.execute(host.REVISION_SCHEMA)
                        tables+=(host.REVISION_TABLE,)
                with host.read_transaction(f.path) as db:
                    self.assertEqual(db._before,reference_v1(db,tables))
                self.denied(f.enable)
                self.assertEqual(f.owner.calls,0)

    def test_g1_enable_empty_once_old_reader_refusal(self):
        f=self.fixture()
        s=f.enable()
        pair=f.pair()
        self.assertEqual(pair.ledger_sha256,f.ledger)
        self.assertEqual(json.loads(f.marker.read_bytes()),{"schema":2,
                         "ledger_sha256":pair.ledger_sha256,"metadata_sha256":pair.metadata_sha256})
        self.assertEqual(s.list_projects(),())
        self.denied(f.enable)
        self.assertEqual(f.owner.calls,1)
        self.denied(host.connect,f.path,must_exist=True)
        with self.assertRaises(security_control.SecurityDenied):
            with host.read_transaction(f.path):pass

    def test_g1_missing_wrong_expired_and_consumption_mismatch(self):
        for kind in ("missing","wrong","expired","receipt"):
            with self.subTest(kind=kind):
                f=self.fixture()
                before=f.marker.read_bytes()
                if kind=="missing":f.approval=None
                if kind=="wrong":f.approval=replace(f.approval,old_anchor_sha256="0"*64)
                if kind=="expired":f.approval=replace(f.approval,expires_ns=0)
                if kind=="receipt":
                    with patch.object(f.owner,"consume",return_value=True):
                        self.denied(f.enable)
                else:self.denied(f.enable)
                self.assertEqual(f.marker.read_bytes(),before)
                self.assertTrue(f.pin._failed)
                self.assertEqual(f.owner.calls,0)
                with closing(sqlite3.connect(f.path)) as db:
                    self.assertIsNone(db.execute("SELECT 1 FROM sqlite_schema WHERE name='projects'").fetchone())

    def test_g1_populated_or_empty_existing_v1_metadata_not_adopted(self):
        for populated in (False,True):
            f=self.fixture()
            with closing(host.connect(f.path)) as db,db:
                db.execute("BEGIN IMMEDIATE")
                for sql in SCHEMA:db.execute(sql)
                db.execute("INSERT INTO project_scope_version VALUES(1)")
                if populated:db.execute("INSERT INTO projects VALUES(?,?,?,?,?)",("a"*32,"A","x","x","x"))
            before=f.marker.read_bytes()
            self.denied(f.enable)
            self.assertEqual(f.owner.calls,0)
            self.assertEqual(f.marker.read_bytes(),before)

    def test_g1_spent_approval_no_replay_after_failed_enable_fresh_pin(self):
        f=self.fixture()
        before=f.marker.read_bytes()
        with patch.object(host,"write_anchor",side_effect=OSError("before replace")):
            self.denied(f.enable)
        self.assertTrue(f.owner.spent)
        self.assertEqual(f.marker.read_bytes(),before)
        fresh=host.FixturePin(f.identity,1,f.observe)
        self.denied(enable_fixture,fresh,f.approval,f.owner)
        self.assertEqual(f.owner.calls,2)
        self.assertTrue(fresh._failed)
        self.assertEqual(f.marker.read_bytes(),before)
        with closing(sqlite3.connect(f.path)) as db:
            self.assertIsNone(db.execute("SELECT 1 FROM sqlite_schema WHERE name='projects'").fetchone())

    # G2 raw tamper and old CAS
    def test_g2_version_and_project_fields(self):
        for sql in ("DELETE FROM project_scope_version","UPDATE projects SET name='Other'",
                    "UPDATE projects SET id='aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa'",
                    "UPDATE projects SET root_path='changed'","UPDATE projects SET root_key='changed'",
                    "UPDATE projects SET root_identity='changed'"):
            with self.subTest(sql=sql):
                f,s,p,c=self.populated()
                self.assert_tamper(f,s,p,c,sql)

    def test_g2_conversation_fields(self):
        for sql in ("UPDATE conversations SET name='Other',name_key='other'",
                    "UPDATE conversations SET name_key='wrong'","UPDATE conversations SET draft='changed'",
                    "UPDATE conversations SET revision=1","UPDATE conversations SET project_id='aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa'",
                    "UPDATE conversations SET id='bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb'"):
            with self.subTest(sql=sql):
                f,s,p,c=self.populated()
                self.assert_tamper(f,s,p,c,sql)

    def test_g2_message_fields(self):
        for sql in ("UPDATE conversation_messages SET text='changed'","UPDATE conversation_messages SET seq=2",
                    "UPDATE conversation_messages SET project_id='aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa'",
                    "UPDATE conversation_messages SET conversation_id='bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb'",
                    "DELETE FROM conversation_messages"):
            with self.subTest(sql=sql):
                f,s,p,c=self.populated()
                self.assert_tamper(f,s,p,c,sql)

    def test_g2_metadata_rollback_with_current_anchor_refuses_old_cas(self):
        f=self.fixture()
        s=f.enable()
        p=s.create_project("Alpha","alpha").id
        c=s.create_conversation(p,"Chat").id
        old=f.path.read_bytes()
        s.save_draft(p,c,0,"new")
        marker=f.marker.read_bytes()
        f.path.write_bytes(old)
        self.denied(s.save_draft,p,c,0,"old CAS")
        self.denied(s.read_conversation,p,c)
        self.assertEqual(f.marker.read_bytes(),marker)

    # G3 shared ownership and real concurrent transactions
    def test_g3_concurrent_writers_serialize_both_components(self):
        f,s,p,c=self.populated()
        before=f.pair()
        reserved=threading.Event()
        trying=threading.Event()
        first_done=threading.Event()
        def metadata():
            with f.writer("metadata",2) as db:
                db.execute("UPDATE conversations SET revision=revision+1,draft='paired'")
                reserved.set()
                if not trying.wait(3):raise RuntimeError("barrier")
                db.commit()
            first_done.set()
        def ledger():
            self.assertTrue(reserved.wait(3))
            trying.set()
            with f.writer("ledger",2) as db:
                self.assertTrue(first_done.wait(3))
                db.execute("UPDATE control SET stopped=1")
                db.commit()
        with ThreadPoolExecutor(max_workers=2) as pool:
            a=pool.submit(metadata);b=pool.submit(ledger)
            a.result(timeout=5);b.result(timeout=5)
        after=f.pair()
        self.assertNotEqual(before.ledger_sha256,after.ledger_sha256)
        self.assertNotEqual(before.metadata_sha256,after.metadata_sha256)
        self.assertEqual(s.read_conversation(p,c)[0].draft,"paired")
        with host.read_transaction(f.path,fixture=f.pin) as db:
            self.assertEqual(db.execute("SELECT stopped FROM control").fetchone(),(1,))

    def test_g3_cross_component_and_raw_commit_denied(self):
        f,s,p,c=self.populated()
        before=f.pair()
        for component,sql in (("metadata","UPDATE control SET stopped=1"),
                              ("metadata","INSERT INTO missions VALUES('x','{}')"),
                              ("ledger","UPDATE conversations SET draft='wrong'")):
            with f.writer(component) as db:
                with self.assertRaises(sqlite3.DatabaseError):db.execute(sql)
        with f.writer("metadata") as db:
            db.execute("UPDATE conversations SET draft='uncommitted'")
            with self.assertRaises(sqlite3.DatabaseError):db.execute("COMMIT")
            with self.assertRaises(sqlite3.DatabaseError):db.cursor().execute("COMMIT")
        self.assertEqual(f.pair(),before)
        self.assertEqual(s.read_conversation(p,c)[0].draft,"draft")

    def test_g3_reader_spanning_prepublication_refuses(self):
        f,s,p,c=self.populated()
        before=f.marker.read_bytes()
        with self.assertRaises(security_control.SecurityDenied):
            with host.read_transaction(f.path,fixture=host.FixturePin(f.identity,2,f.observe)) as reader:
                self.assertEqual(reader.execute("SELECT draft FROM conversations").fetchone(),("draft",))
                with f.writer("metadata",.03) as db:
                    db.execute("UPDATE conversations SET draft='new', revision=revision+1")
                    self.denied(db.commit)
                self.assertNotEqual(f.marker.read_bytes(),before)
                self.assertEqual(reader.execute("SELECT draft FROM conversations").fetchone(),("draft",))
        self.assertTrue(f.pin._failed)
        self.denied(s.read_conversation,p,c)

    def test_g3_store_cross_project_scope_and_cas(self):
        f,s,p,c=self.populated()
        q=s.create_project("Other","other").id
        self.denied(s.read_conversation,q,c)
        self.denied(s.save_draft,q,c,2,"wrong")
        with self.assertRaises(ScopeError) as err:s.save_draft(p,c,0,"wrong")
        self.assertEqual(err.exception.code,"CONFLICT")
        self.assertEqual(s.read_conversation(p,c)[0].draft,"draft")

    def test_g3_actual_writer_reservation_busy_no_second_mutation(self):
        f,s,p,c=self.populated()
        before=f.pair()
        with f.writer("metadata",.03) as owner:
            owner.execute("UPDATE conversations SET draft='reserved'")
            def contender():
                with self.assertRaises(sqlite3.OperationalError) as err:
                    with closing(host.connect(f.path,must_exist=True,timeout=.03,
                                              fixture=f.pin,component="ledger")):pass
                self.assertEqual(err.exception.sqlite_errorcode & 255,sqlite3.SQLITE_BUSY)
            with ThreadPoolExecutor(max_workers=1) as pool:
                pool.submit(contender).result(timeout=3)
            self.assertEqual(owner.execute("SELECT stopped FROM control").fetchone(),(0,))
        self.assertEqual(f.pair(),before)

    # G4 malformed anchor, catalog, storage types, caps
    def test_g4_corrupt_duplicate_old_missing_and_oversized_anchors(self):
        for kind in ("bad","duplicate","old","missing","size","bool","extra","upper"):
            with self.subTest(kind=kind):
                f,s,p,c=self.populated()
                old=f.marker.read_bytes()
                obj=json.loads(old)
                values={"bad":b"{","duplicate":old[:-1]+b',"schema":2}',
                        "old":json.dumps({"schema":1,"sha256":f.ledger}).encode(),
                        "size":b" "*1025,"bool":json.dumps(dict(obj,schema=True)).encode(),
                        "extra":json.dumps(dict(obj,extra=0)).encode(),
                        "upper":json.dumps(dict(obj,ledger_sha256="A"*64)).encode()}
                if kind=="missing":f.marker.unlink()
                else:f.marker.write_bytes(values[kind])
                self.denied(s.read_conversation,p,c)
                self.denied(s.save_draft,p,c,2,"new")
                if kind=="missing":self.assertFalse(f.marker.exists())
                else:self.assertEqual(f.marker.read_bytes(),values[kind])

    def test_g4_catalog_partial_extra_temp_attach(self):
        for ddl in ("DROP TABLE conversation_messages","CREATE INDEX extra ON projects(name)","CREATE TABLE extra(x)"):
            f,s,p,c=self.populated()
            self.assert_tamper(f,s,p,c,ddl)
        f,s,p,c=self.populated()
        with f.writer("metadata") as db:
            for sql in ("CREATE TEMP TABLE extra(x)","ATTACH DATABASE ':memory:' AS extra",
                        "PRAGMA journal_mode=WAL"):
                with self.assertRaises(sqlite3.DatabaseError):db.execute(sql)

    def test_g4_invalid_storage_types_lengths_seq_and_revision(self):
        for sql in ("UPDATE conversations SET draft=x'ff'","UPDATE conversations SET draft=zeroblob(20000)",
                    "UPDATE conversations SET draft=printf('%020000d',1)",
                    "UPDATE conversations SET revision=0","UPDATE conversations SET revision=1.5",
                    "UPDATE projects SET name='  Alpha  '","UPDATE projects SET root_identity=printf('%0300d',1)",
                    "UPDATE conversation_messages SET text='   '","UPDATE conversation_messages SET text=char(0)"):
            with self.subTest(sql=sql):
                f,s,p,c=self.populated()
                self.assert_tamper(f,s,p,c,sql)

    def test_g4_metadata_stream_requires_active_host_transaction_and_no_catalog_override(self):
        f,s,p,c=self.populated()
        before=f.pair();raw=f.marker.read_bytes()
        with closing(host.connect(f.path,must_exist=True,fixture=f.pin,component="metadata")) as idle:
            self.assertFalse(idle.in_transaction)
            self.denied(host.metadata_digest,idle)
            self.denied(host._metadata_catalog_contract,idle)
        # Raw connection to this disposable fixture is not the host owner.
        with closing(sqlite3.connect(f.path)) as direct:
            direct.execute("BEGIN")
            self.denied(host.metadata_digest,direct)
            self.denied(host._metadata_catalog_contract,direct)
            direct.rollback()
        with host.read_transaction(f.path,fixture=f.pin) as reader:
            pin,bounded,schema=host._metadata_catalog_contract(reader)
            self.assertIs(pin,f.pin)
            self.assertIs(bounded,False)
            self.assertIsNone(schema)
            self.assertEqual(host.metadata_digest(reader),before.metadata_sha256)
            with self.assertRaises(TypeError):
                host.metadata_digest(reader,catalog=frozenset())
            with self.assertRaises(TypeError):
                host._metadata_catalog_contract(reader,frozenset())
        self.assertEqual(f.pair(),before)
        self.assertEqual(f.marker.read_bytes(),raw)

    def test_g4_digest_rejects_invalid_values_without_anchor_comparison(self):
        for sql in ("UPDATE conversations SET draft=x'ff'",
                    "UPDATE conversations SET draft=printf('%020000d',1)",
                    "UPDATE conversations SET revision=0",
                    "UPDATE conversations SET revision=1.5",
                    "UPDATE projects SET name='  Alpha  '",
                    "UPDATE conversation_messages SET seq=2",
                    "UPDATE conversation_messages SET text='   '",
                    "UPDATE conversation_messages SET text=char(0)"):
            f,s,p,c=self.populated()
            before=f.pair()
            with f.writer("metadata") as db:
                db.execute(sql)
                # Independent of the stored anchor, the content validator
                # itself must reject; any changed digest alone is insufficient.
                self.denied(host.metadata_digest,db)
            self.assertEqual(f.pair(),before)

    def test_g4_full_project_exact_cap_latency_and_overflow(self):
        f,s,p,c=self.populated()
        start=time.monotonic()
        with f.writer("metadata",2) as db:
            db.execute("DELETE FROM conversation_messages")
            db.execute("UPDATE conversations SET draft='',revision=256")
            db.executemany("INSERT INTO conversation_messages VALUES(?,?,?,?)",
                           ((p,c,i,"x"*16384) for i in range(1,257)))
            before_digest=time.monotonic()
            digest=host.metadata_digest(db)
            digest_ms=(time.monotonic()-before_digest)*1000
            db.commit()
        commit_ms=(time.monotonic()-start)*1000
        start=time.monotonic()
        pair=f.pair()
        read_ms=(time.monotonic()-start)*1000
        self.assertEqual(pair.metadata_sha256,digest)
        print("FIXTURE_LATENCY 4MiB/256 rows digest_ms=%.2f write_with_readback_ms=%.2f read_ms=%.2f"%
              (digest_ms,commit_ms,read_ms),flush=True)
        with f.writer("metadata",2) as db:
            db.execute("UPDATE conversations SET draft='x'")
            self.denied(host.metadata_digest,db)
        self.assertEqual(f.pair(),pair)

    def test_g4_project_aggregate_cap_and_serialized_stream_cap(self):
        f,s,p,c=self.populated()
        with patch.object(host,"_METADATA_STREAM_CAP",128):
            self.denied(s.read_conversation,p,c)
        # 256 * 16KiB exactly fills quota; the existing draft pushes it over.
        with closing(sqlite3.connect(f.path)) as db,db:
            db.execute("DELETE FROM conversation_messages")
            db.execute("UPDATE conversations SET revision=256")
            db.executemany("INSERT INTO conversation_messages VALUES(?,?,?,?)",
                           ((p,c,i,"x"*16384) for i in range(1,257)))
        self.denied(s.read_conversation,p,c)

    def test_g4_wrong_mode_owner_identity_and_unavailable_anchor(self):
        f,s,p,c=self.populated()
        wrong=host.FixturePin(f.identity,1,f.observe)
        self.denied(host.connect,f.path,must_exist=True,fixture=wrong,component="enable")
        bad=host.FixturePin(f.identity,2,lambda:replace(f.identity,database_identity=(0,0,0)))
        self.denied(f.pair,bad)
        self.assertTrue(bad._failed)
        with patch.object(host,"_anchor_bytes",side_effect=OSError("unavailable")):
            self.denied(s.read_conversation,p,c)

    # G5 actual publication/commit and readback boundary
    def test_g5_before_publication_failure_rollback_poison(self):
        f,s,p,c=self.populated()
        before=f.marker.read_bytes();rows=f.rows()
        with patch.object(host,"write_anchor",side_effect=OSError("before replace")) as write:
            self.denied(s.save_draft,p,c,2,"new")
            write.assert_called_once()
        self.assertEqual(f.rows(),rows)
        self.assertEqual(f.marker.read_bytes(),before)
        self.denied(s.read_conversation,p,c)
        self.assertTrue(f.pin._failed)

    def test_g5_after_publication_before_commit_rollback_retains_anchor(self):
        f,s,p,c=self.populated()
        before=f.marker.read_bytes();rows=f.rows()
        actual=host.write_anchor
        def ambiguous(path,pair):
            actual(path,pair)
            raise OSError("ack lost")
        with patch.object(host,"write_anchor",side_effect=ambiguous) as write:
            self.denied(s.save_draft,p,c,2,"new")
            write.assert_called_once()
        self.assertEqual(f.rows(),rows)
        self.assertNotEqual(f.marker.read_bytes(),before)
        self.denied(s.save_draft,p,c,2,"retry")

    def test_g5_real_commit_then_failed_readback_spent(self):
        f,s,p,c=self.populated()
        before=f.marker.read_bytes()
        with patch.object(host,"read_transaction",side_effect=OSError("readback unavailable")):
            self.denied(s.save_draft,p,c,2,"committed")
        self.assertEqual(f.rows()[2][0][-2:],(3,"committed"))
        self.assertNotEqual(f.marker.read_bytes(),before)
        self.assertTrue(f.pin._failed)
        self.denied(s.save_draft,p,c,2,"retry")

    def test_g5_lost_commit_ack_preserves_sqlite_commit(self):
        f,s,p,c=self.populated()
        actual=host.HostConnection.commit
        def lost(db):
            actual(db)
            raise OSError("lost ack")
        with patch.object(host.HostConnection,"commit",lost):
            self.denied(s.save_draft,p,c,2,"committed")
        self.assertEqual(f.rows()[2][0][-2:],(3,"committed"))
        self.assertTrue(f.pin._failed)
        self.denied(s.read_conversation,p,c)

    # G6 rollback-domain limits and independent reference
    def test_g6_coherent_old_pair_accepted_without_external_reference(self):
        f,s,p,c=self.populated()
        old_pair=f.pair()
        old_db=f.path.read_bytes();old_marker=f.marker.read_bytes()
        s.save_draft(p,c,2,"new")
        newer=f.pair()
        self.assertNotEqual(old_pair,newer)
        f.path.write_bytes(old_db);f.marker.write_bytes(old_marker)
        restarted=host.FixturePin(f.identity,2,f.observe)
        self.assertEqual(f.pair(restarted),old_pair)
        self.denied(f.pair,restarted,reference=newer,require_reference=True)
        self.denied(f.pair,restarted,require_reference=True)
        self.assertEqual(f.marker.read_bytes(),old_marker)

    def test_g6_restore_v1_db_and_anchor_never_downgrades(self):
        f=self.fixture()
        old_db=f.path.read_bytes();old_marker=f.marker.read_bytes()
        s=f.enable()
        f.path.write_bytes(old_db);f.marker.write_bytes(old_marker)
        self.denied(s.list_projects)
        self.assertEqual(f.marker.read_bytes(),old_marker)

    def test_g6_independent_canonical_empty_digest(self):
        f=self.fixture();f.enable()
        h=hashlib.sha256(b"NAZERA/project-metadata/1\n")
        def line(kind,table,row):
            vals=[["null",None] if v is None else ["integer",v] if isinstance(v,int)
                  else ["text",v] for v in row]
            h.update(json.dumps([kind,table,vals],ensure_ascii=True,allow_nan=False,
                                separators=(",",":")).encode("ascii")+b"\n")
        for r in sorted(PROJECT_CATALOG,key=lambda r:r[:3]):line("schema",r[2],r)
        line("row","project_scope_version",(1,))
        self.assertEqual(f.pair().metadata_sha256,h.hexdigest())

    def test_g6_independent_canonical_all_fields_unicode_and_order(self):
        f=self.fixture()
        s=f.enable()
        p=s.create_project("Étage","a").id
        c=s.create_conversation(p,"Țară").id
        s.append_message(p,c,0,"text \t ☀")
        s.save_draft(p,c,1,"șir")
        q=s.create_project("Another","b").id
        s.create_conversation(q,"Zed")
        h=hashlib.sha256(b"NAZERA/project-metadata/1\n")
        def line(kind,table,row):
            vals=[["null",None] if v is None else ["integer",v] if type(v) is int
                  else ["text",v] for v in row]
            h.update(json.dumps([kind,table,vals],ensure_ascii=True,allow_nan=False,
                                separators=(",",":")).encode("ascii")+b"\n")
        for r in sorted(PROJECT_CATALOG,key=lambda r:r[:3]):line("schema",r[2],r)
        rows=f.rows()
        for table,rs,order in zip(("project_scope_version","projects","conversations","conversation_messages"),
                                  rows,(lambda x:x[0],lambda x:x[0],lambda x:(x[1],x[0]),
                                        lambda x:(x[0],x[1],x[2]))):
            for r in sorted(rs,key=order):line("row",table,r)
        self.assertEqual(f.pair().metadata_sha256,h.hexdigest())


if __name__=="__main__":
    unittest.main()
