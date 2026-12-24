# NZ254 — cumulative H03-F01 + C3 candidate

**HOLD_INTEGRATED_Q04_DIRECT_BUSY_CONTRACT.** All exact transferred H03/H07/C3
and original INT oracles pass; original direct Q04 is **ERROR, not qualified**.
No new physical authority or deployment. Learning OFF · Restricted · Free-only.

## Exact transfer, zero conflict

- Common accepted baseline `9385e0b78f879e57ff9eb41f74e4527b13c818b9`.
- Sole candidate parent H03 scoped acceptance `1193505a01ca8800a0a41fcce3a12122bcdbe9f9`, tree
  `33eca782b25bb0471ea00464e6e4b96c2c037109`, parent product `d40915eee4c391a7ff792fdd5055c34c36be192c`.
- C3 accepted donor `cd5ea0f68cfc74d42c300650e0554cc1a0efe1a8`, tree `f5fb2580d3f8cf2615b8227996f8b2eb726ed7cd`, parent product
  `ee3a6fd0045eef10bf776f9e7a14f7075c10fc83`. Each acceptance commit adds only its own
  coordinator document over the corresponding tested product.
- Nontruncated recursive Git tree comparison and compare endpoints independently
  agree: 6 H03 paths, 5 C3 paths, intersection empty. Retain all H03 paths
  byte-identical; transfer exact 5 C3 Git blobs including both documents and
  original tests, not a reconstruction, cherry-pick or merge. Product paths
  are engineering_execution.py/safe_artifacts.py versus app.py/engine.py;
  authority, ledger, receipt schema, policy, other tests and platform code
  unchanged. Pre-report integrated tree `0b9b84a986257c859180ba3d58249639b1d4df35`.
  Final candidate adds only this report beyond exact 5-blob transplant.

H03 retained exact blobs:
```text
ed73ebccc8ff82404b88fba5af4d35e69c0f31b7  engineering_execution.py
6a49fad93d6f96df2914e019c3ed8267d33b8ee2  safe_artifacts.py
955b95c0b717f5f9f0df047aeb85e78ebc5db238  tests/test_artifact_provenance.py
dbda70198364d874b7b9a5eb722771311a366faf  tests/test_engineering_publication_contract.py
d978f4e5e862b3753f2a619de3202caf20a7596f  docs/security/coordinator-nz251-h03-scoped-acceptance.md
ed931d31aad4a1a282d31dc317667422aac23762  docs/security/nz250-h03-publication-binding.md
```
C3 transferred exact blobs:
```text
290d13c16c7034f56739e51649d5085ae1de2481  app.py
a3b2a85c8f2d0dfb41718c66c7761e8d2eb29db5  engine.py
b53ce0bff60671db0b8e79d4bdbde09bfca236bd  docs/security/coordinator-nz253-c3-scoped-acceptance.md
701e9c67acceede3d6f8c5538ab0604f25d88bd2  docs/security/nz252-operator-mutation-authority.md
95777889d8a0acb65c2fcc4158ca02ba0ccd1e10  tests/test_nz252_operator_mutations.py
```

H03-F01 attribution still only synthetic: actual _engineering_noreplace_port
returns None; real run and _run_impl refuse, Restricted deny remains. C3
existing operator session/LAUNCH_GATE then engine.LOCK and exact target
checks remain. No actual provider, credentials, subprocess of product,
native/PC/Codex/CI/M130/main/merge/release/deployment or R3B implementation.

## Scoped combined qualification — not a historical sum

Python 3.13.5 Linux isolated cloud. Exact 47 source/test/UI blobs fetched from
the pre-report combined tree (unchanged source dependencies from parent,
5 transferred C3 files include two docs verified separately); Git blob
recomputed before execution. Compile preflight. Existing NZ214 strict
descriptor audit and inert effects retained. H03/H07 use exact published
NZ250 report runner SHA256
08663ea9aaf02ef4070444c79e80be8f63740a742bb93113fe7b780b899b0a8c;
C3 exact NZ252 report runner
ebd1d6873237d76ea59bd584fad1d9211ebc63704cf8130f15f09d42b22429ab.
INT Python unmodified original tests/nz214_int_campaign.py
4aac65a195a5a57b574ae0ca30bf85570efaf66587efe6857cf485438a8eb503.
Q04 exact same guard with selector/profile/count/footer only, original
test body unchanged. Separate private TMPDIR per independent group.
13 expected guard negatives and positive control per Python group.
No forbidden native/provider calls, synthetic actual anchored ledger, real
receipt/state/descriptor verification, no physical effect or server.

| Group | Entered | PASS | FAIL | ERROR | SKIP | Exit | Time |
|---|---:|---:|---:|---:|---:|---:|---:|
| H03/H07 | 43 (25+18) | 43 | 0 | 0 | 0 | 0 | 27.376s |
| C3 | 10 | 10 | 0 | 0 | 0 | 0 | 3.896s |
| INT Python | 7 | 7 | 0 | 0 | 0 | 0 | 6.666s |
| INT02 Node genuine VM | 1 | 1 | 0 | 0 | 0 | 0 | see log |
| Original Q04 | 1 | 0 | 0 | 1 | 0 | 1 | 20.181s |
| Separate Q04 diagnostic (not original qualification) | 1 | 1 | 0 | 0 | 0 | 0 | 0.934s |

All H03/H07, C3 and INT groups zero unexpected forbidden; INT04 actual exact
callback-once original assertion PASS. Node exact v24.24.0 absolute binary
SHA matched prior; actual permission-mode VM, both syntax checks exit0,
zero Node forbidden. 51/51 pre/post hashes (47 integrated source blobs +
3 ephemeral Python selectors/guards + node preload), no source changes.
Additional diagnostic 2/2 pre/post and original 51 still exact. All 6
private roots empty. Counts are this exact integration only, not summed
historic result sets. Q04 original was not repeated, modified or replaced.

## Confirmed direct caller compatibility blocker NZ254-Q04-F01

The actual original Q04 body entered once. With the private DB under its
existing BEGIN EXCLUSIVE fixture, the *first* locked call to
configure_mission raised `sqlite3.OperationalError: database is locked`
after 20.181s total. Exact chain in trace:
test_nz242_changed_read_callers.py:138,144 → engine.py:884,691 →
execution_authority.py:762,688 (operator_session takes LAUNCH_GATE) →
engine.py:26 conn(timeout=20) → security_state.py:167,110 BEGIN IMMEDIATE.
Previous Q04 expected SecurityDenied/ValueError/KeyError/OSError through
test_classic_artifact_provenance.py:87; sqlite3.OperationalError is not one.
This is a concrete exception/lock-wait change in inherited C3's newly reached
operator session, not a source merge conflict or evidence of bypass.
The guard logged 3 refused unbound_relative_open events during that failing
test; exact path/caller not captured, traceback formatting is a plausible
source but not asserted as fact. Relative writes = 0. No successful forbidden
effect established. Original test aborted before its remaining negative and
positive assertions; cannot claim full pass or erase these refusals.

To characterize rather than hide the blocker, ran ONE separate diagnostic
with unchanged integrated product, same EXCLUSIVE private DB, exact strict
guard and historical fixture. Only diagnostic fixture shortens actual
security_state.connect's SQLite timeout to 0.1s during the held lock, *not*
production setting, because the original already positively demonstrated
default ~20s wait. Explicitly require SQLite SQLITE_BUSY for each three calls
(102.181/102.476/103.381 ms respectively); no authority override, no fake
success, no broad exception swallowing. Retain original start/retry/resume
denials. Assert no workspace/safe writes/validator/worker, checkpoint,
DB and anchor bytes unchanged, no activity owner/datasets. Release lock and
assert original positive configure/edit/upload exact bytes/start/resume
(worker mocked) still succeed. Diagnostic PASS exit0, no guard refusals.
This is scoped no-target-effect evidence, NOT a Q04 replacement or physical
latency qualification. Original Q04 remains ERROR; inherited direct API
raw exception and actual long gate-held wait remain for independent review.
Fast STOP latch remains independent, persistence can wait for gate;
no bounded recovery or physical rollback claim. Recommend a separately
authorized narrow admission-layer fix to normalize only pre-effect busy
and bound the actual operator-session writer acquisition; preserve current
ownership/cleanup/STOP semantics and retest unchanged original Q04. No
donor bytes altered or policy weakened in NZ254.

## Actual logs and hashes

```text
v24.24.0
564f3d4289b0ce68b048c6ec3555e7b37154ff4419409c7f1319ab211609d9cd  /opt/codex/runtimes/codex-primary-runtime/dependencies/node/bin/node
UI_SYNTAX_EXIT=0
INT02_SYNTAX_EXIT=0
=== h03 ===
0
GROUPS {'H03': 25, 'H07': 18}
COLLECTED 43
Ran 43 tests in 27.376s
METHODS 43 PASS 43 FAIL 0 ERROR 0 SKIP 0
FORBIDDEN_AUDIT_ATTEMPTS 0 []
PRIVATE_TMP_REMAINING 0
a4ddf734847042ac812c917c52419d85075d355799181f891d4a1c9cf517d6f9  h03.log
=== c3 ===
0
COLLECTED 10
Ran 10 tests in 3.896s
METHODS 10 PASS 10 FAIL 0 ERROR 0 SKIP 0
FORBIDDEN_AUDIT_ATTEMPTS 0 []
PRIVATE_TMP_REMAINING 0
277f4da5dd491030cb7558dbc0b722a1f407cbbaa30f2e041f3b21edac7a75c1  c3.log
=== int ===
0
COLLECTED 7
Ran 7 tests in 6.666s
METHODS 7 PASS 7 FAIL 0 ERROR 0 SKIP 0
FORBIDDEN_AUDIT_ATTEMPTS 0 []
PRIVATE_TMP_REMAINING 0
7c9c3f98027b6e5b5505e6378bae5bdefcdb2e0f2638eb853ab9afe7f4ca41fa  int.log
=== q04 ===
1
COLLECTED 1
Ran 1 test in 20.181s
METHODS 1 PASS 0 FAIL 0 ERROR 1 SKIP 0
FORBIDDEN_AUDIT_ATTEMPTS 3 [('test_q04_mutating_callers_locked_then_configure_edit_attach_start_resume', 'unbound_relative_open'), ('test_q04_mutating_callers_locked_then_configure_edit_attach_start_resume', 'unbound_relative_open'), ('test_q04_mutating_callers_locked_then_configure_edit_attach_start_resume', 'unbound_relative_open')]
PRIVATE_TMP_REMAINING 0
39f8476a3eeb2b3690c5c546d167270c72c1d9aeeff0a2216daf788f8cd52be2  q04.log
=== node ===
0
INT02 PASS
NODE_FORBIDDEN_ATTEMPTS 0 []
78498049ac05b7e28a4e19a4e844133ae7e576e47a2f5870afcc503857847726  node.log
=== diag ===
COLLECTED 1
Ran 1 test in 0.934s
METHODS 1 PASS 1 FAIL 0 ERROR 0 SKIP 0
FORBIDDEN_AUDIT_ATTEMPTS 0 []
PRIVATE_TMP_REMAINING 0
7ce9ae7cb7513a16b12bd72b314e57c508c47648bf23a982f69376a3eff1d45d  diag.log
5096e3a3307d8cbdd76049e04b1a3533a969070b42150a0fc28020b383702019  source/app.py
80da92ecba0f884a35c44545c11899eac5dd864e715bd3c95e48beeea4c55b88  source/autonomous_engine.py
6f53eb768e333846b31e1509c1a0c172b0d75023df543974c889e709380789ac  source/autonomous_tools.py
bb48ece50d55cb01dd6bae20ad1a7857311949914188c5080eb5fca9680b278e  source/capacity.py
cdb3e9f6fa9606bf286f63ae7efd16914bd0eae37f2241809ac58421bb9b13d2  source/cle_budget.py
28672229c869fa8e70410037c69075ee39efa90695d66339240d14143cbe9568  source/data_engine.py
d93e8c900ac1ac44ae4a8ed1affb24201f96b13b50c01f867cd76254cb136c54  source/engine.py
878450a49308be21f8543b9d54661b28ab09b2498d33c4a7df7bbaead9f30611  source/engineering_execution.py
091c071f1458c77b11b629cfd5d894d282c5cc70b0b6c1b2f81c36546d07ec0a  source/engineering_specs.py
d04f665a3d5416cddd5c62a735bc2c3e6d2cfc555f22e4bab02f5cffa7c1f8cb  source/evidence_integrity.py
528559f961b3bc3dee2ce740280598e31bced95f875c262d92a070df03605d2b  source/execution_authority.py
6c71ba0fa6a1927490cb6ed5560872aa3bcaee9c04bcd7ffc9b923ff78bcdd2b  source/experience_errors.py
e85577bafd8483344ac84d8127b8df97007b48eecdfc2e6a15c79b3eee217e40  source/experience_journal.py
720838c3473a0b18bf270bc494e542dba931bbee8886519630704cd6b8606337  source/external_providers.py
383581317a35092e637cc3411d47fd892d96e4f78dcc3f9e13412e44500a8474  source/gemini_api.py
e97f29bf315d66c8fa2e1d6539c5923336c7e74acbe724c49fe1933ed350585f  source/http_routes.py
bc541f1010502e1a04fd625f0cf18572b15e2ba5c5e442219f0742dafa87cc46  source/identity.py
3ed32ae5eb84b6d775156d7ac2c4f2860bd6d9bd3787c0e69427dd06dba17c1a  source/model_family.py
c3dc211a1c11945a90fd6b66404a9d7a13c438a8a2a626cbb9bc4622e1729b5e  source/profile_guard.py
cf822c41f87abfb8518f86422d0f5aa27b7a5e286d8b8e1ea38060ee8628c572  source/research_tools.py
95eb51eed80f45a75366c8167a248ce6265b437e88e7f778930784c01d85e6e3  source/restricted_policy.py
ebd1d6873237d76ea59bd584fad1d9211ebc63704cf8130f15f09d42b22429ab  source/runner_c3.py
08663ea9aaf02ef4070444c79e80be8f63740a742bb93113fe7b780b899b0a8c  source/runner_h03.py
dd6ed73191952cd5ad69e66f167eccf5f2365620f0caef44091002bcf0efef05  source/runner_q04.py
bb7476c14c480d2ecc26483ddbebef81d9fd52e202bace66cf46eebd67cf968e  source/safe_artifacts.py
f90506262849ab034a79865ceef1704a750dddb4bdee69f549626a7241bf0608  source/secure_http.py
5ddbd139deee0669dab0a9f66c38046b5f2a5bf7b8d399471bcdf716b99e3411  source/security_control.py
ed80e3eee7be96c008d515c9e680fa36753ea20c7e74ef49e24ad386eac1b425  source/security_state.py
83197a5d33841dddd015a61b26f2ea3b64cb786f2b5373c638dfa582af926fa9  source/static/index.html
2361a2e2de53d62dc1216741a8eef5452009a6f8fcb3196665d00432cc720c53  source/static/ui.js
e38d2d286f2072bf2f259a377040135ae4128a148133d7edae6fc9b93dc7914b  source/stop_signal.py
b5493d64c0763b064b46a7bdcd4a85cb823f000b19fdbaead214b3b3d8f75741  source/storage_paths.py
4aac65a195a5a57b574ae0ca30bf85570efaf66587efe6857cf485438a8eb503  source/tests/nz214_int_campaign.py
98b282f2ba99d64368b72996034f74b32df7df6cfb90621407179bda89afad5e  source/tests/test_artifact_provenance.py
6a7ed53d8c8beb3e4c393b5844d26f4aaa55bf8b42edb8ed897aaf080e1ef39b  source/tests/test_classic_advisor_consent.py
e21599174f642a9c2577bf6bd981ed808490cd990ea16c0239383bc3acf8d74a  source/tests/test_classic_artifact_provenance.py
9b173ceecf42cda3715b8803969c8b727fb7e8449043bb798ee8d9cd729ca6f9  source/tests/test_crossref_disclosure.py
70e8610c7797f21fcd67c3284b4305f83a10644aa0b074c0c7786137b0a4fe30  source/tests/test_engineering_publication_contract.py
a423af4319ebaddfe6260764dfd02f5ba24a26f3d9d40de3af0d91abaf5425d8  source/tests/test_hardening_integration.py
7be7ef008e759f795a67ed0525279e2166969af1338a1d51a0681a87aaaa09d8  source/tests/test_hardening_integration_ui.js
497a905924fe2c6732148fdce5e4ef7730b2a69edc5e34c01e435859ba9928ed  source/tests/test_nz119_review_coverage.py
f68868b2062ebfb7a749651999a56cc34fa2ab50f0c133f54632e1a7a14402a6  source/tests/test_nz220_public_read_liveness.py
32138d41996962ba96520b5e31bd219a77fb7163b64506ef238b9b466dd3b99b  source/tests/test_nz242_changed_read_callers.py
6fdff19887bfe2c97ecd6cee0ead5ec6926bd99cf76804ad8f4f350f3cc3de7c  source/tests/test_nz252_operator_mutations.py
9cbfbdb048e2ba9af0f1f5886b21fe42337cc9e7cf795452a46a07848e6ef726  source/tests/test_operator_pairing.py
23650dd4efef11871450d5326b0dec649b4cb79332257b5c3653b5582e105743  source/tests/test_operator_pairing_ui.js
a0425b8073ab5dc4d994ad7cd1c5926c564de02b393934ed1f2d25d5efe20137  source/tests/test_secure_http_common_completeness.py
bc26e3ee1e5570ab6dc1ded3a6069c6f1c0ae441cd479d0162837d9fea13e448  source/tests/test_stop_admission.py
e9f23283e5a521dbc0d05ea42b156946529e0ed3c0c7daeb42eb4ee899c0b2c9  source/tests/test_stop_status_ui.js
e77821f612da90743195d44b41ca5c8d3169dd019cd94bfaacc5af49771faa7e  source/tool_ecosystem.py
742b82f02df909e9b862b6117c9ce999ea5ef06b88aa8221356cf5efcdf606b3  node-guard.js
90d91632207e2b93a8a0b003e5cdd4fdafbbd7a652c72a6d8f139bf25d2cabc6  source/q04_diagnostic.py
3d50342c91140542915727d3b9ad1c0c15324b9e2eeaa0012201e699f626810f  source/runner_diag.py
h03 remaining=0
c3 remaining=0
int remaining=0
q04 remaining=0
node remaining=0
diag remaining=0

```

### H03/H07 actual log (exit0)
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
GROUPS {'H03': 25, 'H07': 18}
PYTHON 3.13.5 (main, Aug 10 2026, 12:06:59) [GCC 14.2.0]
COLLECTED 43
test_common_source_reader_verifies_digest (test_engineering_publication_contract.EngineeringPublicationContract.test_common_source_reader_verifies_digest) ... ok
ORACLE test_common_source_reader_verifies_digest PASS entered 1 denied 0 relative_write 0
test_published_bytes_and_receipt_match (test_engineering_publication_contract.EngineeringPublicationContract.test_published_bytes_and_receipt_match) ... ok
ORACLE test_published_bytes_and_receipt_match PASS entered 1 denied 0 relative_write 1
test_reader_refusal_has_no_publication (test_engineering_publication_contract.EngineeringPublicationContract.test_reader_refusal_has_no_publication) ... ok
ORACLE test_reader_refusal_has_no_publication PASS entered 1 denied 0 relative_write 0
test_size_limit_has_no_publication (test_engineering_publication_contract.EngineeringPublicationContract.test_size_limit_has_no_publication) ... ok
ORACLE test_size_limit_has_no_publication PASS entered 1 denied 0 relative_write 0
test_h03_05_parent_substitution_uses_pinned_directory (test_engineering_publication_contract.ExtendedPublicationContract.test_h03_05_parent_substitution_uses_pinned_directory) ... ok
ORACLE test_h03_05_parent_substitution_uses_pinned_directory PASS entered 1 denied 0 relative_write 0
test_h03_06_windows_parent_reparse_refused (test_engineering_publication_contract.ExtendedPublicationContract.test_h03_06_windows_parent_reparse_refused) ... ok
ORACLE test_h03_06_windows_parent_reparse_refused PASS entered 1 denied 0 relative_write 0
test_h03_07_windows_leaf_wrong_final_path_refused (test_engineering_publication_contract.ExtendedPublicationContract.test_h03_07_windows_leaf_wrong_final_path_refused) ... ok
ORACLE test_h03_07_windows_leaf_wrong_final_path_refused PASS entered 1 denied 0 relative_write 0
test_h03_08_same_windows_handle_no_reopen (test_engineering_publication_contract.ExtendedPublicationContract.test_h03_08_same_windows_handle_no_reopen) ... ok
ORACLE test_h03_08_same_windows_handle_no_reopen PASS entered 1 denied 0 relative_write 0
test_h03_09_identity_and_ctime_drift_denied_publication (test_engineering_publication_contract.ExtendedPublicationContract.test_h03_09_identity_and_ctime_drift_denied_publication) ... ok
ORACLE test_h03_09_identity_and_ctime_drift_denied_publication PASS entered 1 denied 0 relative_write 0
test_h03_10_hardlink_nonregular_denied (test_engineering_publication_contract.ExtendedPublicationContract.test_h03_10_hardlink_nonregular_denied) ... ok
ORACLE test_h03_10_hardlink_nonregular_denied PASS entered 1 denied 0 relative_write 0
test_h03_11_growth_aggregate_bounds (test_engineering_publication_contract.ExtendedPublicationContract.test_h03_11_growth_aggregate_bounds) ... ok
ORACLE test_h03_11_growth_aggregate_bounds PASS entered 1 denied 0 relative_write 1
test_h03_12_second_file_refusal_no_partial_final (test_engineering_publication_contract.ExtendedPublicationContract.test_h03_12_second_file_refusal_no_partial_final) ... ok
ORACLE test_h03_12_second_file_refusal_no_partial_final PASS entered 1 denied 0 relative_write 1
test_h03_13_fdopen_failure_single_close_posix (test_engineering_publication_contract.ExtendedPublicationContract.test_h03_13_fdopen_failure_single_close_posix) ... ok
ORACLE test_h03_13_fdopen_failure_single_close_posix PASS entered 1 denied 0 relative_write 0
test_h03_14_windows_parent_release_if_fdopen_fails (test_engineering_publication_contract.ExtendedPublicationContract.test_h03_14_windows_parent_release_if_fdopen_fails) ... ok
ORACLE test_h03_14_windows_parent_release_if_fdopen_fails PASS entered 1 denied 0 relative_write 0
test_h03_15_h07_identity_and_ctime_preserved (test_engineering_publication_contract.ExtendedPublicationContract.test_h03_15_h07_identity_and_ctime_preserved) ... ok
ORACLE test_h03_15_h07_identity_and_ctime_preserved PASS entered 1 denied 0 relative_write 0
test_h03_16_verified_staging_rekeys_capture (test_engineering_publication_contract.ExtendedPublicationContract.test_h03_16_verified_staging_rekeys_capture) ... ok
ORACLE test_h03_16_verified_staging_rekeys_capture PASS entered 1 denied 0 relative_write 1
test_h03_16b_raw_rename_still_unattributed (test_engineering_publication_contract.ExtendedPublicationContract.test_h03_16b_raw_rename_still_unattributed) ... ok
ORACLE test_h03_16b_raw_rename_still_unattributed PASS entered 1 denied 0 relative_write 1
test_h03_17_restricted_simulate_deny_before_effect (test_engineering_publication_contract.ExtendedPublicationContract.test_h03_17_restricted_simulate_deny_before_effect) ... ok
ORACLE test_h03_17_restricted_simulate_deny_before_effect PASS entered 1 denied 0 relative_write 0
test_h03_18_competing_target_not_replaced (test_engineering_publication_contract.ExtendedPublicationContract.test_h03_18_competing_target_not_replaced) ... ok
ORACLE test_h03_18_competing_target_not_replaced PASS entered 1 denied 0 relative_write 1
test_h03_19_uncaptured_extra_missing_and_empty_dir (test_engineering_publication_contract.ExtendedPublicationContract.test_h03_19_uncaptured_extra_missing_and_empty_dir) ... ok
ORACLE test_h03_19_uncaptured_extra_missing_and_empty_dir PASS entered 1 denied 0 relative_write 4
test_h03_20_same_byte_replacement_inode_denied (test_engineering_publication_contract.ExtendedPublicationContract.test_h03_20_same_byte_replacement_inode_denied) ... ok
ORACLE test_h03_20_same_byte_replacement_inode_denied PASS entered 1 denied 0 relative_write 2
test_h03_21_drift_before_and_after_effect (test_engineering_publication_contract.ExtendedPublicationContract.test_h03_21_drift_before_and_after_effect) ... ok
ORACLE test_h03_21_drift_before_and_after_effect PASS entered 1 denied 0 relative_write 2
test_h03_22_parent_and_final_directory_substitution (test_engineering_publication_contract.ExtendedPublicationContract.test_h03_22_parent_and_final_directory_substitution) ... ok
ORACLE test_h03_22_parent_and_final_directory_substitution PASS entered 1 denied 0 relative_write 2
test_h03_23_failure_after_effect_retains_output_and_no_replay (test_engineering_publication_contract.ExtendedPublicationContract.test_h03_23_failure_after_effect_retains_output_and_no_replay) ... ok
ORACLE test_h03_23_failure_after_effect_retains_output_and_no_replay PASS entered 1 denied 0 relative_write 1
test_h03_24_scope_mismatch_platform_refusal_and_replay (test_engineering_publication_contract.ExtendedPublicationContract.test_h03_24_scope_mismatch_platform_refusal_and_replay) ... ok
ORACLE test_h03_24_scope_mismatch_platform_refusal_and_replay PASS entered 1 denied 0 relative_write 1
test_h07_01_coherent_manifest_without_receipt_rejected (test_artifact_provenance.ProvenanceTests.test_h07_01_coherent_manifest_without_receipt_rejected) ... ok
ORACLE test_h07_01_coherent_manifest_without_receipt_rejected PASS entered 1 denied 0 relative_write 2
test_h07_02_cross_mission_execution_action_and_checkpoint_identity (test_artifact_provenance.ProvenanceTests.test_h07_02_cross_mission_execution_action_and_checkpoint_identity) ... ok
ORACLE test_h07_02_cross_mission_execution_action_and_checkpoint_identity PASS entered 1 denied 0 relative_write 5
test_h07_03_role_path_size_hash_summary_and_file_identity (test_artifact_provenance.ProvenanceTests.test_h07_03_role_path_size_hash_summary_and_file_identity) ... ok
ORACLE test_h07_03_role_path_size_hash_summary_and_file_identity PASS entered 1 denied 0 relative_write 3
test_h07_04_failed_and_uncertain_diagnostic_only (test_artifact_provenance.ProvenanceTests.test_h07_04_failed_and_uncertain_diagnostic_only) ... ok
ORACLE test_h07_04_failed_and_uncertain_diagnostic_only PASS entered 1 denied 0 relative_write 5
test_h07_05_live_capture_crash_pre_finalize_and_preexisting (test_artifact_provenance.ProvenanceTests.test_h07_05_live_capture_crash_pre_finalize_and_preexisting) ... ok
ORACLE test_h07_05_live_capture_crash_pre_finalize_and_preexisting PASS entered 1 denied 0 relative_write 3
test_h07_06_partial_restore_and_unattributed_file (test_artifact_provenance.ProvenanceTests.test_h07_06_partial_restore_and_unattributed_file) ... ok
ORACLE test_h07_06_partial_restore_and_unattributed_file PASS entered 1 denied 0 relative_write 5
test_h07_07_legacy_terminal_and_anchor_inconsistent (test_artifact_provenance.ProvenanceTests.test_h07_07_legacy_terminal_and_anchor_inconsistent) ... ok
ORACLE test_h07_07_legacy_terminal_and_anchor_inconsistent PASS entered 1 denied 0 relative_write 3
test_h07_08_positive_consume_inspect_review_report_and_download (test_artifact_provenance.ProvenanceTests.test_h07_08_positive_consume_inspect_review_report_and_download) ... ok
ORACLE test_h07_08_positive_consume_inspect_review_report_and_download PASS entered 1 denied 0 relative_write 9
test_h07_09_forged_review_finish_lab_and_inspect_no_effect (test_artifact_provenance.ProvenanceTests.test_h07_09_forged_review_finish_lab_and_inspect_no_effect) ... ok
ORACLE test_h07_09_forged_review_finish_lab_and_inspect_no_effect PASS entered 1 denied 0 relative_write 3
test_h07_10_commit_rollback_no_receipt_crossref_gate_preserved (test_artifact_provenance.ProvenanceTests.test_h07_10_commit_rollback_no_receipt_crossref_gate_preserved) ... ok
ORACLE test_h07_10_commit_rollback_no_receipt_crossref_gate_preserved PASS entered 1 denied 0 relative_write 3
test_h07_11_unconfirmed_success_and_review_not_in_context (test_artifact_provenance.ProvenanceTests.test_h07_11_unconfirmed_success_and_review_not_in_context) ... ok
ORACLE test_h07_11_unconfirmed_success_and_review_not_in_context PASS entered 1 denied 0 relative_write 2
test_h07_12_arbitrary_kind_and_event_payload_never_projected (test_artifact_provenance.ProvenanceTests.test_h07_12_arbitrary_kind_and_event_payload_never_projected) ... ok
ORACLE test_h07_12_arbitrary_kind_and_event_payload_never_projected PASS entered 1 denied 0 relative_write 1
test_h07_13_report_invalid_absent_or_dependency_missing_consistent (test_artifact_provenance.ProvenanceTests.test_h07_13_report_invalid_absent_or_dependency_missing_consistent) ... ok
ORACLE test_h07_13_report_invalid_absent_or_dependency_missing_consistent PASS entered 1 denied 0 relative_write 5
test_h07_14_valid_report_independent_of_legacy_diagnostic (test_artifact_provenance.ProvenanceTests.test_h07_14_valid_report_independent_of_legacy_diagnostic) ... ok
ORACLE test_h07_14_valid_report_independent_of_legacy_diagnostic PASS entered 1 denied 0 relative_write 6
test_h07_15_qualified_context_and_public_start_pause (test_artifact_provenance.ProvenanceTests.test_h07_15_qualified_context_and_public_start_pause) ... ok
ORACLE test_h07_15_qualified_context_and_public_start_pause PASS entered 1 denied 0 relative_write 6
test_h07_p01_exact_publication_receipt_and_consumer (test_artifact_provenance.ProvenanceTests.test_h07_p01_exact_publication_receipt_and_consumer) ... ok
ORACLE test_h07_p01_exact_publication_receipt_and_consumer PASS entered 1 denied 0 relative_write 4
test_h07_p02_uncertain_publication_and_crash_no_receipt (test_artifact_provenance.ProvenanceTests.test_h07_p02_uncertain_publication_and_crash_no_receipt) ... ok
ORACLE test_h07_p02_uncertain_publication_and_crash_no_receipt PASS entered 1 denied 0 relative_write 7
test_h07_p03_stop_before_and_after_possible_publication_no_receipt (test_artifact_provenance.ProvenanceTests.test_h07_p03_stop_before_and_after_possible_publication_no_receipt) ... ok
ORACLE test_h07_p03_stop_before_and_after_possible_publication_no_receipt PASS entered 1 denied 0 relative_write 7

----------------------------------------------------------------------
Ran 43 tests in 27.376s

OK
METHODS 43 PASS 43 FAIL 0 ERROR 0 SKIP 0
BODIES_ENTERED 43 ['test_common_source_reader_verifies_digest', 'test_published_bytes_and_receipt_match', 'test_reader_refusal_has_no_publication', 'test_size_limit_has_no_publication', 'test_h03_05_parent_substitution_uses_pinned_directory', 'test_h03_06_windows_parent_reparse_refused', 'test_h03_07_windows_leaf_wrong_final_path_refused', 'test_h03_08_same_windows_handle_no_reopen', 'test_h03_09_identity_and_ctime_drift_denied_publication', 'test_h03_10_hardlink_nonregular_denied', 'test_h03_11_growth_aggregate_bounds', 'test_h03_12_second_file_refusal_no_partial_final', 'test_h03_13_fdopen_failure_single_close_posix', 'test_h03_14_windows_parent_release_if_fdopen_fails', 'test_h03_15_h07_identity_and_ctime_preserved', 'test_h03_16_verified_staging_rekeys_capture', 'test_h03_16b_raw_rename_still_unattributed', 'test_h03_17_restricted_simulate_deny_before_effect', 'test_h03_18_competing_target_not_replaced', 'test_h03_19_uncaptured_extra_missing_and_empty_dir', 'test_h03_20_same_byte_replacement_inode_denied', 'test_h03_21_drift_before_and_after_effect', 'test_h03_22_parent_and_final_directory_substitution', 'test_h03_23_failure_after_effect_retains_output_and_no_replay', 'test_h03_24_scope_mismatch_platform_refusal_and_replay', 'test_h07_01_coherent_manifest_without_receipt_rejected', 'test_h07_02_cross_mission_execution_action_and_checkpoint_identity', 'test_h07_03_role_path_size_hash_summary_and_file_identity', 'test_h07_04_failed_and_uncertain_diagnostic_only', 'test_h07_05_live_capture_crash_pre_finalize_and_preexisting', 'test_h07_06_partial_restore_and_unattributed_file', 'test_h07_07_legacy_terminal_and_anchor_inconsistent', 'test_h07_08_positive_consume_inspect_review_report_and_download', 'test_h07_09_forged_review_finish_lab_and_inspect_no_effect', 'test_h07_10_commit_rollback_no_receipt_crossref_gate_preserved', 'test_h07_11_unconfirmed_success_and_review_not_in_context', 'test_h07_12_arbitrary_kind_and_event_payload_never_projected', 'test_h07_13_report_invalid_absent_or_dependency_missing_consistent', 'test_h07_14_valid_report_independent_of_legacy_diagnostic', 'test_h07_15_qualified_context_and_public_start_pause', 'test_h07_p01_exact_publication_receipt_and_consumer', 'test_h07_p02_uncertain_publication_and_crash_no_receipt', 'test_h07_p03_stop_before_and_after_possible_publication_no_receipt']
FORBIDDEN_AUDIT_ATTEMPTS 0 []
EXACT_CALL_CONTEXT_CLEARED True
PRIVATE_TMP_REMAINING 0
H03_H07_SCOPED PASS
```

### C3 actual log (exit0)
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
COLLECTED 10
test_c3_t01_idle_config_status_and_order (test_nz252_operator_mutations.C3OperatorMutation.test_c3_t01_idle_config_status_and_order) ... ok
ORACLE test_c3_t01_idle_config_status_and_order PASS entered 1 denied 0 relative_write 0
test_c3_t02_idle_upload_bytes_exclusive_and_limits (test_nz252_operator_mutations.C3OperatorMutation.test_c3_t02_idle_upload_bytes_exclusive_and_limits) ... ok
ORACLE test_c3_t02_idle_upload_bytes_exclusive_and_limits PASS entered 1 denied 0 relative_write 3
test_c3_t03_offline_valid_edit_and_input_constraints (test_nz252_operator_mutations.C3OperatorMutation.test_c3_t03_offline_valid_edit_and_input_constraints) ... ok
ORACLE test_c3_t03_offline_valid_edit_and_input_constraints PASS entered 1 denied 0 relative_write 0
test_c3_t04_latch_marker_and_persistent_stop_refuse_zero_target_mutation (test_nz252_operator_mutations.C3OperatorMutation.test_c3_t04_latch_marker_and_persistent_stop_refuse_zero_target_mutation) ... ok
ORACLE test_c3_t04_latch_marker_and_persistent_stop_refuse_zero_target_mutation PASS entered 1 denied 0 relative_write 0
test_c3_t05_other_activity_and_legacy_running_checkpoint_deny (test_nz252_operator_mutations.C3OperatorMutation.test_c3_t05_other_activity_and_legacy_running_checkpoint_deny) ... ok
ORACLE test_c3_t05_other_activity_and_legacy_running_checkpoint_deny PASS entered 1 denied 0 relative_write 0
test_c3_t06_target_active_waiting_and_grant_change_unchanged (test_nz252_operator_mutations.C3OperatorMutation.test_c3_t06_target_active_waiting_and_grant_change_unchanged) ... ok
ORACLE test_c3_t06_target_active_waiting_and_grant_change_unchanged PASS entered 1 denied 0 relative_write 0
test_c3_t07_four_http_callers_busy_and_unauthenticated_no_effect (test_nz252_operator_mutations.C3OperatorMutation.test_c3_t07_four_http_callers_busy_and_unauthenticated_no_effect) ... ok
ORACLE test_c3_t07_four_http_callers_busy_and_unauthenticated_no_effect PASS entered 1 denied 0 relative_write 0
test_c3_t08_nasa_positive_exact_local_snapshot_single_operator_session (test_nz252_operator_mutations.C3OperatorMutation.test_c3_t08_nasa_positive_exact_local_snapshot_single_operator_session) ... ok
ORACLE test_c3_t08_nasa_positive_exact_local_snapshot_single_operator_session PASS entered 1 denied 0 relative_write 4
test_c3_t09_admitted_errors_release_owner_and_keep_orphan_unconfirmed (test_nz252_operator_mutations.C3OperatorMutation.test_c3_t09_admitted_errors_release_owner_and_keep_orphan_unconfirmed) ... ok
ORACLE test_c3_t09_admitted_errors_release_owner_and_keep_orphan_unconfirmed PASS entered 1 denied 0 relative_write 1
test_c3_t10_concurrent_stop_lock_order_and_inflight_no_rollback (test_nz252_operator_mutations.C3OperatorMutation.test_c3_t10_concurrent_stop_lock_order_and_inflight_no_rollback) ... C3_STOP_LATCH_NS 100778 persistence_after_lock_release PERSISTENCE_RECORDED
ok
ORACLE test_c3_t10_concurrent_stop_lock_order_and_inflight_no_rollback PASS entered 1 denied 0 relative_write 1

----------------------------------------------------------------------
Ran 10 tests in 3.896s

OK
METHODS 10 PASS 10 FAIL 0 ERROR 0 SKIP 0
BODIES_ENTERED 10 ['test_c3_t01_idle_config_status_and_order', 'test_c3_t02_idle_upload_bytes_exclusive_and_limits', 'test_c3_t03_offline_valid_edit_and_input_constraints', 'test_c3_t04_latch_marker_and_persistent_stop_refuse_zero_target_mutation', 'test_c3_t05_other_activity_and_legacy_running_checkpoint_deny', 'test_c3_t06_target_active_waiting_and_grant_change_unchanged', 'test_c3_t07_four_http_callers_busy_and_unauthenticated_no_effect', 'test_c3_t08_nasa_positive_exact_local_snapshot_single_operator_session', 'test_c3_t09_admitted_errors_release_owner_and_keep_orphan_unconfirmed', 'test_c3_t10_concurrent_stop_lock_order_and_inflight_no_rollback']
FORBIDDEN_AUDIT_ATTEMPTS 0 []
EXACT_CALL_CONTEXT_CLEARED True
PRIVATE_TMP_REMAINING 0
C3_SCOPED PASS
```

### INT Python actual log (exit0)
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
test_int01_paired_projection (test_hardening_integration.HardeningIntegration.test_int01_paired_projection) ... ok
ORACLE test_int01_paired_projection PASS entered 1 denied 0 relative_write 1
test_int03_stop_before_dispatch (test_hardening_integration.HardeningIntegration.test_int03_stop_before_dispatch) ... ok
ORACLE test_int03_stop_before_dispatch PASS entered 1 denied 0 relative_write 0
test_int04_stop_in_callback (test_hardening_integration.HardeningIntegration.test_int04_stop_in_callback) ... ok
ORACLE test_int04_stop_in_callback PASS entered 1 denied 0 relative_write 1
test_int05_binding_limits (test_hardening_integration.HardeningIntegration.test_int05_binding_limits) ... ok
ORACLE test_int05_binding_limits PASS entered 1 denied 0 relative_write 1
test_int06_one_anchor_two_namespaces (test_hardening_integration.HardeningIntegration.test_int06_one_anchor_two_namespaces) ... ok
ORACLE test_int06_one_anchor_two_namespaces PASS entered 1 denied 0 relative_write 4
test_int07_hold_after_reload (test_hardening_integration.HardeningIntegration.test_int07_hold_after_reload) ... ok
ORACLE test_int07_hold_after_reload PASS entered 1 denied 0 relative_write 5
test_int08_shared_reader_capture (test_hardening_integration.HardeningIntegration.test_int08_shared_reader_capture) ... ok
ORACLE test_int08_shared_reader_capture PASS entered 1 denied 0 relative_write 4

----------------------------------------------------------------------
Ran 7 tests in 6.666s

OK
METHODS 7 PASS 7 FAIL 0 ERROR 0 SKIP 0
BODIES_ENTERED 7 ['test_int01_paired_projection', 'test_int03_stop_before_dispatch', 'test_int04_stop_in_callback', 'test_int05_binding_limits', 'test_int06_one_anchor_two_namespaces', 'test_int07_hold_after_reload', 'test_int08_shared_reader_capture']
FORBIDDEN_AUDIT_ATTEMPTS 0 []
EXACT_CALL_CONTEXT_CLEARED True
PRIVATE_TMP_REMAINING 0
INT04_CALLBACK_ONCE_ORIGINAL_ASSERTION PASS
```

### Node preflight and actual INT02 log (exit0)
```text
v24.24.0
564f3d4289b0ce68b048c6ec3555e7b37154ff4419409c7f1319ab211609d9cd  /opt/codex/runtimes/codex-primary-runtime/dependencies/node/bin/node
UI_SYNTAX_EXIT=0
INT02_SYNTAX_EXIT=0
INT02 PASS
NODE_FORBIDDEN_ATTEMPTS 0 []
```

### Original Q04 log (exit1)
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
COLLECTED 1
test_q04_mutating_callers_locked_then_configure_edit_attach_start_resume (test_nz242_changed_read_callers.ChangedReadCallers.test_q04_mutating_callers_locked_then_configure_edit_attach_start_resume) ... ERROR
ORACLE test_q04_mutating_callers_locked_then_configure_edit_attach_start_resume ERROR entered 1 denied 3 relative_write 0

======================================================================
ERROR: test_q04_mutating_callers_locked_then_configure_edit_attach_start_resume (test_nz242_changed_read_callers.ChangedReadCallers.test_q04_mutating_callers_locked_then_configure_edit_attach_start_resume)
----------------------------------------------------------------------
Traceback (most recent call last):
  File "/tmp/nz254.VZyHSW/source/tests/test_nz242_changed_read_callers.py", line 144, in test_q04_mutating_callers_locked_then_configure_edit_attach_start_resume
    c.deny(call)
    ~~~~~~^^^^^^
  File "/tmp/nz254.VZyHSW/source/tests/test_classic_artifact_provenance.py", line 87, in deny
    with self.assertRaises((sc.SecurityDenied,ValueError,KeyError,OSError)):fn()
                                                                            ~~^^
  File "/tmp/nz254.VZyHSW/source/tests/test_nz242_changed_read_callers.py", line 138, in <lambda>
    for call in (lambda:c.e.configure_mission(c.mid,'eco',20,False),
                        ~~~~~~~~~~~~~~~~~~~~~^^^^^^^^^^^^^^^^^^^^^^
  File "/tmp/nz254.VZyHSW/source/engine.py", line 884, in configure_mission
    return _operator_classic_configuration(mutate)
  File "/tmp/nz254.VZyHSW/source/engine.py", line 691, in _operator_classic_configuration
    return authority.operator_configuration(guarded)
           ~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~^^^^^^^^^
  File "/tmp/nz254.VZyHSW/source/execution_authority.py", line 762, in operator_configuration
    with operator_session(set(),set(),1,0) as session:
         ~~~~~~~~~~~~~~~~^^^^^^^^^^^^^^^^^
  File "/usr/lib/python3.13/contextlib.py", line 141, in __enter__
    return next(self.gen)
  File "/tmp/nz254.VZyHSW/source/execution_authority.py", line 688, in operator_session
    with engine.conn() as db:
         ~~~~~~~~~~~^^
  File "/usr/lib/python3.13/contextlib.py", line 141, in __enter__
    return next(self.gen)
  File "/tmp/nz254.VZyHSW/source/engine.py", line 26, in conn
    c=connect(workspace_data()/'studio.sqlite', timeout=20)
  File "/tmp/nz254.VZyHSW/source/security_state.py", line 167, in connect
    db.execute('BEGIN IMMEDIATE')
    ~~~~~~~~~~^^^^^^^^^^^^^^^^^^^
  File "/tmp/nz254.VZyHSW/source/security_state.py", line 110, in execute
    cursor=super().execute(sql,parameters)
sqlite3.OperationalError: database is locked

----------------------------------------------------------------------
Ran 1 test in 20.181s

FAILED (errors=1)
METHODS 1 PASS 0 FAIL 0 ERROR 1 SKIP 0
BODIES_ENTERED 1 ['test_q04_mutating_callers_locked_then_configure_edit_attach_start_resume']
FORBIDDEN_AUDIT_ATTEMPTS 3 [('test_q04_mutating_callers_locked_then_configure_edit_attach_start_resume', 'unbound_relative_open'), ('test_q04_mutating_callers_locked_then_configure_edit_attach_start_resume', 'unbound_relative_open'), ('test_q04_mutating_callers_locked_then_configure_edit_attach_start_resume', 'unbound_relative_open')]
EXACT_CALL_CONTEXT_CLEARED True
PRIVATE_TMP_REMAINING 0
Q04_SCOPED NOT_QUALIFIED
```

### Q04 diagnostic actual log (exit0)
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
COLLECTED 1
test_locked_denials_and_post_release (q04_diagnostic.Q04Diagnostic.test_locked_denials_and_post_release) ... RAW_SQLITE_BUSY configure 102180639
RAW_SQLITE_BUSY edit 102476186
RAW_SQLITE_BUSY upload 103381234
ok
ORACLE test_locked_denials_and_post_release PASS entered 1 denied 0 relative_write 1

----------------------------------------------------------------------
Ran 1 test in 0.934s

OK
METHODS 1 PASS 1 FAIL 0 ERROR 0 SKIP 0
BODIES_ENTERED 1 ['test_locked_denials_and_post_release']
FORBIDDEN_AUDIT_ATTEMPTS 0 []
EXACT_CALL_CONTEXT_CLEARED True
PRIVATE_TMP_REMAINING 0
Q04_DIAGNOSTIC_ONLY PASS
```

## Reproduction

Stage exact source inputs in manifest, use separate private UNIX directories,
sanitized env (env -i PATH=/usr/bin:/bin LC_ALL=C.UTF-8 HOME="$PRIVATE"
TMPDIR="$PRIVATE" /usr/bin/python3 -I -S -B <runner>) from staged source cwd.
Use exact NZ250 report code block as runner_h03.py and exact NZ252 report
code block as runner_c3.py, no changed guard. INT original harness as above.
Node generate exact preload using original --emit-node-guard; use absolute
Node binary from evidence, --permission --allow-fs-read="$SOURCE"
--allow-fs-read="$BASE/node-guard.js" --require "$BASE/node-guard.js"
tests/test_hardening_integration_ui.js. No browser, network or filesystem
write allowance for Node.

Original Q04 selector-only guard generated from unmodified NZ214 harness by
the following exact transformations (no change to audit policy):
```text
import test_hardening_integration as test -> import test_nz242_changed_read_callers as test
str(work/"tests/test_hardening_integration.py") -> str(work/"tests/test_nz242_changed_read_callers.py")
frame.f_code.co_name.startswith("test_int") -> frame.f_code.co_name=="test_q04_mutating_callers_locked_then_configure_edit_attach_start_resume"
suite=unittest.defaultTestLoader.loadTestsFromTestCase(test.HardeningIntegration) -> suite=unittest.TestSuite([test.ChangedReadCallers('test_q04_mutating_callers_locked_then_configure_edit_attach_start_resume')])
suite.countTestCases()!=7 -> suite.countTestCases()!=1
len(entered)==7 and len(set(entered))==7 -> len(entered)==1 and len(set(entered))==1
INT04_CALLBACK_ONCE_ORIGINAL_ASSERTION footer replaced by print("Q04_SCOPED", "PASS" if result.wasSuccessful() and not blocked else "NOT_QUALIFIED")
```

Diagnostic fixture (ephemeral, no repository source modification; do not
count as original Q04 pass):
```python
"""NZ254 diagnostic only; not a replacement or edit of original Q04."""
import base64
from contextlib import closing
import sqlite3
import time
import unittest
from unittest.mock import patch
import security_state as state
import execution_authority as auth
import safe_artifacts as safe
import test_nz242_changed_read_callers as original

class Q04Diagnostic(unittest.TestCase):
    def fixture(self):
        harness=original.ChangedReadCallers()
        self.addCleanup(harness.doCleanups)
        return harness.fixture()

    def test_locked_denials_and_post_release(self):
        c=self.fixture();a,b=c.m['tasks']
        c.m['status']='approval';a['status']='pending'
        b.update(provider='python',status='pending',params={});c.e.save(c.m)
        path=c.base/'studio.sqlite';before=c.e.get(c.mid)
        anchor=state.anchor_path(path)
        disk=(path.read_bytes(),anchor.read_bytes())
        self.assertIsNone(auth.control().activity())
        self.assertFalse((c.root/'datasets').exists())
        params={'synthetic':1}
        encoded=base64.b64encode(b'a,b\n1,2').decode()
        # First original Q04 already observed actual default 20s SQLite busy.
        # For this distinct diagnostic only use a short real SQLite busy timeout
        # while the same private EXCLUSIVE lock is held, not a mock denial.
        connect=state.connect
        def bounded(*args,**kwargs):
            kwargs['timeout']=0.1
            return connect(*args,**kwargs)
        with patch.object(c.stubs['research_tools'],'validate_wind',create=True,return_value=params) as validate, \
             patch.object(c.e.threading,'Thread') as thread:
            with closing(sqlite3.connect(path.as_uri()+'?mode=rw',uri=True,timeout=0,isolation_level=None)) as db:
                db.execute('BEGIN EXCLUSIVE')
                try:
                    with patch.object(state,'connect',side_effect=bounded), \
                         patch.object(c.e,'workspace',side_effect=AssertionError('locked workspace')) as workspace, \
                         patch.object(safe,'write_snapshot',side_effect=AssertionError('locked write')) as write:
                        for name,call in (('configure',lambda:c.e.configure_mission(c.mid,'eco',20,False)),
                                          ('edit',lambda:c.e.edit_task(c.mid,'b',params)),
                                          ('upload',lambda:c.e.upload_dataset(c.mid,'fixture.csv',encoded))):
                            started=time.monotonic_ns()
                            with self.assertRaises(sqlite3.OperationalError) as caught:call()
                            self.assertEqual(caught.exception.sqlite_errorcode,sqlite3.SQLITE_BUSY)
                            print('RAW_SQLITE_BUSY',name,time.monotonic_ns()-started,flush=True)
                        # Retain exact original SecurityDenied/... oracle for the
                        # unaffected start/retry/resume call sites.
                        for call in (lambda:c.e.start(c.mid),lambda:c.e.start(c.mid,retry=True),
                                     lambda:c.e.start(c.mid,resume=True)):c.deny(call)
                        workspace.assert_not_called();write.assert_not_called()
                        thread.assert_not_called();validate.assert_not_called()
                finally:db.rollback()
            self.assertEqual(c.e.get(c.mid),before)
            self.assertEqual((path.read_bytes(),anchor.read_bytes()),disk)
            self.assertIsNone(auth.control().activity())
            self.assertFalse((c.root/'datasets').exists())
            configured=c.e.configure_mission(c.mid,'eco',20,False)
            self.assertEqual(configured['profile'],'eco')
            edited=c.e.edit_task(c.mid,'b',params)
            self.assertEqual(edited['tasks'][1]['params'],params)
            attached=c.e.upload_dataset(c.mid,'fixture.csv',encoded)
            self.assertIn('fixture.csv',attached['datasets'])
            self.assertEqual((c.root/'datasets/fixture.csv').read_bytes(),b'a,b\n1,2')
            try:
                started=c.e.start(c.mid)
                self.assertEqual(started['status'],'running')
                self.assertEqual(c.e.get(c.mid)['status'],'running')
                thread.assert_called_once()
                c.e.ACTIVE.discard(c.mid)
                waiting=c.e.get(c.mid);waiting['status']='waiting';c.e.save(waiting)
                resumed=c.e.start(c.mid,resume=True)
                self.assertEqual(resumed['status'],'running')
                self.assertEqual(c.e.get(c.mid)['status'],'running')
                self.assertEqual(thread.call_count,2)
            finally:c.e.ACTIVE.discard(c.mid)
```
Diagnostic runner changes to Q04 selector only:
```text
import test_nz242_changed_read_callers as test -> import q04_diagnostic as test
str(work/"tests/test_nz242_changed_read_callers.py") -> str(work/"q04_diagnostic.py")
frame.f_code.co_name=="test_q04_mutating_callers_locked_then_configure_edit_attach_start_resume" -> frame.f_code.co_name=="test_locked_denials_and_post_release"
test.ChangedReadCallers('test_q04_mutating_callers_locked_then_configure_edit_attach_start_resume') -> test.Q04Diagnostic('test_locked_denials_and_post_release')
"Q04_SCOPED" -> "Q04_DIAGNOSTIC_ONLY"
```

Candidate for review, not qualified full integrated gate. Native no-replace,
Restricted, bounded STOP persistence, R3B and all physical/runtime qualification
remain HOLD/denied. No main merge or deployment authorized.
