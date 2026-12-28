# NZ484 — Proiect nou · protected synthetic fixture UI
Candidate only, parent `bc74d384f94f60c236394136dac216cdc5c05cf4`.
Contract NZ481 blob `951bc87d2e3c3ea2b625e61eea2c2d9ce7a4ad44`; backend NZ482 blob `35553af8c479b37e8a1f29907df85834dea10ab6` unchanged. Learning OFF · Restricted · Free-only · Decision2 OFF.

## Operator flow
1. Existing Graphite/Mint Proiecte rail: **＋ Proiect nou** next to refresh; only the paired protected P fixture presents it. Fresh paired page required (as with draft/context markers); default, read-only, legacy, C, D, closing and prepair do not present it. Server marker is non-authoritative; render_index uses actual registration current_binding and exact current server/token/owner/read/lease/pin/STOP. No root/DB query or writer. No route or backend change.
2. Explicit open sends one GET /api/projects/registration-slot; fixed label only, no slot preselection. Name (NFC trimmed, 1–80 characters / 320 UTF-8 bytes), radio and confirmation, explicit type=button Creează proiect; Enter in inputs is not submit. Cancel/Escape clears fields; no automatic registration.
3. Dedicated strict bounded 4096-byte UTF-8 stream, unique decoded JSON keys, exact shapes/media/length, no compression/redirect, 10s per explicit operation; token header only. Existing generic api still refuses the registration GET/POST. One POST /api/projects with exact name+opaque slot. Exact HTTP200 ProjectView not already in inventory, then GET exact new project id and GET its conversations (must be empty) before updating the selected rail/empty view. No call to projectOpen that could duplicate reads; no auto-created chat, file selection, model or path. Existing separate conversation control remains conditional on its own binding.
4. Captures selected project/conversation, inventory, generation, session, exact attached nodes and marker; invalidate on selection/navigation, refresh/hide/Legacy, STOP/lock/pagehide or DOM/marker loss. Actual STOP remains independent. Shared busy/uncertainty with create/append/draft, dirty local draft unaffected, context disabled while busy. Detached fields cleared; stale 403 does not lock a later view. MutationObserver additionally observes real DOM/marker changes (actual browser NOT_RUN).
5. Sent failure, conflict, timeout, malformed receipt, late response/readback loss => HOLD, no auto replay/reload. Manual GET-only list in original session/scope; with verified receipt id, exact selected detail/conversation read only if present; never infer authority/success by name, never clear uncertainty. Server claim consumed independently. UI stores no root path, token or slot in browser storage. Clear local state at lock; neutral warning; no reissue.
6. UI empty/unavailable/conflict/HOLD status text with aria-live, labels, explicit buttons, wrapping controls, STOP in existing header. No real directory chooser, native identity, actual product first use or launcher qualification.

## Actual verification (Dot Cloud, not Azure)
Node syntax PASS. Isolated Node permission mode with only actual HTML/ui.js/test source reads; real whole JS VM + HTML-derived fake DOM, no browser/real server/network. Actual new VM 7/7 RC0 (final expanded manual exact readback and timeout subcases); initial 5/7 RC1 (two assertions: unavailable label mismatch in new harness; sending status retained after uncertainty, corrected in new UI). Second 7/7; final strengthened 7/7.
- Initial raw SHA256 adbb0b02f0e23bed731c8ec8bbc45082f9a707af45259fd8d1209c15bec932dc
- Second raw SHA256 76c7c8cbff33a78fdcaf968a28b541f236acfa06ba196be04ae52716d937777d
- Final raw SHA256 d28dbfe5e9401a0aa1b27d89b6c136d6877eff6e748ccc0faca72e199879c3a7
- Exact positive, default/mixed/cancel/empty inventory, strict invalid shapes/limits, busy/draft/duplicate, uncertain/manual readback, late selection/lock/DOM/marker, STOP/deadline. 7 PASS, 0 FAIL/SKIP.

Actual protected NZ411/NZ482 owner with socketless Handler root rendering, H02 unrelated service stubs, env-i, UMask0077, -I -S -B, 40s bound, real fixture pin/lease/latch; audit before product imports (stock ctypes/wintypes/sqlite3/fcntl preloaded); no DB/root query or writer spy; no native, egress, credential or model use. Initial 0/2 harness ERROR (H02 root attribute shadowed helper), corrected new helper only; raw cfd267655e934eb4b9ce2808d9644258d717339060f71ce7a6613f9210abddb6. Final 2/2 PASS RC0, zero FAIL/ERROR/SKIP/audit denials; raw 0d7034a82909575693420e74aeb679ab3fc4de9cfcaaa46325aad8d2d04af7f7. Python audit not kernel confinement.

Unchanged original Node regressions, separate processes RC0:
| Suite | Actual | Raw SHA256 |
|---|---:|---|
| P read-only | 20/20 | d263f0a9dd6819e045e4ebc4b212ced6508dc6cc587758321dbe471f46b84003 |
| Create conversation | 7/7 | 4ba4bb198043e3342ca93e0f46fa04464fbbd52b69549eee72e13b892fce4504 |
| Append note | 7/7 | cc2d85ff2618f97fac85511012de7be0e299f3403a85ab6622e748a1c41d5d4f |
| Draft | 7/7 | 33b46bb74291f3586ae1f72a28a7e0966a67e4a8cac37ec268ea7e1bc87ab68b |
| Context | 7/7 | 1887ce3098cb73308fd737289b5a51ac0e35591063650bf653e848db3e7b983d |
| Initial C | 7/7 | a9abed3722ac877ee6479c39f87c6c0da9251b61d4ddc8a78c8576b5aebbc81b |
| Continuation C | 7/7 | 2ad61f63308968b05a824598b3219e65d9c2a78756f6a2f23b9bb8af5fd31c20 |
| Revised I5 | 5/5 | 2b495bc6798f8216c59bed6e2a8167ec963f2906653f754375704067b050b4b8 |
| CSV | 7/7 | 27bb9d5b90a84351f8900cab7e23c223f2f827212c1b324304cabd046b219c03 |
| D standalone | PASS | 9f1037f83c77217c4131a2b24efaf50468eb53fda1c09fef8f60fdae4e8695cd |

Historical NZ482/NZ483 read-only parser record left intact; no original modifications. Browser visual/accessibility physical, native, real directory, live startup, CI, activation, B467 and I6 NOT_RUN/HOLD. No re-pin or merge.
