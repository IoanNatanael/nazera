"""Standalone Windows fixtures. No product import or transport."""
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from tools.restricted_demo import native, run_demo as kit


class Native(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(dir=kit.ROOT.parent)
        self.addCleanup(tmp.cleanup)
        self.root_plan = kit.plan(Path(tmp.name), [])
        self.root = self.root_plan[0]
        self.root_id = kit.reserve(self.root_plan)

    def prepare(self):
        self.plan, self.owned = kit.fresh_profile(self.root_plan, self.root_id)
        self.path = self.plan[0]
        self.env = kit.child_env(os.environ["SystemRoot"], self.path)

    def confirm(self, action=lambda: None, answer="1"*16, interactive=True):
        def read():
            action()
            return "CONFIRM OFFLINE " + answer + "\n"

        output = Mock(isatty=lambda: interactive)
        with patch.dict(os.environ, self.env, clear=True), \
                patch.object(kit.secrets, "token_hex", return_value="1"*16):
            kit.confirm_handoff(*self.plan, self.owned, Mock(isatty=lambda: True, readline=read),
                                output, "a"*40)

    def test_owner_and_extra_ace(self):
        expected = native.private_descriptor()
        with native.locked(self.root) as handle:
            self.assertTrue(native.private(handle))
            with patch.object(native, "private_descriptor",
                              return_value="O:SYD:" + expected.split("D:")[1]):
                self.assertFalse(native.private(handle))
        # Additional SYSTEM read ACE at creation only, on an empty disposable fixture.
        with patch.object(native, "private_descriptor", return_value=expected+"(A;;FR;;;SY)"):
            native.mkdir(self.root / "different")
        with native.locked(self.root / "different") as handle:
            self.assertFalse(native.private(handle))

    def test_root_not_fresh(self):
        (self.root / "extra").touch()
        with self.assertRaises(kit.Hold):
            self.prepare()

    def test_replaced_root(self):
        self.prepare()
        self.root.rename(self.root.with_name("old"))
        native.mkdir(self.root)
        native.mkdir(self.path)
        with self.assertRaises(kit.Hold):
            self.confirm()

    def test_stale_or_redirected(self):
        self.prepare()
        with self.assertRaises(kit.Hold):
            self.confirm(answer="2"*16)
        with self.assertRaises(kit.Hold):
            self.confirm(interactive=False)

    def test_locked_during_consent(self):
        self.prepare()
        def attempt():
            for path in (self.path, self.root):
                with self.assertRaises(PermissionError):
                    path.rename(path.with_name("moved"))
            os.environ["RSA_DATA"] = str(self.root)
        with self.assertRaisesRegex(kit.Hold, "environment"):
            self.confirm(attempt)

    def test_late_contents(self):
        self.prepare()
        for directory in (self.root, self.path):
            item = directory / "extra"
            with self.assertRaisesRegex(kit.Hold, "contents|populated"):
                self.confirm(item.touch)
            item.unlink()

    def test_guard_interleaving(self):
        self.prepare()
        import storage_paths
        guard = storage_paths.profile_guard.acquire
        for target in (1, 2):
            calls = []
            item = self.path / "extra"
            def inject(path):
                guard(path)
                calls.append(path)
                if len(calls) == target:
                    item.touch()
            with patch.object(storage_paths.profile_guard, "acquire", inject), \
                    self.assertRaisesRegex(kit.Hold, "populated"):
                self.confirm()
            self.assertEqual(calls, [self.path]*target)
            self.assertIsNone(storage_paths._session_paths)
            item.unlink()


if __name__ == "__main__":
    unittest.main()
