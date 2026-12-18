"""M199 — withdrawn UNCERTAIN archival, no evidence deletion or replay.

Disposable SQLite/artifact roots. No browser, AI inference, CI or production.
"""
import hashlib
import json
from pathlib import Path
import tempfile
import time
import unittest

from aml.operation_actions import mission_retired, withdrawn_uncertain_authorized
from nexus_continuity_supervisor import queue_operational_continuity
from nexus_orchestrator import AutopilotController, OrchestratorStore, browser_delivery_prompt
from nexus_ollama import try_parse_json_missions

ORIGIN = "https://chatgpt.com/c/fixture-coordinator"
WORKER_ORIGIN = "https://chatgpt.com/c/fixture-worker"


class WithdrawnUncertainArchiveTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name) / "orch"
        self.store = OrchestratorStore(self.root)
        self.addCleanup(self.store.close)

    def add(self, mid, agent="ARHITECT_II", *, auto_approve=True):
        self.store.add_missions(
            [dict(id=mid, agent=agent, scope="REVIEW", prompt="Inspect benign fixture " + mid)],
            auto_approve=auto_approve,
        )

    def uncertain(self, mid, *, browser=True):
        self.add(mid)
        aid = self.store.mark_dispatched(mid)
        self.assertTrue(aid)
        if browser:
            self.store.claim_send_intent(aid, WORKER_ORIGIN)
        self.store.add_chat_msg(mid, "obs", "Observed unrelated fixture, not success")
        self.store.record_result(
            mid, "Partially observed result", state="UNCERTAIN",
            error="Missing validated final evidence", result_msg_id="turn-1",
        )
        return aid

    def withdraw(self, mid, status="WITHDRAWN"):
        text = json.dumps(dict(
            missions=[],
            mission_dispositions=[dict(id=mid, status=status, reason="Authority permanently revoked")],
        ))
        parsed = try_parse_json_missions(text)
        self.assertIsNotNone(parsed)
        self.assertNotEqual(parsed["decision"]["outcome"], "UNCERTAIN")
        return self.store.add_missions(
            parsed["missions"], source="bridge:json_direct", auto_approve=True,
            decision=parsed["decision"], reply_text=text,
            decision_origin=ORIGIN, decision_digest=hashlib.sha256(text.encode()).hexdigest(),
        )

    def test_authentic_withdrawal_archive_preserves_uncertainty_attempt_report_and_artifact(self):
        mid = "M-199-HISTORY"
        attempt = self.uncertain(mid)
        art = self.store.artifacts.save_artifact(
            mid, "partial.txt", "Observed fixture bytes",
            artifact_type="report", source_agent="ARHITECT_II", recipient="COORDONATOR",
        )
        report_key = "deferred_report:REP-M199-HISTORY"
        report = json.dumps(dict(id="REP-M199-HISTORY", mission_ids=[mid],
                                 text="Unconfirmed report retained"))
        self.store.set_setting(report_key, report)
        self.withdraw(mid)
        before = self.store.get(mid)
        original_messages = self.store.get_chat(mid)
        original_events = self.store.list_events(limit=300)
        self.assertTrue(withdrawn_uncertain_authorized(self.store, before))
        self.assertTrue(self.store.delete_mission(mid))
        after = self.store.get(mid)
        self.assertTrue(after["archived"])
        self.assertEqual(after["state"], "UNCERTAIN")
        for field in ("attempt_id", "attempts", "response", "error", "result_hash",
                      "result_msg_id", "updated", "prompt", "source", "artifacts_json"):
            self.assertEqual(after[field], before[field], field)
        self.assertEqual(attempt, after["attempt_id"])
        self.assertEqual(self.store.get_chat(mid), original_messages)
        self.assertEqual(self.store.get_setting(report_key), report)
        self.assertTrue(self.store.artifacts.verify_artifact(art["artifact_id"])[0])
        self.assertEqual(self.store.artifacts.get(art["artifact_id"])["sha256"], art["sha256"])
        self.assertTrue(mission_retired(self.store, mid))
        self.assertEqual(self.store.list_missions("UNCERTAIN"), [])
        self.assertEqual(self.store.list_missions("UNCERTAIN", include_archived=True)[0]["id"], mid)
        archive_events = [e for e in self.store.list_events(limit=300)
                          if e["mission"] == mid and e["event"] == "UNCERTAIN_WITHDRAWN_ARCHIVED"]
        self.assertEqual(len(archive_events), 1)
        self.assertEqual(len(self.store.list_events(limit=300)), len(original_events) + 1)
        self.assertFalse(self.store.archive_withdrawn_uncertain(mid))
        with self.assertRaises(ValueError):
            self.store.set_mission_meta(mid, archived=False)
        with self.assertRaises(ValueError):
            self.store.approve(mid)
        self.assertIsNone(self.store.mark_dispatched(mid, allow_manual=True))

    def test_uncertain_without_authority_cannot_hide_or_delete(self):
        mid = "M-199-UNWITHDRAWN"
        self.uncertain(mid)
        for action in (lambda: self.store.delete_mission(mid),
                       lambda: self.store.archive_withdrawn_uncertain(mid),
                       lambda: self.store.set_mission_meta(mid, archived=True)):
            with self.assertRaises(ValueError):
                action()
        self.assertFalse(self.store.get(mid)["archived"])
        self.assertEqual(len(self.store.list_missions("UNCERTAIN")), 1)
        # A self-written or malformed disposition is not equivalent to a
        # provenance-bound Coordinator withdrawal.
        self.store.set_setting("coordinator_disposition:" + mid, json.dumps(
            dict(id=mid, status="WITHDRAWN", reason="fake")))
        self.assertFalse(withdrawn_uncertain_authorized(self.store, self.store.get(mid)))
        with self.assertRaises(ValueError):
            self.store.delete_mission(mid)

    def test_real_closed_disposition_qualifies_without_result_fabrication(self):
        mid = "M-199-CLOSED"
        self.uncertain(mid)
        self.withdraw(mid, "CLOSED")
        self.assertTrue(self.store.archive_withdrawn_uncertain(mid))
        self.assertEqual(self.store.get(mid)["state"], "UNCERTAIN")
        self.assertEqual(self.store.get(mid)["response"], "Partially observed result")
        self.assertFalse(self.store.get_setting("report_reply:REP-M199-CLOSED"))

    def test_late_browser_response_recovery_and_result_mutation_fenced(self):
        mid = "M-199-LATE"
        aid = self.uncertain(mid)
        self.withdraw(mid)
        row = self.store.get(mid)
        prompt = browser_delivery_prompt(row, self.store)
        self.store.archive_withdrawn_uncertain(mid)
        self.assertFalse(self.store.can_reconcile_browser(self.store.get(mid)))
        self.assertEqual(self.store.recovery_candidates(WORKER_ORIGIN), [])
        with self.assertRaises(ValueError):
            self.store.reconcile_browser_result(
                mid, aid, prompt, "Late observed text", msg_id="turn-1", prev_msg_id="turn-0",
                conversation_url=WORKER_ORIGIN, expected_url=WORKER_ORIGIN, artifact_pending=True)
        with self.assertRaises(ValueError):
            self.store.accept_browser_result(mid, "Late text", reconciliation_attempt=aid)
        with self.assertRaises(ValueError):
            self.store.record_result(mid, "Late text", state="RESULT_READY")
        self.assertEqual(self.store.get(mid)["state"], "UNCERTAIN")
        self.assertFalse(self.store.get(mid)["result_attempt_id"])

    def test_priority_and_continuity_do_not_republish_withdrawn_uncertain(self):
        mid = "M-199-PRIORITY"
        self.uncertain(mid)
        self.withdraw(mid)
        ap = AutopilotController(self.store, background=False)
        ap.enabled = True
        self.assertFalse(ap.queue_priority_review())
        self.store.archive_withdrawn_uncertain(mid)
        self.assertFalse(ap.queue_priority_review())
        self.assertEqual(self.store.list_missions("UNCERTAIN"), [])
        self.assertIsNone(ap.pending_report)
        # No withdrawn work appears in a new continuity question.
        self.store.set_setting("coordinator_last_receipt",
                               json.dumps(dict(outcome="STANDBY", status="STANDBY")))
        self.assertFalse(queue_operational_continuity(ap, time.time()))

    def test_deferred_report_kept_not_reopened_after_withdrawal(self):
        mid = "M-199-DEFERRED"
        self.uncertain(mid)
        ap = AutopilotController(self.store, background=False)
        ap.enabled = True
        version = self.store.get(mid)["updated"]
        rid = "REP-M199-DEFERRED"
        self.assertTrue(ap._queue_report(rid, "Unconfirmed result", [mid],
                                          result_versions={mid: version}))
        self.withdraw(mid)
        ap.supervise_pending_report(time.time())
        self.assertIsNone(ap.pending_report)
        original = self.store.get_setting("deferred_report:" + rid)
        self.assertTrue(original)
        self.assertIn("Unconfirmed result", json.loads(original)["text"])
        self.assertFalse(self.store.get_setting("report_reply:" + rid))
        self.assertFalse(self.store.held_report_current(json.loads(original), followup=True))
        self.store.archive_withdrawn_uncertain(mid)
        self.assertFalse(ap.queue_priority_review())
        self.assertFalse(ap.pending_report)
        self.assertEqual(self.store.get_setting("deferred_report:" + rid), original)

    def test_restart_archival_is_durable_and_new_independent_worker_is_eligible(self):
        retired = "M-199-RETIRED"
        active = "M-199-NEW"
        attempt = self.uncertain(retired)
        self.withdraw(retired)
        self.store.archive_withdrawn_uncertain(retired)
        self.add(active)
        self.store.close()
        self.store = OrchestratorStore(self.root)
        self.addCleanup(self.store.close)
        self.assertTrue(self.store.get(retired)["archived"])
        self.assertEqual(self.store.get(retired)["attempt_id"], attempt)
        self.assertTrue(mission_retired(self.store, retired))
        self.assertEqual(self.store.next_for_agent("ARHITECT_II", claim=False)["id"], active)
        eligible = self.store.next_for_agent("ARHITECT_II", claim=True)
        self.assertIsNotNone(eligible)
        self.assertEqual(eligible["id"], active)
        self.assertEqual(self.store.get(active)["attempts"], 1)
        self.assertEqual(self.store.get(retired)["attempts"], 1)
        self.assertIsNone(self.store.next_for_agent("ARHITECT_II", claim=True))
        self.assertEqual(self.store.get(retired)["state"], "UNCERTAIN")
        with self.assertRaises(ValueError):
            self.store.add_missions([
                dict(id=retired, agent="ARHITECT_II", scope="REVIEW", prompt="replay")],
                auto_approve=True)
        self.assertEqual(self.store.get(retired)["attempt_id"], attempt)


if __name__ == "__main__":
    unittest.main()
