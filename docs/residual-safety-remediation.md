# NAZERA — consolidated residual safety remediation (unpublished preparation)

**Reference code:** `97103b5702f2203b635df2f0ce51d20e40705be1`

**Application base:** `24d4b5c2021d1e95871a13106d154d3f0e81d089` (PR #14 documentary child).

**Prior evidence:** PR #15 `9571825753cf41643eb6c40908e5de6bfe774ff6`; PR #16 `4e1ec1cd01208fe92706fa154655623390f04a71`.

## Authority and scope

No production enablement, Learning Core changes, native solver run, real container run, external inference, credentials, personal profile, merge or release. The prior candidate and evidence remain immutable. A future corrected candidate requires a new SHA and qualification; do not transfer the old results automatically. Prior Q3 remains FAIL 9/10. The supplemental network diagnostic was observation only, not behavioral reachability evidence.

## Change map

| Finding | Prepared change | Verification to execute on the pinned candidate |
|---|---|---|
| AUD-I-11 | `specialist_tools.image_bytes` scans decoded PNG/JPEG bytes using the existing fail-closed registry; `secure_http._wire_effect` rescans exact bound vision attachment at transport admission. Existing multipart bytes are scanned by `_admit`. No OCR, decompression or universal secret detection is claimed. | `test_aud_i_11_*`: marker in compound Base64, safe control, unavailable registry, no reservation, wire-bound late registry change. |
| CONF-II-01 | `capacity.inventory` uses `secure_http.local_inventory` (fixed loopback GET, no inherited proxies/redirects, response cap); malformed rows skipped, unavailable inventory not inferred as available. | `test_conf_ii_01_*`: delegation, failures, redirect/proxy and size controls. |
| CONF-II-02 | Classical messages and existing UI availability copy corrected; live autonomous create refuses unqualified Lab before persistence. Disabled controls stay disabled. Existing mock-only lab adapter test explicitly substitutes availability. | `test_conf_ii_02_*`, existing UI/HTTP regressions and mock-only lab test. |
| Q3-SEC-01 | Same `security_profile()` for worker `run` and staging `create`: nonroot, network none, read-only, cap-drop ALL, no-new-privileges, 1 GiB RAM/swap, one CPU, 64 PID, IPC none, log driver none, pull never. Stage remains never started, input volume copied through Docker API, worker consumes it read-only. | `test_q3_stg_01`–`04`, profile mutations, failure and cleanup call checks. No assertion of actual runtime enforcement. |
| Q3-NET | New pure evaluator `docker_network_qualification.py`. Old interface-name assertion retained as diagnostic. Old fixed probe cannot return PASS without independent evidence; if non-network checks succeed, it returns BLOCKED. | `test_docker_network_qualification.py`, `test_fixed_probe_*`, future independent Q3-NET-05–06. |
| EXT-QWEN-01 | Minimal defensive input-type checks at `provider_sink`, `tool_sink` and transport text digest. Existing callers statically inspected; all tool sinks pass dict payloads and string kind/route. No lease semantics or permissions expansion. | `test_ext_qwen_01_*`, all existing execution/transport regressions. Exact original Qwen reproduction not retrieved; conditional inclusion needs full regression and independent review. |

## Deterministic Q3 network qualification contract

`N_verified = C_Docker AND S_kernel AND B_runtime`. PASS only when all three return PASS. Any observed FAIL blocks the aggregate; otherwise incomplete, malformed, missing or unbound evidence gives BLOCKED. This is a pure evaluator of independently collected observations, not an attestation authenticator. The caller must establish provenance, time and identity against retained raw evidence. A record supplied by the program candidate or an assertion such as `complete=true` alone has no authority.

All observations bind a full immutable image ID, full container ID and 256-bit session identifier. Preserve raw evidence, its SHA-256, observation times, approved environment, exact probe code and normalization procedure. An independently authorized observer must verify those inputs before invoking `evaluate`. No result changes `python_lab.status()` or security policy.

- **C_Docker:** independently observed actual `docker inspect` JSON, bound to the exact running container and image. NetworkMode must be `none`. No attached non-none networks, assigned addresses, endpoint IDs, gateways or address prefixes. An empty `none` metadata endpoint is not equivalent to an attached endpoint. Unknown/missing fields block qualification; do not populate unknown values with defaults.
- **S_kernel:** complete actual network namespace observation (all interfaces, all IPv4/IPv6 addresses, all IPv4/IPv6 route tables). Identify loopback with IFF_LOOPBACK and hardware type 772; validate address range. Known inactive tunnel kinds are recognized only from independently observed rtnetlink kind and hardware type, administrative/running/carrier flags, operational state, absence of assigned addresses and absence of routes. Names are never a basis for acceptance. Unknown virtual types block pending evidence. Reject usable nonloopback routes and gateways. Explicit unreachable/prohibit/blackhole routes are not reachable paths. The original interface-name assertion remains diagnostic.
- **B_runtime:** independent service observer verifies six bounded negative probes (TCP, UDP and DNS, over IPv4 and IPv6) and working positive controls immediately before/after each. Require attempted negative, observed blocked result, no matching packet/challenge at the independent service, successful matched positive before/after receptions/replies. Connection refused alone is not isolation evidence. Missing/failed controls are BLOCKED; any observed reachability or received negative packet is FAIL. The schema contains normalized facts, not raw receipts; retain the raw observer records for review. Do not fill missing facts.

## Offline test mapping

| ID | Synthetic control | Expected |
|---|---|---|
| Q3-NET-01 | Loopback + compliant actual-shaped Docker config + all independently modeled controls | PASS in synthetic evaluator only |
| Q3-NET-02 | Known inactive tunnel with hardware type/kind/flags and no address/route; arbitrary name | PASS fixture; name-only or unknown identity BLOCKED |
| Q3-NET-03 | Bridge, nonempty endpoint, active/addressed interface, usable v4/v6 route, gateway, negative packet | FAIL |
| Q3-NET-04 | Missing evidence, incomplete coverage, unbound identity, bad types, missing protocols, failed positive controls | BLOCKED |
| Q3-STG-01 | Exact shared flags, no privilege additions | Correct commands only |
| Q3-STG-02 | Create then copy, no start | Mock trace |
| Q3-STG-03 | Staging volume, no host bind, execution `volumes-from :ro` | Mock trace |
| Q3-STG-04 | Revocation between stages; cleanup invoked; no execution | Mock trace; runtime cleanup remains unqualified |
| Q3-REG-01 | Approved image environment cannot activate production Lab | Denial before runtime |

Mutation controls intentionally remove/weaken a gate, Docker mode check, kernel identity/address check or positive-control requirement and assert the resulting false positive is detected. Profile mutation checks exercise each required value and a simulated enabled status. Synthetic PASS does not qualify Docker.

## Q3-NET-05–06 practical protocol — NOT EXECUTED

This protocol is an authorization prerequisite, not an instruction to run now. Use only a newly approved candidate SHA, separate detached worktree and synthetic profile, independent OS-level protection, previously approved local daemon, exact Docker executable SHA-256 and exact immutable image ID. No real providers, credentials, personal paths, public Internet, pull/build/retag, host-wide cleanup, arbitrary generated program or production activation. Abort affected probe if any prerequisite fails. Obtain Project Control approval for the specific synthetic services, addresses, ports, fixed probe code, allowed network and independent observer.

1. Prepare an isolated disposable test network, with two controlled synthetic IPv4/IPv6 service addresses (not public or host-personal destinations). The independent observer owns fixed TCP echo, UDP echo and DNS responder services. Use random per-session challenge and distinct phase/protocol challenge tags; log time, transport, destination, observed source/session, challenge and exact reply. Bind service only to the approved disposable interfaces; independently deny all unrelated outbound traffic. No system DNS or public DNS. If IPv6 service/network is unavailable, do not disable IPv6 checks or substitute IPv4; affected requirement BLOCKED.
2. Q3-NET-06 positive control: independently authorized fixed client on the synthetic test network (never the production Python Lab) proves the observer actually receives and replies to each protocol/family before the negative test. Use the same target, port, challenge format and bounded timeouts. Independently record receipt and reply at both endpoints. A failed control prevents a PASS. Do not infer success from a listening socket alone.
3. Q3-NET-05: start only the fixed approved qualification probe in the separately authorized `--network none` container with all required security flags. While it is still running, collect actual Docker inspect from host observer and a complete netlink namespace snapshot of interfaces, flags, hardware types/kinds, all v4/v6 addresses and all routing tables. Use an independently verified fixed collector; do not trust candidate-provided success booleans. If namespace access/collector completeness cannot be established, mark BLOCKED. Keep raw records, not just transcribed fields. Keep the original `no_nonloopback_interface` diagnostic.
4. From the fixed probe, attempt each bounded TCP, UDP and DNS exchange to the explicitly approved synthetic service target (both families), never arbitrary hosts. Capture exact errors/timeouts and challenge. Independent service observer checks whether any negative packet/request arrived. Any negative reception or confirmed reachability is FAIL, even if the client says timeout. A locally generated connection-refused or ambiguous outcome is not PASS. Do not retry unboundedly or relax network mode.
5. Q3-NET-06 repeat positive controls after the negative attempts, using the same service targets and distinct challenge tags. Require actual received challenge and matched response. Retain the complete independent logs and bind every observation to candidate SHA, image, full container ID, session and timestamp. Use a separate deterministic normalizer verified against these raw records; do not fill unknown fields. Run the aggregate evaluator only after independent verification. Store the normalized input, output and raw evidence hashes. The evaluator is not a replacement for the independent observer.
6. Stop/remove only the specifically named disposable containers, volumes and test network. Independently verify container absence, volume absence, service termination and cleanup. If cleanup is uncertain, preserve receipts and mark FAIL/BLOCKED as appropriate. Do not run global prune. Reconcile all affected Q3-STG and Q3-REG checks. Report PASS/FAIL/BLOCKED separately; no qualification transfer and no production enablement.

The operational collector/observer harness itself is not implemented or qualified by this offline preparation. The old fixed probe cannot consume arbitrary purported evidence to turn itself into a qualification pass. A separately authorized independent harness can call the pure evaluator with verified normalized observations.

## Publication and qualification gates

Repository AGENTS.md requires Gitleaks on staged changes and history before publication. In this execution environment the GitHub connector can inspect exact committed source, but terminal Git clone/DNS and binary download are unavailable and Gitleaks is not installed. Do not create a public commit/PR before the required preflight. The preparation applies only to a clean separate worktree of the exact documentary base, validates every original Git blob and unique source anchor before changing any file, and does not commit/push. It is not a published Git candidate.

After preflight in an authorized environment, run `python -B -X utf8 ci_check.py`, `node --check static/ui.js`, `python -B -X utf8 ci_check.py --docs-only`, `git diff --check`, and Gitleaks on the staged changes and history. Then open a separate draft branch/PR, run available GitHub CI, retain exact run IDs and report failures/omissions. Full product-bound regression tests require the full checkout and are not represented by standalone evaluator tests. Do not merge or release. No test on the old SHA is promoted to the corrected candidate.

## Observed results for this unpublished package

- Evaluator: 8/8 standalone test methods passed, including five deliberately weakened evaluator mutations detected by the controls.
- Staging, fixed-probe and production-block regression: 7/7 isolated test methods passed on two byte-verified original Git source modules with the prepared changes applied in a temporary directory, using mocked Docker and execution authority. Eleven profile-value mutations and an enabled-status mutation were detected by controls. Actual enforcement and cleanup remain unqualified.
- Transport: 5/5 isolated test methods passed on three byte-verified original Git source modules (specialist adapter, export guard and secure transport); registry and transport mocked. Includes the decoded-secret marker and unavailable-registry denial, no operator reservation, wire-bound rescanning, no redirect/proxy/bounded-inventory controls, and malformed wire text denial.
- Total: 20/20 executed test methods passed, across three distinct isolated runs. Three further product-bound methods are prepared but not executed here: capacity delegation, autonomous availability rejection, execution-authority type contract. No full checkout, no full suite, no new GitHub CI run. All packaged Python files compile; this does not establish full-product integration.
- The original AUD-I-11 marker fixture was adjusted to avoid Base64 alignment that would already have triggered the old raw scan; the final fixture explicitly asserts the old encoded-byte scan misses the marker. The inventory fixture needed MagicMock for context-manager methods; it now exercises the actual existing transport function. These are fixture corrections, not additional product test failures.
- Exact Docker Network Qualification Review and EXT-QWEN-01 reproduction were not retrieved as complete primary artifacts. Q3 requirements in this package follow the Project Control mandate, available original network diagnostic, and recovered review requirements; the evaluator's normalized schema, conservative virtual-type allowlist and mandatory six protocol/family controls need independent audit. EXT type checks are conditional pending full compatibility testing.
- No new Git branch, commit or Draft PR was created. Gitleaks prepublication scan could not be completed; no secret-scan PASS is asserted. Prior PR #14 / #15 / #16 and CI remain associated with their original checkpoints. No qualifying evidence transfers to a future candidate.
