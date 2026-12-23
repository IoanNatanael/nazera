# NZ156 H01/H02 integrated candidate

Mock validation PASS. Candidate only, branch candidate/nz156-h01-h02-integrated.
GitHub inputs verified by SHA. Parent NZ147 6c6c59fa2b811eed054653c2049c2c0a683ad8d3,
donor NZ146 b5b4a57acdc13ea443f08a3fc8b13b571a1b06aa,
merge base NZ140 ceb81ebf41526464c2c33d0cc08169d4a3f2a202.
The NZ146 report is retained verbatim as historical evidence.

## Changes and limits

- H02 uses the donor authority blob and reconciliation warning. Closing wake checks
  the marker. The boolean completion wait and persistence must both succeed for
  an active flight. Failure exits 1 even if persistence was recorded. Shared
  two-second budget, sticky latch, no retry. H02-01 through 22 retain donor
  oracles with only NZ147's in-memory credential setup.
- NZ152 F01. A console write already in progress can become visible after closing.
  Physical suppression cannot be guaranteed. Closing invalidates redemption at
  the existing checks including session commit. Pending state is cleared on a
  nonblocking lock acquisition. If busy, memory may retain an unusable code.
  No console I/O under either lock and no STOP wait on pairing. P18 blocks mock
  publish, completes shutdown, releases publication and verifies 403 and no session.
- NZ152 F02. Private GET, POST and download now use redirect error mode as
  pairing already did. VM checks options, single attempts on simulated errors
  and a stale STOP denial after session rotation. No browser network claim.

## Single Windows campaign

Python 3.13.3 -I -B -X utf8 with private TEMP/TMP/TMPDIR and RSA_DATA.
NZ146 runner guards unchanged, collection and body accounting extended to
direct Pairing methods only to avoid inherited duplicates. Preflight exit 0.
40 collected, 40 distinct bodies entered, 22 H02 and P01 through P18 passed,
0 failures/errors/skips, 0 forbidden attempts, 23.905 s, exit 0.
PowerShell rendered blank unittest stderr separators as RemoteException lines.
Node 24.13.1 syntax checks passed for ui.js and both VM scripts. Pairing passed.
Temporary STOP fixture loaded requireSession through api and called observeStop(false)
at startup. Original assertions unchanged. Recorded, timeout, error and limit
passed with one POST each and zero remaining timers. All JS exits 0.

Local SHA-256 evidence (raw log and harnesses excluded from Git)

    NZ146 runner E9A7969203204B43DCA5C023FBF6BAEC9D0212A188FC6F13FE091C9FF84917A8
    NZ156 runner 46A0CAB6062F678441B7E6220790340AA797339B0978719237FBF650591C461C
    STOP setup   882F2C3753EEABFE9AF74C42918160BAE79CBB0AE4F541064401BD26DFB19B40
    campaign.log D52207D23696199B51DB793DCF7D80FC2458D68628EEBA1A3E7747047263A4E8

HOLD for H01 OS identity, native console, headless and NEXUS, and H02 physical
termination. Learning OFF, Restricted, Free-only. No live endpoint, provider,
native qualification, CI, merge or deployment. Next independent review should
confirm the exact parent, eight paths, both donor blobs, preserved oracles,
closing and redirect boundaries, evidence digests and GitHub readback.
