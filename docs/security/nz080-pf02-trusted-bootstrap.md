# NZ-080 / PF02 D1 trusted bootstrap

**Disposition: synthetic partial delivery; HOLD_EXTERNAL_BOUNDARY / HOLD_NATIVE / NO_NATIVE_ADMISSION.**

Base NZ-078 `9ec05fec454246a6c45b31da3a94903cc74d08c6`.
Branch `candidate/nz080-pf02-trusted-bootstrap`. NZ-079 partial GO and
NZ-076 fdinfo observation are operator-reported input. NZ-077 remains closed
synthetically. Learning OFF, Restricted, Free-only.

## Change and trust boundary

The new module implements the private metadata observer and volatile grant
verifier with the existing NZ-078 `ContextObserver` / `ExternalVerifier`
method signatures and existing `Binding`, `Context`, nine-field metadata
identity and structural validation. The metadata-only probe owns one root
FD, opened exclusively at `/` with `O_RDONLY | O_PATH | O_DIRECTORY |
O_CLOEXEC`. It never hands the FD out of the private bootstrap. It does not
call `inspect_bound_profile` or `inspect_profile` because these inspect the
13 profile objects. No inspector report is created or substituted.

The observer obtains the live host designation from the private source,
checks non-inheritability, stats `/proc/self/ns/mnt` for device and inode,
reads `/proc/self/fdinfo/<owned-fd>` with a 4097-byte read bound and accepts
only a complete newline-terminated record of at most 4096 bytes, unique
well-formed fields and exactly one canonical positive decimal `mnt_id`
within uint64. There is no mountinfo/statx fallback. `fstat` supplies dev,
ino, full mode/type, UID, GID, nlink, size, mtime_ns and ctime_ns. NZ-078
validation requires a directory, UID 0, positive nlink and no group/world
write. The observer never receives the expected binding; it independently
re-reads the live source and OS for each check.

A lock serializes issuance, AVAILABLE -> CONSUMED, recheck, revocation and
cleanup. The private evidence bytes correlate a grant with that authority
instance only. The authority owns the root FD and records the issuing PID,
initial binding and a five-second monotonic deadline. Consume refuses a
wrong FD or evidence, replay, expiry, revoked state or live mismatch.
Recheck requires CONSUMED and repeats observation and deadline checks.
Detected mismatch or uncertainty revokes permanently. Cleanup clears the
FD reference and evidence, closes once, and permanently suppresses the
result upon uncertain close; no close retry. A fresh process has no grant
state; a reused FD number cannot establish the previous grant. The fixed
module entry takes no arguments and returns a HOLD report reason; no
workload, launcher, arbitrary paths or public dependency-injection interface.

## Unresolved independent host designation (HOLD)

There is no qualified host-to-Ubuntu identity channel, trusted launch
binding, or independent session identifier implementation in the supplied
base. `_host_context()` intentionally returns `None`. Consequently, on
an unmodified production invocation even on Linux, this implementation
refuses before opening root. No actual host initiation or externally
authenticated session is claimed. The private `_HostContext` describes the
required independent source contract; its values are supplied exclusively
by mocks in this campaign. A future trusted host must designate Ubuntu,
initiate a fresh unique session independently of any payload, bind that
identity to the actual live diagnostic process/root, and supply live
validity/revocation evidence through a qualified channel. Neither UID 0,
metadata matches, hashes, random evidence, guest environment variables,
stdin, command-line arguments nor `/etc/os-release` establish that identity.
The internal Python objects are trusted-process state; they provide no
protection against arbitrary code running in that process.

The fixed future probe entry from a trusted checkout is
`python -B -m tools.wsl_pf02_trusted_bootstrap` (no arguments). This command
currently yields HOLD with exit 1 in the absence of the qualified host
source; it is not a request to execute it now. A real probe remains subject
to separate authorization and independent source qualification. The five
second deadline is a logical grant expiry; a blocked kernel call can exceed
it. Snapshots and post-factum rechecks do not provide OS fencing, atomic
namespace attestation, protection against transient changes between reads,
FD reuse by compromised same-process code, or a hard physical deadline.

## Single focused synthetic campaign, 2026-12-22

Windows Python 3.13.3, isolated interpreter, no application data profile.
All OS root/procfs operations and host context in positive fixtures are
mocked. No native Linux, WSL, bwrap, product runtime, provider, M130, CI,
installation, distribution modification or escalation. No 13-file reads.

CMD from the candidate worktree:

```cmd
python -I -S -B -c "import sys,unittest; sys.path.insert(0,'.'); suite=unittest.defaultTestLoader.discover('tests',pattern='test_wsl_pf02_trusted_bootstrap.py'); result=unittest.TextTestRunner(verbosity=2).run(suite); sys.exit(not result.wasSuccessful())"
```

Complete test output (exit 0):

```text
test_atomic_consumption_replay_and_wrong_fd (test_wsl_pf02_trusted_bootstrap.BootstrapTests.test_atomic_consumption_replay_and_wrong_fd) ... ok
test_changed_mount_on_exact_fd_refuses_consume (test_wsl_pf02_trusted_bootstrap.BootstrapTests.test_changed_mount_on_exact_fd_refuses_consume) ... ok
test_cleanup_uncertainty_is_sticky_and_suppresses_report (test_wsl_pf02_trusted_bootstrap.BootstrapTests.test_cleanup_uncertainty_is_sticky_and_suppresses_report) ... ok
test_deadline_rejects_consume_and_late_recheck (test_wsl_pf02_trusted_bootstrap.BootstrapTests.test_deadline_rejects_consume_and_late_recheck) ... ok
test_live_context_changes_stick_even_if_restored (test_wsl_pf02_trusted_bootstrap.BootstrapTests.test_live_context_changes_stick_even_if_restored) ... ok
test_malformed_fdinfo_and_read_bound (test_wsl_pf02_trusted_bootstrap.BootstrapTests.test_malformed_fdinfo_and_read_bound) ... ok
test_metadata_only_and_exact_owned_fd (test_wsl_pf02_trusted_bootstrap.BootstrapTests.test_metadata_only_and_exact_owned_fd) ... ok
test_missing_independent_context_uses_real_default_and_opens_nothing (test_wsl_pf02_trusted_bootstrap.BootstrapTests.test_missing_independent_context_uses_real_default_and_opens_nothing) ... ok
test_restart_discards_grant_even_if_fd_number_is_reused (test_wsl_pf02_trusted_bootstrap.BootstrapTests.test_restart_discards_grant_even_if_fd_number_is_reused) ... ok
test_revocation_before_and_after_consume (test_wsl_pf02_trusted_bootstrap.BootstrapTests.test_revocation_before_and_after_consume) ... ok
test_wrong_designation_and_missing_capability_are_held (test_wsl_pf02_trusted_bootstrap.BootstrapTests.test_wrong_designation_and_missing_capability_are_held) ... ok

----------------------------------------------------------------------
Ran 11 tests in 0.032s

OK
TEST_EXIT=0
```

SHA-256 of exact worktree bytes before and after the campaign, identical:

| File | Before / after |
| --- | --- |
| tools/wsl_pf02_trusted_bootstrap.py | 8ecac6cd9be2e751aa38ca515473d30edd03105d33dd85e93d867f24b884f2f5 |
| tests/test_wsl_pf02_trusted_bootstrap.py | e40dd19454bc3feba586b79accada93345093f6d3f8811d6a620047a320a16e1 |
| tools/wsl_pf02_root_binding.py | e66c3e45ddfaf7afc80b672f16a2ae34027c847646bcef5b62c69b77da4f6628 |
| tools/wsl_pf02_diagnostic.py | 600163362b2c98b4259b0cfc277822191c765a4d70a5d954428b6d7eb9ac21e6 |
| tools/wsl_pf02_contract.py | 5dc5e05511dd6b1624dce18b75edb093a2a2f398ccffe70f3ea0893b1b4ed41a |

## Next acceptance criteria

Independent review of these additions, then qualification of direct trusted
host launch and live session/distro identity source. Acceptance requires a
fresh externally designated unique Ubuntu session, authentic binding of its
root and namespace, an actual bounded fdinfo observation on that exact FD,
all nine fields, one-shot consumption and recheck with cleanup, and a
separately authorized single physical metadata-only probe. Native Linux
**NOT_RUN**. D1 remains HOLD; no native admission or staging decision change.
