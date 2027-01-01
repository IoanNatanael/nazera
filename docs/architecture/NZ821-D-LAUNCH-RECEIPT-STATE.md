# NZ821 — D launch receipt state only (HOLD)

Exact inspected parent: `012d9c2b12af3b8670dde09e4c30dac7b01f577b`,
tree `7387da8abc6b78d543b4081a14cc6abb40ac7c3e`. No old pin, product
entrypoint, route, policy or native handoff is changed. No issuer exists.
`launch_admission()` is OFF; explicit enabled observation returns
`HOLD_NATIVE_LAUNCH_RECEIPT_ISSUER_UNAVAILABLE`. No caller evidence
argument, token, launch permission, listener or operational authority.

## Why the current handoff cannot issue this receipt

Historical `tools/restricted_demo/run_demo.py:98–139` holds actual
`native.locked(root/profile)` and checks DACL/owner, fresh identity
and exact challenge. Only the launch branch transfers those locks into
`_PROCESS_LOCKS` (an opaque ExitStack). It returns StoragePaths alone,
not the actual retained directory-handle owner or consumed challenge.
`restricted_policy.py:24–39` sets OFFLINE_DEMO for both acquisition
(`CONFIRM OFFLINE`) and launch (`START OFFLINE`).
`app.py:1956–1960` checks only that flag, port, session object; this is
not a launch-specific receipt. NZ762 production observer deliberately
refuses OFFLINE_DEMO, and cannot be substituted for a D handoff.

The new private state binder checks exact source-pin identity, exact
selected StoragePaths object, process ID, same retained pair object,
directory identity shape and one exact profile mutex registry entry,
launch action and challenge digest, fresh monotonic observations (≤2 s)
within a ≤300 s consent lifetime, no monotonic regression or observation
predating the prior admission check, actual process STOP/closing latch
identities; one capture and one consumption, permanent spend on any
ambiguity/replay. Lock order is storage LOCK → profile_guard LOCK →
private state lock; no native callback, path resolution or I/O under
these locks. Records and positive synthetic state results are **not**
physical proof, authorization or usable receipts. The binder does not
check native handles, actual DACL, freshness, source bytes or operator
challenge; tests use inert integers, paths and latches only.

## Next distinct integration (not implemented)

1. Separately reviewed versioned D handoff owns exact external trusted
   source/inventory verification, private fresh root/profile and native
   retained directory handles + actual selected profile mutex. It must
   retain the owner objects (not just historical ExitStack callbacks)
   and check actual object identity, DACL, source and ownership at issue
   and consume. Native Windows qualification and independent provenance
   pending. No source pin derives from HEAD or from the source itself.
2. The handoff itself consumes an explicit START OFFLINE challenge of
   bounded lifetime in the interactive console; acquisition-only must
   never issue. Bind PID, session, retained owner, exact independent pin,
   unique generation, actual sticky STOP and closing latches. Do not
   let request/browser/model or caller booleans manufacture evidence.
3. At a new private app entry, require that exact native-issued receipt
   and atomically consume it before constructing LocalServer. Historical
   direct START/HOLD and old NZ390 pins remain unchanged. No fallback
   if stale, replayed, foreign, closing, STOP or proof unavailable.
4. **Separate lifecycle qualification:** automatic expiry / STOP closes
   admission and listener; current marker/ledger plus pending/cleanup
   and positive worker/process/socket termination must be confirmed.
   Existing finish_stop is persistence-only and does not prove cleanup.
   Preserve owned data and HOLD on ambiguity; no automatic deletion.
   D is restricted visual pairing/status/STOP, not ProjectSession,
   R1/R2, provider/memory or ordinary product API access.

Actual Windows/native issuer NOT_RUN; START and RC3 HOLD.
