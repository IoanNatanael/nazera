# NZ159 — H03 shared source-reader donor transplant

**HOLD_TEST_FIXTURE / H03_PARTIAL_SYNTHETIC / CANDIDATE_ONLY.** Exact parent NZ126 `e2cc8a3b42a01accafa30eab42fa87e52aeac108` tree `c51390e493ed0bb4e467ae9b942273d39d3f6e77`. Separate branch `candidate/nz159-h03-source-reader`. Donor `3203e23dbbe00adc5bb83e91c4a69f3691fa70a1`, source and four donor tests directly retrieved, donor hardening report verified. NZ154 separate report not found in registry main or accessible chat search; explicit H03-05–17 requirements in the mandate used. No assumption of final integration.

## Exact scope and compatibility

- Transplant donor shared `open_source` and delegation `open_artifact`, preserving existing pinned `_directory`, Windows verified handle transfer and POSIX descriptor-relative nofollow/nonblocking flags. Outer scope owns raw FD once; `os.fdopen(...,closefd=False)`, finally os.close(fd) even if wrapper construction fails. Parent handles remain held until child stream/FD release. No second path open.
- Preserve NZ126 read_snapshot limit, digest, size, identity=(dev,ino), before/after size/mtime/ino/link count and conditional dev/ctime checks, ResultCapture, writes and all receipt schema. In simulation publication compare stat after read while still on same source FD: after regular type and exact size/mtime/nlink/dev/ino/ctime. No cap changes, no final partial publish on source read/refusal/limit (existing staging strategy unchanged). No claimed physical filesystem transaction, native execution or unrestricted simulator.
- Read NZ155 exact `f7b7a50ad63973f326686511533c7e54ff4e76aa`: engineering_execution.py exact same blob `567e2cb7627264a836a72bfdfe875566c7214a2c`; safe_artifacts.py differs (NZ126 `b472cd587832dacfbdb4f00eebc3454a144fb41b`, NZ155 `067572cfa3a0fec37d0aa9e573d63299937fb088`). Reader section parts through read_snapshot byte-identical across those two bases. ClassicResultCapture exists in NZ155 only; NZ126 has ResultCapture. We preserve NZ126 ResultCapture and do not replace either file wholesale, do not introduce or edit NZ155 ClassicResultCapture. The focused reader delta is compatible at inspected exact source section; future integration and R2/R3 qualification separate and NOT_RUN, NZ155 unchanged.
- H03-F01 latent staging/receipt incompatibility deliberately not solved: existing ResultCapture records temporary stage-relative path and final rename changes inventory. H03-16 actually exercised publication inside ResultCapture using private synthetic files: final physical bytes exist but rows() refuses unattributed final inventory; no receipt/qualified output. Keep HOLD, no stage/receipt change or bypass.
- Restricted run and _run_impl deny simulate before effect, H03-17 verifies with actual policy and mocked sink/model. No changes to native registry or policy. No Windows real API, PC/WSL/WSB, provider, simulator process, CI, M130, main, merge/deploy. No actual OS HANDLE/ABI qualification, same-user/host compromise outside existing boundary. Learning OFF, Restricted, Free-only.

## Tests and result

Preflight: exact 19 baseline Python Git blobs + exact donor test blob `8dfbb1ecea357eed6f89f739adbe27f198017187`; 18 prior NZ126 manifest SHA values match (engineering_execution also pinned by Git blob), 21 Python sources incl runner compiled. Donor 4 test bodies exact byte prefix, H07-A 15 exact from NZ126. 13 extended H03 methods: 05 pinned parent substitution (private fixture); 06 parent reparse; 07 different final leaf path; 08 same HANDLE/FD no reopen; 09 dev/ino/ctime drift; 10 hard link/nonregular; 11 bounded growth and aggregate; 12 second file refusal no partial; 13 POSIX fdopen cleanup; 14 Windows parent/FD release; 15 H07 identity and ctime; 16 latent capture HOLD; 17 restricted denial. Native runtime/model/registry and export modules inert; actual engineering_execution under test, H07 normal 13 stubs and real temp ledger/capture. Runner guard adapted from NZ126 to permit only actual target engineering_execution, deny real runtime/models/registry/credentials, retains all socket, SQLite temp, subprocess and ctypes.dlopen guards. No real Win32 imports (fake modules).

**One actual Linux campaign, Python 3.13.5 -I -S -B:** 32 bodies entered, 28 PASS (H03 13/17 and H07-A 15/15), 4 ERROR, 0 FAIL/SKIP, 7.899s exit1. 0 forbidden audit attempts, 21/21 pre/post SHA256 equal. Original four donor tests PASS and all POSIX H03 tests PASS. H08/O21, H04–H06 not rerun.

Errors H03-06/07/08/14 all originate in synthetic wintypes stub missing LPWSTR at Win32 argtypes initialization, before actual mocked handle creation. No product defect demonstrated by these errors, but corresponding Windows oracles not qualified. Static review also identifies missing fake `ctypes.byref` for the synthetic parent output array; after the sole campaign corrected **only fixture definitions** (LPWSTR inert signature placeholder, byref identity for fake array); no product delta, no oracle relaxation, no guard relaxation. Final test file **NOT_RUN**, no retry or 32/32 claim. Original tested fixture SHA256 `eb7a924e01015059c6ae76fece4e0ce10ad321cf5644426245079f62286ad157`; final fixture SHA256 `3ab65c2b11b478893850ff6978f9b3d24da301ac9955b9e03ef535a85b541489` (AST parse only). Product SHA exactly tested. Separate qualified campaign required for final Windows mock fixture plus independent native Windows validation if ever authorized. H03 remains partial synthetic/HOLD; H03-F01 staging/receipt HOLD unchanged.

## Exact source blob identities

- autonomous_engine.py: 29d3f609cb3972ff9fdf4749f511a82b4eab53b3
- autonomous_tools.py: 2f930cf18a5123d451e902f755c83af249502b3e
- cle_budget.py: a4eb9e978ed63dc391dc66520b90b484804f9a18
- engineering_specs.py: 83976472131ceb08b46e7edd5cf287edd2391e6b
- evidence_integrity.py: 961c675c3d18b029feb94ac84179d6f6a8b6caf0
- execution_authority.py: 33694ac62f934ff49f947854dbf42d8c9f83035f
- experience_errors.py: eabdba12f90d5823392188de59e35f8ae6a48da5
- experience_journal.py: 43cc47b7922d65d7b5b3582b5ed3440cce0f7055
- identity.py: e0293de7b9f44ac65fd6b5ebb2701997e57a60b6
- profile_guard.py: 4d9a34580383ef264a0a79c5c3efda6d6474be8b
- restricted_policy.py: f4ed54456b37e55617612e89a9b03c0a4590f230
- secure_http.py: e513ae7986e8f0adc8d3e46061eb5426d6d1daba
- security_control.py: 4a771fa97ac09c55821747bbb8e1cfafb83e61d5
- security_state.py: ce11e0755341166730ad4385883d8051106b92c4
- stop_signal.py: 00a61daab3bd85dfe53572ec146e9d4b692fec0d
- storage_paths.py: 2a74a54b2cd6e0c559ae2f75166f3c374b893f3f
- tests/test_artifact_provenance.py: 7e3b64dedad8715ca38024a1f4303e9ccad0a1d9
- safe_artifacts.py: b472cd587832dacfbdb4f00eebc3454a144fb41b
- engineering_execution.py: 567e2cb7627264a836a72bfdfe875566c7214a2c

## Exact temporary runner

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
        if fullname.split('.')[0] in {'cle_active_profile','specialist_tools','credentials','engine','gemini_api','external_providers','python_lab','engineering_runtime','engineering_models','native_registry','export_guard','research_tools','data_engine','semantic_memory'}:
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
# Real publication adapter, inert simulator/registry/runtime modules.
from types import ModuleType
class EngineeringFailure(Exception):
    def __init__(self,code,detail=None):
        self.code=code;self.detail=detail
        super().__init__(code)
def forbidden(*args,**kw):
    blocked.append('native or registry port');raise AssertionError('Forbidden effect')
runtime=ModuleType('engineering_runtime')
runtime.EngineeringFailure=EngineeringFailure
runtime.catalog=runtime.discover=runtime.Runner=forbidden
models=ModuleType('engineering_models');models.run=forbidden
registry=ModuleType('native_registry');registry.approved=forbidden
export=ModuleType('export_guard');export.checked_bytes=lambda b:b
export.checked_text=lambda s:s;export.diagnostic=str;export.permitted=lambda b:True
sys.modules.update(engineering_runtime=runtime,engineering_models=models,native_registry=registry,export_guard=export)
import test_engineering_publication_contract as h03
import test_artifact_provenance as provenance
loader=unittest.defaultTestLoader
groups={
 'H03':unittest.TestSuite([loader.loadTestsFromTestCase(h03.EngineeringPublicationContract),
       unittest.TestSuite(h03.ExtendedPublicationContract(n) for n in loader.getTestCaseNames(h03.ExtendedPublicationContract) if n.startswith('test_h03_'))]),
 'H07-A':unittest.TestSuite(provenance.ProvenanceTests(n) for n in loader.getTestCaseNames(provenance.ProvenanceTests) if n.startswith('test_h07_'))
}
entered=[]
def profile(frame,event,arg):
    if event=='call' and frame.f_code.co_filename in (str(work/'tests/test_engineering_publication_contract.py'),str(work/'tests/test_artifact_provenance.py')) and frame.f_code.co_name.startswith('test_'):
        entered.append(frame.f_code.co_name)
print('PYTHON',sys.version.replace('\n',' '),flush=True)
counts={k:v.countTestCases() for k,v in groups.items()}
print('COLLECTED',counts,flush=True)
assert counts=={'H03':17,'H07-A':15}
sys.setprofile(profile)
try:result=unittest.TextTestRunner(verbosity=2).run(unittest.TestSuite(groups.values()))
finally:sys.setprofile(None)
print('METHODS',result.testsRun,'PASS',result.testsRun-len(result.failures)-len(result.errors)-len(result.skipped),'FAIL',len(result.failures),'ERROR',len(result.errors),'SKIP',len(result.skipped))
print('BODIES_ENTERED',len(entered),entered)
print('FORBIDDEN_AUDIT_ATTEMPTS',len(blocked),blocked)
sys.exit(0 if result.wasSuccessful() and len(entered)==32 and not blocked and not result.skipped else 1)
```

## Actual full campaign log

```text
PRE_SHA256
80da92ecba0f884a35c44545c11899eac5dd864e715bd3c95e48beeea4c55b88  autonomous_engine.py
6f53eb768e333846b31e1509c1a0c172b0d75023df543974c889e709380789ac  autonomous_tools.py
cdb3e9f6fa9606bf286f63ae7efd16914bd0eae37f2241809ac58421bb9b13d2  cle_budget.py
0b95a0356eea8db554ccf62afa28e30f54856645affa91004b1c55f775e4ebc6  engineering_execution.py
091c071f1458c77b11b629cfd5d894d282c5cc70b0b6c1b2f81c36546d07ec0a  engineering_specs.py
d04f665a3d5416cddd5c62a735bc2c3e6d2cfc555f22e4bab02f5cffa7c1f8cb  evidence_integrity.py
b10b0024d17702c112208cd20f2ae55c6e840476359228d2a3109c532f4e49c3  execution_authority.py
6c71ba0fa6a1927490cb6ed5560872aa3bcaee9c04bcd7ffc9b923ff78bcdd2b  experience_errors.py
e85577bafd8483344ac84d8127b8df97007b48eecdfc2e6a15c79b3eee217e40  experience_journal.py
bc541f1010502e1a04fd625f0cf18572b15e2ba5c5e442219f0742dafa87cc46  identity.py
c3dc211a1c11945a90fd6b66404a9d7a13c438a8a2a626cbb9bc4622e1729b5e  profile_guard.py
95eb51eed80f45a75366c8167a248ce6265b437e88e7f778930784c01d85e6e3  restricted_policy.py
2d4c7941fe8171bf84e513efda4ebb4697a9abc5965639824c3eb6b864cc83ba  runner.py
8d8b016df8c828be94d89308541d4b1621b9b5e2f1869b36b9a65fc83ccade92  safe_artifacts.py
f90506262849ab034a79865ceef1704a750dddb4bdee69f549626a7241bf0608  secure_http.py
c55ef90a6a0ad63f0a1c31e7b113cbd970d61af2ab31c5b5ff8f68774c5abef6  security_control.py
8cd2b33d97c6ebdc5819bafdfda9c39b47daacbadd5dd09e62c33b884aaa9d8c  security_state.py
e38d2d286f2072bf2f259a377040135ae4128a148133d7edae6fc9b93dc7914b  stop_signal.py
b5493d64c0763b064b46a7bdcd4a85cb823f000b19fdbaead214b3b3d8f75741  storage_paths.py
3b303753657e4e661d4a4ce4c9355c363f74c1900157ab30b39547dba2dbede8  tests/test_artifact_provenance.py
eb7a924e01015059c6ae76fece4e0ce10ad321cf5644426245079f62286ad157  tests/test_engineering_publication_contract.py
CAMPAIGN
test_common_source_reader_verifies_digest (test_engineering_publication_contract.EngineeringPublicationContract.test_common_source_reader_verifies_digest) ... PYTHON 3.13.5 (main, Aug 10 2026, 12:06:59) [GCC 14.2.0]
COLLECTED {'H03': 17, 'H07-A': 15}
ok
test_published_bytes_and_receipt_match (test_engineering_publication_contract.EngineeringPublicationContract.test_published_bytes_and_receipt_match) ... ok
test_reader_refusal_has_no_publication (test_engineering_publication_contract.EngineeringPublicationContract.test_reader_refusal_has_no_publication) ... ok
test_size_limit_has_no_publication (test_engineering_publication_contract.EngineeringPublicationContract.test_size_limit_has_no_publication) ... ok
test_h03_05_parent_substitution_uses_pinned_directory (test_engineering_publication_contract.ExtendedPublicationContract.test_h03_05_parent_substitution_uses_pinned_directory) ... ok
test_h03_06_windows_parent_reparse_refused (test_engineering_publication_contract.ExtendedPublicationContract.test_h03_06_windows_parent_reparse_refused) ... ERROR
test_h03_07_windows_leaf_wrong_final_path_refused (test_engineering_publication_contract.ExtendedPublicationContract.test_h03_07_windows_leaf_wrong_final_path_refused) ... ERROR
test_h03_08_same_windows_handle_no_reopen (test_engineering_publication_contract.ExtendedPublicationContract.test_h03_08_same_windows_handle_no_reopen) ... ERROR
test_h03_09_identity_and_ctime_drift_denied_publication (test_engineering_publication_contract.ExtendedPublicationContract.test_h03_09_identity_and_ctime_drift_denied_publication) ... ok
test_h03_10_hardlink_nonregular_denied (test_engineering_publication_contract.ExtendedPublicationContract.test_h03_10_hardlink_nonregular_denied) ... ok
test_h03_11_growth_aggregate_bounds (test_engineering_publication_contract.ExtendedPublicationContract.test_h03_11_growth_aggregate_bounds) ... ok
test_h03_12_second_file_refusal_no_partial_final (test_engineering_publication_contract.ExtendedPublicationContract.test_h03_12_second_file_refusal_no_partial_final) ... ok
test_h03_13_fdopen_failure_single_close_posix (test_engineering_publication_contract.ExtendedPublicationContract.test_h03_13_fdopen_failure_single_close_posix) ... ok
test_h03_14_windows_parent_release_if_fdopen_fails (test_engineering_publication_contract.ExtendedPublicationContract.test_h03_14_windows_parent_release_if_fdopen_fails) ... ERROR
test_h03_15_h07_identity_and_ctime_preserved (test_engineering_publication_contract.ExtendedPublicationContract.test_h03_15_h07_identity_and_ctime_preserved) ... ok
test_h03_16_staging_capture_remains_unqualified (test_engineering_publication_contract.ExtendedPublicationContract.test_h03_16_staging_capture_remains_unqualified) ... ok
test_h03_17_restricted_simulate_deny_before_effect (test_engineering_publication_contract.ExtendedPublicationContract.test_h03_17_restricted_simulate_deny_before_effect) ... ok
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

======================================================================
ERROR: test_h03_06_windows_parent_reparse_refused (test_engineering_publication_contract.ExtendedPublicationContract.test_h03_06_windows_parent_reparse_refused)
----------------------------------------------------------------------
Traceback (most recent call last):
  File "/tmp/nz159.kXga3917/tests/test_engineering_publication_contract.py", line 159, in test_h03_06_windows_parent_reparse_refused
    with safe_artifacts.open_source(self.scratch,'case/result.txt'):self.fail('reparse opened')
         ~~~~~~~~~~~~~~~~~~~~~~~~~~^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "/usr/lib/python3.13/contextlib.py", line 141, in __enter__
    return next(self.gen)
  File "/tmp/nz159.kXga3917/safe_artifacts.py", line 158, in open_source
    with _directory(root,tokens[:-1]) as (path,dirfd):
         ~~~~~~~~~~^^^^^^^^^^^^^^^^^^
  File "/usr/lib/python3.13/contextlib.py", line 141, in __enter__
    return next(self.gen)
  File "/tmp/nz159.kXga3917/safe_artifacts.py", line 115, in _directory
    final.argtypes=(wt.HANDLE,wt.LPWSTR,wt.DWORD,wt.DWORD);final.restype=wt.DWORD
                              ^^^^^^^^^
AttributeError: module 'ctypes.wintypes' has no attribute 'LPWSTR'. Did you mean: 'LPCWSTR'?

======================================================================
ERROR: test_h03_07_windows_leaf_wrong_final_path_refused (test_engineering_publication_contract.ExtendedPublicationContract.test_h03_07_windows_leaf_wrong_final_path_refused)
----------------------------------------------------------------------
Traceback (most recent call last):
  File "/tmp/nz159.kXga3917/tests/test_engineering_publication_contract.py", line 168, in test_h03_07_windows_leaf_wrong_final_path_refused
    execution.open_windows_artifact(self.source)
    ~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~^^^^^^^^^^^^^
  File "/tmp/nz159.kXga3917/engineering_execution.py", line 46, in open_windows_artifact
    final_path.argtypes=(wt.HANDLE,wt.LPWSTR,wt.DWORD,wt.DWORD)
                                   ^^^^^^^^^
AttributeError: module 'ctypes.wintypes' has no attribute 'LPWSTR'. Did you mean: 'LPCWSTR'?

======================================================================
ERROR: test_h03_08_same_windows_handle_no_reopen (test_engineering_publication_contract.ExtendedPublicationContract.test_h03_08_same_windows_handle_no_reopen)
----------------------------------------------------------------------
Traceback (most recent call last):
  File "/tmp/nz159.kXga3917/tests/test_engineering_publication_contract.py", line 178, in test_h03_08_same_windows_handle_no_reopen
    with safe_artifacts.open_source(self.scratch,'case/result.txt') as reader:
         ~~~~~~~~~~~~~~~~~~~~~~~~~~^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "/usr/lib/python3.13/contextlib.py", line 141, in __enter__
    return next(self.gen)
  File "/tmp/nz159.kXga3917/safe_artifacts.py", line 158, in open_source
    with _directory(root,tokens[:-1]) as (path,dirfd):
         ~~~~~~~~~~^^^^^^^^^^^^^^^^^^
  File "/usr/lib/python3.13/contextlib.py", line 141, in __enter__
    return next(self.gen)
  File "/tmp/nz159.kXga3917/safe_artifacts.py", line 115, in _directory
    final.argtypes=(wt.HANDLE,wt.LPWSTR,wt.DWORD,wt.DWORD);final.restype=wt.DWORD
                              ^^^^^^^^^
AttributeError: module 'ctypes.wintypes' has no attribute 'LPWSTR'. Did you mean: 'LPCWSTR'?

======================================================================
ERROR: test_h03_14_windows_parent_release_if_fdopen_fails (test_engineering_publication_contract.ExtendedPublicationContract.test_h03_14_windows_parent_release_if_fdopen_fails)
----------------------------------------------------------------------
Traceback (most recent call last):
  File "/tmp/nz159.kXga3917/tests/test_engineering_publication_contract.py", line 259, in test_h03_14_windows_parent_release_if_fdopen_fails
    with safe_artifacts.open_source(self.scratch,'case/result.txt'):self.fail('stream failed')
         ~~~~~~~~~~~~~~~~~~~~~~~~~~^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "/usr/lib/python3.13/contextlib.py", line 141, in __enter__
    return next(self.gen)
  File "/tmp/nz159.kXga3917/safe_artifacts.py", line 158, in open_source
    with _directory(root,tokens[:-1]) as (path,dirfd):
         ~~~~~~~~~~^^^^^^^^^^^^^^^^^^
  File "/usr/lib/python3.13/contextlib.py", line 141, in __enter__
    return next(self.gen)
  File "/tmp/nz159.kXga3917/safe_artifacts.py", line 115, in _directory
    final.argtypes=(wt.HANDLE,wt.LPWSTR,wt.DWORD,wt.DWORD);final.restype=wt.DWORD
                              ^^^^^^^^^
AttributeError: module 'ctypes.wintypes' has no attribute 'LPWSTR'. Did you mean: 'LPCWSTR'?

----------------------------------------------------------------------
Ran 32 tests in 7.899s

FAILED (errors=4)
METHODS 32 PASS 28 FAIL 0 ERROR 4 SKIP 0
BODIES_ENTERED 32 ['test_common_source_reader_verifies_digest', 'test_published_bytes_and_receipt_match', 'test_reader_refusal_has_no_publication', 'test_size_limit_has_no_publication', 'test_h03_05_parent_substitution_uses_pinned_directory', 'test_h03_06_windows_parent_reparse_refused', 'test_h03_07_windows_leaf_wrong_final_path_refused', 'test_h03_08_same_windows_handle_no_reopen', 'test_h03_09_identity_and_ctime_drift_denied_publication', 'test_h03_10_hardlink_nonregular_denied', 'test_h03_11_growth_aggregate_bounds', 'test_h03_12_second_file_refusal_no_partial_final', 'test_h03_13_fdopen_failure_single_close_posix', 'test_h03_14_windows_parent_release_if_fdopen_fails', 'test_h03_15_h07_identity_and_ctime_preserved', 'test_h03_16_staging_capture_remains_unqualified', 'test_h03_17_restricted_simulate_deny_before_effect', 'test_h07_01_coherent_manifest_without_receipt_rejected', 'test_h07_02_cross_mission_execution_action_and_checkpoint_identity', 'test_h07_03_role_path_size_hash_summary_and_file_identity', 'test_h07_04_failed_and_uncertain_diagnostic_only', 'test_h07_05_live_capture_crash_pre_finalize_and_preexisting', 'test_h07_06_partial_restore_and_unattributed_file', 'test_h07_07_legacy_terminal_and_anchor_inconsistent', 'test_h07_08_positive_consume_inspect_review_report_and_download', 'test_h07_09_forged_review_finish_lab_and_inspect_no_effect', 'test_h07_10_commit_rollback_no_receipt_crossref_gate_preserved', 'test_h07_11_unconfirmed_success_and_review_not_in_context', 'test_h07_12_arbitrary_kind_and_event_payload_never_projected', 'test_h07_13_report_invalid_absent_or_dependency_missing_consistent', 'test_h07_14_valid_report_independent_of_legacy_diagnostic', 'test_h07_15_qualified_context_and_public_start_pause']
FORBIDDEN_AUDIT_ATTEMPTS 0 []
PYTHON_EXIT=1
POST_SHA256
80da92ecba0f884a35c44545c11899eac5dd864e715bd3c95e48beeea4c55b88  autonomous_engine.py
6f53eb768e333846b31e1509c1a0c172b0d75023df543974c889e709380789ac  autonomous_tools.py
cdb3e9f6fa9606bf286f63ae7efd16914bd0eae37f2241809ac58421bb9b13d2  cle_budget.py
0b95a0356eea8db554ccf62afa28e30f54856645affa91004b1c55f775e4ebc6  engineering_execution.py
091c071f1458c77b11b629cfd5d894d282c5cc70b0b6c1b2f81c36546d07ec0a  engineering_specs.py
d04f665a3d5416cddd5c62a735bc2c3e6d2cfc555f22e4bab02f5cffa7c1f8cb  evidence_integrity.py
b10b0024d17702c112208cd20f2ae55c6e840476359228d2a3109c532f4e49c3  execution_authority.py
6c71ba0fa6a1927490cb6ed5560872aa3bcaee9c04bcd7ffc9b923ff78bcdd2b  experience_errors.py
e85577bafd8483344ac84d8127b8df97007b48eecdfc2e6a15c79b3eee217e40  experience_journal.py
bc541f1010502e1a04fd625f0cf18572b15e2ba5c5e442219f0742dafa87cc46  identity.py
c3dc211a1c11945a90fd6b66404a9d7a13c438a8a2a626cbb9bc4622e1729b5e  profile_guard.py
95eb51eed80f45a75366c8167a248ce6265b437e88e7f778930784c01d85e6e3  restricted_policy.py
2d4c7941fe8171bf84e513efda4ebb4697a9abc5965639824c3eb6b864cc83ba  runner.py
8d8b016df8c828be94d89308541d4b1621b9b5e2f1869b36b9a65fc83ccade92  safe_artifacts.py
f90506262849ab034a79865ceef1704a750dddb4bdee69f549626a7241bf0608  secure_http.py
c55ef90a6a0ad63f0a1c31e7b113cbd970d61af2ab31c5b5ff8f68774c5abef6  security_control.py
8cd2b33d97c6ebdc5819bafdfda9c39b47daacbadd5dd09e62c33b884aaa9d8c  security_state.py
e38d2d286f2072bf2f259a377040135ae4128a148133d7edae6fc9b93dc7914b  stop_signal.py
b5493d64c0763b064b46a7bdcd4a85cb823f000b19fdbaead214b3b3d8f75741  storage_paths.py
3b303753657e4e661d4a4ce4c9355c363f74c1900157ab30b39547dba2dbede8  tests/test_artifact_provenance.py
eb7a924e01015059c6ae76fece4e0ce10ad321cf5644426245079f62286ad157  tests/test_engineering_publication_contract.py
```
