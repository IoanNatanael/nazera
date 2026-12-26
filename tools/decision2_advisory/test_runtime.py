"""Exercise the product validator directly under NZ394's isolated dependencies."""

from copy import deepcopy
import os
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

import routing_harness as harness
import test_routing_harness as isolation
from test_adapter import REQUEST, reply


class RuntimeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        base = isolation.RoutingTests
        cls.addClassCleanup(base.doClassCleanups)
        base.setUpClass()
        cls.engine = base.engine
        from tools.decision2_advisory import adapter
        if Path(adapter.__file__).resolve() != Path(harness.adapter.__file__).resolve():
            raise AssertionError("unexpected adapter")
        cls.adapter = adapter

    def setUp(self):
        self.state = harness._state(harness.Case.AUTO)
        self.raw = dict(kind="delegate", reason="synthetic reason", evidence=[],
                        args=dict(task="fixture-only", role="general", route="auto"))
        for owner, name in ((self.engine, "reserve"), (self.engine, "begin_action"),
                            (self.engine, "admit_action"), (self.engine, "event"),
                            (self.engine.tools, "invoke"), (self.engine.tools, "_invoke_impl"),
                            (self.engine.sqlite3, "connect")):
            guard = self.enterContext(patch.object(owner, name, side_effect=AssertionError))
            self.addCleanup(guard.assert_not_called)

    def fixture(self):
        return self.engine._AdvisoryFixture(harness.Sample.ADD.name,
                                            self.adapter.MemoryTransport(reply()))

    def check_pair(self, fixture):
        grant = self.engine.authority.autonomous_grant
        before = deepcopy((self.state, self.raw, grant(self.state)))
        baseline = self.engine.validate(self.state, self.raw)
        observed = self.engine.validate(self.state, self.raw, _fixture=fixture)
        self.assertEqual(observed, baseline)
        self.assertEqual((self.state, self.raw, grant(self.state)), before)
        self.assertEqual(set(observed), {"kind", "args", "evidence", "reason",
                                         "route", "fingerprint"})
        return observed

    def test_exact_projection_and_one_shot(self):
        for case, route in ((harness.Case.AUTO, "auto"), (harness.Case.LOCAL, "local"),
                            (harness.Case.CLOUD_SPENT, "auto")):
            self.state = harness._state(case)
            self.raw["args"]["route"] = route
            reference = harness.compare(self.engine, case, harness.Sample.ADD).deterministic
            fixture = self.fixture()
            with patch.object(self.adapter, "advise", wraps=self.adapter.advise) as spy:
                result = self.check_pair(fixture)
                self.check_pair(fixture)
                spy.assert_called_once_with(*harness.Sample.ADD.value, enabled=True,
                                            transport=fixture.transport)
            self.assertEqual(result["route"], reference.route)
            self.assertEqual(fixture.transport.request, REQUEST)
            self.assertEqual(fixture.recommendation, self.adapter.Advice("advisory", "calculate", 0.2))

    def test_disabled_and_unsupported(self):
        with patch.object(self.adapter, "advise") as spy, patch.dict(
                os.environ, {"DECISION2_ENABLED": "1"}):
            self.check_pair(True)
            self.check_pair({"sample_id": "ADD"})
            for sample in (None, "private", harness.Sample.ADD.value, "Add 2 and 3."):
                fixture = self.fixture()
                fixture.sample_id = sample
                self.check_pair(fixture)
                self.assertIsNone(fixture.transport.request)
            for transport in (None, object(), lambda: None):
                self.check_pair(self.engine._AdvisoryFixture("ADD", transport))
            with self.assertRaises(ValueError):
                self.engine.validate(self.state, dict(self.raw, _fixture="ADD"))
            spy.assert_not_called()

    def test_unavailable_invalid_abstaining_and_conflicting(self):
        with patch.dict(sys.modules, {"tools.decision2_advisory": None}):
            fixture = self.fixture()
            self.check_pair(fixture)
            self.assertIsNone(fixture.transport.request)
        with patch.object(self.adapter, "advise", side_effect=RuntimeError) as spy:
            fixture = self.fixture()
            self.check_pair(fixture)
            spy.assert_called_once()
            self.assertIsNone(fixture.recommendation)
        for status in ("invalid", "abstain", "advisory"):
            fixture = self.fixture()
            response = fixture.transport.response
            if status == "invalid":
                response["route"] = "fixture:outside"
            elif status == "abstain":
                response["answers"]["difficulty"]["confidence"] = 0.1
            else:
                response["answers"]["intent"].update(
                    choice="explain", probabilities={"calculate": 0.1, "explain": 0.9, "other": 0})
            self.assertEqual(self.check_pair(fixture)["route"], "fixture:a")
            self.assertEqual(fixture.recommendation.status, status)

    def test_refusals_and_stop(self):
        fixture = self.fixture()
        with patch.object(self.adapter, "advise") as spy:
            with patch.object(self.engine.export_guard, "known_secrets", harness.blocked_registry):
                with self.assertRaisesRegex(ValueError, "Decision withheld"):
                    self.engine.validate(self.state, self.raw, _fixture=fixture)
            fingerprint = self.engine.validate(self.state, self.raw)["fingerprint"]
            self.state["attempts"][fingerprint] = ["success"]
            for case in (None, harness.Case.DEMO, harness.Case.NO_ROUTE, harness.Case.UNAPPROVED):
                if case:
                    self.state = harness._state(case)
                if case is harness.Case.UNAPPROVED:
                    self.raw["args"]["route"] = "fixture:outside"
                before = deepcopy(self.state)
                errors = []
                for option in ({}, {"_fixture": fixture}):
                    with self.assertRaises((ValueError, self.engine.errors.ExecutionError)) as caught:
                        self.engine.validate(self.state, self.raw, **option)
                    errors.append((type(caught.exception), str(caught.exception)))
                self.assertEqual(errors[0], errors[1])
                self.assertEqual(before, self.state)
            self.raw.update(kind="stop", args={"message": "fixture stop"})
            self.state["pause_requested"] = True
            self.check_pair(fixture)
            self.assertEqual(self.engine.can_run(self.state)[0], "paused")
            spy.assert_not_called()
        self.assertIsNone(fixture.transport.request)
