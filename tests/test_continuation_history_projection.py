"""NZ443 actual anchored new-only fixtures with independent current proof.

Use the accepted NZ439 fixture helpers for actual file bytes and actual
qualification writes during setup only. Reference mapping/approval is built
from independent raw read-only observations, not the candidate projector.
No model/provider/live profile, no actual continuation/resume.
"""
from contextlib import contextmanager,closing
from dataclasses import asdict,replace
import json
import os
import sqlite3
import threading
import unittest
from unittest.mock import patch

import adaptive_resource_budget as b
import adaptive_budget_snapshot as native
import continuation_history_projection as ch
import continuation_partial_qualification as pq
import security_control as sc
import security_state as host
import safe_artifacts as safe
import profile_guard
import test_continuation_partial_qualification as prior
import test_durable_continuation_identity as old
import test_adaptive_resource_budget as core
from test_adaptive_budget_snapshot import Fixture,MID,NOW,END,ident,digest,raw_hash

PROJECT=ident("current synthetic project")
PREVIEW=ident("independent new preview approval")


class HistoryProjectionTests(unittest.TestCase):
    def setUp(self):
        self.h=prior.PartialTests("test_B01_actual_bytes_independent_partial_exact_digest_and_no_other_effect")
        self.h.setUp()

    @contextmanager
    def fixture(self):
        with self.h.fixture() as f:yield f

    def add(self,f,ordinal,*,qualify=True,metrics=old.METRICS,state="succeeded",tag=None):
        eid,spec,folder=self.h.prepare(f,ordinal=ordinal,tag=tag or "history-"+str(ordinal),
              observations=[{"key":"alpha","value":7}] if ordinal==1 else [{"key":"beta","value":11}],
              metrics=metrics,state=state)
        if qualify:self.h.qualify(f,self.h.proof(f,eid,spec,qid=ident("history qualification "+str(ordinal))))
        return eid,spec,folder

    def raw_history(self,f):
        with closing(sqlite3.connect(f.path.as_uri()+"?mode=ro",uri=True)) as c:
            m=Fixture.load(c)
            g=c.execute("SELECT actions,calls,tokens,seconds,deadline,capabilities,routes,cloud_data,revoked,policy FROM grants WHERE mission=?",(MID,)).fetchone()
            rows=c.execute("SELECT continuation_binding,result_binding FROM executions").fetchall()
        grant=core.grant_pin(b.Grant(MID,"0"*64,g[9],bool(g[8]),*g[:4],int(g[4]),*(tuple(json.loads(x)) for x in g[5:8])))
        return m,grant,[(json.loads(v),json.loads(r) if r else None) for v,r in rows]

    def reference(self,records):
        # Independent literal translation from immutable native records.
        out=[]
        for v,_ in sorted(records,key=lambda item:item[0]["admission"]["started_event_seq"]):
            a=v["admission"];t=v["terminal"];q=v["qualification"];r=a["reservation"]
            receipt=digest(q) if q else t["result_receipt_sha256"] if a["role"] in b.TOOL_ROLES else None
            out.append(b.Execution(a["mission_id"],a["execution_id"],a["action_id"],a["step"],a["role"],
                a["destination"] or "none",a["fingerprint"],a["request_binding_sha256"],a["payload_sha256"],t["state"],
                r["calls"],r["tokens"],r["seconds"],t["observed_calls"],t["observed_tokens"],t["metrics_complete"],
                a["work_id"],a["ordinal"],receipt,True if q else None,True if q else None))
        return tuple(out)

    def inputs(self,f,items,*,permit=None,project_limit=None,changes=None,route=None,proposal_changes=None,
               witnesses_change=None,observation_changes=None):
        permit=permit or f.permit()
        m,g,records=self.raw_history(f);rows=self.reference(records);used=b.Counters(**m["used"])
        by_id={v["admission"]["execution_id"]:(v,r) for v,r in records}
        witnesses=[]
        for ordinal,(eid,spec,_) in enumerate(items,1):
            v,r=by_id[eid];q=v["qualification"]
            # For negative missing qualification/receipt fixtures a syntactically
            # valid deliberately wrong reference cannot fabricate a native row.
            w=ch.CurrentReceiptWitness("current_partial_v1",prior.VERIFIER,digest(asdict(permit)),
                digest(q) if q else core.h("absent qualification"),eid,old.WORK,ordinal,digest(asdict(spec)),
                self.h.inventory(f,r) if r and "files" in r else core.h("absent receipt"),spec,permit.as_of,NOW+90)
            witnesses.append(w)
        if witnesses_change:witnesses=list(witnesses_change(tuple(witnesses)))
        witnesses=tuple(witnesses)
        # Exact prospective request, not an actual host-generated execution.
        prompt="synthetic next director preview"
        req=sc.ExecutionRequest.create(MID,"director",{"prompt":prompt,"structured":True},destination="local",
                 data_class="LOCAL",calls=1,tokens=32768,seconds=min(int(m["deadline"])-permit.now-1,240))
        proof=b.RequestProof("local",ident("prospective correlation"),req.fingerprint,req.binding,raw_hash(req.arguments),
                             core.h("trusted synthetic context bound"),True,250)
        missions=(b.MissionUsage(MID,PROJECT,used),)
        p=b.Proposal(1,MID,g.grant_sha256,permit.checkpoint_sha256,core.inventory_pin(missions,rows),permit.as_of,
            old.WORK,ident("prospective action"),used.steps+1,len(items)+1,"director","local",raw_hash(req.arguments),
            len(items)==2,False,len(prompt.encode("utf-8")),len(prompt),64,(proof,))
        if proposal_changes:p=replace(p,**proposal_changes)
        o=native.SyntheticObservations("ISOLATED_SYNTHETIC",permit.identity.generation,permit.checkpoint_sha256,
            permit.journal_sha256,permit.ledger_sha256,permit.as_of,PROJECT,core.h("independent project binding"),True,
            project_limit or b.ProjectLimit(12,12,0,10,24,12,12*32768,600,END),(),(route or core.route("local"),),(),
            old.WORK,True,False,False,p)
        if observation_changes:o=replace(o,**observation_changes)
        return self.pin(permit,witnesses,o,p,changes=changes),rows

    @staticmethod
    def pin(permit,witnesses,o,p,*,changes=None):
        inv=digest([asdict(w) for w in witnesses])
        a=ch.PreviewApproval("continuation_preview_v1",PREVIEW,prior.VERIFIER,digest(asdict(permit)),inv,
                             digest(asdict(o)),digest(asdict(p)),old.WORK,NOW+90)
        if changes:a=replace(a,**changes)
        v=ch.CurrentVerifier("INDEPENDENT_CURRENT_SYNTHETIC_V1",permit.identity,prior.VERIFIER,prior.PRODUCER,
                             digest(asdict(permit)),inv,digest(asdict(a)))
        return permit,v,witnesses,a,o,p

    def project(self,f,args,*,expected_calls=None):
        before=f.state()
        with patch.object(host,"connect",side_effect=AssertionError("write connection forbidden")) as write, \
             patch.object(host,"write_anchor",side_effect=AssertionError("anchor publication forbidden")) as anchor, \
             patch.object(sc.SecurityControl,"reserve",side_effect=AssertionError("reserve forbidden")) as reserve, \
             patch.object(sc.SecurityControl,"dispatch",side_effect=AssertionError("dispatch forbidden")) as dispatch, \
             patch.object(sc.SecurityControl,"register_grant",side_effect=AssertionError("grant forbidden")) as grant, \
             patch.object(b,"evaluate",wraps=b.evaluate) as evaluate:
            result=ch.project(f,*args)
            for spy in (write,anchor,reserve,dispatch,grant):spy.assert_not_called()
            if expected_calls is not None:self.assertEqual(evaluate.call_count,expected_calls)
        self.assertEqual(f.state(),before)
        self.assertFalse(result.operational_authority)
        return result

    def hold(self,f,args,reason=None,*,evaluate=0):
        out=self.project(f,args,expected_calls=evaluate)
        self.assertIn(out.status,("HOLD","PARTIAL_HOLD"));self.assertIsNone(out.snapshot)
        if reason:self.assertEqual(out.reason,reason)
        if not evaluate:self.assertIsNone(out.decision)
        elif out.decision:self.assertIsNone(out.decision.route)
        return out

    def test_C01_one_current_partial_next_director_exact_mapping_and_charges(self):
        with self.fixture() as f:
            items=[self.add(f,1)];args,rows=self.inputs(f,items)
            with patch.object(safe,"read_snapshot",wraps=safe.read_snapshot) as reads:
                out=self.project(f,args,expected_calls=1)
            self.assertEqual(out.status,"ADVISORY_CONTINUE");self.assertEqual(out.snapshot.executions,rows)
            self.assertEqual(out.snapshot.used,b.Counters(1,2,0,0))
            self.assertEqual(out.decision.evidence_refs,(args[2][0].qualification_sha256,))
            self.assertEqual(out.decision.soft_remaining,1);self.assertEqual(out.decision.route,"local")
            self.assertEqual(out.decision.estimated_calls,1);self.assertEqual(out.decision.estimated_seconds,240)
            self.assertEqual(out.decision.hard_remaining.grant_calls,10)
            self.assertEqual(out.decision.hard_remaining.grant_tokens,10*32768)
            self.assertEqual(out.decision.hard_remaining.project_calls,10)
            self.assertEqual(out.decision.hard_remaining.project_tokens,10*32768)
            self.assertGreaterEqual(reads.call_count,8)
            self.assertIsNone(rows[0].receipt_sha256);self.assertIsNone(rows[0].receipt_verified)

    def test_C02_two_sequential_distinct_qualified_partials_advisory_third_director_only(self):
        with self.fixture() as f:
            items=[self.add(f,1),self.add(f,2)]
            args,rows=self.inputs(f,items)
            q1=self.h.raw(f,items[0][0])[0]["qualification"]
            # The second real work legitimately changes the sealed parent
            # stamp; only fresh current independent verification can qualify.
            self.assertNotEqual(q1["artifact_inventory_sha256"],args[2][0].artifact_inventory_sha256)
            with patch.object(host,"read_transaction",wraps=host.read_transaction) as reads:
                out=self.project(f,args,expected_calls=1);self.assertEqual(reads.call_count,3)
            self.assertEqual(out.status,"ADVISORY_CONTINUE");self.assertEqual(out.snapshot.executions,rows)
            self.assertEqual((args[-1].role,args[-1].step,args[-1].ordinal,args[-1].continuation),("director",3,3,True))
            self.assertEqual(out.snapshot.used,b.Counters(2,4,0,0));self.assertEqual(out.decision.soft_remaining,0)
            self.assertEqual(out.decision.evidence_refs,tuple(w.qualification_sha256 for w in args[2]))
            self.assertEqual(len(set(out.decision.evidence_refs)),2)
            hard=out.decision.hard_remaining
            self.assertEqual((hard.grant_actions,hard.grant_calls,hard.grant_tokens,hard.project_actions,hard.project_calls,hard.project_tokens),
                             (20,8,8*32768,20,8,8*32768))
            self.assertEqual(len(self.h.h.read(f)),4)
            self.assertEqual(native.project(f,f.permit()).reason,"SCHEMA")

    def test_C03_historical_inventory_alone_not_current_proof_and_no_second_read(self):
        with self.fixture() as f:
            items=[self.add(f,1),self.add(f,2)]
            q=self.h.raw(f,items[0][0])[0]["qualification"]
            args,_=self.inputs(f,items,witnesses_change=lambda ws:(replace(ws[0],artifact_inventory_sha256=q["artifact_inventory_sha256"]),ws[1]))
            with patch.object(host,"read_transaction",wraps=host.read_transaction) as reads:
                self.hold(f,args,"ARTIFACT");self.assertEqual(reads.call_count,1)

    def test_C04_missing_qualification_and_no_independent_witness_refused(self):
        with self.fixture() as f:
            items=[self.add(f,1,qualify=False)];args,_=self.inputs(f,items)
            with patch.object(safe,"read_snapshot",side_effect=AssertionError("unqualified artifact")) as artifact:
                self.hold(f,args,"RECEIPT");artifact.assert_not_called()
        with self.fixture() as f:
            items=[self.add(f,1)];args,_=self.inputs(f,items,witnesses_change=lambda ws:())
            with patch.object(host,"read_transaction",side_effect=AssertionError("no independent witness")) as reads:
                self.hold(f,args,"RECEIPT");reads.assert_not_called()

    def test_C05_current_independent_verifier_preview_and_producer_scope_required(self):
        with self.fixture() as f:
            args,_=self.inputs(f,[self.add(f,1)]);p,v,w,a,o,proposal=args
            for bad in ((p,None,w,a,o,proposal),(p,replace(v,scope="UNKNOWN"),w,a,o,proposal),
                        (p,replace(v,producer_id=v.verifier_id),w,a,o,proposal),
                        (p,replace(v,preview_sha256=core.h("wrong preview")),w,a,o,proposal),
                        (p,v,w,replace(a,approval_id=ident("other approval")),o,proposal)):
                with patch.object(host,"read_transaction",side_effect=AssertionError("unapproved read")) as reads:
                    self.hold(f,bad,"AUTHORITY");reads.assert_not_called()

    def test_C06_exact_original_spec_and_qualification_digest_not_self_attested(self):
        with self.fixture() as f:
            items=[self.add(f,1)]
            for mutate in (lambda w:replace(w,qualification_sha256=core.h("foreign q")),
                           lambda w:replace(w,acceptance_spec_sha256=core.h("wrong spec")),
                           lambda w:replace(w,acceptance=replace(w.acceptance,expected=(("alpha",8),("beta",11))),
                                            acceptance_spec_sha256=digest(asdict(replace(w.acceptance,expected=(("alpha",8),("beta",11))))))):
                args,_=self.inputs(f,items,witnesses_change=lambda ws:(mutate(ws[0]),))
                self.hold(f,args,"RECEIPT")

    def test_C07_actual_same_size_changed_bytes_with_fresh_pin_still_refused(self):
        with self.fixture() as f:
            items=[self.add(f,1)];path=items[0][2]/"result.txt"
            raw=path.read_bytes();path.chmod(0o600);path.write_bytes(raw.replace(b'"value":7',b'"value":8'));path.chmod(0o400)
            args,_=self.inputs(f,items)
            with patch.object(safe,"read_snapshot",wraps=safe.read_snapshot) as reads,patch.object(host,"read_transaction",wraps=host.read_transaction) as tx:
                self.hold(f,args,"ARTIFACT");self.assertGreaterEqual(reads.call_count,2);self.assertEqual(tx.call_count,1)

    def test_C08_identical_bytes_file_replacement_and_mutable_owner_hold(self):
        with self.fixture() as f:
            items=[self.add(f,1)];folder=items[0][2];path=folder/"result.txt";raw=path.read_bytes()
            folder.chmod(0o700);replacement=folder/"replacement";replacement.write_bytes(raw);replacement.chmod(0o400)
            os.replace(replacement,path);folder.chmod(0o500)
            args,_=self.inputs(f,items);self.hold(f,args,"ARTIFACT")
        with self.fixture() as f:
            items=[self.add(f,1)];items[0][2].chmod(0o700)
            args,_=self.inputs(f,items);self.hold(f,args,"ARTIFACT")

    def test_C09_lost_fixture_owner_and_stale_permit_fail_before_read(self):
        with self.fixture() as f:
            items=[self.add(f,1)];args,_=self.inputs(f,items)
            key=str(f.workspace)
            with profile_guard._LOCK:fd=profile_guard._HANDLES.pop(key)
            try:
                with patch.object(host,"read_transaction",side_effect=AssertionError("owner lost")) as reads:
                    self.hold(f,args,"FIXTURE_IDENTITY");reads.assert_not_called()
            finally:
                with profile_guard._LOCK:profile_guard._HANDLES[key]=fd
            stale=f.permit(as_of=NOW-b.MAX_AGE-1,now=NOW)
            args,_=self.inputs(f,items,permit=stale)
            self.hold(f,args,"STALE")

    def test_C10_current_checkpoint_anchor_journal_pins_and_original_cap_drift(self):
        with self.fixture() as f:
            items=[self.add(f,1)];args,_=self.inputs(f,items)
            with f.writer() as c:
                m=Fixture.load(c);m["updated"]=float(NOW+1);Fixture.save(c,m);c.commit()
            self.hold(f,args,"CHECKPOINT")
            # New independent current checkpoint pin is allowed only after
            # exact current verification; changed grant is NOT original cap.
            with f.writer() as c:
                c.execute("UPDATE grants SET actions=actions-1 WHERE mission=?",(MID,));c.commit()
            args,_=self.inputs(f,items);self.hold(f,args,"GRANT")

    def test_C11_wrong_work_ordinal_and_exact_proposal_binding_no_evaluation(self):
        with self.fixture() as f:
            items=[self.add(f,1)]
            for changes,reason in (({"ordinal":3},"PREVIEW_SCOPE"),({"role":"delegate"},"PREVIEW_SCOPE"),
                                   ({"resume_ack":True},"PREVIEW_SCOPE"),({"inventory_sha256":core.h("wrong inv")},"BINDING"),
                                   ({"work_id":ident("different work")},"BINDING"),({"step":7},"BINDING")):
                args,_=self.inputs(f,items,proposal_changes=changes);self.hold(f,args,reason)
            args,_=self.inputs(f,items,witnesses_change=lambda ws:(replace(ws[0],ordinal=2),))
            self.hold(f,args,"RECEIPT")

    def test_C12_unknown_metrics_uncertain_and_incomplete_history_hold(self):
        with self.fixture() as f:
            items=[self.add(f,1,qualify=False,metrics=None)]
            args,_=self.inputs(f,items);self.hold(f,args,"USAGE_UNKNOWN")
        with self.fixture() as f:
            items=[self.add(f,1,qualify=False,state="uncertain")]
            args,_=self.inputs(f,items);self.hold(f,args,"UNCERTAIN")
        with self.fixture() as f:
            items=[self.add(f,1),self.add(f,2)]
            args,_=self.inputs(f,items[:1]);self.hold(f,args,"RECEIPT")

    def test_C13_stop_before_and_between_reads_does_not_evaluate(self):
        with self.fixture() as f:
            args,_=self.inputs(f,[self.add(f,1)]);latch=threading.Event();latch.set()
            with patch.object(old.ae.authority,"_STOP",latch),patch.object(host,"read_transaction",side_effect=AssertionError("STOP before read")) as read:
                self.hold(f,args,"STOP");read.assert_not_called()
            latch.clear();real=host.read_transaction;calls=[]
            @contextmanager
            def stop_after(path):
                calls.append(True)
                with real(path) as c:yield c
                latch.set()
            with patch.object(old.ae.authority,"_STOP",latch),patch.object(host,"read_transaction",stop_after):
                self.hold(f,args,"STOP");self.assertEqual(calls,[True])

    def test_C14_positive_readback_failure_withholds_snapshot_and_no_evaluate(self):
        with self.fixture() as f:
            args,_=self.inputs(f,[self.add(f,1)]);real=host.read_transaction;calls=[]
            @contextmanager
            def lost(path):
                calls.append(True)
                with real(path) as c:yield c
                if len(calls)==2:raise sc.SecurityDenied("synthetic readback loss")
            with patch.object(host,"read_transaction",lost):
                self.hold(f,args,"READBACK");self.assertEqual(calls,[True,True])

    def test_C15_lost_qualification_ack_is_not_current_receipt_verification(self):
        with self.fixture() as f:
            items=[self.add(f,1,qualify=False)];eid,spec,_=items[0]
            with patch.object(host,"read_transaction",side_effect=sc.SecurityDenied("lost old readback")):
                with self.assertRaises(sc.SecurityDenied):self.h.qualify(f,self.h.proof(f,eid,spec,qid=ident("lost historical ack")))
            self.assertIsNotNone(self.h.raw(f,eid)[0]["qualification"])
            args,_=self.inputs(f,items,witnesses_change=lambda ws:())
            self.hold(f,args,"RECEIPT")
            # Positive fresh independent reconciliation, exact current bytes
            # and new preview only; not recovery/replay of the qualification.
            args,_=self.inputs(f,items);out=self.project(f,args,expected_calls=1)
            self.assertEqual(out.status,"ADVISORY_CONTINUE")

    def test_C16_missing_anchored_receipt_raw_tamper_no_reconstruction(self):
        with self.fixture() as f:
            items=[self.add(f,1)];args,_=self.inputs(f,items)
            with closing(sqlite3.connect(f.path)) as c,c:
                c.execute("UPDATE executions SET result_binding=NULL WHERE id=?",(items[0][0],))
            self.hold(f,args,"READBACK")

    def test_C17_original_legacy_schema_no_mapping_even_with_fresh_preview_pin(self):
        with self.h.h.fixture(enable=False) as f:
            f.seed_director()
            permit=f.permit();eid=ident("unmapped legacy execution")
            spec=pq.AcceptanceSpec("fixture_counts_v1",old.WORK,core.h("legacy"),prior.EXPECTED)
            w=ch.CurrentReceiptWitness("current_partial_v1",prior.VERIFIER,digest(asdict(permit)),core.h("legacy q"),
                eid,old.WORK,1,digest(asdict(spec)),core.h("legacy artifact"),spec,permit.as_of,NOW+90)
            _,p=core.fixture(role="director",ordinal=2,requested="local",route_ids=("local",))
            p=replace(p,mission_id=MID,checkpoint_sha256=permit.checkpoint_sha256,work_id=old.WORK,snapshot_as_of=permit.as_of)
            o=native.SyntheticObservations("ISOLATED_SYNTHETIC",permit.identity.generation,permit.checkpoint_sha256,
                permit.journal_sha256,permit.ledger_sha256,permit.as_of,PROJECT,core.h("legacy project"),True,
                b.ProjectLimit(12,12,0,10,24,12,12*32768,600,END),(),(core.route("local"),),(),old.WORK,True,False,False,p)
            self.hold(f,self.pin(permit,(w,),o,p),"SCHEMA")

    def test_C18_existing_evaluator_hard_cap_and_free_unknown_preserve_partial_hold(self):
        with self.fixture() as f:
            items=[self.add(f,1),self.add(f,2)]
            cap=b.ProjectLimit(12,4,0,10,24,4,4*32768,600,END)
            args,_=self.inputs(f,items,project_limit=cap)
            result=self.hold(f,args,"HARD_CAP",evaluate=1)
            self.assertEqual(result.status,"PARTIAL_HOLD");self.assertEqual(result.decision.hard_remaining.project_calls,0)
            self.assertEqual(len(result.decision.evidence_refs),2)
            args,_=self.inputs(f,items,route=replace(core.route("local"),eligible=None))
            result=self.hold(f,args,"FREE_UNKNOWN",evaluate=1)
            self.assertEqual(result.status,"PARTIAL_HOLD");self.assertEqual(len(result.decision.evidence_refs),2)

    def test_C19_all_actual_rows_include_failed_tool_zero_model_charge(self):
        with self.fixture() as f:
            items=[self.add(f,1)]
            a={"kind":"calculate","args":{"expression":"1+1","unit":"synthetic"},"evidence":[],
               "route":None,"reason":"synthetic"}
            a["fingerprint"]=raw_hash(old.dump({"kind":"calculate","args":a["args"],"evidence":[]}))
            parent=self.h.h.admit(f,old.director("tool director"))
            self.assertEqual(self.h.h.terminal(f,parent,accepted=a),"succeeded")
            req=sc.ExecutionRequest.create(MID,"calculate",a,destination="",data_class="LOCAL",calls=0,tokens=0,seconds=50)
            eid=self.h.h.admit(f,req,parent=parent)
            self.assertEqual(self.h.h.terminal(f,eid,state="failed",metrics={"requests":0,"totalTokenCount":0}),"failed")
            args,rows=self.inputs(f,items);out=self.project(f,args,expected_calls=1)
            self.assertEqual(out.status,"ADVISORY_CONTINUE");self.assertEqual(out.snapshot.executions,rows)
            self.assertEqual(out.snapshot.used,b.Counters(2,3,0,1))
            tool=next(r for r in rows if r.execution_id==eid)
            self.assertEqual((tool.role,tool.route,tool.reserved_calls,tool.reserved_tokens,tool.receipt_sha256),
                             ("calculate","none",0,0,None))
            hard=out.decision.hard_remaining
            self.assertEqual((hard.grant_actions,hard.grant_calls,hard.grant_tokens,hard.project_actions,hard.project_calls,hard.project_tokens),
                             (20,9,9*32768,20,9,9*32768))

    def test_C20_artifact_drift_between_positive_reads_never_reaches_evaluator(self):
        with self.fixture() as f:
            items=[self.add(f,1)];args,_=self.inputs(f,items);path=items[0][2]/"result.txt"
            real=host.read_transaction;calls=[]
            @contextmanager
            def change_after_first(dbpath):
                calls.append(True)
                with real(dbpath) as c:yield c
                if len(calls)==1:
                    raw=path.read_bytes();path.chmod(0o600)
                    path.write_bytes(raw.replace(b'"value":7',b'"value":8'));path.chmod(0o400)
            with patch.object(host,"read_transaction",change_after_first):
                self.hold(f,args,"ARTIFACT");self.assertEqual(calls,[True,True])

    def test_C21_stop_after_evaluator_withholds_advisory_release(self):
        with self.fixture() as f:
            args,_=self.inputs(f,[self.add(f,1)]);before=f.state();latch=threading.Event()
            actual=b.evaluate;seen=[]
            def stop_after(snapshot,proposal):
                decision=actual(snapshot,proposal);seen.append(decision.status);latch.set();return decision
            with patch.object(old.ae.authority,"_STOP",latch),patch.object(b,"evaluate",stop_after), \
                 patch.object(sc.SecurityControl,"reserve",side_effect=AssertionError("no reserve")) as reserve, \
                 patch.object(sc.SecurityControl,"dispatch",side_effect=AssertionError("no dispatch")) as dispatch:
                result=ch.project(f,*args);reserve.assert_not_called();dispatch.assert_not_called()
            self.assertEqual(seen,["ADVISORY_CONTINUE"])
            self.assertEqual(result,ch.Projection("HOLD","STOP",None,None));self.assertEqual(f.state(),before)

    def _during_evaluator_writer(self,kind,*,partial_hold=False):
        """Actual separate cooperating fixture writer, not a feature of evaluate."""
        from concurrent.futures import ThreadPoolExecutor
        with self.fixture() as f:
            items=[self.add(f,1),self.add(f,2)]
            cap=b.ProjectLimit(12,4,0,10,24,4,4*32768,600,END) if partial_hold else None
            args,_=self.inputs(f,items,project_limit=cap)
            before=f.state();permit=args[0];actual=b.evaluate
            real_connect=host.connect;writer_ids=[];read_count=[];seen=[]
            projector_tid=threading.get_ident()
            def writer():
                writer_ids.append(threading.get_ident())
                with f.writer() as c:
                    self.assertEqual(host.snapshot(c),permit.ledger_sha256)
                    if kind=="checkpoint":
                        m=Fixture.load(c);m["updated"]=float(NOW+1);Fixture.save(c,m)
                    else:
                        Fixture.event(c,"pause_requested",{"synthetic":"unbound observation"})
                    self.assertEqual(host.snapshot(c),permit.ledger_sha256)
                    c.commit()
            def checked_connect(*a,**kw):
                self.assertNotEqual(threading.get_ident(),projector_tid)
                self.assertEqual(threading.get_ident(),writer_ids[0])
                return real_connect(*a,**kw)
            real_read=host.read_transaction
            @contextmanager
            def tracked_read(path):
                read_count.append(True)
                with real_read(path) as c:yield c
            def interval(snapshot,proposal):
                self.assertEqual(read_count,[True,True])
                decision=actual(snapshot,proposal);seen.append(decision.status)
                # The actual evaluator has returned; a separate connection
                # commits during its wrapper before the projector regains control.
                with ThreadPoolExecutor(max_workers=1) as pool:
                    pool.submit(writer).result(timeout=3)
                return decision
            with patch.object(host,"connect",side_effect=checked_connect) as write, \
                 patch.object(host,"write_anchor",side_effect=AssertionError("no anchor publication")) as anchor, \
                 patch.object(host,"read_transaction",tracked_read), \
                 patch.object(sc.SecurityControl,"reserve",side_effect=AssertionError("no reserve")) as reserve, \
                 patch.object(sc.SecurityControl,"dispatch",side_effect=AssertionError("no dispatch")) as dispatch, \
                 patch.object(sc.SecurityControl,"register_grant",side_effect=AssertionError("no grant")) as grant, \
                 patch.object(b,"evaluate",side_effect=interval) as evaluate:
                result=ch.project(f,*args)
                evaluate.assert_called_once();self.assertEqual(write.call_count,1)
                for spy in (anchor,reserve,dispatch,grant):spy.assert_not_called()
            self.assertEqual(seen,["PARTIAL_HOLD" if partial_hold else "ADVISORY_CONTINUE"])
            after=f.permit()
            self.assertNotEqual(f.state()[0],before[0])
            self.assertEqual(f.anchor.read_bytes(),before[1])
            self.assertEqual(after.ledger_sha256,permit.ledger_sha256)
            with real_read(f.path) as c:self.assertEqual(host.snapshot(c),permit.ledger_sha256)
            if kind=="checkpoint":
                self.assertNotEqual(after.checkpoint_sha256,permit.checkpoint_sha256)
                self.assertEqual(after.journal_sha256,permit.journal_sha256)
            else:
                self.assertNotEqual(after.journal_sha256,permit.journal_sha256)
                self.assertEqual(after.checkpoint_sha256,permit.checkpoint_sha256)
            self.assertEqual(result,ch.Projection("HOLD","CHECKPOINT" if kind=="checkpoint" else "JOURNAL",None,None),
                             "stale advisory escaped final pin fence: "+result.status)
            self.assertEqual(read_count,[True,True,True])

    def test_C22_checkpoint_drift_during_evaluator_keeps_anchor_and_withholds(self):
        self._during_evaluator_writer("checkpoint")

    def test_C23_unbound_event_during_evaluator_keeps_anchor_and_withholds(self):
        self._during_evaluator_writer("journal")

    def test_C24_partial_hold_drift_withholds_even_evidence_decision(self):
        self._during_evaluator_writer("checkpoint",partial_hold=True)

    def test_C25_final_reader_exit_ambiguity_withholds_after_single_evaluate(self):
        with self.fixture() as f:
            args,_=self.inputs(f,[self.add(f,1)])
            real=host.read_transaction;calls=[]
            @contextmanager
            def lost(path):
                calls.append(True)
                with real(path) as c:yield c
                if len(calls)==3:raise sc.SecurityDenied("synthetic final readback loss")
            with patch.object(host,"read_transaction",lost):
                result=self.project(f,args,expected_calls=1)
            self.assertEqual(calls,[True,True,True])
            self.assertEqual(result,ch.Projection("HOLD","READBACK",None,None))

    def test_C26_unchanged_final_read_positive_exact_snapshot_and_no_effects(self):
        with self.fixture() as f:
            args,rows=self.inputs(f,[self.add(f,1)])
            real=host.read_transaction;exits=[]
            @contextmanager
            def tracked(path):
                with real(path) as c:
                    self.assertEqual(c.execute("PRAGMA query_only").fetchone(),(1,))
                    self.assertEqual(c._before,args[0].ledger_sha256)
                    yield c
                exits.append(True)
            with patch.object(host,"read_transaction",tracked):
                result=self.project(f,args,expected_calls=1)
            self.assertEqual(exits,[True,True,True])
            self.assertEqual(result.status,"ADVISORY_CONTINUE")
            self.assertEqual(result.snapshot.executions,rows)
            self.assertEqual(result.decision,b.evaluate(result.snapshot,args[-1]))
