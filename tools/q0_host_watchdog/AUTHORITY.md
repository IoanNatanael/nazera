# NZ365 — Q0 protected one-shot authority candidate

**SYNTHETIC ONLY; not native Stage B qualification. Stage A NOT GRANTED;
Q0 STOP_BEFORE_LAUNCH.** Learning OFF, Restricted, Free-only.

Roadmap step 1 (section 7) at nazera-missions
`abe06d1e2f8975846a5041483ae7cca8a7262c83`, roadmap blob
`c86a402155853dd87dd78dced9bbf1ed7f61e8b2`.
Product parent `e7b8ab592ad5b98283813e547f26bca4409e548c`; NZ314 runbook
blob `3f3ee93345839c10dc8cc652d150e2c0d57b4086`; NZ361 watchdog blob
`97a1afa8de9afa422b19f0b8bcde6c1db55ec880`. Watchdog loop, all existing
files, former test bodies and product are unchanged. Former 24 tests
were not rerun or counted here.

## Concrete contract

`Registry(IndependentVerifier, clock=...)` implements the four existing
`ProtectedAuthority` methods. No native implementation of verifier or
backend and no CLI, activation, provision, boot, STOP command or VMMS access.
A trusted bootstrap must select the verifier, not accept it from a caller,
model, guest or untrusted plugin. The verifier must independently
authenticate the approved exact plan, immutable source/config, actual
protected execution principal/namespace, ownership, host epoch,
controller/watchdog process identity (PID plus creation), and live readiness
bound to the freshly issued challenge. The typed result is an interface
output, NOT a signature, ACL/token check or authority based on hashes.
Missing/unavailable/wrong/stale/expired evidence refuses. Default refuses
before registry access. No bundled favorable verifier; SyntheticVerifier
exists only in the tests with known independently arranged synthetic plans
and process identities. A native Windows registry capability is absent:
POSIX device/inode/uid checks are supplementary fixture checks, never
equivalent to NTFS handle identity/DACL or effective principal proof.

Externally trusted protected storage must already exist and be pinned to
exact root and DB object identity, registry/config/epoch/authority identities.
Registry never initializes, repairs, creates, replaces or clears storage.
Exact filename authority.sqlite; path identity rechecked before open, before
commit and after close. Reject noncanonical root, wrong owner/mode, linked
DB, missing storage, mismatched header/schema, existing journal/WAL/SHM,
integrity/digest failures. SQLite URI mode=rw or mode=ro (not create),
rollback journal DELETE, foreign keys, synchronous FULL, short 50 ms
busy timeout; readback uses a separate read-only connection. No claim
that pathname checks prevent a malicious privileged rename, that SQLite
C file accesses are mediated by Python audit hooks, or that OS/power-loss
durability/anti-rollback is established.

BEGIN IMMEDIATE, immutable canonical record and SHA256, exact constraint
and cross-namespace uniqueness for run/fence/challenge; approval, plan and
GUID unique. All records validated before use (128 rows, 2 MiB file,
4096 ASCII bytes per canonical record); no automatic resolving/retirement.
Per NZ314 a distinct approved GUID also refuses if any prior run is unresolved.
No UPDATE/DELETE in API; append-only triggers as additional protection,
not against an owner who can replace database/schema. The atomic committed
SPENT remains even if readback, storage recheck or deadline subsequently
fails. Only the current winning object can obtain its separate readback,
matching the full original record and time window; a fresh object cannot
reissue it. Uncommitted inserts roll back on close; no automatic retry
or reissue. The external authority must also preserve unresolved debt
if a failed transaction/host crash cannot reliably determine whether
commit/effect occurred; this candidate does not decide that ambiguity
or release a GUID. No clearing STOP even after an apparent Off.

STOP appends exact plan/fence digest, run/GUID, reason, monotonic timestamp
in its own short transaction; a wrong/missing/duplicate binding refuses.
Readback compares the exact record; restart is modeled by new Registry
objects and reopened real SQLite connections, not a physical reboot.
STOP persistence failure does not certify anything about VM state.

`preboot_projection(plan)` is a one-shot evidence-only diagnostic after
successful claim/readback. It requires a *new* independent bootstrap
observation for the same watchdog process, bound to fresh challenge and
exact consumed fence, after consumption. Rechecks persisted state/STOP
after the observation. No returned value grants operational authority.
This is not an atomic launch admission gate; STOP can race any returned
projection. The existing watch() API returns a final report, not a native
ready signal or authenticated bootstrap channel. A separately implemented
trusted bootstrap observer and atomic operator admission gate are required;
do not infer readiness merely from claim or a Python return, and do not
wire this diagnostic into any launch path.

## Synthetic qualification and reproduction

Scoped named unittest methods in test_authority_registry.py; no broad
discovery. Tests explicitly initialize only private temporary SQLite fixtures.
They exercise actual transactional/rollback behavior, fresh DB connections,
contention and concurrent claims, commit/readback loss, immutable STOP,
independent readiness negatives and separate bootstrap observation.
No VM launch/stop, provider, credentials, actual Windows/native API,
PC, CI or product effects; no watchdog loop test invoked.

To reproduce the scoped synthetic suite on isolated POSIX cloud (Python 3.10+):
```sh
cd tools/q0_host_watchdog
umask 077
python3 -I -S -B -c 'import sys,unittest,os; sys.path.insert(0,os.getcwd()); import test_authority_registry as t; r=unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(t.Tests)); sys.exit(not r.wasSuccessful())'
```
For the final bounded offline campaign, see the publication commit message
for exact staging guard, command, hashes and transcript; reproduce with
only these two Python files and unchanged watchdog.py in private staging,
RUNS restricted to fixture temp paths. No prior 24-test replay. The guard
audits Python sockets/subprocess, off-root file access, SQLite URI/path,
native imports/calls and cleanup; native SQLite C IO is limited by the
isolated fixture paths and fixed SQL transaction, not by the Python audit
hook itself. CPU 20 seconds, address space 512 MiB, file size 2 MiB.

## Remaining operator gates

Before any Stage B/boot qualification: separate Stage A approval; actual
dedicated principal, ownership/effective ACL and protected local NTFS
namespace; independent verifier, process bootstrap and challenge channel;
physical monotonic/termination proof and trusted anti-rollback/durability
across interruption/reboot; native host adapter and exact Off observation;
independent launch/STOP fence and approved serial collector. None of
these is manufactured by this registry. No external verifier or native
storage/boot admission implementation is shipped; preserve HOLD.
