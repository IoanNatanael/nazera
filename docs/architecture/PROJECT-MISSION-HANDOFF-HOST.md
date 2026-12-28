# PROJECT_MISSION_HANDOFF_V1 — READY_ONLY host prerequisite

Status: bounded fresh disposable synthetic host primitive only. No user-facing READY, actual file evidence, consent verifier, engine admission or operational mission. Learning OFF; Restricted; Free-only; Decision2 OFF.

## Contract
- Exact new immutable independently observed FixtureIdentity policy, mode1 only, requires an actual shared threading.Event STOP latch. Existing bounded registry prevents ambient selection, old-policy conversion and pin reuse. Existing scalar anchor and exact classic catalog, no legacy missions/grants/executions/activity at registration and again at enable. The one-use independently supplied existing EnableApproval/receipt covers the exact pre-anchor and ledger. Its independently issued approval ID is the fixed journal source ID (distinct from a subsequent claim approval ID); journal version 1.0, no nested journal.initialize or autonomous engine import. Native fixture constructor remains unchanged.
- Actual same studio.sqlite: exact original _FULL plus actual agent_missions, agent_events with AUTOINCREMENT, agent_events_mission index, agent_journal_meta, sqlite_sequence, two constrained append-only claim/association tables with exact implicit unique indexes and composite FK. No second DB, no widening old Store or authority to agent execution.
- New domain NAZERA/project-mission-handoff/1 plus full original project metadata canonical byte stream (including original prefix). Append deterministic new exact schema records, fixed table markers and complete typed row records. Integer/text and finite REAL (float.hex) encodings distinguish SQLite storage classes; checkpoint/event raw text is covered, not merely their digests. Old project SHA and ledger SHA independently compared; old P digest/domain unchanged. Original NZ411 caps retained (4,194,304 text bytes, 4,812,154 project stream bytes, 16 conversations, 4096 messages); additional fixed single slot and separately bounded checkpoint 32768, event 4096, typed claim and association text fields. Actual catalog exact, FK, journal, source, full bijection, sequence empty or agent_events=1, no other ledger payload. Source and owner identity re-observed from pin, no catalog autodetection.
- host.handoff_claim(db, Claim) and host.handoff_publish(db, Claim, checkpoint, event_created, Association) are internal fixed SQL helpers only on checked actual HostConnection writer, correct component and FK, bounded pin. No user input/HTTP. Claim checks exact p/c ownership and expected revision before selected root/draft query; stored root identity and canonical root binding, pin digest, literal DEMO_GOAL and its digest, one slot. Integrity scan still reads the bounded whole protected project metadata. Publication rechecks exact unchanged claim, current selected p/c/revision/draft/root, fixed canonical ae.create ready schema, one actual created event and association. Exact demo config, inert local_model label fixture-inert, all counters zero, no grant, no deadline or execution. Canonical string equality rejects extra/duplicate/wrong type/noncanonical checkpoints; event timestamp/seq exact; hashes and byte length checked. Host validates **synthetic file fields only**; does not open or create mission.md and does not attest physical root or consent. Opaque consent_sha256 and owner_generation are typed, not a consent verification mechanism.
- New component allows fixed INSERT statements only through private helper gate, actual implicit SQLite sequence advancement (explicit seq writes denied). Enable gate allows fixed DDL; observed SQLite REINDEX callback during exact agent_events_mission creation narrowly allowed only within private enable. External Cursor/DDL/DML/ATTACH/SAVEPOINT cross-component denied. Metadata component old project-only writes; prohibit ledger writer for this ready-only policy. No authorizer claim against hostile Python capable of removing it or manipulating private object attributes. Strict before/after validation empty->claim-only->complete trio with exact original claim and project/ledger parity; metadata writes preserve all handoff rows; later draft edits do not overwrite historical checkpoint.
- Existing anchor-before-commit/fsync and fresh positive protected read transaction with reference, no recovery overwrite. STOP before admission, before/after helper boundaries and commit including after anchor, after positive readback. A failure at/after possible commit poisons pin and never restores old anchor; DB may contain complete trio despite withheld result. Failed prepublication validation no positive result; no replay/reissue of durable claim, no alternate mission. Physical crash/antirollback, Windows root and filesystem publication unqualified. No actual file, model, route/account/credential/provider access, real project roots, native browser, launch, app/HTTP/UI, engine or journal modifications. No execution of arithmetic/ISA; no completed artifact or READY receipt.

## Verification
Actual isolated Linux nonroot UID1000. Python standard-library audit installed before fixture/product imports with ctypes/ctypes.wintypes/sqlite3/fcntl stdlib preloaded only for existing fixture setup. umask 0077, empty environment except disposable HOME/TMPDIR/RSA_DATA/restricted policy/locale, Python -I -S -B, 55s bound. Audit rejects all socket/subprocess/native/engine/provider/credential imports and effects, restricts FS to staged source/stdlib reads or disposable directory and exact owned studio.sqlite connections; no kernel/native isolation claim. Existing independent synthetic lock observation and actual Store, actual SQLite+anchor, no mock replacement of persistence. Raw tamper inspections only on disposable DB; injected anchor write loss and postcommit readback loss test poisoning. Old original five methods run separately unchanged.

Observed initial campaign 0/8 (7 enable errors from SQLite REINDEX callback, 1 incorrect new-test Store method); isolated diagnostic preserved. Narrow internal CREATE INDEX callback correction, then 7/8 (new-test read_conversation tuple access incorrect). Next 9/9; extended final 10/10 with independent canonical digest reference and tampered checkpoint/sequence. No historical green rewritten. Original old bounded selector 5/5, separate. Audit denials 0 in all observed runs. No broad I6 or campaign replay; independent Azure reproduction pending.

Exact original raw SHA256 (transcripts below redact only staging path prefix):

- raw1: 19d642eb202c8a9d043c4e970be737cb5cab85d7b6b34fd8ffe04fe55d128390

- diag: 00cf4aaf9901ce081ca1658a148e978f84bd8bd344b7733b7655b16f2ec89b7b

- diag2: 1ffc7206bdc84b5a6efd0e000d0737150344a1142fd90a8c2bd99f8464c8b0d6

- raw2: 5b29f5d43126db194ea5f41b7e89a73a70d356d407d683c5fafd9ae104d7f211

- raw3: 85d01b764a5d1d16d18c8cf0e39afca06f1d6249a0db4981d3b7831140420c9e

- final: 3c1cc7c6e7921aec92bf9853bb3a3d8ba633066c145111383c3d3255871931c3

- old: 38782aa5b52db7e18197d02cccc9e7b86c8e09a21ccd45a2746f6d3cb7a974c4

## Raw transcripts

### raw1

```text
test_anchor_failure_and_commit_uncertainty (test_project_mission_handoff_host.HandoffTests.test_anchor_failure_and_commit_uncertainty) ... ERROR
test_anchor_tamper_and_mode1_stop (test_project_mission_handoff_host.HandoffTests.test_anchor_tamper_and_mode1_stop) ... ERROR
test_enable_claim_publish_and_historical_readback (test_project_mission_handoff_host.HandoffTests.test_enable_claim_publish_and_historical_readback) ... ERROR
test_fixed_sql_and_cross_component_denials (test_project_mission_handoff_host.HandoffTests.test_fixed_sql_and_cross_component_denials) ... ERROR
test_foreign_stale_root_and_digest_claim (test_project_mission_handoff_host.HandoffTests.test_foreign_stale_root_and_digest_claim) ... ERROR
test_malformed_publish_and_no_replay (test_project_mission_handoff_host.HandoffTests.test_malformed_publish_and_no_replay) ... ERROR
test_old_policy_digest_and_exclusion (test_project_mission_handoff_host.HandoffTests.test_old_policy_digest_and_exclusion) ... ERROR
test_stop_after_insert_before_anchor (test_project_mission_handoff_host.HandoffTests.test_stop_after_insert_before_anchor) ... ERROR

======================================================================
ERROR: test_anchor_failure_and_commit_uncertainty (test_project_mission_handoff_host.HandoffTests.test_anchor_failure_and_commit_uncertainty)
----------------------------------------------------------------------
Traceback (most recent call last):
  File "tests/test_project_mission_handoff_host.py", line 205, in test_anchor_failure_and_commit_uncertainty
    f,_,c,_,_=self.setup_pair()
              ^^^^^^^^^^^^^^^^^
  File "tests/test_project_mission_handoff_host.py", line 42, in setup_pair
    st=f.enable()
       ^^^^^^^^^^
  File "tests/test_project_metadata_integrity.py", line 107, in enable
    enable_fixture(self.pin,self.approval,self.owner)
  File "project_native_transaction_owner.py", line 158, in enable_fixture
    raise ScopeError("STORE_ERROR") from None
project_scope.ScopeError: STORE_ERROR

======================================================================
ERROR: test_anchor_tamper_and_mode1_stop (test_project_mission_handoff_host.HandoffTests.test_anchor_tamper_and_mode1_stop)
----------------------------------------------------------------------
Traceback (most recent call last):
  File "tests/test_project_mission_handoff_host.py", line 226, in test_anchor_tamper_and_mode1_stop
    f,_,c,_,_=self.setup_pair()
              ^^^^^^^^^^^^^^^^^
  File "tests/test_project_mission_handoff_host.py", line 42, in setup_pair
    st=f.enable()
       ^^^^^^^^^^
  File "tests/test_project_metadata_integrity.py", line 107, in enable
    enable_fixture(self.pin,self.approval,self.owner)
  File "project_native_transaction_owner.py", line 158, in enable_fixture
    raise ScopeError("STORE_ERROR") from None
project_scope.ScopeError: STORE_ERROR

======================================================================
ERROR: test_enable_claim_publish_and_historical_readback (test_project_mission_handoff_host.HandoffTests.test_enable_claim_publish_and_historical_readback)
----------------------------------------------------------------------
Traceback (most recent call last):
  File "tests/test_project_mission_handoff_host.py", line 88, in test_enable_claim_publish_and_historical_readback
    f,st,c,_,_=self.setup_pair()
               ^^^^^^^^^^^^^^^^^
  File "tests/test_project_mission_handoff_host.py", line 42, in setup_pair
    st=f.enable()
       ^^^^^^^^^^
  File "tests/test_project_metadata_integrity.py", line 107, in enable
    enable_fixture(self.pin,self.approval,self.owner)
  File "project_native_transaction_owner.py", line 158, in enable_fixture
    raise ScopeError("STORE_ERROR") from None
project_scope.ScopeError: STORE_ERROR

======================================================================
ERROR: test_fixed_sql_and_cross_component_denials (test_project_mission_handoff_host.HandoffTests.test_fixed_sql_and_cross_component_denials)
----------------------------------------------------------------------
Traceback (most recent call last):
  File "tests/test_project_mission_handoff_host.py", line 151, in test_fixed_sql_and_cross_component_denials
    f,_,c,_,_=self.setup_pair()
              ^^^^^^^^^^^^^^^^^
  File "tests/test_project_mission_handoff_host.py", line 42, in setup_pair
    st=f.enable()
       ^^^^^^^^^^
  File "tests/test_project_metadata_integrity.py", line 107, in enable
    enable_fixture(self.pin,self.approval,self.owner)
  File "project_native_transaction_owner.py", line 158, in enable_fixture
    raise ScopeError("STORE_ERROR") from None
project_scope.ScopeError: STORE_ERROR

======================================================================
ERROR: test_foreign_stale_root_and_digest_claim (test_project_mission_handoff_host.HandoffTests.test_foreign_stale_root_and_digest_claim)
----------------------------------------------------------------------
Traceback (most recent call last):
  File "tests/test_project_mission_handoff_host.py", line 129, in test_foreign_stale_root_and_digest_claim
    f,st,c,q,d=self.setup_pair()
               ^^^^^^^^^^^^^^^^^
  File "tests/test_project_mission_handoff_host.py", line 42, in setup_pair
    st=f.enable()
       ^^^^^^^^^^
  File "tests/test_project_metadata_integrity.py", line 107, in enable
    enable_fixture(self.pin,self.approval,self.owner)
  File "project_native_transaction_owner.py", line 158, in enable_fixture
    raise ScopeError("STORE_ERROR") from None
project_scope.ScopeError: STORE_ERROR

======================================================================
ERROR: test_malformed_publish_and_no_replay (test_project_mission_handoff_host.HandoffTests.test_malformed_publish_and_no_replay)
----------------------------------------------------------------------
Traceback (most recent call last):
  File "tests/test_project_mission_handoff_host.py", line 173, in test_malformed_publish_and_no_replay
    f,_,c,_,_=self.setup_pair()
              ^^^^^^^^^^^^^^^^^
  File "tests/test_project_mission_handoff_host.py", line 42, in setup_pair
    st=f.enable()
       ^^^^^^^^^^
  File "tests/test_project_metadata_integrity.py", line 107, in enable
    enable_fixture(self.pin,self.approval,self.owner)
  File "project_native_transaction_owner.py", line 158, in enable_fixture
    raise ScopeError("STORE_ERROR") from None
project_scope.ScopeError: STORE_ERROR

======================================================================
ERROR: test_old_policy_digest_and_exclusion (test_project_mission_handoff_host.HandoffTests.test_old_policy_digest_and_exclusion)
----------------------------------------------------------------------
Traceback (most recent call last):
  File "tests/test_project_mission_handoff_host.py", line 126, in test_old_policy_digest_and_exclusion
    self.assertEqual(st.get_conversation(p,c).draft,GOAL)
                     ^^^^^^^^^^^^^^^^^^^
AttributeError: 'ProtectedFixtureStore' object has no attribute 'get_conversation'. Did you mean: 'read_conversation'?

======================================================================
ERROR: test_stop_after_insert_before_anchor (test_project_mission_handoff_host.HandoffTests.test_stop_after_insert_before_anchor)
----------------------------------------------------------------------
Traceback (most recent call last):
  File "tests/test_project_mission_handoff_host.py", line 192, in test_stop_after_insert_before_anchor
    f,_,c,_,_=self.setup_pair()
              ^^^^^^^^^^^^^^^^^
  File "tests/test_project_mission_handoff_host.py", line 42, in setup_pair
    st=f.enable()
       ^^^^^^^^^^
  File "tests/test_project_metadata_integrity.py", line 107, in enable
    enable_fixture(self.pin,self.approval,self.owner)
  File "project_native_transaction_owner.py", line 158, in enable_fixture
    raise ScopeError("STORE_ERROR") from None
project_scope.ScopeError: STORE_ERROR

----------------------------------------------------------------------
Ran 8 tests in 0.085s

FAILED (errors=8)
AUDIT_DENIALS 0
```

### diag

```text
test_enable_claim_publish_and_historical_readback (test_project_mission_handoff_host.HandoffTests.test_enable_claim_publish_and_historical_readback) ... DIAG enable_project_metadata 895 DatabaseError('not authorized')
DIAG enable_fixture 149 DatabaseError('not authorized')
DIAG enable_fixture 158 ScopeError('STORE_ERROR')
ERROR

======================================================================
ERROR: test_enable_claim_publish_and_historical_readback (test_project_mission_handoff_host.HandoffTests.test_enable_claim_publish_and_historical_readback)
----------------------------------------------------------------------
Traceback (most recent call last):
  File "tests/test_project_mission_handoff_host.py", line 88, in test_enable_claim_publish_and_historical_readback
    f,st,c,_,_=self.setup_pair()
               ^^^^^^^^^^^^^^^^^
  File "tests/test_project_mission_handoff_host.py", line 42, in setup_pair
    st=f.enable()
       ^^^^^^^^^^
  File "tests/test_project_metadata_integrity.py", line 107, in enable
    enable_fixture(self.pin,self.approval,self.owner)
  File "project_native_transaction_owner.py", line 158, in enable_fixture
    raise ScopeError("STORE_ERROR") from None
project_scope.ScopeError: STORE_ERROR

----------------------------------------------------------------------
Ran 1 test in 0.012s

FAILED (errors=1)
AUDIT_DENIALS 0
```

### diag2

```text
test_enable_claim_publish_and_historical_readback (test_project_mission_handoff_host.HandoffTests.test_enable_claim_publish_and_historical_readback) ... AUTH_DENY {'action': 27, 'arg1': 'agent_events_mission', 'arg2': None, 'database': 'main', 'trigger': None}
DIAG enable_project_metadata 895 DatabaseError('not authorized')
DIAG enable_fixture 149 DatabaseError('not authorized')
DIAG enable_fixture 158 ScopeError('STORE_ERROR')
ERROR

======================================================================
ERROR: test_enable_claim_publish_and_historical_readback (test_project_mission_handoff_host.HandoffTests.test_enable_claim_publish_and_historical_readback)
----------------------------------------------------------------------
Traceback (most recent call last):
  File "tests/test_project_mission_handoff_host.py", line 88, in test_enable_claim_publish_and_historical_readback
    f,st,c,_,_=self.setup_pair()
               ^^^^^^^^^^^^^^^^^
  File "tests/test_project_mission_handoff_host.py", line 42, in setup_pair
    st=f.enable()
       ^^^^^^^^^^
  File "tests/test_project_metadata_integrity.py", line 107, in enable
    enable_fixture(self.pin,self.approval,self.owner)
  File "project_native_transaction_owner.py", line 158, in enable_fixture
    raise ScopeError("STORE_ERROR") from None
project_scope.ScopeError: STORE_ERROR

----------------------------------------------------------------------
Ran 1 test in 0.015s

FAILED (errors=1)
AUDIT_DENIALS 0
```

### raw2

```text
test_anchor_failure_and_commit_uncertainty (test_project_mission_handoff_host.HandoffTests.test_anchor_failure_and_commit_uncertainty) ... ok
test_anchor_tamper_and_mode1_stop (test_project_mission_handoff_host.HandoffTests.test_anchor_tamper_and_mode1_stop) ... ok
test_enable_claim_publish_and_historical_readback (test_project_mission_handoff_host.HandoffTests.test_enable_claim_publish_and_historical_readback) ... ok
test_fixed_sql_and_cross_component_denials (test_project_mission_handoff_host.HandoffTests.test_fixed_sql_and_cross_component_denials) ... ok
test_foreign_stale_root_and_digest_claim (test_project_mission_handoff_host.HandoffTests.test_foreign_stale_root_and_digest_claim) ... ok
test_malformed_publish_and_no_replay (test_project_mission_handoff_host.HandoffTests.test_malformed_publish_and_no_replay) ... ok
test_old_policy_digest_and_exclusion (test_project_mission_handoff_host.HandoffTests.test_old_policy_digest_and_exclusion) ... ERROR
test_stop_after_insert_before_anchor (test_project_mission_handoff_host.HandoffTests.test_stop_after_insert_before_anchor) ... ok

======================================================================
ERROR: test_old_policy_digest_and_exclusion (test_project_mission_handoff_host.HandoffTests.test_old_policy_digest_and_exclusion)
----------------------------------------------------------------------
Traceback (most recent call last):
  File "tests/test_project_mission_handoff_host.py", line 126, in test_old_policy_digest_and_exclusion
    self.assertEqual(st.read_conversation(p,c).draft,GOAL)
                     ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
AttributeError: 'tuple' object has no attribute 'draft'

----------------------------------------------------------------------
Ran 8 tests in 0.896s

FAILED (errors=1)
AUDIT_DENIALS 0
```

### raw3

```text
test_anchor_failure_and_commit_uncertainty (test_project_mission_handoff_host.HandoffTests.test_anchor_failure_and_commit_uncertainty) ... ok
test_anchor_tamper_and_mode1_stop (test_project_mission_handoff_host.HandoffTests.test_anchor_tamper_and_mode1_stop) ... ok
test_enable_claim_publish_and_historical_readback (test_project_mission_handoff_host.HandoffTests.test_enable_claim_publish_and_historical_readback) ... ok
test_fixed_sql_and_cross_component_denials (test_project_mission_handoff_host.HandoffTests.test_fixed_sql_and_cross_component_denials) ... ok
test_foreign_stale_root_and_digest_claim (test_project_mission_handoff_host.HandoffTests.test_foreign_stale_root_and_digest_claim) ... ok
test_malformed_publish_and_no_replay (test_project_mission_handoff_host.HandoffTests.test_malformed_publish_and_no_replay) ... ok
test_old_policy_digest_and_exclusion (test_project_mission_handoff_host.HandoffTests.test_old_policy_digest_and_exclusion) ... ok
test_readback_loss_after_actual_commit_poison (test_project_mission_handoff_host.HandoffTests.test_readback_loss_after_actual_commit_poison) ... ok
test_stop_after_insert_before_anchor (test_project_mission_handoff_host.HandoffTests.test_stop_after_insert_before_anchor) ... ok

----------------------------------------------------------------------
Ran 9 tests in 0.992s

OK
AUDIT_DENIALS 0
```

### final

```text
test_anchor_failure_and_commit_uncertainty (test_project_mission_handoff_host.HandoffTests.test_anchor_failure_and_commit_uncertainty) ... ok
test_anchor_tamper_and_mode1_stop (test_project_mission_handoff_host.HandoffTests.test_anchor_tamper_and_mode1_stop) ... ok
test_enable_claim_publish_and_historical_readback (test_project_mission_handoff_host.HandoffTests.test_enable_claim_publish_and_historical_readback) ... ok
test_fixed_sql_and_cross_component_denials (test_project_mission_handoff_host.HandoffTests.test_fixed_sql_and_cross_component_denials) ... ok
test_foreign_stale_root_and_digest_claim (test_project_mission_handoff_host.HandoffTests.test_foreign_stale_root_and_digest_claim) ... ok
test_malformed_publish_and_no_replay (test_project_mission_handoff_host.HandoffTests.test_malformed_publish_and_no_replay) ... ok
test_old_policy_digest_and_exclusion (test_project_mission_handoff_host.HandoffTests.test_old_policy_digest_and_exclusion) ... ok
test_readback_loss_after_actual_commit_poison (test_project_mission_handoff_host.HandoffTests.test_readback_loss_after_actual_commit_poison) ... ok
test_stop_after_insert_before_anchor (test_project_mission_handoff_host.HandoffTests.test_stop_after_insert_before_anchor) ... ok
test_tampered_checkpoint_and_sequence_refuse_old_anchor (test_project_mission_handoff_host.HandoffTests.test_tampered_checkpoint_and_sequence_refuse_old_anchor) ... ok

----------------------------------------------------------------------
Ran 10 tests in 1.218s

OK
AUDIT_DENIALS 0
```

### old

```text
test_legacy_and_bounded_digest_identical_same_rows (test_project_metadata_bounds.BoundsTests.test_legacy_and_bounded_digest_identical_same_rows) ... ok
test_policy_pin_lifetime_and_no_unselected_or_conflicting_owner (test_project_metadata_bounds.BoundsTests.test_policy_pin_lifetime_and_no_unselected_or_conflicting_owner) ... ok
test_policy_no_adopt_existing_historical_schema2 (test_project_metadata_bounds.BoundsTests.test_policy_no_adopt_existing_historical_schema2) ... ok
test_already_observed_latch_aborts_valid_edit_without_publication (test_project_metadata_bounds.BoundsTests.test_already_observed_latch_aborts_valid_edit_without_publication) ... ok
test_precheck_cost_and_exact_independent_final_guard (test_project_metadata_bounds.BoundsTests.test_precheck_cost_and_exact_independent_final_guard) ... FIXTURE_TIMING 4194304 UTF8 bytes, 256 messages: precheck_ms=14.817 final_guard_ms=11.112 total_ms=71.395
ok

----------------------------------------------------------------------
Ran 5 tests in 0.291s

OK
AUDIT_DENIALS 0
```

Next separate authorized slice: independent one-shot selected consent and actual root/exclusions observations, shared exact ae.create constructor/created serialization, exclusive pinned file publication with readback, legacy/global/experience fences and scoped receipt before any external READY. No admission/start, no live or native activation. This primitive is not a user-facing handoff.
