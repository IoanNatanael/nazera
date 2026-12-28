# NZ459 — named conversation create, explicit fixture UI

**GO_SCOPED_FOR_INDEPENDENT_REVIEW / LIVE_HOLD / I6_UNKNOWN_NO_REPLAY.**

Registry `nazera-missions` commit `53d5c875e69d294a3870371fa459f790ca63998d`, `missions/NZ-459.json` blob `45c5b0093f0bddaf0eb006b8e083f602ed033ff7`. Private independent NZ458 acceptance `193190b01d1b24fa7344d6a4940441c1fa546839`, blob `1f03f1bb6fac59fa6c44fae0d2b68308b5481f69`. Exact parent `04319fc5067399d2bfbc405d8bdaf6e8964c7803`, tree `653745ddf9c99c6cd801df867ecb1ad08019e93e` (366 blobs). Direct manual relay only. Branch/commit search empty, no ongoing NZ459 staging before work. NZ366 and NZ367 exact design/contract reviewed (pins below). NZ458 independent 8/8 Azure evidence is accepted **as prior fixture evidence**, not rerun or attributed to NZ459. No I6 campaign/repair/replay. No NEXUS ATT/ACK/receipt.

## Scope and implementation

Delta exact 4M/3A (app.py, static/index.html/style.css/ui.js, two new focused test files and report). All other parent paths unchanged; no adapter/route/authority/ledger/grant/schema/launcher change, no old test edit.

- **Presentation only:** app.py root passes the server object to optional render_index(server). The marker `data-project-create-fixture="1"` is emitted only when both explicit private bindings are present and existing NZ458 adapter _store validates exact create/read identity, protected fixture store, independently registered mode2 pin/lease and actual shared STOP latch. Ordinary/read-only root does not import the adapter; offline branch precedes marker. No content/DB read or provisioning for the marker; invalid, foreign, poisoned, STOP refuse. Marker is public non-sensitive presentation, not authority or an anchor/physical qualification. No browser/query/config/path or GET-success authority; backend POST is unmodified and definitive.
- **Interaction:** single hidden, inert-by-default labeled input/button in existing conversation rail, with Graphite/Mint styles, accessible role=status, explicit manual list reconciliation button. Visible only with original/current marker, paired session, verified selected project and project mode, observed positive STOP status, no pending/uncertain STOP, under cap16; no legacy/draft/append/registration/AI. Read-only history remains explicit. Generic api() restrictions retained and explicitly deny canonical project POST also in legacy mode.
- Dedicated one-request helper accepts validated NFC/trimmed name (canonical 1–80 chars <=320 UTF8, JSON body <=1024). Captures project/session/generation, exact canonical POST path, no-store, redirect:error, exact {name}, AbortController and bounded 10s deadline. One flight globally across project switch. Strict bounded literal-safe JSON response: exact 201 summary with exact scoped ID/name/revision0, no duplicate keys, no unknown fields, no existing ID, no cap overflow. Only render validated summary with existing literal-safe rail in same selection.
- Known exact INVALID/NOT_FOUND/CONFLICT/LIMIT mapped to fixed actionable status, no automatic retry. 403 HOLD_DENIED disables fixture action, current exact 403 Token invalid locks current session only. Unexpected/malformed, 503 ambiguous, lost response/export, stale switch, lock/pagehide/STOP mark uncertainty before any possible replay. Late completion may not publish summary or lock later selection/session; new project's generic warning contains no prior name. Switch aborts flight but retains busy until settled. Document's uncertainty holds any further create; explicit manual scoped GET only on original project/session displays current validated list, but **does not claim absence of prior effect or unlock create**. Read failure retains HOLD. Lock/offline invalidates pending writes and clears project/session-scoped uncertainty, leaves neutral warning; no persistence or automatic replay. Manual reconciliation is read-only, not a second mutation. Global STOP remains reachable and D DOM-removal lock/pagehide/timers null-safe. Actual server authority remains independent of UI; no claim client timeout/abort terminated prior write.

## Focused evidence (actual)

Linux Node v24.24.0, actual HTML-derived DOM parser from I5 test harness (new file only), detached IDs genuinely absent, no lazy mock or innerHTML, exact static source, VM codeGeneration disabled, no process/require/WebSocket in VM, fetch queue synthetic only. Node permission mode exact reads of test, static/ui.js and static/index.html, env -i, 30s wall. Final seven distinct Node VM bodies **7 PASS / 0 FAIL / 0 ERROR / 0 SKIP**, exit0. Two prior developmental runs 7/7 separately, not additional distinct tests.

| Actual final oracle | Observed |
|---|---|
| NZ459-01 | PASS; default/later-forged marker, offline, full cap and unknown STOP hide/refuse; zero project POST |
| NZ459-02 | PASS; normalized literal name one exact POST even double-submit; validated summary; generic project-mode and legacy POST deny |
| NZ459-03 | PASS; known conflict, HOLD_DENIED does not lock, duplicate-key malformed 201 and ambiguous 503 HOLD, no second POST |
| NZ459-04 | PASS; lost response, failed manual GET retains uncertainty, positive exact manual GET displays list, create still held |
| NZ459-05 | PASS; pending A→B abort, late 403 does not lock or expose A name, only original project's manual GET, one POST |
| NZ459-06 | PASS; exact current invalid token locks, pagehide/persisted pageshow abort and late 201 do not restore/name leak/replay |
| NZ459-07 | PASS; global STOP accessible during pending create, one STOP, one create, abort; actual D DOM removal, lock and timers do not restore |

Linux CPython 3.12.16/SQLite3.55.0: two new socketless actual root marker methods, exact original wire/auth/fixture setup, actual protected bounded metadata/independent latch, synthetic unrelated services/export spy. Final **2 PASS / 0 FAIL / 0 ERROR / 0 SKIP**, exit0. Marker positive and ordinary/read-only/offline absent checks, invalid/foreign/stopped/poisoned absent; host.connect/read_transaction spies no access in marker path, snapshots unchanged; offline/default adapter never invoked. Initial marker attempt 0 PASS / 2 ERROR (new test helper name root shadowed by original fixture Path; no marker assertions entered). Renamed only new test helper to root_page; final both PASS. No edits to old fixtures or production as a result of that harness error.

Python guard env -i, -I -S -B, owned temp HOME/TMPDIR/RSA_DATA, 70s wall, CPU50/55s, AS512MiB, FSIZE16MiB; source read-only, SQLite only disposable studio.sqlite, direct network/socket, child, non-fixture writes, external reads and ctypes native load refused. Six denial controls refused; zero unexpected denials. Cooperative audit harness only, never OS-level physical proof. Final full targeted stage pre/post 30/30 SHA256 identical; exact Git pins prior to tests.

- Final Node transcript SHA256 `ba3dad6fff11100ba985aafb70356cfabc9d15063d6d11270bdf2f1f29d6e284`
- Final marker transcript SHA256 `045dc2ce6b07e5f912b767176adfc4a2b8516bf7d2faf53245da6d5a93e1294d`
- Initial marker error transcript SHA256 `e5d16c00049e4bfdb0357e1a4e161ae66d84384c78e2b1cde71902c682f2e106`
- Guard SHA256 `17e26fd9a2b93a4a237a43db82c720be08e7b0da56045bc4347b5fe95efeb4c9`
- Stage manifest SHA256 `343b97cc10252f568ba29820f46d141f632ecfbff142d13ec1e401228d8a3bc6`

Exact staged Git blob pins:
```
app.py 04a940cedf6bd491aef40ee3be2bb853eeb7377a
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
static/index.html a633dd0256efef99e784df579e63dc575491f8aa
static/style.css 8c56c391e714ada0a0fe27a301572b06b1f1394e
static/ui.js cef34754ed0c39ba2b2ad07f022363fa6d391d5f
stop_signal.py 00a61daab3bd85dfe53572ec146e9d4b692fec0d
storage_paths.py 817fd49ce18c8daa510b9b1d9505b9fb949af189
tests/test_integrated_i5_ui.cjs b1d85b2131384264be6f52cae41bb971110825d7
tests/test_project_create_conversation_marker.py 6a4564d55c870b19a66cc2b76b9893710fb67fe3
tests/test_project_create_conversation_ui.cjs 586006c2f5ccd73a67aa621c169e35cf00c2a62b
tests/test_project_fixture_create_conversation.py b4883f3562839688c6147f0439fd6550013a6cb0
tests/test_project_metadata_bounds.py 6c4eb96db1bc4b33562155f050215b2ee6a8eeea
tests/test_project_metadata_integrity.py cee1f6657a01b98ac1e56b2ad94626a7deca3aa8
tests/test_project_read_only_http.py 2a0a20f86661a01b70a2f552f027c511bbc794f6
tests/test_project_read_only_ui.cjs 0de11714f11c27f3456181e78e1593c514c720ba
tests/test_stop_admission.py 3dd9ecd833287e19d77209caa967266b9335b992
```

Actual product browser rendering/live pairing, native/lifecycle/egress/real roots/authority, prior raw legacy/platform tests, whole original regression and I6 NOT_RUN/HOLD. Historical original POST parser test intentionally changed by NZ458 scope remains NOT_RUN and unchanged. No I6 replay, no actual listener, browser, scanner, provider, credentials, model, payment, integration, launcher re-pin, main/merge/CI or activation. Learning OFF · Restricted · Free-only · Decision2 OFF.
