"""Standalone synthetic operator. Never construct the application or a listener."""
from contextlib import ExitStack, redirect_stderr, redirect_stdout
import io
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from tools.restricted_demo import native, run_demo as kit
import restricted_policy as policy

PIN = "a"*40


class Launch(unittest.TestCase):
    def test_modes(self):
        with patch.object(kit, "check"), patch.object(kit, "acquire") as acquire, \
                redirect_stderr(io.StringIO()):
            for mode in ("--check", "--rehearse"):
                with self.assertRaises(SystemExit):
                    kit.main([mode, "--launch", "--commit", PIN])
            kit.main(["--check", "--commit", PIN])
            acquire.assert_not_called()
            kit.main(["--rehearse", "--commit", PIN])
            acquire.assert_called_once_with(PIN)

    def test_console(self):
        self.assertFalse(native.console_pair(io.StringIO(), io.StringIO()))
        for checks in ([False], [True, False]):
            with patch.object(native, "console_pair", side_effect=checks), \
                    patch.object(kit, "reserve", side_effect=AssertionError), self.assertRaises(kit.Hold):
                kit.acquire(PIN, launch_check=self.fail)

    def test_denials_and_handoff(self):
        with tempfile.TemporaryDirectory(dir=kit.ROOT.parent) as tmp, \
                patch.object(kit, "ROOT", Path(tmp)/"repo"), \
                patch.object(native, "console_pair", return_value=True), \
                patch.object(kit, "check") as check, patch.dict(os.environ), \
                patch.object(sys, "stdin", Mock(isatty=lambda: True)) as reader, \
                redirect_stdout(Mock(isatty=lambda: True)) as output, \
                patch.object(kit, "_PROCESS_LOCKS", ExitStack()) as locks, locks:
            def answer(action="START OFFLINE"):
                prompt = output.write.call_args_list[-2].args[0]
                self.assertIn(PIN, prompt)
                self.assertIn("Authorize product START", prompt)
                return action+" "+prompt.split()[-1]+"\n"

            def request():
                return kit.main(["--launch", "--commit", PIN])

            reader.readline.side_effect = lambda: answer("CONFIRM OFFLINE")
            self.assertEqual(request(), 1)
            check.return_value.assert_not_called()
            self.assertEqual(list(Path(tmp).iterdir()), [])
            reader.readline.side_effect = answer
            check.return_value.side_effect = kit.Hold("dirty checkout")
            self.assertEqual(request(), 1)
            check.return_value.side_effect = None

            def populate():
                (Path(os.environ["RSA_DATA"])/"unknown").touch()
                return answer()
            reader.readline.side_effect = populate
            self.assertEqual(request(), 1)
            self.assertTrue((Path(os.environ["RSA_DATA"])/"unknown").exists())
            self.assertFalse(policy.OFFLINE_DEMO)
            self.assertFalse({"app", "engine", "storage_paths"} & sys.modules.keys())

            reader.readline.side_effect = answer
            def verified():
                self.assertTrue(policy.OFFLINE_DEMO)
                return fake

            fake = Mock()
            def use(paths):
                self.assertEqual(paths.profile, Path(os.environ["RSA_DATA"]))
                for directory in (paths.profile, paths.profile.parent):
                    with self.assertRaises(PermissionError):
                        directory.rename(directory.with_name("moved"))
                (paths.profile/"marker").touch()

            fake.run_offline_demo.side_effect = use
            original = __import__
            def seam(name, *args, **kwargs):
                return verified() if name == "app" else original(name, *args, **kwargs)
            with patch("builtins.__import__", side_effect=seam):
                self.assertEqual(request(), 0)
            fake.run_offline_demo.assert_called_once()
            self.assertTrue((Path(os.environ["RSA_DATA"])/"marker").exists())


if __name__ == "__main__":
    unittest.main()
