"""NZ720 exact integration blockers, not a new preview or runtime authority.

Actual C protected continuation and actual P selected mission via existing
fixture helpers; unchanged evaluators and read-only job ledger. No model,
provider, listener, operational grant, or UI mock. Run isolated per selector.
"""
from contextlib import ExitStack
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import adaptive_budget_preview_http as http
import adaptive_resource_budget as budget
import adaptive_extension_plan_fixture as extension
import adaptive_history_estimator_fixture as historical
import adaptive_history_planning_bridge_fixture as bridge
import initial_director_budget_preview as initial
import security_control as security
import security_state as host


class SelectedBudgetSeamTests(unittest.TestCase):
    def test_actual_c_preview_cannot_inherit_detached_v2_or_history(self):
        import test_adaptive_budget_preview_http as prior
        from test_adaptive_extension_plan_fixture import authorize
        from test_adaptive_history_estimator_fixture import Jobs
        from test_adaptive_history_planning_bridge_fixture import Owner, five_jobs
        from test_adaptive_resource_budget import GEM, LOCAL, ident, account

        c = prior.PreviewTests("test_two_partials_director_overhead_soft_zero")
        self.addCleanup(c.doCleanups)
        c.setUp()
        with c.h.fixture() as f:
            args,_ = c.h.inputs(f,[c.h.add(f,1),c.h.add(f,2)])
            c.bind(f,args)
            before=f.state()
            captured=[]
            real=http.history.project
            def observe(*a):
                out=real(*a)
                captured.append(out)
                return out
            with c.no_effect(f),patch.object(http.history,"project",side_effect=observe):
                status,_,body=c.request()
            self.assertEqual(status,200)
            self.assertEqual(len(captured),1)
            projection=captured[0]
            s,d,p=projection.snapshot,projection.decision,args[-1]
            self.assertEqual((d.status,d.route,d.soft_remaining,p.ordinal),
                             ("ADVISORY_CONTINUE",LOCAL,0,3))
            self.assertEqual(body["preview"]["soft_remaining"],0)
            self.assertFalse(body["operational_authority"])
            self.assertEqual(set(body),{"scope","operational_authority","status","reason","preview"})
            self.assertEqual(s.accounts,())
            self.assertEqual(tuple(r.route_id for r in s.routes),(LOCAL,))
            self.assertEqual(s.limits.cloud,0)
            self.assertEqual(tuple(e.route for e in s.executions if e.role=="delegate"),(LOCAL,LOCAL))

            # Explicit, independently approved candidate with the exact real
            # current snapshot and two receipt pins, but a synthetic Gemini
            # account alias not present in the current permissions/evidence.
            a=account("gemini")
            for n in (3,4):
                plan=extension.ExtensionPlan(extension.VERSION,s.project_id,s.mission_id,s.work_id,
                    s.grant.grant_sha256,s.checkpoint_sha256,s.inventory_sha256,
                    extension.digest(s),extension.digest(p),LOCAL,GEM,a.account_id,a.config_sha256,
                    d.evidence_refs,n,"PARTIAL_WORK_REQUIRES_COMPLETION",s.now,s.now+30)
                owner=authorize(plan,now=s.now)
                result=extension.evaluate_extension_plan(owner,owner.a,s,p,plan,now=s.now,enabled=True,stop=False)
                self.assertEqual(result,extension.Projection("HOLD","ACCOUNT_OR_ROUTE"))
                self.assertFalse(owner.used)

            # Exact same project and current local route, but the independent
            # prior local-job evidence contains synthetic model/account aliases.
            # The estimator may report measured data; it is not proof of the
            # current route's account/model ownership. The bridge must refuse.
            history_scope=historical.Scope(s.project_id,"software-test","director",LOCAL,
                              ident("synthetic prior local model"),ident("synthetic prior account alias"))
            r=d.hard_remaining
            local_limit=historical.Amount(min(r.steps,r.local,r.grant_actions,r.grant_calls,
                                  r.project_steps,r.project_local,r.project_actions,r.project_calls),
                                  min(r.grant_tokens,r.project_tokens),r.deadline_seconds)
            base=historical.JobBaseline(history_scope,historical.Amount(d.estimated_calls,d.estimated_tokens,30),local_limit)
            jobs=Jobs();self.addCleanup(jobs.close)
            receipts=five_jobs(jobs,history_scope)
            old=jobs.owner(receipts,base,approval_id=ident("local job evidence approval"),now=s.now)
            actual=historical.estimate(old,old.a,jobs.db,base,receipts,now=s.now,enabled=True,stop=False)
            self.assertEqual(actual.status,"ADVISORY_ONLY")
            self.assertEqual(actual.jobs,5)
            self.assertEqual(actual.observed_p90,historical.Amount(4,16000,80))
            self.assertEqual(actual.reserved_p90,historical.Amount(4,131072,720))
            self.assertFalse(actual.operational_authority)
            new=jobs.owner(receipts,base,approval_id=ident("independent bridge history approval"),now=s.now)
            ba=bridge.Approval(bridge.VERSION,ident("current independent bridge approval"),history_scope,
                   s.routes[0].config_sha256,historical.digest(s),historical.digest(p),historical.digest(base),
                   historical.digest(receipts),new.a.approval_id,jobs.db,s.now,True,False,True)
            owner=Owner(ba);changes=jobs.db.total_changes
            with patch.object(historical,"estimate",wraps=historical.estimate) as estimator:
                view=bridge.plan(owner,ba,s,p,new,new.a,jobs.db,base,receipts,now=s.now,enabled=True,stop=False)
                estimator.assert_not_called()
            self.assertEqual((view.status,view.reason),("HOLD","SCOPE"))
            self.assertFalse(owner.used);self.assertFalse(new.used)
            self.assertFalse(view.operational_authority)
            self.assertEqual(jobs.db.total_changes,changes)
            self.assertEqual(f.state(),before)
            self.assertEqual(budget.evaluate(s,p),d)

    def test_actual_native_continuation_does_not_admit_cloud_even_when_granted(self):
        import test_durable_continuation_identity as old
        from test_adaptive_budget_snapshot import Fixture
        c=old.ContinuationTests("test_A1_legacy_digest_unchanged_and_no_implicit_migration")
        with tempfile.TemporaryDirectory(prefix="nz418-") as tmp:
            f=Fixture(Path(tmp),cloud=True)
            try:
                self.assertEqual(c.op(f,"enable"),"ENABLED_FIXTURE_ONLY")
                with host.read_transaction(f.path) as db:
                    m=Fixture.load(db)
                    self.assertEqual(m["limits"]["cloud"],4)
                    self.assertIn("gemini:fixture-a",m["routes"])
                parent,action=c.accepted(f,"cloud-candidate")
                req=security.ExecutionRequest.create(old.MID,"delegate",action,destination="gemini:fixture-a",
                                      data_class="LOCAL",calls=1,tokens=32768,seconds=50)
                approval=c.approval(f,req,parent=parent,work=old.WORK,ordinal=1)
                before=f.state()
                with patch.object(security.SecurityControl,"reserve",wraps=security.SecurityControl.reserve) as reserve:
                    with self.assertRaises(security.SecurityDenied):
                        c.op(f,"admit",approval=approval,request=req)
                    reserve.assert_not_called()
                self.assertEqual(f.state(),before)
            finally:f.close()

    def test_actual_selected_p_mission_c_binding_refused_before_any_projection(self):
        import test_project_mission_gemini_turn as selected
        from test_adaptive_budget_snapshot import Fixture
        import test_initial_director_budget_preview as initial_test
        model=selected.GeminiClaimTests("test_01_actual_ready_claim_narrow_grant")
        self.addCleanup(model.doCleanups)
        model.setUp()
        ready=model.prepared()
        claimed=selected.execution.claim_gemini_turn(model.eb,model.a)
        self.assertEqual((claimed.status,claimed.execution,claimed.mission_id,claimed.operational_authority),
                         ("CLAIMED","HOLD_NO_DISPATCH",ready.mission_id,False))
        before=model.snap()
        with tempfile.TemporaryDirectory(prefix="nz418-") as tmp:
            f=Fixture(Path(tmp))
            try:
                x=initial_test.InitialBudgetTests.binding(self,f)
                initial_result=initial.preview(x,mode="C_INITIAL",project_enabled=False,offline_demo=False,continuation_enabled=False)
                self.assertEqual(initial_result["status"],"ADVISORY_CONTINUE")
                self.assertFalse(initial_result["operational_authority"])
                self.assertEqual(initial_result["preview"]["hard_remaining"]["mission_cloud"],0)
                c_before=f.state()
                with ExitStack() as stack:
                    spies=[stack.enter_context(patch.object(obj,key,side_effect=AssertionError("projection entered")))
                           for obj,key in ((initial,"preview"),(http.history,"project"),(bridge,"plan"),
                                           (extension,"evaluate_extension_plan"))]
                    url=lambda mid: "/api/autonomous/"+mid+"/budget-preview"
                    self.assertEqual(model.get(url(ready.mission_id))[0],403)
                    model.server._adaptive_budget_preview_fixture=x
                    try:
                        self.assertEqual(model.get(url(ready.mission_id))[0],403)
                        self.assertEqual(model.get(url(x.permit.identity.mission_id))[0],403)
                        with self.assertRaises(RuntimeError):model.app.render_index(model.server)
                    finally:del model.server._adaptive_budget_preview_fixture
                    for spy in spies:spy.assert_not_called()
                self.assertEqual(f.state(),c_before)
                self.assertEqual(model.snap(),before)
                model.no_quota()
            finally:f.close()
