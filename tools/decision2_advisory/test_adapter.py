"""Synthetic REST shapes from Decisions API #choice, #score and #multiple-questions."""

import ast
from pathlib import Path
import unittest

from adapter import Advice, MemoryTransport, advise


REQUEST = {
    "model": "gemini-decision-2",
    "input": "Add 2 and 3.",
    "questions": {
        "intent": {
            "type": "choice", "instructions": "Classify the primary intent.",
            "criteria": {"calculate": "Compute a result.",
                         "explain": "Explain a concept or method.",
                         "other": "Neither or unclear."},
        },
        "difficulty": {
            "type": "score", "instructions": "Rate the task difficulty.",
            "criteria": ["Routine", "Multi-step", "Advanced"],
        },
    },
}


def reply():
    return {
        "answers": {
            "intent": {
                "type": "choice", "choice": "calculate",
                "probabilities": {"calculate": 0.9, "explain": 0.1, "other": 0},
                "confidence": 0.9,
            },
            "difficulty": {
                "type": "score", "score": 0.2,
                "legend": {"0": "Routine", "1": "Multi-step", "2": "Advanced"},
                "probabilities": {"0": 0.8, "1": 0.2, "2": 0},
                "confidence": 0.85,
            },
        },
        "usage": {"total_input_tokens": 100, "total_output_tokens": 0,
                  "input_tokens_by_modality": [{"modality": "text", "tokens": 100}],
                  "total_tokens": 100},
    }


def run_case(response):
    return advise("synthetic", REQUEST["input"], enabled=True,
                  transport=MemoryTransport(response))


class AdvisoryTests(unittest.TestCase):
    def test_disabled(self):
        mem = MemoryTransport(reply())
        for kwargs in ({}, {"enabled": 1}, {"enabled": "true"}):
            self.assertEqual(advise("synthetic", REQUEST["input"], transport=mem,
                                    **kwargs), Advice("disabled"))
        self.assertIsNone(mem.request)

    def test_no_transport(self):
        class External(MemoryTransport):
            def exchange(self, request):
                raise AssertionError
        for transport in (None, External(None), self.fail):
            self.assertEqual(advise("synthetic", REQUEST["input"], enabled=True,
                                    transport=transport), Advice("no_transport"))

    def test_allowlist(self):
        mem = MemoryTransport(reply())
        for source, text in [("private", REQUEST["input"]), ("public", REQUEST["input"]),
                             ([], ""), ("synthetic", None), ("public", "x" * 81),
                             ("synthetic", REQUEST["input"] + "\n"), ("public", {})]:
            self.assertEqual(advise(source, text, enabled=True, transport=mem),
                             Advice("unsupported"))
        self.assertIsNone(mem.request)
        self.assertEqual(advise("public", "What is a prime number?", enabled=True,
                                transport=mem).status, "advisory")

    def test_exact_request_and_one_shot(self):
        mem = MemoryTransport(reply())
        args = ("synthetic", REQUEST["input"])
        self.assertEqual(advise(*args, enabled=True, transport=mem),
                         Advice("advisory", "calculate", 0.2))
        self.assertEqual(mem.request, REQUEST)
        self.assertEqual(advise(*args, enabled=True, transport=mem), Advice("invalid"))

    def test_ambiguity(self):
        for votes, winner in [((0.5, 0.5, 0), "calculate"),
                              ((0.6, 0.4, 0), "calculate"), ((0, 0, 1), "other")]:
            data = reply()
            intent = data["answers"]["intent"]
            intent.update(choice=winner, confidence=max(votes),
                          probabilities=dict(zip(intent["probabilities"], votes)))
            self.assertEqual(run_case(data), Advice("abstain"))
        for changes in ({"confidence": 0.4},
                        {"score": 1, "probabilities": {"0": 0.5, "1": 0, "2": 0.5}}):
            data = reply()
            data["answers"]["difficulty"].update(changes)
            self.assertEqual(run_case(data), Advice("abstain"))

    def test_invalid_shapes(self):
        for data in (None, [], {}, {"answers": {}}, dict(reply(), extra=True)):
            self.assertEqual(run_case(data), Advice("invalid"))
        for path, bad in [
            ("answers.intent", []), ("answers.route", {}), ("answers.intent.type", "score"),
            ("answers.intent.choice", "explain"), ("answers.intent.choice", "unknown"),
            ("answers.intent.confidence", 0.8), ("answers.intent.probabilities.other", 0.1),
            ("answers.intent.probabilities.x", 0), ("answers.difficulty.type", "choice"),
            ("answers.difficulty.legend.1", "Changed"), ("answers.difficulty.legend", []),
            ("answers.difficulty.probabilities", {0: 1, 1: 0, 2: 0}),
            ("answers.difficulty.score", 1), ("answers.difficulty.score", False),
            ("usage.total_output_tokens", 1), ("usage.total_tokens", 99),
            ("usage.input_tokens_by_modality", []), ("usage.total_input_tokens", True),
        ]:
            with self.subTest(path=path):
                data = reply()
                obj = data
                *parents, field = path.split(".")
                for key in parents:
                    obj = obj[key]
                obj[field] = bad
                self.assertEqual(run_case(data), Advice("invalid"))

    def test_numeric_domains(self):
        for bad in (True, None, "1", -0.01, 1.01, float("nan"), float("inf"), 10**400):
            for name in ("intent", "difficulty"):
                for field in ("confidence", "probabilities"):
                    data = reply()
                    answer = data["answers"][name]
                    if field == "confidence":
                        answer[field] = bad
                    else:
                        answer[field][next(iter(answer[field]))] = bad
                    self.assertEqual(run_case(data), Advice("invalid"))

    def test_import_guard_and_negative_controls(self):
        def allowed(code):
            for node in ast.walk(ast.parse(code)):
                if isinstance(node, ast.Import):
                    return False
                if isinstance(node, ast.ImportFrom) and (
                        node.level or node.module not in ("dataclasses", "math")):
                    return False
                if isinstance(node, ast.Name) and node.id in {
                        "open", "__import__", "eval", "exec", "compile"}:
                    return False
            return True

        self.assertTrue(allowed(Path(__file__).with_name("adapter.py").read_text("utf8")))
        for code in ("import socket", "from engine import run", "open('file')",
                     "__import__('urllib')"):
            self.assertFalse(allowed(code))
