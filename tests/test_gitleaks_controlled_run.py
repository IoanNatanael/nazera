"""Independent fixed Git pins, synthetic host records and real NZ396/NZ380."""
from dataclasses import replace
import unittest
from unittest.mock import patch

import gitleaks_controlled_run as run
import product_security_gate as gate
from test_gitleaks_evidence_adapter import Fixture, Untouched
from test_product_security_gate import make_manifest

RAW = b'[{"RuleID":"generic-api-key","Secret":"REDACTED"}]'


def fixture():
    m = make_manifest()
    spec = replace(m.checks[0], expected_units=1, expected_bytes=37, rule_ids=("R0001",),
                   coverage_sha256="b7ba015e6c2ca16a7d9a9a6db674a15d12a17d28d751e822e9384dedfce772b1")
    f = Fixture(1, replace(m, repository_id="4040"*8, checks=(spec, *m.checks[1:]),
        base_sha="b217c1bacfd231d9be94f8000538b1dc735bc53b",
        candidate_sha="961db46002d2aa04e6de1a5a225adfcc8f9a27f4",
        inventory_sha256="8608d5144e90220c1e7146dd318f54a621bbfe57ce6c20d8f0c8d50cb9d1190c"))
    f.rules = replace(f.rules, aliases=f.rules.aliases[:1])
    return f


class ControlledFixture(unittest.TestCase):
    def setUp(self):
        self.f = f = fixture()
        self.args = dict(manifest=f.host.m, approval=f.host.approval, admission=f.host.state,
                         execution=f.execution, history=f.history, cleanup=f.cleanup,
                         rules=f.rules, identifiers=f.identifiers, raw=RAW)
        self.enterContext(patch.object(run, "_consumed", set()))
        self.spawn = self.enterContext(patch("subprocess.Popen", side_effect=AssertionError))

    def tearDown(self):
        self.spawn.assert_not_called()

    def test_disposable_and_aggregate(self):
        p = run.rehearse(**self.args)
        self.assertEqual(p, self.f.projection())
        self.assertEqual(p.observation.finding_count, 1)
        self.assertNotIn("REDACTED", repr(p))
        report = self.f.report(p)
        self.assertEqual(report.status, "HOLD")
        self.assertFalse(report.operational_authority)
        with self.assertRaisesRegex(gate.GateError, "REPLAY"):
            run.rehearse(**dict(self.args, raw=Untouched()))

    def test_no_effect_before_admission(self):
        f = self.f
        with patch.object(run, "_check_fixture") as create:
            for changes in (dict(approval=None), dict(approval=replace(f.host.approval,
                            manifest_sha256="a"*64)), *(
                    dict(admission=replace(f.host.state, **{name: value}))
                    for name, value in (("stop", True), ("stop", None),
                        ("now", f.host.m.expiry), ("isolation_verified", False),
                        ("enforcement_verified", None), ("free_verified", False),
                        ("candidate_sha", "a"*40), ("inventory_sha256", "d"*64)))):
                with self.assertRaises(gate.GateError):
                    run.rehearse(**dict(self.args, raw=Untouched(), **changes))
            create.assert_not_called()
        self.assertFalse(run._consumed)

    def test_self_consistent_other_scope(self):
        f = Fixture(1)
        with self.assertRaisesRegex(gate.GateError, "EVIDENCE_BINDING"):
            run.rehearse(**dict(self.args, manifest=f.host.m, admission=f.host.state,
                                approval=f.host.approval, raw=Untouched()))

    def test_missing_proofs(self):
        f = self.f
        with patch.object(run, "_check_fixture") as create:
            for change in (dict(execution=None, raw=Untouched()),
                    dict(execution=f.incomplete("TIMEOUT"), raw=Untouched()),
                    dict(execution=f.incomplete("STOPPED"), raw=Untouched()),
                    dict(cleanup=None, raw=Untouched()), dict(identifiers=None),
                    dict(rules=replace(f.rules, overrides=1)),
                    dict(execution=replace(f.execution, exit_code=0)),
                    *(dict(raw=Untouched(), history=replace(f.history, **{key: value})) for key, value in (
                        ("all_approved_refs", False), ("shallow", True), ("partial", True),
                        ("missing_units", 1), ("skipped_units", 1), ("egress_denied", None),
                        ("lazy_fetch_disabled", False), ("hooks_disabled", False),
                        ("git_config_locked", False)))):
                with patch.object(run, "_consumed", set()):
                    p = run.rehearse(**dict(self.args, **change))
                    self.assertIsNone(p.observation.finding_count)
                    self.assertEqual(f.report(p).status, "HOLD")
                    with self.assertRaisesRegex(gate.GateError, "REPLAY"):
                        run.rehearse(**self.args)
            create.assert_not_called()

    def test_extra_ref_and_missing_object(self):
        real = run.Path.rglob
        for extra in (True, False):
            def altered(root, pattern):
                entries = list(real(root, pattern))
                if extra:
                    return entries + [root / "refs/heads/extra"]
                return [p for p in entries if p.parent.name != "96"]
            with patch.object(run, "_consumed", set()), patch.object(run.Path, "rglob", altered):
                with self.assertRaisesRegex(gate.GateError, "COVERAGE"):
                    run.rehearse(**self.args)

    def test_parser_closed_and_bounded(self):
        for raw in (b"[]", b"\xff", b"["*2000, b"PRIVATE", RAW*2, RAW + b" "*4096,
                    RAW.replace(b"generic-api-key", b"unknown"),
                    RAW.replace(b"REDACTED", b"PRIVATE"),
                    RAW.replace(b"{", b'{"File":"PRIVATE",'),
                    RAW.replace(b"{", b'{"RuleID":"generic-api-key",')):
            with patch.object(run, "_consumed", set()), patch.object(run, "_check_fixture") as create:
                with self.assertRaises(gate.GateError) as error:
                    run.rehearse(**dict(self.args, raw=raw))
                self.assertNotIn("PRIVATE", str(error.exception))
                create.assert_not_called()

    def test_local_stop_and_cleanup_failure(self):
        with patch.object(run.stop_signal, "requested", return_value=True):
            with self.assertRaisesRegex(gate.GateError, "STOP"):
                run.rehearse(**self.args)
        with patch.object(run, "_consumed", set()), patch.object(run, "_check_fixture",
                side_effect=OSError("PRIVATE")):
            with self.assertRaisesRegex(gate.GateError, "CLEANUP_UNKNOWN"):
                run.rehearse(**self.args)
        with self.assertRaisesRegex(gate.GateError, "REPLAY"):
            run.rehearse(**self.args)
