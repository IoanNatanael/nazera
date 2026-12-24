# NZ-268-ATT-1 — FEATURE FREEZE / integrated synthetic qualification

**Verdict: FEATURE_FREEZE_PRODUCT_UNCHANGED / HOLD_INTEGRATED_H04_H05_FIXTURES.**

300/307 Python observed PASS, 1 FAIL, 6 ERROR, 0 SKIP; 2/2 original Node VM PASS.
269/269 clean-group bodies (including new intersections); H04/H05/H06 group
31/38 observed PASS, seven affected historical fixture oracles unresolved.
20 blocked unexpected audit attempts in that group only. No product defect
proved by the run, but no integrated GO. B+ and named scoped synthetic
acceptances remain qualified.

Mandate: exact private repository IoanNatanael/nazera,
single required parent `696f392cd8d09e4391483cd8255ebedca04e686f`,
tree `b0dd99256610319639189d3e33bcc533cf24cf67`.
The GitHub comparison with frozen product `f535ecdf9f92dab36965cf6942ca76a710a730e5`
shows exactly one modified test and one added report (NZ267); no product
difference. Parent tree 256 blobs. Exact target branch
`candidate/nz268-integrated-qualification` initially absent (GET Git ref 404).
B+ static/synthetic acceptance NZ263–267 consolidated as supplied by operator;
no prior number is counted in this campaign. | Learning OFF | Restricted | Free-only.

## Scope and compatibility

No product/native/runtime/provider/CI/PC or deployed source change. One new
test-only file, `tests/test_nz268_revision_intersections.py`, for three
previously distinct S/Q intersections only (see below); original oracle bodies,
including NZ267 F01/F02 and original Q04, are not edited. Final report is
`docs/security/nz268-integrated-qualification.md`. This is a freeze candidate,
not authority to deploy or execute a real mission.

Authoritative previous selectors mapped to actual current test files and
deduplicated by exact method. H01/H02 direct body selection avoids 22 inherited
H02 methods in Pairing; NZ255's INT03/04 and four STOP methods are already
selected once in INT and H02. NZ242's 13 callers overlap Classic, L01–L05 and
Q01–Q05; original Q04 appears once in boundary group. H07-A includes new
publication H07-P01–P03 from NZ250 in the 43 H03/H07 group, not repeated in
H08/O21. H06 focal completeness test selected once in H04/H05/H06. Historical
NZ114's two embedded methods (Coexistence and TruncatedAfterConsent), with
the exact accepted NZ174 pairing/framing fixture, and NZ126's two other focal
bodies are selected once each. NZ255 scope includes A01–A08 and the two
historical operator methods compiled by its exact existing AST fixture; not
full live DispatchTests. Classic includes original R3-A, R2, R1, H07-B,
current dependencies, virtual report and public identity regressions. B+ uses
all 22 exact existing final methods from NZ267. SecurityControl and NZ261
diagnostics retained from NZ262's focused qualification.

| Group | Selector intent | Planned distinct Python |
|---|---|---:|
| h01h02 | StopAdmission 22; direct Pairing 18 | 40 |
| h03 | EngineeringPublicationContract 4 + ExtendedPublicationContract direct H03 21; ProvenanceTests H07 prefix 18 | 43 |
| h08 | ProvenanceTests O21 10 + Coverage 26 | 36 |
| h04 | DisclosureTests 13 + ConsentTests 10 + CompletenessTests 13 + historical 2 | 38 |
| focal126 | exact NZ126 embedded H04/H05 focal methods; H06 duplicate excluded | 2 |
| classic | ClassicProvenance all current | 67 |
| boundary | Liveness 5, ChangedReadCallers 5 incl original Q04, C3 10, NZ255 A01–A08 + HistoricalOperator 2, NZ261 diagnostics 5 | 35 |
| authority | SecurityControlTests | 14 |
| int | **unmodified** original NZ214 runner, INT01/03–08 | 7 |
| bplus | Revision 18 + RevisionExtra 4 | 22 |
| intersections | only 3 new synthetic oracles | 3 |
| total | planned distinct methods, not historical sum | 307 |

Two actual original Node VM scripts: INT02 and NZ262 B+ UI, separate process
and separate resource/fixture directories. These are the two requested
original VM oracles; Pairing UI fixture is loaded as part of INT02 (not
standalone controller run). Standalone other JS scripts not selected. No live
browser or OS console. Syntax checks separately and not counted as VM tests.

## Three necessary intersection tests (no new feature)

- **S restore + old handle:** qualified original M0 handle was positively
  read before T1, historical handle refused after T1; restore ONLY original
  private SQLite DB bytes while newer independent marker stays unchanged.
  Raw restored DB shows original grant unrevoked and successor absent; exact
  anchor-required refusal of old handle/preview; no positive projection or
  effect. This is partial-restore detection, not physical anti-rollback.
- **Q wrong execution quota receipt:** at actual M1 reserve, real quota
  row linked to M1, then substitute an older M0 same-model row ID as the
  receipt emitted from the synthetic adapter boundary. Require exact
  `quota_binding_denied` before transport, no recorded host transport
  receipt, actual committed charge retained conservatively, no final report
  or replay. It tests actual current authority and quota ledger, not proof
  of provider billing.
- **S/Q concurrent STOP during M1 quota boundary:** actual quota link in the
  real M1 transaction before commit, event rendezvous holds the transaction;
  separate STOP thread must latch while held (no lock wait for ingress).
  Release; expect committed charge retained, no transport, M1 execution
  uncertain, no automatic replay and no final artifact, positively observed
  private STOP persistence. Thread waits bounded, no physical fsync/time
  guarantee or native process test. Actual STOP logic and quota code unpatched;
  wrapper calls real link then pauses. Existing NZ262 fresh REVISE/no report and
  premium lineage are preserved and mapped, NOT duplicated.

## Strict isolation and manifest

All 143 staged repository blobs (all current test source/JS inventory, 62
root Python excluding credentials.py and static assets) checked individually
against the exact Git tree using Git blob SHA-1, not just filenames.
No real credential file read or import. New test AST and all staged Python
syntax parsed before running; no product import in inventory. Exact original
`tests/nz214_int_campaign.py` hash
`4aac65a195a5a57b574ae0ca30bf85570efaf66587efe6857cf485438a8eb503`.
H03 group uses the exact historical NZ250 report's guard reproduction
`08663ea9aaf02ef4070444c79e80be8f63740a742bb93113fe7b780b899b0a8c`
(inert runtime/native/registry/export ports, real source reader).
Other Python groups use the same NZ214 audit hook/descriptor identity/
namespace controls with only selector/profile/count/reporting changes.
Original INT runner is byte-identical. H04 historical setup is NZ174's
existing reproduced class/adapter code, NZ126 focal exact class copied from
its report; no new mocked positives to make historical results green.

Environment: Linux Python 3.13.5 absolute /usr/bin/python3 -I -S -B, env -i
PATH=/usr/bin:/bin LC_ALL=C.UTF-8 NAZERA_SESSION_POLICY=restricted, separate
0700 HOME/TMPDIR per process. 6 max concurrent groups (second batch after
first), bounded per Python process: wall 420s + 5s kill grace, CPU 300s,
2 GiB virtual memory, 256 open files, 32 MiB file limit; shell time reports
elapsed/user/system, not measured RSS. Guard is trusted synthetic evidence
instrumentation, not OS sandbox/native qualification. Actual effects denied
by the strict audit hooks, including credential paths, subprocess, network,
exterior SQLite and writes. Controls require exact descriptor identity
and relative-call token; no broad allowances added. Node v24.24.0 absolute
verified executable SHA256
`564f3d4289b0ce68b048c6ec3555e7b37154ff4419409c7f1319ab211609d9cd`.
Original emitted Node preload SHA256
`742b82f02df909e9b862b6117c9ce999ea5ef06b88aa8221356cf5efcdf606b3`,
Node --permission --allow-fs-read=<staged source> --allow-fs-read=<preload>
--require <preload>, no write/network/process capability, verified import
allowlist fs/vm/assert only. Node wall 45s + 5s kill grace, CPU 30s,
256 files and 32 MiB file limit; distinct private dirs.

Launcher setup blocker: initial host shell attempted /usr/bin/time, absent
(exit 127 for every selector, zero bodies and no guard preflight entered).
This was not a test result or second executed campaign. Preserved launcher
and logs; replaced only outer resource observation with shell builtin time,
maintaining timeout and strict guards, added 2 GiB Python VM cap; launched
one actual consolidated campaign. No fixture or source changed after
pre-test source SHA manifest. No retry of any entered body.

## Actual consolidated campaign results

| Group | Entered distinct | PASS | FAIL | ERROR | SKIP | Expected guard controls | Unexpected blocked audit | Exit | Test seconds | Shell elapsed/user/sys (s) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| h01h02 | 40 | 40 | 0 | 0 | 0 | 13 | 0 | 0 | 6.988 | 7.376 / 7.009 / 0.220 |
| h03 | 43 | 43 | 0 | 0 | 0 | 13 | 0 | 0 | 61.295 | 61.669 / 60.869 / 0.789 |
| h08 | 36 | 36 | 0 | 0 | 0 | 13 | 0 | 0 | 52.151 | 52.527 / 51.509 / 1.002 |
| h04 | 38 | 31 | 1 | 6 | 0 | 13 | 20 | 1 | 27.943 | 28.332 / 27.792 / 0.532 |
| focal126 | 2 | 2 | 0 | 0 | 0 | 13 | 0 | 0 | 0.413 | 0.707 / 0.591 / 0.116 |
| classic | 67 | 67 | 0 | 0 | 0 | 13 | 0 | 0 | 161.528 | 161.919 / 158.979 / 2.845 |
| boundary | 35 | 35 | 0 | 0 | 0 | 13 | 0 | 0 | 18.187 | 18.586 / 16.055 / 0.402 |
| authority | 14 | 14 | 0 | 0 | 0 | 13 | 0 | 0 | 0.448 | 0.662 / 0.546 / 0.112 |
| int | 7 | 7 | 0 | 0 | 0 | 13 | 0 | 0 | 12.246 | 12.638 / 12.283 / 0.342 |
| bplus | 22 | 22 | 0 | 0 | 0 | 13 | 0 | 0 | 192.999 | 193.424 / 189.985 / 3.219 |
| intersections | 3 | 3 | 0 | 0 | 0 | 13 | 0 | 0 | 18.057 | 18.412 / 17.983 / 0.416 |
| Total | 307 | 300 | 1 | 6 | 0 | 143 | 20 | HOLD | sum only, no historical sum | separate groups |

11 actual Python processes; all 307 exact bodies collected/entered once,
no SKIP. 269/269 outside the mixed H04/H05/H06 group, all clean group exit 0.
The mixed group itself exit 1, 31 individually observed PASS with no
method-level guard denials; group cannot be declared fully qualified. H06
13 current completeness tests PASS; historical truncation-after-consent
ERROR belongs to mixed fixture. All 43 H03/H07 PASS including
H03-16b raw rename unattributed and H03-17 Restricted simulate denied
before effect. H08/O21 36/36 PASS; H01/H02 40/40 PASS;
Classic/R3-A/legacy 67/67; original Q04, NZ255 A01–A08 plus 2 original
AST-selected bodies, C3 10, Q01–05, L01–05 and NZ261 diagnostic 35/35;
SecurityControl 14/14; original INT Python 7/7 plus actual INT02 VM;
B+ 22/22 (F01/F02, premium lineage and fresh REVISE HOLD all PASS);
3/3 additional intersections PASS. Focal NZ126 2/2 PASS.
No new defect on the qualified scopes.

Expected controls (per group): positive real descriptor open/exclusive/
link/replace/unlink, 13 expected negative cases (exterior and closed dir_fd,
traversal, multi-component, symlink, contextless relative write, exterior
rename/link/cleanup, synthetic socket/subprocess/credential/exterior SQLite).
All 11 report 13 expected denials; guard counters cleared before collection.
All exact-call contexts cleared; all final Python and Node private HOME/TMPDIR
directories empty after exit, 13/13 each. No guard-failure retries. Unexpected
audit denials are counted separately from product-oracle assertions:
20 in H04 mixed group, zero other groups, zero actual real effect observed.
No inference/provider/network/credential/native/PC/Codex/CI/main/merge/deployment.

### Node actual VM, permission model and syntax

```text
int02 exit=0 elapsed=0.070 user=0.030 system=0.041
INT02 PASS
NODE_FORBIDDEN_ATTEMPTS 0 []
bplusui exit=0 elapsed=0.049 user=0.028 system=0.023
NZ262 UI VM PASS: identity, versions, explicit confirmation, history, opaque download, ordinary legacy
NODE_FORBIDDEN_ATTEMPTS 0 []
SYNTAX_PASS
```
## Preserved H04/H05 historical-fixture failures (integrated HOLD)

The H04/H05/H06 grouped historical fixture enters all 38 bodies: see per-test
results. Exact failures observed, no retry and no product patch:

1. H04-05/06/07/09 and NZ114 embedded
   `test_consumed_approval_truncated_body_no_artifact_or_replay`:
   the old DisclosureTests fixture patches authority.control to its private
   anchored ledger but does not bind storage_paths.workspace_data to that
   private ledger. On the frozen product, `execution_authority.recheck`
   line 156 now opens the real lineage reader at
   `storage_paths.workspace_data()/'studio.sqlite'` for 12-character Classic
   IDs. At `storage_paths.session_paths` line 129 the default profile mkdir
   hits the exact NZ214 `exterior_namespace` guard. Each affected method had
   4 blocked audit events (one exterior namespace and three unbound relative
   open events while processing error). The method fails before its intended
   wire/expiry/revoke/truncation assertions. Guard refused the operations;
   do not interpret this as successful H04 transport qualification, real
   external access, a bypass, or product regression proved by this setup.
2. H04-10: original historical fixture replaces engine with ModuleType
   implementing only context/conn and older helpers. Current
   `execution_authority._classic_call_legacy` line 560 expects actual
   `engine._revision_edge(ledger,m)`; exact AttributeError
   "module 'engine' has no attribute '_revision_edge'". Zero guard denials;
   legacy path's positive assertion did not execute. This is an incompatible
   stub, not proof production engine lacks the function.
3. H05 `test_api_auth_and_separate_confirmation` fails exact positive assertion
   400 != 201 at line 132. Only HTTP status was retained by oracle; its
   error body was not logged, so do not claim exact causal exception.
   Static fixture explanation: its storage_paths.workspace_data explicitly
   raises AssertionError('storage forbidden'); newer public_mission calls
   revision_projection, which now opens the anchored host lineage reader
   via that function, while the old fixture only patches engine.conn with
   a typed denial. Current app.py catches exceptions and responds 400.
   This is a plausible incompatible planning-only fixture; H05 API positive
   remains unqualified, not a proven product defect. Other H05 negative/positive
   method results are recorded individually. No mock replacement to force 201.

All 20 forbidden audit attempts were **blocked** (not expected preflight
controls); no real socket/DNS/connect/subprocess calls, outer counters 0/0/0/0.
No source or guard relaxation, no retries. Next narrow authorized correction:
bind historical H04 private workspace to its actual ledger and use real
lineage checks for the legacy call; give the H05 API fixture a genuine
isolated anchored lineage/read path; requalify exact 7 affected bodies
including the embedded truncated response, preserving their assertions.
Do not classify these seven as PASS or reopen the frozen product without
independent evidence.

### Exact failing evidence (paths normalized only)

```text
======================================================================
ERROR: test_h04_05_sink_url_and_actual_wire_mismatch (test_crossref_disclosure.DisclosureTests.test_h04_05_sink_url_and_actual_wire_mismatch)
----------------------------------------------------------------------
Traceback (most recent call last):
  File "<source>/tests/test_crossref_disclosure.py", line 160, in test_h04_05_sink_url_and_actual_wire_mismatch
    with scope:
         ^^^^^
  File "/usr/lib/python3.13/contextlib.py", line 141, in __enter__
    return next(self.gen)
  File "<source>/execution_authority.py", line 131, in scope
    recheck(active)
    ~~~~~~~^^^^^^^^
  File "<source>/execution_authority.py", line 156, in recheck
    with read_transaction(storage_paths.workspace_data()/'studio.sqlite') as db:
                          ~~~~~~~~~~~~~~~~~~~~~~~~~~~~^^
  File "<source>/storage_paths.py", line 154, in workspace_data
    return session_paths().workspace
           ~~~~~~~~~~~~~^^
  File "<source>/storage_paths.py", line 129, in session_paths
    profile.mkdir(parents=True, exist_ok=True)
    ~~~~~~~~~~~~~^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "/usr/lib/python3.13/pathlib/_local.py", line 724, in mkdir
    os.mkdir(self, mode)
    ~~~~~~~~^^^^^^^^^^^^
  File "<runner>/h04.py", line 243, in audit
    namespace_path(args[0],fd,op)
    ~~~~~~~~~~~~~~^^^^^^^^^^^^^^^
  File "<runner>/h04.py", line 201, in namespace_path
    deny("exterior_namespace")
    ~~~~^^^^^^^^^^^^^^^^^^^^^^
  File "<runner>/h04.py", line 72, in deny
    raise PermissionError("NZ214 denied "+code)
PermissionError: NZ214 denied exterior_namespace

======================================================================
ERROR: test_h04_06_expiry_after_sink_before_transport (test_crossref_disclosure.DisclosureTests.test_h04_06_expiry_after_sink_before_transport)
----------------------------------------------------------------------
Traceback (most recent call last):
  File "<source>/tests/test_crossref_disclosure.py", line 174, in test_h04_06_expiry_after_sink_before_transport
    with scope:
         ^^^^^
  File "/usr/lib/python3.13/contextlib.py", line 141, in __enter__
    return next(self.gen)
  File "<source>/execution_authority.py", line 131, in scope
    recheck(active)
    ~~~~~~~^^^^^^^^
  File "<source>/execution_authority.py", line 156, in recheck
    with read_transaction(storage_paths.workspace_data()/'studio.sqlite') as db:
                          ~~~~~~~~~~~~~~~~~~~~~~~~~~~~^^
  File "<source>/storage_paths.py", line 154, in workspace_data
    return session_paths().workspace
           ~~~~~~~~~~~~~^^
  File "<source>/storage_paths.py", line 129, in session_paths
    profile.mkdir(parents=True, exist_ok=True)
    ~~~~~~~~~~~~~^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "/usr/lib/python3.13/pathlib/_local.py", line 724, in mkdir
    os.mkdir(self, mode)
    ~~~~~~~~^^^^^^^^^^^^
  File "<runner>/h04.py", line 243, in audit
    namespace_path(args[0],fd,op)
    ~~~~~~~~~~~~~~^^^^^^^^^^^^^^^
  File "<runner>/h04.py", line 201, in namespace_path
    deny("exterior_namespace")
    ~~~~^^^^^^^^^^^^^^^^^^^^^^
  File "<runner>/h04.py", line 72, in deny
    raise PermissionError("NZ214 denied "+code)
PermissionError: NZ214 denied exterior_namespace

======================================================================
ERROR: test_h04_07_revocation_after_admission_before_send (test_crossref_disclosure.DisclosureTests.test_h04_07_revocation_after_admission_before_send)
----------------------------------------------------------------------
Traceback (most recent call last):
  File "<source>/tests/test_crossref_disclosure.py", line 184, in test_h04_07_revocation_after_admission_before_send
    with scope:
         ^^^^^
  File "/usr/lib/python3.13/contextlib.py", line 141, in __enter__
    return next(self.gen)
  File "<source>/execution_authority.py", line 131, in scope
    recheck(active)
    ~~~~~~~^^^^^^^^
  File "<source>/execution_authority.py", line 156, in recheck
    with read_transaction(storage_paths.workspace_data()/'studio.sqlite') as db:
                          ~~~~~~~~~~~~~~~~~~~~~~~~~~~~^^
  File "<source>/storage_paths.py", line 154, in workspace_data
    return session_paths().workspace
           ~~~~~~~~~~~~~^^
  File "<source>/storage_paths.py", line 129, in session_paths
    profile.mkdir(parents=True, exist_ok=True)
    ~~~~~~~~~~~~~^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "/usr/lib/python3.13/pathlib/_local.py", line 724, in mkdir
    os.mkdir(self, mode)
    ~~~~~~~~^^^^^^^^^^^^
  File "<runner>/h04.py", line 243, in audit
    namespace_path(args[0],fd,op)
    ~~~~~~~~~~~~~~^^^^^^^^^^^^^^^
  File "<runner>/h04.py", line 201, in namespace_path
    deny("exterior_namespace")
    ~~~~^^^^^^^^^^^^^^^^^^^^^^
  File "<runner>/h04.py", line 72, in deny
    raise PermissionError("NZ214 denied "+code)
PermissionError: NZ214 denied exterior_namespace

======================================================================
ERROR: test_h04_09_exact_one_http_get_and_transport_replay (test_crossref_disclosure.DisclosureTests.test_h04_09_exact_one_http_get_and_transport_replay)
----------------------------------------------------------------------
Traceback (most recent call last):
  File "<source>/tests/test_crossref_disclosure.py", line 208, in test_h04_09_exact_one_http_get_and_transport_replay
    with scope:
         ^^^^^
  File "/usr/lib/python3.13/contextlib.py", line 141, in __enter__
    return next(self.gen)
  File "<source>/execution_authority.py", line 131, in scope
    recheck(active)
    ~~~~~~~^^^^^^^^
  File "<source>/execution_authority.py", line 156, in recheck
    with read_transaction(storage_paths.workspace_data()/'studio.sqlite') as db:
                          ~~~~~~~~~~~~~~~~~~~~~~~~~~~~^^
  File "<source>/storage_paths.py", line 154, in workspace_data
    return session_paths().workspace
           ~~~~~~~~~~~~~^^
  File "<source>/storage_paths.py", line 129, in session_paths
    profile.mkdir(parents=True, exist_ok=True)
    ~~~~~~~~~~~~~^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "/usr/lib/python3.13/pathlib/_local.py", line 724, in mkdir
    os.mkdir(self, mode)
    ~~~~~~~~^^^^^^^^^^^^
  File "<runner>/h04.py", line 243, in audit
    namespace_path(args[0],fd,op)
    ~~~~~~~~~~~~~~^^^^^^^^^^^^^^^
  File "<runner>/h04.py", line 201, in namespace_path
    deny("exterior_namespace")
    ~~~~^^^^^^^^^^^^^^^^^^^^^^
  File "<runner>/h04.py", line 72, in deny
    raise PermissionError("NZ214 denied "+code)
PermissionError: NZ214 denied exterior_namespace

======================================================================
ERROR: test_h04_10_classic_and_autonomous_admit_and_other_route (test_crossref_disclosure.DisclosureTests.test_h04_10_classic_and_autonomous_admit_and_other_route)
----------------------------------------------------------------------
Traceback (most recent call last):
  File "<source>/tests/test_crossref_disclosure.py", line 227, in test_h04_10_classic_and_autonomous_admit_and_other_route
    result=auth.classic_call(MID,"research",{"query":QUERY},
        lambda:research.literature(QUERY,Path(self.temp.name)),route="crossref")
  File "<source>/execution_authority.py", line 604, in classic_call
    if task is None:return _classic_call_legacy(mid,kind,args,callback,route)
                           ~~~~~~~~~~~~~~~~~~~~^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "<source>/execution_authority.py", line 560, in _classic_call_legacy
    if engine._revision_edge(ledger,m):raise SecurityDenied('classic_revision_legacy_call')
       ^^^^^^^^^^^^^^^^^^^^^
AttributeError: module 'engine' has no attribute '_revision_edge'

======================================================================
ERROR: test_consumed_approval_truncated_body_no_artifact_or_replay (__main__.TruncatedAfterConsent.test_consumed_approval_truncated_body_no_artifact_or_replay)
----------------------------------------------------------------------
Traceback (most recent call last):
  File "<runner>/h04.py", line 431, in test_consumed_approval_truncated_body_no_artifact_or_replay
    with scope:
         ^^^^^
  File "/usr/lib/python3.13/contextlib.py", line 141, in __enter__
    return next(self.gen)
  File "<source>/execution_authority.py", line 131, in scope
    recheck(active)
    ~~~~~~~^^^^^^^^
  File "<source>/execution_authority.py", line 156, in recheck
    with read_transaction(storage_paths.workspace_data()/'studio.sqlite') as db:
                          ~~~~~~~~~~~~~~~~~~~~~~~~~~~~^^
  File "<source>/storage_paths.py", line 154, in workspace_data
    return session_paths().workspace
           ~~~~~~~~~~~~~^^
  File "<source>/storage_paths.py", line 129, in session_paths
    profile.mkdir(parents=True, exist_ok=True)
    ~~~~~~~~~~~~~^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "/usr/lib/python3.13/pathlib/_local.py", line 724, in mkdir
    os.mkdir(self, mode)
    ~~~~~~~~^^^^^^^^^^^^
  File "<runner>/h04.py", line 243, in audit
    namespace_path(args[0],fd,op)
    ~~~~~~~~~~~~~~^^^^^^^^^^^^^^^
  File "<runner>/h04.py", line 201, in namespace_path
    deny("exterior_namespace")
    ~~~~^^^^^^^^^^^^^^^^^^^^^^
  File "<runner>/h04.py", line 72, in deny
    raise PermissionError("NZ214 denied "+code)
PermissionError: NZ214 denied exterior_namespace

======================================================================
FAIL: test_api_auth_and_separate_confirmation (test_classic_advisor_consent.ConsentTests.test_api_auth_and_separate_confirmation)
----------------------------------------------------------------------
Traceback (most recent call last):
  File "<source>/tests/test_classic_advisor_consent.py", line 132, in test_api_auth_and_separate_confirmation
    self.assertEqual(status,201)
    ~~~~~~~~~~~~~~~~^^^^^^^^^^^^
AssertionError: 400 != 201

```

### All unexpected audit denial events from mixed group
```text
FORBIDDEN_AUDIT_ATTEMPTS 20 [('test_h04_05_sink_url_and_actual_wire_mismatch', 'exterior_namespace'), ('test_h04_05_sink_url_and_actual_wire_mismatch', 'unbound_relative_open'), ('test_h04_05_sink_url_and_actual_wire_mismatch', 'unbound_relative_open'), ('test_h04_05_sink_url_and_actual_wire_mismatch', 'unbound_relative_open'), ('test_h04_06_expiry_after_sink_before_transport', 'exterior_namespace'), ('test_h04_06_expiry_after_sink_before_transport', 'unbound_relative_open'), ('test_h04_06_expiry_after_sink_before_transport', 'unbound_relative_open'), ('test_h04_06_expiry_after_sink_before_transport', 'unbound_relative_open'), ('test_h04_07_revocation_after_admission_before_send', 'exterior_namespace'), ('test_h04_07_revocation_after_admission_before_send', 'unbound_relative_open'), ('test_h04_07_revocation_after_admission_before_send', 'unbound_relative_open'), ('test_h04_07_revocation_after_admission_before_send', 'unbound_relative_open'), ('test_h04_09_exact_one_http_get_and_transport_replay', 'exterior_namespace'), ('test_h04_09_exact_one_http_get_and_transport_replay', 'unbound_relative_open'), ('test_h04_09_exact_one_http_get_and_transport_replay', 'unbound_relative_open'), ('test_h04_09_exact_one_http_get_and_transport_replay', 'unbound_relative_open'), ('test_consumed_approval_truncated_body_no_artifact_or_replay', 'exterior_namespace'), ('test_consumed_approval_truncated_body_no_artifact_or_replay', 'unbound_relative_open'), ('test_consumed_approval_truncated_body_no_artifact_or_replay', 'unbound_relative_open'), ('test_consumed_approval_truncated_body_no_artifact_or_replay', 'unbound_relative_open')]
```

## Existing suite inventory, coverage and explicit NOT_RUN

Static AST inventory of exact base: 72 Python test files, 974 directly
declared test methods (not unittest discovery, inherited/dynamic duplicates
not counted). Plus 4 JS test files and 2 Python fixture/harness files.
Three new methods added, 977 direct total. Of these, 303 were entered once
(300 original + 3 additions); 4 other exact historical report-embedded
methods are included above, total 307. The two NZ255 HistoricalOperator
runtime IDs map to the original DispatchTests body IDs, so no duplicate.
Remaining 674 directly declared original methods were NOT_RUN. These are
not asserted ineligible universally: they are outside the authoritative
focused campaign, some require broader provider/library/native/real socket,
credential or unavailable guard-compatible setup. No blanket unittest
discovery or general audit, no claim of passing an unexecuted body.
Standalone pairing/STOP UI scripts not selected; pairing setup used
by INT02, and current two specified VM oracles separately PASS.

| Exact current repository test file | Declared direct | Entered | NOT_RUN |
|---|---:|---:|---:|
| test_agents.py | 4 | 0 | 4 |
| test_artifact_provenance.py | 28 | 28 | 0 |
| test_autonomous.py | 20 | 0 | 20 |
| test_benchmark_reliability.py | 11 | 0 | 11 |
| test_capacity.py | 13 | 0 | 13 |
| test_classic_advisor_consent.py | 10 | 10 | 0 |
| test_classic_artifact_provenance.py | 67 | 67 | 0 |
| test_cle_admission_registry_local.py | 3 | 0 | 3 |
| test_cle_cp04_components.py | 12 | 0 | 12 |
| test_cle_cp04_shadow_local.py | 9 | 0 | 9 |
| test_cle_cp05_exact_host_components.py | 21 | 0 | 21 |
| test_cle_cp05_manifest_components.py | 35 | 0 | 35 |
| test_cle_host_components.py | 17 | 0 | 17 |
| test_cle_reconciliation_components.py | 8 | 0 | 8 |
| test_cle_reconciliation_local.py | 6 | 0 | 6 |
| test_cp05_active.py | 18 | 0 | 18 |
| test_credentials.py | 6 | 0 | 6 |
| test_crossref_disclosure.py | 13 | 13 | 0 |
| test_docker_network_qualification.py | 20 | 0 | 20 |
| test_ecosystem.py | 16 | 0 | 16 |
| test_engine.py | 5 | 0 | 5 |
| test_engineering_execution.py | 38 | 0 | 38 |
| test_engineering_publication_contract.py | 25 | 25 | 0 |
| test_evidence_integrity.py | 11 | 0 | 11 |
| test_execution_dispatch.py | 17 | 2 | 15 |
| test_experience_journal.py | 14 | 0 | 14 |
| test_export_guard.py | 4 | 0 | 4 |
| test_external_crash.py | 2 | 0 | 2 |
| test_external_providers.py | 20 | 0 | 20 |
| test_hardening_integration.py | 7 | 7 | 0 |
| test_http.py | 9 | 0 | 9 |
| test_intelligence.py | 8 | 0 | 8 |
| test_lab.py | 11 | 0 | 11 |
| test_learning_authorized_admission.py | 25 | 0 | 25 |
| test_learning_batch.py | 22 | 0 | 22 |
| test_learning_core.py | 52 | 0 | 52 |
| test_learning_cp04_epistemic.py | 13 | 0 | 13 |
| test_learning_cp05_exact_use.py | 15 | 0 | 15 |
| test_learning_evidence_adapter.py | 33 | 0 | 33 |
| test_learning_host_integration.py | 11 | 0 | 11 |
| test_learning_off_boundary.py | 9 | 0 | 9 |
| test_learning_release_reader.py | 9 | 0 | 9 |
| test_managed_process.py | 1 | 0 | 1 |
| test_native_registry.py | 2 | 0 | 2 |
| test_nz119_review_coverage.py | 26 | 26 | 0 |
| test_nz220_public_read_liveness.py | 5 | 5 | 0 |
| test_nz242_changed_read_callers.py | 5 | 5 | 0 |
| test_nz252_operator_mutations.py | 10 | 10 | 0 |
| test_nz255_operator_admission_busy.py | 8 | 8 | 0 |
| test_nz261_successor_boundaries.py | 5 | 5 | 0 |
| test_nz262_revision.py | 18 | 18 | 0 |
| test_nz262_revision_extra.py | 4 | 4 | 0 |
| test_nz268_revision_intersections.py | 3 | 3 | 0 |
| test_operator_pairing.py | 18 | 18 | 0 |
| test_profile_ownership.py | 1 | 0 | 1 |
| test_q3_offline_review.py | 5 | 0 | 5 |
| test_quality.py | 7 | 0 | 7 |
| test_registry.py | 6 | 0 | 6 |
| test_residual_r2_product.py | 11 | 0 | 11 |
| test_residual_r2_q1.py | 10 | 0 | 10 |
| test_residual_safety.py | 15 | 0 | 15 |
| test_restricted_policy.py | 7 | 0 | 7 |
| test_router.py | 9 | 0 | 9 |
| test_safe_artifacts.py | 5 | 0 | 5 |
| test_secret_persistence.py | 5 | 0 | 5 |
| test_secure_http.py | 5 | 0 | 5 |
| test_secure_http_common_completeness.py | 13 | 13 | 0 |
| test_secure_http_completeness.py | 8 | 0 | 8 |
| test_security_control.py | 14 | 14 | 0 |
| test_security_state_recovery.py | 5 | 0 | 5 |
| test_stop_admission.py | 22 | 22 | 0 |
| test_storage_paths.py | 19 | 0 | 19 |
| test_v04.py | 8 | 0 | 8 |

Native/physical/real family/provider/deployment, Windows/WSL/WSB/bwrap,
OS operator identity and physical STOP persistence/termination remain HOLD;
no real feature activation. Prior NZ262 136+2 and NZ267 22+2 results stay
separate. No claim of historical summation.

## Exact distinct method IDs and per-oracle results

Columns: fully-qualified runtime ID | status | body entered count |
unexpected blocked audit attempts | accepted descriptor-relative writes.
The two HistoricalOperator IDs use the corresponding original
test_execution_dispatch.py AST bodies, and four __main__ IDs come from exact
report-embedded historical definitions. No source body edited.

### h01h02
```text
test_stop_admission.StopAdmission.test_h02_01_saturated_ordinary_authenticated_stop | PASS | 1 | 0 | 0
test_stop_admission.StopAdmission.test_h02_02_reserved_non_stop_never_dispatch | PASS | 1 | 0 | 0
test_stop_admission.StopAdmission.test_h02_03_missing_invalid_duplicate_auth | PASS | 1 | 0 | 0
test_stop_admission.StopAdmission.test_h02_04_host_origin_cross_site | PASS | 1 | 0 | 0
test_stop_admission.StopAdmission.test_h02_05_framing_json_and_bounds | PASS | 1 | 0 | 0
test_stop_admission.StopAdmission.test_h02_06_fragmented_total_deadline_including_thread_delay | PASS | 1 | 0 | 0
test_stop_admission.StopAdmission.test_h02_07_errors_release_slots_exactly_once | PASS | 1 | 0 | 0
test_stop_admission.StopAdmission.test_h02_08_latch_does_not_wait_gate_storage_or_cancel | PASS | 1 | 0 | 0
test_stop_admission.StopAdmission.test_h02_09_persistence_failure_sticky_no_retry | PASS | 1 | 0 | 0
test_stop_admission.StopAdmission.test_h02_10_concurrent_stop_single_flight | PASS | 1 | 0 | 0
test_stop_admission.StopAdmission.test_h02_11_dispatched_effect_uncertain_no_replay | PASS | 1 | 0 | 0
test_stop_admission.StopAdmission.test_h02_12_reserved_busy_refuses_without_thread | PASS | 1 | 0 | 0
test_stop_admission.StopAdmission.test_h02_13_marker_independent_of_http | PASS | 1 | 0 | 0
test_stop_admission.StopAdmission.test_h02_14_ordinary_route_and_ordinary_stop_parser | PASS | 1 | 0 | 0
test_stop_admission.StopAdmission.test_h02_15_restart_marker_and_durable_ledger_only | PASS | 1 | 0 | 0
test_stop_admission.StopAdmission.test_h02_16_no_callback_is_not_cleanup_proof | PASS | 1 | 0 | 0
test_stop_admission.StopAdmission.test_h02_17_shutdown_before_watch | PASS | 1 | 0 | 0
test_stop_admission.StopAdmission.test_h02_18_shutdown_inflight_timeout | PASS | 1 | 0 | 0
test_stop_admission.StopAdmission.test_h02_19_shutdown_failed | PASS | 1 | 0 | 0
test_stop_admission.StopAdmission.test_h02_20_shutdown_idle | PASS | 1 | 0 | 0
test_stop_admission.StopAdmission.test_h02_21_persistence_before_blocked_callback_is_not_completion | PASS | 1 | 0 | 0
test_stop_admission.StopAdmission.test_h02_22_closing_wake_checks_existing_marker_before_idle_exit | PASS | 1 | 0 | 0
test_operator_pairing.Pairing.test_p01_public_bootstrap_no_secret | PASS | 1 | 0 | 0
test_operator_pairing.Pairing.test_p02_exact_manual_console_command | PASS | 1 | 0 | 0
test_operator_pairing.Pairing.test_p03_headless_redirect_and_publish_failure | PASS | 1 | 0 | 0
test_operator_pairing.Pairing.test_p04_invalid_and_constant_time | PASS | 1 | 0 | 0
test_operator_pairing.Pairing.test_p05_expiry_exact_boundary | PASS | 1 | 0 | 0
test_operator_pairing.Pairing.test_p06_replay_and_distinct_session | PASS | 1 | 0 | 0
test_operator_pairing.Pairing.test_p07_concurrent_one_winner | PASS | 1 | 0 | 0
test_operator_pairing.Pairing.test_p08_global_five_attempts_manual_reissue | PASS | 1 | 0 | 0
test_operator_pairing.Pairing.test_p09_lost_response_no_replay | PASS | 1 | 0 | 0
test_operator_pairing.Pairing.test_p10_restart_reload_no_bootstrap_fallback | PASS | 1 | 0 | 0
test_operator_pairing.Pairing.test_p11_origin_framing_schema_and_deadline | PASS | 1 | 0 | 0
test_operator_pairing.Pairing.test_p12_rotation_old_token_and_stop_fence | PASS | 1 | 0 | 0
test_operator_pairing.Pairing.test_p13_reserved_pair_never_dispatch_stop_independent | PASS | 1 | 0 | 0
test_operator_pairing.Pairing.test_p14_pair_after_stop_no_reset | PASS | 1 | 0 | 0
test_operator_pairing.Pairing.test_p15_shutdown_blocked_reader_no_late_issue | PASS | 1 | 0 | 0
test_operator_pairing.Pairing.test_p16_marker_ctrl_c_shutdown_unchanged | PASS | 1 | 0 | 0
test_operator_pairing.Pairing.test_p17_secret_registration_no_logging_or_persistence | PASS | 1 | 0 | 0
test_operator_pairing.Pairing.test_p18_late_publish_cannot_authorize_after_shutdown | PASS | 1 | 0 | 0
```

### h03
```text
test_engineering_publication_contract.EngineeringPublicationContract.test_common_source_reader_verifies_digest | PASS | 1 | 0 | 0
test_engineering_publication_contract.EngineeringPublicationContract.test_published_bytes_and_receipt_match | PASS | 1 | 0 | 1
test_engineering_publication_contract.EngineeringPublicationContract.test_reader_refusal_has_no_publication | PASS | 1 | 0 | 0
test_engineering_publication_contract.EngineeringPublicationContract.test_size_limit_has_no_publication | PASS | 1 | 0 | 0
test_engineering_publication_contract.ExtendedPublicationContract.test_h03_05_parent_substitution_uses_pinned_directory | PASS | 1 | 0 | 0
test_engineering_publication_contract.ExtendedPublicationContract.test_h03_06_windows_parent_reparse_refused | PASS | 1 | 0 | 0
test_engineering_publication_contract.ExtendedPublicationContract.test_h03_07_windows_leaf_wrong_final_path_refused | PASS | 1 | 0 | 0
test_engineering_publication_contract.ExtendedPublicationContract.test_h03_08_same_windows_handle_no_reopen | PASS | 1 | 0 | 0
test_engineering_publication_contract.ExtendedPublicationContract.test_h03_09_identity_and_ctime_drift_denied_publication | PASS | 1 | 0 | 0
test_engineering_publication_contract.ExtendedPublicationContract.test_h03_10_hardlink_nonregular_denied | PASS | 1 | 0 | 0
test_engineering_publication_contract.ExtendedPublicationContract.test_h03_11_growth_aggregate_bounds | PASS | 1 | 0 | 1
test_engineering_publication_contract.ExtendedPublicationContract.test_h03_12_second_file_refusal_no_partial_final | PASS | 1 | 0 | 1
test_engineering_publication_contract.ExtendedPublicationContract.test_h03_13_fdopen_failure_single_close_posix | PASS | 1 | 0 | 0
test_engineering_publication_contract.ExtendedPublicationContract.test_h03_14_windows_parent_release_if_fdopen_fails | PASS | 1 | 0 | 0
test_engineering_publication_contract.ExtendedPublicationContract.test_h03_15_h07_identity_and_ctime_preserved | PASS | 1 | 0 | 0
test_engineering_publication_contract.ExtendedPublicationContract.test_h03_16_verified_staging_rekeys_capture | PASS | 1 | 0 | 1
test_engineering_publication_contract.ExtendedPublicationContract.test_h03_16b_raw_rename_still_unattributed | PASS | 1 | 0 | 1
test_engineering_publication_contract.ExtendedPublicationContract.test_h03_17_restricted_simulate_deny_before_effect | PASS | 1 | 0 | 0
test_engineering_publication_contract.ExtendedPublicationContract.test_h03_18_competing_target_not_replaced | PASS | 1 | 0 | 1
test_engineering_publication_contract.ExtendedPublicationContract.test_h03_19_uncaptured_extra_missing_and_empty_dir | PASS | 1 | 0 | 4
test_engineering_publication_contract.ExtendedPublicationContract.test_h03_20_same_byte_replacement_inode_denied | PASS | 1 | 0 | 2
test_engineering_publication_contract.ExtendedPublicationContract.test_h03_21_drift_before_and_after_effect | PASS | 1 | 0 | 2
test_engineering_publication_contract.ExtendedPublicationContract.test_h03_22_parent_and_final_directory_substitution | PASS | 1 | 0 | 2
test_engineering_publication_contract.ExtendedPublicationContract.test_h03_23_failure_after_effect_retains_output_and_no_replay | PASS | 1 | 0 | 1
test_engineering_publication_contract.ExtendedPublicationContract.test_h03_24_scope_mismatch_platform_refusal_and_replay | PASS | 1 | 0 | 1
test_artifact_provenance.ProvenanceTests.test_h07_01_coherent_manifest_without_receipt_rejected | PASS | 1 | 0 | 2
test_artifact_provenance.ProvenanceTests.test_h07_02_cross_mission_execution_action_and_checkpoint_identity | PASS | 1 | 0 | 5
test_artifact_provenance.ProvenanceTests.test_h07_03_role_path_size_hash_summary_and_file_identity | PASS | 1 | 0 | 3
test_artifact_provenance.ProvenanceTests.test_h07_04_failed_and_uncertain_diagnostic_only | PASS | 1 | 0 | 5
test_artifact_provenance.ProvenanceTests.test_h07_05_live_capture_crash_pre_finalize_and_preexisting | PASS | 1 | 0 | 3
test_artifact_provenance.ProvenanceTests.test_h07_06_partial_restore_and_unattributed_file | PASS | 1 | 0 | 5
test_artifact_provenance.ProvenanceTests.test_h07_07_legacy_terminal_and_anchor_inconsistent | PASS | 1 | 0 | 3
test_artifact_provenance.ProvenanceTests.test_h07_08_positive_consume_inspect_review_report_and_download | PASS | 1 | 0 | 9
test_artifact_provenance.ProvenanceTests.test_h07_09_forged_review_finish_lab_and_inspect_no_effect | PASS | 1 | 0 | 3
test_artifact_provenance.ProvenanceTests.test_h07_10_commit_rollback_no_receipt_crossref_gate_preserved | PASS | 1 | 0 | 3
test_artifact_provenance.ProvenanceTests.test_h07_11_unconfirmed_success_and_review_not_in_context | PASS | 1 | 0 | 2
test_artifact_provenance.ProvenanceTests.test_h07_12_arbitrary_kind_and_event_payload_never_projected | PASS | 1 | 0 | 1
test_artifact_provenance.ProvenanceTests.test_h07_13_report_invalid_absent_or_dependency_missing_consistent | PASS | 1 | 0 | 5
test_artifact_provenance.ProvenanceTests.test_h07_14_valid_report_independent_of_legacy_diagnostic | PASS | 1 | 0 | 6
test_artifact_provenance.ProvenanceTests.test_h07_15_qualified_context_and_public_start_pause | PASS | 1 | 0 | 6
test_artifact_provenance.ProvenanceTests.test_h07_p01_exact_publication_receipt_and_consumer | PASS | 1 | 0 | 4
test_artifact_provenance.ProvenanceTests.test_h07_p02_uncertain_publication_and_crash_no_receipt | PASS | 1 | 0 | 7
test_artifact_provenance.ProvenanceTests.test_h07_p03_stop_before_and_after_possible_publication_no_receipt | PASS | 1 | 0 | 7
```

### h08
```text
test_artifact_provenance.ProvenanceTests.test_o21_a_anchored_complete_ancestry_and_finish | PASS | 1 | 0 | 9
test_artifact_provenance.ProvenanceTests.test_o21_b_coverage_binding_without_h07_receipt | PASS | 1 | 0 | 5
test_artifact_provenance.ProvenanceTests.test_o21_c_h07_valid_h08_incomplete_ancestry | PASS | 1 | 0 | 7
test_artifact_provenance.ProvenanceTests.test_o21_d_binding_tampered_after_seal | PASS | 1 | 0 | 5
test_artifact_provenance.ProvenanceTests.test_o21_e_latest_unanchored_pass_and_revise_no_fallback | PASS | 1 | 0 | 5
test_artifact_provenance.ProvenanceTests.test_o21_f_change_between_report_prepare_and_finalize | PASS | 1 | 0 | 7
test_artifact_provenance.ProvenanceTests.test_o21_g_terminal_rollback_no_report_receipt | PASS | 1 | 0 | 7
test_artifact_provenance.ProvenanceTests.test_o21_h_disagreeing_snapshot_context_refused | PASS | 1 | 0 | 5
test_artifact_provenance.ProvenanceTests.test_o21_i_public_projections_hide_binding_and_label_eligibility | PASS | 1 | 0 | 5
test_artifact_provenance.ProvenanceTests.test_o21_j_strict_json_real_summary_and_transitive_family | PASS | 1 | 0 | 8
test_nz119_review_coverage.Coverage.test_claim | PASS | 1 | 0 | 3
test_nz119_review_coverage.Coverage.test_complete | PASS | 1 | 0 | 3
test_nz119_review_coverage.Coverage.test_csv | PASS | 1 | 0 | 4
test_nz119_review_coverage.Coverage.test_cycle | PASS | 1 | 0 | 3
test_nz119_review_coverage.Coverage.test_deep_missing | PASS | 1 | 0 | 4
test_nz119_review_coverage.Coverage.test_digest | PASS | 1 | 0 | 4
test_nz119_review_coverage.Coverage.test_export | PASS | 1 | 0 | 3
test_nz119_review_coverage.Coverage.test_family | PASS | 1 | 0 | 3
test_nz119_review_coverage.Coverage.test_fragment | PASS | 1 | 0 | 3
test_nz119_review_coverage.Coverage.test_identity | PASS | 1 | 0 | 3
test_nz119_review_coverage.Coverage.test_latest_incomplete | PASS | 1 | 0 | 4
test_nz119_review_coverage.Coverage.test_latest_revise | PASS | 1 | 0 | 4
test_nz119_review_coverage.Coverage.test_legacy | PASS | 1 | 0 | 3
test_nz119_review_coverage.Coverage.test_no_response | PASS | 1 | 0 | 3
test_nz119_review_coverage.Coverage.test_o17_missing_dependency | PASS | 1 | 0 | 3
test_nz119_review_coverage.Coverage.test_o18_probative | PASS | 1 | 0 | 17
test_nz119_review_coverage.Coverage.test_o19_order_and_duplicate | PASS | 1 | 0 | 4
test_nz119_review_coverage.Coverage.test_o20_old_binding | PASS | 1 | 0 | 5
test_nz119_review_coverage.Coverage.test_o22_duplicate_and_extra | PASS | 1 | 0 | 14
test_nz119_review_coverage.Coverage.test_optional | PASS | 1 | 0 | 11
test_nz119_review_coverage.Coverage.test_required | PASS | 1 | 0 | 3
test_nz119_review_coverage.Coverage.test_review_summary_extra | PASS | 1 | 0 | 3
test_nz119_review_coverage.Coverage.test_transitive | PASS | 1 | 0 | 3
test_nz119_review_coverage.Coverage.test_truncated | PASS | 1 | 0 | 4
test_nz119_review_coverage.Coverage.test_unknown_route | PASS | 1 | 0 | 3
test_nz119_review_coverage.Coverage.test_unknown_scope | PASS | 1 | 0 | 4
```

### h04
```text
test_crossref_disclosure.DisclosureTests.test_h04_01_route_and_public_network_alone_zero_reservations | PASS | 1 | 0 | 0
test_crossref_disclosure.DisclosureTests.test_h04_02_public_agent_cannot_authorize | PASS | 1 | 0 | 0
test_crossref_disclosure.DisclosureTests.test_h04_03_local_general_and_agent_receipt_denied | PASS | 1 | 0 | 0
test_crossref_disclosure.DisclosureTests.test_h04_04_cross_mission_and_query_mismatch | PASS | 1 | 0 | 0
test_crossref_disclosure.DisclosureTests.test_h04_05_sink_url_and_actual_wire_mismatch | ERROR | 1 | 4 | 0
test_crossref_disclosure.DisclosureTests.test_h04_06_expiry_after_sink_before_transport | ERROR | 1 | 4 | 0
test_crossref_disclosure.DisclosureTests.test_h04_07_revocation_after_admission_before_send | ERROR | 1 | 4 | 0
test_crossref_disclosure.DisclosureTests.test_h04_08_single_reservation_race_and_no_reapproval | PASS | 1 | 0 | 0
test_crossref_disclosure.DisclosureTests.test_h04_09_exact_one_http_get_and_transport_replay | ERROR | 1 | 4 | 0
test_crossref_disclosure.DisclosureTests.test_h04_10_classic_and_autonomous_admit_and_other_route | ERROR | 1 | 0 | 0
test_crossref_disclosure.DisclosureTests.test_h04_11_authenticated_endpoint_exact_text_and_ui | PASS | 1 | 0 | 0
test_crossref_disclosure.DisclosureTests.test_legacy_grant_schema_upgrade_is_anchored_and_fail_closed | PASS | 1 | 0 | 0
test_crossref_disclosure.DisclosureTests.test_nz112_r01_c1_controls_and_exact_legitimate_unicode | PASS | 1 | 0 | 0
test_classic_advisor_consent.ConsentTests.test_api_auth_and_separate_confirmation | FAIL | 1 | 0 | 0
test_classic_advisor_consent.ConsentTests.test_cloud_failure_and_format_retry_stay_local | PASS | 1 | 0 | 0
test_classic_advisor_consent.ConsentTests.test_default_off_with_gemini_configured | PASS | 1 | 0 | 0
test_classic_advisor_consent.ConsentTests.test_engine_requires_strict_confirmation | PASS | 1 | 0 | 0
test_classic_advisor_consent.ConsentTests.test_legacy_and_binding_mismatch_are_local | PASS | 1 | 0 | 0
test_classic_advisor_consent.ConsentTests.test_legitimate_receipt_and_one_mock_call | PASS | 1 | 0 | 0
test_classic_advisor_consent.ConsentTests.test_persisted_receipt_removed_or_changed_immediately_before_route | PASS | 1 | 0 | 0
test_classic_advisor_consent.ConsentTests.test_revoked_authority_fails_before_route | PASS | 1 | 0 | 0
test_classic_advisor_consent.ConsentTests.test_security_denial_from_router_not_retried_or_local_fallback | PASS | 1 | 0 | 0
test_classic_advisor_consent.ConsentTests.test_ui_default_and_explicit_request_wiring | PASS | 1 | 0 | 0
__main__.Coexistence.test_independent_approvals_same_candidate | PASS | 1 | 0 | 0
test_secure_http_common_completeness.CompletenessTests.test_chunk_terminator_separator_trailer_fail_closed | PASS | 1 | 0 | 0
test_secure_http_common_completeness.CompletenessTests.test_complete_chunked_with_trailer_and_short_reads | PASS | 1 | 0 | 0
test_secure_http_common_completeness.CompletenessTests.test_crossref_actual_caller_keeps_two_million_limit_and_no_artifact | PASS | 1 | 0 | 0
test_secure_http_common_completeness.CompletenessTests.test_deadline_before_read_and_after_final_io | PASS | 1 | 0 | 0
test_secure_http_common_completeness.CompletenessTests.test_exact_content_length_and_json_load | PASS | 1 | 0 | 0
test_secure_http_common_completeness.CompletenessTests.test_finite_read_is_complete_bound_not_prefix | PASS | 1 | 0 | 0
test_secure_http_common_completeness.CompletenessTests.test_framing_headers_ambiguous_malformed_or_absent | PASS | 1 | 0 | 0
test_secure_http_common_completeness.CompletenessTests.test_global_and_caller_caps_and_framing_cap | PASS | 1 | 0 | 0
test_secure_http_common_completeness.CompletenessTests.test_inventory_unchanged_positive_negative_controls | PASS | 1 | 0 | 0
test_secure_http_common_completeness.CompletenessTests.test_real_external_read1_loop_validates_before_first_byte | PASS | 1 | 0 | 0
test_secure_http_common_completeness.CompletenessTests.test_revocation_between_underlying_reads_or_buffer_reads | PASS | 1 | 0 | 0
test_secure_http_common_completeness.CompletenessTests.test_urlopen_routes_through_wrapper_no_raw_read_access | PASS | 1 | 0 | 0
test_secure_http_common_completeness.CompletenessTests.test_valid_json_content_length_truncation_not_positive | PASS | 1 | 0 | 0
__main__.TruncatedAfterConsent.test_consumed_approval_truncated_body_no_artifact_or_replay | ERROR | 1 | 4 | 0
```

### focal126
```text
__main__.Focal.test_h04_no_crossref_consent | PASS | 1 | 0 | 1
__main__.Focal.test_h05_no_advisor_consent | PASS | 1 | 0 | 0
```

### classic
```text
test_classic_artifact_provenance.ClassicProvenance.test_a01_stable_handle_exact_bytes_and_safe_name_single_capture | PASS | 1 | 0 | 1
test_classic_artifact_provenance.ClassicProvenance.test_a02_same_bytes_reselection_changes_identity | PASS | 1 | 0 | 2
test_classic_artifact_provenance.ClassicProvenance.test_a03_unselected_new_attempt_denies_old | PASS | 1 | 0 | 2
test_classic_artifact_provenance.ClassicProvenance.test_a04_changed_bytes_and_replacement_identity | PASS | 1 | 0 | 1
test_classic_artifact_provenance.ClassicProvenance.test_a05_unknown_cross_mission_and_ambiguous_handles | PASS | 1 | 0 | 3
test_classic_artifact_provenance.ClassicProvenance.test_a06_raw_path_and_wrong_version_no_fallback | PASS | 1 | 0 | 1
test_classic_artifact_provenance.ClassicProvenance.test_a07_derived_handle_current_snapshot_and_stale_denial | PASS | 1 | 0 | 3
test_classic_artifact_provenance.ClassicProvenance.test_b01_two_leaves_explicit_selected_not_last | PASS | 1 | 0 | 2
test_classic_artifact_provenance.ClassicProvenance.test_b02_unattributed_file_never_output | PASS | 1 | 0 | 3
test_classic_artifact_provenance.ClassicProvenance.test_b03_same_text_wrong_path_modified_or_replaced | PASS | 1 | 0 | 1
test_classic_artifact_provenance.ClassicProvenance.test_b04_mission_task_attempt_request_identity_swap | PASS | 1 | 0 | 1
test_classic_artifact_provenance.ClassicProvenance.test_b05_router_propagates_selected_actual_leaf | PASS | 1 | 0 | 4
test_classic_artifact_provenance.ClassicProvenance.test_b06_failed_and_uncertain_diagnostic_only | PASS | 1 | 0 | 2
test_classic_artifact_provenance.ClassicProvenance.test_b07_crash_before_task_selection | PASS | 1 | 0 | 1
test_classic_artifact_provenance.ClassicProvenance.test_b08_selection_rollback_no_positive_checkpoint | PASS | 1 | 0 | 1
test_classic_artifact_provenance.ClassicProvenance.test_b09_partial_ledger_restore_anchor_detected | PASS | 1 | 0 | 1
test_classic_artifact_provenance.ClassicProvenance.test_b10_two_parallel_tasks_callbacks_outside_db_lock | PASS | 1 | 0 | 2
test_classic_artifact_provenance.ClassicProvenance.test_b11_new_attempt_invalidates_restored_previous_selection | PASS | 1 | 0 | 2
test_classic_artifact_provenance.ClassicProvenance.test_b12_native_uncaptured_and_untracked_leaf_hold | PASS | 1 | 0 | 1
test_classic_artifact_provenance.ClassicProvenance.test_b13_legacy_manual_dataset_not_output | PASS | 1 | 0 | 4
test_classic_artifact_provenance.ClassicProvenance.test_b14_qualified_dependencies_download_and_report_hold | PASS | 1 | 0 | 2
test_classic_artifact_provenance.ClassicProvenance.test_b15_existing_autonomous_receipt_same_ledger_unchanged | PASS | 1 | 0 | 4
test_classic_artifact_provenance.ClassicProvenance.test_b16_selection_cannot_be_forged_in_checkpoint | PASS | 1 | 0 | 2
test_classic_artifact_provenance.ClassicProvenance.test_b17_revise_without_selection_no_dependency_reopen_or_dispatch | PASS | 1 | 0 | 3
test_classic_artifact_provenance.ClassicProvenance.test_b18_raw_feedback_denied_before_reserve_then_distinct_qualified_text | PASS | 1 | 0 | 3
test_classic_artifact_provenance.ClassicProvenance.test_c01_stale_checkpoint_before_first_new_dispatch | PASS | 1 | 0 | 1
test_classic_artifact_provenance.ClassicProvenance.test_c02_upstream_reselected_same_text_after_context | PASS | 1 | 0 | 2
test_classic_artifact_provenance.ClassicProvenance.test_c03_public_projection_no_internal_feedback_or_arbitrary_output | PASS | 1 | 0 | 1
test_classic_artifact_provenance.ClassicProvenance.test_c04_fragment_request_and_current_source_checked_at_boundaries | PASS | 1 | 0 | 2
test_classic_artifact_provenance.ClassicProvenance.test_c05_missing_duplicate_cycle_and_unbound_legacy_deny | PASS | 1 | 0 | 1
test_classic_artifact_provenance.ClassicProvenance.test_c06_multi_source_order_transitive_and_parallel | PASS | 1 | 0 | 8
test_classic_artifact_provenance.ClassicProvenance.test_d01_persisted_uncertain_blocks_transitive_consumption | PASS | 1 | 0 | 2
test_classic_artifact_provenance.ClassicProvenance.test_d02_callback_uncertain_never_qualifies | PASS | 1 | 0 | 1
test_classic_artifact_provenance.ClassicProvenance.test_d03_selection_checks_both_checkpoints_without_reexecution | PASS | 1 | 0 | 2
test_classic_artifact_provenance.ClassicProvenance.test_i01_submit_input_only | PASS | 1 | 0 | 1
test_classic_artifact_provenance.ClassicProvenance.test_i02_leaf_spoof_legacy | PASS | 1 | 0 | 1
test_classic_artifact_provenance.ClassicProvenance.test_i03_drift | PASS | 1 | 0 | 1
test_classic_artifact_provenance.ClassicProvenance.test_i04_mission_attempt | PASS | 1 | 0 | 1
test_classic_artifact_provenance.ClassicProvenance.test_i05_fragment_receipt | PASS | 1 | 0 | 2
test_classic_artifact_provenance.ClassicProvenance.test_i06_callback_drift | PASS | 1 | 0 | 2
test_classic_artifact_provenance.ClassicProvenance.test_i07_public_download_ui | PASS | 1 | 0 | 1
test_classic_artifact_provenance.ClassicProvenance.test_i08_no_dispatch | PASS | 1 | 0 | 1
test_classic_artifact_provenance.ClassicProvenance.test_i09_mixed_report_hold | PASS | 1 | 0 | 2
test_classic_artifact_provenance.ClassicProvenance.test_i10_selection_both_checkpoints | PASS | 1 | 0 | 2
test_classic_artifact_provenance.ClassicProvenance.test_i11_input_publish_checkpoint_failure_orphan_refused | PASS | 1 | 0 | 1
test_classic_artifact_provenance.ClassicProvenance.test_i12_input_truncation_marker_bound_to_rendered_prompt | PASS | 1 | 0 | 2
test_classic_artifact_provenance.ClassicProvenance.test_r01_all_selected_report_and_terminal_runner | PASS | 1 | 0 | 2
test_classic_artifact_provenance.ClassicProvenance.test_r02_determinism_exact_bytes_and_provenance | PASS | 1 | 0 | 2
test_classic_artifact_provenance.ClassicProvenance.test_r03_stale_checkpoint_cannot_derive_or_read | PASS | 1 | 0 | 2
test_classic_artifact_provenance.ClassicProvenance.test_r04_same_bytes_reselection_rejects_old_identity | PASS | 1 | 0 | 3
test_classic_artifact_provenance.ClassicProvenance.test_r05_changed_or_replaced_primary_refuses_report | PASS | 1 | 0 | 2
test_classic_artifact_provenance.ClassicProvenance.test_r06_legacy_failed_uncertain_or_unselected_refuse | PASS | 1 | 0 | 3
test_classic_artifact_provenance.ClassicProvenance.test_r07_graph_order_duplicate_cycle_and_report_cap | PASS | 1 | 0 | 2
test_classic_artifact_provenance.ClassicProvenance.test_r08_manual_and_dataset_not_derived_source | PASS | 1 | 0 | 4
test_classic_artifact_provenance.ClassicProvenance.test_r09_list_detail_download_share_virtual_identity | PASS | 1 | 0 | 3
test_classic_artifact_provenance.ClassicProvenance.test_r10_no_new_effect_receipt_or_report_file | PASS | 1 | 0 | 2
test_classic_artifact_provenance.ClassicProvenance.test_v01_pass_real_flow | PASS | 1 | 0 | 3
test_classic_artifact_provenance.ClassicProvenance.test_v02_revise_read_only | PASS | 1 | 0 | 3
test_classic_artifact_provenance.ClassicProvenance.test_v03_strict | PASS | 1 | 0 | 0
test_classic_artifact_provenance.ClassicProvenance.test_v04_incomplete | PASS | 1 | 0 | 3
test_classic_artifact_provenance.ClassicProvenance.test_v05_input_only | PASS | 1 | 0 | 1
test_classic_artifact_provenance.ClassicProvenance.test_v06_transitive_family | PASS | 1 | 0 | 4
test_classic_artifact_provenance.ClassicProvenance.test_v07_stale_uncertain_and_drift | PASS | 1 | 0 | 3
test_classic_artifact_provenance.ClassicProvenance.test_v08_no_downstream | PASS | 1 | 0 | 3
test_classic_artifact_provenance.ClassicProvenance.test_v09_newer_unselected | PASS | 1 | 0 | 4
test_classic_artifact_provenance.ClassicProvenance.test_v10_pure_family_import_table_aliases_and_fallback | PASS | 1 | 0 | 0
test_classic_artifact_provenance.ClassicProvenance.test_v11_v06_cross_provider_alias_is_same_review_family | PASS | 1 | 0 | 0
```

### boundary
```text
test_nz220_public_read_liveness.PublicReadLiveness.test_l01_reserved_writer_no_results_inventory_and_projection | PASS | 1 | 0 | 0
test_nz220_public_read_liveness.PublicReadLiveness.test_l02_anchored_query_only_no_writes_or_creation | PASS | 1 | 0 | 0
test_nz220_public_read_liveness.PublicReadLiveness.test_l03_positive_projection_with_reserved_writer_and_single_capture | PASS | 1 | 0 | 1
test_nz220_public_read_liveness.PublicReadLiveness.test_l04_held_positive_reader_stop_latch_and_persistence | PASS | 1 | 0 | 1
test_nz220_public_read_liveness.PublicReadLiveness.test_l05_read_error_missing_stale_anchor_fail_closed | PASS | 1 | 0 | 1
test_nz242_changed_read_callers.ChangedReadCallers.test_q01_absent_and_anchored_no_missions_startup | PASS | 1 | 0 | 0
test_nz242_changed_read_callers.ChangedReadCallers.test_q02_planning_recovery_classic_state_and_coexistence | PASS | 1 | 0 | 0
test_nz242_changed_read_callers.ChangedReadCallers.test_q03_locked_list_detail_download_prompt_refuse_before_read | PASS | 1 | 0 | 2
test_nz242_changed_read_callers.ChangedReadCallers.test_q04_mutating_callers_locked_then_configure_edit_attach_start_resume | PASS | 1 | 0 | 1
test_nz242_changed_read_callers.ChangedReadCallers.test_q05_unsupported_wal_denied_without_conversion | PASS | 1 | 0 | 1
test_nz252_operator_mutations.C3OperatorMutation.test_c3_t01_idle_config_status_and_order | PASS | 1 | 0 | 0
test_nz252_operator_mutations.C3OperatorMutation.test_c3_t02_idle_upload_bytes_exclusive_and_limits | PASS | 1 | 0 | 3
test_nz252_operator_mutations.C3OperatorMutation.test_c3_t03_offline_valid_edit_and_input_constraints | PASS | 1 | 0 | 0
test_nz252_operator_mutations.C3OperatorMutation.test_c3_t04_latch_marker_and_persistent_stop_refuse_zero_target_mutation | PASS | 1 | 0 | 0
test_nz252_operator_mutations.C3OperatorMutation.test_c3_t05_other_activity_and_legacy_running_checkpoint_deny | PASS | 1 | 0 | 0
test_nz252_operator_mutations.C3OperatorMutation.test_c3_t06_target_active_waiting_and_grant_change_unchanged | PASS | 1 | 0 | 0
test_nz252_operator_mutations.C3OperatorMutation.test_c3_t07_four_http_callers_busy_and_unauthenticated_no_effect | PASS | 1 | 0 | 0
test_nz252_operator_mutations.C3OperatorMutation.test_c3_t08_nasa_positive_exact_local_snapshot_single_operator_session | PASS | 1 | 0 | 4
test_nz252_operator_mutations.C3OperatorMutation.test_c3_t09_admitted_errors_release_owner_and_keep_orphan_unconfirmed | PASS | 1 | 0 | 1
test_nz252_operator_mutations.C3OperatorMutation.test_c3_t10_concurrent_stop_lock_order_and_inflight_no_rollback | PASS | 1 | 0 | 1
test_nz255_operator_admission_busy.OperatorAdmissionBusy.test_a01_actual_preflight_busy_three_and_http | PASS | 1 | 0 | 0
test_nz255_operator_admission_busy.OperatorAdmissionBusy.test_a02_actual_second_begin_busy_after_preflight | PASS | 1 | 0 | 0
test_nz255_operator_admission_busy.OperatorAdmissionBusy.test_a03_error_codes_not_messages_and_anchor_validation | PASS | 1 | 0 | 0
test_nz255_operator_admission_busy.OperatorAdmissionBusy.test_a04_first_use_creation_is_not_existing_busy_no_effect | PASS | 1 | 0 | 0
test_nz255_operator_admission_busy.OperatorAdmissionBusy.test_a05_anchor_precommit_fault_never_normalized | PASS | 1 | 0 | 0
test_nz255_operator_admission_busy.OperatorAdmissionBusy.test_a06_post_commit_confirmation_loss_stays_uncertain | PASS | 1 | 0 | 0
test_nz255_operator_admission_busy.OperatorAdmissionBusy.test_a07_callback_and_cleanup_errors_not_admission_busy | PASS | 1 | 0 | 0
test_nz255_operator_admission_busy.OperatorAdmissionBusy.test_a08_idle_timeout_restored_and_cleanup_unchanged | PASS | 1 | 0 | 0
test_nz255_operator_admission_busy.HistoricalOperator.test_emergency_stop_is_model_independent_and_latched | PASS | 1 | 0 | 0
test_nz255_operator_admission_busy.HistoricalOperator.test_recovery_cannot_clear_idle_leaf_of_live_operator_session | PASS | 1 | 0 | 0
test_nz261_successor_boundaries.SuccessorBoundaryDiagnostics.test_d01_catalog_does_not_establish_an_approved_family | PASS | 1 | 0 | 0
test_nz261_successor_boundaries.SuccessorBoundaryDiagnostics.test_d02_no_third_explicit_gemini_family_for_historical_pair | PASS | 1 | 0 | 0
test_nz261_successor_boundaries.SuccessorBoundaryDiagnostics.test_d03_distinct_grant_representable_with_conservative_residual | PASS | 1 | 0 | 0
test_nz261_successor_boundaries.SuccessorBoundaryDiagnostics.test_d04_legacy_seconds_are_not_a_successor_cumulative_limit | PASS | 1 | 0 | 0
test_nz261_successor_boundaries.SuccessorBoundaryDiagnostics.test_d05_distinct_quota_mission_id_resets_shared_and_premium_counters | PASS | 1 | 0 | 0
```

### authority
```text
test_security_control.SecurityControlTests.test_active_stop_and_uncertain | PASS | 1 | 0 | 0
test_security_control.SecurityControlTests.test_activity_is_exclusive_and_owner_bound | PASS | 1 | 0 | 0
test_security_control.SecurityControlTests.test_concurrent_last_call | PASS | 1 | 0 | 0
test_security_control.SecurityControlTests.test_deadline_is_not_sum_of_sequential_timeouts | PASS | 1 | 0 | 0
test_security_control.SecurityControlTests.test_expiry | PASS | 1 | 0 | 0
test_security_control.SecurityControlTests.test_interrupt_and_runtime_recheck | PASS | 1 | 0 | 0
test_security_control.SecurityControlTests.test_joined_transaction_rolls_back_grant_and_activity | PASS | 1 | 0 | 0
test_security_control.SecurityControlTests.test_lease_binding_and_single_use | PASS | 1 | 0 | 0
test_security_control.SecurityControlTests.test_missing_and_corrupt_policy_fail_closed | PASS | 1 | 0 | 0
test_security_control.SecurityControlTests.test_recovery_keeps_uncertain_reservation | PASS | 1 | 0 | 0
test_security_control.SecurityControlTests.test_revocation_and_stop | PASS | 1 | 0 | 0
test_security_control.SecurityControlTests.test_route_and_data_classification | PASS | 1 | 0 | 0
test_security_control.SecurityControlTests.test_sqlite_backup_retains_uncertain_and_stop_latch | PASS | 1 | 0 | 0
test_security_control.SecurityControlTests.test_unknown_and_missing_permissions | PASS | 1 | 0 | 0
```

### int
```text
test_hardening_integration.HardeningIntegration.test_int01_paired_projection | PASS | 1 | 0 | 1
test_hardening_integration.HardeningIntegration.test_int03_stop_before_dispatch | PASS | 1 | 0 | 0
test_hardening_integration.HardeningIntegration.test_int04_stop_in_callback | PASS | 1 | 0 | 1
test_hardening_integration.HardeningIntegration.test_int05_binding_limits | PASS | 1 | 0 | 1
test_hardening_integration.HardeningIntegration.test_int06_one_anchor_two_namespaces | PASS | 1 | 0 | 4
test_hardening_integration.HardeningIntegration.test_int07_hold_after_reload | PASS | 1 | 0 | 5
test_hardening_integration.HardeningIntegration.test_int08_shared_reader_capture | PASS | 1 | 0 | 4
```

### bplus
```text
test_nz262_revision.Revision.test_anchor_schema_and_record_rollback | PASS | 1 | 0 | 4
test_nz262_revision.Revision.test_existing_cle_envelope_no_waiver | PASS | 1 | 0 | 4
test_nz262_revision.Revision.test_family_drift_after_prepare_hold | PASS | 1 | 0 | 4
test_nz262_revision.Revision.test_historical_bytes_change_denies_current_and_start | PASS | 1 | 0 | 4
test_nz262_revision.Revision.test_http_pairing_prepare_explicit_start_and_ui_projection | PASS | 1 | 0 | 8
test_nz262_revision.Revision.test_marker_commit_uncertainty_no_reconstruction | PASS | 1 | 0 | 4
test_nz262_revision.Revision.test_no_retry_after_recovery_and_revocation | PASS | 1 | 0 | 4
test_nz262_revision.Revision.test_premium_lineage_no_reset | PASS | 1 | 0 | 5
test_nz262_revision.Revision.test_prepare_failure_rolls_back_m0 | PASS | 1 | 0 | 4
test_nz262_revision.Revision.test_prepare_start_full | PASS | 1 | 0 | 8
test_nz262_revision.Revision.test_prepare_wrong_approval_scope_and_unresolved | PASS | 1 | 0 | 4
test_nz262_revision.Revision.test_prod_map_hold | PASS | 1 | 0 | 4
test_nz262_revision.Revision.test_quota_old_external_shared_and_late_charge | PASS | 1 | 0 | 5
test_nz262_revision.Revision.test_seconds_and_revoked_charge_no_reset | PASS | 1 | 0 | 4
test_nz262_revision.Revision.test_stop_after_transport_latch_no_second_effect | PASS | 1 | 0 | 6
test_nz262_revision.Revision.test_stop_and_changed_checkpoint_no_grant | PASS | 1 | 0 | 4
test_nz262_revision.Revision.test_t2_commit_uncertainty_no_dispatch | PASS | 1 | 0 | 4
test_nz262_revision.Revision.test_v2_root_exact_prompt_legacy_and_retry_denied | PASS | 1 | 0 | 6
test_nz262_revision_extra.RevisionExtra.test_b08_residual_failed_revoked_all_dimensions_and_active_slot | PASS | 1 | 0 | 4
test_nz262_revision_extra.RevisionExtra.test_b09_uncertainty_and_deadline_before_m0_revocation | PASS | 1 | 0 | 4
test_nz262_revision_extra.RevisionExtra.test_b17_global_cooldown_and_quota_exhausted_before_prepare | PASS | 1 | 0 | 4
test_nz262_revision_extra.RevisionExtra.test_b18_fresh_revise_is_hold_and_no_recursive_chain | PASS | 1 | 0 | 8
```

### intersections
```text
test_nz268_revision_intersections.RevisionIntersections.test_q_wrong_same_model_quota_receipt_refused_before_transport | PASS | 1 | 0 | 5
test_nz268_revision_intersections.RevisionIntersections.test_s_q_stop_latch_during_m1_quota_link_before_commit | PASS | 1 | 0 | 5
test_nz268_revision_intersections.RevisionIntersections.test_s_restore_m0_only_old_handle_never_requalified | PASS | 1 | 0 | 4
```

## Pre/post integrity, exact Git blobs and SHA256

159/159 source+guard+launcher hashes identical before/after actual test launch. 143/143 base Git blobs verified from exact GitHub tree on retrieval and independently rehashed after. 144 staged source files (including one new test) and 15 runner/preload/launcher files, all sealed. Full manifest hash (raw path-bearing manifest) pre/post a194501131c7a511f895e827b45e15a4aa49240bcc2fad2d4b59ea93e9e122de.

Columns: Git blob SHA-1 | SHA256 | path. New test clearly labeled; all other source blobs exact parent.
```text
5f46730866db710eeaee76b0fc55bf2f667dc3a3 2b3edcc9692f60eeff837208a8d2d5196ab508c14c8fdf1d05b6fd2b54598bb6 app.py
29d3f609cb3972ff9fdf4749f511a82b4eab53b3 80da92ecba0f884a35c44545c11899eac5dd864e715bd3c95e48beeea4c55b88 autonomous_engine.py
bd1442764d448d264bf57afaa0f08409fb75cf03 d35861ed79ccfb44cdbedc6b0b5948711cb771eb774603dbf98052358a451c8d autonomous_selftest.py
2f930cf18a5123d451e902f755c83af249502b3e 6f53eb768e333846b31e1509c1a0c172b0d75023df543974c889e709380789ac autonomous_tools.py
2709988b43a3ca64a613bf6d44f486b39673187e b7598e1c78b47077a188191435b63a18aad68d51e31b1f1cbb577ec99f247b65 benchmark_policy.py
806af14b41f73186107d32a8af6b5cc3fe732182 e9480e14b6e46cf0a94e9732c04b9f91a8477b7033d2286a0617b944a4241b1f benchmark_selftest.py
142c44dec60eb43cec6354676655cdabbe429aca bb48ece50d55cb01dd6bae20ad1a7857311949914188c5080eb5fca9680b278e capacity.py
0dbb5d84d80a7e88cb2c8e30ca9dcd1a0a7871be dfbff208d8b714bbee981d4b4feed83fe4f0d7869a7cd77c43961fadd93ba44b ci_check.py
2da280356361cbb711ef2aaffadc82f790f111e1 cb883c8e0131c695b1fba88e8a56e01c6f1ab109052fa35f43e260f65c9f27b4 cle_active_manifest.py
77b4e57e2596f8c26ee6c580863c6387687e3b39 17396ebbac608c929e67135fea7f05a7b085143c180823e39a781b6156eaeea3 cle_active_profile.py
233c99fbd0c82d1714cdf30b0df99bc8cf435aaf ab41eeb8e81c6de01f348909a667db937b9862912a94c818c1e3665d92c5388b cle_admission_registry.py
a4eb9e978ed63dc391dc66520b90b484804f9a18 cdb3e9f6fa9606bf286f63ae7efd16914bd0eae37f2241809ac58421bb9b13d2 cle_budget.py
8c5f594fd7436c4d6ac2016e622e0bcdfdce1994 6c13bc3002b21a66874c1385a004c296944bc8db9b3e19fc0a65efe23e8c1b93 cle_exact_host.py
928308cc3003218b227496e9f2e4110475fe3f46 7298d3cd2856e99a1e7a8af5b9b590f7f633b7e105ee3836fd9ff0bae75115f4 cle_shadow_profile.py
12f6b1c44ee010f5bd5d5e40d83de4ca7a818bde 28672229c869fa8e70410037c69075ee39efa90695d66339240d14143cbe9568 data_engine.py
1a9d86dcf0b2776800fa5d63b314f6b7c1f87c21 76926ebba5c27164095b58623d5c914c9f5cbea4fb980dbd2a116df926972f29 docker_network_qualification.py
696b5f98679cd074218f6526ce5125264b9ae0f5 5f43af1c82dfd9ae24edf4537c93b0529b25760345362fa605a82e17046ab983 docker_stage_lifecycle.py
2935b59e9419cbb7ef04663cbd31d7c158150dd9 f1c849f342869cd556c513edda0e0a238e9d7efd332deccb3e935dbf1013fbe5 engine.py
ed73ebccc8ff82404b88fba5af4d35e69c0f31b7 878450a49308be21f8543b9d54661b28ab09b2498d33c4a7df7bbaead9f30611 engineering_execution.py
4ac8de9c45a217fb67c0d30df2dd917a060198d3 a766834156a6215c2cb31ebf4e6df0dbc0cf936cea609ab4a43da572b062359f engineering_models.py
f8fb64a8fc3b75f37c7af092d10755e8ad9d592d de8c70cb0815b10eee3de2dfa9ae2caa6b9b9d792d1646bd8fe24ecfd9948702 engineering_runtime.py
cad73b366b77bd29f9efadbfe830122da2a823dc 346b64d6d758522fd25bf8d112a92067a0fcc10e8a928302787122bf80ec2a2a engineering_selftest.py
83976472131ceb08b46e7edd5cf287edd2391e6b 091c071f1458c77b11b629cfd5d894d282c5cc70b0b6c1b2f81c36546d07ec0a engineering_specs.py
7b86e1a1fac076cbd2ac2fb9a958373d3319a2c2 3e0b99347a8b59f8732d74a8e761a8b69696d192558cf4bf384c0637aff1af6f engineering_suite.py
961c675c3d18b029feb94ac84179d6f6a8b6caf0 d04f665a3d5416cddd5c62a735bc2c3e6d2cfc555f22e4bab02f5cffa7c1f8cb evidence_integrity.py
6bed9a0ad6373692b4f83bd1517553164c416527 74630810f386a7c7190785342dadd519b2701251ffe51d1a4b28e538c49335cc execution_authority.py
eabdba12f90d5823392188de59e35f8ae6a48da5 6c71ba0fa6a1927490cb6ed5560872aa3bcaee9c04bcd7ffc9b923ff78bcdd2b experience_errors.py
43cc47b7922d65d7b5b3582b5ed3440cce0f7055 e85577bafd8483344ac84d8127b8df97007b48eecdfc2e6a15c79b3eee217e40 experience_journal.py
0eafea6b6fb9841cd05b28ee7cd4fd0a8366632f c395c823772a4459efd05563ab3f4483762552c0ad93b710ed92c4772f460fac export_guard.py
0a66c28cf3b7e8f550ade86df3a79e775b037e2f 720838c3473a0b18bf270bc494e542dba931bbee8886519630704cd6b8606337 external_providers.py
a590083e81298659c8445fcaa8ece8e8b37f5bf1 383581317a35092e637cc3411d47fd892d96e4f78dcc3f9e13412e44500a8474 gemini_api.py
a7a96a13aa02b1dfcb900f2a4cdc7b2cd82d039b faa7ed1d4c9de24081566413645de88a0cbcd936ecc99d3e4a672cf1547b6c6c hardening_docker_selftest.py
2182ee453204e21cb91e685e00809641f6446a6f 4ea7016f1358d9a5c5d75e583bc34aba865fd20c0ac9d3e59975b63e2056ddf0 http_routes.py
e0293de7b9f44ac65fd6b5ebb2701997e57a60b6 bc541f1010502e1a04fd625f0cf18572b15e2ba5c5e442219f0742dafa87cc46 identity.py
7bb63b96678a496477acb500939730f247f699dc 60a056d542518f67e96c6776c393214540aa4e56d375965b2ef773f819522a69 intelligence_lab.py
dd44e397a9be2000d495232973fda89e41418fb9 72d991ccba3178d35eff4fcf8d98b5040a6bb90ec3a58cd63ad0caad3bea7c58 lab_reproducibility.py
4541ca6fe7ae9bf0bc0c7727e6e453a36ba75b73 a7fbac0dc220f9868ebb2f2fb2784c3f94892fd1cd31d14457e859d1bff828ee learning_admission_port.py
6785176d8f5eed94f1ffdebf15dd041be5f80074 b4402ee8a56e1f281d834791c3eb306fa098a6cf6503e9fbdbf45c981283adaf learning_authority_port.py
88299a965b90665b6aa8b47ff7f89600328f1710 e7e956c8a0fae95c9b93380793ea6e7d4a9da371690d3715ac7fc401e458392d learning_evidence_adapter.py
a13493c80de81f2d2d7e40e329a76ca11e541142 3123baf9e73ad023270827eee2734fefcfdf01c8f04100f2a3cb667eaa99abf5 learning_host.py
91fe173efcfe2a1e19f298ea22d23b0573d435a5 265470c204dbf9d3830fa952d9c6f60086b9ce6ee73df071a68b6c95d56d69ea managed_process.py
97817cc9f6628bb62121bea3aeb88b7c207c5290 3ed32ae5eb84b6d775156d7ac2c4f2860bd6d9bd3787c0e69427dd06dba17c1a model_family.py
b06c994da9a6667ac92aef1ccd05d7bab63f9cde 57c6ebe4847f38ed3772943326da80bdf302e4d65168d2567ef1e5cf9ee0dbb9 model_registry.py
e4a10096bcaad1918af8512ea300501ca05575fc f1f630d7b553edc2b8bd7229e045240fd612966297fb0a19767f4379dd0f35c7 native_registry.py
4d9a34580383ef264a0a79c5c3efda6d6474be8b c3dc211a1c11945a90fd6b66404a9d7a13c438a8a2a626cbb9bc4622e1729b5e profile_guard.py
a80d00737a5039067b6fed5fba198e65c2e37211 c52471251df48d9e86b8959ffe87c657f8e4daaa0bbe5c309da8f85780df0f1a python_lab.py
095a0f25a117b041daef081921ac0212b9a661a1 9a7d26047030b53ae4113fff7535514beab7c10f0936bcc330695c1386584bac q3_evidence_harness.py
daed74d4efa08162b6e771f871477ab6be88f240 4584b60f69f67188031c3443bbfd9afa3be4b799bfb2e69abacd2a48cd26ea48 q3_offline_review.py
b4605dc1bbfcf96f04b12d7dd7fa72a8e81ebc88 415a4a220a87372df717cddcf161e6b9c89c80796d6ef29a5bb6f8c70b5ebcb3 q3_session_controller.py
b042982e10e6aa3b9ecaff25d988f2cbda6eec90 36d7eda28b7f3cef4678b6e95a0e0ff85d75cc6b8c8a667eee3b065cf2a1b9cb quotas.py
2c154500a5ac9be0b52a98a09a89f5d69ea919ef cf822c41f87abfb8518f86422d0f5aa27b7a5e286d8b8e1ea38060ee8628c572 research_tools.py
f4ed54456b37e55617612e89a9b03c0a4590f230 95eb51eed80f45a75366c8167a248ce6265b437e88e7f778930784c01d85e6e3 restricted_policy.py
6a49fad93d6f96df2914e019c3ed8267d33b8ee2 bb7476c14c480d2ecc26483ddbebef81d9fd52e202bace66cf46eebd67cf968e safe_artifacts.py
e513ae7986e8f0adc8d3e46061eb5426d6d1daba f90506262849ab034a79865ceef1704a750dddb4bdee69f549626a7241bf0608 secure_http.py
f659ed43f8a3d07dff27966860f703106326d029 d95b27fd5bde1c93cf346eab681b2fc1051bb1ea8dc550d5b82406566e6495fa security_control.py
72e63d5f64b43166caba15183140f90ae065c86e d111923be3015099a143e5d8f08c66d161a8054941360f9fe7c31fdcb3f623f7 security_state.py
3b9cf61c5cbd2c04b98951025eb27dfe0e3e71f2 98139fe6adbb604570cab42cce5f21476b4689994768e0ccbf17d86b0942e83e semantic_memory.py
341810f9f5830d44766c3d1a3ee7ef012a9116a0 97d1f1c0382e773acd95cefb600958b2dba8d3f74a589455c4386bf1c4b21bfa specialist_tools.py
677f3671ea78c3db95b3eadc3329b4341b2cc483 83197a5d33841dddd015a61b26f2ea3b64cb786f2b5373c638dfa582af926fa9 static/index.html
4f49f43be749c3801486f209e316a6d5c1c54d93 65b45d13d5892d14545c10511d6c96176c9085af5e850075b6cb0303c4efc2ab static/style.css
aac93c29ea605c6ebf436d5a72554ab243f27d32 500338b40e7f59f942c8675d7e7d2e0053d79884f4597b32416f48006f9de155 static/ui.js
00a61daab3bd85dfe53572ec146e9d4b692fec0d e38d2d286f2072bf2f259a377040135ae4128a148133d7edae6fc9b93dc7914b stop_signal.py
2a74a54b2cd6e0c559ae2f75166f3c374b893f3f b5493d64c0763b064b46a7bdcd4a85cb823f000b19fdbaead214b3b3d8f75741 storage_paths.py
d6a4b336d061bc93857651a3240bc21e14c7bdb6 4aac65a195a5a57b574ae0ca30bf85570efaf66587efe6857cf485438a8eb503 tests/nz214_int_campaign.py
b5cadf6bd41b24ca1414f48c2d5872bb728eaf77 b520abe0f136638a13b9489a7aa855c7c9bbba61e8c1b898c691f54efdd73098 tests/storage_fixtures.py
e0848cf8aa99151ca4be51f88d8c5adc2b35e957 50790c7a854b12a61beadda199670fd6163dc43bcc5cd09e5fab2aa33fe24980 tests/test_agents.py
955b95c0b717f5f9f0df047aeb85e78ebc5db238 98b282f2ba99d64368b72996034f74b32df7df6cfb90621407179bda89afad5e tests/test_artifact_provenance.py
7ebb3eb334e7ff3f9addad7f01180e97000d3c75 ab94fbc0b43b1130934a6c5a1fd953740521027c13eaf6d8779a460708ceaafe tests/test_autonomous.py
6763d15828376f406834216c37797e433e6a0310 4f870c0eedfb68ffe51950bd293f2d002266ebc51e444bcf5e6d8ee8c1fcb80b tests/test_benchmark_reliability.py
5b7f44ea94fb70012afe60a3b9bbeb2f65104efc b39d82ff50fefae081983efa76745bc0ba4aecdee70713942f6a796d146b20e2 tests/test_capacity.py
9bac28ddd5411b525538cec876ad9a3e4676c8d4 6a7ed53d8c8beb3e4c393b5844d26f4aaa55bf8b42edb8ed897aaf080e1ef39b tests/test_classic_advisor_consent.py
9b2af1dc57be7b501b45bdeb9cf7b70899cc1caa e21599174f642a9c2577bf6bd981ed808490cd990ea16c0239383bc3acf8d74a tests/test_classic_artifact_provenance.py
539ea28fb116123cfa267c7bbcefabde76414236 b02e3db82706176770ae75cd41f02620bb23327af6bd1745143150853722d11e tests/test_cle_admission_registry_local.py
95071a96ab4f8b6500907b71add04e826f96a1ba 2089b7cdd6f9ff682d1fb6f16feaacc7e6f9ac96020c6a5e7391e072a698d220 tests/test_cle_cp04_components.py
341653ace6cb465e4173558af23841a4e7b6e4b4 a549a35331cf374227054a7b8c07c5c46eec1baec0c20116ec8fa60198a0c38b tests/test_cle_cp04_shadow_local.py
1358d593b7e2246552ee1e293fd46ab63a913ad8 a98864ca04f47ad16474489d3067ed89956e466fe1ebe987188e033799ecb866 tests/test_cle_cp05_exact_host_components.py
6427014a5b7c942f72ad33777862004159eadb3c ac60f0aa4065ae50f77973edcb5429e744860c493b8afd19424b8534e55c7efa tests/test_cle_cp05_manifest_components.py
40bdc9c8ffa39ed3a9dfb654de16d8d5f610ea18 ec1db7efbbf5f30ce81e5e04d9c3e32b140288221d2ed075869233b2d6d21210 tests/test_cle_host_components.py
b01746182f18c611dce6119041ea64c04e498ab0 14676ecde72d6671a4907d396b3cec0271cf5d2ee0926867353a0d862b38c4cb tests/test_cle_reconciliation_components.py
41c4fc258e3748375ad9ebe4a83b497ffcc22935 05cd9b45dc2d7cbedeeef7dd8b8e99bfb96cb91e8ef522867bf7e77dfd517303 tests/test_cle_reconciliation_local.py
b06ece149cf0de749d67bd44caa82eef117c3c7d 754b87eae6853f5358e6b1f19752c7ee7edbbacdb1b5c61e48132ea7387c8375 tests/test_cp05_active.py
65dbc9799a8163c122ff4d24000c0af1c949bfb2 00cc825bf503c280a51b04a4fd3b1b493e9b755763ce70e6cd39a9d061c92850 tests/test_credentials.py
70292f3f03361251863bb2953921fec78a268a75 9b173ceecf42cda3715b8803969c8b727fb7e8449043bb798ee8d9cd729ca6f9 tests/test_crossref_disclosure.py
fa5e79d870949430fab705f6608bf83951a05b10 2fdb5c2ecb1dd45e3bb84fbb25ff2da30fc9dc41019ef56e6fee7d6d5d6ddb01 tests/test_docker_network_qualification.py
c59f94f79b0dd861bf2f793df9eb8be3e3426e9f e0bdce03496ef78d879c2544e2c832899e7d687c1b99f21931dd44abc2abd847 tests/test_ecosystem.py
267db67c679689546c893ff5ad82edd68ed25d1e 7a8dbf0d1cd1ba46cd7f3a623f29aa51be7e79a4962f6d7a63be91c08ff22cab tests/test_engine.py
35b5cbcdc817c125060326c29e65f3b8ab48c4a5 1d3524a2de214851b75620651d8ad246d591b760aa16e9b35a68e7e250662688 tests/test_engineering_execution.py
dbda70198364d874b7b9a5eb722771311a366faf 70e8610c7797f21fcd67c3284b4305f83a10644aa0b074c0c7786137b0a4fe30 tests/test_engineering_publication_contract.py
f86f06955cb8daca24eef250e5508e911f179e33 fbcc29bda7946dffc58a5d7744abb93aabfc7f16be0f809e10432917aa734867 tests/test_evidence_integrity.py
dfe046f46975e430a23c64b15e249f992a3aa29a 4e687e075f9754322303eb1e7be7d29f7eac14e0bc449d839d57f253878d98ff tests/test_execution_dispatch.py
a4151334bbe8e08e7dacd5f6e94ac89500026ccc e130b24ba5f9e70dd304a890a48285ac5164b85bb0240b54a36be4c119f0133f tests/test_experience_journal.py
78fbab4079ddce51528ea3d5a0be389ad22753af e3c518c62815186de894cf5ea9e5399b50152e5c3f7bdbd222a2f4507faf10db tests/test_export_guard.py
8544880d36722c2fdf762b8619212e6e409fe73b e95e784cc6be358b05538426a7c6f4ae6677a01cf94baf3fc662a1ceadcb4e2e tests/test_external_crash.py
a9a64a8fc722c82ea2f6d1a9660c27e095c9f99a 1b8d99b795e34dbbbe3557690d16bbbe1e763fde376d20082a92b56623c162c1 tests/test_external_providers.py
0046bf6a5cbf929a4eae550e5d8e954b92e1b9cb a423af4319ebaddfe6260764dfd02f5ba24a26f3d9d40de3af0d91abaf5425d8 tests/test_hardening_integration.py
b7463d940f6e6b3d79fff737a571a35376fdd5bf 7be7ef008e759f795a67ed0525279e2166969af1338a1d51a0681a87aaaa09d8 tests/test_hardening_integration_ui.js
0d095588ac31a42af702693c32c1bc40cb57db8a 6777aa23e0e3ecca8a3ec5fba684376a02cea204ca051de2c9e25440587fd456 tests/test_http.py
7cf983eab991ea64e7fc674f9dbd6fa8386cb954 381ed7879974dea62c262a72f66ac36584a8d1544da04b5192765c3fd4031805 tests/test_intelligence.py
425d52f1669b149e450e071ff5feb49bedcee0b0 8051bbdfc5642620165a1f5d0c584865dcbad75d9cd235d5eb2f12965b49975f tests/test_lab.py
105919a8a6c9cf608fa6e063fc411dc43d2462db a1086da3e7b3ebbebe639e2fe08740b8e53edfd865d9ebcfd80b0f5c5f703977 tests/test_learning_authorized_admission.py
ead43d16401c3f00890b2e86991ad1052b48ea0b 22b7799c46ba8a91cd027568c0b717a2df77fea698bfdc7c965bba3c49e6e75d tests/test_learning_batch.py
2ea4670343dc1b1a124c4956e15ce9628b76a093 16ff1024321a8ad5c85c1de15749a05b4bef40516ec254435ea4aeaa5d5060d3 tests/test_learning_core.py
c31b1b3a7be131bdfe567ef8eb2673768b5f1902 26fc0f7eec525efd598f6f52b0fcf8b89f95ae4d8bb95d99e0bcc4e3a577f8a0 tests/test_learning_cp04_epistemic.py
9365f8cffe84bf047aecb236247aad08b4596a69 14939b8d1aca9b0cc62bd8860ec7232a7a3d603ae20acbe492044483567d1f90 tests/test_learning_cp05_exact_use.py
e4e249e97ff85f99b15459551df936c02764a789 bff6b6c9cd016ed17cf142db8fa3ef3eeb2a7d3be9fff501f0f2dd68fc885868 tests/test_learning_evidence_adapter.py
62373788109ea85d582cfc1eab4c77476d00ecf0 7290d348aa7a49eed125092a022a9d0f34151d4790eabb8e325f0c6c36bd007e tests/test_learning_host_integration.py
c7551303fecf0457b39d1fbeb03d7059d13c9421 23281959b64cfe1f4cb32c78e44a3aaa0a4a4a7f9d37b5fcec8c5c978b0a4a62 tests/test_learning_off_boundary.py
78436cb92e867f8613e79a4703220100963ca752 678dc810aaf86a8e9318b2196d089f58b40093bbd2cefcdbd0db131dac4523e9 tests/test_learning_release_reader.py
8828de0d7df7aa78974b4085c429224cf16ede8a 7bccb2088f96a3412ba9ed966315d78822e0a49bcb0482eda702ec3751867190 tests/test_managed_process.py
fd7163e2c7547b0c5878fc496930bc4d82667efb a50ac98661afc9694112f7907914aceb3a853f4af24a38b47f4ae48ec271de54 tests/test_native_registry.py
96329646dbf12ea5ed1be59acc1d97f79cab01c6 497a905924fe2c6732148fdce5e4ef7730b2a69edc5e34c01e435859ba9928ed tests/test_nz119_review_coverage.py
2c01d4d6b4dd67acb2a07f2eadaf847e262479d0 f68868b2062ebfb7a749651999a56cc34fa2ab50f0c133f54632e1a7a14402a6 tests/test_nz220_public_read_liveness.py
08eb185faa2e4091497537ca4c03a7b04d2698ea 32138d41996962ba96520b5e31bd219a77fb7163b64506ef238b9b466dd3b99b tests/test_nz242_changed_read_callers.py
95777889d8a0acb65c2fcc4158ca02ba0ccd1e10 6fdff19887bfe2c97ecd6cee0ead5ec6926bd99cf76804ad8f4f350f3cc3de7c tests/test_nz252_operator_mutations.py
1df2555b6b24f2387229bf7b57c267867d3db43e 85b7597e765ac6497bd9a5ab99305b058765177c1922b8c1f3a1381bdf2c9774 tests/test_nz255_operator_admission_busy.py
c20c92b437a9e47e0748407e2ee4f9966dc9e0c8 9cf8f3f1e7cadabd9e24ee8484330f7948f4c5c8f957b9b9337c1923805d8c0b tests/test_nz261_successor_boundaries.py
339c83737763787ac0d1e0493bb19435d56a0c09 1dccd8800aaf0c4a26fea199d9a95bda09d74721714fcd9709ccd70517d1ce29 tests/test_nz262_revision.py
2b5635e2e7e7ff3665e02097e2ee244e95b36eec 11f7a81746d2e50bb8ea216c5bf17d970de5d29f30975210e418239ab540aa2a tests/test_nz262_revision_extra.py
19c2fe43611c4276ca1705fc367e5beef03d9933 9d0995eaf5ae3449abbd8bb3a439a2beb1178e4239e287f2c5950dea2446595c tests/test_nz262_revision_ui.js
4cc8e12c7208ac10e0bc9fb1f1139f4530b119c5 42d713cb5f6200ec8e94e0eb54325250cfca7aa99bdcb8f8a174280bbbccd8ed tests/test_nz268_revision_intersections.py [NEW TEST]
a78b4c48a22c444071a99038ad26be63ee2f0d99 9cbfbdb048e2ba9af0f1f5886b21fe42337cc9e7cf795452a46a07848e6ef726 tests/test_operator_pairing.py
562bd6aadd5f26f8370729c356295abcd79eb7e1 23650dd4efef11871450d5326b0dec649b4cb79332257b5c3653b5582e105743 tests/test_operator_pairing_ui.js
26ba43dfc9cd18e24463d3519d86a7728f5678ac b086240074fe8b0d5a4a09a2266ea57858f9cdbdad3f5989dd353b8164380eeb tests/test_profile_ownership.py
10b54ab5171b64ccb45466e0278b910fec620a25 380d0fbb0bee80a9220721af15978b008a1b0b4e5fbfc7ff9ef479000d2c060a tests/test_q3_offline_review.py
2a0becaec61565fe43576905fd89a4908afcc8f4 0a7f682aecefd5dfc99e07be4dc3e4d1624c2195234ba1fdfb381833c019802f tests/test_quality.py
6f3111357c17aa88e749a809be9e321766c07ace db3793fd85f9b738366c34336224ec6569cd90ecfaeec6e6034f7ec7b64d3a59 tests/test_registry.py
1df0e7b1c803c400971269be0c8dea1f6b60b22d 79813e2577becabc8bc30d26f5b71ba2d0ad00a36732e8534b9a9abfd78e56b6 tests/test_residual_r2_product.py
f2fdd3d43cb8ca08228171bda24f140d82a737f2 4d4bb5256ded664ffbe2e05488aaace383ba052edd6ce81d95fb5346e77d6929 tests/test_residual_r2_q1.py
15493dc6296c42bad11ccc951612a19e5ed972ec 9967037745aa67194f4c32609ba185cf8754b5670804d20a532cca6a7190c0ee tests/test_residual_safety.py
13d91771bff94e9ec81db359d8492a8b390861f5 6e8f2a809b33a9f236fcf774aca3ac99604a3c0255fcba7da6552abec67f6510 tests/test_restricted_policy.py
093ec4fe338f7bddfe19a9bff060483cfdae56e5 864a8976d5379be5263374876df154e9f25d1dafd38c0af16a799da0e81eea90 tests/test_router.py
cc5fb331823dd4a821a4d3e18a5ba911e00accf6 7707e84f6da1a56f466f7fada5aa4ff42f2db0bc4fe985e8366130d8e21e8f9f tests/test_safe_artifacts.py
0ebff8385b9639ae2f8ecfbc9aeffede1a341fff 0122b35e384d4af1bdfe89de2856a0453b663e270a6aa344546316a248f3f019 tests/test_secret_persistence.py
5838284f67a72d3e3ae55696ea5410f1e561a70e 98498a2c81811e6dc09e9c54111b9b6754dca52f92a842d6c3287ccc40520eb1 tests/test_secure_http.py
750870770ea80f8dab3d1651fb7514e8a0f1b99d a0425b8073ab5dc4d994ad7cd1c5926c564de02b393934ed1f2d25d5efe20137 tests/test_secure_http_common_completeness.py
24670f2ea2cde1a6cc4d1242486625b05e0011d5 f2eb6303c5d38043692309b537e3aa055ea9318d3037f277150681846067407e tests/test_secure_http_completeness.py
9ed60c205d234c322ec4035c441f62aaf4c9db8a 851267cff9dc957793b0a30582a635b97de8460f67e6292ebd6805f9304a7de3 tests/test_security_control.py
df7d4bed0681bd5a2511126de06ddf1295b861cf d872c3ae29443764bf0aa71af96fcf9c75e646db64b1f133b828546ef8c35ebc tests/test_security_state_recovery.py
3dd9ecd833287e19d77209caa967266b9335b992 bc26e3ee1e5570ab6dc1ded3a6069c6f1c0ae441cd479d0162837d9fea13e448 tests/test_stop_admission.py
3cdcfba6b595f6af82c660d71c0ac4d00abaec25 e9f23283e5a521dbc0d05ea42b156946529e0ed3c0c7daeb42eb4ee899c0b2c9 tests/test_stop_status_ui.js
9d6d7a4b58fb538fb8abf5c0fa40ac49d4b42625 278c5bfc264920464857e26340c3f3fad0cf803e0216ecd3692c1e6f8158c37c tests/test_storage_paths.py
bdf866e440f3c0e2e1618abd16c56c9f26e252ac 9791a2b36078ec509b949cfc721709ceddfbad5619d35856826314ae6a4bd3ea tests/test_v04.py
a8171a6eb70db09b5e6ee73fbfeba94368dda337 e77821f612da90743195d44b41ca5c8d3169dd019cd94bfaacc5af49771faa7e tool_ecosystem.py
8617c680b4afaf2cbc2f0b7bf1f697397b3f3730 4c8e0d950cc76e56ecb92920118e58a4cc2bb5408a3f94e5898cd837375773d6 wind_demo.py
```

Runner/preload/launcher SHA256 (ephemeral, no repository product change):
```text
6e427f1e705cb079be3eba91aa8149470bd7ce370d2200d1cad222696949095b  authority.py
4dbb02cf55e98211fd83a5500911a0214c7f249549d180df734335685c977d3a  boundary.py
cab6f1606addd25a96a858bde246b5c6c6a4d57c875a89e12f6b380f02e5b16e  bplus.py
ae3379a8acd3d353d007944714eb5d20ade28d727c1ae21a91b925974c302ddf  build.py
61bd7a1be24484464d1ca88303c24e69dacab3e6df06416bf966b3707b2c120e  classic.py
b1d7aa41d469db18de2e1e90dea9dd7e3f206a33fb282a1bf436f97d6f91da36  focal126.py
0f874ab70b0bd8a8789ba92d8859e488f0c493c989512378c02260621139777c  h01h02.py
08663ea9aaf02ef4070444c79e80be8f63740a742bb93113fe7b780b899b0a8c  h03.py
870cd6da84dc5e54808aa317d654cb59f59807f38c76b5916a1c43b88e8e7f60  h04.py
63e66b6c87f9dca4f3d747dc158b050f58b9eac0121a304eac5d359081d24714  h04historical.py
5f9a65c6ca3454dc59717d13fda681eb5af00aacd2f0951a123841dcce833c1f  h08.py
fc5e5a20f22bb9756b8fc2eb1d078cb945970b88a5178ae1024830a90318ac77  intersections.py
742b82f02df909e9b862b6117c9ce999ea5ef06b88aa8221356cf5efcdf606b3  node-guard.cjs
b9fb7d23f3e1e86c41ef01d61d05db710555e16bed9369692a076d7961ca5fa2  launch.sh
2586d52f81bafe2a1d41ae33af302d542af7881870105e7053add62d57b15ada  launch-final.sh
```

### Final transcript SHA256 and resource traces

Methods and all failure traces transcribed above; raw log checksums bind the actual local run (raw log files not published separately).
```text
87d979174f185502edeeaac33ce96ff220103f1e9a79cdc0118e0c8443a7b054  h01h02.log
9a271f2a916b0b6ee6cecb2426f0b3206ef074578be55d9bc94f6f3fe3ab86aa  h01h02.exit
83c6be6f45fe6b088a96ad6e41cca7e16765183c8103a930e0e0774722585d19  h01h02.resource
3d2ce525f857f79b180b37a6e88cb94e4a92364101316aa634478e30383dd951  h03.log
9a271f2a916b0b6ee6cecb2426f0b3206ef074578be55d9bc94f6f3fe3ab86aa  h03.exit
5ae51f0c4b41f6d8a1b03b181079a807bbad48cf0d3302008017053f526aeaf8  h03.resource
adf530d4c5d42c27a6de051c9cec5f3f8ab2fbfc628cbe96d61b04020ed1d2ba  h08.log
9a271f2a916b0b6ee6cecb2426f0b3206ef074578be55d9bc94f6f3fe3ab86aa  h08.exit
3afe8860efb1f1a7019134e3f49d6d2891c6b4644f25422b546360110deb38f1  h08.resource
1c39ee1ee86c63e2054bdd4cb7581203d9226008c2a5e44653b4c9727275c47b  h04.log
4355a46b19d348dc2f57c046f8ef63d4538ebb936000f3c9ee954a27460dd865  h04.exit
8163dbfa4bf29e64b348b3c029d6802916adc121ab47369a952dfe9b2eae2ecc  h04.resource
68b30cc54559d0dfd05f6268bf9cb4d1721285652d40575baabf5df5a2771bc7  focal126.log
9a271f2a916b0b6ee6cecb2426f0b3206ef074578be55d9bc94f6f3fe3ab86aa  focal126.exit
8966b85d5a370145df27ab9318d2719303ded31f2f66aeef77c9f5fe6c839f75  focal126.resource
d46e27f131031361035333ed900dd1630d3bbc524039c7c6466f6f6c68a99378  classic.log
9a271f2a916b0b6ee6cecb2426f0b3206ef074578be55d9bc94f6f3fe3ab86aa  classic.exit
2f71e7179a74abb0466dbe672f118f42af4ae743e504231acd65f90fcfe83e74  classic.resource
86017b4792d676c941c393e7244889b8e6b4bbf9d196e4e68a1de8833c5d518a  boundary.log
9a271f2a916b0b6ee6cecb2426f0b3206ef074578be55d9bc94f6f3fe3ab86aa  boundary.exit
04216b59a3020bd617480beb9bca70dc490945fd822d6dbee744485c459354bf  boundary.resource
4caaa7b4c0e7d3af5b18a2f99a33b817d7deb35727af3f9c5f0023efe41219bc  authority.log
9a271f2a916b0b6ee6cecb2426f0b3206ef074578be55d9bc94f6f3fe3ab86aa  authority.exit
048d61c26fe9a718e37bff752b8fe14ab06cdfd51d4d99c9269e788f04d766ea  authority.resource
e18f61122d2ffd6953b50cb40c9a5c4b0bbba517f75db5dfb300f1ed3451d484  int.log
9a271f2a916b0b6ee6cecb2426f0b3206ef074578be55d9bc94f6f3fe3ab86aa  int.exit
c7ea9fb2eb564359ced8bba0765a9a69e83c03e7857d23d050f6acaec38ca8f6  int.resource
a17be0b955f4630d15c59f9c3ec30702a01aa2d5929bc17163d55968f5c7f042  bplus.log
9a271f2a916b0b6ee6cecb2426f0b3206ef074578be55d9bc94f6f3fe3ab86aa  bplus.exit
e8346d6f849e0b5e2b3620b22efae35f6ed421b166726a131f5b11a3564638c1  bplus.resource
4f5af5c6f29f10f144897d2a4bbb1246f3cb4d6f648e182925a3924bd186356e  intersections.log
9a271f2a916b0b6ee6cecb2426f0b3206ef074578be55d9bc94f6f3fe3ab86aa  intersections.exit
1bbb981150a965517643816c2e5b8d4097ebc1738d2ffcfe3f1691e7044a3924  intersections.resource
78498049ac05b7e28a4e19a4e844133ae7e576e47a2f5870afcc503857847726  int02.log
9a271f2a916b0b6ee6cecb2426f0b3206ef074578be55d9bc94f6f3fe3ab86aa  int02.exit
e4d75caa47a926725aa0a711fa4a9dbc5a05be18e6f7734993955f5b068f957c  int02.resource
8002f23f506a2b89e34bf6aec946725623d04f8561dc817ecff1c4bc3096d94a  bplusui.log
9a271f2a916b0b6ee6cecb2426f0b3206ef074578be55d9bc94f6f3fe3ab86aa  bplusui.exit
32d137a37d2e0a8badc300b38ecdcc8b8ec84649d6c8f50a9367c0892f4ea58e  bplusui.resource
```

## Reproduction (selectors only)

Use exact historical NZ214 guard, NZ250 report guard reproduction for
h03, and NZ174 report runner_h04_h06.py definitions before its suite selector,
plus NZ126 report Focal class (without its old selector), all from parent
commit. Script below produced the other guard adapters. These are ephemeral
trusted harness inputs, not product code. The exact guards do not permit
real external effects. Selectors modify only import/collection/profile/count,
additional collected-ID print and historical mocked transport fixture
reproduction. Run the above bounded processes from staged source cwd, original
INT unmodified, original two Node scripts with emitted preload.
```python
from pathlib import Path
src=Path('tests/nz214_int_campaign.py').read_text()
root=Path('<private-run>')
def group(name,setup,selector,n,extra_profile='',run_context=None):
    s=src.replace('import test_hardening_integration as test',setup)
    s=s.replace('frame.f_code.co_filename==str(work/"tests/test_hardening_integration.py")','(frame.f_code.co_filename.startswith(str(work/"tests"))'+extra_profile+')').replace('frame.f_code.co_name.startswith("test_int")','frame.f_code.co_name.startswith("test_")')
    s=s.replace('suite=unittest.defaultTestLoader.loadTestsFromTestCase(test.HardeningIntegration)',selector)
    s=s.replace('suite.countTestCases()!=7','suite.countTestCases()!='+str(n)).replace('len(entered)==7 and len(set(entered))==7','len(entered)=='+str(n)+' and len(set(entered))=='+str(n))
    if run_context:
        s=s.replace('    result=unittest.TextTestRunner(verbosity=2,resultclass=PerOracle).run(suite)',run_context)
    start=s.index('print("INT04_CALLBACK_ONCE_ORIGINAL_ASSERTION"');end=s.index('raise SystemExit',start)
    s=s[:start]+s[end:]
    if name not in ['h04','focal126']:
        # Fully qualified identities printed by original verbosity 2. Additional
        # exact collected IDs verify intended selector, not product assertions.
        s=s.replace('print("COLLECTED",suite.countTestCases(),flush=True)','print("COLLECTED",suite.countTestCases(),flush=True)\n\ndef flatten(s):\n    for t in s:\n        if isinstance(t,unittest.TestSuite):yield from flatten(t)\n        else:yield t.id()\nprint("COLLECTED_IDS",list(flatten(suite)),flush=True)')
    (root/(name+'.py')).write_text(s)
group('h01h02','import test_stop_admission as h02\nimport test_operator_pairing as h01',
'''suite=unittest.TestSuite([unittest.defaultTestLoader.loadTestsFromTestCase(h02.StopAdmission),
    unittest.TestSuite(h01.Pairing(n) for n in sorted(h01.Pairing.__dict__) if n.startswith('test_'))])''',40)
group('h08','import test_artifact_provenance as provenance\nimport test_nz119_review_coverage as coverage',
'''suite=unittest.TestSuite([unittest.TestSuite(provenance.ProvenanceTests(n) for n in unittest.defaultTestLoader.getTestCaseNames(provenance.ProvenanceTests) if n.startswith('test_o21_')), unittest.defaultTestLoader.loadTestsFromTestCase(coverage.Coverage)])''',36)
group('classic','import test_classic_artifact_provenance as test',
      'suite=unittest.defaultTestLoader.loadTestsFromTestCase(test.ClassicProvenance)',67)
group('boundary','''import test_nz220_public_read_liveness as live
import test_nz242_changed_read_callers as callers
import test_nz252_operator_mutations as c3
import test_nz255_operator_admission_busy as busy
import test_nz261_successor_boundaries as diag''',
'''suite=unittest.TestSuite([unittest.defaultTestLoader.loadTestsFromTestCase(c) for c in
 (live.PublicReadLiveness,callers.ChangedReadCallers,c3.C3OperatorMutation,busy.OperatorAdmissionBusy,busy.HistoricalOperator,diag.SuccessorBoundaryDiagnostics)])''',35)
group('authority','import test_security_control as test','suite=unittest.defaultTestLoader.loadTestsFromTestCase(test.SecurityControlTests)',14)
group('bplus','import test_nz262_revision as rev\nimport test_nz262_revision_extra as extra',
'''suite=unittest.TestSuite([unittest.defaultTestLoader.loadTestsFromTestCase(rev.Revision),unittest.defaultTestLoader.loadTestsFromTestCase(extra.RevisionExtra)])''',22)
group('intersections','import test_nz268_revision_intersections as test','suite=unittest.defaultTestLoader.loadTestsFromTestCase(test.RevisionIntersections)',3)
historical=(root/'h04historical.py').read_text()
# Historical NZ174 corrected fixture plus NZ114 two embedded exact methods.
# Compile into this runner identity for exact per-method profile.
group('h04',historical,
'''suite=unittest.TestSuite([unittest.defaultTestLoader.loadTestsFromTestCase(h04.DisclosureTests),
    unittest.defaultTestLoader.loadTestsFromTestCase(h05.ConsentTests),
    Coexistence('test_independent_approvals_same_candidate'),
    unittest.defaultTestLoader.loadTestsFromTestCase(h06.CompletenessTests),
    TruncatedAfterConsent('test_consumed_approval_truncated_body_no_artifact_or_replay')])''',38, ' or frame.f_code.co_filename==__file__',
'''    with patch.object(socket,"socket",side_effect=AssertionError("real socket forbidden")) as s, patch.object(socket,"getaddrinfo",side_effect=AssertionError("real DNS forbidden")) as dns, patch.object(socket,"create_connection",side_effect=AssertionError("real connect forbidden")) as conn, patch.object(subprocess,"Popen",side_effect=AssertionError("real subprocess forbidden")) as proc:
        with patch.object(h04.DisclosureTests,"fake_open",framed_open):
            result=unittest.TextTestRunner(verbosity=2,resultclass=PerOracle).run(suite)
        for mock in (s,dns,conn,proc):mock.assert_not_called()
        print("REAL_SOCKET_DNS_CONNECT_SUBPROCESS",s.call_count,dns.call_count,conn.call_count,proc.call_count)''')
focal=(root/'focal126.py').read_text()
group('focal126','''import ast,hashlib,re,json
from types import SimpleNamespace
from unittest.mock import Mock
import test_artifact_provenance as provenance
import security_control as sc,execution_authority as auth
'''+focal,
'''suite=unittest.TestSuite([Focal('test_h04_no_crossref_consent'),Focal('test_h05_no_advisor_consent')])''',2,' or frame.f_code.co_filename==__file__')
```

**Final disposition:** freeze product unchanged; publish test/report only, 3/3 new S/Q intersections qualified; integrated H04/H05 fixture correction separately authorized, HOLD. No post-test source changes.
