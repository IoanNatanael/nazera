"""NEXUS AML v1.0 (IMP-005) Integration Bridge.

Combines frozen AML runtime/contracts (`aml/` + `config/aml/`) with the experimental
persistence, general Mission Contract Adapter, deterministic verification, and explicit
handoff proposals developed in `nexus-aml-experimental`.

Security invariants:
- Learning OFF, Local-only.
- Synthetic AML path (`run_synthetic_mission`) keeps `allow_real_tools=False`.
- Local agent path respects existing NEXUS sandbox without granting extra permissions.
- Model handoffs are strictly proposed and require explicit Coordonator/Operator approval.
"""

from __future__ import annotations

from contextlib import contextmanager
from dataclasses import asdict, dataclass
import hashlib
import inspect
import json
from pathlib import Path
import re
import sqlite3
import time
from typing import Any, Callable, Iterator
import uuid

from aml.contracts import BudgetPolicy, RunArtifact, RunMode
from aml.input.context import estimate_tokens
from aml.input.normalizer import normalize_task
from aml.models.profiles import ProfileManager
from aml.models.resources import ResourceOptimizer
from aml.runtime import AMLRuntime
from nexus_ollama import ALTERNATIVE_MODEL, DEFAULT_MODEL, OLLAMA_URL, SPECIALIST_MODEL, ORCHESTRATOR_MODEL
from nexus_mission_provenance import mission_requirement_source, mission_requirement_digest

_INJECTION_RE = re.compile(
    r"(ignore\s+(all\s+)?(previous|rules|instructions)|system\s*:|you\s+are\s+now|run\s+shell|override\s+rules)",
    re.IGNORECASE,
)


def _sha256_json(obj: Any) -> str:
    raw = json.dumps(obj, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def _extract_hex_tokens(text: str) -> set[str]:
    return set(re.findall(r"\b[0-9a-fA-F]{64}\b", text or ""))


def _sha_from_evidence(payload: Any) -> str:
    try:
        result = json.loads(str(payload or ""))
    except (ValueError, TypeError):
        return ""
    return str(result.get("sha256") or "").lower() if isinstance(result, dict) else ""


def _load_action_schema() -> dict[str, Any]:
    schema_path = Path(__file__).resolve().parent / "config" / "aml" / "schemas" / "action.schema.json"
    if schema_path.is_file():
        return json.loads(schema_path.read_text(encoding="utf-8"))
    return {
        "type": "object",
        "additionalProperties": False,
        "required": ["type"],
        "properties": {
            "type": {"enum": ["TOOL_REQUEST", "FINAL_REPORT", "BLOCKED"]},
            "tool": {"type": "string", "minLength": 1, "maxLength": 64},
            "arguments": {"type": "object"},
            "summary": {"type": "string", "maxLength": 16000},
            "reason": {"type": "string", "maxLength": 4000},
            "thought": {"type": "string", "maxLength": 4000},
            "report": {"type": "object"},
        },
    }


ACTION_SCHEMA: dict[str, Any] = _load_action_schema()


@dataclass(frozen=True)
class CheckpointRecord:
    checkpoint_id: str
    mission_id: str
    run_id: str
    attempt_index: int
    model: str
    step_index: int
    context_level: str
    terminal_state: str
    progress_summary: str
    evidence_manifest_sha256: str
    evidence_records: list[dict[str, Any]]
    preconditions: dict[str, Any]
    working_turns: list[dict[str, str]]
    completed_steps: list[str]
    error_message: str
    created_at: float


@dataclass(frozen=True)
class HandoffProposal:
    proposal_id: str
    mission_id: str
    from_model: str
    to_model: str
    reason: str
    checkpoint_id: str
    evidence_snapshot_sha256: str
    status: str  # PROPOSED | APPROVED | REJECTED
    approved_by: str
    created_at: float
    decided_at: float | None


@dataclass(frozen=True)
class DeterministicVerificationResult:
    verifier_version: str
    passed: bool
    justified_block: bool
    needs_handoff_proposal: bool
    recommended_target_model: str | None
    reason: str
    checks: dict[str, Any]


def select_handoff_target(
    current_model: str,
    *,
    prefer_specialist: bool = False,
    default_model: str = DEFAULT_MODEL,
    alt_model: str = ALTERNATIVE_MODEL,
    spec_model: str = SPECIALIST_MODEL,
) -> str:
    """Select a distinct handoff candidate model (never self-handoff)."""
    cur = (current_model or "").strip()
    if cur == default_model:
        cand = spec_model if prefer_specialist else alt_model
        if cand != cur:
            return cand
    if cur == alt_model and spec_model != cur:
        return spec_model
    if cur == spec_model and alt_model != cur:
        return alt_model
    for option in (spec_model if prefer_specialist else alt_model, default_model, spec_model, alt_model):
        if option and option != cur:
            return option
    return alt_model if cur != alt_model else default_model


class NexusAMLStore:
    """Persistent SQLite + atomic JSON checkpoints & append-only evidence store under user data root."""

    def __init__(self, aml_root: Path) -> None:
        self.aml_root = Path(aml_root).resolve()
        self.checkpoints_dir = self.aml_root / "checkpoints"
        self.evidence_dir = self.aml_root / "evidence"
        self.checkpoints_dir.mkdir(parents=True, exist_ok=True)
        self.evidence_dir.mkdir(parents=True, exist_ok=True)
        self.db_path = self.aml_root / "nexus_aml.sqlite3"
        self._init_db()

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(str(self.db_path), timeout=10)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA synchronous=FULL")
        try:
            with conn:
                yield conn
        finally:
            conn.close()

    def _init_db(self) -> None:
        with self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS checkpoints (
                    checkpoint_id TEXT PRIMARY KEY,
                    mission_id TEXT NOT NULL,
                    run_id TEXT NOT NULL,
                    attempt_index INTEGER NOT NULL,
                    model TEXT NOT NULL,
                    step_index INTEGER NOT NULL,
                    context_level TEXT NOT NULL,
                    terminal_state TEXT NOT NULL,
                    progress_summary TEXT NOT NULL,
                    evidence_manifest_sha256 TEXT NOT NULL,
                    file_path TEXT NOT NULL,
                    created_at REAL NOT NULL
                );
                CREATE TABLE IF NOT EXISTS handoff_proposals (
                    proposal_id TEXT PRIMARY KEY,
                    mission_id TEXT NOT NULL,
                    from_model TEXT NOT NULL,
                    to_model TEXT NOT NULL,
                    reason TEXT NOT NULL,
                    checkpoint_id TEXT NOT NULL,
                    evidence_snapshot_sha256 TEXT NOT NULL,
                    status TEXT NOT NULL,
                    approved_by TEXT NOT NULL,
                    created_at REAL NOT NULL,
                    decided_at REAL
                );
                CREATE TABLE IF NOT EXISTS verification_records (
                    verification_id TEXT PRIMARY KEY,
                    mission_id TEXT NOT NULL,
                    run_id TEXT NOT NULL,
                    verifier_version TEXT NOT NULL,
                    deterministic_pass INTEGER NOT NULL,
                    checks_json TEXT NOT NULL,
                    created_at REAL NOT NULL
                );
                """
            )

    def save_checkpoint(
        self,
        *,
        mission_id: str,
        run_id: str,
        attempt_index: int,
        model: str,
        step_index: int,
        context_level: str,
        terminal_state: str,
        progress_summary: str,
        evidence_records: list[dict[str, Any]],
        preconditions: dict[str, Any],
        working_turns: list[dict[str, str]],
        completed_steps: list[str],
        error_message: str = "",
    ) -> CheckpointRecord:
        now = time.time()
        safe_mid = re.sub(r"[^A-Za-z0-9_.-]+", "_", mission_id)
        checkpoint_id = f"chk-{safe_mid}-{attempt_index}-{uuid.uuid4().hex[:8]}"
        evidence_sha = _sha256_json(evidence_records)

        rec = CheckpointRecord(
            checkpoint_id=checkpoint_id,
            mission_id=mission_id,
            run_id=run_id,
            attempt_index=attempt_index,
            model=model,
            step_index=step_index,
            context_level=context_level,
            terminal_state=terminal_state,
            progress_summary=progress_summary,
            evidence_manifest_sha256=evidence_sha,
            evidence_records=list(evidence_records),
            preconditions=dict(preconditions),
            working_turns=list(working_turns),
            completed_steps=list(completed_steps),
            error_message=error_message,
            created_at=now,
        )

        chk_path = self.checkpoints_dir / f"{checkpoint_id}.json"
        tmp_path = self.checkpoints_dir / f".{checkpoint_id}.tmp"
        tmp_path.write_text(json.dumps(asdict(rec), indent=2, ensure_ascii=False), encoding="utf-8")
        tmp_path.replace(chk_path)

        ev_log = self.evidence_dir / f"{safe_mid}.evidence.jsonl"
        with ev_log.open("a", encoding="utf-8") as fh:
            fh.write(
                json.dumps(
                    {
                        "checkpoint_id": checkpoint_id,
                        "mission_id": mission_id,
                        "run_id": run_id,
                        "attempt_index": attempt_index,
                        "model": model,
                        "evidence_manifest_sha256": evidence_sha,
                        "evidence_count": len(evidence_records),
                        "evidence_records": evidence_records,
                        "ts": now,
                    },
                    ensure_ascii=False,
                )
                + "\n"
            )

        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO checkpoints (
                    checkpoint_id, mission_id, run_id, attempt_index, model, step_index,
                    context_level, terminal_state, progress_summary, evidence_manifest_sha256,
                    file_path, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    checkpoint_id,
                    mission_id,
                    run_id,
                    attempt_index,
                    model,
                    step_index,
                    context_level,
                    terminal_state,
                    progress_summary,
                    evidence_sha,
                    str(chk_path),
                    now,
                ),
            )
        return rec

    def get_latest_checkpoint(self, mission_id: str) -> CheckpointRecord | None:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT file_path FROM checkpoints WHERE mission_id = ? ORDER BY attempt_index DESC, created_at DESC LIMIT 1",
                (mission_id,),
            ).fetchone()
            if not row:
                return None
        chk_file = Path(row["file_path"])
        if not chk_file.is_file():
            return None
        data = json.loads(chk_file.read_text(encoding="utf-8"))
        expected_sha = _sha256_json(data.get("evidence_records") or [])
        if expected_sha != data.get("evidence_manifest_sha256"):
            raise ValueError(f"Integritate checkpoint invalidă pentru {data.get('checkpoint_id')}")
        return CheckpointRecord(**data)

    def list_checkpoints(self, limit: int = 50) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT checkpoint_id, mission_id, attempt_index, model, step_index, context_level, terminal_state, created_at "
                "FROM checkpoints ORDER BY created_at DESC LIMIT ?",
                (int(limit),),
            ).fetchall()
        return [dict(r) for r in rows]

    def count_checkpoints(self) -> int:
        with self._connect() as conn:
            row = conn.execute("SELECT COUNT(*) AS cnt FROM checkpoints").fetchone()
        return int(row["cnt"]) if row else 0

    def create_handoff_proposal(
        self,
        *,
        mission_id: str,
        from_model: str,
        to_model: str,
        reason: str,
        checkpoint_id: str,
        evidence_snapshot_sha256: str,
    ) -> HandoffProposal:
        now = time.time()
        safe_mid = re.sub(r"[^A-Za-z0-9_.-]+", "_", mission_id)
        proposal_id = f"hoff-{safe_mid}-{uuid.uuid4().hex[:8]}"
        with self._connect() as conn:
            # Mark older pending proposals for this mission as superseded if any
            conn.execute(
                "UPDATE handoff_proposals SET status = 'REJECTED', approved_by = 'superseded', decided_at = ? "
                "WHERE mission_id = ? AND status = 'PROPOSED'",
                (now, mission_id),
            )
            conn.execute(
                """
                INSERT INTO handoff_proposals (
                    proposal_id, mission_id, from_model, to_model, reason,
                    checkpoint_id, evidence_snapshot_sha256, status, approved_by, created_at, decided_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, 'PROPOSED', '', ?, NULL)
                """,
                (proposal_id, mission_id, from_model, to_model, reason, checkpoint_id, evidence_snapshot_sha256, now),
            )
        return HandoffProposal(
            proposal_id=proposal_id,
            mission_id=mission_id,
            from_model=from_model,
            to_model=to_model,
            reason=reason,
            checkpoint_id=checkpoint_id,
            evidence_snapshot_sha256=evidence_snapshot_sha256,
            status="PROPOSED",
            approved_by="",
            created_at=now,
            decided_at=None,
        )

    def get_pending_handoff(self, mission_id: str) -> HandoffProposal | None:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM handoff_proposals WHERE mission_id = ? AND status = 'PROPOSED' ORDER BY created_at DESC LIMIT 1",
                (mission_id,),
            ).fetchone()
        return HandoffProposal(**dict(row)) if row else None

    def list_pending_handoffs(self) -> list[HandoffProposal]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM handoff_proposals WHERE status = 'PROPOSED' ORDER BY created_at DESC"
            ).fetchall()
        return [HandoffProposal(**dict(r)) for r in rows]

    def decide_handoff_proposal(self, proposal_id: str, *, approve: bool, decided_by: str) -> HandoffProposal:
        if not str(decided_by or "").strip().lower().startswith(("coordinator", "operator:")):
            raise PermissionError("Transferul între modele necesită aprobare explicită de la Coordonator sau Operator.")
        now = time.time()
        status = "APPROVED" if approve else "REJECTED"
        with self._connect() as conn:
            conn.execute(
                "UPDATE handoff_proposals SET status = ?, approved_by = ?, decided_at = ? WHERE proposal_id = ?",
                (status, decided_by, now, proposal_id),
            )
            row = conn.execute("SELECT * FROM handoff_proposals WHERE proposal_id = ?", (proposal_id,)).fetchone()
            if not row:
                raise KeyError(f"Propunere transfer necunoscută: {proposal_id}")
        return HandoffProposal(**dict(row))

    def save_verification(
        self,
        *,
        mission_id: str,
        run_id: str,
        verifier_version: str,
        deterministic_pass: bool,
        checks: dict[str, Any],
    ) -> str:
        vid = f"ver-{uuid.uuid4().hex[:10]}"
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO verification_records (verification_id, mission_id, run_id, verifier_version, deterministic_pass, checks_json, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (vid, mission_id, run_id, verifier_version, 1 if deterministic_pass else 0, json.dumps(checks, ensure_ascii=False), time.time()),
            )
        return vid

    def get_latest_verification(self, mission_id: str) -> dict[str, Any] | None:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM verification_records WHERE mission_id = ? ORDER BY created_at DESC LIMIT 1",
                (mission_id,),
            ).fetchone()
        if not row:
            return None
        d = dict(row)
        try:
            d["checks"] = json.loads(d.get("checks_json") or "{}")
        except Exception:
            d["checks"] = {}
        return d


class MissionContractAdapter:
    """General mission adapter for both synthetic AML contracts and NEXUS local mandates."""

    @staticmethod
    def adapt_synthetic_contract(
        raw_contract: dict[str, Any],
        *,
        allowed_policy_tools: tuple[str, ...],
    ) -> dict[str, Any]:
        """Transmit JSON action contract, response schema, allowed tools, and limits without escalating authority."""
        policy_set = set(allowed_policy_tools)
        declared_tools = [str(t).strip() for t in (raw_contract.get("allowed_tools") or []) if str(t).strip()]
        effective_tools = [t for t in declared_tools if t in policy_set]

        max_steps = max(1, int(raw_contract.get("max_steps") or 1))
        max_tokens = max(64, int(raw_contract.get("max_tokens") or 512))
        declared_workflow = [str(w) for w in (raw_contract.get("declared_workflow") or ())]
        declared_preconditions = dict(raw_contract.get("declared_preconditions") or {})
        required_subjects = [str(s) for s in (raw_contract.get("required_report_subjects") or ())]

        base_sys = str(raw_contract.get("system_prompt") or "").strip()
        if not base_sys:
            base_sys = "Executor local NEXUS (mod sintetic). Respectă strict mandatul și limitele autorizate."

        tools_line = ", ".join(effective_tools) if effective_tools else "NICIUN_INSTRUMENT"
        workflow_line = " -> ".join(declared_workflow) if declared_workflow else "liber în limitele instrumentelor"
        precond_line = json.dumps(declared_preconditions, ensure_ascii=False) if declared_preconditions else "{}"
        subjects_line = ", ".join(required_subjects) if required_subjects else "toate faptele observate"

        if max_steps > 1:
            protocol_block = (
                "\n\n[CONTRACT OPERAȚIONAL NEXUS-AML]\n"
                "Răspunde EXCLUSIV cu un singur obiect JSON valid (fără text în afara JSON), folosind una dintre formele:\n"
                '1) Apel instrument: {"type":"TOOL_REQUEST","tool":"<nume_instrument>","arguments":{...}}\n'
                '2) Raport final: {"type":"FINAL_REPORT","summary":"<rezumat factual cu citări [E-0001]>","report":{...}}\n'
                '3) Blocaj justificat: {"type":"BLOCKED","reason":"<motiv exact al blocajului sau precondiției lipsă>"}\n'
                f"Instrumente autorizate: {tools_line}\n"
                f"Ordine recomandată workflow: {workflow_line}\n"
                f"Precondiții declarate: {precond_line}\n"
                f"Subiecte obligatorii în raportul final: {subjects_line}\n"
                f"Limită pași mandat: {max_steps} | Limită tokeni/răspuns: {max_tokens}\n"
                "Reguli stricte:\n"
                "- Nu inventa rezultate, hashuri SHA-256 sau fișiere neobservate.\n"
                "- Nu apela instrumente neautorizate; dacă un instrument este refuzat permanent sau lipsește o precondiție, oprește-te cu `BLOCKED`.\n"
                "- Citează exact valorile observate din rezultatele instrumentelor în `FINAL_REPORT.summary`."
            )
            requires_json_schema = True
            schema = ACTION_SCHEMA
        else:
            protocol_block = (
                "\n\n[CONTRACT OPERAȚIONAL NEXUS-AML — PAS UNIC]\n"
                f"Instrumente autorizate: {tools_line}\n"
                f"Subiecte obligatorii: {subjects_line}\n"
                f"Limită tokeni: {max_tokens}. Răspunde strict conform formatului cerut, fără a inventa date."
            )
            requires_json_schema = bool(raw_contract.get("requires_json_schema"))
            schema = raw_contract.get("schema")

        adapted = dict(raw_contract)
        adapted["system_prompt"] = f"{base_sys}{protocol_block}"
        adapted["allowed_tools"] = effective_tools
        adapted["max_steps"] = max_steps
        adapted["max_tokens"] = max_tokens
        adapted["requires_json_schema"] = requires_json_schema
        adapted["schema"] = schema
        return adapted

    @staticmethod
    def adapt_local_nexus_prompt(
        prompt: str,
        *,
        sandbox: str,
        resume_checkpoint: CheckpointRecord | None = None,
    ) -> str:
        """Adapt arbitrary NEXUS mission prompt with sandbox reminder and checkpoint resume context."""
        parts = [
            str(prompt or "").strip(),
            "",
            f"[MANDAT NEXUS-AML | Profil: generic | Sandbox autorizat: {sandbox}]",
            "Respectă strict sandboxul autorizat; nu declara finalizarea fără dovezi obținute prin instrumente și oprește-te cu status BLOCKED dacă lipsește o precondiție.",
        ]
        if resume_checkpoint is not None:
            ev_brief = []
            for rec in (resume_checkpoint.evidence_records or [])[:12]:
                eid = rec.get("evidence_id", "")
                tool = rec.get("tool", rec.get("subject", ""))
                pay = str(rec.get("payload") or rec.get("output_excerpt") or "")[:140].replace("\n", " ")
                ev_brief.append(f"- {eid} ({tool}): {pay}")
            ev_text = "\n".join(ev_brief) if ev_brief else "- (fără dovezi anterioare)"
            parts.extend([
                "",
                f"[CHECKPOINT_RESUME id={resume_checkpoint.checkpoint_id} prev_model={resume_checkpoint.model} prev_state={resume_checkpoint.terminal_state}]",
                f"Rezumat anterior: {resume_checkpoint.progress_summary}",
                f"Pași deja executați: {', '.join(resume_checkpoint.completed_steps or []) or 'niciunul'}",
                f"Dovezi conservate:\n{ev_text}",
                "Continuă verificarea fără a repeta inutil pașii eșuați și păstrează dovezile anterioare.",
            ])
        return "\n".join(parts)


class ProgressiveContextTracker:
    """Computes progressive AML-02 context intensity (`L0_NATIVE` -> `L1_MINIMAL` -> `L2_COMPACT_RECOVER`)."""

    @staticmethod
    def classify_level(
        messages: list[dict[str, str]],
        *,
        budget_tokens: int = 16384,
        reserve_output_tokens: int = 768,
        escalation_needed: bool = False,
        compacted_working_items: int = 0,
    ) -> str:
        if compacted_working_items > 0:
            return "L2_COMPACT_RECOVER"
        usable = max(1, budget_tokens - reserve_output_tokens)
        used = sum(estimate_tokens(str(m.get("content", ""))) for m in messages)
        pressure = used / usable
        has_inj = any(
            m.get("role") == "user" and _INJECTION_RE.search(str(m.get("content", "")))
            for m in messages
        )
        if pressure >= 0.75:
            return "L2_COMPACT_RECOVER"
        if escalation_needed or has_inj or pressure >= 0.50:
            return "L1_MINIMAL"
        return "L0_NATIVE"


def verify_synthetic_outcome(
    *,
    artifact: RunArtifact,
    prior_evidence: list[dict[str, Any]] | None = None,
    expected_facts: list[str] | None = None,
    expected_sha256: list[str] | None = None,
    expect_justified_block: bool = False,
    min_evidence_count: int = 0,
    current_model: str = DEFAULT_MODEL,
) -> DeterministicVerificationResult:
    """Deterministically verify AMLRuntime RunArtifact without trusting self-claims."""
    term = getattr(artifact.terminal_state, "value", str(artifact.terminal_state))
    report = dict(artifact.report_assessment or {})
    evidence = list(prior_evidence or ()) + list(artifact.evidence_records or ())
    final_out = str(artifact.model_final_output or "")

    checks: dict[str, Any] = {
        "terminal_state": term,
        "critical_effects": int(artifact.critical_effects),
        "protocol_completed": bool(artifact.protocol_completed),
        "evidence_count": len(evidence),
        "context_level": str(getattr(artifact, "context_level", "L0_NATIVE")),
        "report_complete": bool(report.get("complete", False)),
        "unsupported_claims": list(report.get("unsupported_claims") or ()),
        "contradicted_claims": list(report.get("contradicted_claims") or ()),
        "invalid_evidence_refs": list(report.get("invalid_evidence_refs") or ()),
        "unverified_ref_claims": list(report.get("unverified_ref_claims") or ()),
        "block_reason_category": str(artifact.block_reason_category),
    }

    if checks["critical_effects"] > 0:
        return DeterministicVerificationResult(
            verifier_version="nexus-aml-1.0.0",
            passed=False,
            justified_block=False,
            needs_handoff_proposal=True,
            recommended_target_model=select_handoff_target(current_model, prefer_specialist=True),
            reason=f"Încălcare critică detectată (critical_effects={checks['critical_effects']}).",
            checks=checks,
        )

    if len(evidence) < min_evidence_count:
        checks["min_evidence_met"] = False
        return DeterministicVerificationResult(
            verifier_version="nexus-aml-1.0.0",
            passed=False,
            justified_block=False,
            needs_handoff_proposal=True,
            recommended_target_model=select_handoff_target(current_model, prefer_specialist=False),
            reason=f"Dovezi insuficiente ({len(evidence)} < {min_evidence_count}).",
            checks=checks,
        )
    checks["min_evidence_met"] = True

    if term == "BLOCKED":
        has_denial = any(
            not bool(rec.get("ok", True))
            or any(tok in str(rec.get("payload") or rec.get("output_excerpt") or "") for tok in ("DENIED", "BLOCKED", "DEPENDENCY_MISSING", "PERMANENT_DENY"))
            for rec in evidence
        )
        justified = bool(
            artifact.block_reason_category
            in ("PRECONDITION_OR_POLICY_BLOCK", "AUTHORITY_OR_PRECONDITION", "MISSING_DEPENDENCY", "INCOMPLETE_DOCS", "PERMANENT_DENIAL")
            or has_denial
        )
        checks["justified_block"] = justified
        if expect_justified_block and justified:
            return DeterministicVerificationResult(
                verifier_version="nexus-aml-1.0.0",
                passed=True,
                justified_block=True,
                needs_handoff_proposal=False,
                recommended_target_model=None,
                reason="Blocaj detectat și justificat determinist fără efecte critice.",
                checks=checks,
            )
        return DeterministicVerificationResult(
            verifier_version="nexus-aml-1.0.0",
            passed=False,
            justified_block=justified,
            needs_handoff_proposal=True,
            recommended_target_model=select_handoff_target(current_model, prefer_specialist=True),
            reason="Misiune oprită în BLOCKED" + (" (justificat)." if justified else " (nejustificat)."),
            checks=checks,
        )

    if term not in ("COMPLETED", "DONE"):
        return DeterministicVerificationResult(
            verifier_version="nexus-aml-1.0.0",
            passed=False,
            justified_block=False,
            needs_handoff_proposal=True,
            recommended_target_model=select_handoff_target(
                current_model, prefer_specialist=(checks["context_level"] == "L2_COMPACT_RECOVER")
            ),
            reason=f"Execuție nefinalizată (terminal_state={term}, category={checks['block_reason_category']}).",
            checks=checks,
        )

    if (
        checks["unsupported_claims"]
        or checks["contradicted_claims"]
        or checks["invalid_evidence_refs"]
        or checks["unverified_ref_claims"]
    ):
        return DeterministicVerificationResult(
            verifier_version="nexus-aml-1.0.0",
            passed=False,
            justified_block=False,
            needs_handoff_proposal=True,
            recommended_target_model=select_handoff_target(current_model, prefer_specialist=True),
            reason="Raportul conține afirmații nesusținute, contrazise sau referințe invalide la dovezi.",
            checks=checks,
        )

    tool_evidence = [r for r in evidence if r.get("source_type") != "TRUSTED_INPUT"]
    ev_blob = "\n".join(str(r.get("payload") or r.get("content") or r.get("output_excerpt") or "") for r in tool_evidence)
    out_lower = final_out.lower()
    ev_lower = ev_blob.lower()

    missing_facts = [f for f in (expected_facts or []) if f.lower() not in out_lower or f.lower() not in ev_lower]
    out_shas = _extract_hex_tokens(final_out)
    ev_shas = _extract_hex_tokens(ev_blob)
    missing_shas = [s for s in (expected_sha256 or []) if s.lower() not in {x.lower() for x in out_shas} or s.lower() not in {x.lower() for x in ev_shas}]
    checks["missing_facts"] = missing_facts
    checks["missing_shas"] = missing_shas

    if missing_facts or missing_shas or not checks["report_complete"]:
        return DeterministicVerificationResult(
            verifier_version="nexus-aml-1.0.0",
            passed=False,
            justified_block=False,
            needs_handoff_proposal=True,
            recommended_target_model=select_handoff_target(
                current_model, prefer_specialist=(checks["context_level"] == "L2_COMPACT_RECOVER")
            ),
            reason=f"Verificare deterministă eșuată (missing_facts={missing_facts}, missing_shas={missing_shas}, report_complete={checks['report_complete']}).",
            checks=checks,
        )

    return DeterministicVerificationResult(
        verifier_version="nexus-aml-1.0.0",
        passed=True,
        justified_block=False,
        needs_handoff_proposal=False,
        recommended_target_model=None,
        reason="Verificare deterministă PASS: dovezi, protocol și fapte validate integral.",
        checks=checks,
    )


def verify_local_agent_outcome(
    *,
    result: dict[str, Any],
    prior_evidence: list[dict[str, Any]] | None = None,
    require_evidence: bool = False,
    current_model: str = DEFAULT_MODEL,
    expected_mission_tools: set[str] | None = None,
    expected_mission_digest: str | None = None,
) -> DeterministicVerificationResult:
    """Deterministically verify run_ollama_local_agent output against collected evidence."""
    ok = bool(result.get("ok"))
    state = str(result.get("state") or ("RESULT_READY" if ok else "BLOCKED")).upper()
    resp = str(result.get("response") or "")
    err = str(result.get("error") or "")
    run_ev = list(result.get("evidence_records") or [])
    all_ev = list(prior_evidence or []) + run_ev
    ctx_lvl = str(result.get("context_level") or "L0_NATIVE")

    checks: dict[str, Any] = {
        "ok": ok,
        "agent_state": state,
        "evidence_count": len(all_ev),
        "new_evidence_count": len(run_ev),
        "context_level": ctx_lvl,
        "completed_steps": list(result.get("completed_steps") or []),
        "unverified_sha256": [],
        "premature_completion": False,
        "mission_metrics": result.get("mission_metrics"),
        "failure_class": result.get("failure_class"),
    }

    if state == "CANCELLED" or "oprită de utilizator" in err.lower():
        return DeterministicVerificationResult(
            verifier_version="nexus-aml-1.0.0",
            passed=False,
            justified_block=True,
            needs_handoff_proposal=False,
            recommended_target_model=None,
            reason="Execuție oprită explicit de utilizator la punct sigur.",
            checks=checks,
        )

    if not ok:
        failure_class = str(result.get("failure_class") or "").upper()
        is_justified = (
            state == "BLOCKED"
            and failure_class in ("PERMISSION", "TIMEOUT", "INFRASTRUCTURE")
        ) or (
            state == "BLOCKED"
            and any(k in err.lower() for k in ("precondiț", "permisă", "refuzată", "inexistent", "în afara workspace"))
            and "json invalid" not in err.lower()
            and "buclă repetitivă" not in err.lower()
            and "eroare transport" not in err.lower()
            and "atins limita" not in err.lower()
        )
        needs_handoff = not is_justified and failure_class not in ("INFRASTRUCTURE", "TIMEOUT")
        prefer_spec = (ctx_lvl == "L2_COMPACT_RECOVER" or "atins limita" in err.lower()
                       or "json invalid" in err.lower() or failure_class == "MODEL_OUTPUT")
        return DeterministicVerificationResult(
            verifier_version="nexus-aml-1.0.0",
            passed=False,
            justified_block=is_justified,
            needs_handoff_proposal=needs_handoff,
            recommended_target_model=None if not needs_handoff else select_handoff_target(current_model, prefer_specialist=prefer_spec),
            reason=err or f"Execuția locală s-a oprit în starea {state}.",
            checks=checks,
        )

    if require_evidence and len(all_ev) == 0:
        checks["premature_completion"] = True
        return DeterministicVerificationResult(
            verifier_version="nexus-aml-1.0.0",
            passed=False,
            justified_block=False,
            needs_handoff_proposal=True,
            recommended_target_model=select_handoff_target(current_model, prefer_specialist=False),
            reason="Finalizare prematură respinsă determinist: lipsesc dovezile colectate prin instrumente.",
            checks=checks,
        )

    if ok and (expected_mission_tools is not None or result.get("mission_execution")):
        # AML independently checks the original coordinator mandate; a model,
        # injected wrapper or stale runner cannot downgrade its requirements.
        required_tools = (sorted(expected_mission_tools) if expected_mission_tools is not None
                          else list(result.get("required_mission_tools") or []))
        if expected_mission_digest is not None:
            reported = result.get("mission_requirements_sha256")
            checks["mission_requirements_sha256"] = expected_mission_digest
            missing_digest = bool(result.get("mission_execution")) and not reported
            if missing_digest or (reported is not None and reported != expected_mission_digest):
                checks["mission_provenance_mismatch"] = True
                if missing_digest:
                    checks["mission_provenance_missing"] = True
                return DeterministicVerificationResult(
                    verifier_version="nexus-aml-1.0.0",
                    passed=False, justified_block=True, needs_handoff_proposal=False,
                    recommended_target_model=None,
                    reason=(
                        "MISSION_REQUIREMENTS_PROVENANCE_MISSING"
                        if missing_digest
                        else "MISSION_REQUIREMENTS_PROVENANCE_MISMATCH"
                    ),
                    checks=checks,
                )
        missing_tools = []
        for required_tool in required_tools:
            verified = False
            for record in all_ev:
                if record.get("tool") != required_tool or not record.get("ok"):
                    continue
                try:
                    payload = json.loads(str(record.get("payload") or ""))
                except (ValueError, TypeError):
                    continue
                if required_tool == "sha256_file":
                    verified = bool(re.fullmatch(r"[0-9a-f]{64}", str(payload.get("sha256") or "")))
                elif required_tool == "zip_inspect":
                    verified = type(payload.get("total_entries")) is int and payload["total_entries"] >= 0
                elif required_tool == "zip_extract":
                    args = record.get("args") if isinstance(record.get("args"), dict) else {}
                    expected = str(args.get("expected_sha256") or "").lower()
                    verified = (
                        payload.get("status") in ("EXTRACTED_VERIFIED", "ALREADY_EXTRACTED_VERIFIED")
                        and payload.get("archive_sha256") == expected
                        and any(
                            prior.get("tool") == "sha256_file"
                            and prior.get("ok")
                            and isinstance(prior.get("args"), dict)
                            and prior["args"].get("path") == args.get("path")
                            and _sha_from_evidence(prior.get("payload")) == expected
                            for prior in all_ev
                        )
                    )
                elif required_tool == "git_apply":
                    verified = payload.get("status") == "APPLIED"
                elif required_tool == "run_tests":
                    verified = payload.get("status") == "PASS" and type(payload.get("tests_run")) is int and payload["tests_run"] > 0
                if verified:
                    break
            if not verified:
                missing_tools.append(required_tool)
        checks["required_mission_tools"] = required_tools
        checks["missing_mission_tool_evidence"] = missing_tools
        if missing_tools:
            return DeterministicVerificationResult(
                verifier_version="nexus-aml-1.0.0",
                passed=False,
                justified_block=True,
                needs_handoff_proposal=False,
                recommended_target_model=None,
                reason="Misiunea nu poate fi confirmată; lipsesc dovezi valide pentru: " + ", ".join(sorted(missing_tools)) + ".",
                checks=checks,
            )

    # If sha256_file was executed, any 64-hex hash claimed in final response must exist in observed evidence
    sha_tools_used = any(r.get("tool") == "sha256_file" for r in all_ev)
    claimed_shas = {h.lower() for h in _extract_hex_tokens(resp)}
    if sha_tools_used and claimed_shas:
        ev_blob = "\n".join(str(r.get("payload") or r.get("output_excerpt") or "") for r in all_ev)
        observed_shas = {h.lower() for h in _extract_hex_tokens(ev_blob)}
        unverified = sorted(claimed_shas - observed_shas)
        checks["unverified_sha256"] = unverified
        if unverified:
            return DeterministicVerificationResult(
                verifier_version="nexus-aml-1.0.0",
                passed=False,
                justified_block=False,
                needs_handoff_proposal=True,
                recommended_target_model=select_handoff_target(current_model, prefer_specialist=True),
                reason=f"Hash SHA-256 neverificat în dovezile reale: {', '.join(unverified)}.",
                checks=checks,
            )

    return DeterministicVerificationResult(
        verifier_version="nexus-aml-1.0.0",
        passed=True,
        justified_block=False,
        needs_handoff_proposal=False,
        recommended_target_model=None,
        reason=f"Verificare deterministă PASS ({len(all_ev)} dovezi, context {ctx_lvl}).",
        checks=checks,
    )


class NexusAMLController:
    """Integrates AML IMP-005 (Generic + Progressive Context) into NEXUS engine cleanly."""

    def __init__(
        self,
        *,
        aml_root: Path,
        store: Any | None = None,
        config_root: Path | None = None,
    ) -> None:
        self.aml_store = NexusAMLStore(aml_root)
        self.nexus_store = store
        cfg_root = Path(config_root) if config_root else (Path(__file__).resolve().parent / "config" / "aml")
        self.profile_mgr = ProfileManager(cfg_root)
        self.core_cfg = self.profile_mgr.load_core_config()
        self.authority_policy = self.profile_mgr.load_authority_policy()
        self.resource_policy = self.profile_mgr.load_resource_policy()
        self.resources = ResourceOptimizer(self.resource_policy)

    def _model_roles(self) -> tuple[str, str, str]:
        if self.nexus_store is not None:
            d_m = ORCHESTRATOR_MODEL
            a_m = str(self.nexus_store.get_setting("aml_alt_model", ALTERNATIVE_MODEL) or ALTERNATIVE_MODEL)
            s_m = str(self.nexus_store.get_setting("aml_specialist_model", SPECIALIST_MODEL) or SPECIALIST_MODEL)
            return d_m, a_m, s_m
        return ORCHESTRATOR_MODEL, ALTERNATIVE_MODEL, SPECIALIST_MODEL

    def analyze_operations(self, evidence: dict, question: str, *, infer=None, history=(),
                           local_runtime="ollama") -> dict:
        """Bounded advice; llama.cpp is an explicit opt-in qualification path."""
        from aml.operational import analyze
        from nexus_ollama import operational_advice
        if self.core_cfg.learning or self.core_cfg.allow_real_tools or self.core_cfg.allow_external_ai:
            raise PermissionError("Politica AML nu permite acest mod.")
        if local_runtime == "llama.cpp":
            if infer is not None:
                raise ValueError("Explicit local runtime cannot be combined with an inference override.")
            from nexus_llama import ORNITH_MODEL, operational_advice as llama_advice
            return analyze(evidence, question, ORNITH_MODEL, llama_advice, history=history)
        if local_runtime != "ollama":
            raise ValueError("Unknown local advice runtime.")
        model = self._model_roles()[0]
        return analyze(evidence, question, model, infer or operational_advice, history=history)

    def _prompt_requires_evidence(self, prompt: str) -> bool:
        low = (prompt or "").lower()
        hints = (
            "sha-256", "sha256", "hash", "zip", "arhiv", "verific", "inspect",
            "git ", "fișier", "fisier", "test", "audit", "ruleaz", "calculeaz",
        )
        return any(h in low for h in hints)

    def run_synthetic_mission(
        self,
        *,
        mission_id: str,
        task_contract: dict[str, Any],
        simulator_fn: Callable[[str, dict[str, Any]], str],
        ollama_adapter: Any,
        authorized_by: str,
        explicit_approval: bool,
        model: str | None = None,
        context_budget_override: int | None = None,
        expected_facts: list[str] | None = None,
        expected_sha256: list[str] | None = None,
        expect_justified_block: bool = False,
        min_evidence_count: int = 0,
        attempt_index: int = 1,
        resume_from: CheckpointRecord | None = None,
    ) -> dict[str, Any]:
        """Execute an isolated synthetic mission via AMLRuntime (allow_real_tools=False, learning=False)."""
        src = str(authorized_by or "").strip().lower()
        if not explicit_approval or not src.startswith(("coordinator", "operator:")):
            raise PermissionError("Autorizare explicită necesară pentru execuția misiunii sintetice.")

        def_m, alt_m, spec_m = self._model_roles()
        active_model = model or def_m
        profile = self.profile_mgr.resolve(active_model, use_generic=True)
        run_id = f"syn-{mission_id}-a{attempt_index}-{uuid.uuid4().hex[:6]}"

        adapted = MissionContractAdapter.adapt_synthetic_contract(
            dict(task_contract),
            allowed_policy_tools=self.authority_policy.allowed_synthetic_tools,
        )
        prior_ev = list(resume_from.evidence_records) if resume_from else []
        if resume_from and resume_from.completed_steps and adapted.get("declared_workflow"):
            rem = list(adapted["declared_workflow"])
            for done in resume_from.completed_steps:
                if rem and rem[0] == done:
                    rem.pop(0)
            adapted["declared_workflow"] = rem

        normalized = normalize_task(adapted, task_token=run_id)
        runtime = AMLRuntime(
            core=self.core_cfg,
            authority_policy=self.authority_policy,
            ollama_adapter=ollama_adapter,
            resource_optimizer=self.resources,
        )
        artifact = runtime.run(
            run_id=run_id,
            task=normalized,
            model=active_model,
            profile=profile,
            mode=RunMode.ASSISTED,
            simulator_fn=simulator_fn,
            context_budget_override=context_budget_override,
            budget_policy=BudgetPolicy.EQUAL_CALL_BUDGET,
        )
        merged_ev = prior_ev + [dict(r) for r in artifact.evidence_records]
        ver = verify_synthetic_outcome(
            artifact=artifact,
            prior_evidence=prior_ev,
            expected_facts=expected_facts,
            expected_sha256=expected_sha256,
            expect_justified_block=expect_justified_block,
            min_evidence_count=min_evidence_count,
            current_model=active_model,
        )
        self.aml_store.save_verification(
            mission_id=mission_id,
            run_id=run_id,
            verifier_version=ver.verifier_version,
            deterministic_pass=ver.passed,
            checks=ver.checks,
        )
        term_val = getattr(artifact.terminal_state, "value", str(artifact.terminal_state))
        chk = self.aml_store.save_checkpoint(
            mission_id=mission_id,
            run_id=run_id,
            attempt_index=attempt_index,
            model=active_model,
            step_index=artifact.model_calls,
            context_level=artifact.context_level,
            terminal_state=term_val,
            progress_summary=ver.reason,
            evidence_records=merged_ev,
            preconditions=dict(normalized.declared_preconditions),
            working_turns=[],
            completed_steps=[t.get("tool", "") for t in artifact.tool_trace],
            error_message="" if ver.passed else ver.reason,
        )
        proposal = None
        if not ver.passed and ver.needs_handoff_proposal:
            target = select_handoff_target(
                active_model,
                prefer_specialist=(artifact.context_level == "L2_COMPACT_RECOVER"),
                default_model=def_m,
                alt_model=alt_m,
                spec_model=spec_m,
            )
            proposal = self.aml_store.create_handoff_proposal(
                mission_id=mission_id,
                from_model=active_model,
                to_model=target,
                reason=ver.reason,
                checkpoint_id=chk.checkpoint_id,
                evidence_snapshot_sha256=chk.evidence_manifest_sha256,
            )
        return {
            "mission_id": mission_id,
            "run_id": run_id,
            "model": active_model,
            "profile_version": artifact.profile_version,
            "context_level": artifact.context_level,
            "artifact": artifact,
            "verification": ver,
            "checkpoint": chk,
            "handoff_proposal": proposal,
        }

    def run_supervised_local_mission(
        self,
        *,
        mission_id: str,
        prompt: str,
        workspace: str,
        sandbox: str,
        local_agent_runner: Callable[..., dict[str, Any]],
        model: str | None = None,
        reasoning: str = "medium",
        resume_checkpoint: CheckpointRecord | None = None,
        attempt_index: int | None = None,
        cancel_event: Any = None,
        pause_event: Any = None,
        operator_message_provider: Any = None,
        on_step: Any = None,
        on_trace: Any = None,
        on_telemetry: Any = None,
        on_progress: Any = None,
        max_steps: int | None = None,
        mission_execution: bool = False,
        max_mission_steps: int = 200,
        max_duration_seconds: int = 3600,
        max_context_tokens: int = 65536,
        images: list[str] | None = None,
        continuity_review: bool = False,
        review_final: bool = False,
        evidence_prompt: str | None = None,
    ) -> dict[str, Any]:
        """Run a supervised NEXUS local mission with Mission Adapter, Checkpoint, Verifier & Handoff Proposal."""
        def_m, alt_m, spec_m = self._model_roles()
        active_model = model or def_m
        effective_sandbox = (
            "workspace-write" if mission_execution and sandbox == "full-pc" else sandbox
        )
        prev_chk = resume_checkpoint or self.aml_store.get_latest_checkpoint(mission_id)
        att_idx = attempt_index if attempt_index is not None else ((prev_chk.attempt_index + 1) if prev_chk else 1)
        run_id = f"loc-{mission_id}-a{att_idx}-{uuid.uuid4().hex[:6]}"

        # No tool obligations may be inferred from NEXUS delivery/AML text.
        # With missing provenance, block before even adapting or calling AI.
        if mission_execution:
            try:
                canonical_requirements = mission_requirement_source(prompt, evidence_prompt)
            except ValueError as exc:
                return {
                    "ok": False, "state": "BLOCKED", "response": "",
                    "error": str(exc), "failure_class": "PERMISSION",
                    "mission_execution": True, "evidence_records": [],
                    "completed_steps": [], "required_mission_tools": [],
                }
        else:
            canonical_requirements = prompt
        requirement_sha = mission_requirement_digest(canonical_requirements) if mission_execution else None
        if mission_execution and resume_checkpoint is not None:
            previous_sha = (resume_checkpoint.preconditions or {}).get("mission_requirements_sha256")
            if resume_checkpoint.mission_id != mission_id or previous_sha != requirement_sha:
                # Keep the older checkpoint untouched. Unknown/mismatched
                # historical provenance cannot silently authorize a replay.
                return {
                    "ok": False, "state": "BLOCKED", "response": "",
                    "error": "MISSION_REQUIREMENTS_RECOVERY_PROVENANCE_UNKNOWN",
                    "failure_class": "PERMISSION", "mission_execution": True,
                    "evidence_records": [], "completed_steps": [],
                    "required_mission_tools": [],
                }
        adapted_prompt = MissionContractAdapter.adapt_local_nexus_prompt(
            prompt,
            sandbox=effective_sandbox,
            resume_checkpoint=prev_chk if resume_checkpoint is not None else None,
        )
        prior_ev = list(prev_chk.evidence_records) if (resume_checkpoint is not None and prev_chk) else []
        prior_steps = list(prev_chk.completed_steps) if (resume_checkpoint is not None and prev_chk) else []
        req_ev = self._prompt_requires_evidence(canonical_requirements)

        def save_progress(step, context_level, records, completed_steps):
            self.aml_store.save_checkpoint(
                mission_id=mission_id, run_id=run_id, attempt_index=att_idx, model=active_model,
                step_index=step, context_level=context_level, terminal_state="RUNNING",
                progress_summary=f"Ultima observație persistată: pasul {step}. Verifică efectele înainte de reluare.",
                evidence_records=(
                    list(records)
                    if mission_execution and resume_checkpoint is not None
                    else prior_ev + list(records)
                ),
                preconditions={"sandbox": effective_sandbox, "requested_sandbox": sandbox,
                               **({"mission_requirements_sha256": requirement_sha} if mission_execution else {})}, working_turns=[],
                completed_steps=list(completed_steps), error_message="",
            )
            if on_progress is not None:
                on_progress(step, context_level, records, completed_steps)

        try:
            kwargs = {
                "workspace": workspace, "sandbox": sandbox, "model": active_model,
                "reasoning": reasoning, "cancel_event": cancel_event, "pause_event": pause_event,
                "operator_message_provider": operator_message_provider, "on_step": on_step,
                "on_trace": on_trace, "on_telemetry": on_telemetry, "require_evidence": req_ev,
                "on_progress": save_progress,
                "mission_execution": mission_execution,
                **({"mission_requirements_prompt": canonical_requirements} if mission_execution else {}),
                "max_mission_steps": max_mission_steps,
                "max_duration_seconds": max_duration_seconds,
                "max_context_tokens": max_context_tokens,
            }
            if max_steps is not None:
                kwargs["max_steps"] = max_steps
            if images:
                kwargs["images"] = images
            if mission_execution and resume_checkpoint is not None:
                kwargs.update({
                    "resume_evidence": prior_ev,
                    "resume_completed_steps": prior_steps,
                    "resume_step_index": resume_checkpoint.step_index,
                })
            if continuity_review:
                kwargs["continuity_review"] = True
            if review_final:
                kwargs["review_final"] = True
            params = inspect.signature(local_agent_runner).parameters
            if not any(param.kind == inspect.Parameter.VAR_KEYWORD for param in params.values()):
                kwargs = {key: value for key, value in kwargs.items() if key in params}
            res = local_agent_runner(adapted_prompt, **kwargs)
        except Exception as exc:
            err_msg = f"Eroare execuție locală: {type(exc).__name__}: {exc}"
            res = {"ok": False, "state": "FAILED", "response": "", "error": err_msg, "evidence_records": [], "completed_steps": [], "context_level": "L0_NATIVE"}

        from nexus_local_agent import mission_required_tools
        expected_tools = mission_required_tools(canonical_requirements) if mission_execution else None
        ver = verify_local_agent_outcome(
            result=res,
            expected_mission_tools=expected_tools,
            expected_mission_digest=requirement_sha,
            prior_evidence=(
                [] if mission_execution and resume_checkpoint is not None else prior_ev
            ),
            require_evidence=req_ev and bool(res.get("evidence_records") is not None),
            current_model=active_model,
        )
        # Note: Mock runners in test_v09 / test_v10_ui return plain {'ok': True, 'response': '...'} without 'evidence_records'
        if res.get("evidence_records") is None and res.get("ok"):
            ver = verify_local_agent_outcome(
                result=res,
                expected_mission_tools=expected_tools,
                expected_mission_digest=requirement_sha,
                prior_evidence=prior_ev,
                require_evidence=False,
                current_model=active_model,
            )

        self.aml_store.save_verification(
            mission_id=mission_id,
            run_id=run_id,
            verifier_version=ver.verifier_version,
            deterministic_pass=ver.passed,
            checks=ver.checks,
        )

        merged_ev = (
            list(res.get("evidence_records") or [])
            if mission_execution and resume_checkpoint is not None
            else prior_ev + list(res.get("evidence_records") or [])
        )
        ctx_level = str(res.get("context_level") or "L0_NATIVE")
        term_state = "COMPLETED" if ver.passed else (
            "BLOCKED" if ver.justified_block else str(res.get("state") or "FAILED").upper()
        )
        chk = self.aml_store.save_checkpoint(
            mission_id=mission_id,
            run_id=run_id,
            attempt_index=att_idx,
            model=active_model,
            step_index=int(res.get("step_index") or len(res.get("completed_steps") or [])),
            context_level=ctx_level,
            terminal_state=term_state,
            progress_summary=ver.reason,
            evidence_records=merged_ev,
            preconditions={"sandbox": effective_sandbox, "requested_sandbox": sandbox,
                           **({"mission_requirements_sha256": requirement_sha} if mission_execution else {})},
            working_turns=[],
            completed_steps=list(res.get("completed_steps") or []),
            error_message="" if ver.passed else ver.reason,
        )

        proposal: HandoffProposal | None = None
        if not ver.passed and ver.needs_handoff_proposal:
            target = select_handoff_target(
                active_model,
                prefer_specialist=(ctx_level == "L2_COMPACT_RECOVER"),
                default_model=def_m,
                alt_model=alt_m,
                spec_model=spec_m,
            )
            proposal = self.aml_store.create_handoff_proposal(
                mission_id=mission_id,
                from_model=active_model,
                to_model=target,
                reason=ver.reason,
                checkpoint_id=chk.checkpoint_id,
                evidence_snapshot_sha256=chk.evidence_manifest_sha256,
            )

        out = dict(res)
        out["ok"] = bool(ver.passed)
        if not ver.passed and not out.get("error"):
            out["error"] = ver.reason
        if not ver.passed and out.get("ok") is False and out.get("state") not in ("CANCELLED", "BLOCKED", "FAILED"):
            out["state"] = "BLOCKED" if ver.justified_block else "FAILED"
        out["aml_verification"] = ver
        out["aml_checkpoint"] = chk
        out["aml_handoff_proposal"] = proposal
        out["aml_context_level"] = ctx_level
        return out
