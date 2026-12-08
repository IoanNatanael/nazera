# NAZERA — Continuous Learning Engine v0.13.0

**Worker GPT I — independent core candidate, iteration 3 (2026-12-03)**

Status: remediation candidate for independent reaudit; **not a release**. Shared Experience Contract 1.0 is unchanged. The actual v0.12.3 wire schema is `1.0`; `nazera.experience/1.0` remains an internal historical fixture vocabulary only. Pinned release reader component tests passed on synthetic SQLite events; full autonomous demo and host integration remain pending.

## Deliverable

This package adds `learning_core/`, the three `tests/test_learning*.py` modules, documentation and audit outputs. It does not replace existing application modules, change `identity.py`, alter `main`, or access the real profile. Python standard library only. Reaudit base: public v0.12.3, `2defa6805b9d2243957f5792107cf2bccf383d24` (PR #12). The three actual release reader modules were recovered through the GitHub connector, recreated byte-for-byte and verified by Git blob SHA-1. No local full checkout available (Git DNS failed). No live API/model calls, no native simulation, no release.

| Module | Responsibility |
|---|---|
| `contract.py` | Actual public reader protocol; validators for wire projections and separately scoped legacy offline fixture types |
| `release_reader.py` | Read-only consumer adapter for v0.12.3 dictionary pages, separately resolved metadata-only evidence, raw payload retention and conservative normalization |
| `store.py` | SQLite schema 3; 0→1→2→3 transactional initialization/migration, append-only records, FK relationships, history, queues, audit |
| `engine.py` | Experience ingestion and cursor CAS, opportunity discovery, proposal handling, epistemic authority, dependencies, contradictions, explicit modes, application/retrieval gate, baseline |
| `policy.py` | Protected reference policy `exact_rational_reference` 1.1.0, validator `0.13.0-core.2`, code digest; exact arithmetic and single ideal linear resistor at steady-state DC |
| `budget.py` | Conservative persistent reservations with SQLite `BEGIN IMMEDIATE`; five resource dimensions; total/learning/execution envelope |
| `offline.py` | Actual bounded offline extractor, explicit post-mission batch processing, restart of candidates |
| `demo.py` | Separate SHADOW and explicitly authorized ACTIVE databases; refusal of cross-mode reuse, independent validation and retrieval |

## Run (Windows CMD)

Extract this ZIP into a **separate temporary checkout** or sandbox directory first. From its root:

```cmd
py -3 -B -X utf8 -m unittest discover -s tests -p "test_learning*.py" -v
py -3 -B -X utf8 -m learning_core.demo
```

Linux: replace `py -3` with `python3`. For actual pinned release reader tests, set `NAZERA_RELEASE_READER_DIR` to the full v0.12.3 checkout or the separately supplied pinned three-module reader reference. See `ITERATION_3_REAUDIT.md`. Without it, the reader test class is explicitly skipped. The demo always creates a temporary SQLite database, then deletes that temporary directory. It does not need `RSA_DATA`, Ollama, Docker, credentials, or internet. The archive's tests also use temporary databases only.

## Integration order (Codex)

1. Verify the public v0.12.3 tag resolves to `2defa6805b9d2243957f5792107cf2bccf383d24`. Only after Project Control authorization, use a separate branch/worktree, e.g. `feature/continuous-learning-core`, based on that release. Review package diff before copying. Do not copy test logs or local databases into Git. No release/version bump yet.
2. Instantiate the actual `experience_journal.ExperienceReader(path_to_studio_sqlite)` and pass it directly to `ingest` / `process_batch`. The adapter accepts `{'experiences': [...], 'next_cursor': ...}`, validates the release projection and its digest, uses the cursor opaquely, resolves evidence by exact `get_evidence(id, revision=1)`, and commits data, audit and cursor atomically. No producer or contract change. Exact raw experience and evidence payloads remain accessible through `journal_experience` and `journal_evidence`. Release metadata does not establish artifact verification, independent truth, claim binding or final mission status; imported observations are retained but are not eligible for promotion. Missing evidence is explicitly recorded as unresolved rather than fabricated. If availability of a previously missing dependency changes, its original immutable record remains unchanged and an audit event records the availability change; automatic reconciliation is not implemented.
3. Resolve isolated databases from the host's session-fixed `storage_paths` (respect `RSA_DATA`). Recommended separate paths: `user_data_root()/learning/shadow.sqlite` and `user_data_root()/learning/active-experiment.sqlite`; an OBSERVE collection database may also be separate. Register them in profile inventory/backup/restore checks **when integrated**. No migration of `studio.sqlite` or semantic vectors is performed. New schema 3 permanently binds a database to SHADOW or ACTIVE and its baseline when learning begins. Populated schema 1/2 databases with unclassified historical scope are retained as `LEGACY_UNCLASSIFIED`: OFF/OBSERVE and audit are available, SHADOW/ACTIVE are refused. No automatic transfer or adoption of old knowledge. Back up using SQLite's backup API in a safe stopped profile; schema versions above 3 or unversioned nonempty DBs fail closed.
4. Construct the `LearningStore` and engine only in trusted host code. `OFF` must be the operational default. `OBSERVE` is explicitly authorized collection only. `SHADOW` needs a separately authorized budget and baseline. For post-mission processing hold the host execution coordinator lock **throughout** `process_batch` and require that no mission has started. Do not let memory results modify director prompt/routing/tools/mission resource availability. `ACTIVE` is restricted to an explicitly authorized isolated experiment in a different database, with its own baseline and allocation, and is not authorized for production. A database bound to SHADOW cannot be reopened as ACTIVE even with active_authorized=True. Do not expose store transactions, policy control, mode flags, administrative authorization booleans or provider construction to model/tool calls.
5. Establish real budget enforcement: split a host-authorized total into disjoint execution and learning allocations before reservations. The current module enforces a single allocation ID across threads/processes; the host must not mint overlapping IDs against the same total. Durations are reserved in milliseconds; `cost_micros` is in a host-agreed single currency (not a converted value). All charges are conservative reservations, not measured provider usage. A production provider must independently enforce token/cost/call ceilings, monotonic timeouts, cancellation and authorization; core deadline checks alone cannot stop a blocking external call. Keep calls disabled until integrated authorization. Emergency revocation is administrative safety, not new learning; it is allowed without a learning allocation, only from trusted operator code. Reevaluation requires a learning budget.
6. Register a pre-learning **OFF** baseline for the actual v0.12.3 execution foundation, with commit, suite and settings digests, model/instrument versions, domain metrics, completeness, evidence quality, resources and actual run provenance. Synthetic demo baseline contains null performance metrics and is marked synthetic, not evidence of improvement. The core records baseline metadata but cannot independently attest that a real benchmark ran. No live campaign without Project Control.
7. Run all offline checks including `py -3 -B -X utf8 ci_check.py`, verify OFF on the existing agent, protect policy files/CI oracle fixtures, confirm permissions and migration/backup behavior, test adapter provenance/redaction, and compare Shadow isolation at host level. Run Gitleaks and quality CI on Windows/Linux according to `AGENTS.md` before PR. Submit a separate PR for integration and await Project Control. No merge or release authorization is implied.

## Minimal integration example (trusted host, synthetic or explicitly authorized profile only)

```python
from learning_core import LearningStore, LearningEngine, Mode, ReferenceObservationExtractor, process_batch
from learning_core import budget

# from experience_journal import ExperienceReader
# reader = ExperienceReader(path_to_studio_sqlite)
# store = LearningStore(paths.profile / 'learning' / 'shadow.sqlite')
# host records OFF baseline and initializes one disjoint authorized allocation
# engine = LearningEngine(store, mode=Mode.SHADOW, budget_id=..., baseline_id=...)
# with host_execution_lock:
#     assert no_mission_running()
#     report = process_batch(engine, reader, ReferenceObservationExtractor(),
#                            execution_idle=True, duration_ms=authorized_duration)
```

`duration_ms` is the maximum reserved duration **per sub-operation**, not a batch-wide allowance. `page_limit`, `extraction_limit`, `validation_limit` bound one explicit batch; cumulative reservations use the common budget. The provider interface accepts redacted episode/evidence and reservation. The v0.12.3 metadata-only projection is deliberately kept outside eligible candidate extraction until the host supplies authorized, separately verified inputs; outputs only candidate proposals. A semantic AI adapter is intentionally not called or configured here. The concrete offline extractor recognizes optional typed `observations` with an already present reported proposition (`reported_arithmetic_result`, `reported_dc_resistor_result`); this is not a new required wire field. Unrecognized observations produce no lesson. See `demo.py` for executable examples of shape and invocation.

## Invariants and limits

- **No truth by operational success**: execution/mission/epistemic states stay distinct; a result with unknown terminal status or incomplete provenance cannot promote a lesson. Disputed/invalidated source experiences require reevaluation. Failed missions may still contain useful separately verified observations.
- **No truth by agreement**: AI-only consensus, successful tool runs, shared datasets, unknown origin and self-confirming lesson lineage do not establish truth. The two bounded reference checks recompute exact propositions and require a matching, intact, known-provenance evidence anchor. Unknown independence does not receive credit as independent evidence. These checks do **not** certify general physical models or scientific claims.
- **Five logical types**, not five databases. All types can be represented as candidates. Current protected policies consolidate only exact ground propositions of semantic memory. Other claims remain uncertain (procedural, negative, metacognitive, broad empirical/scientific claims); subsequent approved policy implementations are required. Episodic records are persisted separately. Work memory is transient/pending processing, archive is immutable experience/rejected/superseded history, candidate knowledge is non-authoritative, consolidated knowledge is a validated decision subject to current policy and gate. `inspect_lesson` is an audit view of the recorded decision, not an authorization to reuse it.
- **No implicit reuse**: `retrieve` returns at most five structured validated records only in isolated ACTIVE bound to a separate database, refuses a SHADOW or unclassified database, checks current policy/revocation, evidence and critical dependencies, exact task/domain/assumptions, sampled-point compatibility, and pending credible contradictions. It returns structured data explicitly marked as not instructions; no prompt hook is included. `evaluate_applicability` is a host audit preview; use `retrieve` for authorized retrieval. Unknown conditions cannot pass. Read-time gates use the transaction's snapshot; the host must recheck or serialize use against revocation before consuming a retrieved premise.
- **Revisions and counterrecords**: revisions are immutable. Changes to source evidence/experience or policy cause dependent lessons to be suspended; critical dependencies propagate through both evidence and lesson graphs. Noncritical dependencies produce audit warnings. Root system-owned negative attestations of the exact claim are reviewed in bounded batches and recorded per lesson/evidence revision and policy digest. Unsupported statements do not suspend knowledge. General semantic contradiction discovery and dependent attestations require explicit `contest`; no claim that hidden dependencies can always be discovered. Operator resolution cannot validate a lesson: a new budgeted validation must run.
- **Retention**: SQL triggers protect canonical records and relationships from normal UPDATE/DELETE. The host must protect original evidence artifacts outside this store and maintain backups; references alone do not prove bytes remain intact. SQLite protections are not a security sandbox against privileged filesystem/SQL access.
- **Security boundary**: the adapter must guarantee redaction, source identity, actual artifact verification, and system-owned verifier records; producer declarations alone are not authentication. Consumer validates field allowlists, bounded JSON, access labels and common secret patterns. This is defense in depth, not a complete PII/secrets detector. Trusted Python extensions are part of the host, not arbitrary generated code.
- **Budget and isolation**: budget reservation is conservative, durable and concurrent within one ID. Full production quota integration, actual usage telemetry, external provider timeouts, process-level isolation, and mission scheduling remain integration work. The core itself makes no network calls. `OBSERVE` can import and cannot extract or validate; `OFF` does not read the journal; operational logging is owned by v0.12.3 and is not changed by this package. Synthetic unit tests do not establish real host-level isolation.
- **Baseline and evaluation**: v0.13.2 full comparison remains out of scope. Preserve A=no memory, B=unfiltered memory (isolated lab only), C=validated memory, D=adaptive NAZENT; normal vs compromised experiences is a separate factor. Compare correctness, completeness, evidence quality, efficiency and per-domain results. No numeric improvement claim.

See `LEARNING_CORE_TEST_MATRIX.md` for requirement traceability. `test-results.txt`, `demo-results.json`, `iteration2-reproduction.json` and `audit/release-reader-capture.json` in the archive are actual offline execution outputs; keep them out of source integration unless explicitly reviewed for publication.
