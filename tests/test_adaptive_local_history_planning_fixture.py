"""Actual disposable local job ledger + unchanged adaptive current evaluator."""
from dataclasses import replace
import unittest
from unittest.mock import patch

import adaptive_history_estimator_fixture as h
import adaptive_history_planning_bridge_fixture as old_bridge
import adaptive_local_history_planning_fixture as local
import adaptive_resource_budget as b
import project_mission_local_turn_schema as local_schema
from test_adaptive_history_estimator_fixture import Jobs
from test_adaptive_resource_budget import fixture,execution,ident,h as sha,NOW,LOCAL,GEM,regrant


class Owner(local.FixtureAuthority,local.PlanAuthority):
    def __init__(self,a):self.a=a;self.used=False;self.observations=0;self.drift=False
    def approved(self):return self.a
    def observe(self):
        self.observations+=1
        return replace(self.a,stop=True) if self.drift and self.observations>=3 else replace(self.a)
    def claim(self,a):
        if self.used or a is not self.a:return False
        self.used=True;return True


def current(calls=8):
    return fixture((),role="director",ordinal=1,requested=LOCAL,director=LOCAL,
                   route_ids=(LOCAL,),grant_calls=calls)


def baseline(s,p):
    d=b.evaluate(s,p)
    assert d.status=="ADVISORY_CONTINUE"
    # The existing selected local fixture has this actual inert model label.
    # Independent synthetic identity is of its versioned descriptor, not a
    # claim of an installed model or real weights. Config is the exact route pin.
    model=local.ModelIdentity(local_schema.settings(240)["model"],sha("independent synthetic model version"),
                            next(r.config_sha256 for r in s.routes if r.route_id==LOCAL))
    scope=local.Scope(local.VERSION,s.project_id,"software-test","director",LOCAL,model)
    return local.Baseline(scope,h.Amount(d.estimated_calls,d.estimated_tokens,30),local.hard_limits(d))


def job(jobs,i,calls,tokens,duration,scope,**kw):
    # Existing real SecurityControl reserve/dispatch/finalize job fixture;
    # no account is synthesized. The original helper returns exact native
    # execution witnesses, which we wrap in the new explicit local receipt.
    r=jobs.job(i,calls,tokens,duration,scope=scope,**kw)
    return local.Receipt(local.VERSION,r.receipt_id,r.observer_id,r.mission_id,r.scope,
                        sha(f"independent local model observation {i}"),r.completed,r.expires,r.executions)


def five(jobs,scope):
    return tuple(job(jobs,i,c,t,d,scope) for i,(c,t,d) in enumerate(((1,1500,10),(2,2000,15),(2,2500,20),(3,3500,20),(4,4000,20)),1))


def owners(jobs,s,p,base,receipts,**changes):
    jobs.db.execute("PRAGMA query_only=1")
    a=local.Approval(local.VERSION,ident("local history approval"),jobs.db,base.scope,local.digest(base),
                    local.digest(receipts),s.now,s.now+30,True,False,True)
    w=local.CurrentModelWitness(local.PLAN_VERSION,ident("independent current model observer"),sha("local current model observation"),
           base.scope,s.mission_id,s.work_id,local.digest(s),local.digest(p),s.now,s.now+30)
    ba=local.PlanApproval(local.PLAN_VERSION,ident("local planning approval"),w,local.digest(base),local.digest(receipts),
                          a.approval_id,jobs.db,s.now,True,False,True)
    return Owner(replace(ba,**changes)),Owner(a)


def plan(jobs,s,p,base,receipts,owner=None,ho=None,**changes):
    if owner is None:owner,ho=owners(jobs,s,p,base,receipts)
    args=dict(now=s.now,enabled=True,stop=False);args.update(changes)
    return local.plan(owner,owner.a,s,p,ho,ho.a,jobs.db,base,receipts,**args)


class Tests(unittest.TestCase):
    def setUp(self):
        self.jobs=Jobs();self.addCleanup(self.jobs.close)
        self.s,self.p=current();self.base=baseline(self.s,self.p)
        self.receipts=five(self.jobs,self.base.scope)

    def test_local_no_account_actual_five_jobs_and_current_reservation(self):
        self.assertIsNone(self.base.scope.account)
        owner,ho=owners(self.jobs,self.s,self.p,self.base,self.receipts)
        before=self.jobs.db.total_changes
        view=plan(self.jobs,self.s,self.p,self.base,self.receipts,owner,ho)
        self.assertEqual((view.status,view.reason),("ADVISORY_CONTEXT_ONLY","FITS_CURRENT_LOCAL_CEILINGS"))
        self.assertEqual(view.current,b.evaluate(self.s,self.p))
        self.assertEqual(view.current.estimated_seconds,240)
        self.assertEqual(view.historical.observed_p90,h.Amount(4,16000,80))
        self.assertEqual(view.historical.reserved_p90,h.Amount(4,131072,720))
        self.assertEqual(view.historical.planning_proposal,h.Amount(4,16000,80))
        self.assertEqual(view.historical.unchanged_hard,self.base.hard)
        self.assertEqual(view.full_token_reservation_if_planned,131072)
        self.assertEqual(self.jobs.db.total_changes,before)
        self.assertEqual(self.jobs.db.execute("SELECT DISTINCT destination FROM executions").fetchall(),[(LOCAL,)])
        self.assertTrue(owner.used and ho.used)
        self.assertFalse(any((view.operational_authority,view.cap_change,view.quota_change,view.learning_change)))
        self.assertEqual(plan(self.jobs,self.s,self.p,self.base,self.receipts,owner,ho).reason,"APPROVAL")

    def test_wrong_model_foreign_role_objective_uncertain_expiry_excluded(self):
        scope=self.base.scope
        others=(job(self.jobs,6,1,100,10,replace(scope,model=replace(scope.model,identity_sha256=sha("other model")))),
                job(self.jobs,7,1,100,10,replace(scope,project=ident("foreign project"))),
                job(self.jobs,8,1,100,10,replace(scope,role="delegate")),
                job(self.jobs,9,1,100,10,replace(scope,objective="research-check")),
                job(self.jobs,10,1,100,10,scope,state="uncertain"),
                job(self.jobs,11,1,100,10,scope,expired=True))
        view=plan(self.jobs,self.s,self.p,self.base,self.receipts+others)
        self.assertEqual((view.historical.jobs,view.historical.excluded),(5,6))
        self.assertEqual(view.historical.evidence_sha256,local.digest(self.receipts))
        few=plan(self.jobs,self.s,self.p,self.base,self.receipts[:4]+others)
        self.assertEqual(few.status,"INSUFFICIENT_EVIDENCE")
        self.assertIsNone(few.historical.planning_proposal);self.assertIsNone(few.full_token_reservation_if_planned)

    def test_wrong_local_identity_current_pins_and_account_fail_before_history(self):
        for mutate in (lambda w:replace(w,scope=replace(w.scope,model=replace(w.scope.model,identity_sha256=sha("wrong")))),
                       lambda w:replace(w,proposal_sha256=sha("wrong proposal")),
                       lambda w:replace(w,mission_id=ident("other mission")),
                       lambda w:replace(w,source_sha256=self.receipts[0].model_observation_sha256),
                       lambda w:replace(w,expires=self.s.now)):
            owner,ho=owners(self.jobs,self.s,self.p,self.base,self.receipts)
            owner.a=replace(owner.a,current=mutate(owner.a.current))
            with patch.object(local,"estimate",side_effect=AssertionError("history accessed")) as read:
                self.assertEqual(plan(self.jobs,self.s,self.p,self.base,self.receipts,owner,ho).status,"HOLD")
                read.assert_not_called();self.assertFalse(ho.used or owner.used)
        for scope in (replace(self.base.scope,account=ident("invented account")),
                      replace(self.base.scope,model=replace(self.base.scope.model,config_sha256=sha("wrong config")))):
            base=replace(self.base,scope=scope)
            owner,ho=owners(self.jobs,self.s,self.p,base,self.receipts)
            self.assertEqual(plan(self.jobs,self.s,self.p,base,self.receipts,owner,ho).reason,"SCOPE")
            self.assertFalse(ho.used)

    def test_local_caps_stop_uncertain_no_history_on_invalid_current(self):
        for s in (replace(self.s,stop=True),):
            with patch.object(local,"estimate",side_effect=AssertionError("history accessed")) as read:
                self.assertEqual(plan(self.jobs,s,self.p,self.base,self.receipts).status,"HOLD")
                read.assert_not_called()
        rows=(execution("director",1,"uncertain local",LOCAL,1,state="uncertain"),)
        s,p=fixture(rows,role="director",ordinal=1,requested=LOCAL,director=LOCAL,route_ids=(LOCAL,))
        with patch.object(local,"estimate",side_effect=AssertionError("history accessed")) as read:
            self.assertEqual(plan(self.jobs,s,p,self.base,self.receipts).reason,"UNCERTAIN")
            self.assertEqual(plan(self.jobs,self.s,self.p,self.base,self.receipts,enabled=False).reason,"STOP_OR_OFF")
            read.assert_not_called()
        s,p=current(3);base=baseline(s,p)
        self.assertEqual(plan(self.jobs,s,p,base,self.receipts).status,"HOLD_HARD_CAP")
        s,p=regrant(self.s,self.p,tokens=100000);base=baseline(s,p)
        view=plan(self.jobs,s,p,base,self.receipts)
        self.assertEqual((view.status,view.reason),("HOLD_HARD_CAP","FULL_TOKEN_RESERVATION_EXCEEDS_CAP"))
        self.assertEqual(view.full_token_reservation_if_planned,131072)
        self.assertFalse(view.cap_change)
        s=replace(self.s,project_limit=replace(self.s.project_limit,local=3));base=baseline(s,self.p)
        self.assertGreater(s.project_limit.cloud,0)
        self.assertEqual(plan(self.jobs,s,self.p,base,self.receipts).status,"HOLD_HARD_CAP")

    def test_history_stop_and_expired_approval_no_positive_view(self):
        owner,ho=owners(self.jobs,self.s,self.p,self.base,self.receipts)
        ho.a=replace(ho.a,expires=self.s.now)
        with patch.object(h,"_read",side_effect=AssertionError("history read")) as read:
            view=plan(self.jobs,self.s,self.p,self.base,self.receipts,owner,ho)
            self.assertEqual((view.status,view.reason),("HOLD","APPROVAL"))
            self.assertIsNone(view.current);read.assert_not_called()
        self.jobs.db.execute("PRAGMA query_only=0")
        self.jobs.db.execute("UPDATE control SET stopped=1")
        self.jobs.db.commit()
        owner,ho=owners(self.jobs,self.s,self.p,self.base,self.receipts)
        with patch.object(h,"_read",side_effect=AssertionError("history read")) as read:
            view=plan(self.jobs,self.s,self.p,self.base,self.receipts,owner,ho)
            self.assertEqual((view.status,view.reason),("HOLD","STOP"))
            self.assertIsNone(view.current);self.assertIsNone(view.historical)
            read.assert_not_called();self.assertFalse(ho.used)

    def test_witness_tamper_approval_drift_and_old_api_refuses_local(self):
        r=self.receipts[0];w=r.executions[0]
        wrong=(replace(r,executions=(replace(w,observed_tokens=w.observed_tokens+1),)),*self.receipts[1:])
        result=plan(self.jobs,self.s,self.p,self.base,wrong)
        self.assertEqual((result.status,result.reason),("HOLD","EVIDENCE_MISMATCH"))
        owner,ho=owners(self.jobs,self.s,self.p,self.base,self.receipts);owner.drift=True
        result=plan(self.jobs,self.s,self.p,self.base,self.receipts,owner,ho)
        self.assertEqual((result.status,result.reason),("HOLD","APPROVAL"))
        owner,ho=owners(self.jobs,self.s,self.p,self.base,self.receipts)
        self.assertEqual(h.estimate(ho,ho.a,self.jobs.db,self.base,self.receipts,now=NOW,enabled=True,stop=False).status,"HOLD")
        self.assertEqual(old_bridge.plan(owner,owner.a,self.s,self.p,ho,ho.a,self.jobs.db,self.base,self.receipts,
                                            now=NOW,enabled=True,stop=False).status,"HOLD")
        self.assertFalse(ho.used or owner.used)

    def test_actual_protected_c_two_local_receipts_current_snapshot(self):
        # Same approved C projector used by NZ720, not a mocked current result.
        import test_continuation_history_projection as ch
        c=ch.HistoryProjectionTests("test_C01_one_current_partial_next_director_exact_mapping_and_charges")
        c.setUp()
        with c.fixture() as f:
            args,_=c.inputs(f,[c.add(f,1),c.add(f,2)])
            out=c.project(f,args,expected_calls=1)
            self.assertEqual(out.status,"ADVISORY_CONTINUE")
            s,p=out.snapshot,args[-1];base=baseline(s,p)
            jobs=Jobs();self.addCleanup(jobs.close);receipts=five(jobs,base.scope)
            before=f.state()
            view=plan(jobs,s,p,base,receipts)
            self.assertEqual(view.status,"ADVISORY_CONTEXT_ONLY")
            self.assertEqual(view.current,out.decision)
            self.assertEqual(view.current.soft_remaining,0)
            self.assertEqual(f.state(),before)
            self.assertIsNone(base.scope.account)

    def test_local_director_with_v2_cloud_delegates_remains_local_only(self):
        from test_adaptive_extension_plan_fixture import setup
        s,p=setup(3);base=baseline(s,p)
        self.assertTrue(s.accounts);self.assertIsNone(base.scope.account)
        jobs=Jobs();self.addCleanup(jobs.close);receipts=five(jobs,base.scope)
        view=plan(jobs,s,p,base,receipts)
        self.assertEqual(view.status,"ADVISORY_CONTEXT_ONLY")
        self.assertEqual(view.current.route,LOCAL)
        self.assertEqual(view.current.hard_remaining.windows,())
        self.assertFalse(view.cap_change or view.quota_change or view.operational_authority)
