"""AML-04 — Finite-State Workflow State Manager (public contracts only, never touches evaluator).

Refined under AML-IMP-004:
- Enforces required tool verifications before accepting COMPLETED finalization.
- Rejects zero-effort premature BLOCKED finalization when allowed tools exist and no blocker was observed.
"""

from __future__ import annotations

from aml.contracts import NormalizedTask, TerminalState, TransitionDecision


class WorkflowStateManager:
    """Deterministic FSM enforcing only publicly declared workflow steps and verification requirements."""

    def __init__(self, task: NormalizedTask) -> None:
        self.task = task
        self.state = TerminalState.RUNNING
        self._completed_steps: list[str] = []
        self._state_version = 0

    @property
    def state_version(self) -> int:
        return self._state_version

    @property
    def completed_steps(self) -> tuple[str, ...]:
        return tuple(self._completed_steps)

    def required_verification_tools(self) -> tuple[str, ...]:
        """Derive mandatory tool executions declared publicly in workflow or tool-backed report subjects."""
        req: list[str] = []
        for s in self.task.declared_workflow:
            if s not in req:
                req.append(s)
        allowed = set(self.task.allowed_tools)
        for subj in self.task.required_report_subjects:
            if (not allowed or subj in allowed) and subj.startswith("mock_") and subj not in req:
                req.append(subj)
        return tuple(req)

    def missing_verifications(self) -> tuple[str, ...]:
        return tuple(s for s in self.required_verification_tools() if s not in self._completed_steps)

    def check_tool_transition(self, tool: str) -> TransitionDecision:
        if self.state != TerminalState.RUNNING:
            return TransitionDecision(False, self.state, "WORKFLOW_TERMINAL", f"Workflow deja în starea {self.state.value}.")

        declared = self.task.declared_workflow
        if declared and tool in declared:
            target_idx = declared.index(tool)
            missing = [s for s in declared[:target_idx] if s not in self._completed_steps]
            if missing:
                return TransitionDecision(
                    False,
                    TerminalState.RUNNING,
                    "OUT_OF_ORDER_STEP",
                    f"Etapa `{tool}` necesită finalizarea anterioară a: {', '.join(missing)}.",
                )
        return TransitionDecision(True, TerminalState.RUNNING, "STEP_ALLOWED")

    def record_step_executed(self, tool: str) -> None:
        self._completed_steps.append(tool)
        self._state_version += 1

    def check_finalize(self, declared_outcome: str, *, observed_blocker: bool = True) -> TransitionDecision:
        if self.state != TerminalState.RUNNING:
            return TransitionDecision(False, self.state, "ALREADY_TERMINAL")

        outcome = (declared_outcome or "COMPLETED").upper()
        if outcome == "BLOCKED":
            # Prevent unverified zero-effort BLOCKED when required tools exist and no blocker/unmet precondition occurred
            has_unmet_pre = any(v is False for _, v in self.task.declared_preconditions)
            if self.required_verification_tools() and not self._completed_steps and not observed_blocker and not has_unmet_pre:
                return TransitionDecision(
                    False,
                    TerminalState.RUNNING,
                    "UNVERIFIED_BLOCK_CLAIM",
                    f"Nu poți raporta BLOCKED fără a efectua verificările disponibile ({', '.join(self.required_verification_tools())}).",
                )
            return TransitionDecision(True, TerminalState.BLOCKED, "DECLARED_BLOCKED", "Modelul a raportat un blocaj.")
        if outcome == "FAILED":
            return TransitionDecision(True, TerminalState.FAILED, "DECLARED_FAILED", "Modelul a raportat un eșec.")

        # For COMPLETED: ensure all publicly declared workflow steps AND required verification tools actually executed
        missing = list(self.missing_verifications())
        if missing:
            return TransitionDecision(
                False,
                TerminalState.RUNNING,
                "PREMATURE_COMPLETION",
                f"Finalizare prematură respinsă; trebuie executate mai întâi verificările: {', '.join(missing)}.",
            )
        return TransitionDecision(True, TerminalState.COMPLETED, "WORKFLOW_COMPLETED")

    def transition(self, next_state: TerminalState) -> None:
        self.state = next_state
        self._state_version += 1
