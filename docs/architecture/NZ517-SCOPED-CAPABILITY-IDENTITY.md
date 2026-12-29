# NZ517 — Fresh scoped capability identity (SOFTWARE only)

**DESIGN ONLY | PLANNED NOT_RUN.** Exact base
`27d516ca15042313b9a77964a1cb6f32f156d26f`.
Learning OFF · Restricted · Free-only · Decision2 OFF.
This replaces only the rejected capability exception in NZ515 §4. No
implementation, test, bootstrap, grant or mission has been performed here.

## 1. Decision and exact blocker

NZ515 contract `docs/architecture/NZ515-SELECTED-SOFTWARE-DELIVERY.md`
(blob 98184fadc2f78a84698eb482e8bedd23b7dfbf2c) and NZ516 trusted CSV source
`software_csv_validator.py` (blob 794401b520215130cbb1d70a32b6fde648075784,
5653 bytes, SHA256 4b2b5798be45b379679009491395737a2803233b0422a630f181155fed3400ae)
remain the selected SOFTWARE artifact plan. Pure core 20/20 was separately
verified; CLI NOT_RUN. New action software_publish_v1 is **not** legacy
CAPABILITIES. NZ515 private exception under old POLICY.identity is rejected.

Actual `security_control.py` (blob 22db1802cba7d99488b2b10ce6ebaf5cb0db79ef)
L29–46,136–155: identity hashes version, capabilities, hard limits,
operation limits, model/external sets and data classes. L915–945 and
1035–1051: both registration and per-request authorization reject
unknown capabilities. Adding to CAPABILITIES or directly inserting a
grant with an unknown action while labelling it with legacy identity
is false provenance. No reclassification as calculate/inspect/finish/lab,
monkeypatch, alternate engine/ledger, generic pluggable policy factory,
fallback, migration or reanchor of any existing store.

Second critical blocker: existing protected pin is registered **after**
scalar ledger bootstrap. `security_state.py` (blob
f8e387a4c34b1c64b12e8cc85980c9ded95793cb) L530–596 requires preexisting
scalar anchor + legacy catalogue; `tests/test_project_mission_execution_host.py`
(blob 44c71d682ed249adc5765992b5dbb55a0da13e0e) L31–58 bootstraps legacy
SecurityControl first, adds result_binding, then registers pin.
A new software ledger must not follow that route and rewrite control.policy.
Need a narrow pre-bootstrap registration for a never-initialized private
DB, not a way to adopt arbitrary stores. **First implementation A0:
actual correctly hashed mode1 bootstrap/readback only**, no grant/claim
or publication. A1 and B require distinct new mandates and fresh fixtures.
If A0 cannot meet its boundary, HOLD.

## 2. One fixed identity — immutable, not selectable by caller

Propose a new metadata policy name PROJECT_MISSION_SOFTWARE_DELIVERY_V1
and one internal constant SOFTWARE_POLICY_V1 in a pure
`software_execution_policy.py`. No public constructor or map accepting
caller policy names, capabilities, limits, routes or parameters. Use exact
frozen descriptor and fixed canonical payload below, ASCII UTF-8 bytes,
sorted keys, compact JSON separators, no newline, no NaN
(same canonical encoding as security_control._json L110–132).
Software policy identity = SHA256(exact canonical payload); independent
reference hash is to be calculated/pinned and verified in A0, **not an
observed digest in this design**. It is not the metadata policy name, a
claim digest or the legacy hash. Do not edit SecurityPolicy or POLICY.

```json
{"argument_bytes":2048,"artifact_limits":[6,16384,65536],"capabilities":["software_publish_v1"],"classes":["LOCAL"],"cloud_data":[],"external":[],"input_limits":[4096,32],"limits":[1,0,0,180],"metadata_policy":"PROJECT_MISSION_SOFTWARE_DELIVERY_V1","mission_limits":[4,0,0,1,180],"model_calls":[],"operation_limits":[5,0,5],"recipe":"SOFTWARE_CSV_VALIDATOR_V1","references":0,"routes":[],"scope":"P_RESTRICTED_SYNTHETIC","version":"execution/software-csv-fixture/1.0"}
```

limits = grant max actions/calls/tokens/seconds (exact grant 1,0,0,180).
operation_limits = seconds/tokens/lease TTL (<=5,0,<=5).
mission_limits = steps/local/cloud/tool/seconds (4,0,0,1,180).
artifact_limits = exact six-file maximum, per-file bytes, total bytes.
input_limits = bytes and rows of fixed CSV schema. Exclusive capability:
software_publish_v1 only, LOCAL (no route/destination, cloud classes,
model/external sets or references); fixed recipe. No generic START, model,
lookup, shell, lab, transport, quota or learning. Authorization still needs
exact current p/c/MID and consent, no policy hash is authority by itself.
The reviewed source, literal golden vectors and three source/test/README
digests are separately pinned by future runtime approval; no mutable policy
data or execution approval loaded from DB.

Legacy policy hash pinned in `adaptive_resource_budget.py` blob
51f45f876f1dfe7473c848f989d5bb513444ddca L38,429 is
a164bafd949c42a2ae158f144c63dab18b6084456ddd611f1606cd949e7f7225.
Keep that literal and all existing identity/limit computations unchanged.
New constant id must differ. Never add fields to FixtureIdentity, change
legacy asdict serialization, or infer new policy from stored control.policy.
Actual handoff pin_digest = SHA256(canonical(asdict(pin.identity)))
(`project_mission_handoff_schema.py` blob
3ba0cb4226a25de147bb585559df0fdf092c777b L53–60); adding fields changes every
old pin digest. Use existing metadata_policy discriminator and distinct
immutable software-only approval stored in the same registered pin; include
software policy digest in the NEW bootstrap proof, claim consent digest
and new metadata frame only, not in older formats. No new DB columns needed.

## 3. A0 bootstrap ownership sequence: before any ledger SQL

Existing `FixturePin.check` and registry at security_state L469–508,523–638
and `profile_guard.py` blob 4d9a34580383ef264a0a79c5c3efda6d6474be8b L12–54
supply actual cooperating identity/lock observations. Proposed new private
`FixturePin._register_fresh_software(owner,approval)` only, not a mode flag
or modified generic constructor that accepts empty arbitrary stores.

1. Independently trusted owner creates an exclusive PRIVATE empty regular
   inode (O_EXCL 0600, no SQL) within fresh nonroot POSIX profile/workspace
   mode0700; acquires actual two held locks. No anchor, no existing DB
   state or symlink/hard-link, no provider/workspace environment mapping.
   Identity actual canonical profile/workspace/database names, dev/ino/uid
   and lock identities as existing fixture; owner freshly observes exact
   immutable identity. Approves exact SOFTWARE policy digest, expected empty
   inode, exact catalogue/source pin, generation, expiry and shared
   authority._STOP latch before any bootstrap. Use typed approval and
   independent observe/consume port, distinct from EnableApproval and
   mission consent. Empty inode creation by test owner is not authorization
   to initialize a ledger. If any competing contents appear before registered
   reservation, refuse; no clearing. Ownership registration before first
   SQLite connect for initialization.
2. Register SAME FixturePin object in existing _BOUNDED_FIXTURES under
   profile_guard._LOCK after canonical inode/locks/empty file/no anchor
   independent checks; fixed metadata policy immutable. Mark its private
   stage fresh/bootstrap-active, mode1, not mode2 and not readable generally.
   Ordinary constructor must reject software name (even after anchored);
   no re-registration/adoption of an existing software file. Registration is
   sticky including poison/failure until actual disposable inode gone and
   existing retirement condition verified. No second registry or new lock.
   Recheck owner/expiry/STOP before spending local one-use intent and calling
   actual consume exactly once; require exact typed SPENT receipt, else poison.
   No owner port invocation while holding a DB writer or new external lock.
3. New exact HostConnection component software_bootstrap, only registered
   pin + active exact bootstrap admission, must_exist=True, cached_statements=0.
   security_state.connect L1385–1427 checks _require_policy_owner before open,
   current mode1 only permits enable (L1400), so add one private exception
   for **bootstrap writer only**, not enable/metadata/ledger or old phase.
   Its existing preflight BEGIN/rollback may verify empty snapshot; do not
   consume intent twice or allow a second actual writer attempt. Do not
   accept _run; no mode2 component, read permit, project, MID or grant exists.
   _fixture_guard L990–1107 sets authorizer: add exact private bootstrap ACL
   only while internal bootstrap SQL gate, _checked and actual admission
   active. Deny arbitrary DDL/DML, UPDATE/DELETE control, triggers, ATTACH/
   DETACH/SAVEPOINT/temp/PRAGMA mutation and raw cursor effects. Allow fixed
   main catalogue creation and SQLite internal catalogue/index writes needed
   for those exact statements only; actual callback names must be measured
   by future A0. No blanket ALTER/REINDEX; unknown event => HOLD.
4. Actual existing HostConnection._begin_immediate and _validate_pair
   L1121–1158,847–875 under writer lock: registered software fresh stage
   allows before=None, raw=None ONLY if complete actual catalogue empty,
   DELETE journal/UTF-8, no temp/attachment, path pinned and STOP clear.
   NO legacy control row, no partial schema/anchor, no CLE/continuation/
   revision or quota/provider store. For every other software stage mode1
   requires correct scalar anchor + exact software catalogue/precondition.
   Failure poisons, no ordinary fallback.
5. Under same transaction create fixed existing missions table
   (LEGACY_TABLES from `project_scope_adapter.py` blob
   964e0acaab1ad7903fda97d1b7cefb2984043e21), then actual
   SecurityControl.in_transaction(db,install=True). Do NOT call
   SecurityControl.initialize (L771–783 raw sqlite3 and legacy row).
   The real install at L785–811 sees actual joined checked software_bootstrap
   context (not a caller policy arg). Same original _SCHEMA statements,
   only exact software-bootstrap executions CREATE includes existing
   result_binding TEXT at tail, identical SQL text to ex.CLASSIC catalogue
   transformation at `project_mission_execution_schema.py` blob
   c35d78da7ee1e3cd66cec8fa85a8872336f50718 L20–25. Derive only that one
   fixed DDL string; no ALTER or second anchor publication. No _SCHEMA
   global edit. Insert actual control=(1,SOFTWARE_ID,0) in L802
   instead of POLICY.identity ONLY on verified scoped bootstrap; all other
   paths unchanged. Validate exact ex.CLASSIC catalogue (reuse static
   schema names, not ex.control/bootstrap_check which demands legacy ID),
   empty missions/grants/executions/activity and exact control row. This is
   real ledger bootstrap, not a new ledger or fake anchor.
6. _fixture_commit L1200–1290 currently assumes handoff metadata mode2 or
   EnableApproval and before nonnull; it cannot commit this new scalar
   setup. Add one narrow bootstrap branch before metadata handling:
   checked private mode1 admission, before/raw absent, exact catalogue and
   policy+empty ledger, current owner+STOP before publication; scalar after =
   existing ledger_v1(self), no metadata hash yet. Reuse actual write_anchor
   L947–966 (durable before SQLite commit), refuse if marker exists.
   Commit same HostConnection, retain new anchor on ambiguity; never restore
   or rewrite. After actual commit, positive readback via exact registered
   pin on same DB, raw schema1/digest equality and full catalogue/control
   checked, owner/latch again, then mark bootstrap_ready. Existing
   read_transaction L1455–1509 only permits mode2 and SnapshotPair reference:
   narrowly allow private mode1 scalar readback only for exact software pin
   active bootstrap publication/ready, zero write capability, reference
   derived from actual committed writer proof, not a generic scalar
   reference argument. Use same mode=ro/query_only/BEGIN/read exit validation,
   exact before/after raw anchor and owner checks. No generic mode1 reads.
   Any drift, owner/STOP loss, precommit publication failure, commit loss or
   postcommit readback failure => poison, retain raw and partial state, no
   new attempt, no fallback to legacy or retry with another pin.
7. A0 positive private result SOFTWARE_IDENTITY_BOOTSTRAP_VERIFIED /
   HOLD_NO_ENABLE_NO_CLAIM. Exactly one control row under new digest and
   0 grants/executions/activity/missions; scalar anchor readback, not native
   proof. No mode2 enable, project tables, mission file, claim, grant, source
   publication, inference, CLI, selected action phase or dispatch allowed.
   A1 fresh bootstrap under separately approved mandate; never resume
   disposed A0. If later proof needs scalar owner read, immutable exact
   bootstrap receipt attached to the same pin (not reconstruct from DB).

Scope selection only under exact type(HostConnection), _fixture exact
registered FixturePin and current independent observations, expected
component/stage, checked in_transaction; no shape-only row/metadata guess.
Protect before any install. Registered pin must be used even if marker is
missing/corrupt; no scope inference or fallback on mismatch.

## 4. All policy reference groups, exact treatment

SecurityControl source pin above. Proposed implementation is **not** a
find/replace of POLICY. `SecurityControl._tx` L814–852 currently raw SQLite
when unanchored, joined row_factory when _connection nonnull. New internal
scope resolver, only called by real existing joined transaction methods,
maps exact registered software pin to singleton SOFTWARE_POLICY_V1.
All old registered policies and ordinary paths use original POLICY, never
a caller-selected descriptor. Immutable context holds actual pin and
checked connection identity and current stage; revalidate each call/exit
including nested _tx and independent owner/pin/STOP. No caching policy
across sessions or treating a row policy value as selector.

A0 join verification/installation/readback only; default _tx for software
rejects methods (even read-only surplus APIs) other than exact approved
join verification. Proposed internal operation constants used solely to
restrict allowlisted real method in current component; cannot select policy
or become authority. No generic method callback. In A1 permit only actual
register_grant + acquire_activity in software_claim and exact read
verification; B only exact writer phase/method checks. This per-method
fence plus authorizer/row transition is necessary, because _policy alone
would otherwise admit every legacy method once new control.policy matches.

| Actual references (1-based) | Scope decision |
|---|---|
| L26–46,136–169; _json L110–132, ExecutionRequest.validate L190–215 | Legacy constants/identity/default MissionGrant.policy_version/outer structural maxima stay byte-exact. New descriptor separate; new scoped limits checked in register_grant and _check, not relaxing broad structural validator. New MissionGrant explicitly uses new version. |
| L475–478,506–544 (L517/518 policy/membership and L530/534/538 limits), L568–597 | KEEP continuation parser, reservation and terminal legacy-only. New schema forbids continuation; no adaptation or old receipt rewriting. |
| L696 scanner approval, L1446 scanner exact grant, L1465 scanner row, L1500/1505 shared insert/reserve | KEEP scanner validations hardcoded legacy; _scanner_joined L1423–1433 rejects any fixture + registered path. Shared helpers must never select software from scanner request. |
| L761–783 constructor/initialize, L779 control insert | KEEP legacy initialization identity and behavior, but add early SOFTWARE registered-path denial in both __init__/initialize BEFORE IO/anchor guessing; no software use of raw initializer. Joined-only resolver; _tx anchored=False raw branch also denies software before SQLite. |
| L785–811 joined install, L802 initial control insert | A0 scope selection before install, exact software bootstrap path only, otherwise legacy. Whole catalogue pre/post checked, never adopt existing rows. |
| L860–866 _policy, L875 grant_exists | A0 _policy checks exact expected control identity from verified joined scope, exact singleton/int STOP plus latch; no DB guess. A1 grant_exists only exact scoped MID, row identity expected, revoked denied; register/claim only. |
| L923–931 register_grant version/capability/max actions/calls/tokens/sec/deadline; L942 _insert_grant | A1 scope-aware real register_grant inside checked transaction; preserve legacy prevalidation ordering unchanged. New version, exact caps/routes/cloud_data/limits/MID/deadline, exact software_claim admission; same validation and _insert_grant actual row with expected identity, never direct policy override. _insert_grant itself checks scope and exact live phase; scanner/legacy unchanged. |
| L950 _crossref_rows, L992 approve_crossref; L1012–1033 approval/check | KEEP literal legacy checks and deny these APIs before any SOFTWARE effect/DDL. Never scope them to SOFTWARE. |
| L1046 grant identity, L1050 capability; L1052–1059 route/disclosure; L1076–1098 budget | B only: expected resolved identity, membership actual policy + grant, exact LOCAL/no references/destination, 0/0 reservation, <=5s, bounded canonical exact recipe/action, one use. Existing structural/budget checks remain, plus tighter hard policy bounds and reject succeeded replay for SOFTWARE (already action cap1; phase requires no prior row). A0/A1 deny _check/reserve/dispatch entirely. No widening legacy MODEL_CALLS, EXTERNAL or CLASSES. |
| L1106/1109/1111 authorize result identity | B either keep informational authorize disabled for SOFTWARE (preferred) or resolved identity only on valid scoped DENY/ALLOW. Never advertise legacy identity on scoped failure. In A0/A1 reject software authorize; if typed DENY returned, verified SOFTWARE identity or empty unknown field, not default legacy. Legacy outputs unchanged. |
| L1113–1135 reserve TTL / _reserve_checked insert policy at L1133; L1149 dispatch row policy | B only: require explicit <=5s TTL (legacy default 30 remains; software default refused), exact scoped request/phase/MID, no alternate grant. Shared reserve/dispatch functions store/verify same SOFTWARE identity, same EID, row fingerprint/binding and expiry one-use; no duplicated SQL. |
| L1178 _check_running_checked grant policy | B scope row includes **both e.policy and g.policy**; require each==SOFTWARE_ID and control exact, actual EID/slot/checkpoint/binding/operation deadline. Legacy check/project phases unchanged. |
| L1199 bind_effect and L1261 begin_transport | KEEP original literal comparisons, explicit deny whole SOFTWARE effect/verify_effect/record_quota/quota_receipt/begin_transport before I/O, never scope for new policy. Fields remain NULL/NULL/NULL/0. File capture is actual existing lease+result binding, not network effect. |
| L1295–1329 finalize/revoke, L1298–99 observation bounds | B tighten exact 0/0 and same scoped EID+g/e policy and phase; real finalize, seal, revoke, slot release atomically. Legacy broader bounds unchanged. No general cancel/recover/interrupt/emergency_stop writer on SOFTWARE, latch STOP independently; uncertainty remains, no reissue. |
| L1616–1692 receipt bind/seal/read; _validate_result_receipt L302–337 | B only: real pending result_binding & canonical receipt schema unchanged; add exact g/e policy match under SOFTWARE joined checked context before bind/seal/read (currently mostly checks row mission/action/binding, not policy). No extra policy field in receipt, no fake receipt: policy bound by anchored EID/grant/control and full selected claim/association. Existing old receipts and digest grammar unchanged. No ALTER at bind (result_binding already present). |
| L1708+ classic receipt binding/select | KEEP classic and revision domain, explicit SOFTWARE refusal. No classic/task/workspace interpretation. |

Lease/fingerprint/binding (L218–231,242–247) currently have no policy field;
keep exact old formats, never treat a copied lease or identical fingerprint
as authority. B validates pin+MID+EID g/e policy and canonical request,
active exact SoftwareRun, checkpoint/action/receipt/phase and registry
throughout. Cross-policy row or grant, even with correct-looking digest
or externally recomputed anchor, is refused by expected scoped typed
catalogue and pre-approved raw anchor. No accepting legacy hash in
software schema or software hash in legacy schema. Result receipts are
not capability proofs. New descriptor hard limits also verified on read
of existing grant/row, not only insert.

### Legacy dependents (read, do not scope)

- `security_state.py` blob above L154–167 continuation guard prohibits
  registered/project metadata. L408–455 snapshot/ledger_v1 hashes actual
  DDL and all typed rows including policy; unchanged algorithm. Schema1
  scalar and schema2 SnapshotPair grammar L825–875 unchanged. New values
  naturally yield new ledger digest, no rehash of prior data.
- `project_mission_execution_schema.py` blob above L39–46,98,204
  control+grant+row explicit POLICY identity; stays legacy, including
  old selected demo. `project_mission_local_turn_schema.py` blob
  c406ba6a3cde9ec4a1d76e3b523d7783cd3a0122 L12,55,89,193 and
  `project_mission_gemini_turn_schema.py` blob
  12ea186ad266315ed4961a3d95a7ba37d1de41d0 L12,55,89,197 reuse old
  bootstrap_check and hard-coded policy, must stay unchanged.
- `autonomous_engine.py` blob 067f51d6e9edbfa7831f2916f68852bde9d7ec99
  L1626 continuation admission policy pinned; `engine.py` blob
  e479f1fd4681719a23d5ca0a8503359788773581 L1306–1307 classic revision
  pinned. No extension into either.
- `adaptive_budget_snapshot.py` blob bc6f8da35327d2870f63d04b42e901e6666a5880
  L474 compares row to security_control.POLICY.identity and budget.POLICY_SHA256;
  adaptive_resource_budget L38,429 fixed old hash; never repin or map to software.
- `cle_budget.py` blob a4eb9e978ed63dc391dc66520b90b484804f9a18 L160–191,
  197–210 hooks no-op if absent, L222–250 learning identities explicitly old.
  `learning_authority_port.py` blob 6785176d8f5eed94f1ffdebf15dd041be5f80074
  L34–64, `cle_active_manifest.py` blob
  2da280356361cbb711ef2aaffadc82f790f111e1 L242–248 pinned old policy.
  Keep all unchanged, catalogue forbids these tables and authority.

### Ambient denial (even absent trusted presentation)

Integer/name or anchor not a selector. _require_policy_owner currently
checks exact registered path before connect (security_state L502–508,
1389–1391,1462–64). For SOFTWARE only protect canonical path/alias on
lookup (resolve only for denial, not granting access), permanent poison
until actual deletion, no register/repair of existing anchor. Raw
sqlite3 is outside cooperative boundary, but SecurityControl.in_transaction
must reject apparent raw/subclass/unpinned handles for registered SOFTWARE
DB before found/DDL; actual PRAGMA database_list path only for denial,
never selecting policy. Noncanonical/unknown identity when software
scope expected denies. Legacy compatible callers retain old semantics.
No claim of defense against malicious same-process code removing
authorizer or directly opening SQLite without trusted APIs.

Actual `engine.py` L24–31,84–108,284–309 save connects AFTER create
writes mission.md and workspace() can mkdir without DB. `autonomous_engine.py`
L34–81,97–119,234–235,1321 similarly early ambient guard only Gemini/local.
A0 extend **only early SOFTWARE workspace deny** on classic and autonomous
create/workspace/list-as-absent/recovery paths before any export/catalogue/
directory effect; use registered pin even if no mission/binding, do not
redirect ambient storage. A1 add sticky selected MID check like _local_mid/
_gemini_mid (no MID in A0). `project_mission_handoff.py` blob
7adbb4c17bfc3797d8bfe7561aed49af2e513a43 L27–54,173–213,467–477 classifies
execution pin even without binding, denies ordinary project routes.
New policy in execution/handoff policy identification for **denial** from
A0, but explicit allowlist refuses enable/metadata/other components until
A1. `app.py` blob 05a5eb049b2e638b9b5bf5940c595d09263abeda L217–234,
1003–1044,1241,1456–1466 sticky server checks/START denial; add only early
software workspace denial in _serve if necessary before recovery, even
absent read binding. Existing `project_read_only_http.py` blob
839772a2c099072f7136e55c6943f27782b0d815 L40–74,126–144 explicitly
denies _EXECUTION_POLICIES ordinary GET; no new marker, HTTP route, listener,
thread, native/real root or generic availability. STOP latch never waits
for bootstrap/claim lock; any missing/unknown marker/owner HOLD, no claim
of persisted stop or termination. User never runs generated CLI.

## 5. A1 future claim-only, same policy identity; B later

A1 starts fresh actual A0 bootstrap, no migration. Existing
`project_native_transaction_owner.py` blob 6df23aa5fbb064fe5483b741a512f487b7b1b03f
L25–38,138–158,226–263,377–404 exact owner/enable. Add explicit new
schema dispatcher in security_state._metadata_parts L704–806 and
enable_project_metadata L885–945, new software schema exact same
ex.FULL/DDL, new domain incl SOFTWARE identity+original metadata/claim/event/
association, empty ledger beyond SOFTWARE control. Mode1→2 using separate
independent EnableApproval pin/raw scalar anchor and empty metadata.
Preserve ledger digest during enable (same row/policy, no grants); actual
SnapshotPair anchor-before-commit+readback. No other old domain/DDL changes.
Reuse handoff exact prepared file and new fixed SOFTWARE goal/category,
immutable pin binding, original association. See NZ515 §3, but replace
its rejected private grant exception only.

Actual call graph (proposed extension of existing joined path):
GoalBinding current selected p/c/revision/digest → _SoftwareBinding
and real hand.prepare_ready → host.handoff_claim → exclusive mission.md →
host.handoff_publish → original ready/readback → independent
SoftwareClaimApproval (same MID, owner, session, root/exclusion, ready
SnapshotPair/raw anchor, policy digest, source/recipe/limits, expiry) →
actual _claim_selected / _writer_admission →
security_state.selected_claim L1355–1382 → existing ae._claim_body
L282–320 with new exact private pin component →
SecurityControl.in_transaction(db,install=False) resolves verified software
scope → **real register_grant**, new MissionGrant version exact descriptor,
1/0/0/180 no routes/cloud_data → actual acquire_activity(mid,autonomous) →
checkpoint/started event/append-only execution_claim → commit/readback.
No direct _insert_grant bypass. Source:
`project_mission_execution.py` blob b31cde01b20fdbb783a682563abfe02054d29238
L223–413,414–441 (current, digest, one-use consume and typed narrow grant).
New claim-digest binds SOFTWARE_POLICY_V1 SHA, p/c/MID/source and approval
identity. A1 prepped checkpoint remains fixed SOFTWARE literal, (4,0,0,1,180),
2 events, 1 grant, 1 activity, 0 execution/steps/models/tools/wire.
Claim component inserts only grant/activity/claim/event, checkpoint update;
same project/peer/root/draft bytes and old created association, exact
software-policy row and ledger transition, no old grant/phase widening.
All other methods e.g. begin_decision/admit_action/reserve/transport denied at
both SecurityControl scoped fence and host component/state. No source/CLI
publication or owner grant resets. A1 success only CLAIMED/HOLD_NO_DISPATCH.

B, another approved fresh profile/MID (never A1 resume): exact new
SoftwareRunApproval with NZ516 source/vector/byte proof, single action.
For the future SecurityControl path: ae.begin_action/admit_action → authority.request
LOCAL → resolved _check → actual reserve/_reserve_checked → dispatch/_dispatch_checked
→ bind_autonomous_action → authority.scope+check_running → safe_artifacts
capture exclusive selected file effects (not network bind_effect) →
actual finalize/seal_autonomous_result → revoke+release/pause →
independent terminal historical read with actual result_receipt+verified
bytes, per NZ515. All _tx methods independently restrict actual registered
pin/current phase, fixed recipe and no other action. Exact grant identity
not enough; pre/post anchor, scope and selected file/owner drift checks.
No model/provider/transport, no dynamic code, no CLI execution here.
For future research consider another explicitly hashed policy/identity and
separate consent; do not add research to software or enable Crossref in it.

## 6. Next implementation allowlist and decisive tests

**First A0 only**: M security_control.py (fixed joined bootstrap identity
and scoped method/path fence, no grant or request widening), security_state.py
(new private pin registration/bootstrap component, exact schema/readback,
old modes unaffected), autonomous_engine.py and engine.py (narrow early
SOFTWARE ambient denial only); app.py only exact early _serve pinned
workspace denial if required, otherwise unchanged. A
software_execution_policy.py (fixed pure descriptor/canonical digest),
tests/test_software_policy_bootstrap.py and one implementation evidence doc.
No project schema, grant writer, adapter or product action changes.
If basic owner registration, bootstrap authorizer, row policy or scalar
readback needs generic weakening, BLOCKED_EXACT; do not proceed to A1.

A0 future actual oracles, fresh isolated nonroot process per uncertainty:
1. Independently assemble exact ASCII canonical descriptor and recompute
   SHA; differs from pinned legacy literal; capability/each hard limit
   included. No unsupported policy constructor/selector. Legacy hash and
   canonical old receipt/pin/ledger unchanged.
2. Real independent fresh owner registers empty inode+locks before actual
   SecurityControl.in_transaction install on HostConnection; exact policy
   control row, complete ex.CLASSIC catalog, no data row, actual scalar
   anchor SHA parity independently recomputed, checked readback, same
   pinned DB identity. Positive bootstrap only.
3. Wrong owner, wrong digest/version, cloned/mismatched pin, expiry, no
   consent, partial/preexisting legacy/foreign/anchor state, existing
   mode2, C/D/coenable; before bootstrap DDL and no adoption/reset.
4. Actual public/ordinary constructor, initialize, raw joined/ambient
   connect, ordinary create/workspace/START/ledger/enable/authorize/grant/
   reserve/action on software pin refused even marker/binding absent;
   unknown capability and wrong identity/route stay denied. No artifact.
5. Early STOP, consumed receipt loss, precommit anchor failure, actual
   commit ack/readback failure on separate fresh profiles: no positive
   result/retry/reanchor, poisoned registration persists, no false cleanup.
6. Raw SQLite SQL/cursor DDL outside fixed gate, ATTACH/temp/extra table,
   wrong control or legacy identity tamper even with fresh scalar digest,
   wrong catalogue: refuse exact prior pin/anchor expectations, not repair.

A1 followup exact M autonomous_ready.py, project_mission_handoff.py/schema,
project_mission_execution.py, autonomous_engine.py, security_state.py,
security_control.py, project_native_transaction_owner.py; A
project_mission_software_schema.py, new claim tests + evidence doc. No B
lane. Oracles: real fresh mode1→2 + selected actual prepare/claim and
scope/version/identity in grant+claim, preserved source/peer/draft/anchor;
foreign p/c/MID, wrong owner/route, legacy or software wrong policy in
control/grant, stale proof, no unknown capability, no ambient effect or
dispatch, raw/C/D/STOP/uncertainty/replay negatives. B later only after
actual independent A1 approval.

Separate unchanged regressions (all PLANNED NOT_RUN, actual selectors):
- tests/test_security_control.py blob 9ed60c205d234c322ec4035c441f62aaf4c9db8a:
  SecurityControlTests.test_unknown_and_missing_permissions,
  test_lease_binding_and_single_use, test_missing_and_corrupt_policy_fail_closed,
  test_joined_transaction_rolls_back_grant_and_activity.
- tests/test_project_metadata_integrity.py blob cee1f6657a01b98ac1e56b2ad94626a7deca3aa8:
  IntegrityTests.test_g1_schema1_exact_bytes_and_legacy_digest,
  test_g1_enable_empty_once_old_reader_refusal,
  test_g5_after_publication_before_commit_rollback_retains_anchor.
- tests/test_project_metadata_bounds.py blob 6c4eb96db1bc4b33562155f050215b2ee6a8eeea:
  BoundsTests.test_legacy_and_bounded_digest_identical_same_rows,
  test_policy_pin_lifetime_and_no_unselected_or_conflicting_owner.
- tests/test_project_mission_handoff_host.py blob 6cf5710a5c75c691306bf83ecead217397d9dd74:
  HandoffTests.test_enable_claim_publish_and_historical_readback,
  test_old_policy_digest_and_exclusion.
- tests/test_project_mission_execution_host.py blob above:
  SelectedClaimTests.test_01_actual_ready_to_claim, test_02_raw_and_global_denied.
- tests/test_project_mission_execution_closure.py blob
  4528e8a5a58ff177a124a6a3e72d083c431fe212:
  SelectedClosureTests.test_01_actual_full_closure.
- tests/test_selected_local_turn_execution.py blob
  0df052f88c5c879b5cd5f59126d704cc9f6c5e14:
  SelectedLocalTests.test_01_actual_selected_local.
- tests/test_selected_gemini_turn.py blob 7094c0633e0ab116479b182cc75f5a6e44cc3b2e:
  SelectedGeminiTurnTests.test_01_actual_full_turn.
Old model regression only previous inert synthetic transport under separate
approval and never real inference. Raw actual outcomes, no unbounded campaign.
If A0 time is bounded, run identity/boot/negative + legacy policy/digest and
old selected claim first; mark other named regressions NOT_RUN, not blanket
green. A1 must qualify old selected execution paths before moving B.
NZ516 pure source untouched, CLI NOT_RUN.

**Fallback/HOLD:** The old READY_ONLY policy and constructor are hardcoded
ENGINEERING, not presently suitable for SOFTWARE. If A0 pre-bootstrap
registration + scalar owner readback cannot be qualified, smallest useful
separate approved increment could be a strictly metadata-only fresh
PROJECT_MISSION_SOFTWARE_READY_V1 with fixed SOFTWARE goal and empty
legacy ledger (no software grant/action, no migration into execution policy).
Reuse same protected handoff and original anchor contract, no actual
current capability claimed. Or retain verified standalone CSV core only.
Neither bypasses the rejected exception. Actual SOFTWARE runtime HOLD;
design GO for A0 only upon new approval. All commands/oracles NOT_RUN here.
