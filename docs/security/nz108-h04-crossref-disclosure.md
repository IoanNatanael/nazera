# NZ-108 — H04 exact Crossref disclosure

**CANDIDATE_MOCK_PASS / UI_NOT_QUALIFIED.** Exact main base `166dfeea9a2bbfbe0b26fbb65b8369c19e847859`; separate branch `candidate/nz108-h04-crossref-disclosure`. Learning OFF, Restricted, Free-only. PF02 HOLD; H01 and H05/NZ106 untouched. No deploy.

## Root cause and gate

Previously a general research grant and public_network selection allowed the query to leave via Crossref. The adapter truncated query text after the tool sink, and transport verified that derived URL but had no operator disclosure receipt. Public or LOCAL classification is not consent.

1. Single pure constructor `security_control.crossref_wire(query)`: fixed HTTPS api.crossref.org/works GET, fixed rows=8/select; exact UTF-8 Unicode text, canonical URL-encoding, **reject rather than truncate** any query over 500 characters, blank, control characters or invalid encoding. Query SHA-256 is over exact UTF-8 text, wire SHA-256 over exact ASCII HTTP/1.1 request line including CRLF (method + encoded request-target, not a hash of TLS ciphertext or arbitrary header ordering). The remaining host/header values are a fixed envelope, validated before the send, no extra header/body or second write. Research adapter, approval and HTTP admission use this same constructor.
2. New authenticated POST `/api/security/crossref-approve` requires exactly mission and query. Existing host/origin/token/JSON checks run first. UI separately shows exact ID, fixed Crossref destination and exact typed query in an explicit confirmation; no generic or retroactive checkbox or agent-emitted receipt. The trusted authority rejects an active candidate execution context, stopped state and known credential/registry uncertainty; ledger requires an existing live grant with research and Crossref. Server generates receipt ID, mission/action/destination, both digests, deadline min(now+300s, grant deadline), unbound execution and unconsumed status. Bounded max 64 per grant; same mission/query cannot be reapproved automatically or manually (new mission needed). Only digests persist, not query plaintext in the approval column; API returns the approved text/URL and metadata. No route change or provider action from approval itself.
3. Storage: additive `grants.crossref_approvals` column, not an unanchored parallel database/table. Existing security_state anchor digests the grants schema and rows; existing ledgers without the column deny Crossref while other routes remain operational. The explicit approval transaction may add the column to an old schema, with the existing precommit anchor. New grants use explicit column INSERT, preserving old schema compatibility. No real migration performed. Pending receipt is assigned to exactly one execution_id in the same reservation transaction and remains assigned even if that execution expires/fails, with no reset. _check denies missing or mismatched approval before reserve/quota/dispatch; dispatch rechecks bound receipt. `tool_sink` binds the exact query to the active execution; `bind_effect` rechecks receipt. `_admit` validates exact URL, no body and fixed adapter header before DNS/open; first-send check validates exact request line and fixed Host, Accept-Encoding, User-Agent, Connection values (case-insensitive header names, no duplicate/extra headers) both before connect and under LAUNCH_GATE immediately before transport claim. `begin_transport` atomically flips receipt consumed and execution transport_started, rechecks expiry/revocation/owner/effect; no second wire send. A denied/uncertain transmission is not reauthorized by retry. Existing grant/CLE/quota/lease/recheck, HTTPS/no redirects/proxy and bounded send controls remain.
4. Existing classic_call and autonomous admit_action already use the common ledger (their source unchanged). No relaxation for LOCAL or PUBLIC. The UI form is intentionally manual and works on an existing grant only; classic approval can be performed after mission creation; autonomous grant is created by existing start, so an operator may need to pause/approve while an existing grant is live. No new auto-pause/resume, no guarantee first autonomous decision will wait; unmatched query fails closed and never automatically extends approval. Long queries now require a separately defined <=500-character query, not silent truncation. No H01 OS proof, credential token, or protection against fully compromised host/rollback of all anchored state.

## Validation

One isolated Linux cloud Python 3.13.5 `-I -S -B` campaign, private temporary anchored SQLite (including legacy schema fixture), cleared environment. Actual ledger, authority, Crossref adapter, secure_http admission and HTTPConnection request serialization to a fake socket, actual classic_call and autonomous admit_action with mocked other dependencies/stores. HTTP Handler invoked in memory, no listening server, no credential/provider import or access. socket.create_connection/getaddrinfo explicitly mocked to deny and asserted zero invocations. No real Crossref, DNS, HTTP, provider, CI, Windows, PC, WSL, M130, NEXUS, main/merge/release or actual DB migration. **12/12 PASS, 0 failures/errors/skips, exit 0** (H04-01..11 + anchored legacy migration). Positive fake GET exactly one send plus positive classic and autonomous paths. Negative no approval, PUBLIC/LOCAL, mission/query/wire mismatch, expiry/revocation between steps, atomic concurrent reservation, replay, authenticated endpoint tests. Unchanged NASA POWER basic ledger reservation checked; no full unrelated suite run. UI source wiring checked, no JS parser/browser execution (UI_NOT_QUALIFIED), no actual DNS/TLS/Win/host physical qualification.

Full log and SHA-256 pre/post including all staged source/dependency files:

```text
PRE SHA256
81b6e736c6f000bebfadf3d12bd93386a2370236f761a52530c4f86f25d0c65d  app.py
d317bd99c1f7ee31affeaeb6ba208a8095159021ce5d092e1ff60f1943f48260  autonomous_engine.py
cdb3e9f6fa9606bf286f63ae7efd16914bd0eae37f2241809ac58421bb9b13d2  cle_budget.py
b10b0024d17702c112208cd20f2ae55c6e840476359228d2a3109c532f4e49c3  execution_authority.py
c985648abb719e7250ae603dd51b158c3604f95bb12c6eb4321759a67e1ff752  http_routes.py
bc541f1010502e1a04fd625f0cf18572b15e2ba5c5e442219f0742dafa87cc46  identity.py
c3dc211a1c11945a90fd6b66404a9d7a13c438a8a2a626cbb9bc4622e1729b5e  profile_guard.py
cf822c41f87abfb8518f86422d0f5aa27b7a5e286d8b8e1ea38060ee8628c572  research_tools.py
95eb51eed80f45a75366c8167a248ce6265b437e88e7f778930784c01d85e6e3  restricted_policy.py
117b354c053831c054c05c49ddb3b60c5a4e6c4e2a51d88745489977895e0138  secure_http.py
eb3fc58832584c71466ed8f4a14b766a746f3105b73d2730cc7004965169796c  security_control.py
8cd2b33d97c6ebdc5819bafdfda9c39b47daacbadd5dd09e62c33b884aaa9d8c  security_state.py
e38d2d286f2072bf2f259a377040135ae4128a148133d7edae6fc9b93dc7914b  stop_signal.py
b5493d64c0763b064b46a7bdcd4a85cb823f000b19fdbaead214b3b3d8f75741  storage_paths.py
5751a35534df22965b3025650257af32f0b5506e99b9d04f282851b6b03c84be  static/index.html
de7a6ee185158644b006295ac1ea22f1e05980642b3780891b819588be8275aa  static/ui.js
8a0e741b1ca5e068a6043ba998693c880be8dbb1debbda0fbb193bfd4361e267  tests/test_crossref_disclosure.py
PYTHON 3.13.5
test_h04_01_route_and_public_network_alone_zero_reservations (test_crossref_disclosure.DisclosureTests.test_h04_01_route_and_public_network_alone_zero_reservations) ... ok
test_h04_02_public_agent_cannot_authorize (test_crossref_disclosure.DisclosureTests.test_h04_02_public_agent_cannot_authorize) ... ok
test_h04_03_local_general_and_agent_receipt_denied (test_crossref_disclosure.DisclosureTests.test_h04_03_local_general_and_agent_receipt_denied) ... ok
test_h04_04_cross_mission_and_query_mismatch (test_crossref_disclosure.DisclosureTests.test_h04_04_cross_mission_and_query_mismatch) ... ok
test_h04_05_sink_url_and_actual_wire_mismatch (test_crossref_disclosure.DisclosureTests.test_h04_05_sink_url_and_actual_wire_mismatch) ... ok
test_h04_06_expiry_after_sink_before_transport (test_crossref_disclosure.DisclosureTests.test_h04_06_expiry_after_sink_before_transport) ... ok
test_h04_07_revocation_after_admission_before_send (test_crossref_disclosure.DisclosureTests.test_h04_07_revocation_after_admission_before_send) ... ok
test_h04_08_single_reservation_race_and_no_reapproval (test_crossref_disclosure.DisclosureTests.test_h04_08_single_reservation_race_and_no_reapproval) ... ok
test_h04_09_exact_one_http_get_and_transport_replay (test_crossref_disclosure.DisclosureTests.test_h04_09_exact_one_http_get_and_transport_replay) ... ok
test_h04_10_classic_and_autonomous_admit_and_other_route (test_crossref_disclosure.DisclosureTests.test_h04_10_classic_and_autonomous_admit_and_other_route) ... ok
test_h04_11_authenticated_endpoint_exact_text_and_ui (test_crossref_disclosure.DisclosureTests.test_h04_11_authenticated_endpoint_exact_text_and_ui) ... ok
test_legacy_grant_schema_upgrade_is_anchored_and_fail_closed (test_crossref_disclosure.DisclosureTests.test_legacy_grant_schema_upgrade_is_anchored_and_fail_closed) ... ok
METHODS 12 FAILURES 0 ERRORS 0 SKIP 0

----------------------------------------------------------------------
Ran 12 tests in 0.363s

OK
EXIT 0
POST SHA256
81b6e736c6f000bebfadf3d12bd93386a2370236f761a52530c4f86f25d0c65d  app.py
d317bd99c1f7ee31affeaeb6ba208a8095159021ce5d092e1ff60f1943f48260  autonomous_engine.py
cdb3e9f6fa9606bf286f63ae7efd16914bd0eae37f2241809ac58421bb9b13d2  cle_budget.py
b10b0024d17702c112208cd20f2ae55c6e840476359228d2a3109c532f4e49c3  execution_authority.py
c985648abb719e7250ae603dd51b158c3604f95bb12c6eb4321759a67e1ff752  http_routes.py
bc541f1010502e1a04fd625f0cf18572b15e2ba5c5e442219f0742dafa87cc46  identity.py
c3dc211a1c11945a90fd6b66404a9d7a13c438a8a2a626cbb9bc4622e1729b5e  profile_guard.py
cf822c41f87abfb8518f86422d0f5aa27b7a5e286d8b8e1ea38060ee8628c572  research_tools.py
95eb51eed80f45a75366c8167a248ce6265b437e88e7f778930784c01d85e6e3  restricted_policy.py
117b354c053831c054c05c49ddb3b60c5a4e6c4e2a51d88745489977895e0138  secure_http.py
eb3fc58832584c71466ed8f4a14b766a746f3105b73d2730cc7004965169796c  security_control.py
8cd2b33d97c6ebdc5819bafdfda9c39b47daacbadd5dd09e62c33b884aaa9d8c  security_state.py
e38d2d286f2072bf2f259a377040135ae4128a148133d7edae6fc9b93dc7914b  stop_signal.py
b5493d64c0763b064b46a7bdcd4a85cb823f000b19fdbaead214b3b3d8f75741  storage_paths.py
5751a35534df22965b3025650257af32f0b5506e99b9d04f282851b6b03c84be  static/index.html
de7a6ee185158644b006295ac1ea22f1e05980642b3780891b819588be8275aa  static/ui.js
8a0e741b1ca5e068a6043ba998693c880be8dbb1debbda0fbb193bfd4361e267  tests/test_crossref_disclosure.py
```

Independent review of anchored evolution and real UI/transport required before integration. Operator remains final authority. No admission change outside H04.
