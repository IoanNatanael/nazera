# NICE 0.9 — Controlled Desktop Interaction (supervised visual pilot)

Baseline: `NEXUS-NICE-0.8-full.zip`. This release adds a strictly advisory desktop workflow, not autonomous desktop control. Existing protected workspace approval and restore policies, Codex and Autopilot are unchanged.

## Use

1. Close NEXUS, back up your project and data, and extract the cumulative patch over your source (merge independent edits first). The full archive is a clean source tree.
2. In Local Agent chat, choose a local multimodal Ollama model. Use **Desktop** in the composer to prepare a request, or type the explicit command.
3. Capture only the relevant region yourself (e.g. Windows Snipping Tool). Hide personal information, credentials and other sensitive content before attaching. Paste via Ctrl+V or use the existing attachment picker. No automatic screen capture, clipboard polling, mouse/keyboard injection, window enumeration or external execution is introduced.
4. Use `/desktop <objective>` with exactly one screenshot. For `/desktop-verifica <expected visual outcome>`, attach the BEFORE screenshot first and AFTER second, in the order displayed in the attachment row. Perform the benign manual action yourself between screenshots. Add the images individually to avoid ambiguous file-picker ordering. Press Send only after checking the selected images and objective.
5. The commands always use HIGH (generation and bounded review) with the selected model; no workspace tool or old conversation history is supplied. No automatic model switch. An unsupported vision model, malformed inputs, cancellation, truncated model output, missing screenshot observation, or invalid report is not accepted as a completed visual report. Unknown declared vision capabilities retain the existing Ollama compatibility behavior; actual interpretation still depends on the model.

Examples (use a disposable local text editor, no important files):

```
/desktop Ce text este vizibil în fereastra selectată?
/desktop-verifica După acțiunea mea manuală, în documentul de test ar trebui să apară textul Salut.
```

The report labels each snapshot, includes its dimensions and SHA-256 of the exact PNG bytes sent, and separates observations, estimated visual verdict and uncertainties. A proposed next manual step is optional, non-executable and is suppressed if the review or verdict is uncertain. A positive same-model review is not proof of correct observations. The program performs zero desktop actions. The user must verify any suggestion independently. It does not prove which window was captured, when it was captured, that it reflects the current live PC, or whether hidden filesystem/application effects occurred. Distinct PNG bytes do not necessarily imply distinct visible states.

The existing Qt attachment pipeline now normalizes selected desktop captures into PNG (max 1600 px per dimension, max 5 MiB each). The desktop command validates image count, order, base64, PNG headers and distinct digests before inference. The Qt composer does the actual decoding; the backend header check is not a full PNG integrity decoder. The normalized PNGs are saved as local NEXUS artifacts with hash-verified identities at Send, and the same bytes are passed to Ollama. Original file paths are not added to the desktop prompt's attachment metadata. This does not erase existing history or artifacts; screenshots and visible sensitive content persist in local application data until managed by the user. If storage fails partway, a previously stored attachment may remain, but the chat request is not dispatched. Use only harmless test images. The backend trusts the existing local UI/transport, not adversarial input or tamper-proof provenance. Do not send sensitive screenshots to a remote/nonlocal Ollama endpoint.

Generic `continuă` immediately after a desktop request will not replay the prior visual request or execute its advice. Submit a new explicit desktop request with fresh captures. The new route has no model tools, shell commands, workspace access, or file proposal staging. Text shown in screenshots is treated as evidence rather than instructions; this is a prompt-level semantic safeguard, not guaranteed injection resistance. Other legacy execution paths retain their existing policies and limits.

## Qualification

- 22 new offline tests use synthetic 1×1 PNGs and fake inference. They validate input bounds, distinct exact-byte hashes, snapshot ordering, strict report schema, uncertainty, cancellation, vision metadata behavior, same-image review and continuation handling.
- Four additional Qt integration tests cover routing without workspace tools, generic continuation, composer preflight/draft preservation and exact sent-artifact bytes. They remain unexecuted here because PySide6 is unavailable.
- The selected NICE 0.8 regression suite plus the new tests ran: 245 total, 225 PASS, 20 SKIP, 0 FAIL. The preexisting Codex fake-runner test used a narrowly scoped mock for executable discovery (same as prior versions). No real Codex CLI, Ollama inference, screenshot interpretation, or Windows UI was exercised.
- Run `python -m unittest -v test_nice_desktop_interaction test_local_chat_quality_ui` on the test PC. Then use synthetic harmless screenshots with a real vision model and check both positive and negative outcomes, image order, unclear text, no-vision model refusal, interruption and preservation of original files. No new dependencies are needed beyond the existing application.

NICE 0.9 is a supervised candidate. Direct OS-level control of other applications remains outside this release; the wider system is not qualified for unsupervised operation. Final qualification (NICE 1.0) must measure model quality and operational reliability separately from passing unit tests.
