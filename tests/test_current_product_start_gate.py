"""NZ609: current direct startup refusal and synthetic preflight.

No application import, subprocess, listener, native or profile access.
The direct-entry test executes only an independently inspected AST prefix.
"""
import ast
import builtins
from contextlib import redirect_stdout
from dataclasses import fields, replace
import importlib.util
import io
from pathlib import Path
import sys
import types
import unittest
from unittest.mock import patch


ROOT = Path(__file__).absolute().parents[1]
APP = ROOT / "app.py"
START = ROOT / "START.bat"
POLICY = ROOT / "restricted_policy.py"


def load_policy():
    name = "_nz609_policy_under_test"
    spec = importlib.util.spec_from_file_location(name, POLICY)
    module = importlib.util.module_from_spec(spec)
    with patch.dict(sys.modules, {name: module}):
        spec.loader.exec_module(module)
    return module


class DirectEntryTests(unittest.TestCase):
    def prefix(self):
        tree = ast.parse(APP.read_bytes(), filename="app.py")
        first, gate = tree.body[:2]

        self.assertEqual(
            ast.dump(first),
            ast.dump(ast.parse("import sys").body[0]),
        )
        self.assertIs(type(gate), ast.If)
        self.assertEqual(
            ast.dump(gate.test),
            ast.dump(
                ast.parse(
                    "__name__ == '__main__'", mode="eval"
                ).body
            ),
        )
        self.assertEqual(gate.orelse, [])

        # Explicit allowlist of inert AST operations. Refuse execution
        # of any unexpected call, import, assignment or attribute.
        allowed = (
            ast.If, ast.Compare, ast.Name, ast.Load,
            ast.Eq, ast.NotEq, ast.Constant, ast.Expr,
            ast.Call, ast.Attribute, ast.Subscript,
            ast.Slice, ast.List, ast.Raise,
        )
        for node in ast.walk(gate):
            self.assertIsInstance(node, allowed)
            if isinstance(node, ast.Call):
                self.assertIs(type(node.func), ast.Name)
                self.assertIn(
                    node.func.id, ("print", "SystemExit")
                )
                self.assertEqual(node.keywords, [])
                self.assertTrue(
                    all(
                        type(arg) is ast.Constant
                        for arg in node.args
                    )
                )
            elif isinstance(node, ast.Attribute):
                self.assertEqual(
                    ast.dump(node),
                    ast.dump(
                        ast.parse("sys.argv", mode="eval").body
                    ),
                )
            elif isinstance(node, ast.Name):
                self.assertIn(
                    node.id,
                    ("__name__", "sys", "print", "SystemExit"),
                )

        self.assertEqual(
            ast.dump(gate.body[-1]),
            ast.dump(
                ast.parse("raise SystemExit(3)").body[0]
            ),
        )

        return compile(
            ast.Module(body=[first, gate], type_ignores=[]),
            "nz609-inert-entry-prefix",
            "exec",
        )

    def execute_prefix(self, args, module_name="__main__"):
        code = self.prefix()
        output = io.StringIO()
        imports = []
        fake_sys = types.SimpleNamespace(
            argv=["app.py", *args]
        )

        def restricted_import(
            name, globals=None, locals=None,
            fromlist=(), level=0,
        ):
            imports.append(name)
            if name != "sys" or level != 0:
                raise AssertionError("Unexpected import")
            return fake_sys

        namespace = {
            "__name__": module_name,
            "__builtins__": {
                "__import__": restricted_import,
                "print": builtins.print,
                "SystemExit": SystemExit,
            },
        }

        with redirect_stdout(output):
            if module_name == "__main__":
                with self.assertRaises(SystemExit) as stopped:
                    exec(code, namespace)
                self.assertEqual(stopped.exception.code, 3)
            else:
                exec(code, namespace)

        self.assertEqual(imports, ["sys"])
        return output.getvalue()

    def test_direct_absent_or_wrong_mode_denied(self):
        for args in (
            [],
            ["--start"],
            ["--ready"],
            ["--check-ready-only", "VERIFIED"],
            ["--check-ready-only", "--force"],
        ):
            with self.subTest(args=args):
                output = self.execute_prefix(args)
                self.assertTrue(
                    output.startswith("HOLD_CURRENT_START\n")
                )
                self.assertIn(
                    "Intrare directa refuzata", output
                )
                self.assertNotIn("READY_ONLY: dovada", output)

    def test_explicit_check_without_proof_denied(self):
        output = self.execute_prefix(["--check-ready-only"])
        self.assertTrue(
            output.startswith("HOLD_CURRENT_START\n")
        )
        self.assertIn("dovada independenta necalificata", output)
        self.assertIn("Niciun profil accesat", output)

    def test_environment_cannot_grant_start(self):
        with patch.dict(
            "os.environ",
            {
                "NAZERA_SESSION_POLICY": "standard",
                "RSA_DATA": "synthetic-untrusted-profile",
                "NAZERA_READY": "1",
            },
        ):
            output = self.execute_prefix(["--check-ready-only"])
            self.assertTrue(
                output.startswith("HOLD_CURRENT_START\n")
            )

    def test_historical_import_prefix_not_intercepted(self):
        self.assertEqual(
            self.execute_prefix([], module_name="app"), ""
        )

    def test_batch_has_only_explicit_check_entry(self):
        lines = [
            line.strip()
            for line in START.read_text(
                encoding="utf-8"
            ).splitlines()
            if line.strip()
        ]
        launches = [
            line for line in lines
            if line.startswith("%appPython% ")
        ]
        self.assertEqual(
            launches,
            [
                "%appPython% -I -S -B -X utf8 "
                "app.py --check-ready-only"
            ],
        )
        text = "\n".join(lines)
        self.assertNotIn("from identity import", text)
        self.assertNotIn("for /f", text.lower())
        self.assertIn(
            'set "checkExit=%errorlevel%"', lines
        )
        self.assertEqual(lines[-1], "exit /b %checkExit%")


class SyntheticPreflightTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.policy = load_policy()
        cls.observation = cls.policy.FixtureObservation

    def complete_fixture(self):
        return self.policy.CurrentStartFixture(
            **{
                field.name: self.observation.VERIFIED
                for field in fields(
                    self.policy.CurrentStartFixture
                )
            }
        )

    def assert_hold(self, fixture):
        result = self.policy.current_start_preflight(fixture)
        self.assertIs(
            type(result), self.policy.CurrentStartDecision
        )
        self.assertEqual(result.state, "HOLD_CURRENT_START")
        self.assertIs(result.operational_authority, False)
        self.assertIs(result.synthetic_only, True)

    def test_absent_wrong_type_and_raw_mapping_denied(self):
        self.assert_hold(None)
        self.assert_hold(True)
        self.assert_hold("READY_ONLY")
        self.assert_hold(
            {
                field.name: True
                for field in fields(
                    self.policy.CurrentStartFixture
                )
            }
        )

    def test_every_false_and_unknown_observation_denied(self):
        fixture = self.complete_fixture()
        for field in fields(fixture):
            for value in (
                self.observation.FALSE,
                self.observation.UNKNOWN,
            ):
                with self.subTest(
                    field=field.name, value=value
                ):
                    self.assert_hold(
                        replace(
                            fixture, **{field.name: value}
                        )
                    )

    def test_every_non_exact_observation_denied(self):
        fixture = self.complete_fixture()
        for field in fields(fixture):
            for value in (True, 1, "VERIFIED", None):
                with self.subTest(
                    field=field.name, value=value
                ):
                    self.assert_hold(
                        replace(
                            fixture, **{field.name: value}
                        )
                    )

    def test_fixture_subclass_denied(self):
        class Derived(self.policy.CurrentStartFixture):
            pass

        fixture = Derived(
            **{
                field.name: self.observation.VERIFIED
                for field in fields(
                    self.policy.CurrentStartFixture
                )
            }
        )
        self.assert_hold(fixture)

    def test_incomplete_instance_denied(self):
        fixture = object.__new__(
            self.policy.CurrentStartFixture
        )
        self.assert_hold(fixture)

    def test_exact_synthetic_ready_has_no_operational_effect(self):
        fixture = self.complete_fixture()
        with (
            patch.object(
                self.policy, "arm_offline_demo",
                side_effect=AssertionError("Historical arm"),
            ) as old_arm,
            patch.object(
                self.policy, "native_simulation_denied",
                side_effect=AssertionError("Native policy call"),
            ) as native,
            patch.object(
                builtins, "open",
                side_effect=AssertionError("Unexpected I/O"),
            ) as opened,
            patch.object(
                self.policy.os, "open",
                side_effect=AssertionError("Unexpected I/O"),
            ) as os_open,
            patch.object(
                self.policy.sys, "addaudithook",
                side_effect=AssertionError("Unexpected hook"),
            ) as hook,
        ):
            before = frozenset(sys.modules)
            result = self.policy.current_start_preflight(
                fixture
            )
            after = frozenset(sys.modules)

            self.assertEqual(result.state, "READY_ONLY")
            self.assertIs(
                result.operational_authority, False
            )
            self.assertIs(result.synthetic_only, True)
            self.assertEqual(before, after)

            old_arm.assert_not_called()
            native.assert_not_called()
            opened.assert_not_called()
            os_open.assert_not_called()
            hook.assert_not_called()

    def test_ready_does_not_cache_owner_or_expiry(self):
        fixture = self.complete_fixture()
        self.assertEqual(
            self.policy.current_start_preflight(
                fixture
            ).state,
            "READY_ONLY",
        )
        for name in (
            "owner_current", "profile_fresh", "lock_current",
            "stop_clear", "expiry_current", "consent_current",
        ):
            with self.subTest(observation=name):
                self.assert_hold(
                    replace(
                        fixture,
                        **{name: self.observation.UNKNOWN},
                    )
                )


if __name__ == "__main__":
    unittest.main()
