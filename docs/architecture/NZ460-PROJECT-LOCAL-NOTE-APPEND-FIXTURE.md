# NZ460 — protected fixture-only local note append

**GO_SCOPED_FOR_INDEPENDENT_REVIEW / LIVE_HOLD / I6_UNKNOWN_NO_REPLAY.**

Registry `nazera-missions` commit `d0c91d4eb9e24923d0ad8a76799f7cb57adb718d`, `missions/NZ-460.json` blob `e8c6f84322be9cdb5b6f950a02bb4ab5be9d32fd`. Independent NZ459 acceptance `cbea77c8a002ab46b2c3021f394608171077104a`, blob `773e36f16bfa31755ad4a3f97bf228ce714f0deb`. Exact parent `0d9279e5ab6a1656761955da5bd21087a4e7ff05`, tree `180a4e806626da1c1b5c91c980e7efc49cedd162` (369 blobs). Branch/commit searches empty and no existing staging/execution identified. Direct manual cloud relay only; no NEXUS ATT/ACK/receipt. NZ366 and NZ367 exact design/contract reviewed (pins below). Prior NZ459 7 new UI + I5 5 + P20 + D VM and 2 actual marker results accepted as prior evidence, not rerun or attributed to this candidate. No I6 campaign, no retry/replay of NZ457.

## Exact scoped source delta

4M/3A (app.py, http_routes.py, project_scope.py, static/ui.js, new project_fixture_append_note_http.py, new tests/test_project_fixture_append_note.py and this report). No original test modification, no create adapter/root marker/HTML/style/launcher change, no new DB/schema/grant/authority.

- **Atomic ownership correction:** `Store._cas` moves only `summary=self._owned(p,cid)` before `self._scope(p)` in existing write transaction. No additional preflight transaction, no raw SQL in adapter; same revision equality, max revision, draft access, usage/caps, insert+update CAS, sequence and draft clear. Unknown/wrong pair returns same NOT_FOUND before any root status/recheck, draft/message access, no foreign data projection. Valid save_draft continues exact existing behavior; wrong pair uses same corrected _cas. Root unavailable on an actually owned pair still HOLD. Anchor metadata may internally validate all bounded tables; no claim that protected integrity hashing reads no metadata.
- **One exact canonical private route:** POST `/api/projects/{lowercase32hex}/conversations/{lowercase32hex}/messages`. Handler existing validated_route/guard/token and unconditional OFFLINE_DEMO first. New narrow branch before NZ458 create/legacy, closes connection, duplicate/ambiguous Host/Origin/Sec-Fetch-Site/Transfer-/Content-Encoding/Expect or Content-Type/Content-Length refused. Positive canonical decimal length capped at 100000 raw bytes BEFORE body read; exact JSON application/json or literal UTF-8 parameter. Exact JSON UTF-8 object with expected_revision int (no bool), text str, no duplicate keys/constants/extra/override, reuse _revision and _text(nonblank=True), <=16384 UTF8. Worst-case escaped ASCII note fits. Missing explicit append binding denied before reading body. App.py byte-identical to parent after removing the single new branch; GET, create, marker, response/export and old dispatch unchanged.
- **Separate synthetic append binding:** exact _FixtureAppendBinding and exact previously independently injected read binding by identity, existing ProtectedFixtureStore, FixturePin mode2 PROJECT_METADATA_BOUNDS_V1, checked lease/registered owner and exact Event identical to authority._STOP. Read/create alone, absent, foreign, invalid, poisoned or STOP denied. Trusted in-process injection only; no ordinary LocalServer binding and no marker/UI for append. Reuses existing Store.append_message authoritative writer; no path/profile lookup, extra grant, model or registration. No real native/physical authority claim.
- **Output and uncertainty:** positive write returns ConversationView/Message; exact p/cid/name/revision expected+1/seq/text and blank draft verified. Existing protected read transaction: _owned first, _scope, _messages exact final note seq/text; no draft projection/readback via _view, then positive transaction exit and binding/STOP check. 201 only {conversation:{id,project_id,name,revision},message:{seq}}. No text/draft/root/legacy/provider output. Stale CAS/invalid/missing/known checked limit are fixed sanitized codes; ambiguous failure or postcommit readback/export -> HOLD_DENIED/UNCERTAIN, not a safe conflict. If response wire fails, no alternate response is possible: close and require manual reconciliation, no retry/repair/re-anchor or inference of no effect. No physical rollback/STOP SLA.
- **UI:** one line extends generic api() POST denial to all project namespace paths in both Legacy and project view. Read-only path predicate and NZ459 dedicated create action untouched. No append control or draft/AI send.

## Actual bounded evidence

Linux CPython 3.12.16 / SQLite 3.55.0, existing fake wire and actual Handler, actual ProtectedFixtureStore/independent bounded mode2 pin/actual shared STOP Event; synthetic disposable POSIX root proof and original unrelated service/export spies. No listener, browser, native process, credential store or real profile/root. Node v24.24.0 `--check` static UI syntax PASS; no actual UI VM rerun this mandate. Only eight new focused socketless bodies; final **8 PASS / 0 FAIL / 0 ERROR / 0 SKIP**, exit0. Initial developmental 8/8 separate, not additional distinct tests.

| Actual final oracle | Observed |
|---|---|
| test_exact_append_and_scope_readback | PASS; append succeeds without create binding, exact 201 summary/seq and subsequent exact owned GET, rev 3→4/seq3, prior draft atomically cleared, one message, ledger digest same, metadata changes, no cross-project read |
| test_stale_cas_no_second_effect_and_save_draft_regression | PASS; stale CAS fixed 409 with byte-identical snapshot; direct synthetic save_draft 4→5 without new note and ledger unchanged; stale append 409 |
| test_wrong_pair_before_root_draft_or_messages_even_missing_root | PASS; four wrong/missing composite pairs fixed identical NOT_FOUND even unavailable root; _scope/_view/_messages spies not called, no root recheck, save_draft same refusal, unchanged snapshot; true owned root missing HOLD |
| test_strict_json_revision_note_and_maximum_escaped_payload | PASS; bool/float/negative/overflow revision, duplicate/extra IDs/invalid UTF-8/surrogate/NUL/blank/oversize text rejected before append. Worst-case 16KiB escaped text >98k raw within cap appended once and exact GET |
| test_framing_offline_auth_and_canonical_route | PASS; 100001 raw declared length exact 413, truncated/noncanonical/duplicate/ambiguous headers/route/token/host/offline before adapter, no persisted effect |
| test_separate_binding_absent_create_read_foreign_stop | PASS; absent/read/create/same-shaped foreign/invalid/STOP refuse before host.connect, unchanged snapshot; poison denies |
| test_stop_during_cas_rolls_back_and_no_create_permission_needed | PASS; actual bound STOP set during existing _view under CAS, transaction rolls back: unchanged protected snapshot, latch retained |
| test_postcommit_uncertainty_readback_export_and_wire_loss | PASS; three distinct synthetically authorized notes with explicit next revision after observed ledger/rows; lost postcommit readback and export denial each 503 UNCERTAIN, injected wire OSError after 201 attempt closes connection with one respond attempt/no second response. Exactly one intended row for each, contiguous sequences, unchanged ledger digest; no automatic retry |

The developmental campaign additionally used a deliberate same-revision negative CAS probe following wire loss (409, byte-identical snapshot, no effect); final test instead checks exact contiguous sequences without any repeat request after wire loss. Eight distinct test bodies overall. No original tests edited or broadly run, including historical previous POST parser oracle NOT_RUN intentionally changed by new authorized route; maintain I6 UNKNOWN and old raw limitations.

Python strict cooperative guard env -i, -I -S -B, owned temp HOME/TMPDIR/RSA_DATA, 70s wall, CPU50/55s, AS512MiB, FSIZE16MiB; source read-only, SQLite only disposable studio.sqlite, direct network/socket, child, non-fixture writes, external reads and ctypes native load refused. Six denial controls refused; zero unexpected denials. Not an OS physical isolation claim. Final targeted stage 26/26 SHA256 pre/post exact.

Final transcript SHA256 `b0f8a5794b3fd3016fd84ddd669392262e5e9ebb4f18fc0b521a506b1e6964f2`; developmental transcript `f5500d2fc6fdfe72992ecedb9a232069a88a2c07e60d84f884118c982ed5dd26`; guard `8ad76a6bf03b139ee07707dcc9a2753d1f23b11f8323c841b572e8c6649b8e8e`; final stage manifest `4a8642160fc8dd94f13cc345625ef5898adf5847ac1af76dbabf9894be4dc355`.

Exact staged Git blob pins:
```
app.py a7b8c2abab410f3ff70e5620a22bec5be5129093
cle_budget.py a4eb9e978ed63dc391dc66520b90b484804f9a18
docs/architecture/NZ367-PROJECT-SCOPE-CONTRACT.md d88588198b55e6abd4843d94d0d8076f80424949
docs/design/NZ366-PROJECT-CONVERSATION-UX.md 8f46828579a74b74c49bb05ce1b144beea84ad29
execution_authority.py 3539e3f34eeb035615590977d6d08909ae3ab253
http_routes.py 6429f443ab4798251ba07e1ca1662da9c64e678c
identity.py e0293de7b9f44ac65fd6b5ebb2701997e57a60b6
profile_guard.py 4d9a34580383ef264a0a79c5c3efda6d6474be8b
project_fixture_append_note_http.py c282d65abadf680131d22f0d2bd0b6ba46a1947a
project_fixture_create_conversation_http.py d43ef6f840d87f814dca05a412261f3688dadbf8
project_native_transaction_owner.py 4e327f32b1645d100859ac8d341577aaeb4f9d8d
project_read_only_http.py 5c0f95a40e11a9dbea9395722f7e5a68f111199f
project_scope.py 7fac127e64eda503c2ed58e23083ce447a60a7d5
project_scope_adapter.py 964e0acaab1ad7903fda97d1b7cefb2984043e21
restricted_policy.py 8586975cae5e3cdeb564f5f2848d6a1853f592e2
security_control.py 22db1802cba7d99488b2b10ce6ebaf5cb0db79ef
security_state.py 804219ffa8df892d130c14f3cc2067632545f1f5
static/ui.js 49fb74de19ff1f0133b93bd5cb14a74205a16fb2
stop_signal.py 00a61daab3bd85dfe53572ec146e9d4b692fec0d
storage_paths.py 817fd49ce18c8daa510b9b1d9505b9fb949af189
tests/test_project_fixture_append_note.py 42a4415b01b3b9c1536415f26a036910522966a5
tests/test_project_fixture_create_conversation.py b4883f3562839688c6147f0439fd6550013a6cb0
tests/test_project_metadata_bounds.py 6c4eb96db1bc4b33562155f050215b2ee6a8eeea
tests/test_project_metadata_integrity.py cee1f6657a01b98ac1e56b2ad94626a7deca3aa8
tests/test_project_read_only_http.py 2a0a20f86661a01b70a2f552f027c511bbc794f6
tests/test_stop_admission.py 3dd9ecd833287e19d77209caa967266b9335b992
```

No I6, live authority, real profile/root/listener/native/browser, provider/credentials/model/AI/paid calls, activation, merge/main/CI or launcher/repin. Learning OFF · Restricted · Free-only · Decision2 OFF.
