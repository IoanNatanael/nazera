# NZ470 — protected local draft HTTP fixture

**PASS_SCOPED_SYNTHETIC / DEFAULT DENY / ACTUAL RUNTIME HOLD.**
Independent Stage 3 slice; no B467 campaign, activation or I6 replay.
Learning OFF · Restricted · Free-only · Decision2 OFF.

Immutable mandate private registry 5f3b70b1a60c8823de268977ce4207f2ec372eb3,
missions/NZ-470.json blob 9e64493978960c0ec220b70b956067e9aa023fad.
Exact product parent 4643e61ab7ee37247b402d9ddb9215faf0e323d3, tree
be61f38ab0ec031913dfd73680ca2af8b995569e, 387 regular Git blobs.
The mandate references approved roadmap Rev2 §§4,6,7. Read actual
NZ366 UX docs/design/NZ366-PROJECT-CONVERSATION-UX.md blob
8f46828579a74b74c49bb05ce1b144beea84ad29 (explicit save/discard/cancel,
clear on switch, no silent mission launch), NZ367 scope contract
docs/architecture/NZ367-PROJECT-SCOPE-CONTRACT.md blob
d88588198b55e6abd4843d94d0d8076f80424949 (Store CAS draft, strict 16KiB
UTF-8, no NUL, no message, no replay). Rev2 reference is from the
immutable mandate, not a separately verified roadmap document.
Actual source read projection 5c0f95a40e11a9dbea9395722f7e5a68f111199f
never materializes draft in HTTP; scope 7fac127e64eda503c2ed58e23083ce447a60a7d5
already implements _owned before _scope in _cas, and _view exact
composite draft query. Existing append adapter c282d65abadf680131d22f0d2bd0b6ba46a1947a
is unchanged.

## Exact surface (synthetic fixture only)

Only two canonical private method/target pairs added:
GET and POST /api/projects/{32 lowercase hex p}/conversations/{32 lowercase hex c}/draft.
No aliases, query, trailing slash, percent encoding, or alternate
selector. Existing validated request line, Host/Origin/Sec-Fetch-Site
guard, paired token, offline deny first. GET strictly bodyless:
no Content-Type, Transfer-Encoding, Content-Encoding, Expect, or
Content-Length except absent/exact "0". POST one canonical positive
decimal Content-Length and one exact application/json or
application/json; charset=utf-8, no TE/CE/Expect, max 100000 raw bytes,
complete body only. JSON strict UTF-8, exactly expected_revision and
text, duplicate decoded keys and constants refused, actual Store
_revision (nonbool int 0..2^63-1), _text (no NUL, strict UTF-8,
<=16384 bytes). Empty string allowed intentionally; no message send,
no automatic save on navigation.

Only trusted in-process _FixtureDraftBinding created with
_bind_fixture(existing_read_binding), manually associated to
server._project_draft_fixture. Actual frozen read binding identity,
exact ProtectedFixtureStore (not NativeFixtureStore), exact captured
lease identity, actual independent FixturePin mode2, metadata policy,
owner registry/lease and shared actual authority._STOP Event identity;
no new owner creation or authority from read/create/append permission.
Absent default binding 403, forged/mismatched/poisoned/stopped HOLD.
Reject any server C attr including None, independently add draft attr
to C route and C presentation exclusion tuple. No draft UI/marker,
no change to previous create/append/read routes or their adapters.
No physical root, database, schema, grant, registry, model or profile
creation, no ambient global workspace lookup, no fallback.

GET 200 exact {"conversation":{"id":c,"project_id":p,"name":name,
"revision":n},"draft":text}. Within one existing protected read
transaction: _owned(p,c), then _scope(p), then _view(summary). No
history materialization. Check exact typed summary/view identity/revision
and text, positive pinned reader exit, current owner/pin/STOP again.
Bound encoded response <=100000 bytes (maximal control escaping for
16KiB text fits); no truncation. Same 404 {"error":"NOT_FOUND"} for
foreign or unknown composite, no foreign root proof/name/content
or status oracle. Root/owner/integrity errors fixed HOLD_DENIED.
Protected anchor validation internally checks entire bounded metadata
as before; no claim it physically reads only selected DB pages.

POST exactly one Store.save_draft(p,c,expected,text); existing atomic
_cas checks composite owner before root, revision before _view, then
aggregate capacity and UPDATE with exact revision predicate; protected
writer commit/anchor unchanged. Existing STOP before commit preserved.
Positive writer return must be exact typed view and next revision;
after commit _selected repeats scoped ownership/root/draft in a single
protected reader transaction and compares full exact view; final owner
and STOP. 200 receipt {"conversation":{"id":c,"project_id":p,"revision":n+1}}
only, no name/text/message. Definite invalid/not_found/conflict/limit
only from original checked refusal with unpoisoned pin; unknown writer,
commit, postcommit/readback, changed scope -> 503 fixed HOLD_DENIED
with outcome UNCERTAIN, never replay/reconstruct.
Handler captures server/read/draft bindings and paired token, verifies
current before entry and POST body completion; positive output
additionally rechecks identity/token/STOP/owner *after* existing export
guard and before sending headers (draft-only optional response fence).
Private no-store/CSP/content-type/no-sniff/referrer preserved. Export
denial after possible commit UNCERTAIN; wire loss closes once, no
second response. GET export refusal withheld. This is scoped point-in-time
readback, not a guarantee of future admission or atomic delivery after
subsequent STOP, replacement or competing authorized mutation.

## Actual bounded socketless oracles

Eight distinct new methods, reuse actual H02 fake wire and NZ433/NZ458
disposable bounded mode2 fixture setup, not inherited original methods:
1. exact GET selected Alpha and Beta same name isolated, empty, single
   actual writer spy, next revision, new Store/bindings on same pinned
   fixture reopen, explicit empty save, previous GET ignores _view,
   unchanged ledger/messages/other project.
2. wrong composite and missing project/conversation equal 404 before
   _scope/_view/_messages even missing root; valid missing root HOLD;
   stale CAS conflict before draft, no changes.
3. strict duplicate/constant/revision/text invalid no writer, max
   escaped 16KiB accepted, exact bounded response incl content length,
   no message.
4. wrong token, OFFLINE_DEMO, Host, GET body/type/framing, POST
   malformed/oversize/short framing, noncanonical route denied before
   either adapter.
5. missing/forged/read/create-only/foreign identity/same-pin replaced
   lease, C attr present even None, reverse C route excludes draft
   attr alone, actual poisoned pin no reader/writer.
6. actual STOP during writer view before commit rolls back byte-for-byte,
   subsequent GET/POST fail before reader/writer.
7. pairing rotation or STOP during export withholds successful GET
   bytes; no DB change.
8. actual postcommit lost readback/failed export/binding lost on export/
   wire loss (one attempted response), explicit stale CAS refused,
   protected read reconciliation only, original create and append
   successful contracts unchanged, append clears draft and advances
   message sequence exactly. No blind replay after ambiguous response.

Dot cloud Linux nonroot uid/gid1000, Python 3.12.16; strict umask0077,
isolated -I -S -B, env-i, fresh disposable root per harness run,
timeout70s, CPU55s AS512MiB FSIZE16MiB. Exact 23 source/test files
checked against immutable Git blobs before edits, 21 unchanged SHA256
after final run. H02 original service/export stubs only (no actual
credential/registry/model/provider modules loaded or used). Stock stdlib
ctypes/wintypes imported before test-specific audit, *not* an attempted
B467 guard correction or compatibility result; all later ctypes.*,
socket/DNS, subprocess/process/native effects denied. Audit allows only
staged source/stdlib reads, exact disposable root writes and studio.sqlite
connections, bounded fresh fixture roots, scoped fd/open and cleanup;
no source writes, host data or independent actual OS perimeter proof.
First raw harness 8 methods entered/0 PASS/24 ERROR (Path argument to audit
SQLite handler and scoped os.walk cleanup/runner diagnostic read not
handled; 56 recorded audit denials, exit1); preserved SHA256
60d014c6565ec25a9ae9b005fdfd857752faba1b36a5d7a6de21475034477083.
Corrected only test-owned audit wrapper to normalize os.fspath, allow
scoped os.walk and exact runner read. Fresh supplemental 8/8 PASS
0.918s zero denials SHA256
350770d47da6cdbd6034bc143b24af225fc99ba62ecc1411039ec5a71d40c1ce;
additional oracle enhancements then 8/8 0.937s SHA256
5212dfa77deff7224043ee7d19a1c991740a4cb3eb33e804952db64c19b8e749.
Final exact source **8/8 PASS, 0 FAIL/ERROR/SKIP, exit0, 1.028s,
0 audit denials** (eight bodies, not additive). Actual final transcript
SHA256 2b59e4039c451623e58107c554de9244c37ef88d947c5218b0718427a9fa18ac;
test-owned guard SHA256 cde28d90be3229f6c8cc5d9fa5882825ffbaa7260b2c7099f4381839d22739ae.
No original test edited. Original broad old route rejection oracles
(for example NZ460 test expecting POST /draft denied) are intentionally
historical and NOT_RUN, not falsely claimed green. Existing create,
append, view tested narrowly in new bodies; no full regression.

Final implementation Git IDs:
app.py e30e56fb4fe1068106801cba1d119c52a360d98a;
http_routes.py 12ad0f2250445a038754756f4a00ff8583cdcda3;
project_fixture_draft_http.py feb82ef9fae4188fa60411e89864f16d2c31c041;
tests/test_project_fixture_draft_http.py 3360a71636bdc3fda81f975e7d6196946c924e50.
Exactly 2M+3A, no other product delta. No real listener/browser/native
profile/credential/provider/model/payment, no DB/schema/grant addition,
no launch/merge/main/CI/repin/activation. B467 preparation separately
HOLD and concrete stock ctypes audit incompatibility remains; I6 UNKNOWN,
no replay or NEXUS receipt. Further UI requires distinct approval.
