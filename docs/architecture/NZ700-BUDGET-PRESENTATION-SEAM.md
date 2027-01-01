# NZ700 — budget presentation seam, not runtime integration

Base reviewed: `559ca0167790ba94305cab4e9b4543b35d1320f7` (tree
`fa0c59d95271b2bf790ba38aa488ec9c0146bb96`).

## Reproduced defects

The existing whole-UI fixture reproduced two failures on that exact source:

- The continuation card retained its previous estimate and residuals after
  `agentRender()` received changed counters for the same mission ID. A pending
  response could likewise complete against a different checkpoint of that ID.
- `Secunde estimate` mislabeled the evaluator's per-operation timeout as a
  duration estimate, without distinguishing the full authority token charge.

The card now checks bounded, non-content presentation metadata from the actual
mission-detail checkpoint (including `updated`, counters, lifecycle sequence,
status and evidence identity/status). A different checkpoint clears the old
card values and aborts its pending request. Identical state retains an explicit
preview, and an older same-ID detail response cannot replace a newer one in the
budget fixture. This is only display invalidation, not a proof of server-side
identity. The original authority boundary remains the backend's checked fixture.

Both initial and continuation HTTP adapters call the unchanged
`adaptive_resource_budget.evaluate`. Its `_route_cost` binds one model call to
`MAX_TOKEN_RESERVATION=32768` and checks full grant/project tokens and residual
steps/actions/calls. It returns the per-call timeout, not a measured job duration.
The UI displays the estimate separately from the conditional full reservation,
labels the timeout explicitly, identifies hard residuals as **before** the call,
and refuses a positive response inconsistent with those hard bounds. No quota
or reservation field was added to the existing HTTP response.

## Remaining integration boundary (HOLD)

- `app.py` serves the bodyless GET
  `/api/autonomous/<mid>/budget-preview` only with the independent
  `_adaptive_budget_preview_fixture` marker. It explicitly rejects the
  project/P owner bindings and has no ordinary setup fallback.
- `initial_director_budget_preview_http.py` and
  `adaptive_budget_preview_http.py` allowlist only the existing current V1
  advisory fields. `adaptive_resource_budget._evaluate` still limits ordinal
  to `soft_target+2`; `continuation_partial_qualification.py` holds beyond its
  original 1–2 receipt scope. These caps and runtime code are unchanged.
- `adaptive_extension_plan_fixture.py` plus
  `adaptive_extension_admission_fixture.py` demonstrate the +3/+4 policy only
  in an isolated synthetic ledger, with no production admission.
  `adaptive_history_planning_bridge_fixture.py` combines exact historical
  observations and current advisory only in a detached in-memory fixture.
  A historic observed 80-second wall duration is not a sum of 720 seconds of
  reserved operation timeouts, nor does either change the authorized deadline.
- No current P HTTP binding or ordinary runtime qualification exists for these
  new projections. Do not mount an ambient fixture, reuse a V2 synthetic
  receipt as V1 evidence, or attach a production button. A future integration
  needs independently approved selected project/conversation/current checkpoint,
  typed fresh evidence/STOP and explicit versioned admission and tests.

The corrected existing C card makes this limitation visible. No new endpoint,
backend schema, runtime cap, provider call, execution or production authority.
