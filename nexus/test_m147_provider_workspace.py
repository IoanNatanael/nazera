"""Offline M147 provider and trusted workspace tests; no real inference."""
import base64
from pathlib import Path
import sqlite3
from contextlib import closing
import tempfile
import threading
import time
import unittest
from unittest.mock import patch, MagicMock

from aml import provider_budget as policy
from nexus_opencode_project import RelayFailure
from nexus_opencode_gemini_relay import gemini_relay, ENDPOINT
from nexus_opencode_workspace import prepare_clone
import test_m147_project_adapter as fixture


class RelayTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.ledger = Path(tmp.name) / "quota.sqlite"
        self.model = next(iter(policy.PROBE_NAMES))
        self.cancel = threading.Event()
        self.free = True
        self.allowed = True
        self.key = "fixture-only-key-123456"
        self.limits = {"gemini": {n: dict(rpd=2, rpm=2, tpm=250000)
                                 for n in policy.PROBE_NAMES.values()}}
        p = patch.object(policy, "limits", return_value=self.limits)
        p.start()
        self.addCleanup(p.stop)
        self.send = gemini_relay(
            budget=policy.ProbeBudget(self.ledger), mission_key="M-147",
            model=self.model, remaining=2, reserve=0, cap=2,
            free_ready=lambda: self.free, data_allowed=lambda _: self.allowed,
            credential=lambda: self.key, cancel=self.cancel)
        self.body = {"model": self.model, "stream": True,
                     "messages": [{"role": "user", "content": "synthetic example"}]}
        self.opener = MagicMock()
        response = MagicMock()
        response.status = 200
        response.read1.side_effect = [b"data: [DONE]\n\n", b""] * 2
        self.opener.open.return_value.__enter__.return_value = response
        p = patch("nexus_opencode_gemini_relay.urllib.request.build_opener",
                  return_value=self.opener)
        p.start()
        self.addCleanup(p.stop)

    def rejected(self, reason, body=None):
        with self.assertRaises(RelayFailure) as got:
            self.send(self.body if body is None else body, time.time()+10)
        self.assertEqual(got.exception.code, reason)

    def test_quota_transaction_and_fixed_endpoint(self):
        for _ in range(2):
            got = self.send(self.body, time.time()+10)
            self.assertEqual(base64.b64decode(got["body"]), b"data: [DONE]\n\n")
        self.rejected("AGENT_LIMIT")
        self.assertEqual(self.opener.open.call_count, 2)
        req = self.opener.open.call_args.args[0]
        self.assertEqual(req.full_url, ENDPOINT)
        self.assertNotIn(self.key.encode(), req.data)
        self.assertEqual(req.get_header("Authorization"), "Bearer " + self.key)
        with closing(sqlite3.connect(self.ledger)) as db:
            self.assertEqual(db.execute("SELECT count(*) FROM local_attempts").fetchone()[0], 2)
            self.assertEqual(db.execute("SELECT count(*) FROM nx_agent_calls").fetchone()[0], 2)

    def test_credentials_and_data_policy(self):
        secret = dict(self.body, messages=[{"role": "user", "content": self.key}])
        self.rejected("OUTBOUND_DATA_REJECTED", secret)
        self.allowed = False
        self.rejected("OUTBOUND_DATA_REJECTED")
        self.assertFalse(self.ledger.exists())
        self.opener.open.assert_not_called()

    def test_quota_unavailable_is_typed(self):
        with patch("nexus_opencode_gemini_relay.agent_call",
                   side_effect=sqlite3.OperationalError("fixture")):
            self.rejected("QUOTA_UNAVAILABLE")
        self.opener.open.assert_not_called()

    def test_free_only_stop_and_model(self):
        self.free = False
        self.rejected("FREE_OR_QUOTA_UNVERIFIED")
        self.free = True
        self.rejected("INVALID_PROVIDER_REQUEST", dict(self.body, model="other"))
        self.cancel.set()
        self.rejected("FREE_OR_QUOTA_UNVERIFIED")
        self.assertFalse(self.ledger.exists())
        self.opener.open.assert_not_called()


class WorkspaceTests(unittest.TestCase):
    # Reuse setup only, not the inherited test cases.
    setUp = fixture.ProjectAdapterTests.setUp
    git = fixture.ProjectAdapterTests.git

    def test_clean_full_clone_from_mirror(self):
        (self.repo / "secret-local.env").write_text("not committed")
        clone = prepare_clone(self.remote, self.root / "clone", self.branch, self.base,
                              deadline=time.time()+20, cancel=self.cancel,
                              data_clearance=lambda root, base: base == self.base)
        self.assertEqual((clone / "other.py").read_text(), "other = 2\n")
        self.assertEqual((clone / "nexus/code.py").read_text(), "value = 1\n")
        self.assertFalse((clone / "secret-local.env").exists())
        self.assertFalse((clone / ".git/objects/info/alternates").exists())

    def test_unknown_clearance_and_base_rejected(self):
        for base, clearance in ((self.base, lambda *_: False),
                                ("0"*40, lambda *_: True)):
            dest = self.root / "clone"
            with self.assertRaises(ValueError):
                prepare_clone(self.remote, dest, self.branch, base,
                              deadline=time.time()+20, cancel=self.cancel,
                              data_clearance=clearance)
            self.assertFalse(dest.exists())


if __name__ == "__main__":
    unittest.main()
