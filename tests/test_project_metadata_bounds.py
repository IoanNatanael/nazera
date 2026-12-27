"""NZ411 exact bounded metadata policy: disposable synthetic POSIX fixtures.

Independent canonical byte/hash oracle, actual HostConnection writer, actual
NZ369 Store/owner, actual SQLite contention. No native Windows/physical latency
qualification; marker/latch probes are fixture-only, not a live STOP bridge.
"""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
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

import profile_guard
import security_control
import security_state as host
import stop_signal
from project_scope import ScopeError
from project_scope_adapter import LEGACY_TABLES,PROJECT_CATALOG
from project_native_transaction_owner import ProtectedFixtureStore,enable_fixture
from test_project_metadata_integrity import Fixture,ApprovalOwner,Roots,fid,reference_v1

TEXT=4194304
STREAM=4812154
POLICY="PROJECT_METADATA_BOUNDS_V1"


class BoundedFixture(Fixture):
    """Trusted fixture construction fixes this policy before any owner use."""
    def __init__(self,root):
        self.profile=root/"profile"
        self.workspace=self.profile/"workspace"
        self.path=self.workspace/"studio.sqlite"
        self.marker=host.anchor_path(self.path)
        self.handles={}
        self.latch=threading.Event()
        for p in (self.profile,self.workspace):
            p.mkdir()
            profile_guard.acquire(p)
            self.handles[p]=profile_guard._HANDLES[str(p)]
        with closing(host.connect(self.path)) as db,db:
            db.execute("PRAGMA foreign_keys=ON")
            db.execute("BEGIN IMMEDIATE")
            db.execute(LEGACY_TABLES["missions"])
            security_control.SecurityControl.in_transaction(db,install=True)
        with host.read_transaction(self.path) as db:self.ledger=db._before
        self.identity=self.observe()
        self.pin=host.FixturePin(self.identity,1,self.observe,stop_latch=self.latch)
        self.approval=host.EnableApproval("1"*32,self.identity,
             hashlib.sha256(self.marker.read_bytes()).hexdigest(),self.ledger,"ABSENT",
             time.monotonic_ns()+60_000_000_000)
        self.owner=ApprovalOwner(self.approval)

    def observe(self):
        return replace(super().observe(),metadata_policy=POLICY)


def oracle(db):
    """Independent literal record framing; stream one record at a time."""
    digest=hashlib.sha256()
    size=0
    payload=0
    counts=[0,0,0]
    def emit(raw):
        nonlocal size
        size+=len(raw);digest.update(raw)
    def row(kind,table,values):
        typed=[["null",None] if v is None else ["integer",v] if type(v) is int
               else ["text",v] for v in values]
        emit(json.dumps([kind,table,typed],ensure_ascii=True,allow_nan=False,
                        separators=(",",":")).encode("ascii")+b"\n")
    emit(b"NAZERA/project-metadata/1\n")
    for r in sorted(PROJECT_CATALOG,key=lambda x:(x[0],x[1],x[2])):row("schema",r[2],r)
    for table,sql in (
        ("project_scope_version","SELECT version FROM project_scope_version ORDER BY version"),
        ("projects","SELECT id,name,root_path,root_key,root_identity FROM projects ORDER BY id COLLATE BINARY"),
        ("conversations","SELECT id,project_id,name,name_key,revision,draft FROM conversations ORDER BY project_id COLLATE BINARY,id COLLATE BINARY"),
        ("conversation_messages","SELECT project_id,conversation_id,seq,text FROM conversation_messages ORDER BY project_id COLLATE BINARY,conversation_id COLLATE BINARY,seq")):
        for r in db.execute(sql):
            if table=="projects":counts[0]+=1
            if table=="conversations":counts[1]+=1;payload+=len(r[-1].encode("utf-8"))
            if table=="conversation_messages":counts[2]+=1;payload+=len(r[-1].encode("utf-8"))
            row("row",table,r)
    return size,payload,tuple(counts),digest.hexdigest()


class BoundsTests(unittest.TestCase):
    def fixture(self,bounded=True):
        temp=tempfile.TemporaryDirectory(prefix="nz411-")
        f=(BoundedFixture if bounded else Fixture)(Path(temp.name))
        def clean():
            f.close()
            temp.cleanup()
            if bounded:host.retire_bounded_fixture(f.pin)
        self.addCleanup(clean)
        return f

    def projects(self,f,n=2):
        s=f.enable()
        p=[]
        c=[]
        for i in range(n):
            pid=s.create_project("Project "+str(i),"p"+str(i)).id
            p.append(pid);c.append(s.create_conversation(pid,"Chat").id)
        return s,p,c

    def observed(self,f):
        with host.read_transaction(f.path,fixture=f.pin) as db:
            value=oracle(db)
            self.assertEqual(value[-1],db._before.metadata_sha256)
            return value

    def snapshot(self,f):
        return f.marker.read_bytes(),f.pair(),f.rows()

    def assert_limit(self,f,op,*args):
        before=self.snapshot(f)
        with patch.object(host,"write_anchor",wraps=host.write_anchor) as write:
            with self.assertRaises(ScopeError) as err:op(*args)
            self.assertEqual(err.exception.code,"LIMIT")
            write.assert_not_called()
        self.assertFalse(f.pin._failed)
        self.assertEqual(self.snapshot(f),before)
        f.pin.check(f.path)

    def assert_hold(self,op,*args,**kwargs):
        with self.assertRaises((ScopeError,security_control.SecurityDenied)) as err:
            op(*args,**kwargs)
        self.assertNotEqual(getattr(err.exception,"code",None),"LIMIT")

    def fill_aggregate(self,f,minus=0):
        s,p,c=self.projects(f)
        with f.writer("metadata",2) as db:
            for i in range(2):
                count=128
                db.execute("UPDATE conversations SET revision=? WHERE id=?",(count,c[i]))
                db.executemany("INSERT INTO conversation_messages VALUES(?,?,?,?)",
                    ((p[i],c[i],seq,"x"*(16384-(minus if i==1 and seq==128 else 0)))
                     for seq in range(1,129)))
            db.commit()
        self.assertEqual(self.observed(f)[1],TEXT-minus)
        return s,p,c

    def near_stream(self,f,revision=146):
        s,p,c=self.projects(f,1)
        p,c=p[0],c[0]
        with f.writer("metadata",2) as db:
            db.execute("UPDATE conversations SET revision=? WHERE id=?",(revision,c))
            db.executemany("INSERT INTO conversation_messages VALUES(?,?,?,?)",
                           ((p,c,i,'"'*(16384 if i<146 else 8192)) for i in range(1,147)))
            previous=oracle(db)
            db.commit()
        # Revision increases by one without digit length change on the first
        # edit. Compute exact target from an independent canonical byte oracle.
        self.assertEqual(len(str(revision)),len(str(revision+1)))
        needed=STREAM-previous[0]
        self.assertTrue(1<needed<32766,needed)
        draft='"'*(needed//2)+("x" if needed%2 else "")
        self.assertLess(len(draft.encode()),16384)
        s.save_draft(p,c,revision,draft)
        self.assertEqual(self.observed(f)[0],STREAM)
        return s,p,c,draft,revision+1

    def test_policy_pin_lifetime_and_no_unselected_or_conflicting_owner(self):
        f=self.fixture()
        s=f.enable()
        self.assertEqual(f.pin.metadata_policy,POLICY)
        self.assertEqual(f.pin.mode,2)
        with self.assertRaises(AttributeError):f.pin.identity=replace(f.identity,metadata_policy=None)
        with self.assertRaises(security_control.SecurityDenied):
            host.FixturePin(f.identity,2,f.observe)
        foreign=replace(f.identity,metadata_policy=None)
        unselected=host.FixturePin(foreign,2,lambda:foreign)
        self.assert_hold(host.connect,f.path,must_exist=True,fixture=unselected,component="ledger")
        self.assert_hold(host.connect,f.path,must_exist=True)
        with self.assertRaises(security_control.SecurityDenied):
            with host.read_transaction(f.path,fixture=unselected):pass
        self.assertFalse(f.pin._failed)
        self.assertEqual(s.list_projects(),())
        with f.writer("ledger") as db:
            self.assertIs(db._fixture,f.pin)
            db.commit()

    def test_policy_no_adopt_existing_historical_schema2(self):
        f=self.fixture(False);f.enable()
        before=f.marker.read_bytes()
        foreign=replace(f.identity,metadata_policy=POLICY)
        self.assert_hold(host.FixturePin,foreign,1,lambda:foreign)
        self.assertEqual(f.marker.read_bytes(),before)
        self.assertEqual(f.store().list_projects(),())

    def test_aggregate_exact_plus_one_across_projects_verified_rollback(self):
        f=self.fixture()
        s,p,c=self.fill_aggregate(f)
        n=self.observed(f)
        self.assertEqual(n[1],TEXT)
        self.assertEqual(n[2],(2,2,256))
        self.assertLess(n[0],STREAM)
        self.assert_limit(f,s.save_draft,p[0],c[0],128,"x")
        self.assertEqual(s.read_conversation(p[0],c[0])[0].revision,128)

    def test_utf8_2_and_4_bytes_at_global_boundary(self):
        for text,width in (("ș",2),("😀",4)):
            f=self.fixture()
            s,p,c=self.fill_aggregate(f,minus=width)
            s.save_draft(p[0],c[0],128,text)
            n=self.observed(f)
            self.assertEqual(n[1],TEXT)
            self.assert_limit(f,s.save_draft,p[0],c[0],129,text+"x")
            self.assertEqual(s.read_conversation(p[0],c[0])[0].draft,text)

    def test_escape_and_supplementary_exact_canonical_hash(self):
        f=self.fixture()
        s,p,c=self.projects(f,1)
        content='"\\\nș😀'
        s.save_draft(p[0],c[0],0,content)
        n1=self.observed(f)
        self.assertEqual(n1[1],len(content.encode("utf-8")))
        self.assertIn(b"\\ud83d\\ude00",json.dumps(content,ensure_ascii=True).encode())
        s.append_message(p[0],c[0],1,content)
        n2=self.observed(f)
        self.assertEqual(n2[1],n1[1])
        self.assertEqual(s.read_conversation(p[0],c[0])[0].draft,"")
        with self.assertRaises(ScopeError):s.save_draft(p[0],c[0],2,"bad\x00")
        self.assertEqual(self.observed(f),n2)

    def test_stream_exact_cap_plus_one_before_commit(self):
        f=self.fixture()
        s,p,c,draft,rev=self.near_stream(f)
        self.assertEqual(self.observed(f)[0],STREAM)
        self.assertLess(self.observed(f)[1],TEXT)
        self.assert_limit(f,s.save_draft,p,c,rev,draft+"x")

    def test_revision_digit_growth_noop_rejected_at_exact_stream(self):
        f=self.fixture()
        s,p,c,draft,rev=self.near_stream(f,998)
        self.assertEqual(rev,999)
        self.assert_limit(f,s.save_draft,p,c,rev,draft)
        self.assertEqual(s.read_conversation(p,c)[0].revision,999)

    def test_draft_replacement_subtract_old_and_append_clears(self):
        f=self.fixture()
        s,p,c=self.fill_aggregate(f,minus=4)
        s.save_draft(p[0],c[0],128,"😀")
        self.assertEqual(self.observed(f)[1],TEXT)
        s.save_draft(p[0],c[0],129,"șș")  # same UTF-8 bytes
        self.assertEqual(self.observed(f)[1],TEXT)
        self.assert_limit(f,s.save_draft,p[0],c[0],130,"șșx")
        s.append_message(p[0],c[0],130,"😀")
        self.assertEqual(self.observed(f)[1],TEXT)
        self.assertEqual(s.read_conversation(p[0],c[0])[0].draft,"")
        s.save_draft(p[0],c[0],131,"")
        self.assertEqual(s.read_conversation(p[0],c[0])[0].revision,132)

    def test_projects32_empty_and_conversations16_global(self):
        f=self.fixture();s=f.enable()
        projects=[s.create_project("P"+str(i),"p"+str(i)).id for i in range(32)]
        self.assertEqual(self.observed(f)[2],(32,0,0))
        self.assert_limit(f,s.create_project,"One Too Many","overflow")
        for i in range(16):
            s.create_conversation(projects[i],"Empty")
        self.assertEqual(self.observed(f)[2],(32,16,0))
        self.assert_limit(f,s.create_conversation,projects[16],"Extra")
        self.assertEqual(self.observed(f)[1],0)

    def test_messages4096_exact_and_incompatible_plus_one(self):
        f=self.fixture();s=f.enable()
        p=s.create_project("Dense","dense").id
        c=[s.create_conversation(p,"C"+str(i)).id for i in range(16)]
        with f.writer("metadata",2) as db:
            for cid in c:
                db.execute("UPDATE conversations SET revision=256 WHERE id=?",(cid,))
                db.executemany("INSERT INTO conversation_messages VALUES(?,?,?,?)",
                               ((p,cid,i,"x") for i in range(1,257)))
            db.commit()
        self.assertEqual(self.observed(f)[2],(1,16,4096))
        # 4097 under sixteen conversations necessarily also violates the
        # inherited 256-per-conversation bound. Do not invent a feasible row.
        self.assert_limit(f,s.append_message,p,c[0],256,"x")
        self.assert_limit(f,s.create_conversation,p,"C16")

    def test_stream_counts_names_roots_and_empty_edit(self):
        f=self.fixture()
        s=f.enable()
        proof=Roots().verify("r")
        p=s.create_project("Étage","r").id
        c=s.create_conversation(p,"Țară").id
        before=self.observed(f)
        s.save_draft(p,c,0,"")
        after=self.observed(f)
        self.assertEqual(before[0],after[0])  # same revision digit width
        self.assertNotEqual(before[-1],after[-1])
        with f.writer("metadata") as db:
            db.execute("UPDATE projects SET name='Longer name'")
            db.execute("UPDATE projects SET root_path=?",(proof.canonical_path+"x"*200,))
            proposed=oracle(db)
            db.commit()
        observed=self.observed(f)
        self.assertEqual(proposed,observed)
        self.assertGreater(observed[0],after[0])

    def test_concurrent_cas_same_revision_one_winner(self):
        f=self.fixture()
        s,p,c=self.projects(f,1);p,c=p[0],c[0]
        barrier=threading.Barrier(2,timeout=3)
        def write(value):
            local=f.store()
            barrier.wait()
            try:return local.save_draft(p,c,0,value).draft
            except ScopeError as e:return e.code
        with ThreadPoolExecutor(2) as pool:
            outcomes=list(pool.map(write,("a","b")))
        self.assertEqual(sum(v in ("a","b") for v in outcomes),1)
        self.assertEqual(outcomes.count("CONFLICT"),1)
        self.assertEqual(s.read_conversation(p,c)[0].revision,1)
        self.assertFalse(f.pin._failed)

    def test_concurrent_projects_compete_for_last_global_conversation(self):
        f=self.fixture();s=f.enable()
        p=s.create_project("A","a").id;q=s.create_project("B","b").id
        for i in range(15):s.create_conversation(p,"C"+str(i))
        barrier=threading.Barrier(2,timeout=3)
        def write(pid):
            local=f.store()
            barrier.wait()
            try:return local.create_conversation(pid,"Last").id
            except ScopeError as e:return e.code
        with ThreadPoolExecutor(2) as pool:
            outcomes=list(pool.map(write,(p,q)))
        self.assertEqual(outcomes.count("LIMIT"),1)
        self.assertEqual(sum(len(x)==32 for x in outcomes),1)
        self.assertEqual(self.observed(f)[2],(2,16,0))
        self.assertFalse(f.pin._failed)

    def test_capacity_rollback_failure_poison_no_publication(self):
        f=self.fixture();s=f.enable()
        p=s.create_project("A","a").id
        for i in range(16):s.create_conversation(p,"C"+str(i))
        before=f.marker.read_bytes();rollback=host.HostConnection.rollback
        attempts=[]
        def fail(db):
            if db._component=="metadata" and db.in_transaction and db.total_changes:
                attempts.append(1)
                raise OSError("synthetic rollback unavailable")
            return rollback(db)
        with patch.object(host.HostConnection,"rollback",fail),patch.object(host,"write_anchor",wraps=host.write_anchor) as write:
            self.assert_hold(s.create_conversation,p,"Overflow")
            write.assert_not_called()
        self.assertEqual(attempts,[1])
        self.assertTrue(f.pin._failed)
        self.assertEqual(f.marker.read_bytes(),before)
        self.assert_hold(s.list_projects)

    def test_capacity_rejection_anchor_ambiguity_poison_never_repair(self):
        f=self.fixture();s=f.enable()
        p=s.create_project("A","a").id
        for i in range(16):s.create_conversation(p,"C"+str(i))
        actual=host.metadata_digest
        def tamper(db):
            try:return actual(db)
            except host._MetadataCapacity:
                f.marker.write_bytes(b"{}")
                raise
        with patch.object(host,"metadata_digest",tamper),patch.object(host,"write_anchor",wraps=host.write_anchor) as write:
            self.assert_hold(s.create_conversation,p,"Overflow")
            write.assert_not_called()
        self.assertTrue(f.pin._failed)
        self.assertEqual(f.marker.read_bytes(),b"{}")
        self.assert_hold(s.list_projects)

    def test_direct_sql_overflow_final_commit_guard_poison(self):
        f=self.fixture();s,p,c=self.fill_aggregate(f)
        before=f.marker.read_bytes();rows=f.rows()
        with patch.object(host,"write_anchor",wraps=host.write_anchor) as write:
            with f.writer("metadata",2) as db:
                db.execute("UPDATE conversations SET draft='x',revision=revision+1 WHERE id=?",(c[0],))
                self.assert_hold(db.commit)
            write.assert_not_called()
        self.assertEqual(f.marker.read_bytes(),before)
        self.assertEqual(f.rows(),rows)
        self.assertTrue(f.pin._failed)
        self.assert_hold(s.read_conversation,p[0],c[0])

    def test_direct_sql_escaped_text_within_utf8_cap_refused(self):
        f=self.fixture();s,p,c=self.projects(f,1);p,c=p[0],c[0]
        old=f.marker.read_bytes()
        with f.writer("metadata",2) as db:
            db.execute("UPDATE conversations SET revision=150")
            db.executemany("INSERT INTO conversation_messages VALUES(?,?,?,?)",
                           ((p,c,i,'"'*16384) for i in range(1,151)))
            value=oracle(db)
            self.assertLess(value[1],TEXT)
            self.assertGreater(value[0],STREAM)
            self.assert_hold(db.commit)
        self.assertTrue(f.pin._failed)
        self.assertEqual(f.marker.read_bytes(),old)

    def test_persisted_out_of_envelope_hold_not_reanchor(self):
        f=self.fixture();s,p,c=self.projects(f,1);p,c=p[0],c[0]
        old=f.marker.read_bytes()
        # Raw test-only tamper; malformed over-envelope is not expected LIMIT
        # at a normal mutation because admission cannot validate old state.
        with closing(sqlite3.connect(f.path)) as db,db:
            db.execute("UPDATE conversations SET revision=150")
            db.executemany("INSERT INTO conversation_messages VALUES(?,?,?,?)",
                           ((p,c,i,'"'*16384) for i in range(1,151)))
        self.assert_hold(s.read_conversation,p,c)
        self.assert_hold(s.save_draft,p,c,150,"")
        self.assertEqual(f.marker.read_bytes(),old)

    def test_legacy_and_bounded_digest_identical_same_rows(self):
        one=self.fixture(False)
        with host.read_transaction(one.path) as db:
            self.assertEqual(db._before,reference_v1(db,host.TABLES))
            self.assertEqual(one.marker.read_bytes(),json.dumps({"schema":1,"sha256":db._before},
                             sort_keys=True).encode("ascii"))
        other=self.fixture()
        for f in (one,other):
            f.enable()
            with f.writer("metadata") as db:
                db.execute("INSERT INTO projects VALUES(?,?,?,?,?)",("a"*32,"Name","path","key","identity"))
                db.execute("INSERT INTO conversations VALUES(?,?,?,?,?,?)",
                           ("b"*32,"a"*32,"Chat","chat",1,"ș"))
                db.execute("INSERT INTO conversation_messages VALUES(?,?,?,?)",("a"*32,"b"*32,1,"😀"))
                db.commit()
        self.assertEqual(self.observed(one),self.observed(other))
        self.assertEqual(one.pair(),other.pair())
        self.assertEqual(one.marker.read_bytes(),other.marker.read_bytes())

    def test_precheck_cost_and_exact_independent_final_guard(self):
        f=self.fixture()
        s,p,c=self.fill_aggregate(f,minus=1)
        actual=host.metadata_digest
        timings=[]
        def record(db):
            start=time.monotonic_ns()
            value=actual(db)
            timings.append((db._component,db.total_changes,(time.monotonic_ns()-start)/1e6))
            return value
        start=time.monotonic_ns()
        with patch.object(host,"metadata_digest",record):
            s.save_draft(p[0],c[0],128,"x")
        duration=(time.monotonic_ns()-start)/1e6
        changed=[ms for component,n,ms in timings if component=="metadata" and n]
        self.assertEqual(len(changed),2)
        self.assertEqual([x[0] for x in timings],["metadata"]*4+["read"]*2)
        self.assertEqual(self.observed(f)[1],TEXT)
        print("FIXTURE_TIMING 4194304 UTF8 bytes, 256 messages: precheck_ms=%.3f final_guard_ms=%.3f total_ms=%.3f"%
              (changed[0],changed[1],duration),flush=True)

    def test_malformed_precheck_is_hold_poison_not_capacity(self):
        f=self.fixture()
        s,p,c=self.projects(f,1);p,c=p[0],c[0]
        before=f.marker.read_bytes();rows=f.rows()
        actual=s._schema
        def corrupt(*args,**kwargs):
            result=actual(*args,**kwargs)
            if s._conn.total_changes:
                s._conn.execute("UPDATE conversations SET draft=x'ff'")
            return result
        with patch.object(s,"_schema",corrupt),patch.object(host,"write_anchor",wraps=host.write_anchor) as write:
            self.assert_hold(s.save_draft,p,c,0,"edit")
            write.assert_not_called()
        self.assertEqual(f.rows(),rows)
        self.assertEqual(f.marker.read_bytes(),before)
        self.assertTrue(f.pin._failed)

    def test_already_observed_latch_aborts_valid_edit_without_publication(self):
        f=self.fixture()
        s,p,c=self.projects(f,1);p,c=p[0],c[0]
        before=self.snapshot(f)
        f.latch.set()
        with patch.object(host,"write_anchor",wraps=host.write_anchor) as write:
            self.assert_hold(s.save_draft,p,c,0,"valid")
            write.assert_not_called()
        self.assertEqual(self.snapshot(f),before)
        self.assertFalse(f.pin._failed)

    def test_stop_marker_latch_independent_during_bounded_precheck(self):
        f=self.fixture();s,p,c=self.projects(f,1);p,c=p[0],c[0]
        for i in range(15):s.create_conversation(p,"Extra"+str(i))
        before=self.snapshot(f)
        entered=threading.Event();released=threading.Event()
        actual=host.metadata_digest
        def blocked(db):
            if db._component=="metadata" and db.in_transaction and db.total_changes:
                entered.set()
                if not released.wait(3):raise RuntimeError("barrier")
            return actual(db)
        def edit():
            try:return f.store().create_conversation(p,"Overflow")
            except ScopeError as e:return e.code
        with patch.object(host,"metadata_digest",blocked):
            with ThreadPoolExecutor(1) as pool:
                future=pool.submit(edit)
                try:
                    self.assertTrue(entered.wait(3))
                    self.assertFalse(future.done())
                    stop_signal.request(f.workspace)
                    f.latch.set()
                    self.assertTrue(stop_signal.requested(f.workspace))
                    self.assertEqual((f.workspace/stop_signal.NAME).read_bytes(),b"STOP\n")
                    # SQLite writer itself remains serialized, not a promised
                    # physical STOP deadline. Marker/latch did not wait.
                    with self.assertRaises(sqlite3.OperationalError):
                        with f.writer("ledger",.03):pass
                finally:released.set()
                self.assertEqual(future.result(timeout=3),"HOLD_DENIED")
        self.assertEqual(self.snapshot(f),before)
        self.assertFalse(f.pin._failed)
        self.assertTrue(s._busy.acquire(False))
        try:
            calls=[]
            def trace(db):
                calls.append(db._component)
                return actual(db)
            with patch.object(host,"metadata_digest",trace):
                with f.writer("ledger",2) as db:
                    db.execute("UPDATE control SET stopped=1")
                    db.commit()
            self.assertEqual(calls,["ledger","ledger","ledger","read","read"])
        finally:s._busy.release()
        self.assertTrue(stop_signal.requested(f.workspace))
        self.assertTrue(f.latch.is_set())
        with host.read_transaction(f.path,fixture=f.pin) as db:
            self.assertEqual(db.execute("SELECT stopped FROM control").fetchone(),(1,))
        self.assertEqual(s.read_conversation(p,c)[0].revision,0)


if __name__=="__main__":unittest.main()
