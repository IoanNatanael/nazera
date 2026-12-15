"""Compact Topbar with Autopilot toggle, P0 global Stop control, and secondary actions menu."""

from __future__ import annotations

from typing import Any

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMenu,
    QPlainTextEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from nexus_ui.backend import BROWSER_MODES
from nexus_ui.components import PillBadge
from nexus_ui.theme import (
    ACCENT_MINT,
    ACCENT_MINT_DARK,
    BG_SELECTED,
    BG_SIDEBAR,
    BG_SURFACE,
    BORDER_SUBTLE,
    COLOR_ERR,
    COLOR_INFO,
    COLOR_WARN,
    TEXT_MUTED,
    TEXT_PRIMARY,
    TEXT_SECONDARY,
    svg_icon,
)


class AMLInspectorDialog(QDialog):
    """Contextual AML Observability Inspector opened from TopBar AML pill."""

    def __init__(self, backend: Any, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("AML v1.0 — Inspector Observabilitate")
        self.resize(620, 460)
        self.setStyleSheet(f"background-color: {BG_SIDEBAR}; color: {TEXT_PRIMARY};")

        lay = QVBoxLayout(self)
        lay.setContentsMargins(16, 14, 16, 14)
        lay.setSpacing(10)

        sum_info = backend.aml_status_summary() if hasattr(backend, "aml_status_summary") else {}
        snap = backend.aml_status_snapshot() if hasattr(backend, "aml_status_snapshot") else {}
        hdr = QLabel(
            f"AML {'ACTIV' if sum_info.get('enabled', True) else 'INACTIV'} · Profil: {sum_info.get('profile', 'Generic')} · "
            f"Context: {sum_info.get('last_context_level', 'L0_NATIVE')}"
        )
        hdr.setStyleSheet(f"color: {ACCENT_MINT}; font-size: 13px; font-weight: 600;")
        lay.addWidget(hdr)

        cfg = QLabel(
            f"Principal: {sum_info.get('default_model', 'gemma4:e4b')} | "
            f"Alternativă: {snap.get('alternative_model', 'qwen3.5:4b')} | "
            f"Specialist: {snap.get('specialist_model', 'ministral-3:8b')} | "
            f"Rol: {snap.get('role', 'Orchestrator / Local')}"
        )
        cfg.setWordWrap(True)
        cfg.setStyleSheet(f"color: {TEXT_SECONDARY}; font-size: 12px;")
        lay.addWidget(cfg)

        body = QPlainTextEdit()
        body.setReadOnly(True)
        body.setStyleSheet(f"background-color: #101315; border: 1px solid {BORDER_SUBTLE}; font-family: Consolas, monospace; font-size: 11px;")
        lines = [
            f"Checkpointuri salvate: {len(snap.get('checkpoints', []))}",
            f"Propuneri de transfer: {len(snap.get('transfer_proposals', []))} (transferul propus necesită aprobare explicită; nu este executat automat)",
            f"Intervenții AML înregistrate: {sum_info.get('interventions_count', len(snap.get('interventions', [])))}",
            "",
            "--- Checkpointuri recente ---",
        ]
        for cp in (snap.get("checkpoints") or [])[:10]:
            lines.append(
                f"• {cp.get('mission_id')} | model={cp.get('model')} | nivel={cp.get('context_level', 'L0_NATIVE')} | "
                f"stare={cp.get('status')} | dovezi={cp.get('evidence_count', 0)}"
            )
        lines.extend(["", "--- Propuneri / Decizii de transfer ---"])
        for tp in (snap.get("transfer_proposals") or [])[:10]:
            lines.append(
                f"• {tp.get('mission_id')} | {tp.get('from_model')} -> {tp.get('to_model')} | "
                f"stare={tp.get('status', 'PROPOSED')} | motiv={tp.get('reason', '—')}"
            )
        body.setPlainText("\n".join(lines))
        lay.addWidget(body, 1)

        btns = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        btns.rejected.connect(self.reject)
        btns.accepted.connect(self.accept)
        lay.addWidget(btns)


class TopBar(QFrame):
    """Compact 42px global topbar."""

    reset_layout_requested = Signal()
    agent_bar_toggled = Signal(bool)
    open_executor_settings_requested = Signal()

    def __init__(self, backend: Any, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.backend = backend
        self.setObjectName("TopBar")
        self.setFixedHeight(42)

        lay = QHBoxLayout(self)
        lay.setContentsMargins(14, 0, 14, 0)
        lay.setSpacing(10)

        brand = QLabel("NEXUS")
        brand.setStyleSheet("font-size: 14px; font-weight: 700; letter-spacing: 0.8px;")
        lay.addWidget(brand)

        ver = QLabel("v0.11.0 RC2 · NICE 1.2")
        ver.setStyleSheet(f"color: {TEXT_MUTED}; font-size: 11px;")
        lay.addWidget(ver)

        self.state_pill = PillBadge("STANDBY", TEXT_SECONDARY)
        lay.addWidget(self.state_pill)

        self.aml_pill = QPushButton("AML Generic · gemma4:e4b")
        self.aml_pill.setCursor(Qt.CursorShape.PointingHandCursor)
        self.aml_pill.setToolTip("Deschide inspectorul contextual AML")
        self.aml_pill.setStyleSheet(
            f"QPushButton {{ background: {BG_SELECTED}; color: {ACCENT_MINT}; border: 1px solid {BORDER_SUBTLE}; "
            f"border-radius: 10px; padding: 3px 10px; font-size: 11px; font-weight: 600; }}"
            f"QPushButton:hover {{ border-color: {ACCENT_MINT}; }}"
        )
        self.aml_pill.clicked.connect(self._open_aml_inspector)
        lay.addWidget(self.aml_pill)

        lay.addStretch(1)

        self.agent_bar_btn = QPushButton("○ Nicio activitate ▾")
        self.agent_bar_btn.setObjectName("GhostBtn")
        self.agent_bar_btn.setCheckable(True)
        self.agent_bar_btn.setToolTip("Extinde/retrage bara de stare; include execuții, așteptări și atenționări")
        self.agent_bar_btn.clicked.connect(self._on_agent_bar_clicked)
        lay.addWidget(self.agent_bar_btn)

        # Global Stop Control (P0: always accessible whenever any execution is active)
        self.stop_btn = QPushButton("Stop")
        self.stop_btn.setObjectName("DangerBtn")
        self.stop_btn.setIcon(svg_icon("stop", COLOR_ERR, 14))
        self.stop_btn.setVisible(False)
        self.stop_btn.clicked.connect(self._on_stop_clicked)
        lay.addWidget(self.stop_btn)

        # Autopilot Primary Button
        self.autopilot_btn = QPushButton("Pornește Autopilot")
        self.autopilot_btn.setObjectName("PrimaryBtn")
        self.autopilot_btn.setIcon(svg_icon("play", "#101315", 14))
        self.autopilot_btn.clicked.connect(self.backend.toggle_autopilot)
        lay.addWidget(self.autopilot_btn)

        # Secondary Actions Menu (···)
        self.more_btn = QPushButton()
        self.more_btn.setObjectName("GhostBtn")
        self.more_btn.setIcon(svg_icon("more", TEXT_SECONDARY, 16))
        self.more_btn.setToolTip("Acțiuni secundare")
        self.more_btn.setFixedSize(30, 30)
        self.more_btn.clicked.connect(self._open_secondary_menu)
        lay.addWidget(self.more_btn)

        self.backend.autopilot_changed.connect(self._refresh_state)
        self.backend.execution_state_changed.connect(self._refresh_state)
        if hasattr(self.backend, "aml_state_changed"):
            self.backend.aml_state_changed.connect(self._refresh_state)
        self._refresh_state()

    def _open_aml_inspector(self) -> None:
        dlg = AMLInspectorDialog(self.backend, self)
        dlg.exec()

    def _on_agent_bar_clicked(self, checked: bool) -> None:
        self.agent_bar_toggled.emit(checked)

    def set_agent_bar_summary(self, active_count: int, expanded: bool) -> None:
        arrow = "▴" if expanded else "▾"
        if active_count > 0:
            self.agent_bar_btn.setText(f"● {active_count} stări relevante {arrow}")
            self.agent_bar_btn.setStyleSheet(f"color: {ACCENT_MINT}; font-weight: 600;")
        else:
            self.agent_bar_btn.setText(f"○ Nicio activitate {arrow}")
            self.agent_bar_btn.setStyleSheet(f"color: {TEXT_SECONDARY};")
        self.agent_bar_btn.blockSignals(True)
        self.agent_bar_btn.setChecked(expanded)
        self.agent_bar_btn.blockSignals(False)

    def _refresh_state(self, *_args: Any) -> None:
        ap_on = self.backend.autopilot.enabled
        runs = self.backend.active_executions()
        has_runs = len(runs) > 0
        starting = bool(getattr(self.backend, "_starting_autopilot", False))

        if ap_on:
            self.autopilot_btn.setText("Oprește Autopilot")
            self.autopilot_btn.setObjectName("DangerBtn")
            self.autopilot_btn.setIcon(svg_icon("pause", COLOR_ERR, 14))
        elif starting:
            self.autopilot_btn.setText("Se pornește…")
            self.autopilot_btn.setObjectName("PrimaryBtn")
            self.autopilot_btn.setIcon(svg_icon("play", "#101315", 14))
        else:
            self.autopilot_btn.setText("Pornește Autopilot")
            self.autopilot_btn.setObjectName("PrimaryBtn")
            self.autopilot_btn.setIcon(svg_icon("play", "#101315", 14))
        self.autopilot_btn.style().unpolish(self.autopilot_btn)
        self.autopilot_btn.style().polish(self.autopilot_btn)

        # State pill reflects real state
        uncertain = [r for r in runs if r.get("status") == "UNCERTAIN"]
        stopping = [r for r in runs if r.get("status") in ("STOP_REQUESTED", "STOPPING")]
        if uncertain:
            self.state_pill.set_pill("Stare incertă", COLOR_WARN)
        elif stopping:
            self.state_pill.set_pill("Se oprește…", COLOR_WARN)
        elif ap_on and has_runs:
            self.state_pill.set_pill(f"Autopilot · {len(runs)} active", ACCENT_MINT)
        elif ap_on:
            self.state_pill.set_pill("Autopilot activ", ACCENT_MINT)
        elif has_runs:
            self.state_pill.set_pill(f"În execuție ({len(runs)})", COLOR_INFO)
        else:
            self.state_pill.set_pill("STANDBY", TEXT_SECONDARY)

        self.stop_btn.setVisible(ap_on or has_runs)
        if stopping:
            self.stop_btn.setText("Oprire solicitată")
        elif has_runs and ap_on:
            self.stop_btn.setText(f"Stop ({len(runs) + 1})")
        else:
            self.stop_btn.setText("Stop")

        if hasattr(self.backend, "aml_status_summary"):
            aml = self.backend.aml_status_summary()
            m_name = str(aml.get("default_model") or "gemma4:e4b")
            ctx_short = str(aml.get("last_context_level") or "L0_NATIVE").split("_", 1)[0]
            pending = int(aml.get("pending_handoffs_count") or 0)
            if not aml.get("enabled"):
                self.aml_pill.setText("AML OFF")
                self.aml_pill.setStyleSheet(f"background: {BG_SURFACE}; color: {TEXT_MUTED}; border: 1px solid {BORDER_SUBTLE}; border-radius: 10px; padding: 3px 10px; font-size: 11px;")
            elif pending > 0:
                self.aml_pill.setText(f"AML · {m_name} · {pending} transfer")
                self.aml_pill.setStyleSheet(f"background: {BG_SELECTED}; color: {COLOR_WARN}; border: 1px solid {COLOR_WARN}; border-radius: 10px; padding: 3px 10px; font-size: 11px; font-weight: 600;")
            else:
                self.aml_pill.setText(f"AML Generic · {m_name} · {ctx_short}")
                self.aml_pill.setStyleSheet(f"background: {BG_SELECTED}; color: {ACCENT_MINT}; border: 1px solid {BORDER_SUBTLE}; border-radius: 10px; padding: 3px 10px; font-size: 11px; font-weight: 600;")

    def _on_stop_clicked(self) -> None:
        runs = self.backend.active_executions()
        ap_on = self.backend.autopilot.enabled
        # If only one thing is active, act directly; if multiple, offer targeted menu
        if not runs and ap_on:
            self.backend.stop_autopilot()
            return
        if len(runs) == 1 and not ap_on:
            self.backend.stop_target(runs[0]["id"])
            return

        menu = QMenu(self)
        if ap_on:
            act_ap = menu.addAction("Oprește Autopilotul")
            act_ap.triggered.connect(self.backend.stop_autopilot)
        for r in runs:
            rid = r["id"]
            st = r.get("status", "RUNNING")
            act = menu.addAction(f"Oprește {rid} ({r.get('kind', '')} · {st})")
            act.triggered.connect(lambda _=False, x=rid: self.backend.stop_target(x))
        if runs:
            menu.addSeparator()
            act_all = menu.addAction("Oprește toate execuțiile locale")
            act_all.triggered.connect(self.backend.stop_all_local)
        menu.exec(self.stop_btn.mapToGlobal(self.stop_btn.rect().bottomLeft()))

    def _open_secondary_menu(self) -> None:
        menu = QMenu(self)
        act_exec = menu.addAction("Schimbă executantul (Codex / Ollama)…")
        act_exec.triggered.connect(self.open_executor_settings_requested.emit)
        menu.addSeparator()
        act_open = menu.addAction("Deschide chaturi ChatGPT")
        act_open.triggered.connect(self.backend.open_all_chats)

        b_menu = menu.addMenu("Mod browser")
        cur_mode = self.backend.browser_mode()
        for m in BROWSER_MODES:
            act_m = b_menu.addAction(m)
            act_m.setCheckable(True)
            act_m.setChecked(m == cur_mode)
            act_m.triggered.connect(lambda _=False, mode=m: self.backend.store.set_setting("browser_mode", mode))

        menu.addSeparator()
        act_reset_codex = menu.addAction("Reset credite Codex")
        act_reset_codex.triggered.connect(self.backend.reset_codex_block)

        menu.exec(self.more_btn.mapToGlobal(self.more_btn.rect().bottomRight()))
