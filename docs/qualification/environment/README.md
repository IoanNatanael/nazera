# Q0 environment preparation

The candidate was fetched to a separate Git object store. Two clean detached worktrees pointed to the exact candidate. A Git archive of the pinned tree supplied the source snapshot for synthetic guest workspaces. The original checkout was checked before and after preparation.

The first Q0 attempt could not resolve the candidate in the local checkout and could not establish independent egress isolation. The installed Python launcher initially returned 112 and listed no interpreters in the command session. Calling the installed Python 3.13.3 executable directly passed standard-library smoke checks and local fixtures. The existing qualification packet records the exact local prerequisites for audit.

On the first prepared host run, the per-role fixture passed with distinct synthetic data roots, an explicit environment allowlist and parent-to-child loopback. A negative role control was rejected before a fixture directory was created. Those checks left OS separation and egress unverified. Hyper-V was available, but VM enumeration was denied in the session. Q0 remained blocked until the dedicated [Windows Sandbox environment](windows-sandbox.md) was validated.

The environment checks covered the fixture and its descendants. No product phase is inferred from host-side smoke tests. Python 3.13.3 suitability here is limited to the fixture and selected runtime probes.
