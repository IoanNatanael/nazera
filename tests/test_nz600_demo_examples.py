"""NZ600 fixed example integration and fail-closed regression tests."""
from contextlib import redirect_stdout
import importlib.util
import io
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).absolute().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "nz600_demo_under_test",
    ROOT / "tools/operator_rehearsal/verify_demo_examples.py",
)
demo = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(demo)

EXPECTED = (
    "SOFTWARE: VALID rows=2 / INVALID QUANTITY\n"
    "INGINERIE: Q=2 m3/h H=10.2849896312 m Ph=55.9410871032 W "
    "Pshaft=86.063210928 W; model nemasurat, 3/3 artefacte identice la octet\n"
    "RESEARCH: INCOMPLETE 18/17, lipseste E18; corectie numai in memorie "
    "PASS (integritate, nu surse verificate)\n"
    "EXPECTED_OFFLINE_DEMO_OBSERVATIONS\n"
)
REFUSAL = "HOLD_DEMO_EXAMPLES\n"


class DemoTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        for relative in demo._PINS:
            dst = self.root / relative
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / relative, dst)
        scope = patch.object(demo, "_ROOT", self.root)
        scope.start()
        self.addCleanup(scope.stop)

    def invoke(self, args=None):
        output = io.StringIO()
        with redirect_stdout(output):
            code = demo.main([] if args is None else args)
        return code, output.getvalue()

    def hold(self):
        self.assertEqual(self.invoke(), (3, REFUSAL))

    def inventory(self):
        return {str(p.relative_to(self.root)): p.read_bytes()
                for p in self.root.rglob("*") if p.is_file()}

    def test_exact_frozen_three_demos_and_preservation(self):
        before = self.inventory()
        self.assertEqual(len(before), 10)
        self.assertEqual(self.invoke(), (0, EXPECTED))
        self.assertEqual(self.inventory(), before)

    def test_missing_last_file_before_any_load(self):
        (self.root / (demo._RESEARCH + "sources.json")).unlink()
        with patch.object(demo, "_load") as load:
            self.hold()
            load.assert_not_called()

    def test_same_size_tampered_source_before_any_load(self):
        p = self.root / (demo._SOFT + "validator.py")
        raw = p.read_bytes()
        p.write_bytes(bytes([raw[0] ^ 1]) + raw[1:])
        with patch.object(demo, "_load") as load:
            self.hold()
            load.assert_not_called()

    def test_tampered_frozen_output(self):
        p = self.root / (demo._PUMP + "curve.svg")
        p.write_bytes(p.read_bytes() + b"x")
        self.hold()

    def test_symlink_leaf_even_with_exact_bytes(self):
        p = self.root / (demo._CSV + "valid.csv")
        target = p.with_name("same.csv")
        p.rename(target)
        p.symlink_to(target)
        with patch.object(demo, "_load") as load:
            self.hold()
            load.assert_not_called()

    def test_symlink_directory_even_with_exact_bytes(self):
        p = self.root / demo._PUMP.rstrip("/")
        target = p.with_name("same-directory")
        p.rename(target)
        p.symlink_to(target, target_is_directory=True)
        self.hold()

    def test_extra_argv_no_read_or_load(self):
        with patch.object(demo, "_read_pinned") as read, patch.object(demo, "_load") as load:
            self.assertEqual(self.invoke(["--help"]), (3, REFUSAL))
            read.assert_not_called()
            load.assert_not_called()

    def test_actual_renderer_output_mismatch(self):
        actual = demo._load
        def changed(name, relative, raw):
            module = actual(name, relative, raw)
            if relative == demo._PUMP + "pump_curve.py":
                renderer = module.csv_text
                module.csv_text = lambda p: renderer(p) + "x"
            return module
        with patch.object(demo, "_load", side_effect=changed):
            self.hold()

    def test_exception_fixed_refusal_no_partial_output(self):
        with patch.object(demo, "_load", side_effect=RuntimeError("unreflected marker")):
            self.hold()


if __name__ == "__main__":
    unittest.main()
