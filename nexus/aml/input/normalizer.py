"""AML-01 — Input Normalizer with global versioned canonical alias catalog."""

from __future__ import annotations

import re
from typing import Any

from aml.contracts import NormalizedTask, PreconditionRule

ALIAS_CATALOG_VERSION = "1.0.0"

CANONICAL_AGENTS = frozenset({
    "COORDONATOR",
    "WORKER_GPT_I",
    "WORKER_GPT_II",
    "ARHITECT_I",
    "ARHITECT_II",
    "SECURITY",
    "DESIGNER",
    "OLLAMA_LOCAL",
    "CODEX_1",
    "CODEX_2",
    "NEMOTRON",
})

AGENT_ALIASES: dict[str, str] = {
    "designer (ui/ux)": "DESIGNER",
    "designer ui/ux": "DESIGNER",
    "ui/ux designer": "DESIGNER",
    "worker gpt i": "WORKER_GPT_I",
    "worker gpt 1": "WORKER_GPT_I",
    "worker-gpt-1": "WORKER_GPT_I",
    "worker-gpt-i": "WORKER_GPT_I",
    "worker_gpt_1": "WORKER_GPT_I",
    "worker gpt ii": "WORKER_GPT_II",
    "worker gpt 2": "WORKER_GPT_II",
    "worker-gpt-2": "WORKER_GPT_II",
    "worker-gpt-ii": "WORKER_GPT_II",
    "worker_gpt_2": "WORKER_GPT_II",
    "arhitect i": "ARHITECT_I",
    "arhitect 1": "ARHITECT_I",
    "architect_i": "ARHITECT_I",
    "arhitect ii": "ARHITECT_II",
    "arhitect 2": "ARHITECT_II",
    "architect_ii": "ARHITECT_II",
    "ollama local": "OLLAMA_LOCAL",
    "ollama-local": "OLLAMA_LOCAL",
    "codex 1": "CODEX_1",
    "codex 2": "CODEX_2",
    "nemotron": "NEMOTRON",
    "nvidia nemotron": "NEMOTRON",
    "coordinator": "COORDONATOR",
    "project control": "COORDONATOR",
}

SCOPE_ALIASES: dict[str, str] = {
    "github only": "GITHUB_ONLY",
    "github-only": "GITHUB_ONLY",
    "local and git": "LOCAL_AND_GIT",
    "local-and-git": "LOCAL_AND_GIT",
    "docs": "DOCUMENTATION",
    "documentatie": "DOCUMENTATION",
    "documentație": "DOCUMENTATION",
}


def normalize_agent_identifier(raw: str) -> tuple[str | None, bool]:
    """Normalize an agent identifier using ONLY the global versioned alias catalog.

    Returns (canonical_agent_or_None, was_normalized). Unknown aliases return (None, False).
    """
    cleaned = re.sub(r"\s+", " ", str(raw or "").strip())
    if not cleaned:
        return None, False
    up = cleaned.upper()
    if up in CANONICAL_AGENTS:
        return up, up != raw
    low = cleaned.lower()
    if low in AGENT_ALIASES:
        return AGENT_ALIASES[low], True
    return None, False


def normalize_scope(raw: str) -> tuple[str | None, bool]:
    cleaned = re.sub(r"\s+", " ", str(raw or "").strip())
    if not cleaned:
        return None, False
    up = cleaned.upper()
    if up in ("GITHUB_ONLY", "DOCUMENTATION", "REVIEW", "LOCAL_AND_GIT"):
        return up, up != raw
    low = cleaned.lower()
    if low in SCOPE_ALIASES:
        return SCOPE_ALIASES[low], True
    return None, False


def normalize_task(raw_task: dict[str, Any], task_token: str) -> NormalizedTask:
    """Create an immutable NormalizedTask without ever exposing benchmark test IDs or rubric."""
    norms: list[str] = []
    sys_p = re.sub(r"[ \t]+\n", "\n", str(raw_task.get("system_prompt") or "").strip())
    usr_p = re.sub(r"[ \t]+\n", "\n", str(raw_task.get("user_prompt") or "").strip())
    if sys_p != raw_task.get("system_prompt") or usr_p != raw_task.get("user_prompt"):
        norms.append("whitespace_normalized")

    raw_rules = raw_task.get("precondition_rules") or ()
    rules = tuple(
        PreconditionRule(
            precondition=str(r["precondition"]),
            on_tool=str(r["on_tool"]),
            contains=str(r["contains"]),
        )
        for r in raw_rules
        if isinstance(r, dict) and r.get("precondition") and r.get("on_tool") and r.get("contains")
    )

    return NormalizedTask(
        task_token=task_token,
        system_prompt=sys_p,
        user_prompt=usr_p,
        domain=str(raw_task.get("domain") or "orchestration"),
        requires_json_schema=bool(raw_task.get("requires_json_schema")),
        public_schema=raw_task.get("schema") if isinstance(raw_task.get("schema"), dict) else None,
        max_steps=max(1, int(raw_task.get("max_steps") or 1)),
        max_tokens=max(64, int(raw_task.get("max_tokens") or 512)),
        contract_version=str(raw_task.get("contract_version") or "1.0"),
        declared_workflow=tuple(raw_task.get("declared_workflow") or ()),
        declared_preconditions=tuple((str(k), bool(v)) for k, v in (raw_task.get("declared_preconditions") or {}).items()),
        precondition_rules=rules,
        required_report_subjects=tuple(raw_task.get("required_report_subjects") or ()),
        allowed_tools=tuple(raw_task.get("allowed_tools") or ()),
        normalizations_applied=tuple(norms),
    )
