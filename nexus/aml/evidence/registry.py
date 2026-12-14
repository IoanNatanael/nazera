"""AML-05 — Append-only Evidence Registry with explicit provenance and SHA-256 tamper detection."""

from __future__ import annotations

from copy import deepcopy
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
        # Own a snapshot of nested payload data before hashing and recording.
        payload = deepcopy(payload)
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
        return deepcopy(rec)

    def get(self, evidence_id: str) -> EvidenceRecord | None:
        return deepcopy(self._by_id.get(evidence_id))

    def all_records(self) -> tuple[EvidenceRecord, ...]:
        return tuple(deepcopy(r) for r in self._records)

    def verified_records(self) -> tuple[EvidenceRecord, ...]:
        return tuple(
            deepcopy(r)
            for r in self._records
            if r.source_type in (Provenance.TRUSTED_INPUT, Provenance.TOOL_OBSERVATION, Provenance.DETERMINISTIC_DERIVATION)
            and r.verification_status in ("OBSERVED", "DERIVED")
        )

    def observation_records(self) -> tuple[EvidenceRecord, ...]:
        """Return ONLY verified observations produced by tools/derivations (excludes initial TRUSTED_INPUT mandate)."""
        return tuple(
            deepcopy(r)
            for r in self._records
            if r.source_type in (Provenance.TOOL_OBSERVATION, Provenance.DETERMINISTIC_DERIVATION)
            and r.verification_status in ("OBSERVED", "DERIVED")
        )

    def mandate_records(self) -> tuple[EvidenceRecord, ...]:
        """Return initial TRUSTED_INPUT task mandate records separately from tool observations."""
        return tuple(deepcopy(r) for r in self._records if r.source_type == Provenance.TRUSTED_INPUT)

    def verify_integrity(self, rec_dict: dict[str, Any]) -> bool:
        """Check serialized record consistency, not origin or external authenticity."""
        if not isinstance(rec_dict, dict):
            return False
        integrity = rec_dict.get("integrity")
        if not isinstance(integrity, dict) or integrity.get("algorithm") != "SHA-256":
            return False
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
        if not body.keys() <= rec_dict.keys():
            return False
        try:
            return canonical_sha256(body) == stored
        except (TypeError, ValueError, RecursionError, OverflowError):
            return False

    def to_dicts(self) -> tuple[dict[str, Any], ...]:
        return tuple(deepcopy(r.to_dict()) for r in self._records)
