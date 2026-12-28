"""Actual NZ486 protected fixture via socketless Handler, no runtime admission."""
import builtins
from contextlib import ExitStack
from pathlib import Path
from dataclasses import asdict, replace
import json
import sys
import unittest
from unittest.mock import patch

import test_project_goal_preflight as prior
import test_project_read_only_http as read_tests
import project_goal_preflight as goal
import project_goal_preflight_http as bridge
from project_native_transaction_owner import ProtectedFixtureStore
import project_scope as scope
import security_state as host
import execution_authority as authority
import restricted_policy

HOLD = {"error":"HOLD_DENIED"}


class GoalHTTPTests(unittest.TestCase):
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
    assert_private_headers=read_tests.ProjectReadOnlyTests.assert_private_headers

    def setUp(self):
        prior.GoalTests.setUp(self)

    def prepare(self,text=prior.SOFTWARE_GOAL,category="SOFTWARE"):
        o,b,s=prior.GoalTests.prepare(self,text,category)
        self.server._project_goal_preflight_fixture=b
        return o,b,s

    def target(self,p=None,c=None,category="software"):
        return self.url(p or self.p,c or self.c)+"/goal-preflight/"+category

    def test_01_three_categories_exact_one_preview_three_selected_reads(self):
        for text,category in ((prior.SOFTWARE_GOAL,"SOFTWARE"),(prior.ENGINEERING_GOAL,"ENGINEERING"),
                              (prior.RESEARCH_GOAL,"RESEARCH")):
            o,b,s=self.prepare(text,category)
            before=self.snapshot()
            export=self.stubs["export_guard"].permitted
            export.reset_mock()
            with ExitStack() as stack:
                pre=stack.enter_context(patch.object(goal,"preview",wraps=goal.preview))
                reads=stack.enter_context(patch.object(goal,"_selected",wraps=goal._selected))
                writer=stack.enter_context(patch.object(host,"connect",side_effect=AssertionError("writer")))
                anchor=stack.enter_context(patch.object(host,"write_anchor",side_effect=AssertionError("anchor")))
                history=stack.enter_context(patch.object(scope.Store,"_messages",side_effect=AssertionError("history")))
                create=stack.enter_context(patch.object(self.stubs["autonomous_engine"],"create",create=True,
                                                        side_effect=AssertionError("global create")))
                status,head,raw=self.response(self.target(category=category.lower()),extra=b"Content-Length: 0\r\n")
                self.assertEqual(status,200)
                self.assert_private_headers(head,raw)
                self.assertLessEqual(len(raw),4096)
                expected=json.loads(json.dumps(asdict(goal._template(category))))
                self.assertEqual(json.loads(raw),expected)
                self.assertEqual(json.loads(raw)["actual_budget"],"UNKNOWN")
                self.assertIs(json.loads(raw)["operational_authority"],False)
                pre.assert_called_once_with(b,s,mode="P")
                self.assertEqual(reads.call_count,3)
                for call in reads.call_args_list:self.assertEqual(call.args,(self.store,self.p,self.c))
                for spy in (writer,anchor,history,create):spy.assert_not_called()
                export.assert_called_once_with(raw,extra=(read_tests.TOKEN.decode(),))
                for value in (text,s.project_id,s.conversation_id,s.draft_sha256,"PRIVATE_DRAFT_B",
                              "FOREIGN_MESSAGE_B","private-alpha-root",read_tests.TOKEN.decode()):
                    self.assertNotIn(value.encode(),raw)
            self.assertEqual(self.snapshot(),before)
            print(category,"HTTP",status,"bytes",len(raw),"preview_calls",1,"selected_reads",3,"parity",True,flush=True)
        for mod in ("credentials","model_registry","autonomous_tools"):self.assertNotIn(mod,sys.modules)

    def test_02_wrong_scope_category_before_owner_content(self):
        o,b,s=self.prepare();before=self.snapshot();self.roots.seen.clear()
        with patch.object(o,"observe_goal",side_effect=AssertionError("owner observation")) as owner, \
             patch.object(goal,"preview",side_effect=AssertionError("preview")) as preview, \
             patch.object(ProtectedFixtureStore,"_scope",side_effect=AssertionError("root")) as root, \
             patch.object(ProtectedFixtureStore,"_view",side_effect=AssertionError("draft")) as draft:
            for path in (self.target(self.q,self.c),self.target(self.p,self.d),self.target(self.q,self.d),
                         self.target(self.p,"a"*32),self.target(category="research"),self.target(category="engineering")):
                self.assertEqual(self.get(path),(404,{"error":"NOT_FOUND"}))
            for spy in (owner,preview,root,draft):spy.assert_not_called()
        self.assertEqual(self.roots.seen,[]);self.assertEqual(self.snapshot(),before)
        # Exact owner-approved but nonexistent composite also fails before root/content.
        other=self.select(prior.SOFTWARE_GOAL,"SOFTWARE",p=self.q,c=self.c)
        _,b=self.bind(other);self.server._project_goal_preflight_fixture=b
        with patch.object(ProtectedFixtureStore,"_scope",side_effect=AssertionError("root")) as root, \
             patch.object(ProtectedFixtureStore,"_view",side_effect=AssertionError("draft")) as draft:
            self.assertEqual(self.get(self.target(self.q,self.c)),(503,HOLD))
            root.assert_not_called();draft.assert_not_called()
        self.assertEqual(self.snapshot(),before)

    def test_03_canonical_framing_token_origin(self):
        self.prepare();before=self.snapshot()
        with patch.object(goal,"preview",side_effect=AssertionError("preview")) as pre:
            for token in (None,b"wrong"):self.assertEqual(self.get(self.target(),token=token)[0],403)
            for extra in (b"Content-Length: 1\r\n",b"Content-Length: 00\r\n",b"Content-Length: 0\r\nContent-Length: 0\r\n",
                          b"Transfer-Encoding:\r\n",b"Content-Encoding: gzip\r\n",b"Expect: 100-continue\r\n",
                          b"Content-Type: application/json\r\n",b"Origin: https://foreign.invalid\r\n",
                          b"Host: localhost:8773\r\n",b"Sec-Fetch-Site: cross-site\r\n"):
                self.assertEqual(self.response(self.target(),extra=extra)[0],400)
            self.assertEqual(self.response(self.target(),host_header=b"foreign:8773")[0],400)
            for path in (self.target()+"?x=1",self.target()+"/",self.target(category="SOFTWARE"),
                         self.target(category="other"),self.target(category="%73oftware"),
                         self.target().replace(self.p,"A"*32)):
                self.assertEqual(self.response(path)[0],400)
            self.assertEqual(self.response(self.target(),method=b"POST")[0],400)
            pre.assert_not_called()
        self.assertEqual(self.snapshot(),before)

    def test_04_default_mode_orphan_c_stop_closing(self):
        o,b,s=self.prepare();before=self.snapshot()
        with patch.object(goal,"preview",side_effect=AssertionError("preview")) as pre:
            del self.server._project_goal_preflight_fixture
            self.assertEqual(self.get(self.target()),(403,HOLD))
            for invalid in (None,object(),self.read,replace(b)):
                self.server._project_goal_preflight_fixture=invalid
                self.assertIn(self.get(self.target())[0],(403,503))
            self.server._project_goal_preflight_fixture=b
            for key in ("_project_read_only_fixture","_project_draft_fixture"):
                saved=getattr(self.server,key);delattr(self.server,key)
                self.assertEqual(self.get(self.target()),(403,HOLD))
                setattr(self.server,key,saved)
            with patch.object(self.app,"OFFLINE_DEMO",True):self.assertEqual(self.get(self.target())[0],403)
            with patch.object(restricted_policy,"OFFLINE_DEMO",True):self.assertEqual(self.get(self.target()),(503,HOLD))
            with patch.object(self.app,"_closing",True):self.assertEqual(self.get(self.target()),(503,HOLD))
            self.server._adaptive_budget_preview_fixture=None
            self.assertEqual(self.get(self.target()),(403,HOLD))
            # C dispatch sees even the orphan goal attr, with other P attrs absent.
            removed={key:value for key,value in vars(self.server).items()
                     if key.startswith("_project_") and key!="_project_goal_preflight_fixture"}
            for key in removed:delattr(self.server,key)
            self.server._project_goal_preflight_fixture=None
            self.server._adaptive_budget_preview_fixture=object()
            actual_import=builtins.__import__
            attempted=[]
            def trace_import(name,*args,**kw):
                if name in ("adaptive_budget_preview_http","initial_director_budget_preview_http",
                            "initial_director_budget_preview"):
                    attempted.append(name)
                    raise AssertionError("C fixture must not load")
                return actual_import(name,*args,**kw)
            self.stubs["engine"].ROOT=Path(__file__).resolve().parents[1]
            with patch.object(builtins,"__import__",side_effect=trace_import):
                self.assertEqual(self.get("/api/autonomous/"+"b"*32+"/budget-preview"),(403,HOLD))
                status,_,page=self.response("/")
                self.assertEqual(status,200)
                self.assertNotIn(b'data-budget-preview-fixture="1"',page)
                self.assertNotIn(b'data-project-goal-preflight-fixture',page)
            self.assertEqual(attempted,[])
            for key,value in removed.items():setattr(self.server,key,value)
            self.server._project_goal_preflight_fixture=b
            del self.server._adaptive_budget_preview_fixture
            self.f.latch.set()
            self.assertEqual(self.get(self.target()),(503,HOLD))
            pre.assert_not_called()
        self.assertEqual(self.snapshot(),before)

    def test_05_stale_digest_revision_pin_owner(self):
        o,b,s=self.prepare();self.save("Independently revised goal")
        before=self.snapshot()
        self.assertEqual(self.get(self.target()),(503,HOLD))
        _,b,s=self.prepare();before=self.snapshot()
        wrong=replace(s,draft_sha256="0"*64)
        _,bad=self.bind(wrong);self.server._project_goal_preflight_fixture=bad
        self.assertEqual(self.get(self.target()),(503,HOLD))
        self.server._project_goal_preflight_fixture=b
        self.assertEqual(self.snapshot(),before)
        o=b.owner;o.generation="9"*32
        self.assertEqual(self.get(self.target()),(503,HOLD))
        o.generation=prior.GEN
        self.f.marker.write_bytes(b"0"*64)
        self.assertEqual(self.get(self.target()),(503,HOLD))
        self.assertEqual(self.f.marker.read_bytes(),b"0"*64)
        self.assertEqual(self.f.rows(),before[2]);self.assertEqual(self.f.path.read_bytes(),before[3])

    def test_06_malformed_projection_never_exports_positive(self):
        self.prepare();before=self.snapshot();expected=goal._template("SOFTWARE")
        for value in (goal.GoalHold(),dict(asdict(expected)),replace(expected,operational_authority=0),
                      replace(expected,checklist=("PRIVATE_GOAL",)),replace(expected,checklist=list(expected.checklist)),
                      replace(expected,category="RESEARCH"),replace(expected,actual_budget="REAL"),
                      replace(expected,evidence_types=("x"*5000,))):
            with patch.object(goal,"preview",return_value=value) as pre:
                self.assertEqual(self.get(self.target()),(503,HOLD));pre.assert_called_once()
        self.assertEqual(self.snapshot(),before)

    def test_07_export_denial_and_actual_saved_revision_change(self):
        o,b,s=self.prepare();before=self.snapshot()
        guard=self.stubs["export_guard"].permitted
        with patch.object(goal,"preview",wraps=goal.preview) as pre,patch.object(goal,"_selected",wraps=goal._selected) as rd:
            guard.return_value=False
            status,_,raw=self.response(self.target())
            self.assertEqual(status,403);self.assertNotIn(b"DATA_ONLY",raw)
            pre.assert_called_once();self.assertEqual(rd.call_count,2)
        guard.return_value=True;self.assertEqual(self.snapshot(),before)
        # External host writer in the export hook, not the bridge itself.
        def changed(data,*,extra):
            self.assertEqual(json.loads(data)["status"],"DATA_ONLY")
            self.store.save_draft(self.p,self.c,self.rev,"Independently saved during export")
            return True
        guard.reset_mock();guard.side_effect=changed
        with patch.object(goal,"preview",wraps=goal.preview) as pre,patch.object(goal,"_selected",wraps=goal._selected) as rd:
            self.assertEqual(self.get(self.target()),(503,HOLD))
            pre.assert_called_once();self.assertEqual(rd.call_count,3);guard.assert_called_once()
        guard.side_effect=None
        after=self.snapshot()
        self.assertEqual(before[1].ledger_sha256,after[1].ledger_sha256)
        self.assertNotEqual(before[1].metadata_sha256,after[1].metadata_sha256)
        self.assertNotEqual(before[0],after[0]);self.assertNotEqual(before[3],after[3])
        self.assertEqual(self.get(self.path())[1]["draft"],"Independently saved during export")

    def test_08_late_owner_token_binding_stop_and_final_read_failure(self):
        o,b,s=self.prepare();before=self.snapshot();guard=self.stubs["export_guard"].permitted
        old=self.app._session_token
        for change,undo in (
                (lambda:setattr(o,"generation","9"*32),lambda:setattr(o,"generation",prior.GEN)),
                (lambda:setattr(self.app,"_session_token","rotated"),lambda:setattr(self.app,"_session_token",old)),
                (lambda:setattr(self.server,"_project_goal_preflight_fixture",None),
                 lambda:setattr(self.server,"_project_goal_preflight_fixture",b)),
                (lambda:setattr(self.server,"_adaptive_budget_preview_fixture",None),
                 lambda:delattr(self.server,"_adaptive_budget_preview_fixture"))):
            def drift(*a,**kw):
                change();return True
            guard.side_effect=drift
            try:
                with patch.object(goal,"preview",wraps=goal.preview) as pre:
                    self.assertEqual(self.get(self.target()),(503,HOLD));pre.assert_called_once()
            finally:undo();guard.side_effect=None
            self.assertEqual(self.snapshot(),before)
        actual=goal._selected;calls=[]
        def lost(*a):
            calls.append(1)
            if len(calls)==3:raise OSError("private readback lost")
            return actual(*a)
        with patch.object(goal,"_selected",side_effect=lost):
            self.assertEqual(self.get(self.target()),(503,HOLD))
        self.assertEqual(len(calls),3);self.assertEqual(self.snapshot(),before)
        calls=[]
        def stopped(*a):
            v=actual(*a);calls.append(1)
            if len(calls)==3:self.f.latch.set()
            return v
        with patch.object(goal,"_selected",side_effect=stopped):
            self.assertEqual(self.get(self.target()),(503,HOLD))
        self.assertEqual(len(calls),3);self.assertTrue(authority._STOP.is_set())
        self.assertEqual(self.snapshot(),before)


if __name__=="__main__":
    unittest.main()
