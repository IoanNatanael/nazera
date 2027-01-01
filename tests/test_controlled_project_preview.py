"""NZ652 actual protected store/file preview and fail-closed entry oracles."""
import io
import os
from pathlib import Path
import subprocess
import sys
import unittest

from tools.operator_rehearsal import controlled_project_preview as preview

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "tools/operator_rehearsal/controlled_project_preview.py"


@unittest.skipUnless(os.name == "posix" and os.geteuid() != 0, "POSIX non-root fixture")
class PreviewTests(unittest.TestCase):
    def command(self, *args, flags=("-I", "-S", "-B"), env=None):
        return subprocess.run([sys.executable, *flags, str(SCRIPT), *args],
                              cwd=ROOT, capture_output=True, text=True, timeout=15,
                              stdin=subprocess.DEVNULL,
                              env={"PATH": os.defpath, **(env or {})})

    def test_walkthrough_real_selected_project_flows(self):
        result = self.command("--walkthrough")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        for marker in (
            "HOLD_CURRENT_START", "Conversație nouă creată",
            "Ciornă salvată și recitită", "Notă salvată și recitită",
            "date-demo.txt | FILE | 13 bytes", "date-demo.txt: Atlas: 12 V.",
            "date-demo.txt: Lumen: 24 V.", "STOP_FIXTURE_LATCHED",
            "HOLD: STOP fixture", "PASS_PREVIEW_OFFLINE | TEMP_REMOVED | OPERATIONAL_AUTHORITY_FALSE",
        ):
            self.assertIn(marker, result.stdout)
        self.assertNotIn("Traceback", result.stderr)
        self.assertNotIn("http://", result.stdout)

    def test_entry_explicit_and_profile_fail_closed(self):
        for args, flags, env in (
            ((), ("-I", "-S", "-B"), {}),
            (("--walkthrough", "--preview"), ("-I", "-S", "-B"), {}),
            (("--preview",), ("-I", "-S", "-B"), {}),
            (("--walkthrough",), ("-I", "-B"), {}),
            (("--walkthrough",), ("-I", "-S", "-B"), {"RSA_DATA": "unreadable-demo"}),
            (("--walkthrough",), ("-I", "-S", "-B"), {"NAZERA_SESSION_POLICY": "standard"}),
        ):
            with self.subTest(args=args, flags=flags, env=env):
                result = self.command(*args, flags=flags, env=env)
                self.assertNotEqual(result.returncode, 0)
                self.assertNotIn("PASS_PREVIEW_OFFLINE", result.stdout)
                self.assertNotIn("Selectat:", result.stdout)

    def test_actual_scope_revision_stop_and_file_guard(self):
        with preview._session() as p:
            root = p.f.profile.parent
            view, messages = p.history()
            self.assertEqual((view.revision, messages[0].text), (1, "Atlas: observație inițială."))
            self.assertEqual(p.read_file().text, "Atlas: 12 V.\n")
            atlas, chat = p.p, p.c
            p.store.save_draft(atlas, chat, 1, preview.DRAFT)
            with self.assertRaises(p.ScopeError) as stale:
                p.store.append_message(atlas, chat, 1, preview.NOTE)
            self.assertEqual(stale.exception.code, "CONFLICT")
            p.store.append_message(atlas, chat, 2, preview.NOTE)
            p.select("Lumen")
            self.assertEqual(p.history()[1][0].text, "Lumen: observație inițială.")
            self.assertEqual(p.read_file().text, "Lumen: 24 V.\n")
            with self.assertRaises(p.ScopeError) as foreign:
                p.store.read_conversation(p.p, chat)
            self.assertEqual(foreign.exception.code, "NOT_FOUND")
            leaf = p.files["Lumen"][0] / "date-demo.txt"
            leaf.write_bytes(b"synthetic tamper")
            with self.assertRaises(preview.PreviewHold):
                p.read_file()
            p.stop()
            with self.assertRaises(p.ScopeError):
                p.store.append_message(p.p, p.c, 1, preview.NOTE)
            with self.assertRaises(preview.PreviewHold):
                p.list_files()
        self.assertFalse(root.exists())

    def test_menu_selects_actual_new_chat_and_bounded_input(self):
        output = []
        with preview._session() as p:
            root = p.f.profile.parent
            preview._menu(p, io.StringIO("5\n2\n3\n2\n4\nq\n"), output.append)
            self.assertIn("1 Conversație demo nouă", output)
            self.assertIn("2 Jurnal demo", output)
            self.assertTrue(any("Atlas: observație inițială." in line for line in output))
            with self.assertRaises(preview.PreviewHold):
                preview._line(io.StringIO("x" * 100 + "\n"))
        self.assertFalse(root.exists())

    def test_audit_denial_and_ambient_profile_hold(self):
        for event, args in (
            ("socket.__new__", ()), ("socket.bind", ()), ("socket.connect", ()),
            ("subprocess.Popen", ()), ("os.posix_spawn", ()), ("urllib.Request", ()),
            ("import", ("credentials",)), ("import", ("app",)),
        ):
            with self.subTest(event=event), self.assertRaises(PermissionError):
                preview._deny_effects(event, args)
        with preview._session() as p:
            for handler in (p.storage_paths.session_paths, p.storage_paths.user_data_root,
                            p.storage_paths.workspace_data, p.export_guard.known_secrets):
                with self.assertRaises(preview.PreviewHold):
                    handler()

    def test_cleanup_under_failure(self):
        with self.assertRaises(RuntimeError):
            with preview._session() as p:
                root = p.f.profile.parent
                raise RuntimeError("synthetic interrupt")
        self.assertFalse(root.exists())
        self.assertFalse(p.profile_guard._HANDLES)
        self.assertFalse(p.host._BOUNDED_FIXTURES)
        self.assertFalse(preview.FORBIDDEN_MODULES & set(sys.modules))


if __name__ == "__main__":
    unittest.main()
