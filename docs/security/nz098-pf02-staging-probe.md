# NZ-098 — Deterministic PF02 staging diagnostic fixture

**SYNTHETIC_ONLY / HOLD_NATIVE / NO_NATIVE_ADMISSION / ROOT_TRUST_UNQUALIFIED**. Exact parent NZ-091 `6b2fedabc0853a39572c535fd461001d2bd04085`, tree `b8c7ea4fa807f6ce4ecc73b538d5490e1304132a`; branch `candidate/nz098-pf02-staging-fixture`. NZ-097 HOLD/unknown cleanup is not retried. No existing product module changed.

## Offline artifact and safety boundary

`build_script()` produces the exact standalone ASCII stdin bytes, with no workload/launcher, no shell, WSL, bwrap, mount or execution of the generated main. Verified compile and repeated exact byte generation, length **18,375 bytes**, SHA-256 **441953dd50025a0e9c95325180a8c503b542115d2e5b4f5e963a5d781c28601f**. Before any separately approved future use, reconstruct offline from this exact commit and compare both length and digest. Do not silently regenerate after drift. The builder checks diagnostic.PROFILE against CANONICAL_PROFILE (all 13 paths, sizes, digests, original kinds; sum 11,590,679 bytes), plus existing size/chunk limits. Extracts only explicitly named top-level helper definitions from pinned NZ-091 diagnostic and staging source after SHA-256 verification; no guest repository dependency, dynamic path argument, arbitrary source file or caller-supplied profile. Static compile does not execute the generated script. Imports and byte/profile constants are deterministic. Tests load definitions with a non-main module name, replace OS/syscall/fcntl with fakes before calling diagnostic logic, and substitute synthetic bytes/hashes in that private namespace only.

Original tuple defect NZ-097: path allowlist must select row.path (or row[0] for the serialized tuple), not row[1:] which is a tuple of metadata. The script constructs ProfileObject from fixed ordered tuple rows; ALLOWED contains exact row.path values, _PREFIXES contains only their canonical relative path prefixes. Tests cover each of 13 paths and reject extra paths including alias, absolute, traversal or unapproved public file without any resolution effect.

## Future diagnostic semantics (not performed)

- Fixed current root descriptor only, UID0 ownership, directory type/mode, exact metadata compared before, during and after; root is an observation, **not independently authenticated**. A later host invocation must independently establish designated Ubuntu/root/mount identity and operator authorization first. It must not infer trust from '/' or a successful hash. Linux x86-64 ABI and exact openat2 NO_XDEV|NO_SYMLINKS|BENEATH from NZ-066, same-device crossing and symlinks denied, no open fallback for any component or file. Ordinary open occurs only for the fixed root descriptor. Metadata lookups use constrained O_PATH and retain directory/file descriptors through read/recheck. File type/owner/mode/device/nlink/exact size, EOF, ELF/source UTF-8/hash and unique device/inode checked. Pre/post namespace and descriptor metadata rechecked; no atomic multi-file snapshot or independent mount/root trust claim.
- **Zero staging effects** until ALL 13 exact byte buffers verified, total 11,590,679 and all source FDs closed cleanly. Read-only source descriptor I/O may affect atime; ZERO_STAGING_EFFECTS means no staging creation/write/seal attempt, not zero OS reads. Then one memfd per fixed row, MFD_CLOEXEC|MFD_ALLOW_SEALING, verify new regular FD/size/identity/CLOEXEC, bounded writes, exact four seals, bounded byte+hash+EOF readback, identity/size/seals recheck. Cleanup verifies recorded staging identity before closing; forget FD before single close attempt, sticky uncertainty, never retry a numeric FD. No transfer or materialization; no retained FDs or returned byte contents.
- Observable output is exactly START line, one bounded JSON line, END line, separate exit status (0 only diagnostic copy+cleanup success, 20 HOLD before staging attempts, 21 partial/uncertain staging attempts, 22 cleanup uncertainty). Schema includes ordered source paths/validated bytes, attempted/created/sealed counts, effects, root_trust, native_admission, and error stage/object index (0-based fixed profile; null for root/profile/batch cleanup), internal code/errno (0..4095 or null; no raw host error payload). Cleanup uncertainty always HOLD. A batch cleanup error may not identify an individual object; no inference of physical termination from an incomplete capture. Collector bounds combined output at 8192 bytes and recognizes success only with exact markers, expected fields/types/profile/counters, exit 0 and no stderr; unknown/truncated/duplicate keys, warning/error or incomplete evidence => HOLD. These are diagnostic self-observations, not independently authenticated proof.

## Host harness design (documentation only; NOT_RUN)

Reference: [NZ-095 mandate](https://github.com/IoanNatanael/nazera-missions/blob/main/missions/NZ-095.json) specified fixed Ubuntu/nobody, ASCII stdin, --cd /, env -i, Python 3.14 -I -S -B -, independent maximum 60s with cleanup reservation. Its earlier bwrap fixture is distinct; this delta **does not execute or provide a bwrap workload**. Under separate operator authorization and trusted host/root prerequisites only, the proposed host wrapper uses the exact verified ASCII bytes as stdin, fixed argv vector (no interpolation/shell):

```text
wsl.exe --distribution Ubuntu --user nobody --cd / --exec /usr/bin/env -i PATH=/usr/bin:/bin /usr/bin/python3.14 -I -S -B -
```

Implementation plan for independent host controller (NOT executable here):
1. Arm absolute host-monotonic deadline T0+60s **before** dispatch, stdin, process creation and asynchronous capture. Reserve cleanup at T0+45s and confirmation/drain through T0+55s, final cutoff T0+60s. Refuse if bounded independent gateway, target identity, fence/one-shot and session metadata, or remaining budget unavailable. No native launch approved by this document.
2. Start fixed argv only under authorized independent owned-session controller, concurrently write exact 18,375 bytes in bounded chunks and close stdin, and drain both stdout/stderr asynchronously in bounded chunks. Aggregate cap 8192 bytes, no unbounded buffering; stop on overflow or error. Preserve exact captured bytes, byte counts/digests, input digest, exact argv, start/end/session/process identity and exit code (or explicit missing). Never append commands or substitute another path. A warning on stderr causes HOLD, not discarded.
3. At work cutoff or early failure, stop only positively identified owned session under the reserved cleanup budget. Do not call unlimited WaitForExit(), synchronous ReadToEnd(), or wait on an unbounded stdin/pipe drain; await only until remaining absolute cutoff, not per-call reset. At final cutoff, missing exit, EOF or cleanup confirmation gives UNCERTAIN/HOLD; never assert Windows CLI exit proves guest/tree cleanup. Do not terminate the distro or retry. Independent physical deadline and true whole-session cleanup still unqualified. D2/D3 manual positive reconciliation. Even complete diagnostic capture cannot grant native admission; separate authenticated runtime closure, sealed layout, namespace and physical boundary qualification remain HOLD.

## One actual focused synthetic cloud campaign

Reviewed source/test, staged only the two new Python sources and five exact unchanged NZ-091 imports in isolated private Linux cloud temp. Python 3.13.5 -I -S -B, cleared environment, private TMPDIR, standard library. One suite focused on test_wsl_pf02_staging_probe.py; generated script main never executed. **8/8 PASS, 0 failures/errors/skips, exit 0**. Model covers exact ASCII compile/profile/order and path regression, drift/incomplete, hash/link/owner/metadata/short reads/mount/symlink failure before staging, partial create/seal, cleanup sticky, and missing/truncated/incorrect marker/data/counters/exit/stderr. Test data synthetic only, fake descriptor/OS operations; no live profile, memfd/seal, launch, mounting, WSL, bwrap, PC, provider, CI, M130, main, NEXUS, permissions or prior tests rerun. Pre/post SHA-256 for seven staged modules agree:

```text
PRE-RUN HASHES
009c8cf0374ab19d36b7553b732e60928fe986eb272183757edbc4b2ef72f3f4  tools/wsl_pf02_staging_probe.py
f0f3869fbd08f6623c8bc81c7aa313f56ba968bd2b60ef4fc96b77e7e8ff7ac8  tests/test_wsl_pf02_staging_probe.py
c673adc683ea1ed85974b81be3a55566fd47c483b217b74ef8089a1448ac97ec  tools/wsl_pf02_diagnostic.py
4f984a9cada219f6f1acaa481656d99ea2e20e8f366fc0e0bbae92c0e39f5a8d  tools/wsl_pf02_sealed_staging.py
77eac10eb967c07843915884478bdc04f889cd7d9fb769894a67cb8752587779  tools/wsl_pf02_contract.py
48e8c34be4afd39093b5390637d2efa635e5010ac6718162e48f39fd1439eb5d  tools/wsb_host_controller.py
94d84a456b50332a3ffe988600fbe92aea42abd9395c3ebd50213618a0eb893d  tools/external_boundary_contract.py
Python 3.13.5
FIXED_SCRIPT_BYTES=18375
FIXED_SCRIPT_SHA256=441953dd50025a0e9c95325180a8c503b542115d2e5b4f5e963a5d781c28601f
test_capture_requires_exact_markers_and_data (test_wsl_pf02_staging_probe.ProbeTests.test_capture_requires_exact_markers_and_data) ... ok
test_complete_ordered_profile_then_exact_seal_cleanup (test_wsl_pf02_staging_probe.ProbeTests.test_complete_ordered_profile_then_exact_seal_cleanup) ... ok
test_drift_rejected_at_builder_and_incomplete_zero_effect (test_wsl_pf02_staging_probe.ProbeTests.test_drift_rejected_at_builder_and_incomplete_zero_effect) ... ok
test_fixed_ascii_compile_and_exact_profile_concordance (test_wsl_pf02_staging_probe.ProbeTests.test_fixed_ascii_compile_and_exact_profile_concordance) ... ok
test_partial_create_and_seal_failure_no_success (test_wsl_pf02_staging_probe.ProbeTests.test_partial_create_and_seal_failure_no_success) ... ok
test_source_failures_never_begin_staging (test_wsl_pf02_staging_probe.ProbeTests.test_source_failures_never_begin_staging) ... ok
test_tuple_allowlist_all_13_and_extra_rejected (test_wsl_pf02_staging_probe.ProbeTests.test_tuple_allowlist_all_13_and_extra_rejected) ... ok
test_uncertain_cleanup_sticky_no_retry (test_wsl_pf02_staging_probe.ProbeTests.test_uncertain_cleanup_sticky_no_retry) ... ok

----------------------------------------------------------------------
Ran 8 tests in 0.225s

OK
POST-RUN HASHES
009c8cf0374ab19d36b7553b732e60928fe986eb272183757edbc4b2ef72f3f4  tools/wsl_pf02_staging_probe.py
f0f3869fbd08f6623c8bc81c7aa313f56ba968bd2b60ef4fc96b77e7e8ff7ac8  tests/test_wsl_pf02_staging_probe.py
c673adc683ea1ed85974b81be3a55566fd47c483b217b74ef8089a1448ac97ec  tools/wsl_pf02_diagnostic.py
4f984a9cada219f6f1acaa481656d99ea2e20e8f366fc0e0bbae92c0e39f5a8d  tools/wsl_pf02_sealed_staging.py
77eac10eb967c07843915884478bdc04f889cd7d9fb769894a67cb8752587779  tools/wsl_pf02_contract.py
48e8c34be4afd39093b5390637d2efa635e5010ac6718162e48f39fd1439eb5d  tools/wsb_host_controller.py
94d84a456b50332a3ffe988600fbe92aea42abd9395c3ebd50213618a0eb893d  tools/external_boundary_contract.py
SUITE_RETURN=0
PROCESS_EXIT=0
```

**Next step:** independent static review of exact generated bytes and bounded host harness prerequisites; a later explicitly authorized diagnostic, not native workload admission. Root trust and physical evidence remain unqualified.
