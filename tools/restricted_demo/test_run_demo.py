"""Run with python -I -S -B from the prepared checkout. Synthetic inputs only."""
import contextlib
import io
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import run_demo as kit


class Preflight(unittest.TestCase):
    def setUp(self):
        guard = patch.object(kit.subprocess, "Popen", side_effect=AssertionError)
        guard.start()
        self.addCleanup(guard.stop)
        tmp = tempfile.TemporaryDirectory(dir=kit.ROOT.parent)
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)

    def test_overlap(self):
        with self.assertRaises(kit.Hold):
            kit.plan(self.home, [self.home.parent])
        with self.assertRaises(kit.Hold):
            kit.plan(Path("relative"), [])

    def test_empty_unique_collision(self):
        first = kit.plan(self.home, [])
        self.assertNotEqual(first, kit.plan(self.home, []))
        owned = kit.reserve(first)
        with self.assertRaises(FileExistsError):
            kit.reserve(first)
        (first[0] / "synthetic").touch()
        with self.assertRaises(kit.Hold):
            kit.verify_empty(*first, owned)

    def test_substitution(self):
        path, parent = kit.plan(self.home, [])
        owned = kit.reserve((path, parent))
        path.rename(self.home / "old")
        path.mkdir()
        with self.assertRaises(kit.Hold):
            kit.verify_empty(path, parent, owned)
        with self.assertRaises(kit.Hold):
            kit.reserve((self.home / "other", owned))

    def test_environment(self):
        with patch.object(os, "environ", {"CLE_ACTIVE": "1", "PROVIDER": "fake",
                                          "RSA_DATA": "existing", "PYTHONPATH": "fake"}):
            self.assertEqual(kit.child_env("system", self.home),
                             {"SystemRoot": "system", "RSA_DATA": str(self.home)})
            with self.assertRaisesRegex(kit.Hold, "RSA_DATA"):
                kit.check(kit.BASE)

    def test_port(self):
        kit.port_check(b" TCP 127.0.0.1:111 example:8773 ESTABLISHED")
        for table in (b"", b"TCP ?", b"TCP [::]:8773 [::]:0 LISTENING",
                      b"TCP 0.0.0.0:8773 0.0.0.0:0 LISTENING"):
            with self.assertRaises(kit.Hold):
                kit.port_check(table)

    def test_pin(self):
        for invalid in ("HEAD", "", kit.BASE[:8], "z" * 40):
            with self.assertRaises(kit.Hold):
                kit.checkout(invalid, self.fail)
        with self.assertRaisesRegex(kit.Hold, "parent"):
            kit.checkout("a" * 40, lambda *args: ("refs/heads/" + kit.BRANCH).encode())

    def test_lineage_and_scope(self):
        pin = "a" * 40
        changes = "\n".join("M\ttools/restricted_demo/" + name for name in
                            ("run_demo.py", "test_run_demo.py", "RUNME.md"))
        valid = ["refs/heads/candidate/nz390-restricted-launch-pin", pin + " " + kit.BASE,
                 kit.TREE + " " + kit.NZ379, kit.NZ379_TREE + " " + kit.NZ374,
                 kit.NZ374_TREE + " " + kit.FROZEN, kit.FROZEN_TREE, changes, "?? stray"]
        for index, value, reason in (
                (0, "refs/heads/candidate/nz379-restricted-launch", "branch"),
                (1, pin + " " + kit.NZ379, "parent"),
                (1, valid[1] + " " + kit.NZ379, "parent"),
                (2, kit.TREE + " " + kit.NZ374, "lineage"),
                (3, kit.TREE + " " + kit.NZ374, "tree"),
                (4, valid[4] + " " + kit.BASE, "lineage"),
                (5, kit.TREE, "frozen"),
                (6, changes + "\nM\tapp.py", "scope"),
                (6, changes.splitlines()[0], "scope"),
                (6, changes.replace("M", "A", 1), "scope"),
                (7, "!! ignored", "dirty"), (7, "?? stray", "dirty")):
            with self.subTest(index=index, value=value), self.assertRaisesRegex(kit.Hold, reason):
                replies = iter(valid[:index] + [value])
                kit.checkout(pin, lambda *args: next(replies).encode())

    def test_no_start(self):
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as exc:
            kit.main(["--commit", kit.BASE, "--start", "--confirm-offline"])
        self.assertEqual(exc.exception.code, 2)

    def test_dry_run(self):
        system = self.home / "system"
        system.mkdir()
        env = dict(USERPROFILE=str(self.home), LOCALAPPDATA=str(self.home / "AppData/Local"),
                   SystemRoot=str(system), ProgramFiles=str(system))
        with patch.object(os, "environ", env), patch.object(kit, "checkout"), \
                patch.object(kit, "command", return_value=b"TCP local:80 remote:0 LISTENING"), \
                patch.object(kit, "reserve", side_effect=AssertionError), \
                contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(kit.main(["--commit", "a" * 40]), 0)
            self.assertIn("START HOLD", output.getvalue())
        self.assertEqual(list(self.home.iterdir()), [system])
        self.assertFalse({"app", "engine", "storage_paths", "identity"} & sys.modules.keys())


if __name__ == "__main__":
    unittest.main()
