"""M191: canonical mission obligations vs NEXUS-injected execution prose.

All model responses are scripted, never network inference. Uses disposable
AML/checkpoint roots, real ZIP inspection and existing deterministic verifier.
"""
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
import zipfile

from nexus_mission_provenance import mission_requirement_source, mission_requirement_digest
from nexus_local_agent import mission_required_tools, run_ollama_local_agent
from nexus_aml_bridge import NexusAMLController, MissionContractAdapter, verify_local_agent_outcome
from test_local_agent_mission import MissionOllama

INERT = "Explică pe scurt principiul reglării cu reacție negativă."
GITHUB_RULE = (
    "\n\n[NEXUS GITHUB DELIVERY RULE]: Dacă livrezi fișiere sau documente, "
    "oferă arhivă .zip sau fișiere descărcabile cu SHA-256; nu inventa artefacte."
)


def temp_workspace():
    return tempfile.TemporaryDirectory(dir=Path(__file__).resolve().parent)


def adapted(source):
    return MissionContractAdapter.adapt_local_nexus_prompt(
        source + GITHUB_RULE, sandbox="workspace-write",
    )


class RequirementProvenanceTests(unittest.TestCase):
    def test_inert_original_excludes_delivery_wrapper(self):
        full = adapted(INERT)
        self.assertIn("zip_inspect", mission_required_tools(full))  # M190 bug reproduction
        self.assertEqual(mission_requirement_source(full, INERT), INERT)
        self.assertEqual(mission_required_tools(mission_requirement_source(full, INERT)), set())
        self.assertEqual(mission_requirement_digest(INERT), hashlib.sha256(INERT.encode()).hexdigest())
        trailing = INERT + "\n  \n" + GITHUB_RULE
        self.assertEqual(mission_requirement_source(trailing, INERT + "\n  "), INERT)

    def test_genuine_archive_hash_extract_and_test_are_preserved(self):
        original = "Inspect ZIP archive sample.zip, verify SHA-256, extract the archive and run test_sample."
        required = mission_required_tools(mission_requirement_source(adapted(original), original))
        self.assertEqual(required, {"zip_inspect", "zip_extract", "sha256_file", "run_tests"})

    def test_missing_and_mismatched_canonical_origin_block(self):
        full = adapted(INERT)
        for shown, origin, reason in (
            (full, None, "MISSION_REQUIREMENTS_PROVENANCE_MISSING"),
            (full, "Unrelated task", "MISSION_REQUIREMENTS_PROVENANCE_MISMATCH"),
            (INERT + "\nInferred extra archive work", INERT, "MISSION_REQUIREMENTS_PROVENANCE_MISMATCH"),
            (INERT, "", "MISSION_REQUIREMENTS_PROVENANCE_MISSING"),
        ):
            with self.subTest(origin=origin):
                with self.assertRaisesRegex(ValueError, reason):
                    mission_requirement_source(shown, origin)
        self.assertEqual(mission_requirement_source(INERT), INERT)

    def test_direct_local_runner_missing_origin_blocks_before_model(self):
        with temp_workspace() as tmp:
            model = MissionOllama([{"tool": "done", "summary": "bad", "status": "COMPLETED"}])
            result = run_ollama_local_agent(
                adapted(INERT), workspace=tmp, sandbox="workspace-write",
                mission_execution=True, max_mission_steps=20, opener=model,
            )
            self.assertEqual(result["state"], "BLOCKED")
            self.assertEqual(result["error"], "MISSION_REQUIREMENTS_PROVENANCE_MISSING")
            self.assertEqual(model.requests, [])

    def test_aml_inert_actual_runner_with_wrapper_completes(self):
        with temp_workspace() as tmp:
            root = Path(tmp)
            model = MissionOllama([{"tool": "done",
                                   "summary": "Feedback compares measured output with a reference and corrects error.",
                                   "status": "COMPLETED"}])
            ctrl = NexusAMLController(aml_root=root / "aml")
            def runner(prompt, **kwargs):
                return run_ollama_local_agent(prompt, opener=model, **kwargs)
            result = ctrl.run_supervised_local_mission(
                mission_id="M-191-INERT", prompt=INERT + GITHUB_RULE,
                evidence_prompt=INERT, workspace=tmp, sandbox="workspace-write",
                local_agent_runner=runner, mission_execution=True,
                max_mission_steps=20,
            )
            self.assertTrue(result["ok"], result.get("error"))
            self.assertEqual(result["required_mission_tools"], [])
            self.assertEqual(result["aml_verification"].checks["required_mission_tools"], [])
            self.assertEqual(result["mission_requirements_sha256"], mission_requirement_digest(INERT))
            self.assertEqual(len(model.requests), 1)
            self.assertEqual(result["aml_checkpoint"].preconditions["mission_requirements_sha256"],
                             mission_requirement_digest(INERT))

    def test_archive_mandate_must_have_valid_zip_inspection_evidence(self):
        source = "Inspect ZIP archive sample.zip and report its entries."
        with temp_workspace() as tmp:
            root = Path(tmp)
            with zipfile.ZipFile(root / "sample.zip", "w") as archive:
                archive.writestr("report.txt", "fixture data\n")
            ctrl = NexusAMLController(aml_root=root / "aml")
            model = MissionOllama([
                {"tool": "zip_inspect", "path": "sample.zip"},
                {"tool": "done", "summary": "Archive contains report.txt.", "status": "COMPLETED"},
            ])
            def runner(prompt, **kwargs):
                return run_ollama_local_agent(prompt, opener=model, **kwargs)
            result = ctrl.run_supervised_local_mission(
                mission_id="M-191-ARCHIVE", prompt=source + GITHUB_RULE,
                evidence_prompt=source, workspace=tmp, sandbox="workspace-write",
                local_agent_runner=runner, mission_execution=True, max_mission_steps=20,
            )
            self.assertTrue(result["ok"], result.get("error"))
            self.assertEqual(result["required_mission_tools"], ["zip_inspect"])
            self.assertTrue(any(rec["tool"] == "zip_inspect" and rec["ok"]
                                for rec in result["evidence_records"]))
            synthetic_missing = dict(result, evidence_records=[], required_mission_tools=[],
                                     mission_execution=False)
            checked = verify_local_agent_outcome(
                result=synthetic_missing, expected_mission_tools={"zip_inspect"},
                expected_mission_digest=mission_requirement_digest(source),
            )
            self.assertFalse(checked.passed)
            self.assertIn("zip_inspect", checked.checks["missing_mission_tool_evidence"])

    def test_checkpoint_resume_conserves_effects_without_duplicate_write(self):
        source = "Scrie fișierul note.txt; apoi confirmă conținutul."
        wrapped = source + GITHUB_RULE
        with temp_workspace() as tmp:
            root = Path(tmp)
            ctrl = NexusAMLController(aml_root=root / "aml")
            first_model = MissionOllama([
                {"tool": "write_file", "path": "note.txt", "content": "first"},
                {"tool": "done", "summary": "Operator hold.", "status": "BLOCKED"},
            ])
            def first_runner(prompt, **kwargs):
                return run_ollama_local_agent(prompt, opener=first_model, **kwargs)
            first = ctrl.run_supervised_local_mission(
                mission_id="M-191-RESUME", prompt=wrapped, evidence_prompt=source,
                workspace=tmp, sandbox="workspace-write", local_agent_runner=first_runner,
                mission_execution=True, max_mission_steps=20,
            )
            self.assertFalse(first["ok"])
            self.assertEqual((root / "note.txt").read_text(), "first")
            checkpoint = first["aml_checkpoint"]
            self.assertEqual(checkpoint.preconditions["mission_requirements_sha256"],
                             mission_requirement_digest(source))
            (root / "note.txt").write_text("operator update")
            resumed_model = MissionOllama([
                {"tool": "write_file", "path": "note.txt", "content": "first"},
                {"tool": "done", "summary": "Done with existing evidence.", "status": "COMPLETED"},
            ])
            def resumed_runner(prompt, **kwargs):
                return run_ollama_local_agent(prompt, opener=resumed_model, **kwargs)
            second = ctrl.run_supervised_local_mission(
                mission_id="M-191-RESUME", prompt=wrapped, evidence_prompt=source,
                workspace=tmp, sandbox="workspace-write", local_agent_runner=resumed_runner,
                mission_execution=True, max_mission_steps=20,
                resume_checkpoint=checkpoint,
            )
            self.assertTrue(second["ok"], second.get("error"))
            self.assertEqual((root / "note.txt").read_text(), "operator update")
            self.assertEqual(second["mission_metrics"]["tool_calls"], 0)

    def test_mismatched_or_old_checkpoint_refused_without_runner(self):
        source = "Inspect archive sample.zip."
        with temp_workspace() as tmp:
            root = Path(tmp)
            ctrl = NexusAMLController(aml_root=root / "aml")
            calls = []
            def runner(prompt, **kwargs):
                calls.append(prompt)
                return {"ok": False, "state": "BLOCKED", "error": "Fixture hold",
                        "response": "", "evidence_records": [], "completed_steps": [],
                        "mission_execution": True, "required_mission_tools": ["zip_inspect"]}
            first = ctrl.run_supervised_local_mission(
                mission_id="M-191-HOLD", prompt=source + GITHUB_RULE, evidence_prompt=source,
                workspace=tmp, sandbox="workspace-write", local_agent_runner=runner,
                mission_execution=True,
            )
            self.assertEqual(len(calls), 1)
            checkpoint = first["aml_checkpoint"]
            before = len(ctrl.aml_store.list_checkpoints())
            for mismatched in ("Inspect no files.", None, "WRONG_MISSION"):
                # Old checkpoints lack new provenance. A changed mandate also
                # cannot inherit previous effects or evidence by accident.
                from dataclasses import replace
                if mismatched is None:
                    old = replace(checkpoint, preconditions={"sandbox": "workspace-write"})
                    req = source
                elif mismatched == "WRONG_MISSION":
                    old = replace(checkpoint, mission_id="M-OTHER")
                    req = source
                else:
                    old = checkpoint
                    req = mismatched
                result = ctrl.run_supervised_local_mission(
                    mission_id="M-191-HOLD", prompt=req + GITHUB_RULE,
                    evidence_prompt=req, workspace=tmp, sandbox="workspace-write",
                    local_agent_runner=runner, mission_execution=True,
                    resume_checkpoint=old,
                )
                self.assertEqual(result["state"], "BLOCKED")
                self.assertEqual(result["error"], "MISSION_REQUIREMENTS_RECOVERY_PROVENANCE_UNKNOWN")
                self.assertEqual(len(calls), 1)
                self.assertEqual(len(ctrl.aml_store.list_checkpoints()), before)

    def test_mission_execution_missing_digest_fails_closed(self):
        digest = mission_requirement_digest(INERT)
        missing_digest_result = {
            "ok": True,
            "state": "RESULT_READY",
            "response": "Done.",
            "evidence_records": [],
            "completed_steps": [],
            "mission_execution": True,
        }
        ver_missing = verify_local_agent_outcome(
            result=missing_digest_result,
            expected_mission_tools=set(),
            expected_mission_digest=digest,
        )
        self.assertFalse(ver_missing.passed)
        self.assertEqual(ver_missing.reason, "MISSION_REQUIREMENTS_PROVENANCE_MISSING")
        self.assertTrue(ver_missing.checks.get("mission_provenance_missing"))
        self.assertTrue(ver_missing.checks.get("mission_provenance_mismatch"))

        ver_mismatch = verify_local_agent_outcome(
            result=dict(missing_digest_result, mission_requirements_sha256="0" * 64),
            expected_mission_tools=set(),
            expected_mission_digest=digest,
        )
        self.assertFalse(ver_mismatch.passed)
        self.assertEqual(ver_mismatch.reason, "MISSION_REQUIREMENTS_PROVENANCE_MISMATCH")

        for flag_variant in (
            {"mission_execution": False},
            {},
        ):
            runner_bypass = {
                "ok": True,
                "state": "RESULT_READY",
                "response": "Done.",
                "evidence_records": [],
                "completed_steps": [],
                **flag_variant,
            }
            ver_bypass = verify_local_agent_outcome(
                result=runner_bypass,
                expected_mission_tools=set(),
                expected_mission_digest=digest,
            )
            self.assertFalse(ver_bypass.passed)
            self.assertEqual(ver_bypass.reason, "MISSION_REQUIREMENTS_PROVENANCE_MISSING")
            self.assertTrue(ver_bypass.checks.get("mission_provenance_missing"))
            self.assertTrue(ver_bypass.checks.get("mission_provenance_mismatch"))

        ver_match = verify_local_agent_outcome(
            result={
                "ok": True,
                "state": "RESULT_READY",
                "response": "Done.",
                "evidence_records": [],
                "completed_steps": [],
                "mission_execution": False,
                "mission_requirements_sha256": digest,
            },
            expected_mission_tools=set(),
            expected_mission_digest=digest,
        )
        self.assertTrue(ver_match.passed)

        legacy_nonmission = {
            "ok": True,
            "state": "RESULT_READY",
            "response": "Legacy non-mission ok.",
            "evidence_records": [],
            "completed_steps": [],
        }
        ver_legacy = verify_local_agent_outcome(result=legacy_nonmission)
        self.assertTrue(ver_legacy.passed)


if __name__ == "__main__":
    unittest.main()
