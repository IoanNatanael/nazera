# NZ556 — selected project file tree, POSIX fixture only

## Host-port design (before implementation)

NZ366 §§2–6 reserves a Files/Import rail; NZ367 Slice B requires a separate
physical root gate. Current project-read-note explicitly excludes files.
This increment implements only selected-directory metadata, not content,
import or UI. RootVerifier in the existing Store is a trusted host port;
the historical synthetic strings are NOT filesystem authorities. A test-only
verifier will independently provision and recheck actual private POSIX
directories under one fresh nz556-* base, with projects/alpha and projects/beta
siblings of profile, and the actual profile as excluded inventory. No default
verifier, registration endpoint or live root selection.

A frozen approval binds owner, P read binding, protected Store/lease/pin,
generation/latch, exact project/conversation/revision, independent checked
ledger+metadata pair and anchor hash, registered RootProof and physical
directory identities for the exact relative directory. Root path must be
the exact approved child of the independently pinned fixture base/projects,
not a path from the request. Before any selected root I/O use original
query-only Store transaction, composite _owned before _scope, compare
registered path/key/object ID and verified exclusion/peer relationships.
Require positive read exit; repeat after enumeration and before release.
Only ordinary metadata policy, current independent observations and STOP clear.

Use the same POSIX openat pattern as safe_artifacts._directory, but retain
every ancestor descriptor for explicit parent-link identity readback.
Starting from the trusted absolute directory chain, O_DIRECTORY|O_NOFOLLOW
read-only and fstat bind actual dev/ino/uid to independently approved
ancestry; only exact child components via dir_fd. Base/projects/root and
relative chain private and same device. Never list_files (unbounded listdir),
resolve, walk, glob, arbitrary reopen or content open. Validate portable
ASCII tokens, <=5 components/512 bytes, DOS names/aliases/hidden denied.
Independently approved exact child chain; for an explicit traversed parent,
bounded name-only scan checks case ambiguity of that component, never exposes
parent contents and never recurses. Only target one-level metadata rows
are returned, each scan stops at 129 and HOLD without partial output.
Reject unsafe entries, links, special nodes, cross-device or foreign UID,
and case-fold collisions. File size only; directory size projected as 0.
Deterministic lexical order. Compare complete second bounded pass and
descriptor/parent link fingerprints, including directory ctime/mtime and
entry dev/ino/uid/mode/link count/size/ctime/mtime, around owner/anchor/STOP
and export. No atime equality claim. Last stat recheck after final owner
callback; no physical atomicity claim outside this point-in-time boundary.

Use existing fixture-only export guard for each name and entire bounded
32 KiB result. Fixed no-content HOLD on any uncertainty. No permission,
mission, provider, grant, persistent state or write API. Same UID adversary,
bind mounts, mount namespaces, native Windows junctions/reparse/ACL,
physical root safety and actual client roots remain HOLD. No actual file
contents are accessed by the listing. Provisioning and test oracle can
write/read synthetic fixture material outside the product listing.


## Implementation and actual scoped evidence

**GO_SYNTHETIC_SELECTED_FILE_TREE_METADATA / HOLD_CONTENT_IMPORT_HTTP_UI_NATIVE.**
No original file changed. `project_file_tree_fixture.list_directory` obtains
one independently approved FileTreeApproval and fresh distinct observations,
with exact owner-selected p/c/revision/relative, typed protected read binding
and current pin/lease/verifier/exclusions/latch/generation, identity and pair.
Root proof matches actual persisted path/key/object ID and complete fresh
ancestor proof. No alternate root or Store, no goal/mission/read-content
authority. Direct foreign request is rejected before owner/root/scan;
even separately asserted wrong composite fails existing _owned before
_scope. Original metadata STOP marker, latch and control row checked.
Observed orphan execution marker retains existing sticky isolation.

The test-only RootVerifier actually lstat-checks independently provisioned
root/ancestors and exclusion inventory. Strict fixture-only actual base
nz556-* must be derived from the exact selected protected profile identity.
The selected root is one canonical child under projects of that base.
Its actual root and child dev/ino/uid are pinned, the private base and
projects/root/children are same device; private directory mode required.
The verifier checks peer root metadata for existing Store overlap/exclusion
semantics; the adapter never enumerates the peer. Neither provider nor
filesystem root path is inferred from a browser field or synthetic string.

The positive original transaction path checks query_only, SnapshotPair,
control stopped=0, composite ownership and revision before root check;
three actual checked read exits around enumeration/export. The descriptor
chain is linked from the filesystem anchor and checked on every pinned
handle. Global ancestor identity/mode (not changing global timestamps)
is compared; private chain full fingerprint retains dev/ino/uid/mode,
link count, size, mtime_ns, ctime_ns. Directory scans are bounded individually,
including name-only traversal-component case checks, and never descend into
unselected directory contents. Two scans of requested directory compare
full metadata; last per-entry stat and chain check after final owner callback.
No file content open, digest, snapshot, recursion, write or mutation in
product listing. Existing safe_artifacts is unchanged; its private
_directory pattern informed the narrow adapter, no list_files use.

Output is frozen FileTree entries (relative name, DIRECTORY/FILE, size;
directory size 0), status SYNTHETIC_FILE_METADATA_ONLY and authority false,
lexical order; fixed FileTreeHold on refusal, no IDs/path/identity/partial
rows. Whole serialized output <=32KiB; original synthetic checked_record
and contains_secret run for each name and for entire result, fail closed
if boundary unbound. Actual credential registry is never used.
No content access or persistence; no HTTP/renderer, new import/export
function, index, write, rename or delete product API.

### Actual positives

- Alpha root: A.txt FILE 3, empty DIRECTORY 0, sub DIRECTORY 0, zeta.txt FILE 6.
  Explicit alpha/sub: child.md FILE 5; alpha/empty: 0 rows.
  Independently approved Beta root: peer-only.txt FILE 12. During all Alpha
  reads Beta not enumerated; Beta is only listed under its separate exact
  approved selection. 12 descriptor-only scans in four views (2 per target
  plus name-only traversed parent checks). Actual spy rejects file opens in
  projects, writer and conversation content methods; exact DB/anchor/rows
  and all provisioned file bytes/inodes unchanged.
- 128 actual regular files accepted, names/sizes exact and parity. 129
  actual regular files yields fixed HOLD and no partial; iterator checks
  cap before 129th stat. No ownership/root fallback.
- Negative cases actual: foreign IDs and invalid composite before root;
  relative canonical grammar, hidden/DOS/Unicode/colon/backslash/percent/
  traversal/control/overlength, case aliases in listing/traversed parent;
  symlink/hardlink/FIFO; root and child replacement, root and child symlink,
  wrong bound inode; drift in directory/entry during scan and same bytes
  replacement during guard; owner/STOP/mixed/orphan/marker absent restored,
  stale revision, wrong anchor/root/profile/observation, secret, unbound
  export guard, and checked reader exit loss before/after enumeration.
  No positive bytes on loss. Actual STOP marker in disposable fixture,
  physical process termination NOT_RUN. Negative injected changes belong
  solely to test provisioning/fault simulation, never the listing.

### Limits

Point-in-time cooperating-host synthetic qualification only. No same-UID
adversary resistance, no protection from bind mounts/mount namespace
manipulation, no physical crash durability or hostile filesystem/ACL
certification. No Windows/native/client-root access. Directory atime can
change by OS enumeration; content bytes, inode and protected metadata
parity actually verified, not exact atime. Parent chain outside fixture
does not use its volatile timestamp as authority. Scope and root proof
cannot be obtained from untrusted caller path; fixture verifier is test
only. Future private HTTP and approved UI rail are separate; import/content,
Windows root qualification, provider and execution remain HOLD.

## Actual verification

20/20 final selectori expliciți (17 noi +3 regresii originale bounded
owner/metadata/STOP). 0 final FAIL/ERROR/SKIP, 0 audit denials. UID1000,
Linux, Python3.12.16/SQLite3.55.0, env-i, UMask0077, -I -S -B, read-only
source, audit before product import, 90s/selector, fresh disposable fixtures.
Audit denies process/network/provider/credential/native and non-fixture
SQLite, permits synthetic within-root symlink/hardlink/FIFO provisioning;
no kernel-level physical isolation claim. 150/150 staged original source
blobs exact pre/post. Product baseline c4bbdd589d96ec97a8aa3d73846835fe9ed68d6f.
Guard SHA256 5fcd28c3e11de08a399175bf1f83eeea05ae56c4c9f995402ad0ec500807e698.

Preserved development raw:
- dev1 `e5fbcbb93d30dd2c2f29f87fc388a19c3140985a9facbe556b9b48829d28ec7c`:
  actual positive rows/parity followed by test teardown ERROR, because
  retire_bounded_fixture requires DB already absent. Test harness only
  fixed cleanup order; new disposable fixture dev2 PASS.
- new9 `9b15e543250818d62edd6692b2cb5898ae692f9b34876ece83cb11dfbf57e228`:
  actual HOLD after file metadata changed, test expected one scan but
  correct second bounded scan detected entry drift. Corrected new test
  to assert two scans for entry-only drift, one for directory identity
  drift, with one injected mutation. No previous disposed profile reused.
- Development 18/18 before final marker/identity tightening; only final
  20 exact-source selectors included in count.

|Path|Pinned original Git blob|
|---|---|
|docs/design/NZ366-PROJECT-CONVERSATION-UX.md|8f46828579a74b74c49bb05ce1b144beea84ad29|
|docs/architecture/NZ367-PROJECT-SCOPE-CONTRACT.md|d88588198b55e6abd4843d94d0d8076f80424949|
|static/index.html|fd704e22b50447f9a322a02b00c6b6c923b23051|
|project_scope.py|3f5184b5c28a1cc0b9392952db1a757599524838|
|project_read_only_http.py|839772a2c099072f7136e55c6943f27782b0d815|
|project_scope_adapter.py|964e0acaab1ad7903fda97d1b7cefb2984043e21|
|safe_artifacts.py|dfde55929f72728331c4924f41b75a843edbe1d5|
|project_native_transaction_owner.py|c785bee443620d6032ec731756f7510d1a2cd448|
|security_state.py|57a2bde352abae668b75f1f8500a973b8489149a|
|project_mission_handoff.py|f286213683b38820cba447352481feff46bf6c41|
|project_memory_scope.py|0a8697bf378198825194a9c6abd324508912ac3d|
|tests/test_project_metadata_bounds.py|6c4eb96db1bc4b33562155f050215b2ee6a8eeea|
|tests/test_project_metadata_integrity.py|cee1f6657a01b98ac1e56b2ad94626a7deca3aa8|


New module Git blob 92ca9f36e285241ecfde960ab481c9ec9982ea87,
SHA256 2bf5c08a582f71fcb974015b042fe34490947fa41793cdf1fe820f1faf0addf5.
New tests Git blob ce2a1012b651cdb1099023019741117e0de6cc06,
SHA256 30460036f66591089ad233f76686e005670ce03b81a8cf7804c4db0b1208177b.

|Log|Exact selector|PASS|SHA256 raw|
|---|---|---|---|
|verified_new1|test_project_file_tree_fixture.FileTreeTests.test_01_actual_two_projects_root_child_empty_no_content|PASS|e081209ea5fda2596f5cbfe98c7dfd911af33bd7230801d97f3b65df129c411f|
|verified_new2|test_project_file_tree_fixture.FileTreeTests.test_02_foreign_and_unapproved_before_owner_root_io|PASS|03c395eea9d3a75fdb82791fac9a09cf663b3c874607b11799dcdf8c83e540a2|
|verified_new3|test_project_file_tree_fixture.FileTreeTests.test_03_path_tokens|PASS|3f3efdbca8f7c45857b6965fb10527ab069fc42b8218f393eabaabdc80dabd2d|
|verified_new4|test_project_file_tree_fixture.FileTreeTests.test_04_bad_names_case_and_hidden|PASS|460fb3d77ba1fa996369df2fb72ca6687103f3f55b07dfe5189a115cb58b50af|
|verified_new5|test_project_file_tree_fixture.FileTreeTests.test_05_symlink_hardlink_fifo_no_content_open|PASS|1cbf3b27e9001570d0f13958eedefd84938cda5790af76f8fb340c620709a568|
|verified_new6|test_project_file_tree_fixture.FileTreeTests.test_06_exact_128|PASS|8facb88028dd940bbc53a718712de0f67f063e9eb759bdcebe92516d265de4ab|
|verified_new7|test_project_file_tree_fixture.FileTreeTests.test_07_129_hold|PASS|0f85f0421c23cdbc0ca78e186e3ed5d23682b4ad12de9ad5a53591fb2f93e434|
|verified_new8|test_project_file_tree_fixture.FileTreeTests.test_08_root_and_subdir_replacement|PASS|b1b334801899beef2360b614e5104bb0e28dfb6f239780491c706300bec0757a|
|verified_new9|test_project_file_tree_fixture.FileTreeTests.test_09_late_drift_during_enum|PASS|473f5c304f8b2e2f49b28c4e8948bc2669fb907459cbc953f8ee0a693eefb378|
|verified_new10|test_project_file_tree_fixture.FileTreeTests.test_10_owner_stop_and_mixed|PASS|f9bad627a81a0f1f6fd55e51ac35ed1dbf0a8a62ee3f4e9aae7fe705fe24f3a0|
|verified_new11|test_project_file_tree_fixture.FileTreeTests.test_11_late_owner_stop_export|PASS|7a1e3c0bc8dd1bd33accd58655e5a6b93b35bef4bb1eb3ef591cfe5aca8f586e|
|verified_new12|test_project_file_tree_fixture.FileTreeTests.test_12_checked_exit_loss_before_and_after_enumeration|PASS|e21703abc24c8267d0c9750f7defc40593e0525fb8590692dbea2688ef222430|
|verified_new13|test_project_file_tree_fixture.FileTreeTests.test_13_stale_revision_pair_and_root_proof|PASS|8c099f35690f984d37f8355be81281f2fabdcfee58d02a3d395106ffaba777e2|
|verified_new14|test_project_file_tree_fixture.FileTreeTests.test_14_late_same_bytes_inode_and_stop_marker|PASS|92f1f2bdbd7dec69ff96f057319a308205786e99324a2888b1f7d21e6e160adc|
|verified_new15|test_project_file_tree_fixture.FileTreeTests.test_15_owner_observation_anchor_and_unbound_guard|PASS|5c6a7b39786d3c8fa2286d869118eaf7b2f150d50b671d6ed2fe254552322991|
|verified_new16|test_project_file_tree_fixture.FileTreeTests.test_16_root_and_child_symlink_and_wrong_identity|PASS|a90cc603b857c3f8f72871ae59c2145e16721f953b996d31c8c6e3559bf2fbfe|
|verified_new17|test_project_file_tree_fixture.FileTreeTests.test_17_orphan_isolation_and_forged_profile_no_marker_io|PASS|1ad95ccd988d4b9f7387e231146ed143f815fcdba430b126024e946b64ce0dcd|
|verified_old1|test_project_metadata_bounds.BoundsTests.test_policy_pin_lifetime_and_no_unselected_or_conflicting_owner|PASS|a082993ec1b3404a0ec448243387c0286dec1e253b804d0357c12bb51d4abe72|
|verified_old2|test_project_metadata_bounds.BoundsTests.test_draft_replacement_subtract_old_and_append_clears|PASS|548eb70f9302056abd045897c4a7957f33397f0dbb84d1e6bf4d5f273a997906|
|verified_old3|test_project_metadata_bounds.BoundsTests.test_already_observed_latch_aborts_valid_edit_without_publication|PASS|ecea432251f5972191def8990bd5ed119177cd4274c14d2f8dd9959b6499c1ba|

Learning OFF; Restricted; Free-only; Decision2 OFF; Capture OFF. B467 HOLD, I6 UNKNOWN/HOLD NO_REPLAY. No launch, native, main, CI, merge, repin or activation.
