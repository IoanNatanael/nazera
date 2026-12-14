"""Focused acceptance tests for NEXUS v0.10.1 — Observability, Response Integrity, Export & Dynamic Agent Bar."""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import tempfile
import threading
import time
import unittest
import urllib.request
import zipfile
from types import SimpleNamespace
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication, QDialog, QLabel, QPlainTextEdit, QPushButton

from nexus_governance import map_operational_state
from nexus_orchestrator import AutopilotController, LocalBridgeServer
from nexus_ui.backend import BackendAdapter, redact_secrets
from nexus_ui.brain_stream import BrainComposer
from nexus_ui.diagnostic_widget import DiagnosticLiveWidget
from nexus_ui.main_window import NexusMainWindow


def _get_app() -> QApplication:
    return QApplication.instance() or QApplication([])


class TestV101Observability(unittest.TestCase):
    def test_11_brain_composer_shrinks_when_message_is_cleared(self) -> None:
        _get_app()
        editor = BrainComposer()
        try:
            compact_height = editor.height()
            editor.setPlainText("one\ntwo\nthree\nfour\nfive")
            QApplication.processEvents()
            expanded_height = editor.height()

            self.assertGreater(expanded_height, compact_height)
            self.assertLessEqual(expanded_height, 128)

            editor.clear()
            QApplication.processEvents()
            self.assertLess(editor.height(), expanded_height)
            self.assertEqual(editor.height(), compact_height)
        finally:
            editor.deleteLater()
            QApplication.processEvents()

    def test_01_operational_state_mapping(self) -> None:
        self.assertEqual(map_operational_state("APPROVED"), "READY")
        self.assertEqual(map_operational_state("DISPATCHED"), "RUNNING")
        self.assertEqual(map_operational_state("DISPATCHED", generating=True), "GENERATING")
        self.assertEqual(map_operational_state("PENDING_APPROVAL"), "WAITING")
        self.assertEqual(map_operational_state("BLOCKED"), "BLOCKED")
        self.assertEqual(map_operational_state("UNCERTAIN"), "UNCERTAIN")
        self.assertEqual(map_operational_state("FAILED"), "FAILED")
        self.assertEqual(map_operational_state("RESULT_READY"), "RESULT_READY")
        self.assertEqual(map_operational_state("REPORTED", connected=True), "STANDBY")
        self.assertEqual(map_operational_state("REPORTED", connected=False), "OFFLINE")
        self.assertEqual(map_operational_state("DISPATCHED", stop_requested=True), "WAITING")

    def test_02_uncertain_capture_and_no_silent_timeout_requeue(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            backend = BackendAdapter(
                handoff_root=root / "handoff",
                data_root=root / "orchestrator",
                aml_root=root / "aml",
                port=0,
                start_bridge=False,
            )
            try:
                backend.store.add_missions(
                    [{"id": "M-UNC-1", "agent": "WORKER_GPT_I", "scope": "GITHUB_ONLY", "prompt": "Test capture"}],
                    source="coordinator:test",
                    auto_approve=True,
                )
                backend.store.mark_dispatched("M-UNC-1")
                ap = AutopilotController(backend.store)
                srv = LocalBridgeServer(backend.store, desk=backend.desk, port=0, autopilot=ap)
                srv.start()
                try:
                    req = urllib.request.Request(
                        f"http://127.0.0.1:{srv.port}/api/worker/result",
                        data=json.dumps({
                            "id": "M-UNC-1",
                            "response": "Răspuns parțial fără Copy",
                            "uncertain": True,
                            "uncertain_reason": "Lipsește butonul Copy",
                        }).encode("utf-8"),
                        headers={"Content-Type": "application/json"},
                        method="POST",
                    )
                    with urllib.request.urlopen(req, timeout=5) as resp:
                        res = json.loads(resp.read().decode("utf-8"))
                    self.assertTrue(res["ok"])
                    self.assertTrue(res["uncertain"])
                    self.assertEqual(backend.store.get("M-UNC-1")["state"], "UNCERTAIN")

                    # Timeout requeue must NOT silently re-approve
                    req2 = urllib.request.Request(
                        f"http://127.0.0.1:{srv.port}/api/worker/requeue",
                        data=json.dumps({"id": "M-UNC-1", "error": "Timeout 60m"}).encode("utf-8"),
                        headers={"Content-Type": "application/json"},
                        method="POST",
                    )
                    urllib.request.urlopen(req2, timeout=5).read()
                    self.assertEqual(backend.store.get("M-UNC-1")["state"], "UNCERTAIN")
                finally:
                    srv.stop()
            finally:
                backend.close()

    def test_03_export_diagnostic_zip_redacts_secrets_and_verifies_manifest(self) -> None:
        raw = "Bearer secret_token_1234567890 sk-abcdefgh1234567890 password=mysecretpass Cookie: sid=xyz123"
        red = redact_secrets(raw)
        self.assertNotIn("secret_token_1234567890", red)
        self.assertNotIn("sk-abcdefgh1234567890", red)
        self.assertNotIn("mysecretpass", red)
        self.assertNotIn("sid=xyz123", red)

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            backend = BackendAdapter(
                handoff_root=root / "handoff",
                data_root=root / "orchestrator",
                aml_root=root / "aml",
                port=0,
                start_bridge=False,
            )
            try:
                backend.store.add_missions(
                    [{"id": "M-EXP-1", "agent": "SECURITY", "scope": "GITHUB_ONLY", "prompt": "Audit token sk-secretkey1234567890"}],
                    source="coordinator:test",
                    auto_approve=True,
                )
                zip_path = root / "diag.zip"
                res = backend.export_diagnostic_session(zip_path)
                self.assertTrue(res["ok"])
                with zipfile.ZipFile(zip_path, "r") as zf:
                    names = set(zf.namelist())
                    for req_name in ("SUMMARY.md", "events.jsonl", "missions.json", "communications.jsonl", "aml.jsonl", "errors.jsonl", "system_health.json", "manifest.json"):
                        self.assertIn(req_name, names)
                    missions_txt = zf.read("missions.json").decode("utf-8")
                    self.assertNotIn("sk-secretkey1234567890", missions_txt)
                    manifest = json.loads(zf.read("manifest.json").decode("utf-8"))
                    self.assertTrue(manifest["redaction_applied"])
            finally:
                backend.close()

    def test_04_ui_navigation_agent_bar_and_responsive_screenshots(self) -> None:
        _get_app()
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            backend = BackendAdapter(
                handoff_root=root / "handoff",
                data_root=root / "orchestrator",
                aml_root=root / "aml",
                port=0,
                start_bridge=False,
            )
            try:
                win = NexusMainWindow(backend)
                self.assertNotIn("team", win.pages)
                self.assertIn("settings", win.pages)
                win.pages["settings"].open_team_section()

                # Empty standby bar
                win.agent_bar.set_expanded(False, animate=False)
                win.resize(1280, 780)
                win.show()
                QApplication.processEvents()
                self.assertEqual(win.agent_bar.is_expanded(), False)

                # Add active & blocked missions -> Dynamic Agent Status Bar shows active agents
                backend.store.add_missions(
                    [
                        {"id": "M-BAR-1", "agent": "WORKER_GPT_I", "scope": "GITHUB_ONLY", "prompt": "Task 1"},
                        {"id": "M-BAR-2", "agent": "ARHITECT_II", "scope": "GITHUB_ONLY", "prompt": "Task 2"},
                    ],
                    source="coordinator:test",
                    auto_approve=True,
                )
                backend.store.mark_dispatched("M-BAR-1")
                backend.store.record_result("M-BAR-2", "", state="BLOCKED", error="Lipsește arhiva")
                win.agent_bar.set_expanded(True, animate=False)
                win.agent_bar.refresh()
                QApplication.processEvents()

                # Save visual screenshots if artifact dir exists
                art_dir = Path(r"C:\Users\ursut\.gemini\antigravity\brain\f074eefd-96c5-4abc-8457-71138dff0e98")
                if art_dir.is_dir():
                    win.grab().save(str(art_dir / "v101_bar_expanded_active.png"))
                    win.agent_bar.set_expanded(False, animate=False)
                    QApplication.processEvents()
                    win.grab().save(str(art_dir / "v101_bar_collapsed.png"))

                    win.navigate_to("activity")
                    win.pages["activity"].show_diagnostic()
                    win.agent_bar.set_expanded(True, animate=False)
                    QApplication.processEvents()
                    win.grab().save(str(art_dir / "v101_diagnostic_live.png"))

                for w in (1024, 1280, 1366, 1600, 1920):
                    win.resize(w, 760)
                    QApplication.processEvents()
                    self.assertTrue(win.topbar.autopilot_btn.isVisible())
                win.close()
            finally:
                backend.close()

    def test_05_r2_pending_report_persistence_atomic_ack_and_recovery(self) -> None:
        from nexus_orchestrator import OrchestratorStore, sha256_text
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            store = OrchestratorStore(root)
            try:
                store.add_missions(
                    [
                        {"id": "M-REC-1", "agent": "WORKER_GPT_I", "scope": "GITHUB_ONLY", "prompt": "Task A"},
                        {"id": "M-REC-2", "agent": "WORKER_GPT_II", "scope": "GITHUB_ONLY", "prompt": "Task B"},
                    ],
                    source="coordinator:test",
                    auto_approve=True,
                )
                store.mark_dispatched("M-REC-1")
                store.mark_dispatched("M-REC-2")
                # Simulate a result from the current attempt being persisted before the crash
                with store.db:
                    store.db.execute(
                        "UPDATE missions SET response=?, result_hash=?, result_attempt_id=attempt_id WHERE id=?",
                        ("Rezultat complet", sha256_text("Rezultat complet"), "M-REC-2"),
                    )
                rec = store.recover_after_restart()
                self.assertIn("M-REC-1", rec["uncertain"])
                self.assertEqual(store.get("M-REC-1")["state"], "BLOCKED")
                self.assertEqual(store.get("M-REC-2")["state"], "RESULT_READY")

                # Persist STANDBY nudge across AutopilotController restart and verify atomic ack
                ap1 = AutopilotController(store)
                ap1.enabled = True
                # Clear active/result_ready so nudge triggers
                store.mark_reported(["M-REC-1", "M-REC-2"])
                self.assertTrue(ap1.maybe_queue_standby_nudge("STANDBY"))
                rep_id = ap1.pending_report["id"]
                ap2 = AutopilotController(store)
                self.assertIsNotNone(ap2.pending_report)
                self.assertEqual(ap2.pending_report["id"], rep_id)
                self.assertFalse(ap2.ack_report(rep_id))
                store.set_setting("report_reply:" + rep_id, "a" * 64)
                self.assertTrue(ap2.ack_report(rep_id))
                self.assertEqual(store.get_setting("pending_report_json", ""), "")
            finally:
                store.close()

    def test_06_r2_non_overwriting_migration_and_duplicate_exec_guard(self) -> None:
        from nexus_paths import ensure_migrated_user_data
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            app_dir = root / "app"
            ud = root / "user_data"
            (app_dir / "orchestrator-data" / "artifacts" / "M-1").mkdir(parents=True)
            (ud / "orchestrator-data" / "artifacts" / "M-1").mkdir(parents=True)
            (app_dir / "orchestrator-data" / "artifacts" / "M-1" / "out.txt").write_text("OLD_LEGACY", encoding="utf-8")
            (ud / "orchestrator-data" / "artifacts" / "M-1" / "out.txt").write_text("NEW_USER_DATA", encoding="utf-8")

            ensure_migrated_user_data(app_dir=app_dir, user_data_root=ud)
            self.assertEqual(
                (ud / "orchestrator-data" / "artifacts" / "M-1" / "out.txt").read_text(encoding="utf-8"),
                "NEW_USER_DATA",
            )

            backend = BackendAdapter(
                handoff_root=root / "handoff",
                data_root=root / "orch",
                aml_root=root / "aml",
                port=0,
                start_bridge=False,
            )
            try:
                backend.store.add_missions(
                    [{"id": "M-DUP-1", "agent": "OLLAMA_LOCAL", "scope": "GITHUB_ONLY", "prompt": "Test dup"}],
                    source="coordinator:test",
                    auto_approve=True,
                )
                backend.store.mark_dispatched("M-DUP-1")
                backend.run_mission_local("M-DUP-1")
                self.assertNotIn("M-DUP-1", backend._active_runs)
            finally:
                backend.close()

    def test_07_autopilot_waits_for_late_browser_tab(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            backend = BackendAdapter(
                handoff_root=root / "handoff",
                data_root=root / "orchestrator",
                aml_root=root / "aml",
                port=0,
                start_bridge=False,
            )
            clock = [0.0]
            bridge = SimpleNamespace(_trace_lock=threading.Lock(), tab_polls={})
            logs: list[str] = []
            backend.bridge = bridge
            backend.desk.register("COORDONATOR", "https://chatgpt.com/c/coord")
            backend.log_emitted.connect(lambda message, _level, _timestamp: logs.append(message))

            def advance_time(seconds: float) -> None:
                self.assertFalse(backend.autopilot.enabled)
                clock[0] += seconds
                if clock[0] == 5.0:
                    bridge.tab_polls["COORDONATOR"] = {"ts": time.time()}

            try:
                with (
                    patch("nexus_ui.backend.time.monotonic", side_effect=lambda: clock[0]),
                    patch("nexus_ui.backend.time.sleep", side_effect=advance_time),
                    patch("nexus_ui.backend.nexus_ollama.ensure_ollama_running", return_value=(True, False)),
                    patch.object(backend, "ensure_browser_connected_gently", return_value=False),
                ):
                    backend._start_autopilot_with_browser_check()

                self.assertTrue(backend.autopilot.enabled)
                self.assertTrue(any("Verificare chaturi completă: 1/1 ON" in message for message in logs))
            finally:
                backend.bridge = None
                backend.close()

    def test_09_dynamic_team_agent_persistence_mission_and_archive_guard(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            backend = BackendAdapter(
                handoff_root=root / "handoff",
                data_root=root / "orchestrator",
                aml_root=root / "aml",
                port=0,
                start_bridge=False,
            )
            try:
                entry = backend.save_dynamic_team_agent(
                    "EXPERIMENTAL_AGENT",
                    {
                        "name": "Agent experimental",
                        "description": "Analiză și documentare experimentală",
                        "type": "ChatGPT Browser",
                        "url": "https://chatgpt.com/c/experimental-agent-123",
                        "model": "default",
                        "reasoning": "medium",
                        "permissions": "review_only",
                        "available": True,
                        "enabled": True,
                        "archived": False,
                    },
                )
                self.assertEqual(entry["name"], "Agent experimental")
                result = backend.store.add_missions(
                    [{
                        "id": "M-DYNAMIC-1",
                        "agent": "EXPERIMENTAL_AGENT",
                        "scope": "REVIEW",
                        "prompt": "Verifică un rezultat experimental.",
                    }],
                    source="coordinator:test",
                    auto_approve=True,
                )
                self.assertIn("M-DYNAMIC-1", result["added"])
                backend.store.mark_dispatched("M-DYNAMIC-1")

                with self.assertRaises(ValueError):
                    backend.archive_dynamic_team_agent("EXPERIMENTAL_AGENT")

                backend.store.record_result("M-DYNAMIC-1", "Rezultat experimental", state="RESULT_READY")
                backend.store.mark_reported(["M-DYNAMIC-1"])
                backend.archive_dynamic_team_agent("EXPERIMENTAL_AGENT")
                archived = backend.dynamic_team_agents()["EXPERIMENTAL_AGENT"]
                self.assertTrue(archived["archived"])
                self.assertFalse(archived["enabled"])
            finally:
                backend.close()

            restarted = BackendAdapter(
                handoff_root=root / "handoff",
                data_root=root / "orchestrator",
                aml_root=root / "aml",
                port=0,
                start_bridge=False,
            )
            try:
                cfg = restarted.dynamic_team_agents()["EXPERIMENTAL_AGENT"]
                self.assertEqual(cfg["name"], "Agent experimental")
                self.assertTrue(cfg["archived"])
                parsed = __import__("nexus_ollama").try_parse_json_missions(
                    '{"missions":[{"id":"M-DYN-PROTOCOL","agent":"EXPERIMENTAL_AGENT","scope":"REVIEW","prompt":"Revizuire protocol experimental"}]}',
                    valid_agents=set(restarted.dynamic_team_agents()),
                )
                self.assertIsNotNone(parsed)
                self.assertEqual(parsed["missions"][0]["agent"], "EXPERIMENTAL_AGENT")
            finally:
                restarted.close()

    def test_10_manual_ask_coordinator_uses_contextual_verified_blocker(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            backend = BackendAdapter(
                handoff_root=root / "handoff",
                data_root=root / "orchestrator",
                aml_root=root / "aml",
                port=0,
                start_bridge=False,
            )
            content = b"operator-confirmed transfer"
            digest = hashlib.sha256(content).hexdigest()
            try:
                backend.autopilot.enabled = True
                backend.store.set_setting("auto_sync_coordinator", "0")
                backend.store.set_setting(
                    "coordinator_last_receipt",
                    json.dumps({
                        "outcome": "BLOCKED",
                        "status": "BLOCKED",
                        "reason": "Transferul M-052 nu era confirmat.",
                        "blocker": {
                            "id": "BLK-053",
                            "status": "UNRESOLVED",
                            "type": "ARTIFACT_TRANSFER",
                            "artifact_id": "ART-WRONG",
                            "filename": "M-052-transfer.zip",
                            "bytes": len(content),
                            "sha256": digest,
                            "automatic_retry": False,
                        },
                        "next_mission": {
                            "id": "M-054",
                            "agent": "OLLAMA_LOCAL",
                            "scope": "LOCAL_AND_GIT",
                            "objective": "Continuă după confirmarea transferului.",
                        },
                    }),
                )
                artifact = backend.store.artifacts.save_artifact(
                    "M-052",
                    "M-052-transfer.zip",
                    content,
                    artifact_type="zip",
                    recipient="OLLAMA_LOCAL",
                )
                backend.store.artifacts.transfer_artifact(
                    artifact["artifact_id"],
                    root / "ollama-workspace",
                    "OLLAMA_LOCAL",
                )

                backend.ask_coordinator()

                report = backend.autopilot.pending_report
                self.assertIsNotNone(report)
                self.assertIn("M-054", report["text"])
                self.assertIsNone(backend.store.get("M-054"))
            finally:
                backend.close()

    def test_12_deferred_report_incident_supports_explicit_recovery_only(self) -> None:
        app = _get_app()
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            backend = BackendAdapter(
                handoff_root=root / "handoff",
                data_root=root / "orchestrator",
                aml_root=root / "aml",
                port=0,
                start_bridge=False,
            )
            widget = None
            try:
                coord = "https://chatgpt.com/c/coord"
                backend.desk.register("COORDONATOR", coord)
                backend.store.add_missions(
                    [{"id": "NX-REPORT-1", "agent": "NEMOTRON", "scope": "REVIEW", "prompt": "Synthetic report"}],
                    source="coordinator:test",
                    auto_approve=True,
                )
                backend.store.record_result("NX-REPORT-1", "Synthetic result", state="RESULT_READY")
                version = backend.store.get("NX-REPORT-1")["updated"]
                report_id = "REP-DEFERRED-1"
                report = {
                    "id": report_id,
                    "text": "Preserved report body",
                    "mission_ids": ["NX-REPORT-1"],
                    "result_versions": {"NX-REPORT-1": version},
                    "ts": time.time(),
                }
                backend.store.defer_report(
                    report,
                    "RECOVERY_PENDING: no verifiable new Coordinator response; no retransmission.",
                )
                self.assertTrue(backend.store.claim_send_intent(report_id, coord))

                status = backend.coordinator_report_status(report_id)
                self.assertEqual(status["phase"], "TRANSMISSION_INITIATED")
                self.assertTrue(status["prepared"])
                self.assertTrue(status["transmission_initiated"])
                self.assertFalse(status["message_observed"])
                self.assertFalse(status["response_confirmed"])
                self.assertTrue(status["can_recover"])
                self.assertIn("RECOVERY_PENDING", status["deferred_reason"])

                incidents = backend.observability.detect_incidents()
                incident = next(item for item in incidents if item.get("report_id") == report_id)
                self.assertEqual(incident["confirmed_cause"], status["deferred_reason"])
                self.assertIn("recovery-only", incident["operator_action"])

                widget = DiagnosticLiveWidget(backend)
                widget.set_perspective("incidents")
                item = next(
                    widget.inc_list.item(index)
                    for index in range(widget.inc_list.count())
                    if (widget.inc_list.item(index).data(Qt.ItemDataRole.UserRole) or {}).get("report_id") == report_id
                )
                widget.inc_list.setCurrentItem(item)
                self.assertTrue(widget.btn_inc_report.isEnabled())

                def inspect_dialog(dialog):
                    self.assertTrue(any(
                        "RECOVERY_PENDING" in label.text()
                        for label in dialog.findChildren(QLabel)
                    ))
                    self.assertIn(
                        "Preserved report body",
                        [editor.toPlainText() for editor in dialog.findChildren(QPlainTextEdit)],
                    )
                    recover = dialog.findChild(QPushButton, "RecoverDeferredReportButton")
                    self.assertIsNotNone(recover)
                    self.assertTrue(recover.isEnabled())
                    recover.click()
                    return QDialog.DialogCode.Rejected

                with patch.object(QDialog, "exec", inspect_dialog):
                    widget._manage_incident_report()

                queued = backend.autopilot.pending_report
                self.assertEqual(queued["id"], report_id)
                self.assertTrue(queued["recovery_only"])
                self.assertTrue(backend.store.get_setting("deferred_report:" + report_id))
                self.assertFalse(backend.store.claim_send_intent(report_id, coord))

                status = backend.coordinator_report_status(report_id)
                self.assertEqual(status["phase"], "RECOVERY_QUEUED")
                self.assertFalse(status["can_recover"])

                backend.store.set_setting(
                    "delivery_observed:" + report_id,
                    json.dumps({"at": time.time(), "stage": "PROMPT_OBSERVED"}),
                )
                status = backend.coordinator_report_status(report_id)
                self.assertEqual(status["phase"], "RECOVERY_QUEUED")
                self.assertTrue(status["message_observed"])

                reply = json.dumps({
                    "missions": [{
                        "id": "NX-REPORT-NEXT",
                        "agent": "NEMOTRON",
                        "scope": "REVIEW",
                        "prompt": "Synthetic follow-up",
                    }]
                })
                reply_hash = hashlib.sha256(reply.encode("utf-8")).hexdigest()
                backend.store.set_setting("deferred_reply:" + report_id + ":" + reply_hash, reply)
                result = backend.reconcile_deferred_reply(report_id, reply_hash, coord)
                self.assertIn("NX-REPORT-NEXT", result["added"])
                self.assertIsNone(backend.autopilot.pending_report)
                self.assertEqual(backend.store.get_setting("pending_report_json", ""), "")
                self.assertEqual(
                    backend.store.get_setting("last_acknowledged_report"),
                    report_id,
                )
                status = backend.coordinator_report_status(report_id)
                self.assertEqual(status["phase"], "RESPONSE_CONFIRMED")
                self.assertTrue(status["response_confirmed"])
            finally:
                if widget is not None:
                    widget.close()
                    widget.deleteLater()
                    app.processEvents()
                backend.close()

    def test_08_autopilot_starts_with_partial_tabs_after_timeout(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            backend = BackendAdapter(
                handoff_root=root / "handoff",
                data_root=root / "orchestrator",
                aml_root=root / "aml",
                port=0,
                start_bridge=False,
            )
            clock = [0.0]
            bridge = SimpleNamespace(_trace_lock=threading.Lock(), tab_polls={})
            logs: list[str] = []
            backend.bridge = bridge
            backend.desk.register("COORDONATOR", "https://chatgpt.com/c/coord")
            backend.log_emitted.connect(lambda message, _level, _timestamp: logs.append(message))

            try:
                with (
                    patch("nexus_ui.backend.time.monotonic", side_effect=lambda: clock[0]),
                    patch("nexus_ui.backend.time.sleep", side_effect=lambda seconds: clock.__setitem__(0, clock[0] + seconds)),
                    patch("nexus_ui.backend.nexus_ollama.ensure_ollama_running", return_value=(True, False)),
                    patch.object(backend, "ensure_browser_connected_gently", return_value=False),
                ):
                    backend._start_autopilot_with_browser_check()

                self.assertTrue(backend.autopilot.enabled)
                self.assertTrue(any("a expirat după 75s: 0/1 ON" in message for message in logs))
            finally:
                backend.bridge = None
                backend.close()


if __name__ == "__main__":
    unittest.main()
