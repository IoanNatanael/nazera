# NAZERA: reutilizarea dovezilor (demo offline)

Command from the repository root, POSIX non-root:

```sh
python -I -S -B tools/operator_rehearsal/proof_reuse_walkthrough.py --walkthrough
```

The exercise addresses the recurring question problem: two valid independent
observations of the exact API Free-tier eligibility proposition, for the same
account and project, should survive restart and be reused rather than request
a third confirmation.

It uses three actual protected fixture conversations, a dedicated SQLite event
database and the typed NZ662 proof store. The observers and account aliases
are fixed synthetic values; a simulated UTC clock makes the examples repeatable.

1. One observation: specific recheck, not sufficient.
2. Second independent observation: both are durably recorded.
3. Actual SQLite close/reopen and new conversation: exact witness metadata
   (source, checked time, expiry, provenance) is returned at simulated day three.
   No third user verification action is called.
4. New account, another project, expiry: each produces a specific recheck.
5. Two fresh observations restore reuse. A later contradiction blocks it again.
6. OFF and STOP block reuse; there is no verification while stopped.

This is not a real provider check, actual account assertion, billing
eligibility, permission to make paid calls, or proof of zero cost. No live
application, credentials, API calls or external connections are used. Synthetic
approval is internal fixture authorization, not a third user question.
The two observers' independence is supplied by the cooperating fixture;
the demo neither authenticates real observers nor proves an actual three-day
wait. All data is removed on exit.
