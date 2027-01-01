# NZ762 — private native owner observation, mutex only

Base `410798c5d7554450726e0f1c5baa5b84b84b4e01`, tree
`511869283ce08420326b6f752bb72998907444c5`. Implements only the first two
steps of [NZ741](NZ741-PRODUCTION-PROJECT-NATIVE-OWNER.md). Current product
and ProjectSession v1 remain **HOLD**. No actual Windows observation was run.
No code or pins in `storage_paths`, `profile_guard`, `app`, `project_session_preflight`
or the existing `_check_mutex` implementation have been changed.

## Private boundary

`project_session_native_owner_v2.NativeOwnerObserver` defaults OFF. The
observer requires a separate `ReviewedHostLifecycle` port, supplied only by
cooperating independently approved host selection code after startup and
selection are qualified. No concrete production lifecycle is wired, no
browser/model/HTTP input, no automatic host acquisition. `SelectedHostEpoch`
contains the exact selected `StoragePaths` object, host-minted nonzero
generation, PID, existing actual sticky STOP Event and separate sticky
closing Event. The host must return the same epoch object while current.
One attempt per cooperating lifecycle instance; a bounded process-local
PID/generation claim set prevents reuse through a different lifecycle object.
Generation reuse, exhausted bound, unknown owner, selection/rebind, STOP,
closing, registry drift, compare failure or overlapping observation poisons
that instance permanently. There is no reset/retry method.
Admission, overlap poisoning and status construction share one short state
lock; callbacks and native comparisons are outside it. Finalization checks
the exact built-in STOP/closing latches again before a mutex-observed status.
STOP after that point remains a separate later observation, not permission
to perform any work. Callback failures and unexpected exceptions are
sanitized to fixed statuses; no path, handle or exception text is emitted.

POSIX refuses before calling the lifecycle or importing any host-specific
comparator. On Windows, the primitive demands the already-loaded actual
storage/guard/authority modules rather than initializing new registry or STOP
state. Known sticky R1 rehearsal attempts and the historical OFFLINE_DEMO
mode are refused. Their absence is not proof of production provenance;
the separate reviewed lifecycle remains mandatory. It never calls
`session_paths()` or `profile_guard.acquire()`, never
resolves/stats a profile path, and never opens a database or reads files.

The pure `_EpochBinder` snapshot runs under the actual existing lock order
`storage_paths.LOCK` then `profile_guard._LOCK` (Python coordination locks,
not native lock acquisition). It independently requires exact `_session_paths`
object identity, actual guard PID, actual retained `_HANDLES` dict identity,
exact distinct canonical keys derived lexically from the selected paths,
unchanged retained integer handle values, and same actual STOP latch object.
Same profile/workspace uses one key; distinct keys cannot present the same
handle. `_WindowsMutexWitness` is private, typed, not a filesystem ID or v1
`ProfileObservation`; neither snapshot nor handle/path/generation is returned
as a response. No duplicate retained handle or persistent reference to a
second OS object is created by the new module.

Actual Win32 branch reuses the unchanged `_check_mutex` from
`project_native_transaction_owner.py`: `OpenMutexW(SYNCHRONIZE)` of the
existing named kernel object, `CompareObjectHandles` against the retained
original, close the temporary lookup only. The native call does not wait on,
create, acquire or reopen a missing ownership claim. The observer rechecks
state after each native comparison, re-observes the lifecycle epoch outside
locks, and repeats the native comparison before status publication. Fast STOP
and closing are checked before/after. An exception/cleanup uncertainty poisons;
no retry or new lock acquisition. The existing native primitive is reused,
not a claim that arbitrary interruption or malicious same-process handle
reuse is impossible. No owner callback runs while holding the registry locks.

## Status and remaining prerequisite

At most, an actual successful Win32 comparison could return
`HOLD_NATIVE_MUTEX_OBSERVED_FILE_METADATA_UNAVAILABLE`, with
`windows_mutex_observed=true`. This is point-in-time cooperating-host named
mutex evidence only. File identity, directory reparse/DACL, database identity,
STOP marker and persisted ledger, metadata anchor, native START and memory
remain unmeasured/unauthorized. No status is READY. A protected read lifetime
binding and independent native directory/file and metadata ports remain
future separately reviewed prerequisites; the current production startup
HOLD is untouched. The explicit current laptop offline prerequisite in NZ741
still applies; no native fixture activation in cloud.

## Actual Linux verification

Current tests exercise actual POSIX refusal before lifecycle access, default
OFF/missing lifecycle without host module imports, and pure binder transitions
against inert synthetic existing `_session_paths`, registry and Event values.
No paths exist/are accessed; no OS/native mutex is acquired or compared in the
tests, and no synthetic positive native result is reported. Tests cover
same-directory deduplication, distinct-handle alias denial, PID, registry,
handle, selected object identity and epoch drift, sticky STOP/closing and
one-shot lifecycle/generation claims. A concurrent state admission poisons
the outer result, final STOP suppresses an inert candidate, and arbitrary
lifecycle exception text is refused without native calls. Existing NZ738 v1 classifier is tested
separately. Windows NOT_RUN; no profile/model/network/provider/START.
