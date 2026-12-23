# NZ-116 — autonomous artifact provenance, phase A

**HOLD_TEST_SETUP / NOT_QUALIFIED / CANDIDATE_ONLY.** Exact parent [NZ114 77eaf4877dc844351c3194a1b292796cab3b3f55](https://github.com/IoanNatanael/nazera/commit/77eaf4877dc844351c3194a1b292796cab3b3f55); branch `candidate/nz116-h07-autonomous-provenance`. Learning OFF, Restricted, Free-only. Native HOLD. No main, merge, CI or deployment. H07 phase B (classic engine) remains separate.

## Static implementation and reachable paths

- `security_control.py`: optional `executions.result_binding` column added solely in `bind_autonomous_action` during trusted autonomous admission, after existing HostConnection BEGIN IMMEDIATE old-anchor validation. The existing security_state snapshot hashes executions schema and all rows; no parallel registry or CLE modifications, no retrovalidation. Pending record binds mission, execution, action ID, kind, request binding, checkpoint digest; rejects action ID replay. Terminal seal follows the existing outcome finalization in the same anchored transaction as agent_missions checkpoint and terminal journal event. Canonical bounded receipt binds terminal state, role, whole checkpoint record SHA-256, folder identity and ordered file rows (path, size, hash, role, dev, ino; 40 files, 16 MiB per file, 40 MiB aggregate). Receipt read demands exact anchored ledger row, canonical bytes, identities, kind/role/state, and succeeded cleanup. Failed/uncertain only diagnostic; pending/legacy absent cannot be promoted. No state or schema migration performed on real DB.
- `safe_artifacts.py`: new scoped ResultCapture distinct from existing classic capture_writes. Atomically exclusive fresh action directory, no reuse of prior output, single write per captured path with exclusive publication; publication records hash/size and actual staged descriptor dev/ino. Finalization checks exact inventory against capture, folder identity before/after, regular single-link file descriptor size/hash/identity readback, strict bounded traversal. Any untracked/partial/unsafe output fails closed; no retrospective inventory credited. Files written before a crash without terminal receipt remain unconfirmed. Existing POSIX/Windows primitives reused; Windows native not tested. No claim against same-user malware or coordinated rollback.
- `autonomous_engine.py`: admission compares the actual action to checkpoint projection before dispatch; binds IDs in same transaction. run_loop creates a fresh capture before action.json, tools.execute binds capture inside actual execution scope, finish/stop similarly. finish_action creates authoritative receipt from live capture and exact checkpoint record only; mismatch/lost capture => uncertainty, no positive evidence. Terminal receipt + ledger finalization + checkpoint atomic within existing anchored transaction; diagnostic rows from positively attributed writes only, never from failed retrospective inventory. Post-write data is unconfirmed until commit. 
- `autonomous_tools.py`: verified_record compares full record digest, exact manifest, role, folder identity and each actual file descriptor digest/size/id; returns checked snapshots. evidence_rows walks bounded declared/captured ancestry and denies duplicates/unconfirmed dependencies. evidence_bundle/context, direct inspect and lab input copies consume these snapshots; metadata ancestry limited to qualified records. Reference selection, pre-admission recheck, decision-state preview, demo, producer_routes, matching_review and final_report gate on verified records; report records bind exact references and selected review. Missing/forged review cannot supply a pass. Actual UI/API entry points app.py L183–185 route to detail/download; detail projection strips unconfirmed positives, labels missing/legacy historical UNCONFIRMED, preserves database history, suppresses historical terminal payload as proof; list_missions cannot present unconfirmed report as completed. Downloads refuse ambiguous path and use exact checked bytes. Standalone verify_file remains checksum-only compatibility utility; no positive autonomous caller in these two modules now uses it.
- Explicit HOLD: ExperienceReader in experience_journal.py and downstream learning_evidence_adapter / learning_host / CLE exports are independent out-of-scope historical projections, not qualified by this mandate (Learning OFF). Old terminal journal is not a trusted provenance registry. Actual UI/live server, native Windows filesystem behavior and positive lab path are NOT_RUN; direct lab output not recorded by safe write capture is intentionally unconfirmed. Classic receipt and H04/H05/H06 source outside additive receipt functions is unchanged; previous campaigns NOT_RERUN. H04 previous autonomous fixture needs updating to supply complete action checkpoint identity; no old oracle silently removed. No claim H07 closed.

## Actual single campaign and blocker

Prepared exact base sources and verified original blob hashes before edits. Linux cloud Python 3.13.5 -I -S -B, private temporary directory, sanitized environment. Intended 10 H07 test methods (actual execution/ledger/checkpoint plus mock effect ports). **0 method bodies completed; 10 setup errors; exit 1.** All failed while importing autonomous_tools.py L10: ModuleNotFoundError: No module named secure_http. The private staged directory omitted the unchanged dependency secure_http.py. Exact dependency is present in NZ114 at blob `e513ae7986e8f0adc8d3e46061eb5426d6d1daba` (confirmed GitHub readback after failure). This is an execution preparation error, not a demonstrated product test failure or pass. No provider, server, real DB, credential or native execution reached; fixture setup aborted before actual DB test. No second campaign, no adjustment to candidate source/tests after campaign. This candidate is NOT approved for use. Next separately authorized step: stage the missing exact dependency and run the ten-method campaign once, with all dependencies verified; independent review and any fixes afterwards. Pre/post staged hashes identical.

Exact actual campaign log (including traceback, no reconstructed results):

```text
PRE SHA256
890ab77cf59af51d697ef9c7e855124a32ab3dcb6e22bbb3782c91ff9635e50f  ./app.py
482dd1d75f2a90e204d83948d9583af958106e692b4f80215dcebbf6709fe41d  ./autonomous_engine.py
5877e5eea997ba3bb168b81b97a257e9df9a1f3422c2045a26649f26b33cc66f  ./autonomous_tools.py
cdb3e9f6fa9606bf286f63ae7efd16914bd0eae37f2241809ac58421bb9b13d2  ./cle_budget.py
d04f665a3d5416cddd5c62a735bc2c3e6d2cfc555f22e4bab02f5cffa7c1f8cb  ./evidence_integrity.py
b10b0024d17702c112208cd20f2ae55c6e840476359228d2a3109c532f4e49c3  ./execution_authority.py
6c71ba0fa6a1927490cb6ed5560872aa3bcaee9c04bcd7ffc9b923ff78bcdd2b  ./experience_errors.py
e85577bafd8483344ac84d8127b8df97007b48eecdfc2e6a15c79b3eee217e40  ./experience_journal.py
c395c823772a4459efd05563ab3f4483762552c0ad93b710ed92c4772f460fac  ./export_guard.py
c985648abb719e7250ae603dd51b158c3604f95bb12c6eb4321759a67e1ff752  ./http_routes.py
bc541f1010502e1a04fd625f0cf18572b15e2ba5c5e442219f0742dafa87cc46  ./identity.py
c3dc211a1c11945a90fd6b66404a9d7a13c438a8a2a626cbb9bc4622e1729b5e  ./profile_guard.py
95eb51eed80f45a75366c8167a248ce6265b437e88e7f778930784c01d85e6e3  ./restricted_policy.py
d85caf04750fec9ac381a66f44a397b947fc9de7994065af138b58f4dbed5fa0  ./safe_artifacts.py
c55ef90a6a0ad63f0a1c31e7b113cbd970d61af2ab31c5b5ff8f68774c5abef6  ./security_control.py
8cd2b33d97c6ebdc5819bafdfda9c39b47daacbadd5dd09e62c33b884aaa9d8c  ./security_state.py
e38d2d286f2072bf2f259a377040135ae4128a148133d7edae6fc9b93dc7914b  ./stop_signal.py
b5493d64c0763b064b46a7bdcd4a85cb823f000b19fdbaead214b3b3d8f75741  ./storage_paths.py
a156f24120367aa3deaaba8a8d1fd34133c355fa5984aee3c54e8bba77f5e6b6  ./tests/test_artifact_provenance.py
PYTHON 3.13.5
test_h07_01_coherent_manifest_without_receipt_rejected (test_artifact_provenance.ProvenanceTests.test_h07_01_coherent_manifest_without_receipt_rejected) ... ERROR
test_h07_02_cross_mission_execution_action_and_checkpoint_identity (test_artifact_provenance.ProvenanceTests.test_h07_02_cross_mission_execution_action_and_checkpoint_identity) ... ERROR
test_h07_03_role_path_size_hash_summary_and_file_identity (test_artifact_provenance.ProvenanceTests.test_h07_03_role_path_size_hash_summary_and_file_identity) ... ERROR
test_h07_04_failed_and_uncertain_diagnostic_only (test_artifact_provenance.ProvenanceTests.test_h07_04_failed_and_uncertain_diagnostic_only) ... ERROR
test_h07_05_live_capture_crash_pre_finalize_and_preexisting (test_artifact_provenance.ProvenanceTests.test_h07_05_live_capture_crash_pre_finalize_and_preexisting) ... ERROR
test_h07_06_partial_restore_and_unattributed_file (test_artifact_provenance.ProvenanceTests.test_h07_06_partial_restore_and_unattributed_file) ... ERROR
test_h07_07_legacy_terminal_and_anchor_inconsistent (test_artifact_provenance.ProvenanceTests.test_h07_07_legacy_terminal_and_anchor_inconsistent) ... ERROR
test_h07_08_positive_consume_inspect_review_report_and_download (test_artifact_provenance.ProvenanceTests.test_h07_08_positive_consume_inspect_review_report_and_download) ... ERROR
test_h07_09_forged_review_finish_lab_and_inspect_no_effect (test_artifact_provenance.ProvenanceTests.test_h07_09_forged_review_finish_lab_and_inspect_no_effect) ... ERROR
test_h07_10_commit_rollback_no_receipt_crossref_gate_preserved (test_artifact_provenance.ProvenanceTests.test_h07_10_commit_rollback_no_receipt_crossref_gate_preserved) ... ERROR

======================================================================
ERROR: test_h07_01_coherent_manifest_without_receipt_rejected (test_artifact_provenance.ProvenanceTests.test_h07_01_coherent_manifest_without_receipt_rejected)
----------------------------------------------------------------------
Traceback (most recent call last):
  File "/tmp/nz116.rI8cS8th/work/tests/test_artifact_provenance.py", line 59, in setUp
    self.ae=importlib.import_module('autonomous_engine')
            ~~~~~~~~~~~~~~~~~~~~~~~^^^^^^^^^^^^^^^^^^^^^
  File "/usr/lib/python3.13/importlib/__init__.py", line 88, in import_module
    return _bootstrap._gcd_import(name[level:], package, level)
           ~~~~~~~~~~~~~~~~~~~~~~^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "<frozen importlib._bootstrap>", line 1387, in _gcd_import
  File "<frozen importlib._bootstrap>", line 1360, in _find_and_load
  File "<frozen importlib._bootstrap>", line 1331, in _find_and_load_unlocked
  File "<frozen importlib._bootstrap>", line 935, in _load_unlocked
  File "<frozen importlib._bootstrap_external>", line 1026, in exec_module
  File "<frozen importlib._bootstrap>", line 488, in _call_with_frames_removed
  File "/tmp/nz116.rI8cS8th/work/autonomous_engine.py", line 12, in <module>
    import autonomous_tools as tools
  File "/tmp/nz116.rI8cS8th/work/autonomous_tools.py", line 10, in <module>
    from secure_http import urlopen
ModuleNotFoundError: No module named 'secure_http'

======================================================================
ERROR: test_h07_02_cross_mission_execution_action_and_checkpoint_identity (test_artifact_provenance.ProvenanceTests.test_h07_02_cross_mission_execution_action_and_checkpoint_identity)
----------------------------------------------------------------------
Traceback (most recent call last):
  File "/tmp/nz116.rI8cS8th/work/tests/test_artifact_provenance.py", line 59, in setUp
    self.ae=importlib.import_module('autonomous_engine')
            ~~~~~~~~~~~~~~~~~~~~~~~^^^^^^^^^^^^^^^^^^^^^
  File "/usr/lib/python3.13/importlib/__init__.py", line 88, in import_module
    return _bootstrap._gcd_import(name[level:], package, level)
           ~~~~~~~~~~~~~~~~~~~~~~^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "<frozen importlib._bootstrap>", line 1387, in _gcd_import
  File "<frozen importlib._bootstrap>", line 1360, in _find_and_load
  File "<frozen importlib._bootstrap>", line 1331, in _find_and_load_unlocked
  File "<frozen importlib._bootstrap>", line 935, in _load_unlocked
  File "<frozen importlib._bootstrap_external>", line 1026, in exec_module
  File "<frozen importlib._bootstrap>", line 488, in _call_with_frames_removed
  File "/tmp/nz116.rI8cS8th/work/autonomous_engine.py", line 12, in <module>
    import autonomous_tools as tools
  File "/tmp/nz116.rI8cS8th/work/autonomous_tools.py", line 10, in <module>
    from secure_http import urlopen
ModuleNotFoundError: No module named 'secure_http'

======================================================================
ERROR: test_h07_03_role_path_size_hash_summary_and_file_identity (test_artifact_provenance.ProvenanceTests.test_h07_03_role_path_size_hash_summary_and_file_identity)
----------------------------------------------------------------------
Traceback (most recent call last):
  File "/tmp/nz116.rI8cS8th/work/tests/test_artifact_provenance.py", line 59, in setUp
    self.ae=importlib.import_module('autonomous_engine')
            ~~~~~~~~~~~~~~~~~~~~~~~^^^^^^^^^^^^^^^^^^^^^
  File "/usr/lib/python3.13/importlib/__init__.py", line 88, in import_module
    return _bootstrap._gcd_import(name[level:], package, level)
           ~~~~~~~~~~~~~~~~~~~~~~^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "<frozen importlib._bootstrap>", line 1387, in _gcd_import
  File "<frozen importlib._bootstrap>", line 1360, in _find_and_load
  File "<frozen importlib._bootstrap>", line 1331, in _find_and_load_unlocked
  File "<frozen importlib._bootstrap>", line 935, in _load_unlocked
  File "<frozen importlib._bootstrap_external>", line 1026, in exec_module
  File "<frozen importlib._bootstrap>", line 488, in _call_with_frames_removed
  File "/tmp/nz116.rI8cS8th/work/autonomous_engine.py", line 12, in <module>
    import autonomous_tools as tools
  File "/tmp/nz116.rI8cS8th/work/autonomous_tools.py", line 10, in <module>
    from secure_http import urlopen
ModuleNotFoundError: No module named 'secure_http'

======================================================================
ERROR: test_h07_04_failed_and_uncertain_diagnostic_only (test_artifact_provenance.ProvenanceTests.test_h07_04_failed_and_uncertain_diagnostic_only)
----------------------------------------------------------------------
Traceback (most recent call last):
  File "/tmp/nz116.rI8cS8th/work/tests/test_artifact_provenance.py", line 59, in setUp
    self.ae=importlib.import_module('autonomous_engine')
            ~~~~~~~~~~~~~~~~~~~~~~~^^^^^^^^^^^^^^^^^^^^^
  File "/usr/lib/python3.13/importlib/__init__.py", line 88, in import_module
    return _bootstrap._gcd_import(name[level:], package, level)
           ~~~~~~~~~~~~~~~~~~~~~~^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "<frozen importlib._bootstrap>", line 1387, in _gcd_import
  File "<frozen importlib._bootstrap>", line 1360, in _find_and_load
  File "<frozen importlib._bootstrap>", line 1331, in _find_and_load_unlocked
  File "<frozen importlib._bootstrap>", line 935, in _load_unlocked
  File "<frozen importlib._bootstrap_external>", line 1026, in exec_module
  File "<frozen importlib._bootstrap>", line 488, in _call_with_frames_removed
  File "/tmp/nz116.rI8cS8th/work/autonomous_engine.py", line 12, in <module>
    import autonomous_tools as tools
  File "/tmp/nz116.rI8cS8th/work/autonomous_tools.py", line 10, in <module>
    from secure_http import urlopen
ModuleNotFoundError: No module named 'secure_http'

======================================================================
ERROR: test_h07_05_live_capture_crash_pre_finalize_and_preexisting (test_artifact_provenance.ProvenanceTests.test_h07_05_live_capture_crash_pre_finalize_and_preexisting)
----------------------------------------------------------------------
Traceback (most recent call last):
  File "/tmp/nz116.rI8cS8th/work/tests/test_artifact_provenance.py", line 59, in setUp
    self.ae=importlib.import_module('autonomous_engine')
            ~~~~~~~~~~~~~~~~~~~~~~~^^^^^^^^^^^^^^^^^^^^^
  File "/usr/lib/python3.13/importlib/__init__.py", line 88, in import_module
    return _bootstrap._gcd_import(name[level:], package, level)
           ~~~~~~~~~~~~~~~~~~~~~~^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "<frozen importlib._bootstrap>", line 1387, in _gcd_import
  File "<frozen importlib._bootstrap>", line 1360, in _find_and_load
  File "<frozen importlib._bootstrap>", line 1331, in _find_and_load_unlocked
  File "<frozen importlib._bootstrap>", line 935, in _load_unlocked
  File "<frozen importlib._bootstrap_external>", line 1026, in exec_module
  File "<frozen importlib._bootstrap>", line 488, in _call_with_frames_removed
  File "/tmp/nz116.rI8cS8th/work/autonomous_engine.py", line 12, in <module>
    import autonomous_tools as tools
  File "/tmp/nz116.rI8cS8th/work/autonomous_tools.py", line 10, in <module>
    from secure_http import urlopen
ModuleNotFoundError: No module named 'secure_http'

======================================================================
ERROR: test_h07_06_partial_restore_and_unattributed_file (test_artifact_provenance.ProvenanceTests.test_h07_06_partial_restore_and_unattributed_file)
----------------------------------------------------------------------
Traceback (most recent call last):
  File "/tmp/nz116.rI8cS8th/work/tests/test_artifact_provenance.py", line 59, in setUp
    self.ae=importlib.import_module('autonomous_engine')
            ~~~~~~~~~~~~~~~~~~~~~~~^^^^^^^^^^^^^^^^^^^^^
  File "/usr/lib/python3.13/importlib/__init__.py", line 88, in import_module
    return _bootstrap._gcd_import(name[level:], package, level)
           ~~~~~~~~~~~~~~~~~~~~~~^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "<frozen importlib._bootstrap>", line 1387, in _gcd_import
  File "<frozen importlib._bootstrap>", line 1360, in _find_and_load
  File "<frozen importlib._bootstrap>", line 1331, in _find_and_load_unlocked
  File "<frozen importlib._bootstrap>", line 935, in _load_unlocked
  File "<frozen importlib._bootstrap_external>", line 1026, in exec_module
  File "<frozen importlib._bootstrap>", line 488, in _call_with_frames_removed
  File "/tmp/nz116.rI8cS8th/work/autonomous_engine.py", line 12, in <module>
    import autonomous_tools as tools
  File "/tmp/nz116.rI8cS8th/work/autonomous_tools.py", line 10, in <module>
    from secure_http import urlopen
ModuleNotFoundError: No module named 'secure_http'

======================================================================
ERROR: test_h07_07_legacy_terminal_and_anchor_inconsistent (test_artifact_provenance.ProvenanceTests.test_h07_07_legacy_terminal_and_anchor_inconsistent)
----------------------------------------------------------------------
Traceback (most recent call last):
  File "/tmp/nz116.rI8cS8th/work/tests/test_artifact_provenance.py", line 59, in setUp
    self.ae=importlib.import_module('autonomous_engine')
            ~~~~~~~~~~~~~~~~~~~~~~~^^^^^^^^^^^^^^^^^^^^^
  File "/usr/lib/python3.13/importlib/__init__.py", line 88, in import_module
    return _bootstrap._gcd_import(name[level:], package, level)
           ~~~~~~~~~~~~~~~~~~~~~~^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "<frozen importlib._bootstrap>", line 1387, in _gcd_import
  File "<frozen importlib._bootstrap>", line 1360, in _find_and_load
  File "<frozen importlib._bootstrap>", line 1331, in _find_and_load_unlocked
  File "<frozen importlib._bootstrap>", line 935, in _load_unlocked
  File "<frozen importlib._bootstrap_external>", line 1026, in exec_module
  File "<frozen importlib._bootstrap>", line 488, in _call_with_frames_removed
  File "/tmp/nz116.rI8cS8th/work/autonomous_engine.py", line 12, in <module>
    import autonomous_tools as tools
  File "/tmp/nz116.rI8cS8th/work/autonomous_tools.py", line 10, in <module>
    from secure_http import urlopen
ModuleNotFoundError: No module named 'secure_http'

======================================================================
ERROR: test_h07_08_positive_consume_inspect_review_report_and_download (test_artifact_provenance.ProvenanceTests.test_h07_08_positive_consume_inspect_review_report_and_download)
----------------------------------------------------------------------
Traceback (most recent call last):
  File "/tmp/nz116.rI8cS8th/work/tests/test_artifact_provenance.py", line 59, in setUp
    self.ae=importlib.import_module('autonomous_engine')
            ~~~~~~~~~~~~~~~~~~~~~~~^^^^^^^^^^^^^^^^^^^^^
  File "/usr/lib/python3.13/importlib/__init__.py", line 88, in import_module
    return _bootstrap._gcd_import(name[level:], package, level)
           ~~~~~~~~~~~~~~~~~~~~~~^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "<frozen importlib._bootstrap>", line 1387, in _gcd_import
  File "<frozen importlib._bootstrap>", line 1360, in _find_and_load
  File "<frozen importlib._bootstrap>", line 1331, in _find_and_load_unlocked
  File "<frozen importlib._bootstrap>", line 935, in _load_unlocked
  File "<frozen importlib._bootstrap_external>", line 1026, in exec_module
  File "<frozen importlib._bootstrap>", line 488, in _call_with_frames_removed
  File "/tmp/nz116.rI8cS8th/work/autonomous_engine.py", line 12, in <module>
    import autonomous_tools as tools
  File "/tmp/nz116.rI8cS8th/work/autonomous_tools.py", line 10, in <module>
    from secure_http import urlopen
ModuleNotFoundError: No module named 'secure_http'

======================================================================
ERROR: test_h07_09_forged_review_finish_lab_and_inspect_no_effect (test_artifact_provenance.ProvenanceTests.test_h07_09_forged_review_finish_lab_and_inspect_no_effect)
----------------------------------------------------------------------
Traceback (most recent call last):
  File "/tmp/nz116.rI8cS8th/work/tests/test_artifact_provenance.py", line 59, in setUp
    self.ae=importlib.import_module('autonomous_engine')
            ~~~~~~~~~~~~~~~~~~~~~~~^^^^^^^^^^^^^^^^^^^^^
  File "/usr/lib/python3.13/importlib/__init__.py", line 88, in import_module
    return _bootstrap._gcd_import(name[level:], package, level)
           ~~~~~~~~~~~~~~~~~~~~~~^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "<frozen importlib._bootstrap>", line 1387, in _gcd_import
  File "<frozen importlib._bootstrap>", line 1360, in _find_and_load
  File "<frozen importlib._bootstrap>", line 1331, in _find_and_load_unlocked
  File "<frozen importlib._bootstrap>", line 935, in _load_unlocked
  File "<frozen importlib._bootstrap_external>", line 1026, in exec_module
  File "<frozen importlib._bootstrap>", line 488, in _call_with_frames_removed
  File "/tmp/nz116.rI8cS8th/work/autonomous_engine.py", line 12, in <module>
    import autonomous_tools as tools
  File "/tmp/nz116.rI8cS8th/work/autonomous_tools.py", line 10, in <module>
    from secure_http import urlopen
ModuleNotFoundError: No module named 'secure_http'

======================================================================
ERROR: test_h07_10_commit_rollback_no_receipt_crossref_gate_preserved (test_artifact_provenance.ProvenanceTests.test_h07_10_commit_rollback_no_receipt_crossref_gate_preserved)
----------------------------------------------------------------------
Traceback (most recent call last):
  File "/tmp/nz116.rI8cS8th/work/tests/test_artifact_provenance.py", line 59, in setUp
    self.ae=importlib.import_module('autonomous_engine')
            ~~~~~~~~~~~~~~~~~~~~~~~^^^^^^^^^^^^^^^^^^^^^
  File "/usr/lib/python3.13/importlib/__init__.py", line 88, in import_module
    return _bootstrap._gcd_import(name[level:], package, level)
           ~~~~~~~~~~~~~~~~~~~~~~^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "<frozen importlib._bootstrap>", line 1387, in _gcd_import
  File "<frozen importlib._bootstrap>", line 1360, in _find_and_load
  File "<frozen importlib._bootstrap>", line 1331, in _find_and_load_unlocked
  File "<frozen importlib._bootstrap>", line 935, in _load_unlocked
  File "<frozen importlib._bootstrap_external>", line 1026, in exec_module
  File "<frozen importlib._bootstrap>", line 488, in _call_with_frames_removed
  File "/tmp/nz116.rI8cS8th/work/autonomous_engine.py", line 12, in <module>
    import autonomous_tools as tools
  File "/tmp/nz116.rI8cS8th/work/autonomous_tools.py", line 10, in <module>
    from secure_http import urlopen
ModuleNotFoundError: No module named 'secure_http'

----------------------------------------------------------------------
Ran 10 tests in 0.236s

FAILED (errors=10)
METHODS 10 FAILURES 0 ERRORS 10 SKIP 0
PYTHON EXIT 1
POST SHA256
890ab77cf59af51d697ef9c7e855124a32ab3dcb6e22bbb3782c91ff9635e50f  ./app.py
482dd1d75f2a90e204d83948d9583af958106e692b4f80215dcebbf6709fe41d  ./autonomous_engine.py
5877e5eea997ba3bb168b81b97a257e9df9a1f3422c2045a26649f26b33cc66f  ./autonomous_tools.py
cdb3e9f6fa9606bf286f63ae7efd16914bd0eae37f2241809ac58421bb9b13d2  ./cle_budget.py
d04f665a3d5416cddd5c62a735bc2c3e6d2cfc555f22e4bab02f5cffa7c1f8cb  ./evidence_integrity.py
b10b0024d17702c112208cd20f2ae55c6e840476359228d2a3109c532f4e49c3  ./execution_authority.py
6c71ba0fa6a1927490cb6ed5560872aa3bcaee9c04bcd7ffc9b923ff78bcdd2b  ./experience_errors.py
e85577bafd8483344ac84d8127b8df97007b48eecdfc2e6a15c79b3eee217e40  ./experience_journal.py
c395c823772a4459efd05563ab3f4483762552c0ad93b710ed92c4772f460fac  ./export_guard.py
c985648abb719e7250ae603dd51b158c3604f95bb12c6eb4321759a67e1ff752  ./http_routes.py
bc541f1010502e1a04fd625f0cf18572b15e2ba5c5e442219f0742dafa87cc46  ./identity.py
c3dc211a1c11945a90fd6b66404a9d7a13c438a8a2a626cbb9bc4622e1729b5e  ./profile_guard.py
95eb51eed80f45a75366c8167a248ce6265b437e88e7f778930784c01d85e6e3  ./restricted_policy.py
d85caf04750fec9ac381a66f44a397b947fc9de7994065af138b58f4dbed5fa0  ./safe_artifacts.py
c55ef90a6a0ad63f0a1c31e7b113cbd970d61af2ab31c5b5ff8f68774c5abef6  ./security_control.py
8cd2b33d97c6ebdc5819bafdfda9c39b47daacbadd5dd09e62c33b884aaa9d8c  ./security_state.py
e38d2d286f2072bf2f259a377040135ae4128a148133d7edae6fc9b93dc7914b  ./stop_signal.py
b5493d64c0763b064b46a7bdcd4a85cb823f000b19fdbaead214b3b3d8f75741  ./storage_paths.py
a156f24120367aa3deaaba8a8d1fd34133c355fa5984aee3c54e8bba77f5e6b6  ./tests/test_artifact_provenance.py
CAMPAIGN EXIT 1
```

**HOLD_TEST_SETUP**. Operator remains final authority.
