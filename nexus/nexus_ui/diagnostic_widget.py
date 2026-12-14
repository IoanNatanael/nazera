"""Diagnostic Live Studio — Neural Flow (default), Execution Timeline, Messages, Incidents, and System Health."""

from __future__ import annotations

import json
from pathlib import Path
import time
import uuid
from typing import Any

from PySide6.QtCore import QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QFont, QPainter, QPen
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMenu,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QSplitter,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from nexus_observability import DiagnosticFilters, WATCHLIST_PRESETS, format_duration_mmss
from nexus_ui.components import PillBadge, format_ts
from nexus_ui.brain_stream import BrainStream
from nexus_ui.backend import redact_secrets
from nexus_ui.neural_flow import NeuralFlowWidget
from nexus_ui.theme import (
    ACCENT_MINT,
    BG_MAIN,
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
)

COLOR_UNCERTAIN = "#B89CE1"


def _status_color(st: str) -> str:
    s = (st or "").upper()
    if s in ("HEALTHY", "READY", "RESULT_READY", "CONFIRMAT", "REPORTED"):
        return ACCENT_MINT
    if s in ("RUNNING", "GENERATING", "TRANSMIS"):
        return COLOR_INFO
    if s in ("DEGRADED", "WAITING", "BLOCKED", "STALE", "WARN"):
        return COLOR_WARN
    if s in ("UNAVAILABLE", "FAILED", "ERR", "ERROR"):
        return COLOR_ERR
    if s in ("UNCERTAIN", "INCERT"):
        return COLOR_UNCERTAIN
    return TEXT_MUTED


class WaterfallCanvas(QWidget):
    """Native QPainter waterfall trace canvas for Execution Timeline."""

    span_selected = Signal(dict)

    ROW_H = 30
    LABEL_W = 190

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._spans: list[dict[str, Any]] = []
        self._zoom = 1.0
        self._selected_id = ""
        self.setMinimumHeight(240)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def set_spans(self, spans: list[dict[str, Any]], zoom: float = 1.0) -> None:
        self._spans = spans
        self._zoom = max(0.5, min(4.0, zoom))
        base_w = max(620, int(760 * self._zoom))
        self.setMinimumWidth(base_w)
        self.setMinimumHeight(max(220, len(spans) * self.ROW_H + 44))
        self.update()

    def paintEvent(self, _event: Any) -> None:
        p = QPainter(self)
        p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.TextAntialiasing)
        p.fillRect(self.rect(), QColor(BG_MAIN))

        if not self._spans:
            p.setPen(QColor(TEXT_MUTED))
            p.setFont(QFont("Segoe UI", 10))
            p.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, "Nicio operație cu interval temporal măsurabil (start/end) pentru filtrul curent.")
            p.end()
            return

        t_min = min(s["start_ts"] for s in self._spans)
        t_max = max(s["end_ts"] for s in self._spans)
        span_total = max(1.0, t_max - t_min)
        track_x = self.LABEL_W + 12
        track_w = max(180, self.width() - track_x - 24)

        # Header time ruler
        p.setPen(QColor(TEXT_MUTED))
        p.setFont(QFont("Segoe UI", 8))
        p.drawText(12, 18, "Agent · Misiune")
        for tick in range(5):
            frac = tick / 4.0
            tx = int(track_x + frac * track_w)
            rel_s = frac * span_total
            p.setPen(QPen(QColor(BORDER_SUBTLE), 1))
            p.drawLine(tx, 24, tx, self.height() - 8)
            p.setPen(QColor(TEXT_MUTED))
            p.drawText(tx - 18, 18, f"+{format_duration_mmss(rel_s)}")

        for idx, sp in enumerate(self._spans):
            y = 30 + idx * self.ROW_H
            is_sel = sp["span_id"] == self._selected_id
            if is_sel:
                p.fillRect(QRectF(0, y - 2, self.width(), self.ROW_H), QColor(BG_SELECTED))

            # Label
            p.setPen(QColor(TEXT_PRIMARY if is_sel else TEXT_SECONDARY))
            p.setFont(QFont("Segoe UI", 8, QFont.Weight.DemiBold if is_sel else QFont.Weight.Normal))
            p.drawText(QRectF(12, y, self.LABEL_W - 8, self.ROW_H - 4), Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, sp["label"][:26])

            # Bar
            x0 = track_x + ((sp["start_ts"] - t_min) / span_total) * track_w
            x1 = track_x + ((sp["end_ts"] - t_min) / span_total) * track_w
            bw = max(8.0, x1 - x0)
            col = QColor(_status_color(sp["state"]))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(col)
            bar_rect = QRectF(x0, y + 5, bw, self.ROW_H - 12)
            p.drawRoundedRect(bar_rect, 4.0, 4.0)

            dur_lbl = f"{format_duration_mmss(sp['duration_s'])}{' (activ)' if sp.get('ongoing') else ''}"
            p.setPen(QColor(TEXT_PRIMARY))
            p.setFont(QFont("Segoe UI", 7))
            p.drawText(QRectF(x0 + bw + 6, y, 110, self.ROW_H - 4), Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, dur_lbl)

        p.end()

    def mousePressEvent(self, event: Any) -> None:
        if event.button() == Qt.MouseButton.LeftButton and self._spans:
            idx = int((event.position().y() - 30) // self.ROW_H)
            if 0 <= idx < len(self._spans):
                sp = self._spans[idx]
                self._selected_id = sp["span_id"]
                self.update()
                self.span_selected.emit(sp)
        super().mousePressEvent(event)


class DiagnosticLiveWidget(QWidget):
    """Unified Diagnostic Live Studio with Neural Flow (default), Timeline, Messages, Incidents & System."""

    configure_agent_requested = Signal(str)
    open_local_agent_requested = Signal()
    open_mission_requested = Signal(str)

    PERSPECTIVES = (
        ("neural", "Neural Flow"),
        ("timeline", "Timeline"),
        ("messages", "Mesaje"),
        ("incidents", "Incidente"),
        ("system", "System"),
        ("stream", "Conversație Live"),
    )

    def __init__(self, backend: Any, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.backend = backend
        self._perspective = "stream"
        self._trace_mode = "simplificat"
        self._msg_submode = "comms"  # comms | trace | decisions
        self._frozen = False
        self._frozen_baseline_count = 0
        self._tl_zoom = 1.0

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # 1. Top perspective + compact health + Live/Freeze + Export header
        top_bar = QFrame()
        top_bar.setFixedHeight(38)
        top_bar.setStyleSheet(f"background-color: {BG_MAIN}; border-bottom: 1px solid {BORDER_SUBTLE};")
        t_lay = QHBoxLayout(top_bar)
        t_lay.setContentsMargins(12, 4, 12, 4)
        t_lay.setSpacing(6)

        self.persp_btns: dict[str, QPushButton] = {}
        for key, label in (("stream", "Conversație Live"), ("neural", "Neural Flow")):
            b = QPushButton(label)
            b.setCheckable(True)
            b.setFixedHeight(26)
            b.clicked.connect(lambda _=False, k=key: self.set_perspective(k))
            t_lay.addWidget(b)
            self.persp_btns[key] = b

        self.details_btn = QPushButton("Detalii ▾")
        self.details_btn.setObjectName("GhostBtn")
        details_menu = QMenu(self.details_btn)
        for key, label in self.PERSPECTIVES:
            if key not in ("stream", "neural"):
                details_menu.addAction(label).triggered.connect(lambda _=False, k=key: self.set_perspective(k))
        self.details_btn.setMenu(details_menu)
        t_lay.addWidget(self.details_btn)
        t_lay.addSpacing(8)

        # Compact filter toggle (keeps Conversație Live clean; auto-shown in other views)
        self.filters_toggle_btn = QPushButton("Filtre")
        self.filters_toggle_btn.setObjectName("GhostBtn")
        self.filters_toggle_btn.setCheckable(True)
        self.filters_toggle_btn.setFixedHeight(24)
        self.filters_toggle_btn.setToolTip("Arată/ascunde filtrele de agent, misiune și căutare")
        self.filters_toggle_btn.toggled.connect(self._sync_filter_visibility)
        t_lay.addWidget(self.filters_toggle_btn)

        # Shared global filters
        self.agent_filter = QComboBox()
        self.agent_filter.setFixedHeight(24)
        self.agent_filter.addItem("Agent: Toți", "")
        self.agent_filter.currentIndexChanged.connect(self.refresh_force)
        t_lay.addWidget(self.agent_filter)

        self.mission_filter = QLineEdit()
        self.mission_filter.setPlaceholderText("ID misiune…")
        self.mission_filter.setToolTip("Potrivire exactă după ID-ul misiunii")
        self.mission_filter.setFixedWidth(96)
        self.mission_filter.setFixedHeight(24)
        self.mission_filter.setStyleSheet("padding: 2px 6px; font-size: 11px;")
        self.mission_filter.textChanged.connect(self._on_mission_filter_edited)
        t_lay.addWidget(self.mission_filter)

        self.watchlist_cb = QComboBox()
        self.watchlist_cb.setFixedHeight(24)
        self.watchlist_cb.setToolTip("Restrânge categoriile din Mesaje și exportul de evenimente")
        for w_name in WATCHLIST_PRESETS:
            self.watchlist_cb.addItem(f"Watch: {w_name}", w_name)
        saved_wl = self.backend.store.get_setting("diag_watchlist", "Toate") if not getattr(self.backend, "_closed", False) else "Toate"
        wl_idx = self.watchlist_cb.findData(saved_wl)
        if wl_idx >= 0:
            self.watchlist_cb.setCurrentIndex(wl_idx)
        self.watchlist_cb.currentIndexChanged.connect(self._on_watchlist_changed)
        self.watchlist_cb.hide()
        t_lay.addWidget(self.watchlist_cb)

        self.search_filter = QLineEdit()
        self.search_filter.setPlaceholderText("Caută…")
        self.search_filter.setFixedWidth(110)
        self.search_filter.setFixedHeight(24)
        self.search_filter.setStyleSheet("padding: 2px 6px; font-size: 11px;")
        self.search_filter.textChanged.connect(self.refresh_force)
        t_lay.addWidget(self.search_filter)

        t_lay.addStretch(1)

        self.health_summary_btn = QPushButton("● System Health")
        self.health_summary_btn.setObjectName("GhostBtn")
        self.health_summary_btn.clicked.connect(lambda: self.set_perspective("system"))
        t_lay.addWidget(self.health_summary_btn)

        self.btn_freeze = QPushButton("● Live")
        self.btn_freeze.setCheckable(True)
        self.btn_freeze.setFixedHeight(24)
        self.btn_freeze.setToolTip("Îngheață vizualizarea curentă fără a opri motorul NEXUS")
        self.btn_freeze.clicked.connect(self._toggle_freeze)
        t_lay.addWidget(self.btn_freeze)

        self.btn_export = QPushButton("Export")
        self.btn_export.setObjectName("GhostBtn")
        self.btn_export.setFixedHeight(24)
        self.btn_export.clicked.connect(self._open_export_menu)
        t_lay.addWidget(self.btn_export)

        root.addWidget(top_bar)

        # 2. Perspectives Stack
        self.stack = QStackedWidget()
        root.addWidget(self.stack, 1)

        # --- Page 0: Neural Flow (Default centerpiece!) ---
        self.neural_flow = NeuralFlowWidget(self.backend)
        self.neural_flow.mission_filter_changed.connect(self._sync_mission_from_map)
        self.neural_flow.navigate_perspective.connect(self._on_neural_navigate)
        self.neural_flow.configure_agent_requested.connect(self.configure_agent_requested.emit)
        self.neural_flow.open_local_agent_requested.connect(self.open_local_agent_requested.emit)
        self.neural_flow.open_mission_requested.connect(self.open_mission_requested.emit)
        self.stack.addWidget(self.neural_flow)

        # --- Page 1: Execution Timeline (Waterfall + State Inspector) ---
        tl_page = QWidget()
        tl_lay = QVBoxLayout(tl_page)
        tl_lay.setContentsMargins(10, 8, 10, 8)
        tl_lay.setSpacing(6)

        tl_bar = QHBoxLayout()
        tl_bar.addWidget(QLabel("Execution Timeline (operații cu start/durată măsurate)"))
        tl_bar.addStretch(1)
        btn_tl_out = QPushButton("Zoom −")
        btn_tl_out.setObjectName("GhostBtn")
        btn_tl_out.clicked.connect(lambda: self._set_tl_zoom(self._tl_zoom - 0.25))
        tl_bar.addWidget(btn_tl_out)
        btn_tl_in = QPushButton("Zoom +")
        btn_tl_in.setObjectName("GhostBtn")
        btn_tl_in.clicked.connect(lambda: self._set_tl_zoom(self._tl_zoom + 0.25))
        tl_bar.addWidget(btn_tl_in)
        btn_tl_nf = QPushButton("Vezi în Neural Flow")
        btn_tl_nf.setObjectName("GhostBtn")
        btn_tl_nf.clicked.connect(lambda: self.set_perspective("neural"))
        tl_bar.addWidget(btn_tl_nf)
        tl_lay.addLayout(tl_bar)

        tl_split = QSplitter(Qt.Orientation.Horizontal)
        self.tl_scroll = QScrollArea()
        self.tl_scroll.setWidgetResizable(True)
        self.tl_scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.tl_canvas = WaterfallCanvas()
        self.tl_canvas.span_selected.connect(self._on_timeline_span_selected)
        self.tl_scroll.setWidget(self.tl_canvas)
        tl_split.addWidget(self.tl_scroll)

        self.tl_inspector = QPlainTextEdit()
        self.tl_inspector.setReadOnly(True)
        self.tl_inspector.setMinimumWidth(260)
        self.tl_inspector.setStyleSheet(f"background-color: {BG_SIDEBAR}; border: none; font-family: Consolas, monospace; font-size: 11px;")
        tl_split.addWidget(self.tl_inspector)
        tl_split.setSizes([680, 300])
        tl_lay.addWidget(tl_split, 1)
        self.stack.addWidget(tl_page)

        # --- Page 2: Mesaje (Communication Inspector + Live Trace + Decision Inspector) ---
        msg_page = QWidget()
        msg_lay = QVBoxLayout(msg_page)
        msg_lay.setContentsMargins(10, 8, 10, 8)
        msg_lay.setSpacing(6)

        m_bar = QHBoxLayout()
        self.btn_sub_comms = QPushButton("Comunicații NEXUS ↔ Agenți")
        self.btn_sub_comms.setCheckable(True)
        self.btn_sub_comms.setChecked(True)
        self.btn_sub_comms.clicked.connect(lambda: self._set_msg_submode("comms"))
        m_bar.addWidget(self.btn_sub_comms)

        self.btn_sub_trace = QPushButton("Live Trace")
        self.btn_sub_trace.setCheckable(True)
        self.btn_sub_trace.clicked.connect(lambda: self._set_msg_submode("trace"))
        m_bar.addWidget(self.btn_sub_trace)

        self.btn_sub_dec = QPushButton("Decizii Orchestrator & AML")
        self.btn_sub_dec.setCheckable(True)
        self.btn_sub_dec.clicked.connect(lambda: self._set_msg_submode("decisions"))
        m_bar.addWidget(self.btn_sub_dec)

        m_bar.addSpacing(12)
        self.seg_btns: dict[str, QPushButton] = {}
        for k, t in (("simplificat", "Simplificat"), ("detaliat", "Detaliat"), ("raw", "Raw")):
            sb = QPushButton(t)
            sb.setCheckable(True)
            sb.setChecked(k == self._trace_mode)
            sb.setFixedHeight(22)
            sb.clicked.connect(lambda _=False, mode=k: self._set_trace_mode(mode))
            m_bar.addWidget(sb)
            self.seg_btns[k] = sb

        m_bar.addStretch(1)
        msg_lay.addLayout(m_bar)

        msg_split = QSplitter(Qt.Orientation.Horizontal)
        self.event_list = QListWidget()
        self.event_list.currentItemChanged.connect(self._on_msg_item_selected)
        msg_split.addWidget(self.event_list)

        m_insp_wrap = QFrame()
        m_insp_lay = QVBoxLayout(m_insp_wrap)
        m_insp_lay.setContentsMargins(8, 4, 8, 4)
        self.msg_insp_title = QLabel("Detalii comunicare / eveniment")
        self.msg_insp_title.setStyleSheet("font-size: 12px; font-weight: 600;")
        m_insp_lay.addWidget(self.msg_insp_title)
        self.insp_body = QPlainTextEdit()
        self.insp_body.setReadOnly(True)
        self.insp_body.setStyleSheet(f"background-color: {BG_SIDEBAR}; border: none; font-family: Consolas, monospace; font-size: 11px;")
        m_insp_lay.addWidget(self.insp_body, 1)
        btn_cp = QPushButton("Copiază mesaj")
        btn_cp.clicked.connect(lambda: QApplication.clipboard().setText(self.insp_body.toPlainText()))
        m_insp_lay.addWidget(btn_cp)
        msg_split.addWidget(m_insp_wrap)
        msg_split.setSizes([640, 320])
        msg_lay.addWidget(msg_split, 1)
        self.stack.addWidget(msg_page)

        # --- Page 3: Incidente (Incident Investigator + Snapshot Saver) ---
        inc_page = QWidget()
        inc_lay = QVBoxLayout(inc_page)
        inc_lay.setContentsMargins(10, 8, 10, 8)
        inc_lay.setSpacing(6)

        inc_split = QSplitter(Qt.Orientation.Horizontal)
        self.inc_list = QListWidget()
        self.inc_list.currentItemChanged.connect(self._on_incident_selected)
        inc_split.addWidget(self.inc_list)

        inc_right = QFrame()
        ir_lay = QVBoxLayout(inc_right)
        ir_lay.setContentsMargins(8, 4, 8, 4)
        self.inc_title = QLabel("Dosar Incident")
        self.inc_title.setStyleSheet("font-size: 13px; font-weight: 700;")
        ir_lay.addWidget(self.inc_title)
        self.inc_body = QPlainTextEdit()
        self.inc_body.setReadOnly(True)
        self.inc_body.setStyleSheet(f"background-color: {BG_SIDEBAR}; border: none; font-family: Consolas, monospace; font-size: 11px;")
        ir_lay.addWidget(self.inc_body, 1)

        ir_btns = QHBoxLayout()
        self.btn_inc_open_mission = QPushButton("Deschide misiunea")
        self.btn_inc_open_mission.clicked.connect(self._open_incident_mission)
        ir_btns.addWidget(self.btn_inc_open_mission)
        self.btn_inc_report = QPushButton("Gestionează raportul")
        self.btn_inc_report.setEnabled(False)
        self.btn_inc_report.clicked.connect(self._manage_incident_report)
        ir_btns.addWidget(self.btn_inc_report)
        btn_inc_nf = QPushButton("Evidențiază în Neural Flow")
        btn_inc_nf.clicked.connect(self._highlight_incident_in_neural_flow)
        ir_btns.addWidget(btn_inc_nf)
        btn_inc_snap = QPushButton("Salvează Snapshot Incident")
        btn_inc_snap.setObjectName("PrimaryBtn")
        btn_inc_snap.clicked.connect(self._save_selected_incident_snapshot)
        ir_btns.addWidget(btn_inc_snap)
        ir_lay.addLayout(ir_btns)

        inc_split.addWidget(inc_right)
        inc_split.setSizes([500, 460])
        inc_lay.addWidget(inc_split, 1)
        self.stack.addWidget(inc_page)

        # --- Page 4: System (System Health + Response Capture Monitor + Performance Profiler) ---
        sys_page = QWidget()
        sys_lay = QHBoxLayout(sys_page)
        sys_lay.setContentsMargins(10, 8, 10, 8)
        sys_lay.setSpacing(8)

        sys_split = QSplitter(Qt.Orientation.Horizontal)
        self.health_list = QListWidget()
        self.health_list.currentItemChanged.connect(self._on_health_selected)
        sys_split.addWidget(self.health_list)

        self.sys_detail = QPlainTextEdit()
        self.sys_detail.setReadOnly(True)
        self.sys_detail.setStyleSheet(f"background-color: {BG_SIDEBAR}; border: none; font-family: Consolas, monospace; font-size: 11px;")
        sys_split.addWidget(self.sys_detail)
        sys_split.setSizes([460, 500])
        sys_lay.addWidget(sys_split, 1)
        self.stack.addWidget(sys_page)

        self.brain_stream = BrainStream(self.backend)
        self.brain_stream.open_mission.connect(self.open_mission_requested.emit)
        self.brain_stream.focus_map.connect(self._focus_stream_on_map)
        self.brain_stream.refresh_requested.connect(self.refresh_force)
        self.stack.addWidget(self.brain_stream)
        self.stack.setCurrentIndex(len(self.PERSPECTIVES)-1)

        self._timer = QTimer(self)
        self._timer.setInterval(2200)
        self._frame_request = None
        self._frame_key = None
        self._live_visible = True
        if hasattr(self.backend, "diagnostic_frame_ready"):
            self.backend.diagnostic_frame_ready.connect(self._receive_frame)
        self._timer.timeout.connect(self.refresh)

        self._update_persp_styles()

    # ------------------------------------------------------------------
    # Lifecycle & Navigation
    # ------------------------------------------------------------------
    def start_live(self) -> None:
        self._live_visible = True
        if not self._timer.isActive():
            self._timer.start()
        self.refresh_force()

    def stop_live(self) -> None:
        self._live_visible = False
        self._frame_request = None
        self._frame_key = None
        self._timer.stop()
        self.neural_flow._pulse_timer.stop()

    def _sync_filter_visibility(self, *_args: Any) -> None:
        has_active_filter = bool(
            self.agent_filter.currentData()
            or self.mission_filter.text().strip()
            or self.search_filter.text().strip()
        )
        in_stream = (self._perspective == "stream")
        self.filters_toggle_btn.setVisible(in_stream)
        show_controls = (not in_stream) or self.filters_toggle_btn.isChecked() or has_active_filter
        self.agent_filter.setVisible(show_controls)
        self.mission_filter.setVisible(show_controls)
        self.search_filter.setVisible(show_controls)
        if in_stream and has_active_filter and not self.filters_toggle_btn.isChecked():
            self.filters_toggle_btn.blockSignals(True)
            self.filters_toggle_btn.setChecked(True)
            self.filters_toggle_btn.blockSignals(False)

    def resizeEvent(self, event: Any) -> None:
        super().resizeEvent(event)
        narrow = self.width() < 1180
        self.health_summary_btn.setVisible(not narrow)
        self.search_filter.setFixedWidth(84 if narrow else 110)
        self.mission_filter.setFixedWidth(78 if narrow else 96)

    def _focus_stream_on_map(self, agent: str, mission: str) -> None:
        self.set_perspective("neural")
        self.set_filter(agent=agent, mission_id=mission, focus_neural=True)

    def set_perspective(self, key: str) -> None:
        keys = [k for k, _ in self.PERSPECTIVES]
        if key not in keys:
            key = "neural"
        self._perspective = key
        if key != "neural":
            self.neural_flow._pulse_timer.stop()
        self.watchlist_cb.setVisible(key == "messages")
        self._sync_filter_visibility()
        self.stack.setCurrentIndex(keys.index(key))
        self._update_persp_styles()
        self.refresh_force()

    def _update_persp_styles(self) -> None:
        for k, b in self.persp_btns.items():
            active = (k == self._perspective)
            b.blockSignals(True)
            b.setChecked(active)
            b.setStyleSheet(
                f"QPushButton {{ background-color: {BG_SELECTED if active else 'transparent'}; "
                f"color: {ACCENT_MINT if active else TEXT_SECONDARY}; border: none; border-radius: 6px; "
                f"padding: 3px 10px; font-size: 12px; font-weight: {'600' if active else '400'}; }}"
                f"QPushButton:hover {{ background-color: {BG_SURFACE}; }}"
            )
            b.blockSignals(False)

    def set_filter(self, agent: str | None = None, mission_id: str | None = None, focus_neural: bool = True) -> None:
        if agent is not None:
            idx = self.agent_filter.findData(agent)
            if idx < 0 and agent:
                self.agent_filter.addItem(agent, agent)
                idx = self.agent_filter.findData(agent)
            self.agent_filter.blockSignals(True)
            self.agent_filter.setCurrentIndex(max(0, idx))
            self.agent_filter.blockSignals(False)
        if mission_id is not None:
            self.mission_filter.blockSignals(True)
            self.mission_filter.setText(mission_id)
            self.mission_filter.blockSignals(False)
            self.neural_flow.set_mission_filter(mission_id, notify=False)
        self.refresh_force()
        if focus_neural and self._perspective == "neural" and agent:
            self.neural_flow.focus_on_agent(agent)

    def _on_neural_navigate(self, persp: str, agent_id: str, mission_id: str) -> None:
        self.set_filter(agent=agent_id, mission_id=mission_id, focus_neural=False)
        self.set_perspective(persp)

    def _on_mission_filter_edited(self, txt: str) -> None:
        self.neural_flow.set_mission_filter(txt, notify=False)
        self.refresh_force()

    def _sync_mission_from_map(self, mission_id: str) -> None:
        self.mission_filter.blockSignals(True)
        self.mission_filter.setText(mission_id)
        self.mission_filter.blockSignals(False)
        self.refresh_force()

    def _current_filters(self) -> DiagnosticFilters:
        watchlist = str(self.watchlist_cb.currentData() or "Toate") if self._perspective == "messages" else "Toate"
        return DiagnosticFilters(
            mission_id=self.mission_filter.text().strip(),
            agent=str(self.agent_filter.currentData() or ""),
            query=self.search_filter.text().strip(),
            categories=frozenset(WATCHLIST_PRESETS.get(watchlist, ())),
        )

    def _on_watchlist_changed(self) -> None:
        wl = str(self.watchlist_cb.currentData() or "Toate")
        if not getattr(self.backend, "_closed", False):
            self.backend.store.set_setting("diag_watchlist", wl)
        self.refresh_force()

    def _toggle_freeze(self, checked: bool) -> None:
        self._frozen = bool(checked)
        if self._frozen:
            self._frozen_baseline_count = self._last_event_seq()
            self.btn_freeze.setText("⏸ Freeze (0 noi)")
            self.btn_freeze.setStyleSheet(f"color: {COLOR_WARN}; font-weight: 600;")
        else:
            self.btn_freeze.setText("● Live")
            self.btn_freeze.setStyleSheet(f"color: {ACCENT_MINT}; font-weight: 600;")
            self.refresh_force()

    def _set_tl_zoom(self, z: float) -> None:
        self._tl_zoom = max(0.5, min(3.5, z))
        self.refresh_force()

    def _set_msg_submode(self, mode: str) -> None:
        self._msg_submode = mode
        self.btn_sub_comms.setChecked(mode == "comms")
        self.btn_sub_trace.setChecked(mode == "trace")
        self.btn_sub_dec.setChecked(mode == "decisions")
        for sb in self.seg_btns.values():
            sb.setVisible(mode == "trace")
        self.refresh_force()

    def _set_trace_mode(self, mode: str) -> None:
        self._trace_mode = mode
        for k, sb in self.seg_btns.items():
            sb.setChecked(k == mode)
        self.refresh_force()

    # ------------------------------------------------------------------
    # Refresh Logic
    # ------------------------------------------------------------------
    def refresh_force(self) -> None:
        if self._frozen:
            self._update_frozen_counter()
            return
        self._do_refresh(force=True)

    def refresh(self) -> None:
        if getattr(self.backend, "_closed", False):
            return
        if self._frozen:
            self._update_frozen_counter()
            return
        self._do_refresh()

    def _last_event_seq(self):
        store = self.backend.store
        with store._lock:
            return store.db.execute("SELECT COALESCE(MAX(seq),0) FROM events").fetchone()[0]

    def _update_frozen_counter(self) -> None:
        cur_cnt = self._last_event_seq()
        diff = max(0, cur_cnt - self._frozen_baseline_count)
        self.btn_freeze.setText(f"⏸ Freeze (+{diff} noi)")

    def _do_refresh(self, *, force=False) -> None:
        obs = getattr(self.backend, "observability", None)
        if not obs or getattr(self.backend, "_closed", False) or not self._live_visible:
            return

        filters = self._current_filters()
        self.neural_flow.agent_filter = filters.agent
        self.neural_flow.search_query = filters.query
        key = (self._perspective, filters, self.neural_flow._show_all)
        if self._timer.isActive() and hasattr(self.backend, "request_diagnostic_frame"):
            if self._frame_request is not None:
                return  # coalesce timer ticks while a read is running
            request_id = uuid.uuid4().hex
            self._frame_request, self._frame_key = request_id, key
            if not self.backend.request_diagnostic_frame(request_id, *key):
                self._frame_request = None
            return
        # Explicit one-shot diagnostic before live mode (also usable by standalone widgets).
        from nexus_ui.diagnostic_frame import collect_frame
        self._apply_frame(collect_frame(self.backend, *key), filters)

    def _receive_frame(self, result):
        if result.get("id") != self._frame_request:
            return
        key = self._frame_key
        self._frame_request = None
        if getattr(self.backend, "_closed", False) or not self._live_visible or self._frozen:
            return
        current = (self._perspective, self._current_filters(), self.neural_flow._show_all)
        if key != current:
            self.refresh_force()
            return
        if result.get("error"):
            self.health_summary_btn.setText("Diagnostic indisponibil")
            self.health_summary_btn.setToolTip(result["error"])
            return
        self.health_summary_btn.setToolTip("")
        self._apply_frame(result["frame"], current[1])

    def _apply_frame(self, frame, filters):
        obs = self.backend.observability
        graph = frame["graph"]
        self.backend.queue_incident_snapshots(graph.get("open_incidents", []))
        hs = graph.get("health_summary") or {}
        att = int(hs.get("attention") or 0)
        if att > 0:
            self.health_summary_btn.setText(f"● {hs.get('healthy', 0)} OK · {att} atenționări")
            self.health_summary_btn.setStyleSheet(f"color: {COLOR_WARN}; font-size: 11px; font-weight: 600;")
        else:
            self.health_summary_btn.setText(f"● {hs.get('healthy', 0)} funcționale")
            self.health_summary_btn.setStyleSheet(f"color: {ACCENT_MINT}; font-size: 11px; font-weight: 600;")

        # Populate agent dropdown dynamically
        for row in frame["agents"]:
            aid = str(row["id"])
            if self.agent_filter.findData(aid) < 0:
                self.agent_filter.addItem(aid, aid)

        if self._perspective == "neural":
            self.neural_flow.refresh_from_graph(graph)
        elif self._perspective == "stream":
            self.brain_stream.refresh_from_snapshot(frame["snapshot"], frame["events"], filters, frame.get("answers", []))
        elif self._perspective == "timeline":
            spans = frame["spans"]
            search = DiagnosticFilters(query=filters.query)
            spans = [span for span in spans if search.matches(span)]
            self.tl_canvas.set_spans(spans, zoom=self._tl_zoom)
        elif self._perspective == "messages":
            self._refresh_messages_view(obs, filters, frame=frame)
        elif self._perspective == "incidents":
            self._refresh_incidents_view(graph.get("incidents") or [], filters.query)
        elif self._perspective == "system":
            self._refresh_system_view(obs, graph.get("health") or [], filters)

    def _refresh_messages_view(self, obs: Any, filters: DiagnosticFilters, *, frame=None) -> None:
        self.event_list.clear()
        if self._msg_submode == "comms":
            for c in (frame["communications"] if frame is not None else obs.build_communications(filters=filters)):
                txt = f"{time.strftime('%H:%M:%S', time.localtime(c['ts']))} — {c['sender']} → {c['recipient']}  [{c['status']}]  {c['mission_id']}\n{c['message'][:130]}"
                it = QListWidgetItem(txt)
                it.setData(Qt.ItemDataRole.UserRole, c)
                self.event_list.addItem(it)
        elif self._msg_submode == "decisions":
            evs = [
                e for e in (frame["events"] if frame is not None else obs.collect_events(limit=250))
                if e["category"] in ("Decizii", "AML", "Aprobări", "Orchestrator")
            ]
            for e in evs:
                if not filters.matches(e):
                    continue
                hm = time.strftime("%H:%M:%S", time.localtime(e["ts"])) if e.get("ts") else "—"
                txt = f"{hm} · [{e['category']}] {e['kind']} {e['mission_id']} — {e['detail'][:120]}"
                it = QListWidgetItem(txt)
                it.setData(Qt.ItemDataRole.UserRole, e)
                self.event_list.addItem(it)
        else:
            for e in (frame["events"] if frame is not None else obs.collect_events(limit=250)):
                if not filters.matches(e):
                    continue
                hm = time.strftime("%H:%M:%S", time.localtime(e["ts"])) if e.get("ts") else "—"
                rep_s = f" (×{e['repeat_count']})" if int(e.get("repeat_count", 1)) > 1 else ""
                if self._trace_mode == "simplificat":
                    txt = f"{hm}{rep_s} · {e['kind']} {e['mission_id']} — {e['detail'][:100]}"
                elif self._trace_mode == "detaliat":
                    txt = f"{hm}{rep_s} [{e['category']}/{e['severity'].upper()}] {e['event_id']} · {e['trace_id']}\n{e['sender']} → {e['recipient']} · {e['detail'][:170]}"
                else:
                    txt = json.dumps(e, ensure_ascii=False)
                it = QListWidgetItem(txt)
                it.setData(Qt.ItemDataRole.UserRole, e)
                self.event_list.addItem(it)

    def _refresh_incidents_view(self, incidents: list[dict[str, Any]], query: str) -> None:
        previous = self.inc_list.currentItem()
        previous_data = previous.data(Qt.ItemDataRole.UserRole) if previous else None
        previous_id = previous_data.get("incident_id") if isinstance(previous_data, dict) else None
        self.inc_list.clear()
        self.btn_inc_open_mission.setEnabled(False)
        self.btn_inc_report.setEnabled(False)
        search = DiagnosticFilters(query=query)
        for inc in incidents:
            if not search.matches(inc):
                continue
            txt = f"[{inc['status']}] {inc['incident_id']} · {inc['category']}\n{inc.get('component')} · {inc.get('agent') or '—'} · {inc['observed'][:100]}"
            it = QListWidgetItem(txt)
            it.setData(Qt.ItemDataRole.UserRole, inc)
            self.inc_list.addItem(it)
            if inc.get("incident_id") == previous_id:
                self.inc_list.setCurrentItem(it)
        if self.inc_list.count() == 0:
            empty = QListWidgetItem("Niciun incident sau anomalie detectată în starea curentă.")
            empty.setFlags(Qt.ItemFlag.NoItemFlags)
            self.inc_list.addItem(empty)

    def _refresh_system_view(self, obs: Any, health: list[dict[str, Any]], filters: DiagnosticFilters) -> None:
        self.health_list.clear()
        for h in health:
            age_txt = f"acum {h['age_s']}s" if h.get("age_s") is not None else "neverificat"
            prob = f" · ! {h['problem']}" if h.get("problem") else ""
            it = QListWidgetItem(f"{h['component']}  [{h['status']}]  ({age_txt}){prob}\n{h['reason']}")
            it.setData(Qt.ItemDataRole.UserRole, h)
            self.health_list.addItem(it)

        prof = obs.build_performance_profile()
        capture_scope = DiagnosticFilters(mission_id=filters.mission_id, agent=filters.agent, query=filters.query)
        caps = [capture for capture in obs.build_response_capture_details() if capture_scope.matches(capture)]
        lines = [
            "=== OPERATIONAL PERFORMANCE PROFILER ===",
            f"Operații înregistrate: {prof['total_operations']} | Misiuni unice: {prof['unique_missions']} | Execuții: {prof['executions']}",
            f"Durată medie misiune: {prof['avg_mission_duration_s']}s",
            f"Durată cumulată operații paralele: {prof['cumulative_parallel_duration_s']}s | Fereastră calendaristică: {prof['calendar_window_s']}s",
            f"Intervenții AML: {prof['aml_interventions']} | Duplicate prevenite: {prof['duplicates_prevented']} | Recuperate: {prof['recovered_count']} | Erori/Blocaje: {prof['errors_count']}",
            "",
            "=== RESPONSE CAPTURE MONITOR ===",
        ]
        if not caps:
            lines.append("  (nicio misiune în captură în această sesiune)")
        for c in caps[:6]:
            lines.append(f"  • {c['mission_id']} ({c['agent']}) [{c['state']}] — {c['reason']}")
            done_stgs = [s["code"] for s in c["stages"] if s["confirmed"]]
            lines.append(f"    Etape confirmate: {', '.join(done_stgs) or 'niciuna'}")
        self.sys_detail.setPlainText("\n".join(lines))

    # ------------------------------------------------------------------
    # Selection Handlers & Export
    # ------------------------------------------------------------------
    def _on_timeline_span_selected(self, sp: dict[str, Any]) -> None:
        obs = getattr(self.backend, "observability", None)
        lines = [
            f"Misiune: {sp['mission_id']} ({sp['agent']})",
            f"Stare: {sp['raw_state']} -> {sp['state']}",
            f"Start: {format_ts(sp['start_ts'])}",
            f"Final: {'în desfășurare' if sp['ongoing'] else format_ts(sp['end_ts'])}",
            f"Durată măsurată: {format_duration_mmss(sp['duration_s'])} ({sp['duration_s']}s)",
        ]
        if sp.get("error"):
            lines.append(f"Eroare / Blocaj: {sp['error']}")
        if obs:
            chain = obs.build_mission_state_chain(sp["mission_id"])
            if chain:
                lines.extend(["", "=== State Inspector (Tranziții reale) ==="])
                for c in chain:
                    lines.append(f"  ↓ {c['state']}  ({c['spent_s']}s)  —  {c['detail'][:70]}")
        self.tl_inspector.setPlainText("\n".join(lines))

    def _on_msg_item_selected(self, cur: QListWidgetItem | None, _prev: QListWidgetItem | None) -> None:
        if not cur:
            return
        d = cur.data(Qt.ItemDataRole.UserRole)
        if isinstance(d, dict):
            self.msg_insp_title.setText(str(d.get("kind") or "Detalii"))
            self.insp_body.setPlainText(json.dumps(d, indent=2, ensure_ascii=False))

    def _on_incident_selected(self, cur: QListWidgetItem | None, _prev: QListWidgetItem | None) -> None:
        if not cur:
            return
        inc = cur.data(Qt.ItemDataRole.UserRole)
        if not isinstance(inc, dict):
            return
        self.btn_inc_report.setEnabled(False)
        self.inc_title.setText(f"{inc['incident_id']} — {inc['category']}")
        lines = [
            f"Severitate: {inc['severity'].upper()} | Stare: {inc['status']}",
            f"Detectat la: {format_ts(inc['detected_at'])}",
            f"Componentă: {inc['component']} | Agent: {inc.get('agent') or '—'} | Misiune: {inc.get('mission_id') or '—'}",
            "",
            f"Comportament așteptat:\n  {redact_secrets(str(inc['expected']))}",
            f"Comportament observat:\n  {redact_secrets(str(inc['observed']))}",
            "",
            "Dovezi disponibile:",
            *[f"  • {redact_secrets(str(ev))}" for ev in (inc.get("evidence") or [])],
            "",
            f"Cauză confirmată: {redact_secrets(str(inc.get('confirmed_cause') or '')) or 'Neconfirmată (necesită inspecție)'}",
            "Ipoteze neconfirmate:",
            *([f"  ? {redact_secrets(str(h))}" for h in inc.get("hypotheses", [])] or ["  (niciuna)"]),
            "",
            f"Impact: {redact_secrets(str(inc['impact']))}",
        ]
        mission_ids = [
            item.strip() for item in str(inc.get("mission_id") or "").split(",")
            if item.strip()
        ]
        self.btn_inc_open_mission.setEnabled(len(mission_ids) == 1 and bool(self.backend.store.get(mission_ids[0])))
        if inc.get("report_id"):
            lines.append(f"\nRaport asociat: {inc['report_id']}")
            report_status = self.backend.coordinator_report_status(str(inc["report_id"]))
            if report_status.get("ok"):
                lines.extend([
                    "",
                    f"Livrare raport: {report_status['phase']}",
                    f"Transmitere inițiată: {'da' if report_status['transmission_initiated'] else 'nu'}",
                    f"Mesaj observat în chat: {'da' if report_status['message_observed'] else 'nu'}",
                    f"Răspuns confirmat: {'da' if report_status['response_confirmed'] else 'nu'}",
                    f"Cauza amânării: {report_status.get('deferred_reason') or 'Nicio amânare înregistrată.'}",
                    f"Următoarea acțiune: {report_status['next_action']}",
                ])
                self.btn_inc_report.setEnabled(True)
        if inc.get("requested_agent") or inc.get("actual_executor"):
            lines.append(
                f"Agent desemnat: {inc.get('requested_agent') or '—'} · "
                f"Executant efectiv: {inc.get('actual_executor') or inc.get('agent') or '—'}"
            )
        lines.extend([
            "",
            f"Operațiune eșuată: {inc.get('failed_operation') or 'Nespecificată în dovezile disponibile.'}",
            f"Mesaj de eroare observat: {redact_secrets(str(inc.get('operation_error') or 'Niciunul înregistrat.'))}",
            f"Ultimul progres confirmat: {redact_secrets(str(inc.get('last_confirmed_progress') or 'Nu este disponibil în jurnal.'))}",
            f"Recuperabilitate: {inc.get('recovery_possible') or 'Nedeterminată.'}",
            f"Acțiune operator înregistrată: {redact_secrets(str(inc.get('operator_action') or 'Nicio acțiune explicită înregistrată.'))}",
        ])
        self.inc_body.setPlainText("\n".join(lines))

    def _manage_incident_report(self) -> None:
        cur = self.inc_list.currentItem()
        inc = cur.data(Qt.ItemDataRole.UserRole) if cur else None
        if not isinstance(inc, dict) or not inc.get("report_id"):
            return
        report_id = str(inc["report_id"])
        status = self.backend.coordinator_report_status(report_id)
        if not status.get("ok"):
            QMessageBox.warning(
                self, "Raport indisponibil",
                str(status.get("error") or "Raportul conservat nu a fost găsit."),
            )
            return

        dialog = QDialog(self)
        dialog.setWindowTitle(f"Raport Coordonator — {report_id}")
        dialog.resize(760, 560)
        layout = QVBoxLayout(dialog)
        phase = QLabel(
            f"Fază: {status['phase']} · Pregătit: da · "
            f"Transmitere inițiată: {'da' if status['transmission_initiated'] else 'nu'} · "
            f"Mesaj observat: {'da' if status['message_observed'] else 'nu'} · "
            f"Răspuns confirmat: {'da' if status['response_confirmed'] else 'nu'}"
        )
        phase.setWordWrap(True)
        layout.addWidget(phase)
        if status.get("deferred_reason"):
            reason = QLabel(f"Cauza exactă a amânării: {status['deferred_reason']}")
            reason.setWordWrap(True)
            layout.addWidget(reason)
        action = QLabel(f"Următoarea acțiune: {status['next_action']}")
        action.setWordWrap(True)
        layout.addWidget(action)

        report_view = QPlainTextEdit()
        report_view.setReadOnly(True)
        report_view.setPlainText(status.get("report_text") or "")
        layout.addWidget(report_view, 1)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        copy_button = buttons.addButton("Copiază raport", QDialogButtonBox.ButtonRole.ActionRole)
        copy_button.setObjectName("CopyDeferredReportButton")
        recover_button = buttons.addButton(
            "Verifică livrarea existentă (fără retrimitere)",
            QDialogButtonBox.ButtonRole.ActionRole,
        )
        recover_button.setObjectName("RecoverDeferredReportButton")
        recover_button.setEnabled(bool(status.get("can_recover")))
        recover_button.setToolTip(
            "Reia observarea aceluiași ID prin recovery-only; nu apasă Send și nu creează o livrare nouă."
        )
        copy_button.clicked.connect(lambda: QApplication.clipboard().setText(report_view.toPlainText()))

        def recover_existing_delivery() -> None:
            try:
                updated = self.backend.recover_deferred_coordinator_report(report_id)
            except ValueError as exc:
                action.setText(f"Verificarea nu a fost pornită: {redact_secrets(str(exc))}")
                return
            phase.setText(
                f"Fază: {updated['phase']} · Verificarea recovery-only a fost pusă în coadă."
            )
            action.setText(updated["next_action"])
            recover_button.setEnabled(False)
            self.refresh_force()

        recover_button.clicked.connect(recover_existing_delivery)
        buttons.rejected.connect(dialog.reject)
        buttons.accepted.connect(dialog.accept)
        layout.addWidget(buttons)
        dialog.exec()

    def _open_incident_mission(self) -> None:
        cur = self.inc_list.currentItem()
        inc = cur.data(Qt.ItemDataRole.UserRole) if cur else None
        if not isinstance(inc, dict):
            return
        mission_ids = [
            item.strip() for item in str(inc.get("mission_id") or "").split(",")
            if item.strip()
        ]
        if len(mission_ids) == 1 and self.backend.store.get(mission_ids[0]):
            self.open_mission_requested.emit(mission_ids[0])

    def _on_health_selected(self, cur: QListWidgetItem | None, _prev: QListWidgetItem | None) -> None:
        if not cur:
            return
        h = cur.data(Qt.ItemDataRole.UserRole)
        if isinstance(h, dict):
            self.sys_detail.setPlainText(json.dumps(h, indent=2, ensure_ascii=False))

    def _highlight_incident_in_neural_flow(self) -> None:
        cur = self.inc_list.currentItem()
        inc = cur.data(Qt.ItemDataRole.UserRole) if cur else None
        if not isinstance(inc, dict):
            return
        self.set_perspective("neural")
        ag = str(inc.get("agent") or "")
        if ag:
            self.neural_flow.focus_on_agent(ag)

    def _save_selected_incident_snapshot(self) -> None:
        cur = self.inc_list.currentItem()
        inc = cur.data(Qt.ItemDataRole.UserRole) if cur else None
        if not isinstance(inc, dict) or not hasattr(self.backend, "observability"):
            return
        out = self.backend.observability.save_incident_snapshot(inc)
        QMessageBox.information(self, "Snapshot salvat", f"Snapshot diagnostic redactat salvat local:\n{out}")

    def _open_export_menu(self) -> None:
        menu = QMenu(self)
        act_zip = menu.addAction("Export Sesiune / Misiune (ZIP complet redactat)…")
        act_zip.triggered.connect(self._export_zip)
        act_md = menu.addAction("Export Rezumat Diagnostic (Markdown)…")
        act_md.triggered.connect(lambda: self._export_single("md"))
        act_json = menu.addAction("Export Evenimente Filtrate (JSONL)…")
        act_json.triggered.connect(lambda: self._export_single("jsonl"))
        act_png = menu.addAction("Export Imagine Hartă Neural Flow (PNG)…")
        act_png.triggered.connect(self.neural_flow._export_png_dialog)
        menu.exec(self.btn_export.mapToGlobal(self.btn_export.rect().bottomRight()))

    def _export_single(self, fmt: str) -> None:
        filters = self._current_filters()
        mid = filters.mission_id
        preview = self.backend.preview_diagnostic_export(filters=filters)
        content = preview["summary"] if fmt == "md" else preview["files"]["events.jsonl"]
        ext = "Markdown (*.md)" if fmt == "md" else "JSONL (*.jsonl)"
        default_name = f"nexus_diag_{mid or 'session'}_{time.strftime('%Y%m%d_%H%M%S')}.{fmt}"
        path, _ = QFileDialog.getSaveFileName(self, f"Export Diagnostic ({fmt.upper()})", default_name, ext)
        if path:
            Path(path).write_text(content, encoding="utf-8")

    def _export_zip(self) -> None:
        filters = self._current_filters()
        mid = filters.mission_id
        preview = self.backend.preview_diagnostic_export(filters=filters)
        dlg = QDialog(self)
        dlg.setWindowTitle("Previzualizare Export Diagnostic Session")
        dlg.resize(620, 440)
        lay = QVBoxLayout(dlg)
        lay.addWidget(QLabel("Datele sensibile (tokeni, parole, cookie-uri, chei API) sunt redactate automat înainte de scriere."))
        pv = QPlainTextEdit()
        pv.setReadOnly(True)
        pv.setPlainText(preview["summary"])
        lay.addWidget(pv, 1)
        btns = QDialogButtonBox(QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel)
        btns.accepted.connect(dlg.accept)
        btns.rejected.connect(dlg.reject)
        lay.addWidget(btns)
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return
        default_name = f"nexus_diag_{mid or 'session'}_{time.strftime('%Y%m%d_%H%M%S')}.zip"
        path, _ = QFileDialog.getSaveFileName(self, "Salvează arhiva diagnostică ZIP", default_name, "ZIP (*.zip)")
        if not path:
            return
        res = self.backend.export_diagnostic_session(path, filters=filters, preview=preview)
        QMessageBox.information(
            self,
            "Export finalizat",
            f"Arhivă salvată și verificată CRC:\n{res['path']}\nSHA-256: {res['sha256']}",
        )
