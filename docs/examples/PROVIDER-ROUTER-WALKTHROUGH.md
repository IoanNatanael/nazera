# NAZERA: router modele FREE (demo offline)

Command from the repository root, POSIX non-root:

```sh
python -I -S -B tools/operator_rehearsal/provider_router_walkthrough.py --walkthrough
```

This demonstration reuses the actual hybrid selector, selected PUBLIC
advisory and existing multi-provider scoped quota transaction. The proofs,
route names, prices, observations and approvals are synthetic.

- Explicit PUBLIC export with exact source/goal/account attestation-shaped
  fixture evidence selects one Gemini route; PRIVATE is refused for that
  same cloud approval. A fresh approved PRIVATE/offline pool selects LOCAL.
- Before any invocation a fresh proved FREE alternative can be chosen from
  the approved pool when the first becomes unavailable. An unknown price,
  non-zero price, unavailable-only route or stale proof is refused.
- After an uncertain attempt the existing adaptive evaluator refuses a
  different route. There is no replay or fallback after an effect.
- A separate private disposable quota SQLite fixture exercises actual
  reservations: two Gemini models sharing a one-request window cannot
  both spend the same window. An independently approved Groq account can
  consume its own window, but the same project's total cap remains two.
  A fourth independent account cannot exceed that aggregate cap.
- Gemini's fixture input reservation and Groq's combined token reservation
  are distinct from the project-level total-upper bound.

No provider is queried, no model is invoked, no credentials are accessed,
and no real price, free entitlement, quota or production eligibility is
established. The quota fixture is not linked to transport or a live mission,
and is removed on exit. Neither the decision nor the synthetic quota row
grants any operational authority.
