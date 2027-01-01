# NAZERA

**Think. Build. Validate. Evolve.**  
*Born in Nazna. Built for discovery.*

NAZERA is a local-first, Windows-first autonomous engineering intelligence ecosystem. Its first agent, **NAZENT**, coordinates language models, numerical tools and scientific workflows with explicit permissions, budgets, persistent checkpoints and evidence.

> Experimental pre-alpha software under active development, not a certified engineering tool or a released installer. Historical stable reference: v0.12.4 Restricted; the v0.13.0 CLE reference was qualified for **OFF distribution only**. **Current direct startup is HOLD:** the available first-use paths below are offline previews and controlled fixtures, not a running NAZERA application. See [PROJECT_STATUS.md](PROJECT_STATUS.md), [draft release notes](docs/v0.13.0-release-notes.md) and [known limitations](KNOWN_ISSUES.md).

**Learning is OFF in the product.** OBSERVE, SHADOW and ACTIVE are not authorized. The integral Epistemic Integrity Gate is not accepted. The experimental harnesses are not production features. Do not configure a Learning envelope, adopt an experimental database, or bypass Restricted. Existing Q2/Q3, Python Lab and unqualified native/CLI capabilities remain restricted.

## Implementation scope

These are implemented or historical components, not a claim that the current candidate grants operational access.

- A serial autonomous agent loop: observe, decide, validate, reserve, execute, checkpoint and replan.
- Local/cloud model coordination adapters with explicit authorization and budget contracts. The current offline previews use synthetic inputs; no live inference, provider eligibility or cloud activation is established by opening them.
- Python scientific laboratory in Docker and native engineering adapters on the v0.12 release line; these are historical/implemented components, **not enabled or qualified for operational use in Restricted**.
- Integrated CLE host and evidence contracts with synthetic exact-use qualification; no normal execution consumes Learning data.
- Numerical and analytical checks, SHA-256 evidence manifests, separate diagnostics, review and reports. Hashes verify integrity, not scientific truth.
- Public engineering regression benchmark E01–E12; versioned results, separate delivery outcomes and approved profiles. Public reference answers are not a blind intelligence evaluation.

## Quick start — offline first use

**Choose an offline preview; do not start a local server.** Restricted, Free-only and Learning OFF remain in force.

### 1. Explore the visual preview (Windows or Linux)

- If you received the verified **offline operator dashboard ZIP**, extract it into a new local folder and open `index.html` in your browser. Keep the pages together. The dashboard shows synthetic projects, memory, diagnostic results, prepared Director context, budget and startup readiness. It does not save to a real project or call an AI.
- If you only have the verified source package, open the included [`docs/examples/nz604-demo-results-preview/index.html`](docs/examples/nz604-demo-results-preview/index.html) **from your extracted local folder**. This read-only page presents previously recorded example results, not a live dashboard.

To generate the interactive static dashboard ZIP from a trusted verified checkout on Linux/POSIX, use a non-root account and an existing CPython 3.12+ interpreter:

```sh
python3 -I -S -B tools/operator_rehearsal/operator_dashboard_index.py
```

Add `--memory-trial` to the same fixed command to execute the complete offline memory trial and include its actual outcome in the dashboard. Without that option the complete memory trial is explicitly NOT_RUN. The command prints the index/ZIP locations and digest after success; it does not open a browser. Copy the generated ZIP to the laptop, extract it, and open `index.html`. See the [offline dashboard instructions](docs/examples/OFFLINE-OPERATOR-DASHBOARD.md). Do not enter real project data into these synthetic previews.

### 2. Run the complete offline memory trial (Linux/POSIX)

From the root of the same verified checkout, as a non-root user with existing CPython 3.12+, Restricted policy and no `RSA_DATA` override:

```sh
python3 -I -S -B tools/operator_rehearsal/complete_memory_trial.py
```

Expected final marker: `PASS_COMPLETE_MEMORY_TRIAL | 4/4 | OPERATIONAL_AUTHORITY_FALSE | HOLD_CURRENT_START`. The command runs fixed isolated fixtures for project/file workflows, memory retrieval and hybrid context, explicit correction, pending memory proposals, and STOP/UNCERTAIN handling. It does not run a real model or use a real profile. A `HOLD_COMPLETE_MEMORY_TRIAL` result means the trial stopped; do not automatically replay it. See [complete memory trial](docs/examples/COMPLETE-MEMORY-TRIAL.md).

### 3. Check a Windows target without starting NAZERA

A verified source ZIP and manifest establish source-byte equality, not installation, Windows-native qualification or permission to operate. Linux [portable staging](docs/examples/PORTABLE-SOURCE-STAGING.md) is not a qualified Windows installer. Obtain the exact distribution and independently confirmed commit, tree and manifest SHA-256 from the distributor/coordinator; do not derive trust from the package itself.

If you received the separate [Windows read-only preflight bundle](docs/examples/WINDOWS-READ-ONLY-PREFLIGHT-BUNDLE.md), extract it into a new folder, away from any existing NAZERA profile. Use ordinary Windows CMD (not Administrator) and the absolute path of a trusted, already installed CPython 3.12–3.14 interpreter:

```cmd
C:\NZ-VERIFICARE\VERIFICA-NAZERA.cmd "C:\Python313\python.exe"
```

Replace both paths with your actual locations. The wrapper does not install Python. It reads the exact source inventory and observes Windows token/console, source-directory DACL and numeric TCP 8773 state; it does not bind or connect to a port, change settings, create a profile, launch NAZERA or start a browser. Expected exit **3** retains `HOLD_CURRENT_START` and `operational_authority=false`, even when the source matches. A positive read-only Windows result is not native startup qualification. The generic verifier and independent input requirements are documented in [Windows target preflight](docs/examples/INDEPENDENT-WINDOWS-TARGET-PREFLIGHT.md).

### Current startup status

`START.bat` invokes `app.py --check-ready-only`. It is only a check, **not an application launcher**: the current entry exits with `HOLD_CURRENT_START` (exit 3), without opening a service or accessing a profile. Do not expect a UI at `http://127.0.0.1:8773` after this check. Do not bypass the gate or activate providers, Learning, native/CLI capabilities or Docker/Python Lab. Do not run `SETUP_LAB.bat`, overwrite or reset existing data.

For the three real v1.0 acceptance projects, use the [operator project intake](docs/examples/REAL-PROJECT-INTAKE.md) locally first; existing examples are not real-project acceptance. Before real operation, independent qualification is still required for the exact source and native lifecycle, fresh private profile and locks, no-egress isolation and loopback, clean browser, pairing, persistent STOP and expiry, explicit live consent, and any model/provider authority. The historical v0.12.1 locked lab candidate is documented in [LAB_REPRODUCIBILITY.md](LAB_REPRODUCIBILITY.md); historical qualification does not authorize the current candidate.

## Verification

```cmd
py -3 -B -X utf8 ci_check.py
node --check static/ui.js
gitleaks git --redact --log-opts="--all" .
```

GitHub Actions runs offline checks on Windows and Linux with read-only permissions. Native solvers require their own local acceptance runs; CI is not evidence that these work on every computer. [VALIDATION.md](VALIDATION.md) records exact results and pending checks.

## Engineering templates

| Template | Instrument | Analytical check |
|---|---|---|
| cad_box | FreeCAD | Volume, area, validity, STEP/FCStd export |
| mesh_rectangle | Gmsh | Area, element count and geometry quality |
| axial_bar | CalculiX | Displacement and force balance |
| bar_mesh_fem | Gmsh → CalculiX | Two meshes, volume and displacement agreement |
| rc_charge | ngspice | Voltage at tau and 5 tau |
| first_order_decay | OpenModelica | Final value and trajectory error |
| volume_integral | ParaView | Volume and scalar integral |
| diffusion_1d | OpenFOAM | Steady one-dimensional scalar diffusion |

These are bounded parametric templates, not arbitrary CAD/FEM/CFD. Native executables are trusted programs, not a sandbox. See [ARCHITECTURE.md](ARCHITECTURE.md) and [SECURITY.md](SECURITY.md).

## Documentation

| Document | Purpose |
|---|---|
| [PROJECT_STATUS.md](PROJECT_STATUS.md) | Current checkpoint and handover |
| [VISION.md](VISION.md), [ROADMAP.md](ROADMAP.md) | Goals, planned releases, acceptance criteria |
| [ARCHITECTURE.md](ARCHITECTURE.md) | Execution, storage and module boundaries |
| [CHANGELOG.md](CHANGELOG.md), [history](docs/history/README-v0.12.0.md) | Release history and previous full README |
| [VALIDATION.md](VALIDATION.md), [KNOWN_ISSUES.md](KNOWN_ISSUES.md) | Evidence and limitations |
| [SECURITY.md](SECURITY.md) | Threat model and responsible reporting |
| [BENCHMARKS.md](BENCHMARKS.md) | Public regression and future private evaluations |
| [LAB_REPRODUCIBILITY.md](LAB_REPRODUCIBILITY.md) | Scientific image inventory and candidate builds |
| [AGENTS.md](AGENTS.md), [CONTRIBUTING.md](CONTRIBUTING.md), [CODEX_RUNBOOK.md](CODEX_RUNBOOK.md) | Contributor and agent instructions |

## License and contribution

The repository is publicly readable. No permissive open-source license has been selected; public visibility is not a grant of additional copyright permissions. Contributions should be discussed through issues or pull requests and reviewed before integration. Keep secrets, databases, private evaluation materials, personal information and raw results out of Git.
