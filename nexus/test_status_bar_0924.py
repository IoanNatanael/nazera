"""Offline regression test for DynamicAgentStatusBar floating-popup fix (0.9.24)."""
import ast
import py_compile
import unittest
from pathlib import Path


class TestStatusBarNoPopup(unittest.TestCase):
    def setUp(self):
        self.bar_path = Path(__file__).resolve().parent / "nexus_ui" / "agent_status_bar.py"
        self.src = self.bar_path.read_text(encoding="utf-8")

    def test_compiles_cleanly(self):
        py_compile.compile(str(self.bar_path), doraise=True)

    def test_no_set_parent_none_detachment(self):
        self.assertNotIn("setParent(None)", self.src)

    def test_chip_added_to_layout_before_show(self):
        tree = ast.parse(self.src)
        refresh_fn = None
        for node in ast.walk(tree):
            if isinstance(node, ast.FunctionDef) and node.name == "refresh":
                refresh_fn = node
                break
        self.assertIsNotNone(refresh_fn)
        add_idx = self.src.index("self.row_lay.addWidget(chip)")
        show_idx = self.src.index("chip.show()", add_idx)
        self.assertGreater(show_idx, add_idx)
        self.assertIn("sep = QFrame(self.row_wrap)", self.src)


if __name__ == "__main__":
    unittest.main()
