# NZ-374 | Restricted operator handoff

**START HOLD · Learning OFF · Restricted · Free-only.** Acquisition rehearsal only.
Independent SECURITY acceptance and separate explicit operator approval are
required before any product start. Never run app.py or START.bat for this kit.
Never terminate a port owner. No launch switch exists.

## Operator command

Use a clean checkout of IoanNatanael/nazera branch
`candidate/nz374-restricted-operator-handoff`, directly over
`6d9c85985fecb4e1577dc1bed7298d94c29dc734`. Substitute the full candidate SHA
from the independent GitHub readback for KIT_SHA. Do not trust a locally
derived pin. In an interactive Windows CMD at the checkout root with trusted
Windows CPython and Git for Windows, run

```bat
python -I -S -B tools\restricted_demo\run_demo.py --rehearse --commit KIT_SHA
```

Use `--check` instead for source and numeric TCP snapshot only. Any error
means HOLD. Leave an inherited RSA_DATA or nonstandard LocalAppData alone.
Rehearsal needs a writable checkout parent. It creates a fresh random sibling
root and nested empty profile, then limits the environment to SystemRoot and
RSA_DATA. Compare the displayed pin, directory and mode before typing the
fresh challenge. Confirmation covers only this acquisition. Refuse anything
unexpected. Empty verified directories are removed on normal completion.
Leave any residual or unexpected contents untouched for inspection.

## Changes and exact scope

* `tools/restricted_demo/run_demo.py` verifies branch, parent, trees, scope,
  checkout bytes and TCP snapshot. The console challenge belongs to one pin,
  mode, path and pair of directory identities. No port reservation.
* `tools/restricted_demo/native.py` creates directories with the process user
  as owner and a protected DACL containing just one inheritable full-control
  ACE for that SID. It checks the complete owner and DACL via handles.
  READ_CONTROL alone allowed rename in development. FILE_LIST_DIRECTORY
  plus denial of delete sharing blocked both tested renames.
* `restricted_policy.py` and `storage_paths.py` verify the fresh override
  inside the session lock, without mkdir fallback, through resolution and
  after each real profile guard call before caching. The root must contain
  only the selected directory and the profile must stay empty. The normal
  selection path retains its existing behavior.
* `tests/test_operator_pairing.py` changes setUp only. Pairing's own methods
  start unpaired. Inherited methods retain StopAdmission's authenticated
  synthetic session. No change to authority, parser, token checks or STOP.
* `tools/restricted_demo/test_boundary.py`, `tools/restricted_demo/test_native.py`
  and this `tools/restricted_demo/RUNME.md` complete the eight paths.

## Separate campaigns

Windows CPython 3.13.3 and Node 24.13.1. Run standalone demo tests in
separate processes with `python -I -S -B tools\restricted_demo\NAME.py`.
Both whole-module runs used `-X utf8`, isolated temporary RSA_DATA,
LOCALAPPDATA and temp directories, tests and checkout on sys.path, and
unittest modules test_operator_pairing then test_stop_admission.

| Campaign | Untouched NZ-372 | NZ-374 |
| --- | --- | --- |
| Both whole modules | 59/62 | 62/62 |
| test_run_demo | 9/9 | 9/9 |
| test_boundary | 1/1 synthetic bind | 1/1 synthetic and native bind |
| test_native | absent | 7/7 |
| node --check static/ui.js, node tools/restricted_demo/test_ui.js, node tests/test_operator_pairing_ui.js | passed | passed |

An initial base invocation without UTF-8 also hit cp1250 decoding errors in
P16 and P17. In the matched UTF-8 base campaign the only failures were
inherited Pairing methods from `tests/test_stop_admission.py` expecting 202
and receiving 403 because Pairing cleared the session.

* `test_h02_01_saturated_ordinary_authenticated_stop`
* `test_h02_08_latch_does_not_wait_gate_storage_or_cancel`
* `test_h02_14_ordinary_route_and_ordinary_stop_parser`

AST comparison against the direct base found all 18 Pairing and 22 STOP
test bodies unchanged. The 22 inherited executions remain. P13 uses the
paired session on the reserved path. Invalid STOP remains denied.

Native test bodies cover `test_owner_and_extra_ace` (real owner readback,
synthetic wrong expected owner and real extra ACE at fixture creation),
`test_root_not_fresh`, `test_replaced_root`, `test_stale_or_redirected`,
`test_locked_during_consent`, `test_late_contents` and
`test_guard_interleaving` (population after each real guard, no cache).
No account, elevation or external ACL changes.

`Boundary.test_isolated_session` exercises real acquisition with simulated
consent. Its bind_fixture calls LocalServer.server_bind on IPv4 TCP sockets
with the port constant temporarily set to zero then the allocated port.
SO_EXCLUSIVEADDRUSE read back 1 on both, SO_ACCEPTCONN was 0 on the first,
and the collision returned Winsock 10048. The first endpoint stayed intact.
No listen, connect, remote transport or product port bind.

The offline flag is armed before engine and provider imports. app.py skips
browser startup in that mode. Fake requests exercise static/status, pairing,
route denial and STOP with persistence reconciliation. Monitored provider,
tool and outbound calls were zero. The UI fixture uses mocked fetch for
pairing, status and STOP and computes ISA locally. The command's acquisition
function also completed with a simulated console and no app or engine import.

## Remaining gate

Real interactive Windows console confirmation on the pinned checkout is
unverified. Require a successful operator rehearsal with exact pin and fresh
challenge, refusal of redirected input/output and clean empty-directory
cleanup. The rehearsal exits before app import. Any launch integration needs
separate review and authorization. No OS sandbox or protection against a
hostile same-user process is claimed. Checks are point-in-time observations.

No product launch, product HTTP, browser, inference, provider or credential
access, existing app profile, VM, paid call, full suite, CI or merge.
After both approvals, separately validate zero egress through pairing and
ISA, authenticated STOP persistence and clean shutdown before qualification.
