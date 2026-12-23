# NZ140 | NZ137 F01 and F02 | synthetic candidate only

Parent 971f364732c905fa81db022b7a788746292510fc on candidate/nz135-h02-stop-admission.
Delivery branch candidate/nz140-stop-shutdown. The single child commit is the exact delta.
Learning OFF, Restricted, Free-only. No live listener, external inference, WSL, M130, CI, merge or deployment.

## Changes and operating limits

F01 serializes the final authenticated latch with admission closure. Late valid requests receive 503 if writable.
Ctrl+C requests the latch. A normal shutdown without a latch does not request STOP.
Shutdown signals the existing watcher, which checks the latch even on its first closing wake.
Only the existing flight owner sets completion after cleanup attempts. Admission closure and
completion or idle join share the previous two-second budget. No storage or callback runs on
the closing thread. A consumed flight stays consumed. Missing confirmation or an uncertain
admission fence emits a stderr warning and exits 1. Check marker and ledger manually before
restart. A recorded result requires both marker return and ledger commit. It may precede callback
completion. Neither termination nor physical durability is guaranteed. Crash and host failure HOLD.
No marker removal, replay, policy, gate, parser authentication or slot changes.

F02 uses up to ten sequential authenticated status GETs spaced 500 ms after replies with
a five-second overall abort timer. An error, deadline or exhausted count leaves accepted
STOP visible and unconfirmed. Recorded persistence ends observation. Reload reads current
authority state. Superseded observations are aborted and stale replies ignored. Browser timer
scheduling and a live server were not tested. The isolated Node fixture runs the actual API
helper and STOP section in a VM with fake fetch, DOM and timers to count methods and exercise
hung requests without starting the dashboard. No automatic STOP retransmission or reset.

## Windows evidence

15 baseline blob identities checked, unchanged dependencies byte-compared and all 16 original
test method sources compared exactly. Python compilation and both Node v24.13.1 syntax checks passed.
Isolated Python -I -B with fresh TMPDIR, TEMP, TMP, RSA_DATA and local profile overrides.
Preflight ran setUp, verified empty anchored ledger and cleanup, 20 collected, zero forbidden.
One mock campaign, no retry. H02-17 through 20 cover closing wake, blocked flight, marker failure
and idle shutdown. Review next against this exact commit for one flight, bounded warning exit,
no false persistence or termination, and one POST per accepted action.

## Campaign log

```text
PYTHON 3.13.3 (tags/v3.13.3:6280bb5, Apr  8 2025, 14:47:33) [MSC v.1943 64 bit (AMD64)]
COLLECTED 20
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
test_h02_17_shutdown_before_watch (test_stop_admission.StopAdmission.test_h02_17_shutdown_before_watch) ... ok
test_h02_18_shutdown_inflight_timeout (test_stop_admission.StopAdmission.test_h02_18_shutdown_inflight_timeout) ... ok
test_h02_19_shutdown_failed (test_stop_admission.StopAdmission.test_h02_19_shutdown_failed) ... ok
test_h02_20_shutdown_idle (test_stop_admission.StopAdmission.test_h02_20_shutdown_idle) ... ok

----------------------------------------------------------------------
Ran 20 tests in 9.398s

OK
METHODS 20 PASS 20 FAIL 0 ERROR 0 SKIP 0
BODIES_ENTERED 20 ['test_h02_01_saturated_ordinary_authenticated_stop', 'test_h02_02_reserved_non_stop_never_dispatch', 'test_h02_03_missing_invalid_duplicate_auth', 'test_h02_04_host_origin_cross_site', 'test_h02_05_framing_json_and_bounds', 'test_h02_06_fragmented_total_deadline_including_thread_delay', 'test_h02_07_errors_release_slots_exactly_once', 'test_h02_08_latch_does_not_wait_gate_storage_or_cancel', 'test_h02_09_persistence_failure_sticky_no_retry', 'test_h02_10_concurrent_stop_single_flight', 'test_h02_11_dispatched_effect_uncertain_no_replay', 'test_h02_12_reserved_busy_refuses_without_thread', 'test_h02_13_marker_independent_of_http', 'test_h02_14_ordinary_route_and_ordinary_stop_parser', 'test_h02_15_restart_marker_and_durable_ledger_only', 'test_h02_16_no_callback_is_not_cleanup_proof', 'test_h02_17_shutdown_before_watch', 'test_h02_18_shutdown_inflight_timeout', 'test_h02_19_shutdown_failed', 'test_h02_20_shutdown_idle']
FORBIDDEN_AUDIT_ATTEMPTS 0 []
 exit 0
recorded GET POST GET GET timers=0 PASS
timeout GET POST GET GET timers=0 PASS
error GET POST GET GET timers=0 PASS
limit GET POST GET GET GET GET GET GET GET GET GET GET timers=0 PASS
 exit 0
```

## SHA-256 pre and post

Both manifests are identical. Each row gives the value for both snapshots.

```text
7dcaecc80bf2f3a991d929d19328958318d9825a13913cc252ef15f3a113a40b  app.py
54abaf2177ec0f708735a940a83655c16776e2d4ee0e61f52e235863847b3df8  execution_authority.py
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
7815a501b74eb4c9cc98608ca61476dde33d542df4dd0df9f3707265d8b3a448  static/ui.js
700aa41064c523ae62c5296a456d71c127f63c49001b8a645f46c8a77e3b6b22  tests/test_stop_admission.py
e9f23283e5a521dbc0d05ea42b156946529e0ed3c0c7daeb42eb4ee899c0b2c9  tests/test_stop_status_ui.js
748a17f0490c4e0df016ab2a32e96af7d2c79240ea3f1a68241ef6120e4bf30e  runner.py
```

## Temporary runner

The NZ135 guard normalizes Windows file URI drive paths here only. SQLite access is limited
to the concrete studio.sqlite registered for each active temporary fixture.

```python
import os,sys,unittest,socket,subprocess
from pathlib import Path
from urllib.parse import urlsplit,unquote
from importlib.abc import MetaPathFinder
work=Path.cwd();private=Path(os.environ['TMPDIR']).resolve()
sys.path.insert(0,str(work));sys.path.insert(0,str(work/'tests'))
import tempfile
allowed=set()
original=tempfile.TemporaryDirectory
class Fixture(original):
    def __init__(self,*args,**kw):
        super().__init__(*args,**kw)
        db=(Path(self.name)/'studio.sqlite').resolve()
        assert db.parent.parent==private
        allowed.add(db)
    def cleanup(self):
        allowed.discard((Path(self.name)/'studio.sqlite').resolve())
        super().cleanup()
tempfile.TemporaryDirectory=Fixture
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
        if s.startswith('file:') and len(p)>3 and p[0]=='/' and p[2:4]==':/':
            p=p[1:]
        denied=(Path(p).resolve() not in allowed or
                (s.startswith('file:') and (urlsplit(s).netloc or urlsplit(s).query not in ('mode=rw','mode=rwc'))))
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
if sys.argv[1]=='pre':
    case=test.StopAdmission('test_h02_01_saturated_ordinary_authenticated_stop')
    try:
        case.setUp()
        assert case.ledger().status()=={'stopped':False,'pending':0}
        assert len(allowed)==1 and not blocked
        assert unittest.defaultTestLoader.loadTestsFromModule(test).countTestCases()==20
    finally:
        case.doCleanups()
    assert not blocked
    print('PREFLIGHT OK Windows anchored SQLite + app stubs, 20 collected, 0 forbidden')
    sys.exit(0)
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
sys.exit(0 if result.wasSuccessful() and len(entered)==20 and not blocked and not result.skipped else 1)
```
