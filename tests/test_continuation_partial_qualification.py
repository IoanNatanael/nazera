"""Actual anchored NZ418/NZ437 fixture; no real inference or authorization.
The test authority pins its own expected specification and independently
observes existing artifact bytes/metadata; it never uses candidate hash
projection to construct the expected record or permit.
"""
from contextlib import contextmanager,closing
from dataclasses import asdict,replace
from pathlib import Path
import json
import os
import sqlite3
import stat
import threading
import unittest
from unittest.mock import patch

import adaptive_budget_snapshot as native
import continuation_partial_qualification as pq
import security_control as sc
import security_state as host
import safe_artifacts as safe
import test_durable_continuation_identity as old
from test_adaptive_budget_snapshot import Fixture,MID,NOW,ident,digest,raw_hash

VERIFIER=ident("independent test verifier")
PRODUCER=ident("fixture producer")
QID=ident("qualification one")
EXPECTED=(("alpha",7),("beta",11))


def encode(v):
    return json.dumps(v,ensure_ascii=True,allow_nan=False,sort_keys=True,separators=(",",":")).encode("ascii")


def stat_tuple(p):
    s=p.lstat()
    return [s.st_dev,s.st_ino,s.st_uid,stat.S_IMODE(s.st_mode),s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns]


class PartialTests(unittest.TestCase):
    def setUp(self):
        # Reuse helper methods without inheriting or discovering the 36 tests.
        self.h=old.ContinuationTests("test_A1_legacy_digest_unchanged_and_no_implicit_migration")

    @contextmanager
    def fixture(self):
        with self.h.fixture() as f:
            try:yield f
            finally:
                # Restore permissions solely on the test-owned disposable files.
                steps=f.workspace/"steps"
                if steps.is_dir() and not steps.is_symlink():
                    steps.chmod(0o700)
                    for folder in steps.iterdir():
                        if folder.is_dir() and not folder.is_symlink():folder.chmod(0o700)

    def prepare(self,f,*,ordinal=1,tag="one",observations=None,metrics=old.METRICS,state="succeeded",marker=True):
        # Spec independent of any result, fixed before generating artifact bytes.
        a=old.action("synthetic counts "+tag)
        req=old.request("delegate",a)
        spec=pq.AcceptanceSpec("fixture_counts_v1",old.WORK,raw_hash(req.arguments),EXPECTED)
        parent=self.h.admit(f,old.director(tag))
        self.assertEqual(self.h.terminal(f,parent,accepted=a),"succeeded")
        eid=self.h.admit(f,req,parent=parent,work=old.WORK,ordinal=ordinal)
        ad=self.h.bind(f,eid)["admission"]
        steps=f.workspace/"steps";steps.mkdir(mode=0o700,exist_ok=True);steps.chmod(0o700)
        folder=steps/ad["action_id"];folder.mkdir(mode=0o700)
        action={"version":"fixture_action_v1",**{k:ad[k] for k in ("execution_id","action_id","work_id","ordinal","payload_sha256")}}
        if not marker:action["work_id"]=ident("foreign")
        result={"version":"fixture_counts_v1","action_id":ad["action_id"],"work_id":old.WORK,"ordinal":ordinal,
                "observations":[{"key":"alpha","value":7}] if observations is None else observations}
        files=[]
        for name,role,body in (("action.json","action",encode(action)),("result.txt","evidence",encode(result))):
            path=folder/name;path.write_bytes(body);path.chmod(0o400);st=path.lstat()
            files.append({"path":"steps/"+ad["action_id"]+"/"+name,"role":role,"size":len(body),"sha256":raw_hash(body),"dev":st.st_dev,"ino":st.st_ino})
        st=folder.lstat();record={"id":ad["action_id"],"execution_id":eid,"kind":"delegate","route":"local","evidence":[],
            "summary":"synthetic fixed counts","usage":metrics or {},"files":[{"path":x["path"],"bytes":x["size"],"sha256":x["sha256"]} for x in files]}
        receipt=(record,files,(st.st_dev,st.st_ino))
        if state=="succeeded":self.assertEqual(self.h.terminal(f,eid,receipt=receipt,metrics=metrics),"succeeded")
        else:self.assertEqual(self.h.terminal(f,eid,state=state,metrics=metrics),state)
        folder.chmod(0o500);steps.chmod(0o500)
        return eid,spec,folder

    def raw(self,f,eid):
        with closing(sqlite3.connect(f.path.as_uri()+"?mode=ro",uri=True)) as c:
            raw,receipt=c.execute("SELECT continuation_binding,result_binding FROM executions WHERE id=?",(eid,)).fetchone()
        return json.loads(raw),json.loads(receipt) if receipt is not None else None

    def inventory(self,f,receipt):
        steps=f.workspace/"steps";folder=steps/receipt["action_id"]
        # Independently reproduce specified canonical data, not candidate code.
        return digest({"steps":stat_tuple(steps),"folder":stat_tuple(folder),
            "files":[{"entry":x,"stamp":stat_tuple(f.workspace/x["path"])} for x in receipt["files"]]})

    def proof(self,f,eid,spec,*,qid=QID,permit=None,**change):
        permit=permit or f.permit()
        v,r=self.raw(f,eid);a=v["admission"];t=v["terminal"]
        # Failed/unsealed receipts have no valid digest; intentionally supply
        # syntactically valid wrong refs to exercise actual terminal gate.
        inv=self.inventory(f,r) if r and "files" in r else "a"*64
        approval=pq.PartialApproval("partial_approval_v1",qid,VERIFIER,PRODUCER,digest(asdict(permit)),MID,eid,
            a["action_id"],a["decision_id"],a["work_id"],a["ordinal"],digest(a),digest(t),t["result_sha256"] or "b"*64,
            t["result_receipt_sha256"] or "c"*64,inv,digest(asdict(spec)),NOW+90)
        approval=replace(approval,**change)
        verifier=self.verifier(permit,spec,approval)
        return permit,verifier,approval

    def verifier(self,permit,spec,approval):
        return pq.FixtureVerifier("INDEPENDENT_SYNTHETIC_PARTIAL_V1",permit.identity,
            approval.verifier_id,approval.producer_id,digest(asdict(approval)),spec)

    def qualify(self,f,proof):
        with patch.object(sc.SecurityControl,"reserve",side_effect=AssertionError("reserve forbidden")) as res,patch.object(sc.SecurityControl,"dispatch",side_effect=AssertionError("dispatch forbidden")) as dispatch:
            try:return pq.qualify_fixture(f,*proof)
            finally:res.assert_not_called();dispatch.assert_not_called()

    def denied(self,f,proof):
        before=f.state()
        with self.assertRaisesRegex(sc.SecurityDenied,"^continuation_partial_hold$"):self.qualify(f,proof)
        self.assertEqual(f.state(),before)

    def expected_q(self,proof):
        p,v,a=proof
        return {"version":"partial_v1","qualification_id":a.qualification_id,"verifier_id":v.verifier_id,
            **{k:getattr(a,k) for k in ("mission_id","execution_id","action_id","decision_id","work_id","ordinal",
             "admission_sha256","terminal_sha256","result_sha256","result_receipt_sha256","artifact_inventory_sha256","acceptance_spec_sha256")},
            "verified_checkpoint_sha256":p.checkpoint_sha256,"verified_journal_sha256":p.journal_sha256,
            "verified_at":p.now,"partial":True}

    def test_B01_actual_bytes_independent_partial_exact_digest_and_no_other_effect(self):
        with self.fixture() as f:
            eid,spec,folder=self.prepare(f);proof=self.proof(f,eid,spec)
            oldrow=self.h.read(f)[eid];before=f.permit()
            with patch.object(safe,"read_snapshot",wraps=safe.read_snapshot) as reads:
                result=self.qualify(f,proof)
            q=self.expected_q(proof);self.assertEqual(result,pq.QualificationReceipt(digest(q)))
            self.assertFalse(result.operational_authority);self.assertGreaterEqual(reads.call_count,6)
            newrow=self.h.read(f)[eid];v=json.loads(newrow["continuation_binding"])
            self.assertEqual(v,{**json.loads(oldrow["continuation_binding"]),"qualification":q})
            self.assertEqual({k:v for k,v in oldrow.items() if k!="continuation_binding"},{k:v for k,v in newrow.items() if k!="continuation_binding"})
            after=f.permit();self.assertEqual((after.checkpoint_sha256,after.journal_sha256),(before.checkpoint_sha256,before.journal_sha256))
            self.assertNotEqual(after.ledger_sha256,before.ledger_sha256)
            with host.read_transaction(f.path) as c:
                self.assertEqual(Fixture.load(c)["used"],{"steps":1,"local":2,"cloud":0,"tool":0})
                self.assertEqual(c.execute("SELECT COUNT(*),SUM(calls),SUM(tokens) FROM executions").fetchone(),(2,2,65536))
            self.assertNotIn(str(folder),encode(q).decode());self.assertNotIn("synthetic fixed counts",encode(q).decode())
            self.assertEqual(native.project(f,f.permit()).reason,"SCHEMA")

    def test_B02_no_verifier_producer_self_qualification_or_unpinned_approval(self):
        with self.fixture() as f:
            eid,spec,_=self.prepare(f);p,v,a=self.proof(f,eid,spec)
            for proof in ((p,None,a),(p,True,a),(p,replace(v,approval_sha256="0"*64),a),
                          (p,v,replace(a,qualification_id=ident("other")))):
                with patch.object(safe,"read_snapshot",side_effect=AssertionError("no file read")) as reads:
                    self.denied(f,proof);reads.assert_not_called()
            self.denied(f,self.proof(f,eid,spec,verifier_id=PRODUCER))
            self.assertIsNone(self.h.bind(f,eid)["qualification"])

    def test_B03_identity_receipt_acceptance_and_fixture_transplant_refused(self):
        with self.fixture() as f:
            eid,spec,_=self.prepare(f)
            for change in ({"mission_id":ident("foreign")},{"execution_id":ident("foreign")},{"action_id":ident("foreign")},
                           {"decision_id":ident("foreign")},{"work_id":ident("foreign")},{"ordinal":2},
                           {"admission_sha256":"a"*64},{"terminal_sha256":"b"*64},{"result_receipt_sha256":"c"*64},
                           {"result_sha256":"d"*64},{"acceptance_spec_sha256":"e"*64},{"artifact_inventory_sha256":"f"*64}):
                self.denied(f,self.proof(f,eid,spec,**change))
            p,v,a=self.proof(f,eid,spec)
            with self.fixture() as other:self.denied(other,(p,v,a))
            self.assertIsNone(self.h.bind(f,eid)["qualification"])

    def test_B04_fresh_pin_after_same_size_byte_drift_still_fails_receipt_snapshot(self):
        with self.fixture() as f:
            eid,spec,folder=self.prepare(f);oldproof=self.proof(f,eid,spec)
            path=folder/"result.txt";raw=path.read_bytes();self.assertIn(b'"value":7',raw)
            path.chmod(0o600);path.write_bytes(raw.replace(b'"value":7',b'"value":8'));path.chmod(0o400)
            self.denied(f,oldproof)
            fresh=self.proof(f,eid,spec)
            with patch.object(safe,"read_snapshot",wraps=safe.read_snapshot) as reads:
                self.denied(f,fresh);self.assertGreaterEqual(reads.call_count,2)
            self.assertIsNone(self.h.bind(f,eid)["qualification"])

    def test_B05_file_replacement_identical_bytes_and_extra_entry_refused(self):
        with self.fixture() as f:
            eid,spec,folder=self.prepare(f);path=folder/"result.txt";original=path.read_bytes()
            folder.chmod(0o700);replacement=folder/"replacement";replacement.write_bytes(original);replacement.chmod(0o400)
            os.replace(replacement,path);folder.chmod(0o500)
            self.denied(f,self.proof(f,eid,spec))
        with self.fixture() as f:
            eid,spec,folder=self.prepare(f);folder.chmod(0o700)
            (folder/"extra.txt").write_bytes(b"synthetic extra");folder.chmod(0o500)
            self.denied(f,self.proof(f,eid,spec))

    def test_B06_folder_owner_protection_or_missing_artifact_refused(self):
        with self.fixture() as f:
            eid,spec,folder=self.prepare(f);proof=self.proof(f,eid,spec)
            folder.chmod(0o700);self.denied(f,proof);self.denied(f,self.proof(f,eid,spec))
            (folder/"result.txt").unlink();folder.chmod(0o500);self.denied(f,proof)
        with self.fixture() as f:
            eid,spec,folder=self.prepare(f);proof=self.proof(f,eid,spec)
            steps=folder.parent;steps.chmod(0o700);self.denied(f,proof);self.denied(f,self.proof(f,eid,spec))

    def test_B07_actual_wrong_complete_or_asserted_partial_not_accepted(self):
        for observations in ([],[{"key":"alpha","value":8}],[{"key":"alpha","value":True}],
                             [{"key":"alpha","value":7},{"key":"beta","value":11}],
                             [{"key":"other","value":7}],[{"key":"alpha","value":7,"partial":True}]):
            with self.subTest(observations=observations),self.fixture() as f:
                eid,spec,_=self.prepare(f,observations=observations);self.denied(f,self.proof(f,eid,spec))
        with self.fixture() as f:
            eid,spec,_=self.prepare(f,marker=False);self.denied(f,self.proof(f,eid,spec))

    def test_B08_failed_and_unknown_metrics_refuse_before_artifact_read(self):
        for state,metrics in (("failed",old.METRICS),("uncertain",old.METRICS),("succeeded",None)):
            with self.subTest(state=state),self.fixture() as f:
                eid,spec,_=self.prepare(f,state=state,metrics=metrics)
                with patch.object(safe,"read_snapshot",side_effect=AssertionError("no read")) as reads:
                    self.denied(f,self.proof(f,eid,spec));reads.assert_not_called()
                self.assertIsNone(self.h.bind(f,eid)["qualification"])

    def test_B09_expired_stale_approval_and_checkpoint_pin_refused(self):
        with self.fixture() as f:
            eid,spec,_=self.prepare(f);oldproof=self.proof(f,eid,spec)
            self.denied(f,self.proof(f,eid,spec,expires_at=NOW))
            stale=f.permit(as_of=NOW-native.budget.MAX_AGE-1,now=NOW)
            self.denied(f,self.proof(f,eid,spec,permit=stale))
            with f.writer() as c:
                m=Fixture.load(c);m["updated"]=float(NOW+1);Fixture.save(c,m);c.commit()
            self.denied(f,oldproof)
            self.assertIsNone(self.h.bind(f,eid)["qualification"])

    def test_B10_duplicate_qualification_fresh_pin_and_cross_execution_qid(self):
        with self.fixture() as f:
            first,spec,_=self.prepare(f);firstproof=self.proof(f,first,spec);self.qualify(f,firstproof)
            self.denied(f,firstproof);self.denied(f,self.proof(f,first,spec,qid=ident("new approval")))
            second,spec2,_=self.prepare(f,ordinal=2,tag="two")
            self.denied(f,self.proof(f,second,spec2))
            # Transplant an actual other successful anchored receipt, not a
            # random bad hash, under a separately re-pinned second approval.
            first_receipt=self.h.bind(f,first)["terminal"]["result_receipt_sha256"]
            self.denied(f,self.proof(f,second,spec2,qid=ident("transplant q"),result_receipt_sha256=first_receipt))
            self.qualify(f,self.proof(f,second,spec2,qid=ident("second q")))
            self.assertIsNotNone(self.h.bind(f,first)["qualification"]);self.assertIsNotNone(self.h.bind(f,second)["qualification"])
            p,a=self.h.accepted(f,"third")
            before=f.state()
            for ordinal in (3,4):
                with self.assertRaisesRegex(sc.SecurityDenied,"continuation_qualification_hold"):
                    self.h.admit(f,old.request("delegate",a),parent=p,ordinal=ordinal,work=old.WORK)
                self.assertEqual(f.state(),before)

    def test_B11_raw_sql_cannot_append_replace_or_clear_qualification(self):
        with self.fixture() as f:
            eid,spec,_=self.prepare(f);proof=self.proof(f,eid,spec)
            v=self.h.bind(f,eid);v["qualification"]=self.expected_q(proof);before=f.state()
            with f.writer() as c:
                c.execute("UPDATE executions SET continuation_binding=? WHERE id=?",(sc._json(v),eid))
                with self.assertRaises(sc.SecurityDenied):c.commit()
            self.assertEqual(f.state(),before)
            self.qualify(f,proof);before=f.state();pinned=self.h.bind(f,eid)
            for q in (None,{**pinned["qualification"],"qualification_id":ident("replace")}):
                v={**pinned,"qualification":q}
                with f.writer() as c:
                    c.execute("UPDATE executions SET continuation_binding=? WHERE id=?",(sc._json(v),eid))
                    with self.assertRaises(sc.SecurityDenied):c.commit()
                self.assertEqual(f.state(),before)

    def test_B12_cannot_mutate_other_ledger_cell_in_qualification_commit(self):
        with self.fixture() as f:
            eid,spec,_=self.prepare(f);proof=self.proof(f,eid,spec);real=host.HostConnection.commit;entered=[]
            def inject(db):
                if getattr(db,"_continuation_qualification",None):
                    entered.append(db.execute("UPDATE executions SET expiry=expiry-1 WHERE id<>?",(eid,)).rowcount)
                return real(db)
            with patch.object(host.HostConnection,"commit",inject):self.denied(f,proof)
            self.assertEqual(entered,[1]);self.assertIsNone(self.h.bind(f,eid)["qualification"])

    def test_B13_stop_before_and_during_artifact_read_no_commit(self):
        with self.fixture() as f:
            eid,spec,_=self.prepare(f);proof=self.proof(f,eid,spec);latch=threading.Event();latch.set()
            with patch.object(old.ae.authority,"_STOP",latch),patch.object(safe,"read_snapshot",side_effect=AssertionError("no read")) as reads:
                self.denied(f,proof);reads.assert_not_called()
            latch.clear();real=safe.read_snapshot
            def read(*a,**kw):
                result=real(*a,**kw);latch.set();return result
            with patch.object(old.ae.authority,"_STOP",latch),patch.object(safe,"read_snapshot",read):self.denied(f,proof)
            self.assertIsNone(self.h.bind(f,eid)["qualification"])

    def test_B14_lost_readback_after_commit_is_spent_no_retry(self):
        with self.fixture() as f:
            eid,spec,_=self.prepare(f);proof=self.proof(f,eid,spec)
            with patch.object(host,"read_transaction",side_effect=sc.SecurityDenied("synthetic lost readback")):
                with self.assertRaisesRegex(sc.SecurityDenied,"continuation_partial_hold"):self.qualify(f,proof)
            self.assertEqual(self.h.bind(f,eid)["qualification"],self.expected_q(proof))
            self.denied(f,self.proof(f,eid,spec,qid=ident("no retry")))

    def test_B15_anchor_published_then_commit_lost_never_reanchors(self):
        with self.fixture() as f:
            eid,spec,_=self.prepare(f);proof=self.proof(f,eid,spec);before=f.state();real=host.write_anchor
            def fail(path,pin):
                real(path,pin);raise sc.SecurityDenied("synthetic lost publication")
            with patch.object(host,"write_anchor",fail):
                with self.assertRaisesRegex(sc.SecurityDenied,"continuation_partial_hold"):self.qualify(f,proof)
            after=f.state();self.assertEqual(after[0],before[0]);self.assertNotEqual(after[1],before[1])
            self.assertIsNone(self.raw(f,eid)[0]["qualification"])
            with self.assertRaises(sc.SecurityDenied):
                with host.read_transaction(f.path):pass
            self.denied(f,proof)

    def test_B16_artifact_drift_after_commit_before_readback_returns_hold(self):
        with self.fixture() as f:
            eid,spec,folder=self.prepare(f);proof=self.proof(f,eid,spec);real=host.read_transaction
            @contextmanager
            def drift(path):
                target=folder/"result.txt";target.chmod(0o600);target.write_bytes(b"changed after commit");target.chmod(0o400)
                with real(path) as c:yield c
            with patch.object(host,"read_transaction",drift):
                with self.assertRaisesRegex(sc.SecurityDenied,"continuation_partial_hold"):self.qualify(f,proof)
            self.assertEqual(self.h.bind(f,eid)["qualification"],self.expected_q(proof))
            self.denied(f,self.proof(f,eid,spec,qid=ident("no requalify")))

    def test_B17_stop_after_commit_remains_historical_only_and_revocation_unchanged(self):
        with self.fixture() as f:
            eid,spec,_=self.prepare(f);proof=self.proof(f,eid,spec);latch=threading.Event();real=host.read_transaction
            @contextmanager
            def stop(path):
                with real(path) as c:yield c
                latch.set()
            with patch.object(host,"read_transaction",stop),patch.object(old.ae.authority,"_STOP",latch):
                with self.assertRaisesRegex(sc.SecurityDenied,"continuation_partial_hold"):self.qualify(f,proof)
            q=self.h.bind(f,eid)["qualification"];self.assertEqual(q,self.expected_q(proof))
            ledger=sc.SecurityControl(f.path,anchored=True,clock=lambda:NOW);ledger.emergency_stop()
            self.assertTrue(ledger.status()["stopped"]);self.assertEqual(self.h.bind(f,eid)["qualification"],q)
            self.denied(f,self.proof(f,eid,spec,qid=ident("no restart")))

    def test_B18_owner_lock_observation_lost_refused_before_artifact_read(self):
        import profile_guard
        with self.fixture() as f:
            eid,spec,_=self.prepare(f);proof=self.proof(f,eid,spec)
            key=str(f.workspace)
            with profile_guard._LOCK:held=profile_guard._HANDLES.pop(key)
            try:
                with patch.object(safe,"read_snapshot",side_effect=AssertionError("owner lost")) as reads:
                    self.denied(f,proof);reads.assert_not_called()
            finally:
                with profile_guard._LOCK:profile_guard._HANDLES[key]=held

    def test_B19_real_precommit_artifact_drift_rolls_back_original_anchor(self):
        with self.fixture() as f:
            eid,spec,folder=self.prepare(f);proof=self.proof(f,eid,spec)
            real=host.HostConnection.commit;entered=[]
            def inject(db):
                if getattr(db,"_continuation_qualification",None):
                    entered.append(True);target=folder/"result.txt";target.chmod(0o600)
                    target.write_bytes(b"synthetic precommit drift");target.chmod(0o400)
                return real(db)
            with patch.object(host.HostConnection,"commit",inject):self.denied(f,proof)
            self.assertEqual(entered,[True]);self.assertIsNone(self.h.bind(f,eid)["qualification"])

    def test_B20_concurrent_same_exact_approval_one_durable_qualification(self):
        from concurrent.futures import ThreadPoolExecutor
        with self.fixture() as f:
            eid,spec,_=self.prepare(f);proof=self.proof(f,eid,spec);barrier=threading.Barrier(2)
            def job():
                barrier.wait()
                try:return pq.qualify_fixture(f,*proof)
                except sc.SecurityDenied:return None
            with patch.object(sc.SecurityControl,"reserve",side_effect=AssertionError("reserve forbidden")) as res,patch.object(sc.SecurityControl,"dispatch",side_effect=AssertionError("dispatch forbidden")) as dispatch:
                with ThreadPoolExecutor(max_workers=2) as pool:
                    results=list(pool.map(lambda _:job(),range(2)))
                res.assert_not_called();dispatch.assert_not_called()
            self.assertEqual(sum(r is not None for r in results),1)
            self.assertEqual(self.h.bind(f,eid)["qualification"],self.expected_q(proof))
            self.denied(f,self.proof(f,eid,spec,qid=ident("fresh rejected")))
