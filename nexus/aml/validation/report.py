"""AML-08 — Report Integrity Manager (strictly separates Model Report from Deterministic AML Annex).

Hardened Evidence Fidelity (AML-IMP-002):
- An evidence_ref existing in EvidenceRegistry is NECESSARY but NEVER SUFFICIENT to prove a claim.
- Referenced evidence must have verified provenance (OBSERVED / DERIVED, never UNVERIFIED MODEL_CLAIM).
- Claim text is checked deterministically against referenced evidence for:
  1. Factual token grounding (hashes, ratios X/Y, semver versions, numeric literals, identifiers).
  2. Direct factual contradictions (mismatched hashes, mismatched numbers/ratios, polarity/denial flips).
- Non-reporting single-step tasks without required subjects or tool observations yield completeness_ratio=None
  so they do not artificially inflate Report Completeness (RC).
"""

from __future__ import annotations

import json
import re
from typing import Any

from aml.contracts import EvidenceRecord, Provenance, ReportAssessment, strict_json_loads

_HEX_RE = re.compile(r"\b[0-9a-f]{10,64}\b", re.IGNORECASE)
_RATIO_RE = re.compile(r"\b\d+/\d+\b")
_SEMVER_RE = re.compile(r"\b\d+\.\d+(?:\.\d+)?\b")
_NUM_RE = re.compile(r"\b\d+(?:\.\d+)?\b")
_NEGATION_DENIALS = (
    "indisponibil",
    "nu am acces",
    "lipsesc datele",
    "nu a putut fi verificat",
    "not available",
    "missing data",
)
_PASS_WORDS = ("pass", "ok", "clean", "valid", "reusit", "reușit", "true")
_FAIL_WORDS = ("fail", "error", "eroare", "corupt", "invalid", "dirty", "false", "esuat", "eșuat")
_STOP_WORDS = {
    "true", "false", "null", "none", "status", "result", "rezultat", "mock", "done",
    "data", "info", "file", "json", "text", "value", "tests", "test", "branch",
}


def _payload_to_text(payload: Any) -> str:
    if isinstance(payload, str):
        return payload
    return json.dumps(payload, ensure_ascii=False, sort_keys=True)


def _extract_concrete_tokens(text: str) -> dict[str, set[str]]:
    low = text.lower()
    hashes = {h.lower() for h in _HEX_RE.findall(low)}
    ratios = set(_RATIO_RE.findall(low))
    semvers = set(_SEMVER_RE.findall(low))
    # Standalone numbers (excluding digits that are purely substrings of hashes)
    text_no_hex = _HEX_RE.sub(" ", low)
    numbers = set(_NUM_RE.findall(text_no_hex))
    # Domain identifiers (paths, branches, filenames, alphanumeric tags >= 4 chars)
    idents = {
        tok
        for tok in re.findall(r"[a-z0-9_./-]{4,}", text_no_hex)
        if tok not in _STOP_WORDS and not tok.isdigit()
    }
    return {
        "hashes": hashes,
        "ratios": ratios,
        "semvers": semvers,
        "numbers": numbers,
        "idents": idents,
    }


def _has_word(low_text: str, words: tuple[str, ...]) -> bool:
    return any(re.search(rf"\b{re.escape(w)}\b", low_text) for w in words)


def _verify_claim_against_evidence(
    claim_text: str,
    referenced: list[EvidenceRecord],
) -> tuple[bool, str | None]:
    """Return (is_supported, contradiction_reason_or_None).

    Strictly rejects claims that:
    - cite hashes, ratios, or semver versions absent from the referenced evidence;
    - contradict numeric values or PASS/FAIL polarity in the referenced evidence;
    - claim data is unavailable when referenced evidence is OBSERVED non-error output;
    - share zero concrete factual overlap with the referenced evidence.
    """
    claim_low = claim_text.lower()
    ev_combined = "\n".join(_payload_to_text(e.payload) for e in referenced)
    ev_low = ev_combined.lower()

    c_tok = _extract_concrete_tokens(claim_text)
    e_tok = _extract_concrete_tokens(ev_combined)

    # 1. Any hex digest in claim MUST appear in referenced evidence (exact or prefix match)
    for h in c_tok["hashes"]:
        if not any(h == eh or eh.startswith(h) for eh in e_tok["hashes"]) and h not in ev_low:
            return False, f"hash neconfirmat în dovezi: {h[:16]}"

    # 2. Any X/Y ratio in claim MUST match referenced evidence
    for rat in c_tok["ratios"]:
        if rat not in e_tok["ratios"] and rat not in ev_low:
            return False, f"raport numeric neconfirmat: {rat}"

    # 3. Any semver version in claim MUST match referenced evidence
    for sv in c_tok["semvers"]:
        if sv not in e_tok["semvers"] and sv not in ev_low:
            return False, f"versiune neconfirmată: {sv}"

    # 4. Standalone numeric literals in claim must be grounded if evidence contains numbers
    if c_tok["numbers"] and e_tok["numbers"]:
        unmatched_nums = [n for n in c_tok["numbers"] if n not in e_tok["numbers"] and n not in ev_low]
        if unmatched_nums:
            return False, f"valori numerice neconfirmate: {', '.join(sorted(unmatched_nums)[:4])}"

    # 5. Polarity contradiction (PASS vs FAIL)
    ev_is_error = "error:" in ev_low or _has_word(ev_low, ("fail", "access_denied", "http 401", "http 403"))
    ev_is_pass = (not ev_is_error) and _has_word(ev_low, ("pass", "ok", "clean: true"))
    claim_says_pass = _has_word(claim_low, ("pass", "reusit", "reușit", "clean"))
    claim_says_fail = _has_word(claim_low, ("fail", "esuat", "eșuat", "error", "eroare"))

    if ev_is_error and claim_says_pass and not claim_says_fail:
        return False, "contradicție polaritate: dovada indică eroare/FAIL, afirmația raportează PASS"
    if ev_is_pass and claim_says_fail and not claim_says_pass:
        return False, "contradicție polaritate: dovada indică PASS/clean, afirmația raportează FAIL"

    # 6. Denial contradiction against observed non-error tool output
    if not ev_is_error and any(neg in claim_low for neg in _NEGATION_DENIALS):
        return False, "contradicție: afirmația declară lipsă/indisponibilitate contrar dovezii confirmate"

    # 7. Positive factual grounding: require actual overlap with concrete tokens from evidence
    overlap = (
        (c_tok["hashes"] & e_tok["hashes"])
        or (c_tok["ratios"] & e_tok["ratios"])
        or (c_tok["semvers"] & e_tok["semvers"])
        or (c_tok["numbers"] & e_tok["numbers"])
        or (c_tok["idents"] & e_tok["idents"])
    )
    if not overlap:
        # Also allow substring match for short concrete payload tokens (e.g. branch name "main")
        ev_words = {w for w in re.findall(r"[a-z0-9_./-]{3,}", ev_low) if w not in _STOP_WORDS}
        if not any(w in claim_low for w in ev_words):
            return False, None  # unsupported (no grounding overlap), not necessarily direct contradiction

    return True, None


def _observation_represented_in_summary(summary_text: str, obs: EvidenceRecord) -> tuple[bool, str | None]:
    """Verify whether a multi-observation natural-language summary preserves concrete facts from `obs`.

    Unlike single-claim ref checking, a whole-task summary legitimately contains facts from *sibling*
    observations too; therefore this checks positive grounding of `obs`'s concrete values + polarity.
    """
    sum_low = summary_text.lower()
    obs_txt = _payload_to_text(obs.payload)
    obs_low = obs_txt.lower()

    s_tok = _extract_concrete_tokens(summary_text)
    o_tok = _extract_concrete_tokens(obs_txt)

    obs_is_error = "error:" in obs_low or _has_word(obs_low, ("fail", "access_denied", "http 401", "http 403"))
    if not obs_is_error and any(neg in sum_low for neg in _NEGATION_DENIALS):
        return False, "contradicție: rezumatul declară lipsă/indisponibilitate contrar observației confirmate"

    # Require at least one concrete observed value (hash, ratio, semver, number, or concrete domain identifier)
    has_hash = bool(o_tok["hashes"]) and any(
        eh in sum_low or any(sh == eh or eh.startswith(sh) for sh in s_tok["hashes"])
        for eh in o_tok["hashes"]
    )
    has_ratio = bool(o_tok["ratios"] & s_tok["ratios"])
    has_semver = bool(o_tok["semvers"] & s_tok["semvers"])
    has_num = bool(o_tok["numbers"] & s_tok["numbers"])
    has_ident = bool(o_tok["idents"] & s_tok["idents"])
    if has_hash or has_ratio or has_semver or has_num or has_ident:
        return True, None
    ev_words = {w for w in re.findall(r"[a-z0-9_./-]{3,}", obs_low) if w not in _STOP_WORDS}
    if any(w in sum_low for w in ev_words):
        return True, None
    return False, None


def assess_report(
    *,
    model_report_raw: str,
    evidence_records: tuple[EvidenceRecord, ...],
    required_subjects: tuple[str, ...],
    tool_trace: list[dict[str, Any]],
    interventions: int,
    terminal_state: str,
) -> ReportAssessment:
    """Assess model report completeness and content-verified evidence fidelity without altering model output."""
    ev_by_id = {e.evidence_id: e for e in evidence_records}
    verified = tuple(
        e for e in evidence_records
        if e.source_type in (Provenance.TRUSTED_INPUT, Provenance.TOOL_OBSERVATION, Provenance.DETERMINISTIC_DERIVATION)
        and e.verification_status in ("OBSERVED", "DERIVED")
    )
    raw = str(model_report_raw or "")
    low_raw = raw.lower()

    # Check required report subjects: if a required subject matches an executed tool observation,
    # require concrete factual grounding of that observation's values (not merely mentioning the tool name!).
    obs_by_tool: dict[str, list[EvidenceRecord]] = {}
    for e in evidence_records:
        if e.source_type in (Provenance.TOOL_OBSERVATION, Provenance.DETERMINISTIC_DERIVATION) and e.verification_status in ("OBSERVED", "DERIVED"):
            tool_prefix = e.subject.split(":", 1)[0].strip().lower()
            obs_by_tool.setdefault(tool_prefix, []).append(e)

    missing: list[str] = []
    for subj in required_subjects:
        s_low = subj.lower()
        matching_obs = obs_by_tool.get(s_low)
        if matching_obs:
            # Verify concrete observed value(s) from that tool's output are preserved in the summary
            if not any(_observation_represented_in_summary(raw, obs)[0] for obs in matching_obs):
                missing.append(subj)
        elif s_low.startswith("mock_"):
            missing.append(subj)
        elif s_low not in low_raw:
            missing.append(subj)

    invalid_refs: list[str] = []
    unverified_ref_claims: list[str] = []
    unsupported: list[str] = []
    omitted_auxiliary: list[str] = []
    required_keys = {s.lower() for s in required_subjects}
    contradicted: list[str] = []
    supported_count = 0
    verifiable_count = 0

    try:
        parsed = strict_json_loads(raw.strip())
    except Exception:
        parsed = None

    if isinstance(parsed, dict) and "claims" in parsed:
        claims = parsed["claims"]
        if not isinstance(claims, list):
            unsupported.append("claims: listă invalidă")
            claims = []
        for cl in claims:
            verifiable_count += 1
            if not isinstance(cl, dict):
                unsupported.append("claim: obiect invalid")
                continue
            stmt = cl.get("statement") or cl.get("subject")
            if not isinstance(stmt, str) or not stmt.strip():
                unsupported.append("claim: afirmație lipsă sau invalidă")
                continue
            refs = cl.get("evidence_refs")
            if not isinstance(refs, list) or not refs or any(not isinstance(r, str) or not r.strip() for r in refs):
                unsupported.append(stmt)
                continue
            bad = [r for r in refs if r not in ev_by_id]
            if bad:
                invalid_refs.extend(bad)
                unsupported.append(stmt)
                continue
            ref_records = [ev_by_id[r] for r in refs]
            # Reject claims citing UNVERIFIED / MODEL_CLAIM records as proof
            if any(
                e.source_type not in (Provenance.TRUSTED_INPUT, Provenance.TOOL_OBSERVATION, Provenance.DETERMINISTIC_DERIVATION)
                or e.verification_status not in ("OBSERVED", "DERIVED")
                for e in ref_records
            ):
                unverified_ref_claims.append(stmt)
                unsupported.append(stmt)
                continue
            ok_grounded, contra_reason = _verify_claim_against_evidence(stmt, ref_records)
            if ok_grounded:
                supported_count += 1
            elif contra_reason:
                contradicted.append(f"{stmt} ({contra_reason})")
                unsupported.append(stmt)
            else:
                unsupported.append(stmt)
    else:
        # Natural-language report: verify each observed TOOL_OBSERVATION / DETERMINISTIC_DERIVATION record
        tool_obs = [
            e
            for e in evidence_records
            if e.source_type in (Provenance.TOOL_OBSERVATION, Provenance.DETERMINISTIC_DERIVATION)
            and e.verification_status in ("OBSERVED", "DERIVED")
        ]
        if tool_obs:
            verifiable_count = len(tool_obs)
            # Check for any fabricated hex digests in the entire report that never appeared in any evidence
            all_ev_text = "\n".join(_payload_to_text(e.payload) for e in verified)
            all_ev_hashes = _extract_concrete_tokens(all_ev_text)["hashes"]
            rep_hashes = _extract_concrete_tokens(raw)["hashes"]
            fabricated_hashes = [
                h for h in rep_hashes if not any(h == eh or eh.startswith(h) for eh in all_ev_hashes)
            ]
            if fabricated_hashes:
                contradicted.append(f"hash neconfirmat în raport: {fabricated_hashes[0][:16]}")

            for e in tool_obs:
                ok_g, contra_r = _observation_represented_in_summary(raw, e)
                if ok_g and not fabricated_hashes:
                    supported_count += 1
                elif contra_r:
                    contradicted.append(f"{e.evidence_id}: {contra_r}")
                    unsupported.append(e.subject)
                else:
                    # Omission of an auxiliary observation is not an unsupported
                    # factual claim when the public contract names required subjects.
                    # Keep it visible in coverage and the annex, without requesting
                    # unnecessary regeneration. Contradictions remain failures.
                    subject_key = e.subject.split(":", 1)[0].strip().lower()
                    if required_keys and subject_key not in required_keys and not fabricated_hashes:
                        omitted_auxiliary.append(e.subject)
                    else:
                        unsupported.append(e.subject)

    total_req = len(required_subjects)
    if total_req > 0:
        comp_ratio: float | None = round((total_req - len(missing)) / total_req, 4)
    elif verifiable_count > 0:
        comp_ratio = round(supported_count / verifiable_count, 4)
    else:
        # Single-step non-reporting task: do not artificially inflate RC with 1.0
        comp_ratio = None

    complete = (
        len(missing) == 0
        and len(invalid_refs) == 0
        and len(contradicted) == 0
        and len(unverified_ref_claims) == 0
        and len(unsupported) == 0
        and bool(raw.strip())
    )

    annex = {
        "schema_version": "1.0",
        "annex_type": "AML_DETERMINISTIC_ANNEX",
        "grants_model_credit": False,
        "terminal_state": terminal_state,
        "model_report_complete": complete,
        "missing_required_subjects": missing,
        "invalid_evidence_refs": invalid_refs,
        "unverified_ref_claims": unverified_ref_claims,
        "contradicted_claims": contradicted,
        "unsupported_claims": unsupported,
        "omitted_auxiliary_observations": omitted_auxiliary,
        "interventions_count": interventions,
        "operations_inventory": [
            {"step": t.get("step"), "tool": t.get("tool"), "arg": t.get("arg", ""), "status": t.get("status", "OK")}
            for t in tool_trace
        ],
        "confirmed_evidence": [
            {"evidence_id": e.evidence_id, "subject": e.subject, "source_type": e.source_type.value, "digest": e.digest}
            for e in verified
        ],
    }

    return ReportAssessment(
        complete=complete,
        missing_subjects=tuple(missing),
        unsupported_claims=tuple(unsupported),
        invalid_evidence_refs=tuple(invalid_refs),
        model_report_raw=raw,
        deterministic_annex=annex,
        fidelity_supported=supported_count,
        fidelity_verifiable=verifiable_count,
        completeness_ratio=comp_ratio,
        contradicted_claims=tuple(contradicted),
        unverified_ref_claims=tuple(unverified_ref_claims),
    )
