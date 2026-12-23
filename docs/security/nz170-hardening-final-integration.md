# NZ170 scoped hardening integration

Candidate only on `candidate/nz170-hardening-final-integration`. **FULL_INTEGRATION_TESTS_NOT_RUN**. Learning OFF / Restricted / Free-only. The donor qualifications reported by Project Control (NZ168/NZ169 and NZ162/NZ163) apply to their donor snapshots only.

## Provenance and changes

- Base NZ156 `f2a5c3d00ca5d60215ccfeba71530c9f79c3427c`. Its merge base with NZ167 `5b00e787600287fa1cb09e7f1c11c7ac7a56438b` is NZ124 `0bba5fcee738a84f99423d4cb1a1f43db72e46cd`.
- NZ159 `ddbc33778f94be28aa1355f40e0e842d9d2bea8c` has sole parent NZ126 `e2cc8a3b42a01accafa30eab42fa87e52aeac108`, an ancestor of NZ156.
- GitHub compare filenames and blob IDs matched Git for both deltas. The 20 cumulative Classic paths and four H03 paths share only safe_artifacts.py. This record brings the total to 24. No historical commits replayed.
- app.py projects authenticated Classic list, detail, dataset imports, configuration, params, manual answer, create and start/retry responses. Download uses read_artifact for the current virtual identity or selected leaf without relying on a prior listing. NZ156 route validation, token and pairing checks, framing, STOP, session locking and export checks remain intact.
- execution_authority.py retains legacy planning and adds ClassicLeaf and task-bound dispatch. Reservation uses request with the NZ156 STOP guard. Current sources and STOP are checked before the callback. Finalization checks current sources for success and seals the receipt transactionally. engine.save rechecks sources and snapshot bytes before selection. The callback runs outside the transaction. STOP cannot guarantee cancellation of an already admitted physical effect.
- static/ui.js adds only the INPUT_ONLY and DERIVED_CONFIRMED labels including the root freshness warning. Adjacent UI context differed. The original render line matched NZ124 exactly. Pairing, STOP, redirect rejection and no-store behavior remain unchanged.
- safe_artifacts.py retains Classic capture and writing. Only the NZ159 reader delta was applied. open_source pins parents and owns descriptor cleanup even on stream construction failure. read_snapshot and engineering publication delegate to it with their respective identity checks. The other three H03 paths match NZ159 exactly.

## Static evidence

Independent line reconstruction from disjoint edits matched all four combined files byte for byte. Both directions of each added/deleted line comparison matched. The remaining 16 Classic and three H03 paths match donor bytes. Existing NZ156 tests and documents are unchanged. No semantic collision identified by static review. Runtime interaction remains unverified.

Python 3.13 compile of all 12 changed Python sources and Node syntax check of static/ui.js passed. Method counts below are static. SHA-256 values follow.

```text
d830b09e8604c61cb2527d71c5b20e0e4764e5545ed7b53b2cd5532170a1e764  tests/test_classic_artifact_provenance.py (60)
3ab65c2b11b478893850ff6978f9b3d24da301ac9955b9e03ef535a85b541489  tests/test_engineering_publication_contract.py (17)
bb8ba7e9941f7d708ab91aed2143187dc37b0fa69ad509ba86ad6b1fbc4fd741  app.py
528559f961b3bc3dee2ce740280598e31bced95f875c262d92a070df03605d2b  execution_authority.py
204447f243fcb1655245c388b19ad17c74033a2cd2d10a549e22c367284a162a  static/ui.js
05d05f87e4cc4febb391a8bc05315c5e6d3ce6a0fd6a242ecc2775581fefa44a  safe_artifacts.py
```

The staged donor scan with Gitleaks 8.30.1 returned two generic-api-key findings. Exact matching confirmed the NZ155 document line 30 contains the Git blob ID of gemini_api.py and C03 line 415 matches the keyword assignment prompt_digest= with a synthetic zero digest. Neither is a credential. No rule suppressed. Git whitespace checking flags one inherited trailing space at NZ129 line 12, retained for byte identity.

## Remaining gates

H03-F01 staging versus capture remains HOLD. No qualified receipt inferred after rename. R3-B remains HOLD for separate manual planning. No witness or automatic revision. H01/H02 and H04 through H08 require integrated regression evidence. No Windows suite retry, native run, WSL, WSB, M130, provider, live execution, CI dispatch, merge or deployment.

Next gate is a separately authorized Linux mock campaign INT01 through INT08 on the published SHA. Require matching source and oracle hashes before and after, all eight groups exercised, no failures, errors, skips or forbidden effects, and explicit preservation of both HOLD decisions. Keep native compatibility unclaimed.
