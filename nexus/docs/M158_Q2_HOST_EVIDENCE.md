# M158 — Q2 targeted adapter/namespace correction

Disposition: PARTIAL; actual WSL namespace qualification still required.
Base: a43ed779d446ac26cd4e3e84bb9fa19f36a61c7c (tree 27efc59a320b8345a84f37b975b51ab05bbbfad0).
Code commit: 8891c399af1841e232e3e57506afd0cd9d8694b8 (tree bb0bcce1eec8fafb92a4507d1dcea10c26bcd015).

## Findings and scope

Q2 issue #105 records a real WSL PermissionError resolving "python" in the adapter fixture and a 240.004s timeout in the first actual Bubblewrap test. The former is a fixture portability error: use sys.executable, not a global alias. The actual py_compile and local bundle publication/readback assertions remain unchanged.

A second, concrete POSIX cleanup defect was reproduced against the exact base adapter, without claiming it is the WSL failure's root cause. When the synthetic launcher exited and a benign child retained stdout, the host reader was blocked in BufferedReader.readline (base line 226); the main thread blocked closing stdout (base line 328). The execution deadline did not bound this close. The synthetic child was allowed to finish or explicitly released by the fixture. The reproduction was in an external isolated user/net/PID namespace, with the **inner launcher substituted**, not actual Bubblewrap.

Correction limited to the reader/cleanup portion of nexus_opencode_project.execute: nonblocking fd read with bounded select, existing line/queue limits and JSON protocol; reader thread joined with bounded waits before close; initial send included in the existing cleanup finally. If actual EOF/cleanup is not confirmed, return UNCERTAIN/UNKNOWN/PROCESS_CLEANUP_UNVERIFIED, fallback_safe=False. Do not equate return of the launcher with proof of descendant termination; a retained pipe now produces an explicit uncertainty rather than unbounded close. No new retry, route, or policy. Existing namespace command and its flags, mount/credential boundary, PID isolation, STOP kill behavior, journal, M155 policy/account/free-only/ledger, worker and publisher are unchanged.

The actual namespace suite now runs a bounded 8s probe using the **same** real Bubblewrap flags/mounts, with only a synthetic diagnostic payload. A failed/unsupported probe fails with explicit reason and captured stderr; not skipped on an installed but failing bwrap. The actual CLI edit/relay/Git test and child STOP test remain real namespace tests. Diagnostic-only capture logs stage changes, launcher PID/returncode, bounded stderr and faulthandler stacks every 15s when stuck. The cancellation test additionally waits for actual CLI-output evidence persisted through the existing Attempt sink, checks retained workspace/attempt identity, evidence hash, unchanged remote ref, reaped launcher, and no delayed child marker. This directly exercises the partial journal sink, not the full runtime restart path. The probe and monitor do not loosen isolation, add networking or use real providers.

## Observed local results (exact reconstructed sources)

Linux 6.18.64 x86_64; Python 3.13.5; Git 2.47.3; /usr/bin/bwrap missing.
The tracked source files were reconstructed from connector text and Git blob hashes checked. All test runs below used disposable local repos and an external isolated user/net/PID namespace (unshare --user --map-root-user --net --pid --fork --kill-child), clean synthetic HOME/TMPDIR and file-only Git. No network, install, actual provider or production credentials.

- Exact base adapter and publisher, only interpreter substitution in the fixture: 7/7 adapter tests PASS, 3.493s, exit 0.
- Controlled retained-pipe reproduction on exact base: faulthandler at 2s reported reader line 226 and execute line 328 (stdout.close). Child slept 6s; request deadline 1s; elapsed 7.375s, CANCELLED/UNKNOWN/STOP_OR_DEADLINE. Diagnostic process exit 0 (observation, not a PASS).
- Same reproduction with corrected reader: elapsed 1.806s, UNCERTAIN/UNKNOWN/PROCESS_CLEANUP_UNVERIFIED; diagnostic exit 0. No claim that a child whose launcher already exited was killed. The bounded outer fixture namespace is discarded.
- New committed regression test against exact original adapter: FAIL, 13.723s, exit 1, assertion "cleanup waited for the retained writer". This establishes that the test detects the defect, rather than only testing the patched implementation.
- Corrected sources, final combined targeted invocation: python -B -X utf8 -m unittest -v test_m147_project_adapter test_m147_namespace (inside external namespace). Observed:
  ```text
  test_cancel_after_launch ... ok
  test_no_namespace_does_not_launch ... ok
  test_postlaunch_unknown_never_falls_back ... ok
  test_protocol_fake_process ... ok
  test_retained_writer_does_not_block_cleanup ... ok
  test_scope_and_integrity ... ok
  test_scoped_bundle_push_and_readback ... ok
  test_stop_preflight ... ok
  test_stop_preserves_partial_journal_and_stops_child ... ok
  test_actual_namespace_fake_cli ... skipped 'NOT_RUN: bubblewrap unavailable'
  test_cancel_namespace_child ... skipped 'NOT_RUN: bubblewrap unavailable'
  Ran 11 tests in 10.146s
  OK (skipped=2)
  EXIT:0
  ```
  9 PASS (7 original + 2 new focused regressions), 2 NOT_RUN, no observed failure on corrected code. Active synthetic child cancellation prevented its delayed marker and retained actual journal bytes/hash, with remote ref unchanged and duplicate journal claim denied. This is **not** actual inner namespace qualification. py_compile of the three changed Python files passed.

Exact exercised source/test blobs:
| File under nexus | SHA |
|---|---|
| nexus_opencode_project.py | 283733d8840a5d76b183ed3a60710e4943cc8dee |
| test_m147_project_adapter.py | 00d6f3f9d068f2abd9a6093c3c07ca305cf7c29a |
| test_m147_namespace.py | a494a45ecc6a0787016c43211ef2c55696e9f533 |
| nexus_opencode_local_publish.py | 771dd0a939c8b69c1adcb746eedb592616afafd2 |
| nexus_opencode_attempt.py | bf9262630ee29ba62160746aedd7bd3f9c7941de |
| nexus_redaction.py | d68a08859ea6bf812073ae7a098bd856be46c1ae |

Actual namespace fixture bodies did not execute locally; syntax/import/skip only. No full Q2 rerun, no M155 regression rerun (outside focused scope); Project Control integrates and qualifies after audit disposition. Historical M155 combined-suite wait and Q2's actual WSL timeout remain distinct; neither is established to be the retained-pipe defect.

## Exact targeted WSL rerun (only after Project Control authorizes)

Use the trusted WSL checkout of the exact delivered candidate or exact integrated successor. Set EXPECTED to the authorized full SHA from Project Control, not a moving branch. This runs the two failed suites only, using the existing qualify_rc3.run_group and the same external namespace flags/clean environment as Q2. It archives the pinned tracked source, never runs the dirty checkout or production profile. The timeout remains a failure, and missing Bubblewrap is NOT_RUN (the existing runner rejects skips). Evidence is retained outside the disposable snapshot. No installation, no network outside loopback, no provider calls. If the outer unshare command fails, keep launcher.log and do not retry without isolation.

```bash
# From the authorized checkout in WSL; set exact expected commit:
EXPECTED=REPLACE_WITH_AUTHORIZED_FULL_SHA
(
set -eu
root="$(git rev-parse --show-toplevel)"
test "$(git -C "$root" rev-parse HEAD)" = "$EXPECTED"
PY="$(python3 -c 'import sys; print(sys.executable)')"
out="$(mktemp -d "$HOME/nexus-q2-m158-XXXXXX")"
work="$(mktemp -d)"
trap 'rm -rf -- "$work"' EXIT
mkdir "$work/snapshot" "$work/home" "$work/tmp"
git -C "$root" archive --format=tar -o "$work/source.tar" "$EXPECTED"
"$PY" -c 'import sys,tarfile; t=tarfile.open(sys.argv[1]); t.extractall(sys.argv[2],filter="data"); t.close()' "$work/source.tar" "$work/snapshot"
cd "$work/snapshot/nexus"
echo "Evidence: $out"
set +e
timeout --kill-after=10s 270s unshare --user --map-root-user --net --pid --fork --kill-child \
  env -i PATH="$PATH" HOME="$work/home" USER=fixture LOGNAME=fixture \
  XDG_CONFIG_HOME="$work/home/config" XDG_DATA_HOME="$work/home/data" \
  XDG_CACHE_HOME="$work/home/cache" XDG_STATE_HOME="$work/home/state" \
  TMPDIR="$work/tmp" LANG=C.UTF-8 LC_ALL=C.UTF-8 PYTHONUTF8=1 \
  PYTHONDONTWRITEBYTECODE=1 PYTHONNOUSERSITE=1 QT_QPA_PLATFORM=offscreen \
  GIT_CONFIG_NOSYSTEM=1 GIT_CONFIG_GLOBAL=/dev/null GIT_ALLOW_PROTOCOL=file GIT_TERMINAL_PROMPT=0 \
  "$PY" -B -X utf8 -c '
import json,sys,subprocess,platform
from pathlib import Path
from qualify_rc3 import run_group,write_summary
out=Path(sys.argv[1])
links=json.loads(subprocess.check_output(["ip","-j","link","show"],timeout=10))
if {link["ifname"] for link in links}!={"lo"}:
    raise RuntimeError("Offline network namespace not isolated")
subprocess.run(["ip","link","set","lo","up"],check=True,timeout=10)
summary={"commit":sys.argv[2],"status":"RUNNING","python":sys.version,
         "platform":platform.platform(),"network":"isolated loopback only","groups":[]}
write_summary(out,summary)
for name in ("test_m147_project_adapter","test_m147_namespace"):
    summary["groups"].append(run_group(name,[sys.executable,"-B","-X","utf8","-m","unittest","-v",name],
                                       Path.cwd(),out,120,"python"))
    write_summary(out,summary)
summary["status"]="PASS" if all(g["status"]=="PASS" for g in summary["groups"]) else "FAIL"
write_summary(out,summary)
raise SystemExit(0 if summary["status"]=="PASS" else 1)
' "$out" "$EXPECTED" > "$out/launcher.log" 2>&1
rc=$?
printf '%s\n' "$rc" > "$out/launcher-exit.txt"
cat "$out/launcher.log"
echo "Evidence: $out; exit=$rc"
exit "$rc"
)
```

Required targeted gate: 9/9 adapter + 2/2 real namespace tests, no skipped/timeout, both suite exits 0. A probe failure identifies nested namespace/mount startup; if probe passes but actual execution fails, compare last stage, synthetic relay observation, launcher returncode, stderr and stack dump. In cancellation, inspect journal marker/hash and delayed child check. Retain summary.json, both suite logs and launcher log/exit for Project Control. A nonzero exit, cleanup uncertainty, or missing proof is not PASS. Do not enlarge deadlines or weaken isolation to obtain a passing result.

No main merge, CI dispatch, installation, release, real provider or activation.
