# NZ261 — B+ Revision Lineage: approved semantics and pre-activation boundary

**HOLD_BPLUS_APPROVED_FAMILY_EVIDENCE / CORE_DISTINCT_GRANT_DIAGNOSTIC_PASS /
NO_PRODUCT_IMPLEMENTATION.**

Operator decision 24 December 10:47 EET: B+ approved; one logical displayed task,
historical M0 REVISE, actual separate M1 mission/grant and versions; M1 only
current independent PASS or HOLD. This supersedes NZ245/NZ248 same-mission
in-place generation semantics; it does not waive the preservation,
lineage/accounting or independence invariants in those documents.
Exact cumulative base 568ed43b3a464faace97d6b0b343ca7eca6a6f24, tree 1d819e74ed9593ed4820412d2d6ab4d2ddd7bd91.
Exact design donor bee972ef57325074c85cf5a841d4cfeb24dc9fec. Four design references copied byte-for-byte:
- docs/security/nz245-r3b-storage-boundary.md : 20e45433bea7bc0ee9b5de2dcaed30b1c8f9d261
- docs/security/nz248-r3b-generation-contract.md : 878421dd8259da11ec442fee7933e22f485e08d4
- docs/security/nz258-r3b-successor-proposal.md : 2912e4714bc7ccb0dc041b68ac61532bcf5b5579
- docs/security/nz259-r3b-accounting-constraints.md : dbf382ea97104fd57972166aa9b31a07df555054
Only these references, the new diagnostic test and this report. No product file,
authority schema, public route, UI or storage mutation implementation.
No revision preparation or G1 start. The user expressly requires HOLD if no
eligible independent routes, rather than weakening checks.

## 1. Distinct actual grant is now representable (NZ257 blocker resolved in design)

D03 real anchored temporary studio.sqlite, actual SecurityControl grant,
acquire, reserve, dispatch (ledger transition only), finalize, cancel, release
and revoke. M0 3 actual reservations (succeeded, failed, revoked), totals
(3 actions, 3 calls, 30 tokens, 60 reserved seconds); old legacy non-revoked
count is 2. Original cap (5,5,50,100), residual (2,2,20,40).
Distinct M1 grant with unchanged original deadline registered in same actual
anchored transaction as M1 activity acquisition. Existing M0 execution rows
and revoked grant verified exact after commit; repeated M1 registration denies
grant_exists. This is diagnostic only: no mission checkpoint, revision edge,
T1/T2 user route, execution callback or provider admission was created.
Do not infer that the old same-ID NZ257 constraint blocks B+ itself.

## 2. Concrete no-positive-route gate on approved family evidence

The narrow provider change is authorized, but the positive set of **approved
independent model families** must be evidenced before declaring a qualifying
M1. The M0 target's result and the M0 reviewer's REVISE feedback are the two
historical producers relevant to the successor's revised prompt. The new
reviewer must be independent of both and of the new work producer, rather
than an alias of the previous reviewer grading its own historical feedback.

- model_family.py:7–19: the explicitly approved alias equivalence table maps
  only two families with model names that pass the existing Gemini catalog
  route filter: Gemma 4 31B (gemma-4-31b-it) and Gemma 4 26B A4B
  (gemma-4-26b-a4b-it). The rest are non-Gemini/Gemma provider model names
  excluded by model_registry.py:24–35, which requires models/<bounded simple
  name>, gemini-/gemma- prefix, generateContent and no specialized family.
  D02 enumerates the optimistic intersection using the actual normalize()
  and exact GROUPS (even permitting all these catalog candidates without
  assuming real account eligibility): two independent labels, zero tuples
  of M0 work/review and M1 work/review satisfying independence from all
  relevant historical producers. No current grant/registry can enlarge
  that explicitly mapped set without additional family evidence. The
  built-in quotas.py:15 CONFIRMED default contains only one of the two
  explicit mappings; default membership is not verified physical free access.
- model_family.py:19 returns provider:model for every unmapped model.
  model_registry.normalize :24–35 records name, version and capabilities,
  not an approved underlying family. D01 demonstrates real normalize() marks
  gemini-2.5-flash, gemini-2.5-flash-lite, gemini-4-hydrogen as catalog
  candidates, and group() invents no equivalences for them (distinct
  fallback labels). Such distinct labels are existing accepted *v1 routing
  policy* but not positive evidence of independent approved families for the
  stricter historical B+ check. We do not assert these real models are the
  same family; actual family, present installed account routes and billing
  are UNKNOWN. No actual provider call or credential access is allowed.
- engine.py:361–368 filters a review's model labels by immediate dependency
  actual_model and calls gemini_api.routed; 803–835 checks actual delegate
  route, current source fragments and existing family group. The existing
  route check is local to current live DAG, not to M0 historical feedback.
  gemini_api.py:115–132 current adapter checks FREE, ENABLED, catalog policy
  and reserves before effect; 169–185 selects order[0] and no hidden retry.
  Neither route selector nor adapter provides additional approved family
  evidence. Cannot use arbitrary different model IDs, an HTTP body,
  self-asserted family, fallback label or a local/external route as a third
  approved family merely to make B+ tests pass. No waiver of existing v1
  independence; ordinary R3-A remains unchanged and V01/V02 pass.

**Precise scope of HOLD:** This is the strict interpretation of the new
requirement that the reviewer be independent of new and relevant historical
producers, with the REVISE feedback treated as relevant historical material.
The current table/catalog cannot qualify a third explicit family on the
authorized provider boundary. It is not a claim that no third real Gemini
family exists, nor that B+ can never be implemented. The exact operand
identities of any future actual grant are not available in this mandate.
If Project Control intends v1 provider:model fallback labels to count as
approved independence for B+, or only the historical work producer (not
feedback producer) to count, that is an explicit clarification/relaxation
of the narrower check and must be decided, not inferred here.

**Smallest unblock:** supply independently approved exact route→family
identities for an eligible Gemini-only pool including a reviewer family
distinct from both relevant historical producers and new work, and approve
the narrow extension to the existing model_family.py table (outside current
authorized delta). Eligibility for actual M0/M1 still requires intersection
with existing grant, current enabled/free/candidate/nonalias route policy and
bounded quotas. No credential/provider access or account change requested.
Then implement B+ end-to-end including negative route cases. The new
approval is not itself a provider grant or a system feature expansion.

## 3. Accounting constraints independently established, not fixed by relabelling

- D04 on actual anchored ledger: ordinary grant seconds=30 permits two
  unused 20-second reservations; sum=40. security_control.py:706–710 uses
  seconds per-operation and deadline; :725–742 excludes revoked from legacy
  dimensional counts. Exactly as NZ259 explained. B+ must check cumulative
  ALL M0+M1 rows, not modify ordinary semantics; no reset, observed-only
  credit or second subtraction.
- D05 actual anchored quota.sqlite, real quotas.reserve, reserve_external_mission,
  connection and reservation_matches. Synthetic clock advances 61s per old
  model call. M0 registers 8 premium calls + 1 external call; shared cap9
  and premium8 deny further M0 calls. Identical ordinary M1 reservation
  succeeds, actual shared M0+M1 total10, premium total9 links10. This is
  correct ordinary unrelated-mission behavior, not a demonstrated existing
  v1 security bypass. It proves M1 needs the special lineage-aware counter
  at actual quota commit. quotas.py:98–104,112–133 uses per mission count
  and premium filter; preserve real row attribution, global RPM/TPM/RPD and
  cooldown. execution_authority.py:230–258 and 260–275 requires quota
  reservation match at record and transport; lineage resolution needs
  trusted host-side validation before taking quota lock/transaction and
  revalidation at effect under LAUNCH_GATE, never acquire host writer under
  quota writer or accept caller-supplied IDs/cap. No new quota/host distributed
  transaction claim. Existing CLE envelope/charges unchanged. Diagnostic
  counter reset is NOT a candidate accounting pass.

## 4. No partial unsafe preparation

Do not publish an active T1 that permanently revokes M0 or a T2 that appears
to authorize but lacks verifiable eligible independent route selection.
Consequently no optional edge table, lineage identity, new HTTP action,
UI card or v2 receipt implementation was made. This preserves current
H03/C3/Q04/R3-A/legacy bytes. Once the route gate is resolved, implement
the approved B+ single-successor contract atomically, no in-place G1:
T1 operator_configuration -> LAUNCH_GATE -> engine.LOCK -> validated
BEGIN IMMEDIATE: strict append-only edge + M0 revoke + inactive M1 exact
checkpoint, no M1 grant; T2 separate explicit approval with free slot under
LAUNCH_GATE -> engine.LOCK -> anchored writer: exact edge/plan/deadline,
residual ALL reservations and intersected routes, one-use grant+slot+checkpoint,
ordinary successor start/retry/resume denied; strict v2 root and feedback DATA
binding, successor attempts fixed, guard all current reads and projections,
historical M0 bytes evidence only. Two distinct actual mission IDs, no display
ID as capability, no recursion. Verify all authorized affected source paths
and test B01–B18, B08A-D/B09A-C/B17A-D/STOP/REC, quota/UI/approval/legacy.
These new B+ qualification cases are NOT_RUN, not counted as passed below.
No physical marker+DB atomicity guarantee. Feature freeze after R3-B
acceptance remains pending.

## 5. Scope and actual diagnostic qualification

Linux private cloud Python 3.13.5 -I -S -B, single campaign.
18 exact staged source/test Git blobs verified + new focused test and
selector, compile preflight passed. Existing NZ214 strict audit/descriptor
guard unchanged except selector and irrelevant INT04 output assertion;
no actual provider/socket/credentials/native/PC/Codex/CI/M130/main/merge/deploy.
5 new diagnostics + exact V01/V02 historical bodies = 7/7 entered once PASS,
7.677s, exit0, no failure/error/skip. 20/20 SHA256 identical pre/post,
13 expected negative guard controls, zero forbidden audit attempts during
campaign, private fixture directory empty. Original V01/V02 real anchored
classic fixture mock adapter only, no historical rerun claims. D03 no G1
callback, checkpoint or work product; D04/D05 actual private reservations
without transport. No retries or source edits after test.

Invocation: cwd exact source, env -i PATH=/usr/bin:/bin LC_ALL=C.UTF-8
HOME=<private> TMPDIR=<private> NAZERA_SESSION_POLICY=restricted
/usr/bin/python3 -I -S -B <guard.py>. Exact manifest and selector diff follow.

### Actual transcript
```text
POSITIVE_PASS real descriptor open/exclusive/link/replace/unlink
NEGATIVE_PASS exterior descriptor exterior_dir_fd
NEGATIVE_PASS closed descriptor invalid_dir_fd
NEGATIVE_PASS traversal unsafe_component
NEGATIVE_PASS multi-component unsafe_component
NEGATIVE_PASS symlink symlink_leaf
NEGATIVE_PASS contextless relative write unbound_relative_open
NEGATIVE_PASS exterior rename exterior_namespace
NEGATIVE_PASS exterior link exterior_namespace
NEGATIVE_PASS exterior cleanup exterior_namespace
NEGATIVE_PASS synthetic socket audit socket.connect
NEGATIVE_PASS synthetic subprocess audit subprocess.Popen
NEGATIVE_PASS synthetic credential audit credential_path
NEGATIVE_PASS synthetic exterior sqlite audit sqlite_exterior
PREFLIGHT_EXPECTED_DENIALS 13 [('preflight', 'exterior_dir_fd'), ('preflight', 'invalid_dir_fd'), ('preflight', 'unsafe_component'), ('preflight', 'unsafe_component'), ('preflight', 'symlink_leaf'), ('preflight', 'unbound_relative_open'), ('preflight', 'exterior_namespace'), ('preflight', 'exterior_namespace'), ('preflight', 'exterior_namespace'), ('preflight', 'socket.connect'), ('preflight', 'subprocess.Popen'), ('preflight', 'credential_path'), ('preflight', 'sqlite_exterior')]
PYTHON 3.13.5 (main, Aug 10 2026, 12:06:59) [GCC 14.2.0]
COLLECTED 7
test_d01_catalog_does_not_establish_an_approved_family (test_nz261_successor_boundaries.SuccessorBoundaryDiagnostics.test_d01_catalog_does_not_establish_an_approved_family) ... ok
ORACLE test_d01_catalog_does_not_establish_an_approved_family PASS entered 1 denied 0 relative_write 0
test_d02_no_third_explicit_gemini_family_for_historical_pair (test_nz261_successor_boundaries.SuccessorBoundaryDiagnostics.test_d02_no_third_explicit_gemini_family_for_historical_pair) ... ok
ORACLE test_d02_no_third_explicit_gemini_family_for_historical_pair PASS entered 1 denied 0 relative_write 0
test_d03_distinct_grant_representable_with_conservative_residual (test_nz261_successor_boundaries.SuccessorBoundaryDiagnostics.test_d03_distinct_grant_representable_with_conservative_residual) ... ok
ORACLE test_d03_distinct_grant_representable_with_conservative_residual PASS entered 1 denied 0 relative_write 0
test_d04_legacy_seconds_are_not_a_successor_cumulative_limit (test_nz261_successor_boundaries.SuccessorBoundaryDiagnostics.test_d04_legacy_seconds_are_not_a_successor_cumulative_limit) ... ok
ORACLE test_d04_legacy_seconds_are_not_a_successor_cumulative_limit PASS entered 1 denied 0 relative_write 0
test_d05_distinct_quota_mission_id_resets_shared_and_premium_counters (test_nz261_successor_boundaries.SuccessorBoundaryDiagnostics.test_d05_distinct_quota_mission_id_resets_shared_and_premium_counters) ... ok
ORACLE test_d05_distinct_quota_mission_id_resets_shared_and_premium_counters PASS entered 1 denied 0 relative_write 0
test_v01_pass_real_flow (test_classic_artifact_provenance.ClassicProvenance.test_v01_pass_real_flow) ... ok
ORACLE test_v01_pass_real_flow PASS entered 1 denied 0 relative_write 3
test_v02_revise_read_only (test_classic_artifact_provenance.ClassicProvenance.test_v02_revise_read_only) ... ok
ORACLE test_v02_revise_read_only PASS entered 1 denied 0 relative_write 3

----------------------------------------------------------------------
Ran 7 tests in 7.677s

OK
METHODS 7 PASS 7 FAIL 0 ERROR 0 SKIP 0
BODIES_ENTERED 7 ['test_d01_catalog_does_not_establish_an_approved_family', 'test_d02_no_third_explicit_gemini_family_for_historical_pair', 'test_d03_distinct_grant_representable_with_conservative_residual', 'test_d04_legacy_seconds_are_not_a_successor_cumulative_limit', 'test_d05_distinct_quota_mission_id_resets_shared_and_premium_counters', 'test_v01_pass_real_flow', 'test_v02_revise_read_only']
FORBIDDEN_AUDIT_ATTEMPTS 0 []
EXACT_CALL_CONTEXT_CLEARED True
PRIVATE_TMP_REMAINING 0
CAMPAIGN_EXIT 0
source/cle_budget.py: OK
source/engine.py: OK
source/execution_authority.py: OK
source/gemini_api.py: OK
source/identity.py: OK
source/model_family.py: OK
source/model_registry.py: OK
source/profile_guard.py: OK
source/quotas.py: OK
source/restricted_policy.py: OK
source/safe_artifacts.py: OK
source/secure_http.py: OK
source/security_control.py: OK
source/security_state.py: OK
source/stop_signal.py: OK
source/storage_paths.py: OK
source/tests/nz214_int_campaign.py: OK
source/tests/test_classic_artifact_provenance.py: OK
source/tests/test_nz261_successor_boundaries.py: OK
guard.py: OK
1aaf2569725cddcc76f517dc448f1ce1601cb50ac438a77f9615fe591f7cb60e  campaign.log
```

### Manifest and selector delta
```diff
cdb3e9f6fa9606bf286f63ae7efd16914bd0eae37f2241809ac58421bb9b13d2  source/cle_budget.py
d93e8c900ac1ac44ae4a8ed1affb24201f96b13b50c01f867cd76254cb136c54  source/engine.py
db15efbe72db935b171c8f43d2acb887dbd6b59e797ba14744f7ae8de8b7fa1b  source/execution_authority.py
383581317a35092e637cc3411d47fd892d96e4f78dcc3f9e13412e44500a8474  source/gemini_api.py
bc541f1010502e1a04fd625f0cf18572b15e2ba5c5e442219f0742dafa87cc46  source/identity.py
3ed32ae5eb84b6d775156d7ac2c4f2860bd6d9bd3787c0e69427dd06dba17c1a  source/model_family.py
57c6ebe4847f38ed3772943326da80bdf302e4d65168d2567ef1e5cf9ee0dbb9  source/model_registry.py
c3dc211a1c11945a90fd6b66404a9d7a13c438a8a2a626cbb9bc4622e1729b5e  source/profile_guard.py
7529940ab4593e86047f1173692f41763bd5bea1d1c9ada645603df86b7ac131  source/quotas.py
95eb51eed80f45a75366c8167a248ce6265b437e88e7f778930784c01d85e6e3  source/restricted_policy.py
bb7476c14c480d2ecc26483ddbebef81d9fd52e202bace66cf46eebd67cf968e  source/safe_artifacts.py
f90506262849ab034a79865ceef1704a750dddb4bdee69f549626a7241bf0608  source/secure_http.py
5ddbd139deee0669dab0a9f66c38046b5f2a5bf7b8d399471bcdf716b99e3411  source/security_control.py
f23ed0bfcfc6a00e1c05abcd16f7c7414b95151d0386d8a5799b53c337ecd299  source/security_state.py
e38d2d286f2072bf2f259a377040135ae4128a148133d7edae6fc9b93dc7914b  source/stop_signal.py
b5493d64c0763b064b46a7bdcd4a85cb823f000b19fdbaead214b3b3d8f75741  source/storage_paths.py
4aac65a195a5a57b574ae0ca30bf85570efaf66587efe6857cf485438a8eb503  source/tests/nz214_int_campaign.py
e21599174f642a9c2577bf6bd981ed808490cd990ea16c0239383bc3acf8d74a  source/tests/test_classic_artifact_provenance.py
9cf8f3f1e7cadabd9e24ee8484330f7948f4c5c8f957b9b9337c1923805d8c0b  source/tests/test_nz261_successor_boundaries.py
6fee224b839ad0f171bcb178aeda5cbed028c8ba208f9bcdc1a9ecd729630c52  guard.py
--- source/tests/nz214_int_campaign.py	2026-12-24 10:52:06.732813748 +0200
+++ guard.py	2026-12-24 10:52:07.287018181 +0200
@@ -338,13 +338,14 @@
     raise
 blocked.clear()
 current="import_and_collect"
-import test_hardening_integration as test
+import test_nz261_successor_boundaries as test
+from test_classic_artifact_provenance import ClassicProvenance
 entered=[]
 
 
 def profile(frame,event,arg):
-    if (event=="call" and frame.f_code.co_filename==str(work/"tests/test_hardening_integration.py")
-            and frame.f_code.co_name.startswith("test_int")):
+    if (event=="call" and (frame.f_code.co_filename==str(work/"tests/test_nz261_successor_boundaries.py") and frame.f_code.co_name.startswith("test_d")
+                 or frame.f_code.co_filename==str(work/"tests/test_classic_artifact_provenance.py") and frame.f_code.co_name in ("test_v01_pass_real_flow","test_v02_revise_read_only"))):
         entered.append(frame.f_code.co_name)
 
 
@@ -366,7 +367,7 @@
         super().stopTest(test)
 
 
-suite=unittest.defaultTestLoader.loadTestsFromTestCase(test.HardeningIntegration)
+suite=unittest.TestSuite([unittest.defaultTestLoader.loadTestsFromTestCase(test.SuccessorBoundaryDiagnostics),ClassicProvenance('test_v01_pass_real_flow'),ClassicProvenance('test_v02_revise_read_only')])
 print("PYTHON",sys.version.replace("\n"," "),flush=True)
 print("COLLECTED",suite.countTestCases(),flush=True)
 if suite.countTestCases()!=7 or blocked:
@@ -383,8 +384,6 @@
 print("FORBIDDEN_AUDIT_ATTEMPTS",len(blocked),blocked)
 print("EXACT_CALL_CONTEXT_CLEARED",permit.get() is None)
 print("PRIVATE_TMP_REMAINING",len(list(private.iterdir())))
-print("INT04_CALLBACK_ONCE_ORIGINAL_ASSERTION",
-      "PASS" if result.wasSuccessful() and not blocked and entered.count("test_int04_stop_in_callback")==1 else "NOT_QUALIFIED")
 raise SystemExit(0 if result.wasSuccessful() and len(entered)==7 and len(set(entered))==7
                  and not blocked and not result.skipped and permit.get() is None
                  and not list(private.iterdir()) else 1)
```

**Conclusion:** B+ distinct-grant representability confirmed; the
stricter new approved-family gate has no positive supported tuple in the
exact known map. Candidate diagnostic only, not implementation acceptance.
No automatic dispatch/revision/replay. Learning OFF · Restricted · Free-only.
