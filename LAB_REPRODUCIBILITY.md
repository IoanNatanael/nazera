# Scientific lab reproduction

The existing nazera-lab:0.5 image is retained unchanged. Its dependencies were installed without exact pins. Do not rebuild it blindly; retain the image ID and existing validated environment until an alternative passes.

## Runtime image identity

Python Lab resolves the local image once per run and uses the resulting full image ID for input staging and execution. Inspect the approved image with `docker image inspect --format "{{.Id}}" nazera-lab:0.5`. To require that exact image across runs, set `NAZERA_LAB_IMAGE_ID` to the approved `sha256:` ID in the process environment before launching NAZERA. An unavailable or malformed ID stops the lab. With no override, each run resolves the locally installed default tag.

`execution.json` records the ID of the image used. Trust still depends on the image's provenance, dependencies and local Docker daemon. Use a separate environment for candidate validation so that a production ID override does not select the production image during a candidate probe.

## 1. Capture exact installed versions (local, no downloads or AI)

In CMD with Docker Desktop running:

```cmd
py -3 -B -X utf8 lab_reproducibility.py inventory
py -3 -B -X utf8 lab_reproducibility.py capture
docker image inspect python:3.12-slim --format "{{json .RepoDigests}}"
```

The first command prints only the local image ID, platform, Python version and normalized installed distribution names/versions. The second saves lab-lock.local.json (ignored by Git) and refuses to overwrite an existing lock. Review inventory before publishing only sanitized version pins. The third command may fail if the base tag is not present locally.

The digest of a locally tagged base image is not necessarily the digest originally used to build the production image. Select and verify an official Python base digest explicitly; do not invent one. If it is absent, any download must be explicitly approved. The maintainer reported the inventory on 2026-12-03: 23 distributions, CPython 3.12.16, Linux/amd64. The sanitized version reference is recorded in [lab/requirements.lock](lab/requirements.lock). It is not a verified wheel-hash lock or a production replacement. The local capture file and the verified base digest are still required before building; do not infer base provenance from the inventory.

## 2. Build an isolated candidate (explicit; may download wheels)

Replace the example digest below with an actual verified, locally available official Python digest. Do not run until the inventory and base have been reviewed.

```cmd
py -3 -B -X utf8 lab_reproducibility.py build --base python@sha256:REPLACE_WITH_VERIFIED_DIGEST --execute
```

The script generates requirements.lock from the captured versions, including transitive distributions, uses an isolated minimal build context, a separate Dockerfile, and a different tag (nazera-lab:0.5-locked-candidate). It requires matching Linux amd64 platform, Python patch version and package inventory, checks pip dependencies, and refuses an unpinned base or changed production baseline. No production retagging or automatic promotion. Docker build and package resolution may use the network; execution probes remain network-disabled.

A matching package list does not guarantee byte-for-byte identical binaries, source artifacts or numerical behavior. Hash-pinned wheels, explicit package-index provenance, base-layer provenance and SBOM are future improvements. A base mismatch or unavailable wheel is a failed reproduction, not permission to weaken the lock.

## 3. Test the candidate

```cmd
py -3 -B -X utf8 lab_reproducibility.py verify --execute
py -3 -B -X utf8 benchmark_selftest.py --execute --candidate
```

Verify checks versions. The second command runs the isolated NumPy/SciPy diagnostic and four deterministic benchmark controls against the candidate only. No AI or production data. Additional scientific workloads, platform checks and a reviewed decision are required before changing the default image. Do not delete the original image, change identity.LAB_IMAGE, or retag automatically.

See [VALIDATION.md](VALIDATION.md) for acceptance evidence.
