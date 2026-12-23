# NZ146 | NZ144-F01/F02 stop completion

**Disposition:** scoped synthetic candidate. Parent `ceb81ebf41526464c2c33d0cc08169d4a3f2a202`; branch `candidate/nz146-stop-completion`. Learning OFF, Restricted, Free-only.

## Change

F01 now treats `_STOP_COMPLETE.wait(timeout)` as the completion decision. A recorded marker/ledger result that exists before a blocked callback does not confirm the finish. At the shared deadline, shutdown emits `RECONCILIATION_UNCONFIRMED`, exits 1, retains the recorded persistence fact where available, and makes no termination claim. The two-second common deadline, latch, auth, admission slot, single-flight, sticky flight and no retry/reset/replay remain intact.

F02 checks the independent marker on the closing wake before returning idle. A marker read exception follows the existing fail-closed stop path. Marker/ledger contract and NZ140 UI behavior are unchanged.

H02-01–20 were retained. H02-21 covers marker and ledger recorded before a callback remains blocked through the deadline; shutdown exits 1 and status still reports persistence. H02-22 covers an existing marker on the first closing wake with the latch unset. No retry or reset was added.

## Windows validation

Reused the NZ140 runner source with its strict temporary SQLite allowlist, import denylist and audit hook; updated only the expected count from 20 to 22. Python 3.13.3, isolated `-I -B`:

- Preflight: `PREFLIGHT OK Windows anchored SQLite + app stubs, 22 collected, 0 forbidden`, exit 0.
- Single campaign: 22 collected, 22 passed, 0 failed, 0 errors, 0 skipped; all H02-01–22 bodies entered; forbidden audit attempts 0; exit 0 (10.789s).
- Node v24.13.1: `node --check static/ui.js`, exit 0. Existing UI fixture: recorded/timeout/error/limit all PASS, exit 0 (four scenarios).
- `git diff --check`: exit 0.

No live server, native/PC probes, WSL, provider, CI, M130, main, merge or deployment was used. This is mock evidence, not target-machine native compatibility evidence.

## Diff and hashes

Exact changed paths: `execution_authority.py`, `app.py`, `tests/test_stop_admission.py`, this document. No UI file changed.

SHA-256 pre (parent) → post (working tree):

```text
execution_authority.py 54abaf2177ec0f708735a940a83655c16776e2d4ee0e61f52e235863847b3df8 → 8d4573fd7168cb54906ea69b1efe863f083fd5b5ac79314084170a3e7e641803
app.py                  7dcaecc80bf2f3a991d929d19328958318d9825a13913cc252ef15f3a113a40b → 44a0e1599fa1c45d2ee18e6a5e383517e22373ecce226d89147eefb8ffe43b79
tests/test_stop_admission.py 700aa41064c523ae62c5296a456d71c127f63c49001b8a645f46c8a77e3b6b22 → 7435657ca09010d0e6966901cead88e96d8906f428eae8d2309047e01f70807b
```

Implementation commit: `60ae59e2fe1cb124a74f085be6c1438ad2381769`. Published branch: [candidate/nz146-stop-completion](https://github.com/IoanNatanael/nazera/tree/candidate/nz146-stop-completion). Remote readback is verified against the final documentation commit recorded in the handoff; no merge or PR was created.

## Recommendation

Proceed to independent review of the exact candidate commit. Acceptance: reviewed diff limited to these four paths, all local evidence above preserved, and GitHub readback matches the published commit. Do not merge or deploy under this candidate mandate.
