# NZ461 — selected conversation local note fixture UI

**GO_SCOPED_FOR_INDEPENDENT_REVIEW / LIVE_HOLD / I6_UNKNOWN_NO_REPLAY.**

Registry `nazera-missions` commit `7f4587f5e2d09a1d85b52728995e5731e649631c`, file `missions/NZ-461.json` blob `b74849f46c8f171610157c24a3afe43c0e36d5ff`. Private independent NZ460 acceptance `63cbc9ba399fb711d03293c14a878cef0424ad6b`, blob `fc7015056b250c39f1cb05167d13dafffd366cad`. Exact parent `3eebab30f2b84fdc8a2d2e8674a025c49a3bb18d`, tree `62e3c49e5dc5773de8f3ad4a9cc7dcda4079e686` (372 blobs). Branch/commit searches empty, no existing NZ461 staging/execution identified. Direct manual cloud relay only, no NEXUS ATT/ACK/receipt. NZ366 and NZ367 contract reviewed on exact parent (pins below). Prior Azure 372/372 Git and 8/8 append fixture accepted as previous evidence, not rerun or attributed to this candidate. No I6 campaign/repair/replay.

## Exact scope and source

4M/3A (app.py, static/index.html/style.css/ui.js, two new focused test files and report). All other parent paths unchanged; no append/create adapter, route, Store, authority/ledger/schema/grant, launcher or original tests changes. App.py byte-identical after removing the single new append marker block. Generic api() byte-for-byte identical; original POST deny remains across entire project namespace in either mode.

- **Presentation only:** app.py root emits `data-project-append-fixture="1"` iff non-OFFLINE_DEMO, exact separate append and read fixture attrs present and existing append adapter _store validates exact protected mode2 pin/lease/identity, actual shared STOP. Independent of create: append-only and both supported, create-only/read-only/ordinary/invalid/foreign/poisoned/STOP/offline not marked; no content/DB read or provisioning. Marker is public non-sensitive presentation, not authority. Actual backend remains definitive.
- **UI:** one labeled hidden/inert textarea + explicit local-note action below actual #project-messages, Graphite/Mint existing variables, 16KiB label and explicit draft-clear fixture warning, accessible status/manual GET, no AI send/draft editor. Updated wording to avoid broad readonly/writable promise; history remains read-only. Appended feature only when original/current marker, paired session, verified selected project and validated current conversation/history, positive STOP observation, safe revision increment, count<256. TextEncoder <=16384 UTF8 nonblank, no NUL/unpaired surrogate, exact raw JSON body <=100000. No implicit store or draft.
- **Single shared mutation gate:** create and append share busy and uncertainty checks in both handlers and controls. Cross switch/STOP/session invalidation clears input, aborts controller, preserves flight until actual settlement and neutral uncertainty without name/text leakage. Either uncertain write holds both mutations, even after manual list or conversation GET. Create-specific existing marker, action, positive reconciliation, old read/pairing/STOP semantics retained and regressions rerun.
- **Dedicated append:** capture p/c/name/revision/count+1/session/generation/validated history reference and controller. One POST to exact /api/projects/{p}/conversations/{c}/messages, exact {expected_revision,text}, no-store, redirect:error, bounded 10s deadline, no generic api mutation. Strict bounded 201 receipt with exact nested fields, decoded duplicate-key refusal, valid ID/name/pair/revision+1/seq. No optimistic render. Then one existing exact selected GET using same abort signal; full scoped history validates schema, contiguous seq, bounded literal text, exact revision+1/last message seq+text against submitted note. Only current capture can publish literal-safe full history. No automatic POST retry on timeout, malformed/ambiguous 503/receipt, failed readback, export loss, stale switch or STOP. Current exact token-invalid 403 locks current session only; stale response cannot lock newer selection. Known definite INVALID/NOT_FOUND/CONFLICT/LIMIT sanitized; conflict/unknown conversation holds append until a fresh exact selected GET. Explicit manual original p/c GET after uncertainty shows current validated history but does **not** release either mutation hold; failure remains HOLD. No global fallback. Lock/pagehide clear scoped data, leave neutral warning; adversarial D actual DOM removal retains STOP and neutral warning on existing demo result, no form restoration. No stored note or browser persistence.
- Refactored existing selected history validation/render into shared helper with same original checks and literal renderer; stores only current history count/revision/scope/session/generation metadata for captured note admission. Read routes unchanged. Cooperative UI state is not physical STOP/OS/authority proof.

## Actual scoped evidence

Linux Node v24.24.0, exact actual HTML-derived DOM (new harness adapted from I5/459, detached IDs really absent); VM codeGeneration disabled, no process/require/WebSocket, queued synthetic fetch only, no innerHTML. Node --permission exact reads test/static/ui.js/static/index.html, env -i, 30s wall. Final seven distinct new Node bodies **7 PASS / 0 FAIL / 0 ERROR / 0 SKIP**, exit0. Initial new UI campaign 6 PASS/1 FAIL because test note fixture exceeded 16384 by hardcoded prefix length; corrected solely new test to compute exact UTF8 prefix length. Intermediate 7/7 separately; no extra distinct count. Final evidence:

| Actual oracle | Observed |
|---|---|
| NZ461-01 | PASS; default/create-only/later forged marker no action, append-only independent, selected validated history, cap, unknown STOP and offline actual absence |
| NZ461-02 | PASS; invalid/oversize input zero POST, exact 16384-byte literal note, one exact POST + exact selected GET, no optimistic or HTML rendering, duplicate submit/generic Legacy and project POST refused |
| NZ461-03 | PASS; both directions shared create/append busy even programmatic submit; ambiguous result holds both |
| NZ461-04 | PASS; stale CAS conflict no retry, fresh exact manual selected GET required before distinct next explicit note; revision capture updated |
| NZ461-05 | PASS; lost response, actual VM timeout callback/abort, duplicate malformed receipt, failed GET and wrong returned note -> HOLD. Failed manual read remains uncertain; positive original exact manual GET displays history, both mutations still held |
| NZ461-06 | PASS; stale conversation then project switch abort, late 403 cannot lock/new view expose old note; current exact invalid-token locks, pagehide/persisted restore never replay |
| NZ461-07 | PASS; STOP globally reachable during pending selected readback, one STOP, one mutation, abort, actual D DOM removal, late 403 doesn't lock, preserved neutral warning and safe timer/page lifecycle |

Actual original unmodified VM regressions on final candidate, distinct fresh processes: NZ459 create 7/7, I5 DOM removal 5/5, P original read-only 20/20, D standalone VM PASS (one script, not counted as a unittest body). All exit0. Prior backend append tests not rerun; overall I6 remains UNKNOWN.

Actual Linux CPython 3.12.16/SQLite3.55.0 two new socketless root marker methods through original fake wire/Handler, actual protected independent bounded mode2 fixture/owner/latch, original synthetic unrelated/export spies. **2 PASS / 0 FAIL/ERROR/SKIP**, exit0. Append-only/both/create-only/read-only/default/offline plus invalid/foreign/stopped/poisoned, no marker writer/content read (spies, exact unchanged snapshot). Python env -i, -I -S -B, owned temp HOME/TMPDIR/RSA_DATA, wall70s, CPU50/55s, AS512MiB, FSIZE16MiB; source read-only, SQLite only disposable studio.sqlite, direct network/socket, child, non-fixture writes, external reads and ctypes native load refused. Six denial controls refused; zero unexpected audit denials. Cooperative guard only, no OS physical boundary qualification. 34/34 stage SHA256 pre/post exact.

Final transcript SHA256:
- New append VM `2eda4aebff0d0e538df74c10649ee8413b43ff0029c4f81909a6442aeaf22d2d`
- New marker `6407b8435f0f5d00910e99b8bc55cd849b7cc076293839a246efcc337429f19f`
- Original NZ459 VM `c598b51ad94f526cd2279bbda5e316d0587df9e4cc8f50b12db5a5fdc007472d`
- Original I5 VM `91355e05ca1910b853b6cd82f96d73133177a8cbb768d78926a5f5f6e37f6ec9`
- Original P VM `e5b075571df78d2c1b0277a5a13a59eb3711ec49243b401c1f97e36340c79a3a`
- Original D VM `9f1037f83c77217c4131a2b24efaf50468eb53fda1c09fef8f60fdae4e8695cd`
- Initial new VM 6/7 transcript `ab9acc74e2f6648de6ae4fb4f7de50013d5cb40c8ce1634d6627820719b03315`
- Python guard `c9db7bf1656ed7656463cb688b9e59cc069b2a2b32e5b8860be39e01b1eeea6b`, exact stage manifest `784f4ad328dd0eb6252320a7e5519bcfbb56ec0c9abadb9ccc7b275aa0d0ac36`

Exact staged Git blob pins:
```
app.py 07d750e053ed1034228d3cf0a38492989f81c41c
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
static/index.html 99e28405d8a0078b125df70cb11581ba39152238
static/style.css e22b24f7a21028f785c477e5b0f72f0f97421b06
static/ui.js 7d0097b31f066eda97ed4c44e8b42c65e643d29c
stop_signal.py 00a61daab3bd85dfe53572ec146e9d4b692fec0d
storage_paths.py 817fd49ce18c8daa510b9b1d9505b9fb949af189
tests/test_integrated_i5_ui.cjs b1d85b2131384264be6f52cae41bb971110825d7
tests/test_project_append_note_marker.py 2e09136d3024364cc675674211667cb97f42f2b0
tests/test_project_append_note_ui.cjs 5793dd8051666bd5243eaee4f5abe3ee1a3bacd5
tests/test_project_create_conversation_ui.cjs 586006c2f5ccd73a67aa621c169e35cf00c2a62b
tests/test_project_fixture_append_note.py 42a4415b01b3b9c1536415f26a036910522966a5
tests/test_project_fixture_create_conversation.py b4883f3562839688c6147f0439fd6550013a6cb0
tests/test_project_metadata_bounds.py 6c4eb96db1bc4b33562155f050215b2ee6a8eeea
tests/test_project_metadata_integrity.py cee1f6657a01b98ac1e56b2ad94626a7deca3aa8
tests/test_project_read_only_http.py 2a0a20f86661a01b70a2f552f027c511bbc794f6
tests/test_project_read_only_ui.cjs 0de11714f11c27f3456181e78e1593c514c720ba
tests/test_stop_admission.py 3dd9ecd833287e19d77209caa967266b9335b992
tools/restricted_demo/test_ui.js 767de6a531a1c97ae90be5d5f65977bbb2c525fd
```

Actual real browser, listener, native/physical, profile/root/live, provider/credentials/model/AI/paid, broad regression/I6 NOT_RUN/HOLD. Historical original POST parser test unchanged NOT_RUN; I5 raw legacy/platform and I6 interruption UNKNOWN preserved. No integration/launch/repin/activation/merge/main/CI/payment. Learning OFF · Restricted · Free-only · Decision2 OFF.
