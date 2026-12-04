# v0.12.4 — isolated local qualification handoff

**Status: NOT executed on target PC. Restricted audit candidate only.** Project Control authorizes local qualification separately. No merge/release, no rebrand, no Learning integration, no actual inference or provider calls, no installs/pulls/builds, no access to the permanent profile or uncommitted work. Worker GPT II prepared code; Codex Workers execute and report only. Do not turn a blocked capability on. Independent auditor should assess evidence and mutation/positive controls, not trust this document as acceptance.

## Immutable code target

`97103b5702f2203b635df2f0ce51d20e40705be1` — proposed code target on PR #14, subject to successful CI on this SHA and separate Project Control authorization. The documentation-only descendant does not alter runtime code; verify exact code SHA before executing. If the branch advances, stop and obtain the new pinned target; never silently test latest.

## Worker 1 — native Windows and offline

CMD, run in a fresh terminal. Do not run these commands against the active app or data folder. Review Git state first; create only a new detached worktree and a new synthetic profile.

```bat
cd /d "%USERPROFILE%\Desktop\NAZERA"
git status --short
git fetch origin feature/infrastructure-hardening-v0.12.4
set "QA_ROOT=%TEMP%\nazera-qa-%RANDOM%-%RANDOM%"
mkdir "%QA_ROOT%"
git worktree add --detach "%QA_ROOT%\code" 97103b5702f2203b635df2f0ce51d20e40705be1
cd /d "%QA_ROOT%\code"
git rev-parse HEAD
set "RSA_DATA=%QA_ROOT%\profile"
set "LOCALAPPDATA=%QA_ROOT%\appdata"
mkdir "%RSA_DATA%"
mkdir "%LOCALAPPDATA%"
for %K in (GEMINI_API_KEY GOOGLE_API_KEY GROQ_API_KEY NVIDIA_API_KEY NVIDIA_NIM_API_KEY OPENROUTER_API_KEY COHERE_API_KEY CLOUDFLARE_API_TOKEN OPENAI_API_KEY ANTHROPIC_API_KEY HF_TOKEN GITHUB_TOKEN) do set "%K="
py -3 -B -X utf8 ci_check.py
```

Record Windows/Python versions, exit codes, tests/skips, selftest count, Git SHA. Run `py -3 -B -X utf8 engineering_selftest.py` for detection only, then approve only known locally installed binaries after independently confirming vendor, version, canonical path and SHA-256 (e.g. `certutil -hashfile "ABSOLUTE_EXE_PATH" SHA256`). Never copy the persistent registry or approve all discovered executables automatically. If binaries cannot be verified, report BLOCKED. Create a synthetic `%RSA_DATA%\approved-executables.json` with this schema (replace all placeholders; one record per verified tool, including ngspice for agent test):

```json
{"schema":1,"executables":{"ngspice":{"path":"C:\\verified\\ngspice.exe","sha256":"REPLACE_WITH_64_HEX_SHA256","version":"verified-version","templates":["rc_charge"],"profile":"trusted-native","status":"approved","approved_at":"2026-12-05T00:00:00+02:00"}}}
```

Approve only these template/tool combinations: cad_box/freecad; mesh_rectangle/gmsh; axial_bar/calculix; bar_mesh_fem/gmsh+calculix; rc_charge/ngspice; first_order_decay/openmodelica; volume_integral/paraview. Replace approval time with actual UTC/offset timestamp. Run only the approved subset, for a full approved set:

```bat
py -3 -B -X utf8 engineering_selftest.py --execute --models cad_box mesh_rectangle axial_bar bar_mesh_fem rc_charge first_order_decay volume_integral --agent --keep
```

Expected: verified template metrics and artifact manifest, successful RC autonomous journal with zero inference, no surviving child processes. `--keep` writes only to the explicit synthetic profile. Report exact metrics and actual runtime; a missing binary or failed check is BLOCKED/FAIL, not PASS. OpenFOAM and POSIX native launches must remain denied. Use existing synthetic Job Object descendant and revocation tests; independently verify process cleanup on target. No arbitrary generated shell or host code. Keep logs local, sanitize any handoff. Do not remove worktrees or change main without authorization.

## Worker 2 — fixed Docker qualification and HTTP review

Use a distinct fresh detached worktree and RSA_DATA as above. Run offline CI before local probe. Inventory Docker executable, canonical path, hash, local daemon context and approved immutable Linux image from existing installation. No pull, build, install or retag. Explicit approval must precede invocation; use actual values, not placeholders:

```bat
where docker
docker context inspect --format "{{.Endpoints.docker.Host}}"
docker image ls --no-trunc
certutil -hashfile "ABSOLUTE_DOCKER_EXE_PATH" SHA256
py -3 -B -X utf8 hardening_docker_selftest.py --docker-exe "ABSOLUTE_DOCKER_EXE_PATH" --docker-sha256 APPROVED_64_HEX_SHA256 --image-id sha256:APPROVED_64_HEX_IMAGE_ID --host "APPROVED_LOCAL_DAEMON_URI"
```

The script sets a new temporary profile before importing app code. Only a fixed synthetic program runs, with no arbitrary candidate, network, host mounts or AI. Expected PASS with ten checks, exact image/executable identity, cleanup receipt and production_lab_ready=false. The probe checks non-root, socket/path visibility, read-only input/root/runner, no non-loopback interface, synthetic input, sentinel unchanged and named containers absent. A host path not visible by name is not proof of isolation; independently inspect mounts/network/security options and daemon/volume cleanup. Anonymous volume cleanup, crash-window recovery, malicious evaluator tampering and full runtime isolation remain unqualified; do not activate Python Lab. If image missing, return BLOCKED. If cleanup is uncertain, report exact synthetic container names to operator and stop; do not delete unrelated resources.

Use Worker 2's already prepared independent qualification harness (15/15 synthetic assertions reported by Project Control; not a new-code qualification), without modifying product or duplicating harness development. Record harness revision and actual candidate SHA. Re-run only authorized tests against this code target.

Additional targeted offline commands (fresh synthetic profile; no real providers):

```bat
for %T in (test_profile_ownership test_security_state_recovery test_external_crash test_safe_artifacts test_secret_persistence test_execution_dispatch test_secure_http test_http) do py -3 -B -X utf8 -m unittest discover -s tests -p "%T.py" -v
```

Record each exit status separately; a later successful command does not erase an earlier failure. Use a disposable synthetic workspace for destructive recovery fixtures. If a synthetic stop marker is present, do not delete it to resume; make a separate clean synthetic profile. On an explicitly authorized running synthetic server, from a separate CMD with the same QA_ROOT and code path:

```bat
py -3 -B -X utf8 stop_signal.py --workspace "%QA_ROOT%\profile"
```

Use the actual canonical workspace returned by the owning app (for the explicit RSA_DATA above it equals the profile). Expected: stop marker persists, new authorized effects denied and owning host performs cleanup. Verify receipt, pending/uncertain state, descendants and timing; the CLI message alone is not proof of cleanup. Do not use this command on the personal profile. Test saturation before invoking; separate watchdog is not an HTTP endpoint. Native stop tests use Worker 1's separate profile.

Review HTTP token/origin, valid text download and known-secret refusal; opaque export remains blocked. Confirm worker ceiling/503 on Windows, no model dependence for stop. Use isolated synthetic data only. Ctrl+C latches stop; do not reset persistent profile.

## Independent audit checklist

- ST-39: real export boundaries, positive export, exact known synthetic secret in prompt/body/error/CLI outputs and supported encodings, scanner-failure deny. Audit other write paths and opaque withholding.
- ST-41: actual adapter with synthetic timeout, persisted quota row and receipt, restart/replay denial, deterministic last-call concurrency; inject failure between provider reserve and receipt and between receipt and first send. No live calls. Distinct DBs imply conservative retention, not exact reconciliation. Keep studio.sqlite, quota.sqlite, providers/providers.sqlite (actual storage path), their corresponding .nazera-*-state.json anchors, stop marker and relevant journal/manifest files together in stopped-profile backups. In synthetic test copies only, exercise mismatched anchor/DB restores; expect deny, no automatic reinitialization. Five subprocess crash windows are covered by test_external_crash.py; extend independently to other adapters and partial commits. Do not infer proof of exact remote consumption.
- ST-44: deterministic revoke/stop before send and after reservation, tracked launch, real target job cleanup and UI/CLI stop without model. Record possibly delivered remote effects as uncertain.
- HARD-07/ST-40: trusted evaluator outside candidate, no production candidate capability; adversarial proof of protected evaluator/policy/DB is still pending. No lesson promotion. ST-33 deferred to actual v0.13.0 integration.
- ST-38: synthetic backup/restore of ledger and cursor plus related provider databases; check integrity, unchanged identifiers and no replay. Full multi-DB restore rehearsal outstanding. No production recovery, migration, reset or rollback is authorized.
- Verify unchanged ExperienceReader 1.0 projection and source files against main, not only unit fixtures. Review all P0/P1 in [matrix](infrastructure-compliance-v0.12.4.md). Mutation tests and positive controls on the exact SHA; no fabricated pass.

Deliver one report with SHA, commands, environment (no secrets), test identity, observations, exit status, PASS/FAIL/BLOCKED/SKIP, cleanup verification, open defects and reproduction. No implementation delegation or fixes by Codex. Project Control decides whether to rework or qualify after independent audit.

## Qualification boundary

Code target `97103b5702f2203b635df2f0ce51d20e40705be1` — [CI PR 47448701713](https://github.com/IoanNatanael/nazera/actions/runs/47448701713); All five PR jobs verified PASS on this exact code SHA. The documentation-only descendant is not a new code target.

Do not start integral qualification before separate Project Control authorization. Independently run LEASE-01–11 and RACE-01–13, with positive controls, at least 100 relevant offline concurrency repetitions and separately authorized mutation testing. Do not commit mutant code. AUD-I-09/10 and ST-40 remain blocked before activation. Incomplete native logs are deliberately withheld; use fixed diagnostic codes. Do not bypass missing artifact receipts for legacy tasks.
