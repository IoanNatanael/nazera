# NZ476 — selected project conversation context summary

**GO_SCOPED_SYNTHETIC_CONTEXT_SUMMARY_HTTP / RUNTIME HOLD**

Product parent `2b2ffa67168386efab4f0423d70e93e6c3d185c1`, candidate `candidate/nz476-context-summary-http`. Exact 2M+3A: app.py one GET branch and three existing C marker/GET/current P-attribute exclusion lists; http_routes.py one canonical GET; new project_context_preview_http.py, its socketless tests, this report. All 401 other parent blobs unchanged, no UI/marker additions, no context composer/memory/skill/engine/writer/evaluator/launcher changes.

## Scope and trust boundary

Same existing private pairing and Host/Origin/Sec-Fetch checks. Exact GET `/api/projects/{32hex}/conversations/{32hex}/context-preview`, no query or POST, no request body (Content-Length absent or exact 0 only, no TE/CE/Expect/CT, one Host and at most one Origin/Sec-Fetch-Site). Offline first; no closing, STOP or C co-enablement (even C attr None). Existing C marker and GET guards exclude the exact new P context attribute, including orphan/None, without changing ordinary continuation behavior. No new UI marker, no auto read.

New fixed in-process _project_context_preview_fixture binding only alongside the exact existing _project_read_only_fixture; ProtectedFixtureStore (not native store), same protected lease, mode2 policy pin and actual shared authority._STOP Event (same as pin latch), explicit independent original ContextFixtureAuthority owner/approval/permit and fixed local query/vector/catalogue/review/host/request/window. The bridge freezes external vector and structured inputs as canonical immutable bytes after original validation. No request-derived query/vector/catalogue/budget/path/host or permit. No self-issued approval. Owner.project_store must be that exact read store before content access. Request pair compared to permit exact pair before owner/root/content/compose: mismatch 404. Even a synthetic approved but nonexistent composite pair is checked via actual protected _owned transaction before root or content/skill selection (404); no foreign IDs or root status echoed. No fallback/global lookup or claim that project-wide memory is conversation-only.

Permitted positive uses actual unchanged NZ464 compose exactly once (and one existing project-scoped memory search and one actual reviewed skill selection). No additional search/selection, index, new database, tokenizer or model. The adapter verifies exact typed ContextPacket, memory and skill sections, native approval pins, hit count min(k,approved inventory length)<=5, unique selected inventory IDs with exact source/content/bytes privately checked, approved public catalogue skill ID and exact manifest/text/content pin, all independently supplied bounds and exact aggregate sum<=window. No rank or score reconstruction. No text/packet returned, no partial result on mismatch. The only public positive keys:
- scope SYNTHETIC_FIXTURE, operational_authority false, status SYNTHETIC_DATA_ONLY, actual_token_count UNKNOWN;
- preview: memory_hit_count, skill_id (the independently approved public catalogue ID only), memory_token_upper_bound, skill_token_upper_bound, occupied, generation_reserve, framing_reserve, context_window, combined_token_upper_bound, fits_context_window true.

Fixed bounded 4096-byte metadata wire; no retrieved text, IDs other than approved public skill ID, query, path, vector, scores, hashes, prompt, evidence or grant. Synthetic fixture result only, not a prompt, entitlement, model call, runtime approval or actual token count. All malformed/unconfirmed results generic 503 scope/status/authority/UNKNOWN with preview null. Wrong target 404, unavailable binding 403, malformed 400.

After original compose completes, validate typed result; repeat the unchanged original _final/checks only (independent pins, owner, exact protected selected read/positive exit, original memory file and project anchor bytes, root, export boundary and STOP), plus exact current server/token/read+context binding/C/D. The existing normal respond export is invoked once with encoded metadata then existing draft_fence rechecks actual same mode/session/server/bindings and original final checks. No extra semantic search or selector. Existing helper's late-fence generic 503 HOLD_DENIED/error (no preview member/counts) and export denial403 intentionally retained, as in NZ474, no helper change or double response. Point-in-time, not atomic with later use, no native isolation claim.

## Actual independent literal fixture results

Original actual NZ464 independent context fixture and NZ434 scoped memory, checked-in NZ449 catalogue. Three approved project-memory hits, one skill evidence-validation, supplied bounds memory192 + skill96 + occupied256 + generation reserve128 + framing reserve16 = **688 / 1024**. Actual tokens UNKNOWN. All original stores/anchor byte parity; one actual compose/search/select on positive. No actual provider, embedding, model, quota or keys.

Seven new focused socketless actual Handler tests:
- Positive exact body and privacy, one compose/search/select, original no-effect DB/anchor parity and writer/content-view spies; no legacy search.
- Wrong p/c route before owner/root/content, and actual approved-but-nonowned pair before root/content/compose.
- Default/unknown/malformed, mismatched read and foreign actual owner, C orphan attribute in both directions (existing C marker/GET denied), D/closing/shared STOP.
- Auth/Host/Origin/Sec-Fetch, malformed framing, canonical aliases/query/POST rejected before compose.
- Actual result with malformed authority, type, budget, skill, duplicate/inventory text or HOLD: no counts or fallback, exactly one original search/selector.
- Post-compose token/server/read/context binding/shared STOP/approval/owner/root/C drift all generic HOLD.
- Post-normal-export token/read/context binding/STOP/approval/root/C drift and existing export denial: no counts and no second response/search.

Original NZ464 seven bodies run separately unchanged.

## Execution

Dot Cloud (not Azure), uid1000, Python 3.12.16/SQLite3.55.0, UMask0077, env-i, -I -S -B, 60s wall per fresh process; CPU50/55s, AS512MiB/file16MiB. Standard ctypes/wintypes initialization before audit only, no native Windows calls. HTTP uses H02 service boundary stubs except real semantic_memory and export_guard; actual app Handler, actual mode2 stores and original pure synthetic checked_text export boundary. HTTP permitted spy uses real pure contains_secret with synthetic markers and current token only, no live credential registry. After first raw failure, diagnostic stub fixed to H02 synthetic sanitized diagnostic (existing app outer parser/Host errors otherwise consult mocked known_secrets). No credential function executed, no registry was read. The separate original test uses original synthetic boundary and real semantic store. Additional audit before product imports denies socket/DNS/process/ctypes effects, named credential/provider/registry imports, external writes, unowned SQLite and foreign descriptor locks. Only exact owned disposable nz434 profile/workspace/studio.sqlite and profile/semantic/memory.sqlite (fixture setup Path or scoped URI), no other DB. Test-only Python guard not comprehensive OS/native SQL sandbox and not B467 approval.

Runner SHA256 `60a5bfd9c5e5fc43b15e895f375bb7b8f5cd2f9f9ba019a0fc5381f04a0c08ca`.
```sh
env -i PATH=/usr/bin:/bin LC_ALL=C.UTF-8 HOME=/tmp/nz476/run TMPDIR=/tmp/nz476/run \
  RSA_DATA=/tmp/nz476/run/profile NAZERA_SESSION_POLICY=restricted \
  timeout 60s "$P" -I -S -B /tmp/nz476/guard.py http
env -i PATH=/usr/bin:/bin LC_ALL=C.UTF-8 HOME=/tmp/nz476/run TMPDIR=/tmp/nz476/run \
  RSA_DATA=/tmp/nz476/run/profile NAZERA_SESSION_POLICY=restricted \
  timeout 60s "$P" -I -S -B /tmp/nz476/guard.py packet
```

33 exact source files staged from Git blobs, 31 unchanged exact SHA256 before/after; actual HTML additionally Git-verified for orphan C marker check. Original compose `6c9d0b0b49edcb27641dbd60b9870188dd03387c`, original NZ464 test `86bb9026d66892508d32095d935c719ce303d65a`, memory `0a8697bf378198825194a9c6abd324508912ac3d`, read adapter `5c0f95a40e11a9dbea9395722f7e5a68f111199f` unchanged. New app `811357b7554dbb5b6466a2797aead00a6c322e3d` SHA256 `fb4d2ad55eb966384550c6ce563bf12e360bbed695193d01322aca2ff6bfaf35`. Parser `f931a4d3c215be81a352103f55d303ce21461968` SHA256 `5ac59db25891ebb09c41c881b8a8587358eedbf43881a2492942ec0d72a3f5eb`. Adapter `01af6dd55f5919da3a76e0cb0de3f559393a024d` SHA256 `150a24dfb076a3b8b4b4b86cd5757f630218755f185cd7b287a0c2d6bf7c4261`. Test `1b3917862796a2043ad000c3805d58e496c1f302` SHA256 `43be9219f563e43c3827be3c9a68d3553765f482ed54206bc345aec13e9d274a`.

| Actual run | PASS/FAIL/ERROR/SKIP | Audit denials | Exit | Raw SHA256 |
| --- | --- | ---: | ---: | --- |
| First HTTP | 6/1/0/0 | 0 | 1 | `0112d024375737ec9cc047bcec6afba7d5231679a0115b7be087c4fdd91b946e` |
| First original packet | 7/0/0/0 | 0 | 0 | `fdd15004ae6b13a14e9859fd5358ce8a5d1f348003838019bc0fa87557c3dfa4` |
| Final HTTP | 7/0/0/0 | 0 | 0 | `ec081c35b842e6aa94af4848b3c4b250630db7e30882aa042671dccfa7b82ac1` |
| Final original packet | 7/0/0/0 | 0 | 0 | `704a9561561414eb39f7aa6bc815c130e9e7d959fc1c5417e40c203e8218db68` |

First HTTP raw failure from seven calls to mocked known_secrets during existing outer diagnostic error handling, caught by original NZ464 fixture tearDown; no actual credential lookup. Only new harness patched fixed synthetic diagnostic, then final exact tests passed with no registry calls. No product adjustment for failure. Preserve raw, no additive counts. Exact stdout+stderr follows.

### http-first (exit1)

```text
Python 3.12.16 SQLite 3.55.0 uid 1000
test_after_http_export_final_fence_and_existing_denial (test_project_context_preview_http.ContextHTTPTests.test_after_http_export_final_fence_and_existing_denial) ... ok
test_default_mismatched_read_owner_stop_offline_and_c_orphans (test_project_context_preview_http.ContextHTTPTests.test_default_mismatched_read_owner_stop_offline_and_c_orphans) ... ok
test_exact_positive_only_public_metadata_and_no_effects (test_project_context_preview_http.ContextHTTPTests.test_exact_positive_only_public_metadata_and_no_effects) ... ok
test_malformed_overbound_result_and_no_fallback (test_project_context_preview_http.ContextHTTPTests.test_malformed_overbound_result_and_no_fallback) ... ok
test_post_compose_session_owner_pin_stop_drift (test_project_context_preview_http.ContextHTTPTests.test_post_compose_session_owner_pin_stop_drift) ... ok
test_wire_auth_and_framing_before_compose (test_project_context_preview_http.ContextHTTPTests.test_wire_auth_and_framing_before_compose) ... FAIL
test_wrong_route_target_before_owner_and_actual_wrong_composite_before_content (test_project_context_preview_http.ContextHTTPTests.test_wrong_route_target_before_owner_and_actual_wrong_composite_before_content) ... ok

======================================================================
FAIL: test_wire_auth_and_framing_before_compose (test_project_context_preview_http.ContextHTTPTests.test_wire_auth_and_framing_before_compose)
----------------------------------------------------------------------
Traceback (most recent call last):
  File "/tmp/nz476/source/tests/test_project_context_packet.py", line 62, in tearDown
    self.fallback.assert_not_called();self.secret.assert_not_called()
                                      ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "/opt/codex/runtimes/codex-primary-runtime/dependencies/python/lib/python3.12/unittest/mock.py", line 910, in assert_not_called
    raise AssertionError(msg)
AssertionError: Expected 'known_secrets' to not have been called. Called 7 times.
Calls: [call(), call(), call(), call(), call(), call(), call()].

----------------------------------------------------------------------
Ran 7 tests in 1.479s

FAILED (failures=1)
AUDIT_DENIALS 0 []
```

### packet-first (exit0)

```text
Python 3.12.16 SQLite 3.55.0 uid 1000
test_combined_cap_and_exact_boundary (test_project_context_packet.PacketTests.test_combined_cap_and_exact_boundary) ... ok
test_exact_limits_no_truncation_or_cross_scope (test_project_context_packet.PacketTests.test_exact_limits_no_truncation_or_cross_scope) ... ok
test_exact_project_hits_one_reviewed_skill_and_budget (test_project_context_packet.PacketTests.test_exact_project_hits_one_reviewed_skill_and_budget) ... ok
test_final_export_owner_pin_and_stop_readback (test_project_context_packet.PacketTests.test_final_export_owner_pin_and_stop_readback) ... ok
test_no_match_denied_and_tampered_skill_or_memory_no_fallback (test_project_context_packet.PacketTests.test_no_match_denied_and_tampered_skill_or_memory_no_fallback) ... ok
test_unapproved_or_malformed_inputs_stop_before_calls (test_project_context_packet.PacketTests.test_unapproved_or_malformed_inputs_stop_before_calls) ... ok
test_wrong_owned_pair_before_root_or_content_and_foreign_owner (test_project_context_packet.PacketTests.test_wrong_owned_pair_before_root_or_content_and_foreign_owner) ... ok

----------------------------------------------------------------------
Ran 7 tests in 0.678s

OK
AUDIT_DENIALS 0 []
```

### http-final (exit0)

```text
Python 3.12.16 SQLite 3.55.0 uid 1000
test_after_http_export_final_fence_and_existing_denial (test_project_context_preview_http.ContextHTTPTests.test_after_http_export_final_fence_and_existing_denial) ... ok
test_default_mismatched_read_owner_stop_offline_and_c_orphans (test_project_context_preview_http.ContextHTTPTests.test_default_mismatched_read_owner_stop_offline_and_c_orphans) ... ok
test_exact_positive_only_public_metadata_and_no_effects (test_project_context_preview_http.ContextHTTPTests.test_exact_positive_only_public_metadata_and_no_effects) ... ok
test_malformed_overbound_result_and_no_fallback (test_project_context_preview_http.ContextHTTPTests.test_malformed_overbound_result_and_no_fallback) ... ok
test_post_compose_session_owner_pin_stop_drift (test_project_context_preview_http.ContextHTTPTests.test_post_compose_session_owner_pin_stop_drift) ... ok
test_wire_auth_and_framing_before_compose (test_project_context_preview_http.ContextHTTPTests.test_wire_auth_and_framing_before_compose) ... ok
test_wrong_route_target_before_owner_and_actual_wrong_composite_before_content (test_project_context_preview_http.ContextHTTPTests.test_wrong_route_target_before_owner_and_actual_wrong_composite_before_content) ... ok

----------------------------------------------------------------------
Ran 7 tests in 1.542s

OK
AUDIT_DENIALS 0 []
```

### packet-final (exit0)

```text
Python 3.12.16 SQLite 3.55.0 uid 1000
test_combined_cap_and_exact_boundary (test_project_context_packet.PacketTests.test_combined_cap_and_exact_boundary) ... ok
test_exact_limits_no_truncation_or_cross_scope (test_project_context_packet.PacketTests.test_exact_limits_no_truncation_or_cross_scope) ... ok
test_exact_project_hits_one_reviewed_skill_and_budget (test_project_context_packet.PacketTests.test_exact_project_hits_one_reviewed_skill_and_budget) ... ok
test_final_export_owner_pin_and_stop_readback (test_project_context_packet.PacketTests.test_final_export_owner_pin_and_stop_readback) ... ok
test_no_match_denied_and_tampered_skill_or_memory_no_fallback (test_project_context_packet.PacketTests.test_no_match_denied_and_tampered_skill_or_memory_no_fallback) ... ok
test_unapproved_or_malformed_inputs_stop_before_calls (test_project_context_packet.PacketTests.test_unapproved_or_malformed_inputs_stop_before_calls) ... ok
test_wrong_owned_pair_before_root_or_content_and_foreign_owner (test_project_context_packet.PacketTests.test_wrong_owned_pair_before_root_or_content_and_foreign_owner) ... ok

----------------------------------------------------------------------
Ran 7 tests in 0.680s

OK
AUDIT_DENIALS 0 []
```

## Disposition

Scoped socketless synthetic context summary only. Existing late-fence generic transport error remains. No UI/marker, actual browser/native/live roots, embedding/model/provider/credential/payment. Learning OFF, Restricted, Free-only, Decision2 OFF. B467 preparation HOLD, I6 UNKNOWN/HOLD/no replay. No activation/repin/merge/main/CI.
