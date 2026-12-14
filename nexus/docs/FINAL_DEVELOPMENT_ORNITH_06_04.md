# NEXUS — ORNITH-06.4 / F08: AML-05 evidence snapshot integrity
2026-12-14 | Parent 41fb7239d8740340d7eba405317feb3f14feb067.

## Findings and correction
The existing frozen EvidenceRecord is shallowly immutable. A mutable nested payload passed to record(), returned from record() or any public reader, or exposed by to_dicts() could be modified outside the registry without creating a new record or incrementing its version. The stored SHA-256 then disagreed with its payload. The serialized integrity checker also ignored the declared algorithm, accepted a missing field when its original value was null, and could raise on malformed metadata.

Reuse the existing registry and digest format. Take a deep copy of the input payload before hashing and keep the internal snapshot private; return detached copies through all public readers and serialization. Reject malformed integrity metadata, absent hashed fields and unserializable data with a false result. Preserve the existing verification-status rules, record sequence and version semantics. Distinct observations of the same subject are retained rather than overwritten, with model claims excluded from the observation view. Conflicting values are not automatically adjudicated; different observations may represent different times or conditions.

The checksum verifies consistency of hashed fields, not external authenticity, truth, or membership in a trusted registry. A party able to rewrite a serialized record and its digest is not detected by this check alone. This increment protects ordinary public API access to nested JSON-like data; it is not protection against arbitrary modification of process memory or direct private-state access. Deep copying may increase memory use; overhead on large payloads is not measured.

## Actual tests
Local snapshot /tmp/nexus-f05, Python 3.13.5 Linux. Original registry.py, contracts.py, runtime.py, report.py and context.py Git blob hashes checked against the prior retrieved GitHub versions. Eight new deterministic test methods using synthetic data.
Before change: 8 methods run, 13 failed assertions (including subtests), 2 errors.
After change:
python -m unittest test_aml_evidence_qualification test_aml_workflow_qualification test_aml_structured_qualification test_aml_context_qualification test_ornith_pair test_ornith_fixture test_executor_fixture test_llama_brain test_ornith_manual_route test_brain_operational test_cco_continuity test_cco_evidence -q
114 tests in 1.046 s, OK. Checks include input and reader isolation, unchanged version, serialized copy isolation, malformed metadata, missing fields, provenance and retention of distinct observations, and checksum scope. No model inference or external provider calls.

Tested Git blobs:
- aml/evidence/registry.py d715b7c2263c3b5904ce8597a0a64bb69e45ace2
- test_aml_evidence_qualification.py 8e0043dc0861ac2aa5e8353c07f2e5aba53eb7ce

## Limits and next step
In-memory synthetic registry only; no durable storage migration, external authenticity guarantee, automatic contradiction resolution, operational Agent integration, full historical regression, or Windows qualification. AML-08 report fidelity and conflict interpretation remain separate work. AML-06 deterministic repetition qualification is next, preserving existing finite budgets and approval boundaries. No new tools or execution routes. No main merge, CI or deployment. Learning OFF; Restricted; Free-only.
