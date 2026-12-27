# NZ450 — Pre-integration reconciliation inventory

**DOCUMENT_ONLY / INTEGRATION_HOLD.** Public source identities only; 2026-12-27. Learning OFF · Restricted · Free-only · Decision2 OFF.

This inventory is not a proposed merge commit, an instruction to run the product, or an approval to change a live profile. The seven input heads are immutable commit pins supplied for this inventory; no current branch HEAD was used as source authority. The isolated candidate families have not been jointly qualified.

## 1. Verified lineage and full delta accounting

Frozen product commit `f535ecdf9f92dab36965cf6942ca76a710a730e5`, tree `8167ab41853c3ac31cb862d36a0739d3e170e635` (255 blobs), parent `26d8702083b055df7ee0765fe2f4a529bb923760`. For **each** pinned head, Git compare against this frozen commit returned an actual merge-base commit. In this case all seven returned the same full frozen SHA; that was observed, not assumed. Both compact compare and full compare metadata were checked; each full compare contained all listed commits, with exactly one parent per commit and a continuous chain from returned merge base to exact head. Recursive Git trees were non-truncated; per-head blob mode/SHA/path deltas independently match the full compare file list, with no deletions or renames. No checkout or merge tooling was run.

| Track | Exact head | Actual merge base | Ahead / behind | Added / modified | DOC / TEST / CODE | Head tree / blobs |
|---|---|---|---:|---:|---:|---|
| D — Restricted demo NZ390 | `d35b0da6d226f97c3f40e3fb65143033d3bd0739` | `f535ecdf9f92dab36965cf6942ca76a710a730e5` | 6 / 0 | 11 / 9 | 2 / 8 / 10 | `3fdefe6e1e556096a96e5b1c9c217c6082dfc953` / 266 |
| P — Projects NZ442 | `12bd606b4cddc9fc9252fff621d5f62bac2ac730` | `f535ecdf9f92dab36965cf6942ca76a710a730e5` | 20 / 0 | 26 / 6 | 13 / 8 / 11 | `42239e4b8f5b5ad7c3c1aed154f72fd7aa3c14ef` / 281 |
| M — Project memory NZ434 | `7a94f9d17d23e56e9084d0d7f7eb18e5515a7afb` | `f535ecdf9f92dab36965cf6942ca76a710a730e5` | 16 / 0 | 20 / 2 | 10 / 6 / 6 | `0782f32134baaa7f0f13a15d926e6f72ce10ab96` / 275 |
| C — Continuation NZ445 | `4811aaa61d8306f3d277d6e67cdd0d63ff3a6f40` | `f535ecdf9f92dab36965cf6942ca76a710a730e5` | 18 / 0 | 23 / 3 | 9 / 8 / 9 | `8e5e94decf0180fa7e96b8c1d76b79df13e4e96d` / 278 |
| S — Scanner NZ444 | `e9539b667e2f3562ebf77f2d531c6e38a09b3535` | `f535ecdf9f92dab36965cf6942ca76a710a730e5` | 13 / 0 | 18 / 3 | 8 / 6 / 7 | `c3b54153aac5fd903d067658e08757e8461494d6` / 273 |
| R — Research/engineering NZ448 | `f7797aafaee2f2688c69d3d76da83fd2d6abc915` | `f535ecdf9f92dab36965cf6942ca76a710a730e5` | 6 / 0 | 6 / 2 | 3 / 3 / 2 | `19f044a4e3b55fef70f7df5ec5bf5d3066b2fb09` / 261 |
| K — Skills NZ449 | `5ffe064c1d889a43f19e8d807015efe89799a947` | `f535ecdf9f92dab36965cf6942ca76a710a730e5` | 7 / 0 | 10 / 1 | 6 / 3 / 2 | `caa2c479c67278158df8d4cb69e33f6b95b901a9` / 265 |

140 per-track delta entries, **117 unique paths**; 22 paths occur in more than one delta. 17 of those paths have identical final blobs in all tracks that change them. Five have differing final blobs (including one three-way path with two identical inputs). These are inventory counts, not tests or progress percentages. Category CODE includes static assets, JSON catalogue, runtime modules and standalone tools; TEST includes fixture utilities under tests/ and named tool tests. DOC includes runbooks and research/spec/review records, not executable evidence.

The P/M cross-compare independently returned merge base `b88d4a37a9c3ea47108970e6f4b83432ded18aaa` (NZ420), memory 2 ahead / 6 behind P. Four M-only changes since that base: NZ432 contract, project_memory_scope.py, semantic_memory.py, tests/test_project_memory_scope.py. Do **not** import the project owner twice.

### 1.1 Candidate/review boundary

Five supplied heads are single direct documentary children of the respective code candidate, independently compared parent..head (one ahead, zero behind, exactly one added review document):
- P — Projects NZ442: candidate `eae850a301a2d1f6f3445445ee6d2d5204494a89` → review head `12bd606b4cddc9fc9252fff621d5f62bac2ac730`, [review](https://github.com/IoanNatanael/nazera/blob/12bd606b4cddc9fc9252fff621d5f62bac2ac730/docs/security/NZ442-PROJECT-FIXTURE-DEMO-STATIC-REVIEW.md) blob `b1e09ca7b11d2c57a8cd9c5786ced41c52d166bc`.
- C — Continuation NZ445: candidate `84382a565a30879fd123b50434e676ca1a281b8f` → review head `4811aaa61d8306f3d277d6e67cdd0d63ff3a6f40`, [review](https://github.com/IoanNatanael/nazera/blob/4811aaa61d8306f3d277d6e67cdd0d63ff3a6f40/docs/security/NZ445-FINAL-PIN-STATIC-REVIEW.md) blob `4f75b7fa6174d0c51518e50c6553a7a211fb6141`.
- S — Scanner NZ444: candidate `db7fa6c1c7f29be88797f5a18ebe2d2bfe01c39d` → review head `e9539b667e2f3562ebf77f2d531c6e38a09b3535`, [review](https://github.com/IoanNatanael/nazera/blob/e9539b667e2f3562ebf77f2d531c6e38a09b3535/docs/security/NZ444-SCANNER-PROCESS-STATIC-REVIEW.md) blob `ccacad3e9aa6d5c4c86adb0fa07f4f0ce2a80018`.
- R — Research/engineering NZ448: candidate `84e047d2e658d8c5e7547d8ce0bd57cd8ad02348` → review head `f7797aafaee2f2688c69d3d76da83fd2d6abc915`, [review](https://github.com/IoanNatanael/nazera/blob/f7797aafaee2f2688c69d3d76da83fd2d6abc915/docs/security/NZ448-ISA-REPORT-STATIC-REVIEW.md) blob `8ec6ef0709739a0229642c57418f8705d057cb3c`.
- K — Skills NZ449: candidate `7c1a18f8b832411af555d825332a2a9c4d340235` → review head `5ffe064c1d889a43f19e8d807015efe89799a947`, [review](https://github.com/IoanNatanael/nazera/blob/5ffe064c1d889a43f19e8d807015efe89799a947/docs/security/NZ449-BUILTIN-SKILL-STATIC-REVIEW.md) blob `488ff5a0d02f131516e34c302bdb2fae046a6a55`.

- D is the actual NZ390 launcher pin candidate, parent `7da67d66252c17509acacb5a0e39147e76673be6` (NZ384). The mandate describes NZ392 as scoped static acceptance, operator trial pending. No NZ392 review commit or file is in the pinned NZ390 compare lineage; separate review pin was not supplied, and targeted public issue lookup returned no result. Treat that review status as operator-provided scope, not independently reproduced. D is not a descendant of P.
- M is the actual NZ434 code candidate, parent `b9a4cd038c3020f1cc505d8f49422fe7b1e4f341` (NZ432). Acceptance is as stated by the operator; no independent post-candidate review commit appears in this immutable head. Do not select a newer head to manufacture a review. Its predecessor NZ420 is shared with P and the exact existing project owner files match.
- No review body is a runtime test or a proof of physical isolation. Published reports record earlier PASS_REPORTED campaigns, sometimes adapted fixture/harness reruns; all tests, Native, live and combined execution for NZ450 are NOT_RUN.

### 1.2 Existing evidence — separate reported scopes, not NZ450 execution

| Track | Prior evidence directly documented in pinned public inputs | What remains unproved |
|---|---|---|
| D | NZ390 exact launcher pin; NZ392 scoped static per mandate, no pinned review artifact supplied. | Actual operator trial, independent Windows owner, physical isolation, combined pin. |
| P | NZ442 review: 14/14 setup, 20/20 HTTP, 20/20 UI VM PASS_REPORTED, CLI PASS_REPORTED, 91/91 source manifest reported. | Native Windows/browser/real export, actual project binding and live profile; no independent execution in that review. |
| M | NZ434 candidate commit: 27/27 focused PASS_REPORTED; preliminary 19-method campaign had two FAIL and was superseded by corrected fixture/oracle campaign. | Actual independent post-candidate review ref, native root/semantic identity, real export, cross-DB atomicity. |
| C | NZ445 review: final 26/26, separately 20/36/19/32 PASS_REPORTED, two deliberately failing old F01 reproductions. | Physical authenticity, safe co-enabled schema, atomic later admission, ordinal3/4. |
| S | NZ444 review: 31/31 new, separate 19/19 and 14/14 PASS_REPORTED; one original native SKIP/NOT_RUN. | Actual native port, egress, cleanup, real scanner. |
| R | NZ448 review: 19/19 ISA, 21/21 NZ447, 26/26 H08, 28/28 H07/O21 PASS_REPORTED. NZ446 module 37 PASS/1 ERROR (missing historical dependency), first supplement ERROR (second missing dependency), final exact affected method 1/1 PASS_REPORTED. | Real APIs/measurement, no raw all-green NZ446 claim, independent execution. |
| K | NZ449 review: 20/20 new, 10/10 old NZ289 PASS_REPORTED. | License, actual independently authenticated review/budget, tokenization and runtime integration. |

No summing these numbers: they refer to distinct historical campaigns, overlap and may have different fixtures; raw transcripts and source hash recomputation were not rerun by NZ450.

### 1.3 Full commit chain (actual Git compare ordering)

**D — Restricted demo NZ390**

- `46fbbd74def81fea76244700235c02600f0b5af7` NZ-371: pin offline Restricted preflight and hold automatic provider refresh [skip ci]
- `6d9c85985fecb4e1577dc1bed7298d94c29dc734` NZ-372: deny offline startup discovery and isolate synthetic ISA behind pairing [skip ci]
- `b262980681f5d67f8ffea4f148a3eb7b4b7ecd2a` NZ-374: verify private Windows acquisition and rehearse operator handoff under START HOLD [skip ci]
- `8911020d09c8ce28da1d573ea553e441590b11f8` NZ379: gate offline demo launch on pinned interactive consent and retain native locks [skip ci]
- `7da67d66252c17509acacb5a0e39147e76673be6` NZ384: verify console readiness and surface offline pairing failures [skip ci]
- `d35b0da6d226f97c3f40e3fb65143033d3bd0739` NZ390: pin restricted launch kit to NZ384 console lineage [skip ci]

**P — Projects NZ442**

- `b6b0ae66d337b1856975dbe6cd7d063b45aaca91` docs: NZ366 incremental project conversation UX [skip ci]
- `95fafc00d4cb2c8e3218ba94a01c4aabf18eeecb` NZ367 first-slice project scope contract [skip ci]
- `99024588984faa6c1069351b6df2a0380a93b2e7` NZ369: project scope Slice A fixture-only backend [skip ci]
- `4a8404ce480d50734f924b1a0e8f06f9fedea160` NZ377: coexistence metadata persistence fixture adapter [skip ci]
- `cbc543be8b0ab60fe1f768ed0332b4a9812c9caf` NZ381: own fixture metadata transactions through protected HostConnection [skip ci]
- `fcc6c0518dabe175312c0c6133d5832bcc8a9495` NZ391 project metadata integrity contract [skip ci]
- `cd507ba225a3d50b5109dd9c4b015846690a3e96` NZ393 fixture-only project metadata integrity schema 2 [skip ci]
- `a78d0b9e8d2dd0cfabdcd280d96b3e9136a07edf` NZ400 document native fixture integrity and bounded STOP persistence [skip ci]
- `1b66e9860fee1d7be92364e99475bf7849b894fb` NZ403 Record paired 16 MiB STOP persistence misses [skip ci]
- `07cbdf29851375376b21d15e3615d67a1624d25e` NZ406 Record 4 MiB STOP persistence feasibility [skip ci]
- `20ebda7b892654bc38f359d13e7e361beb79d488` NZ408 bounded project metadata policy [skip ci]
- `e156ea2dc5265935f2af4467dc170b8834523b6a` NZ411 bounded project metadata policy fixture only [skip ci]
- `bf53989e9cd8f0197b6567483ba4bf3980e60bb5` NZ417 record Windows baseline PASS and primary setup HOLD [skip ci]
- `b88d4a37a9c3ea47108970e6f4b83432ded18aaa` NZ420 record corrected native bounded STOP qualification [skip ci]
- `03a4438809183966fd90cdb9fc0c71a54231423d` NZ433 first project/conversation read-only HTTP fixture slice [skip ci]
- `ea859f76f0ffa2b8f9e337b8bc5fe1c92c72d43e` NZ433 supplemental static read-only HTTP review [skip ci]
- `52adf6fb794b1489f951c18114cde4b46025c4e0` NZ438 add paired read-only project and conversation UI [skip ci]
- `6a0dc262a6f3299d31d5e5640fd74e5aa0a62c97` NZ438 coordinator independent static UI review [skip ci]
- `eae850a301a2d1f6f3445445ee6d2d5204494a89` NZ442 prepare operator-ready offline project fixture demonstration [skip ci]
- `12bd606b4cddc9fc9252fff621d5f62bac2ac730` NZ442 coordinator independent static fixture setup review [skip ci]

**M — Project memory NZ434**

- `b6b0ae66d337b1856975dbe6cd7d063b45aaca91` docs: NZ366 incremental project conversation UX [skip ci]
- `95fafc00d4cb2c8e3218ba94a01c4aabf18eeecb` NZ367 first-slice project scope contract [skip ci]
- `99024588984faa6c1069351b6df2a0380a93b2e7` NZ369: project scope Slice A fixture-only backend [skip ci]
- `4a8404ce480d50734f924b1a0e8f06f9fedea160` NZ377: coexistence metadata persistence fixture adapter [skip ci]
- `cbc543be8b0ab60fe1f768ed0332b4a9812c9caf` NZ381: own fixture metadata transactions through protected HostConnection [skip ci]
- `fcc6c0518dabe175312c0c6133d5832bcc8a9495` NZ391 project metadata integrity contract [skip ci]
- `cd507ba225a3d50b5109dd9c4b015846690a3e96` NZ393 fixture-only project metadata integrity schema 2 [skip ci]
- `a78d0b9e8d2dd0cfabdcd280d96b3e9136a07edf` NZ400 document native fixture integrity and bounded STOP persistence [skip ci]
- `1b66e9860fee1d7be92364e99475bf7849b894fb` NZ403 Record paired 16 MiB STOP persistence misses [skip ci]
- `07cbdf29851375376b21d15e3615d67a1624d25e` NZ406 Record 4 MiB STOP persistence feasibility [skip ci]
- `20ebda7b892654bc38f359d13e7e361beb79d488` NZ408 bounded project metadata policy [skip ci]
- `e156ea2dc5265935f2af4467dc170b8834523b6a` NZ411 bounded project metadata policy fixture only [skip ci]
- `bf53989e9cd8f0197b6567483ba4bf3980e60bb5` NZ417 record Windows baseline PASS and primary setup HOLD [skip ci]
- `b88d4a37a9c3ea47108970e6f4b83432ded18aaa` NZ420 record corrected native bounded STOP qualification [skip ci]
- `b9a4cd038c3020f1cc505d8f49422fe7b1e4f341` NZ432 project-local semantic memory scope contract [skip ci]
- `7a94f9d17d23e56e9084d0d7f7eb18e5515a7afb` NZ434 offline project-local semantic memory scope [skip ci]

**C — Continuation NZ445**

- `47d87aec822c4452484f5a2ede6c9483a5d0c26d` NZ-364: isolate offline Decision 2 advisory and synthetic contract checks [skip ci]
- `e16f988738ab6405cde5b6a2f9333310eecfb1bd` NZ394: compare offline Decision 2 advice with deterministic admission [skip ci]
- `4f456613e52559a3e53d955a06ee171a9384e195` NZ398: observe validated delegation in an isolated synthetic fixture [skip ci]
- `0aefbb361c8c3d32f18c2185edaf153fec31fa25` NZ402 adaptive resource budget contract [skip ci]
- `a982b563cb31c393e2f8a0db5d611d57f0759f99` NZ405 offline adaptive resource budget projection [skip ci]
- `762731abfab1a92ebd10b82fa05a7cbeabc9379a` NZ410-F01 Cover unreconciled model calls in project token residual [skip ci]
- `4c29614708a61901a02cd4f46cd58e2b03e86b2d` NZ418 native protected read-only checkpoint/ledger snapshot [skip ci]
- `985ac9e790b82462d2e473d005dfeed43184baa9` NZ426 durable continuation identity contract [skip ci]
- `a9526036a54c8a2e1f61e17c775d62c9899c058f` NZ427 Slice A: durable continuation identity in isolated anchored fixture [skip ci]
- `55498b4afe7e20cf3f22d9010758ca5c372276b0` NZ427 focused static continuation review F05 F06 [skip ci]
- `388f8330cab5b74b9dacf608e935c23e7699464f` NZ437 enforce continuation reservation and reconcile anchored counters [skip ci]
- `6f31f9643406f170ab0ed01fbcf8b96d7a892c94` NZ437 independently close scoped F05/F06 [skip ci]
- `e7e4f4c6298786c9341f43fe714010e5386a67cd` NZ439 append-once independent partial fixture qualification [skip ci]
- `c3ad250e6f4e2dd6d8dc98f25e5285d60d636664` NZ439 coordinator independent static partial qualification review [skip ci]
- `a051cdde439e4bff0192651246313e68acb344d6` NZ443 project independently reverified continuation history read-only [skip ci]
- `3163cf5011d9652fd3439b48f57aaaddae2bf608` NZ443 coordinator static review: final current pin drift [skip ci]
- `84382a565a30879fd123b50434e676ca1a281b8f` NZ445 F01 final continuation current-pin readback [skip ci]
- `4811aaa61d8306f3d277d6e67cdd0d63ff3a6f40` Document scoped independent static review [skip ci]

**S — Scanner NZ444**

- `0926fe9842f1c5748026a657d02b365ca6805b81` NZ375 phase-1 defensive product security gate contract [skip ci]
- `5a352e4464de5a44475d4c2800e15102220cbed2` NZ380: Phase 1 product-security gate synthetic contract [skip ci]
- `f768ca3d36dff192201f8eb8f102235095f44138` Document exact Gitleaks eligibility evidence [skip ci]
- `d8e466c44794ca597c6325224ad823cfad7fb82f` NZ396 offline Gitleaks typed evidence to NZ380 Observation [skip ci]
- `8703dc9226ce34424c425c6720dfe8b4ab91f865` NZ404 rehearse bounded synthetic Git evidence with NZ396 and NZ380 [skip ci]
- `bb0dc239241e36acbc8c9a7b5e8661ec761ce7b1` NZ409 verify Windows Gitleaks archive member and tagged rules [skip ci]
- `0b35e93f3844c44a6b1a3cf98e763b79b5617e31` NZ412 effective Gitleaks rules and host prerequisites [skip ci]
- `65d376ff79768bfad393cb0ee1eb36cdb498c7b9` NZ414 exact Gitleaks TOML/SARIF parser and fixed symbolic invocation manifest [skip ci]
- `ed133e96799ff3ea2be48749cad88e6c40fd8b20` NZ422 scanner-only persistent authority contract [skip ci]
- `cb01f89faa8d98940abf58afd4d72976adf9b40c` NZ425 Slice A: offline scanner namespace and anchored fixture authority [skip ci]
- `b6432a351d0893f90ce5ef994873f1ec727b7d3b` Complete scoped NZ425 generic baseline parity [skip ci]
- `db7fa6c1c7f29be88797f5a18ebe2d2bfe01c39d` NZ444 scanner process ownership offline fixture [skip ci]
- `e9539b667e2f3562ebf77f2d531c6e38a09b3535` Document scoped independent static review [skip ci]

**R — Research/engineering NZ448**

- `5cb975f6d5aa7ca0105604c247e67f900d20f733` NZ446 strict Crossref metadata evidence [skip ci]
- `3e7364ba9a975e9ef07dfae9cfab9372bdaf7912` Document scoped Crossref metadata static review [skip ci]
- `30afc44dd2586e1e848f8367e87f13f498d722af` NZ447 selected receipt-backed research source catalogue [skip ci]
- `ccfb8018be14e57bf41cc05a05f550d9f6617f29` NZ447 independent static research report acceptance [skip ci]
- `84e047d2e658d8c5e7547d8ce0bd57cd8ad02348` NZ448 selected ISA report evidence [skip ci]
- `f7797aafaee2f2688c69d3d76da83fd2d6abc915` NZ448 independent static ISA report acceptance [skip ci]

**K — Skills NZ449**

- `696f392cd8d09e4391483cd8255ebedca04e686f` NZ267: independently qualify R3-B F01/F02 evidence only [skip ci]
- `5e9d5c639b17d8c3deacb4d9cfc4ad739fd6d24d` docs: preserve NAZERA technology watch and candidate registry [skip ci]
- `2c11bba48a5859ad5c7089175f7f6807e9a1f4e3` docs: record scoped qualification and research decision [skip ci]
- `130d36992788b4833a66bb33d1e718d7bcdd8672` docs: record research and optimization fit NZ275 [skip ci]
- `577ad7a0595b941bf0ee6d8ff84596fe66594d32` NZ289: synthetic textual skill registry selection experiment [skip ci]
- `7c1a18f8b832411af555d825332a2a9c4d340235` NZ449 built-in local text skill catalog [skip ci]
- `5ffe064c1d889a43f19e8d807015efe89799a947` NZ449 independent static built-in skill catalog review [skip ci]

## 2. Full changed-path inventory against actual merge base

Each entry includes status, category and final Git blob. Keep even documentary or historical test-only ancestors in the accounting; scope selection for future integration must be explicit, not implicit import of an entire branch.

### D — Restricted demo NZ390

| Status | Type | Path | Final blob |
|---|---|---|---|
| M | CODE | `app.py` | `6489365e47114dcbbc462bbada963e1c7e569213` |
| A | DOC | `docs/security/nz384-console.md` | `02882eb1e3ca326409d2084d2765edd255fcbd0f` |
| M | CODE | `engine.py` | `e479f1fd4681719a23d5ca0a8503359788773581` |
| M | CODE | `export_guard.py` | `b4e1ca9ccb603efc80ff4d735ef38ae57348ae84` |
| M | CODE | `gemini_api.py` | `e50516e2331757e3c868c1f52639ad317d5616a7` |
| M | CODE | `quotas.py` | `c382fbbce9b9f1ab455ccf11fc1dc346ffba5428` |
| M | CODE | `restricted_policy.py` | `8586975cae5e3cdeb564f5f2848d6a1853f592e2` |
| M | CODE | `static/ui.js` | `f8352e6c2c3c33ce9fcd45206fcb5f9d67ab5c7c` |
| M | CODE | `storage_paths.py` | `817fd49ce18c8daa510b9b1d9505b9fb949af189` |
| M | TEST | `tests/test_operator_pairing.py` | `92cbab8f81925cce09815b769580a1508c9b80ce` |
| A | TEST | `tests/test_pair_console.py` | `7060032e80e1a0ae85287359f8a650ab4e81b399` |
| A | TEST | `tests/windows_pair_console.py` | `703d631793680da3dc9db762281a9a8473c0dfba` |
| A | DOC | `tools/restricted_demo/RUNME.md` | `e18b3894bff20559eac3d64b4fc706a6243057bf` |
| A | CODE | `tools/restricted_demo/native.py` | `b9cf1f627ef92345a0846db14c2f2aa0436698ba` |
| A | CODE | `tools/restricted_demo/run_demo.py` | `43136003d4112dd58787f0570d36329e46d7ec12` |
| A | TEST | `tools/restricted_demo/test_boundary.py` | `60c2822013a3aa309915a43af7fed07d8c17e049` |
| A | TEST | `tools/restricted_demo/test_launch.py` | `478723cedeb6b587019aa393802f7990a7b4b6c5` |
| A | TEST | `tools/restricted_demo/test_native.py` | `2a05d225985e41ffe5af792a0405c683bf05b90e` |
| A | TEST | `tools/restricted_demo/test_run_demo.py` | `4e001c79fd6e74df0e3e7f9b47b73d5b32fa1221` |
| A | TEST | `tools/restricted_demo/test_ui.js` | `767de6a531a1c97ae90be5d5f65977bbb2c525fd` |

### P — Projects NZ442

| Status | Type | Path | Final blob |
|---|---|---|---|
| M | CODE | `app.py` | `6b948e488ea88b1426c5d99489345f98f473f519` |
| A | DOC | `docs/architecture/NZ367-PROJECT-SCOPE-CONTRACT.md` | `d88588198b55e6abd4843d94d0d8076f80424949` |
| A | DOC | `docs/design/NZ366-PROJECT-CONVERSATION-UX.md` | `8f46828579a74b74c49bb05ce1b144beea84ad29` |
| A | DOC | `docs/security/NZ391-PROJECT-METADATA-INTEGRITY-CONTRACT.md` | `d49cdaca521072f48af9bef24f73167f82ec367b` |
| A | DOC | `docs/security/NZ400-NATIVE-INTEGRITY-REPRODUCTION.md` | `2e6ac590119a0356b67be79b14e0dfeded75501e` |
| A | DOC | `docs/security/NZ403-STOP-PERSISTENCE-FEASIBILITY.md` | `c02ae3e0a49d9b849384aba28857bc2d597f5eaa` |
| A | DOC | `docs/security/NZ406-STOP-PERSISTENCE-4MIB.md` | `8f0c186ebcbc0bc39bcf0a4391cdd06ffb304b22` |
| A | DOC | `docs/security/NZ408-BOUNDED-PROJECT-METADATA-POLICY.md` | `a0c88a6e7bf3c8d13aaf5726188b5c445c0dbb82` |
| A | DOC | `docs/security/NZ417-NATIVE-BOUNDED-METADATA-ENVELOPE.md` | `6d908ef06640c1232a202fe11ab3f67027c7bd14` |
| A | DOC | `docs/security/NZ420-NATIVE-BOUNDED-ENVELOPE.md` | `7e9d8bd606c409ae1896565cca33e33e505d437f` |
| A | DOC | `docs/security/NZ433-PROJECT-HTTP-STATIC-REVIEW.md` | `32942ef412b1d9c334e05c4336f399f3891d734c` |
| A | DOC | `docs/security/NZ438-PROJECT-UI-STATIC-REVIEW.md` | `13077acea590aa9f883506b85029058000a3fe38` |
| A | DOC | `docs/security/NZ442-PROJECT-FIXTURE-DEMO-SETUP.md` | `14d60131c2c0008db19f5d00b57ab33737304b7b` |
| A | DOC | `docs/security/NZ442-PROJECT-FIXTURE-DEMO-STATIC-REVIEW.md` | `b1e09ca7b11d2c57a8cd9c5786ced41c52d166bc` |
| M | CODE | `http_routes.py` | `7df0af57e218778737ee7ca5a2be6e2035273a3d` |
| A | CODE | `project_native_transaction_owner.py` | `4e327f32b1645d100859ac8d341577aaeb4f9d8d` |
| A | CODE | `project_read_only_http.py` | `5c0f95a40e11a9dbea9395722f7e5a68f111199f` |
| A | CODE | `project_scope.py` | `0fe86aebfed13249337caf56d4385e40f1ca17f4` |
| A | CODE | `project_scope_adapter.py` | `964e0acaab1ad7903fda97d1b7cefb2984043e21` |
| M | CODE | `security_state.py` | `8b301a204de10fe54265f380cbfb390ccd92780b` |
| M | CODE | `static/index.html` | `39dc1c08336ca60d59d0391a2b959678b60ec787` |
| M | CODE | `static/style.css` | `5b638124e5b1b13b3485629f39201512bdf49ff4` |
| M | CODE | `static/ui.js` | `31d97ae0019dab7ca764387c02845e9acceb49b7` |
| A | TEST | `tests/test_project_fixture_demo.py` | `ef061ee148ed92256f44f95703e49092ca75dee2` |
| A | TEST | `tests/test_project_metadata_bounds.py` | `6c4eb96db1bc4b33562155f050215b2ee6a8eeea` |
| A | TEST | `tests/test_project_metadata_integrity.py` | `cee1f6657a01b98ac1e56b2ad94626a7deca3aa8` |
| A | TEST | `tests/test_project_native_transaction_owner.py` | `c1c94b39071cdc5b18d3c537942bb6eb6fc77e68` |
| A | TEST | `tests/test_project_read_only_http.py` | `2a0a20f86661a01b70a2f552f027c511bbc794f6` |
| A | TEST | `tests/test_project_read_only_ui.cjs` | `0de11714f11c27f3456181e78e1593c514c720ba` |
| A | TEST | `tests/test_project_scope.py` | `19787eff312954dfe775a9725b648b6243cd40e3` |
| A | TEST | `tests/test_project_scope_adapter.py` | `0236006dde8d554bae6c12bbb85a40c1fcb077e7` |
| A | CODE | `tools/project_fixture_demo.py` | `ecedf2fa79bc20afbf6f8aea3b220882fb117f2f` |

### M — Project memory NZ434

| Status | Type | Path | Final blob |
|---|---|---|---|
| A | DOC | `docs/architecture/NZ367-PROJECT-SCOPE-CONTRACT.md` | `d88588198b55e6abd4843d94d0d8076f80424949` |
| A | DOC | `docs/architecture/NZ432-PROJECT-MEMORY-SCOPE.md` | `e0227f5188e3b9c7e1e65ca05781df49836adf85` |
| A | DOC | `docs/design/NZ366-PROJECT-CONVERSATION-UX.md` | `8f46828579a74b74c49bb05ce1b144beea84ad29` |
| A | DOC | `docs/security/NZ391-PROJECT-METADATA-INTEGRITY-CONTRACT.md` | `d49cdaca521072f48af9bef24f73167f82ec367b` |
| A | DOC | `docs/security/NZ400-NATIVE-INTEGRITY-REPRODUCTION.md` | `2e6ac590119a0356b67be79b14e0dfeded75501e` |
| A | DOC | `docs/security/NZ403-STOP-PERSISTENCE-FEASIBILITY.md` | `c02ae3e0a49d9b849384aba28857bc2d597f5eaa` |
| A | DOC | `docs/security/NZ406-STOP-PERSISTENCE-4MIB.md` | `8f0c186ebcbc0bc39bcf0a4391cdd06ffb304b22` |
| A | DOC | `docs/security/NZ408-BOUNDED-PROJECT-METADATA-POLICY.md` | `a0c88a6e7bf3c8d13aaf5726188b5c445c0dbb82` |
| A | DOC | `docs/security/NZ417-NATIVE-BOUNDED-METADATA-ENVELOPE.md` | `6d908ef06640c1232a202fe11ab3f67027c7bd14` |
| A | DOC | `docs/security/NZ420-NATIVE-BOUNDED-ENVELOPE.md` | `7e9d8bd606c409ae1896565cca33e33e505d437f` |
| A | CODE | `project_memory_scope.py` | `fd6a2c41aacdbfc0622cadf03d2735dab85a19b2` |
| A | CODE | `project_native_transaction_owner.py` | `4e327f32b1645d100859ac8d341577aaeb4f9d8d` |
| A | CODE | `project_scope.py` | `0fe86aebfed13249337caf56d4385e40f1ca17f4` |
| A | CODE | `project_scope_adapter.py` | `964e0acaab1ad7903fda97d1b7cefb2984043e21` |
| M | CODE | `security_state.py` | `8b301a204de10fe54265f380cbfb390ccd92780b` |
| M | CODE | `semantic_memory.py` | `6755481cdb93314ff20b922976161c90a8dec345` |
| A | TEST | `tests/test_project_memory_scope.py` | `323b3091f28e2a700c3d1e9f3ba483489e85d565` |
| A | TEST | `tests/test_project_metadata_bounds.py` | `6c4eb96db1bc4b33562155f050215b2ee6a8eeea` |
| A | TEST | `tests/test_project_metadata_integrity.py` | `cee1f6657a01b98ac1e56b2ad94626a7deca3aa8` |
| A | TEST | `tests/test_project_native_transaction_owner.py` | `c1c94b39071cdc5b18d3c537942bb6eb6fc77e68` |
| A | TEST | `tests/test_project_scope.py` | `19787eff312954dfe775a9725b648b6243cd40e3` |
| A | TEST | `tests/test_project_scope_adapter.py` | `0236006dde8d554bae6c12bbb85a40c1fcb077e7` |

### C — Continuation NZ445

| Status | Type | Path | Final blob |
|---|---|---|---|
| A | CODE | `adaptive_budget_snapshot.py` | `bc6f8da35327d2870f63d04b42e901e6666a5880` |
| A | CODE | `adaptive_resource_budget.py` | `1f4930195b1a7bee13d600557028b6741dae1412` |
| M | CODE | `autonomous_engine.py` | `a9b02652861d398d55429a6e7c1021a044a4862b` |
| A | CODE | `continuation_history_projection.py` | `7ac6e62186a99bf5b690b8f67bdd4ea125b1dc1e` |
| A | CODE | `continuation_partial_qualification.py` | `2fe2f9eee015026d2b4eaa445d9ca9a665059e0c` |
| A | DOC | `docs/architecture/NZ402-ADAPTIVE-RESOURCE-BUDGET.md` | `03d5cb8d0e235fa5ca16426fc609693216c9a7df` |
| A | DOC | `docs/architecture/NZ426-DURABLE-CONTINUATION-IDENTITY.md` | `96542a795ec3c8c3c4ab50525aaa3f11fe268ddf` |
| A | DOC | `docs/security/NZ427-CONTINUATION-STATIC-REVIEW.md` | `0b10d15b3f802291cf9d369f50309db5320db1e1` |
| A | DOC | `docs/security/NZ437-CONTINUATION-ACCOUNTING-STATIC-REVIEW.md` | `8b612b8b6a8c096e758cb56816de1d0c87c12850` |
| A | DOC | `docs/security/NZ439-PARTIAL-QUALIFICATION-STATIC-REVIEW.md` | `ee6442a3a4bfd89b4141d3304cf1a4dbaf335a55` |
| A | DOC | `docs/security/NZ443-CONTINUATION-HISTORY-STATIC-REVIEW.md` | `0f9f19d72f078d525b95cad0550d4528102cf2c8` |
| A | DOC | `docs/security/NZ445-FINAL-PIN-STATIC-REVIEW.md` | `4f75b7fa6174d0c51518e50c6553a7a211fb6141` |
| M | CODE | `security_control.py` | `5ee2bfefe21eaf20343f98638e661d88bd764c0d` |
| M | CODE | `security_state.py` | `32b08929be38f001c1476529494da4350d160198` |
| A | TEST | `tests/test_adaptive_budget_snapshot.py` | `c4ff727aa58a4b3f4bbdc3bc534a7e44f5922610` |
| A | TEST | `tests/test_adaptive_resource_budget.py` | `c60901d1cf144837a6cda772194d0cced0f75665` |
| A | TEST | `tests/test_continuation_history_projection.py` | `4c1b9d9c76d671c011f7959abbb1c2ebc8013e0a` |
| A | TEST | `tests/test_continuation_partial_qualification.py` | `629c8393e20a107251740241b313eb61fe62e0c5` |
| A | TEST | `tests/test_durable_continuation_identity.py` | `8dd6b2c729a924e84db640e49cdeba6b75425843` |
| A | DOC | `tools/decision2_advisory/NZ398.md` | `252457c742c002be8ec99910faa782c67a9fdc8c` |
| A | DOC | `tools/decision2_advisory/README.md` | `fd39d12626d8b67918fffabf50c45135e89bf40a` |
| A | CODE | `tools/decision2_advisory/adapter.py` | `8d77bdb2110bf3dd96fb48234a69b168700bacd1` |
| A | CODE | `tools/decision2_advisory/routing_harness.py` | `14ffd453ff1ec638d318c8c5d6eedb3390be1748` |
| A | TEST | `tools/decision2_advisory/test_adapter.py` | `ab4663a44ed87eb90b7db542bd36ba3d94b1328b` |
| A | TEST | `tools/decision2_advisory/test_routing_harness.py` | `df0e9bab117c0ffc845df657d97446ea5adf833f` |
| A | TEST | `tools/decision2_advisory/test_runtime.py` | `4491e9229f4973d8b6174ddafcc335c54c0af7a5` |

### S — Scanner NZ444

| Status | Type | Path | Final blob |
|---|---|---|---|
| A | DOC | `docs/security/GITLEAKS-8.30.1-ELIGIBILITY-LOCK.md` | `1ad7cfb1927e5219da5ecc1bf998b622685267fd` |
| A | DOC | `docs/security/NZ375-PRODUCT-SECURITY-GATE.md` | `37a04e67979f938b8b94251553b795241368fa9a` |
| A | DOC | `docs/security/NZ404-GITLEAKS-CONTROLLED-FIXTURE.md` | `7491df0f223f59a981e46bec4cd39740e04057f9` |
| A | DOC | `docs/security/NZ409-GITLEAKS-ARTIFACT-PROVENANCE.md` | `735e1b637e3875d5e35e9e3d07e4269a25b9c4ef` |
| A | DOC | `docs/security/NZ412-GITLEAKS-EFFECTIVE-RULES-HOST.md` | `51995a8c81fbb870851f151910cf33e2b3a0dec6` |
| A | DOC | `docs/security/NZ422-SCANNER-NATIVE-AUTHORITY.md` | `89e40d3cd32987e22ab6513fe0b42b06ed6db952` |
| A | DOC | `docs/security/NZ425-GENERIC-BASELINE-PARITY.md` | `34ab687d5b34149a349f24f9b445a8d7a137c8ee` |
| A | DOC | `docs/security/NZ444-SCANNER-PROCESS-STATIC-REVIEW.md` | `ccacad3e9aa6d5c4c86adb0fa07f4f0ce2a80018` |
| M | CODE | `execution_authority.py` | `36e9ce62dd33352b8627415c83504854dfabfcc9` |
| M | CODE | `managed_process.py` | `25ada24ec38d8ed2f1f723ec1c7cf0f6609d67dc` |
| M | CODE | `security_control.py` | `3a7327764b7ab550e2e97520fd19fa79aa824b16` |
| A | TEST | `tests/test_gitleaks_controlled_run.py` | `8a2b3f8104c620930b56ae164abdc39d6f1d8345` |
| A | TEST | `tests/test_gitleaks_effective_rules.py` | `7448ef2f710e9609930623f07476c4930fd3b8b5` |
| A | TEST | `tests/test_gitleaks_evidence_adapter.py` | `93a13c5c3a08d701d44b16a336573e3da3f4221a` |
| A | TEST | `tests/test_product_security_gate.py` | `93ace24185eaa38f416c1da9854e8140213ea866` |
| A | TEST | `tests/test_scanner_native_authority.py` | `e914750369acc428d228b166bd087430f388e1b7` |
| A | TEST | `tests/test_scanner_native_process.py` | `58657b351028b0a6f269ff090c20ec3dbbd526da` |
| A | CODE | `tools/gitleaks_controlled_run.py` | `00a012868b43a73c9e2ac11c8bbe9521491b0cd3` |
| A | CODE | `tools/gitleaks_effective_rules.py` | `e36c05ebd560d0e05a565085ef16c99371d92af5` |
| A | CODE | `tools/gitleaks_evidence_adapter.py` | `5427c19b761b38b179f2e721d7e1171a83b0d706` |
| A | CODE | `tools/product_security_gate.py` | `06c746e4600aa1991c5ccdeedd347521626bedbe` |

### R — Research/engineering NZ448

| Status | Type | Path | Final blob |
|---|---|---|---|
| M | CODE | `autonomous_engine.py` | `a4eac16372753474e8a87f2f6ef938fbebc764ef` |
| A | DOC | `docs/security/NZ446-CROSSREF-METADATA-STATIC-REVIEW.md` | `57cca791d44fdf3785a32ce4bc171a09a0752bff` |
| A | DOC | `docs/security/NZ447-RESEARCH-REPORT-STATIC-REVIEW.md` | `8f06dc70195dbc80b303db47b42a9e11a7e51db3` |
| A | DOC | `docs/security/NZ448-ISA-REPORT-STATIC-REVIEW.md` | `8ec6ef0709739a0229642c57418f8705d057cb3c` |
| M | CODE | `research_tools.py` | `c9c9547b77920ac7e6001852b409f1fac7e72311` |
| A | TEST | `tests/test_crossref_metadata_evidence.py` | `17c77aeae380caeb28dad647164272f488fec72a` |
| A | TEST | `tests/test_isa_report_evidence.py` | `6895c2e2d65949f6975d5b1828d100ad7f66afa8` |
| A | TEST | `tests/test_research_report_sources.py` | `016c722115c821c8367af09f31054873178b67f1` |

### K — Skills NZ449

| Status | Type | Path | Final blob |
|---|---|---|---|
| A | DOC | `docs/research/NZ273-MEMORY-SKILLS-FIT.md` | `9debf41623d1d8fa0dd809639d4b11cd0f709bbd` |
| A | DOC | `docs/research/NZ275-DEEP-RESEARCH-OPTIMIZATION-FIT.md` | `db4ef241e81fe6bf91d9534cc91adc654ca0bf5f` |
| A | DOC | `docs/research/NZ289-SKILLS-POC.md` | `e13ecc931091ac04eddbc01b715ce789ca007966` |
| A | DOC | `docs/research/TECHNOLOGY-WATCH.md` | `5f75eb5d5fe12bba797e9b5f96c8bbc8c8b53243` |
| A | DOC | `docs/security/NZ449-BUILTIN-SKILL-STATIC-REVIEW.md` | `488ff5a0d02f131516e34c302bdb2fae046a6a55` |
| A | DOC | `docs/security/nz267-r3b-evidence-delta.md` | `f6bcf268d5afb3fec74f1d4fcf11f20ee30c9511` |
| A | CODE | `skill_registry.py` | `4d22ee19018242a54528788886a0673fcab784ba` |
| A | CODE | `skills_catalog.json` | `6a7592d4259111f3178b975abefb423f5600cab9` |
| M | TEST | `tests/test_nz262_revision.py` | `339c83737763787ac0d1e0493bb19435d56a0c09` |
| A | TEST | `tests/test_nz289_skill_registry_contract.py` | `157c7169aa75eff205fb0907c78eaafeb1ea6982` |
| A | TEST | `tests/test_skill_registry.py` | `61c868d56a63df0b1b2e31c8e2884ca817cc521e` |

## 3. Overlap matrix and bounded static inspection

A cell says which tracks change the path and identifies exact differing blobs (full values in §2). Unchanged tracks retain the frozen blob or have no such added path. The matrix is not a compatibility verdict.

| Path | D | P | M | C | S | R | K | Classification |
|---|---|---|---|---|---|---|---|---|
| `app.py` | `6489365e4711` | `6b948e488ea8` | — | — | — | — | — | DIFFERENT blob |
| `autonomous_engine.py` | — | — | — | `a9b02652861d` | — | `a4eac1637275` | — | DIFFERENT blob |
| `docs/architecture/NZ367-PROJECT-SCOPE-CONTRACT.md` | — | `d88588198b55` | `d88588198b55` | — | — | — | — | IDENTICAL blob |
| `docs/design/NZ366-PROJECT-CONVERSATION-UX.md` | — | `8f46828579a7` | `8f46828579a7` | — | — | — | — | IDENTICAL blob |
| `docs/security/NZ391-PROJECT-METADATA-INTEGRITY-CONTRACT.md` | — | `d49cdaca5210` | `d49cdaca5210` | — | — | — | — | IDENTICAL blob |
| `docs/security/NZ400-NATIVE-INTEGRITY-REPRODUCTION.md` | — | `2e6ac590119a` | `2e6ac590119a` | — | — | — | — | IDENTICAL blob |
| `docs/security/NZ403-STOP-PERSISTENCE-FEASIBILITY.md` | — | `c02ae3e0a49d` | `c02ae3e0a49d` | — | — | — | — | IDENTICAL blob |
| `docs/security/NZ406-STOP-PERSISTENCE-4MIB.md` | — | `8f0c186ebcbc` | `8f0c186ebcbc` | — | — | — | — | IDENTICAL blob |
| `docs/security/NZ408-BOUNDED-PROJECT-METADATA-POLICY.md` | — | `a0c88a6e7bf3` | `a0c88a6e7bf3` | — | — | — | — | IDENTICAL blob |
| `docs/security/NZ417-NATIVE-BOUNDED-METADATA-ENVELOPE.md` | — | `6d908ef06640` | `6d908ef06640` | — | — | — | — | IDENTICAL blob |
| `docs/security/NZ420-NATIVE-BOUNDED-ENVELOPE.md` | — | `7e9d8bd606c4` | `7e9d8bd606c4` | — | — | — | — | IDENTICAL blob |
| `project_native_transaction_owner.py` | — | `4e327f32b164` | `4e327f32b164` | — | — | — | — | IDENTICAL blob |
| `project_scope_adapter.py` | — | `964e0acaab1a` | `964e0acaab1a` | — | — | — | — | IDENTICAL blob |
| `project_scope.py` | — | `0fe86aebfed1` | `0fe86aebfed1` | — | — | — | — | IDENTICAL blob |
| `security_control.py` | — | — | — | `5ee2bfefe21e` | `3a7327764b7a` | — | — | DIFFERENT blob |
| `security_state.py` | — | `8b301a204de1` | `8b301a204de1` | `32b08929be38` | — | — | — | P=M; C differs; structural overlap |
| `static/ui.js` | `f8352e6c2c3c` | `31d97ae0019d` | — | — | — | — | — | DIFFERENT blob |
| `tests/test_project_metadata_bounds.py` | — | `6c4eb96db1bc` | `6c4eb96db1bc` | — | — | — | — | IDENTICAL blob |
| `tests/test_project_metadata_integrity.py` | — | `cee1f6657a01` | `cee1f6657a01` | — | — | — | — | IDENTICAL blob |
| `tests/test_project_native_transaction_owner.py` | — | `c1c94b39071c` | `c1c94b39071c` | — | — | — | — | IDENTICAL blob |
| `tests/test_project_scope_adapter.py` | — | `0236006dde8d` | `0236006dde8d` | — | — | — | — | IDENTICAL blob |
| `tests/test_project_scope.py` | — | `19787eff3129` | `19787eff3129` | — | — | — | — | IDENTICAL blob |

### 3.1 Shared anchor, transaction and execution schema — **BLOCKER A**

Relevant actual hunk coordinates are old (frozen) line ranges from Git compare, not full-file re-audit. P/M security_state.py at -189,31, -236,14, -255,10, -283,6, -296,9, -309,17, -363,25; C at -144,6, -180,6, -256,6, -284,6, -295,10. Inspected bounded relevant segments of snapshot/validate, _begin_immediate, commit/rollback/read_transaction and continuation checks.

- **P=M, exact**: P/M pin `8b301a204de10fe54265f380cbfb390ccd92780b`. Legacy snapshot aliased ledger_v1; bounded project metadata mode 2 uses one SnapshotPair(ledger_sha256, metadata_sha256) and strict anchor v2; mode1 enable exact empty legacy catalog and one-use fixture approval. Writer reserves BEGIN IMMEDIATE; owner and anchor checked; _fixture_commit forbids ledger change in metadata component and metadata change in ledger component; exact after-pair publication and positive readback, poison on ambiguity, no anchor restore. Mode selected by trusted owner, not caller flags. Bounds global 4,194,304 UTF-8 bytes / 4,812,154 canonical bytes, 32 projects / 16 chats / 4096 messages, no extra STOP scan. Seventeen shared paths have identical final blobs across all changing tracks; additionally P and M match each other on security_state.py, where C differs. M uses P's owner, not a second DB schema for project metadata.
- **C differs**: `32b08929be38f001c1476529494da4350d160198`. Explicit empty-history fixture transition adds nullable executions.continuation_binding TEXT; _continuation_schema and _continuation_rows reconcile all rows under snapshot/commit. _continuation_fixture_check expects db._before to equal the **string** permit.ledger_sha256, uses NZ418 owner and _anchor; NZ418 _anchor verifies exact {schema:1, sha256:...} and _catalog accepts exact old mission/agent/ledger/journal catalog with only result_binding variant, not four project tables. C normal commit adds _continuation_commit_guard before snapshot; rollback clears private/transition/qualification markers. C's _continuation_rows requires each execution's canonical record (not just filtering matching rows); checks mission/action/fingerprint/event/checkpoint/counters, one terminal/qualification. The two schemas and owner permits are not jointly qualified; simple attribute copying cannot convert schema1 digest into SnapshotPair.
- **Concrete conflicts if naively composed**: P's early _fixture_commit return would bypass C's ordinary commit guard; P validates a pair reference and C expects scalar; C's exact catalog rejects P metadata; C's enabled all-row contract cannot accept arbitrary generic executions lacking a continuation record. P's component guards must apply even when C terminal/qualification code invokes the existing owner writer. Both transition functions demand independently approved *empty* fixture; no inference that switching order or re-anchoring a populated DB works. Maintain legacy unselected schema/digest, RELATED, result_binding variants, mode2 pair and C append-only checks. Do not allow simultaneous modes just because nullable column exists. First qualify code coexistence with explicit mutually exclusive fixture modes, common owner rejection and STOP. Combined enabled mode needs separately authorized contract for composite exact catalog, pair-bound permit, component and record checks under one writer/readback. No migration or dual anchor in this inventory.

### 3.2 Shared authority/ledger terminal and scanner — **BLOCKER B**

C security_control.py `5ee2bfefe21eaf20343f98638e661d88bd764c0d` vs S `3a7327764b7ab550e2e97520fd19fa79aa824b16`. Relevant C hunks -569,6, -612,6, -710,6, -746,6, -808,6, -818,6, -932,6, -952,6, -963,6, -973,6; S -566,6, -613,15, -709,6, -743,30, -777,69, -933,17, -974,6. Inspected _check, _check_budget, _reserve_checked, dispatch, _dispatch_checked, finalize, _finalize_checked, STOP/recover and scanner exact joined-catalog/admission snippets.

- C adds private-writer checks, charge 1 model call/32768 tokens or 0/0 tools, durable binding before effect, all-state F05/F06 counter checks, conservative terminal updates after expiry/revoke/STOP/recover. Qualification append-once is not permission. Ordinal 3/4 stays HOLD, original caps/receipt/review and no replay/refund intact.
- S extracts shared budget/reserve/dispatch/finalize helpers, denies reserved scanner owner/action namespace at generic boundaries, exact private scanner grant/action/0 calls/0 tokens/90s, single activity slot, CLE accounting and unresolved owner check. Scanner admission public function unconditionally raises HOLD_SCANNER_EGRESS_UNAVAILABLE before DB; scanner helper never grants ordinary model authority. _scanner_catalog admits exact classic missions/security schema/optional CLE envelope, not agent+project tables or continuation column. _scanner_admit_fixture's _reserve_checked inserts a row without continuation_binding. C enabled mode requires non-null canonical continuation records for all executions; scanner owner cannot be a C autonomous director/child. Keep fixtures mutually exclusive and deny in incompatible modes before reservation, not synthesize C record for scanner or drop scanner rows from C reconciliation.
- Naive replacement of C's _check expiry body by S _check_budget loses _continuation_terminal_conservative; S _dispatch_checked would omit C dispatch binding recheck if used instead of C's original inline code; scanner-only _finalize_checked must not bypass C private terminal checks or generic namespace denial. Harmonize one shared implementation under checked transaction with explicit mode/namespace checks and conservative terminal transitions exactly once, no extra grants, activity slot or budget ledger. S private insert requires existing independent fixture approval. No generic capability exception, no silent fallback to ordinary reserve, no public scanner success. C and S standalone positives do not prove combined semantics.
- S execution_authority.py/managed_process.py new private port depend on those joined checks. Ordinary WindowsJob defaults 32 processes/4GiB; scanner inert profile 8/512MiB; 90s absolute with 15s cleanup reserve, 1MiB/64KiB bounded pipes, one G release after assignment/register/recheck, require positive root exit AND active=0 + both EOF + readers ended + close, ambiguity HOLD. No real Win32 backend/egress/terminal integration proof. The public gate remains unconditionally denied in the combined candidate.
- D's Offline demo outbound audit guard (restricted_policy.py) blocks subprocess/network/discovery. Do not execute scanner in that session or loosen guard to accommodate it. Common LAUNCH_GATE, persistent STOP and activity/reserve semantics are cross-track constraints even when path names differ.

### 3.3 Autonomous engine — **ADJOINING source edits, semantic test required**

C `a9b02652861d398d55429a6e7c1021a044a4862b` changes frozen validate at -432,7 and -497,6 (Decision2 isolated synthetic fixture only, no dispatch) and appends private continuation fixture code after download at -987,3. R `a4eac16372753474e8a87f2f6ef938fbebc764ef` changes _finish_inputs at -739,7 and -748,17. No shared frozen edit range, not a textual conflict on inspected hunks. Preserve both, not take whole-file winner. C _continuation_observed and terminal logic read exact checkpoint/grant/journal/result receipt; R _finish_inputs_checked returns same selected receipt-verified snapshots, wrapper keeps two-value _finish_inputs; finish_binding recomputed at terminal, no independent authority. R depends on research_tools.py exact NZ446 producer. New metadata/ISA sections cannot make review eligible or alter evidence receipt shapes; C qualification/preview cannot infer verified partial from a report's wording. Test actual mixed selected research/ISA/calculation, same exact binding, immutable terminal receipts, STOP/drift after prepare, no report on wrong owner or lost readback, old non-ISA bytes. Do not enable Decision2 or 3/4 execution as part of reconciliation.

### 3.4 App / UI / launcher — **BLOCKER C**

D app.py `6489365e47114dcbbc462bbada963e1c7e569213` vs P `6b948e488ea88b1426c5d99489345f98f473f519`: adjacent hunks -511,6 and -514,6. P inserts projects GET handler after validated_route/guard/token but **before** frozen root/static/status checks. D inserts OFFLINE_DEMO refusal after those three allowed observations. A naive union would evaluate the P project adapter before D offline deny. No claim current standalone D exposes project GET (it does not include P). Combined demo must preserve explicit offline deny before any project binding/access, plus exact unauthenticated pairing and authenticated STOP path; any future demonstrator with project fixture binding needs distinct explicit authorization, not accidental branch order. P HTTP fixture default OFF; exact four GETs, no query/aliases/POST, max encoded 256KiB, no export/drafts/root paths/global fallback. Project read routes cannot become operational by setting OFFLINE_DEMO or a config flag.

D static/ui.js `f8352e6c2c3c33ce9fcd45206fcb5f9d67ab5c7c` vs P `31d97ae0019dab7ca764387c02845e9acceb49b7`: both insert after Crossref form near old line 458; D after pairing switches to showOfflineDemo(), replacing main children and only local fixed ISA presentation + status/STOP; P binds project nav/refresh/legacy handlers and session clear, gen/AbortController, stale rejection, view-specific api restrictions, guard global STOP. P changes pagehide and lockSession. Combined DOM must not call project clear/poll handlers on removed nodes, show legacy content after offline pairing, leave stale project state on abort/lock, or hide STOP. Preserve D isolated synthetic preview (not R report) and P exact no-socket fixture as separate modes. D app _serve startup/recovery and pairing console/shutdown are not covered by P socketless browserless fixture. Do not infer native cancellation from JS/fixture tests.

D launcher tools/restricted_demo/run_demo.py pins exact NZ384 parent/tree, exact branch candidate/nz390-restricted-launch-pin, exact 3 modified kit files at NZ390, intermediate NZ379/NZ374/NZ372 chain, clean/no ignored checkout and actual bytes for all blobs; requires Windows CPython 3.12–3.14 -I -S -B, fresh private root/profile, native locks and interactive consent, numeric loopback. Covered relevant checkout, confirm_handoff, restricted_policy.arm_offline_demo, storage_paths.session_paths and app._serve segments. Combined commit necessarily fails this pin; **no edit to bypass/re-pin now**. D restrictive changes to engine.available, quotas import refresh, Gemini startup, export_guard credential registry denial, and storage_paths fresh singleton must remain effective before application import. P/M/R and S modules cannot introduce credential/provider/network startup effects into D. Later exact combined candidate and independently reviewed clean byte-manifest / launcher changes require separate operator approval, not reuse of NZ390 approval.

### 3.5 Cross-file dependencies — no merge compatibility from disjoint paths

- M project_memory_scope.py uses same bounded mode2 ProtectedFixtureStore/NativeFixtureStore root, project and optional conversation checks before opening memory, exact project/semantic pins, read-only memory SQLite and export boundary. Legacy semantic_memory.py denies reserved project:v1:<32hex> in add/search/delete/status, including SQL type representation. Existing global/12hex unchanged. Recheck both stores and STOP before release; not a cross-DB atomic transaction or physical antirollback proof. D export_guard changes and P changed app/store require explicit mixed-mode negatives, no global fallback or actual embedding.
- S parser/typed Observation/manifest is offline; candidate/inventory/tool/rule/cleanup/egress unknown must HOLD, false-positive reviewer provenance retained. No scanner execution or rule adoption inferred from parser.
- K skill registry is new detached text-only code and checked-in catalogue with separate synthetic review pin, all operational HOLD, missing license/trusted host/tokenizer proof. K includes NZ267 evidence-only test changes against frozen B+ plus research docs; keep NZ267 F01/F02 as explicitly selected evidence, not accidentally replace tests when taking a different branch. engine/task_context, _classic_context, export_guard, grant/policy and learning stores remain unchanged by K. No skills injection into receipt-bound prompt, no automatic learning or memory retrieval, no import of upstream skills.
- R research_tools is distinct file but existing tool_sink / Crossref one-use disclosure, transport framing, STOP, receipt and export conditions rely on common S/C authority semantics and D provider lockdown. Exact current metadata remains UNVERIFIED_METADATA; no URL fetch, query/endpoint export or scientific result. ISA section MODEL_ASSUMPTIONS_NOT_MEASURED. No change of review eligibility or evidence payload type from integrating project views.

## 4. Minimum proposed candidate slices (future separate mandates; no execution now)

The order minimizes conflicting surfaces and keeps working isolated fixtures available. The listed donor heads are exact inputs, not permission to merge whole branches. Each stage must create one immutable candidate from the exact previous accepted candidate SHA (not yet exists), with an explicit allowlist and independent review before next. No main/merge/cherry-pick is authorized by this document.

| Slice | Exact inputs / bounded purpose | Mandatory acceptance/regression selectors (future, NOT_RUN) |
|---|---|---|
| I1 — independent text/report features | Frozen f535ecdf9f92dab36965cf6942ca76a710a730e5; K 5ffe064c1d889a43f19e8d807015efe89799a947 (NZ267 evidence-only and three NZ449 files plus required docs/tests), R f7797aafaee2f2688c69d3d76da83fd2d6abc915 (NZ446→447→448). Preserve frozen policy/authority. Single reviewed engine report delta with exact research producer, no runtime skill hook. | tests/test_skill_registry.py, tests/test_nz289_skill_registry_contract.py, tests/test_nz262_revision.py (+ extra/UI as original), tests/test_crossref_metadata_evidence.py, tests/test_research_report_sources.py, tests/test_isa_report_evidence.py, tests/test_crossref_disclosure.py with historically qualified fixture corrections where separately approved, tests/test_nz119_review_coverage.py, tests/test_artifact_provenance.py. NZ267 F01 production family denial with ready prerequisites/no successor effects; F02 exact verified historical feedback. Assert unchanged non-ISA report, selected receipts, source drift and STOP, no real provider. |
| I2 — one bounded project foundation and read-only views | I1 accepted SHA; shared P/M base b88d4a37a9c3ea47108970e6f4b83432ded18aaa; P 12bd606b4cddc9fc9252fff621d5f62bac2ac730, M 7a94f9d17d23e56e9084d0d7f7eb18e5515a7afb. Import common project owner exactly once, then P NZ433/438/442 and the four M-only paths (§1), no D demo edits yet. Keep v1 and v2 bounded mode explicit, default OFF, native not granted. | tests/test_project_scope.py, test_project_scope_adapter.py, test_project_native_transaction_owner.py, test_project_metadata_integrity.py, test_project_metadata_bounds.py, test_project_read_only_http.py, test_project_read_only_ui.cjs (Node VM), test_project_fixture_demo.py, test_project_memory_scope.py; test_security_state_recovery.py, test_storage_paths.py, test_profile_ownership.py, test_stop_admission.py, test_operator_pairing.py/UI. A1–A8, mode enable/atomic tamper rollback/poison, FKs, identity, all caps, legacy digest parity, exact GET cross-project/absence before content, stale UI/generation, memory scope exclusion, independent root/owner/export/DB pins and STOP. Actual POSIX fixture only; native still separate. |
| I3 — shared anchor/continuation reconciliation | I2 accepted SHA; C 4811aaa61d8306f3d277d6e67cdd0d63ff3a6f40, current C history/projection module exact pins and NZ418 read port. Resolve BLOCKER A and adjoining R engine edits; preserve explicit mutually exclusive unenabled/legacy/project fixture/continuation fixture modes. If actual combination requires different schema/anchor/grant, stop HOLD and seek narrow contract, not silently permit co-enabled modes. | tests/test_adaptive_resource_budget.py, test_adaptive_budget_snapshot.py, test_durable_continuation_identity.py, test_continuation_partial_qualification.py, test_continuation_history_projection.py; Decision2 tools/decision2_advisory/test_adapter.py, test_routing_harness.py, test_runtime.py (offline only), original project integrity/bounds/STOP suites. New negative intersections: C owner on project-pair DB and wrong schema, P writer on enabled C fixture, no bypass via raw SQL/commit, no mutation on denied transition; legacy/RELATED digest and result_binding parity. F01–F06 exact all-state counters & charges; partial spec/artifact/receipt/pin plus C22–26 final read, final STOP/lost read no decision. Ordinals3/4 HOLD regardless of preview. |
| I4 — scanner authority/process code coexistence | I3 accepted SHA; S e9539b667e2f3562ebf77f2d531c6e38a09b3535. Resolve BLOCKER B deliberately in common checked authority. Keep isolated scanner schema and public HOLD pre-DB; no scanner fixture in continuation-enabled or project mode2 DB absent separate contract. Preserve original generic grant/dispatch/STOP/CLE. | tests/test_product_security_gate.py, test_gitleaks_evidence_adapter.py, test_gitleaks_controlled_run.py, test_gitleaks_effective_rules.py, test_scanner_native_authority.py (A01…A10), test_scanner_native_process.py (B01…B31 synthetic), test_security_control.py, test_execution_dispatch.py, test_stop_admission.py, test_managed_process.py, test_cle_admission_registry_local.py plus actual C fixture regressions. New intersections: namespace generic reserve/finalize denial, incompatible schema before effect; no dropped C conservative terminal when shared expiration/revoke/STOP/recover; no duplicate CLE/slot/grant or extra call, uncertainty retained/no replay; native Windows NOT_RUN. |
| I5 — Restricted shell reconciliation, no launcher re-pin | I4 accepted SHA; D d35b0da6d226f97c3f40e3fb65143033d3bd0739 and original P UI acceptance. Reconcile BLOCKER C, preserve offline startup policy, pairing console, no automatic browser launch/providers/credentials, strictly separate offline demo and project fixture. Keep standalone NZ390 pin untouched and disabled for combined source. Only proposed application/UI delta, not live wiring. | tools/restricted_demo/test_boundary.py, test_launch.py, test_native.py (native only separately), test_run_demo.py, test_ui.js; tests/test_pair_console.py, test_operator_pairing.py + VM, test_project_read_only_http.py + VM, test_project_fixture_demo.py, test_stop_admission.py and test_storage_paths.py / test_export_guard.py / test_restricted_policy.py / tests/test_http.py. New combined oracle: OFFLINE_DEMO denies all P GETs before private adapter, STOP still reachable in both branches, abort/stale/lock after DOM mode switch, no legacy poll or credential/discovery effects. Pairing token invalidation, console no replay/refresh, failure/close hold. No product startup during these tests. |
| I6 — final combined synthetic campaign, then separate operator-only launcher decision | Exact I5 reviewed SHA and complete frozen+donor+test delta manifest, then separate future launcher proposal. No old NZ390 pin substitution. | Existing distinct integrated deterministic NZ268/269 family suites (H01–08, R3-A, B+, C3/Q04/INT01–08, original 2 UI VMs) using valid anchored fixtures and strict guard; all newly accepted focused suites by changed source, exact distinct methods/dedup, expected and forbidden effect accounting. If absent or fixture failure classify NOT_RUN/HOLD, never weaken oracle; all prior reports stay separate. Final launcher pin review requires exact new branch/parent/tree/changes, actual file hashes, no dirty/hidden index, independent native owner/locks/consent, and explicit operator approval. |

Paths prefixed only by test file names in each row refer to tests/ (or the explicit tools directory in that row). All future selectors are planned, not counts. I1 may use separate small commits per feature if needed for diagnosis; no implicit approval to run. I2 and I3 can be independently developed only with a common immutable prior base and subsequent authorized reconciliation; do not parallel-merge conflicting state changes. Independent verification must establish unchanged old product guards and negative effects in the actual combined source, not just compare filenames.

### Cross-cutting no-regression gates before any combined test acceptance

1. Frozen product invariant: POLICY.identity, CAPABILITIES, MODEL_CALLS, EXTERNAL, classic source/feedback v1/v2, family eligibility, B+ distinct successor grant and no M0 revocation on denied gate, one common authoritative ledger, exact STOP and receipt checks. No wider grant, extra reservations, refund, retry, or Decision2.
2. One canonical anchor pathway per admitted mode; legacy v1 bytes unchanged for legacy/RELATED; v2 pair reference exact; C binding immutable/terminal once; all failure paths rollback or poison/UNCERTAIN, never re-anchor or downgrade. Test wrong-mode entry before any DB mutation, mismatched independent pin, competing writer, uncertainty and readback. Do not claim physical combined DB+anchor antirollback.
3. STOP remains globally reachable and conservative in all modes including busy writer, capped metadata and scanner cancellation, with short admission denial and no assumption guest/process terminated. Test STOP in app and ledger separately, compare original Q04/STOP cases.
4. Evidence scope before read, no raw/unapproved context export, no project/global fallback, export_guard and protected path/identity before any receipt or artifact output. A report, skill, scanner observation or budget advisory is not authority.
5. Tests grouped by compatibility and strict guard, real exact pre/post Git and source manifest, distinct counts, no paid calls, credential accesses, network, native, PC or CI. Test-only fixture corrections require precise separate approval if actually needed. No source modification after final tests; independently review each delta before next.

## 5. Outstanding gates / limitations (all HOLD unless explicitly stated)

- **Standalone NZ390** is the only referenced already pinned operator demo kit; NZ392 is scoped static per mandate. Operator trial pending, no fresh START approval, no combined pin, no actual demo launch in this inventory. If operator elects separate standalone trial it does not qualify P/C/S or the future combined checkout.
- **Project UI / actual native owner**: socketless POSIX fixture and Node VM are prior evidence only. Windows handle identity, profile/DACL/root/lineage, actual browser/pairing/STOP, real export/credential check, safe default OFF, actual project mutation/wiring and real profile migration remain HOLD. NZ420 documentary observed Windows bounded feasibility is not a general STOP SLA. P demo checker is not a listener or native owner.
- **Physical/native/antirollback**: independent protected principal, actual Q0/egress/Hyper-V/watchdog, WSL/WSB/Windows process ownership, root/handle trust, real STOP persistence and cancellation, OS/process cleanup, crash/power loss, simultaneous DB/anchor rollback, antirollback and actual isolation remain unqualified. No local PC or live environment accessed. Different source branches cannot inherit proof of any of these.
- **Scanner**: real execution, Gitleaks binary/rule/host provenance and egress/cleanup verification remain HOLD; no default native adapter, real scan or effect. 
- **Continuation**: actual ordinal3/4, production route eligibility, real account/provider quota, real reservation/authority, model calls and resumed execution remain HOLD. Post-evaluate readback is point-in-time, not later atomic admission. Decision2 OFF.
- **Research/engineering**: real API, actual DOI/authentic source/full text, field measurement, scientific claim and real performance qualification remain HOLD; not an actual new A/B or benchmark.
- **Skills/memory**: actual license, independent authenticated approval/tokenizer, model integration, memory ingestion/retrieval/native project binding and quality gain remain HOLD. No learning activation.
- **Credentials and egress**: no access/use, no paid inference, real provider/model/entitlement, data disclosure, physical egress and Free-only availability not proven here. No deploy/merge/main/CI/activation. No test or benchmark performed by NZ450, no fabricated release percentage.

**Disposition:** document ready for coordinator review; actual integration is HOLD on explicit conflict resolution, scoped independent review and subsequent isolated combined qualification. No merge or launcher change made.
