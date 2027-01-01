# NAZERA: memorie automată (demo offline)

Command from the repository root, on POSIX as a non-root user:

```sh
python -I -S -B tools/operator_rehearsal/automatic_memory_walkthrough.py --walkthrough
```

This fixed synthetic walkthrough uses the protected fixture append and real
SQLite pending/accepted store. It demonstrates:

- Memory capture OFF: history still works, no pending candidate.
- Explicit simulated opt-in, exact Romanian literal ("Prefer o mașină roșie cu
  jante aurii."), weighted candidate 6/10 and no accepted fact.
- Real SQLite close/reopen with a simulated three-day clock, exact V2 context
  preview and isolation from another project.
- Separate simulated operator affirmation: pending becomes user-reported data
  atomically; repeating approval cannot duplicate it.
- Another real SQLite reopen and a newly created conversation in the same project
  retrieve the exact literal through the V2 preview. The other project stays empty.
- OFF and STOP refuse context; disposable fixtures are removed on exit.

Only fixed example text and scripted example consent are used. This is not a
live application, automatic capture hook, model turn, vector retrieval result,
physical three-day test, Windows-native validation or authorization to mutate
real memory. Retrieval is actual scoped lexical fixture context preview. No
network, model, credentials, listener or permanent profile is used.

Correction and forget remain the separate NZ658 rehearsal: correction changes
the factual-record revision, not conversation history; forget is logical
tombstoning, not forensic erasure. No duplicated implementation here.
