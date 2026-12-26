# NZ-371 | Nata’s Restricted offline demo preflight

**START HOLD.** NZ284 stays frozen. This kit adds a dry run and synthetic tests
only. No launch switch exists. Do not run START.bat, app.py or a separate
server. A successful check grants no permission to start.

## One check from the prepared Windows checkout

Use CMD in the checkout root. Replace KIT_SHA with the full 40-character
commit from the delivery report. Keep this independent pin even if HEAD moves.

```bat
python -I -S -B tools\restricted_demo\run_demo.py --check --commit KIT_SHA
```

Use trusted local CPython 3.12–3.14 and standard Git for Windows in Program
Files. The README names 3.12 and 3.14 as CI targets. The kit assumes a trusted
Windows account, environment, Git configuration and prepared checkout with
original bytes. No OS isolation. Leave existing profile settings intact.
If RSA_DATA is set, stop. A nonstandard LocalAppData layout also blocks the check.

Exit 0 means the preflight passed. Any other result means stop and review the
checkout or prerequisites. Never clean an existing profile or free a port by
terminating a process. The numeric local TCP table is a snapshot. It cannot
reserve 8773 or establish that a future bind will succeed.

The expected branch is candidate/nz371-restricted-demo-kit. Its sole parent
must be f535ecdf9f92dab36965cf6942ca76a710a730e5 with tree
8167ab41853c3ac31cb862d36a0739d3e170e635. Only the three kit additions
are allowed. The byte check binds identity.py (NAZERA 0.13.0, port 8773),
README and the full frozen source. Learning OFF, Restricted and Free-only
are the permitted scope. No runtime state is certified. No OBSERVE, SHADOW,
ACTIVE, Q2/Q3, live models, paid routes, Python Lab, CLI, native tools,
engineering, VM or Docker use.

## Why the demo is held

app.py opens a browser automatically. Successful pairing in static/ui.js
(line 476) calls refreshProviders (line 40). GET /api/providers calls
engine.available() which checks Gemini configuration, local model inventory,
external providers and Python Lab status. Selecting Demo offline later cannot
prevent that refresh. Disconnecting the internet still permits local calls.
No launch can be offered under this freeze.

## Future operator walkthrough, conditional on a separately approved fix

1. Require evidence that startup, pairing and demo make zero provider,
   inventory and tool calls. Nata must personally confirm offline operation
   before initiating any launch. No automatic start or remembered consent.
2. Require a new port check and exclusive loopback bind. Require a fresh,
   empty, operator-owned RSA_DATA directory under the user home outside
   AppData and the repository. Recheck parent and directory identities,
   ownership, permissions and emptiness immediately before handoff. Refuse
   collisions, links, migration and reuse. storage_paths.py selects the
   override at session start. Pass only SystemRoot and the fresh RSA_DATA.
   Today the check only plans a random path. Directory creation and identity
   checks are exercised on synthetic fixtures only. No ACL or runtime proof.
3. The only UI is http://127.0.0.1:8773/ . Pair locally by typing
   `pair` in the interactive console and entering the one-time code in the UI.
   Keep the code private. The UI uses POST http://127.0.0.1:8773/api/security/pair .
4. Select **NAZENT · Autonom → Demo offline → Pregătește misiunea → Pornește**.
   The built-in synthetic ISA example recovers from an invalid calculation
   and uses 0, 1000 and 2000 m. No live mode. This is a source walkthrough.
5. For emergency STOP use **Oprire de urgență** while paired
   (POST http://127.0.0.1:8773/api/security/emergency-stop).
   Check the UI status (GET http://127.0.0.1:8773/api/security/status).
   Treat missing confirmation as unresolved. To close the server press
   Ctrl+C in its console, wait for exit and review warnings. Close the tab.
   Closing the tab alone leaves the server running. Never force termination.

## Local validation

Nine synthetic tests passed on Windows CPython 3.13.3 with subprocess creation
blocked. Reproduce with `python -I -S -B tools\restricted_demo\test_run_demo.py`.
The native preflight result belongs to the exact commit in the delivery report.
No pairing, demo, STOP, shutdown or product runtime test was performed.
