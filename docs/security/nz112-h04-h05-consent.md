# NZ-112 — integrated H04/H05 consent candidate

**CANDIDATE_MOCK_PASS / UI_LIVE_NOT_QUALIFIED / H01_OS_IDENTITY_NOT_QUALIFIED.** Learning OFF, Restricted, Free-only. Candidate-only; PF02 HOLD, H06 untouched, no deployment.

## Provenance and exact delta

- Sole parent: H04 NZ108 [a2a89fee5635e51531acbc3cc19474e78931b4aa](https://github.com/IoanNatanael/nazera/commit/a2a89fee5635e51531acbc3cc19474e78931b4aa); H05 source [921b418b188aca88bac42a17e81842bd774d0584](https://github.com/IoanNatanael/nazera/commit/921b418b188aca88bac42a17e81842bd774d0584); both direct children of main 166dfeea9a2bbfbe0b26fbb65b8369c19e847859. Branch `candidate/nz112-h04-h05-consent`. Verified 27 original pinned file Git blob hashes before preparation.
- H05 `app.py`, `static/index.html`, `static/ui.js`: clean three-way merge of H05 delta relative to common main onto H04; no conflict or manual rewrite. App adds only the strict advisor confirmation checks at POST /api/missions, while preserving the independent Crossref approval route. UI retains exact Crossref approval form and explicit advisor OFF, reset on goal/mode/compose/provider/profile/refresh/submission. No change to subsequent task execution permission.
- `engine.py`, `tests/test_classic_advisor_consent.py`, `docs/security/nz106-h05-advisor-consent.md` copied byte-for-byte from NZ106. The latter preserves historical results, not this campaign.
- `security_control.py`: NZ110 R01 one predicate only: `ord(c)<32 or 127<=ord(c)<=159`; no truncation, no change to query or wire digest construction, grant/expiry/revocation/one-shot logic.
- `tests/test_crossref_disclosure.py`: retains all 12 old methods, adds only one R01 method covering U+0080/U+0085/U+009F rejection by constructor and operator approval, legitimate mixed Unicode exact query and independent recomputation of both SHA-256 values, no reserve or HTTP side effect from approval.
- All other NZ108 files unchanged, including execution_authority.py, research_tools.py, secure_http.py, http_routes.py and H04 historical report. H06 candidate NZ111 not imported. Exact nine allowed changed paths including this report.

## Single campaign

Private Linux cloud temporary directory, Python 3.13.5 -I -S -B, sanitized environment, temporary SQLite, actual source from the two pinned candidates, no live DB, credentials, DNS, HTTP, provider, server or native product subprocess. Preserved 12 H04 + 10 H05 methods, one C1 regression and one temporary integration scenario (24 total). The scenario uses actual integrated Handler, engine plan method with mocked Gemini/local planner, actual Crossref authority entry and anchored ledger. A Crossref-approved mission with advisor OFF reserves only Crossref and never calls Gemini; an independently consented Gemini planning mission makes one mocked routed call but still cannot reserve Crossref without its own approval. Mocked socket, DNS, connect and subprocess assertions all zero. Node already installed, syntax-only `--check static/ui.js` exit 0. No second campaign. No UI/browser live, real DNS/TLS/provider, OS identity or full system qualification; existing consent limits and underlying H01/H06/PF02 restrictions remain.

The temporary runner was not added to the product tree; exact source below for reproducibility. Use the staged pinned source files in the log. It must not be used on operational state.

```python
import sys, unittest, tempfile, time
from pathlib import Path
from contextlib import closing
from unittest.mock import patch, Mock
from email.message import Message
from io import BytesIO
import json, socket, subprocess
sys.path.insert(0,str(Path.cwd()))
sys.path.insert(0,str(Path.cwd()/"tests"))
import test_crossref_disclosure as h04
import test_classic_advisor_consent as h05

class Coexistence(h05.ConsentTests):
    def test_independent_approvals_same_candidate(self):
        sc=h04.sc
        now=time.time()
        with tempfile.TemporaryDirectory() as tmp:
            dbpath=Path(tmp)/"studio.sqlite"
            with closing(h04.security_state.connect(dbpath)) as db:
                db.execute("BEGIN IMMEDIATE")
                sc.SecurityControl.in_transaction(db,install=True,clock=lambda:now)
                db.commit()
            ledger=sc.SecurityControl(dbpath,anchored=True,clock=lambda:now)
            self.grant.side_effect=ledger.grant_exists
            def grant(m):
                ledger.register_grant(sc.MissionGrant(m["id"],frozenset({"research"}),
                    frozenset({"crossref"}),30,0,0,120,now+1000,frozenset({"LOCAL"})))
                ledger.acquire_activity(m["id"],"classic")
            def request(m):
                return sc.ExecutionRequest.create(m["id"],"research",{"query":h04.QUERY},
                    destination="crossref",data_class="LOCAL")
            local=self.create()
            grant(local)
            with self.assertRaises(sc.SecurityDenied):
                ledger.reserve(request(local))
            sys.modules["export_guard"].permitted=Mock(return_value=True)
            self.auth.approve_crossref=h04.auth.approve_crossref
            raw=json.dumps({"mission":local["id"],"query":h04.QUERY}).encode()
            h=self.app.Handler.__new__(self.app.Handler)
            h.path="/api/security/crossref-approve";h.command="POST"
            h.requestline="POST /api/security/crossref-approve HTTP/1.1"
            h.headers=Message()
            h.headers["Host"]=f"127.0.0.1:{self.app.PORT}"
            h.headers["X-Studio-Token"]=self.app.TOKEN
            h.headers["Content-Type"]="application/json"
            h.headers["Content-Length"]=str(len(raw))
            h.rfile=BytesIO(raw);h.respond=Mock()
            with patch.object(h04.auth,"control",return_value=ledger),patch.object(h04.auth,"is_stopped",return_value=False):
                h.do_POST()
            self.assertEqual(h.respond.call_args.args[0],201)
            self.assertTrue(ledger.reserve(request(local)).execution_id)
            self.e.make_plan(local)
            self.g.routed.assert_not_called()
            self.e.classic_model.assert_called_once()
            ledger.release_activity(local["id"])
            advisor=self.create(advisor=True,advisor_confirmed=True)
            grant(advisor)
            self.e.make_plan(advisor)
            self.g.routed.assert_called_once()
            with self.assertRaises(sc.SecurityDenied):
                ledger.reserve(request(advisor))
            self.assertEqual(ledger.authorize(request(advisor)).verdict,"DENY")

suite=unittest.TestSuite([unittest.defaultTestLoader.loadTestsFromModule(h04),
                          unittest.defaultTestLoader.loadTestsFromModule(h05),
                          Coexistence("test_independent_approvals_same_candidate")])
print("PYTHON",sys.version.split()[0],flush=True)
with patch.object(socket,"socket",side_effect=AssertionError("real socket forbidden")) as s, \
     patch.object(socket,"getaddrinfo",side_effect=AssertionError("real DNS forbidden")) as dns, \
     patch.object(socket,"create_connection",side_effect=AssertionError("real connect forbidden")) as conn, \
     patch.object(subprocess,"Popen",side_effect=AssertionError("real subprocess forbidden")) as proc:
    result=unittest.TextTestRunner(verbosity=2).run(suite)
    for mock in (s,dns,conn,proc):
        mock.assert_not_called()
    print("REAL SOCKET/DNS/CONNECT/SUBPROCESS CALLS",s.call_count,dns.call_count,conn.call_count,proc.call_count)
print("METHODS",result.testsRun,"FAILURES",len(result.failures),"ERRORS",len(result.errors),"SKIP",len(result.skipped))
sys.exit(0 if result.wasSuccessful() else 1)
```

Actual full output, pre/post hashes including staged dependencies, historical H05 doc and temporary runner:

```text
PRE SHA256
890ab77cf59af51d697ef9c7e855124a32ab3dcb6e22bbb3782c91ff9635e50f  ./app.py
d317bd99c1f7ee31affeaeb6ba208a8095159021ce5d092e1ff60f1943f48260  ./autonomous_engine.py
fcb7a2735075e444cc7ba5b5404bc042d36220c2bff646d3c93041f0912bd3e9  ./campaign_nz112.py
cdb3e9f6fa9606bf286f63ae7efd16914bd0eae37f2241809ac58421bb9b13d2  ./cle_budget.py
f9d0abfd84c64f820d83dd5cf78bb99c8fd745857eea04eeac2674ed41237cbc  ./docs/security/nz106-h05-advisor-consent.md
a46c69625bf92ea890d0f65a2dc55eb5c8a45dbaba5bf099d691f51172bdfe6d  ./engine.py
b10b0024d17702c112208cd20f2ae55c6e840476359228d2a3109c532f4e49c3  ./execution_authority.py
c985648abb719e7250ae603dd51b158c3604f95bb12c6eb4321759a67e1ff752  ./http_routes.py
bc541f1010502e1a04fd625f0cf18572b15e2ba5c5e442219f0742dafa87cc46  ./identity.py
c3dc211a1c11945a90fd6b66404a9d7a13c438a8a2a626cbb9bc4622e1729b5e  ./profile_guard.py
cf822c41f87abfb8518f86422d0f5aa27b7a5e286d8b8e1ea38060ee8628c572  ./research_tools.py
95eb51eed80f45a75366c8167a248ce6265b437e88e7f778930784c01d85e6e3  ./restricted_policy.py
117b354c053831c054c05c49ddb3b60c5a4e6c4e2a51d88745489977895e0138  ./secure_http.py
4b27b4fb4468b331d608c2f744c94ac7f8a0b9b84b14c938b7939382e7e65eb8  ./security_control.py
8cd2b33d97c6ebdc5819bafdfda9c39b47daacbadd5dd09e62c33b884aaa9d8c  ./security_state.py
aaada7733895fb0b66b9d616b1b02031b8ea4b29896d0bf05e547097a2f3cc11  ./static/index.html
d920356a2e74ef4c6603f80737845ec07eb305314a882cd64a55eb8eb9108ea8  ./static/ui.js
e38d2d286f2072bf2f259a377040135ae4128a148133d7edae6fc9b93dc7914b  ./stop_signal.py
b5493d64c0763b064b46a7bdcd4a85cb823f000b19fdbaead214b3b3d8f75741  ./storage_paths.py
d98d69e042c5186b86f81721d7db28aa2b59b890b8d2ca12692cba730391fea6  ./tests/test_classic_advisor_consent.py
57527dacc42a78c4c5cdc721657dfb608b3a5258c7f04e1cd56dd514ff66f910  ./tests/test_crossref_disclosure.py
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
test_nz112_r01_c1_controls_and_exact_legitimate_unicode (test_crossref_disclosure.DisclosureTests.test_nz112_r01_c1_controls_and_exact_legitimate_unicode) ... ok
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
test_independent_approvals_same_candidate (__main__.Coexistence.test_independent_approvals_same_candidate) ... ok

----------------------------------------------------------------------
Ran 24 tests in 0.703s

OK
REAL SOCKET/DNS/CONNECT/SUBPROCESS CALLS 0 0 0 0
METHODS 24 FAILURES 0 ERRORS 0 SKIP 0
PYTHON EXIT 0
JS SYNTAX EXIT 0
POST SHA256
890ab77cf59af51d697ef9c7e855124a32ab3dcb6e22bbb3782c91ff9635e50f  ./app.py
d317bd99c1f7ee31affeaeb6ba208a8095159021ce5d092e1ff60f1943f48260  ./autonomous_engine.py
fcb7a2735075e444cc7ba5b5404bc042d36220c2bff646d3c93041f0912bd3e9  ./campaign_nz112.py
cdb3e9f6fa9606bf286f63ae7efd16914bd0eae37f2241809ac58421bb9b13d2  ./cle_budget.py
f9d0abfd84c64f820d83dd5cf78bb99c8fd745857eea04eeac2674ed41237cbc  ./docs/security/nz106-h05-advisor-consent.md
a46c69625bf92ea890d0f65a2dc55eb5c8a45dbaba5bf099d691f51172bdfe6d  ./engine.py
b10b0024d17702c112208cd20f2ae55c6e840476359228d2a3109c532f4e49c3  ./execution_authority.py
c985648abb719e7250ae603dd51b158c3604f95bb12c6eb4321759a67e1ff752  ./http_routes.py
bc541f1010502e1a04fd625f0cf18572b15e2ba5c5e442219f0742dafa87cc46  ./identity.py
c3dc211a1c11945a90fd6b66404a9d7a13c438a8a2a626cbb9bc4622e1729b5e  ./profile_guard.py
cf822c41f87abfb8518f86422d0f5aa27b7a5e286d8b8e1ea38060ee8628c572  ./research_tools.py
95eb51eed80f45a75366c8167a248ce6265b437e88e7f778930784c01d85e6e3  ./restricted_policy.py
117b354c053831c054c05c49ddb3b60c5a4e6c4e2a51d88745489977895e0138  ./secure_http.py
4b27b4fb4468b331d608c2f744c94ac7f8a0b9b84b14c938b7939382e7e65eb8  ./security_control.py
8cd2b33d97c6ebdc5819bafdfda9c39b47daacbadd5dd09e62c33b884aaa9d8c  ./security_state.py
aaada7733895fb0b66b9d616b1b02031b8ea4b29896d0bf05e547097a2f3cc11  ./static/index.html
d920356a2e74ef4c6603f80737845ec07eb305314a882cd64a55eb8eb9108ea8  ./static/ui.js
e38d2d286f2072bf2f259a377040135ae4128a148133d7edae6fc9b93dc7914b  ./stop_signal.py
b5493d64c0763b064b46a7bdcd4a85cb823f000b19fdbaead214b3b3d8f75741  ./storage_paths.py
d98d69e042c5186b86f81721d7db28aa2b59b890b8d2ca12692cba730391fea6  ./tests/test_classic_advisor_consent.py
57527dacc42a78c4c5cdc721657dfb608b3a5258c7f04e1cd56dd514ff66f910  ./tests/test_crossref_disclosure.py
CAMPAIGN EXIT 0
```

**24/24 PASS, Python exit 0, JS syntax exit 0, campaign exit 0.** No approval in operator's name. Independent review before integration.
