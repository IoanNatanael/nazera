# NZ801 — explicit disposable Windows observation, not START

This isolated test harness is disabled by default; it is not an app route,
production lifecycle, authorized startup, or replacement for NZ762/NZ773.
It must be run only after separate approval of the exact source and native
fixture trial on Windows, offline in a fresh non-elevated process. Use a
preinstalled trusted CPython 3.12–3.14; no real profile or existing app session.

From an independently verified exact source directory:

```cmd
"C:\Path\To\Installed\python.exe" -I -S -B tools\operator_rehearsal\observe_native_fixture_v2.py --approved-disposable-native-fixture
```

Without the explicit flag: OFF/exit 3. Linux: NOT_RUN/exit 3. Imported calls
refuse before any setup. The standalone invocation is spent once, even on
refusal, and each selection closure consumes its exact lease once. This is
an accidental invocation fence, not authority against arbitrary Python. An actual
Windows match returns exit 0 only for the disposable test, never for START;
any ambiguity returns exit 3. Output is fixed status only, no paths/handles.
The two fixtures reuse the existing NativeFixtureStore and temporary_fixture
owner. The first selects only the fixture's exact already-held paths under
existing locks in this isolated process, invokes combined NZ773→NZ762, and
checks the existing synthetic draft and exact fixture DB/anchor bytes. The
second uses another disposable owner and actual NZ762 observer, sets the
real process STOP latch (never clears it), checks refusal and poison, then
confirms fixture cleanup. No production resolver, R1/OFFLINE_DEMO override,
new lock acquisition by observer, native start, live marker/ledger STOP,
DACL, SQLite retained-handle binding, memory or authority qualification.
The setup fixture itself creates its historical disposable locks/DB;
the observer only inspects the existing objects. Socket and child
process audit events are refused; this is not an OS egress isolation proof.
Actual Windows results are pending a separately authorized native run.
