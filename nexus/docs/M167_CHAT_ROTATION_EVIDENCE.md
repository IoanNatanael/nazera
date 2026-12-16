# M167 — autonomous chat rotation: candidate and qualification

**Disposition: PARTIAL — candidate delivered; operator UI qualification and independent SECURITY review required.**

Base: `466fac0ac04aff394c1ab2ddaa5a6bec309af238`
Base tree: `ebbdfa4180a016d4acdf78ab24d94eb83891de85`
Code/test commit: `72c51fcf89d9a442cbbcc1a57d64f0e0aea3a38b`
Code/test tree: `881564198268ddd96f45cb819eb7b0d3652773f2`
Mandate: #114; branch `candidate/f12-rc3-m167-chat-rotation`.

## Demonstrated defect

The exact base content.js (blob 62c0b17710ce754806aedc080d2ade8ce63cf839) persisted the rotation send intent before confirming an actionable composer send button. The server's sent flag represented this intent, not an observed outgoing user turn. A failed pre-click guard could therefore leave a correct draft and a permanently consumed send permit. The original lifecycle did not execute a role-specific title rename. These explain the reported symptom in code; the installed operator commit and live UI behavior were not independently observed.

An actual synthetic timing reproduction loaded the complete base content.js and its shared composer/send guards, with a representative DOM and the old server protocol simulated (sent = intent). With the send button disabled: correct draft = true, clicks = 0, intent = true, status = "Trimitere neconfirmată · verifică ciorna nouă." After enabling the button and reloading the transfer controller: clicks = 0, intent = true, status = "Identitate inițiată · aștept conversația. Nu repet trimiterea." Reproduced = true. No real chat or inference was used.

## Candidate behavior

The existing role/rotation record separates prepared draft, action reservation, possibly attempted action, observed user turn, verified assistant identity, mapping commit and title verification. A stable reservation is recoverable; it is not itself proof of delivery. The extension fences an actual click in durable rotation metadata with a unique invocation nonce only after finding an actionable button. It rechecks the exact page/composer/button before invoking click. A live invocation that positively did not click can disarm its own nonce. A crash or uncertain click does not grant another send. There is no automatic resend based on elapsed time. Pre-click attempts are bounded; waiting for UI readiness is paced. A conflicting operator draft is preserved.

The exact outgoing prompt and user message ID, exact replacement conversation identity and stable expected assistant ACK are required before updating the registered role URL. An interrupted mapping commit can be reconciled using the previously saved destination and proof. Old URL/history and pending uncertain attempts are preserved; other eligible roles remain independent. Existing operational authorization is checked before mutations. Read-only reconciliation is distinct from new submission. No changes to native executor admission or engineering STOP/PAUSE recovery.

Title is the exact role identifier, using a unique matching conversation link and scoped visible sidebar/menu/editor UI. The title must be read back. Cosmetic failure is recorded separately as pending and cannot block a verified mapping or subsequent eligible work; rename attempts are bounded (3, at least 15 seconds apart). Existing app change notification remains the UI update mechanism. No private chat API, service, database, extension permission or provider change.

Existing extension session binding is supplemented by durable rotation metadata in its current local storage. Browser restart can restore a unique exact known new URL, or a uniquely matching tab carrying its rotation session token. Ambiguous tab identity, legacy send intent without positive pre-click evidence, lost token with unknown destination, or uncertain click stays held rather than creating duplicate chats/messages. This is a safe limitation, not evidence that every interruption is recoverable. Protocol 2 requires the candidate bridge and extension together; old clients fail closed. Browser manifest version is unchanged.

## Actual offline evidence

The exact full fetched candidate content.js and background.js were executed with exact test files in the Code Mode V8 JavaScript runtime. A lightweight Node require/test/assert/VM shim, fake Chrome session/local storage, representative DOM controls and simulated RPC responses supplied the environment. This was not a native Node CLI or Chromium session. The three suites were executed twice, including after the final code changes:

| Suite | Executed | Passed | Failed |
|---|---:|---:|---:|
| test_chat_rotation.cjs | 6 | 6 | 0 |
| test_rotation_tabs.cjs | 6 | 6 | 0 |
| test_rotation_manual_guard.cjs | 9 | 9 | 0 |
| Total | 21 | 21 | 0 |

The new stuck-draft regression exercises the shared setComposerText/findComposer/sendGuardDiagnostic/clickSendButton code, not just a successful-click stub. It verifies a correct draft with zero clicks and no consumed intent while disabled, followed by one click after readiness, observed turn/ACK, mapping and exact role title in the fixture. Other cases cover lost server/arm response before click, changed guard and operator draft preservation, possible-click acknowledgement loss without replay, mapping response loss, wrong ACK/role/tab, STOP/legacy hold, bounded rename failure with usable mapping, and tab identity/nonces through restarts. Representative controls are not proof of actual ChatGPT selectors or browser storage persistence.

Exact blobs exercised:
- content.js: f744d2ee78c006700ee994d5e0240395f196a1e0
- background.js: 7539c1f888c5ddf33bf6e1ae24ba64b26b39a521
- test_chat_rotation.cjs: ec68d2560c85e0893eaecfe8c4c6fb5c4ed55978
- test_rotation_tabs.cjs: 780d60db07479059dfec7d8c169fa4258963c0d8
- test_rotation_manual_guard.cjs: dbb118df232e808c1e94cb1b50de031a6fd60fbc (unchanged)

**NOT_RUN:** native Node CLI execution; full Python bridge/SQLite integration suite test_chat_rotation.py (6 test methods, including new interrupted mapping and rename independence case); unchanged test_rotation_ui.py (4 methods); full regression/actual browser/actual app UI. Direct git access in local container failed DNS (exit 128). Attempted manual source transfer to the Python environment did not produce an exact source file. Do not count Python tests as passed. Python server blob cbc8f61f1d7c7611f2e5b5c9175f519defa41bdd, Python test blob 1268635fc819747330a3e47146ccbb51d7018628. GitHub readback verified all six changed paths.

## Targeted qualification after Project Control authorization

In the existing isolated qualification environment, on an exact trusted candidate checkout with disposable test state (Qt offscreen where applicable), run from nexus:

    node --test test_chat_rotation.cjs test_rotation_tabs.cjs test_rotation_manual_guard.cjs
    python -B -m unittest -v test_chat_rotation test_rotation_ui

Record actual test counts, exits, commit and tree. Do not substitute production DB/profile for fixtures. Both suites already belong to qualify_rc3; no CI dispatch needed. No activation before independent SECURITY review and targeted PASS.

Then, only with separately authorized supervised UI qualification, load the matching protocol-2 bridge and extension candidate together. Record exact installed revision. Use a disposable test role/conversation in the intended project, with no pending real missions. Observe the actual composer readiness and verify: correct draft, exactly one outgoing initialization turn, matching stable ACK, exact new URL in the desktop app without manual edit, role title readback, preserved old link/history and no unrelated tab changes. Exercise restart before a proven no-click, restart after click before ACK, and mapping response loss without replay. Verify pause/STOP prevents new actions, and rename failure is reported without blocking already verified mapping or independently eligible roles. Where a UI control or tab identity is ambiguous, record pending evidence rather than force click, send, or create another chat. Do not replay the operator's prior uncertain rotation merely to qualify the candidate; reconcile its exact observed turn if available or obtain a separate disposition.

No live browser action, provider call, production mutation, install, main merge, CI dispatch, release or activation performed in this mandate.
