# NZ-372 | Exact allowlist

| Change | Paths |
| --- | --- |
| M | `app.py`, `engine.py`, `export_guard.py`, `gemini_api.py`, `quotas.py`, `restricted_policy.py`, `static/ui.js` |
| M | `tools/restricted_demo/RUNME.md`, `tools/restricted_demo/run_demo.py`, `tools/restricted_demo/test_run_demo.py` |
| A | `tools/restricted_demo/test_boundary.py`, `tools/restricted_demo/test_ui.js` |

Offline requests allow only GET /, /ui.js, /style.css and authenticated
/api/security/status, plus the existing canonical POST /api/security/pair
and authenticated POST /api/security/emergency-stop. No outbound destinations.

## Decision and check

**START HOLD · check only · Learning OFF · Restricted · Free-only.**
IoanNatanael/nazera branch `candidate/nz372-offline-startup-boundary`,
single child of `46fbbd74def81fea76244700235c02600f0b5af7` over frozen
`f535ecdf9f92dab36965cf6942ca76a710a730e5`. Use the independent full
candidate SHA from the GitHub delivery readback for KIT_SHA. Never derive
the trusted pin from the local checkout. In CMD at the clean checkout root
with trusted Windows CPython 3.12–3.14 and standard Git for Windows, run

```bat
python -I -S -B tools\restricted_demo\run_demo.py --check --commit KIT_SHA
```

Any error means HOLD. Leave an inherited RSA_DATA or nonstandard LocalAppData
alone and stop. Exit 0 verifies source bytes, lineage, scope, profile planning
and a numeric local TCP table snapshot. It creates no profile, reserves no
port and grants no launch permission. Do not start app.py or START.bat.
No operator launch switch is exposed. Never terminate a port owner.

## Correction

NZ371 paired successfully before calling refreshProviders, which led through
GET /api/providers to engine.available, including inventory, Gemini, external
status and Python Lab checks. Selecting a demo later was too late.

* The internal one-way mode defaults off. Only the standalone fixture arms
  it before imports with an isolated environment, fresh directory identity
  checks and an exact interactive confirmation. No HTTP, CLI or ambient
  environment toggle. The normal Restricted branch retains discovery.
* Offline imports skip Gemini restore and quota catalog refresh. The private
  export scan retains volatile, environment and pairing secrets. It refuses
  unexpected Gemini or provider stores and inspection errors before any
  registry read. The handler denies other routes before ordinary dispatch.
  Direct discovery raises. A CPython audit hook denies common outbound socket,
  name resolution, browser and process operations. This is application-level
  enforcement in trusted code, with no OS isolation guarantee.
* The offline bind requires Windows exclusive 127.0.0.1 port 8773 and avoids
  HTTPServer reverse lookup. No automatic browser launch. Pairing and STOP
  use the original parsers, token, admission fence and authority.
* The server marks the offline page. After pairing it exposes STOP and a
  single synthetic ISA calculation at 0, 1000 and 2000 m. It requires positive
  authority status and computes only in the UI. No automatic mission or
  provider refresh. The original autonomous error-recovery mission dispatches
  tools and remains blocked, along with live models, engineering, VM and lab.

## Evidence and limits

Windows CPython 3.13.3 and Node 24.13.1. Synthetic checks only.

* `python -I -S -B tools\restricted_demo\test_run_demo.py` passed 9 tests
  including collision, substitution, dirty checkout and refusal of launch flags.
* `python -I -S -B tools\restricted_demo\test_boundary.py` passed one
  isolated sequence. The fixture created its own empty directory, checked
  parent and child identities, refused missing or redirected consent and
  verified the selected workspace and profile. No legacy selection or
  migration. A mock socket verified exclusive option order, wrong-address
  rejection and collision propagation. Imports, recovery, pairing consumption,
  route denials, status and STOP produced zero monitored provider, tool or
  outbound calls. Synthetic audit events were denied. Invalid STOP failed,
  valid STOP latched and reconciliation recorded persistence in temporary
  storage. Secret reflection and unexpected stores failed closed.
* `node --check static/ui.js`, `node tools/restricted_demo/test_ui.js` and
  `node tests/test_operator_pairing_ui.js` passed. Full-script DOM and fetch
  spies saw only pairing, status and requested STOP. Stopped or incomplete
  status blocked the calculation. The existing normal pairing mock passed.
* The 18 pairing cases and 22 STOP cases passed in their defining classes.
  Loading both whole modules also runs 22 inherited STOP cases under Pairing,
  which clears the session token. 59/62 passed on both NZ371 and NZ372.
  Inherited H02 01, 08 and 14 expected 202 and got 403 on both. No test
  or authentication exception was added.

No product launch, real listener, product HTTP, browser, credential access,
inference, external probe, native execution, CI or activation. No full-suite
or runtime qualification. The check result for the final pin travels with
the GitHub readback.

## Next gate

Keep HOLD until a separately authorized handoff verifies Windows owner and
ACL, directory identity and emptiness through profile acquisition, fresh
interactive consent, exclusive bind and occupied-port refusal. Resolve the
inherited fixture discrepancy without weakening STOP. Separate operator
validation must demonstrate zero outbound or provider/tool activity through
pairing and ISA, authenticated STOP persistence and clean shutdown. Missing
evidence keeps the gate closed.
