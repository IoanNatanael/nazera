"""End-to-end & unit tests for NEXUS v0.11.2 Complete UX & Natural Interventions Overhaul
(Stage 1: 4-section Settings, Stage 2: Unified Operational Center + Actionable Diagnostics/Deferred Replies,
Stage 3: Natural-language Brain Direct Interventions + Local Autopilot STOP/PAUSE/REDIRECT fix)."""
from __future__ import annotations

import ast
import hashlib
import json
import py_compile
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from aml.brain_intent import propose_natural_intent
from aml.operator_commands import parse_command
from nexus_conversations import Desk
from nexus_orchestrator import AutopilotController, LocalBridgeServer, OrchestratorStore
from nexus_ui.ops_helpers import (
    apply_executor_preset,
    build_mission_diagnostic_bundle,
    dismiss_deferred_reply,
    format_error_explanation_prompt,
    resolve_executor_preset,
    summarize_deferred_reply,
)


class TestStage1SettingsHelpers(unittest.TestCase):
    def test_executor_preset_single_source_of_truth(self):
        self.assertEqual(resolve_executor_preset("codex", "secondary"), "codex")
        self.assertEqual(resolve_executor_preset("ollama", "primary"), "codex")
        self.assertEqual(resolve_executor_preset("ollama", "secondary"), "ollama")
        self.assertEqual(resolve_executor_preset("ollama", "disabled"), "ollama_only")
        self.assertEqual(resolve_executor_preset("codex", "disabled"), "ollama_only")

        self.assertEqual(apply_executor_preset("codex"), ("codex", "primary"))
        self.assertEqual(apply_executor_preset("ollama"), ("ollama", "secondary"))
        self.assertEqual(apply_executor_preset("ollama_only"), ("ollama", "disabled"))


class TestStage2OperationalCenterAndDiagnostics(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.store = OrchestratorStore(self.root / "orch")
        self.addCleanup(self.store.close)
        self.desk = Desk(self.root / "desk")
        self.addCleanup(self.desk.close)

    def test_deferred_reply_summary_and_safe_dismiss(self):
        coord = "https://chatgpt.com/c/11111111-aaaa-bbbb-cccc-111111111111"
        self.desk.register("COORDONATOR", coord)
        rid = "REP-LATE-42"
        reply_json = json.dumps({
            "missions": [{"id": "M-099", "agent": "WORKER_GPT_I", "scope": "REVIEW", "prompt": "Check release"}],
            "status": "CONTINUE",
            "reason": "Continuă validarea.",
        })
        digest = hashlib.sha256(reply_json.encode()).hexdigest()
        self.store.defer_report({"id": rid, "mission_ids": ["M-098"], "result_versions": {}}, "superseded")
        self.store.set_setting(f"deferred_reply:{rid}:{digest}", reply_json)

        info = summarize_deferred_reply({
            "report_id": rid,
            "response_hash": digest,
            "mission_ids": ["M-098"],
            "conversation_url": coord,
            "response": reply_json,
        })
        self.assertIn("M-099 → WORKER_GPT_I", info["parse_note"])
        self.assertEqual(info["proposed_missions"], ["M-099 → WORKER_GPT_I"])

        # Dismiss archives safely without faking ACK
        self.assertTrue(dismiss_deferred_reply(self.store, rid, digest))
        self.assertEqual(self.store.get_setting(f"deferred_reply:{rid}:{digest}", ""), "")
        self.assertEqual(self.store.get_setting(f"dismissed_deferred_reply:{rid}:{digest}", ""), reply_json)
        self.assertEqual(self.store.get_setting(f"report_reply:{rid}", ""), "")
        evs = [e["event"] for e in self.store.list_events(10)]
        self.assertIn("DEFERRED_REPLY_DISMISSED", evs)

    def test_mission_diagnostic_bundle_exposes_real_cause_tool_and_events(self):
        self.store.add_missions(
            [{"id": "M-ERR-1", "agent": "OLLAMA_LOCAL", "scope": "REVIEW", "prompt": "Verifică fișierele"}],
            source="coordinator:test",
            auto_approve=True,
        )
        self.store.mark_dispatched("M-ERR-1", actual_executor="OLLAMA_LOCAL")
        self.store.add_chat_msg("M-ERR-1", "tool", "run_tests(path='.')")
        self.store.record_result("M-ERR-1", "", state="BLOCKED", error="Permission denied on token sk-1234567890abcdefghijkl")

        fake_be = SimpleNamespace(store=self.store)
        bundle = build_mission_diagnostic_bundle(fake_be, "M-ERR-1")
        self.assertTrue(bundle["ok"])
        self.assertTrue(bundle["is_issue"])
        self.assertIn("Permission denied", bundle["cause"])
        self.assertNotIn("sk-1234567890abcdefghijkl", bundle["text"])
        self.assertIn("run_tests", bundle["last_tool"])
        self.assertTrue(bundle["recent_events"])

        prompt = format_error_explanation_prompt(bundle)
        self.assertIn("M-ERR-1", prompt)
        self.assertIn("Permission denied", prompt)


class TestStage3NaturalInterventionsAndCommands(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.store = OrchestratorStore(self.root / "orch")
        self.addCleanup(self.store.close)
        self.ap = AutopilotController(self.store, background=False)
        self.ap.set_enabled(True)
        self.evidence = {
            "missions": [
                {"id": "M-101", "agent": "OLLAMA_LOCAL", "state": "DISPATCHED"},
                {"id": "M-102", "agent": "WORKER_GPT_I", "state": "DISPATCHED"},
                {"id": "M-103", "agent": "ARHITECT_II", "state": "BLOCKED"},
            ]
        }

    def test_explicit_direct_commands_and_strict_safety_guards(self):
        self.assertEqual(parse_command("schimbă pe codex"), ("SWITCH_EXECUTOR", "codex"))
        self.assertEqual(parse_command("treci pe ollama"), ("SWITCH_EXECUTOR", "ollama"))
        self.assertEqual(
            parse_command("intervine M-101: verifică README.md în loc de notes.txt"),
            ("INTERVENE", "m-101|verifică README.md în loc de notes.txt"),
        )
        self.assertEqual(
            parse_command("spune coordonatorului: oprește planul vechi și verifică testele"),
            ("MESSAGE_COORDINATOR", "oprește planul vechi și verifică testele"),
        )
        # Existing safety contract: prose/questions/negations/multi-target must return None from parse_command
        for prose in ("De ce nu oprește M-1?", "stop M-1 și M-2", "nu opri M-1", "stop M-1; stop M-2", "stop"):
            self.assertIsNone(parse_command(prose), prose)

    def test_natural_language_intent_router_understands_romanian_interventions(self):
        # 1. Switch executor naturally
        p1 = propose_natural_intent("Schimbă din ollama în codex ca agent principal", self.evidence)
        self.assertIsNotNone(p1)
        self.assertEqual(p1["kind"], "SWITCH_EXECUTOR")
        self.assertEqual(p1["payload"], "codex")

        # 2. Redirect active local mission naturally
        p2 = propose_natural_intent(
            "Oprește ce face acum la M-101 și verifică mai întâi README.md",
            self.evidence,
            local_activities={"M-101": {"ok": True}},
        )
        self.assertIsNotNone(p2)
        self.assertEqual(p2["kind"], "INTERVENE_LOCAL")
        self.assertEqual(p2["target"], "M-101")
        self.assertIn("README.md", p2["payload"])

        # 3. Stop mission + message Coordinator in one natural sentence
        p3 = propose_natural_intent(
            "Lasă M-102 în pace și spune-i coordonatorului să verifice mai întâi testele",
            self.evidence,
        )
        self.assertIsNotNone(p3)
        self.assertEqual(p3["kind"], "STOP_AND_MESSAGE_COORDINATOR")
        self.assertEqual(p3["target"], "M-102")
        self.assertIn("verifice mai întâi testele", p3["payload"])

        # 4. Natural stop by agent name ("Worker GPT 1")
        p4 = propose_natural_intent("Oprește-l pe Worker GPT 1", self.evidence)
        self.assertIsNotNone(p4)
        self.assertEqual(p4["kind"], "STOP_MISSION")
        self.assertEqual(p4["target"], "M-102")

        # 5. Escalate blocked mission naturally
        p5 = propose_natural_intent("Trimite eroarea de la M-103 la coordonator", self.evidence)
        self.assertIsNotNone(p5)
        self.assertEqual(p5["kind"], "ESCALATE_MISSION")
        self.assertEqual(p5["target"], "M-103")

        # 6. Open conserved deferred reply naturally
        p6 = propose_natural_intent("Deschide răspunsul tardiv conservat", self.evidence, has_deferred_replies=True)
        self.assertIsNotNone(p6)
        self.assertEqual(p6["kind"], "OPEN_DEFERRED")

        # 7. Pure questions and negations MUST NOT trigger an action card (they go to AML)
        self.assertIsNone(propose_natural_intent("De ce s-a blocat M-103 azi?", self.evidence))
        self.assertIsNone(propose_natural_intent("Ce face M-101 acum?", self.evidence))
        self.assertIsNone(propose_natural_intent("Nu opri M-101 încă!", self.evidence))

    def test_operator_coordinator_message_queues_safely_and_does_not_overwrite_pending(self):
        ok1, msg1 = self.ap.queue_operator_coordinator_message("Schimbă prioritatea pe testele de integrare.")
        self.assertTrue(ok1, msg1)
        self.assertIsNotNone(self.ap.pending_report)
        self.assertTrue(self.ap.pending_report["id"].startswith("OPMSG-"))
        self.assertIn("Schimbă prioritatea", self.ap.pending_report["text"])

        # Second message while first is pending must NOT overwrite it
        ok2, msg2 = self.ap.queue_operator_coordinator_message("Alt mesaj")
        self.assertFalse(ok2)
        self.assertIn("Există deja un raport", msg2)

    def test_all_modified_files_compile_and_preserve_architecture(self):
        root = Path(__file__).resolve().parent
        files = [
            "aml/brain_intent.py",
            "aml/operator_commands.py",
            "nexus_observability.py",
            "nexus_orchestrator.py",
            "nexus_ui/backend.py",
            "nexus_ui/brain_stream.py",
            "nexus_ui/components.py",
            "nexus_ui/diagnostic_widget.py",
            "nexus_ui/main_window.py",
            "nexus_ui/ops_helpers.py",
            "nexus_ui/overview_page.py",
            "nexus_ui/settings_page.py",
            "nexus_ui/topbar.py",
            "test_v10_ui.py",
        ]
        for rel in files:
            py_compile.compile(str(root / rel), doraise=True)

        # Verify Misiuni removed from NAV_TOP_ITEMS in main_window.py
        mw_src = (root / "nexus_ui" / "main_window.py").read_text(encoding="utf-8")
        self.assertNotIn('("missions", "Misiuni"', mw_src)
        self.assertIn('self.pages["missions"] = ov_pg', mw_src)

        # Verify SettingsPage has exactly 4 categories
        sp_src = (root / "nexus_ui" / "settings_page.py").read_text(encoding="utf-8")
        self.assertIn('"Creier & Executanți"', sp_src)
        self.assertIn('"Echipa AI & Browser"', sp_src)
        self.assertIn('"Workspace & Permisiuni"', sp_src)
        self.assertIn('"Avansat & Sistem"', sp_src)


if __name__ == "__main__":
    unittest.main()
