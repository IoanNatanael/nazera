# NZ433 — Coordinator independent static acceptance, read-only fixture

Candidate 03a4438809183966fd90cdb9fc0c71a54231423d, base b88d4a37a9c3ea47108970e6f4b83432ded18aaa. Ahead=1, behind=0, merge-base exact, four authorized paths. NZ435 did not actually inspect source; this supplemental review independently retrieves actual exact public blobs, reads adapter and all 20 test bodies and compares app/routes line-by-line. No runtime reproduction.

| File | Candidate verified blob |
|--|--|
| app.py | 6b948e488ea88b1426c5d99489345f98f473f519 |
| http_routes.py | 7df0af57e218778737ee7ca5a2be6e2035273a3d |
| project_read_only_http.py | 5c0f95a40e11a9dbea9395722f7e5a68f111199f |
| tests/test_project_read_only_http.py | 2a0a20f86661a01b70a2f552f027c511bbc794f6 |

Actual app baseline blob 5f46730866db710eeaee76b0fc55bf2f667dc3a3, route baseline 2182ee453204e21cb91e685e00809641f6446a6f. App only inserts 11 lines (514–524) after existing validated_route, guard, and exact single header paired token. Route delta only four GET paths, private classification preserved, no POST or new general method; parser rejects aliases, queries, percent encodings, malformed target, duplicate Host/Origin/Sec-Fetch-Site and body framing in project handler. Existing response export_guard.permitted on exact bytes, token extra, no-store/CSP/nosniff/referrer, pairing and STOP unchanged (only insertion). Admission token snapshot retains existing semantics on rotation; no new authority.

Project binding explicit exact _FixtureReadBinding holding NativeFixtureStore or ProtectedFixtureStore with actual _Lease/_ProtectedLease, identical mode2 FixturePin, bounded policy, not poisoned, registered policy owner and lease check. Ordinary server never sets attribute. No caller path/config, no opening alternate profile, no default fallback. Reads delegate to protected Store actual mode=ro/query_only + catalog/anchor/recheck; source blobs project_scope.py 0fe86aebfed13249337caf56d4385e40f1ca17f4 and project_native_transaction_owner.py 4e327f32b1645d100859ac8d341577aaeb4f9d8d verified. list_projects returns project ID/name/status, no path. Protected ownership lookup using composite project+conversation before scoped root and message projection, no global lookup, no drafts projected or read via _view. Anchor validation internally hashes bounded metadata as required. Exact NOT_FOUND body for wrong/unknown association, fixed root HOLD and sanitized generic failure, exact encoded UTF8 max256KiB before response, no truncation. No mutations or extra resources. Read-only after STOP remains available deliberately without resetting latch or authorizing action.

All 20 bodies inspected, real temporary bounded POSIX Store + socketless Handler harness with synthetic unrelated services/export boundary. Oracles include exact projection and duplicate names, unknown/cross-project fixed errors before messages, root denial, default OFF, owner poison/loss/anchor drift/readback, token and origin/header/frame/method/route refusal, whole encoded body exact 262144/overflow, explicit export invocation and refusal, unchanged DB bytes/anchor/logical rows, STOP and legacy behavior. Reported final campaigns 20 project +22 STOP +18 pairing separate; no independent runtime or physical Windows proof.

GO_STATIC_FIXTURE_SCOPED for NZ433. No new concrete P0/P1/P2 identified in reviewed synthetic scope. Authorize next **read-only UI candidate** using only these four existing GET routes, default-off backend still intact, stale generations and clear-on-switch/lock; no new API mutation, live navigation/real profile, memory embedding, provider access, CI or activation. Real export credential boundary, OS isolation, native STOP and physical root authenticity not qualified.
Learning OFF · Restricted · Free-only.
