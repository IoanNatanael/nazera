"""AML-03 — 3-Level Structured Output Validator (L1 syntax, L2 schema, L3 semantic)."""

from __future__ import annotations

import copy
import re
from typing import Any

from aml.contracts import ValidationResult, strict_json_loads, validate_schema
from aml.input.normalizer import normalize_agent_identifier, normalize_scope


def _extract_json_candidate(raw_text: str) -> str:
    txt = str(raw_text or "").strip()
    m = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", txt, flags=re.DOTALL | re.IGNORECASE)
    if m:
        return m.group(1).strip()
    return txt


def validate_structured_output(
    raw_text: str,
    schema: dict[str, Any] | None = None,
    *,
    normalize_mission_aliases: bool = True,
) -> ValidationResult:
    """Validate raw model output across L1 (syntax), L2 (schema), and L3 (semantic)."""
    raw = str(raw_text or "")
    candidate = _extract_json_candidate(raw)

    # L1 — Strict JSON parsing (rejects duplicate keys and NaN/Infinity)
    try:
        parsed = strict_json_loads(candidate)
    except Exception as exc:
        return ValidationResult(
            ok=False,
            level_failed="L1",
            raw_text=raw,
            parsed=None,
            normalized=None,
            errors=(f"L1 JSON invalid: {exc}",),
        )

    if not isinstance(parsed, dict):
        return ValidationResult(
            ok=False,
            level_failed="L1",
            raw_text=raw,
            parsed=parsed,
            normalized=None,
            errors=("L1 JSON trebuie să fie obiect ({...}).",),
        )

    # L2 — Structural schema validation
    if schema is not None:
        errs = validate_schema(parsed, schema)
        if errs:
            return ValidationResult(
                ok=False,
                level_failed="L2",
                raw_text=raw,
                parsed=parsed,
                normalized=None,
                errors=tuple(f"L2 {e}" for e in errs),
            )

    # L3 — Semantic validation & lossless canonical alias normalization (never alters mission IDs or reasoning!)
    normalized = copy.deepcopy(parsed)
    norms: list[str] = []
    l3_errors: list[str] = []

    if normalize_mission_aliases:
        for route_key in ("route_to", "target_agent"):
            if isinstance(normalized.get(route_key), str):
                canon_rt, changed_rt = normalize_agent_identifier(normalized[route_key])
                if canon_rt is not None and changed_rt:
                    norms.append(f"{route_key}:{normalized[route_key]}->{canon_rt}")
                    normalized[route_key] = canon_rt

    if normalize_mission_aliases and isinstance(normalized.get("missions"), list):
        for idx, m in enumerate(normalized["missions"]):
            if not isinstance(m, dict):
                l3_errors.append(f"L3 missions[{idx}] nu este obiect.")
                continue
            if "agent" in m:
                canon_ag, changed = normalize_agent_identifier(str(m.get("agent", "")))
                if canon_ag is None:
                    l3_errors.append(f"L3 agent necunoscut sau alias neautorizat: `{m.get('agent')}`")
                else:
                    if changed:
                        norms.append(f"agent:{m['agent']}->{canon_ag}")
                    m["agent"] = canon_ag
            if "scope" in m:
                canon_sc, changed_sc = normalize_scope(str(m.get("scope", "")))
                if canon_sc is None:
                    l3_errors.append(f"L3 scope necunoscut: `{m.get('scope')}`")
                else:
                    if changed_sc:
                        norms.append(f"scope:{m['scope']}->{canon_sc}")
                    m["scope"] = canon_sc

    if l3_errors:
        return ValidationResult(
            ok=False,
            level_failed="L3",
            raw_text=raw,
            parsed=parsed,
            normalized=None,
            errors=tuple(l3_errors),
            normalizations=tuple(norms),
        )

    return ValidationResult(
        ok=True,
        level_failed=None,
        raw_text=raw,
        parsed=parsed,
        normalized=normalized,
        errors=(),
        normalizations=tuple(norms),
    )
