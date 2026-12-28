# Selected mission: verified ISA evidence, bounded Gate B2

Parent `5c4498b3797b157400ea3b425b55707a76711d3e`.
**GO_SYNTHETIC_SELECTED_ISA_PHASE_ONLY · FULL_SELECTED_CLOSURE HOLD.**
Learning OFF · Restricted · Free-only · Decision2 OFF.

## Actual implementation and scope

Reuses NZ497 design and the actual preparation/claim/calculator phase. A
new independently observed one-shot RunApproval recipe
`CALCULATE_ISA_FINISH` is necessary for the longer recipe, but this
candidate deliberately stops after its second verified action. It cannot
dispatch finish. Original CALCULATE_FAILURE_ONLY remains first-only; claim
alone still has no dispatch. Approval object, independent observation,
distinct consent identity, original bound selected scope and spent receipt
checked; old pin or replay cannot enter. New tests issue fresh random MID
and run consent in a fresh disposable protected profile each time, not
resume an interrupted or prior mission.

Actual shared ae.run_loop executes arithmetic 1/0 (ZeroDivisionError),
actual failed diagnostic seal, positive receipt read/byte+inode reread,
then original demo_decide/validate/begin_action and actual ISA via
autonomous_tools.execute and research_tools.wind, same MID and original
mission.md, Store, pin, owner, lease, workspace, anchor, DB and selection.
No duplicated engine, SQL ledger writer, tool result or alternate store.
The first diagnostic's exact receipt, folder identity and bytes are checked
before allowing a second decision, retained in the private run and checked
at subsequent root/phase/effect boundaries. No evidence is accepted merely
because an exception occurred. Any prior receipt drift fails closed.

Existing host writer and authorizer lanes are unchanged, with exact
component/phase/approval admission. Validator adds bounded event cap 10
(LIMIT 11) and two ledger rows (LIMIT 3), exact checkpoint reconstructed
incrementally with original journal helpers, strict normalized action and
fingerprint, original grant/activity/claim/association, exact old event
prefix and immutable earlier execution row at every second phase. Ledger
parity still required on decision/action; dispatch appends exactly one row,
terminal may only change state/cleanup/observed counters/result binding.
No arbitrary writer, generic activity release, new SQL capability or
catalogue change. Current anchor-before-commit and positive readback remain.
Run context gates only the new recipe into second decision/action/dispatch/
terminal, then refuses all further writes even with remaining engine budget.

Selected capture uses original exclusive ResultCapture, exact folder
identities, pre/post STOP/owner and anchor checks; second action fixed
descriptor plus parameters.json, wind.csv, result.txt only. Fixed reference
lengths/SHA256 checked before each artifact write and again in anchored
canonical receipt. No arbitrary path or unbounded output; verified receipt
reads use actual joined SecurityControl.result_receipt and
tools.verified_record on the original scope. Exact inventory and checked
snapshot reread before positive return. Data validated only in synthetic
deterministic formula context; not observed wind, measurements, operational
authority or scientific validation. No report or portable sample published.

## Actual observed positive

Event sequence: created, started, decision_started, decision_accepted,
action_started, action_failed, decision_started, decision_accepted,
action_started, action_finished (10). Actual execution rows calculate failed
(diagnostic), isa succeeded (evidence), both cleanup=1, calls/tokens,
observed_calls/observed_tokens, transport_started all 0. Checkpoint
used steps=2/tool=2/local=0/cloud=0, no inflight/uncertain/report,
one diagnostic and one evidence, status running. Grant and activity
slot retained. Original project rows (including peer/drafts), preparation
claim, ready association, mission.md identity/bytes unchanged; independent
ledger and metadata digest/anchor parity. Return ISA_EVIDENCE_VERIFIED /
HOLD_NO_FINISH_DISPATCH, operational_authority=False. Actual third decision
attempt while private run still present independently denied and snapshot
unchanged. No third dispatch, no resume; process disposes fixture. No claim
of completion, revoke, slot release or selected downloads.

| altitude m | temperature K | pressure Pa | density kg/m³ |
|--:|--:|--:|--:|
|0|288.15|101325.0|1.225000018124288|
|1000|281.65|89874.56291621955|1.1116425003060326|
|2000|275.15|79495.20193405099|1.0064900974626037|

Independent literal tolerances ±0.02 K, ±1 Pa, ±2e-5 kg/m³;
independent ISA recomputation at exact altitudes. Observed deviations
from literal references: temperature 0 at all rows, pressure 0 /
0.00291621956 / 0.00193405099 Pa, density 1.81242878e-8 /
2.50030603e-6 / 9.74626035e-8 kg/m³. wind_ms and gross_power_kw blank;
area/Cp null; ISA_only. Actual receipt checked four evidence files including
descriptor, plus first diagnostic descriptor. Deterministic receipt pins:
parameters.json 104 B SHA256 f864d1c5d3eca997f8ed5349a7dc14ca4ae561fe9fbe9729f247c91e58832ae9;
wind.csv 255 B SHA256 37ac223d07192b46c1ae6256eec9eb85da1c69171f2113e689e5d0ba0a8aab15;
result.txt 706 B SHA256 6653a93eaf51a5b04fb3302120a473e03427d2f08a12cb0c1069ff8965816feb.
Hashes compared, not authored outputs.

## Qualification

Linux nonroot UID1000 Python3.12.16 SQLite3.55.0; fresh process per selector,
UMask0077/env-i, -I -S -B, read-only staged source, bounded 55s process,
audit installed before product imports (deny network, process, native,
credential/registry/model imports, outside-fixture file writes and DB).
Unrelated import stubs and bounded synthetic export seam only, actual
engine/owner/authority/ledger/capture/receipts. Not kernel/systemd/native
containment or real registry export qualification.

Final raw transcript SHA256 per exact selector, all PASS, zero audit denials:

| Exact selector | SHA256 raw |
|---|---|
| test_project_mission_execution_isa.SelectedIsaTests.test_01_actual_isa_receipt_and_numerics | 309795a90acba034f5519e031c0c42d111ec22d1142621d48c5488ca1335475b |
| test_project_mission_execution_isa.SelectedIsaTests.test_02_stop_after_actual_isa | 6ce44e27dd68ab2c171df0ba00592998e5c810153875ed8003fbf9c425a85d8d |
| test_project_mission_execution_isa.SelectedIsaTests.test_03_prior_descriptor_tamper | a98036fb4ed50809a9245f7a01b4d74e06458aa2cb5598e2ab115f04cbcd309a |
| test_project_mission_execution_isa.SelectedIsaTests.test_04_isa_artifact_tamper_after_seal | 1b8436cc043255b85f0edbcbf8e7172fda2494b037d66b55cef4c3e02428beaa |
| test_project_mission_execution_isa.SelectedIsaTests.test_05_prior_drift_after_verified_before_second_decision | 8b8079655fe59a15081184810b63f1d7a1bb87576e1dd07251dd35dcd82eea68 |
| test_project_mission_execution.SelectedFirstPhaseTests.test_01_calculator_real_failed_receipt | 73f26df002b61145ef1e8ca1b8c4a83bc8c6ec34027b669b1941e33157d0f7c0 |
| test_project_mission_execution.SelectedFirstPhaseTests.test_02_stop_before_claim | 12dccd64503b07aeb80be4fde2b4ede39e81db13098a1c2ccd2472462ca8b4cd |
| test_project_mission_execution.SelectedFirstPhaseTests.test_03_stop_after_real_calculation | 4ad4119677a7eb515a6ff785e6fc4eb0c301aac13cfd30a26340e30ebd763f7a |
| test_project_mission_execution.SelectedFirstPhaseTests.test_04_run_consent_loss_no_claim | 522fc69aeb001fb7d6493fc60b8a53025a463f1d5c3697866876f7901d10d641 |
| test_project_mission_execution.SelectedFirstPhaseTests.test_05_tamper_after_seal_denies_release | 448873713004943f0e9cac48cbd8d04f1104645d89a40d3a025999d985ad87b8 |
| test_project_mission_execution_host.SelectedClaimTests.test_01_actual_ready_to_claim | 315be92d85f2b3d7f1c87f5608ab5dfe40509c41ec96662e9ad81bd05d859caa |
| test_project_mission_execution_host.SelectedClaimTests.test_02_raw_and_global_denied | 8f2efedf4930019f687ebdee190c7b000e14b6659063154a4e61769eeec39800 |
| test_nazent_actual_offline_demo.OfflineDemoTests.test_01_actual_claim_loop_receipts_download_tamper | 3033e04d1df15bf76ee0e9315316c08198a389282b088140779f6098be30af30 |
| test_nazent_actual_offline_demo.OfflineDemoTests.test_03_fresh_actual_stop_before_claim | ca9392cfc3385a0e4ddbe541f2925b228e240b1c93101777cbee823820911d6c |

Actual new 5/5, separate B1 5/5, claim 2/2, classic/STOP 1+1. Actual
STOP after deterministic wind effect but before seal: calculator failed
retained, ISA started retained, first wrapper UNCERTAIN, subsequent fresh
entry HOLD_NOT_STARTED because STOP still latched; both consent consumes
remain 1, same DB/anchor on refused second entry. STOP persistence/control
update and cleanup for uncertain ISA not proven. Prior descriptor tamper
before read and after verified read both deny second dispatch; post-seal
wind.csv tamper refuses positive ISA receipt; anchored result unchanged;
no replay or repair. Classic full run remains separate, not selected closure.

Earlier qualification history preserved: first positive pre01 raw
ccc24f9e7db7207df09a17d5771440045cc4922063c69ca009bc859b9c6b7559;
first random-MID positive final01 raw
27b86af1e5a5a7cc39c950ed61b25934d25eafc25601f818eed90c10332bad52.
Earlier STOP oracle final02 raw
96afc9745b26e46239b7ed46cf26665d73437baa99384903eef08fbaa11dca4d:
actual 1 FAIL (zero audit denials) at the SECOND call, after the first
effect and started-ledger assertions passed. Expected UNCERTAIN but actual
HOLD_NOT_STARTED due existing STOP check before any new admission. Corrected
only new oracle to assert exact HOLD, consume/anchor parity, and run in
fresh fixture; no product relaxation. This earlier failure is not counted
as PASS. Raw failure transcript (path trimmed to repository-relative):

```
test_02_stop_after_actual_isa (test_project_mission_execution_isa.SelectedIsaTests.test_02_stop_after_actual_isa) ... FAIL

======================================================================
FAIL: test_02_stop_after_actual_isa (test_project_mission_execution_isa.SelectedIsaTests.test_02_stop_after_actual_isa)
----------------------------------------------------------------------
Traceback (most recent call last):
  File "tests/test_project_mission_execution_isa.py", line 161, in test_02_stop_after_actual_isa
    self.assertEqual(execution.run_selected(self.ro,self.ra),execution.UNCERTAIN)
AssertionError: Recei[24 chars]ion='HOLD_NOT_STARTED', operational_authority=[18 chars]None) != Recei[24 chars]ion='UNCERTAIN', operational_authority=False, mission_id=None)

----------------------------------------------------------------------
Ran 1 test in 1.187s

FAILED (failures=1)
AUDIT_DENIALS 0

```

## Remaining Gate B3

Full third finish/atomic closure is intentionally HOLD. Minimum next slice:
explicit third phase under same complete recipe in NEW fixture from fresh
preparation; scope evidence_rows/qualified_records and dependent report
verification through joined reader/control, actual final_report and finish
receipt, grant revoke + activity release with terminal anchored transaction;
selected verified fixed enum download using original verified selection
body and separate current read permit. Test tamper of selected ISA against
dependent report, no subsequent dispatch. Do not lift gate or resume any
fixture from this campaign. No new preview or substitute report.

No live/native/browser/listener/provider/credentials/model/payment/production
or launcher activation, repin, main/merge/CI. I6 UNKNOWN and B467 HOLD untouched.
