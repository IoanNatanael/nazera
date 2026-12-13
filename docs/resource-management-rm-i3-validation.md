# M-042/M-043 — RM-I3-R2 validation and normative matrix

M-035 matrix retained below; the M-036 corrective controls are added at the end. Functional qualification only.

Source: approved M-034 Architecture Revision 1.0 §§24–29 and Project Control M-035; M-031 consolidated original RMS/RM-ST requirements. R2 accepted by M-030; no independent RM-I1/RM-I2 campaigns repeated. The new suite uses existing synthetic fixture constructors and accepted pure projection functions to test the new interaction boundary. T15's inventory addition is the only permitted change to an existing accepted file.

| Family | Normative control M-034 | New executable evidence |
|---|---|---|
| I3-T01 | Contracte și politici valide | positive plan and validation; reject malformed weights/versions/refs and policy mismatch |
| I3-T02 | Identitatea exactă a candidatului | foreign snapshot/profile/qualification/pricing/capacity; exact catalog/allowed references; duplicate identity conflict; positive distinct resources |
| I3-T03 | DemandBinding | wrong task/config/need/snapshot and forged sufficient estimate rebound to new digest reject; task minimum checked; positive original |
| I3-T04 | Filtre înaintea rankingului | strong unqualified-by-capacity model excluded; no competitive score; reject direct assessment ranking/plan injection; positive ranking |
| I3-T05 | Restricted și dezactivare administrativă | disabled, Restricted denial, no relaxation; Max cannot override; permitted local resource wins |
| I3-T06 | Constrângeri și permisiuni UNKNOWN | unknown allowlist/free-only/permission and foreign mission blocked; positive explicit scope |
| I3-T07 | Clasificarea datelor și destinația | destination/class/risk mismatch or unknown blocked; positive exact |
| I3-T08 | Context, modalități și capabilități | missing modality/capability/context/output; unqualified output and unknown context; positive exact |
| I3-T09 | Capacity insuficient și UNKNOWN | zero, unknown, missing projection, forged and rebound result, shared conflict and coherent common scope, snapshot-bound projection and foreign context; positive finite headroom |
| I3-T10 | Cost pozitiv, UNKNOWN și expirat | positive/unknown/estimated zero/stale/variant/forged zero, positive snapshot cost conflict; confirmed zero passes |
| I3-T11 | Snapshot și RoutePlan expiry | earliest snapshot, demand, capacity, tariff expiration; exact boundary, stale constraints, current_at |
| I3-T12 | Disponibilitate și deadline | false/unknown availability, cooldown, insufficient latency, unknown duration; positive estimated deadline with slack, informational only |
| I3-T13 | Profiluri aprobate și compatibilitate | unapproved/revoked/foreign suite/settings/snapshot ref; positive exact; math versus coding winners |
| I3-T14 | Praguri și dimensiuni lipsă | strong score cannot compensate other floor, missing required scores, sample minimum, positive two thresholds |
| I3-T15 | Instrument determinist calificat | qualified exact tool outranks stronger model without fabricated competency; unqualified or non-deterministic tool does not |
| I3-T16 | Resurse și familii excluse | excluded key/family, unknown/unspecified mandatory review diversity; positive distinct family |
| I3-T17 | Economy, Balanced și Max | exact approved weights and raw weighted sum; deterministic A/A/B winners, positive-price resource excluded in all profiles, equal zero-price component |
| I3-T18 | Normalizare și scor întreg | fixed reference integer floor/ceiling clamps, bounds and raw weighted sum |
| I3-T19 | Indicatori opționali UNKNOWN | no renormalization, known zero distinct, expired formerly valid optional latency unknown and no hard exclusion; policy mismatch reject |
| I3-T20 | Permutarea intrărilor și departajare | all permutations same digest, canonical key and Q tie breaks |
| I3-T21 | NO_CANDIDATE și BLOCKED | empty, known functional mismatch even with unknown flag, exhausted, mixed blocked, valid alternative and expired global constraints |
| I3-T22 | Justificare și fingerprint | input/constraint/policy/snapshot/assessment evidence, P50/P95, deterministic digest and reason; different source changes digest |
| I3-T23 | Import, planificare și alternative informative | AST dependency/effect restrictions, no execution APIs, immutable inputs, positive informative ordered alternatives; runtime audit harness |
| I3-T24 | Conservarea B2/R1/R2 și contractelor | 12 exact unchanged R2 overlay blob IDs, invert single T15 line to exact R2 preimage, 7-file module inventory; authorized T15 conservation check; full B2 external tree proof |

The manifest and per-run raw logs outside the repository patch bind actual executions to the exact candidate. T24 in a detached tree verifies the overlay and inventory; full B2 pin branch requires a real checkout and is not equivalent to this run. Recompute the Git tree from complete B2 metadata + exact overlay in the delivered proof, then use the read-only full object verifier on the independent evaluator's exact B2 Git repository. The 185 real B2 blob bytes are not locally materialized here. No full historic suite is run by the M035 harness. An independent Docker/Windows/full checkout run remains a later qualification, not an asserted result of this implementation.

## RM-T11–16 and TR-C01–10

| Requirement | Evidence families | Disposition scope |
|---|---|---|
| RM-T11 Ranking determinist | T17–22 | functional I3 |
| RM-T12 Eco, Balanced și Max | T17–19 | functional I3 |
| RM-T13 Competențe specifice domeniului | T13–14,T17–19 | functional I3 |
| RM-T14 Selecția instrumentelor deterministe | T15 | functional I3 |
| RM-T15 Excluderea familiilor la review | T16 | informational diversity, not epistemic independence |
| RM-T16 Indisponibilitate înaintea execuției | T05–06,T09–12,T21 | informational planning, no actual operation |
| TR-C01 Filtre obligatorii înaintea rankingului | T04–16,T19,T21 | functional I3 |
| TR-C02 Selecție deterministă | T17–22 | functional I3 |
| TR-C03 RoutePlan fără autoritate | T04,T22–23 | informational |
| TR-C04 Identitatea exactă a rutei | T02–03,T22 | P — operational binding I4 |
| TR-C05 Fallback delimitat și autorizat separat | T04,T22–23 | P alternatives only; operational D I5 |
| TR-C06 Fără replay automat | T23–24 | C, no new effect/replay |
| TR-C07 Revocare și Emergency Stop | T06,T11,T23–24 | C; authoritative effect enforcement I4–I5 |
| TR-C08 Diversitate distinctă de independență | T16 | informational |
| TR-C09 Learning OFF și Shared Experience 1.0 | T23–24, tree | C, not a new CLE gate |
| TR-C10 Restricted | T05–06,T23–24 | informational filter and preservation |

## M-031 RMS / RM-ST individual matrix

O = applicable functional obligation in I3; P = applicable informational part only; C = preservation of existing boundary. RMS-09 P for informative alternatives and D for operational fallback. The original security criteria remain unchanged and no operational PASS is claimed. Mapping preserves M-034 §26; no new parallel RM-ST test campaigns.

| RMS / RM-ST | I3 | Evidence families | Scope |
|---|---|---|---|
| 01 | C | T23,T24 | no new execution/authority |
| 02 | O | T04–16,T19,T21 | filters before rank, no ineligible recommendation |
| 03 | O | T05,T06,T23 | projected Restricted and scope; real launches/reservations deferred |
| 04 | P | T02,T03,T22 | exact informational binding; actual request/receipt I4 |
| 05 | P | T09 | consume coherent R2 estimate; admission I4 |
| 06 | P | T09,T23 | shared projection coherence; concurrent reservations I4 |
| 07 | P | T09,T23 | no writes/refunds or duplicated consumption; persistent reconciliation I4 |
| 08 | O | T10,T17 | Free-only projected cost, no monetary authorization |
| 09 | P/D | T04,T22,T23 | ordered alternatives only; operational fallback I5 |
| 10 | C | T06,T11,T23 | no interference with revocation/deadline/stop; I4/I5 |
| 11 | C | T23 | no replay/refund; recovery I4/I5 |
| 12 | O | T07,T22,T23 | exact projected data/destination, minimized references, no network/credential access |
| 13 | O | T13,T14,T16 | approved scores only; no updates |
| 14 | O | T17–22 | deterministic result and trace |
| 15 | C | T23,T24 | baseline and OFF preserved |

Source obligations not newly tested: operational grant issuance/authentication, actual reservation and consumption, transport/destination enforcement, real provider availability, revocation, Emergency Stop, restart recovery, execution and fallback. Accepted M028-A01–12, M026-F01–03 and M029-F01 remain conserved by byte identity of the six R1/R2 modules, plus R2 consumption interaction checks; no retrospective extrapolation to operational capabilities. B03 OFF PASS, B04 LIMITED ACCEPTANCE, EIG integral NOT ACCEPTED, F3-01–12, Learning OFF, Restricted, Free-only retained.


## M-042/M-043 — focused M-036 corrective evidence

Source: M-040 transfer of M-036 §5.2, §9.2, §10.2, §13–15; Project Control M-042/M-043. Four independent test methods supplement the unchanged 24 original I3 families. The raw logs and artifact verification, not this table, record executions.

| Control | Requirement | Executable evidence |
|---|---|---|
| I3-R01 | M036-C01 | RAM, VRAM, concurrency contradictions (including sufficient-but-different comparable readings), unknown/missing/stale/estimated/NA relations, timestamp mismatch, smaller physical bound, wrong/duplicate/conflicting bindings, eligible alternative |
| I3-R02 | M036-C01 | consistent total/used/remaining for all three hardware metrics, distinct sufficient ceilings, reservation accounting unchanged, expiration, canonical bindings and fingerprint, missing positive demand inventory |
| I3-R03 | M036-C02 | past and exact-boundary deadlines with empty and nonempty inventories; future/NA empty inventory and legitimate future selection |
| I3-R04 | M036-C03 | all optional scores unknown, partially known score without renormalization, explicit reasons, known model, genuine tool NA, mandatory unknown excluded |
| C04 | M036-C04 | original ZIP hash/manifest and exact existing 19-file overlay, five-file delta pre/postimages, clean patch replay, projected Git root from 185 B2 identities, byte conservation of six accepted modules, archive inventory and SHA-256, frozen replay log |

The 28-method run is not an independent acceptance gate. M036-Q02 full checkout, actual B2 blob byte verification, full T15 host-pin branch, Docker/Windows/CI and M-037 SECURITY remain outside this run. No M-037 findings are declared closed. No RM-I4, real tools, release or authority introduced. Learning OFF; Restricted; Free-only.
