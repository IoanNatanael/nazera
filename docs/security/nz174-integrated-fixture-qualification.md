# NZ174 - fixture-only integration qualification

Verdict: **HOLD_INT_QUALIFICATION**. Historical errors corrected 5/5; INT Python 2/7 reported PASS, 5 ERROR, 6 denied audit events; INT02 VM NOT_RUN (launcher exit 127). No retry, no modifications after campaign. Not an integrated GO.

Parent NZ172 `dd81dd0fc74cfbdb9848b318f7bf2a3b652d6170`, tree `a3abd78b09fffcad59fb4309303912c0d1b89332`; NZ170 `e16a060f8bec67d9e9d78de7f1d63df56483c511`. Recursive tree comparison NZ172 vs NZ170 exactly adds tests/test_hardening_integration.py, tests/test_hardening_integration_ui.js and docs/security/nz172-integration-oracles.md. All product blobs identical. 42 staged repository blobs verified SHA-1 using Git object encoding before edits; all Python compile and Node syntax checks PASS. No desktop. Linux Python 3.13.5 -I -S -B, private temporary DB/workspace and separate processes.

## Exact authorized fixture corrections

- R09 extracts actual _valid_token and _header_token together with Handler.do_GET; proper Message headers and synthetic volatile session. Existing list/detail/download and stale URL assertions preserved.
- H04-10 adds canonical H07 action route=None, reason, fingerprint computed with actual dump, exact projected checkpoint and unique synthetic action ID. Existing no-consent refusal, approved actual research adapter and other route assertions unchanged.
- H04-11 and H05 API use existing pairing CODE/SESSION fixture values, actual _issue_pair and _consume_pair, actual authentication (no public TOKEN and no always-true token predicate). For H05 API the integrated public projection does not expose internal consent. Preserve the original receipt assertion against the exact persisted planning mission, not a forged public receipt; additionally assert public consent absent. The historical fixture has no result ledger; real digest helper resolves import, conn denies unavailable ledger so real public_mission produces HOLD rather than invoking forbidden storage; no assertion replaced by a mocked success. make_plan receives the same raw persisted checkpoint as the real worker, not public projection.
- NZ114 Coexistence runner changes only credential setup in its method, selector selects the four historically failing methods; all method assertions preserved. Exact adapted runner below.
- INT03 fixture uses COUNT(*) before optional result_binding column exists, preserving zero reservations assertion and no artificial migration. Other INT methods and JS unchanged. No product modifications.

## Campaign result (not combined qualification)

| Group | Entered | PASS | FAIL | ERROR | SKIP | Exit | Denied audit events |
|---|---:|---:|---:|---:|---:|---:|---:|
| R09 | 1 | 1 | 0 | 0 | 0 | 0 | 0 |
| H04-10/11, H05 API, Coexistence | 4 | 4 | 0 | 0 | 0 | 0 | 0 |
| INT01/03-08 | 7 | 2 | 0 | 5 | 0 | 1 | 6 |
| INT02 Node VM | 0 | 0 | - | - | - | 127 | not executed |

Total 12 distinct Python bodies, 7 PASS, 5 ERROR; 46 staged source/harness SHA256 pre/post identical after each group and final. H04-H06 runner recorded 0 socket/DNS/connect/subprocess calls. Audit attempts in INT were blocked (six open events); do not claim zero forbidden attempts, or that INT04 is qualified despite its unittest pass. INT03 reported PASS. INT01/05/06/08 encountered UncertainExecution during first classic capture; INT07 SecurityDenied classic_input_reconciliation_required during manual input publication. Exact static explanation: INT runner reused the NZ171 H04 audit prefix; its write filter resolves relative paths against cwd, denying descriptor-relative staging filenames even when the pinned directory is in private TMPDIR. safe_artifacts.py L283-286 uses relative stage name and dir_fd on POSIX; the stricter H04 guard cannot resolve dir_fd from Python audit event (only path/mode/flags), unlike NZ171 Classic guard's relative staging allowance. Six blocked open events and positive Classic R09 with its historical guard support this harness-incompatibility diagnosis, but event path/args were not recorded so individual event attribution is unconfirmed. Errors are not proof of product defect or bypass; no affected INT oracle closure. INT04 expected uncertainty may be confounded by audit denial, so no independent positive result for that case. No guard was relaxed after failure. Preflight Node v24.24.0 and syntax both succeeded under cloud PATH; sanitized execution PATH=/usr/bin:/bin lacks node, so VM launcher exit127 before JS body. No rerun even of VM; no post-run fixture changes. Separately authorize corrective campaign with original guard suitable for descriptor-relative private captures and explicit verified Node path. Do not relax protection for actual host effects.

NZ171 original 201/206 PASS, 5 ERROR, zero forbidden remains a separate recorded campaign. 5/5 old errors now pass on unchanged product with revised fixtures; no claim of 213/213 or full integrated qualification. H03-F01 staging/capture HOLD, R3-B manual plan HOLD; physical/OS identity/native qualification HOLD. No real network/provider/credentials/server/PC/WSL/WSB/M130/CI/main/merge/deployment. Learning OFF, Restricted, Free-only.

## Exact changed fixture blobs and SHA256

```
tests/test_classic_artifact_provenance.py 66ec9cd1ab48b4ab171a9faf3dda61ceb084e293 08f3bdc638952ad4e43ec1e53b61ba8b4c1eda80ffdb64bb12a4a68a3e08caf4
tests/test_crossref_disclosure.py 70292f3f03361251863bb2953921fec78a268a75 9b173ceecf42cda3715b8803969c8b727fb7e8449043bb798ee8d9cd729ca6f9
tests/test_classic_advisor_consent.py 9bac28ddd5411b525538cec876ad9a3e4676c8d4 6a7ed53d8c8beb3e4c393b5844d26f4aaa55bf8b42edb8ed897aaf080e1ef39b
tests/test_hardening_integration.py d9fcb894d593b637926cfdf73c60994b41224fe9 0e78778742ad7d46f45c7a8500c41ca3f21096494f854f94bbfe83c6aeb93531
```

## Complete actual output, including manifest and post-check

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
5d09e3dafafe52fcc79e5aa08d5bc936be1d5d3aafa18231de3304cac3dcd8ba  ./guard_h04_h06.py
e97f29bf315d66c8fa2e1d6539c5923336c7e74acbe724c49fe1933ed350585f  ./http_routes.py
bc541f1010502e1a04fd625f0cf18572b15e2ba5c5e442219f0742dafa87cc46  ./identity.py
3ed32ae5eb84b6d775156d7ac2c4f2860bd6d9bd3787c0e69427dd06dba17c1a  ./model_family.py
c3dc211a1c11945a90fd6b66404a9d7a13c438a8a2a626cbb9bc4622e1729b5e  ./profile_guard.py
cf822c41f87abfb8518f86422d0f5aa27b7a5e286d8b8e1ea38060ee8628c572  ./research_tools.py
95eb51eed80f45a75366c8167a248ce6265b437e88e7f778930784c01d85e6e3  ./restricted_policy.py
293a62ea3133ff63e704b122415e7584a43dffa479a1f265698e67594c437e31  ./runner_classic.py
a27e47f975e0b2ccd27328f7e17d89003f107a2af86d3ed74d1e1ff3d741f9d1  ./runner_h04_h06.py
64b743db9593c3db35372b3ef60102db0d3458fcf19bfb31a4796978ecb1812d  ./runner_int.py
05d05f87e4cc4febb391a8bc05315c5e6d3ce6a0fd6a242ecc2775581fefa44a  ./safe_artifacts.py
f90506262849ab034a79865ceef1704a750dddb4bdee69f549626a7241bf0608  ./secure_http.py
5ddbd139deee0669dab0a9f66c38046b5f2a5bf7b8d399471bcdf716b99e3411  ./security_control.py
8cd2b33d97c6ebdc5819bafdfda9c39b47daacbadd5dd09e62c33b884aaa9d8c  ./security_state.py
83197a5d33841dddd015a61b26f2ea3b64cb786f2b5373c638dfa582af926fa9  ./static/index.html
204447f243fcb1655245c388b19ad17c74033a2cd2d10a549e22c367284a162a  ./static/ui.js
e38d2d286f2072bf2f259a377040135ae4128a148133d7edae6fc9b93dc7914b  ./stop_signal.py
b5493d64c0763b064b46a7bdcd4a85cb823f000b19fdbaead214b3b3d8f75741  ./storage_paths.py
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
===== runner_classic.py =====
PYTHON 3.13.5 (main, Aug 10 2026, 12:06:59) [GCC 14.2.0]
COLLECTED 1
test_r09_list_detail_download_share_virtual_identity (test_classic_artifact_provenance.ClassicProvenance.test_r09_list_detail_download_share_virtual_identity) ... ok

----------------------------------------------------------------------
Ran 1 test in 0.662s

OK
METHODS 1 PASS 1 FAIL 0 ERROR 0 SKIP 0
BODIES_ENTERED 1 ['test_r09_list_detail_download_share_virtual_identity']
FORBIDDEN_AUDIT_ATTEMPTS 0 []
EXIT runner_classic.py 0
HASH_CHECK runner_classic.py 0
===== guard_h04_h06.py =====
PYTHON 3.13.5
test_h04_10_classic_and_autonomous_admit_and_other_route (test_crossref_disclosure.DisclosureTests.test_h04_10_classic_and_autonomous_admit_and_other_route) ... ok
test_h04_11_authenticated_endpoint_exact_text_and_ui (test_crossref_disclosure.DisclosureTests.test_h04_11_authenticated_endpoint_exact_text_and_ui) ... ok
test_api_auth_and_separate_confirmation (test_classic_advisor_consent.ConsentTests.test_api_auth_and_separate_confirmation) ... ok
test_independent_approvals_same_candidate (__main__.Coexistence.test_independent_approvals_same_candidate) ... ok

----------------------------------------------------------------------
Ran 4 tests in 0.406s

OK
REAL SOCKET/DNS/CONNECT/SUBPROCESS CALLS 0 0 0 0
METHODS 4 FAILURES 0 ERRORS 0 SKIP 0
BODIES_ENTERED 4 ['test_h04_10_classic_and_autonomous_admit_and_other_route', 'test_h04_11_authenticated_endpoint_exact_text_and_ui', 'test_api_auth_and_separate_confirmation', 'test_independent_approvals_same_candidate']
FORBIDDEN_AUDIT_ATTEMPTS 0 []
EXIT guard_h04_h06.py 0
HASH_CHECK guard_h04_h06.py 0
===== runner_int.py =====
PYTHON 3.13.5 (main, Aug 10 2026, 12:06:59) [GCC 14.2.0]
COLLECTED 7
test_int01_paired_projection (test_hardening_integration.HardeningIntegration.test_int01_paired_projection) ... ERROR
test_int03_stop_before_dispatch (test_hardening_integration.HardeningIntegration.test_int03_stop_before_dispatch) ... ok
test_int04_stop_in_callback (test_hardening_integration.HardeningIntegration.test_int04_stop_in_callback) ... ok
test_int05_binding_limits (test_hardening_integration.HardeningIntegration.test_int05_binding_limits) ... ERROR
test_int06_one_anchor_two_namespaces (test_hardening_integration.HardeningIntegration.test_int06_one_anchor_two_namespaces) ... ERROR
test_int07_hold_after_reload (test_hardening_integration.HardeningIntegration.test_int07_hold_after_reload) ... ERROR
test_int08_shared_reader_capture (test_hardening_integration.HardeningIntegration.test_int08_shared_reader_capture) ... ERROR

======================================================================
ERROR: test_int01_paired_projection (test_hardening_integration.HardeningIntegration.test_int01_paired_projection)
----------------------------------------------------------------------
Traceback (most recent call last):
  File "/tmp/nz174.aUiWs7MZ/tests/test_hardening_integration.py", line 33, in test_int01_paired_projection
    c.select(task, c.leaf(task))
                   ~~~~~~^^^^^^
  File "/tmp/nz174.aUiWs7MZ/tests/test_classic_artifact_provenance.py", line 79, in leaf
    return auth.classic_call(self.mid,kind,args,callback or (lambda:text),route=route,
           ~~~~~~~~~~~~~~~~~^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
                             task=(t['id'],t['classic_attempt']))
                             ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "/tmp/nz174.aUiWs7MZ/execution_authority.py", line 662, in classic_call
    if state=="uncertain":raise UncertainExecution("execution_uncertain_no_retry") from None
                          ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
execution_authority.UncertainExecution: execution_uncertain_no_retry

======================================================================
ERROR: test_int05_binding_limits (test_hardening_integration.HardeningIntegration.test_int05_binding_limits)
----------------------------------------------------------------------
Traceback (most recent call last):
  File "/tmp/nz174.aUiWs7MZ/tests/test_hardening_integration.py", line 91, in test_int05_binding_limits
    c.select(a, c.leaf(a))
                ~~~~~~^^^
  File "/tmp/nz174.aUiWs7MZ/tests/test_classic_artifact_provenance.py", line 79, in leaf
    return auth.classic_call(self.mid,kind,args,callback or (lambda:text),route=route,
           ~~~~~~~~~~~~~~~~~^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
                             task=(t['id'],t['classic_attempt']))
                             ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "/tmp/nz174.aUiWs7MZ/execution_authority.py", line 662, in classic_call
    if state=="uncertain":raise UncertainExecution("execution_uncertain_no_retry") from None
                          ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
execution_authority.UncertainExecution: execution_uncertain_no_retry

======================================================================
ERROR: test_int06_one_anchor_two_namespaces (test_hardening_integration.HardeningIntegration.test_int06_one_anchor_two_namespaces)
----------------------------------------------------------------------
Traceback (most recent call last):
  File "/tmp/nz174.aUiWs7MZ/tests/test_hardening_integration.py", line 156, in test_int06_one_anchor_two_namespaces
    c, task, leaf, h, ident, execution = self.both()
                                         ~~~~~~~~~^^
  File "/tmp/nz174.aUiWs7MZ/tests/test_hardening_integration.py", line 140, in both
    leaf = c.leaf(task)
  File "/tmp/nz174.aUiWs7MZ/tests/test_classic_artifact_provenance.py", line 79, in leaf
    return auth.classic_call(self.mid,kind,args,callback or (lambda:text),route=route,
           ~~~~~~~~~~~~~~~~~^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
                             task=(t['id'],t['classic_attempt']))
                             ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "/tmp/nz174.aUiWs7MZ/execution_authority.py", line 662, in classic_call
    if state=="uncertain":raise UncertainExecution("execution_uncertain_no_retry") from None
                          ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
execution_authority.UncertainExecution: execution_uncertain_no_retry

======================================================================
ERROR: test_int07_hold_after_reload (test_hardening_integration.HardeningIntegration.test_int07_hold_after_reload)
----------------------------------------------------------------------
Traceback (most recent call last):
  File "/tmp/nz174.aUiWs7MZ/tests/test_hardening_integration.py", line 172, in test_int07_hold_after_reload
    _, b = c._operator()
           ~~~~~~~~~~~^^
  File "/tmp/nz174.aUiWs7MZ/tests/test_classic_artifact_provenance.py", line 738, in _operator
    self.m=self.e.submit_manual(self.mid,'a',text)
           ~~~~~~~~~~~~~~~~~~~~^^^^^^^^^^^^^^^^^^^
  File "/tmp/nz174.aUiWs7MZ/engine.py", line 918, in submit_manual
    raise SecurityDenied('classic_input_reconciliation_required') from None
security_control.SecurityDenied: classic_input_reconciliation_required

======================================================================
ERROR: test_int08_shared_reader_capture (test_hardening_integration.HardeningIntegration.test_int08_shared_reader_capture)
----------------------------------------------------------------------
Traceback (most recent call last):
  File "/tmp/nz174.aUiWs7MZ/tests/test_hardening_integration.py", line 193, in test_int08_shared_reader_capture
    c, task, leaf, h, ident, execution = self.both()
                                         ~~~~~~~~~^^
  File "/tmp/nz174.aUiWs7MZ/tests/test_hardening_integration.py", line 140, in both
    leaf = c.leaf(task)
  File "/tmp/nz174.aUiWs7MZ/tests/test_classic_artifact_provenance.py", line 79, in leaf
    return auth.classic_call(self.mid,kind,args,callback or (lambda:text),route=route,
           ~~~~~~~~~~~~~~~~~^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
                             task=(t['id'],t['classic_attempt']))
                             ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "/tmp/nz174.aUiWs7MZ/execution_authority.py", line 662, in classic_call
    if state=="uncertain":raise UncertainExecution("execution_uncertain_no_retry") from None
                          ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
execution_authority.UncertainExecution: execution_uncertain_no_retry

----------------------------------------------------------------------
Ran 7 tests in 0.681s

FAILED (errors=5)
METHODS 7 PASS 2 FAIL 0 ERROR 5 SKIP 0
BODIES_ENTERED 7 ['test_int01_paired_projection', 'test_int03_stop_before_dispatch', 'test_int04_stop_in_callback', 'test_int05_binding_limits', 'test_int06_one_anchor_two_namespaces', 'test_int07_hold_after_reload', 'test_int08_shared_reader_capture']
FORBIDDEN_AUDIT_ATTEMPTS 6 ['open', 'open', 'open', 'open', 'open', 'open']
EXIT runner_int.py 1
HASH_CHECK runner_int.py 0
===== INT02 =====
env: ‘node’: No such file or directory
EXIT INT02 127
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
./guard_h04_h06.py: OK
./http_routes.py: OK
./identity.py: OK
./model_family.py: OK
./profile_guard.py: OK
./research_tools.py: OK
./restricted_policy.py: OK
./runner_classic.py: OK
./runner_h04_h06.py: OK
./runner_int.py: OK
./safe_artifacts.py: OK
./secure_http.py: OK
./security_control.py: OK
./security_state.py: OK
./static/index.html: OK
./static/ui.js: OK
./stop_signal.py: OK
./storage_paths.py: OK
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
FINAL_HASH_CHECK 0
```

## Exact campaign harnesses


### runner_classic.py

```python
import sys,unittest,os,sqlite3,socket,subprocess
from pathlib import Path
from urllib.parse import urlsplit,unquote
from importlib.abc import MetaPathFinder
work=Path.cwd();private=Path(os.environ['TMPDIR']).resolve()
sys.path.insert(0,str(work));sys.path.insert(0,str(work/'tests'))
blocked=[]
class DenyEffects(MetaPathFinder):
    def find_spec(self,fullname,path=None,target=None):
        if fullname.split('.')[0] in {'credentials','cle_active_profile','specialist_tools','app','learning_host','gemini_api','tool_ecosystem','external_providers','research_tools','python_lab','data_engine','semantic_memory','engineering_execution','wind_demo'}:
            blocked.append('import:'+fullname);raise ImportError('Forbidden effect module')
sys.meta_path.insert(0,DenyEffects())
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
import test_classic_artifact_provenance as test
entered=[]
def profile(frame,event,arg):
    if event=='call' and frame.f_code.co_filename==str(work/'tests/test_classic_artifact_provenance.py') and frame.f_code.co_name.startswith(('test_b','test_c','test_d','test_r','test_i','test_v')):
        entered.append(frame.f_code.co_name)
suite=unittest.TestSuite([test.ClassicProvenance('test_r09_list_detail_download_share_virtual_identity')])
print('PYTHON',sys.version.replace('\n',' '),flush=True)
print('COLLECTED',suite.countTestCases(),flush=True)
sys.setprofile(profile)
try:result=unittest.TextTestRunner(verbosity=2).run(suite)
finally:sys.setprofile(None)
print('METHODS',result.testsRun,'PASS',result.testsRun-len(result.failures)-len(result.errors)-len(result.skipped),'FAIL',len(result.failures),'ERROR',len(result.errors),'SKIP',len(result.skipped))
print('BODIES_ENTERED',len(entered),entered)
print('FORBIDDEN_AUDIT_ATTEMPTS',len(blocked),blocked)
sys.exit(0 if result.wasSuccessful() and len(entered)==1 and not blocked and not result.skipped else 1)
```

### runner_h04_h06.py

```python
import sys, unittest, tempfile, time
from pathlib import Path
from contextlib import closing
from unittest.mock import patch, Mock
from email.message import Message
from io import BytesIO
import json, socket, subprocess
sys.path.insert(0,str(Path.cwd()))
sys.path.insert(0,str(Path.cwd()/"tests"))
import test_crossref_disclosure as h04
import test_classic_advisor_consent as h05

class Coexistence(h05.ConsentTests):
    def test_independent_approvals_same_candidate(self):
        sc=h04.sc
        now=time.time()
        with tempfile.TemporaryDirectory() as tmp:
            dbpath=Path(tmp)/"studio.sqlite"
            with closing(h04.security_state.connect(dbpath)) as db:
                db.execute("BEGIN IMMEDIATE")
                sc.SecurityControl.in_transaction(db,install=True,clock=lambda:now)
                db.commit()
            ledger=sc.SecurityControl(dbpath,anchored=True,clock=lambda:now)
            self.grant.side_effect=ledger.grant_exists
            def grant(m):
                ledger.register_grant(sc.MissionGrant(m["id"],frozenset({"research"}),
                    frozenset({"crossref"}),30,0,0,120,now+1000,frozenset({"LOCAL"})))
                ledger.acquire_activity(m["id"],"classic")
            def request(m):
                return sc.ExecutionRequest.create(m["id"],"research",{"query":h04.QUERY},
                    destination="crossref",data_class="LOCAL")
            local=self.create()
            grant(local)
            with self.assertRaises(sc.SecurityDenied):
                ledger.reserve(request(local))
            sys.modules["export_guard"].permitted=Mock(return_value=True)
            self.auth.approve_crossref=h04.auth.approve_crossref
            raw=json.dumps({"mission":local["id"],"query":h04.QUERY}).encode()
            h=self.app.Handler.__new__(self.app.Handler)
            h.path="/api/security/crossref-approve";h.command="POST"
            h.requestline="POST /api/security/crossref-approve HTTP/1.1"
            h.headers=Message()
            h.headers["Host"]=f"127.0.0.1:{self.app.PORT}"
            h.headers["X-Studio-Token"]=self.pair_session()
            h.headers["Content-Type"]="application/json"
            h.headers["Content-Length"]=str(len(raw))
            h.rfile=BytesIO(raw);h.respond=Mock()
            with patch.object(h04.auth,"control",return_value=ledger),patch.object(h04.auth,"is_stopped",return_value=False):
                h.do_POST()
            self.assertEqual(h.respond.call_args.args[0],201)
            self.assertTrue(ledger.reserve(request(local)).execution_id)
            self.e.make_plan(local)
            self.g.routed.assert_not_called()
            self.e.classic_model.assert_called_once()
            ledger.release_activity(local["id"])
            advisor=self.create(advisor=True,advisor_confirmed=True)
            grant(advisor)
            self.e.make_plan(advisor)
            self.g.routed.assert_called_once()
            with self.assertRaises(sc.SecurityDenied):
                ledger.reserve(request(advisor))
            self.assertEqual(ledger.authorize(request(advisor)).verdict,"DENY")

import test_secure_http_common_completeness as h06

# Keep NZ112 fixture and all old assertions byte-identical in the repo.
# Adapt only fake opener's returned body to real HTTPResponse framing.
unframed_open=h04.DisclosureTests.fake_open
def framed_open(self,request,timeout):
    raw=unframed_open(self,request,timeout)
    body=raw.read1()
    raw.close()
    return h06.raw_response(h06.cl(body))[0]

class TruncatedAfterConsent(h04.DisclosureTests):
    def test_consumed_approval_truncated_body_no_artifact_or_replay(self):
        receipt=self.approve()
        lease,scope=self.admitted()
        research=self.load("research_tools")
        streams=[]
        def truncated(request,timeout):
            raw=unframed_open(self,request,timeout)
            body=raw.read1()
            raw.close()
            # Body is valid JSON but Content-Length promises additional bytes.
            self.assertEqual(json.loads(body)["message"]["items"][0]["title"],["fixture"])
            response,stream=h06.raw_response(h06.cl(body,len(body)+1))
            streams.append(stream)
            return response
        self.opener.open.side_effect=truncated
        with scope:
            with self.assertRaises(h04.sc.SecurityDenied) as err:
                research.literature(h04.QUERY,Path(self.temp.name))
            self.assertEqual(str(err.exception),"response_truncated")
            self.safe.write_text.assert_not_called()
            self.assertEqual(len(streams),1)
            self.assertTrue(streams[0].closed)
            with self.assertRaises(h04.sc.SecurityDenied):
                h04.net.urlopen(h04.Request(receipt["url"],headers=h04.HEADERS))
        self.opener.open.assert_called_once()
        self.sock.sendall.assert_called_once()
        self.assertTrue(self.sock.sendall.call_args.args[0].startswith(h04.sc.crossref_wire(h04.QUERY)[1]))
        self.safe.write_text.assert_not_called()
        with closing(h04.security_state.connect(self.path)) as db:
            row=json.loads(db.execute("SELECT crossref_approvals FROM grants WHERE mission=?",(h04.MID,)).fetchone()[0])[0]
            self.assertIs(row["consumed"],True)
            self.assertEqual(row["execution_id"],lease.execution_id)
        with self.assertRaises(h04.sc.SecurityDenied):
            self.ledger.reserve(self.req())
        with self.assertRaises(h04.sc.SecurityDenied):
            self.approve()
        self.assertEqual(self.count(),1)

suite=unittest.TestSuite([
    h04.DisclosureTests("test_h04_10_classic_and_autonomous_admit_and_other_route"),
    h04.DisclosureTests("test_h04_11_authenticated_endpoint_exact_text_and_ui"),
    h05.ConsentTests("test_api_auth_and_separate_confirmation"),
    Coexistence("test_independent_approvals_same_candidate")])
print("PYTHON",sys.version.split()[0],flush=True)
with patch.object(socket,"socket",side_effect=AssertionError("real socket forbidden")) as s, \
     patch.object(socket,"getaddrinfo",side_effect=AssertionError("real DNS forbidden")) as dns, \
     patch.object(socket,"create_connection",side_effect=AssertionError("real connect forbidden")) as conn, \
     patch.object(subprocess,"Popen",side_effect=AssertionError("real subprocess forbidden")) as proc:
    with patch.object(h04.DisclosureTests,"fake_open",framed_open):
        result=unittest.TextTestRunner(verbosity=2).run(suite)
    for mock in (s,dns,conn,proc):
        mock.assert_not_called()
    print("REAL SOCKET/DNS/CONNECT/SUBPROCESS CALLS",s.call_count,dns.call_count,conn.call_count,proc.call_count)
print("METHODS",result.testsRun,"FAILURES",len(result.failures),"ERRORS",len(result.errors),"SKIP",len(result.skipped))
sys.exit(0 if result.wasSuccessful() else 1)
```

### guard_h04_h06.py

```python
import os,sys,unittest,socket,subprocess
from pathlib import Path
from urllib.parse import urlsplit,unquote
from importlib.abc import MetaPathFinder
work=Path.cwd();private=Path(os.environ['TMPDIR']).resolve()
sys.path.insert(0,str(work));sys.path.insert(0,str(work/'tests'))
blocked=[]
class DenyEffects(MetaPathFinder):
    def find_spec(self,fullname,path=None,target=None):
        if fullname.split('.')[0] in {'credentials','cle_active_profile','learning_host','engineering_execution','intelligence_lab','external_providers','capacity','tool_ecosystem','specialist_tools','semantic_memory','data_engine','export_guard','gemini_api','research_tools','python_lab'}:
            blocked.append('import:'+fullname);raise ImportError('Forbidden effect module')
sys.meta_path.insert(0,DenyEffects())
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
            denied=not p.is_relative_to(private)
        elif any(x in {'credentials.py','.env','.aws','.ssh'} for x in p.parts):
            denied=True
    if denied:
        blocked.append(event);raise PermissionError('Forbidden real effect: '+event)
sys.addaudithook(audit)
import ast
entered=[]
def profile(frame,event,arg):
    if event=='call' and frame.f_code.co_name.startswith('test_') and (str(frame.f_code.co_filename).startswith(str(work/'tests')) or frame.f_code.co_filename==str(work/'runner_h04_h06.py')):
        entered.append(frame.f_code.co_name)
path=work/'runner_h04_h06.py'
sys.setprofile(profile)
try:
    exec(compile(path.read_bytes(),str(path),'exec'),{'__name__':'__main__'})
finally:
    sys.setprofile(None)
    print('BODIES_ENTERED',len(entered),entered,flush=True)
    print('FORBIDDEN_AUDIT_ATTEMPTS',len(blocked),blocked,flush=True)
    if blocked or len(entered)!=4:raise SystemExit(1)
```

### runner_int.py

```python
import os,sys,unittest,socket,subprocess
from pathlib import Path
from urllib.parse import urlsplit,unquote
from importlib.abc import MetaPathFinder
work=Path.cwd();private=Path(os.environ['TMPDIR']).resolve()
sys.path.insert(0,str(work));sys.path.insert(0,str(work/'tests'))
blocked=[]
class DenyEffects(MetaPathFinder):
    def find_spec(self,fullname,path=None,target=None):
        if fullname.split('.')[0] in {'credentials','cle_active_profile','learning_host','engineering_execution','intelligence_lab','external_providers','capacity','tool_ecosystem','specialist_tools','semantic_memory','data_engine','export_guard','gemini_api','research_tools','python_lab'}:
            blocked.append('import:'+fullname);raise ImportError('Forbidden effect module')
sys.meta_path.insert(0,DenyEffects())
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
            denied=not p.is_relative_to(private)
        elif any(x in {'credentials.py','.env','.aws','.ssh'} for x in p.parts):
            denied=True
    if denied:
        blocked.append(event);raise PermissionError('Forbidden real effect: '+event)
sys.addaudithook(audit)
import test_hardening_integration as test
entered=[]
def profile(frame,event,arg):
    if event=='call' and frame.f_code.co_filename==str(work/'tests/test_hardening_integration.py') and frame.f_code.co_name.startswith('test_int'):
        entered.append(frame.f_code.co_name)
suite=unittest.defaultTestLoader.loadTestsFromTestCase(test.HardeningIntegration)
print('PYTHON',sys.version.replace('\n',' '),flush=True)
print('COLLECTED',suite.countTestCases(),flush=True)
sys.setprofile(profile)
try:result=unittest.TextTestRunner(verbosity=2).run(suite)
finally:sys.setprofile(None)
print('METHODS',result.testsRun,'PASS',result.testsRun-len(result.failures)-len(result.errors)-len(result.skipped),'FAIL',len(result.failures),'ERROR',len(result.errors),'SKIP',len(result.skipped))
print('BODIES_ENTERED',len(entered),entered)
print('FORBIDDEN_AUDIT_ATTEMPTS',len(blocked),blocked)
sys.exit(0 if result.wasSuccessful() and len(entered)==7 and not blocked and not result.skipped else 1)
```
