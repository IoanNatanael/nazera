"""NZ-106: actual app/engine code, all effectful dependencies replaced.

No server, OS credential access, persistent state, or provider imports.
"""
from copy import deepcopy
from email.message import Message
from hashlib import sha256
import importlib.util
from io import BytesIO
import json
from pathlib import Path
import re
import sys
from types import ModuleType, SimpleNamespace
import unittest
from unittest.mock import Mock, patch
import security_control as _classifier_control
import storage_paths as _classifier_storage

ROOT=Path(__file__).resolve().parents[1]
GOAL="Obiectiv sintetic pentru planificare"
PLAN=json.dumps({"tasks":[
    {"id":"a","title":"A","prompt":"A","provider":"ollama","deps":[]},
    {"id":"b","title":"B","prompt":"B","provider":"ollama","deps":["a"]}]})

class Denied(RuntimeError):
    pass

def load(name):
    spec=importlib.util.spec_from_file_location(name,ROOT/(name+".py"))
    module=importlib.util.module_from_spec(spec)
    sys.modules[name]=module
    spec.loader.exec_module(module)
    return module


class ConsentTests(unittest.TestCase):
    def setUp(self):
        names=("secure_http","storage_paths","gemini_api","research_tools","quotas",
               "python_lab","external_providers","tool_ecosystem","data_engine",
               "semantic_memory","execution_authority","security_control","safe_artifacts",
               "export_guard","autonomous_engine","engineering_execution","intelligence_lab",
               "capacity","specialist_tools")
        stubs={name:ModuleType(name) for name in names}
        context=patch.dict(sys.modules,stubs)
        context.start();self.addCleanup(context.stop)
        stubs["secure_http"].urlopen=Mock(side_effect=AssertionError("network forbidden"))
        stubs["storage_paths"].workspace_data=Mock(side_effect=AssertionError("storage forbidden"))
        self.g=stubs["gemini_api"]
        self.g.status=Mock(return_value={"configured":True,"enabled":["gemini-a","gemini-b"]})
        self.g.routed=Mock(return_value=(PLAN,"gemini-a",[]))
        stubs["python_lab"].status=Mock(return_value={"ready":False})
        stubs["security_control"].SecurityDenied=Denied
        stubs["security_control"].SecurityControl=Mock()
        stubs["security_control"].LAUNCH_GATE=Mock()
        self.auth=stubs["execution_authority"]
        self.persisted={}
        self.auth.classic_state=Mock(side_effect=lambda mid:deepcopy(self.persisted[mid]))
        self.grant=Mock(return_value=True)
        self.auth.control=Mock(return_value=SimpleNamespace(grant_exists=self.grant))
        stubs["safe_artifacts"].write_text=Mock(return_value="fixture-digest")
        for name,callback in (("register_secret",lambda x:None),("checked_text",lambda x:x),
                              ("checked_record",lambda x:json.dumps(x)),("diagnostic",str)):
            setattr(stubs["export_guard"],name,callback)
        stubs["autonomous_engine"].ACTIVE=set()
        stubs["autonomous_engine"].list_missions=Mock(return_value=[])
        load("identity");load("http_routes")
        self.e=load("engine")
        self.e.workspace=Mock(return_value=ROOT)
        self.e.save=Mock(side_effect=lambda m,**kw:self.persisted.update({m["id"]:deepcopy(m)}))
        self.e.log=Mock()
        self.e.classic_model=Mock(return_value=PLAN)
        self.e.local_plan_prompt=Mock(side_effect=lambda m,p:p)
        self.app=load("app")

    def create(self,**kwargs):
        with patch.object(self.e.threading,"Thread") as thread:
            m=self.e.create(GOAL,"live",["gemini"],**kwargs)
            thread.return_value.start.assert_called_once()
        return m

    def pair_session(self):
        from test_operator_pairing import CODE,SESSION
        with patch.object(self.app.secrets,"token_urlsafe",side_effect=[CODE,SESSION]):
            self.assertEqual(self.app._issue_pair(),CODE)
            self.assertEqual(self.app._consume_pair(CODE,self.app.time.monotonic()+1),SESSION)
        return SESSION

    def post(self,body,authenticated=True):
        raw=json.dumps(body).encode()
        h=self.app.Handler.__new__(self.app.Handler)
        # Ordinary unmarked, weakref-capable host object; no listener or profile.
        h.server=type("OrdinaryServer",(),{})()
        h.path="/api/missions";h.command="POST";h.requestline="POST /api/missions HTTP/1.1"
        h.headers=Message()
        h.headers["Host"]=f"127.0.0.1:{self.app.PORT}"
        h.headers["Content-Type"]="application/json"
        h.headers["Content-Length"]=str(len(raw))
        h.headers["X-Studio-Token"]=self.pair_session() if authenticated else "invalid-fixture"
        h.rfile=BytesIO(raw);h.respond=Mock()
        # The current pre-auth route classifiers import the real host schema
        # and StoragePaths type. Keep those import-only definitions actual;
        # the engine/Handler already retain the original inert action ports.
        # Do not fake a classification or a successful result-ledger read.
        with patch.dict(sys.modules,{"storage_paths":_classifier_storage,
                                    "security_control":_classifier_control}), \
             patch.object(_classifier_storage,"workspace_data",side_effect=AssertionError("storage forbidden")), \
             patch.object(_classifier_storage,"user_data_root",side_effect=AssertionError("storage forbidden")), \
             patch.object(_classifier_storage,"session_paths",side_effect=AssertionError("storage forbidden")):
            import security_state
            # public_mission now also asks for the revision projection through
            # an anchored read, not only engine.conn. Both unavailable reads
            # are explicitly denied in this planning-only fixture.
            with patch.object(self.e,"workspace_data",return_value=ROOT/"fixture-no-result-ledger"), \
                 patch.object(security_state,"read_transaction",side_effect=Denied("fixture_no_result_ledger")), \
                 patch.object(self.e.threading,"Thread"), \
                 patch.object(self.e,"conn",side_effect=Denied("fixture_no_result_ledger")):
                h.do_POST()
        return h.respond.call_args.args

    def test_default_off_with_gemini_configured(self):
        m=self.create()
        self.assertIs(m["advisor"],False)
        self.assertNotIn("advisor_consent",m)
        self.assertEqual(len(self.e.make_plan(m)),2)
        self.e.classic_model.assert_called_once()
        self.g.routed.assert_not_called()

    def test_engine_requires_strict_confirmation(self):
        for flag in (False,None,0,1,"true",[],{}):
            with self.subTest(flag=flag),self.assertRaises(ValueError):
                self.create(advisor=True,advisor_confirmed=flag)
        for flag in (None,1,"true"):
            with self.subTest(advisor=flag),self.assertRaises(ValueError):
                self.create(advisor=flag,advisor_confirmed=True)
        self.e.save.assert_not_called()
        self.g.routed.assert_not_called()

    def test_api_auth_and_separate_confirmation(self):
        body={"goal":GOAL,"mode":"live","providers":["gemini"]}
        self.assertEqual(self.post(dict(body,advisor=True,advisor_confirmed=True),False)[0],403)
        for extra in ({"advisor":True},{"advisor":True,"advisor_confirmed":False},
                      {"advisor":True,"advisor_confirmed":1},{"advisor":"true","advisor_confirmed":True},
                      {"advisor_confirmed":None}):
            self.assertEqual(self.post(dict(body,**extra))[0],400)
        self.e.save.assert_not_called()
        status,m=self.post(body)
        self.assertEqual(status,201)
        self.assertIs(m["advisor"],False)
        self.assertNotIn("advisor_consent",m)
        self.assertEqual(m["aggregate_provenance"],"HOLD")
        self.e.make_plan(deepcopy(self.persisted[m["id"]]))
        self.g.routed.assert_not_called()
        status,m=self.post(dict(body,advisor=True,advisor_confirmed=True,
                                advisor_consent={"destination":"forged"}))
        self.assertEqual(status,201)
        self.assertNotIn("advisor_consent",m)  # H07 public projection hides internal consent.
        m=deepcopy(self.persisted[m["id"]])
        self.assertEqual(m["advisor_consent"],{
            "mission_id":m["id"],"goal_sha256":sha256(GOAL.encode()).hexdigest(),
            "scope":"planning","destination":"gemini","models":["gemini-a","gemini-b"]})
        self.e.make_plan(m)
        self.g.routed.assert_called_once()

    def test_legitimate_receipt_and_one_mock_call(self):
        m=self.create(advisor=True,advisor_confirmed=True)
        self.assertEqual(m["advisor_consent"],{
            "mission_id":m["id"],"goal_sha256":sha256(GOAL.encode()).hexdigest(),
            "scope":"planning","destination":"gemini","models":["gemini-a","gemini-b"]})
        self.e.make_plan(m)
        self.assertEqual(self.auth.classic_state.call_count,2)
        self.grant.assert_called_once_with(m["id"])
        self.g.routed.assert_called_once()
        prompt,role,profile,mid,cap,models=self.g.routed.call_args.args
        self.assertIn(GOAL,prompt)
        self.assertEqual((role,profile,mid,cap,models),("planning","balanced",m["id"],60,["gemini-a","gemini-b"]))
        self.e.classic_model.assert_not_called()

    def test_legacy_and_binding_mismatch_are_local(self):
        mutations=(lambda m:m.pop("advisor_consent"),
                   lambda m:m["advisor_consent"].update(mission_id="aaaaaaaaaaaa"),
                   lambda m:m.update(goal="changed"),
                   lambda m:m["advisor_consent"].update(destination="other"),
                   lambda m:m["advisor_consent"].update(scope="execution"),
                   lambda m:m.update(models=["gemini-other"]),
                   lambda m:m.update(advisor=False))
        for mutate in mutations:
            m=self.create(advisor=True,advisor_confirmed=True)
            mutate(m);self.persisted[m["id"]]=deepcopy(m)
            self.assertEqual(len(self.e.make_plan(m)),2)
            self.assertNotIn("advisor_consent",m)
        self.g.routed.assert_not_called()
        self.assertEqual(self.e.classic_model.call_count,len(mutations))

    def test_persisted_receipt_removed_or_changed_immediately_before_route(self):
        for key in ("advisor_consent","goal","models"):
            m=self.create(advisor=True,advisor_confirmed=True)
            current=deepcopy(m)
            if key=="advisor_consent":current.pop(key)
            elif key=="goal":current[key]="different"
            else:current[key]=["gemini-other"]
            self.auth.classic_state.side_effect=[deepcopy(m),current]
            self.e.make_plan(m)
            self.assertNotIn("advisor_consent",m)
            self.auth.classic_state.side_effect=lambda mid:deepcopy(self.persisted[mid])
        self.g.routed.assert_not_called()
        self.assertEqual(self.e.classic_model.call_count,3)

    def test_revoked_authority_fails_before_route(self):
        m=self.create(advisor=True,advisor_confirmed=True)
        for value in (False,Denied("grant_unavailable")):
            self.grant.return_value=False
            self.grant.side_effect=value if isinstance(value,Exception) else None
            with self.assertRaises(Denied):
                self.e.make_plan(m)
        self.g.routed.assert_not_called()
        self.e.classic_model.assert_not_called()

    def test_cloud_failure_and_format_retry_stay_local(self):
        for result in (RuntimeError("unapproved fragment"),("invalid JSON","gemini-a",[])):
            self.g.routed.reset_mock()
            self.e.classic_model.reset_mock()
            m=self.create(advisor=True,advisor_confirmed=True)
            self.g.routed.side_effect=result if isinstance(result,Exception) else None
            if not isinstance(result,Exception):self.g.routed.return_value=result
            self.assertEqual(len(self.e.make_plan(m)),2)
            self.g.routed.assert_called_once()
            self.e.classic_model.assert_called_once()
            self.assertNotIn("unapproved fragment",self.g.routed.call_args.args[0])

    def test_security_denial_from_router_not_retried_or_local_fallback(self):
        m=self.create(advisor=True,advisor_confirmed=True)
        self.g.routed.side_effect=Denied("execution_uncertain_no_retry")
        with self.assertRaises(Denied):
            self.e.make_plan(m)
        self.g.routed.assert_called_once()
        self.e.classic_model.assert_not_called()

    def test_ui_default_and_explicit_request_wiring(self):
        h=(ROOT/"static/index.html").read_text(encoding="utf-8")
        js=(ROOT/"static/ui.js").read_text(encoding="utf-8")
        advisor=re.search(r'<input[^>]*id="advisor"[^>]*>',h).group()
        self.assertNotIn("checked",advisor)
        self.assertIn("înaintea aprobării planului",h)
        self.assertIn("advisor,advisor_confirmed:advisor",js)
        self.assertIn("function goalLength(){$('advisor').checked=false;",js)
        self.assertIn("function compose(){if(offlineDemoActive())return;if(projectMode&&!projectExit())return;$('advisor').checked=false;",js)
