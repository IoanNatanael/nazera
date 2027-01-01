"""Actual evaluator baseline plus bounded planning; no future authorization."""
from contextlib import closing
from dataclasses import replace
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

import adaptive_resource_budget as budget
import adaptive_extension_plan_fixture as extension
from security_control import SecurityControl, MissionGrant, ExecutionRequest, ExecutionOutcome
from test_adaptive_resource_budget import (
    fixture, execution, record, approved, quotas, account_change, route_change,
    NOW, END, MID, GEM, GEM2, LOCAL, ident,
)


class Owner(extension.FixtureAuthority):
    def __init__(self,a):
        self.a=a
        self.used=False
        self.count=0
        self.drift=False

    def approved(self):
        return self.a

    def observe(self):
        self.count+=1
        return replace(self.a,confirmed=False) if self.drift and self.count>=3 else replace(self.a)

    def claim(self,a):
        if self.used or a is not self.a:
            return False
        self.used=True
        return True


def partials():
    return (execution("director",1,"d1",LOCAL,1),execution("delegate",1,"a1",GEM,1),
            execution("director",2,"d2",LOCAL,2),execution("delegate",2,"a2",GEM,2))


def setup(additional=3, rows=None, grant_calls=None):
    rows=partials() if rows is None else rows
    cap=4+2*additional if grant_calls is None else grant_calls
    s,p=fixture(rows,role="director",ordinal=3,requested=LOCAL,route_ids=(GEM,GEM2,LOCAL),
                grant_calls=cap,label="continuation-three")
    s=account_change(s,"gemini",shared=quotas({"rpm":20,"rpd":10},{"rpm":2,"rpd":2}),
                     account=quotas({"rpd":10},{"rpd":2}))
    s=route_change(s,GEM,model=quotas({"rpm":10,"tpm":250000,"rpd":10},
                                  {"rpm":2,"tpm":200,"rpd":2}))
    return s,p


def plan_for(s,p,additional=3,**changes):
    a=s.accounts[0]
    refs=tuple(e.receipt_sha256 for e in sorted(
        (e for e in s.executions if e.role=="delegate"),key=lambda e:e.ordinal))
    plan=extension.ExtensionPlan(extension.VERSION,s.project_id,s.mission_id,s.work_id,
          s.grant.grant_sha256,s.checkpoint_sha256,s.inventory_sha256,extension.digest(s),
          extension.digest(p),LOCAL,GEM,a.account_id,a.config_sha256,refs,additional,
          "PARTIAL_WORK_REQUIRES_COMPLETION",NOW,NOW+30)
    return replace(plan,**changes)


def authorize(plan,**changes):
    a=extension.Approval(ident("extension approval"),plan,extension.digest(plan),True,NOW)
    return Owner(replace(a,**changes))


def evaluate(s,p,plan,owner=None,**changes):
    owner=authorize(plan) if owner is None else owner
    args=dict(now=NOW,enabled=True,stop=False)
    args.update(changes)
    return extension.evaluate_extension_plan(owner,owner.a,s,p,plan,**args)


class Tests(unittest.TestCase):
    def held(self,result,reason):
        self.assertEqual(result,extension.Projection("HOLD",reason))

    def test_exact_2_to_5_or_6_plan_under_unchanged_caps(self):
        for n in (3,4):
            s,p=setup(n)
            before=(extension.digest(s),extension.digest(p))
            plan=plan_for(s,p,n)
            owner=authorize(plan)
            result=evaluate(s,p,plan,owner)
            self.assertEqual(result,extension.Projection("PLANNING_CANDIDATE_ONLY","FITS_CURRENT_CEILINGS",
                    2+n,n,n,2*n,2*n*32768,0,100-4-2*n))
            self.assertFalse(result.operational_authority);self.assertFalse(result.execution_admission)
            self.assertEqual(before,(extension.digest(s),extension.digest(p)))
            self.held(evaluate(s,p,plan,owner),"APPROVAL")

    def test_hard_global_and_project_cap_never_raised(self):
        for n in (3,4):
            s,p=setup(n,grant_calls=4+2*n-1)
            self.held(evaluate(s,p,plan_for(s,p,n)),"HARD_CAP")
            s,p=setup(n)
            for cap in (replace(s.project_limit,calls=4+2*n-1),
                        replace(s.project_limit,tokens=(4+2*n)*32768-1),
                        replace(s.project_limit,local=2+n-1),
                        replace(s.project_limit,cloud=2+n-1)):
                limited=replace(s,project_limit=cap)
                self.held(evaluate(limited,p,plan_for(limited,p,n)),"HARD_CAP")

    def test_shared_account_model_windows_not_added_and_no_reset(self):
        for field in ("shared","account","model"):
            s,p=setup(4)
            q=quotas({"rpm":20,"tpm":250000,"rpd":5},{"rpm":2,"tpm":200,"rpd":2})
            if field=="model":
                s=route_change(s,GEM,model=q)
            else:
                s=account_change(s,"gemini",**{field:q})
            self.held(evaluate(s,p,plan_for(s,p,4)),"QUOTA_EXHAUSTED")
        s,p=setup(4)
        s=route_change(s,GEM,model=quotas({"rpm":10,"tpm":4*32768-1,"rpd":10}))
        self.held(evaluate(s,p,plan_for(s,p,4)),"QUOTA_EXHAUSTED")

    def test_route_account_switch_and_paid_fallback_refused(self):
        s,p=setup()
        self.held(evaluate(s,p,plan_for(s,p,delegate_route=GEM2)),"ACCOUNT_OR_ROUTE")
        self.held(evaluate(s,p,plan_for(s,p,delegate_account=ident("other"))),"ACCOUNT_OR_ROUTE")
        for changed in (route_change(s,GEM,zero_price=False),route_change(s,GEM,no_fallback=False),
                        account_change(s,"gemini",entitlement="UNKNOWN")):
            self.held(evaluate(changed,p,plan_for(changed,p)),"FREE_UNKNOWN")

    def test_snapshot_and_exact_proposal_digest_and_prior_receipt_binding(self):
        s,p=setup()
        for changes in ({"snapshot_sha256":ident("a")*2},{"next_proposal_sha256":ident("b")*2},
                        {"prior_receipts":tuple(reversed(plan_for(s,p).prior_receipts))},
                        {"work_id":ident("other")}):
            self.held(evaluate(s,p,plan_for(s,p,**changes)),"BINDING")

    def test_stop_off_uncertainty_and_inflight_existing_evaluator_decisive(self):
        s,p=setup()
        for changes in (dict(stop=True),dict(enabled=False),dict(stop=0)):
            self.held(evaluate(s,p,plan_for(s,p),**changes),"STOP_OR_OFF")
        self.held(evaluate(replace(s,stop=True),p,plan_for(s,p)),"STOP")
        for state,reason in (("uncertain","UNCERTAIN"),("started","INFLIGHT")):
            rows=(*partials()[:-1],replace(partials()[-1],state=state))
            changed,q=setup(rows=rows)
            self.held(evaluate(changed,q,plan_for(changed,q)),reason)

    def test_bad_approval_expiry_and_drift_refused(self):
        s,p=setup()
        plan=plan_for(s,p)
        for changes in (dict(confirmed=False),dict(plan_sha256=ident("bad")*2),dict(now=NOW+1)):
            self.held(evaluate(s,p,plan,authorize(plan,**changes)),"APPROVAL")
        expired=plan_for(s,p,issued_at=NOW-30,expires=NOW)
        self.held(evaluate(s,p,expired),"APPROVAL")
        owner=authorize(plan);owner.drift=True
        self.held(evaluate(s,p,plan,owner),"APPROVAL")

    def test_existing_fifth_ordinal_still_holds(self):
        rows=tuple(e for i in range(1,5) for e in (
            execution("director",i,"director"+str(i),LOCAL,i),
            execution("delegate",i,"delegate"+str(i),GEM,i)))
        s,p=fixture(rows,role="director",ordinal=5,requested=LOCAL,grant_calls=12)
        d=budget.evaluate(s,p)
        self.assertEqual((d.status,d.reason),("PARTIAL_HOLD","SOFT_LIMIT"))
        self.held(evaluate(s,p,plan_for(*setup(4),4)),"SOFT_LIMIT")

    def test_actual_disposable_four_existing_reservations_no_plan_reserve(self):
        with tempfile.TemporaryDirectory() as td:
            path=Path(td)/"control.sqlite"
            c=SecurityControl.initialize(path,clock=lambda:NOW)
            c.register_grant(MissionGrant(MID,frozenset({"director","delegate","review","calculate"}),
                       frozenset({LOCAL,GEM,GEM2}),24,12,12*32768,600,END,
                       frozenset({"PUBLIC","LOCAL"})))
            rows=[]
            for ordinal in (1,2):
                for role,route in (("director",LOCAL),("delegate",GEM)):
                    label=f"{role}-{ordinal}"
                    req=ExecutionRequest.create(MID,role,{"synthetic":label},destination=route,
                              data_class="PUBLIC",calls=1,tokens=32768,seconds=240 if route==LOCAL else 180)
                    s,p=fixture(rows,role=role,ordinal=ordinal,requested=route,
                                route_ids=(GEM,GEM2,LOCAL),grant_calls=12,label=label)
                    s,p=approved(s,p,proofs=(replace(p.proofs[0],fingerprint=req.fingerprint,
                                                     binding_sha256=req.binding),))
                    d=budget.evaluate(s,p)
                    self.assertEqual(d.status,"ADVISORY_CONTINUE")
                    lease=c.reserve(req);c.dispatch(lease,req)
                    c.finalize(lease.execution_id,ExecutionOutcome("succeeded",True,False,1,100))
                    rows.append(replace(record(s,p,d,label),execution_id=lease.execution_id))
            before=path.read_bytes()
            s,p=setup(4,rows=tuple(rows))
            with patch.object(SecurityControl,"reserve",side_effect=AssertionError("not a grant")) as reserve:
                result=evaluate(s,p,plan_for(s,p,4))
                self.assertEqual(result.planned_specialist_total,6)
                reserve.assert_not_called()
            self.assertEqual(path.read_bytes(),before)
            with closing(sqlite3.connect(path)) as db:
                self.assertEqual(db.execute("SELECT COUNT(*),SUM(calls),SUM(tokens) FROM executions").fetchone(),
                                 (4,4,4*32768))


if __name__=="__main__":
    unittest.main()
