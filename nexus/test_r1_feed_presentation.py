import unittest
from nexus_ui.feed_layout import display_order, reconcile_keys, row_signature

class TestFeedPresentation(unittest.TestCase):
    def check(self, before, after):
        state = list(before)
        edits = reconcile_keys(state, after)
        for op, i, key in edits:
            if op == "remove":
                self.assertEqual(state.pop(i), key)
            else:
                state.insert(i, key)
        self.assertEqual(state, after)
        return edits

    def test_append_keeps_old_cards(self):
        self.assertEqual(self.check(["a", "b"], ["a", "b", "c"]), [("insert", 2, "c")])
    def test_unchanged(self):
        self.assertEqual(self.check(["a", "b"], ["a", "b"]), [])
    def test_expired_history(self):
        self.assertEqual(self.check(["a", "b", "c"], ["b", "c", "d"]), [("remove", 0, "a"), ("insert", 2, "d")])
    def test_reorder(self):
        self.check(["a", "b", "c", "d"], ["c", "a", "e", "b"])
    def test_empty(self):
        self.check([None], ["a"])
        self.check(["a"], [])
    def test_duplicate_rejected(self):
        with self.assertRaises(ValueError):
            reconcile_keys([], ["a", "a"])
    def test_latest_conversation_after_status_cards(self):
        rows = [{"key":"a", "ts":1}, {"key":"b", "ts":4, "pinned":True}, {"key":"c", "ts":3}]
        self.assertEqual([r["key"] for r in display_order(rows)], ["b", "a", "c"])
    def test_volatile_pinned_timestamp_ignored(self):
        a = {"key":"a", "pinned":True,"stamp":"11:00"}
        self.assertEqual(row_signature(a, []), row_signature(dict(a, stamp="11:01"), []))
    def test_deferred_result_never_claims_delivery(self):
        from nexus_observability import build_brain_feed, DiagnosticFilters
        rows = build_brain_feed({"active_missions":[{"id":"M-1", "agent":"WORKER", "state":"RESULT_READY", "report_held":True}]}, [], [], DiagnosticFilters())
        row = next(r for r in rows if r["key"] == "mission:M-1")
        self.assertIn("RAPORT AMÂNAT", row["badge"])
        self.assertIn("livrarea nu este confirmată", row["message"])
        self.assertTrue(row["issue"])
    def test_action_and_text_changes_detected(self):
        a = {"key":"a","message":"old"}
        self.assertNotEqual(row_signature(a, []), row_signature(dict(a,message="new"), []))
        self.assertNotEqual(row_signature(a, []), row_signature(a, [("inspect","Details")]))

if __name__ == "__main__": unittest.main()
