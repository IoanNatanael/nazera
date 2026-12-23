# NZ-135 — H02 STOP admission and deferred reconciliation

**GO_SYNTHETIC_CANDIDATE_SCOPED.** Exact parent e2cc8a3b42a01accafa30eab42fa87e52aeac108, tree c51390e493ed0bb4e467ae9b942273d39d3f6e77; branch candidate/nz135-h02-stop-admission. 16/16 PASS (H02-01–14 + H02-15/16), all 16 bodies, 0 FAIL/ERROR/SKIP, 1.866s, exit 0. JS syntax exit 0. Zero forbidden audit attempts. 16 pre/post SHA256 identical (14 pinned source files including UI, test, temporary runner). No post-test code delta.

## Changes and exact semantics

- LocalServer retains 12 nonblocking ordinary semaphore slots and adds at most one reserved classification worker only when ordinary slots are unavailable. Reserved worker gets absolute monotonic deadline at acquisition (includes scheduling delay after acquisition, not kernel backlog). When both pools busy, existing bounded 503 path and shutdown, no new thread. Separate slot ownership, release in finally after shutdown even if shutdown fails; thread-start failure releases slot and normal socketserver exception path owns shutdown. Ordinary worker dispatch and slots preserved.
- Reserved parser cannot invoke any other endpoint or fall through to Handler. Only exact POST /api/security/emergency-stop HTTP/1.0 or 1.1 + CRLF; canonical http_routes.parse/private binding; 4 KiB line, 8 KiB aggregate headers including blank line, 256 B body. Per-byte remaining time before/after receive, strict deadline before latch and bounded response send; one request then close, no pipelined dispatch. Header token grammar/ASCII, reject duplicates/obs-fold/control, exact existing shared Host/Origin/Sec-Fetch-Site guard, constant-time existing token comparison, exactly one CL, no TE or Expect, application/json, exact UTF-8 empty object, duplicate keys/constants rejected. No raw fields or credential diagnostic in replies. Fixed trusted response goes directly to socket, avoiding blocking export/credential/storage lookup; no arbitrary body or user data exported.
- Ordinary Handler initially compares canonical prefix under same 1s budget from handler entry. On mismatch restores existing 5s timeout and standard line/parser/method dispatch; only a slow shared-prefix classification may be refused earlier. Canonical STOP uses identical bounded parser on ordinary slot; alternate syntax is denied in do_POST, not falling back to synchronous emergency_stop. Ordinary routing/authorization unchanged otherwise. HTTP/1.0 base semantics preserved on ordinary dispatch.
- HTTP 202 JSON STOP_REQUESTED: memory latch true; persisted false, PERSISTENCE_UNCONFIRMED, pending null, cleanup UNCONFIRMED. No LAUNCH_GATE, DB, marker fsync or cancellation in fast path. Existing watcher now recognizes memory latch as well as independent marker, one permanently consumed reconciliation flight, no additional reconciliation thread; existing synchronous emergency_stop call remains for startup/KeyboardInterrupt. Independently attempt fixed marker and existing anchored ledger STOP/revoke/cancel-request. If either fails, persistence remains UNCONFIRMED; if both operations return successfully, PERSISTENCE_RECORDED means ledger transaction committed and marker request returned (not guaranteed physical media/marker integrity). Marker and ledger errors cannot clear memory latch. Callback counts are attempts/errors only, never termination proof, pending counts possibly dispatched effects, no replay. status with latch does not wait on DB or gate. Restart with independent marker or intact stopped ledger latches again; recovery does not replay. If both durable channels failed or crash occurred before completion, future persistence cannot be claimed: operator must reconcile manually, do not restart assuming STOP persisted. No new automatic reset mechanism.
- UI change explicitly required: earlier confirmation promised restart persistence and subsequent status could disable/claim stop without qualified cleanup. 202 accepted by existing api(); display STOP requested and persistence/termination unconfirmed, then update only from explicit persistence status. No assertion that a process/remote request ended. No fake success from callback absence.

## Evidence and bounds

Preflight: independently computed 14 original Git blob SHAs from exact parent; compiled 13 staged Python sources, new test and runner. Actual app, authority, http_routes, security_control, security_state, cle_budget, stop_signal, storage_paths; engine.conn is an inert test-owned context manager on actual HostConnection private temp SQLite, engine/ae ACTIVE empty, 11 import-time effect-bearing app stub modules installed prior to app import, synthetic token. Actual semaphores, mock socket/time/worker creation, one real bounded two-thread reconciliation single-flight fixture (no socket or subprocess), private fixed marker; real ledger grant/reserve/dispatch/STOP/finalize/recover. No live listener, no real saturation, no real credentials/provider/DB/PC/WSL/M130/CI. Audit guard denies socket/DNS, subprocess/native library loads, real credential/DB path access. Node --check only static UI parser in same campaign. H01 separate; no claim of OS operator identity or priority before parsing. Reserved slot can be occupied by an unauthenticated/slow client up to bounded classification deadline; backlog, OS scheduling stalls and stalled kernel I/O are not guaranteed. No guarantee of time-limited fsync, ledger commit or callback cleanup. No claim of physical interruption of in-flight effects; explicit uncertainty/reconciliation. No main/merge/deployment.

Oracles: H02-01 valid saturated ingress plus pipelined nonSTOP ignored; 02 nonSTOP; 03 missing/invalid/duplicate token; 04 host/origin/cross-site; 05 malformed framing/JSON/bounds; 06 fragmentation and delayed scheduling; 07 both slot exception accounting; 08 gate/storage/callback forbidden at latch; 09 both persistence paths fail, no retry; 10 concurrent single-flight; 11 already dispatched execution becomes uncertain, no replay; 12 reserved occupied 503 without thread; 13 independent marker/watch; 14 ordinary GET health and ordinary STOP; 15 restart marker and ledger-only; 16 absent callback not cleanup proof.

## Exact single campaign log (including pre/post hashes)

```text
=== PRE SHA256 ===
ec8339b6cf6107353fc9cc103769db69c514343cc55b285f7727f4e79241732a  app.py
1365a9549be250c1ac080c4ad0874d9f8c475457dd34e18c4b4e66cd2846291e  execution_authority.py
e38d2d286f2072bf2f259a377040135ae4128a148133d7edae6fc9b93dc7914b  stop_signal.py
c985648abb719e7250ae603dd51b158c3604f95bb12c6eb4321759a67e1ff752  http_routes.py
c55ef90a6a0ad63f0a1c31e7b113cbd970d61af2ab31c5b5ff8f68774c5abef6  security_control.py
8cd2b33d97c6ebdc5819bafdfda9c39b47daacbadd5dd09e62c33b884aaa9d8c  security_state.py
b5493d64c0763b064b46a7bdcd4a85cb823f000b19fdbaead214b3b3d8f75741  storage_paths.py
c3dc211a1c11945a90fd6b66404a9d7a13c438a8a2a626cbb9bc4622e1729b5e  profile_guard.py
95eb51eed80f45a75366c8167a248ce6265b437e88e7f778930784c01d85e6e3  restricted_policy.py
bc541f1010502e1a04fd625f0cf18572b15e2ba5c5e442219f0742dafa87cc46  identity.py
cdb3e9f6fa9606bf286f63ae7efd16914bd0eae37f2241809ac58421bb9b13d2  cle_budget.py
d85caf04750fec9ac381a66f44a397b947fc9de7994065af138b58f4dbed5fa0  safe_artifacts.py
f90506262849ab034a79865ceef1704a750dddb4bdee69f549626a7241bf0608  secure_http.py
ad5794c29d15ab934ea7ba06fcefb5cb3a6e33fae485e66f4f742ce10170117c  static/ui.js
afc0cf82795370a1d7bcd17bb9c3d5caea51c496a45c38d41d99608c8f425747  tests/test_stop_admission.py
79eab5de3ce360afad4a85d51c263f24bf44d6e95a13e7ff43c87dd9d6e4f9da  runner.py
=== SINGLE OFFLINE CAMPAIGN ===
PYTHON 3.13.5 (main, Aug 10 2026, 12:06:59) [GCC 14.2.0]
COLLECTED 16
test_h02_01_saturated_ordinary_authenticated_stop (test_stop_admission.StopAdmission.test_h02_01_saturated_ordinary_authenticated_stop) ... ok
test_h02_02_reserved_non_stop_never_dispatch (test_stop_admission.StopAdmission.test_h02_02_reserved_non_stop_never_dispatch) ... ok
test_h02_03_missing_invalid_duplicate_auth (test_stop_admission.StopAdmission.test_h02_03_missing_invalid_duplicate_auth) ... ok
test_h02_04_host_origin_cross_site (test_stop_admission.StopAdmission.test_h02_04_host_origin_cross_site) ... ok
test_h02_05_framing_json_and_bounds (test_stop_admission.StopAdmission.test_h02_05_framing_json_and_bounds) ... ok
test_h02_06_fragmented_total_deadline_including_thread_delay (test_stop_admission.StopAdmission.test_h02_06_fragmented_total_deadline_including_thread_delay) ... ok
test_h02_07_errors_release_slots_exactly_once (test_stop_admission.StopAdmission.test_h02_07_errors_release_slots_exactly_once) ... ok
test_h02_08_latch_does_not_wait_gate_storage_or_cancel (test_stop_admission.StopAdmission.test_h02_08_latch_does_not_wait_gate_storage_or_cancel) ... ok
test_h02_09_persistence_failure_sticky_no_retry (test_stop_admission.StopAdmission.test_h02_09_persistence_failure_sticky_no_retry) ... ok
test_h02_10_concurrent_stop_single_flight (test_stop_admission.StopAdmission.test_h02_10_concurrent_stop_single_flight) ... ok
test_h02_11_dispatched_effect_uncertain_no_replay (test_stop_admission.StopAdmission.test_h02_11_dispatched_effect_uncertain_no_replay) ... ok
test_h02_12_reserved_busy_refuses_without_thread (test_stop_admission.StopAdmission.test_h02_12_reserved_busy_refuses_without_thread) ... ok
test_h02_13_marker_independent_of_http (test_stop_admission.StopAdmission.test_h02_13_marker_independent_of_http) ... ok
test_h02_14_ordinary_route_and_ordinary_stop_parser (test_stop_admission.StopAdmission.test_h02_14_ordinary_route_and_ordinary_stop_parser) ... ok
test_h02_15_restart_marker_and_durable_ledger_only (test_stop_admission.StopAdmission.test_h02_15_restart_marker_and_durable_ledger_only) ... ok
test_h02_16_no_callback_is_not_cleanup_proof (test_stop_admission.StopAdmission.test_h02_16_no_callback_is_not_cleanup_proof) ... ok

----------------------------------------------------------------------
Ran 16 tests in 1.866s

OK
METHODS 16 PASS 16 FAIL 0 ERROR 0 SKIP 0
BODIES_ENTERED 16 ['test_h02_01_saturated_ordinary_authenticated_stop', 'test_h02_02_reserved_non_stop_never_dispatch', 'test_h02_03_missing_invalid_duplicate_auth', 'test_h02_04_host_origin_cross_site', 'test_h02_05_framing_json_and_bounds', 'test_h02_06_fragmented_total_deadline_including_thread_delay', 'test_h02_07_errors_release_slots_exactly_once', 'test_h02_08_latch_does_not_wait_gate_storage_or_cancel', 'test_h02_09_persistence_failure_sticky_no_retry', 'test_h02_10_concurrent_stop_single_flight', 'test_h02_11_dispatched_effect_uncertain_no_replay', 'test_h02_12_reserved_busy_refuses_without_thread', 'test_h02_13_marker_independent_of_http', 'test_h02_14_ordinary_route_and_ordinary_stop_parser', 'test_h02_15_restart_marker_and_durable_ledger_only', 'test_h02_16_no_callback_is_not_cleanup_proof']
FORBIDDEN_AUDIT_ATTEMPTS 0 []
CAMPAIGN_EXIT=0
=== UI SOURCE SYNTAX ===
JS_EXIT=0
=== POST SHA256 ===
ec8339b6cf6107353fc9cc103769db69c514343cc55b285f7727f4e79241732a  app.py
1365a9549be250c1ac080c4ad0874d9f8c475457dd34e18c4b4e66cd2846291e  execution_authority.py
e38d2d286f2072bf2f259a377040135ae4128a148133d7edae6fc9b93dc7914b  stop_signal.py
c985648abb719e7250ae603dd51b158c3604f95bb12c6eb4321759a67e1ff752  http_routes.py
c55ef90a6a0ad63f0a1c31e7b113cbd970d61af2ab31c5b5ff8f68774c5abef6  security_control.py
8cd2b33d97c6ebdc5819bafdfda9c39b47daacbadd5dd09e62c33b884aaa9d8c  security_state.py
b5493d64c0763b064b46a7bdcd4a85cb823f000b19fdbaead214b3b3d8f75741  storage_paths.py
c3dc211a1c11945a90fd6b66404a9d7a13c438a8a2a626cbb9bc4622e1729b5e  profile_guard.py
95eb51eed80f45a75366c8167a248ce6265b437e88e7f778930784c01d85e6e3  restricted_policy.py
bc541f1010502e1a04fd625f0cf18572b15e2ba5c5e442219f0742dafa87cc46  identity.py
cdb3e9f6fa9606bf286f63ae7efd16914bd0eae37f2241809ac58421bb9b13d2  cle_budget.py
d85caf04750fec9ac381a66f44a397b947fc9de7994065af138b58f4dbed5fa0  safe_artifacts.py
f90506262849ab034a79865ceef1704a750dddb4bdee69f549626a7241bf0608  secure_http.py
ad5794c29d15ab934ea7ba06fcefb5cb3a6e33fae485e66f4f742ce10170117c  static/ui.js
afc0cf82795370a1d7bcd17bb9c3d5caea51c496a45c38d41d99608c8f425747  tests/test_stop_admission.py
79eab5de3ce360afad4a85d51c263f24bf44d6e95a13e7ff43c87dd9d6e4f9da  runner.py
```

## Temporary runner (not committed)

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
        if fullname.split('.')[0] in {'credentials','cle_active_profile','learning_host','engine','autonomous_engine','engineering_execution','intelligence_lab','external_providers','capacity','tool_ecosystem','specialist_tools','semantic_memory','data_engine','export_guard','gemini_api','research_tools','python_lab'}:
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
import test_stop_admission as test
entered=[]
def profile(frame,event,arg):
    if event=='call' and frame.f_code.co_filename==str(work/'tests/test_stop_admission.py') and frame.f_code.co_name.startswith('test_h02_'):
        entered.append(frame.f_code.co_name)
suite=unittest.defaultTestLoader.loadTestsFromModule(test)
print('PYTHON',sys.version.replace('\n',' '),flush=True)
print('COLLECTED',suite.countTestCases(),flush=True)
sys.setprofile(profile)
try:result=unittest.TextTestRunner(verbosity=2).run(suite)
finally:sys.setprofile(None)
print('METHODS',result.testsRun,'PASS',result.testsRun-len(result.failures)-len(result.errors)-len(result.skipped),'FAIL',len(result.failures),'ERROR',len(result.errors),'SKIP',len(result.skipped))
print('BODIES_ENTERED',len(entered),entered)
print('FORBIDDEN_AUDIT_ATTEMPTS',len(blocked),blocked)
sys.exit(0 if result.wasSuccessful() and len(entered)==16 and not blocked and not result.skipped else 1)
```

## Scope

Only app.py, execution_authority.py, static/ui.js (STOP_REQUESTED semantics justification above), tests/test_stop_admission.py, this document. No stop_signal.py, security_control.py, policy or other runtime modification. Learning OFF Restricted Free-only. Candidate-only; [skip ci]. Readback of all changed paths, parent, branch and full tree diff verified in delivery message.
