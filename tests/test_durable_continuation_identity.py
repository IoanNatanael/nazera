"""NZ427 isolated anchored fixture primitives. No live engine entry, no
provider, real model, qualification, artifact claim or runtime continuation.
Reuses unchanged NZ418 independent synthetic owner/permit and actual locks."""
from contextlib import closing,contextmanager
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
import hashlib
import json
from pathlib import Path
import sqlite3
import tempfile
import threading
import unittest
from unittest.mock import patch

import autonomous_engine as ae
import adaptive_budget_snapshot as native
import security_control as sc
import security_state as host
from test_adaptive_budget_snapshot import Fixture,MID,NOW,END,ident,digest,raw_hash,dump

WORK=ident("work")
METRICS={"requests":1,"totalTokenCount":31}


def action(task):
    v={"kind":"delegate","args":{"task":task,"role":"engineering"},"evidence":[],"route":"local","reason":"synthetic"}
    v["fingerprint"]=hashlib.sha256(dump({"kind":v["kind"],"args":v["args"],"evidence":[]}).encode()).hexdigest()
    return v


def request(kind,arguments):
    return sc.ExecutionRequest.create(MID,kind,arguments,destination="local",data_class="LOCAL",calls=1,tokens=32768,seconds=50)


def director(tag):
    return request("director",{"prompt":"synthetic private "+tag,"structured":True})


class ContinuationTests(unittest.TestCase):
    @contextmanager
    def fixture(self,*,enable=True,receipt_schema=False):
        with tempfile.TemporaryDirectory(prefix="nz418-") as root:
            f=Fixture(Path(root))
            try:
                if receipt_schema:
                    with f.writer() as c:
                        c.execute("ALTER TABLE executions ADD COLUMN result_binding TEXT");c.commit()
                if enable:self.assertEqual(self.op(f,"enable"),"ENABLED_FIXTURE_ONLY")
                yield f
            finally:f.close()

    def op(self,f,op,**kw):
        return ae._continuation_fixture_operation(f,f.permit(),op,**kw)

    def approval(self,f,req,*,parent=None,ordinal=None,work=None,tag=""):
        permit=f.permit()
        # Separately compute the exact NZ418 grant projection, immutable hard
        # cap and request pin from actual stored rows; not candidate output.
        with closing(sqlite3.connect(f.path.as_uri()+"?mode=ro",uri=True)) as c:
            m=Fixture.load(c)
            row=c.execute("SELECT actions,calls,tokens,seconds,deadline,capabilities,routes,cloud_data,revoked,policy FROM grants WHERE mission=?",(MID,)).fetchone()
        from adaptive_resource_budget import Grant,_grant_pin
        g=Grant(MID,"0"*64,row[9],bool(row[8]),*row[:4],int(row[4]),*(tuple(json.loads(x)) for x in row[5:8]))
        cap={"mission":m["limits"],"grant":dict(zip(("actions","calls","tokens","seconds"),row[:4])),"deadline":row[4]}
        return ae._ContinuationApproval(ident(req.fingerprint+tag),MID,permit.checkpoint_sha256,permit.journal_sha256,
            _grant_pin(g),digest(cap),req.action,work,ordinal,parent,raw_hash(req.arguments),req.binding,NOW+120)

    def admit(self,f,req,**kw):
        return self.op(f,"admit",approval=self.approval(f,req,**kw),request=req)

    def read(self,f):
        with host.read_transaction(f.path) as c:
            names=[r[1] for r in c.execute("PRAGMA table_info(executions)")]
            return {r[0]:dict(zip(names,r)) for r in c.execute("SELECT * FROM executions")}

    def bind(self,f,eid):
        return json.loads(self.read(f)[eid]["continuation_binding"])

    def terminal(self,f,eid,*,accepted=None,receipt=None,metrics=METRICS,state="succeeded"):
        return self.op(f,"terminal",eid=eid,outcome=sc.ExecutionOutcome(state,state!="uncertain",state=="uncertain"),
            accepted_action=accepted,receipt=receipt,metrics=metrics)

    def accepted(self,f,tag):
        a=action(tag);eid=self.admit(f,director(tag));self.assertEqual(self.terminal(f,eid,accepted=a),"succeeded")
        return eid,a

    def receipt(self,f,eid):
        a=self.bind(f,eid)["admission"]
        # Actual disposable benign files; only receipt metadata is accepted,
        # not a qualified artifact acceptance or physical proof.
        folder=f.workspace/"steps"/a["action_id"];folder.mkdir(parents=True)
        entries=[]
        for name,role,body in (("action.json","action",b"{}"),("result.txt","evidence",b"synthetic partial")):
            p=folder/name;p.write_bytes(body);st=p.stat()
            entries.append({"path":"steps/"+a["action_id"]+"/"+name,"role":role,"size":len(body),"sha256":raw_hash(body),"dev":st.st_dev,"ino":st.st_ino})
        record={"id":a["action_id"],"execution_id":eid,"kind":a["role"],"route":"local","evidence":[],"summary":"synthetic partial","usage":METRICS,"files":[{"path":x["path"],"bytes":x["size"],"sha256":x["sha256"]} for x in entries]}
        st=folder.stat()
        return record,entries,(st.st_dev,st.st_ino)

    def test_A1_legacy_digest_unchanged_and_no_implicit_migration(self):
        with self.fixture(enable=False) as f:
            with host.read_transaction(f.path) as c:
                h=hashlib.sha256()
                for table in host.TABLES:
                    h.update(json.dumps(tuple(c.execute("SELECT sql FROM sqlite_master WHERE name=?",(table,)).fetchone()),ensure_ascii=True).encode()+b"\n")
                    for row in c.execute("SELECT * FROM "+table+" ORDER BY 1"):
                        h.update(json.dumps(tuple(row),ensure_ascii=True,allow_nan=False,separators=(",",":")).encode()+b"\n")
                self.assertEqual(h.hexdigest(),host.snapshot(c));self.assertNotIn("continuation_binding",[x[1] for x in c.execute("PRAGMA table_info(executions)")])
            self.assertEqual(native.project(f,f.permit()).reason,"PROJECT_ACCOUNT_UNVERIFIED")
            self.assertEqual(self.op(f,"enable"),"ENABLED_FIXTURE_ONLY")
            self.assertEqual(native.project(f,f.permit()).reason,"SCHEMA")
            with self.assertRaises(sc.SecurityDenied):self.op(f,"enable")

    def test_A1_both_column_orders_preserve_result_schema(self):
        for first in (False,True):
            with self.subTest(first=first),self.fixture(receipt_schema=first) as f:
                parent,a=self.accepted(f,"one")
                e=self.admit(f,request("delegate",a),parent=parent,work=WORK,ordinal=1)
                self.assertEqual(self.terminal(f,e,receipt=self.receipt(f,e)),"succeeded")
                row=self.read(f)[e];self.assertEqual(json.loads(row["result_binding"])["action_id"],self.bind(f,e)["admission"]["action_id"])
                with host.read_transaction(f.path) as c:
                    columns=[x[1] for x in c.execute("PRAGMA table_info(executions)")]
                    self.assertEqual(columns[-2:],["result_binding","continuation_binding"] if first else ["continuation_binding","result_binding"])

    def test_A1_nonempty_history_and_missing_or_wrong_anchor_refused(self):
        with self.fixture(enable=False) as f:
            f.seed_director()
            old=f.state()
            with self.assertRaises(sc.SecurityDenied):self.op(f,"enable")
            self.assertEqual(f.state(),old)
        with self.fixture(enable=False) as f:
            permit=f.permit();f.anchor.unlink()
            with self.assertRaises(sc.SecurityDenied):ae._continuation_fixture_operation(f,permit,"enable")
            self.assertFalse(f.anchor.exists())

    def test_A1_stale_pin_wrong_owner_and_direct_ddl_refused(self):
        with self.fixture(enable=False) as f:
            old=f.state();p=f.permit()
            with self.assertRaises(sc.SecurityDenied):ae._continuation_fixture_operation(f,replace(p,checkpoint_sha256="a"*64), "enable")
            with self.assertRaises(sc.SecurityDenied):ae._continuation_fixture_operation(object(),p,"enable")
            with f.writer() as c:
                c.execute("ALTER TABLE executions ADD COLUMN continuation_binding TEXT")
                with self.assertRaises(sc.SecurityDenied):c.commit()
            self.assertEqual(f.state(),old)

    def test_A2_full_request_payload_and_action_lineage_survive_clear(self):
        with self.fixture() as f:
            req=director("long-"+"X"*2000)
            a=action("delegated")
            eid=self.admit(f,req)
            v=self.bind(f,eid);ad=v["admission"]
            self.assertEqual(ad["payload_sha256"],raw_hash(req.arguments));self.assertEqual(ad["fingerprint"],req.fingerprint)
            self.assertEqual(ad["decision_id"],ad["action_id"]);self.assertIsNone(ad["decision_execution_id"])
            self.assertNotIn("synthetic private",json.dumps(v))
            self.terminal(f,eid,accepted=a)
            e=self.admit(f,request("delegate",a),parent=eid,work=WORK,ordinal=1)
            self.assertEqual(self.bind(f,e)["admission"]["decision_execution_id"],eid)
            self.assertEqual(self.bind(f,e)["admission"]["decision_id"],ad["decision_id"])
            self.assertNotEqual(self.bind(f,e)["admission"]["action_id"],ad["action_id"])

    def test_A2_binding_is_reserved_before_actual_dispatch(self):
        with self.fixture() as f:
            original=sc.SecurityControl.dispatch;seen=[]
            def spy(control,lease,req):
                c=control._connection
                row=c.execute("SELECT state,continuation_binding FROM executions WHERE id=?",(lease.execution_id,)).fetchone()
                seen.append((row[0],json.loads(row[1])["admission"]["request_binding_sha256"]))
                return original(control,lease,req)
            req=director("one")
            with patch.object(sc.SecurityControl,"dispatch",spy):self.admit(f,req)
            self.assertEqual(seen,[("reserved",req.binding)])

    def test_A3_concurrent_same_approval_one_winner_and_replay_refused(self):
        with self.fixture() as f:
            req=director("race");p=f.permit();a=self.approval(f,req);barrier=threading.Barrier(2)
            def job():
                barrier.wait()
                try:return ae._continuation_fixture_operation(f,p,"admit",approval=a,request=req)
                except sc.SecurityDenied:return None
            with ThreadPoolExecutor(max_workers=2) as pool:rs=list(pool.map(lambda _:job(),range(2)))
            self.assertEqual(sum(r is not None for r in rs),1)
            eid=next(r for r in rs if r is not None)
            self.terminal(f,eid,state="failed")
            with self.assertRaises(sc.SecurityDenied):self.admit(f,req,tag="new approval")
            self.assertEqual(len(self.read(f)),1)

    def test_A3_cross_mission_and_transplanted_parent_refused(self):
        with self.fixture() as f:
            parent,a=self.accepted(f,"original")
            req=request("delegate",a);approval=self.approval(f,req,parent=parent,work=WORK,ordinal=1)
            old=f.state()
            for bad in (replace(approval,mission_id="3"*32),replace(approval,decision_execution_id="4"*32)):
                with self.assertRaises(sc.SecurityDenied):self.op(f,"admit",approval=bad,request=req)
                self.assertEqual(f.state(),old)

    def test_A4_request_payload_grant_cap_and_deadline_drift_denied(self):
        with self.fixture() as f:
            req=director("one");ok=self.approval(f,req);old=f.state()
            for bad in (replace(ok,payload_sha256="a"*64),replace(ok,grant_sha256="a"*64),
                        replace(ok,cap_sha256="a"*64),replace(ok,expires_at=NOW+1),
                        replace(ok,request_binding_sha256="a"*64)):
                with self.assertRaises(sc.SecurityDenied):self.op(f,"admit",approval=bad,request=req)
                self.assertEqual(f.state(),old)
            with self.assertRaises(sc.SecurityDenied):self.op(f,"admit",approval=ok,request=director("different"))

    def test_A4_started_event_drift_and_malformed_binding_denied(self):
        with self.fixture() as f:
            eid=self.admit(f,director("e"))
            v=self.bind(f,eid);v["admission"]["unexpected"]="x"
            for raw in (json.dumps(v), '{"admission":'+ '"'+("x"*33000)+'"}'):
                with self.assertRaises(sc.SecurityDenied):sc._continuation_record(raw)
            with closing(sqlite3.connect(f.path)) as c:
                seq=v["admission"]["started_event_seq"]
                c.execute("UPDATE agent_events SET payload='{}' WHERE seq=?",(seq,));c.commit()
            with self.assertRaises(sc.SecurityDenied):self.terminal(f,eid,accepted=action("x"))

    def test_A5_atomic_terminal_receipt_and_event_checkpoint(self):
        with self.fixture() as f:
            p,a=self.accepted(f,"a")
            eid=self.admit(f,request("delegate",a),parent=p,work=WORK,ordinal=1)
            receipt=self.receipt(f,eid)
            self.assertEqual(self.terminal(f,eid,receipt=receipt),"succeeded")
            v=self.bind(f,eid);t=v["terminal"];row=self.read(f)[eid]
            self.assertEqual(t["result_receipt_sha256"],digest(json.loads(row["result_binding"])))
            self.assertEqual(t["result_sha256"],json.loads(row["result_binding"])["record_sha256"])
            self.assertGreater(t["terminal_event_seq"],v["admission"]["started_event_seq"])
            with host.read_transaction(f.path) as c:
                self.assertIsNone(Fixture.load(c)["inflight"])
                records=Fixture.load(c)["evidence"];self.assertEqual(len(records),1)
                self.assertEqual(digest(records[0]),t["result_sha256"])
                self.assertEqual(c.execute("SELECT kind FROM agent_events WHERE seq=?",(t["terminal_event_seq"],)).fetchone()[0],"action_finished")
            self.assertIsNone(v["qualification"])
            with self.assertRaises(sc.SecurityDenied):self.terminal(f,eid,receipt=receipt)

    def test_A5_failed_receipt_rollback_and_missing_never_qualifies(self):
        with self.fixture() as f:
            p,a=self.accepted(f,"a");eid=self.admit(f,request("delegate",a),parent=p,work=WORK,ordinal=1)
            old=f.state()
            with self.assertRaises(sc.SecurityDenied):self.terminal(f,eid,receipt=({},[],(1,1)))
            self.assertEqual(f.state(),old);self.assertIsNone(self.bind(f,eid)["terminal"])
            self.assertEqual(self.terminal(f,eid),"uncertain")
            self.assertIsNone(self.bind(f,eid)["qualification"])

    def test_A6_common_recover_conservative_no_replay(self):
        with self.fixture() as f:
            eid=self.admit(f,director("unknown"))
            ledger=sc.SecurityControl(f.path,anchored=True,clock=lambda:NOW)
            ledger.recover()
            v=self.bind(f,eid)
            self.assertEqual(v["terminal"]["state"],"uncertain");self.assertIsNone(v["terminal"]["result_sha256"])
            self.assertIsNone(v["terminal"]["observed_calls"]);self.assertFalse(v["terminal"]["metrics_complete"])
            with self.assertRaises(sc.SecurityDenied):self.admit(f,director("new"))

    def test_A6_STOP_and_generic_effect_finalize_denied(self):
        with self.fixture() as f:
            eid=self.admit(f,director("active"))
            ledger=sc.SecurityControl(f.path,anchored=True,clock=lambda:NOW)
            with self.assertRaises(sc.SecurityDenied):ledger.check_running(eid,MID)
            with self.assertRaises(sc.SecurityDenied):ledger.finalize(eid,sc.ExecutionOutcome("succeeded",True))
            with self.assertRaises(sc.SecurityDenied):ledger.reserve(director("other"))
            ledger.emergency_stop()
            self.assertEqual(self.read(f)[eid]["state"],"cancel_requested")
            self.assertEqual(self.terminal(f,eid,accepted=action("x")),"uncertain")
            self.assertIsNone(self.bind(f,eid)["terminal"]["result_sha256"])

    def test_A6_dispatch_failure_rolls_back_checkpoint_event_and_ledger(self):
        with self.fixture() as f:
            old=f.state()
            with patch.object(sc.SecurityControl,"dispatch",side_effect=sc.SecurityDenied("synthetic injected failure")):
                with self.assertRaises(sc.SecurityDenied):self.admit(f,director("fail"))
            self.assertEqual(f.state(),old);self.assertEqual(self.read(f),{})

    def test_A6_lost_readback_no_retry_and_conservative_liability(self):
        with self.fixture() as f:
            req=director("lost")
            with patch.object(host,"read_transaction",side_effect=sc.SecurityDenied("synthetic readback loss")):
                with self.assertRaises(sc.SecurityDenied):self.admit(f,req)
            self.assertEqual(len(self.read(f)),1)
            with self.assertRaises(sc.SecurityDenied):self.admit(f,req,tag="fresh")

    def test_A7_unknown_metrics_null_and_native_projection_HOLD(self):
        with self.fixture() as f:
            e=self.admit(f,director("unknown"));self.terminal(f,e,accepted=action("a"),metrics=None)
            t=self.bind(f,e)["terminal"]
            self.assertIsNone(t["observed_calls"]);self.assertIsNone(t["observed_tokens"]);self.assertFalse(t["metrics_complete"])
            self.assertEqual(native.project(f,f.permit()).reason,"SCHEMA")

    def test_A8_two_distinct_ordinals_upper_denial_and_original_charges(self):
        with self.fixture() as f:
            ids=[]
            for ordinal in (1,2):
                parent,a=self.accepted(f,"work-"+str(ordinal));eid=self.admit(f,request("delegate",a),parent=parent,work=WORK,ordinal=ordinal)
                self.terminal(f,eid,receipt=self.receipt(f,eid));ids.extend((parent,eid))
            self.assertEqual(len(set(ids)),4)
            self.assertEqual([self.bind(f,x)["admission"]["ordinal"] for x in ids],[None,1,None,2])
            parent,a=self.accepted(f,"extension")
            old=f.state()
            for ordinal in (3,4,5):
                with self.assertRaisesRegex(sc.SecurityDenied,"continuation_qualification_hold" if ordinal<5 else "continuation_ordinal_denied"):
                    self.admit(f,request("delegate",a),parent=parent,work=WORK,ordinal=ordinal)
                self.assertEqual(f.state(),old)
            with host.read_transaction(f.path) as c:
                self.assertEqual(Fixture.load(c)["used"],{"steps":3,"local":5,"cloud":0,"tool":0})
                self.assertEqual(c.execute("SELECT COUNT(*),SUM(calls) FROM executions").fetchone(),(5,5))
                self.assertTrue(all(json.loads(r[0])["qualification"] is None for r in c.execute("SELECT continuation_binding FROM executions")))

    def test_SECURITY_F01_changed_director_terminal_event_fresh_permit_refused(self):
        with self.fixture() as f:
            parent,a=self.accepted(f,"a")
            seq=self.bind(f,parent)["terminal"]["terminal_event_seq"]
            with closing(sqlite3.connect(f.path)) as c,c:
                c.execute("UPDATE agent_events SET payload='{}' WHERE seq=?",(seq,))
            before=f.state()
            with self.assertRaises(sc.SecurityDenied):self.admit(f,request("delegate",a),parent=parent,work=WORK,ordinal=1)
            self.assertEqual(f.state(),before)

    def test_SECURITY_F02_checkpoint_record_tamper_refused_even_fresh_permit(self):
        with self.fixture() as f:
            parent,a=self.accepted(f,"a");eid=self.admit(f,request("delegate",a),parent=parent,work=WORK,ordinal=1)
            self.terminal(f,eid,receipt=self.receipt(f,eid))
            with closing(sqlite3.connect(f.path)) as c,c:
                m=Fixture.load(c);m["evidence"][0]["summary"]="changed"
                Fixture.save(c,m)
            with self.assertRaises(sc.SecurityDenied):self.admit(f,director("new"))

    def test_SECURITY_F03_stop_during_success_readback_returns_hold(self):
        with self.fixture() as f:
            eid=self.admit(f,director("a"));real=host.read_transaction;latch=threading.Event()
            @contextmanager
            def race(path):
                with real(path) as c:yield c
                latch.set()
            with patch.object(ae.authority,"_STOP",latch),patch.object(host,"read_transaction",race):
                with self.assertRaises(sc.SecurityDenied):self.terminal(f,eid,accepted=action("a"))
            self.assertEqual(self.bind(f,eid)["terminal"]["state"],"succeeded")
            with self.assertRaises(sc.SecurityDenied):self.terminal(f,eid,accepted=action("a"))

    def test_SECURITY_F04_original_grant_cap_drift_terminal_uncertain(self):
        with self.fixture() as f:
            eid=self.admit(f,director("a"))
            with f.writer() as c:
                c.execute("UPDATE grants SET actions=actions-1 WHERE mission=?",(MID,));c.commit()
            self.assertEqual(self.terminal(f,eid,accepted=action("a")),"uncertain")
            self.assertIsNone(self.bind(f,eid)["terminal"]["result_sha256"])

    def test_A1_plain_boolean_not_private_owner_scope(self):
        with self.fixture() as f:
            with f.writer() as c:
                c._continuation_private=True
                control=sc.SecurityControl.in_transaction(c,clock=lambda:NOW)
                with self.assertRaises(sc.SecurityDenied):control.reserve(director("forged"))
            self.assertEqual(self.read(f),{})

    def test_A8_actual_hard_cap_exhaustion_and_no_extra_counter(self):
        with self.fixture(enable=False) as f:
            with f.writer() as c:
                m=Fixture.load(c);m["limits"]["local"]=1;Fixture.save(c,m)
                c.execute("UPDATE grants SET calls=1,tokens=32768 WHERE mission=?",(MID,));c.commit()
            self.op(f,"enable")
            self.accepted(f,"a")
            old=f.state()
            with self.assertRaises(sc.SecurityDenied):self.admit(f,director("b"))
            self.assertEqual(f.state(),old)
            with host.read_transaction(f.path) as c:self.assertEqual(Fixture.load(c)["used"]["local"],1)

    def test_A5_unscoped_direct_sql_cannot_forge_terminal_success(self):
        with self.fixture() as f:
            eid=self.admit(f,director("direct SQL"));v=self.bind(f,eid);a=v["admission"]
            before=f.state()
            with f.writer() as c:
                m=Fixture.load(c);seq=Fixture.event(c,"decision_accepted",{"id":a["action_id"],"execution_id":eid})
                t={"state":"succeeded","cleanup":1,"observed_calls":1,"observed_tokens":1,
                   "metrics_complete":True,"result_sha256":raw_hash(dump(action("x"))),"result_receipt_sha256":None,
                   "terminal_event_seq":seq,"terminal_event_sha256":host._continuation_event_sha(c,MID,seq)}
                v["terminal"]=t
                c.execute("UPDATE executions SET state='succeeded',cleanup=1,observed_calls=1,observed_tokens=1,continuation_binding=? WHERE id=?",(sc._json(v),eid))
                m["inflight"]=None;Fixture.save(c,m)
                with self.assertRaises(sc.SecurityDenied):c.commit()
            self.assertEqual(f.state(),before)

    def test_A6_anchor_publication_then_commit_failure_stays_unreconciled(self):
        with self.fixture() as f:
            before=f.state();real=host.write_anchor
            def fail_after_publish(path,pin):
                real(path,pin)
                raise sc.SecurityDenied("synthetic acknowledgment failure after anchor publication")
            with patch.object(host,"write_anchor",fail_after_publish):
                with self.assertRaises(sc.SecurityDenied):self.admit(f,director("lost publication"))
            after=f.state();self.assertEqual(after[0],before[0]);self.assertNotEqual(after[1],before[1])
            with self.assertRaises(sc.SecurityDenied):
                with host.read_transaction(f.path):pass
            with self.assertRaises(sc.SecurityDenied):self.admit(f,director("no replay"))
            self.assertEqual(f.state(),after)

    def test_A6_cancel_requested_cannot_be_promoted_or_replayed(self):
        with self.fixture() as f:
            req=director("cancel");eid=self.admit(f,req)
            ledger=sc.SecurityControl(f.path,anchored=True,clock=lambda:NOW)
            self.assertEqual(ledger.cancel(eid),"cancel_requested")
            self.assertEqual(self.terminal(f,eid,accepted=action("unused")),"uncertain")
            v=self.bind(f,eid)
            self.assertIsNone(v["terminal"]["result_sha256"])
            self.assertIsNone(v["qualification"])
            with self.assertRaises(sc.SecurityDenied):self.admit(f,req,tag="new")

    def test_A7_artifact_drift_never_qualifies_receipt_or_extensions(self):
        with self.fixture() as f:
            parent,a=self.accepted(f,"a");eid=self.admit(f,request("delegate",a),parent=parent,work=WORK,ordinal=1)
            self.terminal(f,eid,receipt=self.receipt(f,eid))
            a0=self.bind(f,eid)["admission"]
            (f.workspace/"steps"/a0["action_id"]/"result.txt").write_bytes(b"tampered synthetic artifact")
            self.assertIsNone(self.bind(f,eid)["qualification"])
            self.assertEqual(native.project(f,f.permit()).reason,"SCHEMA")
            p,a2=self.accepted(f,"extension");old=f.state()
            with self.assertRaisesRegex(sc.SecurityDenied,"continuation_qualification_hold"):
                self.admit(f,request("delegate",a2),parent=p,work=WORK,ordinal=3)
            self.assertEqual(f.state(),old)

    def test_SECURITY_F05_independently_approved_underreservation_never_reserves(self):
        with self.fixture() as f:
            def check(req,**kw):
                # Generic request remains structurally valid; the independent
                # fixture approval pins its exact smaller reservation.
                req.validate()
                a=self.approval(f,req,**kw);before=f.state()
                self.assertEqual(a.request_binding_sha256,req.binding)
                with patch.object(sc.SecurityControl,"reserve",autospec=True) as reserve:
                    with self.assertRaises(sc.SecurityDenied):self.op(f,"admit",approval=a,request=req)
                    reserve.assert_not_called()
                self.assertEqual(f.state(),before)
            for tokens in (1,32767):
                check(replace(director("small"),tokens=tokens))
            parent,a=self.accepted(f,"small-delegate")
            req=request("delegate",a)
            check(replace(req,tokens=32767),parent=parent,work=WORK,ordinal=1)
            eid=self.admit(f,req,parent=parent,work=WORK,ordinal=1)
            self.assertEqual(self.terminal(f,eid,receipt=self.receipt(f,eid)),"succeeded")
            rows=self.read(f)
            self.assertEqual([(r["calls"],r["tokens"]) for r in rows.values()],[(1,32768)]*2)
            for r in rows.values():
                self.assertEqual(json.loads(r["continuation_binding"])["admission"]["reservation"],{"calls":1,"tokens":32768,"seconds":50})

    def test_SECURITY_F05_canonical_undercharged_record_and_matching_row_refused(self):
        with self.fixture() as f:
            eid=self.admit(f,director("full"));row=self.read(f)[eid]
            raw=row["continuation_binding"]
            self.assertEqual(sc._continuation_record(raw,row)["admission"]["reservation"]["tokens"],32768)
            for calls,tokens in ((1,32767),(1,1),(0,32768),(0,0)):
                v=json.loads(raw);v["admission"]["reservation"].update(calls=calls,tokens=tokens)
                forged=dict(row,calls=calls,tokens=tokens);forged["continuation_binding"]=sc._json(v)
                with self.assertRaises(sc.SecurityDenied):sc._continuation_record(forged["continuation_binding"])
                with self.assertRaises(sc.SecurityDenied):sc._continuation_record(forged["continuation_binding"],forged)
            self.assertEqual(self.read(f)[eid],row)

    def test_SECURITY_F06_steps_cap_with_grant_headroom_and_no_refund(self):
        with self.fixture(enable=False) as f:
            # Four steps, eight grant actions and twelve local calls. The
            # fifth director would fit the grant, but not the original steps.
            with f.writer() as c:
                m=Fixture.load(c);m["limits"]["steps"]=4;Fixture.save(c,m)
                c.execute("UPDATE grants SET actions=8 WHERE mission=?",(MID,));c.commit()
            self.op(f,"enable")
            for i in range(4):
                eid=self.admit(f,director("failed-"+str(i)))
                self.assertEqual(self.terminal(f,eid,state="failed"),"failed")
            with host.read_transaction(f.path) as c:
                self.assertEqual(Fixture.load(c)["used"],{"steps":4,"local":4,"cloud":0,"tool":0})
                self.assertEqual(c.execute("SELECT COUNT(*),SUM(calls),SUM(tokens) FROM executions").fetchone(),(4,4,4*32768))
                self.assertEqual(c.execute("SELECT actions,calls,tokens FROM grants").fetchone(),(8,12,12*32768))
            before=f.state()
            with patch.object(sc.SecurityControl,"reserve",autospec=True) as reserve:
                with self.assertRaises(sc.SecurityDenied):self.admit(f,director("fifth"))
                reserve.assert_not_called()
            self.assertEqual(f.state(),before)
            # Checkpoint is not part of the old ledger digest. Independently
            # re-pin the inconsistent bytes, rather than passing a stale pin.
            with closing(sqlite3.connect(f.path)) as c,c:
                m=Fixture.load(c);m["used"]["steps"]=3;Fixture.save(c,m)
            p=f.permit();req=director("fifth-repinned");a=self.approval(f,req)
            self.assertEqual(a.checkpoint_sha256,p.checkpoint_sha256)
            self.assertEqual(a.journal_sha256,p.journal_sha256)
            before=f.state()
            with patch.object(sc.SecurityControl,"reserve",autospec=True) as reserve:
                with self.assertRaises(sc.SecurityDenied):ae._continuation_fixture_operation(f,p,"admit",approval=a,request=req)
                reserve.assert_not_called()
            self.assertEqual(f.state(),before)
            with self.assertRaises(sc.SecurityDenied):
                with host.read_transaction(f.path):pass

    def test_SECURITY_F06_each_counter_direct_sql_commit_rolls_back(self):
        with self.fixture(enable=False) as f:
            # Cloud capacity is nonzero but no cloud request is admitted.
            with f.writer() as c:
                m=Fixture.load(c);m["limits"]["cloud"]=2;m["routes"]=["gemini:fixture-a"];m["cloud_confirmed"]=True;Fixture.save(c,m)
                c.execute("UPDATE grants SET routes=?,cloud_data=? WHERE mission=?",
                          (sc._json(["gemini:fixture-a","local"]),sc._json(["LOCAL","PUBLIC"]),MID));c.commit()
            self.op(f,"enable")
            self.accepted(f,"counter")
            before=f.state()
            for key,value in (("steps",0),("local",0),("local",2),("cloud",1),("tool",1),("steps",True)):
                with self.subTest(key=key,value=value),f.writer() as c:
                    m=Fixture.load(c);m["used"][key]=value;Fixture.save(c,m)
                    with self.assertRaises(sc.SecurityDenied):c.commit()
                self.assertEqual(f.state(),before)
            with host.read_transaction(f.path) as c:
                self.assertEqual(Fixture.load(c)["used"],{"steps":1,"local":1,"cloud":0,"tool":0})

    def test_SECURITY_F06_director_steps_contiguous_in_event_order(self):
        with self.fixture() as f:
            eids=[]
            for tag in ("first","second"):
                eid=self.admit(f,director(tag));self.terminal(f,eid,state="failed");eids.append(eid)
            # Deliberately test the actual row validator, independent of the
            # outer anchor hash (which would also refuse a tampered row).
            before=f.state()
            with f.writer() as c:
                raw=c.execute("SELECT continuation_binding FROM executions WHERE id=?",(eids[1],)).fetchone()[0]
                v=json.loads(raw)
                for step in (1,3):
                    v["admission"]["step"]=step
                    c.execute("UPDATE executions SET continuation_binding=? WHERE id=?",(sc._json(v),eids[1]))
                    with self.assertRaises(sc.SecurityDenied):host._continuation_rows(c)
            self.assertEqual(f.state(),before)

    def test_SECURITY_F06_calculate_charged_stop_not_tool_and_zero_reservation(self):
        with self.fixture() as f:
            for role,args,tools_used in (("calculate",{"expression":"1+1","unit":"synthetic"},1),
                                         ("stop",{"message":"synthetic stop"},1)):
                a={"kind":role,"args":args,"evidence":[],"route":None,"reason":"synthetic"}
                a["fingerprint"]=raw_hash(dump({"kind":role,"args":args,"evidence":[]}))
                parent=self.admit(f,director(role));self.assertEqual(self.terminal(f,parent,accepted=a),"succeeded")
                req=sc.ExecutionRequest.create(MID,role,a,destination="",data_class="LOCAL",calls=0,tokens=0,seconds=50)
                eid=self.admit(f,req,parent=parent)
                row=self.read(f)[eid]
                self.assertEqual((row["calls"],row["tokens"]),(0,0))
                self.assertEqual(self.bind(f,eid)["admission"]["reservation"],{"calls":0,"tokens":0,"seconds":50})
                v=json.loads(row["continuation_binding"]);v["admission"]["reservation"].update(calls=1,tokens=32768)
                forged=dict(row,calls=1,tokens=32768,continuation_binding=sc._json(v))
                with self.assertRaises(sc.SecurityDenied):sc._continuation_record(forged["continuation_binding"],forged)
                self.assertEqual(self.terminal(f,eid,state="failed",metrics={"requests":0,"totalTokenCount":0}),"failed")
                with host.read_transaction(f.path) as c:
                    self.assertEqual(Fixture.load(c)["used"]["tool"],tools_used)
            with host.read_transaction(f.path) as c:
                self.assertEqual(Fixture.load(c)["used"],{"steps":2,"local":2,"cloud":0,"tool":1})
                self.assertEqual(c.execute("SELECT COUNT(*),SUM(calls),SUM(tokens) FROM executions").fetchone(),(4,2,65536))
                # Isolated charge classification only. Finish is not admitted
                # by this Slice A, but its original charge rule is also zero.
                records=host._continuation_rows(c)
                finish=records[eid]["admission"]
                self.assertEqual(finish["role"],"stop")
                finish["role"]="finish"
                host._continuation_reconcile(c,records)
                finish["role"]="calculate"
                with self.assertRaises(sc.SecurityDenied):host._continuation_reconcile(c,records)

    def test_SECURITY_F06_conservative_recovery_retains_charges_and_refuses_repin(self):
        with self.fixture() as f:
            failed=self.admit(f,director("failed"))
            self.assertEqual(self.terminal(f,failed,state="failed"),"failed")
            unknown=self.admit(f,director("unknown"))
            ledger=sc.SecurityControl(f.path,anchored=True,clock=lambda:NOW)
            ledger.recover()
            self.assertEqual(self.bind(f,unknown)["terminal"]["state"],"uncertain")
            with host.read_transaction(f.path) as c:
                self.assertEqual(Fixture.load(c)["used"],{"steps":2,"local":2,"cloud":0,"tool":0})
                self.assertEqual(c.execute("SELECT COUNT(*),SUM(calls),SUM(tokens) FROM executions").fetchone(),(2,2,65536))
            before=f.state()
            with f.writer() as c:
                m=Fixture.load(c);m["used"]["local"]=1;Fixture.save(c,m)
                with self.assertRaises(sc.SecurityDenied):c.commit()
            self.assertEqual(f.state(),before)

    def test_SECURITY_F06_reserved_revocation_retains_charge_in_fixture_transaction(self):
        with self.fixture() as f:
            p=f.permit();req=director("reserved-revoked");approval=self.approval(f,req)
            # Fault injection at the real reserved/bound boundary: cancel the
            # actual reserved lease instead of dispatching. Commit that
            # conservative state in an explicit checked fixture transaction;
            # never claim a successful private admission or dispatch.
            captured=[]
            def cancel_before_dispatch(control,lease,actual):
                self.assertEqual(control.cancel(lease.execution_id),"revoked")
                captured.append(lease.execution_id)
                raise sc.SecurityDenied("synthetic reserved cancellation")
            with f.writer() as c:
                host._continuation_fixture_check(c,f,p,enabled=True)
                c._continuation_private=host._ContinuationWriterScope(c,f,p)
                with patch.object(sc.SecurityControl,"dispatch",cancel_before_dispatch):
                    with self.assertRaisesRegex(sc.SecurityDenied,"synthetic reserved cancellation"):
                        ae._continuation_admit_in_writer(c,p,approval,req)
                self.assertEqual(len(captured),1)
                c.commit()
            eid=captured[0]
            self.assertEqual(self.bind(f,eid)["terminal"]["state"],"revoked")
            self.assertIsNone(self.bind(f,eid)["terminal"]["observed_calls"])
            with host.read_transaction(f.path) as c:
                self.assertEqual(Fixture.load(c)["used"],{"steps":1,"local":1,"cloud":0,"tool":0})
                self.assertEqual(c.execute("SELECT calls,tokens FROM executions").fetchone(),(1,32768))
            before=f.state()
            with self.assertRaises(sc.SecurityDenied):self.admit(f,director("no replay"))
            self.assertEqual(f.state(),before)
            with f.writer() as c:
                m=Fixture.load(c);m["used"]["steps"]=0;Fixture.save(c,m)
                with self.assertRaises(sc.SecurityDenied):c.commit()
            self.assertEqual(f.state(),before)
