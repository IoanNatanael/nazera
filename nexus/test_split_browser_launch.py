"""Offline tests for split Brave (ChatGPT + COORDONATOR) + Chrome (DOT-WORKER) launching."""
from __future__ import annotations

import os
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import open_split_chats
from nexus_conversations import Desk
import nexus_orchestrator as nx


SAMPLE_AGENTS = {
    "COORDONATOR": "https://chatgpt.com/dots/coord-nazir",
    "WORKER_GPT_I": "https://chatgpt.com/g/g-p-x/c/w1",
    "WORKER_GPT_II": "https://chatgpt.com/g/g-p-x/c/w2",
    "SECURITY": "https://chatgpt.com/g/g-p-x/c/sec",
    "ARHITECT_I": "https://chatgpt.com/g/g-p-x/c/a1",
    "ARHITECT_II": "https://chatgpt.com/g/g-p-x/c/a2",
    "DESIGNER": "https://chatgpt.com/g/g-p-x/c/des",
    "KNOWLEDGE": "https://chatgpt.com/g/g-p-x/c/kno",
    "DOT-WORKER": "https://chatgpt.com/dots/dot-worker-1",
    "CODEX_1": "https://chatgpt.com/codex/ignore-me",
}


class SplitBrowserLaunchTests(unittest.TestCase):
    def test_01_standalone_split_launcher_routes_brave_and_chrome(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            base_dir = root / "app"
            (base_dir / "browser_bridge").mkdir(parents=True)
            data_root = root / "data"
            (data_root / "handoff-data").mkdir(parents=True)
            hdb = data_root / "handoff-data" / "handoff.sqlite3"
            con = sqlite3.connect(str(hdb))
            try:
                con.execute("CREATE TABLE agents(role TEXT PRIMARY KEY, url TEXT)")
                con.executemany("INSERT INTO agents VALUES(?,?)", list(SAMPLE_AGENTS.items()))
                con.commit()
            finally:
                con.close()

            spawned: list[list[str]] = []
            closed: list[tuple[str, Path]] = []

            def fake_popen(cmd, **kwargs):
                spawned.append(list(cmd))

            def fake_close(kind, prof_dir):
                closed.append((kind, prof_dir))
                return 0

            res = open_split_chats.launch_split(
                base_dir=base_dir,
                data_root=data_root,
                restart=True,
                popen=fake_popen,
                find_exe=lambda k: f"C:/fake/{k}.exe",
                close_fn=fake_close,
            )
            self.assertEqual(res, {"brave": 8, "chrome": 1})
            self.assertEqual(len(spawned), 2)
            brave_cmd, chrome_cmd = spawned
            self.assertEqual(brave_cmd[0], "C:/fake/brave.exe")
            self.assertEqual(chrome_cmd[0], "C:/fake/chrome.exe")
            # Brave gets the 8 ChatGPT tabs in expected order (ending with COORDONATOR/NAZIR), never DOT-WORKER or CODEX
            brave_urls = [a for a in brave_cmd if a.startswith("https://")]
            self.assertEqual(len(brave_urls), 8)
            self.assertEqual(brave_urls[0], SAMPLE_AGENTS["WORKER_GPT_I"])
            self.assertEqual(brave_urls[-1], SAMPLE_AGENTS["COORDONATOR"])
            self.assertNotIn(SAMPLE_AGENTS["DOT-WORKER"], brave_urls)
            self.assertNotIn(SAMPLE_AGENTS["CODEX_1"], brave_urls)
            # Chrome gets ONLY DOT-WORKER
            chrome_urls = [a for a in chrome_cmd if a.startswith("https://")]
            self.assertEqual(chrome_urls, [SAMPLE_AGENTS["DOT-WORKER"]])
            # Both load the NEXUS extension and use separate isolated profiles
            self.assertTrue(any("browser-profile-brave" in a for a in brave_cmd))
            self.assertTrue(any("browser-profile-chrome" in a for a in chrome_cmd))
            self.assertTrue(any(a.startswith("--load-extension=") for a in brave_cmd))
            self.assertTrue(any(a.startswith("--load-extension=") for a in chrome_cmd))
            self.assertEqual([k for k, _ in closed], ["brave", "chrome"])

    def test_02_backend_adapter_split_mode_open_and_gentle_connect(self):
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        from PySide6.QtWidgets import QApplication
        import nexus_ui.backend as bk

        app = QApplication.instance() or QApplication([])
        self.assertIsNotNone(app)
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            backend = bk.BackendAdapter(
                data_root=root / "orch",
                handoff_root=root / "desk",
                aml_root=root / "aml",
                start_bridge=False,
                port=0,
            )
            try:
                for role, url in SAMPLE_AGENTS.items():
                    if not role.startswith("CODEX"):
                        backend.desk.register(role, url)

                self.assertIn(bk.SPLIT_BROWSER_MODE, bk.BROWSER_MODES)
                backend.store.set_setting("browser_mode", bk.SPLIT_BROWSER_MODE)

                spawned: list[list[str]] = []
                with (
                    patch.object(bk, "find_browser_exe", side_effect=lambda k: f"C:/fake/{k}.exe"),
                    patch.object(bk, "close_isolated_browser", return_value=0),
                    patch.object(bk, "is_isolated_browser_running", side_effect=lambda k, p: k == "brave"),
                    patch.object(bk.subprocess, "Popen", side_effect=lambda cmd, **kw: spawned.append(list(cmd))),
                ):
                    # Gentle connect: Brave already running -> only Chrome (DOT-WORKER) is launched
                    launched = backend.ensure_browser_connected_gently()
                    self.assertTrue(launched)
                    self.assertEqual(len(spawned), 1)
                    self.assertEqual(spawned[0][0], "C:/fake/chrome.exe")
                    self.assertTrue(
                        "--restore-last-session" in spawned[0]
                        or SAMPLE_AGENTS["DOT-WORKER"] in spawned[0]
                    )

                    # Explicit open_all_chats: launches Brave (8 tabs) + Chrome (1 DOT-WORKER tab)
                    spawned.clear()
                    backend.open_all_chats(only_if_closed=False)
                    self.assertEqual(len(spawned), 2)
                    b_urls = [a for a in spawned[0] if a.startswith("https://")]
                    c_urls = [a for a in spawned[1] if a.startswith("https://")]
                    self.assertEqual(spawned[0][0], "C:/fake/brave.exe")
                    self.assertEqual(len(b_urls), 8)
                    self.assertNotIn(SAMPLE_AGENTS["DOT-WORKER"], b_urls)
                    self.assertEqual(spawned[1][0], "C:/fake/chrome.exe")
                    self.assertEqual(c_urls, [SAMPLE_AGENTS["DOT-WORKER"]])
            finally:
                backend.close()


if __name__ == "__main__":
    unittest.main()
