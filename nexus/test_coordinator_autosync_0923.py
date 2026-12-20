"""Regression & integration tests for NEXUS 0.9.23 — Coordinator Auto-Sync on missing pending_missions,
unstructured/invalid JSON, and ALREADY_REGISTERED idle states (with strict anti-loop guard)."""
import json
import hashlib
import py_compile
import tempfile
import unittest
from pathlib import Path
from urllib.request import Request, urlopen

from nexus_conversations import Desk
from nexus_orchestrator import AutopilotController, LocalBridgeServer, OrchestratorStore


class CoordinatorAutoSyncTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.store = OrchestratorStore(self.root / "orch")
        self.addCleanup(self.store.close)
        self.desk = Desk(self.root / "desk")
        self.addCleanup(self.desk.close)
        self.coord = "https://chatgpt.com/c/44444444-aaaa-bbbb-cccc-444444444444"
        self.worker = "https://chatgpt.com/c/33333333-aaaa-bbbb-cccc-333333333333"
        self.desk.register("COORDONATOR", self.coord)
        self.desk.register("ARHITECT_II", self.worker)
        self.ap = AutopilotController(self.store, background=False)
        self.ap.enabled = True
        self.bridge = LocalBridgeServer(self.store, desk=self.desk, autopilot=self.ap, port=0)
        self.bridge.start()
        self.addCleanup(self.bridge.stop)

    def post(self, path, body):
        req = Request(
            f"http://127.0.0.1:{self.bridge.port}{path}",
            data=json.dumps(body).encode("utf-8"),
            headers={"Content-Type": "application/json"},
        )
        with urlopen(req, timeout=5) as resp:
            return json.load(resp)

    def test_missing_pending_mission_triggers_single_sync_and_recovers_on_new_mission(self):
        # Seed a finished mission for context
        self.store.add_missions(
            [{"id": "M-043", "agent": "ARHITECT_II", "scope": "REVIEW", "prompt": "Old finished"}],
            source="coordinator:test",
            auto_approve=True,
        )
        self.store.record_result("M-043", "Done", state="RESULT_READY")
        self.store.mark_reported(["M-043"])

        # Coordinator references M-046 in pending_missions, which does not exist locally
        waiting = {
            "missions": [],
            "roadmap_complete": False,
            "pending_missions": [{"id": "M-046", "agent": "ARHITECT_II", "status": "UNCONFIRMED"}],
            "reason": "Așteaptă M-046.",
        }
        r = self.post(
            "/api/coordinator/ingest",
            {"text": json.dumps(waiting), "dedup": True, "structured_only": True, "conversation_url": self.coord},
        )
        self.assertTrue(r["ok"])
        self.assertEqual(r["decision"]["pending_missing"], ["M-046"])
        # Ingest itself does not immediately mutate pending_report (preserves existing contract)
        self.assertIsNone(self.ap.pending_report)

        # Next Autopilot step detects 0 active missions + pending_missing and queues SYNC- notice
        self.ap.step_once()
        rep = self.ap.pending_report
        self.assertIsNotNone(rep)
        self.assertTrue(rep["id"].startswith("SYNC-"))
        self.assertIn("M-046", rep["text"])
        self.assertNotIn("M-043", rep["text"])
        self.assertIn("missions", rep["text"])

        # Anti-loop: if Coordinator stubbornly replies with the same missing M-046 again, do NOT loop!
        repeat_waiting = dict(waiting, reason="Încă aștept M-046.")
        self.assertTrue(self.store.claim_send_intent(rep["id"], self.coord))
        r2 = self.post(
            "/api/coordinator/ingest",
            {
                "text": json.dumps(repeat_waiting),
                "dedup": True,
                "structured_only": True,
                "report_id": rep["id"],
                "conversation_url": self.coord,
            },
        )
        self.assertTrue(r2["ok"])
        self.assertTrue(self.post("/api/autopilot/report_ack", {"report_id": rep["id"], "require_saved_reply": True})["ok"])
        self.assertIsNone(self.ap.pending_report)

        self.ap.step_once()
        self.assertIsNone(self.ap.pending_report)

        # Once Coordinator emits a real mission, streak resets and mission is imported & approved
        real_mission = {
            "missions": [{"id": "M-046", "agent": "ARHITECT_II", "scope": "REVIEW", "prompt": "Recuperează M-044"}],
            "status": "CONTINUE",
            "roadmap_complete": False,
        }
        r3 = self.post(
            "/api/coordinator/ingest",
            {"text": json.dumps(real_mission), "dedup": True, "structured_only": True, "conversation_url": self.coord},
        )
        self.assertTrue(r3["ok"])
        self.assertEqual(r3["added"], ["M-046"])
        self.assertEqual(self.store.get("M-046")["state"], "APPROVED")
        self.assertEqual(self.store.get_setting("coord_sync_streak"), "0")

    def test_unstructured_coordinator_reply_notifies_once_without_loop(self):
        r = self.post(
            "/api/coordinator/ingest",
            {"text": "Am pregătit planul dar am uitat JSON-ul.", "dedup": True, "structured_only": True, "conversation_url": self.coord},
        )
        self.assertTrue(r["ok"])
        self.assertEqual(r["decision"]["outcome"], "UNCERTAIN")

        self.ap.step_once()
        rep = self.ap.pending_report
        self.assertIsNotNone(rep)
        self.assertTrue(rep["id"].startswith("SYNC-"))
        self.assertIn("JSON", rep["text"])

        # Reply again with unstructured text -> ack succeeds, streak prevents infinite loop
        self.assertTrue(self.store.claim_send_intent(rep["id"], self.coord))
        self.post(
            "/api/coordinator/ingest",
            {"text": "Tot fără JSON.", "dedup": True, "structured_only": True, "report_id": rep["id"], "conversation_url": self.coord},
        )
        self.assertTrue(self.post("/api/autopilot/report_ack", {"report_id": rep["id"], "require_saved_reply": True})["ok"])
        self.ap.step_once()
        self.assertIsNone(self.ap.pending_report)

    def test_already_registered_idle_notifies_coordinator_once(self):
        self.store.add_missions(
            [{"id": "M-045", "agent": "ARHITECT_II", "scope": "REVIEW", "prompt": "Done"}],
            source="coordinator:test",
            auto_approve=True,
        )
        self.store.record_result("M-045", "OK", state="RESULT_READY")
        self.store.mark_reported(["M-045"])

        dup = {"missions": [{"id": "M-045", "agent": "ARHITECT_II", "scope": "REVIEW", "prompt": "Done"}]}
        r = self.post(
            "/api/coordinator/ingest",
            {"text": json.dumps(dup), "dedup": True, "structured_only": True, "conversation_url": self.coord},
        )
        self.assertTrue(r["ok"])
        self.assertEqual(r["decision"]["outcome"], "ALREADY_REGISTERED")

        self.ap.step_once()
        rep = self.ap.pending_report
        self.assertIsNotNone(rep)
        self.assertTrue(rep["id"].startswith("SYNC-"))
        self.assertIn("deja înregistrate", rep["text"])

    def test_incomplete_standby_consults_but_operator_blocked_does_not_auto_sync(self):
        # M157 policy preserves explicit STANDBY without unsolicited SYNC-; an explicit
        # transition (e.g. CONTINUE) releases STANDBY, while BLOCKED_REQUIRES_OPERATOR stays halted.
        obj = {"missions": [], "status": "STANDBY", "roadmap_complete": False}
        self.post("/api/coordinator/ingest", {"text": json.dumps(obj), "dedup": True,
                  "structured_only": True, "conversation_url": self.coord})
        self.ap.step_once()
        self.assertIsNone(self.ap.pending_report)
        self.assertTrue(self.ap.maybe_queue_coordinator_sync(
            json.loads(self.store.get_setting("coordinator_last_receipt")), operator_requested=True))
        rep = self.ap.pending_report
        self.assertIsNotNone(rep)
        self.assertTrue(rep["id"].startswith("SYNC-"))
        self.assertTrue(self.store.claim_send_intent(rep["id"], self.coord))
        self.post("/api/coordinator/ingest", {
            "text": json.dumps({"missions": [], "status": "BLOCKED_REQUIRES_OPERATOR", "roadmap_complete": False}),
            "dedup": True, "structured_only": True, "report_id": rep["id"], "conversation_url": self.coord,
        })
        self.assertTrue(self.ap.ack_report(rep["id"]))
        self.ap.step_once()
        self.assertIsNone(self.ap.pending_report)

    def test_verified_blocked_artifact_contextually_syncs_without_importing_next_mission(self):
        content = b"verified M-052 transfer archive"
        digest = hashlib.sha256(content).hexdigest()
        blocked = {
            "missions": [],
            "status": "BLOCKED",
            "roadmap_complete": False,
            "blocker": {
                "id": "BLK-053",
                "status": "UNRESOLVED",
                "type": "ARTIFACT_TRANSFER",
                "artifact_id": "ART-M-052-1eade06f",
                "filename": "NAZERA-RM-I3-R2-M052-TRANSFER.zip",
                "bytes": len(content),
                "sha256": digest,
                "required_action": "Confirmă primirea artefactului.",
                "automatic_retry": False,
            },
            "next_mission": {
                "id": "M-054",
                "agent": "OLLAMA_LOCAL",
                "scope": "LOCAL_AND_GIT",
                "objective": "Finalizează calificarea RM-I3-R2.",
                "status": "WAITING_FOR_ARTIFACT_RECEIPT",
                "activation_condition": "Confirmă identitatea artefactului.",
            },
        }
        response = self.post(
            "/api/coordinator/ingest",
            {"text": json.dumps(blocked), "dedup": True, "structured_only": True, "conversation_url": self.coord},
        )
        self.assertTrue(response["ok"])
        self.assertEqual(response["decision"]["outcome"], "BLOCKED")
        self.assertEqual(response["decision"]["blocker"]["automatic_retry"], False)
        self.assertEqual(response["decision"]["next_mission"]["id"], "M-054")
        self.assertIsNone(self.store.get("M-054"))

        self.ap.step_once()
        self.assertIsNone(self.ap.pending_report)

        artifact = self.store.artifacts.save_artifact(
            "M-052",
            "NAZERA-RM-I3-R2-M052-TRANSFER.zip",
            content,
            artifact_type="zip",
            recipient="OLLAMA_LOCAL",
        )
        self.assertNotEqual(artifact["artifact_id"], blocked["blocker"]["artifact_id"])
        self.store.artifacts.transfer_artifact(
            artifact["artifact_id"],
            self.root / "ollama-workspace",
            "OLLAMA_LOCAL",
        )
        self.ap.step_once()

        report = self.ap.pending_report
        self.assertIsNotNone(report)
        self.assertTrue(report["id"].startswith("SYNC-"))
        self.assertIn("COORD_CONTINUITY_QUERY", [
            row["event"] for row in self.store.db.execute(
                "SELECT event FROM events WHERE event='COORD_CONTINUITY_QUERY'"
            )
        ])
        self.assertIn("BLK-053", report["text"])
        self.assertIn("M-054", report["text"])
        self.assertIn("M-052", report["text"])
        self.assertIn(artifact["artifact_id"], report["text"])
        self.assertIn(digest, report["text"])
        self.assertIn("Nicio misiune nu a fost importată automat.", report["text"])
        self.assertIsNone(self.store.get("M-054"))

        self.assertFalse(self.ap.ack_report(report["id"]))
        self.assertTrue(self.store.claim_send_intent(report["id"], self.coord))
        self.assertTrue(self.post('/api/coordinator/ingest', dict(report_id=report["id"], conversation_url=self.coord,
                             structured_only=True, text='{"missions":[],"status":"STANDBY"}'))['ok'])
        self.assertTrue(self.ap.ack_report(report["id"]))
        self.ap.step_once()
        self.assertIsNone(self.ap.pending_report)

    def test_resolved_blocker_respects_auto_sync_setting_but_manual_request_is_contextual(self):
        content = b"manual sync artifact"
        digest = hashlib.sha256(content).hexdigest()
        blocked = {
            "missions": [],
            "status": "BLOCKED",
            "blocker": {
                "id": "BLK-MANUAL",
                "status": "UNRESOLVED",
                "type": "ARTIFACT_TRANSFER",
                "artifact_id": "ART-WRONG-ID",
                "filename": "manual-transfer.zip",
                "bytes": len(content),
                "sha256": digest,
                "automatic_retry": False,
            },
            "next_mission": {
                "id": "M-MANUAL",
                "agent": "OLLAMA_LOCAL",
                "scope": "LOCAL_AND_GIT",
                "objective": "Continue după confirmarea transferului.",
            },
        }
        self.post(
            "/api/coordinator/ingest",
            {"text": json.dumps(blocked), "dedup": True, "structured_only": True, "conversation_url": self.coord},
        )
        artifact = self.store.artifacts.save_artifact(
            "M-052",
            "manual-transfer.zip",
            content,
            artifact_type="zip",
            recipient="OLLAMA_LOCAL",
        )
        self.store.artifacts.transfer_artifact(
            artifact["artifact_id"],
            self.root / "manual-ollama-workspace",
            "OLLAMA_LOCAL",
        )
        self.store.set_setting("auto_sync_coordinator", "0")

        self.ap.step_once()
        self.assertIsNone(self.ap.pending_report)
        receipt = json.loads(self.store.get_setting("coordinator_last_receipt"))
        self.assertTrue(self.ap.maybe_queue_coordinator_sync(receipt, operator_requested=True))
        self.assertIn("BLK-MANUAL", self.ap.pending_report["text"])
        self.assertIsNone(self.store.get("M-MANUAL"))

    def test_legacy_blocked_receipt_recovers_transfer_from_historical_mission_prompt(self):
        content = b"legacy archive from M-052"
        digest = hashlib.sha256(content).hexdigest()
        filename = "legacy-transfer.zip"
        self.store.add_missions(
            [{
                "id": "M-053",
                "agent": "OLLAMA_LOCAL",
                "scope": "LOCAL_AND_GIT",
                "prompt": (
                    "# M-053\n"
                    "- Referinta: ART-M-052-1eade06f.\n"
                    f"- Fisier: {filename}.\n"
                    f"- Dimensiune: {len(content)} bytes.\n"
                    f"- SHA-256: {digest}.\n"
                ),
            }],
            source="coordinator:test",
            auto_approve=True,
        )
        self.store.record_result(
            "M-053",
            "BLOCKED_ARTIFACT_TRANSFER: arhiva nu era disponibilă.",
            state="BLOCKED",
            error="BLOCKED_ARTIFACT_TRANSFER",
        )
        self.store.mark_reported(["M-053"])
        legacy_receipt = {
            "outcome": "BLOCKED",
            "status": "BLOCKED",
            "reason": "Transferul fizic M-052 rămâne neconfirmat.",
            "receipt_hash": "legacy-receipt-hash",
        }
        self.store.set_setting("coordinator_last_receipt", json.dumps(legacy_receipt))
        artifact = self.store.artifacts.save_artifact(
            "M-052",
            filename,
            content,
            artifact_type="zip",
            recipient="OLLAMA_LOCAL",
        )
        self.store.artifacts.transfer_artifact(
            artifact["artifact_id"],
            self.root / "legacy-ollama-workspace",
            "OLLAMA_LOCAL",
        )

        self.ap.step_once()
        report = self.ap.pending_report
        self.assertIsNotNone(report)
        self.assertTrue(report["id"].startswith("SYNC-"))
        self.assertIn("LEGACY-M-053", report["text"])
        self.assertIn(artifact["artifact_id"], report["text"])
        self.assertIn(digest, report["text"])
        self.assertIn("Nicio misiune nu a fost importată automat.", report["text"])
        self.assertEqual(self.store.list_missions("APPROVED"), [])

    def test_compile_orchestrator(self):
        py_compile.compile(str(Path(__file__).resolve().parent / "nexus_orchestrator.py"), doraise=True)


if __name__ == "__main__":
    unittest.main()
