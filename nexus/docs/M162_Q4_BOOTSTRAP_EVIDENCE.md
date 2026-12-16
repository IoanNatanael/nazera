# M162 — Q4 focused OpenCode bootstrap / host shutdown correction

**Disposition: PARTIAL; both defects reproduced and corrected in focused local fixtures, actual WSL qualification pending.** No new execution or replay of Q4-LOCAL-001.

Base: ef78b782c713a93e454047e3552d53475fcfd5bd (tree fb44b8ca64277e103e2d6db9a97ed58cc60ab593).
Code/test commit: b682f83579121e45840dae3408135595111c41d5 (tree cc5fafad9c2c3192b4de15bf273c491b8fbf75fc).
Mandate #109 and SECURITY #103 comment 7764524145 are the authoritative Q4 evidence. Actual OpenCode 2.5.1 --version in the existing namespace created /tmp/.config/opencode before worker line 129; mkdir without exist_ok raised FileExistsError. Actual Python 3.14 host emitted BLOCKED/NONE INVALID_ATTEMPT JSON but then aborted exit -6 with _enter_buffered_busy on BufferedReader stdin while the parent kept the pipe open. Original attempt remains UNCERTAIN/UNKNOWN, no replay, no provider calls or quota reservations in these probes.

## Minimal changes

- Worker: write_config(home,cfg) accepts the already-created real ephemeral directory, checks both .config and opencode path types and rejects symlinks/nonregular config targets. Atomically replace a regular config file from a same-directory temporary file (avoid following/truncating existing links); temporary file is cleaned. Scope remains the existing /tmp/.config/opencode inside Bubblewrap. No permission, mount, model or relay changes. No trust in arbitrary config contents left by --version.
- Host POSIX/WSL entry: read exactly one newline-delimited job from a nonblocking raw stdin fd, preserving the existing 500000-byte frame cap. Initial frame must arrive within 20s; malformed/partial/no frame is rejected. Extra bytes revoke an execution attempt instead of becoming another job. The existing watcher uses raw fd/select with 100ms polling, cancels on EOF/extra bytes/read error, and is signaled and joined for up to 1s before emitting the final JSON. No BufferedReader operation by a daemon thread at interpreter shutdown, no os._exit. Failure to stop watcher yields nonzero exit rather than unverified success. The parent still holds its pipe open throughout valid execution; recovery remains read-only. No change to _wsl parent transport, STOP/PAUSE/deadline/attempt fences or runtime routing. Native Windows does not invoke this POSIX entry directly (existing Windows parent uses WSL); explicit POSIX guard is intentional.
- Tests: new test_m162_bootstrap (5 tests), registered in existing qualify_rc3; both existing real Bubblewrap synthetic CLI fixtures now create the config directory on --version to exercise collision in the full namespace protocol. Existing assertions retained. Operator-only --real-cli diagnostic uses the exact current worker startup prefix with existing _command flags and disposable Git fixture, stops before relay thread, baseline or agent invocation. Captures bounded output; never exports raw stderr.

## Actual local evidence, limitations

Linux x86_64, Python 3.13.5. No /usr/bin/bwrap, no Python 3.14/actual OpenCode/WSL. Direct Git access failed DNS; used GitHub connector, reconstructed only exact exercised sections locally, not full module dependency graph. Test file bytes are identical to the published blob. Host fixture includes the exact host entry, execute_host (only invalid-attempt path reached), HostBlocked/blocked and Result/ID definitions; imports outside this scope were not reconstructed. EOF and open-pipe valid-execution tests substitute a synthetic execute_host callback. Worker fixture includes the exact write_config helper and required stdlib imports; CLI version filesystem effect is an actual synthetic Python subprocess. No assertion of full runtime or full namespace PASS.

Base reproduction, using original two worker config lines and exact original host entry/invalid-attempt code:
```text
test_version_created_directory ... ERROR (FileExistsError [Errno 17])
test_invalid_attempt_with_open_stdin ... FAIL (-6 != 0)
Ran 2 tests in 2.489s
FAILED (failures=1, errors=1)
EXIT:1
```
Independent subprocess observation with stdin kept open until exit:
```text
base exit -6 elapsed 1.784 stdin_open True result INVALID_ATTEMPT fatal True
candidate exit 0 elapsed 0.768 stdin_open True result INVALID_ATTEMPT fatal False
```
The fatal marker was _enter_buffered_busy. Local CPython 3.13.5 also reproduced the observed Q4 shutdown defect; this is not a claim of Python 3.14 qualification.

Corrected focused source-excerpt invocation: python -B -m unittest -v test_m162_bootstrap
```text
test_reject_links_and_wrong_types ... ok
test_version_created_directory ... ok
test_eof_cancels_active_synthetic_execution ... ok
test_invalid_attempt_with_open_stdin ... ok
test_open_pipe_and_extra_bytes ... ok
Ran 5 tests in 4.313s
OK
EXIT:0
```
Actual subprocess tests, including open stdin held through child exit, EOF while callback active, extra bytes cancellation; correct typed result, exit 0, no fatal marker. No production config read, credentials, provider or real ledger mutation. Test file py_compile PASS; source excerpts imported/executed. Whole host/worker files and dependency closure not executed locally. New suite against actual full files, actual Bubblewrap (including both enhanced fixtures), actual OpenCode 2.5.1 startup, Python 3.14, M151/M153/M155 host regressions and full Q2: NOT_RUN here.

Git blob hashes of exact exercised *sections* (hash-object of the substring, not full tracked file; connector bytes compared to local bytes):
| Section | SHA |
|---|---|
| write_config through before main | c0bb7786331063ca5361b2dcdf05979385a5a6d0 |
| new host entry from _read_host_job through EOF | 0d1db8d0b26226a5f282b1d19bacce17a7c80039 |
| unchanged execute_host | 4f7be61f2fe1943559453c690171196264e645c7 |
| original host main through EOF | db739eb3b6632376570508804f0568db1013440c |
| HostBlocked + blocked | c82a09970e94ae505d336a6d9e5c399163a3be21 |
| Result class body | c17743f9b798654a3ef0245021ff5742fa91cbed |
| full test_m162_bootstrap.py | b8b35bf0bfd38423a7618ea095079835aa17c590 |

## Practical qualification on operator WSL (after Project Control authorizes exact candidate)

Use existing trusted deployment and installed OpenCode 2.5.1. From WSL in the authorized Git checkout, set EXPECTED to full SHA supplied by Project Control and CLI to the actual trusted installed executable, not a model workspace. Verify Python 3.14 and use exact archived tracked files. No provider/credentials or original workspace used. Existing outer namespace isolation and qualify_rc3.run_group reused. Missing isolation/skip/nonzero/timeout fails qualification; do not retry without isolation. Evidence folder retained.

```bash
EXPECTED=REPLACE_WITH_AUTHORIZED_FULL_SHA
CLI=/absolute/path/to/approved/opencode
(
set -eu
root="$(git rev-parse --show-toplevel)"
test "$(git -C "$root" rev-parse HEAD)" = "$EXPECTED"
CLI="$(realpath -e "$CLI")"
test -x "$CLI"
PY=/usr/bin/python3
"$PY" -c 'import sys; assert sys.version_info[:2]==(3,14), sys.version'
out="$(mktemp -d "$HOME/nexus-q4-m162-XXXXXX")"
work="$(mktemp -d)"
trap 'rm -rf -- "$work"' EXIT
mkdir "$work/snapshot" "$work/home" "$work/tmp"
git -C "$root" archive "$EXPECTED" | tar -xf - -C "$work/snapshot"
cd "$work/snapshot/nexus"
echo "Evidence: $out"
set +e
timeout --kill-after=10s 660s unshare --user --map-root-user --net --pid --fork --kill-child \
 env -i PATH="$PATH" HOME="$work/home" USER=fixture LOGNAME=fixture \
 XDG_CONFIG_HOME="$work/home/config" XDG_DATA_HOME="$work/home/data" \
 XDG_CACHE_HOME="$work/home/cache" XDG_STATE_HOME="$work/home/state" TMPDIR="$work/tmp" \
 LANG=C.UTF-8 LC_ALL=C.UTF-8 PYTHONUTF8=1 PYTHONDONTWRITEBYTECODE=1 PYTHONNOUSERSITE=1 \
 GIT_CONFIG_NOSYSTEM=1 GIT_CONFIG_GLOBAL=/dev/null GIT_ALLOW_PROTOCOL=file GIT_TERMINAL_PROMPT=0 \
 "$PY" -B -X utf8 -c '
import json,sys,subprocess
from pathlib import Path
from qualify_rc3 import run_group,write_summary
out=Path(sys.argv[1])
links=json.loads(subprocess.check_output(["ip","-j","link","show"],timeout=10))
assert {link["ifname"] for link in links}=={"lo"}
subprocess.run(["ip","link","set","lo","up"],check=True,timeout=10)
summary={"commit":sys.argv[3],"python":sys.version,"status":"RUNNING","groups":[]}
write_summary(out,summary)
for name in ("test_m162_bootstrap","test_m147_namespace","test_m151_host","test_m153_host","test_m155_host"):
    rec=run_group(name,[sys.executable,"-B","-X","utf8","-m","unittest","-v",name],
                  Path.cwd(),out,120,"python")
    summary["groups"].append(rec)
    write_summary(out,summary)
    if rec["status"]!="PASS":
        summary["status"]="FAIL"; write_summary(out,summary); raise SystemExit(1)
log=out/"actual-opencode-startup.log"
with log.open("wb") as stream:
    p=subprocess.run([sys.executable,"-B","-X","utf8","-m","test_m162_bootstrap",
                      "--real-cli",sys.argv[2],"2.5.1"],stdout=stream,
                     stderr=subprocess.STDOUT,timeout=40)
try:
    proof=json.loads(log.read_text())
except (ValueError,OSError):
    proof={}
ok=p.returncode==0 and proof=={"startup":"PASS","version":"2.5.1","agent_invoked":False}
summary["actual_startup"]={"exit":p.returncode,"proof_verified":ok,"log":str(log)}
summary["status"]="PASS" if ok else "FAIL"
write_summary(out,summary)
print(summary["status"],flush=True)
raise SystemExit(0 if ok else 1)
' "$out" "$CLI" "$EXPECTED" > "$out/launcher.log" 2>&1
rc=$?
printf '%s\n' "$rc" > "$out/launcher-exit.txt"
cat "$out/launcher.log"
echo "Evidence: $out; exit=$rc"
exit "$rc"
)
```

Required: 5/5 focused full-file tests with clean exit, both real namespace tests pass (no skips), affected host regressions pass, actual startup JSON exactly {"startup":"PASS","version":"2.5.1","agent_invoked":false}, outer exit 0. Retain summary.json, suite logs, startup log and launcher exit/log. Timeout or failure remains FAIL, no replay. Only Project Control can authorize a new unique Q4 attempt after independent SECURITY review and operator qualification.

No changes to ledger/M159, Antigravity/M161, namespace flags, billing, provider, routing, Core, recovery or production PC. Quality workflow pushes only main/feature/**, candidate branch not matched; no CI dispatch, merge, release, install, live provider, paid calls or activation.
