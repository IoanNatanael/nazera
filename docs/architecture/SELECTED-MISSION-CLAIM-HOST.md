# Selected mission claim host — Gate A only

Parent product f2d9cb36fb47400cdebd6a62f87715ec4e84a0c7; approved design
NZ497-SELECTED-MISSION-EXECUTION.md blob 3bd0ff36b68876472e4fbcac64162bd00159afd4.
Learning OFF · Restricted · Free-only · Decision2 OFF.

## Implemented boundary

New explicit immutable PROJECT_MISSION_DEMO_EXECUTION_V1, separate fresh POSIX
fixture, nonroot and private profile/workspace/DB identity. No adoption of an
existing READY_ONLY pin. Bootstrap is **trusted disposable fixture setup only**:
actual classic HostConnection creates the empty schema and scalar anchor;
another checked BEGIN IMMEDIATE performs exactly ALTER TABLE executions ADD
COLUMN result_binding TEXT, validates the exact catalog and empty ledger/control,
commits with actual scalar anchor publication, then independently observes that
anchor before pin registration. No runtime provisioning or HTTP ALTER port.
The new mode1 pin requires that exact catalog and independently observed
identity; existing independently consumed EnableApproval installs project and
handoff tables plus the one append-only project_agent_execution_claim table.
The scalar ledger digest remains identical through mode1→2. Old policy
metadata framing, ledger_v1, continuation exclusion and old handoff remain
unchanged for their existing input.

New domain extends exact canonical project/handoff stream with execution claim.
The validator accepts only original empty/prepared state or one same-MID running
claim, zero decisions/actions/executions and exact two events. Original prepared
checkpoint hash is checked by reconstructing the original pure checkpoint from
immutable created timestamp, not replacing the association with current hash.
Typed bounded canonical rows and exact original created event/association,
fixed running payload, exact grant, deadline, activity, zero classic/executions,
unchanged original project rows/root/draft. New component selected_claim is
private fixed SQL only (append claim/grant/activity/started, update one payload).
Raw Cursor DML is denied; no generic ledger writer, dispatch, arbitrary SQL
port, DDL at claim, new checkpoint schema or second engine. After claim,
all fixture writers are refused, including metadata/prepare/claim; readers
can still verify the anchor internally. No continuation of that test mission.

Private handoff binding shares original protected prepare_ready operation,
same Store, lease, registered pin, database, actual exclusive directory and
mission.md, independently approved prep consent. New Approval/Owner separate
from preparation, independent observed current read permit and session, exact
Claim + Association + selection and fixed limits. One locally spent pin before
independent consume, matching typed SPENT, no reissue. _writer_admission checks
exact active admission object, writer and prior SnapshotPair/raw anchor;
selected composite ownership before scope/draft and actual mission.md identity
and digest before effect. Calls one shared actual autonomous_engine._claim_body
(the ordinary claim wrapper still calls the same body) with actual joined
SecurityControl.in_transaction(install=False), actual register_grant,
acquire_activity, started event and save. No ambient STOP or workspace resolution.
Actual grant caps calculate/finish/isa/stop, 8 action capacity, zero model calls,
tokens and routes, 180s. This is only a claim prerequisite, not dispatch authority.

One SQLite writer, exact old→new expected delta and original project parity,
both anchor components recalculated; checked anchor before commit and positive
readback, file/current owner/session/actual scoped marker + sticky memory latch
before/after commit and final release. Anchor/commit/readback failure poisons
without restoring anchor; consumption uncertainty remains spent. After possible
commit ambiguous returns HOLD/UNCERTAIN, never a successful receipt or retry.
Actual STOP negative uses existing marker and real latch, no ambient
persistence worker, no assertion of physical cleanup. Generic app including
root/ordinary project/autonomous/security status refuses this policy even
before marker exposure; sticky classification survives missing bindings.
Existing READY_ONLY handler and status still unchanged, no START/route/marker.
Registered protected experience reader remains denied.

## Actual qualification, exact fresh disposable fixtures

Seven focused selectors, each isolated in a separate fresh process/profile:
nonroot Linux cooperating POSIX locks, umask0077, env-i, Python -I -S -B,
read-only exact staged source, audit before product imports (deny socket,
DNS, process/native, credentials/provider/model, outside fixture writes).
Only unrelated imports and bounded export seam substituted; real shared
claim/ledger/host/file code. No selected run_loop, tool, thread, START,
result/download, other roots, or model. Positive synthetic running fixture is
disposed rather than passed to future execution. Independent literal canonical
frame checks both anchor digest domains. No actual systemd/kernel/Windows or
hostile-local-code qualification.

| Actual selector | Result | Raw SHA-256 |
| --- | --- | --- |
| test_01_actual_ready_to_claim | PASS | 027a9a52ec014e94ab11fbb1b769f4a6b38f49dc94bc4faff45ffee787e40014 |
| test_02_raw_and_global_denied | PASS | f3e802d5ecd4fedebec01c48206d92936f3e1c244e7b407b8c6a3a7424b97004 |
| test_03_stale_foreign_preparation_approval | PASS | c1ef2d68f105cc52fc29396fb2a52655d891c8fa077e6e560c1609757e6e6282 |
| test_04_marker_stop | PASS | 6600a88df21f35ccaa92489da33e8fb8521fa501d394a410baec88520a79975f |
| test_05_consumption_loss_sticky | PASS | da35e48a5b726a0e1c49bad1141c3b4c40cf158e6943fb36cd2ee80e392ebf62 |
| test_06_anchor_failure | PASS | e5c7aceb3ee62d29c554f00926cb81bc153f9c04e0e2e5209b8fae0390dd0113 |
| test_07_positive_readback_loss | PASS | 780fec10f563293ecd054ec855dc0fbacb27f8351cb06e3560df647c53caab1f |

Actual positive: same MID and file inode, one prep claim, one execution claim,
one mission ready→running, created+started seq2, one grant/activity,
zero execution rows/used steps/local/cloud/tool, unchanged project/peer history
and draft bytes. Attempted repeat and metadata write refused. Actual raw SQL
denial, generic socketless GET denials, experience denial. Foreign/stale and
prep-as-exec no consume; actual marker+latch no consume; uncertain consume one
call only; actual anchor-write failure no committed effect; lost positive
readback after actual DB commit leaves running, one execution claim and zero
execution rows, poisoned pin, no replay. All final selectors zero audit denials.

Earlier raw diagnostics retained: import setup missing staged
test_project_fixture_create_conversation (no test entered)
e6124021a8d56aeb5bad01808fc24ab935d55675e9a83b6b1ad099e05d1838c1;
raw test02 harness missing clock
23fce92f5c8d74c1359c872892bf55f839f13b4442c4ccbff5aafdb5500fffee and subsequent
failed local edit b43e3042d86169dea6242c04d53f21c10ca9ab044b55625648179cf1d12a5420;
then export stub signature mismatch
dfb23c314b77db726c91cfb844c18020eae9920134f5590a1f9ebb9471cdcb3f.
Fresh fixtures, only new harness fixes; no original test changes or replay
of a prior selected MID. All final results above actual.

Separate named regressions run before final new-policy-only private path
hardening: original HandoffTests 10/10
cbc0df19e693b277fd10e1155a711e5405e1ed0882269255b117ede3b23ed339,
JourneyTests 10/10
ce6141f3219eddf7b5c327e083be963776dcde4036989e8e5628c6b3512df0fe;
original NZ496 fresh classic test_01 1/1
bdd29cf25e770fda08a9efa307a59eb86a26ba04436e7065396e68acbd9fc665
(actual 1/0→ISA→finish, actual verified downloads, 0 models) and separate
test_03 STOP 1/1
1dbea69cad4e59d2812026ec7b5d5aff1bebcbeec7dbb55d0bd1c99460c418b9.
Zero audit denials. Classic regressions are not selected execution.

## Next gate remains HOLD

Gate A only. The new schema intentionally refuses any decision/action or
further writer after claim. Gate B requires new explicitly authorized slice
for exact legal decision/action/terminal state transitions and real scoped
same-DB reader/lease/effect/file gates in the existing run loop. No mutation
or new runtime authority added here. A fresh approved fixture must start at
preparation, not resume this running claim. No repin, activation, B467,
I6 replay, native/live/real provider/credential/payment, merge/main/CI.
