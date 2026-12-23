# NZ-126 — H07-A + H08 exact candidate integration

**CANDIDATE_SYNTHETIC_PASS — 54/54, pending independent review.**
Single parent NZ124 `0bba5fcee738a84f99423d4cb1a1f43db72e46cd`, tree `e3d9a968527fae75d09c05b66f1e2c31d9bd72b3`; donor NZ123 `8e465c2c57d67ee6d1115f0b2d01421f49836cad`, tree `e9b3bc8978d071e71815b9b08788854bfc1bc773`; common NZ114 `77eaf4877dc844351c3194a1b292796cab3b3f55`. Branch candidate/nz126-h07-h08-integrated. The donor historical reports below are copied unchanged, not new run evidence. No authority, ledger, schema, safe_artifacts, budgets or other product modules changed.

## Integration and boundaries

- Retain NZ116/NZ120/NZ124 H07 capture, anchored receipts, ancestry, fail-closed public view and raw history. Integrate donor _review_graph before filtering reviews: latest raw matching claim/ID set determines eligibility; incomplete/malformed/foreign family/revise/unanchored latest cannot fall back. 120 evidence and review rows from H07, at most six explicit references and strict raw dependency lists/uniqueness/closure/cycle/route checks from H08. Calculation-only review coverage: exact complete result/action.json, exact serialization and fingerprint, deterministic arithmetic, provenance/dependency and view audit. ISA/delegate and any other non-calculate sources remain ineligible for H08 review coverage; existing H07 execution/evidence semantics unchanged. Markdown-wrapped or duplicate-key review JSON refused; exact declared verdict+findings required.
- _covered obtains H07 evidence_rows checked byte snapshots, reconstructs bounded evidence_bundle from those same snapshots and compares exact text/view/action summary and result hash; verified_record reads the review response/action snapshot with the already verified ordered evidence. No checksum-only verify_file on the coverage path. evidence_rows caches selected ancestor snapshots within the call. Adapter execute uses the checked context, also for inspect/lab bytes, and exact routed_prompt/response, view audit and manifests to form the donor H08-1 coverage_binding. Existing H07 metadata qualification remains a separate conservative filter (may verify other records); its reads are not substituted for the snapshots used in H08 comparison. Coverage binding is a trusted host-local receipt, sealed as part of the complete H07 review record digest before checkpoint commit. Does not prove a model cognitively examined data.
- final_report prepares exact selected anchored inputs and latest eligible review (or explicit no-review), binds them plus claim/required state. finish_action obtains the existing SecurityControl.in_transaction(c), recomputes the association and revalidates same inputs before terminal finalization and seal; same transaction/control used for verification and _security_finalize, no nested independent DB connection. Any mismatch/refusal aborts transaction; no positive report receipt, no promotion. Optional finish with no eligible review and unchanged association produces consistent completed_unreviewed; changing prepared reviewed report into unreviewed without rewriting bytes is refused. Report claim becomes part of existing sealed record, no schema change.
- Public NZ124 result projection retains unconfirmed separate diagnostics and historical markers, strips coverage_binding from qualified review rows and distinguishes anchored declared verdict from coverage_status ELIGIBLE/UNCONFIRMED. Director context explicitly emits eligibility, not receipt; list/detail/start/pause preserve H07 filtering. Reviewed report projection/download additionally verify current coverage and latest matching review ID. Historical pre-H08 reviewed report lacking proof cannot be promoted. No scientific validation claim, no new egress, UI live NOT_RUN.
- O21 A–J uses actual H07 ledger/capture/receipt, not the unit snapshot fixture: positive ordered complete two-node ancestry + report and full record digest; coverage coherent but missing H07 execution identity; H07 valid incomplete H08 ancestry; sealed binding mutation; latest forged PASS/REVISE; changed review after report preparation; transaction rollback; context/snapshot disagreement; public binding suppression; real summary and strict JSON plus family exclusion on valid graph with delegate ancestor. The family adapter in the synthetic tests is the existing inert fixture mapping; actual provider-family catalogue/live not qualified. The delegate ancestor is an actual synthetically captured record but remains ineligible for H08 coverage. 

## Source/test preflight and adaptations

Original 18 NZ124 Python files exactly retrieved (secure_http blob e513ae7986e8f0adc8d3e46061eb5426d6d1daba); plus donor H08 test and exact NZ124 engine.py (AST only) and original H06 focused test, 21 files total. Verified Git blob SHA-1 against exact trees, SHA-256, full static/dynamic import closure. Only 4 candidate Python paths changed. Compiled AST before execution, checked the corrected tool=24 limits, fixture signatures/real journal action summaries, H07 actual receipt and transaction path; no trial run. Thirteen inert stubs as in NZ120; actual effect imports denied by runner; isolated temporary workspace/SQLite, network/DNS/subprocess/native library loads denied. Additional guards deny real engine/provider/lab module imports; H05 reads source only. No credential module staged.

15 prior H07 methods preserved; H07-08 changes only synthetic director route from gemini:fixture to gemini:gemini-2.5-flash, with the original mocked local reviewer and actual H08 gate. Added ten real-ledger O21 methods. 26 donor test names/assertion intents retained. H08 unit fixture deliberately uses a scoped checksum-matching byte adapter for its legacy unanchored synthetic rows, refusing wrong identity, root, role, digest/size; unit direct evidence rows allow H08 graph negatives to reach H08 validation independently; never a global always-PASS receipt mock or production bypass. One donor fragment mock now forwards checked/control kwargs. Public export oracle uses actual shared _result_projection; donor optional-finish mock terminal did not have H07 capture, so the exact completed_unreviewed terminal assertion is exercised on a distinct actual H07 fixture with a revise verdict, after original unit optional report/no-review assertion. O21 tests have no snapshot adapter patch. 

H04–H06 focal explicitly: real unconsented Crossref reservation denied in temporary ledger; H05 AST-extracted exact engine.create and make_plan/_advisor_* with inert local planner/validation, no advisor consent => create rejection / existing unconsented mission local fallback, router zero; H06 original test_valid_json_content_length_truncation_not_positive, actual bounded reader/HTTPResponse BytesIO, no real socket. These 3 are not reruns of full historical H04–H06 suites. No unauthorized test edits. 

Original staged Git blobs:
- `cle_budget.py`: `a4eb9e978ed63dc391dc66520b90b484804f9a18`
- `autonomous_tools.py`: `3f429ebecff0c886fe24a0c082cd55c9335954b1`
- `engineering_specs.py`: `83976472131ceb08b46e7edd5cf287edd2391e6b`
- `evidence_integrity.py`: `961c675c3d18b029feb94ac84179d6f6a8b6caf0`
- `execution_authority.py`: `33694ac62f934ff49f947854dbf42d8c9f83035f`
- `autonomous_engine.py`: `4b7a86ff6706eb65230a429950226219ec149eb5`
- `identity.py`: `e0293de7b9f44ac65fd6b5ebb2701997e57a60b6`
- `experience_errors.py`: `eabdba12f90d5823392188de59e35f8ae6a48da5`
- `profile_guard.py`: `4d9a34580383ef264a0a79c5c3efda6d6474be8b`
- `experience_journal.py`: `43cc47b7922d65d7b5b3582b5ed3440cce0f7055`
- `safe_artifacts.py`: `b472cd587832dacfbdb4f00eebc3454a144fb41b`
- `restricted_policy.py`: `f4ed54456b37e55617612e89a9b03c0a4590f230`
- `stop_signal.py`: `00a61daab3bd85dfe53572ec146e9d4b692fec0d`
- `security_control.py`: `4a771fa97ac09c55821747bbb8e1cfafb83e61d5`
- `secure_http.py`: `e513ae7986e8f0adc8d3e46061eb5426d6d1daba`
- `storage_paths.py`: `2a74a54b2cd6e0c559ae2f75166f3c374b893f3f`
- `tests/test_artifact_provenance.py`: `e7c6deb7a63ee9d1c76ed168996ca1bd152245c6`
- `security_state.py`: `ce11e0755341166730ad4385883d8051106b92c4`
- `tests/test_nz119_review_coverage.py`: `93ada8741665d02cef4f311e0878ee7097d173f6`
- `engine.py`: `6cdc90878f1d8de731f44bf0bba7932e9365e8f5`
- `tests/test_secure_http_common_completeness.py`: `750870770ea80f8dab3d1651fb7514e8a0f1b99d`
Donor documents (exact byte copy):
- docs/security/nz119-h08-review-coverage.md: c60697f99175e5f9a9255e724ef5235d28ec2e65
- docs/security/nz123-h08-complete-ancestry.md: 93c99b6c811f32529e02ccad154a4de0aedf02db

## Single campaign

Linux Python -I -S -B, env cleared except PATH/locale/private HOME/TMPDIR/restricted policy. Four groups inside a single process, no retry. Inert stubs and audit guard are instrumentation, not OS containment qualification. Complete runner, not committed:

```python
import sys,unittest,os,sqlite3,socket,subprocess,ast,json,hashlib,re
from pathlib import Path
from urllib.parse import urlsplit,unquote
from importlib.abc import MetaPathFinder
from types import SimpleNamespace
from unittest.mock import Mock
work=Path.cwd()
private=Path(os.environ['TMPDIR']).resolve()
sys.path.insert(0,str(work));sys.path.insert(0,str(work/'tests'))
blocked=[]
class DenyDormant(MetaPathFinder):
    def find_spec(self,fullname,path=None,target=None):
        if fullname.split('.')[0] in {'cle_active_profile','specialist_tools','credentials','engine','gemini_api','external_providers','python_lab','engineering_execution','research_tools','data_engine','semantic_memory'}:
            blocked.append('import:'+fullname)
            raise ImportError('Forbidden actual effect module')
sys.meta_path.insert(0,DenyDormant())
def audit(event,args):
    denied=False
    if event=='sqlite3.connect':
        s=str(args[0]);p=unquote(urlsplit(s).path) if s.startswith('file:') else s
        denied=not Path(p).resolve().is_relative_to(private)
    elif event.startswith('socket.') or event in {'subprocess.Popen','os.system','os.exec','os.posix_spawn','os.fork','os.forkpty','ctypes.dlopen'}:
        denied=True
    elif event=='open' and isinstance(args[0],(str,bytes,os.PathLike)):
        p=Path(os.fsdecode(args[0])).absolute();flags=args[2] or 0
        if flags & (os.O_WRONLY|os.O_RDWR|os.O_CREAT|os.O_TRUNC|os.O_APPEND):
            denied=not p.is_relative_to(private) and not (not Path(os.fsdecode(args[0])).is_absolute() and p.is_relative_to(work))
        elif any(x in {'credentials.py','.env','.aws','.ssh'} for x in p.parts):
            denied=True
    if denied:
        blocked.append(event);raise PermissionError('Forbidden real effect: '+event)
sys.addaudithook(audit)
import test_artifact_provenance as provenance
import test_nz119_review_coverage as coverage
import test_secure_http_common_completeness as http_tests
import security_control as sc,execution_authority as auth
class Focal(unittest.TestCase):
    def test_h04_no_crossref_consent(self):
        real=provenance.ProvenanceTests()
        try:
            real.setUp()
            req=sc.ExecutionRequest.create(real.mid,'research',{'query':'synthetic'},destination='crossref',seconds=1)
            with self.assertRaises(sc.SecurityDenied):auth.control().reserve(req)
        finally:real.doCleanups()
    def test_h05_no_advisor_consent(self):
        # AST extract exact pure functions only: never import engine or provider.
        p=work/'engine.py';tree=ast.parse(p.read_bytes())
        names={'_advisor_binding','_advisor_allowed','create','make_plan','parse_json'}
        code=ast.Module(body=[n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name in names],type_ignores=[])
        assert len(code.body)==len(names)
        mission=dict(id='a'*12,goal='synthetic',mode='live',status='planning',advisor=True,providers=['gemini'],models=['gemini-2.5-flash'],profile='balanced',budget=60)
        router=Mock(side_effect=AssertionError('provider forbidden'))
        local=Mock(return_value='{"tasks":[{},{}]}')
        space=dict(hashlib=hashlib,re=re,json=json,PROVIDERS={'gemini'},
                   export_guard=SimpleNamespace(checked_text=lambda x:x),SecurityDenied=sc.SecurityDenied,
                   authority=SimpleNamespace(classic_state=lambda mid:dict(mission)),
                   gemini_api=SimpleNamespace(routed=router),classic_model=local,
                   local_plan_prompt=lambda m,p:p,validate_plan=lambda raw,providers:raw['tasks'])
        exec(compile(code,str(p),'exec'),space)
        with self.assertRaises(ValueError):space['create']('synthetic','live',['gemini'],advisor=True)
        self.assertEqual(len(space['make_plan'](mission)),2)
        self.assertFalse(mission['advisor']);local.assert_called_once();router.assert_not_called()
loader=unittest.defaultTestLoader
groups={
 'H07':unittest.TestSuite(provenance.ProvenanceTests(n) for n in loader.getTestCaseNames(provenance.ProvenanceTests) if n.startswith('test_h07_')),
 'O21':unittest.TestSuite(provenance.ProvenanceTests(n) for n in loader.getTestCaseNames(provenance.ProvenanceTests) if n.startswith('test_o21_')),
 'H08-unit':loader.loadTestsFromTestCase(coverage.Coverage),
 'H04-H06-focal':unittest.TestSuite([Focal('test_h04_no_crossref_consent'),Focal('test_h05_no_advisor_consent'),http_tests.CompletenessTests('test_valid_json_content_length_truncation_not_positive')])
}
entered=[]
def profile(frame,event,arg):
    if event=='call' and frame.f_code.co_name.startswith('test_') and (frame.f_code.co_filename.startswith(str(work/'tests')) or frame.f_code.co_filename=='<stdin>'):
        entered.append(frame.f_code.co_name)
print('PYTHON',sys.version.replace('\n',' '),flush=True)
expected={'H07':15,'O21':10,'H08-unit':26,'H04-H06-focal':3}
ok=True
for name,suite in groups.items():
    collected=suite.countTestCases();before=len(entered)
    print('GROUP',name,'COLLECTED',collected,flush=True)
    sys.setprofile(profile)
    try:result=unittest.TextTestRunner(verbosity=2).run(suite)
    finally:sys.setprofile(None)
    bodies=len(entered)-before
    print('GROUP_RESULT',name,'METHODS',result.testsRun,'BODIES',bodies,'PASS',result.testsRun-len(result.failures)-len(result.errors)-len(result.skipped),'FAIL',len(result.failures),'ERROR',len(result.errors),'SKIP',len(result.skipped),flush=True)
    ok=ok and result.wasSuccessful() and collected==expected[name] and bodies==collected and not result.skipped
print('BODIES_ENTERED',len(entered),entered)
print('FORBIDDEN_AUDIT_ATTEMPTS',len(blocked),blocked)
sys.exit(0 if ok and not blocked else 1)
```

Actual complete campaign log including pre/post SHA-256:
```text
PRE_SHA256
80da92ecba0f884a35c44545c11899eac5dd864e715bd3c95e48beeea4c55b88  autonomous_engine.py
6f53eb768e333846b31e1509c1a0c172b0d75023df543974c889e709380789ac  autonomous_tools.py
cdb3e9f6fa9606bf286f63ae7efd16914bd0eae37f2241809ac58421bb9b13d2  cle_budget.py
a46c69625bf92ea890d0f65a2dc55eb5c8a45dbaba5bf099d691f51172bdfe6d  engine.py
091c071f1458c77b11b629cfd5d894d282c5cc70b0b6c1b2f81c36546d07ec0a  engineering_specs.py
d04f665a3d5416cddd5c62a735bc2c3e6d2cfc555f22e4bab02f5cffa7c1f8cb  evidence_integrity.py
b10b0024d17702c112208cd20f2ae55c6e840476359228d2a3109c532f4e49c3  execution_authority.py
6c71ba0fa6a1927490cb6ed5560872aa3bcaee9c04bcd7ffc9b923ff78bcdd2b  experience_errors.py
e85577bafd8483344ac84d8127b8df97007b48eecdfc2e6a15c79b3eee217e40  experience_journal.py
bc541f1010502e1a04fd625f0cf18572b15e2ba5c5e442219f0742dafa87cc46  identity.py
c3dc211a1c11945a90fd6b66404a9d7a13c438a8a2a626cbb9bc4622e1729b5e  profile_guard.py
95eb51eed80f45a75366c8167a248ce6265b437e88e7f778930784c01d85e6e3  restricted_policy.py
d85caf04750fec9ac381a66f44a397b947fc9de7994065af138b58f4dbed5fa0  safe_artifacts.py
f90506262849ab034a79865ceef1704a750dddb4bdee69f549626a7241bf0608  secure_http.py
c55ef90a6a0ad63f0a1c31e7b113cbd970d61af2ab31c5b5ff8f68774c5abef6  security_control.py
8cd2b33d97c6ebdc5819bafdfda9c39b47daacbadd5dd09e62c33b884aaa9d8c  security_state.py
e38d2d286f2072bf2f259a377040135ae4128a148133d7edae6fc9b93dc7914b  stop_signal.py
b5493d64c0763b064b46a7bdcd4a85cb823f000b19fdbaead214b3b3d8f75741  storage_paths.py
3b303753657e4e661d4a4ce4c9355c363f74c1900157ab30b39547dba2dbede8  tests/test_artifact_provenance.py
497a905924fe2c6732148fdce5e4ef7730b2a69edc5e34c01e435859ba9928ed  tests/test_nz119_review_coverage.py
a0425b8073ab5dc4d994ad7cd1c5926c564de02b393934ed1f2d25d5efe20137  tests/test_secure_http_common_completeness.py
PYTHON 3.13.5 (main, Aug 10 2026, 12:06:59) [GCC 14.2.0]
GROUP H07 COLLECTED 15
test_h07_01_coherent_manifest_without_receipt_rejected (test_artifact_provenance.ProvenanceTests.test_h07_01_coherent_manifest_without_receipt_rejected) ... ok
test_h07_02_cross_mission_execution_action_and_checkpoint_identity (test_artifact_provenance.ProvenanceTests.test_h07_02_cross_mission_execution_action_and_checkpoint_identity) ... ok
test_h07_03_role_path_size_hash_summary_and_file_identity (test_artifact_provenance.ProvenanceTests.test_h07_03_role_path_size_hash_summary_and_file_identity) ... ok
test_h07_04_failed_and_uncertain_diagnostic_only (test_artifact_provenance.ProvenanceTests.test_h07_04_failed_and_uncertain_diagnostic_only) ... ok
test_h07_05_live_capture_crash_pre_finalize_and_preexisting (test_artifact_provenance.ProvenanceTests.test_h07_05_live_capture_crash_pre_finalize_and_preexisting) ... ok
test_h07_06_partial_restore_and_unattributed_file (test_artifact_provenance.ProvenanceTests.test_h07_06_partial_restore_and_unattributed_file) ... ok
test_h07_07_legacy_terminal_and_anchor_inconsistent (test_artifact_provenance.ProvenanceTests.test_h07_07_legacy_terminal_and_anchor_inconsistent) ... ok
test_h07_08_positive_consume_inspect_review_report_and_download (test_artifact_provenance.ProvenanceTests.test_h07_08_positive_consume_inspect_review_report_and_download) ... ok
test_h07_09_forged_review_finish_lab_and_inspect_no_effect (test_artifact_provenance.ProvenanceTests.test_h07_09_forged_review_finish_lab_and_inspect_no_effect) ... ok
test_h07_10_commit_rollback_no_receipt_crossref_gate_preserved (test_artifact_provenance.ProvenanceTests.test_h07_10_commit_rollback_no_receipt_crossref_gate_preserved) ... ok
test_h07_11_unconfirmed_success_and_review_not_in_context (test_artifact_provenance.ProvenanceTests.test_h07_11_unconfirmed_success_and_review_not_in_context) ... ok
test_h07_12_arbitrary_kind_and_event_payload_never_projected (test_artifact_provenance.ProvenanceTests.test_h07_12_arbitrary_kind_and_event_payload_never_projected) ... ok
test_h07_13_report_invalid_absent_or_dependency_missing_consistent (test_artifact_provenance.ProvenanceTests.test_h07_13_report_invalid_absent_or_dependency_missing_consistent) ... ok
test_h07_14_valid_report_independent_of_legacy_diagnostic (test_artifact_provenance.ProvenanceTests.test_h07_14_valid_report_independent_of_legacy_diagnostic) ... ok
test_h07_15_qualified_context_and_public_start_pause (test_artifact_provenance.ProvenanceTests.test_h07_15_qualified_context_and_public_start_pause) ... ok
GROUP_RESULT H07 METHODS 15 BODIES 15 PASS 15 FAIL 0 ERROR 0 SKIP 0
GROUP O21 COLLECTED 10

----------------------------------------------------------------------
Ran 15 tests in 1.461s

OK
test_o21_a_anchored_complete_ancestry_and_finish (test_artifact_provenance.ProvenanceTests.test_o21_a_anchored_complete_ancestry_and_finish) ... ok
test_o21_b_coverage_binding_without_h07_receipt (test_artifact_provenance.ProvenanceTests.test_o21_b_coverage_binding_without_h07_receipt) ... ok
test_o21_c_h07_valid_h08_incomplete_ancestry (test_artifact_provenance.ProvenanceTests.test_o21_c_h07_valid_h08_incomplete_ancestry) ... ok
test_o21_d_binding_tampered_after_seal (test_artifact_provenance.ProvenanceTests.test_o21_d_binding_tampered_after_seal) ... ok
test_o21_e_latest_unanchored_pass_and_revise_no_fallback (test_artifact_provenance.ProvenanceTests.test_o21_e_latest_unanchored_pass_and_revise_no_fallback) ... ok
test_o21_f_change_between_report_prepare_and_finalize (test_artifact_provenance.ProvenanceTests.test_o21_f_change_between_report_prepare_and_finalize) ... ok
test_o21_g_terminal_rollback_no_report_receipt (test_artifact_provenance.ProvenanceTests.test_o21_g_terminal_rollback_no_report_receipt) ... ok
test_o21_h_disagreeing_snapshot_context_refused (test_artifact_provenance.ProvenanceTests.test_o21_h_disagreeing_snapshot_context_refused) ... ok
test_o21_i_public_projections_hide_binding_and_label_eligibility (test_artifact_provenance.ProvenanceTests.test_o21_i_public_projections_hide_binding_and_label_eligibility) ... ok
test_o21_j_strict_json_real_summary_and_transitive_family (test_artifact_provenance.ProvenanceTests.test_o21_j_strict_json_real_summary_and_transitive_family) ... ok
GROUP_RESULT O21 METHODS 10 BODIES 10 PASS 10 FAIL 0 ERROR 0 SKIP 0
GROUP H08-unit COLLECTED 26

----------------------------------------------------------------------
Ran 10 tests in 1.459s

OK
test_claim (test_nz119_review_coverage.Coverage.test_claim) ... ok
test_complete (test_nz119_review_coverage.Coverage.test_complete) ... ok
test_csv (test_nz119_review_coverage.Coverage.test_csv) ... ok
test_cycle (test_nz119_review_coverage.Coverage.test_cycle) ... ok
test_deep_missing (test_nz119_review_coverage.Coverage.test_deep_missing) ... ok
test_digest (test_nz119_review_coverage.Coverage.test_digest) ... ok
test_export (test_nz119_review_coverage.Coverage.test_export) ... ok
test_family (test_nz119_review_coverage.Coverage.test_family) ... ok
test_fragment (test_nz119_review_coverage.Coverage.test_fragment) ... ok
test_identity (test_nz119_review_coverage.Coverage.test_identity) ... ok
test_latest_incomplete (test_nz119_review_coverage.Coverage.test_latest_incomplete) ... ok
test_latest_revise (test_nz119_review_coverage.Coverage.test_latest_revise) ... ok
test_legacy (test_nz119_review_coverage.Coverage.test_legacy) ... ok
test_no_response (test_nz119_review_coverage.Coverage.test_no_response) ... ok
test_o17_missing_dependency (test_nz119_review_coverage.Coverage.test_o17_missing_dependency) ... ok
test_o18_probative (test_nz119_review_coverage.Coverage.test_o18_probative) ... ok
test_o19_order_and_duplicate (test_nz119_review_coverage.Coverage.test_o19_order_and_duplicate) ... ok
test_o20_old_binding (test_nz119_review_coverage.Coverage.test_o20_old_binding) ... ok
test_o22_duplicate_and_extra (test_nz119_review_coverage.Coverage.test_o22_duplicate_and_extra) ... ok
test_optional (test_nz119_review_coverage.Coverage.test_optional) ... ok
test_required (test_nz119_review_coverage.Coverage.test_required) ... ok
test_review_summary_extra (test_nz119_review_coverage.Coverage.test_review_summary_extra) ... ok
test_transitive (test_nz119_review_coverage.Coverage.test_transitive) ... ok
test_truncated (test_nz119_review_coverage.Coverage.test_truncated) ... ok
test_unknown_route (test_nz119_review_coverage.Coverage.test_unknown_route) ... ok
test_unknown_scope (test_nz119_review_coverage.Coverage.test_unknown_scope) ... ok

----------------------------------------------------------------------
Ran 26 tests in 1.354s

OK
GROUP_RESULT H08-unit METHODS 26 BODIES 26 PASS 26 FAIL 0 ERROR 0 SKIP 0
GROUP H04-H06-focal COLLECTED 3
test_h04_no_crossref_consent (__main__.Focal.test_h04_no_crossref_consent) ... ok
test_h05_no_advisor_consent (__main__.Focal.test_h05_no_advisor_consent) ... ok
test_valid_json_content_length_truncation_not_positive (test_secure_http_common_completeness.CompletenessTests.test_valid_json_content_length_truncation_not_positive) ... ok

----------------------------------------------------------------------
Ran 3 tests in 0.048s

OK
GROUP_RESULT H04-H06-focal METHODS 3 BODIES 3 PASS 3 FAIL 0 ERROR 0 SKIP 0
BODIES_ENTERED 54 ['test_h07_01_coherent_manifest_without_receipt_rejected', 'test_h07_02_cross_mission_execution_action_and_checkpoint_identity', 'test_h07_03_role_path_size_hash_summary_and_file_identity', 'test_h07_04_failed_and_uncertain_diagnostic_only', 'test_h07_05_live_capture_crash_pre_finalize_and_preexisting', 'test_h07_06_partial_restore_and_unattributed_file', 'test_h07_07_legacy_terminal_and_anchor_inconsistent', 'test_h07_08_positive_consume_inspect_review_report_and_download', 'test_h07_09_forged_review_finish_lab_and_inspect_no_effect', 'test_h07_10_commit_rollback_no_receipt_crossref_gate_preserved', 'test_h07_11_unconfirmed_success_and_review_not_in_context', 'test_h07_12_arbitrary_kind_and_event_payload_never_projected', 'test_h07_13_report_invalid_absent_or_dependency_missing_consistent', 'test_h07_14_valid_report_independent_of_legacy_diagnostic', 'test_h07_15_qualified_context_and_public_start_pause', 'test_o21_a_anchored_complete_ancestry_and_finish', 'test_o21_b_coverage_binding_without_h07_receipt', 'test_o21_c_h07_valid_h08_incomplete_ancestry', 'test_o21_d_binding_tampered_after_seal', 'test_o21_e_latest_unanchored_pass_and_revise_no_fallback', 'test_o21_f_change_between_report_prepare_and_finalize', 'test_o21_g_terminal_rollback_no_report_receipt', 'test_o21_h_disagreeing_snapshot_context_refused', 'test_o21_i_public_projections_hide_binding_and_label_eligibility', 'test_o21_j_strict_json_real_summary_and_transitive_family', 'test_claim', 'test_complete', 'test_csv', 'test_cycle', 'test_deep_missing', 'test_digest', 'test_export', 'test_family', 'test_fragment', 'test_identity', 'test_latest_incomplete', 'test_latest_revise', 'test_legacy', 'test_no_response', 'test_o17_missing_dependency', 'test_o18_probative', 'test_o19_order_and_duplicate', 'test_o20_old_binding', 'test_o22_duplicate_and_extra', 'test_optional', 'test_required', 'test_review_summary_extra', 'test_transitive', 'test_truncated', 'test_unknown_route', 'test_unknown_scope', 'test_h04_no_crossref_consent', 'test_h05_no_advisor_consent', 'test_valid_json_content_length_truncation_not_positive']
FORBIDDEN_AUDIT_ATTEMPTS 0 []

EXIT=0
POST_SHA256
80da92ecba0f884a35c44545c11899eac5dd864e715bd3c95e48beeea4c55b88  autonomous_engine.py
6f53eb768e333846b31e1509c1a0c172b0d75023df543974c889e709380789ac  autonomous_tools.py
cdb3e9f6fa9606bf286f63ae7efd16914bd0eae37f2241809ac58421bb9b13d2  cle_budget.py
a46c69625bf92ea890d0f65a2dc55eb5c8a45dbaba5bf099d691f51172bdfe6d  engine.py
091c071f1458c77b11b629cfd5d894d282c5cc70b0b6c1b2f81c36546d07ec0a  engineering_specs.py
d04f665a3d5416cddd5c62a735bc2c3e6d2cfc555f22e4bab02f5cffa7c1f8cb  evidence_integrity.py
b10b0024d17702c112208cd20f2ae55c6e840476359228d2a3109c532f4e49c3  execution_authority.py
6c71ba0fa6a1927490cb6ed5560872aa3bcaee9c04bcd7ffc9b923ff78bcdd2b  experience_errors.py
e85577bafd8483344ac84d8127b8df97007b48eecdfc2e6a15c79b3eee217e40  experience_journal.py
bc541f1010502e1a04fd625f0cf18572b15e2ba5c5e442219f0742dafa87cc46  identity.py
c3dc211a1c11945a90fd6b66404a9d7a13c438a8a2a626cbb9bc4622e1729b5e  profile_guard.py
95eb51eed80f45a75366c8167a248ce6265b437e88e7f778930784c01d85e6e3  restricted_policy.py
d85caf04750fec9ac381a66f44a397b947fc9de7994065af138b58f4dbed5fa0  safe_artifacts.py
f90506262849ab034a79865ceef1704a750dddb4bdee69f549626a7241bf0608  secure_http.py
c55ef90a6a0ad63f0a1c31e7b113cbd970d61af2ab31c5b5ff8f68774c5abef6  security_control.py
8cd2b33d97c6ebdc5819bafdfda9c39b47daacbadd5dd09e62c33b884aaa9d8c  security_state.py
e38d2d286f2072bf2f259a377040135ae4128a148133d7edae6fc9b93dc7914b  stop_signal.py
b5493d64c0763b064b46a7bdcd4a85cb823f000b19fdbaead214b3b3d8f75741  storage_paths.py
3b303753657e4e661d4a4ce4c9355c363f74c1900157ab30b39547dba2dbede8  tests/test_artifact_provenance.py
497a905924fe2c6732148fdce5e4ef7730b2a69edc5e34c01e435859ba9928ed  tests/test_nz119_review_coverage.py
a0425b8073ab5dc4d994ad7cd1c5926c564de02b393934ed1f2d25d5efe20137  tests/test_secure_http_common_completeness.py
```

H07 15/15, O21 10/10, H08 unit 26/26, H04–H06 focal 3/3, total 54 bodies entered, 54 PASS, zero FAIL/ERROR/SKIP, exit 0. 21 pre/post SHA-256 identical; zero forbidden audit attempts. No real providers/network/credentials/operational DB/PC/WSL/CI/M130/main/merge/deployment. H07 classic/CLE/ExperienceReader, native admission and live application qualification remain HOLD. Learning OFF, Restricted, Free-only.
