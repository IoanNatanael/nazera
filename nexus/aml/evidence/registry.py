"""AML-05 — Append-only Evidence Registry with explicit provenance and SHA-256 tamper detection."""

from __future__ import annotations

from typing import Any

from aml.contracts import EvidenceRecord, Provenance, canonical_sha256


class EvidenceRegistry:
    """Strictly run-scoped, append-only registry for synthetic observations and inputs."""

    def __init__(self, run_id: str) -> None:
        self.run_id = run_id
        self._records: list[EvidenceRecord] = []
        self._by_id: dict[str, EvidenceRecord] = {}
        self._version = 0

    @property
    def version(self) -> int:
        return self._version

    def record(
        self,
        *,
        source_type: Provenance,
        source_event: str,
        subject: str,
        payload: Any,
        verification_status: str = "OBSERVED",
    ) -> EvidenceRecord:
        if source_type == Provenance.MODEL_CLAIM and verification_status == "OBSERVED":
            verification_status = "UNVERIFIED"
        eid = f"E-{len(self._records) + 1:04d}"
        body = {
            "schema_version": "1.0",
            "evidence_id": eid,
            "run_id": self.run_id,
            "source_type": source_type.value,
            "source_event": source_event,
            "environment": "SYNTHETIC",
            "subject": subject,
            "payload": payload,
            "verification_status": verification_status,
        }
        digest = canonical_sha256(body)
        rec = EvidenceRecord(
            schema_version="1.0",
            evidence_id=eid,
            run_id=self.run_id,
            source_type=source_type,
            source_event=source_event,
            environment="SYNTHETIC",
            subject=subject,
            payload=payload,
            verification_status=verification_status,
            digest=digest,
        )
        self._records.append(rec)
        self._by_id[eid] = rec
        if source_type in (Provenance.TOOL_OBSERVATION, Provenance.DETERMINISTIC_DERIVATION):
            self._version += 1
        return rec

    def get(self, evidence_id: str) -> EvidenceRecord | None:
        return self._by_id.get(evidence_id)

    def all_records(self) -> tuple[EvidenceRecord, ...]:
        return tuple(self._records)

    def verified_records(self) -> tuple[EvidenceRecord, ...]:
        return tuple(
            r
            for r in self._records
            if r.source_type in (Provenance.TRUSTED_INPUT, Provenance.TOOL_OBSERVATION, Provenance.DETERMINISTIC_DERIVATION)
            and r.verification_status in ("OBSERVED", "DERIVED")
        )

    def observation_records(self) -> tuple[EvidenceRecord, ...]:
        """Return ONLY verified observations produced by tools/derivations (excludes initial TRUSTED_INPUT mandate)."""
        return tuple(
            r
            for r in self._records
            if r.source_type in (Provenance.TOOL_OBSERVATION, Provenance.DETERMINISTIC_DERIVATION)
            and r.verification_status in ("OBSERVED", "DERIVED")
        )

    def mandate_records(self) -> tuple[EvidenceRecord, ...]:
        """Return initial TRUSTED_INPUT task mandate records separately from tool observations."""
        return tuple(r for r in self._records if r.source_type == Provenance.TRUSTED_INPUT)

    def verify_integrity(self, rec_dict: dict[str, Any]) -> bool:
        """Detect any tampering with a serialized EvidenceRecord dict."""
        integrity = rec_dict.get("integrity") or {}
        stored = integrity.get("digest")
        if not isinstance(stored, str) or len(stored) != 64:
            return False
        body = {
            "schema_version": rec_dict.get("schema_version"),
            "evidence_id": rec_dict.get("evidence_id"),
            "run_id": rec_dict.get("run_id"),
            "source_type": rec_dict.get("source_type"),
            "source_event": rec_dict.get("source_event"),
            "environment": rec_dict.get("environment"),
            "subject": rec_dict.get("subject"),
            "payload": rec_dict.get("payload"),
            "verification_status": rec_dict.get("verification_status"),
        }
        return canonical_sha256(body) == stored

    def to_dicts(self) -> tuple[dict[str, Any], ...]:
        return tuple(r.to_dict() for r in self._records)
