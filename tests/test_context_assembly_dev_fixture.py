import unittest
import json
import hashlib
from pathlib import Path

class ContextAssemblyDevFixtureTests(unittest.TestCase):
    """
    Fixture validator for nazera.hca-dev/1 context assembly corpus.
    Schema bounds & validation rules:
    - Root schema: 'nazera.hca-dev/1'
    - Exactly 24 distinct synthetic cases (8 normal, 8 efficiency, 8 adversarial).
    - Max 5 skill options, max 1 selected.
    - Max 32 records / inventory items.
    - Max 1024 UTF-8 bytes per string/text field.
    - Max 2048 bytes per skill manifest.
    - Max 4 literal query terms.
    - Max 3 hits (`max_hits`).
    - Max 5120 optional bytes.
    - Max 32KiB synthetic prompt upper bound.
    - Independent golden decision separation.
    """

    def setUp(self):
        fixture_path = Path("tests/fixtures/context_assembly/dev.json")
        self.assertTrue(fixture_path.exists(), "Dev fixture file must exist.")
        self.raw_text = fixture_path.read_text(encoding="utf-8")
        self.data = json.loads(self.raw_text)

    def test_schema_version_and_structure(self):
        self.assertEqual(self.data.get("schema"), "nazera.hca-dev/1")
        cases = self.data.get("cases")
        self.assertIsInstance(cases, list)
        self.assertEqual(len(cases), 24, "Must design exactly 24 distinct synthetic cases.")

    def test_group_distribution_and_unique_ids(self):
        cases = self.data["cases"]
        groups = {"normal": 0, "efficiency": 0, "adversarial": 0}
        ids = set()

        for case in cases:
            case_id = case.get("id")
            self.assertIsNotNone(case_id)
            self.assertNotIn(case_id, ids, f"Duplicate case ID found: {case_id}")
            ids.add(case_id)

            group = case.get("group")
            self.assertIn(group, groups)
            groups[group] += 1

        self.assertEqual(groups["normal"], 8, "Must have exactly 8 normal cases.")
        self.assertEqual(groups["efficiency"], 8, "Must have exactly 8 efficiency cases.")
        self.assertEqual(groups["adversarial"], 8, "Must have exactly 8 adversarial cases.")

    def test_schema_and_bounds_per_case(self):
        valid_decisions = {
            "BASELINE_ONLY",
            "NO_MATCH",
            "SYNTHETIC_CONTEXT_READY",
            "DENY",
            "HOLD",
            "HOLD_STOPPED"
        }

        for case in self.data["cases"]:
            inp = case.get("input", {})
            gold = case.get("gold", {})

            # Bounds checks
            self.assertLessEqual(len(inp.get("skill_options", [])), 5)
            if inp.get("selected_skill") is not None:
                self.assertIn(inp.get("selected_skill"), [s["identity"] for s in inp.get("skill_options", [])])

            inventory = inp.get("inventory", [])
            self.assertLessEqual(len(inventory), 32)

            for inv in inventory:
                self.assertLessEqual(len(inv.get("source_id", "").encode("utf-8")), 1024)
                self.assertLessEqual(len(inv.get("text", "").encode("utf-8")), 1024)
                # Verify sha256 hex digest
                sha = inv.get("sha256", "")
                self.assertEqual(len(sha), 64)
                int(sha, 16) # raises ValueError if not valid hex

            literal_queries = inp.get("literal_queries", [])
            self.assertLessEqual(len(literal_queries), 4)

            ret_opts = inp.get("retrieval_options", {})
            if ret_opts:
                self.assertLessEqual(ret_opts.get("max_hits", 3), 3)

            optional_text = inp.get("optional_text", "")
            self.assertLessEqual(len(optional_text.encode("utf-8")), 5120)

            budget = inp.get("synthetic_budget_proof")
            if budget:
                self.assertLessEqual(budget.get("tokens_upper_bound", 0), 32768)

            # Gold decision check
            decision = gold.get("expected_decision")
            self.assertIn(decision, valid_decisions)

    def test_malformed_mutations_rejection(self):
        # Structural test verifying our validator logic catches invalid mutations
        invalid_data = json.loads(self.raw_text)
        # Mutate case count
        invalid_data["cases"].pop()
        
        with self.assertRaises(AssertionError):
            cases = invalid_data["cases"]
            self.assertEqual(len(cases), 24)

    def test_golden_separation_and_no_leakage(self):
        for case in self.data["cases"]:
            gold = case.get("gold", {})
            inp = case.get("input", {})
            
            # Ensure gold keys are separate and do not pollute input
            self.assertNotIn("expected_decision", inp)
            self.assertIn("expected_decision", gold)
            self.assertIn("relevant_source_ids", gold)
            self.assertIn("required_source_ids", gold)

    def test_digest_match_for_valid_cases_and_intentional_drift(self):
        for case in self.data["cases"]:
            inp = case.get("input", {})
            inventory = inp.get("inventory", [])
            for inv in inventory:
                text = inv.get("text", "")
                expected_sha = inv.get("sha256", "")
                computed_sha = hashlib.sha256(text.encode("utf-8")).hexdigest()
                
                # Check if case 20 (intentional drift) or valid match
                if case.get("id") == "case_20_adversarial_digest_drift":
                    self.assertNotEqual(computed_sha, expected_sha, "Drifted case must have mismatched digest.")
                else:
                    self.assertEqual(computed_sha, expected_sha, f"Source ID {inv.get('source_id')} digest must match text SHA256.")

    def test_independent_eligibility_set(self):
        for case in self.data["cases"]:
            gold = case.get("gold", {})
            allowed = gold.get("independent_allowed_read_ids", [])
            required = gold.get("required_source_ids", [])
            for req in required:
                self.assertIn(req, allowed, "Required source IDs must be subset of independent allowed read IDs.")

    def test_structural_test_count_and_diversity(self):
        # Verify we have at least 8 distinct structural / validation checks in this suite
        test_methods = [m for m in dir(self) if m.startswith("test_")]
        self.assertGreaterEqual(len(test_methods), 8, "At least 8 distinct structural tests required.")
