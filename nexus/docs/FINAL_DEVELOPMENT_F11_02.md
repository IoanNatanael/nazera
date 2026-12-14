# NEXUS — F11.2: operational overview and relative Codex quota display
2026-12-14 | Parent 6af200da0766ed12c17b013ffa077be2bddccde0.

## Requested change
Replace absolute-only quota timestamps in Settings / Codex with two readable rows, using relative time remaining, inspired by the operator's Codex screenshots. A compact equivalent is added to the existing Operational Center. The exact local timestamp remains a tooltip. Display example (synthetic): 5 ore — 78% rămas · Se resetează în 44 min; 7 zile — 28% rămas · Se resetează în 4 z 18 h 2 min. No credit balance, subscription source or live percentage is invented.

## Implementation
Shared pure quota_rows helper reads the existing cached AutopilotController.quota observation. Both UI timers recompute the display once per second; displayed duration is rounded up to minutes. No extra Codex process, account request, API call, scheduler or quota update. Existing 660-second freshness threshold retained. Invalid/missing/future/stale observations are not presented as current balances; missing reset is explicit. At or after reset, show Așteaptă actualizarea cotei until a fresh valid measurement; no automatic assumption of replenishment. Backend quota_label and notifications remain unchanged.

Overview header hierarchy and attention area flattened into the Graphite & Mint background. KPI classification and filtering use the same presentation helper; VALIDATING and AWAITING_DECISION are active, not completed or silently omitted. All 19 known mission states have exactly one bucket; unrecognized states count toward attention. Existing actions, protected settings, approval and mission lifecycle rules remain unchanged.

## Actual verification
Local /tmp/nexus-f05; original settings and overview blobs matched parent.
- python -m py_compile nexus_ui/quota_display.py nexus_ui/settings_page.py nexus_ui/overview_page.py: PASS.
- python -m unittest test_f11_quota_display test_f11_settings_layout -v: 15/15 PASS in 0.125 s.
- Selected cumulative regression:
python -m unittest test_f11_quota_display test_f11_settings_layout test_f10_integrated_review test_f10_progress_evidence test_f10_approval_boundary test_f10_executor_status test_f10_readiness_evidence test_provider_readiness test_provider_comparison test_provider_qualification test_provider_budget test_f09_diagnostics test_gemma_cpu_status test_ornith_status test_ornith_resource_window test_ornith_contention test_ornith_resources test_aml_f08_outcome test_aml_f08_reconciliation test_aml_resource_qualification test_aml_role_profiles test_aml_report_qualification test_aml_authority_qualification test_aml_repetition_qualification test_aml_evidence_qualification test_aml_workflow_qualification test_aml_structured_qualification test_aml_context_qualification test_ornith_pair test_ornith_fixture test_executor_fixture test_llama_brain test_ornith_manual_route test_brain_operational test_cco_continuity test_cco_evidence -q
290/290 PASS in 1.576 s. Ten new pure/AST tests. PySide6 unavailable in local environment; no actual Qt render, UI timer behavior, visual resize or Windows screenshot validated. No live Codex quota retrieval during this change. Tests use synthetic times and cached values, not the operator's live balance.
Tested blobs:
- nexus_ui/quota_display.py 590e5eab4526655f7431a389ae385d6e23d442f6
- nexus_ui/settings_page.py 9d00fb182499ea89e790c8756841acf318ce0adf
- nexus_ui/overview_page.py 97a4f93da9a3b5fc89b3e5ce4fe9970a78bf4c06
- test_f11_quota_display.py 1c86cdd84927442b4bb86411a4160b7c50c35604

## Disposition
F11.2 implemented and tested offline. F11.3 visual/accessibility validation remains pending. F12 acceptance gates unchanged. NX-ORCH-003 outside scope. No main merge, CI, deployment or provider calls. Learning OFF; Restricted; Free-only.
