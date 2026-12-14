import json
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import threading
import time
import unittest
import zipfile
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

import psutil
from PySide6.QtWidgets import QApplication

import nexus_orchestrator as nx
from nexus_conversations import Desk
from nexus_ui.backend import BackendAdapter
from nexus_ui.agent_workspace import AgentWorkspacePage


class TestR3Reliability(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.store = nx.OrchestratorStore(self.root / "store")
        self.addCleanup(self.store.close)

    def add_mission(self, mid="R3", store=None):
        (store or self.store).add_missions(
            [{"id": mid, "agent": "CODEX_1", "scope": "LOCAL_AND_GIT", "prompt": f"probe {mid}"}],
            auto_approve=True,
        )

    def stub_codex(self, code, started=None):
        popen = subprocess.Popen

        def launch(args, **kwargs):
            if args[0] != "fake-codex":
                return popen(args, **kwargs)
            out = args[args.index("--output-last-message") + 1]
            child = popen([sys.executable, "-c", code, out], **kwargs)
            if started is not None:
                started.set()
            return child

        for mock in (patch.object(nx, "find_codex", return_value="fake-codex"), patch.object(nx.subprocess, "Popen", side_effect=launch)):
            mock.start()
            self.addCleanup(mock.stop)

    def backend(self):
        backend = BackendAdapter(self.root / "handoff", self.root / "ui", self.root / "aml", start_bridge=False)
        self.addCleanup(backend.close)
        backend.store.set_setting("codex_mode", "primary")
        backend.store.set_setting("codex_workspace", str(self.root))
        return backend

    def test_codex_drains_large_output_and_reads_large_prompt(self):
        self.stub_codex(
            "import pathlib, sys; sys.stdout.buffer.write(b'x'*262144); "
            "sys.stderr.buffer.write(b'y'*262144); "
            "pathlib.Path(sys.argv[1]).write_text(str(len(sys.stdin.buffer.read())), encoding='utf-8')"
        )
        result = nx.run_codex_mission("p" * 262144, workspace=self.root, timeout=5, cancel_event=threading.Event())
        self.assertTrue(result["ok"], result)
        self.assertEqual(result["response"], "262144")

    def test_timeout_removes_codex_process_tree(self):
        marker = self.root / "child.pid"
        self.stub_codex(
            f"import pathlib, subprocess, sys, time; "
            f"p = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(30)']); "
            f"pathlib.Path({str(marker)!r}).write_text(str(p.pid)); time.sleep(30)"
        )
        with self.assertRaises(subprocess.TimeoutExpired):
            nx.run_codex_mission("probe", workspace=self.root, timeout=1.5, cancel_event=threading.Event())
        child_pid = int(marker.read_text())
        deadline = time.monotonic() + 2
        while psutil.pid_exists(child_pid) and time.monotonic() < deadline:
            try:
                if psutil.Process(child_pid).status() == psutil.STATUS_ZOMBIE:
                    return
            except psutil.NoSuchProcess:
                return
            time.sleep(0.05)
        self.assertFalse(psutil.pid_exists(child_pid))

    def test_manual_codex_stop_is_persisted(self):
        backend = self.backend()
        self.add_mission(store=backend.store)
        started = threading.Event()
        self.stub_codex("import time; time.sleep(30)", started)
        backend.run_mission_local("R3")
        self.assertTrue(started.wait(5))
        backend.stop_target("R3")
        started_at = time.monotonic()
        while backend.has_any_running() and time.monotonic() - started_at < 8:
            time.sleep(0.03)
        self.assertEqual(backend.store.get("R3")["state"], "CANCELLED")

    def test_autopilot_codex_stop_is_persisted_and_reportable(self):
        self.add_mission()
        self.store.set_setting("codex_workspace", str(self.root))
        started = threading.Event()
        self.stub_codex("import time; time.sleep(30)", started)
        controller = nx.AutopilotController(self.store)
        try:
            controller.set_enabled(True)
            self.assertTrue(started.wait(5))
        finally:
            controller.stop()
        self.assertEqual(self.store.get("R3")["state"], "CANCELLED")
        controller.enabled = True
        controller.step_once()
        self.assertIn("R3", controller.pending_report["mission_ids"])
        self.store.set_setting("report_reply:" + controller.pending_report["id"], nx.sha256_text("fixture"))
        self.assertTrue(controller.ack_report(controller.pending_report["id"]))
        self.assertEqual(self.store.get("R3")["state"], "REPORTED")

    def test_close_leaves_database_open_until_slow_execution_saves_result(self):
        backend = self.backend()
        self.add_mission(store=backend.store)
        started = threading.Event()

        def mock_codex(*args, cancel_event, **kwargs):
            started.set()
            if not cancel_event.wait(6):
                raise RuntimeError("cancel was not requested")
            time.sleep(3.2)
            return {"cancelled": True}

        with patch("nexus_ui.backend.run_codex_mission", side_effect=mock_codex):
            backend.run_mission_local("R3")
            self.assertTrue(started.wait(3))
            backend.close()
        with closing(sqlite3.connect(backend.store.root / "nexus_v09.sqlite3")) as db:
            self.assertEqual(db.execute("SELECT state FROM missions WHERE id='R3'").fetchone()[0], "CANCELLED")
        with self.assertRaises(sqlite3.ProgrammingError):
            backend.store.get("R3")

    def test_concurrent_claims_across_connections_have_one_winner(self):
        self.add_mission()
        second = nx.OrchestratorStore(self.store.root)
        self.addCleanup(second.close)
        barrier = threading.Barrier(2)

        def claim(store):
            barrier.wait(timeout=3)
            return store.mark_dispatched("R3")

        with ThreadPoolExecutor(max_workers=2) as pool:
            result = list(pool.map(claim, [self.store, second]))
        self.assertEqual([attempt for attempt in result if attempt], ["R3-ATT-1"])
        self.assertEqual(self.store.get("R3")["attempts"], 1)

    def test_manual_and_autopilot_can_only_launch_once(self):
        backend = self.backend()
        self.add_mission(store=backend.store)
        backend.autopilot.enabled = True
        gate = threading.Barrier(2)
        launched = []
        claim = backend.store.mark_dispatched

        def race(*args, **kwargs):
            gate.wait(timeout=5)
            return claim(*args, **kwargs)

        def fake_codex(*args, **kwargs):
            launched.append(1)
            return {"ok": True, "response": "Done", "session_id": None}

        backend.autopilot.codex_runner = fake_codex
        with patch.object(backend.store, "mark_dispatched", side_effect=race), patch("nexus_ui.backend.run_codex_mission", side_effect=fake_codex):
            with ThreadPoolExecutor(max_workers=2) as pool:
                autopilot = pool.submit(backend.autopilot.step_once)
                manual = pool.submit(backend.run_mission_local, "R3")
                autopilot.result(timeout=8)
                manual.result(timeout=8)
            start = time.monotonic()
            while backend.store.get("R3")["state"] == "DISPATCHED" and time.monotonic() - start < 3:
                time.sleep(0.01)
        self.assertEqual(launched, [1])
        self.assertEqual(backend.store.get("R3")["state"], "RESULT_READY")

    def test_report_ack_rollback_preserves_sqlite_and_memory(self):
        self.add_mission()
        self.store.record_result("R3", "evidence")
        controller = nx.AutopilotController(self.store)
        controller.enabled = True
        controller.step_once()
        report_id = controller.pending_report["id"]
        self.assertFalse(controller.ack_report(report_id))
        self.store.set_setting("report_reply:" + report_id, nx.sha256_text("fixture"))
        persisted = self.store.get_setting("pending_report_json")
        with self.store.db:
            self.store.db.execute("""
                CREATE TRIGGER deny_ack BEFORE UPDATE ON settings WHEN NEW.key='pending_report_json' AND NEW.value=''
                BEGIN SELECT RAISE(ABORT, 'synthetic write failure'); END
            """)
        with self.assertRaises(sqlite3.IntegrityError):
            controller.ack_report(report_id)
        self.assertEqual(controller.pending_report["id"], report_id)
        self.assertEqual(self.store.get_setting("pending_report_json"), persisted)
        self.assertEqual(self.store.get("R3")["state"], "RESULT_READY")
        with self.store.db:
            self.store.db.execute("DROP TRIGGER deny_ack")
        self.assertTrue(controller.ack_report(report_id))
        self.assertTrue(nx.AutopilotController(self.store).ack_report(report_id))

    def test_ack_of_an_old_report_does_not_consume_a_newer_result(self):
        self.add_mission()
        self.store.mark_dispatched("R3")
        self.store.record_result("R3", "", state="FAILED", error="prior result")
        controller = nx.AutopilotController(self.store)
        controller.enabled = True
        controller.step_once()
        old_id = controller.pending_report["id"]
        self.store.approve("R3")
        self.store.mark_dispatched("R3")
        self.store.record_result("R3", "new result")
        self.store.set_setting("report_reply:" + old_id, nx.sha256_text("fixture"))
        self.assertTrue(controller.ack_report(old_id))
        self.assertEqual(self.store.get("R3")["state"], "RESULT_READY")
        controller.step_once()
        self.assertIn("new result", controller.pending_report["text"])

    def test_failed_report_persistence_is_visible_and_retryable(self):
        controller = nx.AutopilotController(self.store)
        controller.enabled = True
        with patch.object(self.store, "set_setting", side_effect=sqlite3.OperationalError("disk unavailable")):
            with self.assertRaises(sqlite3.OperationalError):
                controller.maybe_queue_standby_nudge("STANDBY")
        self.assertIsNone(controller.pending_report)
        self.assertEqual(controller.empty_nudge_count, 0)
        self.assertTrue(controller.maybe_queue_standby_nudge("STANDBY"))

    def test_report_reply_ingest_failure_and_restart_can_retry(self):
        controller = nx.AutopilotController(self.store)
        controller.enabled = True
        controller.maybe_queue_standby_nudge("STANDBY")
        report_id = controller.pending_report["id"]
        bridge = nx.LocalBridgeServer(self.store, port=0, autopilot=controller)
        bridge.start()
        self.addCleanup(bridge.stop)
        text = json.dumps({"missions": [{"id": "NEXT", "agent": "CODEX_1", "scope": "LOCAL_AND_GIT", "prompt": "new probe"}]})

        def post(path, body):
            req = Request(f"http://127.0.0.1:{bridge.port}{path}", data=json.dumps(body).encode(), headers={"Content-Type": "application/json"})
            try:
                reply = urlopen(req, timeout=4)
            except HTTPError as exc:
                reply = exc
            with reply:
                return json.load(reply)

        ingest = {"text": text, "report_id": report_id, "dedup": True}
        ack = {"report_id": report_id, "require_saved_reply": True}
        with patch.object(self.store, "add_missions", side_effect=sqlite3.OperationalError("write interrupted")):
            self.assertFalse(post("/api/coordinator/ingest", ingest)["ok"])
        self.assertFalse(post("/api/autopilot/report_ack", ack)["ok"])
        self.assertIsNone(self.store.get("NEXT"))
        self.assertTrue(post("/api/coordinator/ingest", ingest)["ok"])
        bridge.stop()
        bridge.autopilot = nx.AutopilotController(self.store)
        bridge.start()
        self.assertTrue(post("/api/coordinator/ingest", ingest)["deduplicated"])
        self.assertTrue(post("/api/autopilot/report_ack", ack)["ok"])
        self.assertIsNotNone(self.store.get("NEXT"))

    def test_worker_reload_resumes_existing_attempt_without_a_second_claim(self):
        desk = Desk(self.root / "browser-desk")
        self.addCleanup(desk.close)
        worker_url = "https://chatgpt.com/c/33333333-aaaa-bbbb-cccc-333333333333"
        desk.register("WORKER_GPT_I", worker_url)
        self.store.add_missions([
            {"id": "B-1", "agent": "WORKER_GPT_I", "scope": "REVIEW", "prompt": "First"},
            {"id": "B-2", "agent": "WORKER_GPT_I", "scope": "REVIEW", "prompt": "Second"},
        ], auto_approve=True)
        controller = nx.AutopilotController(self.store)
        controller.enabled = True
        bridge = nx.LocalBridgeServer(self.store, desk=desk, port=0, autopilot=controller)
        bridge.start()
        self.addCleanup(bridge.stop)

        def poll(**params):
            query = urlencode({"url": worker_url, **params})
            with urlopen(f"http://127.0.0.1:{bridge.port}/api/autopilot/poll?{query}", timeout=4) as response:
                return json.load(response)

        self.assertEqual(poll(observe=1)["action"], "idle")
        first = poll()
        self.assertEqual((first["action"], first["mission_id"]), ("send_prompt", "B-1"))
        self.assertEqual(poll()["action"], "idle")
        recovered = poll(resume_attempt=first["attempt_id"])
        self.assertEqual(recovered["attempt_id"], first["attempt_id"])
        self.assertEqual(self.store.get("B-1")["attempts"], 1)
        self.assertEqual(self.store.get("B-2")["state"], "APPROVED")

    def test_tool_chat_uses_history_and_persists_response_before_close(self):
        backend = self.backend()
        backend.store.set_setting("aml_enabled", "0")
        mid = backend.store.create_local_chat("agent", "mock", workspace=str(self.root), sandbox="read-only")
        fired = threading.Event()
        captured = []

        def fake_agent(prompt, **kwargs):
            captured.append(prompt)
            fired.set()
            return {"ok": True, "response": "Stored result"}

        history = [
            {"role": "user", "content": "Remember the test marker"},
            {"role": "assistant", "content": "Marker accepted"},
            {"role": "user", "content": "Use it"},
        ]
        with patch.object(backend.store, 'chat_file_scope', return_value=str(self.root)), \
             patch("nexus_ui.backend.nexus_local_agent.run_ollama_local_agent", side_effect=fake_agent):
            backend.run_agent_chat_turn(mid, "Use it", mode="workspace-write", model="mock", workspace=str(self.root), history_msgs=history)
            self.assertTrue(fired.wait(3))
            for worker in list(backend._workers):
                worker.join(timeout=3)
        self.assertIn("Marker accepted", captured[0])
        self.assertTrue(captured[0].endswith("Use it"))
        self.assertEqual(backend.store.get_chat(mid)[-1]["content"], "Stored result")

    def test_restart_rejects_stale_result_even_with_valid_hash(self):
        self.add_mission()
        first = self.store.mark_dispatched("R3")
        self.store.record_result("R3", "old output", state="UNCERTAIN")
        self.store.approve("R3")
        second = self.store.mark_dispatched("R3")
        self.assertNotEqual(first, second)
        self.assertIsNone(self.store.get("R3")["result_hash"])
        with self.store.db:
            self.store.db.execute(
                "UPDATE missions SET response=?, result_hash=?, result_attempt_id=? WHERE id='R3'",
                ("old output", nx.sha256_text("old output"), first),
            )
        self.assertEqual(self.store.recover_after_restart()["uncertain"], ["R3"])
        self.assertEqual(self.store.get("R3")["state"], "BLOCKED")

    def test_progress_checkpoint_survives_interrupted_run_and_attachment_reopens(self):
        backend = self.backend()
        page = AgentWorkspacePage(backend)
        self.addCleanup(page.close)
        source = self.root / "probe.zip"
        original = b"\x00test data\xff"
        with zipfile.ZipFile(source, 'w') as archive:
            archive.writestr('probe.bin', original)
        archived = source.read_bytes()
        page._attachments = [{"name": source.name, "path": str(source), "size": len(archived)}]
        page.composer_edit.setPlainText("Use attachment")
        with patch.object(backend, "run_agent_chat_turn") as launch:
            page._on_send()
            launch.assert_called_once()
        mid = page._current_mid
        source.unlink()
        self.assertIn("SHA-256", backend.store.get_chat(mid)[-1]["content"])

        def interrupted_runner(*args, on_progress, **kwargs):
            on_progress(1, "L0_NATIVE", [], ["file_info"])
            raise SystemExit(4)

        with self.assertRaises(SystemExit):
            backend.aml.run_supervised_local_mission(
                mission_id=mid, prompt="test", workspace=str(self.root), sandbox="read-only",
                local_agent_runner=interrupted_runner,
            )
        backend.close()
        reopened = self.backend()
        checkpoint = reopened.aml.aml_store.get_latest_checkpoint(mid)
        self.assertEqual((checkpoint.terminal_state, checkpoint.step_index), ("RUNNING", 1))
        saved = reopened.store.artifacts.list_for_mission(mid)[0]
        self.assertEqual(Path(saved["file_path"]).read_bytes(), archived)
        self.assertTrue(reopened.store.artifacts.verify_artifact(saved["artifact_id"])[0])


if __name__ == "__main__":
    unittest.main()
