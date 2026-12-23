# NZ172 integration oracles

Candidate candidate/nz172-integration-oracles on NZ170 e16a060f8bec67d9e9d78de7f1d63df56483c511.
Test-only change. Learning OFF, Restricted, Free-only. NZ160 was unavailable
in the checked tree, branch names and commit searches. Mapping follows the
operator's eight stated intersections. No independent NZ160 reconciliation.

## Inventory and evidence

Seven methods in tests/test_hardening_integration.py, class HardeningIntegration,
and one function in tests/test_hardening_integration_ui.js. Historical method
names below identify prior coverage only. No inherited suites are registered.

| ID | New entry point | Additional observation and existing coverage |
|---|---|---|
| INT01 | test_int01_paired_projection | Pairing.paired plus Handler on fake wire. Classic detail must equal the selected public view before and after rotation. Old session denied. Extends test_p12_rotation_old_token_and_stop_fence and test_r09_list_detail_download_share_virtual_identity. |
| INT02 | int02 | Reuse the setup prefix of test_operator_pairing_ui.js. Execute both actual timer callbacks with active selections, then invalidate via API 403. No new render or fetch, download locked. |
| INT03 | test_int03_stop_before_dispatch | Restore the real STOP predicate over a private event. Latch before Classic request, zero callback and zero reservations. |
| INT04 | test_int04_stop_in_callback | Persist STOP on an already started lease inside the synthetic callback. Require uncertain, refuse even unselected positive receipt, deny replay while stopped. Extends test_d02_callback_uncertain_never_qualifies. No physical cancellation claim or latch-only finalization guarantee. |
| INT05 | test_int05_binding_limits | Use dependency witnesses at Crossref, advisor, truncated HTTP and revoked grant boundaries. Extends test_h04_01_route_and_public_network_alone_zero_reservations, test_legacy_and_binding_mismatch_are_local and test_valid_json_content_length_truncation_not_positive. |
| INT06 | test_int06_one_anchor_two_namespaces | Extend test_b15_existing_autonomous_receipt_same_ledger_unchanged with both execution owners in one SQL read and crossed execution IDs under each correct mission. |
| INT07 | test_int07_hold_after_reload | Reload both histories for public detail and compare execution rows across projection. INPUT_ONLY and REVISE stay HOLD. test_i09_mixed_report_hold and test_v08_no_downstream cover direct derivation and child dispatch denial. |
| INT08 | test_int08_shared_reader_capture | Observe actual identity arguments and open_source through both captured download paths. Refusal denies both reads, restoration preserves receipts. Existing replacement probes are test_b03_same_text_wrong_path_modified_or_replaced and test_h07_03_role_path_size_hash_summary_and_file_identity. ExtendedPublicationContract.test_h03_16_staging_capture_remains_unqualified covers stage rename inventory mismatch. H03-F01 remains HOLD. |

## Validation and next gate

Windows static compile without imports and seven-method AST count passed.
Node syntax and INT02 VM passed. Python runtime and historical suites **NOT_RUN**.
No Windows preflight, live server, provider, credentials, native run, WSL,
CI, M130, merge or deployment. Mock wire and private temporary SQLite fixtures
do not qualify real hosts. The UI extraction depends on the NZ170 source layout.

Next gate on isolated offline Linux with private temporary RSA_DATA and TMPDIR,
tests/ on the import path and no credentials. Run unittest discovery scoped to
test_hardening_integration.py, then the cited historical checks separately and
repeat Node INT02 from repository root. Require seven Python successes, one VM
success, preserved historical denials including staging HOLD, no external effects
and identical product blobs before requesting further integration.
