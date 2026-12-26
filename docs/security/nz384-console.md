# NZ384 | Offline console incident and review runbook | 26 December 2026

Status HOLD. Local candidate/nz384-pairing-console-correction directly from
8911020d09c8ce28da1d573ea553e441590b11f8. Learning OFF, Restricted, Free-only.
No product rerun. No current PR or remote state verified in this offline task.

## Incident and confidence

Operator report, 23:29-32 EET. After an earlier refusal a fresh START OFFLINE
was accepted. The loopback URL appeared, pairing stayed locked, the UI showed
a generic rejection or lost response and typing seemed impossible. Ctrl+C
returned to CMD without a warning. Neither pairing, ISA, authenticated STOP
nor persistent shutdown state was verified by that observation.

NZ379 uses readline for consent, then polls kbhit/getwch in a daemon.
Thread.start did not establish readiness. Exceptions could end the reader
silently. The UI message cannot identify a terminal failure. No echo was
reproduced. Failure of the original reader, focus, input delivery and the
browser exchange remain unresolved. No incident input was collected.

## Measured locally on Windows with Python 3.13.3

A detached child allocated a fresh hidden Windows console, checked sole PID
ownership before each synthetic input and used CONIN$, CONOUT$ and
WriteConsoleInputW. Only the three console definitions were loaded from
app.py via AST. An initial CREATE_NO_WINDOW trial refused allocation (10)
before input. DETACHED_PROCESS allowed AllocConsole to succeed.

* Before edits, a synthetic line read via readline was followed by exact
  pair and Enter bytes with unchanged cursor position. The original worker
  called the dummy issuer and advanced the output cursor (exit 0).
* On the candidate the extended fixture also matched the prompt and dummy
  publication in the console buffer. Closing its input produced visible HOLD
  and cleared the dummy pending state (exit 0). This exercises Windows APIs.
  It cannot establish physical keyboard focus or the operator terminal state.
* Original test_operator_pairing and test_stop_admission bodies unchanged,
  62/62 including inherited cases. Five new tests passed. Combined 67/67.
  Temporary data, synthetic principals, in-memory protocol and fake sockets.
  No live HTTP, browser, profile, provider, inference or application launch.

## Change and limits

The worker must complete an initial poll and write a fixed prompt before
startup succeeds. A two-second barrier bounds the rendezvous. An invalid
Windows input handle is checked separately from idle. The prompt explains
hidden Windows typing. Only exact lowercase pair plus Enter requests a code.
Recognition retains a prefix length and rejects a bad line through Enter.
No input, exception details or secrets are added to diagnostics.

Managed reader loss revokes pending pairing and reports HOLD with a fixed
stderr fallback. No restart or automatic code issue. Existing authenticated
sessions and STOP remain available. Neither physical I/O latency nor visible
feedback if both outputs fail is guaranteed. An idle poll cannot prove future
keystrokes will arrive. Close, redemption, routes and launch policy unchanged.

## Independent review only

From the candidate root in a fresh CMD with Python 3.13 and a fresh temporary
RSA_DATA directory, the isolated regression commands are

~~~cmd
set "PYTHONUTF8=1"
set "PYTHONPATH=tests"
python -B -m unittest test_pair_console test_operator_pairing test_stop_admission
python -I tests\windows_pair_console.py
~~~

Require 67 passing tests, fixture exit 0, unchanged original test bodies,
and review of timeout, pending revocation, redaction and shutdown races.
No scanner, CI, merge or activation. BLOCKED_ARTIFACT_DELIVERY pending
authorized publication checks and confirmed GitHub access. NZ379 checkout
checks deliberately reject this branch and parent. Preserve those locks.
Independent clearance, a separately qualified launch pin and fresh explicit
operator authorization are prerequisites for any later demo.
