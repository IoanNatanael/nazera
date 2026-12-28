"""Actual protected fixture, socketless render_index presentation only."""
from contextlib import ExitStack
from dataclasses import replace
from pathlib import Path
import unittest
from unittest.mock import patch

import test_project_goal_preflight as prior
import project_goal_preflight as goal
import project_goal_preflight_http as bridge
from project_native_transaction_owner import ProtectedFixtureStore
import security_state as host
import restricted_policy

MARK=b'data-project-goal-preflight-fixture="1"'


class MarkerTests(unittest.TestCase):
    wire=prior.GoalTests.wire
    response=prior.GoalTests.response
    get=prior.GoalTests.get
    snapshot=prior.GoalTests.snapshot
    url=prior.GoalTests.url
    path=prior.GoalTests.path
    body=prior.GoalTests.body
    post=prior.GoalTests.post
    select=prior.GoalTests.select
    bind=prior.GoalTests.bind
    save=prior.GoalTests.save

    def setUp(self):
        prior.GoalTests.setUp(self)
        self.stubs["engine"].ROOT=Path(__file__).resolve().parents[1]
        self.o,self.b,self.s=prior.GoalTests.prepare(self,prior.SOFTWARE_GOAL,"SOFTWARE")
        self.server._project_goal_preflight_fixture=self.b

    def page(self,expected):
        status,_,raw=self.response("/")
        self.assertEqual(status,200)
        self.assertEqual(raw.count(MARK),int(expected))
        for value in (prior.SOFTWARE_GOAL,self.p,self.c,self.s.draft_sha256,"PRIVATE_DRAFT_B",
                      "private-alpha-root","synthetic-stop-token"):
            self.assertNotIn(value.encode(),raw)
        return raw

    def no_reads(self,stack):
        return [stack.enter_context(patch.object(obj,key,side_effect=AssertionError(key)))
                for obj,key in ((goal,"_read"),(goal,"_selected"),(goal,"preview"),(bridge,"current_binding"),
                                (host,"read_transaction"),(host,"connect"),(host,"write_anchor"),
                                (ProtectedFixtureStore,"_scope"),(ProtectedFixtureStore,"_view"),
                                (ProtectedFixtureStore,"_messages"),
                                (self.stubs["export_guard"],"permitted"))]

    def test_01_marker_only_current_paired_without_content(self):
        before=self.snapshot();self.roots.seen.clear()
        with ExitStack() as stack:
            spies=self.no_reads(stack)
            current=stack.enter_context(patch.object(bridge,"_current",wraps=bridge._current))
            # The marker imports the actual bridge helper, not the selected-read fence.
            self.page(True);current.assert_called_once()
            for spy in spies:spy.assert_not_called()
        self.assertEqual(self.roots.seen,[]);self.assertEqual(self.snapshot(),before)
        print("MARKER positive current bridge once; selected/body/DB/export reads zero",flush=True)

    def test_02_absent_unpaired_mismatched_c_offline_stop(self):
        before=self.snapshot()
        with ExitStack() as stack:
            spies=self.no_reads(stack)
            del self.server._project_goal_preflight_fixture;self.page(False)
            for x in (None,object(),self.read,replace(self.b)):
                self.server._project_goal_preflight_fixture=x;self.page(False)
            self.server._project_goal_preflight_fixture=self.b
            for key in ("_project_read_only_fixture","_project_draft_fixture"):
                saved=getattr(self.server,key);delattr(self.server,key)
                self.page(False);setattr(self.server,key,saved)
            with patch.object(self.app,"_session_token",None):self.page(False)
            with patch.object(self.app,"_closing",True):self.page(False)
            with patch.object(self.app,"OFFLINE_DEMO",True):self.page(False)
            with patch.object(restricted_policy,"OFFLINE_DEMO",True):self.page(False)
            self.server._adaptive_budget_preview_fixture=None
            self.page(False);del self.server._adaptive_budget_preview_fixture
            self.f.latch.set();self.page(False)
            for spy in spies:spy.assert_not_called()
        self.assertEqual(self.snapshot(),before)

    def test_03_owner_generation_pair_stop_drift(self):
        before=self.snapshot();real=self.o.observe_goal;token=self.app._session_token
        with ExitStack() as stack:
            spies=self.no_reads(stack)
            self.o.generation="9"*32;self.page(False);self.o.generation=prior.GEN
            def rotates():
                result=real();self.app._session_token="rotated";return result
            with patch.object(self.o,"observe_goal",side_effect=rotates):self.page(False)
            self.app._session_token=token
            def stops():
                result=real();self.f.latch.set();return result
            with patch.object(self.o,"observe_goal",side_effect=stops):self.page(False)
            for spy in spies:spy.assert_not_called()
        self.assertEqual(self.snapshot(),before)


if __name__=="__main__":
    unittest.main()
