# NZ-069 — PF02 sealed staging diagnostic

**Candidate disposition: DIAGNOSTIC ONLY / HOLD_NATIVE / HOLD_EXTERNAL_BOUNDARY / NO_NATIVE_ADMISSION.**

Base: `83e0909698f3d798817d880cb56a59eee6580f87`; work branch: `candidate/nz069-pf02-sealed-staging`. This is independent of NZ-066. Scope is limited to the staging adapter, its focused tests, and this record.

## Contract

`stage_authorized_bytes()` accepts a complete ordered tuple for the exact 13 NZ-063 `ProfileObject` entries. The caller supplies already inspected bytes through `AuthorizedBytes`; this module never opens a path, reads a host profile, resolves aliases, or copies a runtime. It checks exact profile identity, object count/order, byte type, size, SHA-256, ELF/source type, and the NZ-063 budget of 8 MiB per object / 16 MiB aggregate before creating any memfd. Extra, missing, duplicate, reordered, wrong-sized, wrong-hash, or wrong-type inputs return HOLD.

On supported POSIX hosts, each object is copied in bounded `pwrite` chunks to a `memfd_create` descriptor with `MFD_CLOEXEC | MFD_ALLOW_SEALING`. The adapter verifies close-on-exec, applies exactly `F_SEAL_WRITE | F_SEAL_GROW | F_SEAL_SHRINK | F_SEAL_SEAL`, requires exact `F_GET_SEALS` readback, and checks bounded descriptor readback byte-for-byte and by SHA-256, including EOF and seal recheck. A private single owner retains descriptors; it has no FD accessor and closes every partial descriptor on failure. Cleanup uncertainty returns HOLD. Unsupported OS/APIs have no positive route and no writable staging fallback.

Successful status is only `STAGED_DIAGNOSTIC_ONLY`. It means those supplied bytes were copied and checked under the observed API behavior. It does not claim a kernel-guaranteed duration, complete dependency closure, `/runtime/` topology, loader compatibility, FD closure for a future workload, PF02 acceptance, native PASS, or proof authority/fence. Those remain HOLD. No real POSIX staging run was made; no WSL, bwrap, VM, installer, sudo, provider, CI, product/M130, or live inference was used.

## Focused evidence

The focused suite uses only small synthetic source bytes and mocked memfd/fcntl/read/write/close behavior. It covers exact staging, input mismatch, missing/extra/duplicate objects, missing seal readback, uncertain content readback, partial cleanup, owner cleanup uncertainty, and Windows/unsupported API rejection. POSIX behavior is **NOT_RUN** because no already-approved isolated POSIX runtime was available in this mandate.

Windows local run: `py -3 -B -m unittest tests.test_wsl_pf02_sealed_staging -v` — **10 passed**, exit 0. This campaign used mocked descriptors only; POSIX remains **NOT_RUN**. The pre/post SHA-256 values match:

| File | SHA-256 before | SHA-256 after |
|---|---|---|
| `tools/wsl_pf02_sealed_staging.py` | `c50daaebaa6259f2acdc494e34f698e89bcf30472f1741233ac99a1c6cf9cd36` | `c50daaebaa6259f2acdc494e34f698e89bcf30472f1741233ac99a1c6cf9cd36` |
| `tests/test_wsl_pf02_sealed_staging.py` | `538d549d7fe9225376393444aa4216bdf488df72e4f671cdab33e6611575f43e` | `538d549d7fe9225376393444aa4216bdf488df72e4f671cdab33e6611575f43e` |

No broader suite is implied.

## Next acceptance criteria

Keep native admission, external boundary, proof authority, and fence at HOLD. A later separately authorized task would need an existing approved isolated POSIX runtime, exact supported kernel/API evidence, descriptor-based independent seal/readback observation, close/cleanup evidence, and separate qualification for namespace layout, loader behavior, complete runtime closure, FD perimeter, and physical bounds before any native decision.
