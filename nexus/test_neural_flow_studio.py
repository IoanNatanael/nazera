"""Qualification & regression suite for NEXUS v0.10.1 — Neural Flow, Observability Engine, Timeline, Incidents & Performance."""

from __future__ import annotations

import json
import os
from pathlib import Path
import tempfile
import time
import unittest
from unittest.mock import patch
from urllib.parse import urlencode
from urllib.request import urlopen
import zipfile

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import psutil
from PySide6.QtCore import QPointF, Qt
from PySide6.QtWidgets import QApplication

from nexus_observability import DiagnosticFilters
from nexus_ui.backend import BackendAdapter
from nexus_ui.main_window import NexusMainWindow


def _get_app() -> QApplication:
    return QApplication.instance() or QApplication([])


class TestNeuralFlowDiagnosticStudio(unittest.TestCase):
    def test_01_neural_flow_20_criteria_and_focus_mode(self) -> None:
        app = _get_app()
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            backend = BackendAdapter(
                handoff_root=root / "handoff",
                data_root=root / "orch",
                aml_root=root / "aml",
                port=0,
                start_bridge=False,
            )
            try:
                backend.desk.register("COORDONATOR", "https://chatgpt.com/c/coord")
                backend.desk.register("WORKER_GPT_I", "https://chatgpt.com/c/w1")
                backend.desk.register("ARHITECT_II", "https://chatgpt.com/c/a2")
                backend.desk.register("SECURITY", "https://chatgpt.com/c/sec")

                backend.store.add_missions(
                    [
                        {"id": "M-NF-1", "agent": "WORKER_GPT_I", "scope": "GITHUB_ONLY", "prompt": "Implementare RM"},
                        {"id": "M-NF-2", "agent": "ARHITECT_II", "scope": "GITHUB_ONLY", "prompt": "Calificare RM"},
                    ],
                    source="coordinator:test",
                    auto_approve=True,
                )
                backend.store.mark_dispatched("M-NF-1")
                backend.store.record_result("M-NF-2", "Parțial", state="UNCERTAIN", error="Lipsește butonul Copy")

                win = NexusMainWindow(backend)
                win.resize(1280, 780)
                win.show()
                win.navigate_to("activity")
                app.processEvents()

                act_pg = win.pages["activity"]
                diag = act_pg.diag_widget
                nf = diag.neural_flow

                # 1. Brain Stream is the default; Neural Flow remains available.
                self.assertEqual(act_pg.mode_stack.currentIndex(), 0)
                self.assertEqual(diag._perspective, "stream")
                diag.set_perspective("neural")
                app.processEvents()
                self.assertEqual(nf.hub_item.pos(), QPointF(0, 0))

                # 2-5. Active & incident nodes visible; idle STANDBY SECURITY hidden in Activi, shown in Toți
                nf.set_show_all(False)
                app.processEvents()
                self.assertIn("WORKER_GPT_I", nf._node_items)
                self.assertIn("ARHITECT_II", nf._node_items)
                self.assertIn("RESPONSE_CAPTURE", nf._node_items)
                self.assertNotIn("SECURITY", nf._node_items)

                nf.set_show_all(True)
                app.processEvents()
                self.assertIn("SECURITY", nf._node_items)

                # 6-7. Zero bounding-box overlap & deterministic stability across refreshes
                pts_before = {k: (it.pos().x(), it.pos().y()) for k, it in nf._node_items.items()}
                items = list(nf._node_items.values())
                for i in range(len(items)):
                    for j in range(i + 1, len(items)):
                        dx = abs(items[i].pos().x() - items[j].pos().x())
                        dy = abs(items[i].pos().y() - items[j].pos().y())
                        self.assertFalse(dx < 160 and dy < 60, f"Overlap between {items[i].data_dict['id']} and {items[j].data_dict['id']}")
                diag.refresh_force()
                pts_after = {k: (it.pos().x(), it.pos().y()) for k, it in nf._node_items.items()}
                self.assertEqual(pts_before, pts_after)

                # 11-13. Node click opens inspector & Focus Mode; Edge click opens connection inspector
                nf._on_item_selected("node", nf._node_items["WORKER_GPT_I"].data_dict)
                self.assertTrue(nf.inspector.isVisible())
                self.assertIn("M-NF-1", nf.insp_body.toPlainText())
                self.assertAlmostEqual(nf._node_items["SECURITY"].opacity(), 0.24, places=2)

                edge_id = "EDGE-NEXUS-WORKER_GPT_I"
                nf._on_item_selected("edge", nf._edge_items[edge_id].data_dict)
                self.assertIn("TRC-", nf.insp_body.toPlainText())
                nf.clear_focus()
                self.assertFalse(nf.inspector.isVisible())

                # 14-16. Mission filter, Zoom, Fit to View, PNG export
                nf.set_mission_filter("M-NF-1")
                self.assertIn("WORKER_GPT_I", nf._node_items)
                nf.set_mission_filter("")
                nf.canvas.set_zoom_percent(130)
                self.assertEqual(nf.canvas._zoom_pct, 130)
                nf.fit_to_view()
                png_out = root / "map.png"
                nf.export_png(str(png_out))
                self.assertTrue(png_out.is_file() and png_out.stat().st_size > 1000)

                # 18. Freeze does NOT stop engine and counts new background events
                backend.autopilot.enabled = True
                diag._toggle_freeze(True)
                self.assertTrue(backend.autopilot.enabled)
                backend.store.log("M-NF-1", "HEARTBEAT_TEST", "nou eveniment in fundal")
                diag.refresh()
                self.assertIn("+", diag.btn_freeze.text())
                diag._toggle_freeze(False)
                backend.autopilot.enabled = False

                # 20. Reduced Motion stops pulse animation timer
                backend.store.set_setting("reduced_motion", "1")
                diag.refresh_force()
                self.assertFalse(nf._pulse_timer.isActive())

                win.close()
            finally:
                backend.close()

    def test_02_incident_investigator_timeline_messages_and_performance(self) -> None:
        app = _get_app()
        proc = psutil.Process(os.getpid())
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            backend = BackendAdapter(
                handoff_root=root / "handoff",
                data_root=root / "orch",
                aml_root=root / "aml",
                port=0,
                start_bridge=False,
            )
            try:
                backend.store.add_missions(
                    [{"id": "M-INC-1", "agent": "SECURITY", "scope": "GITHUB_ONLY", "prompt": "Audit secret sk-supersecret123456789"}],
                    source="coordinator:test",
                    auto_approve=True,
                )
                backend.store.mark_dispatched("M-INC-1")
                time.sleep(0.05)
                backend.store.record_result("M-INC-1", "Text parțial", state="UNCERTAIN", error="Lipsește Copy")
                backend.store.log("M-INC-1", "HISTORICAL_RESPONSE_REJECTED", "ID mesaj refolosit")

                obs = backend.observability
                incs = obs.detect_incidents()
                cats = {i["category"] for i in incs}
                self.assertIn("Premature Capture / Uncertain Result", cats)
                self.assertIn("Response Mismatch", cats)

                # Save redacted incident snapshot
                snap_path = obs.save_incident_snapshot(incs[0])
                self.assertTrue(snap_path.is_file())
                snap_txt = snap_path.read_text(encoding="utf-8")
                self.assertNotIn("sk-supersecret123456789", snap_txt)

                # Timeline spans & state chain
                spans = obs.build_timeline_spans()
                self.assertEqual(len(spans), 1)
                self.assertGreaterEqual(spans[0]["duration_s"], 0.0)
                chain = obs.build_mission_state_chain("M-INC-1")
                self.assertTrue(len(chain) >= 3)

                # Perspectives UI & Responsive resolutions + RSS measurement
                win = NexusMainWindow(backend)
                win.show()
                win.navigate_to("activity")
                diag = win.pages["activity"].diag_widget
                for p_key in ("stream", "timeline", "messages", "incidents", "system", "neural"):
                    diag.set_perspective(p_key)
                    app.processEvents()
                for w, h in ((1024, 600), (1280, 720), (1366, 768), (1600, 900), (1920, 1080)):
                    win.resize(w, h)
                    app.processEvents()
                    self.assertTrue(win.topbar.autopilot_btn.isVisible())

                rss_mb = proc.memory_info().rss / (1024 * 1024)
                print(f"\n[STUDIO PERF] UI+Engine RSS={rss_mb:.1f} MB")
                self.assertLess(rss_mb, 600.0)
                win.close()
            finally:
                backend.close()

    def test_delivery_status_requires_evidence_and_links_do_not_pulse_on_dispatch(self) -> None:
        _get_app()
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            backend = BackendAdapter(root / "handoff", root / "orch", root / "aml", port=0)
            try:
                worker_url = "https://chatgpt.com/c/33333333-aaaa-bbbb-cccc-333333333333"
                backend.desk.register("WORKER_GPT_I", worker_url)
                backend.store.add_missions([
                    {"id": "M-1", "agent": "WORKER_GPT_I", "scope": "REVIEW", "prompt": "One"},
                ], auto_approve=True)
                attempt = backend.store.mark_dispatched("M-1")
                backend.bridge.record_trace("BRIDGE_DISPATCH", "M-1 offered", mission_id="M-1", agent="WORKER_GPT_I")
                backend.bridge.record_trace("REPORT_ACK", "REP-1 -> ok=False", mission_id="M-1", agent="COORDONATOR")
                backend.bridge.record_trace("REPORT_ACK", "REP-1 -> ok=True", mission_id="M-1", agent="COORDONATOR")
                backend.store.log("M-1", "HISTORICAL_RESPONSE_REJECTED", "Rejected fixture")
                backend.store.log("M-1", "RESPONSE_CAPTURE_UNCERTAIN", "Uncertain fixture")
                backend.store.log("M-1", "REPORT_QUEUED", "Waiting fixture")
                obs = backend.observability

                def heartbeat(delivery_id):
                    query = urlencode({
                        "url": worker_url, "heartbeat": "1", "stage": "PROMPT_OBSERVED",
                        "mission_id": "M-1", "delivery_id": delivery_id,
                    })
                    url = f"http://127.0.0.1:{backend.bridge.port}/api/autopilot/poll?{query}"
                    with urlopen(url, timeout=4) as response:
                        self.assertEqual(json.load(response)["action"], "heartbeat")

                heartbeat("other-attempt")
                comms = obs.build_communications(mission_filter=" m-1 ")
                statuses = {row["message"]: row["status"] for row in comms}
                self.assertEqual(statuses["M-1 offered"], "PREGĂTIT")
                self.assertEqual(statuses["REP-1 -> ok=False"], "RESPINS")
                self.assertEqual(statuses["REP-1 -> ok=True"], "CONFIRMAT")
                self.assertEqual(statuses["Rejected fixture"], "RESPINS")
                self.assertEqual(statuses["Uncertain fixture"], "INCERT")
                self.assertEqual(statuses["Waiting fixture"], "ÎN AȘTEPTARE")
                self.assertNotIn("TRANSMIS", statuses.values())
                before = next(edge for edge in obs.build_neural_graph(mission_filter="M-1")["edges"]
                              if edge["peer_id"] == "WORKER_GPT_I")
                self.assertEqual(before["pulse"], "")

                heartbeat(attempt)
                heartbeat(attempt)
                observed = [row for row in obs.build_communications(mission_filter="M-1")
                            if row["kind"] == "PROMPT_OBSERVED"]
                self.assertEqual(len(observed), 1)
                self.assertEqual(observed[0]["status"], "TRANSMIS")
                after = next(edge for edge in obs.build_neural_graph(mission_filter="M-1")["edges"]
                             if edge["peer_id"] == "WORKER_GPT_I")
                self.assertEqual((after["source"], after["target"], after["pulse"]), ("NEXUS", "WORKER_GPT_I", "out"))
                self.assertFalse(after["ack_confirmed"])
            finally:
                backend.close()

    def test_exact_selection_is_shared_by_map_messages_timeline_and_export(self) -> None:
        app = _get_app()
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            backend = BackendAdapter(root / "handoff", root / "orch", root / "aml", port=0)
            window = None
            try:
                backend.store.add_missions([
                    {"id": "M-1", "agent": "WORKER_GPT_I", "scope": "REVIEW", "prompt": "one"},
                    {"id": "M-10", "agent": "WORKER_GPT_I", "scope": "REVIEW", "prompt": "ten"},
                ], auto_approve=True)
                for mid in ("M-1", "M-10"):
                    backend.store.mark_dispatched(mid)
                    backend.store.record_result(mid, "Partial fixture", state="UNCERTAIN", error="missing Copy")
                    backend.store.log(mid, "HISTORICAL_RESPONSE_REJECTED", f"marker {mid}")
                backend.bridge.record_trace("WORKER_RESULT", "Legacy trace for M-10 (WORKER_GPT_I)")
                backend.bridge.record_trace(
                    "REPORT_ACK", "REP-2 -> ok=True", agent="COORDONATOR", mission_ids=("M-1", "M-10"),
                )

                window = NexusMainWindow(backend)
                window.show()
                window.navigate_to("activity")
                diag = window.pages["activity"].diag_widget
                def settle_frame():
                    deadline = time.monotonic() + 4
                    while (diag._frame_request or backend._diagnostic_frame_busy) and time.monotonic() < deadline:
                        app.processEvents()
                        time.sleep(.01)
                    app.processEvents()
                    self.assertIsNone(diag._frame_request)
                diag.set_perspective("neural")
                settle_frame()
                nf = diag.neural_flow
                self.assertNotEqual(nf.mission_cb.findData("M-1"), -1)
                nf.mission_cb.setCurrentIndex(nf.mission_cb.findData("M-1"))
                settle_frame()
                self.assertEqual(diag.mission_filter.text(), "M-1")
                self.assertEqual(nf._node_items["WORKER_GPT_I"].data_dict["mission_id"], "M-1")
                self.assertTrue(all(i["mission_id"] == "M-1" for i in nf._last_graph["incidents"]))
                diag.mission_filter.setText("m-10")
                settle_frame()
                self.assertEqual(nf.mission_cb.currentData(), "M-10")
                diag.mission_filter.setText("m-1")
                diag.set_perspective("timeline")
                spans = backend.observability.build_timeline_spans(mission_filter="m-1")
                self.assertEqual([span["mission_id"] for span in spans], ["M-1"])
                diag.set_perspective("messages")
                diag._set_msg_submode("comms")
                settle_frame()
                rows = [diag.event_list.item(i).data(Qt.ItemDataRole.UserRole) for i in range(diag.event_list.count())]
                self.assertTrue(any(row["message"] == "marker M-1" for row in rows))
                self.assertFalse(any(row["mission_id"] == "M-10" for row in rows))
                self.assertTrue(any(row["mission_ids"] == ("M-1", "M-10") for row in rows))

                diag.set_filter(agent="WORKER_GPT_I")
                diag.watchlist_cb.setCurrentIndex(diag.watchlist_cb.findData("Response Capture"))
                diag.search_filter.setText("MARKER")
                filters = diag._current_filters()
                preview = backend.preview_diagnostic_export(filters=filters)
                entries = [json.loads(line) for line in preview["files"]["events.jsonl"].splitlines()]
                self.assertEqual([(row["mission_id"], row["detail"]) for row in entries], [("M-1", "marker M-1")])
                self.assertEqual([m["id"] for m in json.loads(preview["files"]["missions.json"])], ["M-1"])
                self.assertEqual(json.loads(preview["files"]["communications.jsonl"])["status"], "RESPINS")
                backend.store.log("M-1", "HISTORICAL_RESPONSE_REJECTED", "marker added after preview")
                zip_path = root / "filtered.zip"
                backend.export_diagnostic_session(zip_path, filters=filters, preview=preview)
                with zipfile.ZipFile(zip_path) as archive:
                    self.assertEqual(archive.read("events.jsonl").decode(), preview["files"]["events.jsonl"])
                    manifest = json.loads(archive.read("manifest.json"))
                    self.assertEqual(manifest["agent_filter"], "WORKER_GPT_I")
                    self.assertEqual(manifest["search_filter"], "MARKER")

                incident = next(i for i in backend.observability.detect_incidents() if i["mission_id"] == "M-1")
                snapshot = json.loads(backend.observability.save_incident_snapshot(incident).read_text(encoding="utf-8"))
                self.assertFalse(any(row["mission_id"] == "M-10" for row in snapshot["correlated_events"]))
                self.assertEqual(backend.preview_diagnostic_export(filters=DiagnosticFilters(mission_id="M-100"))["files"]["events.jsonl"], "")
                app.processEvents()
            finally:
                if window is not None:
                    window.close()
                backend.close()

    def test_timeline_preserves_monotonic_measurement_when_wall_clock_moves(self) -> None:
        _get_app()
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            backend = BackendAdapter(root / "handoff", root / "orch", root / "aml", start_bridge=False)
            try:
                backend.store.add_missions([
                    {"id": "M-CLOCK", "agent": "WORKER_GPT_I", "scope": "REVIEW", "prompt": "Clock"},
                ], auto_approve=True)
                with patch("nexus_orchestrator.time.time", return_value=100), patch("nexus_orchestrator.time.monotonic", return_value=50):
                    backend.store.mark_dispatched("M-CLOCK")
                with patch("nexus_orchestrator.time.time", return_value=80), patch("nexus_orchestrator.time.monotonic", return_value=56):
                    backend.store.record_result("M-CLOCK", "Done")
                span = backend.observability.build_timeline_spans(mission_filter="M-CLOCK")[0]
                self.assertEqual((span["duration_s"], span["duration_source"]), (6, "monotonic"))
                self.assertEqual(backend.store.get("M-CLOCK")["elapsed_s"], 6)
            finally:
                backend.close()

    def test_live_snapshot_is_automatic_redacted_and_not_repeated_after_refresh(self) -> None:
        app = _get_app()
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            backend = BackendAdapter(root / "handoff", root / "orch", root / "aml", start_bridge=False)
            window = None
            try:
                backend.store.add_missions([
                    {"id": "M-SNAPSHOT", "agent": "WORKER_GPT_I", "scope": "REVIEW", "prompt": "Crash fixture"},
                ], auto_approve=True)
                backend.store.mark_dispatched("M-SNAPSHOT")
                backend.store.record_result("M-SNAPSHOT", "Partial", state="UNCERTAIN", error="Copy missing sk-fakevalue1234567")
                window = NexusMainWindow(backend)
                window.show()
                window.navigate_to("activity")
                diag = window.pages["activity"].diag_widget

                def refresh_and_wait():
                    diag.refresh_force()
                    deadline = time.monotonic() + 3
                    while (diag._frame_request or backend._diagnostic_frame_busy or backend._incident_snapshot_busy) and time.monotonic() < deadline:
                        app.processEvents()
                        time.sleep(0.01)
                    self.assertFalse(backend._incident_snapshot_busy)

                refresh_and_wait()
                refresh_and_wait()
                files = list((root / "incident-snapshots").glob("*.json"))
                self.assertEqual(len(files), 1)
                raw = files[0].read_text(encoding="utf-8")
                self.assertNotIn("sk-fakevalue1234567", raw)
                self.assertEqual(json.loads(raw)["incident"]["mission_id"], "M-SNAPSHOT")
            finally:
                if window is not None:
                    window.close()
                backend.close()


if __name__ == "__main__":
    unittest.main()
