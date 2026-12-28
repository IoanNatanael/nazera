# NZ472 — I5 CSV oracle contract revision

**GO_SCOPED_REVISED_I5_VM_AND_UNCHANGED_NZ466_VM / HISTORICAL_I5_FAIL_PRESERVED / RUNTIME_HOLD.**

## Scope and immutable inputs

Manual direct cloud relay, exactly one candidate.
- Product parent: `aa85580bca8ed2c589b4a853bc58bf1112874848`, tree `a4cf9ed7088cc747345b17bd8aecccef7921007e`.
- Authorized registry: `IoanNatanael/nazera-missions@2b01aba781fd0fdc52591144967d704ea4896213:missions/NZ-472.json`, blob `c157f810bc8ca21e9d61d7d2070932f4f89792f0`.
- Candidate: `candidate/nz472-i5-csv-oracle`. Exact ref absent (404), branch/commit searches empty and no active NZ472 Activity before start.
- Only modify `tests/test_integrated_i5_ui.cjs` and add this document. No product, other tests, B467 manifest/pins, launcher or runtime change.

## Historical failure is not a pass

The original I5 blob `b1d85b2131384264be6f52cae41bb971110825d7` (SHA256 `35db9342bb7a025068f4afab5e68526acda4943ada365d55a476b142df286ab9`) remains immutable in the parent and its ancestors. Independent source: [NZ471 independent acceptance](https://github.com/IoanNatanael/nazera-missions/blob/ffacaee6c1da0ffa0e2ef098a6625140322da6a1/docs/NZ471-INDEPENDENT-CLOUD-ACCEPTANCE.md), blob `d55457a76af9c18c346f7d4f8d01074747b10ad4`.

| Prior actual run (not rerun here) | Result | Original raw log SHA256 |
| --- | --- | --- |
| NZ471 final `aa85580bca8ed2c589b4a853bc58bf1112874848` | 0 PASS / 5 FAIL | `b6c8c4d3a9a432ac3ee5ca872b050e9e119d634ffa14a33ecf07bf41ed506e75` |
| NZ471 exact parent `60cab6821a42deabccbd0ecd5bf94460a48da60d` | 0 PASS / 5 FAIL | `b922e7fbf91d4645ce3187a8bb6925aea2865308ae6e8266a39371a0a4608f16` |

Both stop at the old `main.children.length === 3` common assertion (actual 4). Historical raw files and independent acceptance are untouched; this document references their existing digests, not reconstructed historical transcripts. No retrospective PASS for the old blob and no aggregate I5/I6 qualification.

The accepted NZ466 candidate `4643e61ab7ee37247b402d9ddb9215faf0e323d3` actual UI blob `20551b0e773dee56d1d995ddf034fbc351b0b233` deliberately adds the fourth, exact fixed save control. [NZ466 independent acceptance](https://github.com/IoanNatanael/nazera-missions/blob/71a1a05f8b8933137daf6b39fd67d51e5cfbf417/docs/NZ466-INDEPENDENT-CLOUD-ACCEPTANCE.md), blob `fbd52773f456573c5c880d77c6d58f22cef0c955`, confirms the original seven CSV tests. Actual NZ466 and NZ471 showOfflineDemo source were inspected: same ordered replaceChildren(header, button, result, save), not a newly admitted legacy node.

## Exact revision

The old generic count is replaced by the exact ordered allowlist:
1. Original header object containing the original global STOP button.
2. Button with exact label `Demo ISA · Restricted · Learning OFF · Free-only` and actual handler.
3. PRE result.
4. Button type=button with exact label `Salvează referința ISA (CSV, sintetic)` and actual handler; hidden **and** disabled initially and after lifecycle invalidation.

The existing DOM simulation gains only two computed getters (parentNode, isConnected) matching the existing NZ466 fixture, derived from actual tree links, not hardcoded true; these are needed by the actual conditional CSV exposure/clearing. It captures the actual initial header and counts any dynamically created anchor as an implicit download attempt. No working Blob/URL download capability is added to I5; the original unchanged NZ466 test separately exercises the explicit download and cleanup with its own mocks. Strict fetch queue, token checks, request counts, removed IDs and no lazy DOM remain. The existing seven forbidden IDs remain; actual NZ471 draft panel/load/text/save/discard/cancel/reconcile/status and note append descendants are also required to be present in source HTML but absent from the live D tree. Sidebar remains hidden/inert as before (not claimed removed).

All five names and bodies are retained:
- I506 verifies the exact four controls before and after the original inert navigation/timer assertions.
- I507 retains exact computed densities, actual emergency STOP and terminal status; extends the check to positive current paired/connected D and STOP eligibility, visible/enabled CSV only after the successful calculation, no URL or extra request, and hidden/disabled again on STOP. The click on the CSV control is not performed by I5.
- I508 retains 403 lock, pagehide and persisted pageshow/no replay checks, with the stronger shared DOM allowlist.
- I509 retains the pending P abort, stale 403, no old history publication, offline latch, removed DOM/timer guards and lock invariants.
- I510 retains lost STOP/status, exactly one STOP POST, unconfirmed status, pagehide/lock and no shell restoration.

No failure was skipped, no request/mock response changed, no old IDs or negative assertions removed. No automatic anchor creation in any of the five scenarios; the original expected fetch sequences remain and unexpected requests fail each fixture. Exact revised Git blob `5747f5c9bb3138d00ee7f0c8ebe30f17e7e8edb3`, SHA256 `625ced4449ae47418478d300d4c72e08f3259269ef14ba8b1792aac642bd86c6`.

## Actual isolated execution

Dot Cloud (not Azure), uid1000, Node v24.24.0, umask0077. Only four source files staged from exact Git blobs and checked before/after. Two independent fresh processes, no actual browser/network/listener, product import, native operation, storage or real fetch. VM string/wasm code generation disabled; Node permission read allowlist limited to each selected test plus exact UI/HTML; no permission for writes, child processes, addons or workers. Environment cleared, timeout 30s. Actual commands (from the disposable source directory, N resolved to exact installed Node binary, logs captured outside source):

```sh
env -i PATH=/usr/bin:/bin LC_ALL=C.UTF-8 timeout 30s "$N" --permission \
  --allow-fs-read=/tmp/nz472/source/tests/test_integrated_i5_ui.cjs \
  --allow-fs-read=/tmp/nz472/source/static/ui.js \
  --allow-fs-read=/tmp/nz472/source/static/index.html tests/test_integrated_i5_ui.cjs
env -i PATH=/usr/bin:/bin LC_ALL=C.UTF-8 timeout 30s "$N" --permission \
  --allow-fs-read=/tmp/nz472/source/tests/test_offline_isa_export.cjs \
  --allow-fs-read=/tmp/nz472/source/static/ui.js \
  --allow-fs-read=/tmp/nz472/source/static/index.html tests/test_offline_isa_export.cjs
```

| Exact tested artifact | Git blob | SHA256 |
| --- | --- | --- |
| static/ui.js | `0f643cd6264820e72f65abc38a1f72c20922ebac` | `98e2dd40f1202ac002a4480ced7aa6f1722b7aa68a82a59259ce51c19c325ded` |
| static/index.html | `7f6816b3c6b827902fb5d826710d71c9d88357b7` | `66b6c0a3eee20f316649d0558397fe8737b6d3bbb06f9dca582b039bb1a0eb43` |
| unchanged NZ466 test | `eeaf88dfa61225b268dc4a4a0c5caf23f363903e` | `5f310d98c690e3e7a3066ca76efa132d9dda005dd7cf06653c0d8269f23cc0e8` |
| revised I5 test | `5747f5c9bb3138d00ee7f0c8ebe30f17e7e8edb3` | `625ced4449ae47418478d300d4c72e08f3259269ef14ba8b1792aac642bd86c6` |

| New run | PASS | FAIL | CANCEL | SKIP | TODO | Exit | Raw SHA256 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| Revised I5 only | 5 | 0 | 0 | 0 | 0 | 0 | `a3074d0092c7774b34c8f0356087b3c6ba0783bc489427332ad81780ba3c08f9` |
| Original NZ466 only | 7 | 0 | 0 | 0 | 0 | 0 | `a0c76f34bc43d2d01c5332f539d1552d5b2b2511e2e3584eff4abf371bdfd12e` |

Exact new raw stdout+stderr transcripts follow (UTF-8, final LF included, no modifications to their text).

### Revised I5 (exit 0)

```text
✔ I506 actual removed DOM after successful offline pairing, only allowable requests and legacy/project entries inert (85.889821ms)
✔ I507 fixed ISA preview and actual global STOP header remain usable after main replacement (34.694023ms)
✔ I508 403 lock, pagehide and persisted pageshow after real deletion, no replay or dereference (32.752021ms)
✔ I509 pending P body abort before offline removal; stale 403 cannot lock or publish and legacy timer cannot dereference (64.345242ms)
✔ I510 lost STOP/status and locked offline page never restore project or legacy shell (30.713212ms)
ℹ tests 5
ℹ suites 0
ℹ pass 5
ℹ fail 0
ℹ cancelled 0
ℹ skipped 0
ℹ todo 0
ℹ duration_ms 253.197393
```

### Unchanged NZ466 (exit 0)

```text
✔ NZ466-01 real HTML D calculation then explicit one-shot CSV with exact bytes and cleanup (59.646753ms)
✔ NZ466-02 ordinary, P, C and unpaired D: no exposed control or requests (196.211401ms)
✔ NZ466-03 failed calculation, unavailable authority and disabled or pending STOP deny (144.152067ms)
✔ NZ466-04 bounded exact positive status only; malformed, unknown, STOP, transport refusal (251.908218ms)
✔ NZ466-05 current 403 locks, stale 403 after pagehide/replaced view must not lock or download (174.581079ms)
✔ NZ466-06 awaited STOP, deadline, detached body stream, and URL lifecycle on pagehide (107.127783ms)
✔ NZ466-07 unsupported local Blob or failed click: no fallback, link and URL cleanup (57.798015ms)
ℹ tests 7
ℹ suites 0
ℹ pass 7
ℹ fail 0
ℹ cancelled 0
ℹ skipped 0
ℹ todo 0
ℹ duration_ms 997.038157
```

## Boundaries

Expected Git delta: one modified test and one added report; all 392 other parent blobs unchanged, total 394. No additional product/oracle modifications or B467 pin revision. This is a new, narrow revised-oracle result, not rehabilitation of historical failures or proof of browser/OS enforcement, native execution, integrated campaign, or actual launch. Remaining tests NOT_RUN in this mission. B467 preparation/START HOLD, NZ457 I6 UNKNOWN/HOLD/no replay. No CI, merge/main, repin, activation, real browser/native/profile/provider/model/credentials/payment. Learning OFF, Restricted, Free-only, Decision2 OFF.
