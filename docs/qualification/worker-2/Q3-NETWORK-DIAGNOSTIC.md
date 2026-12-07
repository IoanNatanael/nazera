# Q3 network diagnostic — supplemental observation

**Diagnostic only · not a qualification pass.** The accepted fixed Q3 result remains **FAIL 9/10**, with `production_lab_ready=false`. This single synthetic diagnostic does not alter the acceptance criterion or validate the product candidate.

## Identity revalidation

On 2026-12-07, read-only checks against the approved local Docker Desktop Linux endpoint confirmed Engine 29.10.1 and the canonical Docker executable SHA-256 `41fe25a6707bb5e1c0ce19315cd7c9ada6e3cafd8db135f9d283d4888dcb58d5`. The immutable image ID remained `sha256:3f837c7541aca9bb59808d9b48a81f1126614c984a6fde305c285fc441f966aa`, with repo digest `nazera-lab@sha256:3f837c7541aca9bb59808d9b48a81f1126614c984a6fde305c285fc441f966aa`, platform linux/amd64, user `65534:65534`, and the previously approved image entrypoint. No pull, build, retag, or install occurred.

## One isolated diagnostic execution

A single temporary container ran only a fixed `python -I -c` program that read `socket.if_nameindex()`, `/sys/class/net`, `/proc/net/route`, and `/proc/net/ipv6_route`. The program made no network requests and opened no external connection.

Docker Inspect for the diagnostic container recorded:

- `NetworkMode=none`; no assigned IPv4/IPv6 address or gateway, and no attached network endpoint.
- Non-root user, read-only root filesystem, `CapDrop=ALL`, `no-new-privileges`, and no privileged mode.
- 1 GiB memory and memory-swap ceilings, one CPU, and 64 PIDs.
- No mounts, volumes, host paths, or Docker socket.

Python found loopback plus kernel virtual interface entries. The IPv4 route table contained only its header; the observed IPv6 route entries named loopback. Docker Inspect showed no external network attachment. The fixed selftest fails because its check requires the interface-name set to equal only `{'lo'}`; this diagnostic identifies the virtual interface entries that make that exact assertion false even while Inspect reports network mode `none`.

This observation does **not** test actual external reachability. It does not establish a pass for the prior network-isolation check, change the criterion, or qualify the candidate.

## Cleanup and disposition

The diagnostic exited 0. The named temporary container was removed successfully; a subsequent exact-name inspect returned absent. No volume was created. No other containers, images, networks, or global resources were cleaned or changed.

The original Q3 result remains unchanged: **FAIL 9/10; production lab not ready**. Q2 was not run and production Python Lab remains disabled.

Local evidence record: `qualification-w2/q3-network-diagnostic-97103b5/observations.json`, SHA-256 `9a9db23e2c7adf8089c97e58f3aced8cc7ec7b983c2ad68832840eb71d1390ca`. This is a transcribed observation record, not a byte-for-byte Docker API capture. Raw command results remain in the execution record; no raw host inventory is published.
