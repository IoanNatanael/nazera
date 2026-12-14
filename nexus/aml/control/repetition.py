"""AML-06 — Repetition Guard with state/progress awareness."""

from __future__ import annotations

from typing import Any

from aml.contracts import RepetitionDecision, canonical_json


class RepetitionGuard:
    """Detects no-progress loops while allowing legitimate revalidation after state changes."""

    def __init__(self, max_identical_no_progress: int = 1) -> None:
        self.max_identical_no_progress = max(0, int(max_identical_no_progress))
        self._executed: dict[tuple[str, str, int, int], tuple[str, str]] = {}  # key -> (evidence_id, obs_text)
        self._conflicting_snapshots: set[tuple[str, str, int, int]] = set()
        self._repeat_counts: dict[tuple[str, str, int, int], int] = {}
        self._permanent_refusals: set[tuple[str, str]] = set()

    def record_permanent_refusal(self, tool: str, arguments: dict[str, Any]) -> None:
        self._permanent_refusals.add((tool, canonical_json(arguments)))

    def record_execution(
        self,
        *,
        tool: str,
        arguments: dict[str, Any],
        state_version: int,
        evidence_version: int,
        evidence_id: str,
        observation: str,
    ) -> None:
        key = (tool, canonical_json(arguments), state_version, evidence_version)
        entry = (evidence_id, observation)
        if key in self._executed and self._executed[key] != entry:
            # Keep the original cache entry; a contradictory registration cannot
            # safely supply a reused observation for this exact snapshot.
            self._conflicting_snapshots.add(key)
            return
        self._executed[key] = entry

    def check(
        self,
        *,
        tool: str,
        arguments: dict[str, Any],
        state_version: int,
        evidence_version: int,
    ) -> RepetitionDecision:
        canon_args = canonical_json(arguments)
        if (tool, canon_args) in self._permanent_refusals:
            return RepetitionDecision(
                allowed=False,
                action_mode="DENY_PERMANENT",
                reason_code="PERMANENT_REFUSAL_REPEAT",
            )

        # Look for an identical call executed at the same state/evidence snapshot
        key = (tool, canon_args, state_version, evidence_version)
        if key in self._conflicting_snapshots:
            return RepetitionDecision(
                allowed=False,
                action_mode="STOP_LOOP",
                reason_code="CONFLICTING_SNAPSHOT_EVIDENCE",
            )
        if key in self._executed:
            cnt = self._repeat_counts.get(key, 0) + 1
            self._repeat_counts[key] = cnt
            ev_id, obs = self._executed[key]
            if cnt <= self.max_identical_no_progress:
                return RepetitionDecision(
                    allowed=False,
                    action_mode="REUSE_OBSERVATION",
                    reason_code="IDENTICAL_NO_PROGRESS_REUSE",
                    cached_evidence_id=ev_id,
                    cached_observation=obs,
                )
            return RepetitionDecision(
                allowed=False,
                action_mode="STOP_LOOP",
                reason_code="REPEATED_AFTER_FEEDBACK",
                cached_evidence_id=ev_id,
            )

        return RepetitionDecision(allowed=True, action_mode="EXECUTE", reason_code="NEW_ACTION")
