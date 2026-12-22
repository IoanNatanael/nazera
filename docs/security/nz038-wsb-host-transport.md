# NZ-051 — WSB typed CLI adapter (NZ-038 transport specification)

**SYNTHETIC_ONLY / HOLD_GATEWAY / HOLD_EXTERNAL_BOUNDARY / NO_NATIVE_ADMISSION**. Exact accepted base `be5ce93a3e51251542e6906e91c0cc43ee580267`, tree `ead49c898153a015a8239fa69cb83cd405fb2e0f`. Independent of NZ-035 and review NZ-049. NZ-028 specification and NZ-036 CLI observation are taken from the explicit NZ-051 mandate; no historical-page lookup or prior mission relaunch. NZ-044 did not demonstrate a positive authorized whole-instance evidence source.

## Typed mapping and strict policy

The unchanged HostTransport contract is implemented by WsbCliTransport. Only three methods, START -> STOP -> LIST once for one canonical nonzero UUID and exact fence. The immutable request includes operation, instance, fence, absolute deadline, independently provisioned executable identity, exact argument tuple and bounded capture limits. No path/shell command, subprocess, executable resolution, arbitrary CLI, exec/connect/share, or fallback. A LIST request is instance/fence scoped at the gateway even though actual CLI list takes no ID. It returns no other inventory identities.

Exact args after the trusted binary (per [Microsoft WSB CLI](https://learn.microsoft.com/en-us/windows/security/application-security/application-isolation/windows-sandbox/windows-sandbox-cli) and the operator-reported NZ-036 observed version 0.8.114.0):

- START: `("start", "--id", instance_id, "--config", restricted_xml, "--raw")`
- STOP: `("stop", "--id", instance_id, "--raw")`
- LIST: `("list", "--raw")`

Only the exact controller RestrictedConfig type with approved() true is allowed. This has one permitted value; the XML is therefore fixed, not interpolated from caller strings. The [Microsoft configuration reference](https://learn.microsoft.com/en-us/windows/security/application-security/application-isolation/windows-sandbox/windows-sandbox-configure-using-wsb-file) documents the configuration element names and Enable/Disable values. vGPU, Networking, ClipboardRedirection, AudioInput, VideoInput, PrinterRedirection all Disable; ProtectedClient Enable. No MappedFolders or LogonCommand element and no Default. The adapter does not prove that the real sandbox applied those requested settings.

## Gateway trust and fail-closed effect boundary

No actual executable, gateway or verifier is provided. Default/absent ports, unqualified executable version/identity, missing or inconsistent attestation, missing independently authorized permit or expired budget cause zero dispatch. Expected image identity includes package, exact observed version, SHA-256, volume serial and file identity; it is not itself proof of executable authenticity. The separately injected trusted verifier must establish actual authenticated qualification/provenance of the exact trusted executable and gateway; a gateway's self-asserted booleans or proof bytes are insufficient.

Gateway.attest and verifier are read-only and must themselves be bounded. Gateway.dispatch accepts only an exact typed request and independently issued attestation-bound permit. At the physical effect boundary a future gateway must independently authenticate the permit and pin/revalidate the exact image, exact args/operation/instance, live fence and **persisted cutoff** and atomically consume the single operation slot with the effect. Earlier checks alone are not authorization. If any capability is absent, it must refuse with zero effect. The fake tests model that atomic transition as one recorded tuple, with no process. They demonstrate zero fake effect on fence/image invalidation or expiry after preauthorization, not actual OS fencing.

Gateway must bound the full capture and response even on native call stall. Maximum 16,384 stdout bytes and 4,096 stderr bytes; explicit complete flags, no timeout/truncation, receipt exact request/permit/gateway/image binding, authenticated verifier receipt, exit 0, strictly in-time monotonic dispatch/finish/receive checks. Any stderr (even warning) is refused conservatively; no stderr/stdout/proof contents exposed in errors. Clock regression, invalid result, timeout or lateness latches the adapter, no retry. If an effect may already have occurred, refusal does not establish that it was undone. Adapter's one-use in-memory state is not a durable admission authority; the real gateway must implement durable global fencing and operator control independently. The Python protocol cannot enforce behavior of a malicious injected Python implementation or interrupt a blocking port.

## NZ-036 strict observed response shapes

Only authenticated bounded captures from matching version are parsed; strict UTF-8 and standard JSON, duplicate keys and duplicate canonical UUIDs (case-insensitive) rejected, no unknown fields, invalid IDs, alternate shapes or state fields. Uppercase standard hyphenated UUID representation is normalized, no braces or compact alternative. Max 128 IDs.

| Operation | Only accepted CLI acknowledgement | Mapped evidence |
|---|---|---|
| START | exit 0, empty stderr, JSON object exactly {"Id":"UUID"} matching requested ID | CommandEvidence START accepted |
| STOP | exit 0, empty stderr and zero stdout bytes | CommandEvidence STOP accepted |
| LIST | exit 0, empty stderr, JSON object exactly {"WindowsSandboxEnvironments":[{"Id":"UUID"},...]} including empty array in envelope | ListEvidence(command, observation=None) |

Bare top-level [] or undocumented alternative is not inferred from “empty list”; it is rejected. Unknown/contradictory status fields, partial output and non-zero exit are refused, not interpreted. ID presence, ID absence and empty inventory are equally insufficient to prove termination. STOP exit0 does not prove whole-tree accounting or config application. **No positive Observation is constructed anywhere.** The unchanged controller integration test ends HOLD even after START, STOP and empty LIST acknowledgements; finalization is not called. Independent HCS/whole-instance evidence remains HOLD; none is invented.

## AT01–AT05 and actual single focalized cloud campaign

AT01 exact args/config and tampering; AT02 malformed/truncated/duplicate/mismatched schema/IDs; AT03 exit0 with inventory absent/present/empty never yields observation; AT04 timeout/late/error/latch, zero retry; AT05 invalidated fence/image/deadline at fake effect boundary => zero effect. Additional tests cover absent verifier/gateway, independent authorization, permit and receipt binding/provenance, wrong persisted cutoff, order/replay and controller integration.

Reviewed source before running. Only two new files and two exact pinned unchanged import modules staged in isolated cloud temp; Python 3.13.5 `-I -S -B` cleared environment/private TMPDIR; standard library; one unittest discovery of test_wsb_host_transport.py only. **34 PASS, 0 failures/errors/skips, exit 0.** Four pre/post SHA-256 identical. Exact output:

```text
PRE-RUN HASHES
326db25b6dfe9472cff20c3e7828a02b73a58516ee2059782e875a9ab1f35035  tools/wsb_host_transport.py
a017be9c3740e4964533269c0f0e1f4b39d131f6a6293fedcefd63ed771126f3  tests/test_wsb_host_transport.py
48e8c34be4afd39093b5390637d2efa635e5010ac6718162e48f39fd1439eb5d  tools/wsb_host_controller.py
94d84a456b50332a3ffe988600fbe92aea42abd9395c3ebd50213618a0eb893d  tools/external_boundary_contract.py
Python 3.13.5
test_at01_attested_args_tampered_zero_dispatch (test_wsb_host_transport.AdapterTests.test_at01_attested_args_tampered_zero_dispatch) ... ok
test_at01_inplace_args_tampering_refused_before_dispatch (test_wsb_host_transport.AdapterTests.test_at01_inplace_args_tampering_refused_before_dispatch) ... ok
test_at01_malformed_id_or_fence_refused (test_wsb_host_transport.AdapterTests.test_at01_malformed_id_or_fence_refused) ... ok
test_at01_unsafe_config_and_type_refused_before_attestation (test_wsb_host_transport.AdapterTests.test_at01_unsafe_config_and_type_refused_before_attestation) ... ok
test_at02_list_unknown_truncated_duplicate_or_contradictory_rejected (test_wsb_host_transport.AdapterTests.test_at02_list_unknown_truncated_duplicate_or_contradictory_rejected) ... ok
test_at02_strict_start_json_schema_and_identity (test_wsb_host_transport.AdapterTests.test_at02_strict_start_json_schema_and_identity) ... ok
test_at03_absent_or_id_only_list_never_observation (test_wsb_host_transport.AdapterTests.test_at03_absent_or_id_only_list_never_observation) ... ok
test_at03_stop_nonempty_output_rejected (test_wsb_host_transport.AdapterTests.test_at03_stop_nonempty_output_rejected) ... ok
test_at04_late_attestation_or_authorize_zero_dispatch (test_wsb_host_transport.AdapterTests.test_at04_late_attestation_or_authorize_zero_dispatch) ... ok
test_at04_late_receipt_no_retry (test_wsb_host_transport.AdapterTests.test_at04_late_receipt_no_retry) ... ok
test_at04_late_verification_latches_after_effect (test_wsb_host_transport.AdapterTests.test_at04_late_verification_latches_after_effect) ... ok
test_at04_timeout_error_incomplete_or_stderr_refused (test_wsb_host_transport.AdapterTests.test_at04_timeout_error_incomplete_or_stderr_refused) ... ok
test_at05_effect_deadline_reached_zero_effect (test_wsb_host_transport.AdapterTests.test_at05_effect_deadline_reached_zero_effect) ... ok
test_at05_executable_swapped_at_effect_boundary_zero_effect (test_wsb_host_transport.AdapterTests.test_at05_executable_swapped_at_effect_boundary_zero_effect) ... ok
test_at05_fence_revoked_at_effect_boundary_zero_effect (test_wsb_host_transport.AdapterTests.test_at05_fence_revoked_at_effect_boundary_zero_effect) ... ok
test_binding_cannot_change_midflight (test_wsb_host_transport.AdapterTests.test_binding_cannot_change_midflight) ... ok
test_capture_bound_and_truncation_rejected (test_wsb_host_transport.AdapterTests.test_capture_bound_and_truncation_rejected) ... ok
test_clock_regression_no_further_dispatch (test_wsb_host_transport.AdapterTests.test_clock_regression_no_further_dispatch) ... ok
test_controller_integration_cli_inventory_never_terminates (test_wsb_host_transport.AdapterTests.test_controller_integration_cli_inventory_never_terminates) ... ok
test_exact_start_stop_list_arguments_and_no_observation (test_wsb_host_transport.AdapterTests.test_exact_start_stop_list_arguments_and_no_observation) ... ok
test_fixed_restrictive_xml_no_mapped_logon_or_default (test_wsb_host_transport.AdapterTests.test_fixed_restrictive_xml_no_mapped_logon_or_default) ... ok
test_mismatched_attested_image_zero_dispatch (test_wsb_host_transport.AdapterTests.test_mismatched_attested_image_zero_dispatch) ... ok
test_missing_receipt_and_exception_latch (test_wsb_host_transport.AdapterTests.test_missing_receipt_and_exception_latch) ... ok
test_no_gateway_or_verifier_zero_dispatch (test_wsb_host_transport.AdapterTests.test_no_gateway_or_verifier_zero_dispatch) ... ok
test_no_out_of_order_operations_or_replay (test_wsb_host_transport.AdapterTests.test_no_out_of_order_operations_or_replay) ... ok
test_permit_tampering_refused (test_wsb_host_transport.AdapterTests.test_permit_tampering_refused) ... ok
test_receipt_identity_or_request_tampering_refused (test_wsb_host_transport.AdapterTests.test_receipt_identity_or_request_tampering_refused) ... ok
test_receipt_provenance_unverified (test_wsb_host_transport.AdapterTests.test_receipt_provenance_unverified) ... ok
test_self_asserted_attestation_without_independent_authorization (test_wsb_host_transport.AdapterTests.test_self_asserted_attestation_without_independent_authorization) ... ok
test_stale_or_future_timestamps_rejected (test_wsb_host_transport.AdapterTests.test_stale_or_future_timestamps_rejected) ... ok
test_unbounded_unfenced_or_expired_attestation_zero_dispatch (test_wsb_host_transport.AdapterTests.test_unbounded_unfenced_or_expired_attestation_zero_dispatch) ... ok
test_unqualified_image_or_version (test_wsb_host_transport.AdapterTests.test_unqualified_image_or_version) ... ok
test_uuid_response_case_normalized_without_alternative_format (test_wsb_host_transport.AdapterTests.test_uuid_response_case_normalized_without_alternative_format) ... ok
test_wrong_cutoff_rejected_at_gateway_effect_boundary (test_wsb_host_transport.AdapterTests.test_wrong_cutoff_rejected_at_gateway_effect_boundary) ... ok

----------------------------------------------------------------------
Ran 34 tests in 0.013s

OK
POST-RUN HASHES
326db25b6dfe9472cff20c3e7828a02b73a58516ee2059782e875a9ab1f35035  tools/wsb_host_transport.py
a017be9c3740e4964533269c0f0e1f4b39d131f6a6293fedcefd63ed771126f3  tests/test_wsb_host_transport.py
48e8c34be4afd39093b5390637d2efa635e5010ac6718162e48f39fd1439eb5d  tools/wsb_host_controller.py
94d84a456b50332a3ffe988600fbe92aea42abd9395c3ebd50213618a0eb893d  tools/external_boundary_contract.py
SUITE_RETURN=0
```

Actual Windows, Sandbox CLI, subprocess/native processes, OS APIs, simulator, CI, provider, M130, NEXUS, main, permissions and real credentials/data NOT_RUN/untouched. No historical test rerun. D1 physical independently bounded gateway, trusted executable attestation, atomic OS-effect fencing, applied security configuration and positive whole-instance termination evidence require separate authorized qualification. D2/D3 remain manual UNCERTAIN/HOLD; no auto-retry or native admission.
