# NZ451 — Slice I1 exact donor-byte integration

**GO_SYNTHETIC_SCOPED_FOR_INDEPENDENT_REVIEW / RAW_LEGACY_FIXTURE_HOLD / NO_ACTIVATION.** 2026-12-27. Learning OFF · Restricted · Free-only · Decision2 OFF.

Operator GO 08:21 (Romania), isolated candidate only. Exact NZ450 inventory commit `818088ba3b0454badf840bd634374941819d5f36`, doc blob `d65d909578fa487d48c9454613305f0ca7332dec`. Base `f535ecdf9f92dab36965cf6942ca76a710a730e5`, tree `8167ab41853c3ac31cb862d36a0739d3e170e635` (255 blobs). Independently recomputed both exact donor compares and recursive nontruncated tree deltas:

- R `f7797aafaee2f2688c69d3d76da83fd2d6abc915`, tree `19f044a4e3b55fef70f7df5ec5bf5d3066b2fb09`, merge base frozen, 6 ahead / 0 behind, 6 A + 2 M.
- K `5ffe064c1d889a43f19e8d807015efe89799a947`, tree `caa2c479c67278158df8d4cb69e33f6b95b901a9`, merge base frozen, 7 ahead / 0 behind, 10 A + 1 M.

Disjoint 19 paths, exactly 16 A + 3 M, no removed paths. Candidate uses the exact donor blobs, not a merge or cherry-pick or edited code. The optional evidence document (this file) is the sole non-donor addition. 252/252 remaining base blobs unchanged. The frozen policy/authority, engine classic context, STOP, existing UI and all other fixtures remain byte-identical; only autonomous_engine.py, research_tools.py and tests/test_nz262_revision.py are modified. No runtime skill loader, prompt injection, additional permission, real inference, learning or deployment. Research metadata remains UNVERIFIED_METADATA; ISA MODEL_ASSUMPTIONS_NOT_MEASURED. NZ267 F01/F02 exact evidence delta included.

| Donor | Status | Path | Verified exact donor Git blob |
|---|---|---|---|
| R | M | `autonomous_engine.py` | `a4eac16372753474e8a87f2f6ef938fbebc764ef` |
| K | A | `docs/research/NZ273-MEMORY-SKILLS-FIT.md` | `9debf41623d1d8fa0dd809639d4b11cd0f709bbd` |
| K | A | `docs/research/NZ275-DEEP-RESEARCH-OPTIMIZATION-FIT.md` | `db4ef241e81fe6bf91d9534cc91adc654ca0bf5f` |
| K | A | `docs/research/NZ289-SKILLS-POC.md` | `e13ecc931091ac04eddbc01b715ce789ca007966` |
| K | A | `docs/research/TECHNOLOGY-WATCH.md` | `5f75eb5d5fe12bba797e9b5f96c8bbc8c8b53243` |
| K | A | `docs/security/nz267-r3b-evidence-delta.md` | `f6bcf268d5afb3fec74f1d4fcf11f20ee30c9511` |
| R | A | `docs/security/NZ446-CROSSREF-METADATA-STATIC-REVIEW.md` | `57cca791d44fdf3785a32ce4bc171a09a0752bff` |
| R | A | `docs/security/NZ447-RESEARCH-REPORT-STATIC-REVIEW.md` | `8f06dc70195dbc80b303db47b42a9e11a7e51db3` |
| R | A | `docs/security/NZ448-ISA-REPORT-STATIC-REVIEW.md` | `8ec6ef0709739a0229642c57418f8705d057cb3c` |
| K | A | `docs/security/NZ449-BUILTIN-SKILL-STATIC-REVIEW.md` | `488ff5a0d02f131516e34c302bdb2fae046a6a55` |
| R | M | `research_tools.py` | `c9c9547b77920ac7e6001852b409f1fac7e72311` |
| K | A | `skill_registry.py` | `4d22ee19018242a54528788886a0673fcab784ba` |
| K | A | `skills_catalog.json` | `6a7592d4259111f3178b975abefb423f5600cab9` |
| R | A | `tests/test_crossref_metadata_evidence.py` | `17c77aeae380caeb28dad647164272f488fec72a` |
| R | A | `tests/test_isa_report_evidence.py` | `6895c2e2d65949f6975d5b1828d100ad7f66afa8` |
| K | M | `tests/test_nz262_revision.py` | `339c83737763787ac0d1e0493bb19435d56a0c09` |
| K | A | `tests/test_nz289_skill_registry_contract.py` | `157c7169aa75eff205fb0907c78eaafeb1ea6982` |
| R | A | `tests/test_research_report_sources.py` | `016c722115c821c8367af09f31054873178b67f1` |
| K | A | `tests/test_skill_registry.py` | `61c868d56a63df0b1b2e31c8e2884ca817cc521e` |

## Actual isolated test evidence (not prior reported results)

Public exact source bytes staged in a private disposable Linux source subset: 92 relevant source/test/data/doc blobs, including all 19 donors, individually verified against Git blob identities before test. Staged dependencies (including historical pairing/STOP and engineering-publication fixture helpers) came from frozen base, not newer heads. After the main campaign, added only exact frozen original UI VM test blob `19c2fe43611c4276ca1705fc367e5beef03d9933` to the **local** stage for separate VM run. All 93 staged source blobs (19 donor + 74 frozen) verified after tests. No staged source edits after test execution. No new test or product file outside the 19 donor paths published.

Linux Python 3.12.16 / SQLite 3.55.0; sanitized env -i, restrictive temporary directory, Restricted session, Python -I -S -B, 60s timeout, CPU50/55s, AS512MiB, file32MiB, umask077. Explicit source-only importer; audit descriptor guard only allows exact staged source/data, trusted stdlib reads and isolated synthetic studio.sqlite/quota.sqlite and bounded fixture IO. Retains dir_fd for relative opens; no writes to ancestors, exact existing directory mkdir returns EEXIST without effect. Guard rejects network/DNS/socket, subprocess, ctypes, exec/fork, credential file/module and outside-stage reads/writes. 14 synthetic negative audit controls per Python campaign (includes credential-source refusal), zero unexpected guard denials in all listed campaigns. Existing mock provider transport, HTTP wire and socketless handler are fixture effects; no actual model, credential registry, API or listener. Raw historic fixture failures were not guard denials.

Command template (each selector in a fresh process):
`env -i PATH=/usr/local/bin:/usr/bin:/bin LC_ALL=C.UTF-8 TMPDIR="$PWD/runs" RSA_DATA="$PWD/runs/bootstrap" NAZERA_SESSION_POLICY=restricted timeout 60s python -I -S -B guard.py <selector>`
Actual interpreter absolute installed cloud CPython runtime; no installation. guard SHA256 `23ab78d30177bea02af3162c5c2f4e67d3be612a0d54cdd0087f4f290cdbbf0a`.

| Selector | Distinct entered IDs | PASS | FAIL | ERROR | SKIP | Exit | Seconds | Transcript SHA256 |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| test_skill_registry.BuiltinSkillsTests | 20 | 20 | 0 | 0 | 0 | 0 | 0.038 | `bb7f53eb60746b5a9675c1cd849d14e105afcfa44c4849c7e271ec5f16dd3cbf` |
| test_nz289_skill_registry_contract.SkillRegistryTests | 10 | 10 | 0 | 0 | 0 | 0 | 0.006 | `25c6fe3d148ec1aadea4d5203d194bb8d922b45c6747e164bc31ffa1ddc7d8f4` |
| test_nz262_revision.Revision (F01/F02 entered and passed) | 18 | 18 | 0 | 0 | 0 | 0 | 5.490 | `7413cd4d16e032d004027cc3cf6c84ab5b184784724942f9594bfb17684b454e` |
| test_nz262_revision_extra.RevisionExtra (frozen) | 4 | 4 | 0 | 0 | 0 | 0 | 1.317 | `29eb54856d777fd684e0229f3499ec0a50f39507ba49522c29a64652db3a43e8` |
| test_crossref_metadata_evidence.MetadataTests | 21 | 21 | 0 | 0 | 0 | 0 | 0.160 | `7389b2976b8ca3fdbc615af019f144e24f538bdc082484710d640f4b7d5a2469` |
| test_crossref_metadata_evidence.FramedDisclosureFixture | 17 | 17 | 0 | 0 | 0 | 0 | 0.732 | `f9e2d737c12f52be81e02122941af90ba3c0dceaeb74f8bfaaa4fdc4c16318af` |
| test_research_report_sources.ResearchReportTests | 21 | 21 | 0 | 0 | 0 | 0 | 1.978 | `2904089ab49c636203a1320e3534d06bbae204ff1c7d131f24047f2e9e33e557` |
| test_isa_report_evidence.ISAReportTests | 19 | 19 | 0 | 0 | 0 | 0 | 2.159 | `5527a37bdf9905fa742992878c183695ec2cf1cff3f982cfe78e4ac40a9632ba` |
| test_crossref_disclosure.DisclosureTests (raw original) | 13 | 8 | 0 | 5 | 0 | 1 | 0.119 | `be4f8287849118a1a97345df7ab5a0531902db9ae37f0edc2081f8a9eab8004d` |
| test_nz119_review_coverage | 26 | 26 | 0 | 0 | 0 | 0 | 1.148 | `421d071eead3939a0905bf0bc05cfc850d5d2edbfe1bb470c31fc365c892c190` |
| test_artifact_provenance | 28 | 28 | 0 | 0 | 0 | 0 | 2.384 | `039e3441954ff72a3004c9970f5e0522437681a60c2f1c5028b728cce47a2b44` |

197 candidate class-qualified method entries, 192 PASS / 0 FAIL / 5 ERROR / 0 SKIP. There are 184 unique method **bodies** (13 historical DisclosureTests bodies are inherited unchanged by the already qualified NZ446 FramedDisclosureFixture; 4 additional E22–E25 methods). Do not count those 13 twice as unique evidence or declare raw suite PASS. All 184 bodies have positive execution in at least one identified fixture variant; 5 raw methods still ERROR. Separately, original frozen NZ262 UI VM PASS (one script, not a Python test count), Node v24.24.0 --permission and exact source file read allowlist, no sockets or browser. Exit 0, transcript `23bfecbf3a590223f1000c4c97e00249ddae983b4e78258bd0bc9a313a8aadc8`.

### Raw baseline and already accepted fixture qualification

Exact separate frozen-base source stage (76 source blobs, individually hash verified; 77 with guard) run the same original unmodified raw disclosure selector with identical guard/environment: **8 PASS / 0 FAIL / 5 ERROR / 0 SKIP**, exit 1, 0.124s. Baseline transcript SHA256 `49da40472cdeb93cd846c832e8080b8dd74c884ef37fcb0753ecb52e4e37160b`. Same exact error IDs and reasons on frozen and integrated:

- H04-05, H04-06, H04-07, H04-09: `security_state_reconciliation_required` (historical fixture workspace path does not bind to its anchored DB).
- H04-10: `AttributeError: module 'engine' has no attribute '_revision_edge'` (obsolete stub).

NZ446 already supplied explicit anchored workspace, exact actual extracted _revision_edge and framed mock HTTP response in FramedDisclosureFixture. Its unchanged inherited original methods all passed in the separate 17-method campaign, including the 5 raw errors; the four new anchored methods also passed. No oracle rewrite, favorable stub, guard relaxation or original file edit. Raw H04 deficiency remains documented, no product defect inferred from identical baseline errors, no claim of unqualified raw acceptance.

### Source integrity

Main manifest (92 staged exact Git blobs + guard), pre/post 93/93 identical: `23794e7f19cde453e37d659de51925c7fdf3126113c0655962b9553d8a1978eb`.
VM supplemental manifest pre/post 94/94 identical: `b79230049ab86234509ffa288beb38e6884af4c2ae5a855a63a43faa58720e3c`.
Baseline manifest 77/77 identical: `e7c09cbb4dfd73564bf6d998d698f4796a6abccad9ff06ae33881fe827dfefae`.
No source change after tests. Peak observed RSS across candidate Python groups 44,948 KiB. No combined historical sum asserted. Unchanged frozen security_control.py, security_state.py, execution_authority.py, restricted_policy.py, stop_signal.py, engine.py and static UI by complete recursive tree parity.

**Disposition:** I1 exact isolated candidate is eligible for independent scoped review, with raw fixture HOLD retained. Does not authorize I2, actual launch, real provider credentials, physical/native/antirollback, deployment, merge or CI. No runtime activation. `[skip ci]`.
