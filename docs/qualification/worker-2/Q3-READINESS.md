# Q3 readiness — historical preflight

The later authorized invocation is recorded in [Q3-RESULT.md](Q3-RESULT.md). The readiness checks below describe the earlier stage.

Candidate `97103b5702f2203b635df2f0ce51d20e40705be1`. **Q3 BLOCKED.** The Docker client returned version 29.10.1. Its binary was signed by Docker Inc with valid Authenticode and the resolved path contained no reparse points. Binary SHA-256 `41fe25a6707bb5e1c0ce19315cd7c9ada6e3cafd8db135f9d283d4888dcb58d5`.

The selected Docker Desktop Linux endpoint and the default local endpoint returned a missing named pipe. Server identity, presence and provenance of the existing candidate image, and its actual configuration remain unverified. The source declares a lab image tag and a mutable base tag. Local tags and the Dockerfile alone cannot establish provenance of an installed image. [Docker image inspection](https://docs.docker.com/reference/cli/docker/image/inspect/) · [Docker image digests](https://docs.docker.com/dhi/explore/security-concepts/digests/)

Static review of the pinned probe and lab code found an explicit local-daemon allowlist, immutable image reference, no pull, network disabled, non-root execution, a read-only runtime root, dropped capabilities, and Docker-managed synthetic input staging. Runtime verification still needs the actual image entrypoint, architecture, declared volumes, mounts, isolation, resource limits and cleanup. Production Python Lab remains disabled.

## Proposed authorization

Authorize one invocation of the pinned `hardening_docker_selftest.py` by Worker 2 for the SHA above, using a fresh synthetic profile, after Project Control records and approves all four exact parameters:

| Parameter | Required value |
| --- | --- |
| `--docker-exe` | Verified canonical local client path, retained locally |
| `--docker-sha256` | Exact executable digest above, recalculated immediately before a future run |
| `--host` | Exact approved local Linux daemon endpoint, with successful read-only server identity check |
| `--image-id` | Full local immutable Linux image ID with approved provenance, configuration and platform |

The image field is unresolved. Before approval, match the ID and any available repository digest against the trusted build or distribution receipt. Inspect selected image configuration without exporting environment values. Require an isolated execution profile with synthetic inputs, no personal bind mounts or socket exposure, and the expected network, privilege and resource controls. Verify only the probe's identified resources during cleanup. Record the probe and teardown receipts separately. Stop on any mismatch or uncertain cleanup. Pull, build, retag, global cleanup, other images, Q2, production activation and any NVIDIA operation are outside the proposed authorization.

The post-Q1 readiness check found Docker Desktop inactive. The existing Q3 inventory blocker remains open. No container or fixed probe was started.
