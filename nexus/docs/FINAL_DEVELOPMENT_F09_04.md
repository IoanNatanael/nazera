# NEXUS — F09.4: finite read-only resource window
2026-12-14 | Parent 01ac7680984b5edc526f9e34dd06b6281e2f6af6.

## Historical feasibility evidence
Reopened NX-HW-004/005 assessment in docs/nexus-benchmarks at commit 3d2302822c8af84ec38f3f72b1f786f849d8d4ff, path nexus/benchmarks/runs/20261214/nx-hw-005/assessment.md (blob 3debaec659639b1f3ea29491f8f919a37eef2ecc). Ornith Q4-128 GPU standalone 26.929818 t/s, dual 25.829545 t/s (-4.09%); Gemma CPU T8/TB12 F16 standalone 12.695439 t/s, dual 11.307864 t/s (-10.93%). Reported minimum available RAM 3.879 GiB, 40.099 s overlap, 44 telemetry samples. NEXUS and browser were closed. Historical single-run baselines, not full-runtime qualification. No repeat benchmark or model inference initiated.

## Implementation
Reuse the F09.1 diagnostic; add mutually exclusive explicit --window mode to nexus_ornith_resources.py. Ten snapshots with one-second sleeps between snapshots, sequential sampling, elapsed monotonic time recorded after each measurement. Retain every sample, minimum measured free RAM and maximum measured VRAM, counts of blocked and unknown samples, policy hashes and policy consistency. A blocked sample dominates the summary; any unknown measurement or policy change prevents a positive summary. Missing readings remain null. Existing --check and no-argument behavior preserved. No background loop, inference, model start/stop, fallback, resource reservation, or dispatch.

Example: python nexus_ornith_resources.py --window

Existing resource thresholds are unchanged (1024 MB minimum available RAM and 6144 MB used VRAM budget). The reported limits are the existing AML policy, not validated dual-model headroom. The window does not verify CPU utilization, process/device identity, workload overlap, actual slot availability or continuous safety between samples. Time spent in probes adds to elapsed time. The command can be used during a separately authorized local workload, but does not prove that workload was running. No automatic qualification or admission.

## Actual tests
Local /tmp/nexus-f05; original nexus_ornith_resources.py, nexus_llama.py, nexus_ornith_status.py, benchmark_telemetry.py and test_ornith_contention.py blob hashes inspected and matched published versions. Six new tests with mocked RAM/VRAM and sleep; no physical sampling.
python -m unittest test_ornith_resource_window test_ornith_contention test_ornith_status test_ornith_resources test_aml_f08_outcome test_aml_f08_reconciliation test_aml_resource_qualification test_aml_role_profiles test_aml_report_qualification test_aml_authority_qualification test_aml_repetition_qualification test_aml_evidence_qualification test_aml_workflow_qualification test_aml_structured_qualification test_ornith_pair test_ornith_fixture test_executor_fixture test_llama_brain test_ornith_manual_route test_brain_operational test_cco_continuity test_cco_evidence -q
189 tests in 1.439 s, OK.
Tested Git blobs:
- nexus_ornith_resources.py bf5738b197872adbdd10e3daeaf52b975d03fb3e
- test_ornith_resource_window.py 15acb855bc1b9e3e48479c40578f21fb19c88c8f

## Disposition
F09.4 diagnostic support implemented and verified offline; actual CPU/GPU full-runtime qualification remains pending. Operator's ongoing tests not accessed or disturbed. F09.5 Gemma CPU remains a candidate; no automatic use approved by these results. F08 remains partially qualified. Main untouched. Learning OFF; Restricted; Free-only. No CI, deployment, external provider calls or operational execution.
