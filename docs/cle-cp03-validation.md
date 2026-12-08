# CLE cumulative integration CP03 validation

The candidate is based on `bf6d369644ca9bf98db0dbe5349542a062b5ea77` (Draft PR #25). Both ZIPs passed CRC, manifest inventory, size and digest checks. The Host archive also matched its SHA256SUMS. Git verified the declared preimages, protected blobs and Worker I additions against that exact commit.

| Input | SHA-256 | Verified ZIP members |
|---|---|---:|
| Worker I Boundary-01 | `f17f02829db367d0b9e20bc6137fa240c05bd77f0e44bc7bdecd30bae4ae7db1` | 20 |
| Worker II Host GEN2 CP03 | `a321da9ba251a4161fbd26bb4d2fbf9d9da2109ec04e88934c0453ec1f043656` | 31 |

Applied the Host overlay to the clean base, then the verified Worker I postimages. The only overlap was `tests/test_learning_off_boundary.py`. The Host version preserves the detached import guard with limits on lazy imports and adds checks on runtime OFF and the exact Worker I engine blob. The Worker I epistemic extension, Core schema 3, the four Shared Experience Contract 1.0 files and the product identity are preserved.

Two local corrections followed the first integrated run. The receipt tests now select the calculation experience with output evidence from the real reader. The Host maps a SQLite failure opening the source reader to a controlled denial before any Core effect. A new integrated test checks both durable tables through the common integrity anchor.

## Test evidence

| Scope | Result | What was exercised |
|---|---:|---|
| Original Core regressions | 83 pass | Full pinned reader and Core suite |
| Evidence Adapter | 33 pass | Real reader and adapter with synthetic authority and artifacts |
| Boundary-01 | 25 pass | Real Core and store with synthetic authority, including admission, interruption, replay and revocation |
| Detached Host components | Ubuntu 29 pass. Windows 28 pass + 1 symlink skip. | The detached harness uses real SQLite and stubs two baseline modules. |
| Prepared integration | 26 pass | 10 original Host integration, 6 local reconciliation, 3 typed registry fixtures and 6 combined OFF tests. The added test exercises both integrity table entries. |
| Restricted | 7 pass | Existing Restricted regression module, including subprocess policy tests |
| Full NAZERA offline suite | 562 pass + 2 skips | 564 tests on Windows, 133.135 seconds for test discovery and execution as reported by unittest |
| Offline autonomous acceptance | 8/8 pass | Existing acceptance script, including zero inference, recovery and report integrity |

All integration runs use temporary profiles and synthetic input. The integrated Host uses the product journal, reader, shared authority and Core for OBSERVE. Only the focused fixture tests exercise the standalone Core's gated epistemic paths.

## Contract and authority checks

| Requirement | Exercised on this candidate | Qualification boundary |
|---|---|---|
| AdmissionPort / EIR-01 | Real operational receipt, current evidence classification and operator registration. Typed registry tests cover immutable scope, reopen and conservative precharge. Boundary-01 tests cover admission with a synthetic port. | Open. A production guarded engine and a real admission-to-Core commit were not qualified. |
| EIR-02 | Real operator revocation persists a tombstone with propagation pending. Synthetic Boundary-01 tests cover Core revocation and reuse denial. | Open. Durable propagation to the actual bound Core and restart reconciliation were not established. |
| EIR-03 | Integrated host tests cover contention, expiry, stop and the committed effect gap. Synthetic Boundary-01 tests cover guards spanning a Core commit. | Open. Actual guarded Shadow store adoption and anchoring, exact reservation linkage and transaction fencing through real admission remain to be demonstrated. |
| HOST-II-01 | Explicit request ID, replay after recovery, same receipt, no second charge and rejection of changed arguments. | Integrated OBSERVE with synthetic mission inputs. |
| HOST-II-02 | Detached dispatch deadline rebase without a second charge. Real execution ledger and Restricted regressions in the integrated checkout. | Synthetic reservation timing. |
| HOST-II-03 | Integrated denial before effects yields CANCELLED. Injected failure between Core commit and host receipt yields UNCERTAIN without replay. | The failure was injected, with real persistence and recovery paths. |
| HOST-II-04 | Integrated gate contention rejects late admission. Forced expiry prevents effects. Emergency Stop signal and persistence are exercised. | Observed timings are descriptive. No bound on SQLite, filesystem or cleanup latency is established. |
| HOST-II-05 | Integrated failure results stay attached to the accepted operation. Detached tests cover ignored stale status updates. | Real Host status path with controlled faults. |
| Common integrity anchor | Reopened real authority database contains the committed `cle_request` receipt and the revoked `cle_observation` record. Independently changing either row in a disposable copy makes authority open fail closed. | This checks the common SQLite integrity anchor. Cross-database atomicity is outside its guarantee. |
| OFF and Restricted | No Learning store or reader opened on the OFF status path. Runtime demo leaves no Learning tables or data when the envelope is absent. Existing policy and contracts remain in place. | SHADOW and ACTIVE product operation, Q2/Q3, ST-33/T20 and SEC-002 are outside this evidence. |
