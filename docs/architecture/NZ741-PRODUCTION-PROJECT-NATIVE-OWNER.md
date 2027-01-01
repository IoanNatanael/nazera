# NZ741 — Production ProjectSession: native owner prerequisite

Exact source `c3094209c9bd6b0caba8cf3b93d7b23e17f47775`, tree
`d3bf1bcf17fa87bfecf8592f4565c972ea85528f`. Decision:
**HOLD_PRODUCTION_NATIVE_OWNER_UNAVAILABLE**. The executable environment is
Linux/POSIX CPython 3.12.16; `ctypes.WinDLL` is unavailable. No native Windows
owner proof, new lock acquisition, real profile access, product startup,
provider or operational authority was attempted. This is not a new fixture
or positive v1 owner implementation. `ProfileObservation` v1 remains OFF/HOLD.

## Existing code that can be reused (not the fixture authority)

| Exact path and lines | What is actually available / missing |
| --- | --- |
| `profile_guard.py:1–54` | `_PID`, `_LOCK`, `_HANDLES` keyed by resolved normcase path. Windows `CreateMutexW(None,False,Global\\NAZERA-profile-<SHA256(key)>)`, refusal on `ERROR_ALREADY_EXISTS`, retained handle. This is named kernel object lifetime, **not an acquired thread-owned mutex**. POSIX is a distinct advisory `flock` mechanism. No generation/release API or native file identity for the Windows object. |
| `storage_paths.py:37–43,123–163,174–192` | `StoragePaths(profile,workspace)` and `_session_paths` contain paths only. `session_paths()` can discover/validate/migrate real profiles, create dirs, acquire both locks, then publish selected paths. Its lock order is `storage_paths.LOCK` → `profile_guard._LOCK`. Never call it to discover a ProjectSession owner. In Windows normal selection workspace is `profile/workspace`; override/POSIX can be same directory. Separate native scope must explicitly cover either shape, not invent a second lock. |
| `project_native_transaction_owner.py:41–70,88–109` | Existing actual Win32 `_check_mutex(key,handle)` opens **existing** named object with `OpenMutexW(SYNCHRONIZE)`, compares original registry handle and temporary handle using `CompareObjectHandles`, closes only temporary handle. No create/wait/reacquire. `_Lease.check` rechecks PID, registry, both objects, path identities and DB/anchor existence. `_Lease`/`FixtureIdentity` is explicitly disposable, not a production owner. It returns directory identity + retained handle, not an independent persistent mutex file ID. |
| `tools/restricted_demo/native.py:68–93`; `safe_artifacts.py:427–481` | Existing Windows directory read handles (`OPEN_EXISTING`, `OPEN_REPARSE_POINT`, no delete sharing) and owner/DACL inspection; ancestor handles compare reparse attributes and final normalized paths. The artifact helper yields no Windows handle to its caller, so it alone cannot supply a new native file-ID observation. Source-directory DACL in NZ718 does not prove a future profile DACL. |
| `engineering_execution.py:33–85` | Existing final path/reparse validation on a Windows artifact read handle. Do not import its runtime or reuse exclusive artifact sharing for the SQLite DB. It does not expose a production SQLite handle identity. |
| `execution_authority.py:29–49,688–708`; `stop_signal.py:12–19` | Sticky `_STOP` Event and exact existing workspace marker. `is_stopped()`/`control()` select workspace through the storage resolver; `startup_recover()` is a writer. Neither is an observation-only owner lookup. Marker presence or OSError is STOP. Missing marker with missing parent is not positive clearance without an already validated workspace. Persisted ledger STOP must be checked separately by the protected metadata reader. |
| `app.py:1–17,823–827,1934–1992` | Current direct entry exits3 before session selection. Legacy/R1 paths and ordinary server startup cannot mint a production ProjectSession. Pair token is not owner/session generation. Closing latch and STOP are independent, and prebind/R2 remain HOLD. |
| `project_session_preflight.py:26–55,113–145,216–235` | NZ738 expects previously selected paths, generation and five distinct/coherent integer `(device,file)`-style identities, including profile/workspace **lock** identities. Windows named mutex is not a filesystem object. Supplying a handle number, path digest, directory ID, or invented pair would misrepresent the contract. V1 returns no READY even with coherent owner/legacy anchor. |
| `security_state.py:2623–2692` | Existing read-only HostConnection (`mode=ro`, query_only, explicit consistent transaction, DELETE journal, validated anchor before/after). Production metadata integrity is a separate pending boundary; do not strip HostConnection or pass a disposable FixturePin. |

Unchanged source SHA-256: `profile_guard.py` `c3dc211a1c11945a90fd6b66404a9d7a13c438a8a2a626cbb9bc4622e1729b5e`; `storage_paths.py` `6a28db32c86bba87b5e2c81d63a0fae35f4907484145a35f310ee0a58901278d`; `project_native_transaction_owner.py` `04307f198e804fa06ba56b6e63e5d4c4933bcc2c26085e53631d1e5d7484c1d3`; `project_session_preflight.py` `19523b64e4d2cdccc8bae763970c49045239752bb3a6f73cb32df2d52f02f919`; `tests/test_project_native_transaction_owner.py` `f8cd0547bb024ed7f78bc02d120e98c3071cc9ecf4c487cd27de6f03e26faa51`.

## Next implementation contract (new version; not an auto-repin)

1. New isolated `project_session_native_owner_v2.py` and new ProjectSession
   contract version. A trusted host lifecycle, **after independently approved
   startup/selection**, binds the exact already published `StoragePaths`
   object, PID, private owner, same actual sticky STOP Event, and one fresh
   nonzero generation per host/selection epoch. Generation is minted by the
   owner, not browser, model, pairing token, pathname or environment. Until
   that lifecycle exists, construction refuses before path/DB read. No
   default owner, no `session_paths()`, no `profile_guard.acquire()`, no
   migration, no manual `_session_paths` assignment, no real profile lookup.
2. Separate typed `FileIdentity(volume,file_id)` and private
   `WindowsMutexWitness(canonical_key,retained_handle,epoch)`; no fabricated
   integer lock identity in v1. A witness is internal, cannot be serialized
   as a grant, and is only valid while the cooperating original owner promises
   no close/rebind during the operation. Capture registry value under the
   existing lock order; compare PID, `_session_paths is bound_paths`, map
   identity and epoch before/after using the existing `_check_mutex` primitive
   for each **distinct** canonical key. If key/handle absent, object comparison
   fails, close/cleanup unknown or epoch differs, poison permanently. No
   replacement, retry, acquisition or switching to advisory POSIX proof. A
   brief secondary lookup closes immediately; do not retain a duplicate that
   would extend the original named object's lifetime. This is trusted
   cooperating host evidence, not protection against arbitrary same-process
   handle-number reuse or same-user malware.
3. Native path observations, separate from mutex witnesses: keep existing
   no-delete-sharing read-only handles on canonical local ancestor/profile/
   workspace directories during the read; verify normalized final path,
   exact reparse refusal, owner/DACL and actual native file IDs on those handles.
   The candidate Win32 file-ID observation (`GetFileInformationByHandleEx`,
   FileIdInfo) needs explicit ABI/target review: existing code uses attribute
   tag info, not FileIdInfo. Open database only as an existing metadata/read
   handle with compatible sharing, no creation/write/delete; verify same
   file identity before/after the separately protected SQLite read. Python
   SQLite path + retained directory/file handles are a cooperating host fence,
   not a claimed native SQLite file-handle attestation. If that distinction
   cannot be made safely, retain HOLD. Reject alias/reparse/UNC/unknown owner
   or uncertain ID observation before metadata/content. Do not mutate DACL or
   configure native isolation as part of this seam.
4. Observe fast `_STOP.is_set()` and closing/revocation before native path
   access, and check `stop_signal.requested(bound_workspace)` only on the
   already validated exact workspace. Repeat before protected read, before
   export, and after positive read exit; ensure the STOP Event object and
   epoch themselves did not change. Marker or uncertainty is HOLD_STOP, never
   cleared. Persisted `control.stopped` from the exact anchored protected
   reader is an additional independent requirement, not a replacement for the
   immediate latch/marker. Do not hold a lock across STOP callbacks or use
   `startup_recover()` to turn a read into recovery. Preserve STOP priority.
5. Keep original ownership alive across the read and positive handle closing;
   if release, session swap, selection change, PID drift, any path/lock/epoch
   change, readback/cleanup ambiguity or STOP occurs, discard output and poison
   the attempt. No content/metadata or identity values returned to browser;
   status only. The new owner by itself can reach at most
   `NATIVE_OWNER_OBSERVED_METADATA_HOLD`, not READY, grant, memory opt-in,
   model transport, START or operational authority. Production metadata
   anchor/reader remains independent and must be approved separately.

## One native prerequisite on the laptop — separate approval, offline

First obtain the ordinary non-elevated Windows **read-only target** report
from NZ718/NZ723 for the exact trusted distribution. It does not prove a
mutex or a private profile. The next one-command native prerequisite is the
existing NZ381 temporary fixture's positive held-object check and actual
loss/replacement cases, on exact present source. It is not a product start:
those tests create a new disposable temp directory/DB and acquire **only
its own synthetic** profile/workspace mutexes as test setup, so run only
when this specific disposable native test is separately authorized, offline,
with ordinary non-admin CMD, preinstalled trusted Python 3.12–3.14, from the
verified source directory, with no `RSA_DATA` override. Do not point any
argument at an actual profile. The command refuses non-Windows, skips,
failures and wrong test counts. The audit hook rejects sockets, child
processes and named runtime/provider imports. No external logs/data needed.

```cmd
"C:\Python313\python.exe" -I -S -B -c "import os,sys,unittest; assert os.name=='nt' and 'RSA_DATA' not in os.environ and os.environ.get('NAZERA_SESSION_POLICY','restricted').strip().lower()=='restricted'; sys.path[:0]=['.','tests']; sys.addaudithook(lambda e,a: (_ for _ in ()).throw(PermissionError('OFFLINE')) if e.startswith('socket.') or e in {'subprocess.Popen','os.system','os.exec','os.spawn','os.startfile','urllib.Request','webbrowser.open'} or (e=='import' and a and a[0].split('.')[0] in {'app','engine','autonomous_engine','credentials','external_providers','gemini_api'}) else None); import test_project_native_transaction_owner as t; n=('test_exact_host_and_unchanged_accepted_guards','test_database_replacement_and_absence','test_directory_replacement','test_actual_lost_mutex_before_commit'); r=unittest.TextTestRunner(verbosity=2,failfast=True).run(unittest.TestSuite(t.NativeTests(x) for x in n)); sys.exit(0 if r.wasSuccessful() and r.testsRun==4 and not r.skipped and not r.expectedFailures and not r.unexpectedSuccesses else 3)"
```

Expected **4/4, no skip**, actual compare already held objects and refusal
on actual original mutex loss/directory or DB replacement; only synthetic
fixture evidence. [NZ417](../security/NZ417-NATIVE-BOUNDED-METADATA-ENVELOPE.md)
recorded historical original NZ381 17/17 on Windows at another source; no
current Win32 execution was performed in NZ741. Existing fixture does not
establish exact private-profile DACL, typed native owner epoch or new
production metadata anchor. Even positive current 4/4 permits only designing
and qualifying the new versioned owner port; all live paths remain HOLD.
