"""Global collapsible and draggable Bottom Console Drawer."""

from __future__ import annotations

import time
from collections import deque
from typing import Any

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QPushButton,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from nexus_ui.theme import (
    ACCENT_MINT,
    BG_RAIL,
    BG_SELECTED,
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

MAX_CONSOLE_LINES = 1000


class ConsoleDrawer(QFrame):
    """Bottom technical console drawer, collapsed by default (28-32px)."""

    toggle_requested = Signal(bool)  # True = expand, False = collapse

    def __init__(self, backend: Any = None, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.backend = backend
        self.setObjectName("ConsoleDrawer")
        self.setMinimumHeight(34)

        self._expanded = False
        self._active_tab = 0  # 0 = console, 1 = diagnostic live
        self._entries: deque[tuple[float, str, str, str]] = deque(maxlen=MAX_CONSOLE_LINES)
        self._levels = {"info": True, "warn": True, "err": True}
        self._event_cache: list[dict[str, Any]] = []
        self._event_cache_at = 0.0

        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)

        # Compact 34px header bar
        self.bar = QFrame()
        self.bar.setFixedHeight(34)
        bar_lay = QHBoxLayout(self.bar)
        bar_lay.setContentsMargins(12, 0, 10, 0)
        bar_lay.setSpacing(6)

        self.btn_toggle = QPushButton("Consolă tehnică")
        self.btn_toggle.setObjectName("GhostBtn")
        self.btn_toggle.setIcon(svg_icon("terminal", ACCENT_MINT, 14))
        self.btn_toggle.clicked.connect(lambda: self._on_tab_clicked(0))
        bar_lay.addWidget(self.btn_toggle)

        self.count_lbl = QLabel("0 linii")
        self.count_lbl.setStyleSheet(f"color: {TEXT_MUTED}; font-size: 11px;")
        bar_lay.addWidget(self.count_lbl)

        self.btn_diag = QPushButton("Diagnostic Live")
        self.btn_diag.setObjectName("GhostBtn")
        self.btn_diag.setIcon(svg_icon("activity", COLOR_INFO, 14))
        self.btn_diag.clicked.connect(lambda: self._on_tab_clicked(1))
        bar_lay.addWidget(self.btn_diag)
        self.btn_diag.hide()  # Brain Interface owns the live diagnostic view.

        bar_lay.addStretch(1)

        # Filter & action controls (shown when expanded)
        self.controls_wrap = QWidget()
        ctrl_lay = QHBoxLayout(self.controls_wrap)
        ctrl_lay.setContentsMargins(0, 0, 0, 0)
        ctrl_lay.setSpacing(4)

        self.search_edit = QLineEdit()
        self.search_edit.setPlaceholderText("Caută în consolă…")
        self.search_edit.setFixedWidth(175)
        self.search_edit.setFixedHeight(26)
        self.search_edit.setStyleSheet("padding: 2px 8px; font-size: 11px;")
        self.search_edit.textChanged.connect(self._rebuild_view)
        ctrl_lay.addWidget(self.search_edit)

        self.category_filter = QComboBox()
        self.category_filter.addItem("Toate sursele", "")
        for category in ("AML", "Orchestrator", "Executanți", "Browser", "Incidente"):
            self.category_filter.addItem(category, category)
        self.category_filter.setFixedHeight(26)
        self.category_filter.setToolTip("Filtrează ieșirea structurată și evenimentele persistente NEXUS.")
        self.category_filter.currentIndexChanged.connect(self._on_category_changed)
        ctrl_lay.addWidget(self.category_filter)

        self.btn_info = self._make_filter_btn("Info", "info", COLOR_INFO)
        self.btn_warn = self._make_filter_btn("Warn", "warn", COLOR_WARN)
        self.btn_err = self._make_filter_btn("Error", "err", COLOR_ERR)
        ctrl_lay.addWidget(self.btn_info)
        ctrl_lay.addWidget(self.btn_warn)
        ctrl_lay.addWidget(self.btn_err)

        btn_copy = QPushButton("Copiază")
        btn_copy.setObjectName("GhostBtn")
        btn_copy.clicked.connect(self._copy_visible)
        ctrl_lay.addWidget(btn_copy)

        btn_export = QPushButton("Export")
        btn_export.setObjectName("GhostBtn")
        btn_export.clicked.connect(self._export_visible)
        ctrl_lay.addWidget(btn_export)

        btn_clear = QPushButton("Golește consola")
        btn_clear.setObjectName("GhostBtn")
        btn_clear.clicked.connect(self.clear_visible)
        ctrl_lay.addWidget(btn_clear)

        bar_lay.addWidget(self.controls_wrap)

        self.chevron_btn = QPushButton()
        self.chevron_btn.setObjectName("GhostBtn")
        self.chevron_btn.setFixedSize(24, 24)
        self.chevron_btn.setIcon(svg_icon("chevron-up", TEXT_SECONDARY, 14))
        self.chevron_btn.clicked.connect(lambda: self.set_expanded(not self._expanded))
        bar_lay.addWidget(self.chevron_btn)

        lay.addWidget(self.bar)

        self.view_stack = QStackedWidget()
        self.text_view = QPlainTextEdit()
        self.text_view.setReadOnly(True)
        self.text_view.setMaximumBlockCount(MAX_CONSOLE_LINES)
        self.text_view.setStyleSheet(
            f"background-color: {BG_RAIL}; color: {TEXT_PRIMARY}; border: none; "
            f"font-family: Consolas, monospace; font-size: 12px; padding: 6px 12px;"
        )
        self.view_stack.addWidget(self.text_view)

        self.diag_view = QPlainTextEdit()
        self.diag_view.setReadOnly(True)
        self.diag_view.setStyleSheet(
            f"background-color: {BG_RAIL}; color: {TEXT_PRIMARY}; border: none; "
            f"font-family: Consolas, 'Cascadia Mono', monospace; font-size: 12px; padding: 6px 12px;"
        )
        self.view_stack.addWidget(self.diag_view)
        lay.addWidget(self.view_stack, 1)

        self._diag_timer = QTimer(self)
        self._diag_timer.setInterval(2000)
        self._diag_timer.timeout.connect(self.refresh_diagnostic)
        self._event_timer = QTimer(self)
        self._event_timer.setInterval(2000)
        self._event_timer.timeout.connect(self._refresh_source_events)

        self.set_expanded(False)

    def _make_filter_btn(self, label: str, key: str, color: str) -> QPushButton:
        b = QPushButton(label)
        b.setCheckable(True)
        b.setChecked(True)
        b.setFixedHeight(22)
        b.setStyleSheet(
            f"QPushButton {{ background: {BG_SELECTED}; color: {color}; border: none; border-radius: 5px; padding: 2px 7px; font-size: 11px; }}"
            f"QPushButton:!checked {{ background: transparent; color: {TEXT_MUTED}; }}"
        )
        b.toggled.connect(lambda checked, k=key: self._set_level(k, checked))
        return b

    def _set_level(self, key: str, enabled: bool) -> None:
        self._levels[key] = enabled
        self._rebuild_view()

    def _on_category_changed(self, *_args) -> None:
        self._event_cache_at = 0.0
        self._rebuild_view()
        if self._expanded and self._active_tab == 0 and self.category_filter.currentData():
            self._event_timer.start()
        else:
            self._event_timer.stop()

    def _refresh_source_events(self) -> None:
        self._event_cache_at = 0.0
        self._rebuild_view()

    def is_expanded(self) -> bool:
        return self._expanded

    def _on_tab_clicked(self, tab_idx: int) -> None:
        if self._expanded and self._active_tab == tab_idx:
            self.set_expanded(False)
            return
        self._active_tab = tab_idx
        self.view_stack.setCurrentIndex(tab_idx)
        self.set_expanded(True)

    def set_expanded(self, expanded: bool) -> None:
        self._expanded = bool(expanded)
        if self._expanded:
            self.setMinimumHeight(80)
            self.setMaximumHeight(16777215)
        else:
            self.setMinimumHeight(34)
            self.setMaximumHeight(34)
        self.view_stack.setVisible(self._expanded)
        self.controls_wrap.setVisible(self._expanded and self._active_tab == 0)
        self.btn_toggle.setStyleSheet(
            f"color: {ACCENT_MINT}; font-weight: 600;" if (self._expanded and self._active_tab == 0) else ""
        )
        self.btn_diag.setStyleSheet(
            f"color: {COLOR_INFO}; font-weight: 600;" if (self._expanded and self._active_tab == 1) else ""
        )
        self.chevron_btn.setIcon(
            svg_icon("chevron-down" if self._expanded else "chevron-up", TEXT_SECONDARY, 14)
        )
        if self._expanded and self._active_tab == 1:
            self.refresh_diagnostic()
            self._diag_timer.start()
        else:
            self._diag_timer.stop()
        if self._expanded and self._active_tab == 0 and self.category_filter.currentData():
            self._event_timer.start()
        else:
            self._event_timer.stop()
        self.toggle_requested.emit(self._expanded)

    def refresh_diagnostic(self) -> None:
        if not self.backend or not hasattr(self.backend, "diagnostic_snapshot"):
            self.diag_view.setPlainText("Diagnostic indisponibil.")
            return
        snap = self.backend.diagnostic_snapshot()
        ap_on = snap.get("autopilot_enabled", False)
        lines: list[str] = [
            f"=== STARE & GÂNDIRE ORCHESTRATOR ===   Autopilot: {'ACTIV' if ap_on else 'OPRIT'} | Roadmap complet: {snap.get('roadmap_completed')} | Nudge-uri goale: {snap.get('empty_nudge_count')}",
            f"Decizie curentă: {snap.get('last_decision') or '—'}",
        ]
        rep = snap.get("pending_report")
        if rep:
            lines.append(
                f"Raport în așteptare: {rep.get('id')} | Misiuni: {', '.join(rep.get('mission_ids') or [])} | Așteaptă de {rep.get('age_s')}s"
            )
        else:
            lines.append("Raport în așteptare: niciunul")

        lines.append("")
        lines.append("=== MISIUNI ACTIVE / ÎN AȘTEPTARE ===")
        active = snap.get("active_missions") or []
        if not active:
            lines.append("  (niciuna)")
        for m in active:
            err = f" | err={m['error']}" if m.get("error") else ""
            lines.append(
                f"  {m['id']}  [{m['state']}]  agent={m['agent']}  încercări={m['attempts']}  actualizat acum {m['age_s']}s{err}"
            )

        lines.append("")
        lines.append("=== TABURI BROWSER (LIVE POLL) ===")
        polls = snap.get("tab_polls") or {}
        if not polls:
            lines.append("  (niciun rol configurat în Echipa AI)")
        for role, info in polls.items():
            if not info.get("connected"):
                lines.append(f"  {role:<14} NECONECTAT (niciun poll primit încă)")
            else:
                age = info.get("age_s", 0.0)
                warn = "  [TAB ÎN SLEEP / THROTTLED >30s!]" if age > 30.0 else ""
                mid = f" ({info['mission_id']})" if info.get("mission_id") else ""
                lines.append(f"  {role:<14} acum {age:>5.1f}s  ·  acțiune={info.get('action')}{mid}{warn}")

        lines.append("")
        lines.append("=== JURNAL DECIZII & TRANSFERURI (LIVE TRACE) ===")
        trace = snap.get("trace") or []
        if not trace:
            lines.append("  (niciun eveniment bridge înregistrat în această sesiune)")
        for item in trace:
            hm = time.strftime("%H:%M:%S", time.localtime(float(item.get("ts") or 0)))
            lines.append(f"  {hm}  [{item.get('source')}]  {item.get('detail')}")

        self.diag_view.setPlainText("\n".join(lines))

    def append_log(
        self, msg: str, level: str = "info", at: float | None = None,
        source: str = "Orchestrator",
    ) -> None:
        lvl = level if level in ("info", "warn", "err") else "info"
        ts = at or time.time()
        category = source if source in ("AML", "Orchestrator", "Executanți", "Browser", "Incidente") else "Orchestrator"
        self._entries.append((ts, lvl, category, msg))
        self.count_lbl.setText(f"{len(self._entries)} linii")
        self._rebuild_view()

    def clear_visible(self) -> None:
        """Clear visible console lines without touching persistent SQLite audit logs."""
        self._entries.clear()
        self.count_lbl.setText("0 linii")
        self._rebuild_view()

    def _matches(self, level: str, msg: str, category: str) -> bool:
        if not self._levels.get(level, True):
            return False
        selected = str(self.category_filter.currentData() or "")
        if selected and selected != category:
            return False
        q = self.search_edit.text().strip().lower()
        if q and q not in msg.lower() and q not in level.lower() and q not in category.lower():
            return False
        return True

    @staticmethod
    def _event_category(event: dict[str, Any]) -> str:
        category = str(event.get("category") or "")
        component = str(event.get("component") or "")
        agent = str(event.get("agent") or event.get("actual_executor") or "").upper()
        if category in ("AML", "Checkpointuri") or component.startswith("AML"):
            return "AML"
        if component == "BrowserBridge" or category in ("Browser Bridge", "Response Capture"):
            return "Browser"
        if (category in ("Ollama", "Codex") or agent in ("OLLAMA_LOCAL", "NEMOTRON")
                or agent.startswith("CODEX")):
            return "Executanți"
        if (str(event.get("severity") or "").lower() in ("warn", "err")
                or category == "Erori"
                or any(word in str(event.get("kind") or "").upper()
                       for word in ("BLOCK", "FAIL", "UNCERTAIN", "TIMEOUT", "REJECT"))):
            return "Incidente"
        return "Orchestrator"

    def _rebuild_view(self) -> None:
        entries = [
            (ts, lvl, category, msg)
            for ts, lvl, category, msg in self._entries
            if self._matches(lvl, msg, category)
        ]
        selected = str(self.category_filter.currentData() or "")
        if selected and self.backend and hasattr(self.backend, "observability"):
            now = time.monotonic()
            if now - self._event_cache_at >= 2.0:
                self._event_cache = self.backend.observability.collect_events(limit=300)
                self._event_cache_at = now
            for event in self._event_cache:
                category = self._event_category(event)
                if category != selected:
                    continue
                level = str(event.get("severity") or "info").lower()
                level = level if level in ("info", "warn", "err") else "info"
                detail = str(event.get("detail") or event.get("reason") or "")
                mid = str(event.get("mission_id") or "")
                agent = str(event.get("agent") or "")
                component = str(event.get("component") or "")
                kind = str(event.get("kind") or "EVENT")
                message = f"[{component}] {kind}"
                if mid:
                    message += f" · {mid}"
                if agent:
                    message += f" · {agent}"
                if detail:
                    message += f" — {detail[:1200]}"
                if self._matches(level, message, category):
                    entries.append((float(event.get("ts") or 0.0), level, category, message))
        entries.sort(key=lambda row: row[0])
        lines = []
        for ts, lvl, category, msg in entries:
            ts_str = time.strftime("%H:%M:%S", time.localtime(ts)) if ts else "—"
            lines.append(f"[{ts_str}] [{lvl.upper()}] [{category}] {msg}")
        scroll_bar = self.text_view.verticalScrollBar()
        previous_scroll = scroll_bar.value()
        follow_tail = previous_scroll >= scroll_bar.maximum()
        self.text_view.setPlainText("\n".join(lines))
        scroll_bar.setValue(
            scroll_bar.maximum() if follow_tail else min(previous_scroll, scroll_bar.maximum())
        )

    def _copy_visible(self) -> None:
        QApplication.clipboard().setText(self.text_view.toPlainText())

    def _export_visible(self) -> None:
        path, _ = QFileDialog.getSaveFileName(self, "Export consolă", "nexus-console.log", "Log files (*.log *.txt)")
        if path:
            with open(path, "w", encoding="utf-8") as f:
                f.write(self.text_view.toPlainText())
