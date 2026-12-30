# NZ578 — Groq public Free-plan ceiling correction

**GO_SYNTHETIC_GROQ_PUBLIC_LIMIT_CORRECTION / HOLD_REAL_PROVIDER_ELIGIBILITY / HOLD_RUNTIME_ADMISSION.** This fixes the existing legacy display/forecast/local reservation ceiling, not actual quota discovery or entitlement. No provider request, inference, account access, credential access, activation or billing. Learning OFF; Restricted; Free-only; Decision2 OFF; Capture OFF. B467 HOLD; I6 UNKNOWN/HOLD NO_REPLAY.

## Public source (rechecked 2026-12-30)

[Groq Rate Limits, Free Plan table](https://console.groq.com/docs/rate-limits), exact MODEL ID rows, rechecked 30 December 2026. Units RPM, RPD, TPM, TPD:

| Model | RPM | RPD | TPM | TPD | Existing text default |
|---|---:|---:|---:|---:|---|
| openai/gpt-oss-20b | 10 | 100 | 8000 | 200000 | yes |
| openai/gpt-oss-120b | 10 | 100 | 8000 | 200000 | yes |
| qwen/qwen3.8-27b | 10 | 100 | 8000 | 200000 | yes |
| openai/gpt-oss-safeguard-20b | 3 | 100 | 2000 | 200000 | no |
| meta-llama/llama-prompt-guard-2-22m | 10 | 100 | 15000 | 500000 | no |
| meta-llama/llama-prompt-guard-2-86m | 10 | 100 | 15000 | 500000 | no |
| canopylabs/orpheus-arabic-saudi | 10 | 100 | 1200 | 3600 | no |
| canopylabs/orpheus-v1-english | 10 | 100 | 1200 | 3600 | no |

The public figures are model ceilings, not currently available account balances. The vendor notes exceptions and organization-level limits. [Projects / Rate Limit Management](https://console.groq.com/docs/projects) describes the organization ceiling over provider-project capacity, and possible separate organization ITPM/OTPM limits. The table cannot establish shared limits, actual eligible Free account/project, billing status, or combined-vs-split windows. [GPT OSS 20B / Pricing](https://console.groq.com/docs/model/openai/gpt-oss-20b) separately lists nonzero token prices. [Billing FAQs](https://console.groq.com/docs/billing-faqs) distinguishes Free and paid Developer plans. No account console or API accessed; no claim that any actual account is free or this public ceiling is its balance.

## Source and exact scope

Parent `51fc50f3cf03a1e37669c317793a24972ee7e6eb`, tree `065e40543f53472d0bf8b5edbd987d73b75f9c9c`. Two modified paths, two added paths; 697 of 699 originals unchanged, 701 final. Source pins:

| Existing path | Original Git blob | Relevant source |
|---|---|---|
| external_providers.py | 0a66c28cf3b7e8f550ade86df3a79e775b037e2f | classify (normalization) 259, stale preset 278–281; model_limits 361–366; status 391–396; reserve 421–443 |
| tests/test_capacity.py | 5b7f44ea94fb70012afe60a3b9bbeb2f65104efc | test_tpm_and_tpd direct forecast fixture, test_groq_defaults_do_not_raise_user_caps |
| capacity.py | 142c44dec60eb43cec6354676655cdabbe429aca | inventory, effective_limits, forecast unchanged |
| intelligence_lab.py | 7bb63b96678a496477acb500939730f247f699dc | benchmark_settings and test suite unchanged |
| benchmark_policy.py | 2709988b43a3ca64a613bf6d44f486b39673187e | benchmark settings unchanged |
| quotas.py | c382fbbce9b9f1ab455ccf11fc1dc346ffba5428 | existing estimate_input, no new counter |
| security_state.py | 57a2bde352abae668b75f1f8500a973b8489149a | existing RELATED provider catalogue/anchor, HostConnection commit and read_transaction |
| security_control.py | be045b2144a85779b10e5e8f05ecfa6f6791ddc4 | existing authority untouched |
| storage_paths.py | 14f4f671ef8fddf6d0da3794765be2305402e1a2 | existing profile/ownership resolution |
| profile_guard.py | 4d9a34580383ef264a0a79c5c3efda6d6474be8b | existing exclusive cooperating lock |
| secure_http.py | 9bd2db3d62329c8f5a1d49b7f7581e4e3fd9c727 | unchanged, no transport exercised |
| multi_provider_scoped_budget.py | bd4df48e545379821b3edd7e3c26f28ce32e5928 | isolated NZ577 scope unchanged |
| tests/test_multi_provider_scoped_budget.py | 29b06ca4b5693032003e980a3c45c34d6b9df943 | original selected receipt negatives/mixed positive |
| tests/test_scoped_cloud_budget.py | 9a0cda31c989d58b9263c8bbb949c0c7f30428ac | old fixture unchanged |

## Exact correction

The actual normalization function is named `classify`, not a separate normalize API. Both `classify` and `model_limits` now consume one immutable MappingProxyType table of eight exact model ID -> four-int tuples (RPM/RPD/TPM/TPD). The old duplicate preset branches (main 30 RPM/1000 RPD, safeguard stale RPD, prompt guards stale RPM/RPD, Orpheus preset) are eliminated. `classify` uses `model_limits(...,{})`; the same function supplies original `status`, hence original `capacity.inventory` / forecast, and original `reserve` cap check.

Only the four known fields on the exact eight Groq models are clamped: positive integer min(configured, public); missing or integer zero uses public ceiling as the existing unspecified representation. Negative, bool (including False), float, string, None and other non-int cap values, or non-dict limits for these known models, raise ValueError instead of accepting an unsafe cap. Dict copied, not mutated. Unknown IDs, case/alias variants, other providers and unrelated cap fields retain existing behavior. No public cap of any model is used as a provider-wide shared cap. The three existing Groq text default IDs are unchanged. The five special models remain non-text even if an old stored candidate flag is true and enabled. Other classification, eligibility display labels (compatibility hints only), configuration, finite-budget authorization, generation, transport, settlement, DB schema and all authority checks unchanged. Explicit public ceiling on an unspecified displayed field does **not** by itself establish the existing raw finite budget prerequisite in reserve. No new enable/admission, no persisted config rewrite or migration.

Old test_capacity changes are exactly two narrow lines: the stale 3000->1000 assertion now 3000->100, and the direct forecast fixture for test_tpm_and_tpd now 10 RPM/100 RPD; the injected forecast row bypasses status, so it must supply current public defaults to exercise the corrected figure. All other assertions unchanged. New tests independently spell out the public table and exact three text IDs rather than deriving their expected limits from the product table.

## Actual qualified synthetic local effects

Actual fresh nonroot private POSIX fixtures through the original provider `db` and `reserve` entry. Existing guarded HostConnection, original profile lock and scalar anchor, same providers.sqlite catalogue (config, usage, usage_execution_links, telemetry). The positive effect is the existing one atomic usage row/link, not a model call; actual original reservation_matches checks the exact pair. Trusted test-side setup seeds actual rows at real timestamps within the rolling 24-hour day and, when needed, minute; no clock monkeypatch, no real usage. Synthetic fake key only in process SESSION, never persisted. Tests seed only independently specified synthetic config/rows and no original user profile. Original reserve uses `estimate_input("x")=65` (independent math ceil(1/2.5)+64) plus approved fixture output reserve235, actual 300 local token charge, neither measured inference nor provider usage. No NZ577 link adoption, no cross-ledger or real quota qualification.

| New test | Actual outcome |
|---|---|
| 01–05 | Exact eight table values and current three text default candidates; five specialized not text. Stale high limits clamped for all 8; lower positive/equal, zero/missing, copy isolation and immutable table; unknown case/alias/non-Groq unchanged, 32 malformed values rejected plus non-dict. |
| 06 | Actual status and original capacity.inventory (unrelated Gemini/local/CLI I/O explicitly inert), limit 10/100/8000/200000, no invented shared cap. Actual forecast 12 planned on fixed suite; 1 call/min for workload. Exact raw config payload, DB file, scalar anchor unchanged. Configured in this test means only synthetic fake key and fixture flag. |
| 07 | Actual 9 RPM/99 RPD + 1 => 10/100, rows 99->100 and link 0->1, row100 token300, exact checked anchor 19f9e9ceb94d8487606e125ffc35120ed4e216a300234bb9b48179106e7ea9c1. Next actual reserve denied, exact DB/anchor/config/usage/link parity. |
| 08 | 99 RPD outside minute, one reserve reaches 100 RPD while RPM1, row100 token300, next specifically RPD denial; no extra row/link. |
| 09 | TPM 7700+300=8000, rows1->2, links0->1; next specifically TPM denied. |
| 10 | TPD 25*7988=199700 plus300=200000, rows25->26, links0->1; next specifically TPD denied. |
| 11 | Valid tighter user RPM2/TPM600 (RPD8/TPD2400): exact upper equality after one reserve, next denied, no increase or extra pair. |
| 12–14 | Malformed persisted bool cap denied at status/reserve without usage/link; old enabled specialized candidate denied even if candidate flag forged; all zero raw caps project displayed public ceilings but original raw finite budget prerequisite refuses reserve. Exact raw configuration, usage, links, DB bytes and anchor on refusals. |

All five positive reservation fixtures (07–11) verify actual checked row and link, exact previous rows, stored config payload and telemetry unchanged, positive anchor change, legacy match; subsequent denial leaves all bytes/counters unchanged. No replay of any old uncertain profile. Only authorized temporary synthetic data used.

## Actual tests, limits and evidence

**28/28 PASS** (14 new, 11 focused test_capacity, 3 original NZ577). Each actual selector ran exactly one body in a fresh separate nonroot UID1000 process, UMask077, env-i, original source read-only, `python -I -S -B`, timeout90s/selector. 15 pure selectors zero DB; 10 provider DB selectors exactly one owned providers.sqlite each, 3 NZ577 regressions exactly one owned quota.sqlite each. Zero audit denials. Explicit inert credential, model_registry, gemini_api and python_lab ports installed before imports; model registry permits only empty synthetic catalog at original quotas import, not actual discovery (original NZ577 fixtures use own original independent inert catalog port). Original external_providers/capacity/intelligence_lab actually imported and relevant real functions invoked; no actual model/credential module loaded. The trusted external guard restricts file access to checked source, stdlib and exact owned temporary root; audit denies OS sockets, subprocess, ctypes/native invocation, other DB paths, actual model/credential file access. This is a cooperating Python audit/readonly-source test boundary, not a hostile-code OS sandbox. Existing stock ctypes/wintypes imported before audit without native invocation. Original test_header_tracking executes actual synthetic header telemetry in the one provider DB; no actual request. Original benchmark execution/generation/discovery tests (test_cloudflare_settles_reported_usage, test_execute_exact_endpoint_and_stop_on_failure) NOT_RUN, not needed and no new provider calls. No full-suite/native/real account qualification.

Original NZ577 exact mixed fixture again produces Gemini calls.tokens100, Groq300, two pairs and total600, next denied; new single Gemini tag rejected by old selected verifier and old legacy match, original exact old selected tag rejected by isolated new scope. No adoption of those tags into providers.sqlite, no modification of NZ577 code.

All 699 original blobs and modes checked at materialization; 697 unchanged originals before/after, two authorized M and one new test = 700/700 tested source entries exact pre/post, report added last. Original tree manifest SHA256 `1e71419acd2752103f15abc33e51bbf4f3c537a59286b71157e71bba51d0b8cc`. Tested source manifest SHA256 `eaba62014a3d7054ded763bbe8ac8fcda60c4205ff63ece6184c3cb40c8f554f` both pre/post. Exact tested delta:

| Path | Git blob | SHA256 |
|---|---|---|
| external_providers.py | 177cd3fcf8a77ed502ae4c28c06e006e623b9bb5 | ef0e84f2490d167a08bb11076c8f710e3064be043bd5f8d02e67e324fe38bdad |
| tests/test_capacity.py | 55bfe2edc22c4dd449ffbbea5561beb3cd18533a | f908bc00e0d607ba078da65df4f5a5d6b1d6af091ff0d66dd99eca82eec0df19 |
| tests/test_groq_public_limits.py | 4258c37e83eff32ee3c1e1bf8c080840bb3644d0 | 95e361c3c9711873bb5ada7af17f36d585cbcc3f97713d20b33a1375f538497b |

Trusted external guard SHA256 `a9d12f6ec5796e8b0b3ad15b61b3192296c3645d2e3f078734416d99421d753a`, runner SHA256 `18625bfff6baa32a052aedd9a6aafe4b688f9bad758c5e9deba4b327c3cb7881`. No auxiliary product file. Per-selector actual raw stdout/stderr SHA256 (every selector exit0, one test/OK, actual audited database count as applicable). All raw logs retained in separate disposable test evidence, not reconstructed from summaries:

| Exact selector | Elapsed | Raw SHA256 |
|---|---:|---|
| `test_groq_public_limits.GroqPublicTests.test_01_all_eight_defaults_and_candidate_set` | 0.001s | `df64beeea1ea6628321b6fc89d9638ed377619620f87008dd4b96fdb7a50566c` |
| `test_groq_public_limits.GroqPublicTests.test_02_stale_high_all_eight_raw_unchanged` | 0.001s | `bd373ce224179abdf79d13e690e7f0b009fae4c705fc84d99b8d7ccdb94c314d` |
| `test_groq_public_limits.GroqPublicTests.test_03_lower_zero_missing_and_isolated_copy` | 0.001s | `ae04a3473ed57fbee6592933aaa463c493700825b95f425b380727a75cfeb33a` |
| `test_groq_public_limits.GroqPublicTests.test_04_unknown_alias_non_groq_unchanged` | 0.000s | `1118ff67bd5b4dfceb4aaf85128e965c8c06dc514ed5fd0abbb1f43b51e05262` |
| `test_groq_public_limits.GroqPublicTests.test_05_invalid_exact_capped_fields` | 0.001s | `07297cd969cb781e6a40c395f3e09ad26fd5f2fd8e2f08aec0ef541671d3e187` |
| `test_groq_public_limits.GroqPublicTests.test_06_actual_status_inventory_forecast` | 0.039s | `6b4b81b72e3af5c5a7143e5eeea529d5c89362e28f6e596ef009ed8c19a8447f` |
| `test_groq_public_limits.GroqPublicTests.test_07_actual_rpm_rpd_equality_and_denial` | 0.028s | `e444769904acb1a58f0db275cf323a10356d1f5cb71730ed30f85595e2b9a1db` |
| `test_groq_public_limits.GroqPublicTests.test_08_actual_rpd_independent_of_minute` | 0.024s | `1a6b7008141f80c9c4d4137dca7a42d34f306fc0d5d98fb1c24d54a6fff4a47d` |
| `test_groq_public_limits.GroqPublicTests.test_09_actual_tpm_equality` | 0.014s | `c22b1eb8cac11726f32dcfb63c1a0bc62378585dfda013c18af54854196bd54d` |
| `test_groq_public_limits.GroqPublicTests.test_10_actual_tpd_equality` | 0.016s | `0066b49e8ef6d927d150791092097ca02638683deeb73f53c45c17a1f079a8c3` |
| `test_groq_public_limits.GroqPublicTests.test_11_actual_tighter_user_limit` | 0.019s | `12b067af0f2f31937af483aa5b8bc79b200852a70da7d8a3f676a761301e8119` |
| `test_groq_public_limits.GroqPublicTests.test_12_actual_malformed_persisted_cap` | 0.013s | `9f371908196f1094cda67c95becc839a229a1929dc8630884b0e6c1118ad2cc8` |
| `test_groq_public_limits.GroqPublicTests.test_13_specialized_existing_enabled_never_admitted` | 0.009s | `2376d578d867f2beb14fa90a9f5c57365ec93d71f65aebec6d590a43e2b863e7` |
| `test_groq_public_limits.GroqPublicTests.test_14_unspecified_does_not_mint_finite_budget` | 0.009s | `0b565f0b944a1f0c6b93c8e16c79d09027adf8dc6880a68d22ec7057265c6854` |
| `test_multi_provider_scoped_budget.MultiTests.test_01_mixed_project_mission` | 0.088s | `b2fae96abb138b02b7ab41edf4d5768577477ef4029398b68e98b9dd5188b7bd` |
| `test_multi_provider_scoped_budget.MultiTests.test_21_exact_old_selected_rejects_new_single` | 0.027s | `c24b5135d357035c006b1978211b23b127d034958d41d572db8af76b56c8b0f8` |
| `test_multi_provider_scoped_budget.MultiTests.test_22_new_rejects_old_exact_tag` | 0.027s | `ad57ea399c6c458ccc4f5e585a63787e24023892534eebefb25eb2f205201912` |
| `test_capacity.CapacityTests.test_cloudflare_token_dependent_shared` | 0.001s | `517de4704bd4765c8ad4ef8870ad2b5d4ddc6ddb34cee325a43c0d42c9027f41` |
| `test_capacity.CapacityTests.test_groq_defaults_do_not_raise_user_caps` | 0.000s | `46f01b7400a2459fc78fe0f5f848848e32f9e62f65432845784d7244bf9f8862` |
| `test_capacity.CapacityTests.test_header_tracking` | 0.089s | `0095dea037ca0fc4016070e3f573477c2b3ad77f032dcb240289634849599dc0` |
| `test_capacity.CapacityTests.test_inventory_complete_local_response_is_preserved` | 0.001s | `ea30c88bcad766bca50420153d0acd8ecb99ec543b23b2d4a83129b0a3ba8467` |
| `test_capacity.CapacityTests.test_inventory_incomplete_http_body_is_discarded` | 0.001s | `874d9d5c353faefa9780ab20892cac6df4b659637a1fe153799c9a4235ed219a` |
| `test_capacity.CapacityTests.test_resume_and_duplicates` | 0.000s | `bb66c9ce886f2b3a7f4d29ca9af1f76504294c6ff0110fb87bd96c3e64349709` |
| `test_capacity.CapacityTests.test_shared_fair_rounds` | 0.006s | `1b115c6cd566423369b5fa16c123cffcbdeaac2e65d9682de64db2f8967a5f30` |
| `test_capacity.CapacityTests.test_shared_remaining_not_duplicated` | 0.001s | `abbbac9d3a885b41f37d9b3070f85fdd929665c9ee2d39c2662a81e0f9e185de` |
| `test_capacity.CapacityTests.test_specialized_unknown_and_observed_quota` | 0.001s | `7585fe722ddd5ef27dc20388621bf085542f2d4b93c636f7cd433d506d8da0aa` |
| `test_capacity.CapacityTests.test_suite_and_boolean` | 0.000s | `b04df23bb26e2e87e2386879fb119b1a54ef50191b3c3988db87c636893c9773` |
| `test_capacity.CapacityTests.test_tpm_and_tpd` | 0.001s | `8c3ad9a6c873d2e7c448c3d3dc4a0e0071c3deefee3ac13e9c765084dab8d7dc` |

## Remaining HOLDs

Actual Free eligibility, provider organization/account/project quotas, split input/output TPM, live rate headers, live provider response, inference, runtime/admission/transport and real billing remain UNKNOWN/HOLD. The old compatibility label is not eligibility proof. No provider-wide limits inferred, no actual SDK/account/credential/API access, no START/native/Windows/WSL/browser/listener/live activation, no CI/merge/repin/payment. No physical STOP or provider billing protection claim. Keep isolated NZ577 approval/receipt distinct; later explicit real account/route/authority qualification is separate.
