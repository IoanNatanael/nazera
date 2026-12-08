> **Historical CLE-I3 handoff (cle-evidence/1.0).** Preserved for provenance. Its statements about the unavailable Core admission path describe the previous candidate. The authoritative cumulative interface, status and test results are in [CLE-I3-BOUNDARY-01](cle-i3-authorized-admission.md). The previous ZIP remains unchanged.

# CLE-I3 — Authorized Evidence Adapter, integration handoff

**Status:** detached implementation, synthetic qualification only. **NO-GO for real promotion and runtime wiring.**

Baseline: `bf6d369644ca9bf98db0dbe5349542a062b5ea77`, Draft PR #25, accepted CLE-I0/I1. Intended destination: `feature/cle-evidence-adapter`, based on that exact SHA. No branch/commit/PR has been created by this delivery. No merge, release, ACTIVE or Learning Core changes. This package is a handoff for a subsequently authorized Codex operation, not a GitHub candidate or a release.

## 1. Baseline and evidence model

All nine archived Core Python files were independently compared by Git blob SHA-1 against the tree of the exact baseline. All match. Original Iteration 3 ZIP SHA-256 remains `d9487a27ed989e401c6bad6fdb39c05f2577efd1f37308616000ff86a9f4faa3`. The real journal and evidence producer modules from v0.12.3 have identical blob IDs at this baseline. The small `identity.py` reference was reconstructed from the baseline's retrieved contents and its Git blob matched exactly. No complete checkout was available. The archive, producer modules, Shared Experience Contract 1.0, Core and the other worker's files are not included as replacements.

Pinned source links:

- [ExperienceReader](https://github.com/IoanNatanael/nazera/blob/bf6d369644ca9bf98db0dbe5349542a062b5ea77/experience_journal.py#L238-L389)
- [Evidence projection](https://github.com/IoanNatanael/nazera/blob/bf6d369644ca9bf98db0dbe5349542a062b5ea77/evidence_integrity.py#L138-L250)
- [Action fingerprint](https://github.com/IoanNatanael/nazera/blob/bf6d369644ca9bf98db0dbe5349542a062b5ea77/autonomous_engine.py#L370-L416)
- [Result artifact and digest](https://github.com/IoanNatanael/nazera/blob/bf6d369644ca9bf98db0dbe5349542a062b5ea77/autonomous_tools.py#L260-L352)
- [Safe snapshot](https://github.com/IoanNatanael/nazera/blob/bf6d369644ca9bf98db0dbe5349542a062b5ea77/safe_artifacts.py#L95-L117)
- [Core release normalization](https://github.com/IoanNatanael/nazera/blob/bf6d369644ca9bf98db0dbe5349542a062b5ea77/learning_core/release_reader.py)
- [Reference policy](https://github.com/IoanNatanael/nazera/blob/bf6d369644ca9bf98db0dbe5349542a062b5ea77/learning_core/policy.py)
- [Core gate](https://github.com/IoanNatanael/nazera/blob/bf6d369644ca9bf98db0dbe5349542a062b5ea77/learning_core/engine.py#L242-L419)

The producer's `get_evidence(id, revision=1)` returns `metadata_only` and `artifact_ref=null`. Revision 1 is implicit if absent in the record. Other revisions are unavailable. `integrity_digest` is the recorded SHA-256 of `result.txt` (not a proof of semantic correctness); `artifact_digests` in the exact experience contain digest and byte size, but no access path. `verification_records` are merely observations/recorded digests. The original numeric tool emits JSON with `expression`, `value`, `unit_label`, `limitation`; `unit_verified` is false in the experience summary. The full action fingerprint binds the omitted unit argument. A mission terminal status is not in this wire projection. A successful action does not imply a completed mission or a validated claim.

## 2. Scope and public contract

`learning_evidence_adapter.py` defines `AuthorizedEvidenceAdapter`, `EvidenceRequest`, `EvidenceRef`, `Binding`, `AuthorityPort`, `AuthorityDecision`, `TerminalReceipt`, `Decision`, `Attestation`, `Access`, and `Verdict`. Auxiliary interface version: `cle-evidence/1.0`. This is a new detached auxiliary contract, not an amendment to Shared Experience Contract 1.0. It is a trusted host-side interface; do not expose its construction, port, or methods through model-facing HTTP, tools, prompts or generic deserialization.

```python
# FUTURE authorized host wiring only; not executable runtime integration here.
# reader, lease_id, source_id and port originate from the trusted host.
adapter = AuthorizedEvidenceAdapter(reader, source_id=source_id,
                                    lease_id=lease_id, authority=port)
request = EvidenceRequest(source_id, mission_id, experience_id,
                          experience_revision, EvidenceRef(evidence_id, 1))
result = adapter.verify(request, exact_typed_claim)
```

The constructor only accepts the host's fixed reader, pinned source identity, a lease ID and a host authority service. `verify()` receives exact reference identities and a typed claim, not a raw experience, evidence, assertion of integrity, authorization flag, evaluator callback, reference answer, or path. The lease ID alone is NOT permission. The port is mandatory for every access. A missing port performs no reader access and returns BLOCKED. Only the exact `AuthorityDecision.ALLOW` from the trusted service admits an operation; a generic boolean does not suffice. The module has no persistence, external network, inference, runtime hook, candidate ingestion, retrieval, policy change, or promotion API.

### AuthorityPort (Worker GPT II / future authorized integration)

| Method | Contract |
|---|---|
| `check(binding, operation, reference=None)` | Return `AuthorityDecision.ALLOW`, `DENY`, or `REVOKED`. Check live lease/session, mode, exclusivity, reservation and remaining resources/deadline, exact source/mission/experience/evidence/claim, policy identity, classification and local destination. The adapter does not implement these authorities. |
| `terminal_receipt(binding)` | Return `TerminalReceipt` from an independently checked, committed mission terminal event, current revision and authorized source, or `None`. Never invent a terminal status from `succeeded`. |
| `read_result(binding, expected_digest, expected_size)` | Resolve only the bound `result.txt` from the host-owned manifest and authorized workspace; use `safe_artifacts.read_snapshot` with exact SHA-256 and size and apply export_guard/classification. Return immutable bytes or `None`. No adapter/caller-provided filesystem path. |

Operations used by `check`: `experience_metadata`, `evidence_metadata` (specific revision ref, including each dependency), `mission_terminal`, `read_result`, `evaluate_reference`, `issue_attestation`. `Binding` contains interface version, lease ID, exact request, canonical claim and its digest, policy ID/version, installed evaluator digest and validator version. Its digest uses Core canonical JSON. Checks bracket each reader/service call, evaluation, and issuance. The host must also bound blocking I/O by the common deadline. Rechecking before and after is not atomic authorization at a later commit/use; no durable authority is conferred by a returned record.

`TerminalReceipt` contains binding digest, source ID, mission ID, exact experience digest, terminal event sequence and digest, and operational status. For this bounded first positive path, only `completed`/`completed_unreviewed` is accepted, with terminal event sequence strictly after the action terminal. The port must validate the current mission status/event against its authoritative source, not a mutable model payload; fixture terminal events do not prove the product's actual lifecycle integration. Other terminal statuses remain unqualified rather than being rewritten. The receipt binds the operational closure; it does not assert scientific validity.

### Decision and auxiliary attestation

The access states distinguish metadata, authorized content access, verified integrity, validation eligibility, unavailable and revoked. `source_access_class` remains `metadata_only` whenever the producer evidence has been read. `content_authorized` is the read authorization observed during the attempt, not a persistent right; it is false on revocation. `integrity_verified` records a successful content hash/size check, not truth. `validation_eligible=True` is limited to this protected reference check, conditional on the trusted-port preconditions; **`core_ingestion_available` and `promotion_authorized` are always false.**

`PASS` = actual exact reference calculation succeeds with a bound artifact, complete known operational record and authorized accesses. `FAIL` = an observed violation or a protected counterexample. `BLOCKED` = missing, unqualified, revoked, stale, unsupported or unavailable input/authority. Missing evidence never produces PASS. Within an authorized closure, a confirmed cycle is not hidden by a missing sibling. No attempt is made to inspect unauthorized information merely to discover additional failures. Negative oracle results produce an auxiliary FAIL attestation for audit only; access/integrity errors do not issue an attestation. Exceptions never return raw messages or artifact bytes.

`Attestation` includes exact source, mission and experience ID/revision/digest; evidence ID/revision and metadata digest; canonical claim and claim digest; artifact SHA-256/size; method, verifier, criterion, evaluator and reference digests; scope, policy and validator versions; original semantic origins, reference semantic origin, dependency refs; observed result, independence classification, terminal receipt digest and verification time (ns since epoch). The reference digest binds the approved method and input/assumption scope, not a fictitious second artifact. Original evidence independence remains UNKNOWN, even when the independent reference computation is CONFIRMED. No additional origin is invented for the original source or physical premises. The reference origin is deterministic from the protected method and its exact inputs, so repeating it is not additional independent evidence. The proof ID is deterministic for the same binding and evidence, with the verification timestamp excluded; separate leases can generate separate proof IDs but not additional reference origins. Host persistence must deduplicate identical proofs without overwriting history. `as_record()` is audit serialization only; never deserialize JSON as authoritative attestation. There is deliberately no `from_record()`.

## 3. Verification procedure and limitations

1. Strict request and wire validation using existing Core contract functions. Match source and mission, exact experience revision and current latest revision; verify raw experience/context digests. Use only evidence revision 1. Check output identity, exact action ID, manifest/digest binding, known producer and observed (not validated) provenance. Unknown/failed/cancelled, incomplete, legacy, epistemically uncertain or contextless experiences are blocked from this first path.
2. Resolve and bound all referenced evidence (`input_evidence_ids`, `dependency_evidence_ids`, `observed_reuse_evidence_ids`); reject cycles, missing or malformed refs. First positive path allows only the root bounded calculation with no evidence dependencies/reuse and no external semantic origin; dependency graphs are observed and checked but not accepted for validation until a suitable policy is authorized. AI claims, candidate-authored tests and reviews are not promoted.
3. Obtain the actual terminal receipt and authorize a bounded result snapshot. Recompute SHA-256 and exact length (max 4096 bytes); compare recorded digest and unique manifest entry. Read content only through the host port. No actual product `safe_artifacts`/export_guard integration is claimed by this package.
4. Strict UTF-8/JSON, no duplicate keys or nonfinite values, exact field allowlist, bounded numeric conversion. Match expression and summary to the source action, context/mission and exact full action fingerprint, including original unit. Supported grammar: two signed decimal integer literals and one `+ - * /` operator. No eval, dynamic script or candidate evaluator. Only unit `1` for arithmetic and `mA` for the ideal DC example. The exact emitted decimal must equal the claimed rational. A rounded 1/3 float does not become an exact rational by assumption; it is BLOCKED. For the resistor, `voltage_mv / resistance_ohm` must match the stated rational `current_ma`; the assumption is explicitly hypothetical single ideal linear resistor at steady DC. The numerical result does not prove a real resistor's behavior or dimensional validity of arbitrary agent inputs.
5. Verify installed `learning_core/policy.py` against the pinned source SHA-256 (canonical LF), check actual file digest/version against the loaded policy identity, then reuse `policy.reference_spec` and its protected `evaluate_arithmetic`/`evaluate_dc_resistor` functions. No duplicated numerical oracle. CRLF checkout is accepted only when canonical source bytes match; actual evaluator digest remains the recorded raw-file digest. Module/source trust and protection against runtime monkeypatching are host/security preconditions. The policy's method/criterion/verifier IDs are reused as defined (the resistor uses exact cross multiplication). No generic scientific or real-world validation.
6. Re-read exact/latest experience, full metadata closure, terminal receipt and policy identity before issuance; recheck authority and return detached attestation. This does not substitute for transactional admission, contradictions/revocation propagation, recovery, or rechecking at application.

Boundaries: maximum 64 evidence refs and recursion depth 24, 4096 bytes per result, literal operand and claim limits imposed by existing Core policy; decimal conversion limits to 40 digits and exponent magnitude 40. No file paths or credentials in results. The only approved synthetic authority is in the test file. Its allow/deny and terminal query simulate the future host boundary, not the real common authority. No protection is claimed against a process already able to modify trusted Python or SQLite files.

## 4. Concrete Core incompatibility: CLE-I3-BOUNDARY-01

Observed in the exact frozen Core, not a speculative design concern:

- `release_reader.adapt_page` stores evidence as `access_class='metadata_only'`, `integrity_verified=False`, `claim_digest=None`, `independence='UNKNOWN'`, and no verification attestations; experience retains `mission_status='UNKNOWN'`, `epistemic_status='UNVERIFIED'` for `not_assessed`, and its original projection. These correct conservative mappings must remain unchanged.
- `LearningEngine.detect()` filters terminal mission statuses and needs a supported observation for its positive path. It cannot consume the auxiliary terminal receipt or verified attestation. `ReferenceObservationExtractor` requires typed observations and matching claim digests, absent in the real release projection.
- `_propose()` only admits evidence refs already in episode lineage; `_eligibility_details()` requires `LEARNING_REDACTED`, terminal complete current experience and nonlegacy/nonunknown status. `_provenance()` requires authorized intact known-provenance evidence; `policy.evaluate()` requires a relevant trusted mathematical/independent-verification anchor in addition to protected recomputation.
- `LearningEngine.ingest()` accepts wire dict pages and a legacy **synthetic fixture** `Page`; neither is an authorized route for production attestation. No public admission method exists. `LearningStore._put` and internal SQL are not alternatives. The auxiliary serialized attestation itself fails `validate_evidence` (as intended).

The dedicated test `test_core_boundary_no_promotion_even_with_valid_attestation` reproduces this: actual reader import into OBSERVE, positive detached adapter PASS, unchanged Core counts, byte-identical source, preserved original metadata, no opportunities in isolated synthetic SHADOW and zero lessons. OFF reads zero. No ACTIVE instance is created. This is a proof of the incompatibility and the preserved gate, not CLE-I3 end-to-end acceptance.

### Proposed minimum remediation — NOT IMPLEMENTED / needs separate authorization

1. Add an explicit **authorized observation/attestation admission** route to the Core boundary (proposed name `admit_authorized_observation`). It must accept only a host-owned opaque proof handle resolved and rechecked through common authority, not a JSON attestation, arbitrary evidence row or boolean. Keep all original experience/evidence projections, statuses, cursor and Shared Experience Contract 1.0 untouched. An authorized host registry must retain exact attestation and terminal receipts, binding/digests, audit history, and revocation. Decide persistence/atomicity design before implementation; do not change schema 3 unilaterally. A generic audit row alone is not authority.
2. Add the narrow authorized-opportunity path for the exact typed claim and independently established terminal mission fact. The core must resolve the separate operational fact rather than replacing `mission_status=UNKNOWN` in the raw experience, and must create only a candidate, not assign SUPPORTED or VALIDATED. The candidate's exact domain, scope and claim are derived from `claim_json` and `validation_scope_json`; the evidence ref must resolve to an actually admitted, versioned attestation lineage. No fixture `Page`, fake experience, or direct private SQL.
3. At the existing Learning Gate, consult the authenticated authorized evidence view/terminal fact in addition to the immutable observations. Integrate the verified reference as a separate evaluation anchor with exact proof/claim binding, preserving UNKNOWN source independence. Extend evidence lineage to reference the original evidence/experience revision and proof identity. Reuse `validate_proposal`, existing `validate`, `policy.evaluate`, contradiction handling and policy checks; no new parallel promotion authority. Any mismatch, unknown dependency, unavailable reference, revoked lease or policy, or stale revision blocks validation. Scope remains exact ground proposition only. Negative attestations may trigger the existing authorized contradiction mechanism after qualification, not direct status writes.
4. Admission, opportunity, decision and audit effects require the common authority, atomic commit/recovery and bounded global Learning allocation; check exact revisions, policy and revocation at commit and eventual consumption, propagate invalidation transitively. Sidecar/SQLite atomicity and crash semantics are unresolved until host/core integration design is approved. The adapter has no method to authorize these actions.

This proposal is a focal remediation of a reproduced interface gap, not authorization of Iteration 4. Do not mark CLE-I3 complete or begin CLE-I4/ACTIVE merely because the detached oracle passes. LC-C06/07, LC-IT-06 end-to-end, LG-09/10/11 and ST-33/T20 remain dependent on authorized integration, independent audit and Project Control.

## 5. Traceability and coverage

| Requirement | Delivered / tested | Remaining gate |
|---|---|---|
| LC-C02 | Separate metadata, authority check, exact byte integrity, scoped eligibility; missing/denied/revoked blocked | Actual host safe snapshot, classification, grant, budget/exclusivity |
| LC-C03 | Auxiliary deterministic attestation with source/evidence/claim/evaluator/reference/criterion/terminal binding | Protected persistence, authenticated admission and revocation at commit |
| LC-C06 | Exact claim and scope for candidate proposal; no candidate created | Authorized proposal/lineage route through Core |
| LC-C07 | Real protected oracle positive/negative, Core unchanged | Existing Learning Gate promotion via authorized evidence view |
| LC-IT-06 | Fake observed verification, mismatched digest/context/claim, non-authoritative JSON rejected | Independent end-to-end test through actual host and gate |
| LG-01/02/03 | Strict wire, exact/latest rev, source and closure checks | Host atomic recheck |
| LG-04/05 | Unknown/incomplete/legacy and noncompleted blocked; operational and epistemic separate | Host terminal proof and real admission |
| LG-06/07/08 | Pinned reference identity, independent computation, no AI/derived roots or cycles; UNKNOWN preserved | Protection of installed evaluator, wider provenance policies |
| LG-09 | Negative actual oracle recorded separately | Authorized contradiction reconciliation/propagation |
| LG-10 | No cursor or store mutations; preserved existing importer in boundary test | Atomic host/Core integration, crash/restart qualification |
| LG-11 | Revocation recheck on reads and issuance, stale revisions blocked | Transitive invalidation and revocation at commit/consumption |
| LG-12 | No promotion API, no ACTIVE, detached, OFF boundary verified | Explicit future promotion authorization |

## 6. Actual test results

The final dedicated suite contains 33 methods (some with subcases), all passed, zero skipped/failed. Environment: Linux x86_64, Python 3.13.5, SQLite 3.46.1. Actual reader and protected policy loaded from byte-matching source references at the baseline, synthetic SQLite journals and artifacts, synthetic host port. Network sockets and subprocess launches were trapped and asserted not called in each dedicated test. No native solver, Docker, real provider, personal profile, production mission, or ACTIVE mode. The full product CI, Windows, actual `safe_artifacts` transport and real common authority were not executed here. Historical accepted PR #25 CI remains distinct and does not qualify this patch.

`test-results.txt` is the final execution log. `synthetic-results.json` contains eight additionally captured cases with exact verdict/reason, source SHA-256 before/after, attestation fields when present and number of content reads. The deliberately negative reference tests expect FAIL; that does not count as a failed test. An earlier diagnostic-order assertion failed while the corrupted context was already rejected by the terminal receipt binding; context validation was moved earlier, and the final suite passes. No claim of independent audit is made.

## 7. Reproduction and publication handoff

The ZIP includes only three intended new repository files:

- `learning_evidence_adapter.py`
- `tests/test_learning_evidence_adapter.py`
- `docs/cle-i3-evidence-adapter.md`

The manifest and two result files are delivery evidence, not automatically part of the repository patch. Confirm the branch does not collide with another worker's work; start a fresh branch at exactly `bf6d369644ca9bf98db0dbe5349542a062b5ea77` or verify the authorized existing branch, then copy only those three files. Never overwrite another worker's files. Verify manifest SHA-256 of each file and the exact baseline reference blobs. In CMD, from the isolated checkout:

```cmd
git status --short
git rev-parse HEAD
py -3 -B -X utf8 -m unittest discover -s tests -p "test_learning_evidence_adapter.py" -v
```

Use the repository's isolated test profile conventions for any separately authorized full CI/regression. Do not activate ACTIVE or access personal data. Before publication run Gitleaks on the staged index and the exact history to be published, inspect the diff, confirm the file allowlist and CI requirements. No branch or push has been done here because the terminal cannot resolve GitHub and Gitleaks is unavailable. The connector was used read-only. The user expressly authorized package handoff in this situation. No remote CI triggered. If the branch or base differs, stop rather than blindly applying changes; reconcile with Project Control.

**Disposition:** detached verifier is a candidate for independent review and host-interface reconciliation. CLE-I3 integration/real promotion remains BLOCKED by the reproduced Core interface gap and missing common authority. Core Iteration 3 and Shared Experience Contract 1.0 remain frozen. No Iteration 4, no v0.13.1, no NEBS, no runtime activation. STANDBY after delivery.
