# CLE CP04 integration and qualification

Base `37999df815934f50abebdc26f4cdf5b0257c71c9` is the CP03 checkpoint in Draft PR #26. The CP04 delta is a descendant of that commit.

| Input | SHA-256 | Verified ZIP members | Apply targets |
|---|---|---:|---:|
| CP04 epistemic delta | `344b196f24a91e9d061dced38acfc3dd9f7bad0b3d0b58ea4116abafa956b8dd` | 20 | 7 |
| CP04 Host cumulative candidate | `3d9abc4dfd23383806bc44714e5e868abfdb43a87b45a76bf216feffe286a03c` | 31 | 7 |

Verified archive CRCs, inventory, declared sizes and digests, CP03 preimages, and both patches against the clean base. Only the apply targets and the narrow shared OFF reconciliation entered the candidate. The five historical Host snapshots, detached runner, and historical logs remain delivery evidence. The four Shared Experience Contract 1.0 files, `identity.py`, Core SQLite schema 3 and the original evaluator remain pinned to CP03.

The shared OFF test accepts the exact CP04 engine, authorized and semantic blobs. It retains the static import checks and adds only `cle_shadow_profile.py` to the allowlist for function-local imports. The Host and its component fixture now read `budgets.execution` from the real schema 3. GuardedStore checks journal history during protected adoption and protected operations. Initialization and adoption check `cle-semantic/1.0` and the required helper.

The original CP03 anchor test now initializes the temporary SHADOW profile through CP04 before registration. It still checks that either of the two independently changed authority tables invalidates the shared anchor. Registration and tombstoning leave the initialized Core database byte-identical.

## Functional matrix

| Requirement | Evidence from CP04 | Qualification boundary |
|---|---|---|
| CP04-E01 | The dedicated Core suite verifies semantic normalization, record identity and reference families, and separates revocation from refutation. Real integrated arithmetic gives `validated` for the supported result and `refuted` for the wrong result. Both journal projections are operationally `succeeded` and epistemically `not_assessed`. | Ground propositions in the existing deterministic policy. The integrated probes use arithmetic. |
| CP04-E02 | The epistemic suite refuses standalone fixture history at the authority boundary. The Host refuses an existing standalone store and checks `require_journal_history()` under the common gate with a read transaction at adoption and during guarded operations. | No automatic conversion or unbound engine fallback. |
| CP04-H01 | Fresh synthetic store setup, anchored scope and budget, and real LearningEngine adoption via GuardedStore and AdmissionPort. | Explicit harness only. |
| CP04-H02 | Component tests verify the common anchor, store digest, missing manifest and source prefix. The integrated tests use the manifest throughout and reuse it across process restart. | The anchor checks consistency across the existing authority ledger and the bound store. |
| CP04-H03 | Global operation and exact local reservation are checked and linked before Core commit. Applicability records an explicit no-local-reservation marker and still charges two global checks. | Separate operational and Core allocations remain in force. |
| CP04-H04 | Real Experience Journal → ExperienceReader → Evidence Adapter → AdmissionPort → Learning Core → Learning Gate → temporary SHADOW store. Both validator outcomes have an operational `COMMITTED` receipt. | Inputs are synthetic. The negative control changes the producer result before receipt issuance and uses the original deterministic evaluator. |
| CP04-H05 | Administrative revocation covers persisted `PROPAGATED`, anchored `NO_ADMISSION` and pending uncertainty. A separate OS process can regain the opted-in harness, recover a historical receipt and propagate the tombstone. | No automatic replay, reset, store adoption, or replay authorization from a historical receipt. |
| CP04-H06 | Existing common gate and authority transaction cover verification and commit. Contention, expiry and E-stop are exercised. Injected interruption between commits leaves `UNCERTAIN` and propagation pending. | No distributed atomicity or hard bound for SQLite, filesystem or stop persistence. |
| CP04-H07 | Existing runtime OFF/Restricted checks, exact protected blobs, no provider inference, and denial of the ordinary SHADOW entry point. | Qualification runs use temporary profiles and an explicit harness only. |
| HOST-II-01 / II-02 | CP03 request/recovery and dispatch/deadline regressions. CP04 tests the authorized receipt lookup and denies automatic replay or double charge. | Historical receipt recovery confers no current eligibility. |
| HOST-II-03 / II-04 / II-05 | CP03 reconciliation regressions and CP04 pre-effect and split-commit controls. Gate wait and stop signal are observed in the integrated harness. | The split-commit fault and scheduling controls are synthetic. |
| EIR-01 | Real operator-authorized registration, current receipt/artifact verification, deterministic gate and linked Core commit demonstrated in the authorized synthetic harness. | Evidence for this scope only. ST-33/T20 and external qualification remain open. |
| EIR-02 | Real tombstone and Core propagation demonstrated both after startup recovery and in a new OS process. An unresolved split commit keeps propagation pending. | Restart proof covers reauthorization of an intact, opted-in synthetic profile. |
| EIR-03 | Protected history, authority fence, local/global linkage and split-commit refusal exercised against real components. | No general claim of recovery from ambiguous state or cross-database atomicity. |

## Explicit reauthorization

Only the synthetic harness can opt in at creation. It anchors a digest of a random token in the existing common-ledger manifest. A new process must receive the token explicitly and bind the same temporary root through `RSA_DATA` before NAZERA initializes storage. Reauthorization checks the path, the exclusive profile lock, the idle authority, the anchored manifest, the scope, the source prefix, the store digest and the budget. A wrong token, unresolved operation or stopped authority prevents access. The test passes the token over stdin, recovers a historical result, propagates revocation and verifies denial outside the authorized context.

This is functional qualification of the synthetic CLE-I4 path. Production SHADOW, ACTIVE, SEC-002, Q2/Q3 and Iteration 4 remain outside the scope of this checkpoint.

## Test evidence

| Suite | Result | Environment and boundaries |
|---|---:|---|
| CP04 epistemic | 13/13 | Real Core with synthetic inputs and synthetic authority where needed |
| CP04 Host components | 12/12 detached and 12/12 in checkout | Same methods. Detached uses SQLite and stubs, with the corrected schema-3 fixture. |
| CP04 real integrated | 8/8 | Temporary profiles and real producer, Core, GuardedStore and common authority. The wrong producer result, contention and crash timing are controlled test inputs. |
| CP04 new-process reauthorization | 1/1 | Distinct OS processes, historical receipt and real administrative propagation |
| OFF and Restricted | 6/6 and 7/7 | Existing dynamic OFF guard, exact Git pins, and independent-process Restricted regressions |
| Full NAZERA offline | 596 pass + 2 skips | 598 methods on Windows, including the original Learning Core and CP03 regressions |
| Autonomous acceptance | 8/8 | Existing offline acceptance, including zero inference and uncertain recovery |

Observed in one focused Windows run: the contended gate denied admission after about 4.01 s. The E-stop signal was observed after about 5.4 ms and persistence returned after about 80 ms. These are measurements from controlled probes, not latency guarantees.
