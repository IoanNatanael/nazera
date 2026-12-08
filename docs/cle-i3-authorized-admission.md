# CLE-I3-BOUNDARY-01 — Authorized admission contract

**Status: detached, synthetic qualification only. No product activation, no ACTIVE, no merge or release.**

Development base: `bf6d369644ca9bf98db0dbe5349542a062b5ea77` (CLE-I1, Draft PR #25). Intended branch: `feature/cle-evidence-adapter`. The prior detached adapter package SHA-256 is `0654e707918add362a6b78b8aa2b59505869c334e767a7abe992d3d44351dc78`. The original Iteration 3 archive SHA-256 is `d9487a27ed989e401c6bad6fdb39c05f2577efd1f37308616000ff86a9f4faa3`. Both original archives remain unchanged. No general Iteration 4 has started.

## 1. Scope and compatibility decision

The approved minimal extension consists of `learning_core/authorized.py` and focused entrypoint/gate changes in `learning_core/engine.py`. `learning_evidence_adapter.py` retains its original verifier and adds terminal-event fields to the auxiliary attestation. `policy.py`, `contract.py`, `release_reader.py`, `store.py`, `budget.py`, `offline.py`, the operational producer, and host files are unchanged. The SQLite schema remains **3**: no DDL, migration, new tables or triggers. The existing immutable evidence records, evidence edges, lesson-experience/evidence edges, decisions and audit log suffice. The auxiliary body has its own version `cle-admission/1.0`; its attestation is `cle-evidence/1.1`. This auxiliary format is not Shared Experience Contract 1.0 and cannot be passed to the existing wire/fixture evidence validators.

The 1.1 auxiliary attestation adds an explicit `interface_version`, `terminal_event_seq`, `terminal_event_digest`, and `terminal_status`. This is necessary to distinguish a renewable lease binding from the immutable operational closure across re-verification. It preserves the exact original terminal receipt digest, binding digest, attestation identity, original experience/evidence references, claim, artifact, verifier, policy, scope, origins and verification time. The previous detached 1.0 records were not admitted; they are not imported as authority. No old archive is regenerated.

## 2. Trust boundary and final host interface

All construction and registration below are **trusted host code only**. Never expose the port, registry, adapter construction, admission, revocation or direct Core internals as model tools, public HTTP endpoints or generic deserialization mechanisms. An opaque identifier is **not a bearer credential** or proof of permission. `obs-ref:` followed by 64 lowercase hexadecimal characters is a non-secret registry reference; possession grants nothing. The actual host must validate its grant against the common authority. The extension adds no second authority.

The existing `learning_evidence_adapter.AuthorityPort` retains `check(binding, operation, reference)`, `terminal_receipt(binding)` and `read_result(binding, expected_digest, expected_size)` as documented in the previous handoff. Its concrete implementation must use the authoritative committed mission closure, `safe_artifacts.read_snapshot`, bounded read, export/classification checks, exact source and current revision, common resource reservation and revocation. No caller path, verifier, receipt or content is accepted by the Core admission API.

The new trusted registry/session interface is in `learning_core.authorized`:

```python
@dataclass(frozen=True)
class AdmissionContext:
    operation: str
    mode: str
    baseline_id: str
    budget_id: str
    store_path: str
    duration_ms: int | None = None
    limit: int | None = None

@dataclass(frozen=True)
class AdmissionGrant:
    adapter: AuthorizedEvidenceAdapter
    request: EvidenceRequest
    claim_json: str  # canonical typed claim, not an attestation

class AdmissionSession(Protocol):
    def resolve(self, handle: str) -> AdmissionGrant | None: ...
    def check(self, handle: str, stage: str) -> AuthorityDecision: ...

class AdmissionPort(Protocol):
    def session(self, context: AdmissionContext) -> ContextManager[AdmissionSession]: ...
```

The optional `admission_port` constructor parameter defaults to None. It is not inferred from mode, an environment variable or an operator boolean. The host resolves only non-secret registry references that belong to its current session, exact authorized observation and store. The grant's adapter must be the actual `AuthorizedEvidenceAdapter`; the adapter request must be the exact `EvidenceRequest`. Core invokes `adapter.verify()` itself each time. It does not accept a precomputed `Decision`, an attestation object, a dictionary, a signature supplied by the agent, or a generic boolean. Only identity equality with `AuthorityDecision.ALLOW` from the installed trusted service permits a stage. Missing/denied/revoked/invalid authority is fail closed.

```python
# Future trusted-host integration example only; do not activate in product.
engine = LearningEngine(store, mode=Mode.SHADOW, budget_id=budget_id,
    baseline_id=baseline_id, isolated_experiment=True, admission_port=port)
# The exact real ExperienceReader projection must already be imported.
key = engine.admit_authorized_observation(handle, duration_ms=duration_ms)
# key refers to a CANDIDATE. There is no promotion here.
state = engine.validate(key, duration_ms=duration_ms)
# Administrative revocation under separately authorized host session:
engine.revoke_authorized_observation(auxiliary_evidence_id)
```

### Common authority reconciliation requirements (Worker GPT II)

- `session(context)` must validate the exact mode, baseline, database, budget, identity and allowed operation, reserve global resources, and acquire the shared exclusion/revocation fence before yielding. The fence must span reader/registry resolution, validation, the SQLite transaction **and its commit**, or the read snapshot until return. It must prevent a conflicting source revision, policy or grant mutation in the final check-to-commit window. For a real host, merely returning an enum or performing two unrelated checks is insufficient. If the common authority cannot supply this contract, do not wire it.
- Lock order: common authority/exclusion first, then Core SQLite transactions. The implementation must avoid re-entering Core write transactions while `check` or the nested adapter port runs; ensure actual deadlines and bounded I/O. Session exit must release the fence after commit/rollback. If a response is lost after commit, repeat the same handle; do not invent a new one.
- `duration_ms` is the requested bounded Core operation duration for admission, validation and retrieval. `limit` is the retrieval limit when applicable. When duration is None (applicability query or safety revocation), the host still imposes its own bounded policy. A session must not grant an unbounded operation. Global accounting must cover the adapter re-verifications and the additional gate recomputation; `evaluate_applicability` and retrieval eligibility checks require host authorization even though the pre-existing Core applicability read API has no local reservation parameter. Admission reserves one Core check; validation of an auxiliary lesson reserves two (adapter verification and gate); retries consume the cost of the new verification, but create no duplicate knowledge/history. No claim is made that the synthetic port implements the product's global budget accounting.
- Resolve the **same immutable observation** across lease renewals/restart. Rebinding the same handle to a different proof is rejected; alias handles cannot duplicate the same proof. The actual registry must durably reconcile its own grants and revocations. Handles are stored as audit references, not credentials. The host must enforce secret/classification guards before data enter the adapter or Learning store.
- The stage `evaluate_gate` precedes the protected gate recomputation, and `promote`/`commit_promotion` guard the positive state transition and final commit. `reuse` and `return_eligible` are read-time checks, not authorization for an operational effect. Actual consumption (T20) must occur inside the same common-authority fence or be freshly rechecked at the sink. Runtime retrieval/consumption is not qualified here. `revoke` and `commit_revocation` require separate administrative authority, even when the proof's ordinary lease is revoked, and must not require learning budget. Revocation of the external grant immediately blocks read-time eligibility; the explicit persistent revocation method is available in the learning scope. Real host reconciliation must implement durable propagation when the product is OFF, stopped or unavailable.

| Session operation | Core stages |
|---|---|
| `admit` | `admit`, `resolve`, `verify`, `verified`, `commit_admission` |
| `validate` | `validate`, `resolve`, `verify`, `verified`, `eligible`, `evaluate_gate`, `promote`, `commit_promotion` |
| `applicability` / `retrieve` | `resolve`, `verify`, `verified`, `eligible`, `evaluate_gate`, `reuse`, `return_eligible` |
| `revoke` | `revoke`, `commit_revocation` |

Each adapter invocation also uses the existing `experience_metadata`, `evidence_metadata`, `mission_terminal`, `read_result`, `evaluate_reference`, and `issue_attestation` checks. No new runtime hooks are included. The trusted port is a required integration boundary, not a sandbox against privileged Python, arbitrary SQL/filesystem writes or compromised host code.

## 3. Persistence and gate invariants

1. Import the original wire observations with the real `ExperienceReader`; source cursor is opaque and existing ingest remains transactional. Never modify normalized or raw `mission_status=UNKNOWN`, `epistemic_status=UNVERIFIED`, `metadata_only`, original `integrity_verified=False`, or original `independence=UNKNOWN`.
2. Admission invokes the installed verifier and binds the exact imported and current source, mission, experience revision/digest, evidence revision/metadata digest, artifact bytes/digest, exact claim, evaluator, reference origin, policy, and separately observed terminal event. It rejects missing/incomplete/legacy/unknown action, stale revisions, unresolved references, mixed fixture history, unsupported scope, and false/incomplete authority. A protected negative oracle result is an admissible counterexample, not a positive observation.
3. Auxiliary evidence ID is `authorized-ev:` + canonical digest of `[source_id, experience_id, experience_revision, evidence_ref, claim_digest]`. Rev 1 is admitted. The body embeds the original attestation for audit and records one evidence edge to the original metadata row. The original `experience_evidence` relation is unchanged; the lesson uses its existing `lesson_experience` relation and cites the auxiliary evidence. The auxiliary record represents only the independent protected mathematical recomputation (`MATHEMATICAL`); `CONFIRMED` belongs to that reference calculation, not the original observation. The reference origin is deterministic from evaluator/method/criterion, inputs and assumptions. Repeated verification or a second source with the same inputs does not multiply independent origins.
4. Admission creates a candidate via existing `_propose`, never a `validated` decision. The auxiliary evidence, edge, lesson, candidate state and audit receipt are inserted in one transaction. Budget reservation is separate and deliberately not refunded on interruption. Repeated identical admitted proof/handle returns the original key without rewriting the proof, duplicating decisions or adding audit receipts. The durable proof comparison excludes only lease-specific binding/receipt digest, attestation ID and time, while retaining the actual terminal event identity/status and all other semantic/integrity fields. Same handle/new proof, same proof/new handle, conflicting revision, changed terminal event or changed evaluator is refused. Future policy changes need a separately authorized version/reconciliation contract, not automatic rewriting of the proof.
5. The existing `validate()` is the only promoter. The isolated auxiliary eligibility branch verifies the complete two-node lineage, exact claim and source experience, policy scope, live host resolution and fresh adapter verification. It requires the source action to have succeeded and a separate valid terminal receipt; it does not pretend the raw mission status was terminal. Only the auxiliary mathematical record is presented as an anchor to `policy.evaluate()`. The original metadata stays in the provenance graph, not in the set of scientific anchors. Core still checks the current policy, existing contradictions and dependency rules. Generic evidence lineage cannot use auxiliary evidence; mixed or derived multi-proof auxiliary lessons and arbitrary source domains are deliberately not qualified. The legacy fixture `Page` entrypoint cannot accept the auxiliary envelope/reserved namespace or mix fixture rows with a real journal; host-enabled validation refuses fixture lessons. This prevents a second promotion path without deleting the original offline fixture tests.
6. Read-time eligibility re-runs the adapter, checks live authorization, original revision, proof identity, revocation, evaluator, policy and the application context. The same guard spans the return check. Missing host after restart gives no eligibility and no auxiliary validation. SHADOW retrieval returns an empty list. No ACTIVE scope is created or activated by this extension; original regression tests retain their preexisting synthetic isolated ACTIVE fixtures.
7. Administrative revocation appends rev 2 of the auxiliary evidence as an immutable tombstone and invokes existing `_affected_by_evidence`/`_suspend` propagation in the same transaction. The original rev 1 is unchanged; replay cannot resurrect it. Explicit revocation is idempotent and needs no learning reservation. A new source experience revision automatically suspends lessons associated with the previous revision through the existing ingest code; a live revision change before ingestion also blocks eligibility. Existing critical-dependency suspension code is reused, not replaced. New derived auxiliary dependency graphs are not qualified.

## 4. Verification evidence and limitations

Executed using local Linux, synthetic SQLite and immutable synthetic artifacts. The journal and evidence-producer source blobs and the unchanged policy were verified against the exact CLE-I1 baseline. There was no persistent user profile, inference, provider, native simulator, Docker, product ACTIVE, runtime wiring or host code modification.

| Suite | Executed result on cumulative delta |
|---|---|
| Original archived Core tests, exact original v0.12.3 pins | 83 collected: **82 PASS, 1 SKIP, 0 FAIL** |
| Evidence Adapter (33 original methods; only engine source pin mechanically updated) | **33/33 PASS** |
| New authorized admission methods | **25/25 PASS** |
| CLE-I1 OFF default and static import check on available partial checkout | 2/2 PASS, **not** a full runtime scan |

The original Core and original adapter were also separately rerun before applying the delta (82 PASS + 1 SKIP; 33 PASS). The one skip is the full autonomous demo, which requires an entire checkout and pinned runtime dependencies. The accepted CLE-I1 test source was reconstructed and its exact Git blob verified, but its complete v0.12.4 runtime dependency chain and the full repository were not available locally. No full v0.12.4 product CI or Windows run is claimed. The archived real reader's journal/evidence module blob IDs are identical to the accepted v0.12.4 producer; the original suite uses its own archived identity pin. The new positive/negative boundary tests use the exact v0.12.4 identity and real reader. Full CI is mandatory after verified application of the delta.

The dedicated new tests exercise: exact arithmetic and ideal DC positive/negative (candidate -> validating -> validated/refuted); original row/cursor/edge equality and source bytes; schema identity and foreign keys; fabricated/serialized attestations and boolean authority rejection; replay, concurrent replay, handle conflict, revision conflict; interruption before commit and lost receipt after commit; live revocation at admission/promotion commit and reuse/return; explicit persistent tombstone and restart; changed source revision, terminal event and artifact; common reference origin; unknown/legacy/missing terminal; fixture rejection; no-port/OFF/OBSERVE; policy revocation and guard lifetime across commit. Positive SHADOW applicability checks are not runtime reuse or ST-33/T20 qualification. The new tests do not activate ACTIVE. The existing original tests exercise their preexisting isolated synthetic ACTIVE cases because the mandate requests their re-execution.

The OFF test's static scan is updated narrowly to allow the detached `learning_evidence_adapter.py` itself to import Core, while rejecting imports of either component by other root runtime modules. No production module was changed. Full repository scan, actual authority, lifecycle/exclusion/lease/budget, classification, persistent host revocation, end-to-end T20, ST-33, performance and migration/rollback operational qualification remain open. The conservative fixture separation and registry-handle lookup use existing JSON row scans; performance on large histories is not measured. No schema migration was necessary for this bounded scope.

No new Git commit/branch/PR or GitHub CI exists. Terminal Git access is blocked by DNS, and Gitleaks is unavailable. The delta is prepared for Codex after baseline and staged Gitleaks/history verification. Do not copy verification logs, local test references, or manifest into the public repo unless separately authorized. No release or merge. No automatic ACTIVE activation.
