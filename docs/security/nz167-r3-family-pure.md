# NZ167 R3 pure model-family boundary

## Candidate identity and scope

- Candidate branch: `candidate/nz167-r3-family-pure`
- Exact base: `7ab63d61b62fbaabbf6a3a7c3e58bd022f04a1bc` (NZ161)
- Implementation snapshot: `edf868038a2d2a7728160c1ae017ec102aa170cc`
- Worktree: `%USERPROFILE%\Desktop\NAZERA-NZ167`
- Change: extract the exact nine-entry `GROUPS` table and `group(p,m)` mapping into import-pure `model_family.py`; `capacity.py` reexports both; `engine._review_evidence` imports `group` from the pure module.
- Classification, unknown-family fallback, review authority, grants, receipts, dispatch, and `check_latest_classic_review` policy are unchanged. R3-B remains HOLD.
- No provider, native, WSL, WSB, M130, CI, merge, deployment, or `main` action was performed. Learning remains OFF / Restricted Free-only.

## Verification actually performed

- `python -m py_compile model_family.py capacity.py engine.py tests/test_classic_artifact_provenance.py` — PASS.
- Isolated pure classifier harness — PASS: exact nine-group table; both `groq:openai/gpt-oss-120b` and `cloudflare:@cf/openai/gpt-oss-120b` map to `GPT-OSS 120B`; unknown `groq:provider-specific-model` falls back unchanged; `capacity.py` AST reexports exactly `GROUPS` and `group`; imports of `capacity` and ten provider/effect modules were denied.
- Original-oracle preservation check — PASS: all 58 original test method source bodies match NZ161 byte-for-byte; added distinct V10 and V11 methods.
- V06 and V09 original test bodies remain unchanged. V11 explicitly captures V06's cross-provider alias equivalence; the V09 uncertain/newer-unselected hold oracle was not weakened.
- Gitleaks `8.30.1` staged-diff scan — PASS, no leaks found; candidate-history scan over NZ161..`edf868038a2d2a7728160c1ae017ec102aa170cc` — PASS, 1 commit scanned, no leaks found.
- Full suite: `NOT_RUN` pending separately authorized Linux qualification. NZ164 was not relaunched and no NZ164 outcome is claimed. The known Windows `ctypes.dlopen` preflight blocker was not repeated.

## Limits and next acceptance gate

The focused harness establishes only the import boundary and exact pure classification mapping. It does not qualify the complete R3 review flow, Windows runtime, or R3-B historical review design. Next, an authorized Linux qualification must run the full unchanged-plus-added suite against this exact candidate, record all collected outcomes and forbidden-effect oracles, and independently review cross-provider family behavior. Accept only if the suite is fully green with no skips/errors and the existing V06/V09 protections remain intact. Do not infer this acceptance from the focused harness.
