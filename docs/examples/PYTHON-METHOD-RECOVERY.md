# NZ714 — Reconciliation of observed Python method outcomes

Baseline was measured on the exact public NZ696 source
`559ca0167790ba94305cab4e9b4543b35d1320f7` using the Restricted,
private offline test campaign. Latest baseline per-method outcomes:
1,296 PASS, 159 failing/error/subtest methods, 18 SKIP (1,473 distinct).
165/264 modules were not executed. This was not a full-suite result.

Subsequent focused actual reruns (original method IDs, exact source
and explicit fixture prerequisites) recovered 89 of those 159
nonpassing method IDs:

| Mission | Original nonpass IDs subsequently observed PASS | Cause / resolution |
|---|---:|---|
| NZ703 + NZ705 | 2 | Test-only SQLite private file and cross-thread fixture observer |
| NZ707 | 29 | Private mode 0077 and fresh scoped quota processes, real A/B restart |
| NZ708 | 6 | Old test data lacked anchored mission/execution receipts |
| NZ709 | 1 | Old invalid synthetic DOI; explicit mock/real lease-denial check |
| NZ710 | 2 | Test-only distinct STOP process state and actual result capture |
| NZ711 | 16 | Selected synthetic Gemini test database private mode 0077 and fresh per-selector process |
| NZ712 | 23 | Exact read-only reviewed software/research source files; original protected methods |
| NZ713 + NZ714 | 10 | Exact read-only reviewed pump source files; original protected A/B methods |
| Total distinct matching IDs | **89** | No product authority or native gate relaxed |

The 70 remaining original nonpass method IDs have not been closed by
these reruns. Some are historical pin/retained-oracle prerequisites,
some are intentionally denied live routes under Restricted, and others
still need separate diagnosis. The 18 skipped methods and unexecuted
modules are not green.

The recovery count is a set intersection of actual method identities,
**not an updated aggregate pass rate** on a single new commit. Some
methods were re-run after test fixture corrections or on a newer exact
candidate; tests and repeated restart phases must not be added as
distinct methods. This does not claim true provider, native Windows,
real customer-project, or full-release qualification.

No paid or actual provider request, real network transport, physical
pump, native START, Learning or Capture activation was performed.
