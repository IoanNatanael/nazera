"""Regression & unit tests for NEXUS BrainStream Chat Overhaul (v0.11.1)."""
from __future__ import annotations

import ast
import json
import py_compile
import tempfile
import time
import unittest
from pathlib import Path
from types import SimpleNamespace

from nexus_observability import (
    DiagnosticFilters,
    ObservabilityEngine,
    build_brain_feed,
    narrate_event,
)
from nexus_orchestrator import OrchestratorStore


class TestBrainStreamOverhaul(unittest.TestCase):
    def test_narrate_event_covers_decisions_transfers_and_alerts(self):
        cases = [
            ({"kind": "IMPORTED", "mission_id": "M-047", "agent": "WORKER_GPT_II", "detail": "json_direct"}, "COORDONATOR → NEXUS", "coordinator"),
            ({"kind": "DISPATCHED", "mission_id": "M-047", "agent": "WORKER_GPT_II", "detail": "Prezentat"}, "NEXUS → WORKER_GPT_II", "dispatch"),
            ({"kind": "RESULT_READY", "mission_id": "M-047", "agent": "WORKER_GPT_II", "detail": "420 chars"}, "WORKER_GPT_II → NEXUS", "worker"),
            ({"kind": "COORD_SYNC_MISSING", "detail": "Lipsesc: M-046"}, "NEXUS → COORDONATOR", "brain"),
            ({"kind": "REPORT_DEFERRED", "detail": "Tura înlocuită"}, "CREIER NEXUS · PROTECȚIE", "issue"),
            ({"kind": "CODEX_FALLBACK_OLLAMA", "mission_id": "M-048", "detail": "Codex fără cotă"}, "CREIER NEXUS · RUTARE", "brain"),
            ({"kind": "UNCERTAIN", "mission_id": "M-045", "agent": "ARHITECT_II", "detail": "timeout"}, "ALERTĂ · ARHITECT_II", "issue"),
            ({"kind": "SELF_HEAL_WARNING", "detail": "Ollama offline"}, "AUTO-REPARARE", "issue"),
        ]
        for ev, exp_badge, exp_role in cases:
            out = narrate_event(ev)
            self.assertEqual(out["badge"], exp_badge, ev["kind"])
            self.assertEqual(out["role_kind"], exp_role, ev["kind"])
            self.assertTrue(out["headline"])
            self.assertTrue(out["body"])

    def test_build_brain_feed_chronological_suppresses_idle_tabs_and_boilerplate(self):
        now = time.time()
        snapshot = {
            "autopilot_enabled": True,
            "last_decision": "Trimit M-047 către WORKER_GPT_II",
            "active_missions": [
                {
                    "id": "M-047",
                    "agent": "WORKER_GPT_II",
                    "requested_agent": "WORKER_GPT_II",
                    "actual_executor": "WORKER_GPT_II",
                    "state": "DISPATCHED",
                    "age_s": 12.0,
                    "duration_s": 12.0,
                    "prompt_preview": "Consolidează documentația v0.13.1",
                    "response_preview": "",
                    "error": "",
                }
            ],
            "recent_completed": [
                {
                    "id": "M-046",
                    "agent": "ARHITECT_II",
                    "actual_executor": "ARHITECT_II",
                    "state": "REPORTED",
                    "updated": now - 60.0,
                    "elapsed_s": 44.2,
                    "prompt_preview": "Recuperează raportul M-044",
                    "response_preview": "Raportul M-044 a fost reconstituit integral.",
                    "error": "",
                }
            ],
            "live_previews": {"M-047": "Scriu secțiunea 2 din raport..."},
            "tab_polls": {
                "COORDONATOR": {"connected": True, "age_s": 3.0, "stage": "IDLE", "screen_signals": {"ready": True}},
                "WORKER_GPT_I": {"connected": True, "age_s": 4.0, "stage": "IDLE", "screen_signals": {"ready": True}},
                "WORKER_GPT_II": {"connected": True, "age_s": 2.0, "stage": "GENERATION_ACTIVE", "screen_signals": {"generating": True}},
                "SECURITY": {"connected": True, "age_s": 85.0, "stage": "IDLE", "screen_signals": {}},
            },
            "pending_report": None,
            "self_heal": {},
            "system_health": [],
        }
        events = [
            {"event_id": "E2", "ts": now - 20.0, "kind": "DISPATCHED", "mission_id": "M-047", "agent": "WORKER_GPT_II", "sender": "NEXUS", "recipient": "WORKER_GPT_II", "detail": "Expediată", "severity": "info"},
            {"event_id": "E1", "ts": now - 90.0, "kind": "IMPORTED", "mission_id": "M-047", "agent": "WORKER_GPT_II", "sender": "COORDONATOR", "recipient": "NEXUS", "detail": "json_direct", "severity": "info"},
        ]
        conversation = [
            {"key": "brain:1", "ts": now - 50.0, "role": "system", "text": "Analizează incidentele observate. Solicită reverificare sau prioritate de raportare numai dacă dovezile o justifică.", "message": "Analizează incidentele observate. Solicită reverificare sau prioritate de raportare numai dacă dovezile o justifică."},
            {"key": "brain:2", "ts": now - 45.0, "role": "system", "text": "Monitorizarea deterministă continuă fără schimbarea execuțiilor.", "message": "Monitorizarea deterministă continuă fără schimbarea execuțiilor."},
            {"key": "brain:3", "ts": now - 30.0, "role": "operator", "text": "Ce face M-047?", "message": "Ce face M-047?"},
        ]
        local_activities = {
            "M-LOC-1": {
                "ok": True,
                "mission_id": "M-LOC-1",
                "actual_executor": "OLLAMA_LOCAL",
                "objective": "Rulează testele locale",
                "messages": [
                    {"seq": 1, "at": now - 25.0, "role": "thought", "content": "Verific fișierele din proiect."},
                    {"seq": 2, "at": now - 22.0, "role": "tool", "content": "list_files(path='.')"},
                    {"seq": 3, "at": now - 21.0, "role": "obs", "content": "3 fișiere găsite"},
                ],
            }
        }

        feed = build_brain_feed(
            snapshot,
            events,
            conversation,
            DiagnosticFilters(),
            local_activities=local_activities,
        )
        keys = [r["key"] for r in feed]

        # Boilerplate auto turns must be suppressed; real operator turn preserved
        self.assertNotIn("brain:1", keys)
        self.assertNotIn("brain:2", keys)
        self.assertIn("brain:3", keys)

        # Idle tabs suppressed; generating & stale tabs preserved
        self.assertNotIn("tab:COORDONATOR", keys)
        self.assertNotIn("tab:WORKER_GPT_I", keys)
        self.assertIn("tab:WORKER_GPT_II", keys)
        self.assertIn("tab:SECURITY", keys)

        # Recent completed + local executor steps visible without filter
        self.assertIn("completed:M-046", keys)
        self.assertIn("local-trace:M-LOC-1:1", keys)
        self.assertIn("local-tool:M-LOC-1:2", keys)

        # Chronological ordering: E1 (oldest) before E2 before active pinned M-047
        self.assertLess(keys.index("event:E1"), keys.index("event:E2"))
        self.assertLess(keys.index("event:E2"), keys.index("mission:M-047"))

        # Live streaming preview and prompt excerpt appear on active mission card
        m47 = next(r for r in feed if r["key"] == "mission:M-047")
        self.assertIn("Consolidează documentația v0.13.1", m47["message"])
        self.assertIn("LIVE STREAMING", m47["message"])
        self.assertIn("Scriu secțiunea 2", m47["message"])

    def test_collect_events_maps_modern_directions(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = OrchestratorStore(Path(tmp) / "orch")
            try:
                store.log(None, "COORD_STANDBY", "0 misiuni noi")
                store.log(None, "COORD_SYNC_MISSING", "Lipsesc M-046")
                store.log(None, "REPORT_DEFERRED", "Păstrat local")
                store.log(None, "SELF_HEAL_WARNING", "Ollama offline")
                store.log(None, "AML_OPERATIONAL_ADVICE", "INSPECT")
                store.log("M-1", "OPERATOR_HOLD", "Pauză operator")

                fake_backend = SimpleNamespace(_closed=False, store=store, bridge=None)
                obs = ObservabilityEngine(fake_backend)
                evs = {e["kind"]: (e["sender"], e["recipient"]) for e in obs.collect_events(limit=50, group_repetitive=False)}

                self.assertEqual(evs["COORD_STANDBY"], ("COORDONATOR", "NEXUS"))
                self.assertEqual(evs["COORD_SYNC_MISSING"], ("NEXUS", "COORDONATOR"))
                self.assertEqual(evs["REPORT_DEFERRED"], ("NEXUS", "COORDONATOR"))
                self.assertEqual(evs["SELF_HEAL_WARNING"], ("NEXUS", "INFRA"))
                self.assertEqual(evs["AML_OPERATIONAL_ADVICE"], ("AML", "NEXUS"))
                self.assertEqual(evs["OPERATOR_HOLD"], ("OPERATOR", "NEXUS"))
            finally:
                store.close()

    def test_ui_files_compile_and_preserve_test_contracts(self):
        root = Path(__file__).resolve().parent
        for rel in (
            "nexus_observability.py",
            "nexus_ui/backend.py",
            "nexus_ui/brain_stream.py",
            "nexus_ui/diagnostic_widget.py",
        ):
            py_compile.compile(str(root / rel), doraise=True)

        bs_src = (root / "nexus_ui" / "brain_stream.py").read_text(encoding="utf-8")
        tree = ast.parse(bs_src)
        class_names = {n.name for n in tree.body if isinstance(n, ast.ClassDef)}
        self.assertTrue({"BrainComposer", "BrainMessageCard", "BrainStream"}.issubset(class_names))
        for required_attr in (
            "self.inspector_panel",
            "self.inspector_toggle",
            "self._action_buttons",
            "self.input",
            "self.advice",
            "self.auto",
            "self.feed",
            "self._rows",
            "def _local_mission_rows",
            "def _request",
            "def _receive",
            "def _ask",
        ):
            self.assertIn(required_attr, bs_src)


if __name__ == "__main__":
    unittest.main()
