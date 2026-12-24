# NZ257 — bounded R3-B G0→G1: fresh-grant representability blocker

**HOLD_R3B_FRESH_GRANT_CONTRACT / DIAGNOSTIC_SYNTHETIC_PASS / NO_IMPLEMENTATION.**

Exact cumulative base 568ed43b3a464faace97d6b0b343ca7eca6a6f24, tree 1d819e74ed9593ed4820412d2d6ab4d2ddd7bd91; design donor
16990f855e195d4c016df26e1d0d9b188a49a77e. Both design documents copied
byte-for-byte as Git blobs (NZ245 20e45433bea7bc0ee9b5de2dcaed30b1c8f9d261,
NZ248 878421dd8259da11ec442fee7933e22f485e08d4).
No product delta, no migration, no edge created, no revision endpoint.
Candidate branch candidate/nz257-r3b-single-generation. This is the explicitly permitted precise HOLD
when no safe fresh grant can be represented. Avoid irreversible partial
preparation invalidating G0 but leaving G1 with no authorized start.

## Reachable blocking dependency (confirmed on cumulative source)

1. security_control.py:250–266: grants.mission is the sole primary key;
   executions.mission REFERENCES grants(mission). No grant identity or
   generation dimension on execution, reservation or grant. A qualified G0
   target/reviewer already necessarily has this exact grant row. 591–613:
   register_grant explicitly rejects any existing row for that mission,
   including revoked rows. This is correct for v1; not a new vulnerability.
2. engine.py:898–914 → save(admit=True) at 33–38 →
   execution_authority.py:477–498 claim_classic: if security_granted true,
   grant_exists only checks the existing grant's policy/revocation
   (security_control.py:548–556), then activity is acquired. No fresh grant
   or approval identity is recorded. Setting the flag false instead calls
   register_grant and returns grant_exists. Clearing the checkpoint flag
   or changing its deadline cannot create independent authority. A historic
   grant can't be refreshed by a new explicit start under this contract.
3. Revocation (security_control.py:926–933) retains the row and prior
   executions, so true flag gives grant_unavailable, false gives grant_exists.
   interrupt_mission (889–894) conserves charges and uncertainty. Operator
   configuration (execution_authority.py:676–716,753–765) uses an independent
   operator:<uuid> grant with empty capabilities/routes and zero model calls;
   no authority transferable to the existing classic mission.
4. Requests (execution_authority.py:84+,559+) identify the original mission.
   security_control.py:700–743 reads grant by request.mission_id and aggregates
   prior reservations by mission; reserve (757–775), dispatch (777–794) and
   check_running (796–810) use that same identity, including later effects
   (812+). Re-keying a grant, creating another mission or changing an old
   row would change historical binding and/or accounting at the actual
   effect boundary. A separate revision edge alone cannot solve it.
5. The existing authenticated HTTP handler app.py:665–667 only routes
   start/retry to existing engine.start. A new endpoint carrying approval
   cannot establish a second actual grant merely by accepting a request.
   Do not add a route that purports to authorize G1 but falls back to G0.

Independent blockers to any partial G1 activation are also explicit in
NZ248: bind_classic_leaf rewrites historical superseded at security_control.py
1051–1070; strict v1 validators/check_latest_classic_review/select at
1090–1150 require a real new contract. engine.py:928 allocates a new attempt
on dispatch; current snapshots 535–559 lack an anchored generation to veto
a restored G0 checkpoint. security_state.py:33–67 currently anchors exact
base and optional CLE tables, not missions. Implementing only the edge or
only a DTO/route would not meet these invariants. No such partial change is
published. Physical marker-before-DB commit is not cross-file atomic.

## Required narrow design decision before implementation

Authorize and review an explicit immutable **generation-scoped execution
grant identity** distinct from mission identity (and a one-use trusted
operator approval issuance contract). It must coexist with original
G0 grant/receipts unchanged and identify the fresh grant in every G1 lease,
reservation, dispatch, child/effect recheck, cancellation and accounting
lookup, while keeping per-mission aggregate budget/charges and CLE limits,
policy, deadline, STOP and global activity. Decide how grant issuance is
anchored, how exact existing v1 lookups remain compatible, and how generation
identity participates in request binding/revocation. Alternatively, explicitly
change the requirement for a fresh grant after independent review; this worker
does NOT authorize that. No DELETE/UPDATE/REPLACE of old grant, no reuse of
historical operator grant, no new mission masquerading as G1, no reset, no
arbitrary body grant. Do not prepare/revoke G0 live applicability until
this admission prerequisite is implementable and independently reviewed.

Then implement the two exact donor contracts: append-only optional table,
strict v2 source/pending/terminal shape, root prompt binding, no historical
receipt mutation, G0 rejection across all current consumers, preallocated
G1 attempts and fresh independent review. W01–W14/S01–05/G01–07/A01–02/L01,
restore, mixed schema, G1 crash/STOP, live projection and generation tests
remain **NOT_RUN**, not invented passes. R3-B, broader DAG, native and
physical STOP persistence remain HOLD.

## Actual scoped diagnostic

Linux cloud Python 3.13.5, 16 input source/test blobs verified against the
exact base, compile of all staged Python and selector. One campaign, six
distinct bodies entered once, 6/6 PASS, 18.808s, exit 0. Four new diagnostics
use unchanged R3-A fixture's genuine anchored SQLite, selected G0 work and
independent REVISE reviewer receipts/artifact bytes, actual claim and operator
configuration functions. Only provider effects are inert. No G1 execution:
F01 explicitly opens real admission txn, shows unchanged old grant and same
deadline with existing activity acquisition, then rolls back before activation;
F02 both actual claim with flag false and trusted register deny duplicate;
F03 revoke then both claim paths denied, old receipts intact;
F04 actual operator configuration issues separate empty grant and releases
owner, not a new grant for original mission. For each, persistent checkpoint,
all two historical receipts and original grant (or explicitly revoked grant),
and one fixture reviewer mock invocation verified unchanged. Original V01
PASS and V02 REVISE read-only methods reused unchanged. No historical
qualification sums. No product file changed; Q04/C3/H03/R3-A unchanged,
unrelated suites not rerun. No network/credential/provider/native/Codex/PC/
CI/M130/main/merge/deployment. 13 expected independent guard negatives,
0 forbidden audit attempts during tests, private TMPDIR empty, 18/18 SHA256
pre/post identical. Original NZ214 guard unchanged except selector/profile,
count and removal of irrelevant INT04 output assertion (diff below).
No retry or post-test modification to tested inputs.

Invocation: from staged source cwd, env -i PATH=/usr/bin:/bin LC_ALL=C.UTF-8
HOME=<private> TMPDIR=<private> NAZERA_SESSION_POLICY=restricted
/usr/bin/python3 -I -S -B <guard.py>. Exact manifest (pre/post SHA256) and
selector diff follow. Raw source bytes locally checked with Git blob hashing.

### Actual output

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
COLLECTED 6
test_f01_existing_grant_is_reused_not_fresh (test_nz257_fresh_grant_blocker.FreshGrantBlocker.test_f01_existing_grant_is_reused_not_fresh) ... ok
ORACLE test_f01_existing_grant_is_reused_not_fresh PASS entered 1 denied 0 relative_write 3
test_f02_fresh_registration_same_mission_is_denied (test_nz257_fresh_grant_blocker.FreshGrantBlocker.test_f02_fresh_registration_same_mission_is_denied) ... ok
ORACLE test_f02_fresh_registration_same_mission_is_denied PASS entered 1 denied 0 relative_write 3
test_f03_revocation_is_not_a_fresh_grant_mechanism (test_nz257_fresh_grant_blocker.FreshGrantBlocker.test_f03_revocation_is_not_a_fresh_grant_mechanism) ... ok
ORACLE test_f03_revocation_is_not_a_fresh_grant_mechanism PASS entered 1 denied 0 relative_write 3
test_f04_operator_configuration_does_not_issue_mission_grant (test_nz257_fresh_grant_blocker.FreshGrantBlocker.test_f04_operator_configuration_does_not_issue_mission_grant) ... ok
ORACLE test_f04_operator_configuration_does_not_issue_mission_grant PASS entered 1 denied 0 relative_write 3
test_v01_pass_real_flow (test_classic_artifact_provenance.ClassicProvenance.test_v01_pass_real_flow) ... ok
ORACLE test_v01_pass_real_flow PASS entered 1 denied 0 relative_write 3
test_v02_revise_read_only (test_classic_artifact_provenance.ClassicProvenance.test_v02_revise_read_only) ... ok
ORACLE test_v02_revise_read_only PASS entered 1 denied 0 relative_write 3

----------------------------------------------------------------------
Ran 6 tests in 18.808s

OK
METHODS 6 PASS 6 FAIL 0 ERROR 0 SKIP 0
BODIES_ENTERED 6 ['test_f01_existing_grant_is_reused_not_fresh', 'test_f02_fresh_registration_same_mission_is_denied', 'test_f03_revocation_is_not_a_fresh_grant_mechanism', 'test_f04_operator_configuration_does_not_issue_mission_grant', 'test_v01_pass_real_flow', 'test_v02_revise_read_only']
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
source/profile_guard.py: OK
source/restricted_policy.py: OK
source/safe_artifacts.py: OK
source/secure_http.py: OK
source/security_control.py: OK
source/security_state.py: OK
source/stop_signal.py: OK
source/storage_paths.py: OK
source/tests/nz214_int_campaign.py: OK
source/tests/test_classic_artifact_provenance.py: OK
source/tests/test_nz257_fresh_grant_blocker.py: OK
guard.py: OK
3907d2737dc9ce60599b9afc3c462576fa2b862577a842df26f9458d10330720  campaign.log
```

### Manifest and selector delta

```diff
cdb3e9f6fa9606bf286f63ae7efd16914bd0eae37f2241809ac58421bb9b13d2  source/cle_budget.py
d93e8c900ac1ac44ae4a8ed1affb24201f96b13b50c01f867cd76254cb136c54  source/engine.py
db15efbe72db935b171c8f43d2acb887dbd6b59e797ba14744f7ae8de8b7fa1b  source/execution_authority.py
383581317a35092e637cc3411d47fd892d96e4f78dcc3f9e13412e44500a8474  source/gemini_api.py
bc541f1010502e1a04fd625f0cf18572b15e2ba5c5e442219f0742dafa87cc46  source/identity.py
3ed32ae5eb84b6d775156d7ac2c4f2860bd6d9bd3787c0e69427dd06dba17c1a  source/model_family.py
c3dc211a1c11945a90fd6b66404a9d7a13c438a8a2a626cbb9bc4622e1729b5e  source/profile_guard.py
95eb51eed80f45a75366c8167a248ce6265b437e88e7f778930784c01d85e6e3  source/restricted_policy.py
bb7476c14c480d2ecc26483ddbebef81d9fd52e202bace66cf46eebd67cf968e  source/safe_artifacts.py
f90506262849ab034a79865ceef1704a750dddb4bdee69f549626a7241bf0608  source/secure_http.py
5ddbd139deee0669dab0a9f66c38046b5f2a5bf7b8d399471bcdf716b99e3411  source/security_control.py
f23ed0bfcfc6a00e1c05abcd16f7c7414b95151d0386d8a5799b53c337ecd299  source/security_state.py
e38d2d286f2072bf2f259a377040135ae4128a148133d7edae6fc9b93dc7914b  source/stop_signal.py
b5493d64c0763b064b46a7bdcd4a85cb823f000b19fdbaead214b3b3d8f75741  source/storage_paths.py
4aac65a195a5a57b574ae0ca30bf85570efaf66587efe6857cf485438a8eb503  source/tests/nz214_int_campaign.py
e21599174f642a9c2577bf6bd981ed808490cd990ea16c0239383bc3acf8d74a  source/tests/test_classic_artifact_provenance.py
d80ee446f4953fa790b14366d69f76a85f9c2fce53f1a6c08ed944875352ede5  source/tests/test_nz257_fresh_grant_blocker.py
2441c6c548d2c415fe192075578271fe1fc054a3a5075de30722385091cdc601  guard.py
--- source/tests/nz214_int_campaign.py	2026-12-24 02:27:12.380663300 +0200
+++ guard.py	2026-12-24 02:27:13.016798557 +0200
@@ -338,13 +338,14 @@
     raise
 blocked.clear()
 current="import_and_collect"
-import test_hardening_integration as test
+import test_nz257_fresh_grant_blocker as test
+from test_classic_artifact_provenance import ClassicProvenance
 entered=[]
 
 
 def profile(frame,event,arg):
-    if (event=="call" and frame.f_code.co_filename==str(work/"tests/test_hardening_integration.py")
-            and frame.f_code.co_name.startswith("test_int")):
+    if (event=="call" and (frame.f_code.co_filename==str(work/"tests/test_nz257_fresh_grant_blocker.py") and frame.f_code.co_name.startswith("test_f")
+                 or frame.f_code.co_filename==str(work/"tests/test_classic_artifact_provenance.py") and frame.f_code.co_name in ("test_v01_pass_real_flow","test_v02_revise_read_only"))):
         entered.append(frame.f_code.co_name)
 
 
@@ -366,10 +367,10 @@
         super().stopTest(test)
 
 
-suite=unittest.defaultTestLoader.loadTestsFromTestCase(test.HardeningIntegration)
+suite=unittest.TestSuite([unittest.defaultTestLoader.loadTestsFromTestCase(test.FreshGrantBlocker),ClassicProvenance('test_v01_pass_real_flow'),ClassicProvenance('test_v02_revise_read_only')])
 print("PYTHON",sys.version.replace("\n"," "),flush=True)
 print("COLLECTED",suite.countTestCases(),flush=True)
-if suite.countTestCases()!=7 or blocked:
+if suite.countTestCases()!=6 or blocked:
     raise SystemExit("pre-campaign collection/guard mismatch")
 sys.setprofile(profile)
 try:
@@ -383,8 +384,6 @@
 print("FORBIDDEN_AUDIT_ATTEMPTS",len(blocked),blocked)
 print("EXACT_CALL_CONTEXT_CLEARED",permit.get() is None)
 print("PRIVATE_TMP_REMAINING",len(list(private.iterdir())))
-print("INT04_CALLBACK_ONCE_ORIGINAL_ASSERTION",
-      "PASS" if result.wasSuccessful() and not blocked and entered.count("test_int04_stop_in_callback")==1 else "NOT_QUALIFIED")
-raise SystemExit(0 if result.wasSuccessful() and len(entered)==7 and len(set(entered))==7
+raise SystemExit(0 if result.wasSuccessful() and len(entered)==6 and len(set(entered))==6
                  and not blocked and not result.skipped and permit.get() is None
                  and not list(private.iterdir()) else 1)
```

**Conclusion:** the new diagnostic suite passes because it proves the
blocker, NOT because R3-B or G1 is implemented. No operational authority,
no automatic dispatch, revision, or replay. Cumulative baseline remains
unchanged. Learning OFF · Restricted · Free-only.
