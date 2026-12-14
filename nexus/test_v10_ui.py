"""Automated UI & Responsiveness Tests for NEXUS v0.10.0 (PySide6) using local fixtures."""

from __future__ import annotations

import os
import hashlib
import json
from pathlib import Path
import tempfile
import unittest

import psutil
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication
from PySide6.QtWidgets import QDialog, QPlainTextEdit
from unittest.mock import patch

from nexus_ui.backend import BackendAdapter
from nexus_ui.components import safe_markdown_to_html
from nexus_ui.main_window import NexusMainWindow
from nexus_ui.theme import build_stylesheet, pick_ui_font


class TestNexusV10UI(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.app = QApplication.instance() or QApplication([])
        cls.app.setFont(pick_ui_font())
        cls.app.setStyleSheet(build_stylesheet())

    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        self.backend = BackendAdapter(
            handoff_root=root / "handoff",
            data_root=root / "data",
            port=0,
            start_bridge=False,
        )
        # Seed realistic fixture missions & events
        self.backend.store.add_missions(
            [
                {"id": "M-101", "agent": "ARHITECT_I", "scope": "REVIEW", "model": "gpt-6-sol", "reasoning": "ridicat", "prompt": "Proiectare modul Resource Manager v0.13.1"},
                {"id": "M-102", "agent": "WORKER_GPT_I", "scope": "GITHUB_ONLY", "model": "gpt-6-sol", "reasoning": "mediu", "prompt": "Implementare teste regresie"},
                {"id": "M-103", "agent": "CODEX_1", "scope": "LOCAL_AND_GIT", "model": "gpt-6-sol", "reasoning": "usor", "prompt": "Verificare git status local"},
                {"id": "M-104", "agent": "SECURITY", "scope": "REVIEW", "prompt": "Audit permisiuni workspace"},
            ],
            source="coordinator:fixture",
            auto_approve=True,
        )
        self.backend.store.mark_dispatched("M-101", detail="Trimis la browser")
        self.backend.store.record_result("M-102", "# Rezultat M-102\n\n- **PASS**: 15/15 teste", state="RESULT_READY")
        self.backend.store.mark_reported(["M-102"])
        self.backend.store.record_result("M-103", "", state="BLOCKED", error="Codex quota exhausted")

        mid_chat = self.backend.store.create_local_chat(mode="agent", model="qwen3.5:4b", sandbox="read-only")
        self.backend.store.set_mission_meta(mid_chat, title="Analiză cod NEXUS", chat_mode="read-only")
        self.backend.store.add_chat_msg(mid_chat, "user", "Verifică structura proiectului și explică modulele principale.")
        self.backend.store.add_chat_msg(mid_chat, "tool", "inventory_files(workspace)")
        self.backend.store.add_chat_msg(
            mid_chat,
            "assistant",
            "## Structură NEXUS\n\nAm analizat modulele:\n- `nexus_orchestrator.py`: state machine & autopilot\n- `nexus_local_agent.py`: executor local izolat\n\n```python\nprint('OK')\n```",
        )
        self.chat_mid = mid_chat

        self.win = NexusMainWindow(self.backend)
        self.win.show()
        self.app.processEvents()

    def tearDown(self) -> None:
        self.win.close()
        self.backend.close()
        self.tmp.cleanup()

    def test_navigation_all_pages(self) -> None:
        for key in ("overview", "missions", "agent", "activity", "settings"):
            self.win.navigate_to(key)
            self.app.processEvents()
            self.assertEqual(self.win.stack.currentWidget(), self.win.pages[key])
        self.assertNotIn("team", self.win.pages)
        self.win.pages["settings"].open_team_section()
        self.app.processEvents()
        self.assertEqual(self.win.pages["settings"].stack.currentWidget(), self.win.pages["settings"].team_container)

    def test_deferred_reply_is_contextual_and_requires_normal_approval(self) -> None:
        store = self.backend.store
        coord = 'https://chatgpt.com/c/11111111-2222-3333-4444-555555555555'
        self.backend.desk.register('COORDONATOR', coord)
        store.add_missions([{'id':'LATE-BASE','agent':'WORKER_GPT_I','scope':'REVIEW','prompt':'Original result'}], auto_approve=True)
        store.record_result('LATE-BASE', 'Done', state='RESULT_READY')
        version = store.get('LATE-BASE')['updated']
        rid = 'REPORT-UI-1'
        report = {'id':rid, 'mission_ids':['LATE-BASE'], 'result_versions':{'LATE-BASE':version}}
        store.defer_report(report, 'late')
        store.set_setting('delivery_intent:'+rid, '1')
        store.set_setting('delivery_origin:'+rid, coord)
        reply = json.dumps({'missions':[{'id':'LATE-NEW','agent':'WORKER_GPT_I','scope':'REVIEW','prompt':'New mandate'}]})
        digest = hashlib.sha256(reply.encode()).hexdigest()
        store.set_setting('deferred_reply:'+rid+':'+digest, reply)
        self.backend.missions_changed.emit()
        self.app.processEvents()
        self.assertTrue(self.win.deferred_notice.isVisible())
        self.win.navigate_to('missions')
        page = self.win.pages['missions']
        page.refresh()
        self.assertTrue(page.deferred_btn.isVisible())
        def inspect(dlg):
            self.assertIn(reply, [w.toPlainText() for w in dlg.findChildren(QPlainTextEdit)])
            return QDialog.DialogCode.Rejected
        with patch.object(QDialog, 'exec', inspect):
            page._review_deferred_reply()
        self.assertIsNone(store.get('LATE-NEW'))
        self.backend.reconcile_deferred_reply(rid, digest, coord)
        self.assertEqual(store.get('LATE-NEW')['state'], 'PENDING_APPROVAL')
        page.refresh()
        self.assertFalse(page.deferred_btn.isVisible())
        self.assertFalse(self.win.deferred_notice.isVisible())

    def test_overview_interactive_kpi_filters(self) -> None:
        ov = self.win.pages["overview"]
        self.assertEqual(ov.kpis["active"].text().splitlines()[0], "2")      # M-101, M-104
        self.assertEqual(ov.kpis["reported"].text().splitlines()[0], "1")    # M-102
        self.assertEqual(ov.kpis["attention"].text().splitlines()[0], "1")   # M-103

        ov.kpis["attention"].click()
        self.app.processEvents()
        self.assertEqual(ov.mission_list.count(), 1)
        self.assertEqual(ov.mission_list.item(0).data(Qt.ItemDataRole.UserRole), "M-103")

        # Click again clears filter
        ov.kpis["attention"].click()
        self.app.processEvents()
        self.assertEqual(ov.mission_list.count(), 5)  # 4 missions + 1 local chat

    def test_missions_page_has_no_duplicate_chat_or_clipboard(self) -> None:
        mp = self.win.pages["missions"]
        self.assertFalse(hasattr(mp, "chat_entry"))
        self.assertFalse(hasattr(mp, "btn_clipboard_ollama"))
        self.assertEqual(mp.inspector.tabs.count(), 6)

    def test_agent_workspace_history_archive_and_markdown_safety(self) -> None:
        ag = self.win.pages["agent"]
        ag.select_conversation(self.chat_mid)
        self.app.processEvents()
        self.assertGreaterEqual(ag.msg_lay.count(), 3)

        # Safe markdown escapes script tags
        rendered = safe_markdown_to_html("<script>alert(1)</script> **bold**")
        self.assertNotIn("<script>", rendered)
        self.assertIn("&lt;script&gt;", rendered)
        self.assertIn("<b>bold</b>", rendered)

        # Archive & restore
        ag._archive_conv(self.chat_mid, True)
        self.assertTrue(self.backend.store.get(self.chat_mid)["archived"])
        ag._archive_conv(self.chat_mid, False)
        self.assertFalse(self.backend.store.get(self.chat_mid)["archived"])

        # Draft preservation across conversation switch
        ag.select_conversation(self.chat_mid)
        ag.composer_edit.setPlainText("Draft păstrat")
        other = ag.create_new_conversation()
        ag.select_conversation(self.chat_mid)
        self.assertEqual(ag.composer_edit.toPlainText(), "Draft păstrat")
        self.assertNotEqual(other, self.chat_mid)

    def test_console_clear_preserves_persistent_audit(self) -> None:
        events_before = len(self.backend.store.list_events())
        self.win.console.append_log("Linie test consolă", "info")
        self.assertGreater(len(self.win.console._entries), 0)
        self.win.console.clear_visible()
        self.assertEqual(len(self.win.console._entries), 0)
        self.assertEqual(self.win.console.text_view.toPlainText(), "")
        events_after = len(self.backend.store.list_events())
        self.assertEqual(events_before, events_after)

    def test_codex_mission_model_and_reasoning_are_selectable(self) -> None:
        settings = self.win.pages["settings"]
        settings.codex_mission_model_combo.setCurrentText("gpt-6.2-sol")
        settings.codex_mission_reasoning_combo.setCurrentText("high")

        settings.save_all()

        self.assertEqual(self.backend.store.get_setting("codex_model"), "gpt-6.2-sol")
        self.assertEqual(self.backend.store.get_setting("codex_reasoning"), "high")
        self.assertEqual(settings.save_lbl.text(), "Salvat.")

    def test_console_splitter_is_draggable_and_remembers_height(self) -> None:
        self.win.console.set_expanded(True)
        self.app.processEvents()
        splitter = self.win.main_v_splitter
        initial_height = splitter.sizes()[1]
        handle = splitter.handle(1)

        self.assertEqual(splitter.handleWidth(), 10)
        self.assertEqual(handle.cursor().shape(), Qt.CursorShape.SplitVCursor)

        splitter.moveSplitter(handle.y() - 60, 1)
        self.app.processEvents()

        resized_height = splitter.sizes()[1]
        self.assertGreater(
            resized_height,
            initial_height + 20,
            msg=(
                f"initial={initial_height}, resized={resized_height}, handle_y={handle.y()}, "
                f"sizes={splitter.sizes()}, stack_min={self.win.stack.minimumSizeHint().height()}, "
                f"stack_minimum={self.win.stack.minimumHeight()}"
            ),
        )
        self.win.console.set_expanded(False)
        self.app.processEvents()
        self.win.console.set_expanded(True)
        self.app.processEvents()
        self.assertGreater(splitter.sizes()[1], initial_height + 20)

    def test_responsive_resolutions_and_ram_cpu(self) -> None:
        resolutions = [(1024, 600), (1280, 720), (1366, 768), (1600, 900), (1920, 1080)]
        self.win.navigate_to("agent")
        for w, h in resolutions:
            self.win.resize(w, h)
            self.app.processEvents()
            ag = self.win.pages["agent"]
            self.assertTrue(ag.composer_box.isVisible())
            self.assertTrue(self.win.topbar.isVisible())
            self.assertTrue(self.win.status_bar.isVisible())

        proc = psutil.Process(os.getpid())
        rss_mb = proc.memory_info().rss / (1024 * 1024)
        self.assertLess(rss_mb, 600.0)

        # Capture screenshots of all pages and key resolutions
        shot_dir = Path(r"C:\Users\ursut\.gemini\antigravity\brain\f074eefd-96c5-4abc-8457-71138dff0e98\scratch\screenshots")
        shot_dir.mkdir(parents=True, exist_ok=True)
        self.win.resize(1366, 768)
        for key in ("overview", "missions", "agent", "activity", "team", "settings"):
            self.win.navigate_to(key)
            if key == "agent":
                self.win.pages["agent"].select_conversation(self.chat_mid)
            self.app.processEvents()
            self.win.grab().save(str(shot_dir / f"page_{key}_1366x768.png"))

        for w, h in [(1024, 600), (1920, 1080)]:
            self.win.resize(w, h)
            self.win.navigate_to("agent")
            self.app.processEvents()
            self.win.grab().save(str(shot_dir / f"agent_{w}x{h}.png"))
        print(f"\n[METRICS] UI RSS={rss_mb:.1f} MB, CPU={proc.cpu_percent(interval=0.1):.1f}%")

    def test_full_pc_access_and_codex_secondary_defaults(self) -> None:
        import nexus_local_agent
        from nexus_orchestrator import AutopilotController

        self.assertEqual(self.backend.codex_mode(), "secondary")
        self.assertEqual(self.backend.sandbox(), "full-pc")

        # full-pc allows shell command + outside-workspace file_info
        with tempfile.TemporaryDirectory() as ws, tempfile.TemporaryDirectory() as outside:
            ext_file = Path(outside) / "probe.txt"
            ext_file.write_text("ok", encoding="utf-8")
            info = nexus_local_agent._exec_tool("file_info", {"path": str(ext_file)}, Path(ws), "full-pc", lambda *a, **kw: None)
            self.assertIn("probe.txt", info)
            # Still blocked in workspace-write
            with self.assertRaises(ValueError):
                nexus_local_agent._exec_tool("file_info", {"path": str(ext_file)}, Path(ws), "workspace-write", lambda *a, **kw: None)

            called = {"cmd": None}

            class _FakeProc:
                returncode = 0
                stdout = b"PC_OK"
                stderr = b""

            def _fake_runner(argv, **kw):
                called["cmd"] = argv
                return _FakeProc()

            out = nexus_local_agent._exec_tool("run_shell", {"command": "Get-Process | Select-Object -First 3"}, Path(ws), "full-pc", _fake_runner)
            self.assertIn("PC_OK", out)
            self.assertIsNotNone(called["cmd"])

        # codex_mode='secondary' routes CODEX_1 mission to OLLAMA_LOCAL without invoking codex_runner
        codex_called = []
        ollama_called = []
        ap = AutopilotController(
            self.backend.store,
            codex_runner=lambda *a, **kw: (codex_called.append(True), {"ok": True, "response": "cx", "session_id": "s1"})[1],
            local_agent_runner=lambda *a, **kw: (ollama_called.append(True), {"ok": True, "response": "ol_ok"})[1],
        )
        self.backend.store.add_missions(
            [{"id": "M-200", "agent": "CODEX_1", "scope": "LOCAL_AND_GIT", "prompt": "Verifică structura fișierelor locale"}],
            source="coordinator:test",
            auto_approve=True,
        )
        ap.enabled = True
        ap.step_once()
        ap.enabled = False
        self.assertEqual(len(codex_called), 0)
        self.assertEqual(len(ollama_called), 1)
        m200 = self.backend.store.get("M-200")
        self.assertEqual(m200["actual_executor"], "OLLAMA_LOCAL")
        self.assertEqual(m200["state"], "RESULT_READY")

    def test_artifact_ingest_and_auto_attachment_routing(self) -> None:
        import base64
        import hashlib
        import json
        import urllib.request
        from nexus_orchestrator import LocalBridgeServer, AutopilotController

        with tempfile.TemporaryDirectory() as copy_dir:
            ap = AutopilotController(self.backend.store)
            ap.enabled = True
            srv = LocalBridgeServer(self.backend.store, desk=self.backend.desk, port=0, autopilot=ap)
            srv.start()
            try:
                port = srv.port
                self.backend.desk.register("DESIGNER", "https://chatgpt.com/c/des-test-123")
                self.backend.desk.register("WORKER_GPT_I", "https://chatgpt.com/c/worker-test-123")
                self.backend.store.add_missions(
                    [{"id": "M-013", "agent": "WORKER_GPT_I", "scope": "REVIEW", "prompt": "Produce arhiva"}],
                    source="coordinator:test", auto_approve=True,
                )
                attempt = self.backend.store.mark_dispatched("M-013", "Trimis la browser")
                zip_bytes = b"PK\x03\x04fakezippayload"
                sha = hashlib.sha256(zip_bytes).hexdigest()

                req = urllib.request.Request(
                    f"http://127.0.0.1:{port}/api/artifact/ingest",
                    data=json.dumps({
                        "mission_id": "M-013",
                        "name": "NAZERA-M013-delta.zip",
                        "content_b64": base64.b64encode(zip_bytes).decode("ascii"),
                        "sha256": sha,
                        "source_agent": "WORKER_GPT_I",
                        "attempt_id": attempt,
                        "conversation_url": "https://chatgpt.com/c/worker-test-123",
                        "copy_to_dir": copy_dir,
                    }).encode("utf-8"),
                    headers={"Content-Type": "application/json"},
                    method="POST",
                )
                with urllib.request.urlopen(req, timeout=5) as resp:
                    ing = json.loads(resp.read().decode("utf-8"))
                self.assertTrue(ing["ok"])
                self.assertEqual(ing["sha256"], sha)
                self.assertTrue((Path(copy_dir) / "NAZERA-M013-delta.zip").is_file())

                # Follow-up mission mentioning the ZIP filename should auto-attach it on /api/autopilot/poll
                self.backend.store.add_missions(
                    [{"id": "M-014", "agent": "DESIGNER", "scope": "REVIEW", "prompt": "Auditează arhiva NAZERA-M013-delta.zip"}],
                    source="coordinator:test",
                    auto_approve=True,
                )
                with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/autopilot/poll?url=https://chatgpt.com/c/des-test-123", timeout=5) as r2:
                    polled = json.loads(r2.read().decode("utf-8"))
                self.assertEqual(polled["action"], "send_prompt")
                self.assertEqual(polled["mission_id"], "M-014")
                self.assertEqual(len(polled["attachments"]), 1)
                self.assertEqual(polled["attachments"][0]["name"], "NAZERA-M013-delta.zip")
                self.assertEqual(polled["attachments"][0]["sha256"], sha)
            finally:
                srv.stop()


if __name__ == "__main__":
    unittest.main()
