# NZ-106 — H05 explicit classic planning advisor consent

**Candidate only, not deployed.** Exact main base `166dfeea9a2bbfbe0b26fbb65b8369c19e847859`; separate candidate `candidate/nz106-h05-advisor-consent`. Learning OFF, Restricted, Free-only. H01 OS identity and H04 unchanged/unqualified as applicable; PF02 unchanged.

## Root cause and delta

The original UI defaulted advisor checked when creating a classic mission, and the engine dispatched the mission goal through Gemini's planning router before plan approval based only on provider selection and the advisor flag. This is separate from permission to execute the approved tasks later.

- UI defaults to unchecked and explains the exact pre-approval disclosure of the current goal to Gemini using the models permitted at creation. Re-compose, duplicate, goal edit/example, mode/provider/profile changes and provider refresh reset the checkbox; it is consumed/reset on submission. Selected Gemini remains available for later work independently of advisor selection.
- Existing authenticated POST /api/missions (unchanged host/token/framing checks) requires strict boolean `advisor` and `advisor_confirmed`; advisor true without exact true confirmation is rejected. `engine.create` independently checks both even for direct callers, refuses advisor outside live+Gemini, and defaults local even when configured. The client cannot supply the internal binding; extra receipt data is not used. Once a new mission ID is allocated, an internal receipt is created only on explicit consent. Its exact mission ID, goal SHA-256 (UTF-8), scope planning, destination gemini and copied permitted model list are stored with the mission. This is an application-level consent receipt for the existing authenticated client, not a credential, OS identity proof, or replacement for the existing grant.
- `make_plan` allows only the initial fixed planning prompt (goal and authorized provider names plus fixed instructions) to Gemini. It requires valid receipt on both the in-memory mission and persisted current planning state, re-reads `authority.classic_state` immediately before route, checks the exact goal/providers used to construct the prompt and the current grant via `grant_exists` (rejects revoked or stopped grant). Models passed explicitly as the bound list, not an unrestricted route. Missing, legacy, changed, cross-mission or wrong-scope/destination/model receipt is removed from the local planning record and falls back local without calling Gemini. Existing route/cap/profile and normal authority.classic_call leaf checks remain; no changes to later Gemini task permission, policy or quotas.
- One dispatch attempt per normal planning invocation (not a durable external exactly-once protocol). Cloud transport errors other than SecurityDenied use fixed local fallback; SecurityDenied including uncertain execution propagates without fallback/retry. Format errors, retries and memory/summary prompts stay local; no validation error/partial fragment fed back to Gemini. Errors from the advisor are not echoed into the advisor prompt or logged verbatim. Existing actual authority prevents a revoked grant from being dispatched; no claim of an atomic consent transaction against arbitrary concurrent DB tampering or malicious authenticated client. The UI is not a trusted OS identity (H01), and there is no new credential/token.

## Focused validation

One isolated cloud Linux campaign using Python 3.13.5 `-I -S -B`, private temp directory and cleared environment. Actual app.Handler.do_POST with synthetic in-memory request, actual host/token/route/framing logic and actual engine.create/make_plan/validate_plan; no server or socket. All state, worker threads, provider clients, vault/credential scanner, local model and authority ports replaced by mocks before importing app/engine; only unchanged identity.py and http_routes.py imported from product dependencies. No real credentials, provider, CI, PC, WSL or M130. Ten focused methods passed; API invalid type/auth cases, default OFF, legitimate one mocked routed call, mission/goal/destination/model/scope/legacy mismatch and persisted change, revocation, local fallback, and source-level UI assertions. JS parser could not start under the sanitized PATH (`node` unavailable), so JS syntax execution **NOT_RUN**, shell campaign exit 127; Python suite exit 0. No second campaign. Browser functionality and end-to-end live route not qualified. No hidden deployment or merge.

Full actual log including pre/post hashes (unchanged files as read, identical hashes before/after):

```text
PRE SHA256
928adf63c111230615f2039f41bcdab3b4e89f278d46e5591971c2b01e6a0c80  app.py
a46c69625bf92ea890d0f65a2dc55eb5c8a45dbaba5bf099d691f51172bdfe6d  engine.py
47300e505ed90ca70695185fe95a265019e8758e508467e97c8008de7b67f96d  http_routes.py
bc541f1010502e1a04fd625f0cf18572b15e2ba5c5e442219f0742dafa87cc46  identity.py
8b95a06a8901fc223ee17c4de77daa90313151a7df125a29faef8cb9f0da5f2b  static/index.html
f0cc03317863a0a54685114494f922d2d6a0d198521d630f09b853350c2857c4  static/ui.js
d98d69e042c5186b86f81721d7db28aa2b59b890b8d2ca12692cba730391fea6  tests/test_classic_advisor_consent.py
PYTHON 3.13.5
test_api_auth_and_separate_confirmation (test_classic_advisor_consent.ConsentTests.test_api_auth_and_separate_confirmation) ... ok
test_cloud_failure_and_format_retry_stay_local (test_classic_advisor_consent.ConsentTests.test_cloud_failure_and_format_retry_stay_local) ... ok
test_default_off_with_gemini_configured (test_classic_advisor_consent.ConsentTests.test_default_off_with_gemini_configured) ... ok
test_engine_requires_strict_confirmation (test_classic_advisor_consent.ConsentTests.test_engine_requires_strict_confirmation) ... ok
test_legacy_and_binding_mismatch_are_local (test_classic_advisor_consent.ConsentTests.test_legacy_and_binding_mismatch_are_local) ... ok
test_legitimate_receipt_and_one_mock_call (test_classic_advisor_consent.ConsentTests.test_legitimate_receipt_and_one_mock_call) ... ok
test_persisted_receipt_removed_or_changed_immediately_before_route (test_classic_advisor_consent.ConsentTests.test_persisted_receipt_removed_or_changed_immediately_before_route) ... ok
test_revoked_authority_fails_before_route (test_classic_advisor_consent.ConsentTests.test_revoked_authority_fails_before_route) ... ok
test_security_denial_from_router_not_retried_or_local_fallback (test_classic_advisor_consent.ConsentTests.test_security_denial_from_router_not_retried_or_local_fallback) ... ok
test_ui_default_and_explicit_request_wiring (test_classic_advisor_consent.ConsentTests.test_ui_default_and_explicit_request_wiring) ... ok

METHODS 10 FAILURES 0 ERRORS 0 SKIP 0
----------------------------------------------------------------------
Ran 10 tests in 0.274s

OK
PYTHON EXIT 0
env: ‘node’: No such file or directory
JS SYNTAX EXIT 127
POST SHA256
928adf63c111230615f2039f41bcdab3b4e89f278d46e5591971c2b01e6a0c80  app.py
a46c69625bf92ea890d0f65a2dc55eb5c8a45dbaba5bf099d691f51172bdfe6d  engine.py
47300e505ed90ca70695185fe95a265019e8758e508467e97c8008de7b67f96d  http_routes.py
bc541f1010502e1a04fd625f0cf18572b15e2ba5c5e442219f0742dafa87cc46  identity.py
8b95a06a8901fc223ee17c4de77daa90313151a7df125a29faef8cb9f0da5f2b  static/index.html
f0cc03317863a0a54685114494f922d2d6a0d198521d630f09b853350c2857c4  static/ui.js
d98d69e042c5186b86f81721d7db28aa2b59b890b8d2ca12692cba730391fea6  tests/test_classic_advisor_consent.py
```

**Status: CANDIDATE_PYTHON_MOCK_PASS; JS parser NOT_RUN; native/UI runtime qualification not claimed.** Independent review required before integration.
