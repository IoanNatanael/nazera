"""Offline host composition and shared quota tests; no actual Gemini or OpenCode."""
from dataclasses import replace
import hashlib
import os
from pathlib import Path
import sqlite3
from contextlib import closing
import sys
import time
import unittest
from unittest.mock import patch, MagicMock

from aml import provider_budget as policy
from nexus_opencode_attempt import Attempt
from nexus_opencode_project import Request
from nexus_opencode_runtime import HostConfig, ProviderState, run_task
from nexus_opencode_mirror import refresh_mirror
import test_m149_engineering as fixture


@unittest.skipUnless(os.name == "posix", "POSIX protocol fixture")
class RuntimeTests(unittest.TestCase):
    git = fixture.EngineeringTests.git

    def setUp(self):
        fixture.EngineeringTests.setUp(self)
        self.workspaces = self.root/"workspaces"
        self.workspaces.mkdir()
        self.evidence = self.root/"evidence"
        self.evidence.mkdir()
        self.db = self.root/"quota.sqlite"
        self.model = next(iter(policy.PROBE_NAMES))
        self.state = ProviderState(True, True, True, True, 10, 0, time.time()+120)
        self.config = HostConfig(self.remote, self.workspaces, self.evidence, self.db,
                                 self.cli, hashlib.sha256(b"fake").hexdigest(), "fixture",
                                 self.model, 2, time.time()+120, lambda: True,
                                 lambda: self.state, lambda *_: True, lambda _: True,
                                 lambda: "fixture-key", work_branch=self.branch)
        self.worker = self.root/"runtime_worker.py"
        module_root = Path(__file__).parent.resolve()
        self.worker.write_text(
            "import sys,os,json\nfrom pathlib import Path\n"
            f"sys.path.insert(0,{str(module_root)!r})\n"
            "from qualification.nx_project_worker import observe,observe_delta,emit\n"
            "job=json.loads(input()); os.chdir(sys.argv[1])\n"
            "for argv in job['tests']: observe(argv,'baseline')\n"
            "emit({'call':{'model':job['model'],'stream':True,'messages':[]}})\n"
            "assert json.loads(input())['status']==200\n"
            "Path('value.py').write_text('value = 3\\n')\n"
            "observe([sys.executable,'-c','print(\"fixture CLI output\")'],'engineering','cli_exit')\n"
            "for argv in job['tests']: observe(argv,'final')\n"
            "observe_delta(job['base']); emit({'completed':True})\n", encoding="utf-8")
        limits = {"gemini": {n: dict(rpd=2, rpm=2, tpm=250000) for n in policy.PROBE_NAMES.values()}}
        p = patch.object(policy, "limits", return_value=limits)
        p.start(); self.addCleanup(p.stop)
        self.opener = MagicMock()
        response = MagicMock()
        response.status = 200
        response.read1.side_effect = [b"data: [DONE]\n\n", b""] * 2
        self.opener.open.return_value.__enter__.return_value = response
        p = patch("nexus_opencode_gemini_relay.urllib.request.build_opener", return_value=self.opener)
        p.start(); self.addCleanup(p.stop)
        original = Path.is_file
        p = patch.object(Path, "is_file", autospec=True,
                         side_effect=lambda path: path == Path("/usr/bin/bwrap") or original(path))
        p.start(); self.addCleanup(p.stop)
        p = patch("nexus_opencode_project._command",
                  side_effect=lambda auth, out, worker: [sys.executable, str(self.worker), str(auth.worktree)])
        self.launch = p.start(); self.addCleanup(p.stop)

    def request(self, number):
        mission = f"M-{number}"
        journal = Attempt(self.evidence, mission, "a1")
        cmd = (sys.executable, "-B", "-c", "from value import value; assert value == 3")
        return Request(mission, "a1", "IoanNatanael/nazera", self.workspaces/journal.key,
                       self.branch, "fixture", time.time()+60, 1, source_ref="feature/example",
                       source_commit=self.base, source_path="value.py", delivery="LOCAL", tests=(cmd,))

    def test_independent_jobs_quota_and_restart(self):
        self.state = replace(self.state, cooldown_until=time.time()+30)
        blocked = self.request(1)
        result = run_task(blocked, self.config, self.cancel)
        self.assertEqual((result.reason_code, result.fallback_safe), ("QUOTA_COOLDOWN", True))
        self.assertFalse(blocked.worktree.exists())
        self.state = replace(self.state, cooldown_until=0)
        for number in (2, 3):
            req = self.request(number)
            result = run_task(req, self.config, self.cancel)
            self.assertEqual((result.status, result.effect, result.version), ("SUCCESS", "CONFIRMED", "2.0"))
            self.assertEqual(result.evidence["tests"], {"baseline": [1], "final": [0]})
            self.assertTrue(req.worktree.exists())
            self.assertEqual(self.git(req.worktree, "rev-parse", "HEAD"), self.base)
            self.assertEqual(result.evidence["source"]["source_commit"], self.base)
            again = run_task(req, self.config, self.cancel)
            self.assertEqual((again.reason_code, again.fallback_safe), ("ATTEMPT_ALREADY_RECORDED", False))
            conflict = run_task(replace(req, prompt="changed mandate"), self.config, self.cancel)
            self.assertEqual((conflict.reason_code, conflict.effect, conflict.fallback_safe),
                             ("ATTEMPT_IDENTITY_CONFLICT", "UNKNOWN", False))
        exhausted = run_task(self.request(4), self.config, self.cancel)
        self.assertEqual((exhausted.reason_code, exhausted.effect, exhausted.fallback_safe),
                         ("DAILY_LIMIT", "NONE", True))
        self.assertEqual(self.launch.call_count, 2)
        self.assertEqual(self.opener.open.call_count, 2)
        with closing(sqlite3.connect(self.db)) as db:
            self.assertEqual(db.execute("SELECT count(*) FROM local_attempts").fetchone()[0], 2)
        self.assertNotIn(self.branch, self.git(self.remote, "show-ref"))

    def test_scoped_mirror_refresh_and_unicode_path(self):
        mirror = self.root/"mirror.git"
        self.git(self.src, "init", "--bare", str(mirror))
        (self.src/".config").mkdir()
        (self.src/".config"/"date-ș.txt").write_text("fixture\n", encoding="utf-8")
        self.git(self.src, "add", ".")
        self.git(self.src, "commit", "-m", "unicode fixture")
        head = self.git(self.src, "rev-parse", "HEAD")
        self.git(self.src, "push", str(self.remote), "feature/example")
        # Substitute only the remote endpoint; actual Git fetch is local.
        with patch("nexus_opencode_mirror.GITHUB_REMOTE", str(self.remote)):
            def refresh(ref, commit):
                return refresh_mirror(mirror, ref, commit, askpass=self.cli,
                                      ready=lambda: True, deadline=time.time()+30, cancel=self.cancel)
            self.assertEqual(refresh("main", self.main), self.main)
            self.assertEqual(refresh("feature/example", head), head)
            with self.assertRaisesRegex(ValueError, "SOURCE_MOVED_OR_MISSING"):
                refresh("feature/example", self.base)
        self.assertEqual(self.git(mirror, "rev-parse", "main"), self.main)
        self.assertEqual(self.git(self.remote, "rev-parse", "main"), self.main)
        req = replace(self.request(7), source_commit=head, source_path=".config/date-ș.txt")
        self.config = replace(self.config, mirror=mirror)
        result = run_task(req, self.config, self.cancel)
        self.assertEqual(result.status, "SUCCESS")
        self.assertEqual(result.evidence["source"]["requested_file"]["path"], ".config/date-ș.txt")

    def test_incomplete_attempt_and_free_only(self):
        req = self.request(5)
        journal = Attempt(self.evidence, req.mission_id, req.attempt_id)
        journal.path.mkdir()  # crash before identity.json is durable
        result = run_task(req, self.config, self.cancel)
        self.assertEqual((result.status, result.effect, result.fallback_safe), ("UNCERTAIN", "UNKNOWN", False))
        self.state = replace(self.state, free_only=False)
        result = run_task(self.request(6), self.config, self.cancel)
        self.assertEqual((result.reason_code, result.fallback_safe), ("FREE_ONLY_UNVERIFIED", False))
        self.launch.assert_not_called()
        self.opener.open.assert_not_called()


if __name__ == "__main__":
    unittest.main()
