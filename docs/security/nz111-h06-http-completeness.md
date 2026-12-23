# NZ-111 — H06 finite HTTP response completeness

**CANDIDATE_MOCK_PASS (common finite JSON scope); physical/network qualification NOT_RUN.** Exact main base `166dfeea9a2bbfbe0b26fbb65b8369c19e847859`; separate branch `candidate/nz111-h06-http-completeness`. Independent of NZ108; no change to H04, H05 or PF02. Learning OFF, Restricted, Free-only.

## Root cause and caller inventory

The base common `_BoundedResponse.read/read1` treated an empty read as completion and allowed a bounded `read(n)` to return a prefix. A JSON-valid prefix of a truncated or oversized HTTP response could therefore appear successful. The local inventory reader was already strict and is left byte-for-byte unchanged (all source from `def _read_local_inventory` through EOF verified identical).

Read the 75 non-test Python blobs from the exact base tree and located the common transport imports and actual invocation/read sites:

| Base file / lines | Actual consumer | Preserved limit / behavior |
|---|---|---|
| engine.py:90; intelligence_lab.py:323; semantic_memory.py:32 | json.load for local chat, benchmark, embedding | common 8 MiB |
| gemini_api.py:81,141 | json.load for catalog and generation | common 8 MiB |
| autonomous_tools.py:119–122 | read(4 MiB+1), reject >4 MiB, JSON | effective 4 MiB unchanged |
| data_engine.py:38–41 | read(8 MiB+1), reject >8 MiB, JSON | 8 MiB |
| external_providers.py:198–208,239–243 | metadata read(8 MiB+1), inference read1 loop until EOF then JSON | 8 MiB, 64 KiB returned slices, existing outer deadline |
| specialist_tools.py:90–94 | read(8 MiB+1), JSON/status check | 8 MiB |
| research_tools.py:16 | json.loads(read(2,000,000)) | exact 2,000,000-byte cap; no prefix |
| capacity.py:10; engine.py:74 | local_inventory (separate fixed endpoint) | 1 MiB and pre-existing chunk checks unchanged |

No reachable successful provider caller uses response iteration, readinto/readline, SSE, incremental semantic output, or partial JSON. The external read1 path buffers before parsing; now it receives bounded slices of a body verified complete before the first slice. This delays first slice, not final JSON semantics. HTTPError-only diagnostic reads (e.g. external_providers.py http_error_detail) are not successful JSON results and were not changed. No real provider imports performed in the campaign.

## Delta and guarantees

Only `secure_http.py` common bounded response class modified; `research_tools.py` unchanged because the original finite read(2_000_000) now means complete-or-deny. Request admission, routing, quota, TLS, lease and other transport code unchanged.

- Strict explicit framing: exact single decimal Content-Length, no duplicate CL/TE, mixed CL+TE, ambiguous invalid lengths, unsupported TE or missing framing. Check parser state against framing, require expected exact bytes, fail on premature EOF even if prefix parses as JSON. Bytes after the delimited HTTP message are not part of that message; transport is not reused. No claim to verify remote semantic correctness.
- Transfer-Encoding chunked: raw HTTPResponse.fp is used privately (stdlib chunk reader can normalize/swallow missing terminator/trailer). Validate each plain hex size, exact bounded chunk payload and CRLF, zero chunk, syntactically valid trailer fields and final blank line. Refuse missing/truncated delimiters, ambiguous or forbidden framing trailers, duplicate trailers; 64 KiB framing cap as local inventory. Like existing inventory primitive, plain hex only; extensions/unsupported codings fail closed, not a general RFC feature qualification. Inventory helpers themselves unchanged; their fixed 1 MiB and unfenced metadata I/O were not suitable for this common reader.
- Retain 8 MiB global cap and actual caller bounds; bounded read(n) is complete-or-error, read1 returns at most 64 KiB from already verified buffer. No empty result indicating EOF before verified completion. No raw read delegation/iteration escape; explicit headers/status/close/context interface for actual callers. Failure is sticky, closes response, never returns buffered partial data and no retry is introduced. Existing uncertainty handling remains.
- Authority recheck and absolute monotonic deadline before and after each underlying body/framing read, before exposing complete data or buffered slice. Deadline/revocation after final I/O still refuses result. This checks observed time and authority, not physical interruption of a blocked Python/network read or TLS/header parser. Live provider/network behavior, arbitrary chunk extensions and streaming/SSE are outside qualification.

## One campaign

Linux isolated cloud Python 3.13.5 `-I -S -B`, clear environment, temp tree. Actual HTTPResponse parsing via fake socket/BytesIO with short reads, patched execution_authority recheck and monotonic clock, real json.load, exact pinned external_providers.read_inference_response function AST loaded without module initialization, actual research_tools._literature_impl with urlopen/artifact writer mocked. Mock opener exercised common urlopen wrapping. socket.socket/create_connection/getaddrinfo explicitly forbidden and asserted zero invocations. Inventory positive/negative controls on BytesIO only. No live server, DNS/socket, provider, credentials, CI, PC, PF02/WSL, M130, main, merge or deployment. No retry or second campaign.

**13/13 PASS**, 0 failures/errors/skips, exit 0. Full actual log and SHA-256 pre/post including tested dependencies and inspected exact external caller below. All pre/post hashes identical.

```text
PRE SHA256
cdb3e9f6fa9606bf286f63ae7efd16914bd0eae37f2241809ac58421bb9b13d2  cle_budget.py
720838c3473a0b18bf270bc494e542dba931bbee8886519630704cd6b8606337  external_providers.py
bc541f1010502e1a04fd625f0cf18572b15e2ba5c5e442219f0742dafa87cc46  identity.py
cee5148b59ed315d214295ae1b048b4873a420266ae4dc4344bab30b3be68c37  research_tools.py
a8e8167d65e93420e6f56e158c4276b40a0c68935805a09c0e2732f83237da34  secure_http.py
af44dad57f0e7581244b49da4c6aa84f9b9198e0095b85bdc252eb3d50a798b5  security_control.py
a0425b8073ab5dc4d994ad7cd1c5926c564de02b393934ed1f2d25d5efe20137  tests/test_secure_http_common_completeness.py
PYTHON 3.13.5
test_chunk_terminator_separator_trailer_fail_closed (test_secure_http_common_completeness.CompletenessTests.test_chunk_terminator_separator_trailer_fail_closed) ... ok
test_complete_chunked_with_trailer_and_short_reads (test_secure_http_common_completeness.CompletenessTests.test_complete_chunked_with_trailer_and_short_reads) ... ok
test_crossref_actual_caller_keeps_two_million_limit_and_no_artifact (test_secure_http_common_completeness.CompletenessTests.test_crossref_actual_caller_keeps_two_million_limit_and_no_artifact) ... ok
test_deadline_before_read_and_after_final_io (test_secure_http_common_completeness.CompletenessTests.test_deadline_before_read_and_after_final_io) ... ok
test_exact_content_length_and_json_load (test_secure_http_common_completeness.CompletenessTests.test_exact_content_length_and_json_load) ... ok
test_finite_read_is_complete_bound_not_prefix (test_secure_http_common_completeness.CompletenessTests.test_finite_read_is_complete_bound_not_prefix) ... ok
test_framing_headers_ambiguous_malformed_or_absent (test_secure_http_common_completeness.CompletenessTests.test_framing_headers_ambiguous_malformed_or_absent) ... ok
test_global_and_caller_caps_and_framing_cap (test_secure_http_common_completeness.CompletenessTests.test_global_and_caller_caps_and_framing_cap) ... ok
test_inventory_unchanged_positive_negative_controls (test_secure_http_common_completeness.CompletenessTests.test_inventory_unchanged_positive_negative_controls) ... ok
test_real_external_read1_loop_validates_before_first_byte (test_secure_http_common_completeness.CompletenessTests.test_real_external_read1_loop_validates_before_first_byte) ... ok
test_revocation_between_underlying_reads_or_buffer_reads (test_secure_http_common_completeness.CompletenessTests.test_revocation_between_underlying_reads_or_buffer_reads) ... ok
test_urlopen_routes_through_wrapper_no_raw_read_access (test_secure_http_common_completeness.CompletenessTests.test_urlopen_routes_through_wrapper_no_raw_read_access) ... ok
test_valid_json_content_length_truncation_not_positive (test_secure_http_common_completeness.CompletenessTests.test_valid_json_content_length_truncation_not_positive) ... ok

----------------------------------------------------------------------
Ran 13 tests in 0.483s

OK
METHODS 13 FAILURES 0 ERRORS 0 SKIP 0
EXIT 0
POST SHA256
cdb3e9f6fa9606bf286f63ae7efd16914bd0eae37f2241809ac58421bb9b13d2  cle_budget.py
720838c3473a0b18bf270bc494e542dba931bbee8886519630704cd6b8606337  external_providers.py
bc541f1010502e1a04fd625f0cf18572b15e2ba5c5e442219f0742dafa87cc46  identity.py
cee5148b59ed315d214295ae1b048b4873a420266ae4dc4344bab30b3be68c37  research_tools.py
a8e8167d65e93420e6f56e158c4276b40a0c68935805a09c0e2732f83237da34  secure_http.py
af44dad57f0e7581244b49da4c6aa84f9b9198e0095b85bdc252eb3d50a798b5  security_control.py
a0425b8073ab5dc4d994ad7cd1c5926c564de02b393934ed1f2d25d5efe20137  tests/test_secure_http_common_completeness.py
```

Candidate for independent review, not live qualification.
