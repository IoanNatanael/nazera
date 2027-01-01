# NAZERA: buget adaptiv (demo offline)

Command from the repository root, POSIX non-root:

```sh
python -I -S -B tools/operator_rehearsal/adaptive_budget_walkthrough.py --walkthrough
```

This reuses the actual `adaptive_resource_budget.evaluate` continuation and
scope accounting interface, existing synthetic fixture builders, and actual
`SecurityControl.reserve/dispatch/finalize` in disposable SQLite. Dispatch
therefore changes ledger state only, with no tool/model/transport invoked.
The separate delegate partial receipts and provider window observations are
synthetic; no provider quota store or live continuation runtime is exercised.

- Initially two delegate calls, each with a separate Director call.
- Explicit continuation with two prior verified-shaped synthetic partial
  receipts allows two more delegates, one reevaluation per call, without
  resetting the mission identity or discarding earlier partial receipts.
- Eight actual SQLite call reservations comprise four director and four
  delegate ledger entries. Each reserves 32768 tokens; 800 synthetic observed
  tokens do not reduce the 262144 token reservation liability.
- A hypothetical tighter project cap refuses the extension. The true
  disposable mission grant refuses a ninth reservation independently.
- Two synthetic model routes share an account and common daily window;
  exhausting that window refuses both. Separate residuals of 2 and 4 are
  ceilings, not 6 usable calls.
- A route whose zero-price assertion is absent is refused without fallback.
- STOP refuses both advisory and reservation. A separate disposable ledger
  demonstrates conservative uncertainty with no automatic continuation.
- **Current limitation:** the existing evaluator allows 2 + 2 delegate calls.
  The desired 2 + 3 or 2 + 4 remains unsupported. A fifth delegate's Director
  proposal is refused at `SOFT_LIMIT`. This demo does not expand policy or
  invent extra allowance.

This is an advisory fixture, not a provider quota/price verification, native
or live qualification, real capability grant, or guarantee of free account
eligibility. Only fixed example inputs and synthetic observations are used;
temporary SQLite fixtures are removed when the command exits.
