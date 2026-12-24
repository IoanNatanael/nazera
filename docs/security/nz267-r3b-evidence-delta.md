# NZ-267-ATT-2 — qualification evidence delta F01 + F02 ONLY

**Verdict:** EVIDENCE_DELTA_SYNTHETIC_QUALIFIED / REAL_FAMILY_ELIGIBILITY_HOLD. F01 + F02 PASS; no product delta.
**Baseline:** private IoanNatanael/nazera, exact single parent
`f535ecdf9f92dab36965cf6942ca76a710a730e5`, tree
`8167ab41853c3ac31cb862d36a0739d3e170e635`.
**Candidate:** `candidate/nz267-r3b-evidence-delta`. Initial branch search
empty and exact Git ref lookup HTTP 404. Scope: only
`tests/test_nz262_revision.py` and this report. Learning OFF · Restricted · Free-only.

NZ263/264/265 targeted static product acceptance and NZ266's 22-oracle/report
review are the supplied mandate context, not re-executed independent audits.
NZ262's previous 136 Python + 2 UI VM results remain a separate historical
campaign; do not add them to NZ267. No product or runtime changes.

## F01 — unconfounded production-family refusal

Original NZ262 `test_prod_map_hold` used an invalid approval and accepted
any SecurityDenied. The strengthened method:

- compares the live unpatched GROUPS table against its AST literal in the
  exact production source, before and after the operations;
- obtains the two actual selected M0 receipts through the anchored authority,
  confirms the two eligible fixture routes and two distinct mapped historical
  families; M0 interrupted, both selected tasks done, activity empty, grant
  present and revoked=0. Production mapping is NOT mocked; catalog/model
  eligibility and transport remain the existing synthetic fixture, not real
  provider verification;
- invokes **actual revision_preview(M0), with no approval argument**, demanding
  exact `classic_revision_family_hold` from the real code. The admitted model
  pool contains no third explicitly mapped reviewer family. The original
  syntactically valid but unapproved 'a'*64 prepare negative is preserved;
  it must now fail with the **same exact reason**, not
  `classic_revision_approval`. There is no legitimate production proposal
  digest because preview declines before returning one;
- compares exact logical snapshots before/after EACH call: all studio and quota
  tables including schema/edge existence, missions, grants, executions,
  quota reservations/calls/links, activity, provider usage counters and ACTIVE
  set. No M1 mission/grant/reservation, no M0 revocation, no edge or callback/
  provider mock call, no local DB change in those snapshots. Original row,
  edge, grant and transport assertions are retained.

The separate unchanged `test_prepare_start_full` exercises the successful
T1/T2 flow, distinct M1, separate approval/grant, two simulated effects and
selected result, only with explicitly fictitious eligible family mappings
and the same synthetic fixture architecture. It does NOT patch F01 or qualify
a production family. Real family eligibility/availability remains HOLD.

## F02 — independently sourced exact historical DATA

Original NZ262 `test_v2_root_exact_prompt_legacy_and_retry_denied` only
checked the rendered delimiter and self-derived context binding. Now, before
T1, use the actual original selected M0 work and REVISE receipts through
`classic_result_receipt` under anchored read transaction and
`safe.classic_snapshots`, independently recomputing primary byte length and
SHA256 against the selected receipt metadata and text digest. Decode actual
review bytes, require REVISE and the literal entire fixture findings:

```text
independent synthetic evidence
SHA256 a7c433b2a7bedb84b60235f1b06db9042dcd239cb4afc7a0557f7f1ccd1102dc
```

The expected historical array is built from those two pinned original byte
strings, NOT from _classic_context, _revision_history or their output. Require
the edge proposal's receipts to equal those originals; recompute proposal and
edge canonical SHA256 independently with hashlib/json. Construct the exact
whole root prompt independently from the persisted short objective/task,
literal ordinary root prefix, the exact newline-bounded DATA delimiter and
canonical JSON of the two historical strings. Require equality, delimiter once
and literal complete findings once; parse back the DATA array and recompute
findings digest. Require exact sources=[], role=work, revision_id, edge SHA,
prompt SHA, task attempt bound to edge, and the same exact prompt in the
actual inert simulated transport Request body. The anchored selected
classic_v2 receipt retains the exact witness and attempt.

Missing findings and changed findings are tested separately, both with
recomputed caller prompt digests (not merely stale digests). Both must fail
with exact `classic_source_binding` before any callback, transport, reservation,
grant, or quota delta; full logical snapshots unchanged. Original prompt-drift,
wrong-route, omitted-revision, legacy direct call, repeated leaf, historical
public-handle denial, v2 receipt, no final artifact and transport-count
assertions retained. No product defect identified by these assertions if the
final campaign succeeds. No claim about physical execution or model obedience
to a delimiter: this qualifies byte-level DATA framing/binding, not a real LLM.

## NZ265 S/Q overlap and deferred intersections

The mandate summarizes NZ266's overlap finding but does not enumerate its
S/Q IDs. The full NZ265/NZ266 standalone texts were not found in repository
issue/branch search or saved conversation search; do not invent numbered S/Q
IDs or claim verbatim mapping. Map the supplied S/Q scope to the actual existing
oracle bodies as follows (current campaign, unless explicitly marked historical):

| Area | Existing oracle(s) | Scope |
|---|---|---|
| S: STOP before prepare/start, checkpoint changed | test_stop_and_changed_checkpoint_no_grant | T1/T2 refusal, no edge/grant/transport, HOLD projection |
| S: already started transport, STOP latch/persistence | test_stop_after_transport_latch_no_second_effect | exactly one simulated send; STOP persisted in private fixture; uncertain; no second effect or restart |
| S: recovery/no replay | test_no_retry_after_recovery_and_revocation; test_marker_commit_uncertainty_no_reconstruction; test_t2_commit_uncertainty_no_dispatch | synthetic marker interruption, revoke/recover, ordinary retry and T2 refused |
| S: active slot, expiry, unresolved M0 | test_b08_residual_failed_revoked_all_dimensions_and_active_slot; test_b09_uncertainty_and_deadline_before_m0_revocation; test_prepare_wrong_approval_scope_and_unresolved | no orphan grant adoption, no competing owner, expiry/unresolved HOLD; no M0 revoke |
| Q: shared cap, external and late historical charge | test_quota_old_external_shared_and_late_charge; test_prepare_start_full | shared M0/M1 counters, old external rows, distinct actual links, late charge no send |
| Q: premium model cap | test_premium_lineage_no_reset | late historical charge counts across M0+M1, no new model call |
| Q: failed/revoked residual dimensions | test_b08_residual_failed_revoked_all_dimensions_and_active_slot; test_seconds_and_revoked_charge_no_reset | all four residual dimensions and strict cumulative reserve seconds |
| Q: global cooldown/capacity, CLE | test_b17_global_cooldown_and_quota_exhausted_before_prepare; test_existing_cle_envelope_no_waiver | preparation refusal before successor; no CLE waiver or usage change |
| S/Q: original boundaries | NZ262 report: NZ255 A01–A08, NZ220 L01–L05, C3 T01–T10, Q01–Q05, NZ261 D03–D05, SecurityControl suite | historical only; NOT_RUN in NZ267 |

No new S/Q method or broad rerun. Distinct compound intersections (for example
STOP concurrent with actual B+ quota transaction/late charge and T1/T2 commit
boundary, or busy/recovery/anchor loss across integrated caller routes) belong
to the integrated campaign if required by the authoritative S/Q list.
No assertion here that every possible combined intersection already passed.
Physical STOP persistence, OS identity, actual browser/Windows/WSB/WSL/bwrap,
native providers, actual real-family entitlement and live inference remain
unqualified/HOLD as applicable.

## Qualification method and source identity

All 85 executable-source/fixture files from NZ262's manifest staged from its
exact parent SHA via authorized GitHub connector, checked against its published
SHA256 before editing. The only modified source is the permitted test file;
AST method comparison: 2 existing methods strengthened, 1 helper added, all
other existing method ASTs unchanged, same 18 methods, plus original separate
4 extra. The historical harness `tests/nz214_int_campaign.py` and all audit /
descriptor / negative controls were untouched. For the two final Python guards,
change only the selector/import, profile path prefix and test_ function names,
collection / body-entry counts 18 or 4, and remove INT04-specific output.
Exact Node guard emitted from historical harness (identical hash to NZ262).
Use the same strict isolated environment and empty private TMPDIR/HOME, each
campaign a separate process, env -i PATH=/usr/bin:/bin LC_ALL=C.UTF-8
NAZERA_SESSION_POLICY=restricted, Python 3.13.5 -I -S -B, explicit absolute
Node v24.24.0 executable. UI syntax plus both actual original VM scripts
separately executed under exact Node preload; no browser, network or live UI.
No provider credentials read; no real sockets/DNS/native subprocess in
qualification; delivery uses only GitHub connector. No CI invocation (quality
workflow push targets main/feature/** only); no main, merge, deployed runtime,
PC, Codex or permissions changes.

Test file final Git blob: `339c83737763787ac0d1e0493bb19435d56a0c09`.
Test file final SHA256: `1dccd8800aaf0c4a26fea199d9a95bda09d74721714fcd9709ccd70517d1ce29`.
A focused development check ran both strengthened methods, 2/2 PASS (21.504s),
13 preflight expected denials and zero unexpected audit attempts, not counted
in final results. No source changes after that check. Final manifest seals the
85 sources + 3 actually used guard/preload files, not unrelated unexecuted
legacy regression guards. Report documentation assembled after tests; no
executable source change after manifest/test.

Guard reproduction (relative to staged source), identical to the selectors
used in this run:

```python
from pathlib import Path
src = Path('tests/nz214_int_campaign.py').read_text()
def guard(cls, module, count, filename):
    s=src.replace('import test_hardening_integration as test','import '+module+' as test')
    s=s.replace('frame.f_code.co_filename==str(work/"tests/test_hardening_integration.py")','frame.f_code.co_filename.startswith(str(work/"tests"))').replace('frame.f_code.co_name.startswith("test_int")','frame.f_code.co_name.startswith("test_")')
    old='suite=unittest.defaultTestLoader.loadTestsFromTestCase(test.HardeningIntegration)'
    s=s.replace(old,'suite=unittest.defaultTestLoader.loadTestsFromTestCase(test.'+cls+')')
    s=s.replace('suite.countTestCases()!=7','suite.countTestCases()!='+str(count)).replace('len(entered)==7 and len(set(entered))==7','len(entered)=='+str(count)+' and len(set(entered))=='+str(count))
    start=s.index('print("INT04_CALLBACK_ONCE_ORIGINAL_ASSERTION"')
    end=s.index('raise SystemExit',start)
    s=s[:start]+s[end:]
    Path(filename).write_text(s)
guard('Revision','test_nz262_revision',18,'guard-final-new.py')
guard('RevisionExtra','test_nz262_revision_extra',4,'guard-final-extra.py')
```

Emit preload with `python3 -I -S -B tests/nz214_int_campaign.py --emit-node-guard`.
Run guards from exact staged source directory with sanitized environment
described above; distinct empty private 0700 HOME/TMPDIR per process, guard
files outside source tree. Run Node syntax check on static/ui.js; separate
VM processes with `node --require <preload> tests/test_nz262_revision_ui.js`
and `node --require <preload> tests/test_hardening_integration_ui.js`.

## Final exact-source results (NZ267 only)

| Campaign | Distinct methods | PASS | FAIL | ERROR | SKIP | Seconds |
|---|---:|---:|---:|---:|---:|---:|
| Revision | 18 | 18 | 0 | 0 | 0 | 139.596 |
| RevisionExtra | 4 | 4 | 0 | 0 | 0 | 36.354 |
| Total Python | 22 | 22 | 0 | 0 | 0 | 175.950 (sum) |

Two actual separate Node VM oracles PASS, syntax PASS. All 22 method bodies
entered exactly once in final campaigns. Each Python campaign had 13 expected
negative guard controls (26 total), not counted among 22 oracles. Zero
unexpected audit denials/forbidden attempts, zero Node forbidden attempts,
exact-call context cleared, private TMPDIR empty. F01 exact production denial
twice and F02 exact missing/changed feedback denial twice are asserted product
refusals, not unexpected guard events. The original expected negative
assertions continue to pass. No broad regressions rerun; historical NZ262
136+2 remain separate. No post-test source changes.

### Final Python transcript

**Revision**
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
COLLECTED 18
test_anchor_schema_and_record_rollback (test_nz262_revision.Revision.test_anchor_schema_and_record_rollback) ... ok
ORACLE test_anchor_schema_and_record_rollback PASS entered 1 denied 0 relative_write 4
test_existing_cle_envelope_no_waiver (test_nz262_revision.Revision.test_existing_cle_envelope_no_waiver) ... ok
ORACLE test_existing_cle_envelope_no_waiver PASS entered 1 denied 0 relative_write 4
test_family_drift_after_prepare_hold (test_nz262_revision.Revision.test_family_drift_after_prepare_hold) ... ok
ORACLE test_family_drift_after_prepare_hold PASS entered 1 denied 0 relative_write 4
test_historical_bytes_change_denies_current_and_start (test_nz262_revision.Revision.test_historical_bytes_change_denies_current_and_start) ... ok
ORACLE test_historical_bytes_change_denies_current_and_start PASS entered 1 denied 0 relative_write 4
test_http_pairing_prepare_explicit_start_and_ui_projection (test_nz262_revision.Revision.test_http_pairing_prepare_explicit_start_and_ui_projection) ... ok
ORACLE test_http_pairing_prepare_explicit_start_and_ui_projection PASS entered 1 denied 0 relative_write 8
test_marker_commit_uncertainty_no_reconstruction (test_nz262_revision.Revision.test_marker_commit_uncertainty_no_reconstruction) ... ok
ORACLE test_marker_commit_uncertainty_no_reconstruction PASS entered 1 denied 0 relative_write 4
test_no_retry_after_recovery_and_revocation (test_nz262_revision.Revision.test_no_retry_after_recovery_and_revocation) ... ok
ORACLE test_no_retry_after_recovery_and_revocation PASS entered 1 denied 0 relative_write 4
test_premium_lineage_no_reset (test_nz262_revision.Revision.test_premium_lineage_no_reset) ... ok
ORACLE test_premium_lineage_no_reset PASS entered 1 denied 0 relative_write 5
test_prepare_failure_rolls_back_m0 (test_nz262_revision.Revision.test_prepare_failure_rolls_back_m0) ... ok
ORACLE test_prepare_failure_rolls_back_m0 PASS entered 1 denied 0 relative_write 4
test_prepare_start_full (test_nz262_revision.Revision.test_prepare_start_full) ... ok
ORACLE test_prepare_start_full PASS entered 1 denied 0 relative_write 8
test_prepare_wrong_approval_scope_and_unresolved (test_nz262_revision.Revision.test_prepare_wrong_approval_scope_and_unresolved) ... ok
ORACLE test_prepare_wrong_approval_scope_and_unresolved PASS entered 1 denied 0 relative_write 4
test_prod_map_hold (test_nz262_revision.Revision.test_prod_map_hold) ... ok
ORACLE test_prod_map_hold PASS entered 1 denied 0 relative_write 4
test_quota_old_external_shared_and_late_charge (test_nz262_revision.Revision.test_quota_old_external_shared_and_late_charge) ... ok
ORACLE test_quota_old_external_shared_and_late_charge PASS entered 1 denied 0 relative_write 5
test_seconds_and_revoked_charge_no_reset (test_nz262_revision.Revision.test_seconds_and_revoked_charge_no_reset) ... ok
ORACLE test_seconds_and_revoked_charge_no_reset PASS entered 1 denied 0 relative_write 4
test_stop_after_transport_latch_no_second_effect (test_nz262_revision.Revision.test_stop_after_transport_latch_no_second_effect) ... ok
ORACLE test_stop_after_transport_latch_no_second_effect PASS entered 1 denied 0 relative_write 6
test_stop_and_changed_checkpoint_no_grant (test_nz262_revision.Revision.test_stop_and_changed_checkpoint_no_grant) ... ok
ORACLE test_stop_and_changed_checkpoint_no_grant PASS entered 1 denied 0 relative_write 4
test_t2_commit_uncertainty_no_dispatch (test_nz262_revision.Revision.test_t2_commit_uncertainty_no_dispatch) ... ok
ORACLE test_t2_commit_uncertainty_no_dispatch PASS entered 1 denied 0 relative_write 4
test_v2_root_exact_prompt_legacy_and_retry_denied (test_nz262_revision.Revision.test_v2_root_exact_prompt_legacy_and_retry_denied) ... ok
ORACLE test_v2_root_exact_prompt_legacy_and_retry_denied PASS entered 1 denied 0 relative_write 6

----------------------------------------------------------------------
Ran 18 tests in 139.596s

OK
METHODS 18 PASS 18 FAIL 0 ERROR 0 SKIP 0
BODIES_ENTERED 18 ['test_anchor_schema_and_record_rollback', 'test_existing_cle_envelope_no_waiver', 'test_family_drift_after_prepare_hold', 'test_historical_bytes_change_denies_current_and_start', 'test_http_pairing_prepare_explicit_start_and_ui_projection', 'test_marker_commit_uncertainty_no_reconstruction', 'test_no_retry_after_recovery_and_revocation', 'test_premium_lineage_no_reset', 'test_prepare_failure_rolls_back_m0', 'test_prepare_start_full', 'test_prepare_wrong_approval_scope_and_unresolved', 'test_prod_map_hold', 'test_quota_old_external_shared_and_late_charge', 'test_seconds_and_revoked_charge_no_reset', 'test_stop_after_transport_latch_no_second_effect', 'test_stop_and_changed_checkpoint_no_grant', 'test_t2_commit_uncertainty_no_dispatch', 'test_v2_root_exact_prompt_legacy_and_retry_denied']
FORBIDDEN_AUDIT_ATTEMPTS 0 []
EXACT_CALL_CONTEXT_CLEARED True
PRIVATE_TMP_REMAINING 0
```

**RevisionExtra**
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
COLLECTED 4
test_b08_residual_failed_revoked_all_dimensions_and_active_slot (test_nz262_revision_extra.RevisionExtra.test_b08_residual_failed_revoked_all_dimensions_and_active_slot) ... ok
ORACLE test_b08_residual_failed_revoked_all_dimensions_and_active_slot PASS entered 1 denied 0 relative_write 4
test_b09_uncertainty_and_deadline_before_m0_revocation (test_nz262_revision_extra.RevisionExtra.test_b09_uncertainty_and_deadline_before_m0_revocation) ... ok
ORACLE test_b09_uncertainty_and_deadline_before_m0_revocation PASS entered 1 denied 0 relative_write 4
test_b17_global_cooldown_and_quota_exhausted_before_prepare (test_nz262_revision_extra.RevisionExtra.test_b17_global_cooldown_and_quota_exhausted_before_prepare) ... ok
ORACLE test_b17_global_cooldown_and_quota_exhausted_before_prepare PASS entered 1 denied 0 relative_write 4
test_b18_fresh_revise_is_hold_and_no_recursive_chain (test_nz262_revision_extra.RevisionExtra.test_b18_fresh_revise_is_hold_and_no_recursive_chain) ... ok
ORACLE test_b18_fresh_revise_is_hold_and_no_recursive_chain PASS entered 1 denied 0 relative_write 8

----------------------------------------------------------------------
Ran 4 tests in 36.354s

OK
METHODS 4 PASS 4 FAIL 0 ERROR 0 SKIP 0
BODIES_ENTERED 4 ['test_b08_residual_failed_revoked_all_dimensions_and_active_slot', 'test_b09_uncertainty_and_deadline_before_m0_revocation', 'test_b17_global_cooldown_and_quota_exhausted_before_prepare', 'test_b18_fresh_revise_is_hold_and_no_recursive_chain']
FORBIDDEN_AUDIT_ATTEMPTS 0 []
EXACT_CALL_CONTEXT_CLEARED True
PRIVATE_TMP_REMAINING 0
```

### Final Node transcripts
```text
UI_SYNTAX_PASS
NZ262 UI VM PASS: identity, versions, explicit confirmation, history, opaque download, ordinary legacy
NODE_FORBIDDEN_ATTEMPTS 0 []
INT02 PASS
NODE_FORBIDDEN_ATTEMPTS 0 []
```

### SHA256 pre/post exact manifest (88/88 identical)

85 staged source/fixture files and 3 executed guard/preload files. Guards shown by basename; no source changes after test. Report was produced after the sealed source run.
```text
2b3edcc9692f60eeff837208a8d2d5196ab508c14c8fdf1d05b6fd2b54598bb6  ./app.py
80da92ecba0f884a35c44545c11899eac5dd864e715bd3c95e48beeea4c55b88  ./autonomous_engine.py
d35861ed79ccfb44cdbedc6b0b5948711cb771eb774603dbf98052358a451c8d  ./autonomous_selftest.py
6f53eb768e333846b31e1509c1a0c172b0d75023df543974c889e709380789ac  ./autonomous_tools.py
b7598e1c78b47077a188191435b63a18aad68d51e31b1f1cbb577ec99f247b65  ./benchmark_policy.py
e9480e14b6e46cf0a94e9732c04b9f91a8477b7033d2286a0617b944a4241b1f  ./benchmark_selftest.py
bb48ece50d55cb01dd6bae20ad1a7857311949914188c5080eb5fca9680b278e  ./capacity.py
dfbff208d8b714bbee981d4b4feed83fe4f0d7869a7cd77c43961fadd93ba44b  ./ci_check.py
cb883c8e0131c695b1fba88e8a56e01c6f1ab109052fa35f43e260f65c9f27b4  ./cle_active_manifest.py
17396ebbac608c929e67135fea7f05a7b085143c180823e39a781b6156eaeea3  ./cle_active_profile.py
ab41eeb8e81c6de01f348909a667db937b9862912a94c818c1e3665d92c5388b  ./cle_admission_registry.py
cdb3e9f6fa9606bf286f63ae7efd16914bd0eae37f2241809ac58421bb9b13d2  ./cle_budget.py
6c13bc3002b21a66874c1385a004c296944bc8db9b3e19fc0a65efe23e8c1b93  ./cle_exact_host.py
7298d3cd2856e99a1e7a8af5b9b590f7f633b7e105ee3836fd9ff0bae75115f4  ./cle_shadow_profile.py
28672229c869fa8e70410037c69075ee39efa90695d66339240d14143cbe9568  ./data_engine.py
76926ebba5c27164095b58623d5c914c9f5cbea4fb980dbd2a116df926972f29  ./docker_network_qualification.py
5f43af1c82dfd9ae24edf4537c93b0529b25760345362fa605a82e17046ab983  ./docker_stage_lifecycle.py
f1c849f342869cd556c513edda0e0a238e9d7efd332deccb3e935dbf1013fbe5  ./engine.py
878450a49308be21f8543b9d54661b28ab09b2498d33c4a7df7bbaead9f30611  ./engineering_execution.py
a766834156a6215c2cb31ebf4e6df0dbc0cf936cea609ab4a43da572b062359f  ./engineering_models.py
de8c70cb0815b10eee3de2dfa9ae2caa6b9b9d792d1646bd8fe24ecfd9948702  ./engineering_runtime.py
346b64d6d758522fd25bf8d112a92067a0fcc10e8a928302787122bf80ec2a2a  ./engineering_selftest.py
091c071f1458c77b11b629cfd5d894d282c5cc70b0b6c1b2f81c36546d07ec0a  ./engineering_specs.py
3e0b99347a8b59f8732d74a8e761a8b69696d192558cf4bf384c0637aff1af6f  ./engineering_suite.py
d04f665a3d5416cddd5c62a735bc2c3e6d2cfc555f22e4bab02f5cffa7c1f8cb  ./evidence_integrity.py
74630810f386a7c7190785342dadd519b2701251ffe51d1a4b28e538c49335cc  ./execution_authority.py
6c71ba0fa6a1927490cb6ed5560872aa3bcaee9c04bcd7ffc9b923ff78bcdd2b  ./experience_errors.py
e85577bafd8483344ac84d8127b8df97007b48eecdfc2e6a15c79b3eee217e40  ./experience_journal.py
c395c823772a4459efd05563ab3f4483762552c0ad93b710ed92c4772f460fac  ./export_guard.py
720838c3473a0b18bf270bc494e542dba931bbee8886519630704cd6b8606337  ./external_providers.py
383581317a35092e637cc3411d47fd892d96e4f78dcc3f9e13412e44500a8474  ./gemini_api.py
faa7ed1d4c9de24081566413645de88a0cbcd936ecc99d3e4a672cf1547b6c6c  ./hardening_docker_selftest.py
4ea7016f1358d9a5c5d75e583bc34aba865fd20c0ac9d3e59975b63e2056ddf0  ./http_routes.py
bc541f1010502e1a04fd625f0cf18572b15e2ba5c5e442219f0742dafa87cc46  ./identity.py
60a056d542518f67e96c6776c393214540aa4e56d375965b2ef773f819522a69  ./intelligence_lab.py
72d991ccba3178d35eff4fcf8d98b5040a6bb90ec3a58cd63ad0caad3bea7c58  ./lab_reproducibility.py
a7fbac0dc220f9868ebb2f2fb2784c3f94892fd1cd31d14457e859d1bff828ee  ./learning_admission_port.py
b4402ee8a56e1f281d834791c3eb306fa098a6cf6503e9fbdbf45c981283adaf  ./learning_authority_port.py
e7e956c8a0fae95c9b93380793ea6e7d4a9da371690d3715ac7fc401e458392d  ./learning_evidence_adapter.py
3123baf9e73ad023270827eee2734fefcfdf01c8f04100f2a3cb667eaa99abf5  ./learning_host.py
265470c204dbf9d3830fa952d9c6f60086b9ce6ee73df071a68b6c95d56d69ea  ./managed_process.py
3ed32ae5eb84b6d775156d7ac2c4f2860bd6d9bd3787c0e69427dd06dba17c1a  ./model_family.py
57c6ebe4847f38ed3772943326da80bdf302e4d65168d2567ef1e5cf9ee0dbb9  ./model_registry.py
f1f630d7b553edc2b8bd7229e045240fd612966297fb0a19767f4379dd0f35c7  ./native_registry.py
c3dc211a1c11945a90fd6b66404a9d7a13c438a8a2a626cbb9bc4622e1729b5e  ./profile_guard.py
c52471251df48d9e86b8959ffe87c657f8e4daaa0bbe5c309da8f85780df0f1a  ./python_lab.py
9a7d26047030b53ae4113fff7535514beab7c10f0936bcc330695c1386584bac  ./q3_evidence_harness.py
4584b60f69f67188031c3443bbfd9afa3be4b799bfb2e69abacd2a48cd26ea48  ./q3_offline_review.py
415a4a220a87372df717cddcf161e6b9c89c80796d6ef29a5bb6f8c70b5ebcb3  ./q3_session_controller.py
36d7eda28b7f3cef4678b6e95a0e0ff85d75cc6b8c8a667eee3b065cf2a1b9cb  ./quotas.py
cf822c41f87abfb8518f86422d0f5aa27b7a5e286d8b8e1ea38060ee8628c572  ./research_tools.py
95eb51eed80f45a75366c8167a248ce6265b437e88e7f778930784c01d85e6e3  ./restricted_policy.py
bb7476c14c480d2ecc26483ddbebef81d9fd52e202bace66cf46eebd67cf968e  ./safe_artifacts.py
f90506262849ab034a79865ceef1704a750dddb4bdee69f549626a7241bf0608  ./secure_http.py
d95b27fd5bde1c93cf346eab681b2fc1051bb1ea8dc550d5b82406566e6495fa  ./security_control.py
d111923be3015099a143e5d8f08c66d161a8054941360f9fe7c31fdcb3f623f7  ./security_state.py
98139fe6adbb604570cab42cce5f21476b4689994768e0ccbf17d86b0942e83e  ./semantic_memory.py
97d1f1c0382e773acd95cefb600958b2dba8d3f74a589455c4386bf1c4b21bfa  ./specialist_tools.py
83197a5d33841dddd015a61b26f2ea3b64cb786f2b5373c638dfa582af926fa9  ./static/index.html
500338b40e7f59f942c8675d7e7d2e0053d79884f4597b32416f48006f9de155  ./static/ui.js
e38d2d286f2072bf2f259a377040135ae4128a148133d7edae6fc9b93dc7914b  ./stop_signal.py
b5493d64c0763b064b46a7bdcd4a85cb823f000b19fdbaead214b3b3d8f75741  ./storage_paths.py
4aac65a195a5a57b574ae0ca30bf85570efaf66587efe6857cf485438a8eb503  ./tests/nz214_int_campaign.py
b520abe0f136638a13b9489a7aa855c7c9bbba61e8c1b898c691f54efdd73098  ./tests/storage_fixtures.py
98b282f2ba99d64368b72996034f74b32df7df6cfb90621407179bda89afad5e  ./tests/test_artifact_provenance.py
e21599174f642a9c2577bf6bd981ed808490cd990ea16c0239383bc3acf8d74a  ./tests/test_classic_artifact_provenance.py
ec1db7efbbf5f30ce81e5e04d9c3e32b140288221d2ed075869233b2d6d21210  ./tests/test_cle_host_components.py
4e687e075f9754322303eb1e7be7d29f7eac14e0bc449d839d57f253878d98ff  ./tests/test_execution_dispatch.py
a423af4319ebaddfe6260764dfd02f5ba24a26f3d9d40de3af0d91abaf5425d8  ./tests/test_hardening_integration.py
7be7ef008e759f795a67ed0525279e2166969af1338a1d51a0681a87aaaa09d8  ./tests/test_hardening_integration_ui.js
f68868b2062ebfb7a749651999a56cc34fa2ab50f0c133f54632e1a7a14402a6  ./tests/test_nz220_public_read_liveness.py
32138d41996962ba96520b5e31bd219a77fb7163b64506ef238b9b466dd3b99b  ./tests/test_nz242_changed_read_callers.py
6fdff19887bfe2c97ecd6cee0ead5ec6926bd99cf76804ad8f4f350f3cc3de7c  ./tests/test_nz252_operator_mutations.py
85b7597e765ac6497bd9a5ab99305b058765177c1922b8c1f3a1381bdf2c9774  ./tests/test_nz255_operator_admission_busy.py
9cf8f3f1e7cadabd9e24ee8484330f7948f4c5c8f957b9b9337c1923805d8c0b  ./tests/test_nz261_successor_boundaries.py
1dccd8800aaf0c4a26fea199d9a95bda09d74721714fcd9709ccd70517d1ce29  ./tests/test_nz262_revision.py
11f7a81746d2e50bb8ea216c5bf17d970de5d29f30975210e418239ab540aa2a  ./tests/test_nz262_revision_extra.py
9d0995eaf5ae3449abbd8bb3a439a2beb1178e4239e287f2c5950dea2446595c  ./tests/test_nz262_revision_ui.js
9cbfbdb048e2ba9af0f1f5886b21fe42337cc9e7cf795452a46a07848e6ef726  ./tests/test_operator_pairing.py
23650dd4efef11871450d5326b0dec649b4cb79332257b5c3653b5582e105743  ./tests/test_operator_pairing_ui.js
851267cff9dc957793b0a30582a635b97de8460f67e6292ebd6805f9304a7de3  ./tests/test_security_control.py
d872c3ae29443764bf0aa71af96fcf9c75e646db64b1f133b828546ef8c35ebc  ./tests/test_security_state_recovery.py
bc26e3ee1e5570ab6dc1ded3a6069c6f1c0ae441cd479d0162837d9fea13e448  ./tests/test_stop_admission.py
e77821f612da90743195d44b41ca5c8d3169dd019cd94bfaacc5af49771faa7e  ./tool_ecosystem.py
4c8e0d950cc76e56ecb92920118e58a4cc2bb5408a3f94e5898cd837375773d6  ./wind_demo.py
b188307b50ed818454acd37b24ee3b2418c67d755e7cbbe959d144ec3e8ee041  guard-final-new.py
5759486906919495e0b1ddfa92938abeaf08958214d9fb398d2731dab55662a0  guard-final-extra.py
742b82f02df909e9b862b6117c9ce999ea5ef06b88aa8221356cf5efcdf606b3  node-guard.cjs
```
