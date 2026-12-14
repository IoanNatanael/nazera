# NEXUS — F05.2 checkpoint evidence integrity
2026-12-14 | Parent c30599f65e5d382a2e879d116bd22c21d56ad9e1. Scope: local read-only evidence validation; no change to approvals, dispatch, recovery eligibility, external delivery or provider configuration.

## Finding and correction
The existing checkpoint evidence reader verified hash, write scope and recorded violations, but did not consistently reject non-object JSON, duplicate keys, invalid base64 content, or non-object audit rows. A matching hash proves equality with recorded bytes, not a valid checkpoint schema. Added fail-closed checks before returning evidence to existing callers. Empty object remains valid evidence; the existing resume guard independently rejects an empty snapshot. No new recovery path or permission is introduced.

## Actual offline tests
Local reconstructed F05.1 snapshot at /tmp/nexus-f05; original nexus_engineering.py, nexus_recovery.py, test_nx_engineering.py, test_cco_local_recovery.py, test_recovery_0911.py and all three F05.1 changed files matched the remote parent blobs. Python 3.13.5 Linux.
- Before change: new six-method checkpoint suite exposed 10 failing subcases and 2 errors; original behavior did not satisfy the stricter validation contract.
- After change: python -m unittest test_f05_checkpoint_evidence test_cco_evidence test_cco_continuity test_recovery_0911 test_cco_local_recovery -v: 45/45 methods PASS in 4.667 s. Temporary files, synthetic databases and loopback fixtures only. No real model, browser or external API calls.
- Separate pre-change run: python -m unittest test_nx_engineering test_recovery_0911 test_cco_local_recovery -v: 14/18 passed, 4 errors in test_nx_engineering due to Linux posixpath lacking os.path.isreserved (Windows-specific interface). No full engineering resume qualification from this run. Preserve this platform limitation rather than weakening the existing path guard. Windows replay required.

Tested Git blobs: nexus_engineering.py 17cb5fde7acacbcb9ebb00d88a2009d87db244dc; test_f05_checkpoint_evidence.py 7cb630bac60a2dcdf80ee68bc46d13aa03891d91.

## Remaining
F05 remains partial: Windows engineering resume replay, live NX-E20 receipt, and full runtime interruption qualification outstanding. A validated checkpoint is not proof of completed engineering work or real delivery. No new provider activated, no main merge or deployment. Learning OFF; Restricted; Free-only.
