"""NX-219 Activity A end-to-end verification tests completing NX-218 ResourceRegistry integration."""
import json
import os
import subprocess
import tempfile
import threading
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import nexus_antigravity_executor as agy_exec
from nexus_antigravity_quota import Observation as AgyObservation, Window as AgyWindow
from nexus_executor_resources import ResourceRegistry
from nexus_operational_requests import availability_report
from nexus_orchestrator import _AUTOPILOT_CODEX, AutopilotController, OrchestratorStore, run_codex_mission
from nexus_quota import CodexQuotaObservation, CodexWindow
try:
    from nexus_ui.backend import BackendAdapter
except ModuleNotFoundError as exc:
    if exc.name != 'PySide6':
        raise
    BackendAdapter = None


class _FakeClock:
    def __init__(self, initial: float = 1_780_000_000.0):
        self.t = float(initial)

    def __call__(self) -> float:
        return self.t

    def advance(self, seconds: float) -> float:
        self.t += float(seconds)
        return self.t


class NX219ActivityACompletionTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.store = OrchestratorStore(self.root / "orch")
        self.addCleanup(self.store.close)
        self.clock = _FakeClock()

    def _obs(self, *, acct="acct-1", verified=True, w5=80, w7=60, r5_off=1800, r7_off=86400):
        now = self.clock()
        return CodexQuotaObservation(
            ok=True,
            reason="LIMIT_REACHED" if (w5 == 0 or w7 == 0) else "CHECKED",
            observed_at=now,
            account_id=acct,
            identity_verified=verified,
            limit_id="codex",
            windows=(
                CodexWindow(300, 100 - w5, w5, now + r5_off, "EXHAUSTED" if w5 == 0 else "OBSERVED"),
                CodexWindow(10080, 100 - w7, w7, now + r7_off, "EXHAUSTED" if w7 == 0 else "OBSERVED"),
            ),
        )

    def test_01_quota_update_supports_codex1_and_codex2_independent_vs_shared(self):
        ap = AutopilotController(self.store, background=False)
        ap.resource_registry = ResourceRegistry(self.store, clock=self.clock)
        p1 = str(self.root / "prof1")
        p2 = str(self.root / "prof2")
        Path(p1).mkdir()
        Path(p2).mkdir()

        # Unconfigured CODEX_2 _quota_update is rejected (never touches CODEX_1)
        ap._quota_update(False, {"300": [77, self.clock() + 1000]}, executor="CODEX_2")
        self.assertEqual(ap.quota, {})

        # Configure two distinct verified identities -> independent domains
        r1 = ap.resource_registry.configure_codex_profile("CODEX_1", p1, account_id="acct-alpha", identity_verified=True)
        r2 = ap.resource_registry.configure_codex_profile("CODEX_2", p2, account_id="acct-beta", identity_verified=True)
        now = time.time()
        self.assertTrue(ap._quota_update(True, {"300": [0, now + 900], "10080": [50, now + 9000]}, executor="CODEX_1", profile_rev=r1))
        self.assertTrue(ap._quota_update(False, {"300": [92, now + 900], "10080": [88, now + 9000]}, executor="CODEX_2", profile_rev=r2))

        self.assertGreater(ap.resource_registry.codex_blocked_until("CODEX_1", now), now)
        self.assertEqual(ap.resource_registry.codex_blocked_until("CODEX_2", now), 0.0)
        q2 = ap.resource_registry.codex_quota_snapshot("CODEX_2", now=now)
        self.assertFalse(q2["limited"])
        self.assertEqual(q2["windows"]["300"][0], 92)

        # Shared verified identity -> CODEX_2 quota exhaustion blocks CODEX_1 and legacy cooldown too
        r2_shared = ap.resource_registry.configure_codex_profile("CODEX_2", p2, account_id="acct-alpha", identity_verified=True)
        self.assertTrue(ap._quota_update(True, {"300": [0, now + 600], "10080": [30, now + 9000]}, executor="CODEX_2", profile_rev=r2_shared))
        self.assertGreater(ap.codex_blocked_until, now)
        self.assertGreater(ap.resource_registry.codex_blocked_until("CODEX_1", now), now)
        self.assertGreater(ap.resource_registry.codex_blocked_until("CODEX_2", now), now)

    def test_02_run_codex_mission_passes_isolated_codex_home_in_child_env_only(self):
        prof_dir = self.root / "codex_prof_2"
        prof_dir.mkdir()
        ws = self.root / "ws"
        ws.mkdir()
        captured = {}

        def fake_runner(args, *, input=None, env=None, **kwargs):
            captured["env"] = dict(env or {})
            out_idx = args.index("--output-last-message")
            Path(args[out_idx + 1]).write_text("OK_PROFILE_2", encoding="utf-8")
            return subprocess.CompletedProcess(args, 0, b"", b"")

        self.store.set_setting('manual_codex_policy', 'ALLOW')
        self.store.set_setting('codex_2_profile_dir', str(prof_dir))
        self.store.set_setting('codex_2_account_id', 'synthetic-2')
        ResourceRegistry(self.store).configure_codex_profile('CODEX_2', str(prof_dir),
            account_id='synthetic-2', identity_verified=True)
        before_env = os.environ.get("CODEX_HOME")
        with patch("nexus_orchestrator.find_codex", return_value="codex.exe"):
            res = run_codex_mission(
                "Ping",
                workspace=str(ws),
                sandbox="read-only",
                runner=fake_runner,
                policy_store=self.store, executor='CODEX_2',
                codex_home=str(prof_dir),
            )
        after_env = os.environ.get("CODEX_HOME")
        self.assertTrue(res["ok"])
        self.assertEqual(before_env, after_env)
        self.assertEqual(captured["env"].get("CODEX_HOME"), str(prof_dir.resolve()))

        with patch("nexus_orchestrator.find_codex", return_value="codex.exe"):
            with self.assertRaises(PermissionError):
                run_codex_mission(
                    "Ping",
                    workspace=str(ws),
                    policy_store=self.store, executor='CODEX_2',
                    codex_home=str(self.root / "missing_dir"),
                )

    def test_03_dispatch_routes_codex_home_blocks_unconfigured_codex2_and_rejects_midrun_profile_swap(self):
        ws = self.root / "ws"
        ws.mkdir()
        p1 = self.root / "prof1"
        p2 = self.root / "prof2"
        p1.mkdir()
        p2.mkdir()
        self.store.set_setting("codex_workspace", str(ws))
        self.store.set_setting("codex_sandbox", "read-only")

        calls = []

        def stub_runner(prompt, **kwargs):
            calls.append(kwargs)
            return {"ok": True, "response": "DONE", "session_id": "11111111-1111-4111-8111-111111111111", "error": None}

        ap = AutopilotController(self.store, codex_runner=stub_runner, background=False)
        ap.enabled = True
        ap.resource_registry = ResourceRegistry(self.store, clock=self.clock)

        # Unconfigured CODEX_2 -> must NOT silently fall back to default profile
        self.store.add_missions([{"id": "NX-A-UNCONF", "agent": "CODEX_2", "scope": "REVIEW", "prompt": "doar codex test"}], auto_approve=True)
        ap._run_step(threading.Event())
        self.assertEqual(calls, [])
        m_unconf = self.store.get("NX-A-UNCONF")
        self.assertIn(m_unconf["state"], ("BLOCKED", "FAILED"))

        # Configure official profiles via store settings -> CODEX_1 & CODEX_2 receive distinct codex_home
        self.store.set_setting("codex_1_profile_dir", str(p1))
        self.store.set_setting("codex_1_account_id", "acct-one")
        self.store.set_setting("codex_2_profile_dir", str(p2))
        self.store.set_setting("codex_2_account_id", "acct-two")
        ap.resource_registry.sync_codex_profiles_from_store(self.store)

        for ex, acct in [('CODEX_1', 'acct-one'), ('CODEX_2', 'acct-two')]:
            self.assertTrue(ap.resource_registry.record_codex_observation(ex, self._obs(acct=acct)))

        # Exhaust CODEX_1 ONLY -> CODEX_2 independent profile remains runnable and gets p2 as codex_home
        now = time.time()
        ap._quota_update(True, {"300": [0, now + 600]}, executor="CODEX_1")
        self.store.add_missions([{"id": "NX-A-C2", "agent": "CODEX_2", "scope": "REVIEW", "prompt": "doar codex c2 test"}], auto_approve=True)
        ap._run_step(threading.Event())
        self.assertEqual(len(calls), 1)
        self.assertEqual(Path(calls[0]["codex_home"]), p2.resolve())
        self.assertEqual(self.store.get("NX-A-C2")["state"], "RESULT_READY")

        # Profile swap mid-run -> reject late result cleanly as UNCERTAIN (session/profile isolation)
        def swap_midrun(prompt, **kwargs):
            p2_new = self.root / "prof2_alt"
            p2_new.mkdir(exist_ok=True)
            ap.resource_registry.configure_codex_profile("CODEX_2", str(p2_new), account_id="acct-three", identity_verified=True)
            return {"ok": True, "response": "STALE_RESULT", "session_id": "22222222-2222-4222-8222-222222222222", "error": None}

        ap.codex_runner = swap_midrun
        self.store.add_missions([{"id": "NX-A-SWAP", "agent": "CODEX_2", "scope": "REVIEW", "prompt": "doar codex swap"}], auto_approve=True)
        ap._run_step(threading.Event())
        swapped = self.store.get("NX-A-SWAP")
        self.assertEqual(swapped["state"], "UNCERTAIN")
        self.assertIsNone(swapped.get("session_id"))

    def test_04_refresh_limits_and_adapters_sync_agy_opencode_ornith_to_registry(self):
        p1 = self.root / "p1"
        p2 = self.root / "p2"
        p1.mkdir()
        p2.mkdir()
        self.store.set_setting("codex_1_profile_dir", str(p1))
        self.store.set_setting("codex_2_profile_dir", str(p2))
        self.store.set_setting("antigravity_experimental", "1")

        ap = AutopilotController(self.store, background=False)
        ap.independent_limits = True
        ap._next_limits = 0
        ap._next_antigravity_limits = 0

        def fake_read_codex(exe, *, profile_dir=None, **kw):
            acct = "acct-p1" if str(profile_dir) == str(p1) else "acct-p2"
            pct = 75 if acct == "acct-p1" else 45
            return self._obs(acct=acct, verified=True, w5=pct, w7=pct - 10)

        fake_agy_obs = AgyObservation(
            at=time.time(),
            windows=(
                AgyWindow("gemini-5h", False, 0.80, time.time() + 3600),
                AgyWindow("3p-5h", False, 1.0, None),
            ),
            reason="OBSERVED",
            billing="FREE_TIER",
        )
        with patch("nexus_orchestrator.find_codex", return_value="codex.exe"), \
             patch("nexus_quota.read_codex_quota", side_effect=fake_read_codex), \
             patch("nexus_antigravity_executor._trusted_cli", return_value=Path("agy.exe")), \
             patch("nexus_antigravity_executor.read_usage", return_value=fake_agy_obs), \
             patch("nexus_antigravity_executor.is_supported_version", return_value=True):
            ap._check_limits()

        snap = ap.resource_registry.build_snapshot()
        svcs = {d["service"] for d in snap["domains"]}
        self.assertIn("codex", svcs)
        self.assertIn("agy", svcs)
        self.assertIn("opencode", svcs)
        c1 = ap.resource_registry.codex_quota_snapshot("CODEX_1")
        c2 = ap.resource_registry.codex_quota_snapshot("CODEX_2")
        self.assertEqual(c1["windows"]["300"][0], 75)
        self.assertEqual(c2["windows"]["300"][0], 45)
        self.assertFalse(c1["shared"])

        # Ornith sync
        ap.resource_registry.sync_ornith_status(online=True, backend="llama.cpp", model="ornith:9b", local_fallback_allowed=True)
        snap2 = ap.resource_registry.build_snapshot()
        orn = [d for d in snap2["domains"] if d["service"] == "ornith"]
        self.assertEqual(len(orn), 1)
        self.assertEqual(orn[0]["state"], "READY")

    @unittest.skipIf(BackendAdapter is None, 'PySide6 unavailable')
    def test_05_ui_and_coordinator_report_project_from_exact_same_registry_state(self):
        p1 = str(self.root / "p1")
        p2 = str(self.root / "p2")
        Path(p1).mkdir()
        Path(p2).mkdir()

        backend = BackendAdapter(self.root / "handoff", self.root / "ui_orch", start_bridge=False)
        self.addCleanup(backend.close)
        ap = backend.autopilot
        backend.display_codex_path = lambda: "codex.exe"

        # Independent balances: CODEX_1=12% vs CODEX_2=88%
        ap.resource_registry.configure_codex_profile("CODEX_1", p1, account_id="acct-ui-1", identity_verified=True)
        ap.resource_registry.configure_codex_profile("CODEX_2", p2, account_id="acct-ui-2", identity_verified=True)
        now = time.time()
        ap._quota_update(False, {"300": [12, now + 1800], "10080": [40, now + 80000]}, executor="CODEX_1")
        ap._quota_update(False, {"300": [88, now + 1800], "10080": [91, now + 80000]}, executor="CODEX_2")

        agent_rows = {r["id"]: r for r in backend.agent_status_snapshot()}
        res_view = backend.executor_resources_snapshot(now=now)
        coord_block = ap.resource_registry.format_coordinator_block(now=now)
        coord_json = json.loads(coord_block.split("executor_resources_v1:\n", 1)[1])
        avail_txt = availability_report(backend, now=now)

        # UI rows MUST NOT mirror CODEX_1 quota onto CODEX_2!
        self.assertIn("12% rămas", agent_rows["CODEX_1"]["model"])
        self.assertNotIn("88% rămas", agent_rows["CODEX_1"]["model"])
        self.assertIn("88% rămas", agent_rows["CODEX_2"]["model"])
        self.assertNotIn("12% rămas", agent_rows["CODEX_2"]["model"])

        # Exact same revision across BackendAdapter UI view, agent rows, availability_report, and Coordinator block
        self.assertEqual(agent_rows["CODEX_1"]["snapshot_revision"], coord_json["revision"])
        self.assertEqual(agent_rows["CODEX_2"]["snapshot_revision"], coord_json["revision"])
        self.assertEqual(res_view["ui"]["revision"], coord_json["revision"])
        self.assertIn(f"snapshot rev {coord_json['revision']}", avail_txt)
        self.assertIn("profil independent configurat", avail_txt)


if __name__ == "__main__":
    unittest.main()
