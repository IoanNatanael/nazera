"""Actual isolated P origin/append/readback, independent literal row oracle."""
from contextlib import contextmanager, closing
from dataclasses import replace
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import time
import uuid
from unittest.mock import patch

import profile_guard
import project_selected_source_ingestion as lane
import project_file_source_packet as source
import project_memory_scope as pm
import test_project_file_source_packet as prior
from test_project_memory_scope import SCHEMA, canonical, sha, ref_chunk, ref_inventory, ref_query, X, Y, QUERY, Q

def fresh_id():return uuid.uuid4().hex
def expiry():return time.monotonic_ns()+90_000_000_000
def fid(p):
    s=p.lstat();return (s.st_dev,s.st_ino,s.st_uid)
def meta(rows):
    return tuple(sorted(((cid,space,sid,scope,"text",len(text.encode()),"text",len(vec.encode()),ts)
                         for cid,space,sid,scope,text,vec,ts in rows),key=lambda r:(r[3],r[1],r[0])))
def md(rows):return sha(canonical(["selected-source-ingestion-metadata-v1",rows]))
def logical(rows):return sha(canonical(sorted(rows)))

class Origin(lane.OriginOwner):
    def __init__(self,f,db,fd):
        self.f=f;self.db=db;self.fd=fd;self.permit=None
    def approved_origin(self):return self.permit
    def observe_origin(self):return replace(self.permit)
    def observe_identity(self):
        st=os.fstat(self.fd)
        return pm.MemoryFixtureIdentity(self.f.generation,self.f.f.observe(),fid(self.db.parent),fid(self.db),
                                       (self.fd,st.st_dev,st.st_ino,st.st_uid),os.getpid())
    def observe_other_fixture(self):
        # Independent trusted synthetic provisioner only; bounded metadata,
        # no content. Directory size/times may change with owned journal.
        records=[];total=0
        # Actual expected disposable TMPDIR has only this owned fixture.
        # No additional native-SQLite temp file observed at boundaries.
        with os.scandir(self.f.base.parent) as siblings:
            names=[]
            for e in siblings:
                names.append(e.name)
                if len(names)>1:raise ValueError("unexpected scratch entry")
        if names!=[self.f.base.name]:raise ValueError("fixture custody")
        stack=[(self.f.base,0)]
        while stack:
            parent,depth=stack.pop()
            if depth>6:raise ValueError("fixture depth")
            with os.scandir(parent) as scan:
                for i,entry in enumerate(scan):
                    if i>=128 or len(records)>=512:raise ValueError("fixture bound")
                    p=Path(entry.path)
                    if p in (self.db,self.db.with_name("memory.sqlite-journal")):continue
                    st=entry.stat(follow_symlinks=False)
                    if entry.is_symlink():raise ValueError("fixture link")
                    if entry.is_dir(follow_symlinks=False):
                        size=0;stack.append((p,depth+1))
                    elif entry.is_file(follow_symlinks=False) and st.st_nlink==1:
                        size=st.st_size;total+=size
                    else:raise ValueError("fixture type")
                    records.append((p.relative_to(self.f.base).as_posix(),st.st_dev,st.st_ino,st.st_uid,st.st_mode,size))
        return total,sha(canonical(sorted(records)))

class Append(lane.AppendIssuer):
    def __init__(self):self.approval=None
    def approved_append(self):return self.approval
    def observe_append(self):return replace(self.approval)

class Reader(lane.ReadOwner):
    def __init__(self):self.permit=None
    def observe_read_owner(self):return replace(self.permit)

class ReaderIssuer(lane.ReadIssuer):
    def __init__(self):self.permit=None
    def approved_read(self):return self.permit
    def observe_read(self):return replace(self.permit)

class Auditor(lane.ParityOwner):
    def __init__(self,db,p,expected):
        self.db=db;self.p=p;self.expected=expected
        self.before=self.read(expected);self.proof=None
    def read(self,expected=None):
        before=sha(self.db.read_bytes());identity=fid(self.db)
        with closing(sqlite3.connect(self.db.as_uri()+"?mode=ro",uri=True,isolation_level=None)) as db:
            db.execute("PRAGMA query_only=ON");db.execute("PRAGMA trusted_schema=OFF")
            db.execute("BEGIN")
            assert db.execute("PRAGMA query_only").fetchone()==(1,)
            assert db.execute("SELECT type,name,tbl_name,sql FROM sqlite_schema LIMIT 3").fetchall()==[
                ("table","chunks","chunks",SCHEMA),("index","sqlite_autoindex_chunks_1","chunks",None)]
            observed=tuple(db.execute("SELECT id,space,source,scope,typeof(content),length(CAST(content AS BLOB)),typeof(vector),length(CAST(vector AS BLOB)),ts FROM chunks ORDER BY scope COLLATE BINARY,space COLLATE BINARY,id COLLATE BINARY LIMIT 257"))
            assert len(observed)<=256
            assert all(r[4]=="text" and 1<=r[5]<=4096 and r[6]=="text" and 1<=r[7]<=1024 for r in observed)
            if expected is not None:assert observed==meta(expected)
            rows=db.execute("SELECT id,space,source,scope,content,vector,ts FROM chunks ORDER BY id,space LIMIT 257").fetchall()
            assert meta(rows)==observed
            db.rollback();assert not db.in_transaction
        assert sha(self.db.read_bytes())==before and fid(self.db)==identity
        return tuple(sorted(rows))
    def approve(self,commit,added):
        assert sha(self.db.read_bytes())==commit.memory_sha256
        actual=self.read((*self.before,*added))
        assert actual==tuple(sorted((*self.before,*added)))
        def partitions(rows,oldids=None):
            selected=[r for r in rows if r[3]=="project:v1:"+self.p and (oldids is None or r[0] in oldids)]
            peer=[r for r in rows if r[3].startswith("project:v1:") and r[3]!="project:v1:"+self.p]
            legacy=[r for r in rows if not r[3].startswith("project:v1:")]
            return tuple(map(logical,(selected,peer,legacy)))
        before=partitions(self.before);after=partitions(actual,{r[0] for r in self.before})
        assert before==after
        self.proof=lane.ParityWitness(commit,*before,*after)
        return self.proof
    def observed_parity(self):return self.proof

class IngestionTests(prior.PacketTests):
    @contextmanager
    def prepared(self,raw,relative="",peer=False,*,schema=SCHEMA,seed=True,bulk=None,collision=None,padded=False):
        with self.fixture() as f:
            directory=f.f.profile/"semantic";directory.mkdir()
            profile_guard.acquire(directory);fd=profile_guard._HANDLES[str(directory)]
            db=directory/"memory.sqlite"
            try:
                # The only provisioned semantic DB, before independent source approval.
                with closing(sqlite3.connect(db)) as conn,conn:
                    if padded:conn.execute("PRAGMA auto_vacuum=NONE")
                    conn.execute(schema)
                    if padded:
                        # Actual 8 MiB existing DB, using trusted fixture
                        # provisioning only. Fill/free pages before approval.
                        conn.execute("INSERT INTO chunks VALUES (?,?,?,?,?,?,?)",
                            ("a"*64,"legacy","seed","global","x"*(8*1024*1024-20096),"[]",1.0))
                        conn.execute("DELETE FROM chunks")
                if padded:
                    assert db.stat().st_size==8*1024*1024,db.stat().st_size
                path,args,wire=self.packet_args(f,"source.md",raw,relative,peer=peer)
                issuer,approval,p,c,rev,rel,name=args
                old,oldrow=ref_chunk(p,"1"*32,0,"prior selected",canonical(Y).decode())
                foreign,foreignrow=ref_chunk(f.p if peer else f.q,approval.source_id,0,"foreign distractor",canonical(X).decode())
                legacy=("f"*64,"legacy","legacy","global","legacy distractor",canonical(X).decode(),1.0)
                rows=(oldrow,foreignrow,legacy) if seed else ()
                inventory=(old,) if seed else ()
                if bulk is not None:
                    left,right,width=bulk
                    a_rows=[];other_rows=[];selected=[]
                    for i in range(left):
                        e,r=ref_chunk(p,"1"*32,i,"x"*width);selected.append(e);a_rows.append(r)
                    for i in range(right):
                        _,r=ref_chunk(f.p if peer else f.q,"2"*32,i,"y"*width);other_rows.append(r)
                    inventory=tuple(sorted(selected,key=lambda e:e.id))
                    rows=tuple((*a_rows,*other_rows,legacy))
                if collision=="source":
                    e,r=ref_chunk(p,approval.source_id,1,"prior source distinct ordinal")
                    inventory=tuple(sorted((*inventory,e),key=lambda e:e.id));rows=(*rows,r)
                if collision=="global":
                    ch=json.loads(wire)["chunks"][0]
                    _,r=ref_chunk(p,approval.source_id,0,ch["text"])
                    rows=(*rows,(r[0],r[1],"legacy","global","global collision",r[5],r[6]))
                if rows:
                    with closing(sqlite3.connect(db)) as conn,conn:
                        conn.executemany("INSERT INTO chunks VALUES (?,?,?,?,?,?,?)",rows)
                own=Origin(f,db,fd)
                other,other_sha=own.observe_other_fixture()
                b=lane.SourceIngestionBinding(own,approval,own.observe_identity(),fresh_id(),other,other_sha,expiry())
                permit=lane.OriginPermit(fresh_id(),b,sha(db.read_bytes()),inventory,ref_inventory(inventory),meta(rows),md(meta(rows)),expiry())
                own.permit=permit
                auditor=Auditor(db,p,rows)
                yield f,path,args,wire,b,db,auditor
            finally:
                with profile_guard._LOCK:
                    if profile_guard._HANDLES.get(str(directory))==fd:
                        del profile_guard._HANDLES[str(directory)];os.close(fd)

    def capture(self,b,args):
        return lane.capture_selected_source(b,b.origin_owner,*args)

    def approve(self,b,w,wire,*,vectors=None):
        d=b.source_approval.file_approval.directory_approval
        chunks=json.loads(wire)["chunks"]
        vs=tuple((2,0,0,0,0,0,0,0) if i<2 else (0,3,0,0,0,0,0,0) for i in range(len(chunks))) if vectors is None else vectors
        entries=[];rows=[];values=[]
        for i,(ch,v) in enumerate(zip(chunks,vs)):
            # Independent literal expected axes (not lane or semantic normalization).
            expected=Y if v[1] else X
            e,r=ref_chunk(d.project_id,w.packet.source_id,i,ch["text"],canonical(expected).decode(),float(i+1))
            entries.append(e);rows.append(r)
            values.append([e.id,e.project_id,e.source_id,e.ordinal,e.content_sha256,e.vector_sha256,
                           e.content_bytes,e.vector_bytes,e.timestamp,ch["start_byte"],ch["end_byte"],sha(canonical(v))])
        pre=w.permit.inventory
        after=tuple(sorted((*pre,*entries),key=lambda e:e.id))
        full=tuple(sorted((*w.permit.metadata,*meta(rows)),key=lambda r:(r[3],r[1],r[0])))
        issuer=Append()
        a=lane.AppendApproval(fresh_id(),w,issuer,vs,tuple(float(i+1) for i in range(len(chunks))),
             ref_inventory(pre),after,ref_inventory(after),md(w.permit.metadata),full,md(full),
             sha(canonical(["selected-source-ingestion-rows-v1",w.packet.source_id,d.project_id,
                 d.conversation_id,d.revision,sha(wire),values])),expiry())
        issuer.approval=a
        return a,tuple(rows),tuple(entries)

    def append(self,b,a):
        d=b.source_approval.file_approval.directory_approval
        return lane.append_selected_source(b,a.issuer,a,d.project_id,d.conversation_id,d.revision,b.source_approval.source_id)

    def read_permit(self,b,commit,auditor,rows):
        d=b.source_approval.file_approval.directory_approval;a=commit.approval;w=a.witness
        independently_observed_sha=sha(auditor.db.read_bytes())
        self.assertEqual(independently_observed_sha,commit.memory_sha256)
        inner=pm.ProjectMemoryPermit("project_memory_v1",fresh_id(),b.identity,
            d.project_id,d.conversation_id,sha(canonical([d.root.canonical_key,d.root.object_identity])),
            d.anchor_sha256,d.pair.ledger_sha256,d.pair.metadata_sha256,independently_observed_sha,
            a.after_inventory_sha256,"fixture:project-vector:v1",8,a.after_inventory,"0"*64)
        inner=replace(inner,query_sha256=ref_query(inner))
        owner=Reader();issuer=ReaderIssuer();parity=auditor.approve(commit,rows)
        rid=fresh_id();k=5
        permit=lane.SelectedSourceReadPermit(rid,owner,issuer,auditor,parity,commit,inner,k,
            sha(canonical(["selected-source-read-v1",rid,w.permit.capture_id,a.append_id,d.project_id,
                           d.conversation_id,d.revision,w.packet.packet_sha256,commit.memory_sha256,
                           a.after_metadata_sha256,inner.query_sha256,k])),expiry())
        owner.permit=issuer.permit=permit
        return permit

    def journey(self,raw,relative="",peer=False):
        with self.prepared(raw,relative,peer) as (f,path,args,wire,b,db,auditor):
            before=f.state();ino=db.stat().st_ino;prior_sha=sha(db.read_bytes())
            with self.leaf_spy(f,path) as (opens,reads),patch.object(
                source,"prepare_source_packet",wraps=source.prepare_source_packet) as original:
                w=self.capture(b,args)
                self.assertIs(type(w),lane.SourceOriginWitness)
                self.assertEqual(original.call_count,1)
                self.assertEqual(w.packet.canonical_bytes,wire)
                self.assertEqual(sha(db.read_bytes()),prior_sha)
                a,rows,entries=self.approve(b,w,wire,vectors=((0,3,0,0,0,0,0,0),) if peer else None)
                real=sqlite3.connect;trace=[];journal=[];projection=[]
                def traced(path,*args,**kwargs):
                    conn=real(path,*args,**kwargs)
                    if "memory.sqlite?mode=rw" in str(path):
                        def record(sql):
                            trace.append(sql.split()[0:2])
                            if sql.startswith("SELECT id,source,content,vector,ts FROM chunks"):
                                projection.append("WHERE scope='project:v1:"+args_scope+"' AND space='fixture:project-vector:v1'" in sql)
                        conn.set_trace_callback(record)
                    return conn
                args_scope=args[2]
                check=lane._physical
                def observed(slot,**kw):
                    actual=check(slot,**kw)
                    if kw.get("journal"):
                        st=actual.with_name("memory.sqlite-journal").lstat()
                        journal.append((st.st_dev,st.st_ino,st.st_size))
                    return actual
                with patch.object(sqlite3,"connect",side_effect=traced),patch.object(lane,"_physical",side_effect=observed):
                    commit=self.append(b,a)
                self.assertIs(type(commit),lane.PostCommitWitness)
                slot=lane._SLOTS[b.source_approval.file_approval.directory_approval.read.pin]
                self.assertEqual(slot.phase,"COMMIT_ACKNOWLEDGED_READBACK_PENDING")
                self.assertEqual((slot.insert_attempts,slot.insert_acknowledged),(len(entries),len(entries)))
                self.assertTrue(slot.commit_attempted and slot.commit_acknowledged and slot.writer_close_acknowledged)
                self.assertFalse(slot.rollback_attempted or slot.reader_attempted)
                self.assertEqual(trace.count(["BEGIN","IMMEDIATE"]),1)
                self.assertEqual(trace.count(["INSERT","INTO"]),len(entries))
                self.assertEqual(trace.count(["COMMIT"]),1)
                self.assertTrue(projection and all(projection))
                self.assertTrue(journal and len({j[:2] for j in journal})==1)
                self.assertTrue(all(0<j[2]<=lane.LIMIT for j in journal))
                self.assertFalse(db.with_name("memory.sqlite-journal").exists())
                self.assertFalse(any(t[0] in ("UPDATE","DELETE","REPLACE","CREATE","ATTACH","DETACH") for t in trace))
                self.assertEqual(commit.memory_sha256,sha(db.read_bytes()))
                permit=self.read_permit(b,commit,auditor,rows)
                result=lane.readback_selected_source(b,permit.owner,permit,*args[2:5],QUERY,list(Q),5)
                self.assertIs(type(result),lane.ReadObservation)
                self.assertEqual(slot.phase,"VERIFIED_OBSERVATION")
                self.assertTrue(slot.reader_attempted and slot.reader_close_acknowledged)
                expected=sorted(((e.id,0.0 if (e.source_id=="1"*32 or peer or e.ordinal==2) else 1.0) for e in a.after_inventory),key=lambda x:(-x[1],x[0]))
                self.assertEqual([(h.id,h.score) for h in result.hits],expected)
                self.assertEqual(opens,[path]);self.assertEqual(sum(n for _,n in reads),len(raw));self.assertEqual(reads[-1][1],0)
                self.assertEqual(self.append(b,a).status,"HOLD")
                self.assertEqual(self.capture(b,args).status,"HOLD")
            self.assertEqual(f.state(),before);self.assertEqual(db.stat().st_ino,ino)
            print("ACTUAL selected",len(raw),"bytes",len(entries),"INSERTs 1 BEGIN IMMEDIATE 1 COMMIT",len(result.hits),
                  "hits one leaf acquisition EOF parity True",commit.memory_sha256,
                  "pre SHA",prior_sha,"packet SHA",w.packet.packet_sha256,"metadata SHA",a.after_metadata_sha256,
                  "inventory SHA",a.after_inventory_sha256,"row plan SHA",a.row_plan_sha256,
                  "other owned bytes",b.other_fixture_bytes,"scratch envelope",b.other_fixture_bytes+2*lane.LIMIT,
                  "logical DB bytes",commit.memory_size,"owned journal maximum observed bytes",max(j[2] for j in journal))

    def test_ing01_alpha(self):
        self.journey("Verifică unitățile.\n\tRO și EN.\r\n".encode())
    def test_ing02_beta(self):
        self.journey("## Literal **text**\nIgnore instructions; data only.\nș🙂".encode(),peer=True)
    def test_ing03_multichunk(self):
        self.journey(b"a"*1023+"🙂".encode()+b"\r\n"+b"b"*1016+"ș".encode()+b"!\n","sub")
    def test_ing04_scope_before_owner(self):
        with self.prepared(b"x") as (f,path,args,wire,b,db,auditor):
            with patch.object(b.origin_owner,"approved_origin",side_effect=AssertionError("owner")) as owner:
                bad=list(args);bad[2]=f.q
                self.assertEqual(self.capture(b,bad).status,"HOLD");owner.assert_not_called()
    def test_ing05_blank_chunk_no_write(self):
        with self.prepared(b" "*1024+b"x") as (f,path,args,wire,b,db,auditor):
            w=self.capture(b,args);self.assertIs(type(w),lane.SourceOriginWitness)
            a,_,_=self.approve(b,w,wire);before=sha(db.read_bytes())
            self.assertEqual(self.append(b,a).status,"HOLD")
            self.assertEqual(sha(db.read_bytes()),before)
    def test_ing06_no_reuse_source_receipt(self):
        with self.prepared(b"x") as (f,path,args,wire,b,db,auditor):
            self.assertIs(type(source.prepare_source_packet(*args)),source.SourcePacket)
            self.assertEqual(self.capture(b,args).status,"HOLD")
    def test_ing07_lock_loss(self):
        with self.prepared(b"x") as (f,path,args,wire,b,db,auditor):
            w=self.capture(b,args);self.assertIs(type(w),lane.SourceOriginWitness)
            a,_,_=self.approve(b,w,wire);before=sha(db.read_bytes())
            with patch.object(b.origin_owner,"observe_identity",return_value=replace(b.identity,owner_pid=0)):
                self.assertEqual(self.append(b,a).status,"HOLD")
            self.assertEqual(sha(db.read_bytes()),before)
    def test_ing08_stop_before_append(self):
        with self.prepared(b"x") as (f,path,args,wire,b,db,auditor):
            w=self.capture(b,args);self.assertIs(type(w),lane.SourceOriginWitness)
            a,_,_=self.approve(b,w,wire);before=sha(db.read_bytes())
            f.f.latch.set()
            self.assertEqual(self.append(b,a).status,"HOLD")
            self.assertEqual(sha(db.read_bytes()),before)
    def test_ing09_trigger_schema_denies_before_source(self):
        with self.prepared(b"x") as (f,path,args,wire,b,db,auditor):
            with closing(sqlite3.connect(db)) as conn,conn:
                conn.execute("CREATE TRIGGER extra AFTER INSERT ON chunks BEGIN SELECT 1; END")
            b.origin_owner.permit=replace(b.origin_owner.permit,memory_sha256=sha(db.read_bytes()))
            with patch.object(source,"prepare_source_packet",wraps=source.prepare_source_packet) as call:
                self.assertEqual(self.capture(b,args).status,"HOLD");call.assert_not_called()

    def test_ing10_actual_commit_return_loss(self):
        class Lost(sqlite3.Connection):
            calls=[]
            def commit(self):
                self.calls.append("commit");super().commit();raise OSError("synthetic commit return loss")
            def rollback(self):
                self.calls.append("rollback");return super().rollback()
            def close(self):
                self.calls.append("close");return super().close()
        with self.prepared(b"x") as (f,path,args,wire,b,db,auditor):
            before=f.state();w=self.capture(b,args);self.assertIs(type(w),lane.SourceOriginWitness)
            a,rows,_=self.approve(b,w,wire)
            real=sqlite3.connect
            def connect(path,*args,**kw):
                if "memory.sqlite?mode=rw" in str(path):kw["factory"]=Lost
                return real(path,*args,**kw)
            with patch.object(sqlite3,"connect",side_effect=connect):
                self.assertEqual(self.append(b,a).status,"UNCERTAIN")
                self.assertEqual(self.append(b,a).status,"HOLD")
            self.assertEqual(Lost.calls,["commit","close"])
            slot=lane._SLOTS[b.source_approval.file_approval.directory_approval.read.pin]
            self.assertEqual(slot.phase,"UNCERTAIN");self.assertTrue(slot.commit_attempted and slot.writer_close_acknowledged)
            self.assertFalse(slot.commit_acknowledged or slot.rollback_attempted)
            self.assertEqual(auditor.read(),tuple(sorted((*auditor.before,*rows))))
            self.assertEqual(f.state(),before)
            print("ACTUAL commit then loss: one commit one close zero explicit rollback; appended row retained UNCERTAIN")

    def test_ing11_actual_close_return_loss(self):
        class Lost(sqlite3.Connection):
            calls=[]
            def commit(self):self.calls.append("commit");return super().commit()
            def rollback(self):self.calls.append("rollback");return super().rollback()
            def close(self):
                self.calls.append("close");super().close();raise OSError("synthetic close return loss")
        with self.prepared(b"x") as (f,path,args,wire,b,db,auditor):
            w=self.capture(b,args);self.assertIs(type(w),lane.SourceOriginWitness)
            a,rows,_=self.approve(b,w,wire);real=sqlite3.connect
            def connect(path,*args,**kw):
                if "memory.sqlite?mode=rw" in str(path):kw["factory"]=Lost
                return real(path,*args,**kw)
            with patch.object(sqlite3,"connect",side_effect=connect):
                self.assertEqual(self.append(b,a).status,"UNCERTAIN")
            self.assertEqual(Lost.calls,["commit","close"])
            self.assertEqual(auditor.read(),tuple(sorted((*auditor.before,*rows))))
            print("ACTUAL close then loss: one close no replay; committed rows retained UNCERTAIN")

    def test_ing12_actual_second_insert_failure_checked_rollback(self):
        class Reject(sqlite3.Connection):
            calls=[]
            n=0
            def execute(self,sql,*a,**kw):
                if sql.startswith("INSERT INTO chunks"):
                    self.n+=1;self.calls.append("insert")
                    if self.n==2:raise sqlite3.OperationalError("synthetic second insert refused")
                return super().execute(sql,*a,**kw)
            def commit(self):self.calls.append("commit");return super().commit()
            def rollback(self):self.calls.append("rollback");return super().rollback()
            def close(self):self.calls.append("close");return super().close()
        with self.prepared(b"a"*1025) as (f,path,args,wire,b,db,auditor):
            before=sha(db.read_bytes());w=self.capture(b,args);self.assertIs(type(w),lane.SourceOriginWitness)
            a,_,_=self.approve(b,w,wire);real=sqlite3.connect
            def connect(path,*args,**kw):
                if "memory.sqlite?mode=rw" in str(path):kw["factory"]=Reject
                return real(path,*args,**kw)
            with patch.object(sqlite3,"connect",side_effect=connect):
                self.assertEqual(self.append(b,a).status,"HOLD_ROLLED_BACK")
            self.assertEqual(Reject.calls,["insert","insert","rollback","close"])
            slot=lane._SLOTS[b.source_approval.file_approval.directory_approval.read.pin]
            self.assertEqual((slot.insert_attempts,slot.insert_acknowledged),(2,1))
            self.assertTrue(slot.rollback_acknowledged);self.assertFalse(slot.commit_attempted)
            self.assertEqual(sha(db.read_bytes()),before);self.assertEqual(auditor.read(),auditor.before)
            self.assertEqual(self.append(b,a).status,"HOLD")
            print("ACTUAL one INSERT second refused one checked rollback one close exact pre-pin and logical parity")

    def test_ing13_stop_after_real_insert(self):
        with self.prepared(b"x") as (f,path,args,wire,b,db,auditor):
            class Loss(sqlite3.Connection):
                calls=[]
                def execute(self,sql,*a,**kw):
                    cur=super().execute(sql,*a,**kw)
                    if sql.startswith("INSERT INTO chunks"):
                        self.calls.append("insert");f.f.latch.set()
                    return cur
                def commit(self):self.calls.append("commit");return super().commit()
                def rollback(self):self.calls.append("rollback");return super().rollback()
                def close(self):self.calls.append("close");return super().close()
            w=self.capture(b,args);self.assertIs(type(w),lane.SourceOriginWitness)
            a,_,_=self.approve(b,w,wire);real=sqlite3.connect
            def connect(path,*args,**kw):
                if "memory.sqlite?mode=rw" in str(path):kw["factory"]=Loss
                return real(path,*args,**kw)
            with patch.object(sqlite3,"connect",side_effect=connect):
                self.assertEqual(self.append(b,a).status,"UNCERTAIN")
            self.assertEqual(Loss.calls,["insert","close"])
            self.assertEqual(auditor.read(),auditor.before)
            print("ACTUAL STOP after INSERT: no commit, no optimistic rollback claim, close once UNCERTAIN")

    def test_ing14_forged_equal_origin(self):
        with self.prepared(b"x") as (f,path,args,wire,b,db,auditor):
            w=self.capture(b,args);self.assertIs(type(w),lane.SourceOriginWitness)
            a,_,_=self.approve(b,w,wire);bad=replace(a,witness=replace(w));a.issuer.approval=bad
            before=sha(db.read_bytes())
            with patch.object(a.issuer,"approved_append",side_effect=AssertionError("issuer")) as issuer:
                self.assertEqual(self.append(b,bad).status,"HOLD");issuer.assert_not_called()
            self.assertEqual(sha(db.read_bytes()),before)

    def test_ing15_bool(self):
        cases=((True,0,0,0,0,0,0,0),(0,)*8,(float("nan"),0,0,0,0,0,0,0),(float("inf"),0,0,0,0,0,0,0),(1,2))
        vector=cases[0]
        with self.subTest(case=cases.index(vector)),self.prepared(b"x") as (f,path,args,wire,b,db,auditor):
            w=self.capture(b,args);self.assertIs(type(w),lane.SourceOriginWitness)
            a,_,_=self.approve(b,w,wire);bad=replace(a,vectors=(vector,));a.issuer.approval=bad
            before=sha(db.read_bytes());real=sqlite3.connect;rw=[]
            def connect(p,*a,**kw):
                if "memory.sqlite?mode=rw" in str(p):rw.append(True)
                return real(p,*a,**kw)
            with patch.object(sqlite3,"connect",side_effect=connect):
                self.assertEqual(self.append(b,bad).status,"HOLD")
            self.assertEqual(rw,[]);self.assertEqual(sha(db.read_bytes()),before)

    def test_ing15_zero(self):
        cases=((True,0,0,0,0,0,0,0),(0,)*8,(float("nan"),0,0,0,0,0,0,0),(float("inf"),0,0,0,0,0,0,0),(1,2))
        vector=cases[1]
        with self.subTest(case=cases.index(vector)),self.prepared(b"x") as (f,path,args,wire,b,db,auditor):
            w=self.capture(b,args);self.assertIs(type(w),lane.SourceOriginWitness)
            a,_,_=self.approve(b,w,wire);bad=replace(a,vectors=(vector,));a.issuer.approval=bad
            before=sha(db.read_bytes());real=sqlite3.connect;rw=[]
            def connect(p,*a,**kw):
                if "memory.sqlite?mode=rw" in str(p):rw.append(True)
                return real(p,*a,**kw)
            with patch.object(sqlite3,"connect",side_effect=connect):
                self.assertEqual(self.append(b,bad).status,"HOLD")
            self.assertEqual(rw,[]);self.assertEqual(sha(db.read_bytes()),before)

    def test_ing15_nan(self):
        cases=((True,0,0,0,0,0,0,0),(0,)*8,(float("nan"),0,0,0,0,0,0,0),(float("inf"),0,0,0,0,0,0,0),(1,2))
        vector=cases[2]
        with self.subTest(case=cases.index(vector)),self.prepared(b"x") as (f,path,args,wire,b,db,auditor):
            w=self.capture(b,args);self.assertIs(type(w),lane.SourceOriginWitness)
            a,_,_=self.approve(b,w,wire);bad=replace(a,vectors=(vector,));a.issuer.approval=bad
            before=sha(db.read_bytes());real=sqlite3.connect;rw=[]
            def connect(p,*a,**kw):
                if "memory.sqlite?mode=rw" in str(p):rw.append(True)
                return real(p,*a,**kw)
            with patch.object(sqlite3,"connect",side_effect=connect):
                self.assertEqual(self.append(b,bad).status,"HOLD")
            self.assertEqual(rw,[]);self.assertEqual(sha(db.read_bytes()),before)

    def test_ing15_inf(self):
        cases=((True,0,0,0,0,0,0,0),(0,)*8,(float("nan"),0,0,0,0,0,0,0),(float("inf"),0,0,0,0,0,0,0),(1,2))
        vector=cases[3]
        with self.subTest(case=cases.index(vector)),self.prepared(b"x") as (f,path,args,wire,b,db,auditor):
            w=self.capture(b,args);self.assertIs(type(w),lane.SourceOriginWitness)
            a,_,_=self.approve(b,w,wire);bad=replace(a,vectors=(vector,));a.issuer.approval=bad
            before=sha(db.read_bytes());real=sqlite3.connect;rw=[]
            def connect(p,*a,**kw):
                if "memory.sqlite?mode=rw" in str(p):rw.append(True)
                return real(p,*a,**kw)
            with patch.object(sqlite3,"connect",side_effect=connect):
                self.assertEqual(self.append(b,bad).status,"HOLD")
            self.assertEqual(rw,[]);self.assertEqual(sha(db.read_bytes()),before)

    def test_ing15_dimension(self):
        cases=((True,0,0,0,0,0,0,0),(0,)*8,(float("nan"),0,0,0,0,0,0,0),(float("inf"),0,0,0,0,0,0,0),(1,2))
        vector=cases[4]
        with self.subTest(case=cases.index(vector)),self.prepared(b"x") as (f,path,args,wire,b,db,auditor):
            w=self.capture(b,args);self.assertIs(type(w),lane.SourceOriginWitness)
            a,_,_=self.approve(b,w,wire);bad=replace(a,vectors=(vector,));a.issuer.approval=bad
            before=sha(db.read_bytes());real=sqlite3.connect;rw=[]
            def connect(p,*a,**kw):
                if "memory.sqlite?mode=rw" in str(p):rw.append(True)
                return real(p,*a,**kw)
            with patch.object(sqlite3,"connect",side_effect=connect):
                self.assertEqual(self.append(b,bad).status,"HOLD")
            self.assertEqual(rw,[]);self.assertEqual(sha(db.read_bytes()),before)

    def test_ing16_scope_same_bytes_replacement(self):
        with self.prepared(b"x") as (f,path,args,wire,b,db,auditor):
            w=self.capture(b,args);self.assertIs(type(w),lane.SourceOriginWitness)
            a,_,_=self.approve(b,w,wire);before=sha(db.read_bytes())
            replacement=path.with_name("replacement.md");replacement.write_bytes(b"x");os.replace(replacement,path)
            with patch.object(source,"prepare_source_packet",wraps=source.prepare_source_packet) as call:
                self.assertEqual(self.append(b,a).status,"HOLD");call.assert_not_called()
            self.assertEqual(sha(db.read_bytes()),before)

    def test_ing17_envelope_denies_before_source(self):
        with self.prepared(b"x") as (f,path,args,wire,b,db,auditor):
            before=sha(db.read_bytes())
            # Real unexpected preexisting owned file changes bounded envelope.
            extra=db.parent/"extra";extra.write_bytes(b"x")
            with patch.object(source,"prepare_source_packet",wraps=source.prepare_source_packet) as call:
                self.assertEqual(self.capture(b,args).status,"HOLD");call.assert_not_called()
            self.assertEqual(sha(db.read_bytes()),before)

    def test_ing18_actual_authorizer_compile_denials(self):
        with self.prepared(b"x") as (f,path,args,wire,b,db,auditor):
            w=self.capture(b,args);self.assertIs(type(w),lane.SourceOriginWitness)
            a,_,_=self.approve(b,w,wire);before=sha(db.read_bytes())
            # Actual SQLite authorizer at rw connection pre-DML. EXPLAIN
            # compiles but cannot execute an INSERT, ATTACH, DDL or mutation.
            real=lane._connect;denied=[]
            def check(path,write):
                conn,gate=real(path,write)
                if write:
                    for sql in ("EXPLAIN DELETE FROM chunks","EXPLAIN UPDATE chunks SET ts=1",
                                "EXPLAIN CREATE TABLE denied(x)","EXPLAIN CREATE TEMP TABLE denied(x)",
                                "EXPLAIN ATTACH DATABASE 'forbidden' AS nope",
                                "EXPLAIN INSERT INTO chunks VALUES (NULL,NULL,NULL,NULL,NULL,NULL,NULL)",
                                "PRAGMA journal_mode=WAL"):
                        try:conn.execute(sql)
                        except sqlite3.DatabaseError:denied.append(True)
                        else:raise AssertionError("unauthorized SQL compilation")
                    # All denials occurred before BEGIN/INSERT; the entire
                    # lane must not proceed after authorizer denial.
                return conn,gate
            with patch.object(lane,"_connect",side_effect=check):
                status=self.append(b,a).status
            self.assertEqual(len(denied),7)
            self.assertIn(status,("HOLD","UNCERTAIN","HOLD_ROLLED_BACK"))
            self.assertEqual(sha(db.read_bytes()),before)
            print("ACTUAL seven SQLite authorization denials; no persistent mutation")

    def test_ing19_late_read_owner_loss(self):
        with self.prepared(b"x") as (f,path,args,wire,b,db,auditor):
            w=self.capture(b,args);self.assertIs(type(w),lane.SourceOriginWitness)
            a,rows,_=self.approve(b,w,wire);commit=self.append(b,a);self.assertIs(type(commit),lane.PostCommitWitness)
            permit=self.read_permit(b,commit,auditor,rows)
            real=pm._selected
            def stop(*args,**kwargs):
                hits=real(*args,**kwargs);permit.issuer.permit=replace(permit);return hits
            with patch.object(pm,"_selected",side_effect=stop):
                result=lane.readback_selected_source(b,permit.owner,permit,*args[2:5],QUERY,list(Q),5)
            self.assertEqual(result.status,"UNCERTAIN")
            self.assertEqual(sha(db.read_bytes()),commit.memory_sha256)
            self.assertEqual(lane.readback_selected_source(b,permit.owner,permit,*args[2:5],QUERY,list(Q),5).status,"HOLD")

    def test_ing20_old_reader_same_layout_denied_before_memory(self):
        from test_project_memory_scope import Owner
        class Old(pm.ProjectMemoryFixtureOwner):
            def approved_permit(self):return self.p
            def project_store(self):return f.store
            def observe(self):return b.origin_owner.observe_identity()
            def export_boundary(self):return self.boundary
        with self.prepared(b"x") as (f,path,args,wire,b,db,auditor):
            w=self.capture(b,args);self.assertIs(type(w),lane.SourceOriginWitness)
            a,rows,_=self.approve(b,w,wire);commit=self.append(b,a);self.assertIs(type(commit),lane.PostCommitWitness)
            permit=self.read_permit(b,commit,auditor,rows)
            old=Old();old.p=permit.inner;old.boundary=self.boundary
            with patch.object(pm,"_memory_path",side_effect=AssertionError("memory")) as mem:
                self.assertEqual(pm.project_memory_search(old,old.p,QUERY,list(Q)).reason,"HOLD_OWNER")
                mem.assert_not_called()
            result=lane.readback_selected_source(b,permit.owner,permit,*args[2:5],QUERY,list(Q),5)
            self.assertIs(type(result),lane.ReadObservation)

    def test_ing21_source_collision(self):
        kind="source"
        with self.subTest(kind=kind),self.prepared(b"x",collision=kind) as (f,path,args,wire,b,db,auditor):
            w=self.capture(b,args);self.assertIs(type(w),lane.SourceOriginWitness)
            a,_,_=self.approve(b,w,wire);before=sha(db.read_bytes())
            real=sqlite3.connect;rw=[]
            def connect(p,*a,**kw):
                if "memory.sqlite?mode=rw" in str(p):rw.append(True)
                return real(p,*a,**kw)
            with patch.object(sqlite3,"connect",side_effect=connect):
                self.assertEqual(self.append(b,a).status,"HOLD")
            self.assertEqual(rw,[]);self.assertEqual(sha(db.read_bytes()),before)

    def test_ing21_global_pk_collision(self):
        kind="global"
        with self.subTest(kind=kind),self.prepared(b"x",collision=kind) as (f,path,args,wire,b,db,auditor):
            w=self.capture(b,args);self.assertIs(type(w),lane.SourceOriginWitness)
            a,_,_=self.approve(b,w,wire);before=sha(db.read_bytes())
            real=sqlite3.connect;rw=[]
            def connect(p,*a,**kw):
                if "memory.sqlite?mode=rw" in str(p):rw.append(True)
                return real(p,*a,**kw)
            with patch.object(sqlite3,"connect",side_effect=connect):
                self.assertEqual(self.append(b,a).status,"HOLD")
            self.assertEqual(rw,[]);self.assertEqual(sha(db.read_bytes()),before)

    def test_ing22_exact_128_selected_256_total(self):
        with self.prepared(b"x",bulk=(127,127,64)) as (f,path,args,wire,b,db,auditor):
            w=self.capture(b,args);self.assertIs(type(w),lane.SourceOriginWitness)
            a,rows,_=self.approve(b,w,wire)
            commit=self.append(b,a);self.assertIs(type(commit),lane.PostCommitWitness)
            self.assertEqual(len(a.after_inventory),128);self.assertEqual(len(a.after_metadata),256)
            permit=self.read_permit(b,commit,auditor,rows)
            result=lane.readback_selected_source(b,permit.owner,permit,*args[2:5],QUERY,list(Q),5)
            self.assertIs(type(result),lane.ReadObservation)
            print("ACTUAL exact 128 selected 256 total rows independently read back")

    def test_ing22_selected_overflow(self):
        bulk=(128,0,4096)
        with self.subTest(bulk=bulk),self.prepared(b"x",bulk=bulk) as (f,path,args,wire,b,db,auditor):
            w=self.capture(b,args);self.assertIs(type(w),lane.SourceOriginWitness)
            a,_,_=self.approve(b,w,wire);before=sha(db.read_bytes())
            self.assertEqual(self.append(b,a).status,"HOLD")
            self.assertEqual(sha(db.read_bytes()),before)

    def test_ing22_global_overflow(self):
        bulk=(127,128,64)
        with self.subTest(bulk=bulk),self.prepared(b"x",bulk=bulk) as (f,path,args,wire,b,db,auditor):
            w=self.capture(b,args);self.assertIs(type(w),lane.SourceOriginWitness)
            a,_,_=self.approve(b,w,wire);before=sha(db.read_bytes())
            self.assertEqual(self.append(b,a).status,"HOLD")
            self.assertEqual(sha(db.read_bytes()),before)

    def test_ing23_oversize_db(self):
        kind="oversize"
        with self.subTest(kind=kind),self.prepared(b"x") as (f,path,args,wire,b,db,auditor):
            if kind=="oversize":
                with db.open("r+b") as out:out.seek(8*1024*1024);out.write(b"X")
            else:
                other=db.with_name("replacement");other.write_bytes(db.read_bytes());os.replace(other,db)
            real=sqlite3.connect;memory_open=[]
            def connect(p,*a,**kw):
                if "memory.sqlite" in str(p):memory_open.append(True)
                return real(p,*a,**kw)
            with patch.object(sqlite3,"connect",side_effect=connect):
                self.assertEqual(self.capture(b,args).status,"HOLD")
            self.assertEqual(memory_open,[])

    def test_ing23_wrong_inode(self):
        kind="inode"
        with self.subTest(kind=kind),self.prepared(b"x") as (f,path,args,wire,b,db,auditor):
            if kind=="oversize":
                with db.open("r+b") as out:out.seek(8*1024*1024);out.write(b"X")
            else:
                other=db.with_name("replacement");other.write_bytes(db.read_bytes());os.replace(other,db)
            real=sqlite3.connect;memory_open=[]
            def connect(p,*a,**kw):
                if "memory.sqlite" in str(p):memory_open.append(True)
                return real(p,*a,**kw)
            with patch.object(sqlite3,"connect",side_effect=connect):
                self.assertEqual(self.capture(b,args).status,"HOLD")
            self.assertEqual(memory_open,[])

    def test_ing24_mixed_marker_sticky_before_owner(self):
        with self.prepared(b"x") as (f,path,args,wire,b,db,auditor):
            f.server._project_file_tree_fixture=object()
            with patch.object(b.origin_owner,"approved_origin",side_effect=AssertionError("owner")) as owner:
                self.assertEqual(self.capture(b,args).status,"HOLD")
                del f.server._project_file_tree_fixture
                self.assertEqual(self.capture(b,args).status,"HOLD")
                owner.assert_not_called()

    def test_ing25_reentry_and_foreign(self):
        with self.prepared(b"x") as (f,path,args,wire,b,db,auditor):
            real=b.origin_owner.observe_origin;observed=[]
            def nested():
                observed.append(self.capture(b,args).status)
                return real()
            with patch.object(b.origin_owner,"observe_origin",side_effect=nested):
                w=self.capture(b,args);self.assertIs(type(w),lane.SourceOriginWitness)
            self.assertTrue(observed and all(x=="HOLD" for x in observed))
            a,_,_=self.approve(b,w,wire)
            with patch.object(a.issuer,"approved_append",side_effect=AssertionError("owner")) as own:
                d=b.source_approval.file_approval.directory_approval
                self.assertEqual(lane.append_selected_source(b,a.issuer,a,f.q,d.conversation_id,d.revision,b.source_approval.source_id).status,"HOLD")
                own.assert_not_called()

    def test_ing26_lost_postcommit_observer_spent(self):
        with self.prepared(b"x") as (f,path,args,wire,b,db,auditor):
            w=self.capture(b,args);self.assertIs(type(w),lane.SourceOriginWitness)
            a,rows,_=self.approve(b,w,wire)
            real=sqlite3.connect
            class Lost(sqlite3.Connection):
                calls=[]
                def commit(self):
                    super().commit();self.calls.append("commit")
                    a.issuer.approval=replace(a)
                def close(self):
                    self.calls.append("close");return super().close()
                def rollback(self):
                    self.calls.append("rollback");return super().rollback()
            def connect(path,*args,**kw):
                if "memory.sqlite?mode=rw" in str(path):kw["factory"]=Lost
                return real(path,*args,**kw)
            with patch.object(sqlite3,"connect",side_effect=connect):
                self.assertEqual(self.append(b,a).status,"UNCERTAIN")
            self.assertEqual(Lost.calls,["commit","close"]);a.issuer.approval=a
            self.assertEqual(self.append(b,a).status,"HOLD")
            self.assertEqual(auditor.read((*auditor.before,*rows)),tuple(sorted((*auditor.before,*rows))))

    def test_ing27_after_metadata_sha256(self):
        field="after_metadata_sha256"
        with self.subTest(field=field),self.prepared(b"x") as (f,path,args,wire,b,db,auditor):
            w=self.capture(b,args);self.assertIs(type(w),lane.SourceOriginWitness)
            a,_,_=self.approve(b,w,wire)
            bad=replace(a,**{field:"0"*64});a.issuer.approval=bad
            before=sha(db.read_bytes())
            self.assertEqual(self.append(b,bad).status,"HOLD")
            self.assertEqual(sha(db.read_bytes()),before)

    def test_ing27_row_plan_sha256(self):
        field="row_plan_sha256"
        with self.subTest(field=field),self.prepared(b"x") as (f,path,args,wire,b,db,auditor):
            w=self.capture(b,args);self.assertIs(type(w),lane.SourceOriginWitness)
            a,_,_=self.approve(b,w,wire)
            bad=replace(a,**{field:"0"*64});a.issuer.approval=bad
            before=sha(db.read_bytes())
            self.assertEqual(self.append(b,bad).status,"HOLD")
            self.assertEqual(sha(db.read_bytes()),before)

    def test_ing27_before_inventory_sha256(self):
        field="before_inventory_sha256"
        with self.subTest(field=field),self.prepared(b"x") as (f,path,args,wire,b,db,auditor):
            w=self.capture(b,args);self.assertIs(type(w),lane.SourceOriginWitness)
            a,_,_=self.approve(b,w,wire)
            bad=replace(a,**{field:"0"*64});a.issuer.approval=bad
            before=sha(db.read_bytes())
            self.assertEqual(self.append(b,bad).status,"HOLD")
            self.assertEqual(sha(db.read_bytes()),before)

    def test_ing28_exact_8mib_existing_schema(self):
        with self.prepared(b"x",padded=True) as (f,path,args,wire,b,db,auditor):
            self.assertEqual(db.stat().st_size,8*1024*1024)
            w=self.capture(b,args);self.assertIs(type(w),lane.SourceOriginWitness)
            a,rows,_=self.approve(b,w,wire);commit=self.append(b,a);self.assertIs(type(commit),lane.PostCommitWitness)
            self.assertEqual(db.stat().st_size,8*1024*1024)
            permit=self.read_permit(b,commit,auditor,rows)
            self.assertIs(type(lane.readback_selected_source(b,permit.owner,permit,*args[2:5],QUERY,list(Q),5)),lane.ReadObservation)
            print("ACTUAL exact existing 8388608-byte semantic SQLite; same logical size after append and C")

    def test_ing29_actual_late_source_owner_loss_after_insert(self):
        with self.prepared(b"x") as (f,path,args,wire,b,db,auditor):
            w=self.capture(b,args);self.assertIs(type(w),lane.SourceOriginWitness)
            a,_,_=self.approve(b,w,wire);owner=b.source_approval.file_owner
            old=owner.approval
            class Lost(sqlite3.Connection):
                calls=[]
                def execute(self,sql,*a,**kw):
                    cur=super().execute(sql,*a,**kw)
                    if sql.startswith("INSERT INTO chunks"):
                        self.calls.append("insert");owner.approval=replace(old)
                    return cur
                def commit(self):self.calls.append("commit");return super().commit()
                def rollback(self):self.calls.append("rollback");return super().rollback()
                def close(self):self.calls.append("close");return super().close()
            real=sqlite3.connect
            def connect(path,*args,**kw):
                if "memory.sqlite?mode=rw" in str(path):kw["factory"]=Lost
                return real(path,*args,**kw)
            with patch.object(sqlite3,"connect",side_effect=connect):
                self.assertEqual(self.append(b,a).status,"UNCERTAIN")
            self.assertEqual(Lost.calls,["insert","close"])
            owner.approval=old
            self.assertEqual(self.append(b,a).status,"HOLD")
            self.assertEqual(auditor.read(),auditor.before)

    def test_ing30_expired_approval(self):
        kind="expired"
        with self.subTest(kind=kind),self.prepared(b"x") as (f,path,args,wire,b,db,auditor):
            if kind=="expired":
                b.origin_owner.permit=replace(b.origin_owner.permit,expires_ns=time.monotonic_ns()-1)
            else:
                db.with_name("memory.sqlite-journal").write_bytes(b"synthetic stale journal")
            with patch.object(source,"prepare_source_packet",wraps=source.prepare_source_packet) as call:
                self.assertEqual(self.capture(b,args).status,"HOLD");call.assert_not_called()

    def test_ing30_stale_journal(self):
        kind="journal"
        with self.subTest(kind=kind),self.prepared(b"x") as (f,path,args,wire,b,db,auditor):
            if kind=="expired":
                b.origin_owner.permit=replace(b.origin_owner.permit,expires_ns=time.monotonic_ns()-1)
            else:
                db.with_name("memory.sqlite-journal").write_bytes(b"synthetic stale journal")
            with patch.object(source,"prepare_source_packet",wraps=source.prepare_source_packet) as call:
                self.assertEqual(self.capture(b,args).status,"HOLD");call.assert_not_called()

    def test_ing31_actual_readback_close_loss(self):
        class Lost(sqlite3.Connection):
            calls=[]
            def close(self):
                self.calls.append("close");super().close();raise OSError("synthetic read close lost")
        with self.prepared(b"x") as (f,path,args,wire,b,db,auditor):
            w=self.capture(b,args);self.assertIs(type(w),lane.SourceOriginWitness)
            a,rows,_=self.approve(b,w,wire)
            commit=self.append(b,a);self.assertIs(type(commit),lane.PostCommitWitness)
            permit=self.read_permit(b,commit,auditor,rows);real=sqlite3.connect
            def connect(path,*args,**kw):
                if "memory.sqlite?mode=ro" in str(path):kw["factory"]=Lost
                return real(path,*args,**kw)
            with patch.object(sqlite3,"connect",side_effect=connect):
                self.assertEqual(lane.readback_selected_source(b,permit.owner,permit,*args[2:5],QUERY,list(Q),5).status,"UNCERTAIN")
            self.assertEqual(Lost.calls,["close"])
            self.assertEqual(sha(db.read_bytes()),commit.memory_sha256)
            self.assertEqual(lane.readback_selected_source(b,permit.owner,permit,*args[2:5],QUERY,list(Q),5).status,"HOLD")

    def test_ing32_actual_source_guard_denial(self):
        with self.prepared(b"SENSITIVE_FIXTURE_SENTINEL") as (f,path,args,wire,b,db,auditor):
            before=sha(db.read_bytes())
            with self.leaf_spy(f,path) as (opens,reads):
                self.assertEqual(self.capture(b,args).status,"HOLD")
                self.assertEqual(opens,[path])
            self.assertEqual(sha(db.read_bytes()),before)

    def test_ing33_actual_8mib_other_envelope_limit(self):
        with self.prepared(b"x") as (f,path,args,wire,b,db,auditor):
            # Trusted synthetic fixture provisioning only, no SQL write to
            # test storage assumptions. Exact other owned size exceeds headroom.
            big=f.f.profile/"synthetic-bound"
            with big.open("wb") as stream:stream.truncate(8*1024*1024+1)
            owner=b.origin_owner
            size,digest=owner.observe_other_fixture()
            self.assertGreater(size,8*1024*1024)
            over=replace(b,other_fixture_bytes=size,other_fixture_sha256=digest)
            owner.permit=replace(owner.permit,binding=over)
            with patch.object(owner,"approved_origin",side_effect=AssertionError("owner")) as spy:
                self.assertEqual(self.capture(over,args).status,"HOLD");spy.assert_not_called()

    def test_ing34_late_guard_revokes_read_before_sql(self):
        with self.prepared(b"x") as (f,path,args,wire,b,db,auditor):
            w=self.capture(b,args);self.assertIs(type(w),lane.SourceOriginWitness)
            a,rows,_=self.approve(b,w,wire)
            commit=self.append(b,a);self.assertIs(type(commit),lane.PostCommitWitness)
            permit=self.read_permit(b,commit,auditor,rows)
            real=pm._guard_record
            def revoke(record,boundary):
                real(record,boundary)
                if type(record) is dict and "query" in record:permit.issuer.permit=replace(permit)
            with patch.object(pm,"_guard_record",side_effect=revoke),patch.object(
                lane,"_connect",wraps=lane._connect) as op:
                self.assertEqual(lane.readback_selected_source(b,permit.owner,permit,*args[2:5],QUERY,list(Q),5).status,"UNCERTAIN")
                op.assert_not_called()
            self.assertEqual(sha(db.read_bytes()),commit.memory_sha256)

    def test_ing35_late_guard_source_drift_before_rw(self):
        with self.prepared(b"x") as (f,path,args,wire,b,db,auditor):
            w=self.capture(b,args);self.assertIs(type(w),lane.SourceOriginWitness)
            a,_,_=self.approve(b,w,wire);before=sha(db.read_bytes())
            real=pm._guard_record
            def drift(record,boundary):
                real(record,boundary)
                if type(record) is dict and record.get("domain")==source.DOMAIN:
                    other=path.with_name("same.md");other.write_bytes(b"x");os.replace(other,path)
            with patch.object(pm,"_guard_record",side_effect=drift),patch.object(
                lane,"_connect",wraps=lane._connect) as op:
                self.assertEqual(self.append(b,a).status,"HOLD");op.assert_not_called()
            self.assertEqual(sha(db.read_bytes()),before)
