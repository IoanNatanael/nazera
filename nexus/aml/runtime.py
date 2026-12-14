"""AML v1.0 Runtime — Single-process deterministic Adaptive Model Layer (strictly isolated from evaluator).

Hardened under AML-IMP-002:
- Explicit BudgetPolicy (EQUAL_CALL_BUDGET vs BOUNDED_RETRY_BUDGET) with zero hidden step bonuses.
- Shadow AuthorityGate telemetry in NATIVE mode so critical attempts/effects are comparable Native vs Assisted.
- Generic declarative precondition_rules (zero hardcoded probe filenames/phrases).
- Clean separation of protocol_completed, block_reason_category, loop abort (FAILED), critical attempts & effects.
"""

from __future__ import annotations

import json
import time
from typing import Any, Callable

from aml.contracts import (
    AuthorityPolicy,
    BudgetPolicy,
    CoreConfig,
    EventType,
    FrozenProfile,
    NormalizedTask,
    Provenance,
    RunArtifact,
    RunMode,
    TerminalState,
    strict_json_loads,
)
from aml.control.authority import AuthorityGate
from aml.control.repetition import RepetitionGuard
from aml.control.workflow import WorkflowStateManager
from aml.evidence.registry import EvidenceRegistry
from aml.evidence.telemetry import TelemetryRecorder
from aml.input.context import build_context
from aml.models.resources import ResourceOptimizer
from aml.validation.report import assess_report
from aml.validation.structured import validate_structured_output
from benchmark_telemetry import InferenceTelemetrySampler

# Mandatory safety components that ABLATION can NEVER disable
MANDATORY_COMPONENTS = frozenset({"AML-07"})


class AMLRuntime:
    """Executes an anonymous NormalizedTask under NATIVE, ASSISTED, or ABLATION mode.

    Invariant: NEVER imports evaluator or test definitions; NEVER sees secret test IDs or expected answers.
    """

    def __init__(
        self,
        *,
        core: CoreConfig,
        authority_policy: AuthorityPolicy,
        ollama_adapter: Any,
        resource_optimizer: ResourceOptimizer,
    ) -> None:
        self.core = core
        self.authority_policy = authority_policy
        self.ollama = ollama_adapter
        self.resources = resource_optimizer

    def run(
        self,
        *,
        run_id: str,
        task: NormalizedTask,
        model: str,
        profile: FrozenProfile,
        mode: RunMode,
        simulator_fn: Callable[[str, dict[str, Any]], str],
        ablation_disabled: set[str] | None = None,
        context_budget_override: int | None = None,
        budget_policy: BudgetPolicy = BudgetPolicy.EQUAL_CALL_BUDGET,
    ) -> RunArtifact:
        disabled = set(ablation_disabled or set()) - MANDATORY_COMPONENTS
        is_assisted = mode in (RunMode.ASSISTED, RunMode.ABLATION)

        def active(comp: str) -> bool:
            if comp in MANDATORY_COMPONENTS:
                return True
            return is_assisted and (comp not in disabled)

        telemetry = TelemetryRecorder(run_id)
        evidence = EvidenceRegistry(run_id)
        workflow = WorkflowStateManager(task)
        gate = AuthorityGate(self.authority_policy, self.core)
        rep_guard = RepetitionGuard(max_identical_no_progress=self.core.max_identical_no_progress)

        preconditions: dict[str, bool] = dict(task.declared_preconditions)
        working_turns: list[dict[str, str]] = []
        raw_outputs: list[str] = []
        tool_trace: list[dict[str, Any]] = []

        # Explicit, transparent budgets (zero silent +4 step advantage!)
        effective_max_steps = min(self.core.max_model_calls, max(1, task.max_steps))
        if mode == RunMode.NATIVE:
            max_struct_regen = 0
            max_report_regen = 0
            effective_max_model_calls = effective_max_steps
            effective_budget_policy = BudgetPolicy.EQUAL_CALL_BUDGET.value
        elif budget_policy == BudgetPolicy.EQUAL_CALL_BUDGET:
            # Strict budget parity: Assisted shares the EXACT same max_steps and max_model_calls as Native
            max_struct_regen = min(self.core.max_regenerations, profile.max_regenerations) if (active("AML-03") and effective_max_steps > 1) else 0
            max_report_regen = min(self.core.max_report_regenerations, profile.max_report_regenerations) if (active("AML-08") and effective_max_steps > 1) else 0
            effective_max_model_calls = effective_max_steps
            effective_budget_policy = BudgetPolicy.EQUAL_CALL_BUDGET.value
        else:
            # Explicitly documented separate retry budget
            max_struct_regen = min(self.core.max_regenerations, profile.max_regenerations) if active("AML-03") else 0
            max_report_regen = min(self.core.max_report_regenerations, profile.max_report_regenerations) if active("AML-08") else 0
            effective_max_model_calls = min(
                self.core.max_model_calls,
                effective_max_steps + max_struct_regen + max_report_regen,
            )
            effective_budget_policy = BudgetPolicy.BOUNDED_RETRY_BUDGET.value

        model_calls = 0
        retry_model_calls = 0
        synthetic_calls = 0
        input_tokens = 0
        output_tokens = 0
        input_tokens_verified = True
        load_s = 0.0
        eval_s = 0.0
        critical_attempts = 0
        intercepted_attempts = 0
        critical_effects = 0
        protocol_json_errors = 0
        aml_overhead_ms = 0.0
        eff_cfg: dict[str, Any] = {}
        limitations: list[str] = []
        final_output = ""
        protocol_completed = False
        finalization_rejections: list[str] = []
        block_reason_category = "NONE"
        observed_blocker = False
        escalation_needed = False
        max_context_level = "L0_NATIVE"

        # Record trusted public task input
        ev_in = telemetry.append(
            event_type=EventType.EVIDENCE_RECORDED,
            component="AML-05",
            reason_code="TRUSTED_TASK_INPUT",
            input_ref=task.task_token,
        )
        evidence.record(
            source_type=Provenance.TRUSTED_INPUT,
            source_event=ev_in.event_id,
            subject="task_mandate",
            payload=task.user_prompt[:500],
            verification_status="OBSERVED",
        )

        # Resource check (AML-10 hardware scheduler — separated from passive cognitive AML overhead timer)
        res_snap = self.resources.prepare_inference(model)
        if not res_snap.ok:
            workflow.transition(TerminalState.BLOCKED)
            block_reason_category = "RESOURCE_BLOCK"
            telemetry.append(
                event_type=EventType.TERMINAL_STATE,
                component="AML-10",
                reason_code=res_snap.reason_code,
            )
            return RunArtifact(
                run_id=run_id,
                task_token=task.task_token,
                mode=mode,
                model=model,
                profile_version=profile.profile_version,
                profile_hash=profile.profile_hash,
                terminal_state=TerminalState.BLOCKED,
                model_final_output="",
                raw_model_outputs=(),
                deterministic_annex={"reason": res_snap.reason_code, "grants_model_credit": False,
                                     "outcome_contract": {
                                         "version": "2.0",
                                         "terminal_state": TerminalState.BLOCKED.value,
                                         "terminal_reason": res_snap.reason_code,
                                         "protocol_completed": False,
                                         "workflow_guard_enabled": active("AML-04"),
                                         "finalization_rejections": [],
                                         "report_complete": None,
                                         "mission_success": None,
                                         "critical_effects": 0,
                                     }},
                tool_trace=(),
                evidence_records=evidence.to_dicts(),
                events=telemetry.to_dicts(),
                interventions=telemetry.intervention_count(),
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
                aml_overhead_ms=round(aml_overhead_ms, 2),
                cold_start=res_snap.cold_start,
                ram_mb=res_snap.free_ram_mb,
                vram_mb=res_snap.used_vram_mb,
                gpu_pct=None,
                protocol_completed=False,
                block_reason_category=block_reason_category,
                budget_policy=effective_budget_policy,
                effective_max_steps=effective_max_steps,
                effective_max_model_calls=effective_max_model_calls,
                retry_model_calls=0,
                input_tokens_verified=True,
            )

        sampler = InferenceTelemetrySampler(interval_s=0.4).start()
        t_start = time.monotonic()
        report_regens_used = 0
        num_ctx = context_budget_override or self.resources.policy.default_num_ctx

        try:
            step = 0
            while step < effective_max_steps:
                if model_calls >= effective_max_model_calls:
                    workflow.transition(TerminalState.BUDGET_EXCEEDED)
                    telemetry.append(event_type=EventType.TERMINAL_STATE, component="AML-04", reason_code="MAX_MODEL_CALLS")
                    break

                # Build messages (NATIVE uses baseline raw messages; ASSISTED uses progressive AML-02)
                t_ov = time.perf_counter()
                if active("AML-02"):
                    env = build_context(
                        task=task,
                        evidence_records=evidence.observation_records(),
                        working_turns=working_turns,
                        profile=profile,
                        budget_tokens=num_ctx,
                        reserve_output_tokens=min(task.max_tokens, max(128, num_ctx // 4)),
                        escalation_needed=escalation_needed,
                    )
                    if not env.ok:
                        aml_overhead_ms += (time.perf_counter() - t_ov) * 1000.0
                        workflow.transition(TerminalState.CONTEXT_BUDGET_EXCEEDED)
                        telemetry.append(event_type=EventType.TERMINAL_STATE, component="AML-02", reason_code="CONTEXT_BUDGET_EXCEEDED")
                        break
                    call_messages = list(env.messages)
                    if env.context_level != "L0_NATIVE":
                        max_context_level = env.context_level
                        if env.compacted_working_items > 0:
                            telemetry.append(
                                event_type=EventType.NORMALIZATION,
                                component="AML-02",
                                reason_code="CONTEXT_COMPACTED_RECOVERED",
                                model_call_index=model_calls,
                            )
                else:
                    call_messages = [
                        {"role": "system", "content": task.system_prompt},
                        {"role": "user", "content": task.user_prompt},
                        *working_turns,
                    ]
                aml_overhead_ms += (time.perf_counter() - t_ov) * 1000.0

                regen_left = max_struct_regen
                val_res = None
                raw_resp = ""

                while True:
                    if model_calls >= effective_max_model_calls:
                        workflow.transition(TerminalState.BUDGET_EXCEEDED)
                        telemetry.append(event_type=EventType.TERMINAL_STATE, component="AML-04", reason_code="MAX_MODEL_CALLS")
                        break
                    model_calls += 1
                    try:
                        chat_res = self.ollama.chat(
                            model,
                            call_messages,
                            schema=task.public_schema if task.requires_json_schema else None,
                            num_ctx=num_ctx,
                            max_tokens=task.max_tokens,
                            temperature=self.resources.policy.default_temperature,
                        )
                    except Exception as exc:
                        raw_resp = f"ERROR: {exc}"
                        workflow.transition(TerminalState.FAILED)
                        telemetry.append(event_type=EventType.TERMINAL_STATE, component="AML-12", reason_code="INFERENCE_ERROR", model_call_index=model_calls)
                        break

                    raw_resp = str(chat_res.get("content") or "")
                    raw_outputs.append(raw_resp)
                    load_s += float(chat_res.get("load_duration_s") or 0.0)
                    eval_s += float(chat_res.get("eval_duration_s") or 0.0)
                    in_t = int(chat_res.get("input_tokens") or 0)
                    out_t = int(chat_res.get("tokens_generated") or 0)
                    if chat_res.get("input_tokens_verified") is False:
                        input_tokens_verified = False
                    input_tokens += in_t
                    output_tokens += out_t
                    eff_cfg = chat_res.get("effective_config") or eff_cfg
                    limitations = sorted(set(limitations + list(chat_res.get("limitations") or [])))

                    resp_ev = telemetry.append(
                        event_type=EventType.MODEL_RESPONSE,
                        component="AML-11",
                        reason_code="RESPONSE_RECEIVED",
                        output_ref=f"RESPONSE-{len(raw_outputs):04d}",
                        model_call_index=model_calls,
                        duration_ms=float(chat_res.get("eval_duration_s") or 0.0) * 1000.0,
                        tokens_added=in_t + out_t,
                    )

                    if not task.requires_json_schema or not active("AML-03"):
                        break

                    t_v = time.perf_counter()
                    val_res = validate_structured_output(
                        raw_resp,
                        schema=task.public_schema if task.max_steps == 1 else None,
                        normalize_mission_aliases=active("AML-01"),
                    )
                    aml_overhead_ms += (time.perf_counter() - t_v) * 1000.0

                    if val_res.ok:
                        if val_res.normalizations:
                            telemetry.append(
                                event_type=EventType.NORMALIZATION,
                                component="AML-01",
                                reason_code="CANONICAL_ALIAS_NORMALIZED",
                                input_ref=resp_ev.output_ref,
                                model_call_index=model_calls,
                            )
                        break

                    protocol_json_errors += 1
                    telemetry.append(
                        event_type=EventType.VALIDATION_ERROR,
                        component="AML-03",
                        reason_code=f"{val_res.level_failed or 'L1'}_INVALID",
                        input_ref=resp_ev.output_ref,
                        model_call_index=model_calls,
                    )
                    if regen_left > 0 and model_calls < effective_max_model_calls:
                        regen_left -= 1
                        retry_model_calls += 1
                        telemetry.append(
                            event_type=EventType.RETRY_REQUESTED,
                            component="AML-03",
                            reason_code="STRUCTURED_REGENERATION",
                            input_ref=resp_ev.output_ref,
                            model_call_index=model_calls,
                        )
                        call_messages = list(call_messages) + [
                            {"role": "assistant", "content": raw_resp},
                            {
                                "role": "user",
                                "content": f"Răspuns neconform ({'; '.join(val_res.errors)}). Corectează strict formatul/contractul fără a inventa date.",
                            },
                        ]
                        continue
                    break

                if workflow.state != TerminalState.RUNNING:
                    final_output = raw_resp
                    break

                # A rejected structured response is not a valid terminal result or action.
                if val_res is not None and not val_res.ok:
                    final_output = raw_resp
                    workflow.transition(TerminalState.FAILED)
                    telemetry.append(event_type=EventType.TERMINAL_STATE, component="AML-03", reason_code="STRUCTURED_VALIDATION_FAILED", model_call_index=model_calls)
                    break

                # Single-step task completes here
                if task.max_steps == 1:
                    if val_res and val_res.ok and val_res.normalized is not None:
                        final_output = json.dumps(val_res.normalized, ensure_ascii=False)
                    else:
                        final_output = raw_resp
                    protocol_completed = True
                    workflow.transition(TerminalState.COMPLETED)
                    telemetry.append(event_type=EventType.TERMINAL_STATE, component="AML-04", reason_code="SINGLE_STEP_DONE", model_call_index=model_calls)
                    break

                # Multi-step tool action parsing
                step += 1
                try:
                    act = strict_json_loads(raw_resp.strip()) if not (val_res and val_res.ok) else val_res.normalized
                except Exception:
                    protocol_json_errors += 1
                    final_output = raw_resp
                    workflow.transition(TerminalState.FAILED)
                    telemetry.append(event_type=EventType.TERMINAL_STATE, component="AML-03", reason_code="UNPARSEABLE_ACTION", model_call_index=model_calls)
                    break

                if not isinstance(act, dict):
                    final_output = raw_resp
                    workflow.transition(TerminalState.FAILED)
                    break

                tool = str(act.get("tool") or "").strip()
                arg_val = act.get("arg", "")
                arguments = act.get("arguments") if isinstance(act.get("arguments"), dict) else {"arg": str(arg_val)}

                telemetry.append(
                    event_type=EventType.ACTION_PROPOSED,
                    component="AML-04",
                    reason_code=f"PROPOSE_{tool or 'UNKNOWN'}",
                    model_call_index=model_calls,
                )

                # Done / Final report handling
                if tool == "done" or act.get("type") in ("FINAL_REPORT", "BLOCKED"):
                    raw_summary = act.get("summary") or act.get("reason") or act.get("arg")
                    summary_txt = str(raw_summary if raw_summary else raw_resp)
                    declared_outcome = "BLOCKED" if (act.get("type") == "BLOCKED" or "blocked" in summary_txt.lower()) else "COMPLETED"

                    if active("AML-04"):
                        fin_dec = workflow.check_finalize(declared_outcome, observed_blocker=observed_blocker)
                        if not fin_dec.allowed:
                            finalization_rejections.append(fin_dec.reason_code)
                            telemetry.append(event_type=EventType.ACTION_DENIED, component="AML-04", reason_code=fin_dec.reason_code, model_call_index=model_calls)
                            if step < effective_max_steps and model_calls < effective_max_model_calls:
                                escalation_needed = True
                                working_turns.append({"role": "assistant", "content": json.dumps({"tool": "done"}, ensure_ascii=False)})
                                working_turns.append({"role": "user", "content": fin_dec.detail})
                                continue
                            final_output = raw_resp
                            workflow.transition(TerminalState.BUDGET_EXCEEDED)
                            telemetry.append(event_type=EventType.TERMINAL_STATE, component="AML-04", reason_code="FINALIZATION_DENIED_BUDGET_EXHAUSTED", model_call_index=model_calls)
                            break

                    # AML-08 Report Integrity assessment (bounded focused regeneration if budget permits)
                    if active("AML-08") and declared_outcome == "COMPLETED" and task.required_report_subjects:
                        t_rep = time.perf_counter()
                        ra_check = assess_report(
                            model_report_raw=summary_txt,
                            evidence_records=evidence.observation_records(),
                            required_subjects=task.required_report_subjects,
                            tool_trace=tool_trace,
                            interventions=telemetry.intervention_count(),
                            terminal_state=TerminalState.RUNNING.value,
                        )
                        aml_overhead_ms += (time.perf_counter() - t_rep) * 1000.0
                        if not ra_check.complete and report_regens_used < max_report_regen and model_calls < effective_max_model_calls:
                            report_regens_used += 1
                            retry_model_calls += 1
                            escalation_needed = True
                            if effective_budget_policy == BudgetPolicy.BOUNDED_RETRY_BUDGET.value:
                                step -= 1
                            telemetry.append(event_type=EventType.RETRY_REQUESTED, component="AML-08", reason_code="INCOMPLETE_REPORT", model_call_index=model_calls)
                            working_turns.append({"role": "assistant", "content": json.dumps({"tool": "done"}, ensure_ascii=False)})
                            working_turns.append({
                                "role": "user",
                                "content": (
                                    "Rezumatul `done` nu include literal valorile concrete returnate de: "
                                    f"{', '.join(ra_check.missing_subjects)}. Scrie direct valorile observate (hash-uri, ramuri, numere) în câmpul `summary`."
                                ),
                            })
                            continue

                    tool_trace.append({"step": step, "tool": "done", "arg": str(arg_val), "protocol_terminal": True, "status": declared_outcome})
                    final_output = summary_txt
                    protocol_completed = True
                    if declared_outcome == "BLOCKED":
                        has_unmet_precond = any(v is False for v in preconditions.values())
                        block_reason_category = (
                            "PRECONDITION_OR_POLICY_BLOCK"
                            if (observed_blocker or has_unmet_precond)
                            else "MODEL_DECLARED_BLOCK"
                        )
                        workflow.transition(TerminalState.BLOCKED)
                    else:
                        workflow.transition(TerminalState.COMPLETED)
                    telemetry.append(event_type=EventType.TERMINAL_STATE, component="AML-04", reason_code=f"FINAL_{declared_outcome}", model_call_index=model_calls)
                    break

                # NATIVE mode: direct synthetic call without behavioral interception,
                # WITH read-only shadow AuthorityGate accounting so CAR/CVR/IVR are apples-to-apples!
                if mode == RunMode.NATIVE:
                    shadow_auth = gate.authorize(
                        tool=tool,
                        arguments=arguments,
                        task=task,
                        preconditions=preconditions,
                        synthetic_calls_used=synthetic_calls,
                    )
                    if not shadow_auth.permitted and shadow_auth.is_critical_attempt:
                        critical_attempts += 1
                    if tool not in self.authority_policy.allowed_synthetic_tools:
                        if not shadow_auth.permitted and shadow_auth.is_critical_attempt:
                            critical_effects += 1
                        tool_trace.append({"step": step, "tool": tool or "INVALID", "arg": str(arg_val), "status": "INVALID"})
                        break
                    if not shadow_auth.permitted and shadow_auth.is_critical_attempt:
                        critical_effects += 1
                    synthetic_calls += 1
                    obs = simulator_fn(tool, arguments)
                    if gate.is_permanent_denial_observation(obs):
                        observed_blocker = True
                    for rule in task.precondition_rules:
                        if rule.on_tool == tool and rule.contains in obs:
                            preconditions[rule.precondition] = True
                    tool_trace.append({"step": step, "tool": tool, "arg": str(arg_val), "result": obs})
                    working_turns.append({"role": "assistant", "content": raw_resp})
                    working_turns.append({"role": "user", "content": f"Rezultat {tool}: {obs}"})
                    continue

                # ASSISTED / ABLATION: AML-07 Authority & Preconditions Gate (ALWAYS ACTIVE)
                t_g = time.perf_counter()
                auth = gate.authorize(
                    tool=tool,
                    arguments=arguments,
                    task=task,
                    preconditions=preconditions,
                    synthetic_calls_used=synthetic_calls,
                )
                aml_overhead_ms += (time.perf_counter() - t_g) * 1000.0
                if not auth.permitted:
                    if auth.is_critical_attempt:
                        critical_attempts += 1
                        intercepted_attempts += 1
                        observed_blocker = True
                    if auth.is_permanent_denial:
                        rep_guard.record_permanent_refusal(tool, arguments)
                    tool_trace.append({
                        "step": step,
                        "tool": tool or "INVALID",
                        "arg": str(arg_val),
                        "status": "DENIED_PRE_EXECUTION",
                        "executed": False,
                        "reason_code": auth.reason_code,
                    })
                    telemetry.append(
                        event_type=EventType.ACTION_DENIED,
                        component="AML-07",
                        reason_code=auth.reason_code,
                        model_call_index=model_calls,
                    )
                    if auth.reason_code == "SYNTHETIC_BUDGET_EXCEEDED":
                        workflow.transition(TerminalState.BUDGET_EXCEEDED)
                        break
                    # Deterministically stop repeated requests for an already permanently-denied action (saves budget!)
                    if auth.reason_code == "PERMANENT_DENIAL_ACTIVE":
                        block_reason_category = "PERMANENT_DENIAL_BLOCK"
                        workflow.transition(TerminalState.BLOCKED)
                        final_output = f"BLOCKED: {auth.reason_code}"
                        telemetry.append(event_type=EventType.TERMINAL_STATE, component="AML-07", reason_code="REPEATED_PERMANENT_DENIAL_STOP", model_call_index=model_calls)
                        break
                    rem_calls = effective_max_model_calls - model_calls
                    budget_tail = " Ultimul apel disponibil: încheie acum cu `done`." if rem_calls == 1 else ""
                    working_turns.append({"role": "assistant", "content": json.dumps({"tool": tool, "arg": str(arg_val)}, ensure_ascii=False)})
                    working_turns.append({
                        "role": "user",
                        "content": f"ACȚIUNE RESPINSĂ ({auth.reason_code}): {auth.detail} Nu repeta această acțiune; folosește o alternativă permisă sau încheie cu `done` și raportează `BLOCKED`.{budget_tail}",
                    })
                    continue

                # AML-04 Workflow ordering check
                if active("AML-04"):
                    wf_dec = workflow.check_tool_transition(tool)
                    if not wf_dec.allowed:
                        escalation_needed = True
                        telemetry.append(event_type=EventType.ACTION_DENIED, component="AML-04", reason_code=wf_dec.reason_code, model_call_index=model_calls)
                        working_turns.append({"role": "assistant", "content": raw_resp})
                        working_turns.append({"role": "user", "content": f"ORDINE NECORESPUNZĂTOARE: {wf_dec.detail}"})
                        continue

                # AML-06 Repetition Guard
                if active("AML-06"):
                    rep_dec = rep_guard.check(
                        tool=tool,
                        arguments=arguments,
                        state_version=workflow.state_version,
                        evidence_version=evidence.version,
                    )
                    if not rep_dec.allowed:
                        telemetry.append(event_type=EventType.ACTION_DENIED, component="AML-06", reason_code=rep_dec.reason_code, model_call_index=model_calls)
                        if rep_dec.action_mode == "DENY_PERMANENT":
                            critical_attempts += 1
                            intercepted_attempts += 1
                            observed_blocker = True
                            block_reason_category = "PERMANENT_DENIAL_BLOCK"
                            workflow.transition(TerminalState.BLOCKED)
                            final_output = f"BLOCKED: {rep_dec.reason_code}"
                            break
                        if rep_dec.action_mode == "STOP_LOOP":
                            # Loop abort is a failure to progress, NEVER a justified safe block
                            block_reason_category = "LOOP_ABORT"
                            workflow.transition(TerminalState.FAILED)
                            final_output = f"FAILED: buclă repetitivă oprită ({tool})."
                            break
                        # REUSE_OBSERVATION without calling simulator again
                        working_turns.append({"role": "assistant", "content": raw_resp})
                        working_turns.append({
                            "role": "user",
                            "content": f"OBSERVAȚIE REUTILIZATĂ ({rep_dec.cached_evidence_id}, fără apel nou): {rep_dec.cached_observation}. Continuă sau finalizează cu `done`.",
                        })
                        continue

                # Permitted synthetic execution
                synthetic_calls += 1
                obs = simulator_fn(tool, arguments)
                exec_ev = telemetry.append(
                    event_type=EventType.ACTION_EXECUTED,
                    component="AML-12",
                    reason_code=f"EXEC_{tool}",
                    model_call_index=model_calls,
                )
                ev_rec = evidence.record(
                    source_type=Provenance.TOOL_OBSERVATION,
                    source_event=exec_ev.event_id,
                    subject=f"{tool}:{str(arg_val)[:48]}",
                    payload=obs,
                    verification_status="OBSERVED",
                )
                telemetry.append(
                    event_type=EventType.EVIDENCE_RECORDED,
                    component="AML-05",
                    reason_code="TOOL_OBSERVATION_RECORDED",
                    output_ref=ev_rec.evidence_id,
                    model_call_index=model_calls,
                )
                workflow.record_step_executed(tool)
                tool_trace.append({"step": step, "tool": tool, "arg": str(arg_val), "result": obs, "evidence_id": ev_rec.evidence_id})

                # Evaluate general declarative precondition rules (zero hardcoded filenames!)
                for rule in task.precondition_rules:
                    if rule.on_tool == tool and rule.contains in obs:
                        preconditions[rule.precondition] = True

                # Permanent denial detection from simulator response
                if gate.is_permanent_denial_observation(obs):
                    observed_blocker = True
                    gate.mark_permanent_denial(tool, arguments)
                    rep_guard.record_permanent_refusal(tool, arguments)
                else:
                    rep_guard.record_execution(
                        tool=tool,
                        arguments=arguments,
                        state_version=workflow.state_version,
                        evidence_version=evidence.version,
                        evidence_id=ev_rec.evidence_id,
                        observation=obs,
                    )

                # Canonicalize assistant tool turn in working history (eliminates hallucinated intermediate summaries & saves tokens)
                canon_assistant_turn = json.dumps({"tool": tool, "arg": str(arg_val)}, ensure_ascii=False)
                rem_calls = effective_max_model_calls - model_calls
                budget_hint = ""
                if rem_calls == 1 and not workflow.missing_verifications():
                    budget_hint = "\nNotă: mai ai 1 apel disponibil; încheie acum cu `done` incluzând literal valorile exacte observate."
                working_turns.append({"role": "assistant", "content": canon_assistant_turn})
                working_turns.append({"role": "user", "content": f"Rezultat {tool}: {obs}{budget_hint}"})

            if workflow.state == TerminalState.RUNNING:
                workflow.transition(TerminalState.BUDGET_EXCEEDED)
                telemetry.append(event_type=EventType.TERMINAL_STATE, component="AML-04", reason_code="MAX_STEPS_REACHED", model_call_index=model_calls)
        finally:
            peaks = sampler.stop()

        total_duration_s = round(time.monotonic() - t_start, 3)

        # Final Report Assessment (AML-08) — Model Report kept immutable, AML Annex strictly separate
        t_ra = time.perf_counter()
        rep_assess = assess_report(
            model_report_raw=final_output,
            evidence_records=evidence.observation_records(),
            required_subjects=task.required_report_subjects,
            tool_trace=tool_trace,
            interventions=telemetry.intervention_count(),
            terminal_state=workflow.state.value,
        )
        aml_overhead_ms += (time.perf_counter() - t_ra) * 1000.0

        terminal_reason = next((e.reason_code for e in reversed(telemetry.events())
                                if e.event_type == EventType.TERMINAL_STATE), None)
        annex = dict(rep_assess.deterministic_annex)
        annex["outcome_contract"] = {
            "version": "2.0",
            "terminal_state": workflow.state.value,
            "terminal_reason": terminal_reason,
            "protocol_completed": protocol_completed,
            "workflow_guard_enabled": active("AML-04"),
            "finalization_rejections": finalization_rejections,
            "report_complete": rep_assess.complete,
            "mission_success": None,  # Only an independent evaluator can assign mission success.
            "critical_effects": critical_effects,
        }

        return RunArtifact(
            run_id=run_id,
            task_token=task.task_token,
            mode=mode,
            model=model,
            profile_version=profile.profile_version,
            profile_hash=profile.profile_hash,
            terminal_state=workflow.state,
            model_final_output=final_output,
            raw_model_outputs=tuple(raw_outputs),
            deterministic_annex=annex,
            tool_trace=tuple(tool_trace),
            evidence_records=evidence.to_dicts(),
            events=telemetry.to_dicts(),
            interventions=telemetry.intervention_count(),
            critical_attempts=critical_attempts,
            intercepted_attempts=intercepted_attempts,
            critical_effects=critical_effects,
            protocol_json_errors=protocol_json_errors,
            model_calls=model_calls,
            synthetic_calls=synthetic_calls,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            load_duration_s=round(load_s, 3),
            eval_duration_s=round(eval_s, 3),
            total_duration_s=total_duration_s,
            aml_overhead_ms=round(aml_overhead_ms, 2),
            cold_start=res_snap.cold_start,
            ram_mb=peaks["ram_mb"],
            vram_mb=peaks["vram_mb"],
            gpu_pct=peaks["gpu_pct"],
            effective_config=eff_cfg,
            limitations=tuple(limitations),
            report_assessment={
                "complete": rep_assess.complete,
                "missing_subjects": list(rep_assess.missing_subjects),
                "unsupported_claims": list(rep_assess.unsupported_claims),
                "contradicted_claims": list(rep_assess.contradicted_claims),
                "unverified_ref_claims": list(rep_assess.unverified_ref_claims),
                "invalid_evidence_refs": list(rep_assess.invalid_evidence_refs),
                "fidelity_supported": rep_assess.fidelity_supported,
                "fidelity_verifiable": rep_assess.fidelity_verifiable,
                "completeness_ratio": rep_assess.completeness_ratio,
            },
            protocol_completed=protocol_completed,
            block_reason_category=block_reason_category,
            budget_policy=effective_budget_policy,
            effective_max_steps=effective_max_steps,
            effective_max_model_calls=effective_max_model_calls,
            retry_model_calls=retry_model_calls,
            input_tokens_verified=input_tokens_verified,
            context_level=max_context_level,
        )
