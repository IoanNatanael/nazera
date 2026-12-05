# Worker 2 — publishable evidence manifest

Candidate Git SHA `97103b5702f2203b635df2f0ce51d20e40705be1`. The table lists aggregate observations and selected SHA-256 fingerprints of retained evidence. Fingerprints identify records observed or retained during qualification. The original records are held locally for authorized review.

| Record | Identifier or SHA-256 | Verification |
| --- | --- | --- |
| Laboratory synthetic subject | `d4dea49b8cf34ff40518f301c7b2b830757e5b71bd400e157d9534682f877ba1` | Bound to the synthetic probe definitions. |
| Laboratory synthetic manifest | `5563de4bb67575dc5c7bd25c624e65069b6403480606fd4f96c4f0ec3e0b72e6` | Manifest digest matched during the selftest, 15/15 assertions passed. Eight artifact hashes independently matched. |
| Independent laboratory runner | `c7c6972b81fbd14c812e112cf36854596996b339255f0684f546e27598294fa6` | Runner identity checked before reuse in Q1. |
| Candidate snapshot | `ff019a9a9cbb682a8432569373066cff447e06fd29a912935885dc3d56628a28` | Snapshot digest and embedded Git identity verified in the guest. Detached worktree matched the code SHA. |
| Product module loaded by adapter | `b88493939e394ed30d6859e8fa48e1e90c3cc0d85ea9e6c045f06071fd19587b` | Module digest matched the validated snapshot and the detached worktree. |
| Q1 suite manifest | `90fc61fb361776fb94cb4c8f095f58dd8739a4e71b6e03d454d27dcfeb42d60f` | Host recalculation matched the guest receipt. |
| Q1 guest receipt | `9b571289a4e49e609045abb4864846fc0adacfd31b2fbc1d4405658def1e6eb1` | Host-recorded SHA-256 and independent recalculation matched. Ten groups, 243 completed executions, all passed. |
| Q1 Sandbox configuration and host record | Configuration and teardown verified locally | Project Control inspected configuration, receipt and evidence package. Public attributes appear in the [qualification summary](README.md). |

Worker 2 built and ran the independent adapter and audited the evidence. The candidate's existing regression tests and the independent Q1 probes are identified in the [crosswalk](COVERAGE.md). Project Control separately inspected and accepted the reported results for the scenarios executed. Acceptance is scoped to the pinned candidate, fixtures and observed boundaries.

This publication contains aggregate outcomes, digests and public test identifiers. The full receipts, configurations, scripts, archives and raw artifact files remain in the local evidence store.
