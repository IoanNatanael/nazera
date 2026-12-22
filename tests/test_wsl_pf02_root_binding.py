import stat
import unittest
from dataclasses import replace
from types import SimpleNamespace
from unittest.mock import Mock, patch

from tools import wsl_pf02_root_binding as b
from tools import wsl_pf02_diagnostic as d


# All values and FD operations below are synthetic. No OS root is inspected.
CONTEXT = b.Context("fixture-session", "Ubuntu", (23, 45), 67)
IDENTITY = (11, 22, stat.S_IFDIR | 0o755, 0, 0, 2, 4096, 100, 200)
BINDING = b.Binding(CONTEXT, IDENTITY)
EVIDENCE = b"synthetic external grant"
FIELDS = ("st_dev", "st_ino", "st_mode", "st_uid", "st_gid", "st_nlink",
          "st_size", "st_mtime_ns", "st_ctime_ns")


def metadata(identity):
    return SimpleNamespace(**dict(zip(FIELDS, identity)))


class FixtureAuthority:
    """Simulated provenance and one-shot grant; never an OS authority."""

    def __init__(self):
        self.consumed = False
        self.active = True

    def consume(self, evidence, fd):
        if self.consumed or not self.active or evidence != EVIDENCE or fd != 10:
            return None
        self.consumed = True
        return BINDING

    def recheck(self, evidence, fd):
        if self.consumed and self.active and evidence == EVIDENCE and fd == 10:
            return BINDING
        return None


class RootBindingTests(unittest.TestCase):
    def setUp(self):
        self.authority = FixtureAuthority()
        self.verifier = Mock(spec=b.ExternalVerifier, wraps=self.authority)
        self.contexts = {10: CONTEXT, 20: CONTEXT}
        self.identities = {10: IDENTITY, 20: IDENTITY}
        self.observer = Mock(spec=b.ContextObserver)
        self.observer.observe.side_effect = self.contexts.__getitem__
        self.dup = self.start_patch("os.dup", return_value=20)
        self.close = self.start_patch("os.close")
        self.inheritable = self.start_patch("os.get_inheritable", return_value=False)
        self.fstat = self.start_patch("os.fstat", side_effect=lambda fd: metadata(self.identities[fd]))
        self.open = self.start_patch("os.open", side_effect=AssertionError("path open forbidden"))
        self.diagnostic = d.DiagnosticReport(d.MODE, "OBSERVED_ONLY", (), d._compatibility((), ()))
        self.inspect = self.start_patch("inspect_profile", return_value=self.diagnostic)

    def start_patch(self, name, **kwargs):
        patcher = patch("tools.wsl_pf02_root_binding." + name, **kwargs)
        self.addCleanup(patcher.stop)
        return patcher.start()

    def invoke(self, evidence=EVIDENCE, **kwargs):
        options = dict(verifier=self.verifier, observer=self.observer)
        options.update(kwargs)
        report = b.inspect_bound_profile(10, evidence, **options)
        self.assertEqual(report.status, "HOLD_EXTERNAL_BOUNDARY")
        self.assertEqual(report.native_admission, "NO_NATIVE_ADMISSION")
        self.open.assert_not_called()
        return report

    def denied(self, evidence=EVIDENCE, **kwargs):
        report = self.invoke(evidence, **kwargs)
        self.assertIsNone(report.diagnostic)
        return report

    def test_missing_dependency_or_proof(self):
        for evidence in (None, b"", True, False, "fixture"):
            with self.subTest(evidence=evidence):
                self.denied(evidence)
        self.denied(verifier=None)
        self.denied(observer=None)
        self.verifier.consume.assert_not_called()
        self.dup.assert_not_called()
        self.inspect.assert_not_called()
        self.close.assert_not_called()

    def test_false_unqualified_or_malformed_authority_result(self):
        for claim in (None, False, True, BINDING.context, replace(BINDING, root_identity=IDENTITY[:-1]),
                      replace(BINDING, context=replace(CONTEXT, distribution="Other"))):
            with self.subTest(claim=claim):
                self.verifier.consume.return_value = claim
                self.denied()
        self.dup.assert_not_called()
        self.inspect.assert_not_called()
        self.close.assert_not_called()

    def test_forged_evidence(self):
        self.denied(b"unrecognized fixture evidence")
        self.dup.assert_not_called()
        self.inspect.assert_not_called()

    def test_authority_exception(self):
        self.verifier.consume.side_effect = RuntimeError("unavailable")
        self.denied()
        self.inspect.assert_not_called()
        self.close.assert_not_called()

    def test_initial_context_mismatches(self):
        for change in (dict(session="other"), dict(distribution="Other"),
                       dict(mount_namespace=(23, 46)), dict(mount_id=68)):
            with self.subTest(change=change):
                self.authority.consumed = False
                self.contexts[10] = replace(CONTEXT, **change)
                self.denied()
        self.dup.assert_not_called()
        self.inspect.assert_not_called()
        self.close.assert_not_called()

    def test_all_nine_metadata_fields_must_match(self):
        for index in range(9):
            with self.subTest(field=FIELDS[index]):
                self.authority.consumed = False
                modified = list(IDENTITY)
                modified[index] += 1
                self.identities[10] = tuple(modified)
                self.denied()
        self.dup.assert_not_called()
        self.inspect.assert_not_called()

    def test_unsafe_expected_root_even_if_metadata_matches(self):
        for index, value in ((2, stat.S_IFREG | 0o600), (2, stat.S_IFDIR | 0o777), (3, 1000), (5, 0)):
            with self.subTest(field=FIELDS[index], value=value):
                modified = list(IDENTITY)
                modified[index] = value
                self.identities[10] = tuple(modified)
                self.verifier.consume.return_value = replace(BINDING, root_identity=tuple(modified))
                self.denied()
        self.dup.assert_not_called()
        self.inspect.assert_not_called()

    def test_duplicate_invalidated(self):
        self.identities[20] = (*IDENTITY[:-1], 201)
        self.denied()
        self.inspect.assert_not_called()
        self.close.assert_called_once_with(20)

    def test_duplicate_cross_mount_same_inode(self):
        self.contexts[20] = replace(CONTEXT, mount_id=68)
        self.denied()
        self.inspect.assert_not_called()
        self.close.assert_called_once_with(20)

    def test_duplicate_inheritable(self):
        self.inheritable.return_value = True
        self.denied()
        self.inspect.assert_not_called()
        self.close.assert_called_once_with(20)

    def test_duplicate_alias_never_closes_original(self):
        self.dup.return_value = 10
        self.denied()
        self.inspect.assert_not_called()
        self.close.assert_not_called()

    def test_duplicate_failure_no_retry(self):
        self.dup.side_effect = OSError("invalid descriptor")
        self.denied()
        self.dup.assert_called_once_with(10)
        self.inspect.assert_not_called()
        self.close.assert_not_called()

    def test_preinspection_revocation(self):
        self.verifier.recheck.return_value = None
        self.denied()
        self.inspect.assert_not_called()
        self.close.assert_called_once_with(20)

    def test_preinspection_context_changed_during_recheck(self):
        def changed(*args):
            self.contexts[20] = replace(CONTEXT, mount_id=68)
            return BINDING
        self.verifier.recheck.side_effect = changed
        self.denied()
        self.inspect.assert_not_called()
        self.close.assert_called_once_with(20)

    def test_postinspection_context_change(self):
        for fd in (10, 20):
            for change in (dict(session="other"), dict(distribution="Other"),
                           dict(mount_namespace=(23, 46)), dict(mount_id=68)):
                with self.subTest(fd=fd, change=change):
                    self.authority.consumed = False
                    self.contexts = {10: CONTEXT, 20: CONTEXT}
                    self.observer.observe.side_effect = self.contexts.__getitem__
                    self.close.reset_mock()
                    def changed(*args):
                        self.contexts[fd] = replace(CONTEXT, **change)
                        return self.diagnostic
                    self.inspect.side_effect = changed
                    self.denied()
                    self.close.assert_called_once_with(20)

    def test_postinspection_root_replaced(self):
        def changed(*args):
            self.identities[20] = (*IDENTITY[:-1], 201)
            return self.diagnostic
        self.inspect.side_effect = changed
        self.denied()
        self.close.assert_called_once_with(20)

    def test_postinspection_revoked_or_stale_grant(self):
        for refused in (None, replace(BINDING, context=replace(CONTEXT, session="stale"))):
            with self.subTest(refused=refused):
                self.authority.consumed = False
                self.close.reset_mock()
                self.verifier.recheck.side_effect = [BINDING, refused]
                self.denied()
                self.close.assert_called_once_with(20)

    def test_cleanup_uncertain_discards_diagnostic_without_retry(self):
        self.close.side_effect = OSError("uncertain close")
        self.assertEqual(self.denied().reason, "cleanup_uncertain")
        self.close.assert_called_once_with(20)
        self.inspect.assert_called_once_with(20, IDENTITY)

    def test_inspection_failure_closes_duplicate(self):
        self.inspect.side_effect = OSError("inspection failed")
        self.denied()
        self.close.assert_called_once_with(20)

    def test_profile_hold_discards_observations(self):
        self.inspect.return_value = replace(self.diagnostic, status="HOLD")
        self.assertEqual(self.denied().reason, "profile_held")
        self.close.assert_called_once_with(20)

    def test_fixture_success_and_replay(self):
        report = self.invoke()
        self.assertIs(report.diagnostic, self.diagnostic)
        self.assertEqual(report.reason, "profile_observed_only")
        self.verifier.consume.assert_called_once_with(EVIDENCE, 10)
        self.assertEqual(self.verifier.recheck.call_count, 2)
        self.inspect.assert_called_once_with(20, IDENTITY)
        self.dup.assert_called_once_with(10)
        self.close.assert_called_once_with(20)
        self.denied()
        self.inspect.assert_called_once_with(20, IDENTITY)
        self.dup.assert_called_once_with(10)
        self.close.assert_called_once_with(20)


if __name__ == "__main__":
    unittest.main()
