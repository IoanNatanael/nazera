NEXUS v0.11.0 RC2 · NICE 1.2 — CHAT PC ACCESS PATCH

Install: shut down NEXUS and stop Autopilot. Back up the application and user data.
Extract this ZIP directly into the existing nexus-v0.1 application folder and
replace the listed files. The archive has no outer nexus-v0.1 directory.
Browser extension unchanged (0.9.16); no browser extension reload required by this patch.
No SQLite files, personal configurations or user data are included. A nullable
chat_pc_root column is added by the existing migration on startup.

Usage: Chat > access menu > Acces PC · caută și modifică (director ales).
Choose an explicit local folder, e.g. Desktop, Documents or a project on D:.
The selection is stored per conversation. New chats do not inherit PC access.
Select the same menu entry again to change folder. Pending proposals are cleared.
A global Read-only policy remains authoritative. File review requires HIGH,
forced in the writable PC mode. Ask the agent to find a file and propose an edit.
If the proposal passes the existing NICE checks, select Revizuiește modificările,
review the complete target and diff, and approve manually. The deterministic
engine applies actual changes, verifies them and saves backup/restore evidence.
The selected folder is distinct from the original project workspace.

Scope: recursive filename substring search (bounded, partial results marked),
file reads, text proposals for creation/replacement and existing NICE approval
workflow (maximum four eligible text files in existing directories per turn).
No unrestricted PC, whole-drive/home, shell, deletion, elevated permissions,
private/system directories, symlink/reparse traversal, or automatic file apply.
Application path checks are not an OS sandbox; use a trusted quiescent folder.
The existing image/document attachment routes remain tool-free.
The global Autopilot, AML operational permissions, and Browser Bridge unchanged.

Offline verification: 302 tests passed, 8 skipped; syntax compilation passed.
Eight new tests cover explicit scope, restart, isolation, bounded recursive search,
private paths, simulated agent search, approved real file edits on disposable files,
backup/restore, and stale proposal rejection after a scope change. PySide6 unavailable;
real Windows, Qt interaction, and live Ollama inference not verified. Test first
with a temporary folder, one small .txt file and Autopilot OFF.
