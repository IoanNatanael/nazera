# NEXUS — F11.1: seamless settings layout and information architecture
2026-12-14 | Parent 978726d03f3f1a5571e4e6268f39e6aba30fea96.

## Implementation
Scope: existing PySide6 SettingsPage only. Preserve Graphite & Mint palette, four outer categories, existing inputs, protected settings, backend, configuration defaults and approval semantics. Replace prominent nested section cards with transparent sections, subtle separators and shared layout helper; improve heading hierarchy, form row wrapping, compact browser/status rows, accessible navigation names and tab scrolling.

Inner tabs are Configurare, Codex, AI Local and Alternative (page heading OpenCode & API). Codex and local chat controls are now separate. AI Local shows the experimental Ornith and Gemma roles, not a live availability assertion. NVIDIA/Nemotron settings and their existing explicit approval controls are grouped with external candidates; invalid-model validation now navigates to the moved field and requests visibility. Unknown inventory values remain unknown rather than being rendered as absent. No live probes or new operational controls are added.

## Actual verification
Local /tmp/nexus-f05; original settings_page.py and theme.py Git blobs matched parent. New tests use AST checks and mock invalid-save navigation, not a real Qt view.
- python -m py_compile nexus_ui/settings_page.py: PASS before the final status label adjustment (final source subsequently parsed by tests).
- python -m unittest test_f11_settings_layout -v: 5/5 PASS, 0.095 s.
- Selected cumulative regression (previous F10.5 suite plus test_f11_settings_layout): 280/280 PASS, 1.507 s.
- Local environment lacks PySide6 (ModuleNotFoundError); no rendered screenshot, real widget focus/scroll, keyboard, resize or visual acceptance on Windows. Do not equate static tests with visual qualification.
Tested Git blobs:
- nexus_ui/settings_page.py e1de5e28fbd61c8af40a87342145b434e890d45a
- test_f11_settings_layout.py 3fa26f95740e608841282d0cdb17eaed2e0f7b76

## Next
F11.2: review information hierarchy and status presentation in existing overview and diagnostics, without expanding authority or automatic dispatch. F11.3: visual and responsive validation in the real Qt runtime, including settings save/navigation and accessibility. These are implementation increments within F11, not new roadmap stages. NX-ORCH-003 is assigned to another conversation and is not included in this work. F08/F09/F10 live acceptance gates remain open for F12. No changes to main, deployment, provider calls or CI. Learning OFF; Restricted; Free-only.
