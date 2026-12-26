# NZ-364 · Decision 2 offline advisory

New isolated candidate on `f535ecdf9f92dab36965cf6942ca76a710a730e5`.
Learning OFF, Restricted, Free-only. Default disabled. No runtime import,
route selection, model authority, credentials, network, retries or fallback.
The change adds an in-memory adapter and synthetic contract tests only.
Independent of NZ-362. Live use remains on HOLD.

## Verified protocol

Google AI Studio [Decisions API](https://aistudio.google.com/docs/decisions-api),
REST v1beta POST /decisions, model `gemini-decision-2`. The minimal combined
synthetic fixture is [REQUEST and reply()](test_adapter.py). The shared input
is a text string. The [multiple questions example](https://aistudio.google.com/docs/decisions-api#multiple-questions)
pairs the keys of `questions` with those of `answers`. Both questions have
string `type`, string `instructions` and typed `criteria`.

* [Pick one option](https://aistudio.google.com/docs/decisions-api#choice)
  uses `type="choice"` and criteria mapping option IDs to descriptions.
  Answer fields are `type="choice"`, `choice` (winning string ID),
  `probabilities` (ID to number) and numeric `confidence` equal to the
  winning probability. Exact ties resolve by UTF-8 key order.
* [Rate on a scale](https://aistudio.google.com/docs/decisions-api#score)
  uses `type="score"` and criteria as an ordered array of level descriptions.
  Answer fields are `type="score"`, numeric `score` (expected zero-based
  index), `legend` (decimal string index to description), `probabilities`
  (same keys to numbers) and numeric `confidence`.
  [Confidence](https://aistudio.google.com/docs/decisions-api#confidence)
  is spread-aware on Decision 2. Only its range is checked for score.
* Both distributions sum to one. Probabilities and confidence lie in [0,1].
  The combined response includes `usage` with integer `total_input_tokens`,
  `total_output_tokens`, `total_tokens` and `input_tokens_by_modality`
  (array of objects with string `modality` and integer `tokens`).

## Local constraints and assumptions

Call `advise("synthetic", "Add 2 and 3.", enabled=True, transport=MemoryTransport(reply()))`
within the test fixture. Only exact built-in strings up to 80 characters
matching the source-specific catalog are accepted. Options, labels, two
question IDs and three levels are fixed. No free text or route IDs enter.
One concrete single-use memory object records the request and returns its
preloaded Python object. No arbitrary callable. This assumes trusted local
code and already decoded objects. Duplicate wire keys and stale answers
with identical question IDs cannot be detected here.

The parser requires exactly the example fields, one text usage row, 1–4096
input tokens, zero output and matching totals. Fixture counts and scores
are illustrative. Absolute tolerance 1e-9 for sums, winning confidence
and expected index may reject rounded examples. No normalization.
Only `advisory` exposes intent and difficulty. A tie, other, either confidence
below 0.70 or peak level mass below 0.70 yields `abstain`. These cutoffs
are uncalibrated. Invalid or inconsistent replies yield `invalid`.
Disabled, missing transport and unsupported input also return no advice.

[Pricing](https://aistudio.google.com/docs/pricing#gemini-decision-2)
lists free-tier input, product improvement use on that tier and paid input
at USD 0.10 per million tokens. Shared input counts once and question
overhead counts too. [Rate limits](https://aistudio.google.com/docs/rate-limits)
depend on project and tier. Capacity is variable. Actual account free
eligibility, quota and retention are UNKNOWN. No service or account probe.

## Offline evidence and next step

From the candidate root with temporary RSA_DATA, Python 3.13 ran
`python -I -B -m unittest discover -s tools/decision2_advisory -p test_adapter.py -v`.
8 tests passed in 0.004s. The local AST check rejected four inert negative
controls for socket, runtime import, file access and dynamic import.
It is a regression check, not a sandbox. Both files passed tabnanny.
Ruff, Flake8 and Pylint unavailable. No live compatibility claim.

At the frozen base [autonomous_engine.validate](../../autonomous_engine.py#L479-L484)
calls [autonomous_tools.choose_route](../../autonomous_tools.py#L69-L81).
It filters by budgets, approved routes and excluded families before the
auto or explicit choice. No hook added. Next, with separate approval,
compare fixture advice alongside this seam in an offline harness. Require
identical routes and denials for every advisory status, unchanged budgets,
zero external calls and zero mission text entering the adapter.
