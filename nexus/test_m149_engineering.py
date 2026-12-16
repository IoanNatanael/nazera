"""M149 offline fixtures: real local Git and test commands, no cloud or sandbox claim."""
from dataclasses import replace
import hashlib
import json
import os
from pathlib import Path
import stat
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from unittest.mock import patch, Mock

from nexus_opencode_attempt import Attempt
from nexus_opencode_local_publish import local_publisher
from nexus_opencode_project import Authority, Request, Result, execute
from nexus_opencode_workspace import _remove_owned_clone, prepare_clone


class EngineeringTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.src = self.root / "source"
        self.src.mkdir()
        self.remote = self.root / "remote.git"
        self.branch = "candidate/m149"
        self.cancel = threading.Event()
        self.git(self.src, "init", "-b", "main")
        self.git(self.src, "config", "core.autocrlf", "false")
        self.git(self.src, "config", "core.eol", "lf")
        self.git(self.src, "config", "user.name", "fixture")
        self.git(self.src, "config", "user.email", "fixture@example.invalid")
        (self.src / "value.py").write_bytes(b"value = 1\n")
        self.git(self.src, "add", ".")
        self.git(self.src, "commit", "-m", "main")
        self.main = self.git(self.src, "rev-parse", "HEAD")
        self.git(self.src, "checkout", "-b", "feature/example")
        (self.src / "value.py").write_bytes(b"value = 2\n")
        self.git(self.src, "commit", "-am", "feature")
        self.base = self.git(self.src, "rev-parse", "HEAD")
        self.git(self.src, "init", "--bare", str(self.remote))
        self.git(self.src, "push", str(self.remote), "main", "feature/example")
        self.cli = self.root / "fake-cli"
        self.cli.write_text("fake")
        self.journal = Attempt(self.root, "M-149", "a1")
        self.assertTrue(self.journal.claim({"fixture": True}))

    def git(self, cwd, *args):
        return subprocess.check_output(["git", *args], cwd=cwd,
                                       stderr=subprocess.DEVNULL).decode().strip()

    def clone(self, source="feature/example", base=None, name="work", **kw):
        return prepare_clone(self.remote, self.root/name, self.branch, base or self.base,
                             deadline=time.time()+30, cancel=self.cancel,
                             data_clearance=lambda *_: True, source_branch=source, **kw)

    def test_two_source_refs_and_exact_file(self):
        for source, base, expected_bytes in (("main", self.main, b"value = 1\n"),
                                             ("feature/example", self.base, b"value = 2\n")):
            with self.subTest(source=source):
                receipt = {}
                expected_blob = hashlib.sha1(
                    b"blob " + str(len(expected_bytes)).encode() + b"\0" + expected_bytes
                ).hexdigest()
                expected_sha256 = hashlib.sha256(expected_bytes).hexdigest()
                blob = self.git(self.src, "rev-parse", base+":value.py")
                self.assertEqual(blob, expected_blob)
                work = self.clone(source, base, source.replace("/", "-"),
                                  requested_path="value.py", expected_blob=blob, receipt=receipt)
                self.assertEqual((work/"value.py").read_bytes(), expected_bytes)
                self.assertEqual(self.git(work, "branch", "--show-current"), self.branch)
                self.assertEqual(receipt["requested_file"]["blob"], expected_blob)
                self.assertEqual(receipt["requested_file"]["sha256"], expected_sha256)
                self.assertEqual(receipt["requested_file"]["bytes"], len(expected_bytes))
                self.assertEqual(self.git(work, "remote"), "")
        self.assertEqual(self.git(self.src, "rev-parse", "HEAD"), self.base)

    def test_bad_ref_path_blob_and_protected_destination(self):
        for kwargs, error in (({"source": "missing"}, "SOURCE_REF_NOT_FOUND"),
                              ({"base": self.main}, "SOURCE_MOVED"),
                              ({"requested_path": "../secret"}, "INVALID_SOURCE_PATH"),
                              ({"requested_path": "missing.py"}, "SOURCE_FILE_NOT_FOUND"),
                              ({"requested_path": "value.py", "expected_blob": "0"*40}, "SOURCE_BLOB_MISMATCH")):
            with self.subTest(kwargs=kwargs), self.assertRaisesRegex(ValueError, error):
                self.clone(**kwargs)
            self.assertFalse((self.root/"work").exists())
        with self.assertRaises(ValueError):
            prepare_clone(self.remote, self.root/"work", "main", self.main,
                          deadline=time.time()+20, cancel=self.cancel,
                          source_branch="main", data_clearance=lambda *_: True)

    @unittest.skipUnless(os.name == "nt", "Windows read-only file cleanup")
    def test_clone_cleanup_refuses_readonly_hardlink(self):
        owned = self.root/"owned"
        owned.mkdir()
        shared = self.root/"shared.idx"
        shared.write_bytes(b"fixture")
        try:
            os.link(shared, owned/"shared.idx")
        except OSError as error:
            self.skipTest(f"hardlinks unavailable: {error}")
        os.chmod(shared, stat.S_IREAD)
        readonly = getattr(stat, "FILE_ATTRIBUTE_READONLY", 0x1)
        self.assertEqual((owned/"shared.idx").stat().st_nlink, 2)
        self.assertTrue((owned/"shared.idx").stat().st_file_attributes & readonly)
        with self.assertRaises(PermissionError):
            _remove_owned_clone(owned)
        self.assertTrue((owned/"shared.idx").exists())
        self.assertTrue(shared.stat().st_file_attributes & readonly)
        os.chmod(shared, stat.S_IWRITE)

    def test_durable_duplicate_and_redacted_evidence(self):
        second = Attempt(self.root, "M-149", "a1")
        self.assertFalse(second.claim({"fixture": True}))
        self.assertIsNone(second.prior())
        self.journal.record({"kind": "cli_output", "output": "fixture-key"}, lambda _: True, ("fixture-key",))
        self.journal.finish(Result("SUCCESS", "CONFIRMED", False, "LOCAL"))
        self.assertEqual(second.prior()["status"], "SUCCESS")
        self.assertNotIn("fixture-key", (self.journal.path/"events.jsonl").read_text())
        self.assertTrue(Attempt(self.root, "M-149", "a2").claim({"fixture": True}))

    def test_optional_new_branch_delivery(self):
        work = self.clone()
        self.git(work, "config", "core.autocrlf", "false")
        self.git(work, "config", "core.eol", "lf")
        self.git(work, "config", "user.name", "fixture")
        self.git(work, "config", "user.email", "fixture@example.invalid")
        (work/"value.py").write_bytes(b"value = 3\n")
        self.git(work, "commit", "-am", "candidate")
        bundle = self.root/"candidate.bundle"
        self.git(work, "bundle", "create", str(bundle), self.branch)
        def remote_ref(ref):
            return self.git(self.src, "--git-dir", self.remote, "rev-parse", "--verify", ref)

        main_before = remote_ref("refs/heads/main")
        self.assertEqual(main_before, self.main)
        broker = local_publisher(self.remote, self.branch, allow_create=True)
        with self.assertRaises(ValueError):
            broker(bundle, "main", self.base, time.time()+10, self.cancel)
        self.assertEqual(remote_ref("refs/heads/main"), main_before)
        published = broker(bundle, self.branch, self.base, time.time()+10, self.cancel)
        self.assertEqual(published.commit, self.git(work, "rev-parse", "HEAD"))
        self.assertEqual(remote_ref("refs/heads/"+self.branch), published.commit)
        self.assertEqual(remote_ref("refs/heads/main"), main_before)
        with self.assertRaises(ValueError):
            broker(bundle, self.branch, self.base, time.time()+10, self.cancel)
        self.assertEqual(remote_ref("refs/heads/"+self.branch), published.commit)
        self.assertEqual(remote_ref("refs/heads/main"), main_before)

    @unittest.skipUnless(os.name == "posix", "POSIX host protocol fixture")
    def test_local_success_failure_and_no_change(self):
        # Bypass only namespace launch, not host protocol or worker test/diff helpers.
        for i, (new_value, expected, final, changes) in enumerate(((3, "SUCCESS", 0, 1),
                                                                   (4, "FAILED", 1, 1),
                                                                   (2, "FAILED", 1, 0),
                                                                   (2, "SUCCESS", 0, 0))):
            with self.subTest(i=i):
                work = self.clone(name=f"work-{i}")
                test_value = 2 if i == 3 else 3
                cmd = (sys.executable, "-B", "-c", f"from value import value; assert value == {test_value}")
                worker = self.root/f"fixture-{i}.py"
                module_root = Path(__file__).parent.resolve()
                worker.write_text(
                    "import sys,os,json\nfrom pathlib import Path\n"
                    f"sys.path.insert(0,{str(module_root)!r})\n"
                    "from qualification.nx_project_worker import observe,observe_delta,emit\n"
                    "job=json.loads(input()); os.chdir(sys.argv[1])\n"
                    "for argv in job['tests']: observe(argv,'baseline')\n"
                    "emit({'call':{'model':job['model'],'stream':True}})\n"
                    "assert json.loads(input())['status']==200\n"
                    f"Path('value.py').write_text('value = {new_value}\\n')\n"
                    "observe([sys.executable,'-c','print(\"fixture CLI output\")'],'engineering','cli_exit')\n"
                    "for argv in job['tests']: observe(argv,'final')\n"
                    "observe_delta(job['base']); emit({'completed':True})\n", encoding="utf-8")
                publish = Mock(side_effect=AssertionError("LOCAL cannot publish"))
                auth = Authority(work, self.branch, self.base, self.cli,
                                 hashlib.sha256(b"fake").hexdigest(), "fixture", "fixture",
                                 3, time.time()+60, lambda: True, lambda *_: {"status": 200},
                                 publish, lambda event: self.journal.record(event, lambda _: True))
                req = Request("M-149", f"local-{i}", "IoanNatanael/nazera", work,
                              self.branch, "fixture", time.time()+60, 2,
                              source_ref="feature/example", source_commit=self.base,
                              delivery="LOCAL", tests=(cmd,))
                with patch("nexus_opencode_project.Path.is_file", autospec=True,
                           side_effect=lambda p: p in (self.cli, Path("/usr/bin/bwrap"))), patch(
                           "nexus_opencode_project._command",
                           return_value=[sys.executable, str(worker), str(work)]):
                    result = execute(req, auth, self.cancel)
                self.assertEqual((result.status, result.effect, result.fallback_safe), (expected, "CONFIRMED", False))
                self.assertEqual(result.evidence["tests"]["baseline"], [0 if i == 3 else 1])
                self.assertEqual(result.evidence["tests"]["final"], [final])
                self.assertEqual(result.evidence["changed_files"], changes)
                self.assertEqual(self.git(work, "rev-parse", "HEAD"), self.base)
                publish.assert_not_called()
        self.assertIn("fixture CLI output", (self.journal.path/"events.jsonl").read_text())
        self.assertNotIn(self.branch, self.git(self.src, "--git-dir", self.remote, "show-ref"))

    def test_preflight_cooldown_does_not_launch(self):
        work = self.clone()
        auth = Authority(work, self.branch, self.base, self.cli,
                         hashlib.sha256(b"fake").hexdigest(), "fixture", "fixture",
                         3, time.time()+60, lambda: True, Mock(), Mock(),
                         lambda _: None, lambda: "QUOTA_COOLDOWN")
        with patch("nexus_opencode_project.subprocess.Popen") as launch:
            for i in range(3):
                req = Request(f"M-{i}", "a1", "IoanNatanael/nazera", work, self.branch,
                              "fixture", time.time()+60, 2, delivery="LOCAL")
                result = execute(req, auth, self.cancel)
                self.assertEqual((result.reason_code, result.effect, result.fallback_safe),
                                 ("QUOTA_COOLDOWN", "NONE", True))
            launch.assert_not_called()


if __name__ == "__main__":
    unittest.main()
