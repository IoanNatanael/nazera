# HCA/1 — final research disposition (NZ309, 2026-12-25)

**NO_ADOPTION / HOLDOUT_NOT_RUN.** Research disposition only; product freeze unchanged. Learning OFF · Restricted · Free-only.

## Frozen evidence
Research baseline 130d36992788b4833a66bb33d1e718d7bcdd8672; [NZ303 composite](https://github.com/IoanNatanael/nazera/commit/ab80b57b04e148f25b615334b2c05e33254eb28b), exact three additions verified via GitHub commit metadata. [Composite report](https://github.com/IoanNatanael/nazera/blob/ab80b57b04e148f25b615334b2c05e33254eb28b/docs/research/CONTEXT-ASSEMBLY-COMPOSITE-POC.md) read directly. Product freeze f535ecdf9f92dab36965cf6942ca76a710a730e5.
NZ302 corrected DEV validator at 0e34a61c517f89c941c8e5162e7f3659e02e5416: 16/16 prerequisite PASS_REPORTED; composite 12/12 PASS_REPORTED, separate scoped campaigns, not one 28-test run. NZ305 independent static and DEV metric review attributed to coordinator mandate NZ309; registry NZ305 mandate read, independent final review transcript not independently retrieved here. No rerun or runtime qualification.
DEV 24 paired cases, 48 arms, 36 completed frames with mandatory preserved, 12 expected refusal arms without frame, zero spy violations reported. Disposition agreement is not relevance or physical security.

| DEV metric | A | B |
|---|---:|---:|
| Median exact frame bytes | 590 | 533 |
| Macro recall@3 | 80.95% | 78.57% |
| Required-source misses | 3 | 4 |
| Callback reads | 139 | 203 |

Bytes reduction 9.66%, recall decreases 2.38 percentage points, misses increase. Both predeclared efficiency gates NOT_MET: neither >=15% median reduction at comparable coverage nor >=10 percentage points recall improvement without increased median bytes. Refusals not counted as savings. No selection/tuning/adoption of B or composite. Synthetic safety observations do not qualify actual tokenizer, runtime, model, provider, physical isolation or authority.

## Isolated research retained
NZ285 telemetry d006f74e48d9374fcbad4088218db37f3edcad16; NZ289 skill registry 577ad7a0595b941bf0ee6d8ff84596fe66594d32; NZ297 FTS5 f89cf58eea15b13b24fcb50d332f8006dc21d987. Accepted isolated research per coordinator, not adopted product features.

## Holdout disposition
Coordinator-provided operational evidence (not independent inspection of private holdout):
- NZ304: zero cases delivered.
- NZ306: branch created at frozen base; blindness compromised because initial document lines exposed DEV information. Not independent.
- NZ307: no read/write attempt, no connector error, zero cases; non-delivery is not proof of missing access.
- NZ308: remote identity preflight exit 1; no workspace or effect; no replay.
No qualified holdout exists per coordinator; no holdout run, fabricated cases, or replay. No private holdout branch/data read or written by this mandate.

## Reopening
Only with a material reason and explicit new authorization, an independent author with documented schema-only provenance and no DEV/implementation/results exposure, and a frozen candidate plus predeclared paired scoring and safety thresholds. Verify access and provenance before authoring; preserve separation of gold and candidate. No tuning on holdout, no automatic retry, no implied adoption. Otherwise retain final NO_ADOPTION / HOLDOUT_NOT_RUN. No product, PC, provider, CI, main, merge or deployment action.
