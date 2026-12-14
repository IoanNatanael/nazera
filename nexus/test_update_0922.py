"""Focused regression tests for NEXUS 0.9.22 — Operator command grammar & bridge asset integrity."""
import json
import py_compile
import unittest
from pathlib import Path

from aml.operator_commands import parse_command


class TestUpdate0922(unittest.TestCase):
    def test_operator_ask_coordinator_grammar(self):
        for phrase in (
            "Întreabă Coordonatorul",
            "intreaba coordonator",
            "Poti trimite mesaj catre coordonator sa il intrebi?",
            "trimite la coordonator",
            "ask coordinator",
            "ping coordonatorul!",
        ):
            self.assertEqual(parse_command(phrase), ("ASK_COORDINATOR", ""), phrase)

    def test_existing_mission_commands_preserved(self):
        self.assertEqual(parse_command("oprește doar M-046"), ("STOP", "m-046"))
        self.assertEqual(parse_command("pauza M-045"), ("HOLD", "m-045"))
        self.assertEqual(parse_command("reia M-045"), ("RELEASE", "m-045"))
        self.assertEqual(parse_command("escaladeaza M-045"), ("ESCALATE", "m-045"))
        self.assertIsNone(parse_command("de ce nu face nimic coordonatorul azi?"))

    def test_manifest_and_bridge_assets(self):
        root = Path(__file__).resolve().parent
        man = json.loads((root / "browser_bridge" / "manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(man["version"], "0.9.22")
        self.assertIn("alarms", man["permissions"])

        bg = (root / "browser_bridge" / "background.js").read_text(encoding="utf-8")
        self.assertIn("NEXUS_WAKE_POLL", bg)
        self.assertIn("chrome.alarms", bg)

        js = (root / "browser_bridge" / "content.js").read_text(encoding="utf-8")
        for marker in (
            "data-chatgpt-assistant-response",
            "data-chatgpt-search-unit-key",
            "data-accepted-prompt-id",
            "data-response-body",
            "data-markdown-copy",
            "nexus_bar_pos_v1",
            "nexus_bar_collapsed_v1",
            "NEXUS_WAKE_POLL",
            "NEXUS 0.9.22",
        ):
            self.assertIn(marker, js)

    def test_python_files_compile(self):
        root = Path(__file__).resolve().parent
        for rel in ("aml/operator_commands.py", "nexus_ui/brain_stream.py"):
            py_compile.compile(str(root / rel), doraise=True)


if __name__ == "__main__":
    unittest.main()
