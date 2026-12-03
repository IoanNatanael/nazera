# NAZERA

**Think. Build. Validate. Evolve.**  
*Born in Nazna. Built for discovery.*

NAZERA is a local-first, Windows-first autonomous engineering intelligence ecosystem. Its first agent, **NAZENT**, coordinates language models, numerical tools and scientific workflows with explicit permissions, budgets, persistent checkpoints and evidence.

> Experimental pre-alpha software under active development. Not a certified engineering tool. The stable release is on main; see [PROJECT_STATUS.md](PROJECT_STATUS.md) for the actual release and candidate status.

## What it does

- A serial autonomous agent loop: observe, decide, validate, reserve, execute, checkpoint and replan.
- Ollama local coordinator; explicitly authorized free-tier cloud specialists. No inference simply by opening the UI.
- Python scientific laboratory in Docker; native engineering adapters for FreeCAD, Gmsh, CalculiX, OpenModelica, ngspice, OpenFOAM and ParaView on the v0.12 release line.
- Numerical and analytical checks, SHA-256 evidence manifests, separate diagnostics, review and reports. Hashes verify integrity, not scientific truth.
- Public engineering regression benchmark E01–E12; versioned results, separate delivery outcomes and approved profiles. Public reference answers are not a blind intelligence evaluation.

## Quick start — Windows CMD

Install a supported Python 3 interpreter (CI targets 3.12 and 3.14); Git and Node are needed for development checks. Docker Desktop in Linux container mode is optional until using the scientific laboratory; Ollama and native simulators are optional for their respective tasks.

```cmd
git clone https://github.com/IoanNatanael/nazera.git
cd nazera
START.bat
```

Open [http://127.0.0.1:8773](http://127.0.0.1:8773). Try NAZENT's offline demo before enabling models or cloud routes. The application stores data separately from its source checkout, under %LOCALAPPDATA%\NAZERA on migrated Windows systems. For setup, upgrade and backups read [CONTRIBUTING.md](CONTRIBUTING.md). Do not overwrite or reset existing data.

For the optional Python Lab, run SETUP_LAB.bat explicitly; a missing image requires internet for its initial build. Existing validated images are reused. The v0.12.1 locked candidate is a separate, opt-in reproduction experiment: [LAB_REPRODUCIBILITY.md](LAB_REPRODUCIBILITY.md).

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
