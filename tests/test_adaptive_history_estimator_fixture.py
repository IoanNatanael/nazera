"""Actual SecurityControl SQLite job ledger; synthetic timestamps/observations."""
from dataclasses import replace
import sqlite3
import unittest
import subprocess
import os
import sys
from pathlib import Path

import adaptive_history_estimator_fixture as h
from security_control import SecurityControl,MissionGrant,ExecutionRequest,ExecutionOutcome
from test_adaptive_resource_budget import ident,GEM,NOW

SCOPE=h.Scope(ident("project"),"software-test","delegate",GEM,ident("model"),ident("account"))
BASE=h.JobBaseline(SCOPE,h.Amount(2,200,30),h.Amount(8,262144,600))


class Owner(h.FixtureAuthority):
    def __init__(self,a):
        self.a=a
        self.used=False
        self.count=0
        self.drift=False
    def approved(self):
        return self.a
    def observe(self):
        self.count+=1
        return replace(self.a,stop=True) if self.drift and self.count>=3 else replace(self.a)
    def claim(self,a):
        if self.used or a is not self.a:
            return False
        self.used=True
        return True


class Jobs:
    """Independent synthetic fixture observation producer."""
    def __init__(self):
        self.db=sqlite3.connect(":memory:")
        self.db.execute("PRAGMA foreign_keys=ON")
        self.clock=[NOW-1000]
        self.db.execute("BEGIN IMMEDIATE")
        SecurityControl.in_transaction(self.db,install=True,clock=lambda:self.clock[0])
        self.db.commit()
    def close(self):
        self.db.close()

    def job(self,i,calls,tokens,duration,*,scope=SCOPE,state="succeeded",expired=False):
        self.db.execute("PRAGMA query_only=0")
        self.db.execute("BEGIN IMMEDIATE")
        self.clock[0]=NOW-1000+i*10
        c=SecurityControl.in_transaction(self.db,clock=lambda:self.clock[0])
        mid=ident(f"job-{i}")
        c.register_grant(MissionGrant(mid,frozenset({scope.role}),frozenset({scope.route}),
                         16,16,16*32768,600,NOW+600,frozenset({"PUBLIC","LOCAL"})))
        witnesses=[]
        for n in range(calls):
            req=ExecutionRequest.create(mid,scope.role,{"synthetic":f"{i}-{n}"},destination=scope.route,
                                        calls=1,tokens=32768,seconds=180,data_class="PUBLIC")
            started=self.clock[0]
            lease=c.reserve(req);c.dispatch(lease,req)
            self.clock[0]+=duration
            final=c.finalize(lease.execution_id,ExecutionOutcome("succeeded",state!="uncertain",
                                                     state=="uncertain",1,tokens))
            assert final==state
            witnesses.append(h.ExecutionWitness(lease.execution_id,req.fingerprint,req.binding,started,
                                self.clock[0],1,tokens,1,32768,180))
        self.db.commit()
        return h.JobReceipt(ident(f"receipt-{i}"),ident(f"observer-{i}"),mid,scope,self.clock[0],
                            NOW if expired else NOW+3600,tuple(witnesses))

    def owner(self,receipts,base=BASE,**changes):
        self.db.execute("PRAGMA query_only=1")
        approval=h.Approval(h.VERSION,ident("approval"),self.db,base.scope,h.digest(base),
                            h.digest(receipts),NOW,True,False,True)
        return Owner(replace(approval,**changes))

    def estimate(self,receipts,base=BASE,owner=None,**changes):
        owner=self.owner(receipts,base) if owner is None else owner
        args=dict(now=NOW,enabled=True,stop=False)
        args.update(changes)
        return h.estimate(owner,owner.a,self.db,base,receipts,**args)


class Tests(unittest.TestCase):
    def setUp(self):
        self.jobs=Jobs()
        self.addCleanup(self.jobs.close)

    def five(self):
        return tuple(self.jobs.job(i,calls,tokens,duration) for i,(calls,tokens,duration)
                     in enumerate(((1,80,10),(2,90,15),(2,100,20),(3,150,20),(4,160,20)),1))

    def test_actual_ledger_p90_observed_reserved_static_floor(self):
        receipts=self.five()
        before=self.jobs.db.total_changes
        result=self.jobs.estimate(receipts)
        self.assertEqual(result.status,"ADVISORY_ONLY")
        self.assertEqual((result.jobs,result.excluded),(5,0))
        self.assertEqual(result.observed_p90,h.Amount(4,640,80))
        self.assertEqual(result.reserved_p90,h.Amount(4,131072,720))
        self.assertEqual(result.planning_proposal,h.Amount(4,640,80))
        self.assertEqual(result.unchanged_hard,BASE.hard)
        self.assertFalse(result.operational_authority);self.assertFalse(result.cap_change);self.assertFalse(result.learning_change)
        self.assertEqual(result.evidence_sha256,h.digest(receipts))
        self.assertEqual(self.jobs.db.total_changes,before)
        self.assertEqual(self.jobs.db.execute("SELECT COUNT(*) FROM executions").fetchone(),(12,))

    def test_scope_expiry_uncertain_and_insufficient(self):
        receipts=self.five()
        extras=(self.jobs.job(6,1,100,10,scope=replace(SCOPE,project=ident("other"))),
                self.jobs.job(7,1,100,10,scope=replace(SCOPE,model=ident("different"))),
                self.jobs.job(8,1,100,10,scope=replace(SCOPE,account=ident("different"))),
                self.jobs.job(9,1,100,10,scope=replace(SCOPE,objective="research-check")),
                self.jobs.job(10,1,100,10,expired=True),
                self.jobs.job(11,1,100,10,state="uncertain"))
        result=self.jobs.estimate(receipts+extras)
        self.assertEqual((result.jobs,result.excluded),(5,6))
        self.assertEqual(result.evidence_sha256,h.digest(receipts))
        few=self.jobs.estimate(receipts[:4]+extras)
        self.assertEqual((few.status,few.jobs,few.excluded),("INSUFFICIENT_EVIDENCE",4,6))
        self.assertIsNone(few.planning_proposal)

    def test_static_floor_and_hard_cap_never_changed(self):
        receipts=self.five()
        high=replace(BASE,static=h.Amount(5,1000,100))
        result=self.jobs.estimate(receipts,high)
        self.assertEqual(result.planning_proposal,high.static)
        tight=replace(BASE,hard=h.Amount(3,262144,600))
        result=self.jobs.estimate(receipts,tight)
        self.assertEqual(result.status,"HOLD_HARD_CAP")
        self.assertEqual(result.unchanged_hard,tight.hard)
        self.assertFalse(result.cap_change)

    def test_exact_receipt_mismatch_and_duplicate_hold(self):
        receipts=self.five()
        false=replace(receipts[0],executions=(replace(receipts[0].executions[0],observed_tokens=1),))
        self.assertEqual(self.jobs.estimate((false,*receipts[1:])).reason,"EVIDENCE_MISMATCH")
        self.assertEqual(self.jobs.estimate((*receipts,receipts[0])).reason,"DUPLICATE")
        fake=replace(receipts[0],executions=(replace(receipts[0].executions[0],started=NOW-999),))
        self.assertEqual(self.jobs.estimate((fake,*receipts[1:])).status,"HOLD")

    def test_stop_off_approval_replay_and_drift(self):
        receipts=self.five()
        for kw in (dict(stop=True),dict(enabled=False),dict(stop=0)):
            self.assertEqual(self.jobs.estimate(receipts,**kw).reason,"STOP_OR_OFF")
        owner=self.jobs.owner(receipts)
        self.assertEqual(self.jobs.estimate(receipts,owner=owner).status,"ADVISORY_ONLY")
        self.assertEqual(self.jobs.estimate(receipts,owner=owner).reason,"APPROVAL")
        owner=self.jobs.owner(receipts);owner.drift=True
        self.assertEqual(self.jobs.estimate(receipts,owner=owner).reason,"APPROVAL")
        self.jobs.db.execute("PRAGMA query_only=0")
        self.jobs.db.execute("UPDATE control SET stopped=1")
        self.jobs.db.commit()
        self.assertEqual(self.jobs.estimate(receipts).reason,"STOP")

    def test_dedicated_memory_and_complete_schema_only(self):
        receipts=self.five()
        self.jobs.db.execute("CREATE TABLE unrelated(n)")
        self.assertEqual(self.jobs.estimate(receipts).status,"HOLD")

    @unittest.skipUnless(os.name=="posix" and os.geteuid()!=0,"POSIX non-root fixture")
    def test_actual_walkthrough(self):
        path=Path(__file__).resolve().parents[1]/"tools/operator_rehearsal/historical_budget_walkthrough.py"
        run=subprocess.run([sys.executable,"-I","-S","-B",str(path),"--walkthrough"],
                           capture_output=True,timeout=10)
        self.assertEqual(run.returncode,0,run.stderr.decode())
        output=run.stdout.decode()
        for marker in ("Observat P90: 4 apeluri / 640 tokeni / 80 s.",
                       "Rezervat P90: 4 apeluri / 131072 tokeni / 720 s.",
                       "Plafon existent neschimbat: 8 apeluri / 262144 tokeni / 600 s.",
                       "HOLD_HARD_CAP","dovezi insuficiente","OPERATIONAL_AUTHORITY_FALSE"):
            self.assertIn(marker,output)

    def test_nearest_rank_p90_10_jobs_not_mean_or_sum(self):
        values=tuple(h.Amount(i,i*10,i*2) for i in range(1,11))
        self.assertEqual(h._p90(values),h.Amount(9,90,18))


if __name__=="__main__":
    unittest.main()
