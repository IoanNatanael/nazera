# NZ272 — Physical/local qualification ladder (planning only)

2026-12-24 · project control research decision, ARHITECT I report REP-7d1df80613d94292bd22df9362ca3484. Baseline acceptance 431cbe28ae534c13b0eabbcbdd6e545a25bc87c5, frozen product f535ecdf9f92dab36965cf6942ca76a710a730e5. No physical tests were run. Learning OFF, Restricted, Free-only; no main/deploy/real/native authority.

| Gate | Scope | Stop condition |
|---|---|---|
| Q0 | read-only preflight exact clean checkout, OS/runtime/FS/identity, resources, existing isolation and egress evidence; no installs, writes, tests or provider probes | unknown identity/checkout/policy or isolation evidence absent => HOLD |
| Q1 | operator present, real pairing/expiration/rotation/headless refusal in disposable isolated environment | unauthorized token/session or implicit pairing |
| Q2 | isolated benign STOP ingress, marker/ledger persistence and independently observed cleanup; no new admission/replay | new effect after observed STOP, lost marker or unconfirmed cleanup |
| Q3 | disposable real file identity/reparse/symlink/hardlink/controlled drift observations; production no-replace denial preserved | changed identities or undesignated bytes accepted |
| Q4 | benign bounded Windows Job and (if needed separately) WSL containment, independent descendants termination evidence | uncertain cleanup/perimeter or surviving processes |
| Q5 | disposable ledger copies, controlled interruption/restart, anchor mismatch and uncertain result handling | implicit reset/replay/grant or unconfirmed result promoted |
| Q6 | offline family and entitlement evidence, exact independently mapped models and Free-only | unresolved family or remote entitlement => HOLD, no API probe |

Prioritize Windows; WSL is a distinct separate qualification if needed. Start Q0 only. Q1–Q5 require explicit bounded authorization and prerequisite positive evidence; operator presence for pairing. No actual user files, M130, real simulator, provider or payment. Proposed PH01–PH10 are not current verified fixtures. Verify exact existing benign Windows Job/WSL fixture before Q4. Physical data must report separate request/latch, marker/ledger persistence, last admitted effect, independent termination, restart. 100ms SQLite busy timeout is not STOP SLA, no power-loss durability claim. Rollback only resources created in disposable campaign after verified cleanup, no reset of real STOP or ledger. Estimated Windows 2.5–4h, WSL 1–2h, temporary 1–2GB, zero NAZERA model/GPU calls (estimates not measurements).

**H03:** actual safe_artifacts.py _engineering_noreplace_port returns None. Native no-replace implementation is absent, not a pending verification alone. Even if Q0–Q5 pass, engineering native publication remains HOLD; separate implementation/design/qualification mandate required, no fallback rename/replace or fixture port in product. REAL R3-B family eligibility and external entitlement remain HOLD until independent evidence. H01 independent identity, absolute physical STOP, anti-rollback and deployment not inferred from qualified fixtures.

**PC decision:** no need for another broad synthetic campaign. First read-only Q0 inventory, report actual facts/Gates NOT_VERIFIED; no native, test or provider admission. In parallel document future technology research without product changes.
