import hashlib
from pathlib import Path
import subprocess
import tempfile
import threading
import time
import unittest
from unittest.mock import patch

from nexus_opencode_project import Authority, Request, execute
from nexus_opencode_local_publish import local_publisher


class ProjectAdapterTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.repo = self.root / "project"
        self.repo.mkdir()
        self.remote = self.root / "remote.git"
        self.branch = "candidate/m147-test"
        self.git("init", "-b", self.branch)
        self.git("config", "user.email", "fixture@example.invalid")
        self.git("config", "user.name", "Fixture")
        (self.repo / "nexus").mkdir()
        (self.repo / "nexus" / "code.py").write_text("value = 1\n")
        (self.repo / "other.py").write_text("other = 2\n")
        self.git("add", ".")
        self.git("commit", "-m", "base")
        self.base = self.git("rev-parse", "HEAD")
        self.git("init", "--bare", str(self.remote))
        self.git("push", str(self.remote), self.branch)
        self.cli = self.root / "fake-cli"
        self.cli.write_text("fake")
        self.cancel = threading.Event()
        self.auth = Authority(self.repo, self.branch, self.base, self.cli,
                              hashlib.sha256(b"fake").hexdigest(), "fixture", "fixture",
                              3, time.time()+60, lambda: True, lambda *_: {},
                              local_publisher(self.remote, self.branch))
        self.req = Request("M-147", "attempt-1", "IoanNatanael/nazera", self.repo,
                           self.branch, "edit code", time.time()+60, 2)

    def git(self, *args):
        return subprocess.check_output(["git", *args], cwd=self.repo,
                                       stderr=subprocess.DEVNULL).decode().strip()

    def test_stop_preflight(self):
        self.cancel.set()
        result = execute(self.req, self.auth, self.cancel)
        self.assertEqual((result.status, result.effect, result.fallback_safe),
                         ("CANCELLED", "NONE", False))

    def test_scope_and_integrity(self):
        from dataclasses import replace
        for req in (replace(self.req, branch="main"),
                    replace(self.req, worktree=self.root),
                    replace(self.req, calls=4)):
            with self.subTest(req=req):
                self.assertEqual(execute(req, self.auth, self.cancel).effect, "NONE")
        self.cli.write_text("changed")
        self.assertEqual(execute(self.req, self.auth, self.cancel).reason_code, "CLI_INTEGRITY")

    def test_no_namespace_does_not_launch(self):
        with patch("nexus_opencode_project.Path.is_file", autospec=True,
                   side_effect=lambda p: p == self.cli):
            result = execute(self.req, self.auth, self.cancel)
        self.assertEqual((result.reason_code, result.fallback_safe),
                         ("ISOLATION_UNAVAILABLE", True))

    def test_scoped_bundle_push_and_readback(self):
        self.assertEqual((self.repo / "other.py").read_text(), "other = 2\n")
        (self.repo / "nexus" / "code.py").write_text("value = 3\n")
        subprocess.run(["python", "-m", "py_compile", "nexus/code.py"],
                       cwd=self.repo, check=True)
        self.git("add", "nexus/code.py")
        self.git("commit", "-m", "edit")
        head = self.git("rev-parse", "HEAD")
        bundle = self.root / "candidate.bundle"
        self.git("bundle", "create", str(bundle), self.branch)
        publish = self.auth.publish
        with self.assertRaises(ValueError):
            publish(bundle, "main", self.base, time.time()+10, self.cancel)
        self.assertEqual(publish(bundle, self.branch, self.base, time.time()+10, self.cancel), head)
        with self.assertRaises(ValueError):
            publish(bundle, self.branch, self.base, time.time()+10, self.cancel)
        self.assertEqual(self.git("ls-remote", "--heads", str(self.remote)),
                         head + "\trefs/heads/" + self.branch)


if __name__ == "__main__":
    unittest.main()
