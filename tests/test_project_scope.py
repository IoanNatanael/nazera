"""NZ369 Slice A only: concrete SQLite fixture, synthetic root proof port.

No real root/native/profile inspection. A1-A8 tests below use caller-owned
connections to disposable studio.sqlite; other slices remain NOT_RUN.
"""
from contextlib import closing
from dataclasses import FrozenInstanceError, replace
import os
from pathlib import Path
import sqlite3
import tempfile
import threading
import unittest

from project_scope import (Store, ScopeError, RootProof, ProjectView,
    ConversationView, ConversationSummary, Message, SCHEMA, MAX_TEXT,
    MAX_PROJECT_TEXT, MAX_CONVERSATIONS, MAX_MESSAGES, MAX_PROJECTS)


def proof(key,oid=None,parents=("volume",),ids=("v:root",),path=None,status="VERIFIED"):
    return RootProof(path or "synthetic:"+key,key,oid or "v:"+key,parents,ids,status)


EXCLUSION=proof("protected","v:protected",("volume",),("v:root",))
A=proof("clients/a","v:a",("volume","clients"),("v:root","v:clients"))
B=proof("clients/b","v:b",("volume","clients"),("v:root","v:clients"))


class SyntheticVerifier:
    """Independent immutable baseline anchors, fresh ancestry fixtures.
    No OS calls, paths are opaque labels incl deliberate synthetic aliases.
    """
    def __init__(self):
        self.selections={}
        self.current={}
        self.calls=[]
        self.put("a",A);self.put("b",B);self.put("exclude",EXCLUSION)

    def put(self,selection,p):
        self.selections[selection]=p
        if type(p) is RootProof:
            self.current[p.canonical_key]=p

    def verify(self,selection):
        self.calls.append(("verify",selection))
        return self.selections.get(selection,"DENIED")

    def recheck(self,p):
        # Independent oracle explicitly rejects fabricated historical ancestry.
        if (type(p) is not RootProof or p.status!="ANCHOR_ONLY" or
                p.ancestor_keys or p.ancestor_identities):
            raise AssertionError("not a persisted anchor")
        self.calls.append(("recheck",p.canonical_key))
        return self.current.get(p.canonical_key,"MISSING")


class Tests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(prefix="nz369-")
        self.addCleanup(self.tmp.cleanup)
        self.db=Path(self.tmp.name).resolve()/"studio.sqlite"
        self.c=sqlite3.connect(self.db,timeout=2)
        self.addCleanup(self.c.close)
        self.v=SyntheticVerifier()
        self.s=Store(self.c,self.v,(EXCLUSION,))
        self.s.initialize()

    def reopen(self):
        c=sqlite3.connect(self.db.as_uri()+"?mode=rw",uri=True,timeout=2)
        self.addCleanup(c.close)
        s=Store(c,self.v,(EXCLUSION,))
        s.initialize()
        return c,s

    def deny(self,code,fn,*args):
        with self.assertRaises(ScopeError) as ctx:fn(*args)
        self.assertEqual((ctx.exception.code,str(ctx.exception)),(code,code))
        self.assertIsNone(ctx.exception.__cause__)

    def two(self):
        a=self.s.create_project("Same","a")
        b=self.s.create_project("Same","b")
        ca=self.s.create_conversation(a.id,"Chat")
        cb=self.s.create_conversation(b.id,"Chat")
        return a,b,ca,cb

    def snapshot(self):
        return tuple(tuple(self.c.execute("SELECT * FROM "+table+" ORDER BY 1,2").fetchall())
                     for table in ("projects","conversations","conversation_messages"))

    def test_A1_distinct_projects_same_name_reopen_exact_history_drafts(self):
        a,b,ca,cb=self.two()
        self.assertNotEqual(a.id,b.id);self.assertNotEqual(ca.id,cb.id)
        self.assertRegex(a.id,r"^[a-f0-9]{32}$")
        va=self.s.save_draft(a.id,ca.id,0,"old A")
        va,ma=self.s.append_message(a.id,ca.id,va.revision,"note A")
        va=self.s.save_draft(a.id,ca.id,va.revision,"draft A")
        vb,mb=self.s.append_message(b.id,cb.id,0,"note B")
        vb=self.s.save_draft(b.id,cb.id,vb.revision,"draft B")
        self.c.close()
        _,r=self.reopen()
        self.assertEqual(r.read_conversation(a.id,ca.id),(va,(ma,)))
        self.assertEqual(r.read_conversation(b.id,cb.id),(vb,(mb,)))
        self.assertEqual((ma.seq,mb.seq),(1,1))
        self.assertEqual(r.list_conversations(a.id),(ConversationSummary(ca.id,a.id,"Chat",3),))
        self.assertEqual(r.list_conversations(b.id),(ConversationSummary(cb.id,b.id,"Chat",2),))
        self.assertEqual([x.id for x in r.list_projects()],sorted([a.id,b.id]))

    def test_A1_immutable_views_no_root_or_draft_in_list(self):
        a,b,ca,cb=self.two()
        self.s.save_draft(a.id,ca.id,0,"secret fixture")
        s=self.s.list_conversations(a.id)[0]
        self.assertFalse(hasattr(s,"draft"))
        self.assertEqual(set(vars(a)),{"id","name","root_status"})
        self.assertNotIn("synthetic:",repr(a))
        self.assertEqual(self.s.open_project(a.id),a)
        with self.assertRaises(FrozenInstanceError):a.name="x"
        with self.assertRaises(FrozenInstanceError):s.revision=33

    def test_A2_wrong_pair_unknown_pair_indistinguishable_no_content_reads(self):
        a,b,ca,cb=self.two()
        self.s.save_draft(b.id,cb.id,0,"other secret")
        self.s.append_message(b.id,cb.id,1,"other note")
        before=self.snapshot()
        reads=[]
        def auth(action,t,col,db,trigger):
            if action==sqlite3.SQLITE_READ:reads.append((t,col))
            return sqlite3.SQLITE_OK
        self.c.set_authorizer(auth)
        try:
            foreign=self.s.list_conversations(b.id)[0].id
            reads.clear()
            for cid in (foreign,"f"*32):
                self.deny("NOT_FOUND",self.s.read_conversation,a.id,cid)
                self.deny("NOT_FOUND",self.s.save_draft,a.id,cid,0,"x")
                self.deny("NOT_FOUND",self.s.append_message,a.id,cid,0,"x")
            self.assertNotIn(("conversations","draft"),reads)
            self.assertFalse(any(t=="conversation_messages" for t,col in reads))
        finally:self.c.set_authorizer(None)
        self.assertEqual(self.snapshot(),before)
        self.assertEqual(self.s.list_conversations(a.id),(ConversationSummary(ca.id,a.id,"Chat",0),))

    def test_A2_missing_project_never_fallback(self):
        a,b,ca,cb=self.two()
        for func,args in ((self.s.open_project,("f"*32,)),
                          (self.s.list_conversations,("f"*32,)),
                          (self.s.read_conversation,("f"*32,ca.id)),
                          (self.s.create_conversation,("f"*32,"x"))):
            self.deny("NOT_FOUND",func,*args)

    def test_A3_name_normalization_casefold_and_same_name_other_project(self):
        a,b,_,_=self.two()
        ca=self.s.create_conversation(a.id,"  Cafe\u0301  ")
        self.assertEqual(ca.name,"Café")
        self.deny("CONFLICT",self.s.create_conversation,a.id,"CAFÉ")
        self.assertEqual(self.s.create_conversation(b.id,"CAFÉ").name,"CAFÉ")
        self.s.create_conversation(a.id,"Straße")
        self.deny("CONFLICT",self.s.create_conversation,a.id,"STRASSE")

    def test_A3_root_duplicate_key_identity_and_ancestor_alias(self):
        a=self.s.create_project("A","a")
        before=self.snapshot()
        for selection,p in (
            ("same",A),
            ("identity",proof("alias","v:a")),
            ("childkey",proof("nested",parents=("volume",A.canonical_key),ids=("v:root","v:aliasparent"))),
            ("childid",proof("other",parents=("volume","aliasparent"),ids=("v:root","v:a"))),
            ("parentkey",proof("clients","v:otherparent")),
            ("parentid",proof("aliasclients","v:clients"))):
            if selection=="same":
                self.v.selections[selection]=p
            else:self.v.put(selection,p)
            with self.subTest(selection=selection):
                self.deny("CONFLICT",self.s.create_project,"Dup",selection)
        self.assertEqual(self.snapshot(),before)

    def _race(self,actions,loser="CONFLICT"):
        barrier=threading.Barrier(len(actions))
        outcomes=[]
        def worker(action):
            try:
                with closing(sqlite3.connect(self.db.as_uri()+"?mode=rw",uri=True,timeout=2)) as c:
                    s=Store(c,self.v,(EXCLUSION,));s.initialize()
                    barrier.wait(timeout=3)
                    try:outcomes.append(("OK",action(s)))
                    except ScopeError as e:outcomes.append((e.code,None))
            except BaseException as e:outcomes.append(("HARNESS_ERROR",type(e).__name__))
        workers=[threading.Thread(target=worker,args=(a,)) for a in actions]
        for t in workers:t.start()
        for t in workers:t.join(5)
        self.assertFalse(any(t.is_alive() for t in workers))
        self.assertEqual(sorted(x[0] for x in outcomes),sorted([loser,"OK"]))
        return next(x[1] for x in outcomes if x[0]=="OK")

    def test_A4_two_connections_same_root_exactly_one_commit(self):
        self._race([lambda s:s.create_project("A","a"),lambda s:s.create_project("B","a")])
        self.assertEqual(len(self.s.list_projects()),1)

    def test_A4_two_connections_same_normalized_name_exactly_one(self):
        a=self.s.create_project("A","a")
        self._race([lambda s:s.create_conversation(a.id,"Náme"),
                    lambda s:s.create_conversation(a.id,"NA\u0301ME")])
        self.assertEqual(len(self.s.list_conversations(a.id)),1)

    def test_A4_two_connections_append_cas_no_duplicate_seq_or_partial_clear(self):
        a=self.s.create_project("A","a");c=self.s.create_conversation(a.id,"C")
        self.s.save_draft(a.id,c.id,0,"unsent")
        view,msg=self._race([lambda s:s.append_message(a.id,c.id,1,"one"),
                            lambda s:s.append_message(a.id,c.id,1,"two")])
        self.assertEqual((view.revision,view.draft,msg.seq),(2,"",1))
        self.assertEqual(self.s.read_conversation(a.id,c.id),(view,(msg,)))

    def test_A4_two_connections_draft_cas_one_commit_no_message(self):
        a=self.s.create_project("A","a");c=self.s.create_conversation(a.id,"C")
        view=self._race([lambda s:s.save_draft(a.id,c.id,0,"one"),
                         lambda s:s.save_draft(a.id,c.id,0,"two")])
        self.assertEqual(view.revision,1)
        self.assertEqual(self.s.read_conversation(a.id,c.id),(view,()))

    def test_A5_root_missing_denied_changed_unsupported_reopen_and_mutations(self):
        a=self.s.create_project("A","a");c=self.s.create_conversation(a.id,"C")
        self.s.save_draft(a.id,c.id,0,"private")
        before=self.snapshot()
        for current,code in (("MISSING","HOLD_MISSING"),("DENIED","HOLD_DENIED"),
                             ("UNSUPPORTED","HOLD_UNSUPPORTED"),("CHANGED","HOLD_CHANGED"),
                             (replace(A,object_identity="other"),"HOLD_CHANGED"),
                             (replace(A,canonical_path="synthetic:changed"),"HOLD_CHANGED")):
            self.v.current[A.canonical_key]=current
            _,r=self.reopen()
            self.assertEqual(r.open_project(a.id).root_status,code)
            self.assertEqual(r.list_projects()[0].root_status,code)
            self.deny(code,r.read_conversation,a.id,c.id)
            self.deny(code,r.list_conversations,a.id)
            self.deny(code,r.save_draft,a.id,c.id,1,"other")
            self.deny(code,r.append_message,a.id,c.id,1,"other")
            self.deny(code,r.create_conversation,a.id,"other")
        self.assertEqual(self.snapshot(),before)
        self.v.current[A.canonical_key]=A
        self.assertEqual(self.s.read_conversation(a.id,c.id)[0].draft,"private")

    def test_A5_peer_missing_or_fresh_ancestor_overlap_fails_closed(self):
        a,b,ca,cb=self.two()
        before=self.snapshot()
        self.v.current[B.canonical_key]="MISSING"
        self.deny("HOLD_MISSING",self.s.read_conversation,a.id,ca.id)
        self.deny("HOLD_MISSING",self.s.save_draft,a.id,ca.id,0,"x")
        # Same immutable B anchor, freshly observed ancestry includes A.
        self.v.current[B.canonical_key]=replace(B,ancestor_keys=("volume",A.canonical_key),
                                                   ancestor_identities=("v:root",A.object_identity))
        self.deny("HOLD_CHANGED",self.s.read_conversation,a.id,ca.id)
        self.deny("HOLD_CHANGED",self.s.append_message,b.id,cb.id,0,"x")
        self.assertEqual(self.snapshot(),before)
        self.v.current[B.canonical_key]=B
        self.assertEqual(self.s.read_conversation(a.id,ca.id),(ca,()))

    def test_A5_stale_revision_no_mutation(self):
        a,b,ca,cb=self.two()
        self.s.save_draft(a.id,ca.id,0,"pending")
        before=self.snapshot()
        self.deny("CONFLICT",self.s.save_draft,a.id,ca.id,0,"other")
        self.deny("CONFLICT",self.s.append_message,a.id,ca.id,0,"other")
        self.assertEqual(self.snapshot(),before)

    def test_A6_invalid_ids_text_names_revision_and_strict_utf8(self):
        a,b,ca,cb=self.two()
        before=self.snapshot()
        for p in (True,"A"*32,"short",None,33):
            self.deny("INVALID",self.s.list_conversations,p)
        for name in ("", " "*3,"x"*81,"bad\x00name","bad\nname","\ud800",True):
            self.deny("INVALID",self.s.create_conversation,a.id,name)
        for text in ("x"*(MAX_TEXT+1),"é"*(MAX_TEXT//2+1),"bad\x00","\ud800",None,True):
            self.deny("INVALID",self.s.save_draft,a.id,ca.id,0,text)
        for rev in (True,-1,2**63,"0",None):
            self.deny("INVALID",self.s.save_draft,a.id,ca.id,rev,"x")
        for text in (""," \n\t "):
            self.deny("INVALID",self.s.append_message,a.id,ca.id,0,text)
        self.assertEqual(self.snapshot(),before)

    def test_A6_exact_byte_limits_multibyte_and_append_clears_draft(self):
        a,b,ca,cb=self.two()
        text="é"*(MAX_TEXT//2)
        v=self.s.save_draft(a.id,ca.id,0,text)
        self.assertEqual(v.draft,text)
        v,m=self.s.append_message(a.id,ca.id,1,text)
        self.assertEqual((v.draft,v.revision,m.text,m.seq),("",2,text,1))
        self.assertEqual(self.s.read_conversation(a.id,ca.id),(v,(m,)))

    def test_A6_project_and_conversation_caps(self):
        a=self.s.create_project("A","a")
        for i in range(1,MAX_PROJECTS):
            p=proof("q"+str(i));self.v.put("select"+str(i),p)
            self.s.create_project("Same","select"+str(i))
        self.assertEqual(len(self.s.list_projects()),MAX_PROJECTS)
        self.v.put("extra",proof("extra"))
        self.deny("LIMIT",self.s.create_project,"Extra","extra")
        for i in range(MAX_CONVERSATIONS):self.s.create_conversation(a.id,"C"+str(i))
        self.deny("LIMIT",self.s.create_conversation,a.id,"Extra")
        self.assertEqual(len(self.s.list_conversations(a.id)),MAX_CONVERSATIONS)

    def test_A6_message_and_aggregate_caps_exact_atomic_quota(self):
        a=self.s.create_project("A","a")
        c=self.s.create_conversation(a.id,"C");d=self.s.create_conversation(a.id,"D")
        text="x"*MAX_TEXT
        # Exact 4 MiB: all rows entered through actual append API.
        for n in range(MAX_MESSAGES):
            v,m=self.s.append_message(a.id,c.id,n,text)
            self.assertEqual(m.seq,n+1)
        self.assertEqual(MAX_MESSAGES*MAX_TEXT,MAX_PROJECT_TEXT)
        self.deny("LIMIT",self.s.append_message,a.id,c.id,MAX_MESSAGES,"extra")
        self.deny("LIMIT",self.s.save_draft,a.id,d.id,0,"x")
        self.deny("LIMIT",self.s.append_message,a.id,d.id,0,"x")
        self.assertEqual(self.s.read_conversation(a.id,d.id),(d,()))
        v,ms=self.s.read_conversation(a.id,c.id)
        self.assertEqual((v.revision,len(ms),ms[-1].seq),(MAX_MESSAGES,MAX_MESSAGES,MAX_MESSAGES))
        self.assertEqual(sum(len(x.text.encode()) for x in ms),MAX_PROJECT_TEXT)
        b=self.s.create_project("B","b");cb=self.s.create_conversation(b.id,"C")
        self.assertEqual(self.s.save_draft(b.id,cb.id,0,"ok").draft,"ok")

    def test_A6_quota_counts_draft_and_atomic_clear_reclaims_space(self):
        a=self.s.create_project("A","a");c=self.s.create_conversation(a.id,"C")
        d=self.s.create_conversation(a.id,"D")
        # Seed the dedicated fixture independently with 255 valid rows.
        text="x"*MAX_TEXT
        self.c.executemany("INSERT INTO conversation_messages VALUES (?,?,?,?)",
                           ((a.id,c.id,i,text) for i in range(1,MAX_MESSAGES)))
        self.c.execute("UPDATE conversations SET revision=? WHERE project_id=? AND id=?",(MAX_MESSAGES-1,a.id,c.id))
        self.c.commit()
        self.s.save_draft(a.id,d.id,0,text)
        self.deny("LIMIT",self.s.append_message,a.id,c.id,MAX_MESSAGES-1,"x")
        v,m=self.s.append_message(a.id,d.id,1,text)
        self.assertEqual((v.draft,m.seq),("",1))
        self.deny("LIMIT",self.s.save_draft,a.id,c.id,MAX_MESSAGES-1,"x")
        self.assertEqual(self.s.read_conversation(a.id,d.id),(v,(m,)))

    def test_A6_fk_on_verified_composite_fk_and_orphan_reopen(self):
        a,b,ca,cb=self.two()
        self.assertEqual(self.c.execute("PRAGMA foreign_keys").fetchone(),(1,))
        with self.assertRaises(sqlite3.IntegrityError):
            self.c.execute("INSERT INTO conversation_messages VALUES (?,?,?,?)",(a.id,cb.id,1,"wrong"))
        self.c.rollback()
        self.c.execute("PRAGMA foreign_keys=OFF")
        self.deny("HOLD_UNSUPPORTED",self.s.read_conversation,a.id,ca.id)
        self.c.execute("INSERT INTO conversation_messages VALUES (?,?,?,?)",(a.id,cb.id,1,"fixture orphan"))
        self.c.commit()
        self.deny("HOLD_UNSUPPORTED",self.s.initialize)
        self.assertEqual(self.c.execute("SELECT count(*) FROM conversation_messages").fetchone(),(1,))

    def test_A6_extra_trigger_and_schema_drift_refused_no_repair(self):
        a,b,ca,cb=self.two()
        before=self.snapshot()
        self.c.execute("CREATE TRIGGER forbidden AFTER UPDATE ON conversations BEGIN SELECT 1; END")
        self.deny("HOLD_UNSUPPORTED",self.s.initialize)
        self.deny("HOLD_UNSUPPORTED",self.s.save_draft,a.id,ca.id,0,"x")
        self.assertEqual(self.snapshot(),before)
        self.assertEqual(self.c.execute("SELECT count(*) FROM sqlite_schema WHERE name='forbidden'").fetchone(),(1,))

    def test_A6_partial_unknown_schema_and_version_no_migration(self):
        self.c.execute("DROP TABLE conversation_messages")
        self.deny("HOLD_UNSUPPORTED",self.s.initialize)
        self.assertIsNone(self.c.execute("SELECT name FROM sqlite_schema WHERE name='conversation_messages'").fetchone())

    def test_A6_unknown_nonempty_schema_is_not_initialized(self):
        for sql in ("DROP TABLE conversation_messages","DROP TABLE conversations","DROP TABLE projects","DROP TABLE project_scope_version",
                    "CREATE TABLE unrelated(data TEXT)","INSERT INTO unrelated VALUES ('fixture only')"):
            self.c.execute(sql)
        self.c.commit()
        self.deny("HOLD_UNSUPPORTED",self.s.initialize)
        self.assertEqual(self.c.execute("SELECT * FROM unrelated").fetchall(),[("fixture only",)])
        self.assertEqual(self.c.execute("SELECT count(*) FROM sqlite_schema").fetchone(),(1,))

    def test_A6_same_names_but_changed_constraint_refuses(self):
        self.c.execute("DROP TABLE conversation_messages")
        self.c.execute(SCHEMA[-1].replace("CHECK(seq>=1)","CHECK(seq>=0)"))
        self.deny("HOLD_UNSUPPORTED",self.s.initialize)

    def test_A6_injected_update_denial_after_message_insert_rolls_back(self):
        a,b,ca,cb=self.two()
        self.s.save_draft(a.id,ca.id,0,"unsent")
        before=self.snapshot()
        events=[]
        def auth(op,t,col,db,tr):
            if op==sqlite3.SQLITE_INSERT and t=="conversation_messages":events.append("insert")
            if op==sqlite3.SQLITE_UPDATE and t=="conversations":
                events.append("deny_update");return sqlite3.SQLITE_DENY
            return sqlite3.SQLITE_OK
        self.c.set_authorizer(auth)
        try:self.deny("STORE_ERROR",self.s.append_message,a.id,ca.id,1,"note")
        finally:self.c.set_authorizer(None)
        self.assertEqual(events[:2],["insert","deny_update"])
        self.assertEqual(self.snapshot(),before)
        self.assertFalse(self.c.in_transaction)
        self.assertEqual(self.s.read_conversation(a.id,ca.id)[0].draft,"unsent")

    def test_A6_commit_denial_rolls_back_and_no_auto_retry(self):
        a,b,ca,cb=self.two()
        before=self.snapshot()
        attempts=[]
        def auth(op,t,col,db,tr):
            if op==sqlite3.SQLITE_TRANSACTION and t=="COMMIT":
                attempts.append(t);return sqlite3.SQLITE_DENY
            return sqlite3.SQLITE_OK
        self.c.set_authorizer(auth)
        try:self.deny("STORE_ERROR",self.s.save_draft,a.id,ca.id,0,"x")
        finally:self.c.set_authorizer(None)
        self.assertEqual(attempts,["COMMIT"])
        self.assertEqual(self.snapshot(),before)

    def test_A6_nested_transaction_not_owned_or_rolled_back(self):
        self.c.execute("BEGIN")
        self.deny("STORE_ERROR",self.s.initialize)
        self.deny("STORE_ERROR",self.s.create_project,"A","a")
        self.assertTrue(self.c.in_transaction)
        self.c.rollback()
        self.assertEqual(self.snapshot(),((),(),()))

    def test_A6_temp_shadow_schema_refused_without_touching_main(self):
        a,b,ca,cb=self.two()
        before=self.snapshot()
        self.c.execute("CREATE TEMP TABLE conversations(id TEXT)")
        self.deny("HOLD_UNSUPPORTED",self.s.initialize)
        self.deny("HOLD_UNSUPPORTED",self.s.read_conversation,a.id,ca.id)
        self.c.execute("DROP TABLE temp.conversations")
        self.assertEqual(self.snapshot(),before)

    def test_A6_initialize_failure_atomic_on_empty_fixture(self):
        # Remove only this disposable fixture schema; test empty creation
        # through actual initializer, inject failure on second CREATE.
        for table in ("conversation_messages","conversations","projects","project_scope_version"):
            self.c.execute("DROP TABLE "+table)
        events=[]
        def auth(action,a,b,db,tr):
            if action==sqlite3.SQLITE_CREATE_TABLE:
                events.append(a)
                if a=="projects":return sqlite3.SQLITE_DENY
            return sqlite3.SQLITE_OK
        self.c.set_authorizer(auth)
        try:self.deny("STORE_ERROR",self.s.initialize)
        finally:self.c.set_authorizer(None)
        self.assertEqual(events,["project_scope_version","projects"])
        self.assertEqual(self.c.execute("SELECT * FROM sqlite_schema").fetchall(),[])
        self.assertFalse(self.c.in_transaction)
        self.s.initialize()
        self.assertEqual(self.snapshot(),((),(),()))

    def test_A6_busy_no_retry_or_change(self):
        a,b,ca,cb=self.two()
        before=self.snapshot()
        with closing(sqlite3.connect(self.db.as_uri()+"?mode=rw",uri=True,timeout=.05)) as c:
            r=Store(c,self.v,(EXCLUSION,));r.initialize()
            self.c.execute("BEGIN IMMEDIATE")
            try:
                self.deny("STORE_ERROR",r.save_draft,a.id,ca.id,0,"x")
                self.assertFalse(c.in_transaction)
            finally:self.c.rollback()
        self.assertEqual(self.snapshot(),before)

    def test_A6_explicit_autocommit_connections_rollback(self):
        a,b,ca,cb=self.two()
        modes=[{"isolation_level":None}]
        if hasattr(sqlite3,"LEGACY_TRANSACTION_CONTROL"):
            modes.append({"autocommit":True})
        before=self.snapshot()
        for opts in modes:
            with closing(sqlite3.connect(self.db.as_uri()+"?mode=rw",uri=True,**opts)) as c:
                r=Store(c,self.v,(EXCLUSION,));r.initialize()
                def auth(action,table,column,db,tr):
                    if action==sqlite3.SQLITE_UPDATE and table=="conversations":
                        return sqlite3.SQLITE_DENY
                    return sqlite3.SQLITE_OK
                c.set_authorizer(auth)
                try:self.deny("STORE_ERROR",r.append_message,a.id,ca.id,0,"note")
                finally:c.set_authorizer(None)
                self.assertFalse(c.in_transaction)
                self.assertEqual(self.snapshot(),before)

    def test_A6_corrupt_scoped_summary_refused(self):
        a,b,ca,cb=self.two()
        # Controlled fixture corruption: schema alone cannot certify metadata.
        self.c.execute("UPDATE conversations SET name_key='wrong' WHERE id=?",(ca.id,))
        self.c.commit()
        self.deny("HOLD_UNSUPPORTED",self.s.list_conversations,a.id)
        self.deny("HOLD_UNSUPPORTED",self.s.read_conversation,a.id,ca.id)
        self.assertEqual(self.s.read_conversation(b.id,cb.id),(cb,()))

    def test_A6_concurrent_aggregate_quota_one_winner(self):
        a=self.s.create_project("A","a");c=self.s.create_conversation(a.id,"C")
        d=self.s.create_conversation(a.id,"D");e=self.s.create_conversation(a.id,"E")
        text="x"*MAX_TEXT
        self.c.executemany("INSERT INTO conversation_messages VALUES (?,?,?,?)",
            ((a.id,c.id,i,text) for i in range(1,MAX_MESSAGES)))
        self.c.execute("UPDATE conversations SET revision=? WHERE id=?",(MAX_MESSAGES-1,c.id))
        self.c.commit()
        winner=self._race([lambda s:s.save_draft(a.id,d.id,0,text),
                           lambda s:s.save_draft(a.id,e.id,0,text)],loser="LIMIT")
        loser=e if winner.id==d.id else d
        self.assertEqual(self.s.read_conversation(a.id,loser.id),(loser,()))
        self.assertEqual(self.s.read_conversation(a.id,winner.id),(winner,()))
        self.assertEqual(winner.revision,1)

    def test_A7_exclusion_alias_identity_ancestor_and_descendant(self):
        for label,p in (
            ("same",EXCLUSION),
            ("alias",proof("other","v:protected")),
            ("inside",proof("child",parents=("volume","alias"),ids=("v:root","v:protected"))),
            ("ancestor",proof("otherparent","v:parent"))):
            if label=="ancestor":
                self.v.current[EXCLUSION.canonical_key]=replace(EXCLUSION,ancestor_keys=("volume","pkey"),
                                                               ancestor_identities=("v:root","v:parent"))
            self.v.put(label,p)
            self.deny("HOLD_DENIED",self.s.create_project,"No",label)
        self.assertEqual(self.snapshot(),((),(),()))

    def test_A7_no_verifier_or_exclusions_missing_stale_or_invalid(self):
        for verifier,ex in ((None,(EXCLUSION,)),(self.v,None),(self.v,()),(self.v,(True,))):
            self.deny("HOLD_DENIED",Store(self.c,verifier,ex).create_project,"A","a")
        self.v.current[EXCLUSION.canonical_key]="MISSING"
        self.deny("HOLD_MISSING",self.s.create_project,"A","a")
        self.assertEqual(self.snapshot(),((),(),()))

    def test_A7_synthetic_unc_reparse_and_unknown_or_malformed_proof(self):
        for label,p,code in (
            ("unc",replace(A,status="UNSUPPORTED"),"HOLD_UNSUPPORTED"),
            ("reparse",replace(A,status="DENIED"),"HOLD_DENIED"),
            ("missing","MISSING","HOLD_MISSING"),
            ("invalid",True,"HOLD_DENIED"),
            ("incomplete",replace(A,ancestor_keys=(),ancestor_identities=()),"HOLD_UNSUPPORTED")):
            self.v.selections[label]=p
            self.deny(code,self.s.create_project,"A",label)
        self.assertEqual(self.snapshot(),((),(),()))

    def test_A7_fresh_exclusion_drift_and_peer_exclusion_fail_closed(self):
        a,b,ca,cb=self.two()
        self.v.current[B.canonical_key]=replace(B,ancestor_keys=("volume","alias"),ancestor_identities=("v:root","v:protected"))
        self.deny("HOLD_DENIED",self.s.read_conversation,a.id,ca.id)
        self.v.current[B.canonical_key]=B
        self.v.current[EXCLUSION.canonical_key]=replace(EXCLUSION,object_identity="v:new")
        self.deny("HOLD_CHANGED",self.s.save_draft,a.id,ca.id,0,"x")

    def test_A8_public_api_absence_of_effectful_routes_and_no_legacy(self):
        allowed={"initialize","create_project","list_projects","open_project","create_conversation",
                 "list_conversations","read_conversation","save_draft","append_message"}
        self.assertEqual({name for name in dir(Store) if not name.startswith("_")},allowed)
        a,b,ca,cb=self.two()
        tables={x[0] for x in self.c.execute("SELECT name FROM sqlite_schema WHERE type='table'")}
        self.assertEqual(tables,{"project_scope_version","projects","conversations","conversation_messages"})
        self.assertEqual(self.s.read_conversation(a.id,ca.id),(ca,()))
        self.assertEqual(self.v.calls[0][0],"verify")
        self.assertTrue(all(call[0] in ("verify","recheck") for call in self.v.calls))


if __name__=="__main__":
    unittest.main()
