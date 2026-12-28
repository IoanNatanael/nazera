# NZ458 — protected conversation-create fixture

**GO_SCOPED_FOR_INDEPENDENT_REVIEW / LIVE_HOLD / I6_UNKNOWN_NO_REPLAY.**

Registry `nazera-missions` commit `22822dae3961b5e417b4a0eb0328de207bd771d0`, `missions/NZ-458.json` blob `528528b160ae7e5d9dcc2daa308784646b0888c6`. Direct manual cloud relay only; no NEXUS ATT/ACK/receipt. Branch and commit searches returned no NZ458; no local stage/execution existed before this work. Independent Stage3 mandate only; NZ457 interrupted with unknown I6 results, no I6 tests or replay. Base `164e1a02c44585954dfe2deacef62c4e89074653`, tree `c533139d0a49522689f99ac674845290277b4398`, 363 blobs. I5 scoped acceptance, not a release. Exact NZ366 design and NZ367 contract files read from base (pins below). Candidate delta is exactly 2M+3A (including this report); all other paths remain at base. No original tests, UI, launcher, metadata schema, authority, grant, DB selection or project registration edits.

## Contract and actual implementation

- Single canonical private POST `/api/projects/{lowercase32hex}/conversations`. Original `do_GET` source byte-for-byte identical; other route pairs unchanged. Existing validated route, Host/Origin/paired token, OFFLINE_DEMO unconditional refusal still run first. Canonical mutation closes connection, requires exactly one canonical positive decimal Content-Length <=1024 before body read, exact JSON content type (optional literal UTF-8 charset), no ambiguous Host/Origin/Sec-Fetch-Site, Transfer-/Content-Encoding or Expect. Strict UTF-8 JSON object, exactly one string name; duplicates, invalid UNICODE/JSON constants and extra keys refused. No path or project override in body.
- Explicit private create binding separate from read-only binding, exact identity match to existing read binding, ProtectedFixtureStore only, real registered FixturePin mode2 PROJECT_METADATA_BOUNDS_V1 and existing checked lease. Pin must own actual threading.Event identical to the existing execution_authority._STOP, not a boolean or independent switch; tested through explicit fixture injection. Poison/missing/foreign/invalid deny; no default binding or global workspace lookup. This is **cooperating trusted in-process fixture only**; not live STOP wiring, native identity or physical isolation.
- Reuses Store.create_conversation and its existing _transaction(write=True), root scope verification, normalization, unique name, limits, metadata digest, STOP checks, independent registered pin/lease, and checked ledger/pair commit. No raw SQL in adapter, no new grant/default registration. Exact positive post-commit checked store + scoped list readback + summary + positive lease/latch recheck. Returns 201 only {conversation:{id,project_id,name,revision}}. No draft/messages/root/legacy/provider output.
- Existing Handler.respond guarded export remains. Only new route supplies conservative mutation_effect_possible flag for 201/503. Lost post-commit readback, export denial or exception after possible write -> fixed 503 HOLD_DENIED/UNCERTAIN, never a safe conflict or retry. A broken response wire cannot deliver HOLD; close connection without a second response, client must treat lost response as uncertain and reconcile manually. No auto retry, reconstruction, re-anchor or refund. No physical durability/antirollback claim.
- Invalid/NOT_FOUND/CONFLICT/LIMIT sanitized; absent 403, foreign/poisoned/STOP 503; unsafe unknown failures fixed HOLD. Existing positive rollback/capacity semantics retained, no physical STOP atomicity/latency SLA. Snapshot proof is point-in-time.

## Focused final socketless campaign

Linux CPython 3.12.16 / SQLite 3.55.0. Exact source-only disposable stage; tests use original fake wire/Handler, real bounded POSIX synthetic fixture, independent pin, real SQLite, existing profile flock and STOP event. Unrelated services and export boundary use original synthetic spies. No actual listener, native Windows/process, active profile, credential store, provider, model, scanner, real project roots, payments or browser. No I6 or broad qualification. Initial and intermediate eight-test checks 8/8 each; final scoped 8 distinct method bodies, 8 PASS, 0 FAIL/ERROR/SKIP, exit 0. No inheritance of original test cases. Final 21/21 staged Python SHA256 checked unchanged post-test. Two design docs verified exact. Guard: env -i, isolated HOME/TMPDIR/RSA_DATA, -I -S -B, 70s wall bound, CPU50/55s, AS512MiB, FSIZE16MiB, umask077; source immutable, SQLite only disposable studio.sqlite, direct network/socket, child, non-fixture writes, external reads and ctypes native load denied. Six negative controls all refused; zero unexpected audit denials. Cooperative audit harness, not OS-level egress or OS boundary proof.

| Oracle | Result / observed effects |
|---|---|
| test_create_and_exact_get | PASS; newly normalized name and ID, exact 201 scope, original GET summary and empty messages, wrong project 404; exactly one conversation added, ledger digest same, metadata changes, no project/message change |
| test_duplicate_normalized_same_name_other_project_and_missing | PASS; duplicate 409 and unknown 404 with byte-identical snapshot; same name in other project independently allowed |
| test_missing_readonly_forged_and_foreign_binding | PASS; absent/read-only/foreign/forged refused before host.connect, snapshot unchanged |
| test_anchor_drift_never_repairs | PASS; corrupted disposable marker remains exactly as injected, no metadata row/DB-byte mutation, HOLD |
| test_actual_stop_latch_before_writer | PASS; bound event is actual authority STOP, no writer, unchanged snapshot and latch retained |
| test_offline_auth_and_framing_before_effect | PASS; offline, token, host, noncanonical path, oversize/truncation/duplicate/bad headers deny before adapter, no mutation |
| test_strict_json_and_root_denial | PASS; duplicate/extra/type/surrogate/invalid UTF-8/invalid name/constants refused; missing root HOLD, unchanged snapshot |
| test_postcommit_uncertainty_no_retry | PASS; injected postcommit readback loss, export denial and combined readback/export exception each yield 503 UNCERTAIN, three distinct intended rows, no replay, ledger digest unchanged |

The pre-feature original `test_get_body_transfer_encoding_and_post_denied_without_mutation` expects the now-authorized canonical POST to fail at parse(), so it is intentionally unmodified and **NOT_RUN / obsolete POST route oracle**, not declared PASS. Read-only behavior verified within the new focused oracle; remaining original GET/STOP/full-suite tests NOT_RUN this mandate. Existing I5 raw legacy/platform HOLD and I6 interruption UNKNOWN preserved. No hidden remapping of test counts.

Final transcript SHA256 `7aace0180c8cd0b1f48ec116345fe796a4ce37717201454fb519faea1a6a21ba`, final Python manifest SHA256 `54eb5baa4daec0ef95ab7e1092c763520af891cf88b141338db51fd7feefe853`, harness SHA256 `66dd866e8de82549f2f4179cad9a97f489db08d907e52e915a154d2aac1f885a`. Preliminary transcripts `4789f3cafebd082e63a9704df4851b5f19c2ae7f40143cc8ab71228d884e8dc2` and `1ff146ddd00010a400c3911c611ab2207d007aebbe570ac669f84b26b185d292` retained as developmental results, not additional distinct tests.

Exact staged Git blob pins (final source and design docs):
```
app.py 5233b8c9da8ac08fac21273aebf4b2352a033bdb
cle_budget.py a4eb9e978ed63dc391dc66520b90b484804f9a18
docs/architecture/NZ367-PROJECT-SCOPE-CONTRACT.md d88588198b55e6abd4843d94d0d8076f80424949
docs/design/NZ366-PROJECT-CONVERSATION-UX.md 8f46828579a74b74c49bb05ce1b144beea84ad29
execution_authority.py 3539e3f34eeb035615590977d6d08909ae3ab253
http_routes.py efdc96cfe6fc258d772e0abc03511ed2e2c8e360
identity.py e0293de7b9f44ac65fd6b5ebb2701997e57a60b6
profile_guard.py 4d9a34580383ef264a0a79c5c3efda6d6474be8b
project_fixture_create_conversation_http.py d43ef6f840d87f814dca05a412261f3688dadbf8
project_native_transaction_owner.py 4e327f32b1645d100859ac8d341577aaeb4f9d8d
project_read_only_http.py 5c0f95a40e11a9dbea9395722f7e5a68f111199f
project_scope.py 0fe86aebfed13249337caf56d4385e40f1ca17f4
project_scope_adapter.py 964e0acaab1ad7903fda97d1b7cefb2984043e21
restricted_policy.py 8586975cae5e3cdeb564f5f2848d6a1853f592e2
security_control.py 22db1802cba7d99488b2b10ce6ebaf5cb0db79ef
security_state.py 804219ffa8df892d130c14f3cc2067632545f1f5
stop_signal.py 00a61daab3bd85dfe53572ec146e9d4b692fec0d
storage_paths.py 817fd49ce18c8daa510b9b1d9505b9fb949af189
tests/test_project_fixture_create_conversation.py b4883f3562839688c6147f0439fd6550013a6cb0
tests/test_project_metadata_bounds.py 6c4eb96db1bc4b33562155f050215b2ee6a8eeea
tests/test_project_metadata_integrity.py cee1f6657a01b98ac1e56b2ad94626a7deca3aa8
tests/test_project_read_only_http.py 2a0a20f86661a01b70a2f552f027c511bbc794f6
tests/test_stop_admission.py 3dd9ecd833287e19d77209caa967266b9335b992
```

No integration, launch, re-pin, main/merge/CI, real credential/provider/payment or native qualification. Learning OFF · Restricted · Free-only · Decision2 OFF.
