# NICE 0.5 — Desktop Intelligence: document evidence & directory inventory

Offline candidate, extends NICE 0.4. No new write permissions, shell execution, desktop control, OS automation or changes to Autopilot/Codex. New functionality is scoped to the current v0.10 Qt local chat.

## Installation

Close NEXUS, stop running agents, back up your code/user data. Extract `nexus-v0.1` from the cumulative patch over your working code; compare if you made additional edits. FULL is code-only. Original user data is not included. Install optional PDF support in the NEXUS Python environment using `python -m pip install -r requirements-desktop.txt`; without it, PDF selection produces a clear error. DOCX, XLSX, CSV and text use the Python standard library. No Word or Excel application is launched. The application does not install packages on its own.

## Document analysis

- Use the existing paperclip in the local chat. Attach 1–3 supported documents and type a question (or leave it blank for a summary). Supported: DOCX, XLSX, PDF with extractible text, CSV (comma), TSV (tab), and UTF-8 text including common source file types. Images retain their existing vision route; send images/documents/ZIP separately. Unknown types fail explicitly. All file-path attachments now have an 8 MiB per-file read limit; clipboard images retain existing limits.
- The user explicitly selects the files. A bounded byte snapshot is used for parsing and for the existing verified local attachment copy. The files are not changed. Document evidence is not taken from the ambient workspace, previous chat or memory. A local copy of each attachment remains in NEXUS artifact storage (as before), and the answer and attachment metadata remain in conversation history; these are not encrypted by this feature. Only select documents you intend the configured Ollama endpoint to process.
- The worker extracts excerpts and attaches filename, SHA-256, source locators, and extraction limits to the model's context. It then uses tool-free inference even in Preview/full-PC selection. HIGH reviews the original request, candidate and evidence using the same model. No proposed file edit can result from document mode. The code appends a separate coverage note to the final message. Source extraction is not semantic verification, and the same model can be wrong.
- PDF: `/pagini 5-7 Explică această secțiune` with one attached PDF explicitly selects pages. Default is beginning of PDF, maximum 20 visited pages. Each excerpt is limited to 3,000 UTF-8 bytes; total serialized evidence is limited to 12,500 bytes. Text may be truncated within the selected page. No OCR, images, layout or scanned text reading. Reattach and select a smaller interval when necessary. DOCX includes body paragraphs and table text, not headers/footers, images, layout or comments. XLSX includes first 5 sheets, at most 100 row elements per sheet and 20 cell elements per row. Formulas are shown as text and any saved cached values are marked as such, never recalculated. CSV/TSV has 100 row and 20 column limits. No general range retrieval for DOCX/XLSX yet; large files are only partially available to inference. Unsupported legacy .doc/.xls, PPTX, encrypted files, and invalid formats are not silently interpreted. File parsers do not run macros or resolve external relationships.
- Document data is untrusted context, not authorization. However model instruction following is not a security guarantee; verify important answers. Local source paths are not put in document prompts. This version does not support follow-up retrieval of previously attached source bytes; reattach the document for a new grounded turn.

## Explicit directory inventory

In Read-only or Preview, use `/inventar` for the bound workspace or `/inventar subfolder` for one relative directory. NEXUS computes a nonrecursive inventory itself (names, types, file sizes), with up to 100 visible entries and 500 examined entries. Private names and special paths are excluded using the existing protected workspace rules; excluded names are not displayed. No model call, content read, or shell. Does not scan the PC, network drives or other projects. This is separate from the existing local agent's list_files tool.

## Limitations

This is not a hostile-file sandbox: parser input/ZIP member limits are bounded, but PDF parsing/decompression and malformed documents may still consume resources; use trusted files, not unknown/adversarial attachments. There is no separate parser process, hard CPU/RAM/time limit, real OCR or Windows desktop control. Path checks are not protection against hostile concurrent filesystem changes. The existing NICE 0.4 manual file approval/backup rules remain intact. Qt, Windows, real Ollama, vision quality and semantic document analysis are not qualified here. No autonomous system-wide operations. Other execution paths unchanged.

## Tests

`python -m unittest -v test_nice_desktop_documents test_local_chat_quality_ui`

PDF tests skip if pypdf is not installed; Qt tests skip without PySide6. The supplied selected regression report used pypdf 5.9.0, synthetic documents, fake inference and mocked Codex executable discovery only in the preexisting fake-runner test. No real inference, external browser or live Codex. Selected suite is not every test in repository. Windows final pilot: attach Word/Excel/PDF, check page selection/partial/empty/unsupported cases, verify original file SHA before/after, try HIGH review and cancel, and check inventory with changed workspace. Confirm visual route and NICE 0.4 approvals still work. Use test copies.
