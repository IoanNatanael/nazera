# NZ-124 — H07 result projection (NZ-122 F01/F02)

Disposition: **CANDIDATE_SYNTHETIC_PASS — 15/15**. Parent exact `5026348c6b9c3d7991c7bace7f218c8e4d94fed0` (NZ-120), tree `61479f2993a3697bd682c8713187f9ed12dd0d8a`. Branch `candidate/nz124-h07-result-projection`. Exactly three authorized paths: autonomous_engine.py, tests/test_artifact_provenance.py, this document. No authority/schema/cap or database migration changes.

## F01 — decision context

Previously decision_state returned raw observations[-4:] irrespective of whether any result receipt existed. Arbitrary message under a benign kind, invented success and review_pass crossed the context boundary. New `_historical_observations` (L91) returns only a fixed UNCONFIRMED marker if history exists; no raw kind/message/step. `_historical_uncertain` similarly returns only conservative markers, not arbitrary fields; decision_state (L368) retains the existing bounded qualified evidence and review projections, context limit and permissions. Positive evidence/review summaries remain derived from real qualified records. No new egress or retrospective authority. Raw journal/checkpoint untouched; deterministic demo recovery's internal branch on action_failed remains raw and does not transmit context externally. CLE/ExperienceReader outside mandate, HOLD.

## F02 — result projection

Shared `_result_projection` (L99) used by list_missions/detail/start/pause. A report in completed/completed_unreviewed independently passes tools.verified_record on the original checkpoint, including exact anchored receipt, artifact identity/content, evidence dependency closure and linked pass review. Missing/invalid report or invalid root => interrupted/UNCONFIRMED (same in list/detail); valid report status derives from linked review_id rather than raw status. Unrelated legacy diagnostics and other unqualified records appear as role/id/status UNCONFIRMED separately; they do not invalidate a valid report whose own dependency closure is intact. No report advertised outside terminal checkpoint. Qualified evidence, reviews and diagnostic-only records still visible; no raw observations, raw success attempts, arbitrary checkpoint extension fields, raw result reasons or event payload. Public progress retains fixed safe lifecycle labels; unconfirmed terminal/unknown event kinds become historical_unconfirmed, all event details explicitly HISTORICAL_UNCONFIRMED. No retrospective event validation. Raw get/change/claim, journal, storage and actual action execution unchanged.

Caller trace: app.py at exact parent L181–185 options/list/detail/download; L292–300 create/start/pause. Create returns fresh empty result fields, not restoration of old results; download already checks exact receipt/closure. Start now projects the claimed snapshot (worker unchanged); pause projects the actual changed checkpoint. UI static/ui.js L280–323 reads existing status, reasons, inflight phase/kind, evidence/reviews/diagnostics/report and journal labels; no UI modification, no live UI qualification. History remains in database, not exposed as validated result; historical generic labels are deliberately conservative. recover calls list_missions and still interrupts running checkpoints; raw status is never rewritten by the projection. UI rendering of provenance_unconfirmed is not independently qualified; explicit metadata is present in returned API. No new endpoint.

## Oracles and preflight

NZ120 corrected fixture unchanged byte-for-byte, all ten existing test bodies and setup conserved. Added only H07-11..15: fake success/review and missing receipts; benign/arbitrary kinds, arbitrary message, attempts, uncertainty, raw journal event payload, extension, raw checkpoint preservation; invalid/absent report and missing dependency with list/detail agreement; valid report with separate legacy diagnostic and spoofed reviewed status; positive qualified evidence/review in actual decision context, projected start/pause with mocked thread, raw get retained. All tests actual SQLite in private temp + synthetic adapter mocks. Positive control for original Crossref no-consent refusal retained (H07-10); historical H04–H06 suites not rerun.

Fetched 18 original Git blobs at exact parent, compared byte-for-byte Git SHA1 and SHA256 before changes; secure_http.py blob e513ae7986e8f0adc8d3e46061eb5426d6d1daba. AST imports and dynamic importlib path inspected; no new imports. The two modified files compiled statically before campaign. Verified fixture tool=24, real claim/admission/scope, journal events and exact anchor, synthetic review and thread mocks. 13 in-fixture inert effect modules: benchmark_policy, engineering_execution, data_engine, external_providers, gemini_api, intelligence_lab, python_lab, quotas, research_tools, tool_ecosystem, engine, capacity, export_guard. Dormant cle_active_profile/specialist_tools and credentials import refused. No operational profile or database. Only 16 product dependencies unchanged; two modified files candidate bytes used in campaign. 

Original staged blob identities:
- `execution_authority.py`: `33694ac62f934ff49f947854dbf42d8c9f83035f`
- `evidence_integrity.py`: `961c675c3d18b029feb94ac84179d6f6a8b6caf0`
- `autonomous_engine.py`: `84ed67ddc5b0dd6fb855bb61049d1c44368682bf`
- `autonomous_tools.py`: `3f429ebecff0c886fe24a0c082cd55c9335954b1`
- `engineering_specs.py`: `83976472131ceb08b46e7edd5cf287edd2391e6b`
- `cle_budget.py`: `a4eb9e978ed63dc391dc66520b90b484804f9a18`
- `profile_guard.py`: `4d9a34580383ef264a0a79c5c3efda6d6474be8b`
- `experience_errors.py`: `eabdba12f90d5823392188de59e35f8ae6a48da5`
- `identity.py`: `e0293de7b9f44ac65fd6b5ebb2701997e57a60b6`
- `restricted_policy.py`: `f4ed54456b37e55617612e89a9b03c0a4590f230`
- `safe_artifacts.py`: `b472cd587832dacfbdb4f00eebc3454a144fb41b`
- `experience_journal.py`: `43cc47b7922d65d7b5b3582b5ed3440cce0f7055`
- `storage_paths.py`: `2a74a54b2cd6e0c559ae2f75166f3c374b893f3f`
- `tests/test_artifact_provenance.py`: `f5292a674659caf015de81ed7811692b03b8986f`
- `stop_signal.py`: `00a61daab3bd85dfe53572ec146e9d4b692fec0d`
- `secure_http.py`: `e513ae7986e8f0adc8d3e46061eb5426d6d1daba`
- `security_state.py`: `ce11e0755341166730ad4385883d8051106b92c4`
- `security_control.py`: `4a771fa97ac09c55821747bbb8e1cfafb83e61d5`

## One Linux cloud campaign

Python -I -S -B with cleared environment except PATH, locale, restricted policy and private HOME/TMPDIR. Same NZ120 runner with expected body count 15. Static tooling had no product import or test execution. Test instrumentation denies real network/socket/DNS/subprocess/native library loads and SQLite outside isolated temp; stubs avoid actual provider/lab execution. Guard is not OS sandbox qualification. No retry, CI, Windows, WSL, PC, M130, main, merge, deploy.

Temporary runner (not committed):
```python
import sys,unittest,os,sqlite3,socket,subprocess
from pathlib import Path
from urllib.parse import urlsplit,unquote
from importlib.abc import MetaPathFinder
work=Path.cwd()
private=Path(os.environ['TMPDIR']).resolve()
sys.path.insert(0,str(work))
sys.path.insert(0,str(work/'tests'))
blocked=[]
class DenyDormant(MetaPathFinder):
    def find_spec(self,fullname,path=None,target=None):
        if fullname.split('.')[0] in {'cle_active_profile','specialist_tools','credentials'}:
            blocked.append('import:'+fullname)
            raise ImportError('Forbidden dormant or credential import')
sys.meta_path.insert(0,DenyDormant())
def audit(event,args):
    denied=False
    if event=='sqlite3.connect':
        s=str(args[0]); p=unquote(urlsplit(s).path) if s.startswith('file:') else s
        denied=not Path(p).resolve().is_relative_to(private)
    elif event.startswith('socket.') or event in {'subprocess.Popen','os.system','os.exec','os.posix_spawn','os.fork','os.forkpty','ctypes.dlopen'}:
        denied=True
    elif event=='open' and isinstance(args[0],(str,bytes,os.PathLike)):
        p=Path(os.fsdecode(args[0])).absolute()
        flags=args[2] or 0
        if flags & (os.O_WRONLY|os.O_RDWR|os.O_CREAT|os.O_TRUNC|os.O_APPEND):
            denied=not p.is_relative_to(private) and not (not Path(os.fsdecode(args[0])).is_absolute() and p.is_relative_to(work))
        elif any(x in {'credentials.py','.env','.aws','.ssh'} for x in p.parts):
            denied=True
    if denied:
        blocked.append(event)
        raise PermissionError('Forbidden real effect: '+event)
sys.addaudithook(audit)
import test_artifact_provenance as test
entered=[]
def profile(frame,event,arg):
    if event=='call' and frame.f_code.co_filename==str(work/'tests/test_artifact_provenance.py') and frame.f_code.co_name.startswith('test_h07_'):
        entered.append(frame.f_code.co_name)
suite=unittest.defaultTestLoader.loadTestsFromModule(test)
print('PYTHON',sys.version.replace('\n',' '),flush=True)
print('COLLECTED',suite.countTestCases(),flush=True)
sys.setprofile(profile)
try:
    result=unittest.TextTestRunner(verbosity=2).run(suite)
finally:
    sys.setprofile(None)
print('METHODS',result.testsRun,'FAILURES',len(result.failures),'ERRORS',len(result.errors),'SKIP',len(result.skipped))
print('BODIES_ENTERED',len(entered),entered)
print('FORBIDDEN_AUDIT_ATTEMPTS',len(blocked),blocked)
sys.exit(0 if result.wasSuccessful() and len(entered)==15 and not blocked else 1)
```

Actual complete campaign log:
```text
PRE_SHA256
cbf98683b4e42e7fbf31fc6b6e3067a6a104c8e22ba8e1ac57fe3e369d6fb3d0  autonomous_engine.py
5877e5eea997ba3bb168b81b97a257e9df9a1f3422c2045a26649f26b33cc66f  autonomous_tools.py
cdb3e9f6fa9606bf286f63ae7efd16914bd0eae37f2241809ac58421bb9b13d2  cle_budget.py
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
5fd74b22af4bd3a873fdc6d81e3667095bf6c662a171d3897a31d7de3850f0b3  tests/test_artifact_provenance.py
PYTHON 3.13.5 (main, Aug 10 2026, 12:06:59) [GCC 14.2.0]
COLLECTED 15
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

----------------------------------------------------------------------
Ran 15 tests in 4.805s

OK
METHODS 15 FAILURES 0 ERRORS 0 SKIP 0
BODIES_ENTERED 15 ['test_h07_01_coherent_manifest_without_receipt_rejected', 'test_h07_02_cross_mission_execution_action_and_checkpoint_identity', 'test_h07_03_role_path_size_hash_summary_and_file_identity', 'test_h07_04_failed_and_uncertain_diagnostic_only', 'test_h07_05_live_capture_crash_pre_finalize_and_preexisting', 'test_h07_06_partial_restore_and_unattributed_file', 'test_h07_07_legacy_terminal_and_anchor_inconsistent', 'test_h07_08_positive_consume_inspect_review_report_and_download', 'test_h07_09_forged_review_finish_lab_and_inspect_no_effect', 'test_h07_10_commit_rollback_no_receipt_crossref_gate_preserved', 'test_h07_11_unconfirmed_success_and_review_not_in_context', 'test_h07_12_arbitrary_kind_and_event_payload_never_projected', 'test_h07_13_report_invalid_absent_or_dependency_missing_consistent', 'test_h07_14_valid_report_independent_of_legacy_diagnostic', 'test_h07_15_qualified_context_and_public_start_pause']
FORBIDDEN_AUDIT_ATTEMPTS 0 []

EXIT=0
POST_SHA256
cbf98683b4e42e7fbf31fc6b6e3067a6a104c8e22ba8e1ac57fe3e369d6fb3d0  autonomous_engine.py
5877e5eea997ba3bb168b81b97a257e9df9a1f3422c2045a26649f26b33cc66f  autonomous_tools.py
cdb3e9f6fa9606bf286f63ae7efd16914bd0eae37f2241809ac58421bb9b13d2  cle_budget.py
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
5fd74b22af4bd3a873fdc6d81e3667095bf6c662a171d3897a31d7de3850f0b3  tests/test_artifact_provenance.py
```

All 18 post/pre digests equal, 15 actual bodies, 15 PASS, 0 FAIL/ERROR/SKIP, exit 0, zero forbidden audit attempts. F01/F02 focused synthetic oracles pass; external independent review still required. Does not establish native/runtime admission, real UI qualification, protection against compromised host or full H07 closure outside the mandated paths. H08 independent, H07 classic/CLE/ExperienceReader HOLD. Learning OFF, Restricted, Free-only.
