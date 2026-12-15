import hashlib
import os
import sys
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
        subprocess.run([sys.executable, "-m", "py_compile", "nexus/code.py"],
                       cwd=self.repo, check=True)
        self.git("add", "nexus/code.py")
        self.git("commit", "-m", "edit")
        head = self.git("rev-parse", "HEAD")
        bundle = self.root / "candidate.bundle"
        self.git("bundle", "create", str(bundle), self.branch)
        publish = self.auth.publish
        with self.assertRaises(ValueError):
            publish(bundle, "main", self.base, time.time()+10, self.cancel)
        published = publish(bundle, self.branch, self.base, time.time()+10, self.cancel)
        self.assertEqual(published.commit, head)
        self.assertEqual(published.changed_files, 1)
        with self.assertRaises(ValueError):
            publish(bundle, self.branch, self.base, time.time()+10, self.cancel)
        self.assertEqual(self.git("ls-remote", "--heads", str(self.remote)),
                         head + "\trefs/heads/" + self.branch)


    @unittest.skipUnless(os.name == "posix", "POSIX protocol fixture")
    def test_protocol_fake_process(self):
        # Exercise the actual host protocol and local bare publication. This
        # deliberately substitutes the namespace launcher; no sandbox proof.
        script = self.root / "fake_worker.py"
        script.write_text(
            "import json,sys,subprocess\n"
            "from pathlib import Path\n"
            "job=json.loads(input())\n"
            "repo=Path(sys.argv[1]); out=Path(sys.argv[2])\n"
            "print(json.dumps({'call':{'model':job['model'],'stream':True}}),flush=True)\n"
            "assert json.loads(input())['status']==200\n"
            "assert (repo/'other.py').read_text()=='other = 2\\n'\n"
            "(repo/'nexus/code.py').write_text('value = 7\\n')\n"
            "def git(*a): subprocess.run(['/usr/bin/git',*a],cwd=repo,check=True,stdout=subprocess.DEVNULL)\n"
            "subprocess.run([sys.executable,'-c','import ast; ast.parse(open(\"nexus/code.py\").read())'],cwd=repo,check=True)\n"
            "git('add','nexus/code.py'); git('commit','-m','fixture edit')\n"
            "git('bundle','create',str(out/'candidate.bundle'),job['branch'])\n"
            "print(json.dumps({'completed':True}),flush=True)\n",
            encoding="utf-8")
        from dataclasses import replace
        auth = replace(self.auth, relay=lambda *_: {"status": 200, "body": ""})
        with patch("nexus_opencode_project.Path.is_file", autospec=True,
                   side_effect=lambda p: p in (self.cli, Path("/usr/bin/bwrap"))), patch(
                   "nexus_opencode_project._command",
                   side_effect=lambda a, out, w: [sys.executable, str(script), str(self.repo), str(out)]):
            result = execute(self.req, auth, self.cancel)
        self.assertEqual((result.status, result.effect, result.fallback_safe),
                         ("SUCCESS", "CONFIRMED", False))
        self.assertEqual(result.calls, 1)
        self.assertEqual(result.evidence["changed_files"], 1)
        self.assertEqual(self.git("ls-remote", "--heads", str(self.remote)),
                         result.commit + "\trefs/heads/" + self.branch)

    @unittest.skipUnless(os.name == "posix", "POSIX protocol fixture")
    def test_postlaunch_unknown_never_falls_back(self):
        script = self.root / "bad_worker.py"
        script.write_text("import sys\ninput()\nsys.exit(1)\n", encoding="utf-8")
        with patch("nexus_opencode_project.Path.is_file", autospec=True,
                   side_effect=lambda p: p in (self.cli, Path("/usr/bin/bwrap"))), patch(
                   "nexus_opencode_project._command", return_value=[sys.executable, str(script)]):
            result = execute(self.req, self.auth, self.cancel)
        self.assertEqual((result.status, result.effect, result.fallback_safe),
                         ("UNCERTAIN", "UNKNOWN", False))

    @unittest.skipUnless(os.name == "posix", "POSIX protocol fixture")
    def test_cancel_after_launch(self):
        script = self.root / "idle_worker.py"
        script.write_text("import time\ninput()\ntime.sleep(30)\n", encoding="utf-8")
        timer = threading.Timer(.5, self.cancel.set)
        timer.start()
        self.addCleanup(timer.cancel)
        with patch("nexus_opencode_project.Path.is_file", autospec=True,
                   side_effect=lambda p: p in (self.cli, Path("/usr/bin/bwrap"))), patch(
                   "nexus_opencode_project._command", return_value=[sys.executable, str(script)]):
            result = execute(self.req, self.auth, self.cancel)
        self.assertEqual((result.status, result.effect, result.fallback_safe),
                         ("CANCELLED", "UNKNOWN", False))


    @unittest.skipUnless(os.name == "posix", "POSIX protocol fixture")
    def test_retained_writer_does_not_block_cleanup(self):
        # The launcher exits while a benign child still owns stdout. This is
        # a pipe/cleanup regression, NOT real namespace or descendant proof.
        child = self.root / "hold_pipe.py"
        child.write_text(
            "import time; from pathlib import Path\n"
            "root=Path(__file__).parent\n"
            "(root/'holding').touch()\n"
            "end=time.monotonic()+12\n"
            "while not (root/'release').exists() and time.monotonic()<end: time.sleep(.05)\n"
            "(root/'released').touch()\n", encoding="utf-8")
        script = self.root / "pipe_worker.py"
        script.write_text(
            "import subprocess,sys,time; from pathlib import Path\n"
            "input()\n"
            "subprocess.Popen([sys.executable,sys.argv[1]])\n"
            "root=Path(__file__).parent; end=time.monotonic()+2\n"
            "while not (root/'holding').exists() and time.monotonic()<end: time.sleep(.02)\n",
            encoding="utf-8")
        from dataclasses import replace
        started = time.monotonic()
        try:
            with patch("nexus_opencode_project.Path.is_file", autospec=True,
                       side_effect=lambda p: p in (self.cli, Path("/usr/bin/bwrap"))), patch(
                       "nexus_opencode_project._command",
                       return_value=[sys.executable, str(script), str(child)]):
                result = execute(replace(self.req, deadline=time.time()+3), self.auth, self.cancel)
            self.assertTrue((self.root / "holding").exists())
            self.assertFalse((self.root / "released").exists(), "cleanup waited for the retained writer")
            self.assertLess(time.monotonic()-started, 8)
            self.assertEqual((result.status, result.effect, result.fallback_safe, result.reason_code),
                             ("UNCERTAIN", "UNKNOWN", False, "PROCESS_CLEANUP_UNVERIFIED"))
        finally:
            # Release only this fixture child, even if an assertion fails.
            (self.root / "release").touch()
            end = time.monotonic()+3
            while not (self.root / "released").exists() and time.monotonic()<end:
                time.sleep(.05)
        self.assertTrue((self.root / "released").exists(), "fixture child did not exit its wait")


    @unittest.skipUnless(os.name == "posix", "POSIX protocol fixture")
    def test_stop_preserves_partial_journal_and_stops_child(self):
        from dataclasses import replace
        from nexus_opencode_attempt import Attempt
        journal = Attempt(self.root, self.req.mission_id, self.req.attempt_id)
        self.assertTrue(journal.claim({"fixture": "stop-evidence"}))
        script = self.root / "stop_worker.py"
        script.write_text(
            "import json,sys,subprocess,time; from pathlib import Path\n"
            "input()\n"
            "subprocess.Popen([sys.executable,'-c',\"import time; from pathlib import Path; time.sleep(3); Path('child-survived').touch()\"],cwd=sys.argv[1])\n"
            "print(json.dumps({'evidence':{'kind':'cli_output','output':'before-stop'}}),flush=True)\n"
            "time.sleep(30)\n", encoding="utf-8")
        def sink(event):
            self.assertTrue(journal.record(event, lambda _: True))
            self.cancel.set()
        auth = replace(self.auth, evidence_sink=sink)
        with patch("nexus_opencode_project.Path.is_file", autospec=True,
                   side_effect=lambda p: p in (self.cli, Path("/usr/bin/bwrap"))), patch(
                   "nexus_opencode_project._command",
                   return_value=[sys.executable, str(script), str(self.repo)]):
            result = execute(replace(self.req, delivery="LOCAL"), auth, self.cancel)
        self.assertEqual((result.status, result.effect, result.fallback_safe),
                         ("CANCELLED", "UNKNOWN", False), result.reason_code)
        self.assertTrue(result.evidence["workspace_retained"])
        events = (journal.path / "events.jsonl").read_bytes()
        self.assertIn(b"before-stop", events)
        self.assertEqual(journal.evidence()["events_sha256"], hashlib.sha256(events).hexdigest())
        self.assertFalse(journal.claim({"fixture": "stop-evidence"}))
        time.sleep(3.2)
        self.assertFalse((self.repo / "child-survived").exists())
        self.assertEqual(self.git("ls-remote", "--heads", str(self.remote)),
                         self.base + "\trefs/heads/" + self.branch)


if __name__ == "__main__":
    unittest.main()
