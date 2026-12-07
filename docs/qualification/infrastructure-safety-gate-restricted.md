# Infrastructure Safety Gate — Restricted capability matrix

**Candidate reviewed:** `fad1e3b2921a3862a772b0aff32eadf2731fac6a` (R2 candidate; Draft PR #18).  
**Review mode:** read-only source review at the exact candidate SHA, using the existing sanitized Q2 inventory and prior synthetic test results. No executables or simulators were run in this review. No personal profile or persistent user data was accessed.

## Verdict

**BLOCKED for continuous Restricted enforcement; synthetic startup and adapter-denial checks passed.**

A dedicated synthetic profile was prepared outside the personal profile. Its isolated approval registry was absent at initialization, and a synthetic historical-profile fixture was not imported. With no approvals present, all seven fixed native templates were refused by the checked dispatcher, and all ten native command variants were refused at the final process runner; no executable was launched. A positive control then added a matching synthetic approval during the same process, and the final runner reached its mocked launch callback. This confirms that profile separation and startup checks alone cannot preserve the restriction for the entire session: same-identity writes can change the registry after startup. No personal profile or persistent user data was accessed.

The product has no immutable Restricted mode or approval-expiry/qualification-revision control. Keep the Restricted profile blocked for the full-use requirement until a separate enforced identity/ACL boundary or product-level immutable mode is authorized and qualified. The synthetic checks establish the tested profile behavior only; they do not prove host-wide state.

## Capability matrix

| Capability | Restricted status | Authorization boundary and evidence |
|---|---|---|
| Read-only tool/catalog discovery | **Eligible, informational only** | Discovery labels native tools as detected-not-probed; discovery does not execute them. Catalog presence is not qualification or authorization. |
| Python Lab, generated Python execution | **Blocked** | `python_lab.status()` returns `ready: false`; its public run adapter raises a denial. Classic and autonomous planning/admission/start checks also consult this gate, and the final classic lab call checks it again before reading inputs. A legacy `lab: true` mission field or prior grant cannot override it. |
| FreeCAD — `cad_box` | **Blocked pending individual approval** | Requires an exact `trusted-native` registry record and final checked-template adapter. Q2 request is documented as pending; actual persistent registry membership is unverified. |
| Gmsh — `mesh_rectangle` | **Blocked pending individual approval** | Same exact path, SHA-256, version, status and template check. Q2 request is pending. |
| CalculiX — `axial_bar` | **Blocked pending individual approval** | Same exact check. Q2 request is pending. |
| Gmsh + CalculiX — `bar_mesh_fem` | **Blocked pending both approvals** | Each executable must independently match an approved record for the combined template. Both Q2 requests are pending. |
| ngspice — `rc_charge` | **Blocked pending individual approval** | Exact native record and fixed template required. Q2 request is pending. |
| OpenModelica — `first_order_decay` | **Blocked pending individual approval** | Exact native record and fixed template required. Q2 request is pending. |
| ParaView — `volume_integral` | **Blocked pending individual approval** | Exact native record and fixed template required. Q2 request is pending. |
| OpenFOAM — `diffusion_1d` | **Blocked by the candidate** | Engineering-model availability excludes OpenFOAM models; the checked native runner refuses Docker-backed calls. The ecosystem may show Docker/OpenFOAM detection, but it does not make the solver runnable. |
| Native POSIX commands on the host | **Blocked by the candidate** | The checked native runner rejects non-Windows execution and accepts only exact fixed command tuples; no arbitrary shell command is permitted. The POSIX Python runner is inside Docker and remains unreachable while Python Lab is blocked. This is application control, not an OS sandbox against arbitrary same-user code. |
| Codex CLI and Claude CLI | **Blocked by the candidate** | Classic mission creation rejects either provider; plan validation rejects them; the final `cli_response` adapter always raises `native_cli_disabled`. Persisted provider/task values do not create an executable route. |
| Unqualified evaluator authority and epistemic promotion | **Blocked** | Python Lab evaluator rechecks fail closed while Lab is unqualified. Candidate-authored tests/results are not independent validation; ST-32 and ST-40 remain blocked and HARD-07 promotion remains disabled in the compliance record. Engineering `verified_template` is limited to its analytical template and is not general engineering validation. The benchmark profile `approve` operation is not an epistemic claim-promotion authority. |
| Historical Python Lab grants and mission flags | **Blocked at current dispatch boundaries** | RLAB-01 tests cover a historical request, a pre-existing grant, a legacy checkpoint, classic preflight and autonomous admission. Runtime qualification is rechecked at plan/admission/start/final adapter; stored intent alone does not grant execution. |
| Persistent model/provider configuration | **Not inspected; does not qualify a capability** | This review did not read or change user configuration. Provider/model enablement is not evaluator qualification and cannot bypass the named final-adapter denials. Native executable approvals are the persistent-state exception described above. |

**Eligible effectful capabilities among the listed unqualified items: none on the currently documented approval state.** An exact native template can become eligible only after its individual approval and qualification conditions are met; that is a later state, not this Restricted matrix. Read-only catalog discovery and synthetic regression checks are the only eligible activities in this review.

## Authorization boundary review

- Native discovery is separate from permission. The final engineering dispatcher rechecks the approved executable record for every executable used by a template. The runner binds the mission action, template, exact executable and fixed arguments before launch.
- A native approval record binds tool, canonical path, SHA-256, version, profile, status and template. It has no expiry or qualification-revision field; a past approval can continue to match if the file and record remain unchanged. No personal allowlist was read.
- Python Lab denial is enforced beyond the UI: mission creation/plan validation, autonomous validation/admission, classic mission start, classic authorization, and the final Python Lab adapter all consult the unqualified status.
- Codex/Claude CLI has both entry-point and final-adapter denial. No CLI process was launched.
- The security ledger binds grants to the current policy identity and rejects revoked/missing grants. This does not clear a persistent native executable approval; the two registries are separate.
- The app-level native process controls do not establish OS isolation from unrelated code running as the same Windows user.

## Reused evidence

The sanitized [Q2 readiness record](environment/q2-readiness.md) says all six Windows executable families were located and hashed without invocation, and that each approval request remains pending. The [Q2 provenance record](environment/q2-provenance.md) records unresolved package-to-binary or dependency provenance for five of six candidates, with FreeCAD's signature not covering its installed module tree. No Q2 probe is repeated here.

Relevant existing tests in the candidate include:

- `tests/test_residual_r2_product.py`: RLAB-01 legacy grant, classic preflight, benchmark recheck; RLAB-02 denial mutation; native staging controls.
- `tests/test_native_registry.py`: explicit approval and mutation checks.
- `tests/test_engineering_execution.py`: exact native command contract, detection versus readiness, OpenFOAM refusal and lifecycle controls.
- `tests/test_residual_safety.py`: evaluator/promotion and staging boundary regressions.

The previously recorded R2 candidate run passed `ci_check.py` (355 unit tests, 1 skipped) and 8/8 offline autonomous acceptance checks; focused R2 Q1, R2 product and residual-safety tests passed 36/36. These results are reused from the R2 handoff, not rerun in this read-only review. They do not prove the live profile's native allowlist is empty or qualify actual solver execution, Docker, the evaluator runtime, or a general epistemic promotion path.

**No product, profile, main branch, candidate branch, or PR #18 changes are included.** This document is the only requested publication to PR #16.


## Dedicated Restricted profile verification

A separate synthetic data root was used with the exact candidate above. The profile identifier and candidate binding matched the manifest; the approval registry did not exist at startup and remained empty after the denial checks. A synthetic legacy profile containing a valid-looking approval record was used as a fixture. Redirecting the process environment to that fixture did not change the already-bound Restricted profile, did not import the record, and did not make the fake executable approved.

| Synthetic check | Result |
|---|---|
| Profile identity and separation | **PASS** — profile identity and candidate SHA matched; data and local-app-data roots were distinct synthetic directories; profile ownership guard was held. |
| Startup approval state | **PASS** — no active native approvals in the dedicated synthetic registry. |
| Historical approval import | **PASS** — a valid-looking record in the separate legacy fixture remained outside the Restricted registry and did not authorize a fake executable. |
| Seven template dispatcher boundary | **PASS** — all seven templates were refused by the checked dispatcher; the downstream model runner was not called. |
| Final process boundary | **PASS** — all ten fixed native command variants across the seven templates were denied as unapproved; the process callback was not called. |
| Same-session mutation control | **FAIL for continuous restriction** — after a matching synthetic record was written to the Restricted registry during the same process, the final runner accepted the authorization predicate and reached a mocked callback. No process was started. |
| Executables, simulators, Docker | **NOT RUN** — only synthetic fixtures and mocked callbacks were used. |

The initial empty state and historical-import behavior passed for this isolated profile. Continuous enforcement over the profile's full lifetime **did not pass**: the mutable registry is re-read by the authorization boundary, so code running with the same filesystem identity can add an approval mid-session. The test wrapper validates startup state but is not an OS security boundary and does not prevent same-identity modification or bypass. The result is **BLOCKED** for the requested whole-duration guarantee.