# NZ214 — INT harness qualification (NZ196 F01/F02)

Verdict **HOLD_INT01_PROJECTION**. Harness and Node launcher correction demonstrated, six of seven Python integration oracles passed, seventh reached a concrete assertion failure with zero unintended audit denials. Original INT02 VM passed. No retry, no fixture or product delta.

Exact base `78522800cb9d464652c8f0a8f9c6587c13330c15`, tree `5383e280b16475db8e58841546886a655532533c`, verified branch candidate/nz174-integrated-fixture-qualification at that commit. New branch candidate/nz214-int-harness-qualification verified absent. Only tests/nz214_int_campaign.py and this report added. All 42 staged baseline blobs verified Git SHA-1 against exact tree, static AST parse, exact original seven Python bodies and original JS unchanged. No legacy 5/5 rerun; historical NZ171 201/206, NZ174 separate 5/5 and 2/7 are not combined. NZ213 blocked HOST_CLI_OR_POLICY_INTEGRITY (per mandate), no local fallback.

## NZ196-F01 — descriptor guard

Original runner_int.py and guard reconstructed from NZ174 report. Original audit open args omit dir_fd; resolving relative stage name against cwd rejects safe_artifacts.py L283–302. New harness preserves original denied module names, external socket/subprocess/ctypes and credential paths, private-only SQLite and writes. No broad relative-write allowance. Wrapper around actual os.open validates single component, fstat directory + /proc/self/fd absolute canonical path and matching lstat dev/ino/type (no deleted/mismatched/symlink/exterior descriptor). Private-only actual artifact access. Narrow read-only O_DIRECTORY|O_NOFOLLOW exact ancestor walk to private root because original safe_artifacts starts at '/'; no exterior write. Original ancestor mkdir attempts only allowed for already existing exact ancestor directory (actual mkdir returns EEXIST; no exterior creation). Validated relative namespace operations use audit dir_fd args; open uses exact one-use ContextVar claim matching name/flags, dirfd identity recheck at audit, mode=None, consumed once, finally reset even when real open fails. No path substitution and real call retained, O_EXCL semantics checked. Relative link/rename/unlink/rmdir/mkdir guarded; simple private symlink unlink permitted as namespace cleanup only, no read/write through it. Absolute writes canonical private; credential paths denied. These tests are trusted synthetic Python, not adversarial FS/mount race, same-UID compromise or OS sandbox protection; no claim of general fencing.

Preflight: actual benign private descriptor create, exclusive duplicate failure, link, rename, cleanup. 13 expected negative cases refused before real effect: exterior, closed, traversal, multi-component, symlink, contextless relative write, exterior rename/link/remove, synthetic socket/subprocess/credential/SQLite audit. Counts kept separate from campaign. No actual exterior effect. Preflight guard context cleared and fixture removed. All seven body calls exactly once, campaign **0 unintended guard refusals**. Private source unchanged and temporary run data empty at exit.

INT04 specifically PASS: one body entered; one real descriptor-relative write allowed, zero denied events; original line 85 `effect.assert_called_once()` and uncertain ledger/replay denial assertions completed. The harness final global INT04_CALLBACK_ONCE_ORIGINAL_ASSERTION prints NOT_QUALIFIED because it conservatively depends on entire suite success; the per-oracle PASS and original assertion remain valid, not confounded as in NZ174. No claim of whole integration qualification.

## NZ196-F02 — Node launcher

Resolved and verified preinstalled absolute Node executable /opt/codex/runtimes/codex-primary-runtime/dependencies/node/bin/node, v24.24.0, SHA256 564f3d4289b0ce68b048c6ec3555e7b37154ff4419409c7f1319ab211609d9cd. Sanitized env PATH=/usr/bin:/bin, no PATH addition; HOME/TMPDIR private. Node syntax checked exact static/ui.js, test_operator_pairing_ui.js, test_hardening_integration_ui.js and emitted preload; all PASS. Ran original INT02 file ONCE with Node --permission and read-only grants to staged sources and preload; no fs-write/child/worker/addon grants. Preload (emitted exactly from harness, SHA256 742b82f02df909e9b862b6117c9ce999ea5ef06b88aa8221356cf5efcdf606b3) allowlists only node:fs, node:vm, node:assert/strict and exact main module, denies other require/getBuiltinModule and real global fetch. Original VM synthetic fetch preserved. No network/proxy/server; this is trusted fixture guard, not a hostile JS isolation guarantee. No install.

## Exact oracle results

| Oracle | Body entered | Result | Unintended denied |
|---|---:|---|---:|
| INT01 paired projection | 1 | FAIL | 0 |
| INT02 Node VM | 1 | PASS | 0 |
| INT03 stop before dispatch | 1 | PASS | 0 |
| INT04 stop in callback | 1 | PASS, callback once assertion | 0 |
| INT05 binding limits | 1 | PASS | 0 |
| INT06 anchor namespaces | 1 | PASS | 0 |
| INT07 hold reload | 1 | PASS | 0 |
| INT08 shared reader capture | 1 | PASS | 0 |

Python EXIT1, 7 distinct bodies, 6 PASS, 1 FAIL, 0 ERROR/SKIP. Node EXIT0, INT02 PASS, 0 forbidden. No repeat. 43/43 SHA256 pre/post exact (42 baseline + harness), node binary/preload SHA exact; private Python/Node fixture data zero entries after campaign. No actual network/provider/credentials/server/local PC/native/WSL/WSB/M130/CI/main/merge/deployment. H03-F01/R3-B/physical/native HOLD unchanged.

### INT01 — concrete remaining projection contract conflict

Original test_hardening_integration.py L41–45 reaches authenticated 200, equality to actual engine.public_mission and membership of selected artifact path. L46 then asserts classic_attempt bytes absent from the entire response; fails because selected artifact path contains the attempt ID as a path segment (also execution ID). This is not a guard failure: 0 denied events, successful anchored capture, actual 200 projection. L47–51 rotation assertions are not reached in this body. The response omits direct classic_attempt field but exposes the value embedded in both task.artifact and artifacts list. Static path: execution_authority.py L665–666 returns ClassicLeaf path from security_control.py L331–336 classic_prefix, which concatenates task/attempt/execution; test fixture selects leaf.path, engine.py L985–987 retains selected path; L1001–1004 verifies then marks CONFIRMED, L1018–1021 lists verified output paths; app.py L550 returns authenticated public_mission with include_artifacts=True. Engine.py L968–974 and app.py L551–555 still revalidate read by exact path; no authorization bypass or unauthorized disclosure proven. Original L45 also requires full path in artifacts, so its oracle is incompatible with absolute substring hiding at L46 under current path contract. Cannot unilaterally weaken assertion or change product. Recommended separate decision/remediation: if internal attempt/execution IDs must be absent everywhere, use opaque versioned public artifact handles bound to current exact verified selection and revalidated on download; preserve underlying storage path/receipt and stale-handle refusal. Alternatively if policy permits these path identities, explicitly authorize revised oracle distinguishing direct metadata vs path, not assumed here. INT01 HOLD; no post-run changes.

## Reproduction and immutable evidence

Linux cloud Python 3.13.5, run from exact staged tree with owner-private TMPDIR/HOME/RSA_DATA, env -i PATH=/usr/bin:/bin LC_ALL=C.UTF-8, /usr/bin/python3 -I -S -B tests/nz214_int_campaign.py. This performs preflight then exactly original INT suite. Emit Node preload separately using same harness --emit-node-guard before campaign. Verified absolute Node binary above; command used: env -i PATH=/usr/bin:/bin LC_ALL=C.UTF-8 HOME=<private-node> TMPDIR=<private-node> <absolute-node> --permission --allow-fs-read=<staged-tree> --allow-fs-read=<preload> --require <preload> <staged-tree>/tests/test_hardening_integration_ui.js. No subprocess from product/test Python. All paths private synthetic including random mission/attempt/execution IDs in the log; denied events retain fixed reason and oracle name only.

### Pre/post SHA-256 manifest

```text
bb8ba7e9941f7d708ab91aed2143187dc37b0fa69ad509ba86ad6b1fbc4fd741  ./app.py
80da92ecba0f884a35c44545c11899eac5dd864e715bd3c95e48beeea4c55b88  ./autonomous_engine.py
6f53eb768e333846b31e1509c1a0c172b0d75023df543974c889e709380789ac  ./autonomous_tools.py
bb48ece50d55cb01dd6bae20ad1a7857311949914188c5080eb5fca9680b278e  ./capacity.py
cdb3e9f6fa9606bf286f63ae7efd16914bd0eae37f2241809ac58421bb9b13d2  ./cle_budget.py
64cf5d89596448ecc59423656aa951e1345d2f558427be6224ac94b525f5aa46  ./engine.py
0b95a0356eea8db554ccf62afa28e30f54856645affa91004b1c55f775e4ebc6  ./engineering_execution.py
091c071f1458c77b11b629cfd5d894d282c5cc70b0b6c1b2f81c36546d07ec0a  ./engineering_specs.py
d04f665a3d5416cddd5c62a735bc2c3e6d2cfc555f22e4bab02f5cffa7c1f8cb  ./evidence_integrity.py
528559f961b3bc3dee2ce740280598e31bced95f875c262d92a070df03605d2b  ./execution_authority.py
6c71ba0fa6a1927490cb6ed5560872aa3bcaee9c04bcd7ffc9b923ff78bcdd2b  ./experience_errors.py
e85577bafd8483344ac84d8127b8df97007b48eecdfc2e6a15c79b3eee217e40  ./experience_journal.py
720838c3473a0b18bf270bc494e542dba931bbee8886519630704cd6b8606337  ./external_providers.py
383581317a35092e637cc3411d47fd892d96e4f78dcc3f9e13412e44500a8474  ./gemini_api.py
e97f29bf315d66c8fa2e1d6539c5923336c7e74acbe724c49fe1933ed350585f  ./http_routes.py
bc541f1010502e1a04fd625f0cf18572b15e2ba5c5e442219f0742dafa87cc46  ./identity.py
3ed32ae5eb84b6d775156d7ac2c4f2860bd6d9bd3787c0e69427dd06dba17c1a  ./model_family.py
c3dc211a1c11945a90fd6b66404a9d7a13c438a8a2a626cbb9bc4622e1729b5e  ./profile_guard.py
cf822c41f87abfb8518f86422d0f5aa27b7a5e286d8b8e1ea38060ee8628c572  ./research_tools.py
95eb51eed80f45a75366c8167a248ce6265b437e88e7f778930784c01d85e6e3  ./restricted_policy.py
05d05f87e4cc4febb391a8bc05315c5e6d3ce6a0fd6a242ecc2775581fefa44a  ./safe_artifacts.py
f90506262849ab034a79865ceef1704a750dddb4bdee69f549626a7241bf0608  ./secure_http.py
5ddbd139deee0669dab0a9f66c38046b5f2a5bf7b8d399471bcdf716b99e3411  ./security_control.py
8cd2b33d97c6ebdc5819bafdfda9c39b47daacbadd5dd09e62c33b884aaa9d8c  ./security_state.py
83197a5d33841dddd015a61b26f2ea3b64cb786f2b5373c638dfa582af926fa9  ./static/index.html
204447f243fcb1655245c388b19ad17c74033a2cd2d10a549e22c367284a162a  ./static/ui.js
e38d2d286f2072bf2f259a377040135ae4128a148133d7edae6fc9b93dc7914b  ./stop_signal.py
b5493d64c0763b064b46a7bdcd4a85cb823f000b19fdbaead214b3b3d8f75741  ./storage_paths.py
4aac65a195a5a57b574ae0ca30bf85570efaf66587efe6857cf485438a8eb503  ./tests/nz214_int_campaign.py
3b303753657e4e661d4a4ce4c9355c363f74c1900157ab30b39547dba2dbede8  ./tests/test_artifact_provenance.py
6a7ed53d8c8beb3e4c393b5844d26f4aaa55bf8b42edb8ed897aaf080e1ef39b  ./tests/test_classic_advisor_consent.py
08f3bdc638952ad4e43ec1e53b61ba8b4c1eda80ffdb64bb12a4a68a3e08caf4  ./tests/test_classic_artifact_provenance.py
9b173ceecf42cda3715b8803969c8b727fb7e8449043bb798ee8d9cd729ca6f9  ./tests/test_crossref_disclosure.py
3ab65c2b11b478893850ff6978f9b3d24da301ac9955b9e03ef535a85b541489  ./tests/test_engineering_publication_contract.py
0e78778742ad7d46f45c7a8500c41ca3f21096494f854f94bbfe83c6aeb93531  ./tests/test_hardening_integration.py
7be7ef008e759f795a67ed0525279e2166969af1338a1d51a0681a87aaaa09d8  ./tests/test_hardening_integration_ui.js
497a905924fe2c6732148fdce5e4ef7730b2a69edc5e34c01e435859ba9928ed  ./tests/test_nz119_review_coverage.py
9cbfbdb048e2ba9af0f1f5886b21fe42337cc9e7cf795452a46a07848e6ef726  ./tests/test_operator_pairing.py
23650dd4efef11871450d5326b0dec649b4cb79332257b5c3653b5582e105743  ./tests/test_operator_pairing_ui.js
a0425b8073ab5dc4d994ad7cd1c5926c564de02b393934ed1f2d25d5efe20137  ./tests/test_secure_http_common_completeness.py
bc26e3ee1e5570ab6dc1ded3a6069c6f1c0ae441cd479d0162837d9fea13e448  ./tests/test_stop_admission.py
e9f23283e5a521dbc0d05ea42b156946529e0ed3c0c7daeb42eb4ee899c0b2c9  ./tests/test_stop_status_ui.js
e77821f612da90743195d44b41ca5c8d3169dd019cd94bfaacc5af49771faa7e  ./tool_ecosystem.py
```

### Actual preflight and Python output

```text
POSITIVE_PASS real descriptor open/exclusive/link/replace/unlink
NEGATIVE_PASS exterior descriptor exterior_dir_fd
NEGATIVE_PASS closed descriptor invalid_dir_fd
NEGATIVE_PASS traversal unsafe_component
NEGATIVE_PASS multi-component unsafe_component
NEGATIVE_PASS symlink symlink_leaf
NEGATIVE_PASS contextless relative write unbound_relative_open
NEGATIVE_PASS exterior rename exterior_namespace
NEGATIVE_PASS exterior link exterior_namespace
NEGATIVE_PASS exterior cleanup exterior_namespace
NEGATIVE_PASS synthetic socket audit socket.connect
NEGATIVE_PASS synthetic subprocess audit subprocess.Popen
NEGATIVE_PASS synthetic credential audit credential_path
NEGATIVE_PASS synthetic exterior sqlite audit sqlite_exterior
PREFLIGHT_EXPECTED_DENIALS 13 [('preflight', 'exterior_dir_fd'), ('preflight', 'invalid_dir_fd'), ('preflight', 'unsafe_component'), ('preflight', 'unsafe_component'), ('preflight', 'symlink_leaf'), ('preflight', 'unbound_relative_open'), ('preflight', 'exterior_namespace'), ('preflight', 'exterior_namespace'), ('preflight', 'exterior_namespace'), ('preflight', 'socket.connect'), ('preflight', 'subprocess.Popen'), ('preflight', 'credential_path'), ('preflight', 'sqlite_exterior')]
PYTHON 3.13.5 (main, Aug 10 2026, 12:06:59) [GCC 14.2.0]
COLLECTED 7
test_int01_paired_projection (test_hardening_integration.HardeningIntegration.test_int01_paired_projection) ... FAIL
ORACLE test_int01_paired_projection FAIL entered 1 denied 0 relative_write 1
test_int03_stop_before_dispatch (test_hardening_integration.HardeningIntegration.test_int03_stop_before_dispatch) ... ok
ORACLE test_int03_stop_before_dispatch PASS entered 1 denied 0 relative_write 0
test_int04_stop_in_callback (test_hardening_integration.HardeningIntegration.test_int04_stop_in_callback) ... ok
ORACLE test_int04_stop_in_callback PASS entered 1 denied 0 relative_write 1
test_int05_binding_limits (test_hardening_integration.HardeningIntegration.test_int05_binding_limits) ... ok
test_int06_one_anchor_two_namespaces (test_hardening_integration.HardeningIntegration.test_int06_one_anchor_two_namespaces) ... ORACLE test_int05_binding_limits PASS entered 1 denied 0 relative_write 1
ok
test_int07_hold_after_reload (test_hardening_integration.HardeningIntegration.test_int07_hold_after_reload) ... ORACLE test_int06_one_anchor_two_namespaces PASS entered 1 denied 0 relative_write 4
ok
test_int08_shared_reader_capture (test_hardening_integration.HardeningIntegration.test_int08_shared_reader_capture) ... ORACLE test_int07_hold_after_reload PASS entered 1 denied 0 relative_write 5
ok
ORACLE test_int08_shared_reader_capture PASS entered 1 denied 0 relative_write 4

======================================================================
FAIL: test_int01_paired_projection (test_hardening_integration.HardeningIntegration.test_int01_paired_projection)
----------------------------------------------------------------------
Traceback (most recent call last):
  File "/tmp/nz214.84JuDhjt/work/tests/test_hardening_integration.py", line 46, in test_int01_paired_projection
    self.assertNotIn(task['classic_attempt'].encode(), body)
    ~~~~~~~~~~~~~~~~^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
AssertionError: b'835cfb4cf15d470cbf09b81ea1ab7a7c' unexpectedly found in b'{"id": "b56c8e9b52fe", "title": "fixture", "goal": "synthetic objective", "mode": "live", "status": "running", "providers": ["gemini", "external_ai", "python", "research", "lab", "memory", "data", "chatgpt"], "profile": "balanced", "budget": 20, "models": ["gemini-a", "gemini-b"], "external_routes": ["gemini:gemini-b", "groq:model"], "historical": "HISTORICAL_UNCONFIRMED", "tasks": [{"id": "a", "title": "a", "provider": "gemini", "deps": [], "prompt": "synthetic task a", "role": "general", "kind": "work", "params": null, "status": "done", "artifact": "classic-results/a/835cfb4cf15d470cbf09b81ea1ab7a7c/ad3e366e1c254e9384a64307e487d17f/result.md", "error": null, "provenance": "CONFIRMED", "actual_model": "gemini:gemini-a"}, {"id": "b", "title": "b", "provider": "gemini", "deps": [], "prompt": "synthetic task b", "role": "general", "kind": "work", "params": null, "status": "running", "artifact": null, "error": null, "actual_model": null, "provenance": "UNCONFIRMED"}], "events": [], "final_artifact": null, "aggregate_provenance": "HOLD", "artifacts": ["classic-results/a/835cfb4cf15d470cbf09b81ea1ab7a7c/ad3e366e1c254e9384a64307e487d17f/result.md"]}'

----------------------------------------------------------------------
Ran 7 tests in 7.259s

FAILED (failures=1)
METHODS 7 PASS 6 FAIL 1 ERROR 0 SKIP 0
BODIES_ENTERED 7 ['test_int01_paired_projection', 'test_int03_stop_before_dispatch', 'test_int04_stop_in_callback', 'test_int05_binding_limits', 'test_int06_one_anchor_two_namespaces', 'test_int07_hold_after_reload', 'test_int08_shared_reader_capture']
FORBIDDEN_AUDIT_ATTEMPTS 0 []
EXACT_CALL_CONTEXT_CLEARED True
PRIVATE_TMP_REMAINING 0
INT04_CALLBACK_ONCE_ORIGINAL_ASSERTION NOT_QUALIFIED
EXIT 1
```

### Actual Node version/syntax and VM output

```text
564f3d4289b0ce68b048c6ec3555e7b37154ff4419409c7f1319ab211609d9cd  /opt/codex/runtimes/codex-primary-runtime/dependencies/node/bin/node
v24.24.0
NODE_VERSION_EXIT=0
SYNTAX_PASS static/ui.js
SYNTAX_PASS tests/test_operator_pairing_ui.js
SYNTAX_PASS tests/test_hardening_integration_ui.js
SYNTAX_PASS /tmp/nz214.84JuDhjt/node-preload.js
INT02 PASS
NODE_FORBIDDEN_ATTEMPTS 0 []
EXIT INT02 0
```

### Actual post checks / cleanup

```text
./app.py: OK
./autonomous_engine.py: OK
./autonomous_tools.py: OK
./capacity.py: OK
./cle_budget.py: OK
./engine.py: OK
./engineering_execution.py: OK
./engineering_specs.py: OK
./evidence_integrity.py: OK
./execution_authority.py: OK
./experience_errors.py: OK
./experience_journal.py: OK
./external_providers.py: OK
./gemini_api.py: OK
./http_routes.py: OK
./identity.py: OK
./model_family.py: OK
./profile_guard.py: OK
./research_tools.py: OK
./restricted_policy.py: OK
./safe_artifacts.py: OK
./secure_http.py: OK
./security_control.py: OK
./security_state.py: OK
./static/index.html: OK
./static/ui.js: OK
./stop_signal.py: OK
./storage_paths.py: OK
./tests/nz214_int_campaign.py: OK
./tests/test_artifact_provenance.py: OK
./tests/test_classic_advisor_consent.py: OK
./tests/test_classic_artifact_provenance.py: OK
./tests/test_crossref_disclosure.py: OK
./tests/test_engineering_publication_contract.py: OK
./tests/test_hardening_integration.py: OK
./tests/test_hardening_integration_ui.js: OK
./tests/test_nz119_review_coverage.py: OK
./tests/test_operator_pairing.py: OK
./tests/test_operator_pairing_ui.js: OK
./tests/test_secure_http_common_completeness.py: OK
./tests/test_stop_admission.py: OK
./tests/test_stop_status_ui.js: OK
./tool_ecosystem.py: OK
HASH_EXIT=0
742b82f02df909e9b862b6117c9ce999ea5ef06b88aa8221356cf5efcdf606b3  /tmp/nz214.84JuDhjt/node-preload.js
564f3d4289b0ce68b048c6ec3555e7b37154ff4419409c7f1319ab211609d9cd  /opt/codex/runtimes/codex-primary-runtime/dependencies/node/bin/node
PRIVATE_PYTHON_ENTRIES 0
PRIVATE_NODE_ENTRIES 0
```

Learning OFF · Restricted · Free-only. Candidate evidence only; full integration remains HOLD.
