"""Activity Feed Page — Chronological audit stream grouped by day/hour with contextual details."""

from __future__ import annotations

import time
from typing import Any

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMenu,
    QPlainTextEdit,
    QPushButton,
    QSplitter,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from nexus_ui.components import PillBadge, format_ts
from nexus_ui.diagnostic_widget import DiagnosticLiveWidget
from nexus_ui.theme import (
    ACCENT_MINT,
    BG_SIDEBAR,
    COLOR_ERR,
    COLOR_INFO,
    COLOR_WARN,
    TEXT_MUTED,
    TEXT_PRIMARY,
    TEXT_SECONDARY,
)


def _categorize_event(kind: str) -> tuple[str, str]:
    k = (kind or "").upper()
    if any(x in k for x in ("APPROV",)):
        return "Aprobări", ACCENT_MINT
    if any(x in k for x in ("DISPATCH", "EXEC", "RUN")):
        return "Execuții", COLOR_INFO
    if any(x in k for x in ("RESULT", "REPORT", "ACCEPT", "DONE")):
        return "Rezultate", ACCENT_MINT
    if any(x in k for x in ("BLOCK", "QUOTA", "REJECT")):
        return "Blocaje", COLOR_WARN
    if any(x in k for x in ("ERR", "FAIL")):
        return "Erori", COLOR_ERR
    if any(x in k for x in ("RECOVER", "REQUEUE", "FALLBACK")):
        return "Recuperări", COLOR_WARN
    return "Altele", TEXT_SECONDARY


def _day_hour_bucket(ts: float) -> str:
    lt = time.localtime(ts)
    now = time.localtime()
    day = "Astăzi" if (lt.tm_year, lt.tm_yday) == (now.tm_year, now.tm_yday) else time.strftime("%d %b %Y", lt)
    return f"{day} · {lt.tm_hour:02d}:00"


class ActivityPage(QWidget):
    """Modern chronological Activity Feed powered by persistent SQLite audit log."""

    def __init__(self, backend: Any, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.backend = backend
        self._cat_filter = "Toate"

        root = QHBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        self.splitter = QSplitter(Qt.Orientation.Horizontal)
        root.addWidget(self.splitter)

        left = QWidget()
        self._left_lay = QVBoxLayout(left)
        self._left_lay.setContentsMargins(0, 0, 0, 0)
        self._left_lay.setSpacing(0)

        hdr_wrap = QFrame()
        hdr_wrap.setFixedHeight(38)
        hdr = QHBoxLayout(hdr_wrap)
        hdr.setContentsMargins(14, 4, 14, 4)
        hdr.setSpacing(8)

        self.btn_mode_diag = QPushButton("Diagnostic Live")
        self.btn_mode_diag.setCheckable(True)
        self.btn_mode_diag.setChecked(True)
        self.btn_mode_diag.clicked.connect(lambda: self.set_mode(0))
        hdr.addWidget(self.btn_mode_diag)

        self.btn_mode_audit = QPushButton("Flux Audit")
        self.btn_mode_audit.setCheckable(True)
        self.btn_mode_audit.clicked.connect(lambda: self.set_mode(1))
        hdr.addWidget(self.btn_mode_audit)

        hdr.addStretch(1)
        self._left_lay.addWidget(hdr_wrap)

        self.mode_stack = QStackedWidget()
        self._left_lay.addWidget(self.mode_stack, 1)

        # Page 0 (Default!): Diagnostic Live Studio (with Neural Flow centerpiece)
        self.diag_widget = DiagnosticLiveWidget(self.backend)
        self.mode_stack.addWidget(self.diag_widget)

        # Page 1: Persistent Audit Feed
        audit_w = QWidget()
        audit_lay = QVBoxLayout(audit_w)
        audit_lay.setContentsMargins(16, 10, 14, 10)
        audit_lay.setSpacing(8)

        filt = QHBoxLayout()
        self.search_edit = QLineEdit()
        self.search_edit.setPlaceholderText("Caută evenimente, misiuni sau agenți…")
        self.search_edit.textChanged.connect(self.refresh)
        filt.addWidget(self.search_edit, 1)

        self.btn_cat = QPushButton("Categorie: Toate")
        self.btn_cat.clicked.connect(self._pick_cat)
        filt.addWidget(self.btn_cat)
        audit_lay.addLayout(filt)

        self.feed_list = QListWidget()
        self.feed_list.currentItemChanged.connect(self._on_select)
        audit_lay.addWidget(self.feed_list, 1)
        self.mode_stack.addWidget(audit_w)

        # Contextual detail panel
        self.detail_panel = QFrame()
        self.detail_panel.setObjectName("InspectorPanel")
        self.detail_panel.setMinimumWidth(260)
        d_lay = QVBoxLayout(self.detail_panel)
        d_lay.setContentsMargins(14, 14, 14, 14)
        d_lay.setSpacing(8)

        self.d_title = QLabel("Detalii eveniment")
        self.d_title.setStyleSheet("font-size: 14px; font-weight: 600;")
        d_lay.addWidget(self.d_title)

        self.d_pill = PillBadge("—")
        d_lay.addWidget(self.d_pill, 0, Qt.AlignmentFlag.AlignLeft)

        self.d_body = QPlainTextEdit()
        self.d_body.setReadOnly(True)
        self.d_body.setStyleSheet(f"background-color: {BG_SIDEBAR}; border: none;")
        d_lay.addWidget(self.d_body, 1)

        self.splitter.addWidget(left)
        self.splitter.addWidget(self.detail_panel)
        self.splitter.setSizes([640, 320])

        self.backend.missions_changed.connect(self._refresh_audit_if_visible)
        self.set_mode(0)

    def _refresh_audit_if_visible(self):
        if self.isVisible() and self.mode_stack.currentIndex() != 0:
            self.refresh()

    def showEvent(self, event):
        super().showEvent(event)
        self._refresh_audit_if_visible()

    def set_mode(self, idx: int) -> None:
        self.mode_stack.setCurrentIndex(idx)
        is_diag = (idx == 0)
        self.btn_mode_diag.setChecked(is_diag)
        self.btn_mode_audit.setChecked(not is_diag)
        self.btn_mode_diag.setStyleSheet(
            f"font-size: 15px; font-weight: {'700' if is_diag else '500'}; color: {TEXT_PRIMARY if is_diag else TEXT_MUTED}; background: transparent; border: none; padding: 2px 6px;"
        )
        self.btn_mode_audit.setStyleSheet(
            f"font-size: 14px; font-weight: {'700' if not is_diag else '500'}; color: {TEXT_PRIMARY if not is_diag else TEXT_MUTED}; background: transparent; border: none; padding: 2px 6px;"
        )
        self.detail_panel.setVisible(not is_diag)
        if is_diag and self.isVisible():
            self.diag_widget.start_live()
        else:
            self.diag_widget.stop_live()
            self._refresh_audit_if_visible()

    def show_diagnostic(self, agent: str | None = None, mission_id: str | None = None, perspective: str = "stream") -> None:
        self.set_mode(0)
        self.diag_widget.set_perspective(perspective)
        self.diag_widget.set_filter(agent=agent, mission_id=mission_id, focus_neural=(perspective == "neural"))

    def _pick_cat(self) -> None:
        menu = QMenu(self)
        for c in ("Toate", "Aprobări", "Execuții", "Rezultate", "Blocaje", "Erori", "Recuperări", "Altele"):
            act = menu.addAction(c)
            act.setCheckable(True)
            act.setChecked(c == self._cat_filter)
            act.triggered.connect(lambda _=False, val=c: self._set_cat(val))
        menu.exec(self.btn_cat.mapToGlobal(self.btn_cat.rect().bottomLeft()))

    def _set_cat(self, cat: str) -> None:
        self._cat_filter = cat
        self.btn_cat.setText(f"Categorie: {cat}")
        self.refresh()

    def refresh(self) -> None:
        events = self.backend.store.list_events(limit=250)
        q = self.search_edit.text().strip().lower()
        self.feed_list.clear()

        last_bucket = None
        for ev in events:
            kind = ev.get("event") or ev.get("kind") or ""
            cat, _col = _categorize_event(kind)
            if self._cat_filter != "Toate" and cat != self._cat_filter:
                continue
            detail = ev.get("detail") or ""
            mid = ev.get("mission") or ev.get("mission_id") or ""
            hay = f"{kind} {cat} {mid} {detail}".lower()
            if q and q not in hay:
                continue

            ts = float(ev.get("at") or 0)
            bucket = _day_hour_bucket(ts)
            if bucket != last_bucket:
                hdr = QListWidgetItem(bucket)
                hdr.setFlags(Qt.ItemFlag.NoItemFlags)
                hdr.setForeground(Qt.GlobalColor.gray)
                self.feed_list.addItem(hdr)
                last_bucket = bucket

            hm = time.strftime("%H:%M:%S", time.localtime(ts)) if ts else ""
            short_det = detail.replace("\n", " ")[:90]
            item = QListWidgetItem(f"{hm}  ·  [{cat}] {kind}  {mid}\n{short_det}")
            item.setData(Qt.ItemDataRole.UserRole, ev)
            self.feed_list.addItem(item)

    def _on_select(self, cur: QListWidgetItem | None, _prev: QListWidgetItem | None) -> None:
        if not cur:
            return
        ev = cur.data(Qt.ItemDataRole.UserRole)
        if not isinstance(ev, dict):
            return
        ev_kind = ev.get("event") or ev.get("kind") or "Eveniment"
        cat, col = _categorize_event(ev_kind)
        self.d_title.setText(ev_kind)
        self.d_pill.set_pill(cat, col)
        lines = [
            f"Ora: {format_ts(ev.get('at'))}",
            f"Categorie: {cat}",
            f"Misiune: {ev.get('mission') or ev.get('mission_id') or '—'}",
            "",
            "Detalii:",
            ev.get("detail") or "—",
        ]
        self.d_body.setPlainText("\n".join(lines))
