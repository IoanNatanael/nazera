# Project Control — cumulative synthetic qualification NZ268 / NZ269 / NZ271
2026-12-24 · GO_STATIC_SYNTHETIC_SCOPED · FEATURE FREEZE

Frozen product exact f535ecdf9f92dab36965cf6942ca76a710a730e5.
Evidence candidate f93813e0c47e1d16e8a972ffa8d6b3ecdb10a031.
Coordinator independently compared frozen → evidence: 3 commits, 7 paths exclusively tests/docs, no product changes. NZ267 F01/F02 corrected; NZ268 held on 7 historical fixture oracles; NZ269 corrects exclusively two fixture files and adds report. NZ271 independent narrow source/evidence review GO_STATIC_SYNTHETIC_SCOPED, P0/P1/P2 0 in reviewed delta. Reports:
- [NZ267](nz267-r3b-evidence-delta.md)
- [NZ268](nz268-integrated-qualification.md)
- [NZ269](nz269-h04-h05-fixture-delta.md)

## Disposition
| Evidence | Outcome | Limit |
|---|---|---|
| NZ268 exact 307 bodies | 300 PASS observed, 1 FAIL, 6 ERROR, 0 SKIP | Historical mixed group HOLD; 20 unexpected audit attempts blocked |
| NZ268 clean groups | 269/269 PASS_REPORTED | 10 clean groups, includes 2 NZ126 focal bodies |
| NZ268 original UI VM | 2/2 PASS_REPORTED | Separate Node VM, not native UI or browser |
| NZ269 original diagnostic | 1 FAIL | original fixture “storage forbidden” confirmed; no positive qualification |
| NZ269 corrected mixed H04/H05/H06 group | 38/38 PASS_REPORTED | 13 expected negative guard controls, 0 unexpected; 146/146 digests reported; zero actual real effects |
| NZ271 independent review | GO_STATIC_SYNTHETIC_SCOPED | exact fixture deltas, source and transcript review; no independent execution or digest recalculation |

Cumulative **coverage of all 307 distinct selected Python methods + 2 original VM** is accepted synthetically across the two specific campaigns and unchanged frozen product. This is not a new unified 307/307 execution, nor retroactive PASS of NZ268. Identity and impact boundary verified by comparison; test results and manifests remain attributed to executor. Seven historical gaps closed scoped, no repeat broad audit justified. Legacy accepted and B+ synthetic acceptance retained, with production family eligibility HOLD. 

## Gates remaining
- Native engineering no-replace port / OS identity / process containment and cleanup: HOLD, actual production refusal retained.
- Physical STOP persistence, timing, TOCTOU and crash/recovery: not certified; HOLD.
- REAL R3-B independent model family eligibility and external provider entitlement, actual hardware and native/Windows/WSL boundaries: not established.
- Main, deployment, release, actual native effects or model calls: NOT AUTHORIZED. Learning OFF, Restricted, Free-only.
- Next: minimal local physical qualification plan with explicit operator consent, exact environment evidence and independent outcome; no implicit dispatch, no replay of UNCERTAIN. No new feature during freeze. Technology Watch analysis can run in parallel as documentation only, not product integration.
