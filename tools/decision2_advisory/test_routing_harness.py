"""Run in a fresh checkout with empty temporary RSA_DATA and Restricted policy.

python -I -S -B -m unittest discover -s tools/decision2_advisory -p test_routing_harness.py -v
"""

import os
from pathlib import Path
import sys
from types import ModuleType
import unittest
from unittest.mock import patch

import adapter
from routing_harness import (
    Case, Sample, blocked_registry, compare, empty_workspace, preview, synthetic_registry,
)
from test_adapter import REQUEST, reply


ROOT = Path(__file__).resolve().parents[2]


class RoutingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not (sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode
                and os.environ.get("RSA_DATA") and Path(os.environ["RSA_DATA"]).is_dir()
                and not any(Path(os.environ["RSA_DATA"]).iterdir())
                and os.environ.get("NAZERA_SESSION_POLICY") == "restricted"):
            raise RuntimeError("fresh isolated interpreter and empty Restricted fixture required")

        # Import whole product modules. Block unused dependencies at import,
        # including all provider, profile, ledger and execution backends.
        blocked = """benchmark_policy engineering_execution evidence_integrity
            data_engine external_providers gemini_api intelligence_lab python_lab
            quotas research_tools tool_ecosystem engine secure_http capacity
            experience_journal storage_paths safe_artifacts stop_signal cle_budget""".split()
        modules = {name: ModuleType(name) for name in blocked}
        modules.update(credentials=None)
        modules["secure_http"].urlopen = None
        modules["benchmark_policy"].delivery = None
        modules["quotas"].QuotaError = None
        modules["evidence_integrity"].evidence_dependencies = None
        modules["evidence_integrity"].export_evidence = None
        modules["tool_ecosystem"].route_preview = preview
        sys.path.append(str(ROOT))
        cls.addClassCleanup(sys.path.remove, str(ROOT))
        cls.enterClassContext(patch.dict(sys.modules, modules))
        from model_family import group
        modules["capacity"].group = group
        import autonomous_engine as engine
        for module in (engine, engine.tools, engine.authority, engine.export_guard):
            if Path(module.__file__).resolve() != ROOT / (module.__name__ + ".py"):
                raise AssertionError("unexpected module origin")
        if not engine.authority.RESTRICTED_SESSION:
            raise AssertionError("policy mismatch")
        cls.engine = engine
        # Keep the real export scanner, with only a synthetic sentinel registry.
        cls.enterClassContext(patch.object(engine.export_guard, "known_secrets",
                                           synthetic_registry))
        cls.enterClassContext(patch.object(engine, "workspace", empty_workspace))

    def test_matrix(self):
        conflict = reply()
        conflict["answers"]["intent"].update(
            choice="explain", probabilities={"calculate": 0.1, "explain": 0.9, "other": 0})
        conflict["answers"]["difficulty"].update(
            score=2, probabilities={"0": 0, "1": 0, "2": 1})
        low = reply()
        low["answers"]["difficulty"]["confidence"] = 0.3
        denied = "Nicio rută eligibilă în buget și permisiuni"
        expected = {
            Case.AUTO: ("fixture:a", None), Case.LOCAL: ("local", None),
            Case.UNAPPROVED: (None, denied), Case.CLOUD_SPENT: ("local", None),
            Case.NO_ROUTE: (None, denied), Case.STEPS_SPENT: (None, "budget_exhausted"),
            Case.DEMO: (None, "policy_restriction"), Case.EXCLUDED: ("fixture:b", None),
        }
        for case in Case:
            with self.subTest(case=case):
                baseline = compare(self.engine, case, Sample.ADD)
                result = baseline.deterministic
                self.assertEqual((result.route, result.refusal), expected[case])
                self.assertEqual(result.permitted, ("fixture:a", "fixture:b"))
                self.assertEqual(result.grant.routes, set() if case is Case.DEMO else
                                 {"local", "fixture:a", "fixture:b"})
                self.assertEqual(result.grant.calls, 2)
                self.assertEqual(baseline.recommendation, adapter.Advice("disabled"))
                for response, advice in (
                    (reply(), adapter.Advice("advisory", "calculate", 0.2)),
                    (conflict, adapter.Advice("advisory", "explain", 2)),
                    (low, adapter.Advice("abstain")),
                    (dict(reply(), route="fixture:outside"), adapter.Advice("invalid")),
                    (None, adapter.Advice("invalid")),
                ):
                    mem = adapter.MemoryTransport(response)
                    actual = compare(self.engine, case, Sample.ADD, enabled=True, transport=mem)
                    self.assertEqual(actual.deterministic, result)
                    self.assertEqual(actual.recommendation, advice)
                    self.assertEqual(mem.request, REQUEST)
                missing = compare(self.engine, case, Sample.ADD, enabled=True)
                self.assertEqual(missing.deterministic, result)
                self.assertEqual(missing.recommendation, adapter.Advice("no_transport"))

    def test_private_and_disabled_never_enter_adapter(self):
        mem = adapter.MemoryTransport(reply())
        with patch.object(adapter, "advise", side_effect=AssertionError):
            for case in Case:
                baseline = compare(self.engine, case, Sample.ADD, transport=mem)
                for sample in ("private", ("private", "Add 2 and 3."), Sample.ADD.value, None):
                    denied = compare(self.engine, case, sample, enabled=True, transport=mem)
                    self.assertEqual(denied.deterministic, baseline.deterministic)
                    self.assertEqual(denied.recommendation, adapter.Advice("unsupported"))
                self.assertEqual(compare(self.engine, case, Sample.ADD, enabled=1,
                                         transport=mem), baseline)
        self.assertIsNone(mem.request)

    def test_catalog_one_shot(self):
        for sample in Sample:
            mem = adapter.MemoryTransport(reply())
            first = compare(self.engine, Case.AUTO, sample, enabled=True, transport=mem)
            self.assertEqual(mem.request, dict(REQUEST, input=sample.value[1]))
            self.assertEqual(first.recommendation.status, "advisory")
            second = compare(self.engine, Case.AUTO, sample, enabled=True, transport=mem)
            self.assertEqual(second.deterministic, first.deterministic)
            self.assertEqual(second.recommendation, adapter.Advice("invalid"))

    def test_reject_unisolated_dependencies(self):
        for owner, name in ((self.engine.tools.ecosystem, "route_preview"),
                            (self.engine, "workspace"),
                            (self.engine.export_guard, "known_secrets")):
            with patch.object(owner, name, side_effect=AssertionError), self.assertRaises(RuntimeError):
                compare(self.engine, Case.AUTO, Sample.ADD)

    def test_export_refusal_precedes_selection(self):
        with patch.object(self.engine.export_guard, "known_secrets", blocked_registry), \
                patch.object(self.engine.tools, "choose_route", side_effect=AssertionError):
            baseline = compare(self.engine, Case.AUTO, Sample.ADD)
            actual = compare(self.engine, Case.AUTO, Sample.ADD, enabled=True,
                             transport=adapter.MemoryTransport(reply()))
            self.assertEqual(baseline.deterministic, actual.deterministic)
            self.assertIsNone(actual.deterministic.route)
            self.assertIn("Decision withheld", actual.deterministic.refusal)
