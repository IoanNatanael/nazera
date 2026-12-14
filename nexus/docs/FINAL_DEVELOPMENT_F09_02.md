# NEXUS — F09.2: local runtime status diagnosis
2026-12-14 | Parent 94d37421cf0fe039710d1c4686d7edeb00c77fec.

Standalone explicit read-only diagnostic: python nexus_ornith_status.py --check.
Reuse the existing fixed localhost llama.cpp URL, configured Ornith alias and no-proxy/no-redirect opener. At most two GET requests, /health followed by /v1/models only if health returns HTTP 200 and status ok. Timeout argument 2 seconds per request (not a hard total wall-clock deadline), response cap 65536 bytes, strict JSON parsing, no inference, model start/stop, fallback, retry or task dispatch. Default CLI prints help without contacting server. SERVER_REPORTED_READY requires a unique exact alias in the returned list; NOT_READY covers HTTP 503 or absent alias; ambiguous or incomplete evidence is UNKNOWN. A ready response does not attest physical model identity, free slot, health at the next instant, or hardware admission. No integration into production transport or monitoring loop.

## Actual checks
Local /tmp/nexus-f05, Python 3.13.5. Ten new tests ran in 0.236 s, all passed; simulated ephemeral localhost HTTP server, mocked timeout, no live model. Cumulative regression:
python -m unittest test_ornith_status test_ornith_resources test_aml_f08_outcome test_aml_f08_reconciliation test_aml_resource_qualification test_aml_role_profiles test_aml_report_qualification test_aml_authority_qualification test_aml_repetition_qualification test_aml_evidence_qualification test_aml_workflow_qualification test_aml_structured_qualification test_aml_context_qualification test_ornith_pair test_ornith_fixture test_executor_fixture test_llama_brain test_ornith_manual_route test_brain_operational test_cco_continuity test_cco_evidence -q
179 tests, 1.299 s, OK.
Tested new Git blobs:
- nexus_ornith_status.py 30a59d27d008951b9575ab350ee038bc381f459a
- test_ornith_status.py 577f972491930395091576bd6f0a62b9780bca7c
Local dependency hashes matched current remote nexus_llama.py, nexus_ollama.py, aml/contracts.py, aml/models/profiles.py and nexus_ornith_resources.py.

## Limits
Endpoint behavior on the actual Windows llama.cpp build remains unverified. Socket timeouts do not guarantee a fixed total deadline; additional malformed HTTP transport cases are not qualified. This is diagnostic only, not a reservation or server identity check. F09.3 will review contention and status visibility without relaxing permissions or activating automatic dispatch. No changes to main, deployment, external provider calls or CI initiated. Learning OFF; Restricted; Free-only.
