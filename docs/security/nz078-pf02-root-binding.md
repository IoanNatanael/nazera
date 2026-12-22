# NZ-078 / PF02 D1 root binding

**Disposition: HOLD_EXTERNAL_BOUNDARY / HOLD_NATIVE / NO_NATIVE_ADMISSION.**
Candidate `candidate/nz078-pf02-root-binding`, exact parent
`2a09abf1883c9dfd4cdf586b410cfcb0428ad63b` (NZ-066).
NZ-073 partial GO and NZ-076 Ubuntu openat2/LP64 are reported prior
observations. Matching mount/device observations cannot establish authentic root.

## Scope and trust boundary

The three additions introduce a read-only adapter, one mock-only unit suite
and this checkpoint. The existing contract, fixed profile and diagnostic entry
remain unchanged. The adapter borrows an already-open root directory descriptor
from trusted code. It requires an opaque external proof, an injected
`ExternalVerifier` and an injected `ContextObserver`. There is no default
implementation, automatic qualification, root path acquisition, service,
launcher or admission path.

The verifier must authenticate independent designation of the current Ubuntu
distribution and the particular trusted descriptor handoff, atomically consume
a fresh grant once, deny stale/revoked/replayed grants, and recheck the same
consumed grant for continued validity. It returns expected binding metadata
from the external authority. The observer must independently obtain the live
session, designated distribution, mount namespace identity (device/inode) and
descriptor mount ID. Both are privileged trust dependencies of the adapter:
untrusted Python callers or arbitrary implementations must never be permitted
to inject them. Structural checks on a claim establish no provenance. An
unqualified dependency must refuse; the adapter cannot attest the injected
implementation or the host. A deployment needs a qualified independent issuer,
verifier, trusted handoff and live observer, with authentic current session
identity, namespace and mount identity, and replay/revocation state. None has
been established by NZ-078.

The actual root metadata comes from fstat using NZ-066's exact nine-field
identity: dev, ino, full mode/type, UID, GID, nlink, size, mtime_ns, ctime_ns.
UID 0, directory type, positive link count and no group/world write are
required. The expected identity is supplied exclusively by the verifier.
The borrowed FD and a separately owned non-inheritable duplicate must match
the expected context and tuple before inspection and after inspection.
The verifier consumes once and rechecks before and after the existing
`inspect_profile` call. Refusal or uncertainty discards observations; the
adapter closes its owned duplicate exactly once, never closes the borrowed
descriptor, and withholds results on uncertain close. No descriptor escapes.
The underlying diagnostic still owns its own internal duplicate. External
authority consumption is intentionally irreversible even when inspection fails.

The trusted caller must hold its FD stable and prevent concurrent descriptor
reuse. The observer and verifier must avoid mutating descriptors or context.
Snapshots cannot exclude an intervening transient change, an identically
reused descriptor, a compromised host or a kernel-call hang. This adapter
does not establish an atomic namespace snapshot, physical containment,
external deadline, or OS-level root authentication. Actual Linux/WSL
namespace/mount probing and qualification of the independent authority,
observer and verifier are **NOT_RUN / HOLD**. No WSL, bwrap, M130, runtime,
CI, provider, installation, elevation or system modification was invoked.

## Focused validation, 2026-12-22

Windows Python 3.13.3, isolated interpreter, standard library only. One
campaign; all descriptor operations, context observations, authority
provenance and the inspector result are mocks. No physical root, profiles,
mounts or content are accessed. Fixture success yields only a diagnostic
under HOLD_EXTERNAL_BOUNDARY. No physical Linux test was run.

Command (CMD):

```cmd
python -I -S -B -c "import sys,unittest; sys.path.insert(0,'.'); suite=unittest.defaultTestLoader.discover('tests',pattern='test_wsl_pf02_root_binding.py'); result=unittest.TextTestRunner(verbosity=2).run(suite); sys.exit(not result.wasSuccessful())"
```

Exit 0. Complete output:

```text
test_all_nine_metadata_fields_must_match (test_wsl_pf02_root_binding.RootBindingTests.test_all_nine_metadata_fields_must_match) ... ok
test_authority_exception (test_wsl_pf02_root_binding.RootBindingTests.test_authority_exception) ... ok
test_cleanup_uncertain_discards_diagnostic_without_retry (test_wsl_pf02_root_binding.RootBindingTests.test_cleanup_uncertain_discards_diagnostic_without_retry) ... ok
test_duplicate_alias_never_closes_original (test_wsl_pf02_root_binding.RootBindingTests.test_duplicate_alias_never_closes_original) ... ok
test_duplicate_cross_mount_same_inode (test_wsl_pf02_root_binding.RootBindingTests.test_duplicate_cross_mount_same_inode) ... ok
test_duplicate_failure_no_retry (test_wsl_pf02_root_binding.RootBindingTests.test_duplicate_failure_no_retry) ... ok
test_duplicate_inheritable (test_wsl_pf02_root_binding.RootBindingTests.test_duplicate_inheritable) ... ok
test_duplicate_invalidated (test_wsl_pf02_root_binding.RootBindingTests.test_duplicate_invalidated) ... ok
test_false_unqualified_or_malformed_authority_result (test_wsl_pf02_root_binding.RootBindingTests.test_false_unqualified_or_malformed_authority_result) ... ok
test_fixture_success_and_replay (test_wsl_pf02_root_binding.RootBindingTests.test_fixture_success_and_replay) ... ok
test_forged_evidence (test_wsl_pf02_root_binding.RootBindingTests.test_forged_evidence) ... ok
test_initial_context_mismatches (test_wsl_pf02_root_binding.RootBindingTests.test_initial_context_mismatches) ... ok
test_inspection_failure_closes_duplicate (test_wsl_pf02_root_binding.RootBindingTests.test_inspection_failure_closes_duplicate) ... ok
test_missing_dependency_or_proof (test_wsl_pf02_root_binding.RootBindingTests.test_missing_dependency_or_proof) ... ok
test_postinspection_context_change (test_wsl_pf02_root_binding.RootBindingTests.test_postinspection_context_change) ... ok
test_postinspection_revoked_or_stale_grant (test_wsl_pf02_root_binding.RootBindingTests.test_postinspection_revoked_or_stale_grant) ... ok
test_postinspection_root_replaced (test_wsl_pf02_root_binding.RootBindingTests.test_postinspection_root_replaced) ... ok
test_preinspection_context_changed_during_recheck (test_wsl_pf02_root_binding.RootBindingTests.test_preinspection_context_changed_during_recheck) ... ok
test_preinspection_revocation (test_wsl_pf02_root_binding.RootBindingTests.test_preinspection_revocation) ... ok
test_profile_hold_discards_observations (test_wsl_pf02_root_binding.RootBindingTests.test_profile_hold_discards_observations) ... ok
test_unsafe_expected_root_even_if_metadata_matches (test_wsl_pf02_root_binding.RootBindingTests.test_unsafe_expected_root_even_if_metadata_matches) ... ok

----------------------------------------------------------------------
Ran 21 tests in 0.099s

OK
```

SHA-256 of exact worktree bytes before and after the campaign:

| File | Before / after (identical) |
| --- | --- |
| tools/wsl_pf02_root_binding.py | e66c3e45ddfaf7afc80b672f16a2ae34027c847646bcef5b62c69b77da4f6628 |
| tests/test_wsl_pf02_root_binding.py | 13c497734ae34a8a261115d01e6d9c7ded18c835d4094348dce797d75068590c |
| tools/wsl_pf02_diagnostic.py | 600163362b2c98b4259b0cfc277822191c765a4d70a5d954428b6d7eb9ac21e6 |
| tools/wsl_pf02_contract.py | 5dc5e05511dd6b1624dce18b75edb093a2a2f398ccffe70f3ea0893b1b4ed41a |
| tests/test_wsl_pf02_diagnostic.py | d9d65b6226f8fa30732a41158e82d74d005d16431e17fa8f7e552343c5945b38 |

## Next decision

HOLD pending independent designation of the actual live Ubuntu root and a
qualified proof issuer, verifier, trusted FD handoff and observer. Acceptance
requires externally sourced expected claims, authenticated live session and
distro, exact namespace/mount/metadata correspondence, one-use and live
revocation enforcement, verified descriptor ownership and cleanup, then a
separately authorized physical target test campaign under the independent
boundary. The fixture campaign alone cannot close D1.
