# Q3 fixed Docker qualification — Worker 2

**FAIL · 9/10 checks · probe exit 1 · production_lab_ready=false.** One authorized invocation ran against candidate `97103b5702f2203b635df2f0ce51d20e40705be1` on 2026-12-07. The failed check was `no_nonloopback_interface`.

## Preflight

Docker Engine 29.10.1 was reachable at the approved local Docker Desktop Linux endpoint. Desktop version 4.101.0 was verified. The canonical executable SHA-256 matched `41fe25a6707bb5e1c0ce19315cd7c9ada6e3cafd8db135f9d283d4888dcb58d5`. The client was invoked with a fresh Docker configuration, restricted environment and synthetic profile.

The local tag `nazera-lab:0.5-locked-candidate` resolved to the approved image `sha256:3f837c7541aca9bb59808d9b48a81f1126614c984a6fde305c285fc441f966aa`. Inspect confirmed linux/amd64, user 65534:65534, entrypoint `["python","-I","/opt/studio/runner.py"]` and null Cmd and image-declared Volumes. The image ID matched the recorded locked candidate build and dependency verification in [VALIDATION.md](../../../VALIDATION.md). That record reports the base digest. Independent verification of the reported SLSA attestation remains outside this result.

## Probe and independent observations

| Check | Result |
| --- | --- |
| Non-root user, socket absent, host sentinel absent, synthetic input correct | 4 PASS |
| Root, runtime input and runner read-only | 3 PASS |
| Host sentinel unchanged, containers removed | 2 PASS |
| No non-loopback interface | FAIL |

Docker Inspect recorded `NetworkMode=none` for both containers. The guest interface assertion returned false. The probe records neither the interface names nor a connectivity check, so the cause and any external reachability are unverified. Network isolation did not meet the Q3 acceptance criterion.

Independent inspection of the runtime container confirmed non-root UID/GID, read-only root, no privileged mode, all capabilities dropped, no-new-privileges, 1 GiB memory and memory-plus-swap ceiling, one CPU and 64 PIDs. The only recorded mount was the synthetic Docker volume at `/input`, read-only in the runtime and writable in the staging container. The staging container had no explicit memory, CPU or PID limit and no no-new-privileges setting. No personal bind mount was observed. After the probe, exact-object inspections confirmed both containers and the shared anonymous volume were absent. This is cleanup evidence for the observed invocation.

No retry was made. Neither Q2 nor production Python Lab activation occurred. The candidate worktree remained clean. Raw evidence is retained locally.

| Evidence | SHA-256 |
| --- | --- |
| Recorded preflight | `4171454af9d4a5e1e0b821be16debe2c7ea8d295260b88ba0fcd856f2dc3a6f3` |
| Probe stdout | `c2c2a98b43f3893c58a879ee6150af7d2528e224233f38ef37635d05a1d4d33c` |
| Independent observer | `dea1bee828629846f36483d1c82dc3ba9455d0382c6e8ca58715028059f606b1` |
