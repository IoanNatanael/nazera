# NZ482 — Protected fixture project registration HTTP
Candidate only. Parent `edece137b8e04cca15a9098e51346b2acc95f88a`; NZ481 contract blob `951bc87d2e3c3ea2b625e61eea2c2d9ce7a4ad44`.
Learning OFF · Restricted · Free-only · Decision2 OFF. **HOLD_LIVE_ROOTS / HOLD_NATIVE / HOLD_UI**.

## Implemented boundary
- Exact private bodyless GET /api/projects/registration-slot (one fixed public label and opaque slot, or empty); exact private POST /api/projects, strict UTF-8 unique-key JSON name+slot, 1..1024 bytes. Existing Host/Origin/token/OFFLINE_DEMO first, strict framing including duplicate/TE/CE/Expect; no arbitrary root, proof, path, grant, project ID or fallback.
- Separate _project_register_fixture, explicit host-only binding. RegistrationOwner external abstract port, no ordinary setup. Immutable Selection pins exact server/paired token/generation/read/store lease/pin identity, fixed verifier/inventory/exclusions and selected RootEntry. Independent owner.approved and fresh owner.observe, exact original binding object, actual BoundedFixture pin mode2 + _checked_store/registered owner/STOP. Restricted policy required. FixedFixtureVerifier accepts exact opaque host object only; independently reobserves finite preapproved synthetic proof inventory; unknown/changed deny, no path IO or synthesized proof from browser. No real native chooser.
- Owner holds the sole nonblocking atomic claim; duplicate bind, reconstructed binding, second claim denied. Claim consumes slot terminally regardless of outcome, no release, reissue or retry. GET reads neither project DB nor root verifier; label is advisory not bearer grant. Trusted cooperating host owns lifetime; no defense against hostile same-process code, durable claim service, reissued approval by an independently authorized host, or physical rollback proof.
- New attr excluded from all existing C render/GET/current lists even orphan; registration also refuses any C attr; D deny first. No HTML marker, UI, generic api permission, root enumeration, file access or mission changes.
- Exact existing Store.create_project once uses protected atomic writer and root/exclusion/cap checks; independent protected before/after ledger/metadata SnapshotPair + raw anchor parity required for certain CONFLICT/LIMIT after claim, otherwise UNCERTAIN. Postcommit protected read once calls _scope, compares persisted root triple/name/id and zero conversations, ledger SHA unchanged and metadata changed. No draft/text in response.
- HTTP200 receipt only, reuses Handler.respond existing export and final draft_fence; positive result rechecks captured server/token/read/binding/owner/generation/claim/STOP both before and after export. If admissible write may have happened but receipt unavailable, fixed UNCERTAIN or incomplete wire; never second response, repair anchor, retry, infer from name. Existing host commit fences retained; no claim that STOP or rotation can undo a previously admitted write.
- Preclaim denial does not consume, spent slot replay returns conflict without a writer. Exact current slot GET after consumption empty. UI manual reconciliation not implemented; protected owner must independently reconcile persisted root identity before any new authorization. No automatic rebind.

## Actual bounded socketless verification
Dot cloud Linux nonroot, CPython 3.12.16 / SQLite 3.55.0; env-i, umask0077, -I -S -B, 55s process bound. Real NZ411 BoundedFixture, HostConnection/anchor/Store and actual Handler using original H02 fake socket and unrelated service/export stubs only. No listener, real provider/model/credential source, native operation or live profile.
Audit installed before product/test imports (stock stdlib ctypes/wintypes/sqlite3/fcntl preloaded); restrict reads to staged exact sources/stdlib/disposable run, writes/SQLite to disposable run, deny network/socket/process/dynamic native/credential/model imports. Python audit is not kernel containment. No actual provider call. Explicit fake wire loss and actual shared fixture STOP Event, not native STOP timing qualification.

Final fresh run (8 methods, subcases inside methods):
```
test_01_positive_exact_readback_no_query_get ... ok
test_02_modes_auth_framing_no_effect ... ok
test_03_foreign_stale_invalid_before_roots ... ok
test_04_overlap_root_failure_and_duplicate ... ok
test_05_actual_cap_and_protected_parity ... ok
test_06_real_stop_preclaim_prewrite_and_precommit ... ok
test_07_competing_claim_and_reconstructed_binding ... ok
test_08_postcommit_readback_export_and_drift_loss ... ok
Ran 8 tests in 1.060s
OK
AUDIT_DENIALS 0
```
RC0, 8 PASS, 0 FAIL/ERROR/SKIP, 0 audit denials.
Raw initial 8/8 RC0 SHA256 `26f8196f3dc6f8729ca6b64f9ea30304511ceb87462c70ab9c1b3330baaa9fa4` (0.976s);
final expanded new-oracle coverage raw SHA256 `ce28913208258490abf62473f075fca19a541621516c999a8d198d65aedb3044`. No original oracle changed.
Positive actual row, exact persisted triple, permitted duplicate display name, empty conversation list, metadata changed and ledger unchanged; GET spy zero read transaction/write/root observations. Refusal actual unknown/foreign/rebuilt, orphan C in GET/render, mode1 simulated invalid state, token/framing/strict JSON, peer/excluded/ancestor/duplicate roots, missing/changed, 32 actual project cap and positive parity. Real shared latch before claim, after independent parity before writer, and after INSERT before commit. Competing threads one writer, no double claim. Actual postcommit readback/export/drift loss and incomplete wire; parity observation loss after conflict yields UNCERTAIN. Test fixtures replaced only after disposable teardown, no latch reset within an attempt.
Limits: native store/chooser/real ACL/physical root and ordinary/live activation NOT_RUN; no native identity or hostile process proof. Original broad regressions and I6/B467 NOT_RUN. No code change to Store, HostConnection, schema, authority, original tests, UI/marker, launcher/main/CI. This is a restricted synthetic fixture candidate, not operator permission or deployable first use.
