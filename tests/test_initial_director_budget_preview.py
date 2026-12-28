"""Actual NZ418 disposable owner and protected read, no model/runtime."""
from dataclasses import asdict, replace
from unittest.mock import patch
from contextlib import ExitStack
import json
import threading
import unittest

import test_adaptive_budget_snapshot as prior
import initial_director_budget_preview as preview
import adaptive_budget_snapshot as native
import adaptive_resource_budget as budget
import execution_authority as authority
import security_state as host
import security_control as sc
import stop_signal
import storage_paths

OPTIONS = dict(mode="C_INITIAL", project_enabled=False, offline_demo=False,
               continuation_enabled=False)
HOLD = {"scope": "SYNTHETIC_FIXTURE", "operational_authority": False,
        "status": "HOLD", "reason": "UNCONFIRMED", "preview": None}


class InitialBudgetTests(unittest.TestCase):
    def setUp(self):
        self.assertFalse(authority._STOP.is_set())
        self.addCleanup(authority._STOP.clear)

    def fixture(self, cloud=False):
        return prior.SnapshotTests.fixture(self, cloud)

    def binding(self, f, permit=None, observations=None, proposal=None):
        t = permit or f.permit()
        o, p = f.synthetic_inputs(t, cloud=False)
        o = o if observations is None else observations
        p = p if proposal is None else proposal
        # Independently supplied fixture reference pins; no product helper
        # self-issues this approval. This is not a real operator grant.
        a = preview.FixtureApproval(f, prior.digest(asdict(t)), prior.digest(asdict(o)),
                                    prior.digest(asdict(p)), "RESTRICTED_FREE_ONLY")
        return preview.FixtureBinding(f, t, o, p, a, authority._STOP)

    def call(self, x, **changes):
        return preview.preview(x, **(OPTIONS | changes))

    def test_initial_actual_projection_once_and_literal_aggregate(self):
        f = self.fixture()
        x = self.binding(f)
        before = f.state()
        real = native.project
        with ExitStack() as stack:
            spies = [stack.enter_context(patch.object(obj, name, side_effect=AssertionError(name)))
                     for obj, name in ((host, "connect"), (host, "write_anchor"),
                     (sc.SecurityControl, "reserve"), (sc.SecurityControl, "dispatch"),
                     (sc.SecurityControl, "register_grant"), (storage_paths, "workspace_data"))]
            project = stack.enter_context(patch.object(native, "project", wraps=real))
            evaluate = stack.enter_context(patch.object(budget, "evaluate", wraps=budget.evaluate))
            read = stack.enter_context(patch.object(host, "read_transaction", wraps=host.read_transaction))
            result = self.call(x)
            project.assert_called_once_with(f, x.permit, x.observations, x.proposal)
            evaluate.assert_called_once()
            self.assertEqual(read.call_count, 2)
            for spy in spies:
                spy.assert_not_called()
        self.assertEqual(result, {"scope": "SYNTHETIC_FIXTURE", "operational_authority": False,
            "status": "ADVISORY_CONTINUE", "reason": "ADVISORY", "preview": {
                "estimated_calls": 1, "estimated_tokens": 3208, "estimated_seconds": 240,
                "soft_remaining": 2, "hard_remaining": {
                    "mission_steps": 12, "mission_local": 12, "mission_cloud": 0, "mission_tool": 10,
                    "grant_actions": 24, "grant_calls": 12, "grant_tokens": 393216,
                    "project_steps": 60, "project_local": 60, "project_cloud": 60, "project_tool": 60,
                    "project_actions": 120, "project_calls": 100, "project_tokens": 3276800,
                    "deadline_seconds": 600}}})
        self.assertEqual(f.state(), before)
        encoded = json.dumps(result)
        for private in (prior.MID, prior.PROJECT, prior.WORK, str(f.path), x.permit.anchor_sha256,
                        prior.PRIVATE, "route", "snapshot", "evidence", "account"):
            self.assertNotIn(private, encoded)

    def test_default_modes_foreign_and_stop_before_projection(self):
        f = self.fixture(); other = self.fixture()
        x = self.binding(f); before = f.state()
        with patch.object(native, "project", side_effect=AssertionError("not allowed")) as project, \
             patch.object(host, "read_transaction", side_effect=AssertionError("not allowed")) as read:
            self.assertEqual(preview.preview(), HOLD)
            self.assertEqual(preview.preview(x), HOLD)
            for change in (dict(mode="P"), dict(mode="D"), dict(project_enabled=True),
                           dict(offline_demo=True), dict(continuation_enabled=True), dict(project_enabled=0)):
                self.assertEqual(self.call(x, **change), HOLD)
            for bad in (None, replace(x, owner=other), replace(x, permit=other.permit()),
                        replace(x, approval=replace(x.approval, policy="OTHER")),
                        replace(x, stop_latch=threading.Event())):
                self.assertEqual(self.call(bad), HOLD)
            authority._STOP.set()
            self.assertEqual(self.call(x), HOLD)
            authority._STOP.clear()
            project.assert_not_called(); read.assert_not_called()
        self.assertEqual(f.state(), before)
        stop_signal.request(f.workspace)
        with patch.object(native, "project", side_effect=AssertionError("stop")) as project:
            self.assertEqual(self.call(x), HOLD); project.assert_not_called()

    def test_stale_and_changed_independent_inputs(self):
        f = self.fixture(); x = self.binding(f); before = f.state()
        stale = self.binding(f, replace(x.permit, now=prior.NOW + 31))
        with patch.object(native, "project", side_effect=AssertionError("stale")) as project:
            for bad in (stale, replace(x, proposal=replace(x.proposal, input_bytes=201)),
                        replace(x, observations=replace(x.observations, project_complete=None)),
                        replace(x, approval=replace(x.approval, permit_sha256=prior.h("foreign pin")))):
                self.assertEqual(self.call(bad), HOLD)
            with patch.object(f, "observe", return_value=replace(f.identity, database_id=(0,0,0))):
                self.assertEqual(self.call(x), HOLD)
            project.assert_not_called()
        self.assertEqual(f.state(), before)
        f.mutate(lambda m: m.update(goal="changed synthetic checkpoint"))
        changed = f.state()
        with patch.object(native, "project", wraps=native.project) as project, \
             patch.object(budget, "evaluate", wraps=budget.evaluate) as evaluate:
            self.assertEqual(self.call(x), HOLD)
            project.assert_called_once(); evaluate.assert_not_called()
        self.assertEqual(f.state(), changed)

    def test_real_history_inflight_uncertainty_counter_and_ledger_stop(self):
        for kind in ("history", "inflight", "uncertain", "counter", "ledger_stop"):
            with self.subTest(kind=kind):
                f = self.fixture()
                if kind == "history": f.seed_director()
                elif kind == "inflight": f.seed_director(inflight=True)
                elif kind == "uncertain": f.seed_director(state="uncertain")
                elif kind == "counter": f.mutate(lambda m: m["used"].update(steps=1, local=1))
                else:
                    with f.writer() as db:
                        sc.SecurityControl.in_transaction(db, clock=lambda: prior.NOW).emergency_stop()
                        db.commit()
                x = self.binding(f); before = f.state()
                with patch.object(native, "project", wraps=native.project) as project, \
                     patch.object(budget, "evaluate", wraps=budget.evaluate) as evaluate:
                    self.assertEqual(self.call(x), HOLD)
                    project.assert_called_once(); evaluate.assert_not_called()
                self.assertEqual(f.state(), before)

    def test_invalid_proposal_and_local_eligibility_no_fallback(self):
        f = self.fixture(); x = self.binding(f); before = f.state()
        with patch.object(native, "project", side_effect=AssertionError("invalid")) as project:
            for p in (replace(x.proposal, step=2), replace(x.proposal, ordinal=2),
                      replace(x.proposal, requested_route="auto"), replace(x.proposal, role="delegate"),
                      replace(x.proposal, continuation=True), replace(x.proposal, resume_ack=True)):
                self.assertEqual(self.call(self.binding(f, x.permit,
                    replace(x.observations, approved_next=p), p)), HOLD)
            for r in (replace(x.observations.routes[0], eligible=None),
                      replace(x.observations.routes[0], no_fallback=False),
                      replace(x.observations.routes[0], tier="PAID")):
                self.assertEqual(self.call(self.binding(f, x.permit, replace(x.observations, routes=(r,)))), HOLD)
            cloud = self.fixture(True); t = cloud.permit(); o,p = cloud.synthetic_inputs(t, cloud=True)
            self.assertEqual(self.call(self.binding(cloud,t,o,p)), HOLD)
            project.assert_not_called()
        self.assertEqual(f.state(), before)

    def test_malformed_result_withholds_all_counts(self):
        f=self.fixture(); x=self.binding(f); before=f.state()
        original=native.project
        def corrupt(*args):
            result=original(*args)
            self.assertEqual(result.status,"ADVISORY_CONTINUE")
            return transform(result)
        for transform in (lambda r: replace(r, operational_authority=True),
                          lambda r: replace(r, snapshot=replace(r.snapshot, project_id="f"*32)),
                          lambda r: replace(r, decision=replace(r.decision, estimated_tokens=True)),
                          lambda r: replace(r, decision=replace(r.decision, estimated_calls=2)),
                          lambda r: replace(r, decision=replace(r.decision, evidence_refs=("f"*64,))),
                          lambda r: replace(r, decision=replace(r.decision, hard_remaining=
                              replace(r.decision.hard_remaining, deadline_seconds=601))),
                          lambda r: replace(r, decision=replace(r.decision, hard_remaining=
                              replace(r.decision.hard_remaining, windows=(("MODEL","rpd",10),))))):
            with patch.object(native,"project",side_effect=corrupt) as project, \
                 patch.object(budget,"evaluate",wraps=budget.evaluate) as evaluate:
                self.assertEqual(self.call(x),HOLD)
                project.assert_called_once();evaluate.assert_called_once()
        self.assertEqual(f.state(),before)

    def test_stop_identity_approval_and_checkpoint_drift_after_actual_project(self):
        original=native.project
        for kind in ("latch","marker","owner","approval","checkpoint","journal"):
            with self.subTest(kind=kind), ExitStack() as stack:
                f=self.fixture();x=self.binding(f);before=f.state()
                def drift(*args):
                    result=original(*args)
                    self.assertEqual(result.status,"ADVISORY_CONTINUE")
                    if kind=="latch":authority._STOP.set()
                    elif kind=="marker":stop_signal.request(f.workspace)
                    elif kind=="owner":stack.enter_context(patch.object(f,"observe",
                        return_value=replace(f.identity,database_id=(0,0,0))))
                    elif kind=="approval":object.__setattr__(x,"approval",replace(x.approval,policy="OTHER"))
                    elif kind=="checkpoint":f.mutate(lambda m:m.update(goal="post-read drift"))
                    else:
                        with f.writer() as db:
                            f.event(db,"pause_requested",{"synthetic":True});db.commit()
                    return result
                with patch.object(native,"project",side_effect=drift) as project, \
                     patch.object(budget,"evaluate",wraps=budget.evaluate) as evaluate:
                    try:
                        self.assertEqual(self.call(x),HOLD)
                        project.assert_called_once();evaluate.assert_called_once()
                    finally:authority._STOP.clear()
                after=f.state()
                if kind in ("checkpoint","journal"):
                    self.assertNotEqual(after[0],before[0])
                    self.assertEqual(after[1],before[1])
                else:self.assertEqual(after,before)


if __name__=="__main__":
    unittest.main()
