# NZ255 — close NZ254-Q04-F01 operator admission DB busy

**GO_CANDIDATE_Q04_CLOSED_SYNTHETIC_SCOPED / HOLD_PHYSICAL_STOP_PERSISTENCE.**
Exact sole parent `dd4906d2aaf2fb47b0063d4474aed13d3866839d`, tree
`126e8a8226876dde9890f9c0ecae7ff8d3fba2cf`, candidate
candidate/nz255-operator-admission-busy. Only execution_authority.py,
security_state.py, new focused test and this report. Exact prior engine.py,
app.py, Q04, C3, H03/H07 donor sources/tests/acceptances and generic engine.conn
remain unchanged. No R3B, main, CI, provider, PC, native, M130, release/deploy.

## Root and precise correction

NZ254 original Q04 first configure_mission under private EXCLUSIVE lock raised
raw SQLite OperationalError database is locked after 20.181s. Old path:
engine.py:884,691 → execution_authority.py:762,688 → engine.conn:26 default
20s → security_state.connect:167 → HostConnection.execute:110 BEGIN IMMEDIATE.
Original c.deny accepted SecurityDenied/ValueError/KeyError/OSError, not that
raw SQLite error. 3 unbound-relative audit denials were reported in that failed
campaign, not shown to be successful effects. Prior separate diagnostic
found no target effect but was not original Q04 qualification.

- New security_state.operator_admission (L210+) uses the same canonical
  storage_paths.workspace_data/studio.sqlite as authority.control; engine.conn
  itself and generic connect callers are untouched in behavior. For an existing
  file open must_exist (rw, never implicit recreate), retain exact anchored
  validation preflight and first real BEGIN IMMEDIATE. No DDL or grant between
  those writer acquisitions; create the same missions table only inside the
  second acquired/validated transaction, PRAGMA foreign_keys ON before it.
  Genuine missing store can still initialize using existing schema installation
  rules; creation of an empty DB may already be an effect, so busy on this
  first-use route is **not** translated into existing-store no-admission refusal.
  Missing DB with existing anchor, symlink, invalid or corrupt anchor still
  refuse; no reset/adoption/migration.
- L105–145: actual super().execute(BEGIN IMMEDIATE) only, explicit operator
  entry and 100ms SQLite busy_timeout. Catch only sqlite3.OperationalError
  with positive integer SQLite error code primary family BUSY or LOCKED
  (including extended codes), only if known-existing mode, no open transaction
  and no checked anchor snapshot. Fixed SecurityDenied('operator_admission_busy').
  No matching localized message (message-only error denied classification),
  no blanket try/except across connection, validation, DDL, grants, commit,
  callback or cleanup. After each successful reservation immediately restore
  normal 20s busy timeout *before* existing validate / DDL / grant / commit.
  Rollback/close errors can propagate; other generic execute/connect paths
  retain existing behavior. SQLite connection open itself isn't translated:
  no certainty of no effects. Busy refusal means writer reservation did not
  grant operator/dispatch, not proof of intact storage or physical no effect
  in SQLite recovery; anchor integrity must still qualify on a later explicitly
  requested operation, never infer from busy status.
- execution_authority.operator_session L676–714 takes existing LAUNCH_GATE,
  checks STOP again after acquiring it, enters scoped writer transaction,
  checks STOP before grant, then unchanged install_for_mission, activity busy
  scan, grant/acquire, commit and _OPERATOR_OWNERS semantics. No engine.LOCK
  order change: C3 callback remains existing operator_mutation gate then LOCK
  then checkpoint DB. Cleanup continues through original engine.conn() with
  20s timeout and original release/interrupt/discard. No auto retry, no
  ownership override. If callback, write_anchor, grant/commit, or cleanup
  fails, do not report typed pre-admission busy; preserve original error and
  reconciliation semantics (including retained owner or anchor mismatch).
- The SQLite 100ms busy policy applies only to actual two acquisition waits;
  no hard wall bound on LAUNCH_GATE, connection, validation, scheduling, kernel
  I/O, fsync, commit, callback, cleanup or emergency STOP persistence. Fast
  latch independent, no physical rollback claim. Not a new native route.

## Scoped final qualification

Python 3.13.5 Linux private temp. Verified exact source blob identities and
compile preflight. Existing NZ214 strict descriptor/audit policy unchanged,
successful private descriptor open/exclusive/link/replace/unlink positive
and 13 expected independent negative controls per campaign. Actual anchored
SQLite and busy locks, exact Q04 body unmodified, existing C3 and STOP fixtures,
strict no credential/live socket/provider/native/process/PC effects.
No historical rerun H03/H07/Node.

| Group | Entered | PASS | FAIL | ERROR | SKIP | Exit | Time |
|---|---:|---:|---:|---:|---:|---:|---:|
| Original NZ242 Q04 unchanged | 1 | 1 | 0 | 0 | 0 | 0 | 0.995s |
| Focused A01–A08 plus 2 exact historical operator bodies | 10 | 10 | 0 | 0 | 0 | 0 | 3.309s |
| C3 T01–T10 unchanged | 10 | 10 | 0 | 0 | 0 | 0 | 3.885s |
| H02 08–11 + INT03/04 unchanged | 6 | 6 | 0 | 0 | 0 | 0 | 0.897s |

27 distinct Python bodies entered once in this candidate campaign, zero
unintended/forbidden audit attempts in every group, 41/41 pre/post SHA256
(37 exact product/test inputs + 4 ephemeral runners), all temporary fixture
roots empty. No first test error and no retry/delta after campaign. This
closes the NZ254 original Q04 ERROR on the candidate: all remaining original
assertions now reached (three direct locked mutations and start/retry/resume
refused before workspace/write/validator/worker, after release configure,
edit, exact upload, start/resume admitted checkpoint). INT04 original exact
one callback assertion PASS. Not a re-qualification of all unrelated old
campaigns or full native/physical product.

A01 actual EXCLUSIVE held DB, 3 direct calls fixed typed busy and 4 actual
authenticated HTTP callers 400/refusal, zero target file/metadata/DB/anchor
changes, no owner, no workspace/write/NASA source access. Actual short
preflight 101.722–102.639ms across 7, no fixture timeout change.
A02 actual first admission BEGIN after successful preflight, injected competing
private SQLite EXCLUSIVE transaction at exact connection handoff, typed busy,
110.388ms, no effects/callback/owner change.
A03 error code classifier LOCKED/extended-family synthetic, no message-only or
IOERR/CORRUPT/CANTOPEN promotion; actual invalid anchor refused and synthetic
BUSY *during validation after reservation* propagated unnormalized.
A04 first-use file created, real contention after preflight remains raw BUSY
(no fake zero-file claim, no missions table/anchor/grant); distinct absent
directory store legitimate create/admit/cleanup.
A05 actual anchor write followed by injected BUSY before SQLite commit:
raw exception, DB unchanged and advanced anchor forces reconciliation,
no callback or replay. A06 actual committed grant/owner followed by injected
lost confirmation SQLITE_BUSY: raw exception, owner retained, next admission
activity_busy, no callback. A07 callback error and generic cleanup error
propagate raw, normal released owner or retained failed-cleanup owner;
no auto replay. A08 both acquisitions observe restored 20000ms, checked
transaction, normal generic cleanup used exactly once, ordinary conn
remains 20s.

Direct historical operator methods from tests/test_execution_dispatch.py
(recovery_cannot_clear_idle_leaf_of_live_operator_session and
emergency_stop_is_model_independent_and_latched) are compiled exact AST
method bodies in the trusted focused fixture, original assertions unchanged.
Their original full module imports broader effect/credential/storage ports;
no unsafe top-level import or live product effects. Actual existing C3
fixture supplies real anchored engine/authority with strict inert adapters;
tracked launch is only original synthetic in-memory callback. No new
or different authority is mocked. H02-08..11 are selected for latch, failure,
single-flight and in-flight cleanup semantics; INT03/04 exact for existing
dispatch STOP boundary. C3 10 exact and Q04 exact. No broad repeat of other
historical tests. Timing observations synthetic only.

## Actual logs and final inputs

```text
Python 3.13.5
=== focus exit=0 ===
COLLECTED 10
Ran 10 tests in 3.309s
METHODS 10 PASS 10 FAIL 0 ERROR 0 SKIP 0
FORBIDDEN_AUDIT_ATTEMPTS 0 []
PRIVATE_TMP_REMAINING 0
2714142614410de096734f46aea10f97abaff861f4a799a92162aa8d0f892de9  focus.log
=== c3 exit=0 ===
COLLECTED 10
Ran 10 tests in 3.885s
METHODS 10 PASS 10 FAIL 0 ERROR 0 SKIP 0
FORBIDDEN_AUDIT_ATTEMPTS 0 []
PRIVATE_TMP_REMAINING 0
e2488c4e096745740d6689460295a210393667af44b639fd7186607bcd817643  c3.log
=== q04 exit=0 ===
COLLECTED 1
Ran 1 test in 0.995s
METHODS 1 PASS 1 FAIL 0 ERROR 0 SKIP 0
FORBIDDEN_AUDIT_ATTEMPTS 0 []
PRIVATE_TMP_REMAINING 0
e1b891eb1c8e17b9941dce0ea82f5eea583f7098d5ff6b83c009b9f929919a5f  q04.log
=== stop exit=0 ===
COLLECTED 6
Ran 6 tests in 0.897s
METHODS 6 PASS 6 FAIL 0 ERROR 0 SKIP 0
FORBIDDEN_AUDIT_ATTEMPTS 0 []
PRIVATE_TMP_REMAINING 0
INT04_CALLBACK_ONCE_ORIGINAL_ASSERTION PASS
6acce5b15397af8aa4d237c3d3cb395880bee4b7ac6b9950f1d2e37394a2b02a  stop.log
5096e3a3307d8cbdd76049e04b1a3533a969070b42150a0fc28020b383702019  source/app.py
80da92ecba0f884a35c44545c11899eac5dd864e715bd3c95e48beeea4c55b88  source/autonomous_engine.py
6f53eb768e333846b31e1509c1a0c172b0d75023df543974c889e709380789ac  source/autonomous_tools.py
bb48ece50d55cb01dd6bae20ad1a7857311949914188c5080eb5fca9680b278e  source/capacity.py
cdb3e9f6fa9606bf286f63ae7efd16914bd0eae37f2241809ac58421bb9b13d2  source/cle_budget.py
28672229c869fa8e70410037c69075ee39efa90695d66339240d14143cbe9568  source/data_engine.py
d93e8c900ac1ac44ae4a8ed1affb24201f96b13b50c01f867cd76254cb136c54  source/engine.py
d04f665a3d5416cddd5c62a735bc2c3e6d2cfc555f22e4bab02f5cffa7c1f8cb  source/evidence_integrity.py
db15efbe72db935b171c8f43d2acb887dbd6b59e797ba14744f7ae8de8b7fa1b  source/execution_authority.py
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
05207f13cb3c6116cb35cde0347de05f4a5b6ba8cf856477badf04ad8905c848  source/runner_focus.py
aa1f8acaf07390987683a2f4fa49141d422ac6c796114e71eb55e51a586563df  source/runner_q04.py
30ba43fe2cc05e5ffca92457724000658b4c8eff419a26bd65ab6fcbf1e36a6f  source/runner_stop.py
bb7476c14c480d2ecc26483ddbebef81d9fd52e202bace66cf46eebd67cf968e  source/safe_artifacts.py
f90506262849ab034a79865ceef1704a750dddb4bdee69f549626a7241bf0608  source/secure_http.py
5ddbd139deee0669dab0a9f66c38046b5f2a5bf7b8d399471bcdf716b99e3411  source/security_control.py
f23ed0bfcfc6a00e1c05abcd16f7c7414b95151d0386d8a5799b53c337ecd299  source/security_state.py
e38d2d286f2072bf2f259a377040135ae4128a148133d7edae6fc9b93dc7914b  source/stop_signal.py
b5493d64c0763b064b46a7bdcd4a85cb823f000b19fdbaead214b3b3d8f75741  source/storage_paths.py
4aac65a195a5a57b574ae0ca30bf85570efaf66587efe6857cf485438a8eb503  source/tests/nz214_int_campaign.py
98b282f2ba99d64368b72996034f74b32df7df6cfb90621407179bda89afad5e  source/tests/test_artifact_provenance.py
e21599174f642a9c2577bf6bd981ed808490cd990ea16c0239383bc3acf8d74a  source/tests/test_classic_artifact_provenance.py
4e687e075f9754322303eb1e7be7d29f7eac14e0bc449d839d57f253878d98ff  source/tests/test_execution_dispatch.py
a423af4319ebaddfe6260764dfd02f5ba24a26f3d9d40de3af0d91abaf5425d8  source/tests/test_hardening_integration.py
32138d41996962ba96520b5e31bd219a77fb7163b64506ef238b9b466dd3b99b  source/tests/test_nz242_changed_read_callers.py
6fdff19887bfe2c97ecd6cee0ead5ec6926bd99cf76804ad8f4f350f3cc3de7c  source/tests/test_nz252_operator_mutations.py
85b7597e765ac6497bd9a5ab99305b058765177c1922b8c1f3a1381bdf2c9774  source/tests/test_nz255_operator_admission_busy.py
9cbfbdb048e2ba9af0f1f5886b21fe42337cc9e7cf795452a46a07848e6ef726  source/tests/test_operator_pairing.py
a0425b8073ab5dc4d994ad7cd1c5926c564de02b393934ed1f2d25d5efe20137  source/tests/test_secure_http_common_completeness.py
bc26e3ee1e5570ab6dc1ded3a6069c6f1c0ae441cd479d0162837d9fea13e448  source/tests/test_stop_admission.py
e77821f612da90743195d44b41ca5c8d3169dd019cd94bfaacc5af49771faa7e  source/tool_ecosystem.py
focus remaining=0
c3 remaining=0
q04 remaining=0
stop remaining=0

```

Q04 original actual log:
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
test_q04_mutating_callers_locked_then_configure_edit_attach_start_resume (test_nz242_changed_read_callers.ChangedReadCallers.test_q04_mutating_callers_locked_then_configure_edit_attach_start_resume) ... ok
ORACLE test_q04_mutating_callers_locked_then_configure_edit_attach_start_resume PASS entered 1 denied 0 relative_write 1

----------------------------------------------------------------------
Ran 1 test in 0.995s

OK
METHODS 1 PASS 1 FAIL 0 ERROR 0 SKIP 0
BODIES_ENTERED 1 ['test_q04_mutating_callers_locked_then_configure_edit_attach_start_resume']
FORBIDDEN_AUDIT_ATTEMPTS 0 []
EXACT_CALL_CONTEXT_CLEARED True
PRIVATE_TMP_REMAINING 0
Q04_ORIGINAL_SCOPED PASS
```

Focused operator actual log:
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
test_a01_actual_preflight_busy_three_and_http (test_nz255_operator_admission_busy.OperatorAdmissionBusy.test_a01_actual_preflight_busy_three_and_http) ... PRE_ADMISSION_PREFLIGHT_NS [102237634, 101895359, 102294458, 101721843, 102495719, 102639141, 102359994]
ok
ORACLE test_a01_actual_preflight_busy_three_and_http PASS entered 1 denied 0 relative_write 0
test_a02_actual_second_begin_busy_after_preflight (test_nz255_operator_admission_busy.OperatorAdmissionBusy.test_a02_actual_second_begin_busy_after_preflight) ... PRE_ADMISSION_SECOND_BEGIN_NS 110387742
ok
ORACLE test_a02_actual_second_begin_busy_after_preflight PASS entered 1 denied 0 relative_write 0
test_a03_error_codes_not_messages_and_anchor_validation (test_nz255_operator_admission_busy.OperatorAdmissionBusy.test_a03_error_codes_not_messages_and_anchor_validation) ... ok
ORACLE test_a03_error_codes_not_messages_and_anchor_validation PASS entered 1 denied 0 relative_write 0
test_a04_first_use_creation_is_not_existing_busy_no_effect (test_nz255_operator_admission_busy.OperatorAdmissionBusy.test_a04_first_use_creation_is_not_existing_busy_no_effect) ... ok
ORACLE test_a04_first_use_creation_is_not_existing_busy_no_effect PASS entered 1 denied 0 relative_write 0
test_a05_anchor_precommit_fault_never_normalized (test_nz255_operator_admission_busy.OperatorAdmissionBusy.test_a05_anchor_precommit_fault_never_normalized) ... ok
ORACLE test_a05_anchor_precommit_fault_never_normalized PASS entered 1 denied 0 relative_write 0
test_a06_post_commit_confirmation_loss_stays_uncertain (test_nz255_operator_admission_busy.OperatorAdmissionBusy.test_a06_post_commit_confirmation_loss_stays_uncertain) ... ok
ORACLE test_a06_post_commit_confirmation_loss_stays_uncertain PASS entered 1 denied 0 relative_write 0
test_a07_callback_and_cleanup_errors_not_admission_busy (test_nz255_operator_admission_busy.OperatorAdmissionBusy.test_a07_callback_and_cleanup_errors_not_admission_busy) ... ok
ORACLE test_a07_callback_and_cleanup_errors_not_admission_busy PASS entered 1 denied 0 relative_write 0
test_a08_idle_timeout_restored_and_cleanup_unchanged (test_nz255_operator_admission_busy.OperatorAdmissionBusy.test_a08_idle_timeout_restored_and_cleanup_unchanged) ... ok
ORACLE test_a08_idle_timeout_restored_and_cleanup_unchanged PASS entered 1 denied 0 relative_write 0
test_emergency_stop_is_model_independent_and_latched (test_nz255_operator_admission_busy.HistoricalOperator.test_emergency_stop_is_model_independent_and_latched) ... ok
ORACLE test_emergency_stop_is_model_independent_and_latched PASS entered 1 denied 0 relative_write 0
test_recovery_cannot_clear_idle_leaf_of_live_operator_session (test_nz255_operator_admission_busy.HistoricalOperator.test_recovery_cannot_clear_idle_leaf_of_live_operator_session) ... ok
ORACLE test_recovery_cannot_clear_idle_leaf_of_live_operator_session PASS entered 1 denied 0 relative_write 0

----------------------------------------------------------------------
Ran 10 tests in 3.309s

OK
METHODS 10 PASS 10 FAIL 0 ERROR 0 SKIP 0
BODIES_ENTERED 10 ['test_a01_actual_preflight_busy_three_and_http', 'test_a02_actual_second_begin_busy_after_preflight', 'test_a03_error_codes_not_messages_and_anchor_validation', 'test_a04_first_use_creation_is_not_existing_busy_no_effect', 'test_a05_anchor_precommit_fault_never_normalized', 'test_a06_post_commit_confirmation_loss_stays_uncertain', 'test_a07_callback_and_cleanup_errors_not_admission_busy', 'test_a08_idle_timeout_restored_and_cleanup_unchanged', 'test_emergency_stop_is_model_independent_and_latched', 'test_recovery_cannot_clear_idle_leaf_of_live_operator_session']
FORBIDDEN_AUDIT_ATTEMPTS 0 []
EXACT_CALL_CONTEXT_CLEARED True
PRIVATE_TMP_REMAINING 0
OPERATOR_ADMISSION_SCOPED PASS
```

C3 actual log:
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
test_c3_t10_concurrent_stop_lock_order_and_inflight_no_rollback (test_nz252_operator_mutations.C3OperatorMutation.test_c3_t10_concurrent_stop_lock_order_and_inflight_no_rollback) ... C3_STOP_LATCH_NS 39388 persistence_after_lock_release PERSISTENCE_RECORDED
ok
ORACLE test_c3_t10_concurrent_stop_lock_order_and_inflight_no_rollback PASS entered 1 denied 0 relative_write 1

----------------------------------------------------------------------
Ran 10 tests in 3.885s

OK
METHODS 10 PASS 10 FAIL 0 ERROR 0 SKIP 0
BODIES_ENTERED 10 ['test_c3_t01_idle_config_status_and_order', 'test_c3_t02_idle_upload_bytes_exclusive_and_limits', 'test_c3_t03_offline_valid_edit_and_input_constraints', 'test_c3_t04_latch_marker_and_persistent_stop_refuse_zero_target_mutation', 'test_c3_t05_other_activity_and_legacy_running_checkpoint_deny', 'test_c3_t06_target_active_waiting_and_grant_change_unchanged', 'test_c3_t07_four_http_callers_busy_and_unauthenticated_no_effect', 'test_c3_t08_nasa_positive_exact_local_snapshot_single_operator_session', 'test_c3_t09_admitted_errors_release_owner_and_keep_orphan_unconfirmed', 'test_c3_t10_concurrent_stop_lock_order_and_inflight_no_rollback']
FORBIDDEN_AUDIT_ATTEMPTS 0 []
EXACT_CALL_CONTEXT_CLEARED True
PRIVATE_TMP_REMAINING 0
C3_SCOPED PASS
```

STOP/INT actual log:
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
COLLECTED 6
test_h02_08_latch_does_not_wait_gate_storage_or_cancel (test_stop_admission.StopAdmission.test_h02_08_latch_does_not_wait_gate_storage_or_cancel) ... ok
ORACLE test_h02_08_latch_does_not_wait_gate_storage_or_cancel PASS entered 1 denied 0 relative_write 0
test_h02_09_persistence_failure_sticky_no_retry (test_stop_admission.StopAdmission.test_h02_09_persistence_failure_sticky_no_retry) ... ok
ORACLE test_h02_09_persistence_failure_sticky_no_retry PASS entered 1 denied 0 relative_write 0
test_h02_10_concurrent_stop_single_flight (test_stop_admission.StopAdmission.test_h02_10_concurrent_stop_single_flight) ... ok
ORACLE test_h02_10_concurrent_stop_single_flight PASS entered 1 denied 0 relative_write 0
test_h02_11_dispatched_effect_uncertain_no_replay (test_stop_admission.StopAdmission.test_h02_11_dispatched_effect_uncertain_no_replay) ... ok
ORACLE test_h02_11_dispatched_effect_uncertain_no_replay PASS entered 1 denied 0 relative_write 0
test_int03_stop_before_dispatch (test_hardening_integration.HardeningIntegration.test_int03_stop_before_dispatch) ... ok
ORACLE test_int03_stop_before_dispatch PASS entered 1 denied 0 relative_write 0
test_int04_stop_in_callback (test_hardening_integration.HardeningIntegration.test_int04_stop_in_callback) ... ok
ORACLE test_int04_stop_in_callback PASS entered 1 denied 0 relative_write 1

----------------------------------------------------------------------
Ran 6 tests in 0.897s

OK
METHODS 6 PASS 6 FAIL 0 ERROR 0 SKIP 0
BODIES_ENTERED 6 ['test_h02_08_latch_does_not_wait_gate_storage_or_cancel', 'test_h02_09_persistence_failure_sticky_no_retry', 'test_h02_10_concurrent_stop_single_flight', 'test_h02_11_dispatched_effect_uncertain_no_replay', 'test_int03_stop_before_dispatch', 'test_int04_stop_in_callback']
FORBIDDEN_AUDIT_ATTEMPTS 0 []
EXACT_CALL_CONTEXT_CLEARED True
PRIVATE_TMP_REMAINING 0
INT04_CALLBACK_ONCE_ORIGINAL_ASSERTION PASS
```

## Reproduction

Stage exact final product/test files named in manifest, compile them,
run each selector from staged cwd with separate owner-only TMPDIR/HOME:
`env -i PATH=/usr/bin:/bin LC_ALL=C.UTF-8 HOME="$PRIVATE" TMPDIR="$PRIVATE" /usr/bin/python3 -I -S -B <runner>`.
C3 runner exact original code block in docs/security/nz252-operator-mutation-authority.md.
The other runner files are exact tests/nz214_int_campaign.py except selection,
body-profile file list, count and result footer; no permissions changed.
Q04 runner same selector transformations as docs/security/nz254-h03-c3-integration.md
but footer Q04_ORIGINAL_SCOPED. Exact focused and STOP selectors follow to
recreate from original NZ214 runner:
```text
focus: import test_nz255_operator_admission_busy as test
profile filenames: tests/test_nz255_operator_admission_busy.py and tests/test_execution_dispatch.py
profile method name: startswith("test_")
suite=unittest.TestSuite([loader.loadTestsFromTestCase(test.OperatorAdmissionBusy),loader.loadTestsFromTestCase(test.HistoricalOperator)])
loader=unittest.defaultTestLoader
expected count and entered once: 10
footer OPERATOR_ADMISSION_SCOPED

stop: import test_stop_admission as h02; import test_hardening_integration as test
profile filenames: tests/test_stop_admission.py and tests/test_hardening_integration.py
profile method name: startswith("test_")
suite=unittest.TestSuite([
  h02.StopAdmission("test_h02_08_latch_does_not_wait_gate_storage_or_cancel"),
  h02.StopAdmission("test_h02_09_persistence_failure_sticky_no_retry"),
  h02.StopAdmission("test_h02_10_concurrent_stop_single_flight"),
  h02.StopAdmission("test_h02_11_dispatched_effect_uncertain_no_replay"),
  test.HardeningIntegration("test_int03_stop_before_dispatch"),
  test.HardeningIntegration("test_int04_stop_in_callback")])
expected count and entered once: 6
original INT04 callback-once footer unchanged
```

No new native no-replace/physical STOP/R3B qualification. Review candidate
before integration. Learning OFF Restricted Free-only.
