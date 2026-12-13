# M-022 — RM-I1-R1 corrective foundation

Repository: IoanNatanael/nazera. B2 commit `166dfeea9a2bbfbe0b26fbb65b8369c19e847859`, tree `4c6d83c5f70aa39fea7a10f4a70d108d60125c35`. Original M-013 archive SHA-256 `117caf15a6cf6d3fc5c113274d6767015adfb434d422c5f06d78ac6c244469ec`, 27898 bytes; immutable original retained. R1 is a distinct local candidate, not an accepted release.

## Normative sources and scope

M-019 recovers M-012 Revision 1.0 sections 2–7, 10, 12, 18–20 and 24, including all 15 original test-family names. M-019 explicitly says exhaustive test protocols were not defined. The complete M-020 report, including verbatim F01–F06, could not be retrieved; its correction table, nine PASS/four PARTIAL/two FAIL matrix and C07 wording were recovered through prior-conversation context. C07: “Completarea testelor afectate și demonstrarea integrării aditive pe B2”. The normative extract is supplied separately as retrieved text, not rewritten as a new normative document. M-020 closure remains subject to review of its missing full text. M-019 also leaves RMS/RM-ST individual formulations outstanding. No claim of independent qualification.

Only the original six added repository paths change in R1 (four package modules, focused test and this document). No B2 path is edited. This record supersedes the provisional M-013 contract description; M-013 itself is preserved. No runtime, Learning, authority, SQLite, identity, quota, network or provider integration. No RM-I2 stubs. B03 OFF PASS, B04 LIMITED ACCEPTANCE, EIG integral NOT ACCEPTED, Learning OFF, Restricted and free-only are unchanged by this delta. No operational readiness or authorization can be derived from this package.

## Corrective interface and design decisions

### C01 — Version and units (M-012 §4.1)

`contracts.VERSION == REASON_CODE_VERSION == 'rm/1.0'`. `Unit.MILLIWATT_HOURS` (`mWh`) is the Energy quantity unit; other integer units include requests, tokens, bytes, ms, neurons and cost_micros. `ReasonCode` is a closed enumeration for this contract version, not free text. Observation explicitly carries `reason_code_version`; WeightedScore uses the same vocabulary and package contract version. Concrete enum names are local implementation choices where M-019 does not define a literal vocabulary. Preserve M-013 bounds (0..2^53−1, scores 0..10000, weights sum 10000), strict integers excluding bool, no float, NaN, infinity or implicit unit conversion. Money is `CostEstimate(amount: Observation[COST_MICROS], currency: str)` with explicit three-letter uppercase currency syntax, not a currency registry. No cost conversion or reservation algorithm in I1.

### C02/C03 — Observation and time (M-012 §4.2, §4.3, §7)

`Observation(value, unit, knowledge_state, source_kind, source_ref, observed_at, valid_until, method_revision, reason_code, reason_code_version='rm/1.0')`. SourceKind: configuration, ledger, catalog, API, measurement, benchmark; enumerated. Source references are caller-supplied sanitized opaque identifiers, never dereferenced; syntax alone does not establish authenticity. ESTIMATED requires a method revision. UNKNOWN/NOT_APPLICABLE require absent value and explanatory reason; their meanings are distinct. Known zero remains a value. UTC ISO 8601 with explicit `Z` or `+00:00`, mandatory seconds, up to 6 fractional digits, normalized to fixed microsecond UTC `Z` spelling; invalid calendar dates, naive timestamps and non-UTC offsets rejected. Explicit `as_of`, half-open interval `[observed_at,valid_until)`. `Freshness` FRESH/FUTURE/EXPIRED/UNKNOWN is temporal only, not eligibility. Missing expiry is UNKNOWN, not unlimited freshness. A fresh UNKNOWN observation still has no value. `current_at()` is only a temporal convenience. `CostEstimate.confirmed_free_at(as_of)` requires KNOWN 0 and FRESH, and does not authorize an effect. No automatic TTL or system clock reads.

### C04 — Identity (M-012 §5)

`ResourceKey(kind, provider_id, native_id)` uses strict case-sensitive native identity and explicit `MODEL_LOCAL`, `MODEL_CLOUD`, `SPECIALIST`, `TOOL`. Provider identifiers retain M-013 restricted lowercase ASCII syntax; no implicit normalization. `ResourceVersion(revision,config_digest,adapter_revision)` is separate from logical identity. `ModelFamily(family_id,revision,source_ref)` is grouping only, not independent evidence, shared competence or quota identity. `RouteMapping(destination,revision)` is explicit or UNKNOWN/NOT_APPLICABLE; no actual routing. Catalog rejects conflicting descriptors or route mappings, except the existing shared Ollama `local` destination for distinct exact local models with identical mapping revision; this is descriptive and is never a grant. `QuotaScope` retains provider/scope/model identity, no counting or reservation.

### C05 — Descriptor/snapshot (M-012 §6)

`ResourceDescriptor` contains exact key (whose kind is the resource type), ResourceVersion or explicit UNKNOWN, detected/qualified/permitted observations, declared capabilities, input/output modalities, adapter and qualification references, administrative state, family, context/output limits, quota scope references, configuration digest, settings revision/digest, and route mapping. Known qualification requires a reference; model-family and LLM limit applicability checked. Version and configuration digest agree. `Catalog` immutable sorted descriptor tuple; identical duplicates collapse; conflicting duplicates reject. `get(key)` exact, `fingerprint()` versioned canonical SHA-256. No automated discovery.

`ResourceSnapshot` contains snapshot ID, exact resource key/version, catalog/policy revisions, availability (including reason when unavailable), qualification and permission, quota observations (scope, limit, consumed, remaining; same explicit unit), RAM/VRAM bytes, concurrency count, tariff and monetary estimate, latency observations/estimate in ms, approved profile reference, observed_at/valid_until. Unknown/nonapplicable fields represented explicitly; not inferred from absence. Snapshot freshness refers only to the snapshot timestamps, not automatic freshness of its children. No quota arithmetic, tariff conversion, extrapolation or availability decision. Duplicate scope/unit entries and future observations relative to snapshot rejected. Tariff denominator explicit positive quantity and supported unit; no charging. All catalog/snapshot structures frozen; set-like sequences canonicalized.

### C06 — Competency (M-012 §10)

`EvaluationSuite(suite_id,version)`. `CompetencyProfile(model, resource_version, evaluation_suite, settings_digest, profile_id, scores, sample_counts, uncertainty, approval_status, approval_ref, evidence_references)`. Exact model, version/config/adaptor, suite ID/version, evaluated settings digest; each scored dimension has a positive sample count and explicit KNOWN or UNKNOWN uncertainty observation in basis points. References to original evaluations required for scored dimensions. Status APPROVED/UNAPPROVED/REVOKED/UNKNOWN; approved/revoked require approval reference. Profile fingerprint covers all fields and rm/1.0. No automatic approval/updates. `compatibility(profile,descriptor,required_suite)` returns COMPATIBLE/INCOMPATIBLE/UNKNOWN; definite mismatches win over missing data. `weighted_score(profile,descriptor,weights,*,required_suite,approved_profile_digests)` requires approved status, exact fingerprint in explicitly supplied approval set, compatible key/version/settings/suite, and every required dimension. No inferred dimension mappings, no renormalization for missing scores. Score uses exact Fraction(sum(score_i*weight_i),10000), bounded basis-point rational; UNKNOWN has no numeric value. Competency is independent of service availability, qualification and permission; approval set is data whose real authenticity is the future host responsibility. No ranking or execution.

Canonical JSON uses sorted keys, compact ASCII, strict supported types and SHA-256. Immutable contracts and canonical fields are not a general-purpose untrusted JSON decoder. M-019 does not fix literal constructor signatures, every enum token, numeric maximum, reference grammar, uncertainty scale or timestamp precision; these are conservative R1 choices, not verbatim normative fields beyond the recovered text. No backward compatibility of provisional rm-foundation/1.0 serialized profiles claimed; no product consumers or stored profiles to migrate in I1. Original representations and test evidence are preserved in M-013 archive.

## Traceability (M-012 §18.3, original test-family names)

| Test | Formulation (M-019) | M-020 disposition recovered | R1 control |
|---|---|---|---|
| I1-T01 | Import fără efecte operaționale | PASS | AST imports/clock checks, isolated runtime audit |
| I1-T02 | Validarea strictă a tipurilor și limitelor | PARTIAL | C01/C04: all quantity units, enum versions, bad types/ranges/digests |
| I1-T03 | Separarea zero, UNKNOWN și NOT_APPLICABLE | PASS | C01–03: zero cost known versus unknown/N/A/estimated/expired/future |
| I1-T04 | Identitate canonică reproductibilă | PASS | C04: structured canonical key, exact hash, time spelling |
| I1-T05 | Separarea providerilor și variantelor de model | PASS | C04: 4 kinds, provider/case/variant, family/version separate |
| I1-T06 | Refuzul identităților conflictuale | PASS | C04/05: descriptor conflicts and route collisions |
| I1-T07 | Normalizarea inventarului sintetic | PARTIAL | C04/05: complete descriptor/snapshot, typed semantic units |
| I1-T08 | Detectat versus calificat și permis | PASS | C05/06: independent flags/admin state and competency |
| I1-T09 | Conservarea cotelor comune ca referințe | PASS | C05: explicit scope, no quota merging/reservation |
| I1-T10 | Validarea timestampurilor și metadatelor observației | FAIL | C02/03: all metadata, UTC, future/expiry/no expiry |
| I1-T11 | Profil aprobat versus neaprobat | PARTIAL | C06: sample counts, uncertainty, original references, approval binding |
| I1-T12 | Incompatibilitatea modelului, suitei sau configurației | FAIL | C06: exact key/version/settings and suite ID/version, UNKNOWN handling |
| I1-T13 | Scoruri lipsă fără inventarea competențelor | PASS | C06: exact rational, missing score, limits, no dimension inference |
| I1-T14 | Canonicalizare independentă de ordinea intrărilor | PASS | C04–06: reorder catalog/profile/observations/scopes |
| I1-T15 | Nicio modificare a frontierelor executabile B2 | PARTIAL | C07: add-only patch, exact tree metadata projection, full checkout pending |

See accompanying verification logs for actual executions, and manifest for original and candidate identities. Historical nine PASS dispositions are not silently transferred as independent acceptance of changed code; their functional controls are retained and rerun. R1 qualification is limited to the evidence supplied. Full M-020 report missing; complete checkout/Windows, Gitleaks and CI not executed. RM-I2 not authorized. No push, merge, tag or release.
