# NEXUS — F11 quota presentation refinement

Parent f5d37deed2e875590b348d5159c60939ccaa49d7. Operator requests compact reset countdowns, not dates, with polished presentation. Shared QuotaPanel now displays two independent 4px mint progress indicators and aligned percentages, stacked in narrow space and side by side from 440px. No absolute timestamps in these panels or the existing text-only Codex worker model field. Use compact relative durations (e.g. 1h, 2z 3h), rounded up to minutes under a day and hours at longer durations. Unknown/stale/reset-passed evidence hides the balance bar and does not fabricate replenishment. Existing quota collection, freshness threshold, timers, notification behavior and orchestrator remain unchanged. Backend change is solely to a UI text projection.

Verification: actual local py_compile PASS for five UI modules. Selected cumulative unittest suite including F11 quota/layout/accessibility: 298 discovered, 295 passed, 3 skipped, 0 failures, 1.570 s. First run had one obsolete source assertion after refactor; corrected and reran. The three isolated Qt smoke tests remain skipped; PySide6 unavailable. Exact examples checked with fixed synthetic observations, not live quotas. No actual Windows render verified. Final release requires real Qt visual acceptance. No provider calls, CI, merge, or deployment. NX-ORCH-003 outside scope.

Tested Git blobs:
- quota_display.py a9d2a46bb1f7a5a561bbdd49589f02f10fd820e1
- quota_widget.py 188c2476ef73f34bbd12069c7d56f304dd699d98
- settings_page.py a190b4e69b74b309cc11b34d41aac598648187a6
- overview_page.py d779a3609e06e2da81938e86592ec2f1d1d0dfae
- backend.py 22f16472d0b3272b84d0797a76eb21d3ba290f3f
- test_f11_quota_display.py 0f4ff99bc15ed162868f565049004c043dab60bc
- test_f11_accessibility.py 48865f3113f924e3f8a5ac48a96e892d64ec6b55
