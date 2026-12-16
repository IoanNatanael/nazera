# M163 — focused Gemini HTTP diagnostic preservation

**PARTIAL — offline correction and focused evidence delivered; full host qualification and independent review pending.**

Base fd65dbff71e72b4e45fafd3013348dc5b9e7205f (tree 2c05bf15290c0aff6b153530a0ef0f315c7d40b2).
Code/test commit 5f9d8e1ddd2c89ef970089895bad4a3d16bbebf5 (tree 4493c0edec2cf3746705c6a488483244a41d16e3).

## Demonstrated evidence and scope

Issue #110 / #109 comment 7765090562: Q4-LOCAL-003 reached the actual provider relay after pinned source/blob verification and baseline exit 1. Calls=1 and native reservation delta=1; final BLOCKED/UNKNOWN/PROVIDER_HTTP; no successful inference or task completion demonstrated. The exact historical HTTP status and cause were lost. Do not infer a 400, 404, auth problem, quota exhaustion or API incompatibility from this result. The original attempt is held; never replay, refund or fall back on this evidence.

Reviewed official Gemini OpenAI compatibility and troubleshooting references solely for diagnostic categories:
- https://ai.google.dev/gemini-api/docs/openai
- https://ai.google.dev/gemini-api/docs/troubleshooting

The existing endpoint, request, model, credential header, SSE protocol and redirect policy are unchanged. No speculative API correction.

## Minimal implementation

The existing RelayFailure takes an optional diagnostic dictionary, default empty. The relay constructs it from the observed HTTP response code and a strictly fixed host vocabulary. No arbitrary provider string is copied. A typical **synthetic** result is:

```json
{
  "reason_code": "PROVIDER_HTTP",
  "effect": "UNKNOWN",
  "fallback_safe": false,
  "evidence": {
    "provider_error": {
      "phase": "GEMINI_HTTP_RESPONSE",
      "http_status": 400,
      "google_status": "INVALID_ARGUMENT"
    }
  }
}
```

Actual numeric HTTP code is authoritative. Optional google_status and google_reason are retained only from allowlisted exact enums in a safely parsed Google error object or single-element array; ErrorInfo reason requires recognized type and one unambiguous allowed reason. Numeric body-code mismatch, malformed/truncated/oversize/unknown fields are ignored. These are reported provider categories, not an independently proven diagnosis. No raw error body, arbitrary message, URL, header, credential, prompt or metadata exported. No status invented for transport errors or pre-send rejection. Non-200 direct response (without HTTPError) preserves numeric status only.

Diagnostic body cap 65536 bytes, existing 429 read size preserved. Optional non-429 body collection uses read1, checks cancellation/deadline and a one-second collection window between reads; a read can still take up to the existing socket timeout. Incomplete/oversized/unreadable optional body leaves status only. No provider/request/quota limit changed. For the previously unclassified unreadable 429 body, report PROVIDER_HTTP + 429 rather than lose the observed status to an untyped exception; no quota decision based on an unreadable body. Normal 429 daily-marker detection and Retry-After cooldown calculations, 401/402/403 auth cooldown, and single reservation are unchanged. A quota-write failure after HTTP response keeps QUOTA_UNAVAILABLE and the observed HTTP diagnostic. No retry/refund or new fallback grant.

Engineering adapter captures host-generated diagnostic at its existing relay boundary before cleanup, retains it in Result.evidence even if cleanup/STOP subsequently takes precedence, and does not change primary typed disposition. Text consumer uses the same optional field. Existing runtime merges result evidence, seals final.json, and _summary/recover preserve it unchanged. No event schema changes or extra journal; diagnostic is in sealed final result, not a worker-supplied event. Existing record_dispatch_result serializes redacted Result into normal report; no Core edits. Historical results without this field remain compatible. Recovery still validates exact identity and final seal, returns PARTIAL for UNKNOWN effects, never replays.

## Observed local test scope

Linux Python 3.13.5. Local source reconstruction via connector. Full exact relay, attempt journal, recovery, transport, redaction and final test file verified by Git blob hashes. Host text consumer, summary/config and Result/RelayFailure classes reconstructed as exact sections; other full host dependencies not reconstructed. All provider HTTP responses and quota operations mocked; no actual SQLite reservation is asserted by these local tests. A small import scaffold provides model names and raises if an unmocked native budget operation is attempted. Real filesystem journal/seal/recovery and actual redaction execute in the text test. No production config/credentials, network inference, real provider calls or paid calls.

```text
python -B -m unittest -v test_m163_provider_http.RelayHttpTests test_m163_provider_http.TextEvidenceTests
test_existing_auth_and_quota_semantics ... ok
test_invalid_or_oversized_body_and_unknown_enum ... ok
test_request_model_and_transient_errors ... ok
test_transport_error_has_no_invented_http_status ... ok
test_unreadable_body_and_quota_write_failure ... ok
test_text_consumer_sealed_recovery_and_redacted_report ... ok
Ran 6 tests in 0.080s
OK
EXIT:0
```

Tested 400,404,500,503; 401/402/403 and 429 daily vs rate limit, both mocked native and bridged operations; malformed UTF-8/JSON/deep nesting/oversize, wrong body status, arbitrary secret-bearing enums, unreadable body, quota-write failure, transport error. One mocked send/reservation, same specified cooldown/daily operations, no secret/header/URL export. Exact text consumer exercises real sealed final write, read-only recovery, duplicate no-send and corrupted final rejection with mock quota/HTTP and readiness. No claim of provider success.

The two additional full host composition tests (HostHttpTests.test_engineering_journal_and_recovery and test_text_journal_and_recovery) are authored, **NOT_RUN locally**; they use existing M151 fixture with actual disposable Git/SQLite, synthetic worker and HTTPError, validate one actual local reservation, final seal, recovered and duplicate result, redacted result, baseline evidence on engineering path and no CLI for text. Full engineering adapter execution/host dependency closure, actual WSL or provider, actual Core report transport are NOT_RUN. Core report retention verified by static inspection of existing serialization only.

| Exact full locally exercised file | Git blob SHA |
|---|---|
| nexus_opencode_gemini_relay.py | f2635dc2db2d54f780faa8a0bf29e97b43f3aadb |
| nexus_opencode_attempt.py | bf9262630ee29ba62160746aedd7bd3f9c7941de |
| nexus_opencode_recovery.py | ec8dfe3e56dc36c2020e269ee5944524958181c7 |
| nexus_provider_transport.py | e12e2e6f6815843b282aa8b48a6544285f08ca39 |
| nexus_redaction.py | d68a08859ea6bf812073ae7a098bd856be46c1ae |
| test_m163_provider_http.py | aa7f8d12a85450d648f47730fb49e4c69daa3f9d |

Exact exercised source sections (hash-object of substring, not full module):
- _execute_text to before execute_host: 1cf142565d4609df4aa3df382139fa44c0716cb5
- _summary to before ELIGIBLE_NO_EFFECT: 4acc6e579d242b8f93d91d5c0bd7f382085e4d1f
- _private_file/_json_file section: 2898f1513016075c00c399bed8296893295bed25
- Result class body: c17743f9b798654a3ef0245021ff5742fa91cbed
- RelayFailure class: 292461d71eed276d19f2c95ffac9449a3f228a89

## Targeted operator qualification (after Project Control authorizes exact candidate)

From trusted WSL checkout, with actual existing Python interpreter and exact authorized SHA. Run only the focused test suite in the existing offline user/net/PID namespace, clean synthetic profile and disposable tracked snapshot. No production ledger or credentials, no provider call. The tests patch the outbound HTTP opener and synthetic namespace launcher only within the test fixture, never alter operational isolation. Missing outer isolation or any skip/timeout/nonzero is a failure; do not retry without isolation. Existing qualify_rc3.run_group reused.

```bash
EXPECTED=REPLACE_WITH_AUTHORIZED_FULL_SHA
(
set -eu
root="$(git rev-parse --show-toplevel)"
test "$(git -C "$root" rev-parse HEAD)" = "$EXPECTED"
PY=/usr/bin/python3
out="$(mktemp -d "$HOME/nexus-q4-m163-XXXXXX")"
work="$(mktemp -d)"
trap 'rm -rf -- "$work"' EXIT
mkdir "$work/snapshot" "$work/home" "$work/tmp"
git -C "$root" archive "$EXPECTED" | tar -xf - -C "$work/snapshot"
cd "$work/snapshot/nexus"
set +e
timeout --kill-after=10s 150s unshare --user --map-root-user --net --pid --fork --kill-child \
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
name="test_m163_provider_http"
rec=run_group(name,[sys.executable,"-B","-X","utf8","-m","unittest","-v",name],
              Path.cwd(),out,120,"python")
ok=rec["status"]=="PASS" and rec["tests"]==8
write_summary(out,{"commit":sys.argv[2],"status":"PASS" if ok else "FAIL","groups":[rec]})
raise SystemExit(0 if ok else 1)
' "$out" "$EXPECTED" > "$out/launcher.log" 2>&1
rc=$?
printf '%s\n' "$rc" > "$out/launcher-exit.txt"
cat "$out/launcher.log"
echo "Evidence: $out; exit=$rc"
exit "$rc"
)
```

Required 8/8 PASS, 0 skipped, exit 0. Preserve summary, suite/launcher logs and commit. No full Q2 rerun. After independent SECURITY delta review and targeted PASS, only Project Control may authorize a new unique Q4 attempt. If provider rejects it, collect only sealed typed diagnostic; never replay Q4-LOCAL-003 or infer successful inference from a reservation.

No M161, Core, namespace, policy, budget or billing changes; no new infrastructure, installation, release, merge, CI dispatch or activation. Quality workflow branch push filters main/feature/**, authorized candidate not matched.
