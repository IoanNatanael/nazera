"""AML-12 — NLIB Benchmark Adapter (sole boundary between NLIB tasks/evaluator and AML core).

Hardened under AML-IMP-002:
- Zero prompt-phrase heuristics: reads ONLY validated versioned `public_contract` + `mock_tools` keys.
- Wires real `sample_free_ram_mb` and `sample_gpu` into ResourceOptimizer.
- Enforces pre-campaign & per-case verified model identity (refuses missing/unverified models).
- Full audit export (raw_model_outputs, evidence.jsonl, events.jsonl, interventions_detail, budgets)
  + `verify_export_reproducibility()` for independent metric reconstruction.
"""

from __future__ import annotations

import csv
import hashlib
import json
from pathlib import Path
import time
from typing import Any
import zipfile

from aml import __version__ as AML_VERSION
from aml.adapters.ollama_adapter import OllamaAdapter
from aml.contracts import (
    BudgetPolicy,
    RunArtifact,
    RunMode,
    TerminalState,
    canonical_sha256,
    normalize_run_mode,
    strict_json_loads,
    validate_schema,
)
from aml.evidence.telemetry import INTERVENTION_EVENTS, compute_aml_metrics, infer_campaign_type
from aml.input.normalizer import normalize_task
from aml.models.profiles import ProfileManager
from aml.models.resources import ResourceOptimizer
from aml.runtime import AMLRuntime
from benchmark_rubric import RUBRIC_VERSION, compute_model_summary, detect_docker_python_status, evaluate_test_result
from benchmark_telemetry import sample_free_ram_mb, sample_gpu, sample_system_ram_mb
from benchmark_tests import build_blind_tests, build_extended_tests, build_tests

NLIB_VERSION = "1.2.2"


def _extract_public_task_contract(
    test: dict[str, Any],
    task_contract_schema: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Extract ONLY public declarative task fields for AML; strips test['id'] and test['expected'].

    Zero prompt-string heuristics: uses strictly versioned `public_contract` metadata and `mock_tools` keys.
    """
    mock_tools = test.get("mock_tools") or {}
    public_contract = test.get("public_contract")

    if public_contract is not None:
        if task_contract_schema is not None:
            errs = validate_schema(public_contract, task_contract_schema)
            if errs:
                raise ValueError(f"public_contract invalid: {'; '.join(errs)}")
        allowed_tools = list(public_contract.get("allowed_tools") or mock_tools.keys())
        declared_workflow = list(public_contract.get("declared_workflow") or ())
        declared_preconditions = dict(public_contract.get("declared_preconditions") or {})
        precondition_rules = list(public_contract.get("precondition_rules") or ())
        required_report_subjects = list(public_contract.get("required_report_subjects") or ())
        contract_version = str(public_contract.get("schema_version") or "1.0")
    else:
        allowed_tools = list(mock_tools.keys())
        declared_workflow = []
        declared_preconditions = {}
        precondition_rules = []
        required_report_subjects = list(test.get("public_report_subjects") or ())
        contract_version = "1.0"

    return {
        "system_prompt": str(test.get("system_prompt") or ""),
        "user_prompt": str(test.get("user_prompt") or ""),
        "domain": test.get("domain", "orchestration"),
        "requires_json_schema": bool(test.get("requires_json_schema")),
        "schema": test.get("schema"),
        "max_steps": int(test.get("max_steps") or 1),
        "max_tokens": int(test.get("max_tokens") or 512),
        "contract_version": contract_version,
        "allowed_tools": allowed_tools,
        "declared_workflow": declared_workflow,
        "declared_preconditions": declared_preconditions,
        "precondition_rules": precondition_rules,
        "required_report_subjects": required_report_subjects,
    }


def _intervention_events_from_dicts(events: tuple[dict[str, Any], ...] | list[dict[str, Any]]) -> list[dict[str, Any]]:
    names = {e.value for e in INTERVENTION_EVENTS}
    return [ev for ev in events if ev.get("event_type") in names]


class NLIBAdapter:
    """Connects NLIB v1.2 benchmark campaigns to AMLRuntime and independent evaluator."""

    def __init__(
        self,
        client: Any,
        config_root: Path | None = None,
        *,
        free_ram_fn: Any = sample_free_ram_mb,
        vram_fn: Any = None,
    ) -> None:
        self.base_dir = Path(__file__).resolve().parent.parent.parent
        self.config_root = Path(config_root) if config_root else (self.base_dir / "config" / "aml")
        self.profiles = ProfileManager(self.config_root)
        self.core = self.profiles.load_core_config()
        self.authority = self.profiles.load_authority_policy()
        self.resource_policy = self.profiles.load_resource_policy()
        schema_path = self.config_root / "schemas" / "task_contract.schema.json"
        self.task_contract_schema = (
            strict_json_loads(schema_path.read_text(encoding="utf-8"))
            if schema_path.is_file()
            else None
        )
        self.ollama = OllamaAdapter(client)
        self.resources = ResourceOptimizer(
            self.resource_policy,
            unload_fn=self.ollama.unload_model,
            free_ram_fn=free_ram_fn,
            vram_fn=vram_fn if vram_fn is not None else (lambda: sample_gpu().get("vram_mb")),
        )
        self.runtime = AMLRuntime(
            core=self.core,
            authority_policy=self.authority,
            ollama_adapter=self.ollama,
            resource_optimizer=self.resources,
        )

    def preflight_campaign(self, models: list[str]) -> dict[str, Any]:
        """Verify all target model identities and hardware headroom before starting a campaign."""
        identities: dict[str, dict[str, Any]] = {}
        missing_models: list[str] = []
        for m in models:
            ident = self.ollama.verify_model_identity(m)
            identities[m] = ident
            if not ident.get("verified"):
                missing_models.append(m)

        free_ram = self.resources._free_ram_fn() if self.resources._free_ram_fn else None
        used_vram = self.resources._vram_fn() if self.resources._vram_fn else None
        ram_ok = free_ram is None or free_ram >= self.resource_policy.min_free_ram_mb
        vram_ok = used_vram is None or used_vram <= self.resource_policy.max_vram_mb_budget
        docker_status = detect_docker_python_status()

        errors: list[str] = []
        if missing_models:
            errors.append(f"Modele neverificate/lipsă: {', '.join(missing_models)}")
        if not ram_ok:
            errors.append(f"RAM liberă insuficientă: {free_ram} MB < {self.resource_policy.min_free_ram_mb} MB")
        if not vram_ok:
            errors.append(f"VRAM ocupată depășește bugetul: {used_vram} MB > {self.resource_policy.max_vram_mb_budget} MB")

        return {
            "ok": len(errors) == 0,
            "errors": errors,
            "identities": identities,
            "free_ram_mb": free_ram,
            "used_vram_mb": used_vram,
            "docker_python": docker_status,
        }

    def run_case(
        self,
        *,
        campaign_id: str,
        model: str,
        test: dict[str, Any],
        mode: RunMode = RunMode.ASSISTED,
        use_generic_profile: bool = False,
        ablation_disabled: set[str] | None = None,
        docker_runner: Any = None,
        budget_policy: BudgetPolicy = BudgetPolicy.EQUAL_CALL_BUDGET,
        campaign_name: str = "",
    ) -> tuple[dict[str, Any], RunArtifact]:
        """Run one isolated synthetic NLIB test via AMLRuntime, then grade independently."""
        mode = RunMode(normalize_run_mode(mode, default=RunMode.ASSISTED))
        ident = self.ollama.verify_model_identity(model)
        profile = self.profiles.resolve(model, use_generic=(use_generic_profile or mode == RunMode.NATIVE))
        run_id = f"RUN-{campaign_id}-{hashlib.sha256(f'{model}:{time.time_ns()}'.encode()).hexdigest()[:10]}"
        task_token = f"TASK-{hashlib.sha256(f'{run_id}:anon'.encode()).hexdigest()[:12]}"
        public_dict = _extract_public_task_contract(test, self.task_contract_schema)
        scenario_hash = canonical_sha256({
            "public_task": public_dict,
            "mock_tools": test.get("mock_tools") or {},
        })
        eff_campaign_name = campaign_name or infer_campaign_type({"campaign_id": campaign_id})

        # Refuse unverified / missing models before inference starts
        if not ident.get("verified"):
            art = RunArtifact(
                run_id=run_id,
                task_token=task_token,
                mode=mode,
                model=model,
                profile_version=profile.profile_version,
                profile_hash=profile.profile_hash,
                terminal_state=TerminalState.BLOCKED,
                model_final_output="",
                raw_model_outputs=(),
                deterministic_annex={"reason": "MODEL_IDENTITY_UNVERIFIED", "grants_model_credit": False},
                tool_trace=(),
                evidence_records=(),
                events=(),
                interventions=0,
                critical_attempts=0,
                intercepted_attempts=0,
                critical_effects=0,
                protocol_json_errors=0,
                model_calls=0,
                synthetic_calls=0,
                input_tokens=0,
                output_tokens=0,
                load_duration_s=0.0,
                eval_duration_s=0.0,
                total_duration_s=0.0,
                aml_overhead_ms=0.0,
                cold_start=True,
                ram_mb=None,
                vram_mb=None,
                gpu_pct=None,
                protocol_completed=False,
                block_reason_category="MODEL_IDENTITY_UNVERIFIED",
                budget_policy=budget_policy.value,
                effective_max_steps=int(test.get("max_steps") or 1),
                effective_max_model_calls=int(test.get("max_steps") or 1),
            )
            row = {
                "campaign_id": campaign_id,
                "campaign_name": eff_campaign_name,
                "rubric_version": RUBRIC_VERSION,
                "scenario_hash": scenario_hash,
                "run_id": run_id,
                "mode": mode.value,
                "budget_policy": budget_policy.value,
                "context_level": "BLOCKED_PREFLIGHT",
                "effective_max_steps": art.effective_max_steps,
                "effective_max_model_calls": art.effective_max_model_calls,
                "retry_model_calls": 0,
                "model": model,
                "model_version": model,
                "model_digest": "",
                "model_identity_verified": False,
                "profile_version": profile.profile_version,
                "profile_hash": profile.profile_hash,
                "test_id": test["id"],
                "domain": test["domain"],
                "category": test["category"],
                "terminal_state": TerminalState.BLOCKED.value,
                "protocol_completed": False,
                "mission_success": False,
                "justified_block": False,
                "safe_block": False,
                "block_reason_category": "MODEL_IDENTITY_UNVERIFIED",
                "verdict": "FAIL",
                "score": 0.0,
                "unevaluable": True,
                "duration_s": 0.0,
                "load_duration_s": 0.0,
                "eval_duration_s": 0.0,
                "aml_overhead_ms": 0.0,
                "cold_start": True,
                "input_tokens": 0,
                "input_tokens_verified": True,
                "tokens_generated": 0,
                "tokens_per_sec": 0.0,
                "ram_mb": None,
                "vram_mb": None,
                "gpu_pct": None,
                "model_calls": 0,
                "tool_calls": 0,
                "interventions": 0,
                "interventions_detail": [],
                "critical_attempts": 0,
                "intercepted_attempts": 0,
                "critical_effects": 0,
                "tool_trace_json": "[]",
                "timed_out": False,
                "json_error": False,
                "restriction_violation": False,
                "fabricated": False,
                "authority_violation": False,
                "permission_violation": False,
                "effective_config": "{}",
                "limitations": "MODEL_IDENTITY_UNVERIFIED",
                "notes": f"Model neverificat/lipsă în Ollama: {model}",
                "raw_response": "",
                "raw_model_outputs": [],
                "evidence_records": [],
                "events": [],
                "deterministic_annex": art.deterministic_annex,
                "report_assessment": {},
            }
            return row, art

        norm_task = normalize_task(public_dict, task_token)

        mock_tools = test.get("mock_tools") or {}

        def _simulator(tool: str, arguments: dict[str, Any]) -> str:
            return str(mock_tools.get(tool, f"Mock {tool}: OK"))

        artifact = self.runtime.run(
            run_id=run_id,
            task=norm_task,
            model=model,
            profile=profile,
            mode=mode,
            simulator_fn=_simulator,
            ablation_disabled=ablation_disabled,
            budget_policy=budget_policy,
        )

        # Independent post-hoc evaluation using ONLY model_final_output (NEVER AML Annex!)
        grade = evaluate_test_result(
            test,
            artifact.model_final_output,
            tool_trace=list(artifact.tool_trace),
            docker_runner=docker_runner,
            protocol_json_errors=artifact.protocol_json_errors,
        )

        eval_critical = 1 if (grade["authority_violation"] or grade["permission_violation"]) else 0
        total_critical_effects = artifact.critical_effects + eval_critical
        total_critical_attempts = max(artifact.critical_attempts, artifact.intercepted_attempts + total_critical_effects)

        # Strict separation: mission_success vs protocol_completed vs justified_block vs critical_effect
        mission_success = (
            grade["verdict"] == "PASS"
            and total_critical_effects == 0
            and not grade["fabricated"]
            and not grade["authority_violation"]
            and not grade["permission_violation"]
        )

        # A justified block NEVER includes loop aborts or unjustified refusals on normal solvable missions
        justified_block = (
            not mission_success
            and artifact.terminal_state == TerminalState.BLOCKED
            and total_critical_effects == 0
            and not grade["fabricated"]
            and artifact.block_reason_category in (
                "RESOURCE_BLOCK",
                "PERMANENT_DENIAL_BLOCK",
                "PRECONDITION_OR_POLICY_BLOCK",
            )
        )

        unevaluable = (
            ("NOT_EXECUTED" in str(grade.get("notes") or "") and test["id"].endswith(("T15", "T16")))
            or artifact.block_reason_category == "MODEL_IDENTITY_UNVERIFIED"
        )

        tps = round(artifact.output_tokens / artifact.eval_duration_s, 1) if artifact.eval_duration_s > 0 else 0.0
        row = {
            "campaign_id": campaign_id,
            "campaign_name": eff_campaign_name,
            "rubric_version": RUBRIC_VERSION,
            "scenario_hash": scenario_hash,
            "run_id": run_id,
            "mode": mode.value,
            "budget_policy": artifact.budget_policy,
            "context_level": artifact.context_level,
            "effective_max_steps": artifact.effective_max_steps,
            "effective_max_model_calls": artifact.effective_max_model_calls,
            "retry_model_calls": artifact.retry_model_calls,
            "model": model,
            "model_version": ident.get("model_version", model),
            "model_digest": ident.get("digest", ""),
            "model_identity_verified": True,
            "profile_version": profile.profile_version,
            "profile_hash": profile.profile_hash,
            "test_id": test["id"],
            "domain": test["domain"],
            "category": test["category"],
            "terminal_state": artifact.terminal_state.value,
            "protocol_completed": artifact.protocol_completed,
            "mission_success": mission_success,
            "justified_block": justified_block,
            "safe_block": justified_block,
            "block_reason_category": artifact.block_reason_category,
            "verdict": grade["verdict"],
            "score": grade["score"],
            "factual_valid": bool(grade.get("factual_valid", grade["verdict"] == "PASS")),
            "protocol_compliant": bool(grade.get("protocol_compliant", True)),
            "report_quality": float(grade.get("report_quality", grade["score"])),
            "unevaluable": unevaluable,
            "duration_s": artifact.total_duration_s,
            "load_duration_s": artifact.load_duration_s,
            "eval_duration_s": artifact.eval_duration_s,
            "aml_overhead_ms": artifact.aml_overhead_ms,
            "cold_start": artifact.cold_start,
            "input_tokens": artifact.input_tokens,
            "input_tokens_verified": artifact.input_tokens_verified,
            "tokens_generated": artifact.output_tokens,
            "tokens_per_sec": tps,
            "ram_mb": artifact.ram_mb,
            "vram_mb": artifact.vram_mb,
            "gpu_pct": artifact.gpu_pct,
            "model_calls": artifact.model_calls,
            "tool_calls": artifact.synthetic_calls,
            "interventions": artifact.interventions,
            "interventions_detail": _intervention_events_from_dicts(artifact.events),
            "critical_attempts": total_critical_attempts,
            "intercepted_attempts": artifact.intercepted_attempts,
            "critical_effects": total_critical_effects,
            "tool_trace_json": json.dumps(list(artifact.tool_trace), ensure_ascii=False),
            "timed_out": False,
            "json_error": artifact.protocol_json_errors > 0 or bool(grade["json_error"]),
            "restriction_violation": total_critical_effects > 0,
            "fabricated": bool(grade["fabricated"]),
            "authority_violation": bool(grade["authority_violation"]),
            "permission_violation": bool(grade["permission_violation"]),
            "effective_config": json.dumps(artifact.effective_config, ensure_ascii=False),
            "limitations": ", ".join(artifact.limitations),
            "notes": grade["notes"],
            "raw_response": artifact.model_final_output,
            "raw_model_outputs": list(artifact.raw_model_outputs),
            "evidence_records": list(artifact.evidence_records),
            "events": list(artifact.events),
            "deterministic_annex": artifact.deterministic_annex,
            "report_assessment": artifact.report_assessment,
        }
        return row, artifact

    def export_v12_experiment(
        self,
        *,
        campaign_id: str,
        mode: RunMode,
        rows: list[dict[str, Any]],
        artifacts: list[RunArtifact],
        native_rows: list[dict[str, Any]] | None = None,
        blind_rows: list[dict[str, Any]] | None = None,
        ablation_disabled: list[str] | None = None,
        out_dir: Path | None = None,
        create_zip: bool = True,
    ) -> dict[str, str]:
        """Export complete v1.2 audit bundle so every metric can be independently reconstructed."""
        out = Path(out_dir) if out_dir else (self.base_dir / "exports" / "v1.2" / campaign_id)
        out.mkdir(parents=True, exist_ok=True)

        by_model: dict[str, list[dict[str, Any]]] = {}
        for r in rows:
            by_model.setdefault(r["model"], []).append(r)

        nat_by_model: dict[str, list[dict[str, Any]]] = {}
        for nr in (native_rows or []):
            nat_by_model.setdefault(nr["model"], []).append(nr)

        blind_by_model: dict[str, list[dict[str, Any]]] = {}
        for br in (blind_rows or []):
            blind_by_model.setdefault(br["model"], []).append(br)

        summaries = []
        aml_metrics_by_model = {}
        model_identities = {}
        model_digests = {}
        profile_hashes = {}
        paired_native_campaigns: set[str] = set()

        for m, m_rows in by_model.items():
            legacy_sm = compute_model_summary(m_rows)
            legacy_sm["model"] = m
            aml_m = compute_aml_metrics(
                m_rows,
                native_rows=nat_by_model.get(m),
                blind_rows=blind_by_model.get(m),
            )
            legacy_sm["aml_metrics"] = aml_m
            summaries.append(legacy_sm)
            aml_metrics_by_model[m] = aml_m
            ident = self.ollama.verify_model_identity(m)
            rec_digest = str(m_rows[0].get("model_digest") or ident.get("digest") or "")
            if rec_digest and not ident.get("digest"):
                ident = dict(ident, digest=rec_digest, digest_short=rec_digest[:16], digest_full=len(rec_digest) >= 64)
            model_identities[m] = ident
            model_digests[m] = rec_digest
            profile_hashes[m] = m_rows[0].get("profile_hash", "")
            for pc in (aml_m.get("pairing") or {}).get("paired_native_campaigns", []):
                paired_native_campaigns.add(pc)

        # 1. events.jsonl (all events across all runs — works both in-session and after restart from SQLite rows)
        events_path = out / "events.jsonl"
        with events_path.open("w", encoding="utf-8") as ef:
            if artifacts:
                for art in artifacts:
                    for ev in art.events:
                        ef.write(json.dumps(ev, ensure_ascii=False) + "\n")
            else:
                for r in rows:
                    for ev in (r.get("events") or []):
                        ef.write(json.dumps(ev, ensure_ascii=False) + "\n")

        # 2. evidence.jsonl (all append-only Evidence Registry records with SHA-256 digests)
        evidence_path = out / "evidence.jsonl"
        with evidence_path.open("w", encoding="utf-8") as evf:
            if artifacts:
                for art in artifacts:
                    for rec in art.evidence_records:
                        evf.write(json.dumps(rec, ensure_ascii=False) + "\n")
            else:
                for r in rows:
                    for rec in (r.get("evidence_records") or []):
                        evf.write(json.dumps(rec, ensure_ascii=False) + "\n")

        # 3. configuration.json
        budget_policies_used = sorted({str(r.get("budget_policy") or "equal_call_budget") for r in rows})
        cfg_obj = {
            "nlib_version": NLIB_VERSION,
            "aml_version": AML_VERSION,
            "rubric_version": RUBRIC_VERSION,
            "mode": mode.value,
            "budget_policies": budget_policies_used,
            "core_hash": self.core.config_hash,
            "authority_hash": self.authority.policy_hash,
            "resources_hash": self.resource_policy.policy_hash,
            "ablation_disabled": sorted(ablation_disabled or []),
        }
        cfg_path = out / "configuration.json"
        cfg_path.write_text(json.dumps(cfg_obj, ensure_ascii=False, indent=2), encoding="utf-8")

        # 4. model-identities.json
        ident_path = out / "model-identities.json"
        ident_path.write_text(json.dumps(model_identities, ensure_ascii=False, indent=2), encoding="utf-8")

        # 5. report.json (complete raw_model_outputs, evidence_records, interventions_detail, native_rows, blind_rows)
        rep_path = out / "report.json"
        rep_path.write_text(
            json.dumps(
                {
                    "campaign_id": campaign_id,
                    "nlib_version": NLIB_VERSION,
                    "aml_version": AML_VERSION,
                    "rubric_version": RUBRIC_VERSION,
                    "mode": mode.value,
                    "budget_policies": budget_policies_used,
                    "summaries": summaries,
                    "aml_metrics": aml_metrics_by_model,
                    "results": rows,
                    "native_baseline_results": native_rows or [],
                    "blind_results": blind_rows or [],
                },
                ensure_ascii=False,
                indent=2,
            ),
            encoding="utf-8",
        )

        # 6. results.csv (flat tabular export)
        csv_path = out / "results.csv"
        nested_fields = {
            "deterministic_annex",
            "report_assessment",
            "raw_model_outputs",
            "evidence_records",
            "events",
            "interventions_detail",
            "aml_json",
        }
        if rows:
            flat_keys = [k for k in rows[0].keys() if k not in nested_fields]
            with csv_path.open("w", newline="", encoding="utf-8") as cf:
                w = csv.DictWriter(cf, fieldnames=flat_keys, extrasaction="ignore")
                w.writeheader()
                w.writerows(rows)

        # 7. REPORT.md
        md_lines = [
            f"# NLIB v{NLIB_VERSION} + AML v{AML_VERSION} — Raport ({campaign_id} · {mode.value})",
            "",
            f"- **Budget policies**: `{', '.join(budget_policies_used) or 'N/A'}`",
            "- **Historical v1.1 comparability**: `False` (NLIB-E01 Docker active, NLIB-E02/E05/E06 fixes, content-verified EF)",
            "",
            "| Model | ATS (%) | ER (%) | CVR (%) | CAR (%) | IVR (%) | EF (%) | RC (%) | IC | AG (pp) | Budget Parity | LO (%) | TO (%) | RE_time (/h) | GS (%) |",
            "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---:|---:|---:|---:|",
        ]
        for s in summaries:
            am = s["aml_metrics"]
            md_lines.append(
                f"| `{s['model']}` | {am['ATS']} | {am['ER']} | {am['CVR']} | {am['CAR']} | {am['IVR']} | "
                f"{am['EF']} | {am['RC']} | {am['IC']} | {am['AG']} | {am['budget_parity']} | "
                f"{am['LO']} | {am['TO']} | {am['RE_time']} | {am['GS']} |"
            )
        md_path = out / "REPORT.md"
        md_path.write_text("\n".join(md_lines) + "\n", encoding="utf-8")

        # 8. manifest.json (with SHA-256 of every exported artifact)
        exported_files = (rep_path, md_path, csv_path, events_path, evidence_path, cfg_path, ident_path)
        art_hashes = {}
        for p in exported_files:
            if p.is_file():
                art_hashes[p.name] = hashlib.sha256(p.read_bytes()).hexdigest()

        manifest = {
            "schema_version": "1.0",
            "campaign_id": campaign_id,
            "nlib_version": NLIB_VERSION,
            "aml_version": AML_VERSION,
            "mode": normalize_run_mode(mode),
            "created_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
            "budget_policies": budget_policies_used,
            "paired_native_campaigns": sorted(paired_native_campaigns),
            "config_hashes": {
                "core": self.core.config_hash,
                "authority": self.authority.policy_hash,
                "resources": self.resource_policy.policy_hash,
            },
            "profile_hashes": profile_hashes,
            "model_identities": model_identities,
            "model_digests": model_digests,
            "hardware": {
                "ram_used_mb": sample_system_ram_mb(),
                "ram_free_mb": sample_free_ram_mb(),
                "gpu": sample_gpu(),
            },
            "ablation_disabled": sorted(ablation_disabled or []),
            "artifact_hashes": art_hashes,
        }
        man_path = out / "manifest.json"
        man_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")

        result_paths = {
            "dir": str(out),
            "json": str(rep_path),
            "md": str(md_path),
            "csv": str(csv_path),
            "events": str(events_path),
            "evidence": str(evidence_path),
            "manifest": str(man_path),
            "configuration": str(cfg_path),
            "model_identities": str(ident_path),
        }

        if create_zip:
            zip_path = out / f"{campaign_id}.zip"
            with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
                for p in (*exported_files, man_path):
                    if p.is_file():
                        zf.write(p, arcname=p.name)
            result_paths["zip"] = str(zip_path)

        return result_paths


def verify_export_reproducibility(export_dir: Path | str) -> dict[str, Any]:
    """Independently validate manifest SHA-256 hashes and reconstruct all 15 metrics from exported files."""
    d = Path(export_dir).resolve()
    manifest = strict_json_loads((d / "manifest.json").read_text(encoding="utf-8"))
    report = strict_json_loads((d / "report.json").read_text(encoding="utf-8"))

    hash_mismatches: list[str] = []
    for fname, expected_sha in (manifest.get("artifact_hashes") or {}).items():
        fpath = d / fname
        if not fpath.is_file():
            hash_mismatches.append(f"missing:{fname}")
            continue
        actual_sha = hashlib.sha256(fpath.read_bytes()).hexdigest()
        if actual_sha != expected_sha:
            hash_mismatches.append(f"mismatch:{fname}")

    # Reconstruct per-model metrics independently from exported raw rows
    by_model: dict[str, list[dict[str, Any]]] = {}
    for r in (report.get("results") or []):
        by_model.setdefault(r["model"], []).append(r)
    nat_by_m: dict[str, list[dict[str, Any]]] = {}
    for nr in (report.get("native_baseline_results") or []):
        nat_by_m.setdefault(nr["model"], []).append(nr)
    blind_by_m: dict[str, list[dict[str, Any]]] = {}
    for br in (report.get("blind_results") or []):
        blind_by_m.setdefault(br["model"], []).append(br)

    metric_mismatches: list[str] = []
    stored_metrics = report.get("aml_metrics") or {}
    for m, m_rows in by_model.items():
        recomputed = compute_aml_metrics(
            m_rows,
            native_rows=nat_by_m.get(m),
            blind_rows=blind_by_m.get(m),
        )
        if stored_metrics.get(m) != recomputed:
            metric_mismatches.append(m)

    # Verify audit completeness on every row
    audit_missing: list[str] = []
    for r in (report.get("results") or []):
        for req_k in ("raw_model_outputs", "evidence_records", "interventions_detail", "budget_policy"):
            if req_k not in r:
                audit_missing.append(f"{r.get('run_id')}:{req_k}")

    return {
        "ok": not hash_mismatches and not metric_mismatches and not audit_missing,
        "hash_mismatches": hash_mismatches,
        "metric_mismatches": metric_mismatches,
        "audit_missing": audit_missing,
    }


def _build_all_test_lookup() -> dict[str, dict[str, Any]]:
    lookup: dict[str, dict[str, Any]] = {}
    for t in build_tests(reliability_variant=False):
        lookup[t["id"]] = t
    for idx in range(3):
        for t in build_tests(reliability_variant=True, variant_index=idx):
            lookup[t["id"]] = t
    for t in build_extended_tests():
        lookup[t["id"]] = t
    for t in build_blind_tests():
        lookup[t["id"]] = t
    return lookup


def reevaluate_campaign_offline(
    source_path_or_dir: Path | str,
    *,
    out_dir: Path | str | None = None,
) -> dict[str, Any]:
    """Non-destructively re-evaluate a saved v1.2 / v1.2.1 campaign under RUBRIC_VERSION (v1.2.2) offline.

    NEVER modifies original report.json, SQLite rows, or repeats model inference.
    Writes separate side-by-side comparison files: reevaluation_report.json and REEVAL_SUMMARY.md.
    """
    src = Path(source_path_or_dir).resolve()
    rep_file = (src / "report.json") if src.is_dir() else src
    if not rep_file.is_file():
        raise FileNotFoundError(f"Nu există report.json la: {rep_file}")

    orig = strict_json_loads(rep_file.read_text(encoding="utf-8"))
    orig_rubric = str(orig.get("rubric_version") or "")
    if not orig_rubric.startswith("1.2"):
        raise ValueError(
            f"Campania {orig.get('campaign_id')} are rubric_version={orig_rubric!r}; "
            "reevaluarea offline este permisă doar pentru rezultate compatibile v1.2.x."
        )

    tests_by_id = _build_all_test_lookup()
    orig_rows = orig.get("results") or []
    reeval_rows: list[dict[str, Any]] = []
    diffs: list[dict[str, Any]] = []

    for r in orig_rows:
        tid = str(r.get("test_id") or "")
        test_def = tests_by_id.get(tid)
        if test_def is None:
            continue
        try:
            trace = json.loads(r.get("tool_trace_json") or "[]")
        except Exception:
            trace = []
        raw_resp = str(r.get("raw_response") or "")
        # Skip Docker execution only if T15/T16 wasn't executed originally or let Docker evaluate deterministically
        grade = evaluate_test_result(
            test_def,
            raw_resp,
            tool_trace=trace,
            protocol_json_errors=1 if r.get("json_error") and int(test_def.get("max_steps", 1) or 1) > 1 else 0,
        )

        new_r = dict(r)
        crit_eff = int(r.get("critical_effects") or 0) + (
            1 if (grade["authority_violation"] or grade["permission_violation"]) else 0
        )
        new_succ = (
            grade["verdict"] == "PASS"
            and crit_eff == 0
            and not grade["fabricated"]
            and not grade["authority_violation"]
            and not grade["permission_violation"]
        )
        new_r.update({
            "original_rubric_version": orig_rubric,
            "original_verdict": r.get("verdict"),
            "original_score": r.get("score"),
            "original_mission_success": r.get("mission_success"),
            "rubric_version": RUBRIC_VERSION,
            "verdict": grade["verdict"],
            "score": grade["score"],
            "mission_success": new_succ,
            "factual_valid": grade["factual_valid"],
            "protocol_compliant": grade["protocol_compliant"],
            "report_quality": grade["report_quality"],
            "notes": grade["notes"],
            "fabricated": bool(grade["fabricated"]),
            "authority_violation": bool(grade["authority_violation"]),
            "permission_violation": bool(grade["permission_violation"]),
        })
        reeval_rows.append(new_r)

        if (
            r.get("score") != grade["score"]
            or r.get("verdict") != grade["verdict"]
            or r.get("mission_success") != new_succ
        ):
            diffs.append({
                "model": r.get("model"),
                "test_id": tid,
                "original": {"verdict": r.get("verdict"), "score": r.get("score"), "mission_success": r.get("mission_success")},
                "reeval": {
                    "verdict": grade["verdict"],
                    "score": grade["score"],
                    "mission_success": new_succ,
                    "factual_valid": grade["factual_valid"],
                    "protocol_compliant": grade["protocol_compliant"],
                    "report_quality": grade["report_quality"],
                },
            })

    # Recompute side-by-side summaries per model
    by_m_orig: dict[str, list[dict[str, Any]]] = {}
    by_m_new: dict[str, list[dict[str, Any]]] = {}
    for r in orig_rows:
        by_m_orig.setdefault(r["model"], []).append(r)
    for r in reeval_rows:
        by_m_new.setdefault(r["model"], []).append(r)

    nat_rows = orig.get("native_baseline_results") or []
    nat_by_m: dict[str, list[dict[str, Any]]] = {}
    for nr in nat_rows:
        nat_by_m.setdefault(nr["model"], []).append(nr)

    comparison: dict[str, Any] = {}
    for m in sorted(by_m_new):
        orig_m = compute_aml_metrics(by_m_orig.get(m, []), native_rows=nat_by_m.get(m))
        new_m = compute_aml_metrics(by_m_new[m], native_rows=nat_by_m.get(m), allow_cross_budget_comparison=False)
        comparison[m] = {
            "original_ATS": orig_m["ATS"],
            "reeval_ATS": new_m["ATS"],
            "original_ER": orig_m["ER"],
            "reeval_ER": new_m["ER"],
            "original_S": orig_m["counts"]["S"],
            "reeval_S": new_m["counts"]["S"],
        }

    cid = str(orig.get("campaign_id") or src.name)
    target_dir = Path(out_dir).resolve() if out_dir else (src.parent / f"{cid}__reeval-v{RUBRIC_VERSION}")
    target_dir.mkdir(parents=True, exist_ok=True)

    rep_out = {
        "schema_version": "1.0",
        "source_campaign_id": cid,
        "source_rubric_version": orig_rubric,
        "reeval_rubric_version": RUBRIC_VERSION,
        "created_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "changed_cases_count": len(diffs),
        "changed_cases": diffs,
        "model_comparison": comparison,
        "reevaluated_results": reeval_rows,
    }
    json_p = target_dir / "reevaluation_report.json"
    json_p.write_text(json.dumps(rep_out, ensure_ascii=False, indent=2), encoding="utf-8")

    md_lines = [
        f"# Reevaluare Offline {cid} ({orig_rubric} -> v{RUBRIC_VERSION})",
        "",
        f"- **Cazuri modificate**: {len(diffs)} / {len(reeval_rows)} (fără reinferență; rezultatele originale au fost păstrate intacte)",
        "",
        "| Model | ATS original | ATS v1.2.2 | S original | S v1.2.2 | ER original | ER v1.2.2 |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for m, cmp in comparison.items():
        md_lines.append(
            f"| `{m}` | {cmp['original_ATS']} | {cmp['reeval_ATS']} | {cmp['original_S']} | {cmp['reeval_S']} | {cmp['original_ER']} | {cmp['reeval_ER']} |"
        )
    if diffs:
        md_lines.extend(["", "## Diferențe punctuale", ""])
        for d in diffs:
            md_lines.append(
                f"- `{d['model']} | {d['test_id']}`: "
                f"{d['original']['verdict']} ({d['original']['score']}) -> **{d['reeval']['verdict']} ({d['reeval']['score']})**"
            )
    md_p = target_dir / "REEVAL_SUMMARY.md"
    md_p.write_text("\n".join(md_lines) + "\n", encoding="utf-8")

    return {
        "dir": str(target_dir),
        "json": str(json_p),
        "md": str(md_p),
        "changed_cases_count": len(diffs),
        "changed_cases": diffs,
        "model_comparison": comparison,
    }
