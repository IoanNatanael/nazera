# Selected offline engineering execution — authenticated fixture HTTP boundary

Parent `02df99ed406d4940e955b71f33d612c3324a6efb`.
**GO_SYNTHETIC_SELECTED_OFFLINE_HTTP · GO_SYNTHETIC_SCOPED_ARTIFACT_HTTP.**
Learning OFF · Restricted · Free-only · Decision2 OFF.
Native/live/operator START remains HOLD; no actual listener/UI route enabled.

## Exact wire and independent binding

Canonical authenticated private routes (lowercase 32-hex p/c/MID):
- POST /api/projects/{p}/conversations/{c}/missions/{mid}/offline-demo
- Bodyless GET same route (historical terminal proof)
- Bodyless GET same route /artifacts/{parameters.json|wind.csv|report.md}

POST body max 256 bytes, exact JSON object {"consent_handle":"<preissued 32 lowercase hex>"},
strict UTF-8/unique key/no extra fields or NaN. No request goal, action, refs,
path, token mint, default opt-in, generic START/fallback. Existing origin-form
parser and authenticated Handler enforce exact route/method, Host/Origin,
Sec-Fetch-Site and one current pairing token. Duplicate framing, content or
transfer encoding, Expect, GET body/type, query, path traversal/encoding or
wrong enum rejected. Connection closes; no second response on wire loss.

Explicit trusted in-process `_bind_fixture` (not HTTP issuance) captures
immutable exact existing CLOSURE_RECIPE RunApproval, independent RunOwner,
protected _DemoBinding, execution Binding, GoalSelection, claim and pin.
Independently observed existing ReadPermit preissued before invocation, not
fabricated from POST/route or minted on response. In-process weak binding
registry rejects substituted/reconstructed binding. Separate READ_ATTR
permits a newly independently approved historical read later, without
resetting the run binding or spent guard. Wrong pair/MID/handle is compared
against immutable injected data before owner calls, selected DB/content
or root access. Wrong permit, stale owner, session, STOP, missing or orphan
binding, incompatible C attribute (even None) and D/OFFLINE_DEMO deny.
New attr is sticky denial classification; ordinary/global/legacy routes,
render_index and server launch on this protected fixture remain denied.
Existing READY_ONLY preparation/status and old other modes unchanged.

HTTP invokes actual execution.run_selected exactly once after exact current
owner and read approval checks and denial-only one-attempt pin claim; no
thread or retry. Binding/STOP/token/closure failure after possible invocation
is UNCERTAIN (503) and never permits another run. Same handle replay 503;
after STOP pre-admission remains 403. No positive from wrapper alone:
actual independent historical terminal proof verifies schema.complete,
exact selected scope, all three ledger receipts and actual bytes/identities/
coverage, anchor/currentness. Read-only shared historical verification
refactor reuses actual NZ501 implementation; no writer/ledger/engine change.
Private proof includes anchor for compare, never serialized.

Positive terminal fixed JSON fields: status completed_unreviewed, execution
TERMINAL_NO_FURTHER_DISPATCH, mode demo, operational_authority false,
events 15, receipts 3, used {steps:3,tool:2,local:0,cloud:0},
artifacts [parameters.json,wind.csv,report.md]. No MID/project/consent
identifier, private path, grant, prompt/content or account/route info.
Proof acquired even on POST positive, not fabricated from fixed counters;
typed counts/shape are checked. After existing bounded export check, same
anchor and independently verified proof read again; token/server/binding/
STOP checked through final release. Artifact GET uses actual original
execution.download_selected checked bytes, full terminal proof and prior
receipt/coverage, exact fixed MIME, disposition, sandbox download CSP,
no-store/nosniff headers. Existing content-aware downloadable check
with current token and consent handle excluded, private export check,
then independent proof and download reread; same bytes and anchored
identities/currentness required. Any loss/tamper/export refusal yields
generic HOLD, no attachment headers. No arbitrary file path, no
unchecked reread or automatic replay. This is socketless fixture
qualification, not physical network/OS boundary qualification.

## Actual result

Fresh protected profile and independent random MID from actual preparation,
same owner/DB/pin/anchor/workspace/file. Actual authenticated POST 200,
calculator failed diagnostic, ISA succeeded evidence, finish succeeded
report; 15 events, 3 receipts, used 3/2/0/0, zero model calls, all cleanup=1
only on actual known results, revoked sole grant=1 and activity slot empty
after atomic terminal closure. Positive independent GET 200 with a fresh
independently issued permit; all three canonical artifact GETs 200 and
actual verified bytes, independent formula plus literal tolerances PASS.
No extra project rows/draft/peer/claim/association changes. Same consent
replay denied with snapshot parity, actual run invocation count one.
No new portable sample (existing NZ501 actual sample remains untouched).

Final actual bytes observed through HTTP:
- parameters.json 104 B SHA256 f864d1c5d3eca997f8ed5349a7dc14ca4ae561fe9fbe9729f247c91e58832ae9
- wind.csv 255 B SHA256 37ac223d07192b46c1ae6256eec9eb85da1c69171f2113e689e5d0ba0a8aab15
- report.md 2342 B SHA256 c6d566a3ecda72a5fd8ebc54c275f6eb68ba7c5cd48f0dd1623c51771adb237f

ISA_only rows exact h=0/1000/2000 m, T=288.15/281.65/275.15 K,
p=101325/89874.56291621955/79495.20193405099 Pa,
rho=1.225000018124288/1.1116425003060326/1.0064900974626037 kg/m³.
Blank wind/power, null assumptions area/Cp, independent recalculation
and literal tolerances, MODEL_ASSUMPTIONS_NOT_MEASURED. No empirical claim.

## Qualification

Linux nonroot UID1000 Python3.12.16 SQLite3.55.0; fresh isolated process per
selector, UMask0077/env-i, -I -S -B, read-only staged source, bounded 55s,
audit before product imports (deny network, process, native, credential/
registry/model imports, outside-fixture writes and DB). Actual fake-socket
Handler parsing, guards, export/fence and response; actual preparation,
engine, owner, authority, SQLite, receipt/capture/STOP and numeric output.
Unrelated import stubs and bounded synthetic export seam only; real
credential registry and native/kernel containment not qualified.

7/7 new, 21/21 separate original regression selectors (closure5, B2/B1
positive 1+1, claim2, classic/STOP 1+1, preparation HTTP10), 28/28 PASS
zero audit denials. Original tests unchanged. Exact raw transcript SHA256:

| Exact selector | SHA256 raw |
|---|---|
| test_project_mission_execution_http.SelectedHTTPTests.test_01_actual_post_terminal_get_and_three_downloads | a6ae70e228f493f96d1a4fd5a533d7ef1797f3ef4d063c88727b290ff1017020 |
| test_project_mission_execution_http.SelectedHTTPTests.test_02_wrong_scope_handle_canonical_framing_before_owner | cfadfb9aaa3230245fb720ced0472aa040d2ec628f52998b1e5aa4a81aa38a3b |
| test_project_mission_execution_http.SelectedHTTPTests.test_03_default_orphan_wrong_permit_and_modes | 4ce5fdf09bc4590a7da7ed66498d15cbcd907941fe3f4968fa38c3659737cd1f |
| test_project_mission_execution_http.SelectedHTTPTests.test_04_stop_after_actual_isa_effect_no_replay | 35976145d05df1ae01b2900947e6bbf7de8e21a98481edf12278448c1524785d |
| test_project_mission_execution_http.SelectedHTTPTests.test_05_stop_during_positive_export_after_real_closure | cedace1ff628c600b34c8c9cf1e0d1d5bf66287ca809e68ef9f573a0075eee32 |
| test_project_mission_execution_http.SelectedHTTPTests.test_06_csv_dependency_tamper | d79d846a26254f3aa4fcd3a46331c786f1071140071e3fa945a5fce9dec9daca |
| test_project_mission_execution_http.SelectedHTTPTests.test_07_report_tamper | 06a7585a314d3f7301f9c038c384304ac3c81a361e2adf06170eb718a58318ed |
| test_project_mission_execution_closure.SelectedClosureTests.test_01_actual_full_closure | 585d62d4c394286e97b85749616e9cbe12b7cdd453c407b83699b2f347cd1a8e |
| test_project_mission_execution_closure.SelectedClosureTests.test_02_stop_before_third_decision | 8b0970d943e98dd1f9b7643d8fd5266aa68e679a277bcce7f9107cb7b462fc46 |
| test_project_mission_execution_closure.SelectedClosureTests.test_03_stop_after_actual_report | ba12e1d902783da3cdb8648c1a828a67157f1a04950d1c2c77868d6af279e879 |
| test_project_mission_execution_closure.SelectedClosureTests.test_04_isa_drift_before_finish | 8fffc377da601b6758364e94f387e4b8328f1e1252c3582530bcd870f5c7d816 |
| test_project_mission_execution_closure.SelectedClosureTests.test_05_historical_report_tamper | 867c88d589334afef190a8820fbeddf8c35550de78df9479813157d940f1ac3f |
| test_project_mission_execution_isa.SelectedIsaTests.test_01_actual_isa_receipt_and_numerics | 96d3d9e66b1292acd49f939c3df48ada56d67681ce59c38cd1fac13975432403 |
| test_project_mission_execution.SelectedFirstPhaseTests.test_01_calculator_real_failed_receipt | f10b08faa0b0b665c0794ce3ec26316e1ae38c624f85014e6570749cee190033 |
| test_project_mission_execution_host.SelectedClaimTests.test_01_actual_ready_to_claim | 39b88e11c7938a9e5ee8efad8ab0bf5c08ef3d19af0c9fda2f6d6e5b15a057c2 |
| test_project_mission_execution_host.SelectedClaimTests.test_02_raw_and_global_denied | 9c6048ff05b8126d0adf46b0d0b305c507edfffe7b91b761a3fa76a97fc131bf |
| test_nazent_actual_offline_demo.OfflineDemoTests.test_01_actual_claim_loop_receipts_download_tamper | 4546c39695b846112271a0b0da5bd7b170dd84b2d882f62d443efbecb8216bfe |
| test_nazent_actual_offline_demo.OfflineDemoTests.test_03_fresh_actual_stop_before_claim | 9e4e7807797c28d6027d202fe5cbaca4e100b9e7a63d4a5544ac73acd67fc8c9 |
| test_project_mission_handoff_http.HTTPTests.test_actual_post_get_and_exact_wire | e275d46da9c3e51a996f9bb399da46f0a96106da6eebab0b8eca198c72a181a4 |
| test_project_mission_handoff_http.HTTPTests.test_mismatched_pair_mid_handle_before_any_owner_or_io | 03431d9ad6497b0b5119c269152596834bb8775dae2f5b88820b59bde7012334 |
| test_project_mission_handoff_http.HTTPTests.test_canonical_parser_framing_body_and_auth | 30bbd11a014f098388b0eff473668ae2656de871a21ec47fbd2b754e06768cfc |
| test_project_mission_handoff_http.HTTPTests.test_independent_permit_required_and_owner_stale | 2d8f7b261812dd612bff00747d7899151f6222feba5e7704566506f2a2769689 |
| test_project_mission_handoff_http.HTTPTests.test_hold_after_invocation_never_repeat_even_no_effect | 69d6aa0e4fb37b412295ddd3a26c022d04123336ffe73e80a8e8e0af12b2a32c |
| test_project_mission_handoff_http.HTTPTests.test_actual_collision_then_no_replay | 1bd7ebc42f6ca00f8eb12a77cba2ac62551961472f1671334ae46488f5315e14 |
| test_project_mission_handoff_http.HTTPTests.test_export_refusal_after_actual_effect | 47bfe0ffe36fc1d0555bdec26b98efabefa4007eb5827de728a0b583f16dc232 |
| test_project_mission_handoff_http.HTTPTests.test_post_export_current_revision_fence_and_historical_get | 3bc279b71c529303827e057a050540babd25a4316254cf96735e5d9b4947fc9a |
| test_project_mission_handoff_http.HTTPTests.test_token_and_stop_late_fence | fa28646af8d152ca1b83ab066ea71969888c8ab6b475cfe0e97430a4ec8efcbb |
| test_project_mission_handoff_http.HTTPTests.test_lost_wire_and_sticky_legacy_fences | 650195766f8c2648c0bc9dc9e026d6d7b2258995433dc98bfc27f0e9e0e672ac |

Actual wrong pair/MID/handle and wrong framing/auth/enum denied before
owner/database/content spies; old B1/B2 recipe denied at injection.
Missing, stale, orphan, C/D and closing deny. STOP during actual ISA
effect leaves calculator failed and ISA started, no positive terminal,
503 UNCERTAIN; later 403 STOP, run once. STOP during export of actual
completed terminal results in 503 UNCERTAIN even though actual anchored
state is complete; no reissue or fake positive. CSV tamper denies all
terminal/artifact reads; separately report tamper injected AFTER actual
artifact export check, before response: 503 HOLD with no attachment;
subsequent terminal/download denied, original anchor unchanged.
No reported physical cleanup or STOP persistence for uncertain effect.

Earlier preliminary fresh positive raw
9ebb16314312d1d218447efd9998909cc382f5536c7899abeacf01a1d35ce2b3;
final reevaluation after tightening binding admission and late artifact
tamper oracle used new fixture, no earlier effected MID reopened.

No runtime activation, listener/browser/native/real profile/model/provider/
credentials/network/payment/repin/main/merge/CI. I6 UNKNOWN/HOLD and B467
HOLD unchanged. Next possible user-visible UI slice requires independent
operator mandate; this private route does not authorize actual START.
