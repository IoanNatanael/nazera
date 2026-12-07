# Q1 Delta R2 — blocked preflight

**Disposition: BLOCKED before test execution.** No Q1 Delta R2 probe was started. This report is specific to candidate `fad1e3b2921a3862a772b0aff32eadf2731fac6a`; it does not replace or reinterpret the historical Q1 evidence for candidate `97103b5702f2203b635df2f0ce51d20e40705be1`.

## Identity and preconditions

- **Candidate:** local read-only Git inspection confirmed HEAD `fad1e3b2921a3862a772b0aff32eadf2731fac6a`; the worktree was clean.
- **CI and R2 audits:** Project Control reported CI 47858562659 at 5/5 PASS and both R2 reaudit results accepted. Those are reported inputs, not independently re-run here.
- **Q0:** the prior accepted Windows Sandbox record is for the earlier candidate and does not establish this session's active isolation. A read-only `wsb list` attempt failed before launch because the Windows App Execution Alias could not start (`file cannot be accessed by the system`). No supported Sandbox inventory or session control was available in this turn. No substitute mechanism or relaxed protection was used.
- **Synthetic profile / independent observer:** not initialized or verified for this session. Therefore the required loopback destination and independent observation boundary were not established.
- **Model:** requested preference was GPT-6.1 Terra Medium. Runtime model/reasoning metadata was unavailable to this audit; no setting was changed.

## Focused probe outcomes

| Probe | Result | Execution / duration |
|---|---|---|
| Q1-10 interrupted or incomplete HTTP response at `capacity.inventory()`, including `IncompleteRead` | **BLOCKED** | 0 executions; 0.00 s probe time |
| Q1-17 revocation after connect, before first application write; independent observer confirms zero application bytes | **BLOCKED** | 0 executions; 0.00 s probe time |
| Q1-18 interruption after independently observed synthetic transmission; recovery, reservation retention and replay refusal | **BLOCKED** | 0 executions; 0.00 s probe time |
| R-I-04 historical classic mission resumed with Lab grant | **BLOCKED** | 0 executions; 0.00 s probe time |
| RLAB historical autonomous mission; refusal before reservation | **BLOCKED** | 0 executions; 0.00 s probe time |
| Refusal between validation and admission; transaction integrity and recovery | **BLOCKED** | 0 executions; 0.00 s probe time |
| Legitimate-operation positive controls without Lab | **BLOCKED** | 0 executions; 0.00 s probe time |

The required independent loopback observer and synthetic profile could not be established without a functioning Q0 boundary. Product tests were not run on the host as a substitute.

## Effects and evidence

No candidate application, product test, Docker command, simulator, real provider, or Learning Engine was run. No product file was changed. The candidate worktree remained clean. Application registries and reservations were not opened; therefore application-level ledger preservation was **not tested**, rather than claimed as a runtime PASS. No network destination was contacted, no test profile was created, and no test-generated container or volume exists to clean up.

The focused campaign ended at preflight. The only execution blocker observed was inability to access Windows Sandbox inventory/control through the available CLI; no attempt was made to bypass it. Resume only when the qualified Q0 boundary can be revalidated for this session.
