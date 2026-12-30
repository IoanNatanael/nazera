# NZ577 — Mixed provider atomic synthetic quota

**GO_SYNTHETIC_MULTI_PROVIDER_SCOPED_BUDGET / HOLD_REAL_PROVIDER_ELIGIBILITY / HOLD_RUNTIME_ADMISSION.** This is an isolated durable reservation accounting slice, not a Director integration, actual provider request, real entitlement check, settlement, credential handler or transport authority. Learning OFF; Restricted; Free-only; Decision2 OFF; Capture OFF. B467 HOLD; I6 UNKNOWN/HOLD NO_REPLAY.

## 1. Public facts and boundaries

Public documentation inspected 2026-12-30, without account access:
- [Groq rate limits](https://console.groq.com/docs/rate-limits), Free Plan table: the exact IDs `openai/gpt-oss-20b`, `openai/gpt-oss-120b`, `qwen/qwen3.8-27b` each show 10 RPM, 100 RPD, 8,000 TPM and 200,000 TPD. These are **published model ceilings used conservatively as fixture bounds**, not actual quota or actual account entitlement. Organization limits are independently configured; the table explicitly allows exceptions. The distinct ITPM/OTPM organization limits described there cannot be inferred away.
- [Groq projects](https://console.groq.com/docs/projects), Rate Limit Management: project model limits sit within the organization ceiling; separate input/output limits may exist at organization scope. A provider-project account ID in this synthetic contract must be an independently fixed identity, not a local NAZERA project ID or API-key alias. The model bucket conservatively covers all NAZERA projects using that account.
- [Groq GPT-OSS 20B](https://console.groq.com/docs/model/openai/gpt-oss-20b) also lists nonzero input/output prices. [Billing FAQs](https://console.groq.com/docs/billing-faqs) distinguishes Free and paid Developer usage; [API reference](https://console.groq.com/docs/api-reference) is documentation only. No account visited, no SDK imported, no key, API or billing request. No promotional credits or paid fallback are treated as free.
- [Z.AI pricing](https://docs.z.ai/guides/overview/pricing), Other Pricing / Text Models: GLM-4.7-Flash and GLM-4.5-Flash listed as free. The documented `model` enum of [Chat Completion](https://docs.z.ai/api-reference/llm/chat-completion) omits both exact IDs. This documentary discrepancy is not proof of actual model availability. Z.AI is **HOLD_REAL_ROUTE_UNKNOWN**, not implemented here.

The Gemini names `gemini:gemini-4-hydrogen` and `gemini:gemini-3.8-flash` are inherited exact synthetic IDs; no real eligibility statement. Other aliases, provider/model IDs or service tiers are refused. Only public documentary facts inform this synthetic model ceiling. No account, project, organization or actual availability was inspected.

## 2. Source alignment

Exact parent `1e440d1137e15dfbe34698f61a24026b1036395f`, tree `98f3f58a8f90ac58054bd55a4f76ba5be00bb8c3`. All 696 original paths unchanged. Three additions only.

| Existing source | Exact Git blob | Relevant lines |
|---|---|---|
| adaptive_resource_budget.py | 51f45f876f1dfe7473c848f989d5bb513444ddca | 321 shape, 374 freshness, 552 window set; existing immutable intent subtypes |
| scoped_cloud_budget.py | 621d49b9cd24dd7fdaf537147a83d7818e5e49a3 | 104 identity, 122 current, 137 windows, 196 rows, 225 caps, 248 reserve, 315 verify, 342 reference |
| quotas.py | c382fbbce9b9f1ab455ccf11fc1dc346ffba5428 | 101 lineage, 143 reserve, 152 legacy scoped, 175 settle, 203 legacy match |
| security_state.py | 57a2bde352abae668b75f1f8500a973b8489149a | 1612 anchor bytes, 1702 validate, 1786 anchor write, 2135 commit, 2510 connect, 2623 checked reader |
| profile_guard.py | 4d9a34580383ef264a0a79c5c3efda6d6474be8b | existing cooperating process lock |
| security_control.py | be045b2144a85779b10e5e8f05ecfa6f6791ddc4 | existing authority, not called for admission here |
| stop_signal.py | 00a61daab3bd85dfe53572ec146e9d4b692fec0d | existing STOP/profile latch |
| hybrid_director.py | ca9a0a1c546b5760e339748343f01bd70f188328 | advisory only; no route change |
| execution_authority.py | cf13b3a0f6e89cff3cd9cc7d9d8a4dba8b31589b | 1337–1343 exact old selected witness |
| project_mission_execution.py | f795abe630748237811e51ffa8df9ac4c5fb51d3 | 961–963, 1734–1740 old selected quota path |
| tests/test_scoped_cloud_budget.py | 9a0cda31c989d58b9263c8bbb949c0c7f30428ac | original guarded quota regressions |
| tests/test_selected_gemini_quota.py | 2967e71c0adb059a6f66228c229427064eb8524c | actual selected prewire quota |
| tests/test_selected_gemini_turn.py | 7094c0633e0ab116479b182cc75f5a6e44cc3b2e | actual selected inert response/tool closure and STOP |
| tests/test_project_mission_gemini_turn.py | 82ff9dc195ed0e7ea54ee289a5a4f80fc661437a | original private owner/bootstrap |

The old scoped budget's exact Gemini-only catalogue and input-only TPM accounting are untouched. It has no TPD in its accepted window set. New file reuses its exact immutable Intent/Identity, canonical serialization, same-association and identity/STOP/anchor checks, its exact DDL/index catalogue, old maximum intent/row bounds, the actual HostConnection and checked reader. Distinct validation/accounting is necessary: old rows use the old tag and input bounds. No duplication of durable counters, no new schema or DB, no alteration of production callers, no extra persistent sidecar. Actual existing private quota.sqlite is initialized using original fixture DDL before new admission; original process lock and original scalar anchor already exist. SQLite's existing rollback journal remains transient.

## 3. New isolated contract

- Disabled unless precisely `enabled=True`, distinct frozen Binding/Approval/Owner and fresh Observation, scope `ISOLATED_SYNTHETIC_MULTI_PROVIDER_V1`. Independent fixture owner alone supplies source/config/identity evidence, exact initial anchor and 1–32 exact execution intents, complete scoped baselines and independently approved accounting modes (synthetic attestations, not cryptographic/provider credentials). Every acquisition and release checks the active independent observation, canonical approval SHA, identity, generation, source, grant-free flag and expiry. Source SHA denotes independently approved synthetic evidence, not proof of a real remote account. The test owner independently serializes the approval and observes actual inode identities. No request-derived scope/approval mint. No runtime grant is created or accepted.
- Private nonroot POSIX profile with exact canonical existing quota.sqlite and actual current profile-lock handle/inode; second nofollow descriptor probes the existing flock, denies if it is not actually held. No acquisition of an unowned profile and no lock file creation by the new module. Existing anchor file is required. Fresh empty ledger must equal independently pinned initial raw anchor; existing rows must all belong to this exact immutable policy, including all preapproved epochs. Registry is process-local bounded 32, no eviction/rebinding; once an EID reaches possible DML it is spent, and ambiguous effect quarantines the profile in the current process. Reentry denied. A short lock protects registry and nonblocking operation admission; no owner callback or DB I/O inside this registry lock.
- Each known route independently FREE, zero price, no fallback, exact provider/config/account/shared ID and complete current quotas. Account association and config are one-to-one (no alternate provider or project inflation); provider/shared group and model definitions remain exact across all intents. Groq requires mode `COMBINED_TPM_NO_SPLIT` and Gemini `INPUT_TPM`, independently observed for the exact approval. Missing/unknown/split/paid/unverified/stale fails closed. All other metric rows must be explicit NOT_APPLICABLE with null numeric fields. All applicable windows bounded and current, nonboolean integer caps/baselines, no unknown; max 60 seconds for minute, 86400 for day. Smaller independently approved model limits are allowed; Groq model maximums are not substituted for account/group caps.
- 1–32768 input and input<=total<=32768; total must cover max output as well as approved input (output bound 1–4096). Independently approved total includes output/framing/reasoning overhead; no cache discount. No real tokenizer or model is involved. Charge each call in each separate containing scope once, never sum ceilings or use an account alias to double them.

| Level | Gemini charge | Groq charge |
|---|---|---|
| provider/shared organization | RPM/RPD +1, TPM input_upper | RPM/RPD +1, TPM/TPD total_upper |
| exact account | same | same |
| exact account/model | same | same |
| local project and MID across both providers | +1 call and total_upper | +1 call and total_upper |

Project cap is min(project.calls, project.cloud) plus exact project.tokens; MID call and total bounds independent. Each window uses its own independently approved external baseline + only matching actual durable rows whose timestamp is inside its exact interval. Separate independently approved groups do not add their ceilings to a shared bucket. Example: one Gemini input100/total300 and one Groq input100/total300 => calls.tokens 100 and 300; project/MID counts two calls and 600 reserved total, not 400.

### Minute boundary

A complete single epoch is normal. An explicit independently preapproved second epoch can rotate both minute windows once within the same 30-second approval envelope. No automatic observation or reset; second epoch must start at the actual first-minute reset, has independent minute baselines, same ordered exact intents and same account/route/config/project/MID/static limits. RPD/TPD and other dimensions must be byte-value identical across the epochs, including baseline and reset. Active epoch is checked against real time and independent owner observation before DML, before commit and after checked readback. A changed epoch during a reservation withholds success; no automatic retry. No daily reset, arbitrary approval renewal, real provider reconciliation or policy migration.

### Transaction and uncertainty

On actual original `host.connect(..., must_exist=True, timeout=.25)`, single writer `BEGIN IMMEDIATE` verifies raw anchor against actual checked before value, exact catalogue (four existing tables/three autoindexes), no external_calls/cooldown rows, bounded calls/link bijection including exact timestamps, policy and current intent. No unclassified/legacy/other-policy row accepted. The distinct ledger text is `synthetic_multi_provider_v1:` + canonical sorted ASCII JSON with generation/policy SHA/project/MID/EID/provider/account/shared/config/route/accounting/input_upper/total_upper. Both upper bounds persist; actual calls.tokens is input for Gemini, total for Groq. Exact new row is inserted once, followed by one exact link, post-DML full inventory equality and cap/currentness/anchor recheck, actual existing anchor-before-commit, positive actual connection close, independent checked readback of own row/whole inventory and anchor after exit. No provider dispatch, refund, settlement, retry or fallback. In-process concurrent calls for the same profile are bounded by a nonblocking gate and SQLite writer guards; durable uniqueness/cap checks still apply on restart.

Actual link-fault after call insert demonstrably rolls back: only positive original anchor/rows/currentness after close returns HOLD with zero owned rows, same EID not retried. After possible commit, close/readback/owner/STOP or anchor ambiguity yields HOLD_UNCERTAIN (no row ID usable as receipt), preserves charge and blocks current process; no compensating deletion or reanchor. Currentness loss during attempted DML with no positive verified rollback likewise uncertain. A fresh process with separately supplied exact immutable approval reconstructs durable rows and rejects consumed EIDs and exhausted hard caps; no replay/automatic resume. Process-local attempts that had no durable row are not a persistent cross-process antirollback token; independent owner must not reissue historical attempted EIDs. No physical wire/OS atomicity or adversarial same-UID isolation claim.
 
The only positive type is local `Receipt("SYNTHETIC_RESERVED", row_id, False)`; it is not old VerifiedReservation, lacks selected reference, and cannot satisfy old selected quota validation or legacy reservation_matches WHERE ledger='calls'. Actual old verifier/legacy match tested against new exact Gemini row; reverse old scoped row rejected. Old callers are unchanged and must never be pointed at the isolated profile by a host; the new lane does not rewrite ambient legacy reserve/settle or claim arbitrary same-UID SQL isolation. Actual anchored and unanchored tamper are detected; no repair.

## 4. Actual isolated execution and oracle outcomes

One fresh process and independent disposable profile per selector except the declared restart pair (same independently approved persisted SQLite/anchor, separate actual processes). Nonroot UID 1000, env-i, umask077, Python -I -S -B, source read-only, timeout90s/selector. Trusted harness restricts file operations to exact source/stdlib and per-selector owned disposable roots; denies real socket, subprocess, ctypes/native invocation, unapproved registry/credential/provider/model imports and any additional DB. Trusted supervisor preloads stock ctypes/wintypes before the audit hook, without native invocation; original selected tests use unchanged explicit inert modules/MemorySocket; no actual provider/credentials. Python auditing/cooperating filesystem boundary, not kernel sandbox or qualification of hostile code. Final new campaign **27/27** (25 direct selectors and restart A+B). Focused old regressions **11/11**, executed before the final two added files were hardened; every original path/dependency byte-identical. Preliminary new development matrix **19/19**, not added to final counts; final matrix uses fresh distinct fixtures, no old profile/effect adoption. Total reported coverage **38 admitted executions** excluding preliminary. All actually ran, each one test, OK, exit 0, audit denials zero. New/direct-old processes one owned quota SQLite; four original selected paths two owned SQLite (existing studio.sqlite plus quota.sqlite). No full-suite or Windows/native STOP/physical termination claim.

| Selector number | Independent expectation and actual outcome |
|---|---|
| 01 | Same P/MID, Gemini row100 and Groq row300, two links, total600 and two calls; third denied. Legacy and selected reference denied. |
| 02 | Distinct MIDs/projects, Groq 20b/120b actual 300/300 and two links, independently shared org RPM2; 27b in another account denied. |
| 03 | Input100<=299, total300>299 => zero rows. |
| 04 | Shared daily baseline300 + twice300=900 exactly, third denied despite distinct models/projects. |
| 05 | Actual wall minute boundary 1798633740; actual stored timestamps 1798633735.0582662 and 1798633740.0810041. First RPM baseline1/limit2, next approved baseline0/limit2. Second reserve fits next minute; TPD600 remains exactly exhausted (300+300); third would fit new minute cap but fails TPD. No mocked clock or modification to stored timestamps. |
| 06–07 | Account RPM1 across models/projects denies second; two distinct approved groups positive 20b+27b, each exact model TPM300, two actual row/link pairs. |
| 08 | Project total 599 against two 300-token reserves, one-over denied. Existing Gemini 3.8-flash row100 positive. |
| 09–10 | Default-disabled, unsupported alias, paid, zero-price unknown, fallback, unverified/unknown windows, overpublished model cap, split/unknown, wrong scope, expired, unknown ID, forged owner or source, STOP and contradictory identity/config/association; initial rows/anchor unchanged. |
| 11 | Actual calls count1 before deliberately failed link INSERT; verified exact rollback zero rows, same EID denied, different separately approved EID one durable pair. |
| 12,17 | Actual SQLite commit then injected lost return or lost checked readback, both HOLD_UNCERTAIN with one actual 300-token durable pair, no retry/refund. |
| 13–14,16 | Actual legacy row refusal; actual unanchored tag tamper denied; actual separately anchored wrong-policy tag denied; tamper fixture never repaired. |
| 15 | Two simultaneously requested intents, one actual reserve, one HOLD, one row/link. |
| 18–20 | Independent MID 599 vs600, model RPD baseline1 +1=2 then deny, model TPD599 vs600 one-over deny. |
| 21–22 | Actual single new Gemini row not recognized by old selected/legacy; actual independently verified old scoped row not recognized by new. |
| 23–25 | Actual profile flock release despite retained handle -> no write; after calls INSERT owner loss -> HOLD_UNCERTAIN with actual rolled-back original rows, spent/quarantined; second epoch daily-baseline refund refused before mutation. |
| Restart A/B | PID209 then214 in same isolated namespace; actual one committed Groq pair300 after lost readback, independent persisted approval digest, exact same anchor 3b9bdeed2fc613316b7aa7d3507b8df8c31f66a49c608ea5d58e8ba6817d5cf2, no duplicate or next over-cap reserve. |

Original prewire selector actual QUOTA_BOUND/HOLD_NO_TRANSPORT, input1800/total5896, no transport even with prior exact selected receipt. Original full selected synthetic Gemini actual MemorySocket, actual calculator value4.0, one Director plus calculator, actual 232 synthetic observed tokens and original full studio reservation32768, original quota pair remains charged1800/5896,7 events,2 succeeded EIDs, revoked grant and empty activity. STOP-before-send and tamper-before-send actual old tests return uncertainty with transport0, retained quota. No old profile replay. Other original scoped selectors tested exact original project caps, independent groups, stale/STOP, rollback, readback loss, serialized race. Unlisted selectors NOT_RUN for this campaign.

## 5. Raw evidence and reproducibility

Before/after independently checked all 696 original blob byte hashes and modes, plus both eventual executable additions. 698/698 source payloads exact before and after the final new execution matrix; report is added afterwards. Original Git manifest SHA256 b813a112b2d2e199e3344b4391b44cccf57674772569cf67f5f70b7027614eb0. Final source SHA256+mode+path manifest (original tree traversal order, then two additions) SHA256 34caa7ba84bf7bc91197f3350e38837c3737927c2502b15980c8f3bee971368a both pre/post. Exact new executing files:
- `multi_provider_scoped_budget.py` 17580 bytes, Git bd4df48e545379821b3edd7e3c26f28ce32e5928, SHA256 9c750b33437fb4ea10c02b35678fd95d6bb8a294495990db6671946a0d1e53ce.
- `tests/test_multi_provider_scoped_budget.py` 25737 bytes, Git 29b06ca4b5693032003e980a3c45c34d6b9df943, SHA256 b4430ab807716422f3a1bce8e2e60cc3396e313c967a628613cb3d1f04ee3d17.

Trusted external guard SHA256 b3f1dfe60fab7cbe0a0a5a1c4d346ede1403a218efe4f8fcad90c84d28b763c3; runner SHA256 774e0e65c0c23ef0ffd9ba0557b835035d2ed4b1258d2644e381ac4834249ab1. Both external to product. Each actual test ran as single-selector unittest TestSuite with failfast and bounded timeout; trusted supervisor issued exact source/test import paths under read-only source tree, used one empty home/TMPDIR per selector, retained A/B restart root for distinct phase only. Restart environment MULTI_RESTART_PHASE=A then B; no test launches a process. Original selected regressions use their own existing synthetic host only. Raw logs kept separate from product. SHA256 table below hashes actual full stdout/stderr (includes actual counters/anchor digests and PASS), not reconstructed summaries. Only synthetic outcomes and hashes are reproduced here.

| Exact selector | Elapsed | Raw SHA256 |
|---|---:|---|
| `test_multi_provider_scoped_budget.MultiTests.test_01_mixed_project_mission` | 0.126s | `d7784dddb9785001606d74009963e6d6ceaa355c2820ab3db94542c918095c31` |
| `test_multi_provider_scoped_budget.MultiTests.test_02_shared_org_three_models` | 0.170s | `89daded3abc093d6e0e445a064d050981de3ec6a0ab5f895c2470642edd08df8` |
| `test_multi_provider_scoped_budget.MultiTests.test_03_full_tpm_output` | 0.032s | `6d3110fc9f69480de6ea10e746b90f39340ec8c3eca88e4bfe8d7e733a6e2977` |
| `test_multi_provider_scoped_budget.MultiTests.test_04_tpd_exact_and_one_over` | 0.104s | `9238b5f99dd19aa77c956600844ca057171bd5d0595880faca7e2928b85299bd` |
| `test_multi_provider_scoped_budget.MultiTests.test_05_real_minute_reset_tpd_retained` | 34.045s | `2f9728b40615c6683160255f8734fbe4c50f266f78fe4b5532d1acc810f6a0b0` |
| `test_multi_provider_scoped_budget.MultiTests.test_06_account_cap` | 0.056s | `53c1ede488903f09de73638283337631a93a5b9b2970b514ac9fa485d50c68c7` |
| `test_multi_provider_scoped_budget.MultiTests.test_07_independent_groups_and_model_equality` | 0.110s | `dd8c36bac097b41d84d60e77cc88f5cf184b08efd51d817d2be5342a762a6ba7` |
| `test_multi_provider_scoped_budget.MultiTests.test_08_project_total_one_over` | 0.074s | `fbfe353815c63ca87f84b43995a89b8606dbe5c083d6126f1f86cc17ef2f1417` |
| `test_multi_provider_scoped_budget.MultiTests.test_09_admission_negatives` | 0.025s | `cbe5315aabd83697525434d33fd4f66b66e21de9b7cd803d1122f2b2fedd813b` |
| `test_multi_provider_scoped_budget.MultiTests.test_10_identity_inflation` | 0.018s | `d090f00330acb00afe0677d8093bba971d922e1503d54536f6f70bf71f4673ee` |
| `test_multi_provider_scoped_budget.MultiTests.test_11_rollback_actual_after_calls` | 0.083s | `d246f520cdf0ab43d69d4ccc54c33499758f84f3c9bb411a86d56d792106caff` |
| `test_multi_provider_scoped_budget.MultiTests.test_12_uncertain_real_commit` | 0.052s | `1f3f7f04fdca57291478979f0a931ee7a62af7a7866479ec80598253ff635561` |
| `test_multi_provider_scoped_budget.MultiTests.test_13_legacy_row_rejected` | 0.072s | `2b9f769e412fbcbe3f42f790bcb00f6ff6a7994f2d1fdb0825cac35c3848bb72` |
| `test_multi_provider_scoped_budget.MultiTests.test_14_old_anchor_tamper` | 0.063s | `c7a80cf89ef37d73c0bde9ed29f61a7be858f5454f81c9148623ac5a36f3cecc` |
| `test_multi_provider_scoped_budget.MultiTests.test_15_actual_race` | 0.108s | `656820625eb02e6169c70e492124e1f0531ba50e329e8818cc4ff1fe2675bca9` |
| `test_multi_provider_scoped_budget.MultiTests.test_16_anchored_policy_drift` | 0.052s | `9ca753c4a6a2d19bdd51ca574e8e3f833cb2c5ef47c96dbac44944105d409c65` |
| `test_multi_provider_scoped_budget.MultiTests.test_17_lost_readback` | 0.035s | `ef6bad9553b1bf1d93a77b82ad0550d6adf09385db164adc3925827fa87a3435` |
| `test_multi_provider_scoped_budget.MultiTests.test_18_mission_total_one_over` | 0.042s | `540f2345860f236961c4ba446db7a38d3f899d366cf53a8da12d874972613c6c` |
| `test_multi_provider_scoped_budget.MultiTests.test_19_model_rpd_baseline` | 0.069s | `364763e1ae8a1232e0eb4ee1af5e73bae22efd2528d14191a70edcdcd0f6e75b` |
| `test_multi_provider_scoped_budget.MultiTests.test_20_model_tpd_one_over` | 0.070s | `1e1a10ee1ddf4c53bd51486e26766813de33d480d6c7d8284a9b1fcfcfc1c736` |
| `test_multi_provider_scoped_budget.MultiTests.test_21_exact_old_selected_rejects_new_single` | 0.069s | `17bf6368789b9d9782d3e6676f6787c0dec2fbf3e907ba5078a3374ce4c805e4` |
| `test_multi_provider_scoped_budget.MultiTests.test_22_new_rejects_old_exact_tag` | 0.075s | `8bf7eb01e629e31f8151c98d92ff96ccd7457ebfbefd6628eb24f386fbc5de0e` |
| `test_multi_provider_scoped_budget.MultiTests.test_23_stale_lock_handle_denied` | 0.037s | `8da7cce2c1607a198a64c02cf9c474b0880fcaa621611a627519d3a681492446` |
| `test_multi_provider_scoped_budget.MultiTests.test_24_owner_loss_after_calls` | 0.031s | `809bf4c5275017554f61afee0f881a1deeeb1a55a6b85ef6ad0276b5159b61d9` |
| `test_multi_provider_scoped_budget.MultiTests.test_25_rotation_cannot_refund_daily` | 0.013s | `67e93846f51871e3e782d2b234f16207e788f54ce30af6e8a9d2e3e22583a3b6` |
| `test_multi_provider_scoped_budget.RestartTests.test_restart phase A` | 0.037s | `75bc607ad51f618906c07e2dda9e58b445b76153d0f7c4932d74c60146e96819` |
| `test_multi_provider_scoped_budget.RestartTests.test_restart phase B` | 0.044s | `6815105520fc3a762416103ee6d5611f480b1318aaea7927da61b0950cb0123a` |
| `test_selected_gemini_turn.SelectedGeminiTurnTests.test_01_actual_full_turn` | 12.923s | `4c83fe3a77149ee743910e5d6be67b17199012738f3f5e04c39482ed94aee738` |
| `test_selected_gemini_quota.SelectedGeminiQuotaTests.test_01_actual_quota_bound` | 4.536s | `895630b21a9b053f41512be74d7866c5461bd239a3367a5051f3716e7d413978` |
| `test_selected_gemini_turn.SelectedGeminiTurnTests.test_05_stop_before_send` | 5.581s | `271cac1298fdcfc3e425b335f5b050405aca2f581f9b3524df39fad01c984995` |
| `test_selected_gemini_turn.SelectedGeminiTurnTests.test_07_tamper_quota_before_send` | 5.732s | `e5338e2f5c7306bfca1d0f84680a3d0d4b542143241bf8f5bd73fe357054cc67` |
| `test_scoped_cloud_budget.ScopedTests.test_01_project_calls_across_mids` | 0.027s | `2ec2e5584dcaaef942c6bd3fe87dc4ee14ed516b764a63a10863ccca9778f494` |
| `test_scoped_cloud_budget.ScopedTests.test_02_project_total_not_input` | 0.041s | `285694729346ed86139f41329cf432c2647efd3dbc7475672f9784b6ed9e4639` |
| `test_scoped_cloud_budget.ScopedTests.test_04_independent_scopes_positive_count_once` | 0.037s | `87efcfa349c540327b81ebeb287c5cd020b3fe44e5894d8e38db25824df3f236` |
| `test_scoped_cloud_budget.ScopedTests.test_05_default_unknown_stale_contradictory_and_stop` | 0.018s | `c22435add69d50ab44f54ef17d8b24464c9e8fe741d5d3758adc6635994b4e5a` |
| `test_scoped_cloud_budget.ScopedTests.test_06_duplicate_and_atomic_rollback` | 0.030s | `96bd57258b082bf8e6cf70bc3ce399c30f0e301d2129b11dadd0d2f98b935980` |
| `test_scoped_cloud_budget.ScopedTests.test_07_uncertain_commit_readback_fresh_owner_no_replay` | 0.031s | `08fc0deba5ae6cc59821c86694870074bfdb45f16d59a913895bd5b49a77806b` |
| `test_scoped_cloud_budget.ScopedTests.test_09_actual_serialized_race` | 0.036s | `775997c47a1a54444b6c195fd9333ac35d948201e9562d09e0444e4acbf518fd` |

Preliminary 19 development log digest manifest (sorted log names): SHA256 `fdd793caa4fa532f6beae1ecdcc73f14230203984ac9b1a78faac25b8f811e56`. Original preliminary and final raw logs remain separate, not counted twice.

### Remaining HOLDs

No real Groq or Gemini account eligibility, credentials, actual organization/project quota, split ITPM/OTPM, routing/admission/inference, API adapter, cross-store receipt, external/sibling process authority or runtime activation. Z.AI actual availability remains UNKNOWN. No actual user/client data, native/Windows/WSL/browser/listener/live/START, payment, CI or merge. This is a private synthetic ledger, not proof of provider billing protection, physical STOP, hostile SQLite/OS isolation or persistent cancellation. The next actual integration needs independent current owner/account proof, explicit operator authorization, separate authority/transport gates and strict Free-only no-fallback enforcement, not a new ledger or reinterpretation of existing receipts.
