# NZ-120 — H07 autonomous provenance fixture qualification

**Disposition: CANDIDATE_SYNTHETIC_PASS (10/10); not native admission or deployment.**  
Exact single parent: `86f22e799a884c69ce1293bd5a87c1b6206588cc` (NZ-116), tree `6af591f1a9e79357b79e7602ed244e39f333d46c`. New branch `candidate/nz120-h07-fixture`. Only this report and `tests/test_artifact_provenance.py` change. Product sources unchanged.

## Fixture correction and preflight

- NZ-116: missing secure_http.py dependency, 0/10 test bodies; NZ-118: import closure resolved, 0/10 bodies due to `tool=30` exceeding `autonomous_engine.LIMITS['tool']=(1,24,10)` (L30). These historical results remain distinct.
- Change tool budget to 24. Other fixture limits steps=40, local=20, seconds=3600 and default cloud=0 fit the same limits; public_network/lab booleans are explicit, lab readiness is synthetic. No product ceiling changed.
- Correct demonstrably inaccurate test-only pending setup: use the real fingerprint projection (kind/args/sorted evidence) from validate; charge steps and the appropriate local/cloud/tool bucket using ae.reserve (finish/stop exempt); record a real action_started event with the journal summary, rather than pointing to seq 1 (the mission-created event); append running attempt without replacing history; write actual journal action summary instead of '{}' to action.json. These mirror begin_action/run_loop without invoking a director. All ten test method bodies, including all assertions, remain byte-for-byte identical to NZ116.
- Reviewed claim/install/register_grant, old anchored schema absent result_binding until first action, real request/scope/lease arguments and identity, capture folder and manifest contract, finalize/receipt/checkpoint atomic transaction, review route distinction and mocked invoke, diagnostic-only and tamper cases, CLE absence, Crossref no-consent refusal. Existing synthetic fixture deliberately uses a gemini-labelled director in checkpoint for independent review; no cloud route/call authorized or invoked. No relaxation of product gates.
- Exact original 18 Git blobs fetched at parent, original staged bytes verified with Git blob SHA-1 and SHA-256 before fixture-only edit. secure_http.py blob `e513ae7986e8f0adc8d3e46061eb5426d6d1daba`. Static AST imports inspected (including dynamic importlib.import_module('autonomous_engine')); fixture stubs 13 effect-bearing modules: benchmark_policy, engineering_execution, data_engine, external_providers, gemini_api, intelligence_lab, python_lab, quotas, research_tools, tool_ecosystem, engine, capacity, export_guard. Stubs contain only synthetic constants, inert mocks/identity functions; actual provider/lab execution impossible within staged closure. Dormant cle_active_profile and specialist_tools not staged; import guard rejects both and credentials. Reviewed import-time initialization; no operational storage/profile initialization. Compile/AST only before campaign, no trial run.

## Original staged blobs

- `autonomous_engine.py`: `84ed67ddc5b0dd6fb855bb61049d1c44368682bf`
- `cle_budget.py`: `a4eb9e978ed63dc391dc66520b90b484804f9a18`
- `autonomous_tools.py`: `3f429ebecff0c886fe24a0c082cd55c9335954b1`
- `engineering_specs.py`: `83976472131ceb08b46e7edd5cf287edd2391e6b`
- `execution_authority.py`: `33694ac62f934ff49f947854dbf42d8c9f83035f`
- `evidence_integrity.py`: `961c675c3d18b029feb94ac84179d6f6a8b6caf0`
- `experience_journal.py`: `43cc47b7922d65d7b5b3582b5ed3440cce0f7055`
- `restricted_policy.py`: `f4ed54456b37e55617612e89a9b03c0a4590f230`
- `experience_errors.py`: `eabdba12f90d5823392188de59e35f8ae6a48da5`
- `safe_artifacts.py`: `b472cd587832dacfbdb4f00eebc3454a144fb41b`
- `identity.py`: `e0293de7b9f44ac65fd6b5ebb2701997e57a60b6`
- `profile_guard.py`: `4d9a34580383ef264a0a79c5c3efda6d6474be8b`
- `secure_http.py`: `e513ae7986e8f0adc8d3e46061eb5426d6d1daba`
- `stop_signal.py`: `00a61daab3bd85dfe53572ec146e9d4b692fec0d`
- `storage_paths.py`: `2a74a54b2cd6e0c559ae2f75166f3c374b893f3f`
- `security_state.py`: `ce11e0755341166730ad4385883d8051106b92c4`
- `security_control.py`: `4a771fa97ac09c55821747bbb8e1cfafb83e61d5`
- `tests/test_artifact_provenance.py`: `8293dc3342beccc96552e602ca18d4f68956ee94`

## Single isolated campaign

Linux cloud, Python -I -S -B, env cleared except PATH/locale/private HOME/TMPDIR and restricted startup policy. 17 exact product Python files + corrected original test; no credentials, no database copy. Test temporary database/workspace, fixture mocks, explicit audit guard denies real socket/DNS/subprocess/native library loads and SQLite outside private temp. No server, provider, CI, PC, WSL, M130. No retries. Audit guard is test instrumentation, not an OS sandbox or proof about a compromised host. No product changes. Runner below was temporary and not committed; run from staged source directory with private TMPDIR, HOME. 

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
sys.exit(0 if result.wasSuccessful() and len(entered)==10 and not blocked else 1)
```

## Actual complete log (pre/post SHA-256)

```text
PRE_SHA256
482dd1d75f2a90e204d83948d9583af958106e692b4f80215dcebbf6709fe41d  autonomous_engine.py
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
d7e78d04607bff575ca741b44f89a3acdc5ed8d51352de77dee71ca19f2195bb  tests/test_artifact_provenance.py
PYTHON 3.13.5 (main, Aug 10 2026, 12:06:59) [GCC 14.2.0]
COLLECTED 10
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

----------------------------------------------------------------------
Ran 10 tests in 3.154s

OK
METHODS 10 FAILURES 0 ERRORS 0 SKIP 0
BODIES_ENTERED 10 ['test_h07_01_coherent_manifest_without_receipt_rejected', 'test_h07_02_cross_mission_execution_action_and_checkpoint_identity', 'test_h07_03_role_path_size_hash_summary_and_file_identity', 'test_h07_04_failed_and_uncertain_diagnostic_only', 'test_h07_05_live_capture_crash_pre_finalize_and_preexisting', 'test_h07_06_partial_restore_and_unattributed_file', 'test_h07_07_legacy_terminal_and_anchor_inconsistent', 'test_h07_08_positive_consume_inspect_review_report_and_download', 'test_h07_09_forged_review_finish_lab_and_inspect_no_effect', 'test_h07_10_commit_rollback_no_receipt_crossref_gate_preserved']
FORBIDDEN_AUDIT_ATTEMPTS 0 []

EXIT=0
POST_SHA256
482dd1d75f2a90e204d83948d9583af958106e692b4f80215dcebbf6709fe41d  autonomous_engine.py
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
d7e78d04607bff575ca741b44f89a3acdc5ed8d51352de77dee71ca19f2195bb  tests/test_artifact_provenance.py
```

All 18 post/pre digests equal; 10 bodies actually entered, 10 PASS / 0 FAIL / 0 ERROR / 0 SKIP; exit 0. No forbidden audit attempts. H07 phase A candidate's focused synthetic oracles pass; independent static review, untested paths, real runtime/Windows and UI live remain outside qualification. H07 classic phase B, ExperienceReader/CLE and native admission remain HOLD; H04-H06 historical suites not rerun (H07-10 contains the Crossref negative oracle). No merge/deploy. Learning OFF, Restricted, Free-only.
