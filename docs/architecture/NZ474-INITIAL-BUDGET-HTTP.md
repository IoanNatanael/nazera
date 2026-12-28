# NZ474 — initial Director advisory on the existing C HTTP route

**GO_SCOPED_INITIAL_HTTP_AND_CONTINUATION_REGRESSION / ACTUAL_RUNTIME_HOLD**

Product parent `14bcdec97c8d7481d84ce7360810a53260f4ddc0`. Candidate `candidate/nz474-initial-budget-http`. Exact scope: only the existing C budget-preview branch in app.py, new initial_director_budget_preview_http.py, its socketless tests, and this report. 1M+3A; all 396 other parent blobs unchanged. No HTTP parser, render/marker, static UI, continuation adapter, evaluator, detached projector or original tests modified.

## Contract

Same canonical authenticated private bodyless GET `/api/autonomous/{mid}/budget-preview`, same single `_adaptive_budget_preview_fixture` server attribute. Exact type continuation binding retains the existing untouched adapter and response path; exact NZ473 FixtureBinding enters the initial adapter only. Missing, unknown, malformed or foreign binding fails closed; no fallback to either branch or ordinary engine. No new server attribute or route. Initial exact MID from permit; foreign MID fixed 404 before projection; prior Host/Origin/Sec-Fetch/auth/canonical route and strict framing (single Host, optional single Origin/Sec-Fetch-Site, no body except CL absent or exact 0, no TE/CE/Expect/CT) unchanged. Offline first, all four P attributes excluded, even if None. No module import in absent-binding branch. Initial mode flags derive from actual already-guarded server state and the single exact type, never from request parameters.

Initial bridge invokes actual unchanged NZ473 preview exactly once for accepted initial request, local first Director decision, no model call or authority. The original owner/permit/observations/proposal/approval/shared STOP references are captured by identity and rechecked. Strict fixed five-key envelope and five-key preview; only bounded non-boolean integers, exactly 1 estimated call, soft=2, positive estimated tokens<=32768, seconds<=240, 15 hard aggregate counts using the existing NZ462/NZ473 caps, mission cloud=0, deadline covers estimated seconds. Output copies only allowlisted counts. Invalid or unproven result becomes fixed HTTP503 `{"scope":"SYNTHETIC_FIXTURE","operational_authority":false,"status":"HOLD","reason":"UNCONFIRMED","preview":null}`. No route, IDs, paths, prompts, snapshot, raw error, hashes or account/window information returned.

Before positive publication the existing actual handler checks current validated header/session token, same server object and sole binding, no P/D and no closing/STOP. Bridge revalidates exact approval and owner/anchor/marker via existing NZ473 helpers; identity and STOP also checked after independent owner callback. Then existing respond export_guard is invoked once with the already encoded bytes. The existing respond post-export draft_fence callback is reused as a read-only fence; no new serialization/response or bypass. **Existing generic transport-boundary behavior retained:** if the fence fails during/after export, respond sends its existing fixed 503 `{"error":"HOLD_DENIED"}` (no preview member or counts), rather than the adapter's five-key null envelope. If export itself denies, existing fixed 403 export refusal applies. This is intentionally preserved because respond outside the one authorized branch must remain unchanged; consumers must treat both as HOLD, never interpret them as an advisory. If exact uniform late-error envelope is later required, a separate authorized response-helper change is needed. No claim of atomicity past final checks or browser/native/runtime qualification.

NZ473 detached preview retains its protected post-project native readback before adapter handoff; late fence checks current owner/anchor/STOP and approval, not a second estimation or duplicate native checkpoint projection. Point-in-time only; no new authority, quota proof or subsequent model call. No initial UI marker in this mission; existing marker is continuation-only.

## Tests

Actual socketless Handler.handle_one_request on fake wire, actual NZ418 owner and protected store. Positive literal 1 call, 3208 estimated tokens, 240 seconds, soft2; unchanged NZ473 projector/evaluator exactly once (and one normal export check); DB digest/anchor unchanged; zero writer, reserve, dispatch, grant, workspace selector or continuation projector effects. Strict literal body and Content-Length.

Seven new focused methods cover:
- Actual positive and output privacy.
- Absent/unknown bindings, wrong MID, all four P attributes.
- Auth/Host/Origin/Sec-Fetch, invalid wire framing, wrong method, aliases, offline/closing/STOP before invocation.
- Foreign real owner, stale permit, altered proposal, actual seeded history (no evaluator in history).
- Malformed actual result (authority, extra route/account, invalid soft count, bool token estimate, cloud residual), generic null HOLD.
- Token/server/binding/STOP/P/D/closing drift after real preview; no counts or fallthrough.
- Token/server/binding/STOP/P/D/closing and actual marker drift after export, existing export denial, fixed legacy error with no counts; no second response.

Original NZ462 seven tests executed in separate fresh process unchanged. Actual continuation fixture and evaluator, one/two partials, partial HOLD, prior default/wrong/foreign binding, auth/framing/STOP/stale/readback and malformed output, all PASS; no new continuation logic or fallback.

## Actual execution and pins

Dot Cloud (not Azure), uid1000, Python3.12.16/SQLite3.55.0, UMask0077, env-i, -I -S -B, 60s wall bound/fresh process, CPU50/55s, AS512MiB, 16MiB file cap. Initial uses H02 service boundary stubs, actual app Handler and actual NZ473/NZ418 source; no product provider/model/credential bootstrap. Separate continuation regression imports real engine source with only stock stdlib ctypes/wintypes initialized before audit, synthetic credentials.load once mocked None and model_registry.load once mocked empty catalog during import, then hard spies zero calls after bootstrap. No actual credentials/model access. The test-specific audit before product imports denies socket/DNS/process/ctypes effects, non-owned SQLite connections, external writes and credential/registry files, foreign descriptor locks. Allows only exact disposable fixture DB URI modes and scoped source/stdlib and root traversal reads. Not a complete OS/native SQL sandbox and not B467 preparation clearance. Export permitted/denial is a synthetic spy, not actual credential scan; actual normal Handler response path and fence tested. No actual listener/browser.

Runner SHA256 `f89c1390609dfc9b2a3bf2ec28767deef433f663db12e815120bbfaebf3d3b98`.
```sh
env -i PATH=/usr/bin:/bin LC_ALL=C.UTF-8 HOME=/tmp/nz474/run TMPDIR=/tmp/nz474/run \
  RSA_DATA=/tmp/nz474/run/profile NAZERA_SESSION_POLICY=restricted \
  timeout 60s "$P" -I -S -B /tmp/nz474/guard.py initial
env -i PATH=/usr/bin:/bin LC_ALL=C.UTF-8 HOME=/tmp/nz474/run TMPDIR=/tmp/nz474/run \
  RSA_DATA=/tmp/nz474/run/profile NAZERA_SESSION_POLICY=restricted \
  timeout 60s "$P" -I -S -B /tmp/nz474/guard.py continuation
```

73 exact source files staged from Git blobs, all 72 other staged files SHA256 unchanged. Original app blob `0d2ad5ef276cb3413669c527c978ae1cd410031b`; new app `ded600db8db0beace018a7cee0b859b65c929a8c` SHA256 `fefe9972ca363e3d697ae8546fb043711c03875d1a30bf5eca61bb131df84f5e`. New adapter `e1853ad92b1d071fcec2da8a441985efdf23c2eb` SHA256 `d9e459c7dfc9b6633e0a43f0fcc1c95303d587f28ed297ea0a0cffa8a7791e6c`. New tests `6b8edd3ca771c4d89939ada58aa10e7cb7c80038` SHA256 `67bfb86fc2af588a1145042c3bd71ac93ff0504970fdd591923ce94b5d58e66b`. Old NZ462 test `a6e0e421f03735f3c1667711475abff854ad8495`, adapter `eff36618fc1db3cac36ae7818908c49be7a7bc27`; original NZ473 preview `3fc2bf2e7cba7b175839b41780e0a1b3d943be8e`; HTTP parser `12ad0f2250445a038754756f4a00ff8583cdcda3`.

| Run | PASS | FAIL/ERROR/SKIP/audit denials | Exit | Raw SHA256 |
| --- | ---: | --- | ---: | --- |
| First initial | 7 | 0/0/0/0 | 0 | `93ef8f5f09f5be9a39409213a64a8b2b908a28412894f6eec5ce5dac43aa3f13` |
| First NZ462 | 7 | 0/0/0/0 | 0 | `55e806c86e0493333aa3ca88e4245723c44745132ee8622bb7fd83d437fe7570` |
| Final initial (added stale and late server/D/closing subcases, test-only) | 7 | 0/0/0/0 | 0 | `18b058651f11899361dc70207d605cf44abe88e769816b8b5a3add4873b1fbf1` |
| Final NZ462 | 7 | 0/0/0/0 | 0 | `2c7d7ccd492d82738592dba1ca7086ca5e873bbbb641137920c1c84286ca2d70` |

No additive count of repeated passes. Raw exact stdout+stderr transcripts follow.

### initial (exit0)

```text
Python 3.12.16 SQLite 3.55.0 uid 1000 bootstrap (0, 0)
test_auth_origin_framing_offline_and_stop_before_projection (test_initial_director_budget_preview_http.InitialHTTPTests.test_auth_origin_framing_offline_and_stop_before_projection) ... ok
test_default_unknown_wrong_mid_and_four_p_bindings (test_initial_director_budget_preview_http.InitialHTTPTests.test_default_unknown_wrong_mid_and_four_p_bindings) ... ok
test_exact_initial_positive_real_once_and_no_effects (test_initial_director_budget_preview_http.InitialHTTPTests.test_exact_initial_positive_real_once_and_no_effects) ... ok
test_foreign_stale_and_nonempty_real_history_hold_no_fallthrough (test_initial_director_budget_preview_http.InitialHTTPTests.test_foreign_stale_and_nonempty_real_history_hold_no_fallthrough) ... ok
test_malformed_adapter_result_all_counts_withheld (test_initial_director_budget_preview_http.InitialHTTPTests.test_malformed_adapter_result_all_counts_withheld) ... ok
test_post_export_fence_and_existing_export_denial (test_initial_director_budget_preview_http.InitialHTTPTests.test_post_export_fence_and_existing_export_denial) ... ok
test_post_projection_binding_token_server_stop_drift (test_initial_director_budget_preview_http.InitialHTTPTests.test_post_projection_binding_token_server_stop_drift) ... ok

----------------------------------------------------------------------
Ran 7 tests in 0.278s

OK
AUDIT_DENIALS 0 []
```

### continuation (exit0)

```text
Python 3.12.16 SQLite 3.55.0 uid 1000 bootstrap (1, 1)
test_default_wrong_foreign_binding_and_project_mode_before_projection (test_adaptive_budget_preview_http.PreviewTests.test_default_wrong_foreign_binding_and_project_mode_before_projection) ... ok
test_framing_offline_auth_and_stop_before_and_after (test_adaptive_budget_preview_http.PreviewTests.test_framing_offline_auth_and_stop_before_and_after) ... ok
test_hard_cap_partial_hold_counts_no_actionable_estimate (test_adaptive_budget_preview_http.PreviewTests.test_hard_cap_partial_hold_counts_no_actionable_estimate) ... ok
test_malformed_result_withholds_all_counts (test_adaptive_budget_preview_http.PreviewTests.test_malformed_result_withholds_all_counts) ... ok
test_one_partial_exact_estimate_and_residual (test_adaptive_budget_preview_http.PreviewTests.test_one_partial_exact_estimate_and_residual) ... ok
test_stale_receipt_and_final_readback_hold_null (test_adaptive_budget_preview_http.PreviewTests.test_stale_receipt_and_final_readback_hold_null) ... ok
test_two_partials_director_overhead_soft_zero (test_adaptive_budget_preview_http.PreviewTests.test_two_partials_director_overhead_soft_zero) ... ok

----------------------------------------------------------------------
Ran 7 tests in 1.176s

OK
AUDIT_DENIALS 0 []
POST_BOOTSTRAP_CALLS 0 0
```

### final-initial (exit0)

```text
Python 3.12.16 SQLite 3.55.0 uid 1000 bootstrap (0, 0)
test_auth_origin_framing_offline_and_stop_before_projection (test_initial_director_budget_preview_http.InitialHTTPTests.test_auth_origin_framing_offline_and_stop_before_projection) ... ok
test_default_unknown_wrong_mid_and_four_p_bindings (test_initial_director_budget_preview_http.InitialHTTPTests.test_default_unknown_wrong_mid_and_four_p_bindings) ... ok
test_exact_initial_positive_real_once_and_no_effects (test_initial_director_budget_preview_http.InitialHTTPTests.test_exact_initial_positive_real_once_and_no_effects) ... ok
test_foreign_stale_and_nonempty_real_history_hold_no_fallthrough (test_initial_director_budget_preview_http.InitialHTTPTests.test_foreign_stale_and_nonempty_real_history_hold_no_fallthrough) ... ok
test_malformed_adapter_result_all_counts_withheld (test_initial_director_budget_preview_http.InitialHTTPTests.test_malformed_adapter_result_all_counts_withheld) ... ok
test_post_export_fence_and_existing_export_denial (test_initial_director_budget_preview_http.InitialHTTPTests.test_post_export_fence_and_existing_export_denial) ... ok
test_post_projection_binding_token_server_stop_drift (test_initial_director_budget_preview_http.InitialHTTPTests.test_post_projection_binding_token_server_stop_drift) ... ok

----------------------------------------------------------------------
Ran 7 tests in 0.327s

OK
AUDIT_DENIALS 0 []
```

### final-continuation (exit0)

```text
Python 3.12.16 SQLite 3.55.0 uid 1000 bootstrap (1, 1)
test_default_wrong_foreign_binding_and_project_mode_before_projection (test_adaptive_budget_preview_http.PreviewTests.test_default_wrong_foreign_binding_and_project_mode_before_projection) ... ok
test_framing_offline_auth_and_stop_before_and_after (test_adaptive_budget_preview_http.PreviewTests.test_framing_offline_auth_and_stop_before_and_after) ... ok
test_hard_cap_partial_hold_counts_no_actionable_estimate (test_adaptive_budget_preview_http.PreviewTests.test_hard_cap_partial_hold_counts_no_actionable_estimate) ... ok
test_malformed_result_withholds_all_counts (test_adaptive_budget_preview_http.PreviewTests.test_malformed_result_withholds_all_counts) ... ok
test_one_partial_exact_estimate_and_residual (test_adaptive_budget_preview_http.PreviewTests.test_one_partial_exact_estimate_and_residual) ... ok
test_stale_receipt_and_final_readback_hold_null (test_adaptive_budget_preview_http.PreviewTests.test_stale_receipt_and_final_readback_hold_null) ... ok
test_two_partials_director_overhead_soft_zero (test_adaptive_budget_preview_http.PreviewTests.test_two_partials_director_overhead_soft_zero) ... ok

----------------------------------------------------------------------
Ran 7 tests in 1.177s

OK
AUDIT_DENIALS 0 []
POST_BOOTSTRAP_CALLS 0 0
```

## Disposition

Scoped socketless initial/continuation fixture results only. Existing late-fence generic transport error described above. No UI, model, quota or native qualification. B467 preparation HOLD, I6 UNKNOWN/HOLD/no replay. No launch, repin, activation, merge/main/CI, real provider/model/credential/payment. Learning OFF, Restricted, Free-only, Decision2 OFF.
