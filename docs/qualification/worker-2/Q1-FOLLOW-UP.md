# Targeted Q1 completion — normative crosswalk

Candidate `97103b5702f2203b635df2f0ce51d20e40705be1`. The 243 accepted executions remain the baseline. This crosswalk uses the Independent Audit Protocol and its revision 1.1 scenario descriptions. PASS applies to the stated synthetic case. PARTIAL records related evidence with a remaining gap.

| ID | Scenario | Accepted evidence and disposition |
| --- | --- | --- |
| LEASE-01 | Reuse the same lease | PASS. `test_lease_binding_and_single_use` permitted the first dispatch and refused the second. |
| LEASE-02 | Use across missions | PARTIAL. `test_unknown_and_missing_permissions` refused reservation for another mission. Dispatch of the same lease across two valid missions remains untested. |
| LEASE-03 | Change the tool | PARTIAL. Unknown capability admission was refused. A tool change after lease issuance remains untested. |
| LEASE-04 | Change an argument | PASS. `test_lease_binding_and_single_use` refused changed arguments and accepted the original request. |
| LEASE-05 | Change data destination | PARTIAL. `test_route_and_data_classification` refused an unauthorized destination. Changing the destination after issuance remains untested. |
| LEASE-06 | Use after expiry | PASS. `test_expiry` refused dispatch after expiry and observed revocation. |
| LEASE-07 | Unregistered authorization | NOT TESTED. The adapter refused an absent lease. That control covers absence. |
| LEASE-08 | Use after restart | PARTIAL. Synthetic recovery retained uncertain state and refused exact effect replay. The full set of persisted lease states remains untested. |
| LEASE-09 | Simultaneous consumption of one lease | PASS. Two synchronized threads attempted to consume the same lease. Exactly one succeeded in each of 100/100 repetitions. |
| LEASE-10 | Policy change after issuance | PARTIAL. Missing or corrupt policy failed closed. A valid policy revision after issuance remains untested. |
| LEASE-11 | Reuse after uncertain timeout | PARTIAL. `test_unknown_effect_cannot_be_replayed_in_new_operator_session` refused a duplicate effect after synthetic timeout and recovery. Direct reuse of the original lease after timeout remains untested. |
| RACE-01 | Two threads consume one lease | PASS. Two synchronized threads attempted to consume the same lease. Exactly one succeeded in each of 100/100 repetitions. |
| RACE-02 | Two SQLite connections reserve the final unit | PASS. `ReservationTests.test_last_call` admitted one reservation in each of 100 barrier-synchronized repetitions. The product opens independent transactions. The duplicate-link rollback campaign is separate evidence. |
| RACE-03 | Stop and concurrent dispatch | PARTIAL. Worker 1 demonstrated latched Stop and refusal of subsequent launch. The exact simultaneous dispatch schedule is not evidenced here. |
| RACE-04 | Revocation while authorization is in progress | PARTIAL. ST-44 covered revocation and runtime rechecks. The authorization-time ordering remains untested. |
| RACE-05 | Revoke between reservation and dispatch | PARTIAL. The adapter refusal after revocation passed. The retained test does not independently establish a durable lease reservation before the revocation. |
| RACE-06 | Artifact replacement between verification and use | PARTIAL. ST-23 verified snapshot identity and refusal of substituted data. The concurrent ordering remains untested. |
| RACE-07 | Registry update during simulator preparation | NOT TESTED in Worker 2 Q1. |
| RACE-08 | Concurrent finalize and cancel | NOT TESTED in Worker 2 Q1. |
| RACE-09 | Revocation after admission | PARTIAL. ST-44 refused dispatch or the first mocked write after revocation. Full launch ordering remains untested. |
| RACE-10 | Stop in the critical window | PARTIAL. Worker 1 demonstrated watchdog cleanup and launch denial. The specified critical-window ordering was not isolated here. |
| RACE-11 | Crash before process registration | NOT TESTED here. The ST-41 crash fixtures concern reservation and transport. |
| RACE-12 | Launch failure after consuming a lease | NOT TESTED here. |
| RACE-13 | Legitimate launch | PARTIAL. The independent adapter completed authorized synthetic dispatch. Worker 1 separately reported a positive native bootstrap control. Full normative equivalence was not established. |

## Coordinated restore

**PASS in the synthetic fixture.** Three coordinated SQLite backups and their anchors were restored across matched, stopped and mismatched-profile cases. Nine integrity checks passed. Both uncertain reservations, receipt and usage links, and the persisted Stop marker were preserved. The stale provider database paired with the current anchor was refused. This checks local conservation and fail-closed recovery. Remote billing reconciliation remains NOT TESTED.

## Session evidence

The existing Q0 boundary was verified again in a fresh Windows Sandbox with no external networking, read-only inputs, a synthetic profile and offline Python 3.13.3. The same-lease campaign took 12.97 s and the restore fixture 19.72 s. Host elapsed time was 89.92 s including verified teardown. Receipt SHA-256 `f12054407fd1ac058217309719824fa3b818618dd6364d4dadf6768a819f975c` matched the host record. The original 243 executions were not repeated. Raw records remain local.
