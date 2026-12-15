"""Dynamic Agent Status Bar — Compact collapsible horizontal strip below TopBar."""

from __future__ import annotations

import webbrowser
from typing import Any

from PySide6.QtCore import QEasingCurve, QPropertyAnimation, Qt, QTimer, Signal
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QMenu,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from nexus_ui.components import format_ts
from nexus_ui.theme import (
    ACCENT_MINT,
    BG_SIDEBAR,
    BORDER_SUBTLE,
    COLOR_ERR,
    COLOR_INFO,
    COLOR_WARN,
    TEXT_MUTED,
    TEXT_PRIMARY,
    TEXT_SECONDARY,
)

COLOR_UNCERTAIN = "#B89CE1"
COLOR_GRAY = "#879591"

_STATE_COLORS = {
    "READY": ACCENT_MINT,
    "RESULT_READY": ACCENT_MINT,
    "RUNNING": COLOR_INFO,
    "GENERATING": COLOR_INFO,
    "WAITING": COLOR_WARN,
    "BLOCKED": COLOR_WARN,
    "FAILED": COLOR_ERR,
    "UNCERTAIN": COLOR_UNCERTAIN,
    "STANDBY": COLOR_GRAY,
    "OFFLINE": COLOR_GRAY,
    "STOPPED": COLOR_GRAY,
}


class AgentChipWidget(QFrame):
    """Compact borderless agent status item with single-click, double-click, hover, and context menu."""

    single_clicked = Signal(dict)
    double_clicked = Signal(dict)
    configure_requested = Signal(str)
    mission_requested = Signal(str)

    def __init__(self, data: dict[str, Any], parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._data = data
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFixedHeight(44)
        self.setMinimumWidth(115)
        self.setMaximumWidth(210)
        self.setStyleSheet(
            "AgentChipWidget { background: transparent; border: none; border-radius: 6px; }"
            "AgentChipWidget:hover { background: #1B2123; }"
        )

        lay = QVBoxLayout(self)
        lay.setContentsMargins(8, 4, 8, 4)
        lay.setSpacing(1)

        self.name_lbl = QLabel()
        self.name_lbl.setStyleSheet(f"color: {TEXT_PRIMARY}; font-size: 11px; font-weight: 600;")
        lay.addWidget(self.name_lbl)

        self.state_lbl = QLabel()
        lay.addWidget(self.state_lbl)

        self._click_timer = QTimer(self)
        self._click_timer.setSingleShot(True)
        self._click_timer.setInterval(210)
        self._click_timer.timeout.connect(lambda: self.single_clicked.emit(self._data))

        self.update_data(data)

    def update_data(self, data: dict[str, Any]) -> None:
        self._data = data
        st = str(data.get("state") or "STANDBY").upper()
        col = _STATE_COLORS.get(st, COLOR_GRAY)
        name = str(data.get("name") or data.get("id") or "Agent")
        mid = str(data.get("mission_id") or "")
        dur = float(data.get("duration_s") or 0.0)
        sub = st
        if mid:
            sub = f"{st} · {mid}"
        elif dur > 0:
            sub = f"{st} · {int(dur)}s"
        if len(sub) > 26:
            sub = sub[:25] + "…"
        if self.name_lbl.text() != name:
            self.name_lbl.setText(name)
        if self.state_lbl.text() != f"● {sub}":
            self.state_lbl.setText(f"● {sub}")
        css = f"color: {col}; font-size: 11px;"
        if self.state_lbl.styleSheet() != css:
            self.state_lbl.setStyleSheet(css)

        conn_txt = "Conectat" if data.get("connected") else "Neconectat / Necunoscut"
        avail_txt = data.get("availability_label") or ("Disponibil" if data.get("available") else "Ocupat / Indisponibil")
        last_c = format_ts(data.get("last_confirmed")) if data.get("last_confirmed") else "—"
        tip_lines = [
            f"{name} ({data.get('id')})",
            f"Stare: {st} | Conexiune: {conn_txt}",
            f"Model: {data.get('model') or '—'} | Disponibilitate: {avail_txt}",
            f"Activitate: {data.get('activity') or '—'}",
        ]
        if mid:
            tip_lines.append(f"Misiune: {mid} ({int(dur)}s)")
        if data.get("reason"):
            tip_lines.append(f"Motiv: {data['reason']}")
        tip_lines.append(f"Ultima activitate confirmată: {last_c}")
        self.setToolTip("\n".join(tip_lines))

    def mousePressEvent(self, event: Any) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self._click_timer.start()
        elif event.button() == Qt.MouseButton.RightButton:
            self._show_context_menu(event.globalPosition().toPoint())
        super().mousePressEvent(event)

    def mouseDoubleClickEvent(self, event: Any) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self._click_timer.stop()
            self.double_clicked.emit(self._data)
        super().mouseDoubleClickEvent(event)

    def _show_context_menu(self, pos: Any) -> None:
        menu = QMenu(self)
        if self._data.get("url"):
            act_open = menu.addAction("Deschide conversația")
            act_open.triggered.connect(lambda: webbrowser.open(self._data["url"]))
        act_diag = menu.addAction("Vezi Diagnostic Live")
        act_diag.triggered.connect(lambda: self.single_clicked.emit(self._data))
        if self._data.get("mission_id"):
            act_m = menu.addAction(f"Vezi misiunea {self._data['mission_id']}")
            act_m.triggered.connect(lambda: self.mission_requested.emit(str(self._data["mission_id"])))
        act_cfg = menu.addAction("Configurează agentul")
        act_cfg.triggered.connect(lambda: self.configure_requested.emit(str(self._data.get("id") or "")))
        menu.exec(pos)


class DynamicAgentStatusBar(QFrame):
    """Collapsible horizontal agent activity bar (max ~52px height) placed below TopBar."""

    summary_changed = Signal(int, bool)  # relevant_count, expanded
    open_diagnostic_requested = Signal(str, str)  # agent_id, mission_id
    open_local_agent_requested = Signal()
    configure_agent_requested = Signal(str)
    open_mission_requested = Signal(str)

    EXPANDED_HEIGHT = 52

    def __init__(self, backend: Any, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.backend = backend
        self._expanded = False
        self._show_all = False
        self._prev_relevant_count = 0
        self._chips: dict[str, AgentChipWidget] = {}
        self._seps: list[QFrame] = []
        self._visible_ids = None

        self.setObjectName("DynamicAgentStatusBar")
        self.setStyleSheet(f"QFrame#DynamicAgentStatusBar {{ background-color: {BG_SIDEBAR}; border-bottom: 1px solid {BORDER_SUBTLE}; }}")
        self.setMaximumHeight(0)
        self.setMinimumHeight(0)

        root = QHBoxLayout(self)
        root.setContentsMargins(10, 2, 10, 2)
        root.setSpacing(6)

        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.scroll.setStyleSheet("QScrollArea { background: transparent; } QScrollBar:horizontal { height: 5px; background: transparent; }")

        self.row_wrap = QWidget()
        self.row_wrap.setStyleSheet("background: transparent;")
        self.row_lay = QHBoxLayout(self.row_wrap)
        self.row_lay.setContentsMargins(0, 0, 0, 0)
        self.row_lay.setSpacing(4)
        self.empty_lbl = QLabel("Niciun agent activ — toți agenții în STANDBY.")
        self.empty_lbl.setStyleSheet(f"color: {TEXT_MUTED}; font-size: 11px; padding: 0 6px;")
        self.row_lay.addWidget(self.empty_lbl)
        self.row_lay.addStretch(1)
        self.scroll.setWidget(self.row_wrap)
        root.addWidget(self.scroll, 1)

        self.btn_toggle_all = QPushButton("Toți")
        self.btn_toggle_all.setObjectName("GhostBtn")
        self.btn_toggle_all.setFixedHeight(26)
        self.btn_toggle_all.setToolTip("Comută între stările relevante și toți agenții configurați")
        self.btn_toggle_all.clicked.connect(self._toggle_show_all)
        root.addWidget(self.btn_toggle_all)

        self._anim = QPropertyAnimation(self, b"maximumHeight", self)
        self._anim.setDuration(170)
        self._anim.setEasingCurve(QEasingCurve.Type.OutCubic)

        self._poll_timer = QTimer(self)
        self._poll_timer.setInterval(3000)
        self._poll_timer.timeout.connect(self.refresh)
        self._poll_timer.start()

        if hasattr(self.backend, "agent_rows_ready"):
            self.backend.agent_rows_ready.connect(self._apply_rows)
        self.backend.missions_changed.connect(self.refresh)
        self.backend.execution_state_changed.connect(self.refresh)
        self.refresh()

    def stop(self) -> None:
        self._poll_timer.stop()

    def is_expanded(self) -> bool:
        return self._expanded

    def set_expanded(self, expanded: bool, animate: bool = True) -> None:
        self._expanded = bool(expanded)
        target = self.EXPANDED_HEIGHT if self._expanded else 0
        if animate:
            self._anim.stop()
            self._anim.setStartValue(self.maximumHeight())
            self._anim.setEndValue(target)
            self._anim.start()
        else:
            self.setMaximumHeight(target)
        self.summary_changed.emit(self._prev_relevant_count, self._expanded)

    def _toggle_show_all(self) -> None:
        self._show_all = not self._show_all
        self.btn_toggle_all.setText("Relevanți" if self._show_all else "Toți")
        self.refresh()

    def _on_chip_single_click(self, data: dict[str, Any]) -> None:
        self.open_diagnostic_requested.emit(str(data.get("id") or ""), str(data.get("mission_id") or ""))

    def _on_chip_double_click(self, data: dict[str, Any]) -> None:
        url = str(data.get("url") or "")
        if url:
            webbrowser.open(url)
        elif data.get("id") in ("OLLAMA_LOCAL", "NEMOTRON", "AML"):
            self.open_local_agent_requested.emit()
        else:
            self.open_diagnostic_requested.emit(str(data.get("id") or ""), str(data.get("mission_id") or ""))

    def refresh(self) -> None:
        if getattr(self.backend, "_closed", False) or not hasattr(self.backend, "agent_status_snapshot"):
            return
        rows = self.backend.recent_diagnostic_agents() if hasattr(self.backend, "recent_diagnostic_agents") else None
        if rows is None and hasattr(self.backend, "request_agent_rows"):
            self.backend.request_agent_rows()
            return
        if rows is None:
            rows = self.backend.agent_status_snapshot()
        self._apply_rows(rows)

    def _apply_rows(self, rows):
        if getattr(self.backend, "_closed", False):
            return
        relevant_cnt = sum(1 for r in rows if r.get("relevant"))
        visible_rows = rows if self._show_all else [r for r in rows if r.get("relevant")]

        auto_expand = self.backend.store.get_setting("agent_bar_auto_expand", "1") == "1"
        if auto_expand and relevant_cnt > 0 and self._prev_relevant_count == 0 and not self._expanded:
            self.set_expanded(True, animate=True)
        self._prev_relevant_count = relevant_cnt
        self.summary_changed.emit(relevant_cnt, self._expanded)

        ids = tuple(str(r.get("id") or "") for r in visible_rows)
        if ids == self._visible_ids:
            for row in visible_rows:
                chip = self._chips.get(str(row.get("id") or ""))
                if chip is not None:
                    chip.update_data(row)
            return
        self._visible_ids = ids
        # Rebuild layout only when visible membership or order actually changes.
        self.row_wrap.setUpdatesEnabled(False)
        try:
            while self.row_lay.count():
                it = self.row_lay.takeAt(0)
                w = it.widget()
                if w is not None:
                    w.hide()

            for sep in self._seps:
                sep.hide()
                sep.deleteLater()
            self._seps.clear()

            if not visible_rows:
                self.row_lay.addWidget(self.empty_lbl)
                self.empty_lbl.show()
                self.row_lay.addStretch(1)
                return

            self.empty_lbl.hide()
            for idx, r in enumerate(visible_rows):
                if idx > 0:
                    sep = QFrame(self.row_wrap)
                    sep.setFrameShape(QFrame.Shape.VLine)
                    sep.setFixedHeight(26)
                    sep.setStyleSheet(f"color: {BORDER_SUBTLE};")
                    self.row_lay.addWidget(sep)
                    sep.show()
                    self._seps.append(sep)
                rid = str(r.get("id") or "")
                chip = self._chips.get(rid)
                if chip is None:
                    chip = AgentChipWidget(r, self.row_wrap)
                    chip.single_clicked.connect(self._on_chip_single_click)
                    chip.double_clicked.connect(self._on_chip_double_click)
                    chip.configure_requested.connect(self.configure_agent_requested.emit)
                    chip.mission_requested.connect(self.open_mission_requested.emit)
                    self._chips[rid] = chip
                else:
                    if chip.parentWidget() is not self.row_wrap:
                        chip.setParent(self.row_wrap)
                    chip.update_data(r)
                # Always attach to layout BEFORE showing so Qt never promotes a chip to a floating window
                self.row_lay.addWidget(chip)
                chip.show()
            self.row_lay.addStretch(1)
        finally:
            self.row_wrap.setUpdatesEnabled(True)
