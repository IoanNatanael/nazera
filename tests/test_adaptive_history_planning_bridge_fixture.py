"""Actual current evaluator and independent NZ684 SQLite history, no effects."""
from dataclasses import replace
import unittest
import subprocess
import sys
import os
from pathlib import Path
from unittest.mock import patch

import adaptive_resource_budget as b
import adaptive_history_estimator_fixture as h
import adaptive_history_planning_bridge_fixture as bridge
from test_adaptive_resource_budget import fixture,execution,route_change,account_change,quotas,regrant,ident,NOW,GEM,LOCAL,grant_pin,inventory_pin
from test_adaptive_history_estimator_fixture import Jobs


class Owner(bridge.FixtureAuthority):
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


def current(grant_calls=8):
    s,p=fixture((),role="director",ordinal=1,requested=GEM,director=GEM,
                route_ids=(GEM,LOCAL),grant_calls=grant_calls)
    s=route_change(s,GEM,model=quotas({"rpm":10,"tpm":250000,"rpd":40},{"rpm":1,"tpm":300,"rpd":2}))
    return s,p


def scope_for(s):
    return h.Scope(s.project_id,"software-test","director",GEM,ident("model"),s.accounts[0].account_id)


def baseline_for(s,p,scope=None):
    d=b.evaluate(s,p)
    assert d.status=="ADVISORY_CONTINUE"
    r=d.hard_remaining
    hard=h.Amount(min(r.steps,r.cloud,r.grant_actions,r.grant_calls,r.project_steps,
                      r.project_cloud,r.project_actions,r.project_calls),
                  min(r.grant_tokens,r.project_tokens),r.deadline_seconds)
    return h.JobBaseline(scope or scope_for(s),h.Amount(d.estimated_calls,d.estimated_tokens,30),hard)


def five_jobs(jobs,scope):
    return tuple(jobs.job(i,calls,tokens,duration,scope=scope) for i,(calls,tokens,duration)
                 in enumerate(((1,1500,10),(2,2000,15),(2,2500,20),(3,3500,20),(4,4000,20)),1))


def owners(jobs,s,p,base,receipts):
    history_owner=jobs.owner(receipts,base)
    a=bridge.Approval(bridge.VERSION,ident("bridge approval"),base.scope,s.routes[0].config_sha256,
                      h.digest(s),h.digest(p),h.digest(base),h.digest(receipts),history_owner.a.approval_id,
                      jobs.db,NOW,True,False,True)
    return Owner(a),history_owner


def evaluate(jobs,s,p,base,receipts,owner=None,history_owner=None,**changes):
    if owner is None:
        owner,history_owner=owners(jobs,s,p,base,receipts)
    args=dict(now=NOW,enabled=True,stop=False)
    args.update(changes)
    return bridge.plan(owner,owner.a,s,p,history_owner,history_owner.a,jobs.db,base,receipts,**args)


class Tests(unittest.TestCase):
    def setUp(self):
        self.jobs=Jobs()
        self.addCleanup(self.jobs.close)
        self.s,self.p=current()
        self.base=baseline_for(self.s,self.p)
        self.receipts=five_jobs(self.jobs,self.base.scope)

    def test_real_history_and_current_advisory_distinct_exact_accounting(self):
        before=self.jobs.db.total_changes
        view=evaluate(self.jobs,self.s,self.p,self.base,self.receipts)
        self.assertEqual(view.status,"ADVISORY_CONTEXT_ONLY")
        self.assertEqual(view.current,b.evaluate(self.s,self.p))
        self.assertEqual(view.current.estimated_calls,1)
        self.assertEqual(view.current.estimated_seconds,180)
        self.assertEqual(view.historical.observed_p90,h.Amount(4,16000,80))
        self.assertEqual(view.historical.reserved_p90,h.Amount(4,131072,720))
        self.assertEqual(view.historical.planning_proposal,h.Amount(4,16000,80))
        self.assertEqual(view.historical.unchanged_hard,self.base.hard)
        self.assertEqual(view.full_token_reservation_if_planned,131072)
        self.assertEqual(self.jobs.db.total_changes,before)
        self.assertFalse(view.operational_authority);self.assertFalse(view.cap_change)
        self.assertFalse(view.quota_change);self.assertFalse(view.learning_change)

    def test_insufficient_does_not_invent_or_replace_current(self):
        view=evaluate(self.jobs,self.s,self.p,self.base,self.receipts[:4])
        self.assertEqual(view.status,"INSUFFICIENT_EVIDENCE")
        self.assertEqual(view.current,b.evaluate(self.s,self.p))
        self.assertIsNone(view.historical.planning_proposal)
        self.assertIsNone(view.full_token_reservation_if_planned)

    def test_hard_cap_measured_and_full_reservation(self):
        s,p=current(3)
        base=baseline_for(s,p)
        view=evaluate(self.jobs,s,p,base,self.receipts)
        self.assertEqual((view.status,view.reason),("HOLD_HARD_CAP","HISTORY_EXCEEDS_EXISTING_CAP"))
        s,p=regrant(self.s,self.p,tokens=100000)
        base=baseline_for(s,p)
        view=evaluate(self.jobs,s,p,base,self.receipts)
        self.assertEqual((view.status,view.reason),("HOLD_HARD_CAP","FULL_TOKEN_RESERVATION_EXCEEDS_CAP"))

    def test_shared_quota_not_pooled_or_changed(self):
        s=account_change(self.s,"gemini",shared=quotas({"rpm":20,"rpd":100},{"rpm":18,"rpd":5}))
        base=baseline_for(s,self.p)
        view=evaluate(self.jobs,s,self.p,base,self.receipts)
        self.assertEqual(view.status,"HOLD_QUOTA")
        self.assertFalse(view.quota_change)
        self.assertEqual(view.current,b.evaluate(s,self.p))

    def test_scope_and_hard_binding_not_selected_from_history(self):
        for changed in (replace(self.base,scope=replace(self.base.scope,account=ident("foreign"))),
                        replace(self.base,scope=replace(self.base.scope,project=ident("foreign")))):
            self.assertEqual(evaluate(self.jobs,self.s,self.p,changed,self.receipts).reason,"SCOPE")
        inflated=replace(self.base,hard=replace(self.base.hard,calls=self.base.hard.calls+1))
        self.assertEqual(evaluate(self.jobs,self.s,self.p,inflated,self.receipts).reason,"HARD_BINDING")

    def test_receipt_scope_excludes_uncertain_and_foreign(self):
        foreign=self.jobs.job(6,1,100,10,scope=replace(self.base.scope,model=ident("other")))
        uncertain=self.jobs.job(7,1,100,10,scope=self.base.scope,state="uncertain")
        view=evaluate(self.jobs,self.s,self.p,self.base,self.receipts+(foreign,uncertain))
        self.assertEqual((view.historical.jobs,view.historical.excluded),(5,2))
        self.assertEqual(view.historical.evidence_sha256,h.digest(self.receipts))

    def test_current_mission_not_counted_as_independent_completed_history_job(self):
        # The fifth historical-shaped receipt is actually the current running
        # mission. Bind its exact real SQLite execution IDs and observed/
        # reserved values into the independently projected current inventory.
        self_ref=self.receipts[-1]
        rows=tuple(replace(execution("director",i+1,f"current-{i}",GEM),
            execution_id=w.execution_id,fingerprint=w.fingerprint,binding_sha256=w.binding,
            reserved_calls=w.reserved_calls,reserved_tokens=w.reserved_tokens,
            reserved_seconds=w.reserved_seconds,observed_calls=w.observed_calls,
            observed_tokens=w.observed_tokens) for i,w in enumerate(self_ref.executions))
        s,p=fixture(rows,role="director",ordinal=1,requested=GEM,director=GEM,
                    route_ids=(GEM,LOCAL),grant_calls=8)
        s=route_change(s,GEM,model=quotas({"rpm":10,"tpm":250000,"rpd":40},{"rpm":1,"tpm":300,"rpd":2}))
        mid=self_ref.mission_id
        ledger_rows=tuple(replace(r,mission_id=mid) for r in s.executions)
        missions=(replace(s.missions[0],mission_id=mid),)
        inv=inventory_pin(missions,ledger_rows)
        grant=grant_pin(replace(s.grant,mission_id=mid))
        p=replace(p,mission_id=mid,grant_sha256=grant.grant_sha256,inventory_sha256=inv)
        s=replace(s,mission_id=mid,grant=grant,missions=missions,executions=ledger_rows,
                  inventory_sha256=inv,approved_next=p)
        current_decision=b.evaluate(s,p)
        self.assertEqual(current_decision.status,"ADVISORY_CONTINUE")
        self.assertEqual(current_decision.hard_remaining.grant_calls,4)
        self.assertEqual({e.execution_id for e in s.executions},
                         {w.execution_id for w in self_ref.executions})
        base=baseline_for(s,p)
        few=evaluate(self.jobs,s,p,base,self.receipts[:-1])
        self.assertEqual((few.status,few.historical.jobs),("INSUFFICIENT_EVIDENCE",4))
        owner,history_owner=owners(self.jobs,s,p,base,self.receipts)
        before=self.jobs.db.total_changes
        with patch.object(h,"estimate",wraps=h.estimate) as read:
            view=evaluate(self.jobs,s,p,base,self.receipts,owner,history_owner)
            read.assert_not_called()
        self.assertEqual((view.status,view.reason),("HOLD","BINDING"))
        self.assertIsNone(view.historical)
        self.assertIsNone(view.full_token_reservation_if_planned)
        self.assertFalse(owner.used or history_owner.used)
        self.assertEqual(self.jobs.db.total_changes,before)

    def test_stop_or_current_uncertain_never_reads_history(self):
        with patch.object(h,"estimate") as estimator:
            result=evaluate(self.jobs,self.s,self.p,self.base,self.receipts,stop=True)
            self.assertEqual(result.reason,"STOP_OR_OFF")
            result=evaluate(self.jobs,replace(self.s,stop=True),self.p,self.base,self.receipts)
            self.assertEqual(result.reason,"STOP")
            rows=(execution("director",1,"uncertain",GEM,1,state="uncertain"),)
            s,p=fixture(rows,role="director",ordinal=1,requested=GEM,director=GEM,
                        route_ids=(GEM,LOCAL),grant_calls=8)
            result=evaluate(self.jobs,s,p,self.base,self.receipts)
            self.assertEqual(result.reason,"UNCERTAIN")
            estimator.assert_not_called()

    @unittest.skipUnless(os.name=="posix" and os.geteuid()!=0,"POSIX non-root fixture")
    def test_actual_walkthrough(self):
        path=Path(__file__).resolve().parents[1]/"tools/operator_rehearsal/historical_director_planning_walkthrough.py"
        run=subprocess.run([sys.executable,"-I","-S","-B",str(path),"--walkthrough"],
                           capture_output=True,timeout=10)
        self.assertEqual(run.returncode,0,run.stderr.decode())
        output=run.stdout.decode()
        for marker in ("timeout per apel 180s","16000 tokeni / 80s durată de job",
                       "720s sumă timeout-uri","131072 tokeni","HOLD_QUOTA","HOLD_HARD_CAP",
                       "INSUFFICIENT_EVIDENCE","OPERATIONAL_AUTHORITY_FALSE"):
            self.assertIn(marker,output)

    def test_independent_approval_claim_and_post_read_drift(self):
        owner,history_owner=owners(self.jobs,self.s,self.p,self.base,self.receipts)
        view=evaluate(self.jobs,self.s,self.p,self.base,self.receipts,owner,history_owner)
        self.assertEqual(view.status,"ADVISORY_CONTEXT_ONLY")
        self.assertEqual(evaluate(self.jobs,self.s,self.p,self.base,self.receipts,owner,history_owner).reason,"APPROVAL")
        owner,history_owner=owners(self.jobs,self.s,self.p,self.base,self.receipts)
        owner.drift=True
        self.assertEqual(evaluate(self.jobs,self.s,self.p,self.base,self.receipts,owner,history_owner).reason,"APPROVAL")


if __name__=="__main__":
    unittest.main()
