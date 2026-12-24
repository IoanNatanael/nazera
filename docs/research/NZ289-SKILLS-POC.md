# NZ289 — Textual Skills Registry selection contract (research-only)

**SYNTHETIC_POC_PASS / HOLD_FEATURE_FREEZE / NO_ADOPTION.** Second independent throwaway experiment, not a feature, importer, prompt injector, executable skill or authority. Learning OFF · Restricted · Free-only.

## 1. Identity, references and isolation

- Repository: private `IoanNatanael/nazera`. Exact research/technology-watch HEAD and only parent `130d36992788b4833a66bb33d1e718d7bcdd8672`, tree `ba50fbb25a28ea6c3040990a75e3d40058a55180`. Frozen product `f535ecdf9f92dab36965cf6942ca76a710a730e5`, tree `8167ab41853c3ac31cb862d36a0739d3e170e635`. Both full recursive trees nontruncated: 259 parent blobs / 255 frozen; no removal; delta exclusively four added docs and one already accepted evidence test modification. No product differences.
- Canonical parent metadata manifest: all 259 paths in ASCII order, UTF-8 `<git mode> <40-hex blob>\t<repo-relative path>\n`, SHA256 `1edc27391c9a0909ba106cd78a5e59d5d33320734b1332a9589baa765c11efa6`. Computed from actual Git metadata, not a PC checkout scan.
- Branch `research/nz289-textual-skill-registry-poc` absent (exact Git ref GET 404). Only `tests/test_nz289_skill_registry_contract.py` and this report added. Not based on NZ285 or any other experiment; no integration with either baseline or telemetry. No changes to main, workflows, deployed product, PC, NEXUS, permissions, providers or other branches.
- Read actual [NZ273 Memory/Skills fit](NZ273-MEMORY-SKILLS-FIT.md), blob `9debf41623d1d8fa0dd809639d4b11cd0f709bbd`: telemetry first, one approved bounded text skill, no executable scripts, no cross-scope or gold leakage, preserve existing context and DAG evidence. NZ273 initial 10 skills remain a proposal; this experiment uses four artificial entries. Route C freeze remains STOP_BEFORE_LAUNCH; all native/physical/REAL HOLD.

### Agent Skills reference (official documentation, read 2026-12-24)

[Agent Skills specification](https://agentskills.io/specification): the format uses a skill directory with a Markdown file carrying YAML metadata (required name and description); license, compatibility and metadata are optional, and executable scripts/assets/references are optional resources. The naming constraints and progressive disclosure pattern are relevant. The documented allowed-tools field is experimental. This PoC uses a **much narrower** JSON metadata and detached text fixture. Its skill ID follows the documented lowercase alphanumeric/hyphen naming convention, but path is a single fixed logical label `SKILL.md`, no YAML reader, no directory or file reader, no references, assets, scripts or allowed-tools metadata, no real import/installation and no invocation. It does not claim full format conformance or validate any upstream package; no external skill contents fetched. The official permission-related field never supplies NAZERA authority. No dependency added.

## 2. Existing context/authority constraints (actual frozen source read only)

All following exact blobs at research parent equal frozen-product blobs. No source was imported or executed; this map is not an integration proposal to alter qualified code.

| Source | Actual constraints / mapping |
|---|---|
| [engine.py L128–143](../../engine.py#L128-L143), L186–206, L325–334 · `2935b59e9419cbb7ef04663cbd31d7c158150dd9` | local_model uses existing active authority and provider sink; local plan semantic memory only through authorized classic_tool, query prefix 2000 chars, k=3, JSON prefix 2200 chars, memory total 3500 chars, existing quota estimate <=4800 or existing hierarchy. task_context selects bounded lexical excerpts (5500 or 20000 chars) not exact tokenizer counts. Do not equate any current string length or quota estimate with exact prompt tokens. No new memory request, no replacement of current planning or task context. |
| [engine.py L461–508](../../engine.py#L461-L508), L511–532 | _classic_context resolves bounded selected DAG through anchored transaction, exact source receipt identities/bytes and rendered fragments; manual inputs tagged INPUT_ONLY, prior results DATA. It returns exact prompt SHA and revision witness; admit_classic_sources reconstructs and checks expected binding. Adding a skill to the qualified prompt by this experiment would break that identity and is prohibited. Existing v1/v2, historical feedback, R3-A/R3-B witnesses unchanged. |
| [execution_authority.py L59–102](../../execution_authority.py#L59-L102), L141–172, L484–525, L600–640 · `6bed9a0ad6373692b4f83bd1517553164c416527` | Classic/autonomous grants depend on actual mission mode, consent, routes, limits and policy. request() checks STOP/deadline and builds exact request, recheck() verifies binding/running state and successor prompt/route, classic_call validates persisted attempt and current source. Model suggestions are not requests/grants; selection cannot substitute for any of these checks. |
| [security_control.py L26–44](../../security_control.py#L26-L44), L121–155, L600–622, L709–767 · `f659ed43f8a3d07dff27966860f703106326d029` | Known capabilities and data classes; register_grant is trusted operator/application entry, not model action. Actual _check validates live policy/grant/revocation/deadline/action/route/SECRET and disclosure, Crossref consent, revision lineage, budgets, replay. PoC uses a narrow illustrative subset of labels. It does **not** implement SecurityPolicy, MissionGrant, ExecutionRequest, approval store or permission checking at effect boundary. |
| [restricted_policy.py L1–13](../../restricted_policy.py#L1-L13) · `f4ed54456b37e55617612e89a9b03c0a4590f230` | Startup-captured Restricted mode; unknown fails closed; no native simulator activation. PoC explicitly requires Restricted/Free-only/OFF synthetic host profile and excludes native/CLI/lab/SECRET from its labels. Real policy remains authoritative. |
| `security_state.py` · `72e63d5f64b43166caba15183140f90ae065c86e` | Existing anchored successor constraints validated separately in product; no new DB, anchor, logical grant, learning store or filesystem access by this contract. |

## 3. Contract: one declarative synthetic skill, no scripts

The sole module has pure functions `validate_entry((manifest_bytes, content_bytes))` and `select(entries, approvals, host, request, budget)`. Detached bytes only. All synthetic entries are in memory; no filesystem path resolution, credential, tool runner, web lookup, database, tokenizer or inference. No dynamic loading, fallback, executable callbacks, auto-promotion, export or runtime hook. Each selection is a separate calculation, not a lease/token. Test fixtures never use actual user data or real skill sources.

### Manifest schema

Catalog 1–5 entries (actual fixture 4); each tuple exactly two byte sequences, UTF-8 JSON manifest <=2048 bytes and text <=2048 bytes, aggregate input <=20 KiB for catalog. Strict duplicate-key/nonfinite/float/malformed JSON rejection, exact key set, bounded strings, sorted unique allowlist lists, simple IDs. No untrusted error echoes data. A duplicate skill ID (even different version) refuses entire catalog. SHA-256 content recomputed from **exact raw bytes**, then SHA-256 of canonical manifest JSON (sorted keys, compact separators, ASCII escape, no nonfinite) includes all fields:

| Key | Requirement |
|---|---|
| schema | `nazera.textual-skill-poc/1` |
| skill_id | 1–64 lowercase letters/digits/single hyphen boundaries, no consecutive hyphens, no other characters |
| version | canonical bounded three-component decimal version (0–999 each, no leading zeros except zero) |
| source_commit | exact 40 lower-case hex, synthetic fixture marker only here; real source authenticity not proved by syntax |
| content_sha256 | exact 64 lower-case hex; same raw bytes rehashed |
| description | 1–256 ASCII printable characters |
| license | CC0-1.0, MIT, UNKNOWN (toy labels; no upstream license determination) |
| compatibility | SYNTHETIC_OFFLINE_TEXT_V1 or UNKNOWN |
| scope | security, engineering, research, UNKNOWN |
| topics | finite nonempty sorted unique subset of security-review, evidence-validation, regression-design, report-writing |
| requested_capabilities | nonempty subset of inspect, review, calculate, local_model, research |
| requested_routes | nonempty subset of local, crossref (metadata labels only; no real Crossref call) |
| requested_data_classes | nonempty subset PUBLIC, LOCAL only; no SECRET/SENSITIVE admitted by this experiment |
| context_cap | int 1–512 synthetic model slots ceiling, not token measurement |
| risk/path | literal TEXT_ONLY / SKILL.md, logical name not opened; traversal, drive/absolute/alternate paths or extra files refused |

Unknown key including allowed-tools, scripts, references, assets, loader and self-asserted approval is rejected. Content decoded strict UTF-8, no C0 controls except LF/TAB, and no DEL, never interpreted as an instruction or evaluated. Registry descriptor is not an authorization token and source hash is not source trust by itself. Syntax cannot prove that arbitrary text is benign, free of covert data, safe to follow, or correctly licensed; only provided synthetic text is tested.

### Four artificial entries and independently pinned approvals

The literal commit markers and license labels describe fixtures only (no real repository or skill imported). Approval pins were established during preparation from the original fixed synthetic manifests, then embedded as a **separate** fixture table, not derived from catalog at selection. Preparation only computed exact synthetic digests; no test bodies entered. A future trusted host would need authenticated approval lifecycle, revocation and independently validated context budget; caller-supplied values are not trusted in real execution. The PoC does not authenticate any host or authorize real use.

| ID / scope | Original manifest SHA256 | Exact content SHA256 | Trusted synthetic pin / upper bound / cap |
|---|---|---|---|
| evidence-validation / security | `dca02094fc281ad7d1d65ed4c4c977b52773da761b0f366964234f6783840806` | `46ea268e6770a4b5b97590cbfc20d56faf26206635ddc7b5f2bd1977dfc95a8d` | yes / 96 / 128 |
| security-review / security | `ba125aaf6df7d423ddcc7633d398a5a369104c5527cc2b682ccf6a57bb84d945` | `28d476006fbde8201d9587b2c61f2032776631cb1f6f6a9576021169a63f3cb2` | yes / 48 / 64 |
| regression-design / engineering | `6928a808139caee483748d9e5f4cd083f1e80dd04f5042b7ba7d099ae99e5099` | `34c3cae4636e78cb844054cf2f2cd504da9756517b9e1b0d1e67e9ee46c1d2fe` | yes / 64 / 96 |
| report-writing / research | `69c02837e2d245d09e0bba102066aaf2ff8292ef5457386aac08661f0978bdf4` | `2775ffb1c3f5d77827997bdc78fb991d64f30b60531fd1c71792a097d4c57c7c` | **no** / UNKNOWN / 96 |

Approval map separate from catalog, max five; exact key skill_id with record manifest_sha256, 32-hex approval_ref, bound_kind VALIDATED_SYNTHETIC, token_upper_bound integer 1..8192. Literal approval_ref labels have no operational meaning. Check supplied content hash and canonical manifest before comparing exact separate pinned digest. Same-ID changed content with old digest fails content_digest_mismatch; recomputing digest or changing version still fails approval_missing_or_changed. Substituted approval from another skill refuses. Never silently adopt a new version, content, source, scope, capability, or budget. Unknown license/compatibility/scope is not satisfied by omission, default or hash.

### Deterministic selection / authority boundary

1. Validate bounded catalog and independent approval schemas. Host supplies exact state CURRENT_SYNTHETIC, profile Restricted, learning OFF, cost Free-only, stopped false, known scope/topic/compatibility and current task tuple (capability, route, data_class), plus plain grant/policy constraint lists. Unknown, refuted, STOP, malformed or unsupported context HOLD. These are hypothetical fixture facts, not real operator identity, current grant, OS policy or entitlement.
2. Model request has exactly skill_id (AUTO or exact ID) and proposed task tuple. It cannot change independent host scope/topic/grant/policy/budget; mismatched capability/route/data class or extra request fields refuse. No untrusted query/title/prompt relevance guessing.
3. Filter known exact host scope + topic + optional nominated ID; no cross-scope content selected. Explicit unknown scope holds, known mismatch/no candidate returns NO_MATCH. AUTO picks lexicographically first matching ID irrespective input order, then checks that **one** nominee's compatibility, known metadata, approval, effective restrictions and budget. No scan for a lower-ranked fallback after a blocked nominee. Explicit unavailable ID cannot fall back to AUTO. This intentionally conservative ordering may decline even when a different candidate could work; a later selection requires a new explicit request, not retry logic inside PoC.
4. Illustrative effective restrictions = manifest requested sets ∩ independently supplied user grant sets ∩ policy sets, per dimension. The independent current task tuple must be in all three resulting sets. These sets are descriptive ceilings, not authority to execute their cross-product or new grants; actual product checks tuple/current ledger/STOP/deadline/consent/lineage at the real effect boundary. Positive fixture: evidence-validation requests inspect+review, current grant permits only review, policy permits inspect+review but restricts data to LOCAL; intersection is review/local/LOCAL, no inspect, no new route/data. Native, remote entitlement and authority not established.
5. Budget is independently supplied exact VALIDATED_SYNTHETIC with integer window 1–8192, occupied 0–8192, generation_reserve 1–8192, framing_reserve 1–512. Available = window − occupied − generation reserve − framing reserve. Require approval's supplied synthetic upper bound ≤ manifest.context_cap AND ≤ remaining. No tokenizer, actual token count, truncation, substitution or speculative estimate. Synthetic positive uses 512−256−128−16=112 slots and approved bound 96; 96 is an artificial validated upper-bound input, **not measured tokens of the text**. Reducing available to 64 refuses AUTO's 96-bound skill; does not use 48-bound alternate. Explicit alternate may be selected under independently same trusted task context. Unknown/refuted/inconsistent budget HOLD. All outputs actual_token_count UNKNOWN.
6. Only a selected record returns exact text with typed `DATA_INSTRUCTION_CANDIDATE`, SHA identities, seen approval reference, separate synthetic cap and illustrative restrictions. No concatenation into prompt, evaluation, execution, interpretation or automatic approval. No-match/HOLD return selection=None, no body leakage. Every result runtime_eligibility NOT_VERIFIED, authority NOT_ESTABLISHED, admission/scripts NOT_AUTHORIZED, learning OFF. Text cannot grant permissions even if it asserts otherwise. No persistence, policy relaxation, learning updates, automatic replay/retry, installation, or changing engine/authority interfaces.

**Limitations:** pure contract uses bounded detached catalog and separately trusted in-memory host/approval/budget inputs. It cannot authenticate these, guarantee freshness, protect a caller-controlled process, verify a Git checkout, license, real compatibility or current grant, prove source trust, normalize every YAML/Markdown format, detect semantic injection, enforce model context or give a real token count. All labels/approval pins are synthetic. At most one data candidate; no operational skill eligible or adopted. Do not interpret deterministic selection as proof of skill quality or safe LLM compliance.

## 4. Actual offline evidence

One guarded Linux cloud synthetic campaign, Python 3.12.16 stdlib with `env -i`, `-I -S -B`, private empty HOME/TMP, exact reviewed module bytes compiled once; standard library preloaded. Audit guard installed before module execution rejects all subsequent open, filesystem mutation/enumeration, SQLite connection, sockets, subprocess, ctypes, OS process calls. No forbidden attempt entered. No actual product import, tokenizer/model, inference, skill file import, live retrieval, installer, provider, credentials, network or real PC/native/Codex/CI operation in campaign. Reference documentation was retrieved beforehand for static context only. No product code touched, no prior tests rerun. No code change post-test. Temporary home/scratch empty after run.

Test path `tests/test_nz289_skill_registry_contract.py`: Git blob `157c7169aa75eff205fb0907c78eaafeb1ea6982`; SHA256 `0af0a79e361331792c1130b5b11557fcc6b5ac7379166cbdcec6773b7c8b0611`. Test and parent metadata manifest 2/2 pre/post hashes identical.

**10 distinct methods: 10 PASS; 0 FAIL, 0 ERROR, 0 SKIP; exit 0.** Includes same-ID changed data and recomputed digest/version, unapproved and self-asserted approval, wrong scope/route, model expansion, unknown/refuted/STOP and policy-denied tuple, cap overflow/no fallback, scripts/unsafe path metadata, deterministic no-match and duplicate ID, separate binding and data boundary, bounded/malformed input. Multiple negative subcases are not inflated into method counts. Runtime 0.019402 s, peak RSS 14208 KiB of this interpreter only, not product/runtime efficiency or benchmark.

Exact sanitized transcript:
```text
0af0a79e361331792c1130b5b11557fcc6b5ac7379166cbdcec6773b7c8b0611  test_nz289_skill_registry_contract.py
1edc27391c9a0909ba106cd78a5e59d5d33320734b1332a9589baa765c11efa6  parent.manifest
test_bounded_malformed_manifest_and_catalog (nz289_skills.SkillRegistryTests.test_bounded_malformed_manifest_and_catalog) ... ok
test_budget_bound_and_cap_no_fallback (nz289_skills.SkillRegistryTests.test_budget_bound_and_cap_no_fallback) ... ok
test_changed_content_and_recomputed_manifest_still_refused (nz289_skills.SkillRegistryTests.test_changed_content_and_recomputed_manifest_still_refused) ... ok
test_determinism_no_match_or_duplicate_id (nz289_skills.SkillRegistryTests.test_determinism_no_match_or_duplicate_id) ... ok
test_positive_single_choice_and_exact_intersection (nz289_skills.SkillRegistryTests.test_positive_single_choice_and_exact_intersection) ... ok
test_script_and_unsafe_path_metadata_refused (nz289_skills.SkillRegistryTests.test_script_and_unsafe_path_metadata_refused) ... ok
test_separate_approval_binding_and_opaque_data_only (nz289_skills.SkillRegistryTests.test_separate_approval_binding_and_opaque_data_only) ... ok
test_unapproved_or_self_asserted_approval_no_fallback (nz289_skills.SkillRegistryTests.test_unapproved_or_self_asserted_approval_no_fallback) ... ok
test_unknown_refuted_or_stopped_host_holds (nz289_skills.SkillRegistryTests.test_unknown_refuted_or_stopped_host_holds) ... ok
test_wrong_scope_wrong_route_and_model_expansion (nz289_skills.SkillRegistryTests.test_wrong_scope_wrong_route_and_model_expansion) ... ok

----------------------------------------------------------------------
Ran 10 tests in 0.019s

OK
PYTHON 3.12.16 RUNTIME 0.019402 MAXRSS_KIB 14208
METHODS 10 FAIL 0 ERROR 0 SKIP 0 FORBIDDEN 0 []
0af0a79e361331792c1130b5b11557fcc6b5ac7379166cbdcec6773b7c8b0611  test_nz289_skill_registry_contract.py
1edc27391c9a0909ba106cd78a5e59d5d33320734b1332a9589baa765c11efa6  parent.manifest
```

## 5. Separate adoption gate

Later explicit operator decision only: exact trusted source manifest / path and dependency inventory (no scripts, remote includes or additional file reads in textual MVP), license and compatibility verified independently, host-controlled approval and revocation bound to canonical identity, scope/access filtering before relevance and distinct held-out gold; genuine authenticated grant/policy and mission/task lineage checked, exact skill/data bytes and prompt binding preserve Classic v1/v2 & existing DAG provenance, no automatic authority or lesson promotion, STOP/no replay/unknown unchanged. Actual tokenizer/model/context/framing/generation budget proof needed, matched baseline/candidate synthetic then separately authorized measurements with quality/security oracles; no runtime comparison/adoption inferred here. Telemetry and skills experiments remain independent research branches.

**Final disposition:** ready for independent review of the synthetic contract only; feature freeze remains, native/physical/REAL and Route C HOLD, no main/CI/merge/deployment or runtime integration. Learning OFF · Restricted · Free-only.
