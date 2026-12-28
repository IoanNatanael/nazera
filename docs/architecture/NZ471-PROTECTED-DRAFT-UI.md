# NZ471 — explicit protected local draft UI (fixture)

**PASS_SCOPED_VM_AND_MARKER / ACTUAL_BROWSER_RUNTIME_HOLD.**
Immutable private registry bdc27eaf0a52b820183d069d9b31ce1f4badc730,
missions/NZ-471.json blob 72f9f57606e4c78807e957f898f95b31e41cae14.
Parent product 60cab6821a42deabccbd0ecd5bf94460a48da60d, tree
f89c339fd696d09877fdb6729939a2a5c71076e4, 390 source blobs. Actual
independent private acceptance a40e3045d06168c7d047eaf84e4ffa05b384a9f0,
docs/NZ470-INDEPENDENT-CLOUD-ACCEPTANCE.md blob
119167134d4a708bd4cc265d14cfd00b5bc92b4b: Azure exact 390/390 source
before/after, actual protected tests 8/8 PASS, zero audit denials.
Read NZ470 actual backend report c7ebb0e8d8689c3390d481dbe1609bd5b4142007,
adapter feb82ef9fae4188fa60411e89864f16d2c31c041, NZ366 Designer UX
8f46828579a74b74c49bb05ce1b144beea84ad29 and NZ367 scope contract
d88588198b55e6abd4843d94d0d8076f80424949. Preserve explicit selection,
save/discard/cancel, no auto-resume, no AI/mission launch.

## Exact behavior

Graphite/Mint existing P rail/history stays. New initially hidden/inert
panel below history, label "Draft local · fixture, fără AI", explicit
"Încarcă draft", textarea, "Salvează draft", "Golește draftul salvat"
(with explicit confirmation), "Anulează modificările locale",
"Verifică manual draftul inițial". Save only after exact load, with
dirty local text; empty discard is explicit POST of empty string. Cancel
restores the last verified loaded text, no POST. No automatic draft
read on navigation, no autosave, no storage, no AI or new route. Ordinary
and read-only fixture have no control. Mere marker insertion after
initial page load does not enable it. Marker is presentation, not an
authority. Existing server render_index marks only exact positive
NZ470 draft/read/lease/pin/shared STOP owner, active non-closing paired
server token, no D or C attribute, rechecks identities and STOP after
_store; no content/root paths returned. Paired session token is not
printed. An initial page served before server pairing has no draft
marker; a separately paired fixture must load a new page and pair
that page normally. No automatic re-pair/refresh. This is a conservative
presentation constraint, not changed pairing authority.

Selected validated history and rail row must agree on p/c, immutable
name, safe revision, session and generation. Capture exact DOM nodes,
STOP positive, paired state and marker, check at each await through
stream body, no stale publication or stale 403 lock. Strict bounded
wire: exact GET /api/projects/{p}/conversations/{c}/draft or exact
POST same route (expected_revision,text). No generic API draft GET
or project POST. Header JSON charset UTF-8, canonical Content-Length
exact byte count, no Content-Encoding, streaming cap 100000 draft
and 262144 existing history, fatal UTF-8 decode. Exact JSON grammar
per-object decoded-key uniqueness, bounded depth8/array256, canonical
nonnegative safe integer, exact schemas, no extra fields. Text max
16384 UTF-8 bytes/no NUL or lone surrogates, assigned only as textarea
value; history existing literal DOM. If a browser normalizes CR/CRLF
in textarea, withheld instead of silently turning into a different
edit (VM normalization spy only, actual browser NOT_RUN).

Shared create/append/draft one-flight guard and mutation-uncertainty
HOLD. Dirty unsaved local edits block competing writes and optional
project/conversation/Legacy/refresh navigation, explicit controls
prompt save/discard/cancel before navigation; user reselects after
handling. Request already dispatched may navigate; record uncertain
and abort stale wait, clear prior text, never block STOP/lock/pagehide.
After confirmed append history render clears loaded draft. No dirty
overwrite by load or other mutation. Input and captured old node
cleared at scope/generation/lock/STOP/DOM failure; volatile closure
only, no physical memory wipe claim. Global STOP unchanged.

Single POST CAS, only exact p/c/rev+1 metadata receipt accepted.
No optimistic revision or draft publication. One exact selected draft
GET and one selected history GET after valid receipt; require exact
same text, next revision/name, history and rail consistency, same
prior message count, all scope/current checks; then render. Failure,
loss, switch or timeout after send is uncertain HOLD; no automatic
retry, other mutations locked. Manual original-target only exact
draft/history GET possible within same session; even verified read
does not clear uncertainty. Known definite conflict/NOT_FOUND requires
manual exact reload, no implicit retry; stale local text withdrawn.
Lock/session loss leaves warning but no draft or saved target content;
no persisted scope or claimed recovery. Readback is point-in-time,
not proof of physical isolation/actual future admission.

## Actual scoped proof

Node 24.24.0, exact actual HTML-derived DOM and whole UI, no real fetch,
browser, storage, network, server or process from VM. Node --permission,
allow-fs-read only exact test/UI/HTML, env-i, timeout30s, syntax PASS.
Seven distinct new VM bodies:
1 independent marker and C/default denial, no automatic GET, literal
   draft, generic API denied;
2 dirty blocks competing writes/navigation, cancel local only,
   exact save/discard one POST then two GETs, no optimistic revision;
3 duplicate/escaped duplicate, wrong scope/revision, unsafe number,
   lone surrogate, oversize text/response/framing, textarea synthetic
   CR normalization refusal, max escaped 16KiB successful strict wire;
4 shared busy, lost/malformed readback -> HOLD, manual original GET
   does not unlock;
5 navigation while read/POST pending, stale 403 no lock, exact target
   only reconciliation; 6 known conflict manual reload, append clears
   draft, STOP clears unsaved text; 7 pagehide/actual modeled DOM removal/
   timeout after send, warning/HOLD and no replay.
Initial 6/7 raw failure (dirty navigation was still blocked after
mutation sent); fixed in UI, before final. Raw SHA256
988de5ba50f0390ec082dbffce4a5dc070b9db4fa2ed239a4c70176821c53624.
Supplemental 7/7 then final **7/7 PASS, zero FAIL/SKIP, exit0**,
nonadditive. Final VM SHA256
190df4fe705dd84d35ed47bb98cd8b62c4f59f54fb99071b3fb20e9f53411920.
Separate unchanged P20/20 PASS log
6099483926fe57564504b42c969aff9d6eeffefb416921b485dbb614c9e93f0c;
create7/7 c426eecf64a5155be202c0288741bb7b4f66a688785c4c24e763a640a22e547f;
append7/7 4d69b569958864dcc4ad08de0e4e3f64b9a4662b1cff416f1472c140e9a40c11;
original D standalone VM PASS 9f1037f83c77217c4131a2b24efaf50468eb53fda1c09fef8f60fdae4e8695cd.
I5 older unchanged VM 0/5 (I506–510, expected main.children.length 3
but actual 4 after NZ466 CSV button), preliminary candidate raw
9218a04f9f63536629956a79d457aa0c5b6d9c1822a2b44562f8bda0ed2f14ae;
exact parent UI+HTML same 0/5 same 4 != 3, raw
d03a233acfa4b478242dd66505bba68fc257d4a6ef6b9d26830821ee87e4d12c.
Not silently repaired, no claim of I5 PASS, no rerun after final
textarea-only refinement. Original tests unchanged.

Two actual socketless MarkerTests (actual H02 original service/export
stubs and protected NZ470 fixture), positive independent marker with
create/append absent or present, ordinary/default/read-only, unpaired/
closing, C even None, D, STOP, bad lease/binding/poison. No writer/
content read (both spies), no token/draft/root returned, unchanged
fixture parity. Dot Cloud Linux nonroot uid1000 Python3.12.16 SQLite3.55.0,
isolated env-i -I -S -B, umask0077, timeout35s CPU25/AS512MiB/FSIZE16MiB,
stock ctypes/wintypes stdlib bootstrap only before narrow audit, no
actual product native/provider/credential calls, socket/process/dynamic
effects denied. Final **2/2 PASS 0.195s, 0 FAIL/ERROR/SKIP/denials exit0**,
prior 2/2 not additive, final log
ecffb98d5e5d9a0a3f80e9f3e39bbf8a063c331fa5eef5be08d3f593ac695598;
test-owned guard 6d34594fd79ba1ce279d505807a643fc93e71d7297bcbf38822d22bacb0c4eb5.
Audit cooperative, not B467 correction/qualification. Staged 35 exact
base source/test Git blobs, 31 unchanged SHA256; exact 4M+3A product
delta; NZ470 route/adapter/original tests unchanged. No real UI/browser/
listener/profile, roots, credentials, model/provider/payment, activation,
repin, merge/main/CI. B467 preparation HOLD, I6 UNKNOWN no replay.
Learning OFF · Restricted · Free-only · Decision2 OFF. No NEXUS receipts.
