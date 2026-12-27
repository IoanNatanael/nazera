"""NZ418 actual product HostConnection and SecurityControl, synthetic setup.

No autonomous runtime import/launch; exact source DDL/checkpoint/journal shapes
and actual ledger methods seed a private disposable fixture. Raw setup writes
are only fixture provisioning/fault injection, never projection. No model or
provider, no quota store, no native Windows claim.
"""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing,contextmanager
from dataclasses import asdict,replace,FrozenInstanceError
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import tempfile
import threading
import unittest
from unittest.mock import patch

import adaptive_resource_budget as b
import adaptive_budget_snapshot as a
import profile_guard
import security_control as sc
import security_state as host
import stop_signal

from test_adaptive_resource_budget import route,account,NOW,END,POLICY_PIN,ident,h,binding,inventory_pin,grant_pin

MID="1"*32;SOURCE="2"*32;PROJECT="3"*32;WORK="4"*32
PRIVATE="SYNTHETIC_PRIVATE_SENTINEL_DO_NOT_PROJECT"


def raw_hash(s):
    return hashlib.sha256(s.encode("utf-8") if isinstance(s,str) else s).hexdigest()


def digest(obj):
    return hashlib.sha256(json.dumps(obj,ensure_ascii=True,allow_nan=False,sort_keys=True,
                      separators=(",",":")).encode("ascii")).hexdigest()


def fid(p):
    s=p.lstat();return s.st_dev,s.st_ino,s.st_uid


def dump(v):return json.dumps(v,ensure_ascii=False,allow_nan=False,sort_keys=True)


class Fixture(a.FixtureOwner):
    def __init__(self,root,cloud=False):
        self.profile=root/"profile";self.workspace=self.profile/"workspace"
        self.path=self.workspace/"studio.sqlite";self.anchor=host.anchor_path(self.path)
        self.handles={}
        for p in (self.profile,self.workspace):
            p.mkdir(mode=0o700);profile_guard.acquire(p);self.handles[p]=profile_guard._HANDLES[str(p)]
        self.generation=ident("generation"+str(root))
        routes=["gemini:fixture-a"] if cloud else []
        limits={"steps":12,"local":12,"cloud":4 if cloud else 0,"tool":10,"seconds":600}
        m={"schema":1,"id":MID,"title":PRIVATE,"goal":PRIVATE,"mode":"live","director":"local",
            "local_model":"synthetic-model","routes":routes,"cloud_confirmed":cloud,
            "public_network":False,"lab":False,"require_review":False,"engineering_models":[],
            "limits":limits,"used":{"steps":0,"local":0,"cloud":0,"tool":0},
            "status":"running","created":float(NOW-1),"updated":float(NOW),"deadline":float(END),
            "pause_requested":False,"inflight":None,"invalid":0,"attempts":{},"evidence":[],
            "reviews":[],"observations":[],"uncertain":[],"diagnostics":[],"report":None,
            "reason":"","security_granted":True}
        with closing(host.connect(self.path)) as db,db:
            db.execute("PRAGMA foreign_keys=ON")
            db.execute("BEGIN IMMEDIATE")
            db.execute("CREATE TABLE IF NOT EXISTS missions (id TEXT PRIMARY KEY, payload TEXT NOT NULL)")
            db.execute("CREATE TABLE IF NOT EXISTS agent_missions (id TEXT PRIMARY KEY, payload TEXT NOT NULL)")
            db.execute("CREATE TABLE IF NOT EXISTS agent_events (seq INTEGER PRIMARY KEY AUTOINCREMENT, mission TEXT NOT NULL REFERENCES agent_missions(id), created REAL NOT NULL, kind TEXT NOT NULL, payload TEXT NOT NULL)")
            db.execute("CREATE INDEX IF NOT EXISTS agent_events_mission ON agent_events(mission,seq)")
            db.execute("CREATE TABLE IF NOT EXISTS agent_journal_meta (singleton INTEGER PRIMARY KEY CHECK(singleton=1), source_id TEXT NOT NULL, schema_version TEXT NOT NULL)")
            db.execute("INSERT INTO agent_journal_meta VALUES(1,?,?)",(SOURCE,"1.0"))
            c=sc.SecurityControl.in_transaction(db,install=True,clock=lambda:NOW)
            calls=limits["local"]+limits["cloud"]
            c.register_grant(sc.MissionGrant(MID,frozenset({"calculate","isa","finish","stop","inspect","director","delegate","review"}),
                frozenset(["local",*routes]),limits["steps"]*2,calls,calls*32768,600,float(END),
                frozenset({"PUBLIC","LOCAL"} if cloud else {"PUBLIC"})))
            c.acquire_activity(MID,"autonomous")
            db.execute("INSERT INTO agent_missions VALUES (?,?)",(MID,dump(m)))
            self.event(db,"created",{"director":"local","limits":limits,"routes":routes,"mode":"live","engineering_models":[]})
            self.event(db,"started",{"acknowledged_interruption":False})
        self.identity=self.observe()

    def observe(self):
        locks=[]
        with profile_guard._LOCK:
            for p,fd in self.handles.items():
                if profile_guard._HANDLES.get(str(p))!=fd:raise RuntimeError("lock missing")
                st=os.fstat(fd)
                if (st.st_dev,st.st_ino,st.st_uid)!=fid(p/".nazera-process.lock"):raise RuntimeError("lock changed")
                locks.append((str(p),fd,st.st_dev,st.st_ino,st.st_uid))
        return a.FixtureIdentity("ISOLATED_SYNTHETIC",self.generation,MID,SOURCE,
            str(self.profile),str(self.workspace),str(self.path),fid(self.profile),fid(self.workspace),
            fid(self.path),tuple(locks),os.getpid())

    def close(self):
        with profile_guard._LOCK:
            for p,fd in self.handles.items():
                if profile_guard._HANDLES.get(str(p))==fd:
                    del profile_guard._HANDLES[str(p)];os.close(fd)

    @staticmethod
    def load(db):
        return json.loads(db.execute("SELECT payload FROM agent_missions WHERE id=?",(MID,)).fetchone()[0])
    @staticmethod
    def save(db,m):
        db.execute("UPDATE agent_missions SET payload=? WHERE id=?",(dump(m),MID))
    @staticmethod
    def event(db,kind,payload):
        return db.execute("INSERT INTO agent_events(mission,created,kind,payload) VALUES(?,?,?,?)",
                          (MID,float(NOW),kind,dump(payload))).lastrowid

    @contextmanager
    def writer(self,timeout=.1):
        with closing(host.connect(self.path,must_exist=True,timeout=timeout)) as db:
            db.execute("PRAGMA foreign_keys=ON")
            db.execute("BEGIN IMMEDIATE")
            try:yield db
            finally:
                if db.in_transaction:db.rollback()

    def permit(self,as_of=NOW,now=NOW):
        # Independent test-side reference observes actual fixture row bytes;
        # production projection hashes them opaquely and never returns raw.
        raw=self.anchor.read_bytes()
        ledger=json.loads(raw)["sha256"]
        with closing(sqlite3.connect(self.path.as_uri()+"?mode=ro",uri=True)) as db:
            payload=db.execute("SELECT CAST(payload AS BLOB) FROM agent_missions WHERE id=?",(MID,)).fetchone()[0]
            rows=db.execute("SELECT seq,kind,created,CAST(payload AS BLOB) FROM agent_events WHERE mission=? ORDER BY seq",(MID,)).fetchall()
            journal=[{"seq":i,"kind":k,"created":float(t),"payload_sha256":raw_hash(p)} for i,k,t,p in rows]
        return a.FixturePermit(self.identity,raw_hash(raw),ledger,raw_hash(payload),digest(journal),as_of,now)

    def state(self):
        return raw_hash(self.path.read_bytes()),self.anchor.read_bytes()

    def mutate(self,fn):
        with self.writer() as db:
            m=self.load(db);fn(m);self.save(db,m);db.commit()

    def seed_director(self,*,state="succeeded",inflight=False):
        """Actual ledger transactions during fixture setup; no actual effect."""
        with self.writer() as db:
            m=self.load(db)
            m["used"]["steps"]+=1;m["used"]["local"]+=1
            step=m["used"]["steps"]
            seq=self.event(db,"decision_started",{"phase":"decision","step":step,"route":"local",
                                                    "context":{"synthetic":PRIVATE}})
            c=sc.SecurityControl.in_transaction(db,clock=lambda:NOW)
            req=sc.ExecutionRequest.create(MID,"director",{"prompt":PRIVATE,"structured":True},
                       destination="local",data_class="LOCAL",calls=1,tokens=32768,seconds=240)
            lease=c.reserve(req)
            if state=="revoked":c.cancel(lease.execution_id)
            else:
                c.dispatch(lease,req)
                if not inflight:
                    c.finalize(lease.execution_id,sc.ExecutionOutcome(state,state!="uncertain",state=="uncertain",1,100))
            if inflight:
                m["inflight"]={"phase":"decision","step":step,"route":"local","started_event_seq":seq,
                               "security_execution":lease.execution_id,"security_seconds":240}
            else:
                journal={"version":"1.0","phase":"decision","step":step,"started_event_seq":seq,
                         "operational_status":"succeeded" if state=="succeeded" else "failed",
                         "causes":[],"usage":{"requests":1,"totalTokenCount":100},
                         "model_version":None,"artifact_digests":[],"evidence_id":None,"result_summary":None}
                self.event(db,"action_rejected" if state=="succeeded" else "decision_rejected",{"journal":journal})
            self.save(db,m);db.commit()
        return lease.execution_id

    def seed_delegate(self,inflight=False):
        director=self.seed_director()
        aid=ident("native action")
        # Actual synthetic artifact files for seal metadata only. Reader may
        # not access them, and content verification is deliberately absent.
        folder=self.workspace/"autonomous"/MID/"steps"/aid
        folder.mkdir(parents=True,mode=0o700)
        st=folder.stat();entries=[]
        for name,value,role in (("action.json","{}","action"),("result.txt","fixture evidence","evidence")):
            path=folder/name;path.write_text(value,encoding="utf-8");fs=path.stat()
            entries.append({"path":"steps/"+aid+"/"+name,"size":fs.st_size,
                            "sha256":raw_hash(path.read_bytes()),"role":role,"dev":fs.st_dev,"ino":fs.st_ino})
        with self.writer() as db:
            m=self.load(db);m["used"]["local"]+=1
            action={"kind":"delegate","route":"local","evidence":[],"fingerprint":h("native action fingerprint"),
                    "args":{"role":"synthetic","task":PRIVATE}}
            ck={k:action[k] for k in ("kind","route","evidence","fingerprint")}
            c=sc.SecurityControl.in_transaction(db,clock=lambda:NOW)
            req=sc.ExecutionRequest.create(MID,"delegate",action,destination="local",
                       data_class="LOCAL",calls=1,tokens=32768,seconds=240)
            lease=c.reserve(req);c.dispatch(lease,req)
            c.bind_autonomous_action(lease.execution_id,MID,aid,"delegate",req.binding,ck)
            seq=self.event(db,"action_started",{"id":aid,"step":1,"kind":"delegate","route":"local",
                "action":ck,"context":{"synthetic":PRIVATE}})
            if inflight:
                m["attempts"][action["fingerprint"]]=["running"]
                m["inflight"]={"phase":"action","step":1,"id":aid,"action":ck,
                    "started_event_seq":seq,"security_action_binding":raw_hash(dump(action)),
                    "security_execution":lease.execution_id,"security_seconds":240}
                self.save(db,m);db.commit()
                return director,lease.execution_id,aid,folder
            c.finalize(lease.execution_id,sc.ExecutionOutcome("succeeded",True,False,1,100))
            record={"id":aid,"execution_id":lease.execution_id,"kind":"delegate","route":"local",
                    "evidence":[],"summary":PRIVATE,
                    "files":[{"path":r["path"],"bytes":r["size"],"sha256":r["sha256"]} for r in entries],
                    "usage":{"requests":1,"totalTokenCount":100}}
            c.seal_autonomous_result(MID,lease.execution_id,aid,"delegate","succeeded","evidence",
                                     record,entries,(st.st_dev,st.st_ino),ck)
            m["attempts"][action["fingerprint"]]=["success"]
            m["evidence"].append(record)
            self.event(db,"action_finished",{"id":aid,"kind":"delegate","status":"running",
                "journal":{"version":"1.0","phase":"action","step":1,"started_event_seq":seq,
                           "operational_status":"succeeded","evidence_id":aid}})
            self.save(db,m);db.commit()
        return director,lease.execution_id,aid,folder

    def synthetic_inputs(self,permit,cloud=False,requested="local",**changes):
        native_routes=(("gemini:fixture-a","local") if cloud else ("local",))
        calls=16 if cloud else 12
        caps=("calculate","delegate","director","finish","inspect","isa","review","stop")
        g=grant_pin(b.Grant(MID,"0"*64,POLICY_PIN,False,24,calls,calls*32768,600,END,
                           caps,tuple(sorted(native_routes)),("LOCAL","PUBLIC") if cloud else ("PUBLIC",)))
        # Core grant uses actual register_grant sorted capabilities/data fields.
        inv=inventory_pin((b.MissionUsage(MID,PROJECT,b.Counters(0,0,0,0)),),())
        request=sc.ExecutionRequest.create(MID,"director",{"prompt":"synthetic prospective","structured":True},
                    destination="local",calls=1,tokens=32768,seconds=240)
        payload=h("approved synthetic payload")
        q=b.RequestProof("local",ident("prospective correlation"),request.fingerprint,request.binding,payload,
                         h("synthetic context proof"),True,250)
        p=b.Proposal(1,MID,g.grant_sha256,permit.checkpoint_sha256,inv,permit.as_of,WORK,
                     ident("next action"),1,1,"director",requested,payload,False,False,
                     200,100,64,(q,))
        o=a.SyntheticObservations("ISOLATED_SYNTHETIC",permit.identity.generation,permit.checkpoint_sha256,
            permit.journal_sha256,permit.ledger_sha256,permit.as_of,PROJECT,h("independent project fixture"),True,
            b.ProjectLimit(60,60,60,60,120,100,100*32768,600,END),
            (account("gemini"),) if cloud else (),tuple(route(r) for r in native_routes),(),WORK,
            True,False,False,p)
        return replace(o,**changes),p


class SnapshotTests(unittest.TestCase):
    def fixture(self,cloud=False):
        temp=tempfile.TemporaryDirectory(prefix="nz418-")
        f=Fixture(Path(temp.name),cloud)
        self.addCleanup(temp.cleanup);self.addCleanup(f.close)
        return f

    def hold(self,f,reason=None,permit=None,**kwargs):
        result=a.project(f,permit or f.permit(),**kwargs)
        self.assertIn(result.status,("HOLD","PARTIAL_HOLD"))
        if reason:self.assertEqual(result.reason,reason)
        self.assertFalse(result.operational_authority)
        self.assertIsNone(result.snapshot)
        self.assertNotIn(PRIVATE,repr(result))
        return result

    def test_native_empty_history_actual_read_only_core_advisory(self):
        f=self.fixture()
        permit=f.permit();o,p=f.synthetic_inputs(permit)
        before=f.state()
        result=a.project(f,permit,o,p)
        self.assertEqual((result.status,result.reason),("ADVISORY_CONTINUE","ADVISORY"))
        self.assertEqual(result.snapshot.used,b.Counters(0,0,0,0))
        self.assertEqual(result.native.grant.policy_sha256,sc.POLICY.identity)
        self.assertEqual(result.native.grant.calls,12)
        self.assertEqual(result.native.original_deadline,float(END))
        self.assertEqual(result.native.events[0].kind,"created")
        self.assertEqual(result.native.executions,())
        self.assertEqual(result.decision,b.evaluate(result.snapshot,p))
        self.assertEqual(result.native.checkpoint_sha256,permit.checkpoint_sha256)
        self.assertNotIn(PRIVATE,repr(result))
        self.assertFalse(result.operational_authority)
        self.assertEqual(f.state(),before)
        with self.assertRaises(FrozenInstanceError):result.native.status="changed"

    def test_explicit_synthetic_project_and_account_observation_required(self):
        f=self.fixture(True);permit=f.permit();o,p=f.synthetic_inputs(permit,cloud=True)
        self.hold(f,"PROJECT_ACCOUNT_UNVERIFIED",permit)
        self.hold(f,"PROJECT_ACCOUNT_UNVERIFIED",permit,observations=replace(o,project_complete=None),proposal=p)
        self.hold(f,"PROJECT_ACCOUNT_UNVERIFIED",permit,observations=replace(o,checkpoint_sha256=h("stale")),proposal=p)
        result=a.project(f,permit,o,p)
        self.assertEqual(result.status,"ADVISORY_CONTINUE")
        self.assertEqual(result.snapshot.accounts,o.accounts)
        self.assertEqual(result.snapshot.scope,"ISOLATED_SYNTHETIC")
        self.assertEqual(result.native.approved_routes,("gemini:fixture-a","local"))

    def test_core_exact_proposal_binding_and_stop_policy_no_duplicate_math(self):
        f=self.fixture();permit=f.permit();o,p=f.synthetic_inputs(permit)
        result=self.hold(f,"BINDING",permit,observations=o,proposal=replace(p,payload_sha256=h("changed")))
        self.assertIsNotNone(result.decision)
        self.hold(f,"PRO_DISABLED",permit,observations=replace(o,pro_enabled=True),proposal=p)

    def test_director_history_native_exact_charges_identity_gap_not_synthetic(self):
        f=self.fixture();eid=f.seed_director()
        before=f.state()
        result=self.hold(f,"NATIVE_IDENTITY_GAP")
        n=result.native
        self.assertEqual(n.used,b.Counters(1,1,0,0))
        self.assertEqual(len(n.executions),1)
        e=n.executions[0]
        self.assertEqual((e.execution_id,e.role,e.reserved_calls,e.reserved_tokens,e.reserved_seconds,e.state),
                         (eid,"director",1,32768,240,"succeeded"))
        self.assertIsNone(e.action_id);self.assertIsNone(e.step);self.assertIsNone(e.payload_sha256)
        self.assertIsNone(e.work_id);self.assertIsNone(e.ordinal);self.assertIsNone(e.partial)
        self.assertIsNone(result.decision)
        self.assertEqual(f.state(),before)

    def test_native_terminal_delegate_metadata_receipt_not_artifact_or_work_proof(self):
        f=self.fixture();director,eid,aid,folder=f.seed_delegate()
        before=f.state()
        result=self.hold(f,"NATIVE_IDENTITY_GAP")
        self.assertEqual(result.native.used,b.Counters(1,2,0,0))
        self.assertEqual(result.native.evidence_count,1)
        e=next(x for x in result.native.executions if x.execution_id==eid)
        self.assertEqual(e.action_id,aid)
        self.assertTrue(e.receipt.anchored_metadata_match)
        self.assertFalse(e.receipt.artifact_content_verified)
        self.assertIsNone(e.step);self.assertIsNone(e.payload_sha256)
        self.assertIsNone(e.work_id);self.assertIsNone(e.ordinal);self.assertIsNone(e.partial)
        self.assertNotIn(str(folder),repr(result))
        self.assertEqual(f.state(),before)
        # Native receipt metadata is not evidence that current artifact bytes
        # are intact. The read-only module cannot open or verify the file.
        (folder/"result.txt").write_text("different fixture bytes")
        self.assertEqual(self.hold(f,"NATIVE_IDENTITY_GAP").native.executions,result.native.executions)

    def test_native_partial_inflight_step_exact_no_history_fabrication(self):
        f=self.fixture();eid=f.seed_director(inflight=True)
        result=self.hold(f,"INFLIGHT")
        self.assertEqual(result.native.inflight.security_execution,eid)
        self.assertEqual(result.native.inflight.step,1)
        self.assertEqual(result.native.executions[0].step,1)
        self.assertIsNone(result.native.executions[0].action_id)

    def test_native_inflight_action_pending_receipt_exact_checkpoint_digest(self):
        f=self.fixture();_,eid,aid,_=f.seed_delegate(inflight=True)
        result=self.hold(f,"INFLIGHT")
        current=result.native.inflight
        e=next(row for row in result.native.executions if row.execution_id==eid)
        self.assertEqual((e.action_id,e.step,e.payload_sha256),(aid,1,current.action_payload_sha256))
        self.assertEqual(e.receipt.checkpoint_sha256,current.action_checkpoint_sha256)
        self.assertFalse(e.receipt.anchored_metadata_match)
        f.mutate(lambda m:m["inflight"]["action"].update(fingerprint=h("changed checkpoint")))
        self.hold(f,"RECEIPT_MISMATCH")

    def test_native_counter_understates_ledger_or_event_hold(self):
        f=self.fixture();f.seed_director()
        f.mutate(lambda m:m["used"].update(local=0))
        result=self.hold(f,"UNRECONCILED")
        self.assertEqual(result.native.executions[0].reserved_tokens,32768)
        other=self.fixture();other.seed_director()
        other.mutate(lambda m:m["used"].update(steps=2))
        self.hold(other,"UNRECONCILED")

    def test_uncertain_and_revoked_charge_retained_no_unknown_replay(self):
        f=self.fixture();eid=f.seed_director(state="uncertain")
        result=self.hold(f,"UNCERTAIN")
        self.assertEqual(result.native.executions[0].execution_id,eid)
        self.assertEqual(result.native.executions[0].reserved_tokens,32768)
        other=self.fixture();eid=other.seed_director(state="revoked")
        r=self.hold(other,"NATIVE_IDENTITY_GAP")
        self.assertEqual(r.native.used.local,1)
        self.assertTrue(r.native.executions[0].revoked_no_start)
        self.assertEqual(r.native.executions[0].reserved_tokens,32768)
        with other.writer() as db:
            db.execute("UPDATE executions SET transport_started=1 WHERE id=?",(eid,))
            db.commit()
        self.assertIsNone(self.hold(other,"REVOKED_UNCONFIRMED").native)

    def test_counter_gap_empty_ledger_hold_not_discount(self):
        f=self.fixture()
        f.mutate(lambda m:m["used"].update(steps=1,local=1))
        result=self.hold(f,"UNRECONCILED")
        self.assertEqual(result.native.used,b.Counters(1,1,0,0))
        self.assertEqual(result.native.executions,())
        self.assertIsNone(result.decision)

    def test_duplicate_fingerprint_actual_anchored_rows_refused(self):
        f=self.fixture();eid=f.seed_director()
        with f.writer() as db:
            db.execute("""INSERT INTO executions(id,mission,policy,fingerprint,binding,action,destination,
                calls,tokens,seconds,expiry,operation_deadline,state,cleanup,observed_calls,observed_tokens)
                SELECT ?,mission,policy,fingerprint,binding,action,destination,calls,tokens,seconds,expiry,
                       operation_deadline,state,cleanup,observed_calls,observed_tokens FROM executions WHERE id=?""",
                (ident("duplicate execution"),eid))
            db.commit()
        self.assertIsNone(self.hold(f,"DUPLICATE").native)

    def test_missing_and_mismatched_execution_or_receipt_refused(self):
        f=self.fixture();eid=f.seed_director(inflight=True)
        f.mutate(lambda m:m["inflight"].update(security_execution=ident("missing execution")))
        self.hold(f,"UNRECONCILED")
        other=self.fixture();_,eid,_,_=other.seed_delegate()
        other.mutate(lambda m:m["evidence"][0].update(summary="altered synthetic record"))
        self.hold(other,"RECEIPT_MISMATCH")
        another=self.fixture();eid=another.seed_director()
        with another.writer() as db:
            db.execute("UPDATE executions SET binding=? WHERE id=?",(h("wrong bound request"),eid))
            db.commit()
        self.hold(another,"LEDGER")

    def test_grant_revoked_invalid_policy_and_deadline_refused(self):
        f=self.fixture()
        with f.writer() as db:
            db.execute("UPDATE grants SET revoked=1");db.commit()
        self.hold(f,"GRANT")
        other=self.fixture()
        with other.writer() as db:
            db.execute("UPDATE grants SET deadline=deadline+1");db.commit()
        self.hold(other,"GRANT")
        another=self.fixture()
        with another.writer() as db:
            db.execute("UPDATE grants SET revoked=2");db.commit()
        self.hold(another,"GRANT")

    def test_unknown_schema_other_mission_and_missing_anchor(self):
        f=self.fixture()
        with f.writer() as db:
            db.execute("CREATE TABLE unsupported(x)");db.commit()
        self.hold(f,"SCHEMA")
        other=self.fixture()
        with other.writer() as db:
            db.execute("INSERT INTO agent_missions VALUES(?,?)",(ident("other"),"{}"));db.commit()
        self.hold(other,"SCOPE")
        another=self.fixture();permit=another.permit();another.anchor.unlink()
        self.hold(another,"READBACK",permit)

    def test_unanchored_checkpoint_and_journal_independent_pins_detect_drift(self):
        f=self.fixture();permit=f.permit()
        before=f.anchor.read_bytes()
        f.mutate(lambda m:m.update(goal="changed synthetic text"))
        self.assertEqual(f.anchor.read_bytes(),before)
        self.hold(f,"CHECKPOINT",permit)
        other=self.fixture();permit=other.permit()
        with other.writer() as db:
            self.event_unused=other.event(db,"pause_requested",{"synthetic":True});db.commit()
        self.hold(other,"JOURNAL",permit)

    def test_stop_marker_and_ledger_stop_independent(self):
        f=self.fixture();permit=f.permit();stop_signal.request(f.workspace)
        with patch.object(host,"read_transaction",side_effect=AssertionError("must not open")) as read:
            self.hold(f,"STOP",permit)
            read.assert_not_called()
        other=self.fixture()
        with other.writer() as db:
            c=sc.SecurityControl.in_transaction(db,clock=lambda:NOW)
            c.emergency_stop();db.commit()
        result=self.hold(other,"STOP")
        self.assertTrue(result.native.stopped)

    def test_read_spanning_ledger_prepublication_refuses_no_stale_projection(self):
        f=self.fixture();permit=f.permit()
        read_entered=threading.Event();published=threading.Event();resume=threading.Event()
        actual=a._native
        write=host.write_anchor
        def observed(db,p):
            result=actual(db,p)
            read_entered.set()
            if not resume.wait(3):raise RuntimeError("barrier")
            return result
        def publish(path,sha):
            write(path,sha);published.set()
        def writer():
            self.assertTrue(read_entered.wait(3))
            with f.writer(.03) as db:
                db.execute("UPDATE control SET stopped=1")
                with self.assertRaises(sqlite3.OperationalError):db.commit()
                db.rollback()
        with patch.object(a,"_native",observed),patch.object(host,"write_anchor",publish):
            with ThreadPoolExecutor(2) as pool:
                reading=pool.submit(a.project,f,permit)
                writing=pool.submit(writer)
                try:
                    self.assertTrue(published.wait(3))
                    writing.result(timeout=3)
                finally:resume.set()
                result=reading.result(timeout=3)
        self.assertEqual((result.status,result.reason),("HOLD","READBACK"))
        self.assertIsNone(result.native);self.assertIsNone(result.snapshot)
        self.assertNotEqual(f.anchor.read_bytes(),json.dumps({"schema":1,"sha256":permit.ledger_sha256},sort_keys=True).encode())

    def test_owner_identity_and_stale_observation_refuse_before_effect(self):
        f=self.fixture();permit=f.permit()
        with patch.object(f,"observe",return_value=replace(f.identity,database_id=(0,0,0))):
            self.hold(f,"FIXTURE_IDENTITY",permit)
        self.hold(f,"STALE",replace(permit,now=NOW+31))

    def test_zero_effect_spies_readonly_runtime_and_core_invoked_once(self):
        f=self.fixture();permit=f.permit();o,p=f.synthetic_inputs(permit)
        before=f.state()
        real_eval=b.evaluate
        with patch.object(host,"connect",side_effect=AssertionError("writer")) as connect,             patch.object(host,"write_anchor",side_effect=AssertionError("anchor")) as write,             patch.object(sc.SecurityControl,"reserve",side_effect=AssertionError("reserve")) as reserve,             patch.object(sc.SecurityControl,"dispatch",side_effect=AssertionError("dispatch")) as dispatch,             patch.object(sc.SecurityControl,"register_grant",side_effect=AssertionError("grant")) as grant,             patch.object(b,"evaluate",wraps=real_eval) as evaluate:
            result=a.project(f,permit,o,p)
            self.assertEqual(result.status,"ADVISORY_CONTINUE")
            for spy in (connect,write,reserve,dispatch,grant):spy.assert_not_called()
            evaluate.assert_called_once_with(result.snapshot,p)
        self.assertEqual(f.state(),before)


if __name__=="__main__":unittest.main()
