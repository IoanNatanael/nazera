"""Protocol oracles with independently assembled synthetic inputs; no provider."""
from dataclasses import FrozenInstanceError, replace
from hashlib import sha256
import json
import unittest

import decision2_advisory as d


# Independently specified REST request object (not derived from module constants).
TEXTS = {
    d.Example.SOFTWARE: "Write a small offline CSV validator with unit tests.",
    d.Example.ENGINEERING: "Calculate standard atmosphere density at three assumed altitudes.",
    d.Example.RESEARCH: "Organize two public article metadata records into a bibliography.",
    d.Example.UNSUPPORTED: "Choose a favorite color.",
    d.Example.AMBIGUOUS: "Build a calculator and survey papers, with no primary deliverable.",
}
LEGEND = {
    "0": "One bounded routine task with clear inputs.",
    "1": "Several related steps and explicit verification.",
    "2": "Multiple uncertain dependencies or specialized validation.",
}


def request(example):
    return json.dumps({
        "model": "gemini-decision-2",
        "input": TEXTS[example],
        "questions": {
            "category": {"type": "choice",
                         "instructions": "Which broad category describes the primary deliverable?",
                         "criteria": {
                             "ENGINEERING": "An engineering calculation or design is the primary deliverable.",
                             "OTHER": "No single supported primary deliverable.",
                             "RESEARCH": "A literature or evidence synthesis is the primary deliverable.",
                             "SOFTWARE": "Software implementation or testing is the primary deliverable.",
                         }},
            "scope": {"type": "noul",
                      "instructions": "Does this example have exactly one supported primary goal?",
                      "criteria": {
                          "false_description": "Unsupported, unclear or competing primary goals.",
                          "true_description": "One primary software, engineering or research deliverable.",
                      }},
            "difficulty": {"type": "score",
                           "instructions": "Rate the likely complexity of the described task.",
                           "criteria": list(LEGEND.values())},
        },
    }, ensure_ascii=True, sort_keys=True, separators=(",", ":")).encode()


def response(category="ENGINEERING", level=1):
    probs = {"ENGINEERING": .003, "SOFTWARE": .004, "RESEARCH": .002, "OTHER": .001}
    probs[category] = .99
    # Use the same rounded mass (.999) for each possible winning category.
    others = sorted(set(probs) - {category})
    for key, p in zip(others, (.004, .003, .002)):
        probs[key] = p
    if level == 1:
        levels, score, confidence = {"0": .03, "1": .83, "2": .15}, 1.12, .73
    elif level == 0:
        levels, score, confidence = {"0": .95, "1": .04, "2": .01}, .06, .94
    else:
        levels, score, confidence = {"0": .01, "1": .04, "2": .95}, 1.94, .94
    return {
        "answers": {
            "category": {"type": "choice", "choice": category, "probabilities": probs,
                         "confidence": .99},
            "scope": {"type": "noul", "noul": .997, "confidence": .997},
            "difficulty": {"type": "score", "score": score, "legend": dict(LEGEND),
                           "probabilities": levels, "confidence": confidence},
        },
        "usage": {"total_input_tokens": 324, "total_output_tokens": 0, "total_tokens": 324,
                  "input_tokens_by_modality": [{"modality": "text", "tokens": 324}]},
    }


def raw(obj):
    return json.dumps(obj, separators=(",", ":"), allow_nan=True).encode()


def approval(example, wire, upper=512):
    return d.FixtureApproval("DECISION2_FIXED_SYNTHETIC_V1", example,
                             sha256(request(example)).hexdigest(), wire,
                             sha256(wire).hexdigest(), upper)


def run(example, obj, upper=512):
    wire = obj if type(obj) is bytes else raw(obj)
    return d.advise(example, approval(example, wire, upper), fixture_enabled=True)


class Decision2AdvisoryTests(unittest.TestCase):
    def assert_hold(self, result, reason=None):
        self.assertIs(type(result), d.Hold)
        self.assertEqual(result.status, "HOLD")
        if reason is not None:
            self.assertEqual(result.reason, reason)
        self.assertTrue(result.synthetic)
        self.assertFalse(result.operational_authority)
        self.assertEqual(result.actual_eligibility, "UNKNOWN")
        self.assertEqual(result.actual_usage, "UNKNOWN")
        self.assertFalse(hasattr(result, "category"))

    def test_01_default_denied_and_no_private_text(self):
        example = d.Example.ENGINEERING
        a = approval(example, raw(response()))
        self.assertIsNone(d.build_request(example))
        self.assert_hold(d.advise(example, a), "DISABLED")
        self.assert_hold(d.advise(example, a, fixture_enabled=1), "DISABLED")
        for value in (None, "ENGINEERING", example.value, "private draft", b"key", {}, 1):
            self.assertIsNone(d.build_request(value, fixture_enabled=True))
            self.assert_hold(d.advise(value, a, fixture_enabled=True), "FIXTURE_REQUIRED")
        self.assert_hold(d.advise(example, None, fixture_enabled=True), "FIXTURE_REQUIRED")
        with self.assertRaises(FrozenInstanceError):
            a.input_upper = 999

    def test_02_canonical_rest_request_and_exact_pins(self):
        expected_hashes = (
            "54eafd7fed1c34f2fea3d2c8d6da7e41027c0bd41ec180d1d8801760f1c9bca8",
            "a46b9c637d9f71a74ed23bc62ba086e1b8c4de8524a3e52d0c120e3f46d77b53",
            "66f8baed2a1c0d90529dc20eca5837062d83bea0c5fdeb65c54247ea5e4b8341",
            "1d7e49dd277d17f19682faf38deb4b283e60ef691166b4dd9e1966a5bccc2c54",
            "e6fd52d0a2b81afd2d17480733971e6596fce25a36fd8d8966fda1c47c6e4e66",
        )
        for example, pin in zip(d.Example, expected_hashes):
            with self.subTest(example=example.name):
                body = d.build_request(example, fixture_enabled=True)
                self.assertEqual(body, request(example))
                self.assertEqual(sha256(body).hexdigest(), pin)
                self.assertLessEqual(len(body), 2048)
                self.assertEqual(set(json.loads(body)), {"model", "input", "questions"})

    def test_03_three_typed_recommendations_and_rounded_documented_shape(self):
        cases = ((d.Example.SOFTWARE, 0, d.Difficulty.LOW),
                 (d.Example.ENGINEERING, 1, d.Difficulty.MEDIUM),
                 (d.Example.RESEARCH, 2, d.Difficulty.HIGH))
        for example, level, difficulty in cases:
            wire = raw(response(example.name, level))
            result = run(example, wire)
            self.assertIs(type(result), d.Recommendation)
            self.assertIs(result.category, d.Category[example.name])
            self.assertIs(result.difficulty, difficulty)
            self.assertEqual(result.fixture_input_tokens, 324)
            self.assertEqual(result.status, "SYNTHETIC_RECOMMENDATION")
            self.assertTrue(result.synthetic)
            self.assertFalse(result.operational_authority)
            self.assertEqual(result.actual_eligibility, "UNKNOWN")
            self.assertEqual(result.actual_usage, "UNKNOWN")
            self.assertFalse(hasattr(result, "route"))
            with self.assertRaises(FrozenInstanceError):
                result.category = d.Category.RESEARCH
            print("FIXTURE", example.name, len(request(example)), sha256(request(example)).hexdigest(),
                  len(wire), sha256(wire).hexdigest(), result.category.value, result.difficulty.value)

    def test_04_scope_unsupported_and_category_mismatch(self):
        for example in (d.Example.UNSUPPORTED, d.Example.AMBIGUOUS):
            self.assert_hold(run(example, response()), "OUT_OF_SCOPE")
        obj = response()
        obj["answers"]["scope"].update(noul=0, confidence=1)
        self.assert_hold(run(d.Example.ENGINEERING, obj), "OUT_OF_SCOPE")
        self.assert_hold(run(d.Example.ENGINEERING, response("OTHER")), "OUT_OF_SCOPE")
        self.assert_hold(run(d.Example.ENGINEERING, response("SOFTWARE")), "CATEGORY_MISMATCH")

    def test_05_low_confidence_and_lexical_tie(self):
        obj = response()
        obj["answers"]["category"].update(choice="ENGINEERING", confidence=.49,
            probabilities={"SOFTWARE": .49, "ENGINEERING": .49, "OTHER": .01, "RESEARCH": .01})
        self.assert_hold(run(d.Example.ENGINEERING, obj), "AMBIGUOUS")
        obj["answers"]["category"]["choice"] = "SOFTWARE"
        self.assert_hold(run(d.Example.ENGINEERING, obj), "INVALID_FIXTURE")
        obj = response()
        obj["answers"]["difficulty"]["confidence"] = .5
        self.assert_hold(run(d.Example.ENGINEERING, obj), "AMBIGUOUS")
        obj = response()
        obj["answers"]["difficulty"].update(score=1, confidence=.9,
                                              probabilities={"0": .5, "1": 0, "2": .5})
        self.assert_hold(run(d.Example.ENGINEERING, obj), "AMBIGUOUS")
        obj = response()
        obj["answers"]["scope"].update(noul=.89, confidence=.89)
        self.assert_hold(run(d.Example.ENGINEERING, obj), "OUT_OF_SCOPE")

    def test_06_bad_distributions_confidence_and_winner(self):
        changes = (
            ("category", "probabilities", {"ENGINEERING": .99, "SOFTWARE": .03, "OTHER": 0, "RESEARCH": 0}),
            ("category", "probabilities", {"ENGINEERING": .9, "SOFTWARE": 0, "OTHER": 0, "RESEARCH": 0}),
            ("category", "confidence", .5),
            ("scope", "confidence", .5),
            ("category", "choice", "RESEARCH"),
            ("scope", "noul", True),
            ("category", "confidence", False),
            ("scope", "noul", 1.01),
            ("scope", "noul", -0.01),
            ("difficulty", "confidence", "0.9"),
            ("difficulty", "confidence", 1.01),
            ("difficulty", "score", 1.1501),
            ("difficulty", "score", True),
        )
        for question, key, value in changes:
            obj = response()
            obj["answers"][question][key] = value
            with self.subTest(question=question, key=key, value=value):
                self.assert_hold(run(d.Example.ENGINEERING, obj), "INVALID_FIXTURE")

    def test_07_exact_question_option_type_legend_and_no_invented_identity(self):
        cases = []
        obj = response(); obj["answers"]["extra"] = obj["answers"]["scope"]; cases.append(obj)
        obj = response(); del obj["answers"]["scope"]; cases.append(obj)
        obj = response(); obj["answers"]["scope"]["type"] = "choice"; cases.append(obj)
        obj = response(); obj["answers"]["category"]["probabilities"]["extra"] = 0; cases.append(obj)
        obj = response(); del obj["answers"]["category"]["probabilities"]["OTHER"]; cases.append(obj)
        obj = response(); obj["answers"]["difficulty"]["legend"]["1"] = "changed"; cases.append(obj)
        obj = response(); obj["answers"]["difficulty"]["probabilities"]["3"] = 0; cases.append(obj)
        obj = response(); obj["modelVersion"] = "gemini-decision-2"; cases.append(obj)
        obj = response(); obj["id"] = "fabricated"; cases.append(obj)
        cases.append({"error": {"code": "safety", "message": "blocked"}})
        for obj in cases:
            with self.subTest(obj=obj):
                self.assert_hold(run(d.Example.ENGINEERING, obj), "INVALID_FIXTURE")

    def test_08_strict_utf8_json_size_depth_duplicate_and_nonfinite(self):
        good = raw(response())
        cases = (b"", b"\xff", b"\xef\xbb\xbf"+good, good+b"{}",
                 b" "*4097, b"["*40+b"0"+b"]"*40,
                 good.replace(b'"noul":0.997', b'"noul":0.997,"noul":0.997'),
                 good.replace(b'"noul":0.997', b'"noul":NaN'),
                 good.replace(b'"noul":0.997', b'"noul":Infinity'),
                 good.replace(b'"noul":0.997', b'"noul":1e99999'),
                 good.replace(b'"noul":0.997', b'"noul":-1e-99999'),
                 good.replace(b'"noul":0.997', b'"noul":"0.997"'),
                 good.replace(b'"noul":0.997', b'"noul":1.00000000000000000001'),
                 b'{"answers":{},"answers":{},"usage":{}}')
        for bad in cases:
            self.assertNotEqual(bad, good)
            self.assert_hold(run(d.Example.ENGINEERING, bad), "INVALID_FIXTURE")

    def test_09_usage_coherence_and_independent_upper(self):
        for key, bad in (("total_input_tokens", 0), ("total_input_tokens", True),
                         ("total_input_tokens", 324.0), ("total_output_tokens", False),
                         ("total_output_tokens", 1), ("total_tokens", 325),
                         ("total_tokens", True), ("input_tokens_by_modality", []),
                         ("input_tokens_by_modality", [{"modality": "image", "tokens": 324}]),
                         ("input_tokens_by_modality", [{"modality": "text", "tokens": 323}]),
                         ("input_tokens_by_modality", [{"modality": "text", "tokens": True}]),
                         ("input_tokens_by_modality", [{"modality": "text", "tokens": 162}]*2)):
            obj = response()
            obj["usage"][key] = bad
            with self.subTest(key=key, bad=bad):
                self.assert_hold(run(d.Example.ENGINEERING, obj), "INVALID_FIXTURE")
        for upper in (323, True, 0, 4097, 512.0):
            self.assert_hold(run(d.Example.ENGINEERING, response(), upper), "INVALID_FIXTURE")
        self.assertIs(type(run(d.Example.ENGINEERING, response(), 324)), d.Recommendation)

    def test_10_independent_approval_and_exact_response_bytes(self):
        example = d.Example.ENGINEERING
        a = approval(example, raw(response()))
        cases = (replace(a, scope="LIVE"), replace(a, example=d.Example.RESEARCH),
                 replace(a, request_sha256="0"*64), replace(a, response_sha256="0"*64),
                 replace(a, response=a.response+b" "), replace(a, response=bytearray(a.response)),
                 replace(a, request_sha256=a.request_sha256.upper()))
        for bad in cases:
            self.assert_hold(d.advise(example, bad, fixture_enabled=True), "INVALID_FIXTURE")
        self.assert_hold(d.advise(d.Example.RESEARCH, a, fixture_enabled=True), "INVALID_FIXTURE")

    def test_11_exact_rounding_boundaries_and_full_noul_range(self):
        obj = response()
        obj["answers"]["scope"].update(noul=1, confidence=1)
        obj["answers"]["category"].update(confidence=.95,
            probabilities={"ENGINEERING": .95, "SOFTWARE": .03, "OTHER": .02, "RESEARCH": .01})
        # Mass exactly 1.01 accepted. Above 1.01 not accepted.
        self.assertIs(type(run(d.Example.ENGINEERING, obj)), d.Recommendation)
        obj["answers"]["category"]["probabilities"]["RESEARCH"] = .0101
        self.assert_hold(run(d.Example.ENGINEERING, obj), "INVALID_FIXTURE")
        obj = response()
        obj["answers"]["difficulty"]["score"] = 1.11
        self.assertIs(type(run(d.Example.ENGINEERING, obj)), d.Recommendation)
        obj["answers"]["difficulty"]["score"] = 1.1099
        self.assert_hold(run(d.Example.ENGINEERING, obj), "INVALID_FIXTURE")

    def test_12_response_cannot_supply_new_request_or_operational_metadata(self):
        example = d.Example.ENGINEERING
        obj = response()
        obj["answers"]["category"]["route"] = "gemini:real"
        self.assert_hold(run(example, obj), "INVALID_FIXTURE")
        obj = response(); obj["usage"]["grant"] = 1
        self.assert_hold(run(example, obj), "INVALID_FIXTURE")
        obj = response(); obj["answers"]["difficulty"]["legend"]["0"] = "private content"
        self.assert_hold(run(example, obj), "INVALID_FIXTURE")
        # No fallback: repeating evaluation of immutable bytes is pure, not a call.
        a = approval(example, raw(response()))
        self.assertEqual(d.advise(example, a, fixture_enabled=True),
                         d.advise(example, a, fixture_enabled=True))
