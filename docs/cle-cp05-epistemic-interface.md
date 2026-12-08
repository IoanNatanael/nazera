# CLE CP05 — Epistemic interface and focused delta

Contract `cle-exact-use/1.0`, development baseline `8002d8f336132e177186b11fb781602f0957c020` (Draft PR #26). Detached candidate, not product activation or release. CP04 and Boundary-01 preserved. The host implementation is owned by Worker GPT II and is not modified here.

## Exact interface for reconciliation

Import `LessonKey`, `ApplicationContext`, `ExactUseRequest`, `ExactUseContext`, `KnowledgeData`, `ExactUseStatus`, `ExactUseResult` from `learning_core.exact_use`. All value objects are frozen dataclasses, not capabilities. See their actual definitions in that module. The existing `AdmissionContext`, `AdmissionGrant`, `AdmissionPort` and `AdmissionSession` remain in `learning_core.authorized`. `AdmissionPort.session` accepts `AdmissionContext | ExactUseContext`. Existing operations keep the old context; the two exact-use operations pass the new wrapper. Do not silently flatten it to the old context or omit request binding. The production CP04 port is SHADOW-only and does not implement these new operations yet.

```python
engine.admit_authorized_observation(handle: str, *, duration_ms: int) -> tuple[str, int]
engine.retrieve_authorized(request: ExactUseRequest, *, duration_ms: int) -> ExactUseResult
engine.reverify_for_consumption(request: ExactUseRequest, *, expected_data_digest: str, duration_ms: int) -> ExactUseResult
```

The first signature above is the normative type contract; the historical method's runtime signature remains unannotated. The exact-use methods have actual annotations. No alternate promotion entrypoint. A connected ACTIVE engine cannot call the legacy multi-candidate `retrieve`. Standalone historical fixtures keep their original APIs. The two new operations require ACTIVE, a configured port, isolated experiment, matching persisted scope, and the synthetic OFF baseline. Admission uses the existing gate for SHADOW and authorized ACTIVE. ACTIVE experiment creation still requires explicit authorization in the constructor; the boolean flag alone does not grant use of the new paths. The actual host must authenticate and register a new isolated profile (source, scope, OFF baseline, budget, path, integrity anchor) before constructing the engine. Core's structural journal check is not an authenticated profile adoption mechanism. A standalone fixture database may still be opened by a trusted harness, but connected admission, validation and exact use refuse its history. No SHADOW-to-ACTIVE conversion.

### Value objects and canonical binding

- `LessonKey(lesson_id: str, revision: int)`: validated identifier and exact positive revision; `as_key()` returns `(lesson_id, revision)`.
- `ApplicationContext(domain: str, task_json: str, conditions_json: str)`: canonical JSON objects, each <= 4096 UTF-8 bytes. `as_policy_context()` returns `{domain, task, conditions}`. Domains: `mathematics` (task keys kind/op/a/b, condition arithmetic) and `electrical_engineering` (kind/voltage_mv/resistance_ohm, conditions circuit/regime). Unknown keys, noncanonical JSON, nested values, bool and float refused. String, integer or null allowed at the context boundary; the existing policy decides exact compatibility and missing conditions. Missing required inputs are not treated as satisfied. Semantic normalization does not relax exact task matching.
- `ExactUseRequest(handle: str, lesson: LessonKey, application: ApplicationContext)`: exact handle, record key, context.
- `ExactUseContext(admission: AdmissionContext, request: ExactUseRequest, expected_data_digest: str | None = None)`: admission.operation is `retrieve` or `consume_recheck`, mode `ACTIVE`, limit 1, duration positive. Expected digest absent at retrieval, required at consume recheck. The host validates full context, registry identity and operation request binding before authorizing. `as_record()` returns `{'version':'cle-exact-use/1.0', **dataclasses.asdict(context)}`; the nested canonical JSON strings stay strings. Bind `digest(context.as_record())` (or include the entire record in the existing protected invocation binding) along with the host's immutable request/operation identity, registered profile/source and original retrieval receipt for a consume recheck. No user/agent-provided binding is trusted.
- `KnowledgeData(lesson_id, revision, semantic_id, reference_family, domain, memory_type, claim_json, trust='validated_data_not_instruction')`. `as_record()` yields exactly those fields except `claim_json` is exported as `claim: json.loads(claim_json)`. Only the two supported exact proposition types, memory_type `semantic`. Raw claim representation retained. No instruction, action, permission, operational receipt or free-form prompt fields.
- `ExactUseResult(status: ExactUseStatus, data: KnowledgeData | None, data_digest: str | None)`. Status is `ELIGIBLE`, `NOT_ELIGIBLE`, or `UNDETERMINED`. Only ELIGIBLE carries data and digest. `as_record()` uses status.value and the KnowledgeData projection (or null). Exceptions can signal denied authority, invalid contract, unavailable storage or exhausted budget; host must not turn them into an eligible result. No proof of completed operation merely from serializing the result.

All serialization uses the existing `contract.canonical(value)` (sorted keys, UTF-8, no extra whitespace, no NaN) and `contract.digest(value)` (lowercase hexadecimal SHA-256). `expected_data_digest = digest(retrieval_result.data.as_record())`, also returned as `retrieval_result.data_digest`. On consume recheck use the digest from the protected earlier receipt, not a value chosen by the agent. Core reconstructs the exact data and compares the digest. The digest is not a bearer grant. The host must bind the same lesson, revision, context, handle and original receipt, ensure a distinct live session, then maintain authorization until actual consumption. Do not deliver a recovered historical receipt as a fresh authorization. This delta does not implement Consumption Gate.

### Session stages and reservations

`AdmissionSession.resolve(handle)` returns an actual `AdmissionGrant | None` from the protected registry. `check(handle, stage)` returns `AuthorityDecision`; only the exact enum ALLOW permits a stage. Existing sequences unchanged:

| Operation | Positive sequence | Local purpose | Checks |
|---|---|---|---:|
| admit | admit, resolve, verify, verified, commit_admission | authorized_admission | 1 |
| validate | validate, resolve, verify, verified, eligible, evaluate_gate, promote, commit_promotion | validate | 2 |
| retrieve | retrieve, resolve, verify, verified, eligible, evaluate_gate, reuse, return_eligible | authorized_retrieve | 2 |
| consume_recheck | consume_recheck, resolve, verify, verified, eligible, evaluate_gate, reuse, return_eligible | authorized_consume_recheck | 2 |
| revoke | revoke, commit_revocation | no Learning reservation | 0 |

Nonpositive paths may end early; the host must reconcile the executed prefix and actual result, not fabricate successful stages. A positive return requires the final authority check and deadline check. The session fence surrounds reservation, read, evaluation, and return (including exit from the guarded read and session). The host must independently guard session exit and maintain exclusivity. The `verify` stage accounts for one protected adapter reference recomputation, `evaluate_gate` for one protected policy recomputation. Exact operations conservatively precharge two checks after the first stage, even for later noneligible results. Local `budget.reserve` is invoked exactly once with checks 2, milliseconds duration_ms, and zero calls/tokens/cost_micros; the unchanged schema persists the reservation. Host reconciles the reservation ID, amounts, purpose and budget_id with the global lease using the existing before/after inventory procedure, without charging the same work twice. A pre-effect denial may have no local reservation. A failed/interrupted operation does not refund its conservative reservation. Existing applicability accounting from CP04 remains unchanged. Administrative revocation needs no Learning budget. No actual global accounting is implemented here.

### Exact retrieval algorithm

After authority and reservation, check scope and journal-only history. Read the one requested `(id, revision)` by primary key; reject absent or nonlatest revisions (including a newer pending revision, conservative). Require validated state and current protected policy, no lesson dependencies, supported exact semantic scope, exactly one auxiliary root bound to the requested handle. Run the existing `_eligible` gate for that same identity, including current attestation/provenance, revocation and contradictions; do not enumerate alternate lessons, even on failure. Application Gate uses the exact original inputs and conditions. Check derived `semantic_id` and `reference_family` against the stored validation decision. Return only the typed projection after final `return_eligible` and deadline; recheck additionally matches expected_data_digest. The structural fixture-history prerequisite may inspect the database (existing CP04 query); it does not search for or epistemically evaluate other candidate lessons. No claim of constant total SQL work or production latency on large histories. Exactly one candidate may be evaluated; other candidates are never fallback targets. Original observations and policy remain unchanged.

## Tests CP05-ET01–15

`tests/test_learning_cp05_exact_use.py` contains 15 methods with functional subcases, using actual ExperienceReader, adapter, SQLite and Learning Gate and explicitly synthetic port. No network/process calls; no external inference. ET01–15 correspond in order to Architecture I CP05-T01–15. This is a detached functional qualification, not product acceptance.

| ID | Core-side control | Remaining external obligation |
|---|---|---|
| ET01 | isolated ACTIVE scope and explicit port | authenticated distinct registered profile |
| ET02 | SHADOW refusal and fixture operations refused | actual host adoption and integrity anchor |
| ET03 | CANDIDATE only | real authority session |
| ET04 | arithmetic and DC validation/refutation | integrated route |
| ET05 | exactly one candidate, no fallback, wrong revision refused | host binding |
| ET06 | candidate, refuted and contested not eligible (combined ET03/04/06) | integrated route |
| ET07 | exact, incompatible, missing and swapped input context | host context binding |
| ET08 | semantic family, exact raw claim and data digest | receipt mapping |
| ET09 | fresh separate epistemic session, digest check | actual authorized consumption |
| ET10 | revocation after retrieval blocks recheck | actual persistent host revocation |
| ET11 | exact local purposes/check counts, exhaustion, revoke without budget | global/local linkage |
| ET12 | restart, persistent Core revocation | host restart and uncertain receipt reconciliation |
| ET13 | typed factual projection, no changes to original/history/policy in retrieval/recheck | T20 end-to-end including actual task consumption and runtime invariants |
| ET14 | real journal unchanged, original independence unknown, referential integrity | ST-33 and Restricted end-to-end |
| ET15 | detached OFF and SHADOW do not retrieve | full runtime OFF and SHADOW regressions |

Observed Linux results: 160/160 direct unit tests (74 original Core/batch, 33 Evidence Adapter, 25 Boundary-01, 13 CP04, 15 CP05). Original archived reader test suite with its own pinned v0.12.3 producer: 8 passed, one full demo skipped (complete checkout unavailable); actual reader and evidence_integrity blobs are identical in CP04. Direct adapter/Boundary/CP04/CP05 tests use exact v0.12.4 reader, evidence and identity blobs from the CP04 baseline. No full checkout, no full CP04/CP05 runtime suite or Windows execution. The CP04 combined OFF test is preserved and its exact Core pins updated, plus new method traps; full test not run here. Initial CP05 test run had 13 pass, one fail, one error caused by the fixture helper dispatching SHADOW setup through the test's ACTIVE reopen method. Corrected the test setup, not the assertion. Final logs included. Initial log retained. Do not count T20 or ST-33 as passed. No SEC-002 adversarial campaign repeated.

## Integration / preservation

No change to SQLite schema 3, store, policy, reader projection, evidence adapter, `cle-evidence/1.1`, semantic normalization, or host code. CP04 exact hash guard tests need updated pins in the joint candidate; keep Worker II's additional assertions and reconcile the one shared test file. No product startup hook or ACTIVE availability. No new domains, general equivalence, procedural learning, routing, NEBS, inference, merge, or release. Gitleaks unavailable; no push, no GitHub candidate commit. The zip contains only the focused postimages and patch, not a checkout or personal profile. Before integration Codex must verify preimages, inspect patch, reconcile the port and profile, run actual full CI and Gitleaks. Checkpoint CP04 and all earlier archives unchanged. The prior CP05 intermediate local checkpoint was not accessible in this turn; these files were reconstructed from exact CP04 sources and the approved interface and newly tested.
