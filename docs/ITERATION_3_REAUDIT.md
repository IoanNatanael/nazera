# NAZERA — Core Iteration 3 reaudit handoff

**Status:** defect-remediation candidate. Iteration 2 remains NO-GO. No release, no integration into main, no activation, no work on v0.13.1. Independent reaudit and Project Control authorization still required.

## Scope and pinned base

Public annotated v0.12.3 as specified by Project Control: commit `2defa6805b9d2243957f5792107cf2bccf383d24` (PR #12). The exact commit was retrieved via GitHub. Its release reader modules were reconstructed locally from retrieved source and their Git blob identifiers independently recomputed:

| File | Git blob SHA-1 |
|---|---|
| experience_journal.py | 43cc47b7922d65d7b5b3582b5ed3440cce0f7055 |
| evidence_integrity.py | 961c675c3d18b029feb94ac84179d6f6a8b6caf0 |
| identity.py | 4130efe2cedcee5b9cd9105d8d5ca55eac53d8f2 |

These files are supplied separately as a pinned test reference, not as changes to the producer. The user PC audit directory was inaccessible. Git CLI clone failed (DNS), so no full checkout, no Windows run and no full repository suite are claimed. No live inference, network API or native solver was used for tests.

## D1 — wire incompatibility

Iteration 2 was re-executed against a synthetic journal read through the actual release reader. It failed with `ContractError: reader page mismatch`, zero experiences, zero evidence and zero cursors. Both direct wire validators failed with `missing or unknown fields`. Source SHA-256 stayed unchanged.

Iteration 3 accepts the producer's actual `read_after` dictionary with `experiences` and `next_cursor`, and the `1.0` schema. The old nominal Page and old synthetic vocabulary remain strictly fixture-only. The public validators now also accept exact release projections. Cursor values are never interpreted by the consumer. Evidence is obtained separately with `get_evidence(evidence_id, revision=1)`; evidence payloads without a revision are retained without adding a field to the original. The internal revision is the explicit request revision supported by the pinned release. `None` is not an evidence record. Unresolved reference IDs are retained explicitly. Source-specific internal evidence keys prevent cross-source collisions. Release payloads remain canonical and immutable for audit.

### No epistemic upgrade

| Release information | Internal handling |
|---|---|
| succeeded / failed / unknown / cancelled | corresponding action state, not final mission verdict |
| not_assessed / uncertain | UNVERIFIED / INCONCLUSIVE internally; exact original preserved |
| mission status absent | UNKNOWN; no assumed mission completion |
| observed / recorded verification records | original metadata preserved, no PASS/FAIL attestation manufactured |
| recorded digest | retained, not an independently verified artifact or claim |
| observed provenance | conservative PARTIAL; independence UNKNOWN |
| metadata_only, artifact_ref null | no raw artifact access, no learning authorization |
| legacy/incomplete, missing refs | retained, not promoted |

The release input is deliberately observation-only in this candidate; no automatic eligible extraction/validation is claimed from those metadata-only rows. The legacy fixture policies still exercise candidate and authority behavior. New host-supplied eligible evidence and terminal mission context would require approved integration, not an invented attestation in the adapter.

`audit/release-reader-capture.json` records a real-reader synthetic run: 4 initial experience records (including an auxiliary decision terminal), 1 evidence record, 0 lessons. The original source SHA-256 is unchanged by both versions' import attempts. After a real `append_usage_revision` call, restart imports one new revision, retains original revision 1, leaves `unknown` and `not_assessed` unchanged and stores `usage.requests=1`. Counts become 5 experiences and 1 evidence. This capture is not the user's supplied capture: IDs and sequence positions differ because we independently generated a new journal.

The automated interruption test raises a SQLite error after the cursor update but before commit; revision and cursor both roll back. Retry imports exactly one revision. A separate two-reader test races the same page; only one commits, the other sees the compare-and-swap failure. The source remains read-only. Budget reservations are conservative and are not refunded on failed attempts, as before.

## D2 — T18 cross-mode historical reuse

The original Iteration 2 archive was extracted separately and its fixture used to validate `18 + 2 = 20` in SHADOW. SHADOW returned zero, ACTIVE on the same database returned one, and history was unchanged. This reproduction is recorded in `iteration2-reproduction.json`.

Schema 3 introduces a persistent, append-protected `learning_scope` singleton. SHADOW and ACTIVE cannot share a learning database or adopt the other mode's history. A new ACTIVE experiment requires an independent database, a pre-recorded baseline and explicit host authorization; no copy or adoption mechanism is provided. Retrieval rechecks the persisted mode and baseline. T18 now refuses ACTIVE construction on the SHADOW database, including after restart. Normal SQLite updates/deletes of the scope are blocked. As before, privileged arbitrary Python/filesystem/SQL access is outside the core's trust boundary.

An actual SQLite database created by the original Iteration 2 was migrated, not just a newly created schema-3 database. Schema became 3, scope `LEGACY_UNCLASSIFIED`, ACTIVE refused, decision history byte-equivalent at the logical record level, no foreign key violations. Populated legacy databases remain available for audit/OBSERVE but cannot start SHADOW or ACTIVE. This conservative quarantine is a technical decision; no history is deleted. Use new databases for approved experiments. Separate test fixtures now construct ACTIVE directly for positive retrieval; the prior cross-mode positive expectations were intentionally corrected, not dropped. SHADOW tests remain distinct.

## Reproduction instructions

In a temporary directory, extract Iteration 3. For the component reader suite, extract the separately supplied reader reference ZIP to a directory, or use the exact full v0.12.3 checkout. On Windows CMD:

```cmd
set "NAZERA_RELEASE_READER_DIR=C:\path\to\v0.12.3-reader-reference"
py -3 -B -X utf8 -m unittest discover -s tests -p "test_learning*.py" -v
py -3 -B -X utf8 -m learning_core.demo
```

Linux:

```sh
NAZERA_RELEASE_READER_DIR=/path/to/v0.12.3-reader-reference python3 -B -m unittest discover -s tests -p 'test_learning*.py' -v
python3 -B -m learning_core.demo
```

Point `NAZERA_RELEASE_READER_DIR` at the **full pinned checkout** to enable `test_actual_demo_no_inference`. The test verifies pinned reader/engine/fixture Git blob hashes, creates an isolated temporary profile, blocks inference and runs the actual demo. That full-checkout test was **not run here**. A missing optional reader reference causes the actual-reader test classes to skip; an explicitly selected source with a wrong blob fails. Test reference sources are not meant to be added to the product tree.

## Result and remaining acceptance gates

Executed Linux x86_64, Python 3.13.5, SQLite 3.46.1: **83 collected, 82 passed, 1 skipped (full demo checkout unavailable)**. Actual release-reader component: 5 passed. T18 and scope/migration defense: 3 passed. Original regression tests: 74 passed (fixture mode changes and schema expectation updated; no unsafe cross-mode retrieval expectation retained). Standalone demonstration: independent SHADOW and ACTIVE experiments produce 2 validated, 1 refuted, 1 uncertain, with refusal of the SHADOW database in ACTIVE. No real baseline or performance improvement claimed.

Before accepting integration, Codex/Architecture II must independently run the suite on Windows and Ubuntu, actual release demo, user's audit scripts, full `ci_check.py`, permission and host-isolation checks. Reevaluate other defects if separately reported. Do not copy source-profile data, raw artifacts or test logs into Git. No release authorization implied.
