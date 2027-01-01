# NZ740 — production project-metadata anchor review, HOLD

Exact product source: c3094209c9bd6b0caba8cf3b93d7b23e17f47775,
tree d3bf1bcf17fa87bfecf8592f4565c972ea85528f. NZ738 preflight is
intentionally HOLD-only. This review changes no runtime, fixture policy,
anchor codec, catalog, storage, grant or UI. It is not a production proof.

## Why comparison cannot be safely implemented against the current host

- `security_state.py:408–453 snapshot/ledger_v1` hashes only the declared
  execution ledger tables (plus recognized optional CLE/revision relations
  and RELATED stores); project metadata is not in this digest.
- `_metadata_parts:1485–1601` is the actual canonical metadata digest:
  exact catalog, bounded typed rows and canonical framing of all project
  metadata schema/rows, all roots, conversations, drafts and messages.
  It delegates exact catalog validation to `_catalog:1449`, and uses the
  project Store validators. With no fixture it still selects the *classic
  fixture catalog* `project_native_transaction_owner._FULL`, not a contract
  for current production. In particular `autonomous_engine.db:34–40`
  adds agent missions/events and `experience_journal` adds journal metadata;
  the continuation, CLE, and revision families are independently versioned.
  Do not admit extras by prefix or subset, or claim a reviewed production
  schema by reusing the classic fixture exact catalog.
- `_fixture_mode:1634` returns 1 for an ordinary host. `_validate_pair:
  1685–1700` uses `SnapshotPair(ledger_v1, metadata_digest)` **only** in
  fixture mode 2; production validates schema 1. The schema-2 JSON decoder
  at 1623 knows only the pair shape, not who produced it. A copied marker
  is not proof of production mode. `_require_policy_owner:625` and
  `FixturePin:655+` bind protected fixture paths and owners; never reuse,
  recreate, strip or bypass these for production.
- `read_transaction:2623–2705` is the real read-only, mode=ro/query_only,
  DELETE-journal owner (anchor validated at entry and exit, closes before
  return). Crucially, a non-null `SnapshotPair` reference is rejected
  without a fixture, even if the caller demands a reference. A production
  read with a legacy marker cannot establish metadata authenticity.
- `HostConnection.commit:2139+` takes its normal production branch when
  `_fixture is None`; it compares `snapshot` and writes the legacy
  anchor. `_fixture_commit:2256+` has different paired/mutation ownership
  checks; do not make a new production read artificially accept schema 2
  while generic writes still have legacy semantics. Likewise do not call
  the base sqlite3 methods on a HostConnection to bypass validation.
- `project_session_preflight.py:158–213` already rejects fixture and unknown
  anchors and returns HOLD for coherent legacy digest/scope observations.
  Its trusted ports are unimplemented and do not provide authorization.

An additional pure comparison of two caller-supplied digest strings would
not close any of these gaps. It would have no evidence of the exact host,
catalog, snapshot, mode, or independent provenance. No new generic
fixture or production comparison implementation is delivered.

## Minimal next code change, separately reviewed before execution

1. **Production reader/owner mode**: extend the existing owning host,
   not the browser or a second DB owner, with a *new versioned, explicitly
   production* read-review contract. It must bind the already selected
   StoragePaths, actual current profile/workspace/database identities,
   held lock objects and process/session generation. Use fresh independent
   root proof/recheck against persisted root anchors, peers and complete
   native exclusions, exact project/conversation ID and revision. Recheck
   owner and STOP before beginning, after coherent validation and after
   transaction exit; stop/loss invalidates the outcome. Never call
   session_paths() as a probe, acquire missing locks, or adopt an active DB
   through a raw connection. Native ownership/ancestry qualification on
   the target precedes a real-profile read. No owner implementation exists
   now; missing/inaccessible observation is HOLD.
2. **Exact production catalog and canonical digest**: factor the existing
   _metadata_parts canonical row stream only as needed to accept one
   explicitly reviewed production catalog via the new internal host mode.
   Keep the existing fixture/legacy callers, catalog, and digest bytes
   unchanged. The reviewed production catalog must include the exact
   selected host's ledger, project, journal and permitted optional schema
   variants as appropriate, with all table/index SQL checked and foreign
   keys, temp objects, attachments, encoding and journal policy checked
   in the same snapshot. Unknown/partial/extra objects remain HOLD.
   Reuse actual typed row checks and explicit bounds; size/STOP latency
   requires separate native evidence. No second digest implementation,
   row filtering by requested project, unbounded raw transcript output,
   or direct raw production sqlite3 connection. The whole canonical
   metadata digest protects all projects; only the selected scope may be
   projected on a successful, separately approved read.
3. **Independent prior reference and anchor mode**: design an explicit new
   production-format anchor/owner mode distinct from both legacy schema 1
   and fixture schema 2, using the existing ledger and metadata digest
   algorithms, exact reviewed catalog version and versioned provenance.
   Do not infer the mode from editable sidecar bytes. Independent reference
   must already exist outside the DB+anchor rollback domain; bind it to
   the persistent profile/database identity, catalog/digest domain,
   owner generation/explicit independently observed session rebind, scoped
   root/project/conversation revision, and exact ledger+metadata digests.
   A current legacy digest or a newly calculated untrusted metadata hash
   is not that reference; an old fixture reference is not eligible.
   Restore of DB+anchor+reference together still lies outside this
   guarantee unless protected independent storage is separately proven.
4. **Read-only comparison**: add a new explicit internal branch to
   read_transaction (not a permissive argument relaxation) that requires
   the qualified production owner and already retained reference.
   Under one coherent mode=ro/query_only transaction, validate exact
   production mode marker and catalog; compute ledger_v1 and the actual
   reviewed metadata digest; compare both exactly against the anchor
   **and** independent reference. Revalidate at exit, reobserve owner,
   generation, roots/current revision and STOP, and only then return
   a fixed read-review result (no raw content/digests in public errors).
   Missing/legacy/fixture/unknown anchor, absent/stale/mismatched
   reference, scope mismatch, coherent rollback, STOP, schema drift,
   ambiguous readback or owner loss -> HOLD, no fallback or repair.
   Only equality to the independently retained expected current pair is
   eligible; legitimate later changes need an independently approved
   reference update, never automatic repin. Even comparison success
   provides zero mutation/provider/native authority. This first host
   change should be tested on a disposable target-shaped clone only;
   do not publish/upgrade a real anchor.
5. **Before production anchor publication** (separate future mandate):
   inventory every existing app/engine/autonomous/security ledger writer
   and reader of studio.sqlite. All production paths must preserve the
   single HostConnection owner, validate paired mode and exact permitted
   component mutation under the same BEGIN IMMEDIATE; publication precedes
   SQLite commit, then positive independent readback. Uncertain after
   publication/commit is sticky HOLD, no replay/reanchor or rollback of
   external expectation. Existing populated legacy metadata cannot be
   adopted without independent prior provenance and explicit one-use
   transition approval; lack of such provenance is a blocker, not a
   reason to overwrite history. No migration or writes are authorized
   by this review. A separately reviewed transition and rollback/STOP
   qualification are prerequisites to actual use.

## Actual reproducible evidence, disposable existing owner only

The existing `tests/test_project_metadata_integrity.Fixture` was used
unchanged. Its real protected HostConnection and actual metadata_digest
were checked before and after the synthetic append `Red car with golden
wheels.` on one selected conversation:

| Observation | Before append | After append |
|---|---|---|
| ledger_sha256 | cd9ea47e3bbf5dc46e622836d262c1d5c7adb4b5a5dce752f98f636b7cc7e708 | same |
| metadata_sha256 | dea64133fae37a595055582b64d1f786164ab6adcd712586687643e3e035d748 | 29b06affe51db20f8093d949b38cfc9a15d861114552620fef40b64ff037c79f |

The digest values identify this single run (project/conversation IDs are
generated, not frozen). Entry and exit used `host.read_transaction` and
the real digest. Old prior reference: HOLD. Reference supplied without
fixture owner: HOLD (security_state_reconciliation_required). Exact
current reference accepted only with the disposable fixture owner.
This demonstrates actual digest sensitivity, not production admission.

Restricted, private environment, per-method audit-denial isolation:
14 integrity tests PASS, including schema-1 parity, empty explicit
enable, populated legacy adoption refusal, project/conversation/message
tamper, metadata rollback, bad anchors/catalog/owner, coherent old-pair
rollback with independent reference, schema-1 downgrade refusal, canonical
empty/unicode row framing. Two bounded STOP tests PASS:
`BoundsTests.test_already_observed_latch_aborts_valid_edit_without_publication`
and `BoundsTests.test_stop_marker_latch_independent_during_bounded_precheck`.
No tests skipped or audit denials. Initial typo `BoundedTests` caused two
loader errors; exact `BoundsTests` rerun succeeded (not product failures).
The standalone pair experiment above also passed. No native/profile,
provider/model, network, payment, migration, startup or live route tested.

**Status: HOLD_PRODUCTION_METADATA_ANCHOR_UNAVAILABLE.** Next authorized
scope must be the actual owning-host read-review contract/canonical
production catalog, independently retained reference and target-shaped
qualification; not another caller-supplied pair fixture or live activation.
