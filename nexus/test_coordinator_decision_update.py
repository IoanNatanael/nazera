import json
import tempfile
import unittest
import urllib.request
from pathlib import Path
from unittest.mock import patch
from nexus_ollama import try_parse_json_missions, extract_missions
from nexus_orchestrator import OrchestratorStore, coordinator_receipt, AutopilotController, LocalBridgeServer

def parse(obj):
    return try_parse_json_missions(json.dumps(obj))

class TestCoordinatorDecision(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.store = OrchestratorStore(Path(self.tmp.name) / "orch")
        self.addCleanup(self.store.close)
    def tearDown(self):
        pass
    def outcome(self, obj):
        return parse(obj)["decision"]["outcome"]
    def receipt(self, obj):
        return coordinator_receipt(self.store, parse(obj), {"added": [], "skipped": []})
    def test_exact_case_missing(self):
        obj = {"missions": [], "status": "RESUME_EXISTING_WORK", "roadmap_complete": False,
               "pending_missions": [{"id": "M-044", "agent": "ARHITECT_II", "prompt": "Do not import"}]}
        res = parse(obj)
        self.assertEqual(res["missions"], [])
        info = self.receipt(obj)
        self.assertEqual(info["outcome"], "RESUME_EXISTING_WORK")
        self.assertEqual(info["pending_missing"], ["M-044"])
        self.assertIsNone(self.store.get("M-044"))
    def test_existing(self):
        mission = {"id":"M-044","agent":"ARHITECT_II","scope":"REVIEW","prompt":"Review"}
        self.store.add_missions([mission], auto_approve=False)
        info = self.receipt({"missions":[],"status":"RESUME_EXISTING_WORK","pending_missions":[{"id":"M-044"}]})
        self.assertEqual(info["pending_missing"], [])
        self.assertEqual(info["pending_existing"][0]["id"], "M-044")
        self.assertEqual(self.store.get("M-044")["state"], "PENDING_APPROVAL")
    def test_blocked(self):
        self.assertEqual(self.outcome({"missions":[],"status":"BLOCKED_REQUIRES_OPERATOR"}),"BLOCKED")
    def test_waiting(self):
        self.assertEqual(self.outcome({"missions":[],"status":"WAITING_FOR_RESULTS"}),"WAITING")
    def test_standby(self):
        self.assertEqual(self.outcome({"missions":[],"status":"STANDBY"}),"STANDBY")
    def test_done_boolean(self):
        self.assertEqual(self.outcome({"missions":[],"roadmap_complete":True}),"ROADMAP_COMPLET")
        self.assertEqual(self.outcome({"missions":[],"roadmap_completed":True}),"ROADMAP_COMPLET")
    def test_done_marker(self):
        self.assertEqual(try_parse_json_missions('ROADMAP_COMPLET')["decision"]["outcome"],"ROADMAP_COMPLET")
        self.assertEqual(try_parse_json_missions('ROADMAP_COMPLET\n```json\n{"missions":[]}\n```')["decision"]["outcome"],"ROADMAP_COMPLET")
    def test_false(self):
        self.assertNotEqual(self.outcome({"missions":[],"roadmap_complete":False,"reason":"ROADMAP_COMPLET nu este confirmat"}),"ROADMAP_COMPLET")
    def test_conflict(self):
        self.assertEqual(self.outcome({"missions":[],"status":"ROADMAP_COMPLET","roadmap_complete":False}),"UNCERTAIN")
        self.assertEqual(self.outcome({"missions":[],"roadmap_complete":True,"roadmap_completed":False}),"UNCERTAIN")
    def test_pending_conflict(self):
        self.assertEqual(self.outcome({"missions":[],"roadmap_complete":True,"pending_missions":["M-044"]}),"UNCERTAIN")
    def test_done_with_new_mission(self):
        self.assertEqual(self.outcome({"missions":[{"id":"M-1","agent":"ARHITECT_II","scope":"REVIEW","prompt":"Review"}],"roadmap_complete":True}),"UNCERTAIN")
    def test_invalid_missions(self):
        self.assertEqual(self.outcome({"missions":[{}],"status":"CONTINUE"}),"UNCERTAIN")
    def test_no_model_call(self):
        with patch("nexus_ollama._post_json",side_effect=AssertionError("Model called")):
            result = extract_missions('{"missions":[],"status":"RESUME_EXISTING_WORK"}')
        self.assertEqual(result["decision"]["outcome"],"RESUME_EXISTING_WORK")
    def test_decision_only_json_keeps_pending_reference_without_import(self):
        obj = {
            "roadmap_complete": False,
            "pending_missions": [{"id": "M-046", "agent": "ARHITECT_II", "status": "UNCONFIRMED"}],
            "reason": "Așteaptă rezultatul M-046.",
        }
        response = "Starea proiectului:\n```json\n" + json.dumps(obj) + "\n```\nActivități în desfășurare."
        with patch("nexus_ollama._post_json",side_effect=AssertionError("Model called")):
            result = extract_missions(response)
        self.assertEqual(result["missions"], [])
        self.assertEqual(result["decision"]["outcome"], "WAITING")
        self.assertEqual(result["decision"]["pending_ids"], ["M-046"])
        info = coordinator_receipt(self.store, result, {"added": [], "skipped": []})
        self.assertEqual(info["pending_missing"], ["M-046"])
        self.assertIsNone(self.store.get("M-046"))
    def test_invalid_missions_field_with_decision_metadata_is_uncertain(self):
        result = try_parse_json_missions(json.dumps({
            "missions": None,
            "status": "STANDBY",
        }))
        self.assertEqual(result["missions"], [])
        self.assertEqual(result["decision"]["outcome"], "UNCERTAIN")
    def test_idle_autopilot_asks_coordinator_on_start(self):
        ap = AutopilotController(self.store, background=False)
        ap.set_enabled(True)
        ap.step_once()
        self.assertIsNotNone(ap.pending_report)
        self.assertTrue(ap.pending_report['id'].startswith('SYNC-'))
        self.assertEqual(ap.pending_report['mission_ids'],[])
        self.assertIn("Nu există execuții eligibile active",ap.pending_report["text"])
        self.assertIn("roadmap_complete: true",ap.pending_report["text"])
        self.assertIn("consultare unică",ap.status_text)
        ap.stop()
    def test_explicit_coordinator_standby_is_not_repeated(self):
        self.store.set_setting("coordinator_last_receipt", json.dumps({
            "outcome": "STANDBY",
            "message": "Coordonator: așteptare · 0 misiuni noi",
        }))
        ap = AutopilotController(self.store, background=False)
        ap.set_enabled(True)
        ap.step_once()
        self.assertIsNone(ap.pending_report)
        self.assertIn("Coordonator: așteptare", ap.status_text)
        # An unrelated acknowledgement must not erase the wait instruction.
        import hashlib
        origin='https://chatgpt.com/c/fixture-coordinator'
        raw='Am primit raportul.'
        self.store.add_missions([],decision=dict(outcome='REPLY_RECEIVED',structured=False),
            decision_origin=origin,decision_digest=hashlib.sha256(raw.encode()).hexdigest(),reply_text=raw)
        ap.step_once()
        self.assertIsNone(ap.pending_report)
        # An actual authorized continuation releases standby, not a timer.
        raw='{"missions":[],"status":"CONTINUE"}'
        self.store.add_missions([],decision=parse(json.loads(raw))['decision'],
            decision_origin=origin,decision_digest=hashlib.sha256(raw.encode()).hexdigest(),reply_text=raw)
        ap.step_once()
        self.assertTrue(ap.pending_report['id'].startswith('SYNC-'))
        ap.stop()
    def test_http_empty_resume_is_receipt_not_dispatch_or_nudge(self):
        ap = AutopilotController(self.store, background=False)
        ap.set_enabled(True)
        from nexus_conversations import Desk
        desk=Desk(Path(self.tmp.name)/'desk')
        self.addCleanup(desk.close)
        coord='https://chatgpt.com/c/44444444-aaaa-bbbb-cccc-444444444444'
        desk.register('COORDONATOR',coord)
        bridge = LocalBridgeServer(self.store, desk=desk, port=0, autopilot=ap)
        bridge.start()
        try:
            def post(obj,origin=coord):
                req = urllib.request.Request(
                    f"http://127.0.0.1:{bridge.port}/api/coordinator/ingest",
                    data=json.dumps({"text":json.dumps(obj),"dedup":True,"conversation_url":origin,
                                     "structured_only":True}).encode(),
                    headers={"Content-Type":"application/json"})
                with urllib.request.urlopen(req,timeout=5) as response:
                    return json.loads(response.read())
            obj = {"missions":[],"status":"RESUME_EXISTING_WORK","roadmap_complete":False,
                   "pending_missions":[{"id":"M-044"}]}
            unknown=post({"missions":[{"id":"M-UNMAPPED","agent":"ARHITECT_II","scope":"REVIEW","prompt":"Review"}]},origin=None)
            self.assertTrue(unknown['diagnostic_only'])
            self.assertIsNone(self.store.get('M-UNMAPPED'))
            self.assertFalse(ap.roadmap_completed)
            legacy=post(obj,origin=None)
            self.assertTrue(legacy['ok'])
            self.assertTrue(legacy['diagnostic_only'])
            self.assertIsNone(self.store.get_setting('coordinator_last_receipt'))
            first = post(obj)
            self.assertFalse(first.get('deduplicated',False))
            self.assertTrue(first["ok"])
            self.assertEqual(first["decision"]["pending_missing"],["M-044"])
            self.assertEqual(first["added"],[])
            self.assertIsNone(ap.pending_report)
            self.assertEqual(self.store.list_missions(),[])
            second = post(obj)
            self.assertTrue(second["deduplicated"])
            self.assertEqual(second["decision"]["outcome"],"RESUME_EXISTING_WORK")
            self.assertIsNone(ap.pending_report)
            self.assertEqual(json.loads(self.store.get_setting("coordinator_last_receipt"))["outcome"],"RESUME_EXISTING_WORK")
            final = post({"missions":[],"status":"ROADMAP_COMPLET","roadmap_complete":True})
            self.assertEqual(final["decision"]["outcome"],"ROADMAP_COMPLET")
            self.assertTrue(ap.roadmap_completed)
        finally:
            bridge.stop()
            ap.stop()

    def test_new_and_existing_counts(self):
        ex = parse({"missions":[{"id":"M-1","agent":"ARHITECT_II","scope":"REVIEW","prompt":"Review"}]})
        self.assertEqual(coordinator_receipt(self.store,ex,{"added":["M-1"],"skipped":[]})["outcome"],"MISSIONS_RECEIVED")
        self.assertEqual(coordinator_receipt(self.store,ex,{"added":[],"skipped":["M-1"]})["outcome"],"ALREADY_REGISTERED")

if __name__ == "__main__":
    unittest.main()
