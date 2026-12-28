# NZ466 — D-only local synthetic ISA reference

**Scope: candidate source / socketless VM only.** Exact parent
`889e2322e5fe2510b93ad579c87e23a7c27ad46a` (NZ465), fresh
`candidate/nz466-offline-isa-export`; immutable NZ466 registry
`12f928fee0552ec1709cf0bef4fbfaca050114a1`, blob
`4bd772106ca88619a2c28cb3521b6eb55642f1dc`. NZ465 independent documentary
acceptance `8c9a53c502ba7e9cc6eae299f54de17443427b9d`, blob
`5199c7616fc66583d4e3e7bc2e1face29246897d`. Historical NZ390 launcher pin
unchanged; its separate scoped security GO is not consent for native START.
This combined successor cannot satisfy that launcher pin. START HOLD.

## User-facing slice

Only the existing paired D shell, after the actual successful three-row
browser-local calculation and positive existing STOP observation, reveals
**Salvează referința ISA (CSV, sintetic)**. The existing valid display and formula
remain the same; stale detached calculation output is not written; the computed rounded values must match the fixed CSV values.
No generic export, project, autonomous mission, provider, or ordinary mode
control is enabled. No DOM text is read for export. The only possible file
name is `isa-synthetic-reference.csv`, ASCII/UTF-8, MIME
`text/csv;charset=utf-8`, 215 bytes (cap 256), CRLF, no BOM:
```text
# SYNTHETIC_ISA_REFERENCE; dry standard atmosphere; no measurements; T0=288.15 K; p0=101325 Pa; lapse=0.0065 K/m; g=9.80665 m/s^2; R=287.05287 J/(kg K)
altitude_m,density_kg_m3
0,1.2250
1000,1.1116
2000,1.0065
```
Exactly three data rows; the fixed first line is a provenance comment, not a
data row (skip it when importing into a two-column CSV reader). This is a
synthetic dry standard-atmosphere reference, not a measurement, wind/power
estimate, report, engine artifact, or evidence of any runtime/mission.
SHA-256 of exact CRLF bytes:
`e79699b91be794640072e7b674bd12cf60871c982c1a2fe0c66091e3c055bd1f`.

A trusted explicit click is necessary; at most one flight, one existing
bodyless authenticated GET `/api/security/status`, no automatic request,
download or retry. Captured volatile paired session, exact D marker,
absence of P/C markers, view object identity (generation), connected visible
main and its exact original controls, current STOP button, not pending or
disabled STOP, and positive observed authority are checked before and after
awaits and immediately before click. 3-second monotonic deadline plus
AbortController, 256-byte ASCII streaming response, exact positive wire
shape (stopped=false,pending=0,available=true in actual server order).
Unknown/malformed/duplicate/extra fields, nonzero pending, STOP, error,
timeout, stale response, removed/hidden/replaced view and unsupported
download API fail closed; current 403 uses existing lock handling, stale
403 cannot lock a replacement. STOP, lock, pagehide and replacement cancel
the operation and revoke any prior object URL. Temporary anchor removal
in finally; normal revoke at 1s, or earlier on loss/new click/error.
No token or server response content enters the file. An initiated click
is not verified disk persistence or browser download success.

## Actual policy inspection (unchanged source)

- `app.py` blob `153360daa4cf80b78ac5f832285c2d31a9c11553`:
  render_index sets data-offline-demo only for actual OFFLINE_DEMO, exclusive
  from P/C; private status is allowed before offline denial of other routes.
  Handler.respond retains the existing private export_guard check; existing
  download() retains downloadable() and DOWNLOAD_CSP. PAGE_CSP is
  `default-src 'self'; object-src 'none'; base-uri 'none'; form-action 'self'; frame-ancestors 'none'`.
  The page policy does not sandbox or restrict anchor download navigation;
  a local object URL anchor download is not loading a script, frame, image,
  object or network resource governed by a fetch directive. DOWNLOAD_CSP
  (`sandbox; default-src 'none'; frame-ancestors 'none'`) applies to server
  attachment responses, not this page. No CSP change, no blob allowance in
  fetch directives, no server export endpoint. Actual browser/OS enforcement
  remains NOT_RUN; if blocked natively, HOLD, never weaken policy.
- `export_guard.py` blob `b4e1ca9ccb603efc80ff4d735ef38ae57348ae84`
  guards server-supplied bytes and filenames for known credentials. This
  local static constant is neither a server artifact nor any host/registry/
  profile data, so server attachment filtering is not invoked or bypassed;
  the private status GET remains subject to it. `downloadFile` stays denied
  in D. No reading arbitrary DOM, path, file, URL, prompt, source or credential.
- `restricted_policy.py` blob `8586975cae5e3cdeb564f5f2848d6a1853f592e2`:
  one-way Windows arming and Python outbound audit unchanged. The only added
  wire call is the existing local authenticated status GET. No real egress
  claim: no native listener/browser/OS observation in this mandate.
- Actual `execution_authority.status` and `SecurityControl.status` normal
  positive shape verified from exact source; stopped/pending/available.
  This is point-in-time proof only, not atomic admission, not a reservation
  or a new authority. STOP between final check and browser action cannot be
  made a cross-process atomic transaction by this UI. Positive status never
  authorizes execution, provider, or future operations.

## Actual checks, cloud only

Linux x86_64 6.18.64, Node v24.24.0, fresh independent restricted Node
processes with empty environment except PATH/LC_ALL, permission mode read
allowlists for the actual UI/HTML and each test, timeout 30 sec, VM fake
wire/DOM/URL only, no browser/listener. Original source inputs staged from
exact parent and Git blob verified; ten non-edited staged files unchanged.
First development VM 6/6 PASS; intermediate expanded VM 7/7 PASS.
During a subsequent calculation lifecycle hardening the original D VM failed
(exit 1, empty output; its minimal fake createElement aliases both buttons).
Removed the redundant programmatic disabled guard, retaining the lifecycle
guard and actual browser disabled behavior, without editing the original
test; fresh D VM passed. Intermediate raw failure transcript SHA-256
`34a9377fb5a3c727a14122d2c2bb66b981b6a87818c6751603e4f0ee976b581c`.
Final campaigns below supersede development results, not additive.

- `tests/test_offline_isa_export.cjs` actual HTML-derived DOM: **7 PASS,
  0 FAIL, 0 cancelled, 0 SKIP**, exit 0. Exact real D render and output
  bytes; trusted click and duplicate-flight refusal; ordinary/paired P/C
  and unpaired D absence; calc/STOP refusal; bounded status negatives;
  current/stale 403, lock/pagehide/replacement/removal; pending STOP,
  timeout, body-stream loss, URL lifecycle; unsupported Blob / failed
  anchor click cleanup. Final transcript SHA-256
  `889ed3c0c1b0f6b09197e92fb3eeb6078be5c86e717680f16c403d9a64692370`.
- Fresh separate original `tools/restricted_demo/test_ui.js`:
  **Offline UI fixture PASS**, exit 0, three internal states
  false/true/undefined. Transcript SHA-256
  `9f1037f83c77217c4131a2b24efaf50468eb53fda1c09fef8f60fdae4e8695cd`.
- `node --check static/ui.js` and new test exit 0. New UI Git blob
  `20551b0e773dee56d1d995ddf034fbc351b0b233`; new harness
  `eeaf88dfa61225b268dc4a4a0c5caf23f363903e`.
- Reproduce from candidate root:
  `env -i PATH="$PATH" LC_ALL=C.UTF-8 timeout 30s node --permission --allow-fs-read="$PWD/tests/test_offline_isa_export.cjs" --allow-fs-read="$PWD/static/ui.js" --allow-fs-read="$PWD/static/index.html" tests/test_offline_isa_export.cjs`.
  Run D VM separately with only its source and static/ui.js read allowlist.

Only UI JS, new test and this document changed. No original tests, server,
policy, guard, engine, launcher, schema, CI changed. Full regression,
actual download/browser/CSP enforcement, native Windows trial, profile,
physical STOP/persistence/egress, integrated launch/activation NOT_RUN/HOLD.
I6 interrupted UNKNOWN, no replay. Learning OFF, Restricted, Free-only,
Decision2 OFF. No real model/provider/credentials/payment. Candidate
ready for independent source/VM review only, no merge/repin/START authority.
