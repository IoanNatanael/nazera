"""NZ613 synthetic distribution fixtures; no product import or launch."""
from contextlib import redirect_stdout
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).absolute().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "nz613_preflight_under_test",
    ROOT / "tools/operator_rehearsal/current_install_preflight.py",
)
preflight = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(preflight)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


class InstallTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name).resolve()
        self.root = self.base / "distribution"
        self.root.mkdir()
        (self.root / "docs").mkdir()
        (self.root / "docs" / "sample.txt").write_bytes(b"synthetic\n")
        (self.root / "empty.txt").write_bytes(b"")
        self.manifest = self.base / "manifest.json"
        # Independent literal schema; no Git lookup or production fixture.
        self.obj = {
            "version": 1, "commit": "a" * 40, "tree": "b" * 40,
            "files": [
                {"path": "docs/sample.txt", "size": 10, "sha256": sha(b"synthetic\n")},
                {"path": "empty.txt", "size": 0, "sha256": sha(b"")},
            ],
        }
        self.pin = self.write_manifest()

    def write_manifest(self, raw=None):
        data = json.dumps(self.obj).encode("utf-8") if raw is None else raw
        self.manifest.write_bytes(data)
        return sha(data)

    def check(self, pin=None, root=None, manifest=None):
        return preflight.inspect_distribution(
            str(self.root if root is None else root),
            str(self.manifest if manifest is None else manifest),
            self.pin if pin is None else pin,
        )

    def assert_hold(self, pin=None):
        self.assertIs(self.check(pin=pin), False)

    def invoke(self, args):
        out = io.StringIO()
        with redirect_stdout(out):
            code = preflight.main(args)
        return code, out.getvalue()

    def test_exact_bytes_and_no_changes(self):
        before = {p.relative_to(self.base): p.read_bytes()
                  for p in self.base.rglob("*") if p.is_file()}
        self.assertIs(self.check(), True)
        after = {p.relative_to(self.base): p.read_bytes()
                 for p in self.base.rglob("*") if p.is_file()}
        self.assertEqual(before, after)
        code, result = self.invoke([str(self.root), str(self.manifest), self.pin])
        self.assertEqual(code, 0)
        self.assertEqual(result.splitlines()[0], "SOURCE_BYTES MATCH")
        self.assertEqual(result.splitlines()[-1], "START_HOLD")
        self.assertIn("MANIFEST_AUTHENTICITY NOT_VERIFIED", result)
        self.assertNotIn(str(self.root), result)

    def test_absent_wrong_pin_and_arguments_no_reads(self):
        with patch.object(preflight, "_read") as read:
            self.assert_hold(pin="bad")
            self.assertEqual(self.invoke([])[0], 3)
            self.assertEqual(self.invoke(["x", "y", "z", "extra"])[0], 3)
            read.assert_not_called()
        self.assert_hold(pin="0" * 64)

    def test_wrong_digest_precedes_manifest_parse(self):
        self.manifest.write_bytes(b"not-json")
        with patch.object(preflight, "_manifest") as parse:
            self.assert_hold()
            parse.assert_not_called()

    def test_same_size_tamper_missing_and_growth(self):
        path = self.root / "docs/sample.txt"
        path.write_bytes(b"Synthetic\n")
        self.assert_hold()
        path.write_bytes(b"synthetic\nextra")
        self.assert_hold()
        path.unlink()
        self.assert_hold()

    def test_extra_file_directory_and_git(self):
        for name, directory in (("unexpected.txt", False), (".git", True), ("empty-dir", True)):
            with self.subTest(name=name):
                p = self.root / name
                if directory:
                    p.mkdir()
                else:
                    p.write_bytes(b"x")
                self.assert_hold()
                if directory:
                    p.rmdir()
                else:
                    p.unlink()

    def test_manifest_inside_root_refused_before_read(self):
        inside = self.root / "manifest.json"
        inside.write_bytes(self.manifest.read_bytes())
        with patch.object(preflight, "_read") as read:
            self.assertIs(self.check(manifest=inside), False)
            read.assert_not_called()

    def test_root_anchor_relative_and_traversal_refused(self):
        for path in (".", str(self.root.anchor), str(self.root) + "/../distribution"):
            with self.subTest(path=path):
                self.assertIs(self.check(root=path), False)

    def test_invalid_manifest_shape_and_duplicate_json_key(self):
        for raw in (b'{"version":1,"version":1}', b"[]", b"\xff", b"[" * 10000):
            with self.subTest(length=len(raw)):
                self.assert_hold(pin=self.write_manifest(raw))
        self.obj["version"] = True
        self.assert_hold(pin=self.write_manifest())

    def test_bad_commit_tree_hash_and_size(self):
        for field in ("commit", "tree"):
            value = self.obj[field]
            self.obj[field] = "not-a-pin"
            self.assert_hold(pin=self.write_manifest())
            self.obj[field] = value
        row = self.obj["files"][0]
        for field, values in (("size", (True, -1, 1.0, preflight.MAX_FILE + 1)),
                              ("sha256", ("invalid", "A" * 64))):
            original = row[field]
            for value in values:
                row[field] = value
                self.assert_hold(pin=self.write_manifest())
            row[field] = original

    def test_unsafe_manifest_paths(self):
        row = self.obj["files"][0]
        for name in ("../sample.txt", "/etc/sample", "C:/sample", "docs//sample",
                     "docs/./sample", "docs\\sample", "docs/a:stream", "docs/NUL.txt",
                     "docs/end.", "docs/end ", "docs/é.txt", ".GIT/config",
                     "a/" * preflight.MAX_DEPTH + "b"):
            with self.subTest(name=name):
                row["path"] = name
                with patch.object(preflight, "_inventory") as inventory:
                    self.assert_hold(pin=self.write_manifest())
                    inventory.assert_not_called()

    def test_duplicate_case_collision_dir_collision(self):
        initial = self.obj["files"][:]
        for path in ("docs/sample.txt", "DOCS/sample.txt", "DOCS/other.txt", "docs"):
            self.obj["files"] = initial + [{"path": path, "size": 0, "sha256": sha(b"")}]
            with self.subTest(path=path), patch.object(preflight, "_inventory") as inventory:
                self.assert_hold(pin=self.write_manifest())
                inventory.assert_not_called()

    def test_caps(self):
        for attr, cap in (("MAX_MANIFEST", 8), ("MAX_FILES", 1),
                          ("MAX_DIRS", 1), ("MAX_FILE", 9), ("MAX_TOTAL", 9)):
            with self.subTest(attr=attr), patch.object(preflight, attr, cap):
                self.assert_hold()

    def test_file_directory_type_swap(self):
        path = self.root / "empty.txt"
        path.unlink()
        path.mkdir()
        self.assert_hold()

    def make_symlink(self, link, target, directory=False):
        try:
            link.symlink_to(target, target_is_directory=directory)
        except (OSError, NotImplementedError):
            self.skipTest("local symlinks unavailable")

    def test_file_symlink_even_exact_bytes(self):
        p = self.root / "empty.txt"
        p.unlink()
        target = self.base / "outside-empty"
        target.write_bytes(b"")
        self.make_symlink(p, target)
        self.assert_hold()

    def test_directory_symlink_even_exact_bytes(self):
        p = self.root / "docs"
        target = self.base / "outside-docs"
        p.rename(target)
        self.make_symlink(p, target, True)
        self.assert_hold()

    def test_root_and_manifest_symlinks(self):
        alias = self.base / "root-alias"
        self.make_symlink(alias, self.root, True)
        self.assertIs(self.check(root=alias), False)
        alias = self.base / "manifest-alias"
        self.make_symlink(alias, self.manifest)
        self.assertIs(self.check(manifest=alias), False)

    def test_hardlink_rejected(self):
        path = self.root / "empty.txt"
        target = self.base / "outside-hardlink"
        try:
            os.link(path, target)
        except (OSError, NotImplementedError):
            self.skipTest("local hardlinks unavailable")
        self.assert_hold()

    def test_inventory_drift_and_fixed_refusal(self):
        read = preflight._read
        def drift(path, limit, **kw):
            result = read(path, limit, **kw)
            if path == self.root / "empty.txt":
                (self.root / "late.txt").write_bytes(b"unreflected synthetic")
            return result
        with patch.object(preflight, "_read", side_effect=drift):
            code, result = self.invoke([str(self.root), str(self.manifest), self.pin])
        self.assertEqual(code, 3)
        self.assertEqual(result.splitlines()[0], "SOURCE_BYTES HOLD")
        self.assertEqual(result.splitlines()[-1], "START_HOLD")
        self.assertNotIn("unreflected", result)
        self.assertNotIn(str(self.root), result)


if __name__ == "__main__":
    unittest.main()
