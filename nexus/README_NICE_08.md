# NICE 0.8 — Task Planning & Dependency Intelligence

Baseline: `NEXUS-NICE-0.7-full.zip` (SHA-256 recorded in manifest). The patch is cumulative. This is a supervised candidate; real Windows, Qt and Ollama qualification remains pending.

## New local-chat commands

| Command | Behavior |
|---|---|
| `/planifica <cerere>` | Generate an advisory plan using the selected model, with HIGH review. No workspace access, model tools, dispatch, or proposal approval. |
| `/stadiu-plan` | Show the current plan and manually declared progress. No model call. |
| `/pas-plan PL-… P1 \| observație concretă` | Record a user's declaration of completion for a step in the named current plan. All its prerequisite steps must already have been declared. No independent verification or model call. |
| `/redeschide-pas PL-… P1` | Remove the declaration for the specified step and all its transitive dependents. No model call. |
| `/dependente ["a.py", "b.py"]` | In Read-only/Previzualizare, inspect only the explicitly selected Python files in the conversation's bound workspace. No model call. |

Use the chat composer. Commands are literal and only accepted without attachments. Use Shift+Enter for multiple criteria on separate lines.

Example:

```
/planifica Pregătește un document de prezentare.
- Include un rezumat.
- Verifică structura.
```

The original request is passed intact; explicit bullets or numbered list items become source criteria (no claim of complete semantic extraction). If there are no list items, the whole request is C1. The model proposes actions, prerequisite IDs, criterion IDs, expected verification, assumptions, and open questions. Code parses strict JSON, rejects extra schema fields, missing/duplicate step IDs, unknown or duplicate dependencies, cycles, and uncovered source criterion IDs. It orders steps topologically. The HIGH review uses the existing bounded tool-free review path with JSON output; the same model can be wrong or produce an invalid schema. Invalid, incomplete, cancelled or uncertain plans do not replace the previous active plan. The generation deliberately requests HIGH regardless of the chat selector for this explicit command only.

After an accepted plan, copy its actual `PL-…` identifier from the response. `/pas-plan` does not verify that work happened: its note is explicitly labeled a user declaration, not independent evidence. `/redeschide-pas` invalidates dependent declarations, not files. The active plan and progress persist in NEXUS SQLite settings per local conversation. There is one active plan per conversation; successfully creating a new plan replaces that active record (previous chat messages remain). This is local trusted application data, not tamper-proof storage. The existing per-conversation backend run guard serializes interactive turns within a single NEXUS process; no multi-process synchronization guarantee is made.

The advisory plan cannot be applied, queued, or dispatched. A generic `continuă` after a planning command does not start the plan or resume tools; formulate a fresh explicit request if you want to proceed. No existing file-approval criteria, ACL policy, backup/restore mechanisms or mission runners were weakened. Ordinary non-command tasks retain their previous behavior: planning is opt-in and not an enforced prerequisite for a workspace preview.

## Static dependency review

`/dependente` accepts a JSON array of 1–8 explicit relative `.py` paths, each regular UTF-8 source file at most 64 KiB, under the existing protected workspace boundary. Links, protected paths, unsupported files and duplicate targets are refused. It parses Python syntax with AST, extracts static `import`/`from` declarations and reports line numbers, source SHA-256 and literal name matches among the selected files. It does not import, execute or recursively discover files, resolve runtime imports, inspect external packages, or validate semantic compatibility. Relative imports, dynamic imports and unresolved references remain explicitly unknown. Reports above 18,000 UTF-8 bytes are refused rather than silently truncated. This is a snapshot from a trusted local filesystem, not OS sandboxing or isolation from concurrent hostile writers.

## Limits and qualification

- Request maximum 4,000 UTF-8 bytes; 1–6 steps; at most 8 explicit source criteria; each explicit criterion at most 600 UTF-8 bytes; candidate JSON maximum 10,000 bytes. Oversize or malformed requests/plans are rejected. The actual context budget can be smaller.
- Structural coverage does not prove meaningful criterion satisfaction, and dependency ordering does not prove that the proposed order is technically sufficient. A positive same-model HIGH review is not an independent correctness or authorization signal. Questions and assumptions are visible, but may be incomplete.
- No automatic execution, task scheduler, permission escalation, desktop mouse/keyboard control, arbitrary file operations, or generated-code execution was added. The existing protected file approval path is unchanged. Codex, Autopilot and other legacy execution paths are outside this update.
- Tests use temporary synthetic files and mocked inference. Qt integration tests are included but skipped because PySide6 is unavailable in the test environment. Real Ollama inference, the full Windows UI and important-file usage remain unqualified. See `TEST_RESULTS_NICE_08.txt` for exact selected regression results.

Install by closing NEXUS, backing up your source and data, and extracting the cumulative patch over your existing source (merge independent edits first). The full archive is a clean source tree. No new dependencies are required. Run `python -m unittest -v test_nice_planning test_local_chat_quality_ui` for the targeted tests; the qualification pilot should try valid plans, a cyclic/invalid plan via mocked inference, wrong progress IDs, reopening a prerequisite, and selecting a few harmless sample Python sources. Work only on a disposable project until the full system is qualified.
