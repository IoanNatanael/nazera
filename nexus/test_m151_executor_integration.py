"""M151 integration: actual OrchestratorStore, fake host result only."""
import json
from pathlib import Path
import tempfile
import time
import unittest
from unittest.mock import Mock, patch

from nexus_orchestrator import AutopilotController, OrchestratorStore
from nexus_opencode_project import Result
from nexus_engineering import reconcile_saved_attempt


class UnifiedExecutorTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.store=OrchestratorStore(self.root/"orch")
        self.addCleanup(self.store.close)
        for k,v in {"codex_workspace":tmp.name,"ollama_fallback":"1",
                    "local_fallback_night_off":"0","opencode_text_fallback":"1","aml_enabled":"0"}.items():
            self.store.set_setting(k,v)
        self.codex=Mock(return_value=dict(ok=False,execution_started=False,
            response="",session_id=None,error="Usage limit reached for Codex"))
        self.ornith=Mock(return_value=dict(ok=True,response="Ornith text result",error=None))
        self.ap=AutopilotController(self.store,codex_runner=self.codex,
                                    local_agent_runner=self.ornith,background=False)
        self.ap.enabled=True
        self.addCleanup(self.ap.stop)
        self.ap.codex_blocked_until=time.time()+5*86400
        self.host=Mock(return_value=Result("SUCCESS","CONFIRMED",False,"LOCAL_EXECUTION_OBSERVED",
                            evidence={"tests":{"baseline":[1],"final":[0]},"changed_files":1,
                                      "workspace_path":"/fixture/work","attempt_key":"fixture"}))
        p=patch("nexus_opencode_host.run_host",self.host)
        p.start();self.addCleanup(p.stop)

    def add(self,agent="CODEX_1",prompt=None):
        prompt=prompt or 'NEXUS_ENGINEERING: {"source_ref":"main","source_path":"nexus/code.py"}\nImplement and test.'
        self.store.add_missions([dict(id="M-151-FIXTURE",agent=agent,scope="LOCAL_AND_GIT",prompt=prompt)],
                                auto_approve=True)
        return self.store.get("M-151-FIXTURE")

    def test_cooldown_source_contract_report_and_saved_attempt(self):
        self.store.set_setting("codex_workspace",str(self.root/"missing"))
        row=self.add()
        self.assertEqual(row["state"],"APPROVED")
        self.ap.step_once()
        row=self.store.get(row["id"])
        self.assertEqual((row["actual_executor"],row["state"]),("OPENCODE","RESULT_READY"))
        self.codex.assert_not_called()
        self.ornith.assert_not_called()
        job=self.host.call_args.args[0]
        self.assertIn('"source_ref":"main"',job["prompt"])
        self.assertEqual(job["mode"],"ENGINEERING")
        self.assertIsNone(self.store.get_setting("engineering:"+row["id"]))
        saved=reconcile_saved_attempt(self.ap,row,Mock())
        self.assertEqual(saved.reason_code,"LOCAL_EXECUTION_OBSERVED")
        self.ap.step_once()
        self.assertIn("LOCAL_EXECUTION_OBSERVED",self.ap.pending_report["text"])
        self.assertIn("workspace_path",self.ap.pending_report["text"])
        self.assertEqual(self.host.call_count,1)

    def test_explicit_opencode_no_snapshot_or_approval(self):
        self.assertEqual(self.add("OPENCODE")["state"],"APPROVED")
        self.ap.step_once()
        row=self.store.get("M-151-FIXTURE")
        self.assertEqual(row["state"],"RESULT_READY")
        self.assertEqual(row["attempts"],1)
        self.codex.assert_not_called()
        self.ornith.assert_not_called()

    def test_unknown_effect_never_falls_back(self):
        self.add()
        self.host.return_value=Result("UNCERTAIN","UNKNOWN",False,"TRANSPORT_UNKNOWN")
        self.ap.step_once()
        self.assertEqual(self.store.get("M-151-FIXTURE")["state"],"UNCERTAIN")
        self.ornith.assert_not_called()

    def test_quota_text_only_ornith_and_engineering_incompatible(self):
        self.add(prompt="Explain feedback control.")
        self.host.return_value=Result("BLOCKED","NONE",True,"DAILY_LIMIT")
        self.ap.step_once()
        row=self.store.get("M-151-FIXTURE")
        self.assertEqual((row["actual_executor"],row["state"]),("OLLAMA_LOCAL","RESULT_READY"))
        self.assertEqual(self.host.call_args.args[0]["mode"],"TEXT")
        self.ornith.assert_called_once()

    def test_quota_pinned_source_cannot_be_reinterpreted(self):
        self.add()
        self.host.return_value=Result("BLOCKED","NONE",True,"DAILY_LIMIT")
        self.ap.step_once()
        self.assertEqual(self.store.get("M-151-FIXTURE")["state"],"BLOCKED")
        self.ornith.assert_not_called()

    def test_explicit_codex_only(self):
        self.add(prompt="Explain feedback control, only Codex.")
        self.ap.step_once()
        self.host.assert_not_called()
        self.ornith.assert_not_called()
        self.assertEqual(self.store.get("M-151-FIXTURE")["state"],"BLOCKED")

    def test_pause_no_dispatch(self):
        self.add()
        with patch("nexus_orchestrator.coordinator_execution_paused",return_value=True):
            self.ap.step_once()
        self.codex.assert_not_called()
        self.host.assert_not_called()
        self.ornith.assert_not_called()

    def test_no_source_contract_reports_coordinator_not_operator(self):
        self.add(prompt="Modify files in the authorized project.")
        self.ap.step_once()
        row=self.store.get("M-151-FIXTURE")
        self.assertEqual(row["state"],"BLOCKED")
        self.assertIn("COORDINATOR_SOURCE_CONTRACT_REQUIRED",row["response"])
        self.host.assert_not_called()


if __name__=="__main__":
    unittest.main()
