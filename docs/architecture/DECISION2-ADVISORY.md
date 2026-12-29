# Decision 2 — fixed synthetic advisory, disabled by default

**Scope:** detached protocol validation only. Decision2 OFF; Learning OFF;
Restricted; Free-only. There is no live enable switch, provider invocation,
authority, route expansion, or quota reservation in this component.

## Public protocol and eligibility

Official references checked on 2026-12-29:

- [Decisions API](https://aistudio.google.com/docs/decisions-api#request):
  REST body has model, input and question map; success has answers and usage.
  The text-only candidate uses the Decision 2 model and three independent
  questions. It does not construct an endpoint connection.
- [Question types and confidence](https://aistudio.google.com/docs/decisions-api#confidence):
  yes/no probability, winning categorical option with distribution, and
  expected ordinal score with distribution and legend. Choice ties use UTF-8
  lexical order. Decision 2 score confidence reflects distribution spread;
  unlike choice confidence, it is not the top probability.
- [Pricing](https://aistudio.google.com/docs/pricing#gemini-decision-2):
  published free input; no generated output tokens; free content is used for
  product improvement. Paid input is USD 0.10 per million tokens.
- [Rate limits](https://aistudio.google.com/docs/rate-limits#gemini-decision-2):
  published Free 200 RPM, 50,000 input TPM, 10,000 RPD, applied per provider
  project rather than per key. Actual capacity and account qualification are
  **UNKNOWN**; no account or credential was inspected.

These are public documentation observations, not evidence that any NAZERA
account qualifies for Free, zero billing, production eligibility or particular
remaining capacity. Free content improvement terms are not compatible with
automatic disclosure of local objectives, memory, or logs. Even public data
would require a distinct operator approval and verified policy before live use.

## Contract

`decision2_advisory.py` has only standard-library dependencies. It exposes
`Example` (five fixed inputs), `build_request(example, fixture_enabled=False)`,
an immutable, separately supplied `FixtureApproval`, and
`advise(example, approval, fixture_enabled=False)`. The enable argument accepts
only literal True and only exercises this detached synthetic fixture. No route,
URL, caller text, credentials, file path, environment input, callback or SDK.
The model identifier is only a JSON field. The checked approval binds the
specific example, canonical request SHA-256, exact immutable response bytes,
response SHA-256 and independent positive input upper bound (max 4096).
It is a test-fixture data contract, not a cryptographic authorization for
effects; no product execution entry point consumes it.

Canonical UTF-8 JSON uses sorted keys and compact separators, <=2048 bytes.
Three question IDs are `scope` (noul, true/false descriptions),
`category` (choice with SOFTWARE, ENGINEERING, RESEARCH, OTHER), and
`difficulty` (score over three ordered text criteria). Categories match
existing project goal vocabulary. OTHER is only a rejection option.
The model cannot provide any new input text or plan. The exact response schema
is limited to answers and usage, exact IDs/types, exact probability keys and
score legend. No undocumented response ID or model version is invented.
Errors, unexpected extensions, unknown types, and safety/error envelopes HOLD.

Response maximum 4096 bytes, UTF-8 strict, JSON complete and duplicate-free at
all levels; maximum nesting 8, bounded numeric lexemes and exponent, exact
rational arithmetic. Reject booleans in numeric fields, NaN, infinity, negative
or greater-than-one probabilities/confidences. Scope confidence must agree
with max(p,1-p); choice confidence must agree with the winning probability.
The winner must match the highest transmitted probability, lexical tie rule.
Scores in [0,2] must agree with weighted level indices and exact legend.
Decision 2 score confidence is checked for range and threshold only, because
the public reference specifies spread-aware behavior but gives no formula.

The documented examples include a probability sum of .999 for choice and
1.01 for score. Use inclusive mass tolerance .01, confidence difference .01
(for noul/choice), weighted score difference .02 (three two-decimal levels and
rounded score; tolerate at most .005*(0+1+2)+.005). No renormalization or
clamping. These are deliberately narrow candidate tolerances, not extra
provider guarantees. A response outside them is not repaired. Text-only
usage must contain one text modality, positive integral input <= independently
approved upper, exactly matching total and modality count, exactly integer
zero output. Usage is fixture-reported only; actual token usage is UNKNOWN.

Positive recommendation requires scope probability and confidence >= .90,
choice top probability and confidence >= .85, difficulty top probability and
spread-aware confidence >= .70, and both top-vs-runner-up gaps >= .15.
These are uncalibrated conservative candidate thresholds. Exact ties are
parsed with lexical order but abstain. Unsupported and ambiguous catalogue
examples always HOLD, as do false scope, OTHER, mismatch against the known
synthetic category, below-threshold answers, or any missing approval.
There is no automatic alternate request, retry, fallback, grant, route, or
budget expansion. `Recommendation` only contains typed category/difficulty
and fixture-reported input count; `Hold` only generic reason, no content.
All results explicitly synthetic, operational_authority=False,
actual_eligibility=UNKNOWN, actual_usage=UNKNOWN.

## Future integration seams — NOT implemented or authorized

- `project_goal_preflight.py` (1aab74d6d562d21e63b8f0508f16e6a498ee4c54)
  `CATEGORIES`, `_selection`, `preview`: category may eventually be an
  advisory suggestion for a human to approve; existing selected revision,
  draft digest and independent goal approval are not replaced. Never send
  the saved objective or local context through this adapter.
- `autonomous_engine.py` (067f51d6e9edbfa7831f2916f68852bde9d7ec99)
  `begin_decision` / `admit_decision` and `project_mission_execution.py`
  (b31cde01b20fdbb783a682563abfe02054d29238) `_budget_local` /
  `_budget_gemini`: only a future separate metadata-only advisory consumer
  may consider categories/difficulty. No conversion into director action,
  authorization, destination, mission selection, or live START.
- `hybrid_director.py` (ca9a0a1c546b5760e339748343f01bd70f188328)
  `select` / `select_selected_public`, `adaptive_resource_budget.py`
  (51f45f876f1dfe7473c848f989d5bb513444ddca) `evaluate` /
  `evaluate_selected_public`: existing independent route and budget proof
  remains authoritative. The selected PUBLIC branch specifically pins
  gemini-4-hydrogen, not Decision 2; never reuse it as a grant.
- `scoped_cloud_budget.py` (621d49b9cd24dd7fdaf537147a83d7818e5e49a3)
  `reserve` / `verify_reservation`: if a separate live policy is ever
  approved, use the actual joined execution EID and existing calls/link
  transaction, independent model/account/provider-project/shared windows
  and project/mission hard bounds; reserve full independent upper before
  first-byte admission, retain on uncertainty, no refund/replay or second
  ledger. Current scoped proof/receipt contracts are not Decision 2
  authorization. No code change here. Native, live and actual account HOLD.

## Evidence

Exact base b79ed5be757d7908e876946735245bf8dacd8bf8. Three additions only:
module, focused test, this document. No old source/test edits.

Actual fresh nonroot isolated process, Python 3.12.16, umask 0077, empty
environment except private HOME/TMPDIR and locale, source read-only,
-I -S -B, 45-second bound; external Python audit refuses network, processes,
native calls, SQLite, writes and provider/runtime imports. This is a Python
fixture guard, not native/kernel containment qualification. No provider
transport was installed or invoked; tests independently assembled REST bytes
and literal response objects, not captured real API responses. No other suite
run; no real inference, model quality, quota, billing or physical claim.

Observed final run: 12 tests, 12 PASS, 0 FAIL/ERROR/SKIP, 0 audit denials.
First run 11/12: test oracle wrongly expected rejection at exact .02 score
tolerance (1.15 vs weighted 1.13). Raw preserved; corrected only new negative
test to 1.1501 (> .02); positive boundary separately checked (1.11).
No product change between runs.
Raw log SHA-256:
- first: e7df50eb63ccff2945aa6985a0888f97a569c24bf9ea8a8496ec00b445db7a1d
- final: 7f3bf2067e20b9b7e30638d42be7d1e5901fab1f4178deb31febcbcd9f5f219b
- external test guard: aeec8a1484fd49bce426c6f3282a2c1691b15a07b17d85ae202ff11ab66c4294

Positive fixture receipts (request bytes/SHA-256; response bytes/SHA-256):
- SOFTWARE / LOW: 1037 / 54eafd7fed1c34f2fea3d2c8d6da7e41027c0bd41ec180d1d8801760f1c9bca8;
  648 / b887b90f4c0a81fb09d259cff5707fa217b78e32c3b97f406be37a122826891e
- ENGINEERING / MEDIUM: 1050 / a46b9c637d9f71a74ed23bc62ba086e1b8c4de8524a3e52d0c120e3f46d77b53;
  651 / 49f5bcb861f5403a038c9948d3ead98eaee3427e4f79a736f5719719abc6d0f9
- RESEARCH / HIGH: 1050 / 66f8baed2a1c0d90529dc20eca5837062d83bea0c5fdeb65c54247ea5e4b8341;
  648 / f8b9381aaf04684da4b4aa5667899b175f201bfa9a69fd0c2fcd2fa69a0e65de

All positive fixtures report 324 input, 0 output, independently bounded <=512.
This is constructed data, not a tokenization measurement.

**Verdict:** synthetic protocol/advisory qualification only. Runtime,
provider eligibility, privacy approval, quota admission, and activation HOLD.
