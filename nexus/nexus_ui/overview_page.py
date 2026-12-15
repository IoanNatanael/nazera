"""Overview Page (Stage 2 Overhaul) — Unified Centru Operațional replacing redundant Misiuni page,
with inline Actionable Errors & Deferred Replies Triage Panel."""

from __future__ import annotations

import re
import webbrowser
from typing import Any

from PySide6.QtCore import QEvent, Qt, Signal, QTimer
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMenu,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QSplitter,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from nexus_conversations import valid_url
from nexus_ui.components import MissionInspectorWidget
from nexus_ui.missions_page import NewMandateDialog
from nexus_ui.quota_display import quota_details
from nexus_ui.quota_widget import QuotaPanel
from nexus_ui.ops_helpers import (
    dismiss_deferred_reply,
    archived_replies_for_review,
    reopen_archived_reply,
    summarize_deferred_reply,
)
from nexus_ui.theme import (
    ACCENT_MINT,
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

BUCKET_STATES: dict[str, set[str]] = {
    "active": {"PENDING_APPROVAL", "APPROVED", "DISPATCHED", "RUNNING", "QUEUED", "CREATED", "WAITING", "AWAITING_DECISION", "VALIDATING"},
    "ready": {"RESULT_READY", "DELIVERED"},
    "reported": {"REPORTED", "ACCEPTED", "COMPLETED"},
    "attention": {"BLOCKED", "FAILED", "REJECTED", "CANCELLED", "UNCERTAIN"},
}


def mission_bucket(state) -> str:
    """Presentation only: unrecognized states need attention, not completion."""
    value = state.upper() if isinstance(state, str) else ""
    return next((key for key, states in BUCKET_STATES.items() if value in states), "attention")


def _clean_title(text: str) -> str:
    t = re.sub(r"[#*`]+", "", str(text or ""))
    return re.sub(r"\s+", " ", t).strip()


class KpiButton(QPushButton):
    """Seamless interactive numeric indicator integrated into the background."""

    def __init__(self, key: str, title: str, accent: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.key = key
        self.title = title
        self.accent = accent
        self.setCheckable(True)
        self.setAccessibleName(title)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setMinimumWidth(125)
        self.setFixedHeight(62)
        self._apply_style(False)
        self.toggled.connect(self._apply_style)
        self.set_count(0)

    def set_count(self, n: int) -> None:
        self.setText(f"{n}\n{self.title}")
        self.setAccessibleDescription(f"{n} misiuni")

    def _apply_style(self, checked: bool) -> None:
        bg = BG_SELECTED if checked else "transparent"
        underline = f"2px solid {self.accent}" if checked else f"1px solid {BORDER_SUBTLE}"
        self.setStyleSheet(
            f"QPushButton {{ background-color: {bg}; color: {self.accent}; "
            f"border: none; border-bottom: {underline}; border-radius: 6px; "
            f"text-align: left; padding: 6px 12px; font-size: 15px; font-weight: 700; }}"
            f"QPushButton:hover {{ background-color: {BG_SURFACE}; }}"
            f"QPushButton:focus {{ border: 1px solid {ACCENT_MINT}; border-bottom: {underline}; }}"
        )


class DeferredReplyInspectorWidget(QFrame):
    """Inline actionable inspector for conserved late Coordinator replies."""

    close_requested = Signal()
    resolved = Signal()

    def __init__(self, backend: Any, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.backend = backend
        self.setObjectName("InspectorPanel")
        self.setMinimumWidth(300)
        self._item: dict[str, Any] | None = None

        lay = QVBoxLayout(self)
        lay.setContentsMargins(14, 12, 14, 12)
        lay.setSpacing(8)

        hdr = QHBoxLayout()
        self.title_lbl = QLabel("Răspuns tardiv conservat")
        self.title_lbl.setStyleSheet(f"color: {COLOR_WARN}; font-size: 14px; font-weight: 650;")
        self.title_lbl.setWordWrap(True)
        hdr.addWidget(self.title_lbl, 1)

        close_btn = QPushButton("×")
        close_btn.setObjectName("GhostBtn")
        close_btn.setFixedSize(26, 26)
        close_btn.clicked.connect(self.close_requested.emit)
        hdr.addWidget(close_btn)
        lay.addLayout(hdr)

        self.meta_lbl = QLabel("")
        self.meta_lbl.setWordWrap(True)
        self.meta_lbl.setStyleSheet(f"color: {TEXT_SECONDARY}; font-size: 11.5px;")
        lay.addWidget(self.meta_lbl)

        self.summary_pill = QLabel("")
        self.summary_pill.setWordWrap(True)
        self.summary_pill.setStyleSheet(
            f"background: {BG_SURFACE}; color: {ACCENT_MINT}; border: 1px solid {BORDER_SUBTLE}; "
            "border-radius: 6px; padding: 6px 8px; font-size: 11.5px; font-weight: 600;"
        )
        lay.addWidget(self.summary_pill)

        self.content_view = QPlainTextEdit()
        self.content_view.setReadOnly(True)
        self.content_view.setStyleSheet(
            f"background-color: {BG_SIDEBAR}; border: 1px solid {BORDER_SUBTLE}; "
            "border-radius: 6px; padding: 6px; font-size: 11.5px;"
        )
        lay.addWidget(self.content_view, 1)

        self.verified_chk = QCheckBox("Am verificat tura, raportul original și răspunsul final în tabul Coordonator")
        self.verified_chk.toggled.connect(self._sync_confirm_enabled)
        lay.addWidget(self.verified_chk)

        row1 = QHBoxLayout()
        row1.setSpacing(6)
        self.btn_import = QPushButton("✓ Importă ca decizie")
        self.btn_import.setObjectName("PrimaryBtn")
        self.btn_import.setEnabled(False)
        self.btn_import.clicked.connect(self._on_import)
        row1.addWidget(self.btn_import)

        self.btn_dismiss = QPushButton("Ignoră și curăță alerta")
        self.btn_dismiss.setObjectName("DangerBtn")
        self.btn_dismiss.setToolTip("Arhivează intern fără a marca raportul confirmat; alerta dispare")
        self.btn_dismiss.clicked.connect(self._on_dismiss)
        row1.addWidget(self.btn_dismiss)
        lay.addLayout(row1)

        row2 = QHBoxLayout()
        row2.setSpacing(6)
        self.btn_open_tab = QPushButton("🌐 Deschide Coordonator")
        self.btn_open_tab.setObjectName("GhostBtn")
        self.btn_open_tab.clicked.connect(self._on_open_tab)
        row2.addWidget(self.btn_open_tab)

        self.btn_copy = QPushButton("Copiază textul")
        self.btn_copy.setObjectName("GhostBtn")
        self.btn_copy.clicked.connect(self._on_copy)
        row2.addWidget(self.btn_copy)
        row2.addStretch(1)
        lay.addLayout(row2)

    def set_deferred_item(self, item: dict[str, Any] | None) -> None:
        self._item = item
        self.verified_chk.setChecked(False)
        if not item:
            self.title_lbl.setText("Niciun răspuns tardiv selectat")
            self.meta_lbl.setText("")
            self.summary_pill.setText("")
            self.content_view.setPlainText("")
            self.btn_import.setEnabled(False)
            self.btn_dismiss.setEnabled(False)
            self.btn_open_tab.setEnabled(False)
            return

        info = summarize_deferred_reply(item)
        mids = ", ".join(info["mission_ids"]) or "—"
        self.title_lbl.setText(f"Răspuns tardiv · {info['report_id']}")
        self.meta_lbl.setText(
            f"Misiuni asociate raportului: {mids}\n"
            f"Origine raport: {item.get('report_origin') or 'neînregistrată'}\n"
            f"Origine răspuns: {item.get('reply_origin') or 'neconfirmată'}\n"
            f"{item.get('provenance_detail') or 'Proveniență neverificată.'}\n"
            "Acest răspuns a sosit după amânarea raportului. Îl poți importa ca decizie sau poți curăța alerta."
        )
        self.btn_import.setText("Importă pentru aprobare" if info["proposed_missions"] else "Confirmă primirea fără mandat nou")
        pill_txt = info["parse_note"]
        if info["reason"]:
            pill_txt += f"\nMotiv: {info['reason']}"
        self.summary_pill.setText(pill_txt)
        self.content_view.setPlainText(info["response_redacted"])
        self.btn_dismiss.setEnabled(True)
        self.btn_open_tab.setEnabled(bool(info["conversation_url"]))
        self._sync_confirm_enabled()

    def _sync_confirm_enabled(self) -> None:
        self.btn_import.setEnabled(bool(self._item and self._item.get('can_review')) and self.verified_chk.isChecked())

    def _on_import(self) -> None:
        if not self._item or not self._item.get('can_review') or not self.verified_chk.isChecked():
            return
        try:
            self.backend.reconcile_deferred_reply(
                self._item["report_id"],
                self._item["response_hash"],
                self._item["conversation_url"],
            )
            self.backend.status_message.emit(f"Răspunsul tardiv {self._item['report_id']} a fost reconciliat.")
            self._item = None
            self.resolved.emit()
        except (ValueError, KeyError, TypeError) as exc:
            QMessageBox.warning(self, "Reconciliere imposibilă", str(exc))

    def _on_dismiss(self) -> None:
        if not self._item:
            return
        ok = dismiss_deferred_reply(
            self.backend.store,
            self._item["report_id"],
            self._item["response_hash"],
        )
        if ok:
            self.backend.status_message.emit(
                f"Alerta pentru {self._item['report_id']} a fost curățată (textul rămâne în arhiva locală)."
            )
            self._item = None
            self.backend.missions_changed.emit()
            self.resolved.emit()
        else:
            QMessageBox.warning(self, "Arhivare imposibilă", "Răspunsul s-a schimbat, a fost confirmat sau arhiva conține date contradictorii. Nicio dovadă nu a fost suprascrisă.")

    def _on_open_tab(self) -> None:
        if not self._item or not self._item.get("conversation_url"):
            return
        try:
            webbrowser.open(valid_url(self._item["conversation_url"]))
        except ValueError:
            QMessageBox.warning(self, "URL invalid", "Conversația Coordonatorului nu are un URL valid.")

    def _on_copy(self) -> None:
        txt = self.content_view.toPlainText().strip()
        if txt:
            QApplication.clipboard().setText(txt)
            self.backend.status_message.emit("Textul răspunsului tardiv a fost copiat.")


class OverviewPage(QWidget):
    """Unified Operational Center: KPIs, Actionable Triage (Errors + Deferred Replies), Search/Filters,
    New Mandate, Batch Actions, and Dual Contextual Inspector."""

    mission_activated = Signal(str)
    open_diagnostic_requested = Signal()
    trace_mission_requested = Signal(str)
    explain_error_requested = Signal(str)

    def __init__(self, backend: Any, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.backend = backend
        self._active_bucket: str | None = None
        self._state_filter = "Toate"
        self._agent_filter = "Toți"
        self._compact_mode = False
        self._compact_window_hint = False
        self._deferred_items: list[dict[str, Any]] = []

        root = QHBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        self.splitter = QSplitter(Qt.Orientation.Horizontal)
        root.addWidget(self.splitter)

        self.left_wrap = QWidget()
        left_lay = QVBoxLayout(self.left_wrap)
        left_lay.setContentsMargins(18, 14, 14, 10)
        left_lay.setSpacing(10)

        hdr = QHBoxLayout()
        hdr.setSpacing(8)
        title = QLabel("Centru Operațional")
        title.setStyleSheet("font-size: 22px; font-weight: 600;")
        hdr.addWidget(title)
        hdr.addStretch(1)

        if hasattr(self.backend, "create_operator_mandate"):
            self.btn_new_mandate = QPushButton("+ Mandat nou")
            self.btn_new_mandate.setObjectName("PrimaryBtn")
            self.btn_new_mandate.clicked.connect(self._on_new_mandate)
            hdr.addWidget(self.btn_new_mandate)

        self.batch_btn = QPushButton("Acțiuni")
        self.batch_btn.setIcon(svg_icon("more", TEXT_SECONDARY, 14))
        self.batch_btn.clicked.connect(self._open_batch_menu)
        hdr.addWidget(self.batch_btn)
        left_lay.addLayout(hdr)

        self.triage_panel = QFrame()
        self.triage_panel.setObjectName("OverviewAttention")
        self.triage_panel.setStyleSheet(
            f"QFrame#OverviewAttention {{ background: transparent; border: none; border-top: 1px solid {BORDER_SUBTLE}; }}"
        )
        tr_lay = QVBoxLayout(self.triage_panel)
        tr_lay.setContentsMargins(0, 8, 0, 4)
        tr_lay.setSpacing(5)

        tr_hdr = QHBoxLayout()
        self.triage_title = QLabel("De rezolvat acum")
        self.triage_title.setStyleSheet(f"color: {COLOR_WARN}; font-size: 12px; font-weight: 700; background: transparent; border: none;")
        tr_hdr.addWidget(self.triage_title, 1)

        self.deferred_btn = QPushButton("Inspectează răspuns tardiv")
        self.deferred_btn.setObjectName("GhostBtn")
        self.deferred_btn.setStyleSheet(f"color: {ACCENT_MINT}; font-size: 11px; font-weight: 600;")
        self.deferred_btn.clicked.connect(self.open_first_deferred_reply)
        self.deferred_btn.setVisible(False)
        tr_hdr.addWidget(self.deferred_btn)
        tr_lay.addLayout(tr_hdr)

        self.triage_list = QListWidget()
        self.triage_list.setAccessibleName("Misiuni care necesită atenție")
        self.triage_list.setMaximumHeight(112)
        self.triage_list.setStyleSheet(
            "QListWidget { background: transparent; border: none; }"
            f"QListWidget::item {{ color: {TEXT_PRIMARY}; padding: 4px 6px; border-radius: 5px; font-size: 11.5px; }}"
            "QListWidget::item:hover { background: rgba(255,255,255,0.06); }"
        )
        self.triage_list.itemClicked.connect(self._on_triage_clicked)
        tr_lay.addWidget(self.triage_list)
        self.triage_panel.setVisible(False)
        left_lay.addWidget(self.triage_panel)

        self.kpi_grid = QGridLayout()
        self.kpi_grid.setSpacing(8)
        self.kpis: dict[str, KpiButton] = {
            "active": KpiButton("active", "În lucru", COLOR_INFO),
            "ready": KpiButton("ready", "Rezultate gata", ACCENT_MINT),
            "reported": KpiButton("reported", "Raportate", TEXT_PRIMARY),
            "attention": KpiButton("attention", "Necesită atenție", COLOR_ERR),
        }
        for k, btn in self.kpis.items():
            btn.clicked.connect(lambda _chk, key=k: self._toggle_bucket(key))
        self.kpis["attention"].setToolTip("Include erori, blocaje, anulări și stări necunoscute.")
        self._layout_kpis(cols=4)
        left_lay.addLayout(self.kpi_grid)

        self.now_btn = QPushButton("Ce face NEXUS acum: —")
        self.now_btn.setObjectName("GhostBtn")
        self.now_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.now_btn.setStyleSheet(f"text-align: left; color: {ACCENT_MINT}; font-size: 12px; font-weight: 600; padding: 2px 2px;")
        self.now_btn.clicked.connect(self.open_diagnostic_requested.emit)
        left_lay.addWidget(self.now_btn)

        self.quota_panel = QuotaPanel()
        left_lay.addWidget(self.quota_panel)
        self._refresh_quota()
        self._quota_timer = QTimer(self)
        self._quota_timer.timeout.connect(self._refresh_quota)
        self._quota_timer.start(1000)

        self.stats_lbl = QLabel("")
        self.stats_lbl.setWordWrap(True)
        self.stats_lbl.setStyleSheet(f"color: {TEXT_MUTED}; font-size: 11px; padding: 0px 2px;")
        left_lay.addWidget(self.stats_lbl)

        filt = QHBoxLayout()
        filt.setSpacing(6)
        self.search_edit = QLineEdit()
        self.search_edit.setAccessibleName("Caută misiuni")
        self.search_edit.setPlaceholderText("Caută după ID, titlu, prompt sau agent…")
        self.search_edit.textChanged.connect(self.refresh)
        filt.addWidget(self.search_edit, 1)

        self.btn_state_filt = QPushButton("Stare: Toate")
        self.btn_state_filt.clicked.connect(self._pick_state_filter)
        filt.addWidget(self.btn_state_filt)

        self.btn_agent_filt = QPushButton("Agent: Toți")
        self.btn_agent_filt.clicked.connect(self._pick_agent_filter)
        filt.addWidget(self.btn_agent_filt)

        self.btn_trace = QPushButton("Neural Flow")
        self.btn_trace.setObjectName("GhostBtn")
        self.btn_trace.setToolTip("Deschide harta Neural Flow focalizată pe misiunea selectată")
        self.btn_trace.clicked.connect(self._open_selected_trace)
        filt.addWidget(self.btn_trace)

        self.clear_filter_btn = QPushButton("Resetează filtre")
        self.clear_filter_btn.setObjectName("GhostBtn")
        self.clear_filter_btn.setVisible(False)
        self.clear_filter_btn.clicked.connect(self._clear_all_filters)
        filt.addWidget(self.clear_filter_btn)
        left_lay.addLayout(filt)

        self.list_title = QLabel("Toate misiunile")
        self.list_title.setStyleSheet(f"color: {TEXT_SECONDARY}; font-size: 11.5px; font-weight: 600;")
        left_lay.addWidget(self.list_title)

        self.mission_list = QListWidget()
        self.mission_list.setAccessibleName("Lista misiunilor")
        self.mission_list.currentItemChanged.connect(self._on_item_selected)
        left_lay.addWidget(self.mission_list, 1)

        self.right_stack = QStackedWidget()
        self.inspector = MissionInspectorWidget(self.backend)
        self.inspector.close_requested.connect(lambda: self.right_stack.setVisible(False))
        self.inspector.explain_error_requested.connect(self.explain_error_requested.emit)
        self.right_stack.addWidget(self.inspector)

        self.deferred_inspector = DeferredReplyInspectorWidget(self.backend)
        self.deferred_inspector.close_requested.connect(lambda: self.right_stack.setVisible(False))
        self.deferred_inspector.resolved.connect(self._on_deferred_resolved)
        self.right_stack.addWidget(self.deferred_inspector)

        self.splitter.addWidget(self.left_wrap)
        self.splitter.addWidget(self.right_stack)
        self.splitter.setSizes([640, 380])
        self.right_stack.setVisible(False)
        self.left_wrap.installEventFilter(self)
        self.set_compact_width(self._compact_window_hint)

        self.backend.missions_changed.connect(self._refresh_if_visible)
        self.refresh()

    def _layout_kpis(self, cols: int) -> None:
        while self.kpi_grid.count():
            self.kpi_grid.takeAt(0)
        for idx, btn in enumerate(self.kpis.values()):
            self.kpi_grid.addWidget(btn, idx // cols, idx % cols)

    def eventFilter(self, watched, event):
        if watched is self.left_wrap and event.type() == QEvent.Type.Resize:
            self.set_compact_width(self._compact_window_hint)
        return super().eventFilter(watched, event)

    def set_compact_width(self, narrow: bool) -> None:
        self._compact_window_hint = narrow
        narrow = narrow or self.left_wrap.width() < 640
        if narrow != self._compact_mode:
            self._compact_mode = narrow
            self._layout_kpis(cols=2 if narrow else 4)

    def _has_active_filters(self) -> bool:
        return bool(
            self._active_bucket is not None
            or self._state_filter != "Toate"
            or self._agent_filter != "Toți"
            or self.search_edit.text().strip()
        )

    def _clear_all_filters(self) -> None:
        self._active_bucket = None
        self._state_filter = "Toate"
        self._agent_filter = "Toți"
        self.btn_state_filt.setText("Stare: Toate")
        self.btn_agent_filt.setText("Agent: Toți")
        self.search_edit.blockSignals(True)
        self.search_edit.clear()
        self.search_edit.blockSignals(False)
        for btn in self.kpis.values():
            btn.blockSignals(True)
            btn.setChecked(False)
            btn._apply_style(False)
            btn.blockSignals(False)
        self.refresh()

    def _toggle_bucket(self, key: str | None) -> None:
        if key is None or self._active_bucket == key:
            self._active_bucket = None
        else:
            self._active_bucket = key
        for k, btn in self.kpis.items():
            active = (k == self._active_bucket)
            btn.blockSignals(True)
            btn.setChecked(active)
            btn._apply_style(active)
            btn.blockSignals(False)
        self.refresh()

    def _pick_state_filter(self) -> None:
        menu = QMenu(self)
        states = ["Toate", "PENDING_APPROVAL", "APPROVED", "DISPATCHED", "WAITING", "RESULT_READY", "UNCERTAIN", "REPORTED", "BLOCKED", "FAILED", "CANCELLED"]
        for s in states:
            act = menu.addAction(s)
            act.setCheckable(True)
            act.setChecked(s == self._state_filter)
            act.triggered.connect(lambda _=False, val=s: self._set_state_filter(val))
        menu.exec(self.btn_state_filt.mapToGlobal(self.btn_state_filt.rect().bottomLeft()))

    def _set_state_filter(self, val: str) -> None:
        self._state_filter = val
        self.btn_state_filt.setText(f"Stare: {val}")
        self.refresh()

    def _pick_agent_filter(self) -> None:
        missions = self.backend.store.list_missions()
        agents = sorted({m.get("agent", "") for m in missions if m.get("agent")})
        menu = QMenu(self)
        for a in ["Toți", *agents]:
            act = menu.addAction(a)
            act.setCheckable(True)
            act.setChecked(a == self._agent_filter)
            act.triggered.connect(lambda _=False, val=a: self._set_agent_filter(val))
        menu.exec(self.btn_agent_filt.mapToGlobal(self.btn_agent_filt.rect().bottomLeft()))

    def _set_agent_filter(self, val: str) -> None:
        self._agent_filter = val
        self.btn_agent_filt.setText(f"Agent: {val}")
        self.refresh()

    def _open_selected_trace(self) -> None:
        cur = self.mission_list.currentItem()
        mid = cur.data(Qt.ItemDataRole.UserRole) if cur else None
        self.trace_mission_requested.emit(str(mid or ""))

    def _open_batch_menu(self) -> None:
        menu = QMenu(self)
        if hasattr(self.backend, "create_operator_mandate"):
            act_new = menu.addAction("Mandat nou (Operator / Coordonator)…")
            act_new.triggered.connect(self._on_new_mandate)
            menu.addSeparator()
        act_app = menu.addAction("Aprobă toate misiunile în așteptare")
        act_app.triggered.connect(lambda: (self.backend.store.approve_all(), self.backend.missions_changed.emit()))
        act_archive = menu.addAction("Redeschide răspuns arhivat…")
        act_archive.triggered.connect(self._reopen_archived_reply)
        act_diag = menu.addAction("Deschide Brain Interface")
        act_diag.triggered.connect(self.open_diagnostic_requested.emit)
        menu.exec(self.batch_btn.mapToGlobal(self.batch_btn.rect().bottomRight()))

    def _reopen_archived_reply(self) -> None:
        try:
            items = archived_replies_for_review(self.backend.store)
            if not items:
                self.backend.status_message.emit("Nu există răspunsuri arhivate eligibile pentru redeschidere.")
                return
            labels = [f"{item['report_id']} · {item['response_hash']}" for item in items]
            chosen, ok = QInputDialog.getItem(self, "Redeschide răspuns arhivat",
                "Alege dovada locală pentru verificare manuală (fără trimitere):", labels, 0, False)
            if not ok or chosen not in labels:
                return
            item = items[labels.index(chosen)]
            if not reopen_archived_reply(self.backend.store, item['report_id'], item['response_hash']):
                self.backend.status_message.emit("Dovada nu mai este eligibilă; nimic nu a fost modificat.")
                return
            self.backend.missions_changed.emit()
            self.refresh()
            # Select the exact response instead of the first response in its group.
            pending = self.backend.deferred_replies_for_review()
            match = next((r for r in pending if r['report_id'] == item['report_id']
                          and r['response_hash'] == item['response_hash']), None)
            if match:
                self.deferred_inspector.set_deferred_item(match)
                self.right_stack.setCurrentWidget(self.deferred_inspector)
                self.right_stack.setVisible(True)
            self.backend.status_message.emit("Răspuns readus la verificare manuală. Arhiva păstrată; nicio livrare confirmată.")
        except Exception as exc:
            from nexus_redaction import redact_secrets
            QMessageBox.warning(self, "Redeschidere indisponibilă", redact_secrets(str(exc))[:300])

    def _on_new_mandate(self) -> None:
        dlg = NewMandateDialog(self, getattr(self, "backend", None))
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return
        try:
            mid = self.backend.create_operator_mandate(
                mission_id=dlg.id_edit.text().strip() or None,
                title=dlg.title_edit.text().strip(),
                agent=dlg.agent_cb.currentText(),
                scope=dlg.scope_cb.currentText(),
                prompt=dlg.prompt_edit.toPlainText(),
                auto_approve=dlg.auto_approve_chk.isChecked(),
            )
            self.refresh()
            self.focus_mission(mid)
        except Exception as exc:
            QMessageBox.warning(self, "Mandat invalid", str(exc))

    def focus_mission(self, mid: str, *, focus_diagnostic: bool = False) -> None:
        if not mid:
            return
        self.right_stack.setCurrentWidget(self.inspector)
        self.right_stack.setVisible(True)
        self.inspector.set_mission(mid, focus_diagnostic=focus_diagnostic)
        for i in range(self.mission_list.count()):
            it = self.mission_list.item(i)
            if it and it.data(Qt.ItemDataRole.UserRole) == mid:
                self.mission_list.setCurrentItem(it)
                break

    def open_first_deferred_reply(self, report_id="") -> None:
        pending = self.backend.deferred_replies_for_review() if hasattr(self.backend, "deferred_replies_for_review") else []
        if isinstance(report_id, str) and report_id:
            pending = [item for item in pending if item["report_id"] == report_id]
            if not pending:
                self.deferred_inspector.set_deferred_item(None)
                self.backend.status_message.emit("Răspunsul selectat nu mai este disponibil pentru verificare.")
        if not pending:
            self.refresh()
            return
        if len(pending) > 1 and isinstance(report_id, str) and report_id:
            labels = [str(item['response_hash']) for item in pending]
            chosen, ok = QInputDialog.getItem(self, "Alege răspunsul conservat", "SHA-256 răspuns:", labels, 0, False)
            if not ok:
                return
            pending = [item for item in pending if item['response_hash'] == chosen]
        self.deferred_inspector.set_deferred_item(pending[0])
        self.right_stack.setCurrentWidget(self.deferred_inspector)
        self.right_stack.setVisible(True)

    def _review_deferred_reply(self) -> None:
        """Compatibility modal helper preserved for automated UI tests."""
        pending = self.backend.deferred_replies_for_review() if hasattr(self.backend, "deferred_replies_for_review") else []
        if not pending:
            self.refresh()
            return
        item = pending[0]
        dlg = QDialog(self)
        dlg.setWindowTitle("Verifică răspunsul tardiv")
        dlg.resize(640, 480)
        layout = QVBoxLayout(dlg)
        info = summarize_deferred_reply(item)
        layout.addWidget(QLabel(f"Raport: {info['report_id']} · {info['parse_note']}"))
        response = QPlainTextEdit()
        response.setReadOnly(True)
        response.setPlainText(info["response_redacted"])
        layout.addWidget(response, 1)
        verified = QCheckBox("Am verificat proveniența răspunsului în conversația Coordonatorului")
        layout.addWidget(verified)
        buttons = QHBoxLayout()
        buttons.addStretch(1)
        cancel = QPushButton("Închide")
        cancel.clicked.connect(dlg.reject)
        confirm = QPushButton("Confirmă după verificare")
        confirm.setObjectName("PrimaryBtn")
        confirm.setEnabled(False)
        layout.addWidget(QLabel(item.get('provenance_detail') or 'Proveniență neverificată.'))
        verified.toggled.connect(lambda checked: confirm.setEnabled(checked and bool(item.get('can_review'))))
        confirm.clicked.connect(dlg.accept)
        buttons.addWidget(cancel)
        buttons.addWidget(confirm)
        layout.addLayout(buttons)
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return
        try:
            self.backend.reconcile_deferred_reply(item["report_id"], item["response_hash"], item["conversation_url"])
        except (ValueError, KeyError, TypeError) as exc:
            QMessageBox.warning(self, "Verificare necesară", str(exc))
        self.refresh()

    def _on_deferred_resolved(self) -> None:
        pending = self.backend.deferred_replies_for_review() if hasattr(self.backend, "deferred_replies_for_review") else []
        if pending:
            self.deferred_inspector.set_deferred_item(pending[0])
        else:
            self.right_stack.setVisible(False)
        self.refresh()

    def _on_triage_clicked(self, item: QListWidgetItem) -> None:
        payload = item.data(Qt.ItemDataRole.UserRole)
        if not isinstance(payload, dict):
            return
        if payload.get("kind") == "deferred":
            self.deferred_inspector.set_deferred_item(payload["item"])
            self.right_stack.setCurrentWidget(self.deferred_inspector)
            self.right_stack.setVisible(True)
        elif payload.get("kind") == "mission":
            self.focus_mission(str(payload["mid"]), focus_diagnostic=True)

    def _refresh_if_visible(self):
        if self.isVisible():
            self.refresh()

    def showEvent(self, event):
        super().showEvent(event)
        self.refresh()

    def _refresh_quota(self) -> None:
        ap = getattr(self.backend, 'autopilot', None)
        self.quota_panel.set_rows(quota_details(getattr(ap, 'quota', None)))

    def refresh(self) -> None:
        missions = self.backend.store.list_missions()
        counts = {k: 0 for k in BUCKET_STATES}
        for m in missions:
            counts[mission_bucket(m.get("state"))] += 1

        for k, btn in self.kpis.items():
            btn.set_count(counts[k])

        self._deferred_items = (
            self.backend.deferred_replies_for_review()
            if hasattr(self.backend, "deferred_replies_for_review")
            else []
        )
        issue_missions = [
            m for m in missions
            if (m.get("state") or "").upper() in ("UNCERTAIN", "BLOCKED", "FAILED")
            and m.get("source") not in ("ui:local_chat", "chat_ui")
        ]
        triage_key = (self._deferred_items, [(m["id"], m["updated"], m.get("error"), m["state"], m.get("actual_executor"))
                                             for m in issue_missions[:8]], len(issue_missions))
        if triage_key != getattr(self, "_triage_key", None):
            self._update_triage(issue_missions)
            self._triage_key = triage_key
        self._update_mission_list(missions)

    def _update_triage(self, issue_missions):
        self.triage_list.clear()
        for d_item in self._deferred_items:
            info = summarize_deferred_reply(d_item)
            it = QListWidgetItem(f"📨 Răspuns tardiv ({info['report_id']}) — {info['parse_note']}  [Click pentru rezolvare]")
            it.setData(Qt.ItemDataRole.UserRole, {"kind": "deferred", "item": d_item})
            it.setForeground(QColor(COLOR_WARN))
            self.triage_list.addItem(it)
        for im in issue_missions[:8]:
            err_line = _clean_title((im.get("error") or f"Stare {im.get('state')}"))[:95]
            it = QListWidgetItem(f"⚠ {im['id']} ({im.get('actual_executor') or im.get('agent')}) · {im.get('state')} — {err_line}")
            it.setData(Qt.ItemDataRole.UserRole, {"kind": "mission", "mid": im["id"]})
            it.setForeground(QColor(COLOR_ERR if im.get("state") == "FAILED" else COLOR_WARN))
            self.triage_list.addItem(it)

        total_triage = len(self._deferred_items) + len(issue_missions)
        self.triage_panel.setVisible(total_triage > 0)
        self.deferred_btn.setVisible(bool(self._deferred_items))
        if self._deferred_items:
            self.deferred_btn.setText(f"Inspectează răspuns tardiv ({len(self._deferred_items)})")
        if total_triage:
            self.triage_title.setText(
                f"De rezolvat acum ({total_triage}) — click pe orice rând pentru detalii complete și acțiuni 1-click"
            )

    def _update_mission_list(self, missions):
        stats = self.backend.store.get_operational_stats()
        avg_s = stats.get("avg_duration_s", 0.0)
        self.stats_lbl.setText(
            f"Misiuni unice: {stats.get('unique_missions', 0)} · "
            f"Execuții: {stats.get('total_executions', 0)} · "
            f"Retry-uri: {stats.get('total_retries', 0)} · "
            f"Fallback-uri: {stats.get('fallbacks', 0)} · "
            f"Duplicate prevenite: {stats.get('duplicates_prevented', 0)} · "
            f"Durată medie: {avg_s:.1f}s"
        )

        q = self.search_edit.text().strip().lower()
        filtered = []
        for m in missions:
            st = (m.get("state") or "").upper()
            if self._active_bucket and mission_bucket(m.get("state")) != self._active_bucket:
                continue
            if self._state_filter != "Toate" and st != self._state_filter:
                continue
            if self._agent_filter != "Toți" and m.get("agent") != self._agent_filter:
                continue
            if q:
                hay = f"{m['id']} {m.get('title', '')} {m.get('prompt', '')} {m.get('agent', '')} {m.get('error', '')}".lower()
                if q not in hay:
                    continue
            filtered.append(m)

        self.clear_filter_btn.setVisible(self._has_active_filters())
        if self._active_bucket:
            self.list_title.setText(f"Filtru activ: {self.kpis[self._active_bucket].title} ({len(filtered)})")
        else:
            self.list_title.setText(f"Misiuni ({len(filtered)})")

        sel_id = self.mission_list.currentItem().data(Qt.ItemDataRole.UserRole) if self.mission_list.currentItem() else None
        ap = self.backend.autopilot
        dec = getattr(ap, "last_decision", ap.status_text) or "Oprit"
        self.now_btn.setText(f"Ce face NEXUS acum: {dec}  →  Deschide Brain Interface")

        # Repeated snapshots and unrelated signals must preserve selection and scroll.
        key = [(m['id'], m.get('updated'), m['state'], m.get('title'), m.get('prompt'),
                m.get('agent'), m.get('model'), m.get('actual_executor'), m.get('error')) for m in filtered[:200]]
        if key == getattr(self, '_list_key', None):
            if self.right_stack.isVisible() and self.right_stack.currentWidget() is self.inspector and sel_id:
                self.inspector.set_mission(sel_id)
            return
        self.mission_list.clear()
        for m in filtered[:200]:
            title = _clean_title(m.get("title") or m.get("prompt") or m["id"])
            if len(title) > 74:
                title = title[:73] + "…"
            ag = m.get("actual_executor") or m.get("agent", "")
            model_txt = f" · {m.get('model')}" if m.get("model") else ""
            st = m.get("state", "")
            err_raw = _clean_title(m.get("error") or "")
            second_line = f"⚠ {err_raw[:92]}" if (err_raw and st in ("BLOCKED", "FAILED", "UNCERTAIN")) else title
            item = QListWidgetItem(f"{m['id']}  ·  {ag}{model_txt}  ·  {st}\n{second_line}")
            item.setData(Qt.ItemDataRole.UserRole, m["id"])
            item.setToolTip((m.get("error") or m.get("prompt") or "")[:600])
            if st in ("BLOCKED", "FAILED", "UNCERTAIN"):
                item.setForeground(QColor(COLOR_WARN))
            self.mission_list.addItem(item)
            if m["id"] == sel_id:
                self.mission_list.setCurrentItem(item)
        self._list_key = key

        if self.right_stack.isVisible() and self.right_stack.currentWidget() is self.inspector and sel_id:
            self.inspector.set_mission(sel_id)

    def _on_item_selected(self, cur: QListWidgetItem | None, _prev: QListWidgetItem | None) -> None:
        if not cur:
            return
        mid = cur.data(Qt.ItemDataRole.UserRole)
        if mid:
            self.right_stack.setCurrentWidget(self.inspector)
            self.right_stack.setVisible(True)
            self.inspector.set_mission(mid)
            self.mission_activated.emit(mid)
