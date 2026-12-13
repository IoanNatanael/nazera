# RM-I4 P1 — Passive Host projection contract (M-093 draft)

Status: proposed implementation, NOT_RUN; M-092 documentary P1 accepted.
Base: M-091 bfb79f52bd7c4764798cbd773d74c2fbbf78f079.
Base tree: f3315cd8c52b538d2f2db080ec6ef0354e692c49.
B2: 166dfeea9a2bbfbe0b26fbb65b8369c19e847859 / 4c6d83c5f70aa39fea7a10f4a70d108d60125c35.
Learning OFF; Restricted; Free-only; no runtime connection.

Normative source: [M-092 Rev1.0](https://github.com/IoanNatanael/nazera/issues/38#issuecomment-7682032861)
and [P1 disposition](https://github.com/IoanNatanael/nazera/issues/38#issuecomment-7682237565).
[M-093](https://github.com/IoanNatanael/nazera/issues/39) authorizes textual draft only.
The accepted rm/1.0 and router/1.0 interfaces, M-043 corrections and M-091
cumulative qualification are preserved. No new historical normative text.

## Ownership and boundary

- Host composition owns the actual mission/task, scope, source acquisition,
  approval records, demand bounds and complete adapter-specific dimensions.
  P1 uses only detached synthetic records constructed by a test owner.
- ApprovedContext is a distinct, immutable synthetic expectation. It identifies
  the approved task and source set, exact ranking policy digest/revision, approved
  scope, resource expectations, independent required counter and billing coverage,
  and approval lifetime. It is not created by evaluating SourceView.
- SourceView is the supplied detached normalized record set, including the
  grant projection (not a grant) and ranking-policy value. No public deserializer,
  endpoint, caller-provided executable callback, or self-attestation interface.
- RM-I1/RM-I2 validate and estimate; RM-I3 alone filters and ranks. The adapter
  cannot approve competence, reserve resources, settle usage, issue a receipt,
  execute a plan, or authorize effects. Existing product Host, ExecutionAuthority,
  SecurityControl and provider adapters are not imported, called or altered.
- Frozen records, exact types, source references and digest comparisons establish
  synthetic consistency only. Arbitrary Python code/memory access is outside this
  boundary. Source authenticity, protected policy selection, actual grant and
  approval status and effects must be proven at a later approved Host seam.

## Public-to-internal Python interface (no runtime entry point)

project_request(task_context, source_view, approved_context, *, as_of)
returns the accepted RoutingRequest or raises ProjectionRefused with a fixed
diagnostic code. preview_plan takes the same arguments, calls project_request
and then the existing router.plan exactly once, returning its information-only
RoutePlan or controlled refusal. No fallback or second ranking. No wall clock.

P1 is bounded to one or two synthetic text-model alternatives for one task.
Neither model availability nor real provider qualification is claimed. Empty or
incomplete expected source sets are refused, not recast as a valid empty catalog.
Missing/contradictory global evidence yields a controlled refusal; existing
candidate eligibility and negative decision semantics remain in the Router.
No new status or reason-code vocabulary is imposed on the Router; adapter-only
refusal codes are fixed diagnostic labels, never authority or raw payloads.

## Field mapping and reuse

| Detached source / expectation | Mapping |
|---|---|
| TaskContext.task, source_ref | Existing TaskRequirements; exact task digest compared with both source and independent approved context. Preserve modalities, floors, exclusions, classification, profile, deadline and operation minima. Text-only, no deterministic tool leaf in P1. |
| SourceView.grant_view and ApprovedContext.scope | Existing RoutingConstraints projections. Require matching mission, policy revision, classifications and explicit Restricted/Free-only. Intersect exact ResourceRef, destination, capability and approved profile digest sets; never broaden a scope. A denied/empty intersection is not repaired. |
| ApprovedContext ranking_policy_digest/revision vs SourceView.ranking_policy | Existing validate_policy and canonical policy_digest; independent expected digest, matching revision/profile and current approval interval required. Ranking revision is distinct from the grant/security revision. No default or synthetic production TTL. |
| CandidateExpectation and CandidateSource | Exact record reference, ResourceRef (model/version/config/settings/adapter/destination), snapshot ID, qualification ref/source and pricing source. Catalog from the exact declared one-to-one candidates. No arbitrary routes. |
| Qualification/profile | Existing QualificationEvidence and CompetencyProfile, unchanged source values. Filter intersected approved digests to already-approved compatible profiles with matching snapshot profile reference; do not mint approval. Existing Router enforces required dimensions/sample floors; optional UNKNOWN remains UNKNOWN/zero where applicable. |
| Demand and requirements | ResourceDemand from explicit synthetic leaf bounds; compare independently declared demand fingerprint and task digest, require exact expected requirements and actual counter coverage. CapacityRequest.scope_inventory_complete is asserted only relative to the independently declared synthetic inventory. No tokenizer, new quota math or invented limits. |
| Ledger / snapshot counters | Keep direct QuotaProjection readings and original accounting/window semantics; construct snapshot projections via projection_from_snapshot and explicit outstanding/basis. Reject duplicate/missing/extra readings, conflicting shared semantics. Router independently checks shared readings and hardware relations. estimate_capacity called separately per alternative, not a simultaneous batch or reservation. |
| Pricing and required billing | Existing Pricing/TariffLine and independent billing dimensions passed to estimate_cost. Missing/unknown/estimated/positive/stale evidence cannot certify free; no subscription/free label accepted. |
| Telemetry and validity | Preserve original snapshot and observation times, cooldown, hardware relations and qualification. Explicit as_of; source/approval/grant/approved scope current, earliest validity constrains request; demand binding limited by demand/snapshot/constraints. Reject readings later than declared source epoch. Use approved TelemetryPolicy and latency; availability/freshness/hardware and actual eligibility evaluated by existing Router. |
| Decision and evidence | DemandBinding.from_inputs, Catalog.fingerprint, RoutingRequest, RoutePlan. Constraint source_ref is a deterministic opaque digest of task/source/grant/scope/approval references; original references remain in composition records, not an attestation. Policy/request/plan and evidence digests/snapshot refs are the existing informational trace. No raw prompt, secret or provider payload field introduced. |

The approved context's demand digest and required counter/billing inventory
are fixed by the synthetic fixture owner before evaluating source mutations.
They do not prove complete coverage for any production provider. In P1 the
test leaf explicitly declares request/action/call/total-token grant ceilings,
local request ceiling, supplied provider/shared scopes where applicable, and
input/output token tariff dimensions. No claim that these are all real provider
limits. The local fixture's RAM/VRAM/concurrency demand is UNKNOWN where not
declared applicable; existing hardware requirements and relations are preserved
if supplied, and no positive hardware demand is silently removed. Fixture
builders reuse existing synthetic RM tests and discard their computed outputs;
the new adapter computes its own projections via accepted pure interfaces.

## Proposed focused tests — all NOT_RUN

| M092 control | Draft unittest method | Expected evidence |
|---|---|---|
| P01 | test_P01_complete_detached_projection | Complete source, existing request/binding/cost/capacity, SELECTED by existing Router. |
| P02 | test_P02_required_source_and_composition | Missing/outside declared source, self-asserted mapping, absent approved context: refusal. |
| P03 | test_P03_exact_resource_version_and_qualification | Settings/adapter/qualification mismatch refused; exact local identity retained. |
| P04 | test_P04_independently_approved_policy | Independent digest/revision, altered valid policy/telemetry, missing or expired approval refused. |
| P05 | test_P05_approved_profile_and_optional_unknown | Approved compatible positive; revoked/unapproved/mismatch/missing mandatory excluded; optional UNKNOWN preserved. |
| P06 | test_P06_explicit_time_no_lifetime_extension | Explicit clock, future/expired source/demand/snapshot/approval refused; source epoch contradiction refused; expiry capped. |
| P07 | test_P07_task_demand_and_expected_counter_coverage | Wrong task/settings/demand or missing counter/readings refused; actual task minima and hardware relation mapping enforced. |
| P08 | test_P08_shared_snapshot_accounting_and_disabled_zero | Coherent shared alternatives and snapshot projection positive; conflicting readings/basis, missing snapshot reading and configured disabled zero nonpositive. |
| P09 | test_P09_explicit_complete_free_tariff | Complete known zero positive; positive/unknown/estimated/expired/incomplete tariff nonpositive. |
| P10 | test_P10_restricted_scope_permissions_and_deadline | Restricted/free-only/classification and scope intersection, permissions and deadline preserved. |
| P11 | test_P11_canonical_trace_and_no_raw_payload | Canonical equivalent input yields equal plan and existing trace digests; no raw payload/receipt field. |
| P12 | test_P12_passive_shape_pins_and_lf | Static imports/call shape, exact 19 RM working-file blob pins, three LF paths, unchanged prior attribute rules, informational plan. |

No test execution or syntax compilation in this mandate. P12's source-shape
checks are not an OS sandbox proof. Test-only file reads are for conservation;
the adapter never reads files. The .gitattributes rule-list comparison is text
only (the attributes file itself may have platform checkout line endings);
it is not a normalized hash claimed as byte evidence. The 19 RM file pins
are checked over actual raw bytes, no normalization. Full 185/185 B2 path/blob/
mode comparison and all six T15 checkout pins, exact projected vs actual tree,
and preservation of historical assertions are independent qualification gates.
Only focused P1 and affected compatibility checks after separate authorization;
no rerun of accepted historical campaigns or CI in this mandate.

## Exact change budget and future gates

Three new files: rm_host_projection.py, tests/test_rm_host_projection.py,
docs/rm-i4-passive-contract.md. One existing file changed: append only those
three explicit LF rules to .gitattributes (preimage blob
47e15777a43c86ed73b8303ecc6d493a0645b90e); preserve 19 previous rules.
No changes to RM-I1-I3 modules, docs, tests, B2 files, runtime, dependencies,
test discovery, protected authority, version identity or roadmap. Expected
208 blobs, not an integrated or qualified tree. No branch or Git ref writes.

P2 must identify authorized production-owned acquisition points, real source
completeness, exact approved protected ranking/telemetry policy, and current
approval/qualification before any operational claim. F01/F02 remain OPEN for
production. No inferred closure from this passive fixture or M-091's green CI.
P3/P4 (effectful integration and qualification) and I5/I6 remain unauthorized.
Any necessary scope change requires Project Control; no silent expansion,
legacy fallback, provider/ledger access, or security-control modification.

Next: independent review of the exact textual draft and separately authorized
local focused qualification. Record actual test/environment/tree/byte evidence
before acceptance. No self-acceptance, push, merge, CI or release.
