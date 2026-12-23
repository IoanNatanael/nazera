# NZ123 H08 | NZ121 F01 and F02

Base 6ef0a9887911b05f2230d6c73adec45f3086923a from candidate/nz119-h08-review-coverage.
Target candidate/nz123-h08-complete-ancestry. O21 remains HOLD pending separate H07 integration.

F01 checks all declared, captured and observed reuse edges before qualification.
The conservative limits are 256 evidence rows, 256 review rows and six explicit references.
Every ancestor must be in the reviewed context. Unknown provenance, ambiguous IDs,
cycles and unrecognized routes disqualify the latest matching review without fallback.

F02 permits only complete calculate output with exact writer serialization, replayed bounded
arithmetic and matching journal summary and fingerprint. ISA, delegate and other sources
remain HOLD. Review uses a separate claim summary and the existing local receipt.
A receipt checks consistency and does not authenticate a malicious local writer.
Prompt and transport unchanged. No action file contents added to context.
Inspected app.py polling, start, pause and list callers, director state, final report,
journal, evidence projection and artifact download. Removed the receipt from detail,
start and pause responses. Existing local artifact access remains unchanged.

Offline synthetic scope only. Learning OFF, Restricted, Free-only. No H07, CI, provider,
real DB, WSL, M130, merge or deployment. Original 16 test names and assertions retained.
Fixtures use actual journal summaries, bounded calculate adapter and mocked review transport.
Optional finish uses real journal terminal with synthetic step and usage.

## Single campaign

Preflight on Windows with Python 3.13.3, isolated RSA_DATA and LOCALAPPDATA,
restricted session, blank Gemini key, mocked secret registry, checked imports,
journal usage and budget mock signature. Staged diff check and Gitleaks clean.
Python audit hook denied socket events, SQLite connections and subprocess launches.
unittest loaded only test_nz119_review_coverage, verbosity 2. Exit 0, no retry.
26 passed including the original 16. Added O17 missing dependency, O18 summary
tampering, O19 order and duplicates, O20 stale receipt, O22 duplicate and extra
content, cycle, unknown route, deeper missing dependency, review summary and family.
No whole-suite or live integration claim. Next gate is separate H07 integration
with O21 and regression checks against this candidate.

SHA-256 of Git blobs (LF) and verbatim UTF-8 test log (LF)

- autonomous_engine.py 3e54a7832f9e40ee0e2c207693139dc9c7a41c77826395f19c1e472e16d47844
- tests/test_nz119_review_coverage.py 3320c4d9170b359da7dcdee43d900516d6e4c0e93784c1a6d3cf210b8061ab73
- log 03e57c5bfae541b72bbe4b46fcf7299b23399fbd9878f804ab20c3eb77d2bae6

```text
test_claim (test_nz119_review_coverage.Coverage.test_claim) ... ok
test_complete (test_nz119_review_coverage.Coverage.test_complete) ... ok
test_csv (test_nz119_review_coverage.Coverage.test_csv) ... ok
test_cycle (test_nz119_review_coverage.Coverage.test_cycle) ... ok
test_deep_missing (test_nz119_review_coverage.Coverage.test_deep_missing) ... ok
test_digest (test_nz119_review_coverage.Coverage.test_digest) ... ok
test_export (test_nz119_review_coverage.Coverage.test_export) ... ok
test_family (test_nz119_review_coverage.Coverage.test_family) ... ok
test_fragment (test_nz119_review_coverage.Coverage.test_fragment) ... ok
test_identity (test_nz119_review_coverage.Coverage.test_identity) ... ok
test_latest_incomplete (test_nz119_review_coverage.Coverage.test_latest_incomplete) ... ok
test_latest_revise (test_nz119_review_coverage.Coverage.test_latest_revise) ... ok
test_legacy (test_nz119_review_coverage.Coverage.test_legacy) ... ok
test_no_response (test_nz119_review_coverage.Coverage.test_no_response) ... ok
test_o17_missing_dependency (test_nz119_review_coverage.Coverage.test_o17_missing_dependency) ... ok
test_o18_probative (test_nz119_review_coverage.Coverage.test_o18_probative) ... ok
test_o19_order_and_duplicate (test_nz119_review_coverage.Coverage.test_o19_order_and_duplicate) ... ok
test_o20_old_binding (test_nz119_review_coverage.Coverage.test_o20_old_binding) ... ok
test_o22_duplicate_and_extra (test_nz119_review_coverage.Coverage.test_o22_duplicate_and_extra) ... ok
test_optional (test_nz119_review_coverage.Coverage.test_optional) ... ok
test_required (test_nz119_review_coverage.Coverage.test_required) ... ok
test_review_summary_extra (test_nz119_review_coverage.Coverage.test_review_summary_extra) ... ok
test_transitive (test_nz119_review_coverage.Coverage.test_transitive) ... ok
test_truncated (test_nz119_review_coverage.Coverage.test_truncated) ... ok
test_unknown_route (test_nz119_review_coverage.Coverage.test_unknown_route) ... ok
test_unknown_scope (test_nz119_review_coverage.Coverage.test_unknown_scope) ... ok

----------------------------------------------------------------------
Ran 26 tests in 11.907s

OK
```
