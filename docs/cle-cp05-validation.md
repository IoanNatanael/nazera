# CLE CP05 cumulative integration and functional qualification

CP04 `8002d8f336132e177186b11fb781602f0957c020` is the parent checkpoint in Draft PR #26. The two archives matched their authorized identities, ZIP inventories, declared file sizes and digests, and Git preimages. The Host SHA256SUMS also matched. The seven epistemic and ten Host apply targets are included with the integrated HT suite. Delivery logs, detached runners and historical snapshots remain outside the repository.

| Authorized artifact | SHA-256 | Verified ZIP members |
|---|---|---:|
| CP05 epistemic | `b9cd73525a0843081fa8f668d2c93ebf33e33bef2dd2e68829e72c2621cd27e1` | 15 |
| CP05 Host | `7c13f0bec0c923090b39a8bc7f57a4fd859e50e2317b4f0f358ff7aae14c4bd5` | 57 |

The shared OFF reconciliation preserves exact Core blob pins and restricts the added host imports to functions in the three approved CP05 modules. The original deterministic policy, Core SQLite schema 3, Shared Experience Contract 1.0, runtime defaults, release identity and persistent routing code are unchanged. The typed [exact-use contract](cle-cp05-epistemic-interface.md) remains the authority interface. Host binds the canonical `ExactUseContext` and uses separate `retrieve` and `consume_recheck` sessions.

Windows file identity sampling now compares change timestamps within the same API because `lstat` and `fstat` report different ctime fields for the same unchanged file. Device, inode, size, mtime and link count are still checked across both samples. Restart tests supply absolute module paths. HT11, HT17 and HT18 make the original restart, baseline and accounting checks explicit.

## Epistemic tests

ET01–15 passed using the real Core with synthetic inputs and synthetic authority. These methods do not include operational consumer dispatch.

| ID | Executed control |
|---|---|
| ET01 | Fresh ACTIVE scope, schema 3 and explicit Core experiment flag |
| ET02 | Scope separation and refusal of standalone history |
| ET03 | Authorized admission creates a candidate, ineligible for retrieval |
| ET04 | Deterministic positive arithmetic and DC, and negative DC |
| ET05 | One exact candidate inspected, with no alternate lesson |
| ET06 | Revoked observation cannot return eligible data |
| ET07 | Exact compatible, incompatible and missing context |
| ET08 | Semantic and reference family identity preserve the original representation |
| ET09 | Independent recheck and matching expected payload digest |
| ET10 | Revocation between retrieval and recheck prevents data delivery |
| ET11 | Seven Core checks reserved and exhaustion enforced |
| ET12 | Revocation still denies reuse after reopening Core |
| ET13 | Typed data projection leaves the original data and policy untouched |
| ET14 | Reader and protected evidence provenance retained |
| ET15 | OFF and SHADOW do not offer exact-use retrieval |

## Host integration tests

All HT methods run only with explicit candidate pins and temporary synthetic profiles. The producer decisions, negative result and fault timing are controlled test inputs. The journal, adapter, AdmissionPort, store, evaluator, ledger, dispatch and deterministic consumer execute real code.

| ID | Executed control |
|---|---|
| HT01 | Fresh anchored ACTIVE store, with product status OFF |
| HT02 | Standalone store refused before adoption |
| HT03 | SHADOW fixture remains untouched and ACTIVE store is not created |
| HT04 | Operationally completed calculation with the wrong result is refuted |
| HT05 | Recheck dispatches a distinct execution and the consumer uses the typed value to compute 392 |
| HT06 | Incompatible and missing context return no data or consumption |
| HT07 | Revocation between retrieval and dispatch prevents consumption |
| HT08 | Global checks exhaustion prevents recheck without a second charge. Administrative revocation remains available. |
| HT09 | Reservation purpose mismatch does not produce a commit |
| HT10 | Historical receipt recovery confers no authorization and cannot replay |
| HT11 | New OS process remeasures the runtime, reauthorizes explicitly and recovers the historical consumed receipt with reevaluation required. Revocation persists and reuse is denied. |
| HT12 | Wrong restart token denied |
| HT13 | Injected split commit remains unresolved and cannot replay |
| HT14 | Revocation keeps the historical consumed result intact, marks it for reevaluation and propagates the tombstone |
| HT15 | Contended common gate denies entry. One Windows run observed about 7.03 s from call to denial. That timing includes work outside the admitted lease. |
| HT16 | Product remains OFF and ordinary SHADOW entry is denied |
| HT17 / T20 | Separate OFF baseline produces 391. Exact retrieval does not invoke the consumer. Consumption uses the typed 391 and returns 392. Incompatible, missing and revoked reuse paths deliver no further consumer invocation. Runtime pins remain stable. |
| HT18 / ST-33 functional | Payload digest, durable succeeded execution and four linked global/Core reservations prove the consumed result. Checks are 1 admission + 2 validation + 2 retrieval + 2 recheck. The execution charge is separate with one action and zero Learning checks. Revoked reuse is denied. |

The two detached Host runners cover 56 distinct methods. Windows passes 54 with two symlink skips. Both skipped methods pass in the Ubuntu run of the 35-method subset. These fixture tests include anchored administrative intent and quarantine, source/configuration mutation checks and exact lease linking. They are separate from HT and are counted once.

Local Windows offline validation with explicit pins covered all 687 methods: 683 passed and 4 skipped. This includes the 18 HT tests, Core and the CP04, OFF, SHADOW and Restricted regressions. Offline autonomous acceptance passed all eight checks. The extra assertions for attempted checks and durable UNCERTAIN also passed in focused runs.

The standard GitHub workflow has no experimental pin file. The 18 explicit HT methods skip there by design. To rerun them, supply `NAZERA_CP05_QUALIFICATION_PINS` with the reviewed commit, SHA-256 for each measured checkout file, the evaluator subset and the digest of the test's synthetic configuration. Build the inventory from the reviewed Git tree and account for checkout line endings. Use the runtime and evaluator sets in `cle_active_profile.py` and the configuration in `tests/test_cp05_active.py`. Never derive pins from an existing profile.

## Scope of qualification

T20 and the available ST-33 functional controls are demonstrated in the authorized temporary profiles. Independent SECURITY, SEC-002 and any broader ST-33 acceptance remain separate. The pin inventory measures source bytes, loaded module origins, interpreter and synthetic configuration. It does not attest all code in memory. The common ledger and Core database have separate commits. A fault after a possible effect remains uncertain or quarantined under the existing rules. No hard latency bound follows from these probes. Product remains OFF.
