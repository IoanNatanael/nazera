# NAZERA: extensie buget V2 — demo offline

Command from the repository root, POSIX non-root:

```sh
python -I -S -B tools/operator_rehearsal/adaptive_budget_v2_walkthrough.py --walkthrough
```

This separate demonstration reuses the NZ677 versioned synthetic admission
fixture. The original V1 demonstration and evaluator remain unchanged.

| Scenario | Specialist calls | Director calls | Original total cap | Reserved tokens |
|---|---:|---:|---:|---:|
| Initial portion | 2 | 2 | 10 or 12 | 131072 |
| Approved +3 | 5 | 5 | 10 | 327680 |
| Approved +4 | 6 | 6 | 12 | 393216 |

Each step executes the actual SQLite SecurityControl reserve/dispatch/finalize
transaction with an exact synthetic request and synthetic terminal proof.
The qualifier checks the independently authorized fixed plan, prior
receipt chain, original global caps and current synthetic quota observations.
Every Director call is included, not free overhead. The same account and
explicit route are maintained; no quotas are pooled or reset.

The command proves these additional refusal paths:

- V1 still refuses the fifth specialist's Director proposal with SOFT_LIMIT.
- The V2 synthetic path permits the fifth/sixth only within the independently
  bound original plan. One further call is refused.
- A total cap of 10 cannot support the planned 12-call scenario.
- An exhausted shared window refuses admission and no alternate model/account
  is tried.
- STOP refuses a new step. An uncertain synthetic terminal keeps its full
  reservation and blocks automatic continuation.

The database is fresh, in-memory and closed on exit. This is not a persistent
runtime qualification, production admission, provider quota/price validation,
billing inference, real model call, or permission to make paid calls. SQLite
dispatch is a ledger state transition only. The demonstration uses fixed
synthetic approval and observation producers; production remains HOLD.
