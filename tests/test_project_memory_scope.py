"""NZ434 actual disposable bounded project fixture plus one existing semantic
chunks DB. Independent approval oracle computes exact pins from fixture
inputs. Existing checked_record uses an explicit synthetic-only checked_text fixture
binding (actual contains_secret); legacy operator admission is mocked; no model, credential registry, listener or live root."""
from contextlib import contextmanager, closing
from dataclasses import replace
import hashlib
import json
import math
import os
from pathlib import Path
import sqlite3
import tempfile
import threading
import unittest
from unittest.mock import Mock, patch

import execution_authority as authority
import export_guard
import profile_guard
import project_memory_scope as pm
import project_native_transaction_owner as project_owner
import security_state as host
import semantic_memory as memory
import storage_paths
import stop_signal
from test_project_metadata_bounds import BoundedFixture
from test_project_metadata_integrity import Roots, fid

VERSION="project_memory_v1"
SPACE="fixture:project-vector:v1"
SRC="1"*32
OTHER="2"*32
QUERY="synthetic lookup ș"
Q=[2,0,0,0,0,0,0,0]
X=[1.0,0.0,0.0,0.0,0.0,0.0,0.0,0.0]
Y=[0.0,1.0,0.0,0.0,0.0,0.0,0.0,0.0]
SCHEMA="CREATE TABLE chunks (id TEXT, space TEXT, source TEXT, scope TEXT, content TEXT, vector TEXT, ts REAL, PRIMARY KEY(id,space))"


def canonical(value):
    return json.dumps(value,ensure_ascii=True,sort_keys=True,separators=(",",":"),allow_nan=False).encode("ascii")


def sha(raw):
    return hashlib.sha256(raw.encode("utf-8") if isinstance(raw,str) else raw).hexdigest()


def ref_chunk(project,source,ordinal,text,vector_raw=None,ts=1.0):
    raw=canonical(X).decode() if vector_raw is None else vector_raw
    content_sha=sha(text)
    cid=sha(canonical([VERSION,project,SPACE,source,ordinal,content_sha]))
    entry=pm.ApprovedChunk(cid,project,source,ordinal,content_sha,sha(raw),
                            len(text.encode("utf-8")),len(raw.encode("utf-8")),float(ts))
    return entry,(cid,SPACE,source,"project:v1:"+project,text,raw,float(ts))


def ref_inventory(entries):
    return sha(canonical([VERSION,SPACE,8,[[e.id,e.project_id,e.source_id,e.ordinal,e.content_sha256,
        e.vector_sha256,e.content_bytes,e.vector_bytes,e.timestamp] for e in entries]]))


def ref_query(p,query=QUERY,q=Q):
    norm=math.sqrt(sum(x*x for x in q));v=[x/norm for x in q]
    return sha(canonical([VERSION,p.approval_id,p.identity.generation,p.project_id,p.conversation_id,
        p.root_sha256,p.project_anchor_sha256,p.project_ledger_sha256,p.project_metadata_sha256,
        p.memory_file_sha256,p.inventory_sha256,SPACE,8,sha(query),sha(canonical(v))]))


class ToggleRoots(Roots):
    def __init__(self):self.missing=False
    def recheck(self,p):
        if self.missing:return "MISSING"
        return super().recheck(p)


class Owner(pm.ProjectMemoryFixtureOwner):
    def __init__(self,root,boundary):
        self.boundary=boundary
        self.f=BoundedFixture(root)
        self.f.enable()
        self.roots=ToggleRoots()
        self.store=project_owner.ProtectedFixtureStore(self.f.pin,self.roots,(self.roots.verify("excluded"),))
        self.p=self.store.create_project("Alpha","private-root-a").id
        self.q=self.store.create_project("Beta","private-root-b").id
        self.c=self.store.create_conversation(self.p,"Chat").id
        self.d=self.store.create_conversation(self.q,"Chat").id
        self.directory=self.f.profile/"semantic";self.directory.mkdir()
        profile_guard.acquire(self.directory)
        self.fd=profile_guard._HANDLES[str(self.directory)]
        self.path=self.directory/"memory.sqlite"
        with closing(sqlite3.connect(self.path)) as db,db:db.execute(SCHEMA)
        self.generation=sha("fixture:"+str(root))[:32]
        self.approved=None
        self.counter=0

    def project_store(self):return self.store
    def approved_permit(self):return self.approved
    def export_boundary(self):return self.boundary

    def observe(self):
        st=os.fstat(self.fd)
        return pm.MemoryFixtureIdentity(self.generation,self.f.observe(),fid(self.directory),fid(self.path),
                                    (self.fd,st.st_dev,st.st_ino,st.st_uid),os.getpid())

    def seed(self,rows):
        # Trusted fixture provisioning, no call to project adapter ingestion.
        with closing(sqlite3.connect(self.path)) as db,db:
            db.execute("DELETE FROM chunks")
            db.executemany("INSERT INTO chunks VALUES (?,?,?,?,?,?,?)",rows)

    def permit(self,project,entries,conversation=None,query=QUERY,q=Q):
        self.counter+=1
        with host.read_transaction(self.f.path,fixture=self.f.pin) as db:
            row=db.execute("SELECT root_key,root_identity FROM projects WHERE id=?",(project,)).fetchone()
            pair=db._before
        ordered=tuple(sorted(entries,key=lambda e:e.id))
        permit=pm.ProjectMemoryPermit(VERSION,sha("approval:"+str(self.counter))[:32],self.observe(),project,
            conversation,sha(canonical(list(row))) if row else "f"*64,sha(self.f.marker.read_bytes()),
            pair.ledger_sha256,pair.metadata_sha256,sha(self.path.read_bytes()),ref_inventory(ordered),
            SPACE,8,ordered,"0"*64)
        permit=replace(permit,query_sha256=ref_query(permit,query,q))
        self.approved=permit
        return permit

    def close(self):
        with profile_guard._LOCK:
            if profile_guard._HANDLES.get(str(self.directory))==self.fd:
                del profile_guard._HANDLES[str(self.directory)];os.close(self.fd)
        self.f.close()

    def state(self):
        return self.path.read_bytes(),self.f.path.read_bytes(),self.f.marker.read_bytes(),self.f.rows()


class ProjectMemoryTests(unittest.TestCase):
    @contextmanager
    def fixture(self):
        with tempfile.TemporaryDirectory(prefix="nz434-") as root:
            o=Owner(Path(root),self.boundary)
            try:yield o
            finally:o.close()
        host.retire_bounded_fixture(o.f.pin)

    def setUp(self):
        self.boundary=pm.FixtureExportBoundary()
        self.enterContext(patch.object(export_guard,"checked_text",self.boundary.checked_text))
        # Spy only after the actual checked_record plus pure synthetic
        # contains_secret check succeeds. Fault injection cannot approve data.
        self.export=Mock(side_effect=lambda text:text)
        real_guard=pm._guard_record
        def observed(value,boundary):
            real_guard(value,boundary)
            self.export(json.dumps(value,ensure_ascii=False,allow_nan=False))
        self.enterContext(patch.object(pm,"_guard_record",side_effect=observed))
        self.embed=self.enterContext(patch.object(memory,"embed_local",side_effect=AssertionError("real embed")))
        self.network=self.enterContext(patch.object(memory,"urlopen",side_effect=AssertionError("network")))
        self.session=self.enterContext(patch.object(authority,"operator_session",side_effect=AssertionError("operator session")))
        self.root=self.enterContext(patch.object(storage_paths,"user_data_root",side_effect=AssertionError("live profile")))
        self.workspace=self.enterContext(patch.object(storage_paths,"workspace_data",side_effect=AssertionError("live workspace")))
        self.latch=threading.Event()
        self.enterContext(patch.object(authority,"_STOP",self.latch))

    def tearDown(self):
        for spy in (self.embed,self.network,self.session,self.root,self.workspace):spy.assert_not_called()

    def search(self,o,p,query=QUERY,q=None,k=5):
        return pm.project_memory_search(o,p,query,list(Q) if q is None else q,k)

    def hold(self,result,reason=None):
        self.assertIs(type(result),pm.MemoryHold)
        self.assertTrue(result.reason.startswith("HOLD_"))
        if reason:self.assertEqual(result.reason,reason)

    def fixture_rows(self,o):
        a,ar=ref_chunk(o.p,SRC,0,"same approved text")
        b,br=ref_chunk(o.p,SRC,1,"tie selected")
        low,lr=ref_chunk(o.p,OTHER,0,"low",canonical(Y).decode())
        foreign,fr=ref_chunk(o.q,SRC,0,"same approved text")
        hidden,hr=ref_chunk(o.q,OTHER,1,"FOREIGN_PRIVATE_SENTINEL")
        o.seed([hr,br,fr,lr,ar])
        return (a,b,low),(foreign,hidden)

    def test_A1_two_projects_identical_source_text_distinct_identity_and_ties(self):
        with self.fixture() as o:
            entries,other=self.fixture_rows(o)
            self.assertNotEqual(entries[0].id,other[0].id)
            p=o.permit(o.p,entries,o.c);before=o.state()
            hits=self.search(o,p,k=3)
            self.assertIs(type(hits),tuple)
            self.assertEqual([h.id for h in hits],sorted([entries[0].id,entries[1].id])+[entries[2].id])
            self.assertEqual([h.score for h in hits],[1.0,1.0,0.0])
            self.assertEqual(self.search(o,p,k=3),hits)
            self.assertTrue(all(h.space==SPACE for h in hits))
            self.assertNotIn("FOREIGN_PRIVATE_SENTINEL",repr(hits))
            self.assertEqual(o.state(),before)
            q=o.permit(o.q,other,o.d)
            self.assertEqual(set(h.id for h in self.search(o,q)),set(e.id for e in other))

    def test_A1_sql_content_projection_only_exact_scope_space_and_readonly(self):
        with self.fixture() as o:
            entries,_=self.fixture_rows(o);p=o.permit(o.p,entries)
            real=sqlite3.connect;sql=[];opened=[]
            def trace(path,*args,**kw):
                db=real(path,*args,**kw)
                if "memory.sqlite" in str(path):
                    opened.append(str(path));db.set_trace_callback(sql.append)
                return db
            with patch.object(sqlite3,"connect",trace):
                hits=self.search(o,p)
            self.assertEqual(len(hits),3)
            self.assertEqual(len(opened),1);self.assertIn("?mode=ro",opened[0])
            content_sql=[s for s in sql if s.startswith("SELECT id,source,content,vector")]
            self.assertEqual(len(content_sql),1)
            self.assertIn("scope='project:v1:"+o.p+"'",content_sql[0])
            self.assertIn("space='"+SPACE+"'",content_sql[0])
            self.assertNotIn(o.q,content_sql[0])
            self.assertIn("LIMIT 129",content_sql[0])
            self.assertTrue(any("LIMIT 257" in s and "length(CAST(content AS BLOB))" in s for s in sql))

    def test_A2_forged_permit_query_source_and_conversation_deny_before_memory(self):
        with self.fixture() as o:
            entries,_=self.fixture_rows(o);p=o.permit(o.p,entries,o.c)
            bad=replace(p,project_id=o.q)
            inventory=(replace(entries[0],source_id=OTHER),)+tuple(entries[1:])
            with patch.object(pm,"_memory_path",side_effect=AssertionError("memory path touched")) as path:
                for supplied,query in ((bad,QUERY),(p,QUERY+" changed"),
                    (replace(p,inventory=inventory),QUERY),(replace(p,approval_id="a"*32),QUERY)):
                    self.hold(self.search(o,supplied,query=query))
                cross=o.permit(o.p,entries,o.d)
                self.hold(self.search(o,cross))
                unknown=o.permit("a"*32,())
                self.hold(self.search(o,unknown))
                path.assert_not_called()

    def test_A2_root_missing_anchor_drift_and_wrong_root_pin_deny_before_memory(self):
        with self.fixture() as o:
            entries,_=self.fixture_rows(o);p=o.permit(o.p,entries)
            with patch.object(pm,"_memory_path",side_effect=AssertionError("memory path touched")) as path:
                o.roots.missing=True;self.hold(self.search(o,p));o.roots.missing=False
                wrong=replace(p,root_sha256="b"*64);wrong=replace(wrong,query_sha256=ref_query(wrong));o.approved=wrong
                self.hold(self.search(o,wrong),"HOLD_PROJECT")
                p=o.permit(o.p,entries)
                o.store.save_draft(o.p,o.c,0,"changed checkpoint")
                self.hold(self.search(o,p),"HOLD_PROJECT")
                path.assert_not_called()

    def test_A2_mode_and_identity_owner_refused_no_favorable_boolean(self):
        with self.fixture() as o:
            entries,_=self.fixture_rows(o);p=o.permit(o.p,entries)
            with patch.object(pm,"_memory_path",side_effect=AssertionError("memory path touched")) as path:
                self.hold(self.search(object(),p),"HOLD_OWNER")
                identity=replace(p.identity,owner_pid=0)
                bad=replace(p,identity=identity);bad=replace(bad,query_sha256=ref_query(bad));o.approved=bad
                self.hold(self.search(o,bad),"HOLD_OWNER")
                path.assert_not_called()

    def test_A3_legacy_global_and_12hex_actual_ingest_rank_status_delete_reserved_hidden(self):
        with self.fixture() as o:
            entries,_=self.fixture_rows(o)
            before_reserved=[]
            with closing(sqlite3.connect(o.path)) as db:before_reserved=db.execute("SELECT * FROM chunks ORDER BY id").fetchall()
            embed=lambda batch:[[2.0,0.0] for _ in batch]
            with patch.object(memory,"root",return_value=o.directory),patch.object(authority,"operator_configuration",side_effect=lambda f:f()) as config:
                self.assertEqual(memory.add("global synthetic","global text",embed=embed)["chunks"],1)
                self.assertEqual(memory.add("local synthetic","local text",scope="a"*12,embed=embed)["chunks"],1)
                self.assertEqual(memory.search("query",embed=embed)[0]["text"],"global text")
                self.assertEqual(memory.search("query",scope="a"*12,embed=embed)[0]["text"],"local text")
                indexes=memory.status()["indexes"]
                self.assertEqual({(v["scope"],v["chunks"]) for v in indexes},{("global",1),("a"*12,1)})
                self.assertEqual(memory.delete("global synthetic"),1)
                self.assertEqual(memory.delete("local synthetic",scope="a"*12),1)
                self.assertEqual(config.call_count,2)
            with closing(sqlite3.connect(o.path)) as db:self.assertEqual(db.execute("SELECT * FROM chunks ORDER BY id").fetchall(),before_reserved)

    def test_A3_reserved_legacy_calls_refuse_before_db_embed_or_operator(self):
        special="project:v1:"+"a"*32
        with patch.object(memory,"db",side_effect=AssertionError("DB touched")) as db,patch.object(authority,"operator_configuration") as config:
            for scope in (special,"project:v1:malformed",special.encode("ascii")):
                with self.assertRaisesRegex(ValueError,"Reserved project scope"):memory.search("q",scope=scope)
                with self.assertRaisesRegex(ValueError,"Reserved project scope"):memory.delete(SRC,scope=scope)
                with self.assertRaisesRegex(ValueError,"Reserved project scope"):memory.add(SRC,"x",scope=scope,authorized=True)
            db.assert_not_called();config.assert_not_called()

    def test_A4_verified_empty_scope_not_fallback_to_neighbor_or_legacy(self):
        with self.fixture() as o:
            _,foreign=ref_chunk(o.q,SRC,0,"foreign")
            legacy=("f"*64,SPACE,"legacy","global","global distractor",canonical(X).decode(),1.0)
            o.seed([foreign,legacy])
            p=o.permit(o.p,())
            self.assertEqual(self.search(o,p),())
            self.hold(self.search(o,p,q=[1,0]),"HOLD_VECTOR")
            for bad in ([0]*8,[True]+[0]*7,[float("nan")]+[0]*7,[float("inf")]+[0]*7):
                self.hold(self.search(o,p,q=bad),"HOLD_VECTOR")

    def test_A4_invalid_stored_vectors_fail_closed_not_skip(self):
        with self.fixture() as o:
            good,gr=ref_chunk(o.p,SRC,0,"valid")
            vectors=("[1,0]","[0,0,0,0,0,0,0,0]","[true,0,0,0,0,0,0,0]",
                     "[NaN,0,0,0,0,0,0,0]","[Infinity,0,0,0,0,0,0,0]","[2,0,0,0,0,0,0,0]","broken")
            for v in vectors:
                with self.subTest(vector=v):
                    bad,br=ref_chunk(o.p,OTHER,1,"bad vector",v)
                    o.seed([gr,br]);permit=o.permit(o.p,(good,bad))
                    self.hold(self.search(o,permit),"HOLD_VECTOR")

    def test_A4_exact_return_context_and_overflow_no_truncation(self):
        with self.fixture() as o:
            a,ar=ref_chunk(o.p,SRC,0,"ș"*2048)
            b,br=ref_chunk(o.p,SRC,1,"x"*4096)
            c,cr=ref_chunk(o.p,SRC,2,"z")
            o.seed([ar,br,cr]);p=o.permit(o.p,(a,b,c))
            self.hold(self.search(o,p,k=3),"HOLD_LIMIT")
            o.seed([ar,br]);p=o.permit(o.p,(a,b))
            self.assertEqual(sum(len(h.text.encode("utf-8")) for h in self.search(o,p,k=2)),8192)
            for k in (0,9,True):self.hold(self.search(o,p,k=k))

    def test_A4_row_cap_exact_and_129th_rejected_before_selected_content(self):
        with self.fixture() as o:
            entries=[];rows=[]
            for n in range(128):
                e,r=ref_chunk(o.p,SRC,n,"text "+str(n));entries.append(e);rows.append(r)
            o.seed(rows);p=o.permit(o.p,entries)
            self.assertEqual(len(self.search(o,p,k=8)),8)
            _,extra=ref_chunk(o.p,OTHER,0,"extra")
            o.seed(rows+[extra]);p=o.permit(o.p,entries)
            with patch.object(pm,"_selected",side_effect=AssertionError("content read")) as selected:
                self.hold(self.search(o,p),"HOLD_LIMIT");selected.assert_not_called()

    def test_A4_total_257_and_oversize_payload_refused(self):
        with self.fixture() as o:
            a=[];rows=[]
            for p in (o.p,o.q):
                for i in range(128):
                    e,r=ref_chunk(p,SRC,i,"x")
                    if p==o.p:a.append(e)
                    rows.append(r)
            rows.append(("f"*64,SPACE,"legacy","global","x",canonical(X).decode(),1.0))
            o.seed(rows);p=o.permit(o.p,a)
            self.hold(self.search(o,p),"HOLD_LIMIT")
            e,r=ref_chunk(o.p,SRC,0,"x"*4097)
            o.seed([r]);p=o.permit(o.p,(e,))
            self.hold(self.search(o,p))
            e,r=ref_chunk(o.p,SRC,0,"x"," "*1025)
            o.seed([r]);p=o.permit(o.p,(e,))
            self.hold(self.search(o,p))

    def test_A5_changed_content_and_vector_with_fresh_file_pin_still_not_approved(self):
        with self.fixture() as o:
            entries,_=self.fixture_rows(o);p=o.permit(o.p,entries)
            eid=entries[0].id
            with closing(sqlite3.connect(o.path)) as db,db:
                db.execute("UPDATE chunks SET content=? WHERE id=?",("x"*entries[0].content_bytes,eid))
            self.hold(self.search(o,p),"HOLD_INVENTORY")
            p=o.permit(o.p,entries)
            self.hold(self.search(o,p),"HOLD_INVENTORY")
            _,r=ref_chunk(o.p,SRC,0,"same approved text")
            o.seed([r]);e=entries[0]
            modified=canonical(Y).decode()
            self.assertEqual(len(modified.encode()),e.vector_bytes)
            with closing(sqlite3.connect(o.path)) as db,db:db.execute("UPDATE chunks SET vector=? WHERE id=?",(modified,e.id))
            p=o.permit(o.p,(e,));self.hold(self.search(o,p),"HOLD_INVENTORY")

    def test_A5_metadata_changed_source_id_and_inventory_missing_before_content(self):
        with self.fixture() as o:
            entries,_=self.fixture_rows(o)
            with closing(sqlite3.connect(o.path)) as db,db:db.execute("UPDATE chunks SET source=? WHERE id=?",("3"*32,entries[0].id))
            p=o.permit(o.p,entries)
            with patch.object(pm,"_selected",side_effect=AssertionError("content read")) as selected:
                self.hold(self.search(o,p),"HOLD_INVENTORY")
                selected.assert_not_called()

    def test_A5_database_replacement_and_schema_trigger_refused(self):
        with self.fixture() as o:
            entries,_=self.fixture_rows(o);p=o.permit(o.p,entries)
            copy=o.directory/"replacement.sqlite";copy.write_bytes(o.path.read_bytes());os.replace(copy,o.path)
            self.hold(self.search(o,p))
            with closing(sqlite3.connect(o.path)) as db,db:
                db.execute("CREATE TRIGGER unexpected AFTER INSERT ON chunks BEGIN SELECT 1; END")
            p=o.permit(o.p,entries)
            self.hold(self.search(o,p),"HOLD_SCHEMA")

    def test_A5_drift_during_export_guard_discards_before_release(self):
        with self.fixture() as o:
            entries,_=self.fixture_rows(o);p=o.permit(o.p,entries)
            def change(text):
                value=json.loads(text)
                if isinstance(value,list):
                    with closing(sqlite3.connect(o.path)) as db,db:db.execute("UPDATE chunks SET ts=ts+1")
                return text
            self.export.side_effect=change
            self.hold(self.search(o,p),"HOLD_INVENTORY")

    def test_A6_stop_before_lookup_and_late_stop_in_export_guard(self):
        with self.fixture() as o:
            entries,_=self.fixture_rows(o);p=o.permit(o.p,entries)
            self.latch.set()
            with patch.object(pm,"_memory_path",side_effect=AssertionError("memory touched")) as path:
                self.hold(self.search(o,p),"HOLD_STOP");path.assert_not_called()
            self.latch.clear()
            def late(text):
                if isinstance(json.loads(text),list):self.latch.set()
                return text
            self.export.side_effect=late
            self.hold(self.search(o,p),"HOLD_STOP")
            self.assertTrue(self.latch.is_set())

    def test_A6_export_guard_input_and_output_rejection_no_sensitive_echo(self):
        with self.fixture() as o:
            e,r=ref_chunk(o.p,SRC,0,"SENSITIVE_FIXTURE_SENTINEL")
            o.seed([r]);p=o.permit(o.p,(e,),query="SYNTHETIC_KNOWN_SECRET")
            with patch.object(pm,"_memory_path",side_effect=AssertionError("memory touched")) as path:
                result=self.search(o,p,query="SYNTHETIC_KNOWN_SECRET")
                self.hold(result,"HOLD_EXPORT");path.assert_not_called()
            p=o.permit(o.p,(e,))
            result=self.search(o,p);self.hold(result,"HOLD_EXPORT")
            self.assertNotIn("SENSITIVE_FIXTURE_SENTINEL",repr(result))

    def test_A6_unbound_export_cannot_consult_live_registry(self):
        with self.fixture() as o:
            entries,_=self.fixture_rows(o);p=o.permit(o.p,entries)
            with patch.object(export_guard,"checked_text",side_effect=AssertionError("live registry")) as live, \
                 patch.object(pm,"_memory_path",side_effect=AssertionError("memory path")) as path:
                self.hold(self.search(o,p),"HOLD_EXPORT")
                live.assert_not_called();path.assert_not_called()

    def test_A7_no_legacy_db_open_embedding_provider_or_mutation_and_guard_exact(self):
        with self.fixture() as o:
            entries,_=self.fixture_rows(o);p=o.permit(o.p,entries);before=o.state()
            self.export.reset_mock()
            with patch.object(memory,"db",side_effect=AssertionError("legacy DB")) as legacy, \
                 patch.object(host,"connect",side_effect=AssertionError("project writer")) as writer:
                result=self.search(o,p)
                self.assertEqual(len(result),3)
                legacy.assert_not_called();writer.assert_not_called()
            self.assertEqual(o.state(),before)
            self.assertEqual(self.export.call_count,3)
            input_checked=json.loads(self.export.call_args_list[0].args[0])
            output_checked=json.loads(self.export.call_args_list[2].args[0])
            self.assertEqual(input_checked["query"],QUERY)
            self.assertEqual([x["id"] for x in output_checked],[h.id for h in result])
            self.assertNotIn("FOREIGN_PRIVATE_SENTINEL",str(output_checked))
            self.assertTrue(all(set(x)=={"id","source","text","score","space"} for x in output_checked))
            self.assertEqual(len(json.loads(self.export.call_args_list[1].args[0])["approved_sources"]),3)

    def test_A4_entire_selected_inventory_validates_before_scoring(self):
        with self.fixture() as o:
            good,gr=ref_chunk(o.p,SRC,0,"good")
            bad,br=ref_chunk(o.p,OTHER,1,"bad","[0,0,0,0,0,0,0,0]")
            o.seed([gr,br]);permit=o.permit(o.p,(good,bad))
            with patch.object(memory,"dot_product",side_effect=AssertionError("premature score")) as score:
                self.hold(self.search(o,permit),"HOLD_VECTOR");score.assert_not_called()

    def test_A5_semantic_change_during_final_project_recheck_is_detected(self):
        with self.fixture() as o:
            entries,_=self.fixture_rows(o);p=o.permit(o.p,entries)
            real=pm._project_check;calls=[]
            def drift(store,permit):
                result=real(store,permit);calls.append(True)
                if len(calls)==3:
                    with closing(sqlite3.connect(o.path)) as db,db:db.execute("UPDATE chunks SET ts=ts+1")
                return result
            with patch.object(pm,"_project_check",drift):
                self.hold(self.search(o,p),"HOLD_INVENTORY")
            self.assertEqual(len(calls),3)

    def test_A4_query_exact_utf8_bound_and_vector_json_exact_cap(self):
        with self.fixture() as o:
            query="ș"*1024
            raw=canonical(X).decode();raw+=" "*(1024-len(raw.encode("utf-8")))
            e,r=ref_chunk(o.p,SRC,0,"text",raw);o.seed([r])
            p=o.permit(o.p,(e,),query=query)
            self.assertEqual(len(self.search(o,p,query=query)),1)
            too_long=query+"x";p=o.permit(o.p,(e,),query=too_long)
            with patch.object(pm,"_memory_path",side_effect=AssertionError("memory touched")) as path:
                self.hold(self.search(o,p,query=too_long),"HOLD_LIMIT");path.assert_not_called()

    def test_A4_exact_two_projects_256_chunks_and_512KiB_each(self):
        with self.fixture() as o:
            rows=[];entries=[]
            for pid in (o.p,o.q):
                for i in range(128):
                    e,r=ref_chunk(pid,SRC,i,"x"*4096);rows.append(r)
                    if pid==o.p:entries.append(e)
            o.seed(rows)
            p=o.permit(o.p,entries)
            self.assertEqual(len(self.search(o,p,k=1)[0].text.encode()),4096)
            o.store.create_project("Third","third-root")
            p=o.permit(o.p,entries)
            with patch.object(pm,"_memory_path",side_effect=AssertionError("memory touched")) as path:
                self.hold(self.search(o,p),"HOLD_LIMIT");path.assert_not_called()

    def test_A4_oversize_database_refused_before_sql_open(self):
        with self.fixture() as o:
            e,r=ref_chunk(o.p,SRC,0,"x");o.seed([r])
            with o.path.open("r+b") as out:
                out.seek(8*1024*1024);out.write(b"X")
            p=o.permit(o.p,(e,))
            real=sqlite3.connect
            mem_calls=[]
            def trace(path,*args,**kw):
                if "memory.sqlite" in str(path):mem_calls.append(path)
                return real(path,*args,**kw)
            with patch.object(sqlite3,"connect",trace):
                self.hold(self.search(o,p),"HOLD_IDENTITY")
            self.assertEqual(mem_calls,[])

    def test_A3_legacy_status_filters_reserved_blob_alias_and_null_legacy(self):
        with self.fixture() as o:
            e,r=ref_chunk(o.p,SRC,0,"reserved")
            alias=("a"*64,SPACE,SRC,("project:v1:"+o.p).encode(),"reserved alias",canonical(X).decode(),1.0)
            null=("b"*64,"legacy",SRC,None,"historical null",canonical(X).decode(),1.0)
            o.seed([r,alias,null])
            with patch.object(memory,"root",return_value=o.directory):
                self.assertEqual(memory.status()["indexes"],[{"space":"legacy","scope":None,"chunks":1}])
                with self.assertRaisesRegex(ValueError,"Reserved project scope"):
                    memory.search("x",scope=alias[3])

    def test_A6_sticky_fixture_marker_refusal_before_memory(self):
        with self.fixture() as o:
            entries,_=self.fixture_rows(o);p=o.permit(o.p,entries)
            stop_signal.request(o.f.workspace)
            with patch.object(pm,"_memory_path",side_effect=AssertionError("memory touched")) as path:
                self.hold(self.search(o,p),"HOLD_STOP");path.assert_not_called()
            self.assertTrue(stop_signal.requested(o.f.workspace))
