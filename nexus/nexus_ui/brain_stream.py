"""Brain Interface (Overhauled): chronological chat-style orchestrator stream & local AML advice."""
from __future__ import annotations

import json
import copy
import re
import unicodedata
import uuid
import time
from typing import Any

from PySide6.QtCore import QPoint, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QTextCursor
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QFrame,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QListView,
    QListWidget,
    QListWidgetItem,
    QMenu,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QSizePolicy,
    QSplitter,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from aml.brain_session import MAX_MESSAGE_CHARS
from aml.operational import describe, evidence_snapshot
from aml.brain_intent import propose_natural_intent, MISSION_CONTROL_KINDS, summarize_action_outcomes, model_intent_candidate, confirmation_is_current
from aml.operator_commands import parse_command
from nexus_observability import build_brain_feed
from nexus_ui.feed_layout import reconcile_keys, row_signature, display_order, scroll_delta, history_identity, visible_history
from nexus_ui.report_diagnostic import report_question, report_action_request
from nexus_ui.agent_presentation import plain_reply_headline
from nexus_ui.backend import redact_secrets
from nexus_ui.theme import (
    ACCENT_MINT,
    BG_MAIN,
    BG_SURFACE,
    BORDER_SUBTLE,
    COLOR_ERR,
    COLOR_INFO,
    COLOR_WARN,
    TEXT_MUTED,
    TEXT_PRIMARY,
    TEXT_SECONDARY,
)

_ROLE_ACCENTS = {
    "coordinator": "#6EA8FE",
    "brain": ACCENT_MINT,
    "dispatch": "#6EC4E8",
    "worker": "#6FD6A8",
    "aml": "#B89CE1",
    "issue": COLOR_WARN,
    "operator": ACCENT_MINT,
    "infra": "#879591",
}


class BrainComposer(QPlainTextEdit):
    submitted = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setLineWrapMode(QPlainTextEdit.LineWrapMode.WidgetWidth)
        self.setMinimumHeight(46)
        self.setMaximumHeight(128)
        self.textChanged.connect(self._fit_content_height)
        self._fit_content_height()

    def _fit_content_height(self):
        line_count = max(1, self.document().blockCount())
        desired = self.fontMetrics().lineSpacing() * line_count + 20
        desired = max(46, min(128, desired))
        if self.height() != desired:
            self.setFixedHeight(desired)

    def keyPressEvent(self, event):
        if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter) and event.modifiers() & Qt.KeyboardModifier.ControlModifier:
            self.submitted.emit()
            event.accept()
            return
        super().keyPressEvent(event)


class BrainFeed(QListWidget):
    """Pixel-based wheel independent of system scroll-lines and card height."""
    viewport_resized = Signal()

    def wheelEvent(self, event):
        delta = scroll_delta(event.angleDelta().y(), event.pixelDelta().y())
        if delta:
            bar = self.verticalScrollBar()
            bar.setValue(bar.value() - delta)
        event.accept()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.viewport_resized.emit()


class BrainMessageCard(QWidget):
    """Chat-style bubble/card for a single brain event, mission, local step, or operator turn."""

    action_triggered = Signal(str, str)  # (row_key, action_name)

    def __init__(self, row: dict[str, Any], actions: list[tuple[str, str]], parent=None):
        super().__init__(parent)
        role_kind = str(row.get("role_kind") or "brain")
        accent = _ROLE_ACCENTS.get(role_kind, ACCENT_MINT)
        is_operator = role_kind == "operator"
        is_issue = bool(row.get("issue"))
        row_key = str(row.get("key") or "")

        outer = QHBoxLayout(self)
        outer.setContentsMargins(4, 2, 4, 2)
        outer.setSpacing(0)

        card = QFrame()
        self._card = card
        self._wrap_labels = []
        self._operator = is_operator
        card.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)
        if is_operator:
            outer.addStretch(1)
            card.setMaximumWidth(640)
            card.setStyleSheet(
                "QFrame { background: #1B312B; border: 1px solid rgba(141, 228, 194, 0.35); "
                "border-radius: 11px; }"
            )
        else:
            bg = "#211E17" if is_issue else "#171D20"
            border_col = "rgba(227, 186, 118, 0.38)" if is_issue else BORDER_SUBTLE
            card.setStyleSheet(
                f"QFrame {{ background: {bg}; border: 1px solid {border_col}; "
                f"border-left: 3px solid {accent}; border-radius: 9px; }}"
            )

        cl = QVBoxLayout(card)
        cl.setContentsMargins(9, 5, 9, 5)
        cl.setSpacing(3)

        # Header meta row: badge + mission pill + timestamp
        meta = QHBoxLayout()
        meta.setSpacing(6)
        badge = QLabel(str(row.get("badge") or "CREIER NEXUS"))
        badge.setTextFormat(Qt.TextFormat.PlainText)
        badge.setStyleSheet(
            f"color: {accent}; font-size: 10.5px; font-weight: 700; "
            "background: transparent; border: none;"
        )
        badge.setFixedHeight(19)
        meta.addWidget(badge)

        mid = str(row.get("mid") or "")
        if mid:
            pill = QLabel(mid)
            pill.setTextFormat(Qt.TextFormat.PlainText)
            pill.setStyleSheet(
                f"color: {TEXT_PRIMARY}; background: rgba(255,255,255,0.07); "
                "border: none; border-radius: 4px; padding: 1px 5px; font-size: 10px; font-weight: 600;"
            )
            pill.setFixedHeight(19)
            meta.addWidget(pill)

        meta.addStretch(1)
        stamp = QLabel(str(row.get("stamp") or ""))
        stamp.setTextFormat(Qt.TextFormat.PlainText)
        stamp.setStyleSheet(f"color: {TEXT_MUTED}; font-size: 10px; background: transparent; border: none;")
        stamp.setFixedHeight(19)
        meta.addWidget(stamp)
        if not row.get("pinned"):
            more = QToolButton()
            more.setText("⋯")
            more.setToolTip("Opțiuni mesaj")
            more.setFixedSize(22, 19)
            more.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
            menu = QMenu(more)
            menu.addAction("Ascunde din flux", lambda: self.action_triggered.emit(row_key, "hide_history"))
            more.setMenu(menu)
            meta.addWidget(more)
        cl.addLayout(meta)

        headline_txt = str(row.get("headline") or "").strip()
        if headline_txt and not is_operator:
            hl = QLabel(headline_txt)
            hl.setTextFormat(Qt.TextFormat.PlainText)
            hl.setWordWrap(True)
            hl.setStyleSheet(
                f"color: {TEXT_PRIMARY}; font-size: 12.5px; font-weight: 600; "
                "background: transparent; border: none;"
            )
            self._wrap_labels.append((hl, 2))
            cl.addWidget(hl)

        body_txt = str(row.get("message") or "").strip()
        if len(body_txt) > 1200:
            body_txt = body_txt[:1200] + "\n… (selectează cardul pentru a citi integral în Inspector)"
        if body_txt:
            body = QLabel(body_txt)
            body.setTextFormat(Qt.TextFormat.PlainText)
            body.setWordWrap(True)
            body.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            body.setStyleSheet(
                f"color: {TEXT_PRIMARY if is_operator else TEXT_SECONDARY}; "
                "font-size: 11.5px; background: transparent; border: none;"
            )
            self._wrap_labels.append((body, 7 if is_operator else 4))
            cl.addWidget(body)

        if actions:
            act_row = QHBoxLayout()
            act_row.setContentsMargins(0, 3, 0, 0)
            act_row.setSpacing(6)
            for action_id, label in actions:
                b = QPushButton(label)
                b.setCursor(Qt.CursorShape.PointingHandCursor)
                b.setFixedHeight(23)
                is_danger = action_id in ("stop_local", "stop_local_mission", "stop_external")
                b_col = COLOR_ERR if is_danger else ACCENT_MINT
                b.setStyleSheet(
                    f"QPushButton {{ background: rgba(255,255,255,0.05); color: {b_col}; "
                    f"border: 1px solid {BORDER_SUBTLE}; border-radius: 5px; "
                    "padding: 1px 8px; font-size: 10.5px; font-weight: 600; }"
                    "QPushButton:hover { background: rgba(255,255,255,0.12); }"
                )
                b.clicked.connect(lambda _=False, rk=row_key, aid=action_id: self.action_triggered.emit(rk, aid))
                act_row.addWidget(b)
            act_row.addStretch(1)
            cl.addLayout(act_row)

        outer.addWidget(card, 0 if is_operator else 1)
        if not is_operator:
            outer.addSpacing(12)

    def fit_width(self, width):
        # QLabel heightForWidth uses the actual viewport width, not its unconstrained sizeHint.
        card_width = min(640, width - 8) if self._operator else width - 20
        text_width = max(80, card_width - 24)
        if self._operator:
            self._card.setFixedWidth(max(100, card_width))
        for label, max_lines in self._wrap_labels:
            label.ensurePolished()
            line_height = label.fontMetrics().lineSpacing()
            needed = max(line_height, label.heightForWidth(text_width))
            cap = line_height * max_lines + 4
            label.setFixedHeight(min(needed + 2, cap))
            if needed > cap:
                label.setToolTip("Text complet în Inspector (Detalii).")
        self._card.layout().invalidate()
        self.layout().invalidate()
        return QSize(max(100, width), self.layout().sizeHint().height())


class BrainStream(QWidget):
    open_mission = Signal(str)
    focus_map = Signal(str, str)
    refresh_requested = Signal()
    open_deferred_requested = Signal()
    review_report_requested = Signal(str)

    def __init__(self, backend: Any, parent=None):
        super().__init__(parent)
        self.backend = backend
        self._data: dict[str, Any] = {}
        self._evidence: dict[str, Any] = {"missions": [], "tabs": []}
        self._rows: dict[str, dict[str, Any]] = {}
        self._last_fingerprint = None
        self._rendered_cards = {}
        self._rebuilding_feed = False
        self._last_auto = 0.0
        self._last_issue = ()
        self._request_pending = False
        self._selected = ""
        self._question = ""
        self._last_error = ""
        self._last_advice = None
        self._conversation: list[dict[str, Any]] = []
        self._local_activity: dict[str, dict[str, Any]] = {}
        self._turn_serial = 0
        self._initial_scroll_pending = True
        self._pending_intent: dict[str, Any] | None = None
        self._intent_binding = None
        self._intent_request = None
        self._pending_intent_raw: str = ''
        self._history_cutoff = 0.0
        self._history_hidden = {}
        try:
            prefs = json.loads(self.backend.store.get_setting("brain_view_history_v2", "{}"))
            self._history_cutoff = float(prefs.get("cutoff", 0))
            self._history_hidden = {str(k): float(v) for k, v in prefs.get("hidden", {}).items()}
        except (ValueError, TypeError, AttributeError):
            pass
        self._resize_pending = False

        for turn in self.backend.brain_history():
            self._turn_serial += 1
            at = float(turn.get("at") or 0.0)
            role = str(turn.get("role") or "system")
            txt = redact_secrets(str(turn.get("text") or ""))
            self._conversation.append({
                "key": f"brain:{self._turn_serial}",
                "ts": at,
                "role": role,
                "mid": str(turn.get("target") or ""),
                "agent": "",
                "title": time.strftime("%H:%M:%S", time.localtime(at)) + " · " + role.upper(),
                "message": txt,
                "text": txt,
                "detail": txt,
                "issue": False,
            })

        root = QVBoxLayout(self)
        root.setContentsMargins(12, 6, 12, 8)
        root.setSpacing(6)

        # 1. Single slim Live Brain Banner (shows REAL live decision + tabs online + compact controls)
        banner = QFrame()
        banner.setStyleSheet(
            f"QFrame {{ background: {BG_SURFACE}; border: 1px solid {BORDER_SUBTLE}; "
            f"border-left: 3px solid {ACCENT_MINT}; border-radius: 8px; }}"
        )
        bh = QHBoxLayout(banner)
        bh.setContentsMargins(10, 6, 8, 6)
        bh.setSpacing(8)

        dec_col = QVBoxLayout()
        dec_col.setContentsMargins(0, 0, 0, 0)
        dec_col.setSpacing(1)
        self.decision = QLabel("În așteptarea observațiilor creierului NEXUS…")
        self.decision.setTextFormat(Qt.TextFormat.PlainText)
        self.decision.setWordWrap(True)
        self.decision.setStyleSheet(f"color: {TEXT_PRIMARY}; font-size: 12.5px; font-weight: 600; background: transparent; border: none;")
        dec_col.addWidget(self.decision)

        self.status = QLabel("Observații locale · flux cronologic live")
        self.status.setTextFormat(Qt.TextFormat.PlainText)
        self.status.setStyleSheet(f"color: {TEXT_MUTED}; font-size: 10.5px; background: transparent; border: none;")
        dec_col.addWidget(self.status)
        bh.addLayout(dec_col, 1)

        self.report_review = QPushButton("Restanțe")
        self.report_review.setFixedHeight(25)
        self.report_review.setToolTip("Verifică dovezile și opțiunile de recuperare pentru rezultatele restante.")
        self.report_review.clicked.connect(self._review_reports)
        bh.addWidget(self.report_review)
        self.attention = QPushButton("Doar probleme")
        self.attention.setCheckable(True)
        self.attention.setFixedHeight(25)
        self.attention.toggled.connect(self._rebuild)
        bh.addWidget(self.attention)

        self.preview = QCheckBox("Text live")
        self.preview.setChecked(self.backend.brain_preview_enabled())
        self.preview.setToolTip("Opțional: text vizibil parțial al misiunii browser active, doar local și temporar. Nu este rezultat final.")
        self.preview.toggled.connect(self.backend.set_brain_preview)
        bh.addWidget(self.preview)

        self.reload = QPushButton("↻")
        self.reload.setToolTip("Verifică starea acum")
        self.reload.setFixedSize(26, 25)
        self.reload.clicked.connect(lambda _checked=False: self.refresh_requested.emit())
        bh.addWidget(self.reload)

        self.inspector_toggle = QPushButton("Inspector")
        self.inspector_toggle.setCheckable(True)
        self.inspector_toggle.setFixedHeight(25)
        bh.addWidget(self.inspector_toggle)
        root.addWidget(banner)

        # 2. Central Chat Feed + Retractable Inspector
        split = QSplitter(Qt.Orientation.Horizontal)
        feed_wrap = QWidget()
        fw_lay = QVBoxLayout(feed_wrap)
        fw_lay.setContentsMargins(0, 0, 0, 0)
        fw_lay.setSpacing(4)

        self.feed = BrainFeed()
        self.feed.setWordWrap(True)
        self.feed.setResizeMode(QListView.ResizeMode.Adjust)
        self.feed.setTextElideMode(Qt.TextElideMode.ElideNone)
        self.feed.setAlternatingRowColors(False)
        self.feed.setVerticalScrollMode(QListView.ScrollMode.ScrollPerPixel)
        self.feed.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.feed.setStyleSheet(
            f"QListWidget {{ border: none; background: {BG_MAIN}; outline: 0; }}"
            "QListWidget::item { padding: 0px; margin: 0px; border: none; background: transparent; }"
            "QListWidget::item:selected { background: rgba(141, 228, 194, 0.08); border-radius: 10px; }"
        )
        self.feed.verticalScrollBar().setSingleStep(44)
        self.feed.viewport_resized.connect(self._queue_refit)
        self.feed.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.feed.customContextMenuRequested.connect(self._history_menu)
        self.feed.currentItemChanged.connect(self._inspect)
        self.feed.verticalScrollBar().valueChanged.connect(self._on_scroll_changed)
        fw_lay.addWidget(self.feed, 1)

        self.btn_jump_bottom = QPushButton("↓ Mesaje noi în creier")
        self.btn_jump_bottom.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_jump_bottom.setFixedHeight(24)
        self.btn_jump_bottom.setStyleSheet(
            f"QPushButton {{ background: #1B312B; color: {ACCENT_MINT}; border: 1px solid rgba(141, 228, 194, 0.45); "
            "border-radius: 12px; padding: 2px 12px; font-size: 11px; font-weight: 600; }"
            "QPushButton:hover { background: #234239; }"
        )
        self.btn_jump_bottom.clicked.connect(self._scroll_to_bottom)
        jump_policy = self.btn_jump_bottom.sizePolicy()
        jump_policy.setRetainSizeWhenHidden(True)
        self.btn_jump_bottom.setSizePolicy(jump_policy)
        self.btn_jump_bottom.hide()
        fw_lay.addWidget(self.btn_jump_bottom, 0, Qt.AlignmentFlag.AlignCenter)

        split.addWidget(feed_wrap)

        # Contextual Inspector (hidden by default)
        detail = QWidget()
        self.inspector_panel = detail
        dl = QVBoxLayout(detail)
        dl.setContentsMargins(10, 4, 2, 4)
        dl.setSpacing(6)
        self.detail_title = QLabel("Inspector · selectează un mesaj")
        self.detail_title.setWordWrap(True)
        self.detail_title.setTextFormat(Qt.TextFormat.PlainText)
        self.detail_title.setStyleSheet(f"color: {TEXT_PRIMARY}; font-weight: 600; font-size: 12px;")
        ih = QHBoxLayout()
        ih.addWidget(self.detail_title, 1)
        close = QToolButton()
        close.setText("×")
        close.setToolTip("Ascunde inspectorul")
        close.clicked.connect(lambda: self.inspector_toggle.setChecked(False))
        ih.addWidget(close)
        dl.addLayout(ih)
        self.raw_toggle = QCheckBox("Date tehnice (JSON)")
        self.raw_toggle.toggled.connect(lambda: self._inspect(self.feed.currentItem(), None))
        dl.addWidget(self.raw_toggle)
        self.detail = QPlainTextEdit()
        self.detail.setReadOnly(True)
        self.detail.setStyleSheet(f"border: 1px solid {BORDER_SUBTLE}; border-radius: 6px; background: {BG_SURFACE}; font-size: 11px;")
        dl.addWidget(self.detail, 1)

        # Guarded action buttons (kept hidden inside inspector_panel for test compatibility & popup menu)
        self.btn_mission = QPushButton("Deschide misiunea")
        self.btn_mission.clicked.connect(self._open_selected)
        self.btn_map = QPushButton("Vezi în Neural Flow")
        self.btn_map.clicked.connect(self._map_selected)
        self.btn_copy = QPushButton("Copiază diagnostic")
        self.btn_copy.clicked.connect(self._copy_selected)
        self.btn_stop = QPushButton("Solicită stop local")
        self.btn_stop.clicked.connect(self._stop_local)
        self.btn_stop.setToolTip("Numai o execuție locală cu anulare cooperativă; nu oprește ChatGPT extern.")
        self.btn_local_pause = QPushButton("Pauză la punct sigur")
        self.btn_local_pause.clicked.connect(self._pause_local_mission)
        self.btn_local_continue = QPushButton("Continuă executantul")
        self.btn_local_continue.clicked.connect(self._continue_local_mission)
        self.btn_local_intervene = QPushButton("Intervenție operator")
        self.btn_local_intervene.clicked.connect(self._intervene_local_mission)
        self.btn_local_stop = QPushButton("Oprește misiunea locală")
        self.btn_local_stop.setToolTip("Oprește numai misiunea locală selectată; Autopilotul rămâne activ.")
        self.btn_local_stop.clicked.connect(self._stop_local_mission)
        self.btn_stop_external = QPushButton("Stop doar această generare")
        self.btn_stop_external.setToolTip("Permis unic al operatorului pentru tura exactă din ChatGPT. Nu confirmă anularea lucrului deja efectuat.")
        self.btn_stop_external.clicked.connect(self._stop_external)
        self.btn_hold = QPushButton("Pauză în coadă")
        self.btn_hold.setToolTip("Suspendă numai lansarea unei misiuni încă neexpediate. Nu oprește o execuție în curs.")
        self.btn_hold.clicked.connect(lambda _checked=False: self._hold_selected())
        self.btn_escalate = QPushButton("Escaladează pentru verificare")
        self.btn_escalate.setToolTip("Prioritizează raportul eligibil sau autorizează o notificare separată; nu retrimite misiunea.")
        self.btn_escalate.clicked.connect(self._escalate_selected)
        self.btn_browser = QPushButton("Deschide conversația în browser")
        self.btn_browser.clicked.connect(self._open_browser)

        self._action_buttons = (
            self.btn_mission,
            self.btn_map,
            self.btn_copy,
            self.btn_stop,
            self.btn_local_pause,
            self.btn_local_continue,
            self.btn_local_intervene,
            self.btn_local_stop,
            self.btn_stop_external,
            self.btn_hold,
            self.btn_escalate,
            self.btn_browser,
        )
        for control in self._action_buttons:
            control.setParent(detail)
            control.hide()

        actions = QHBoxLayout()
        actions.addStretch()
        self.actions_button = QToolButton()
        self.actions_button.setText("Acțiuni ▾")
        self.actions_button.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        self.actions_menu = QMenu(self.actions_button)
        self.actions_menu.aboutToShow.connect(self._populate_actions)
        self.actions_button.setMenu(self.actions_menu)
        actions.addWidget(self.actions_button)
        dl.addLayout(actions)

        split.addWidget(detail)
        split.setStretchFactor(0, 3)
        split.setStretchFactor(1, 1)
        split.setSizes([780, 310])
        detail.hide()
        self.inspector_toggle.toggled.connect(detail.setVisible)
        # Single click selects; opening Inspector is an explicit action.
        self.feed.itemDoubleClicked.connect(lambda _item: self.inspector_toggle.setChecked(True))
        root.addWidget(split, 1)

        # 2b. Inline 1-Click Confirmation Card for Natural-Language Interventions (hidden until triggered)
        self.intent_card = QFrame()
        self.intent_card.setStyleSheet(
            f"QFrame {{ background: #192522; border: 1px solid rgba(141, 228, 194, 0.55); "
            f"border-left: 3px solid {ACCENT_MINT}; border-radius: 9px; }}"
        )
        ic_lay = QVBoxLayout(self.intent_card)
        ic_lay.setContentsMargins(11, 8, 11, 8)
        ic_lay.setSpacing(4)

        ic_top = QHBoxLayout()
        self.intent_title = QLabel("Am înțeles intervenția ta")
        self.intent_title.setTextFormat(Qt.TextFormat.PlainText)
        self.intent_title.setStyleSheet(f"color: {ACCENT_MINT}; font-size: 12px; font-weight: 700; background: transparent; border: none;")
        ic_top.addWidget(self.intent_title, 1)
        ic_lay.addLayout(ic_top)

        self.intent_summary = QLabel("")
        self.intent_summary.setTextFormat(Qt.TextFormat.PlainText)
        self.intent_summary.setWordWrap(True)
        self.intent_summary.setStyleSheet(f"color: {TEXT_PRIMARY}; font-size: 11.5px; background: transparent; border: none;")
        ic_lay.addWidget(self.intent_summary)

        ic_btns = QHBoxLayout()
        ic_btns.setSpacing(6)
        self.btn_intent_confirm = QPushButton("✓ Execută acum")
        self.btn_intent_confirm.setObjectName("PrimaryBtn")
        self.btn_intent_confirm.setFixedHeight(26)
        self.btn_intent_confirm.clicked.connect(self._confirm_pending_intent)
        ic_btns.addWidget(self.btn_intent_confirm)

        self.btn_intent_aml = QPushButton("Doar explicație")
        self.btn_intent_aml.setObjectName("GhostBtn")
        self.btn_intent_aml.setFixedHeight(26)
        self.btn_intent_aml.clicked.connect(self._fallback_pending_intent_to_aml)
        ic_btns.addWidget(self.btn_intent_aml)

        self.btn_intent_cancel = QPushButton("Anulează")
        self.btn_intent_cancel.setObjectName("GhostBtn")
        self.btn_intent_cancel.setFixedHeight(26)
        self.btn_intent_cancel.clicked.connect(self._cancel_pending_intent)
        ic_btns.addWidget(self.btn_intent_cancel)
        ic_btns.addStretch(1)
        ic_lay.addLayout(ic_btns)

        self.intent_card.hide()
        root.addWidget(self.intent_card)

        # 3. Sleek Compact Chat Composer (bottom)
        composer = QFrame()
        composer.setStyleSheet(
            f"QFrame {{ background: {BG_SURFACE}; border: 1px solid {BORDER_SUBTLE}; border-radius: 10px; }}"
        )
        cl = QVBoxLayout(composer)
        cl.setContentsMargins(10, 6, 10, 5)
        cl.setSpacing(4)

        row = QHBoxLayout()
        row.setSpacing(6)
        self.input = BrainComposer()
        self.input.setPlaceholderText("Scrie direct lui NEXUS: întreabă, verifică sau cere o intervenție…")
        self.input.submitted.connect(self._ask)
        self.input.setStyleSheet("background: transparent; border: none; padding: 3px;")
        row.addWidget(self.input, 1)

        self.ask = QPushButton("Trimite ↑")
        self.ask.setObjectName("PrimaryBtn")
        self.ask.setFixedHeight(32)
        self.ask.clicked.connect(self._ask)
        row.addWidget(self.ask, 0, Qt.AlignmentFlag.AlignBottom)
        cl.addLayout(row)

        # Single compact footer line: quick chips + live advice feedback + auto checkbox + options + char count
        foot = QHBoxLayout()
        foot.setSpacing(6)

        for chip_lbl, chip_cmd in (("Ce urmează?", "ce urmează?"), ("Clarifică starea", "pregătește o clarificare pentru Coordonator"), ("Stare infrastructură", "stare auto-reparare")):
            cb = QPushButton(chip_lbl)
            cb.setCursor(Qt.CursorShape.PointingHandCursor)
            cb.setFixedHeight(21)
            if chip_lbl == "Clarifică starea":
                cb.setToolTip("Pregătește o clarificare contextuală, fără mandate noi. Trimiterea necesită confirmare.")
            cb.setStyleSheet(
                f"QPushButton {{ background: rgba(255,255,255,0.04); color: {TEXT_SECONDARY}; "
                f"border: 1px solid {BORDER_SUBTLE}; border-radius: 10px; padding: 0 8px; font-size: 10.5px; }}"
                f"QPushButton:hover {{ color: {ACCENT_MINT}; border-color: rgba(141, 228, 194, 0.45); }}"
            )
            cb.clicked.connect(lambda _=False, cmd=chip_cmd: self._run_quick_command(cmd))
            foot.addWidget(cb)

        dialogue = QPushButton("Dialog")
        dialogue.setFixedHeight(23)
        dialogue.setToolTip("Vezi discuțiile dintre NEXUS și Coordonator, inclusiv consultările în așteptare.")
        dialogue.clicked.connect(self._dialogue_view)
        foot.addWidget(dialogue)
        self.advice = QLabel("NEXUS · diagnostic local și intervenții confirmate")
        self.advice.setWordWrap(False)
        self.advice.setTextFormat(Qt.TextFormat.PlainText)
        self.advice.setStyleSheet(f"color: {TEXT_MUTED}; font-size: 10.5px; background: transparent; border: none;")
        foot.addWidget(self.advice, 1)

        self.auto = QCheckBox("Auto-analiză")
        self.auto.setChecked(self.backend.brain_auto_enabled())
        self.auto.toggled.connect(self.backend.set_brain_auto)
        self.auto.setToolTip("Opțional: analiză AML per incident nou; fără inferențe când sistemul este sănătos.")
        self.auto.setStyleSheet(f"color: {TEXT_MUTED}; font-size: 10.5px;")
        foot.addWidget(self.auto)

        clear = QToolButton()
        clear.setText("⋯")
        clear.setToolTip("Opțiuni conversație")
        clear.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        clear_menu = QMenu(clear)
        clear_menu.addAction("Curăță istoricul afișat", self._clear_history)
        clear_menu.addAction("Ascunde mesajul selectat", self._hide_selected_history)
        clear_menu.addAction("Arată din nou istoricul", self._restore_history)
        clear_menu.addSeparator()
        clear_menu.addAction("Șterge conversația locală", self._delete_local_conversation)
        clear.setMenu(clear_menu)
        foot.addWidget(clear)

        self.char_count = QLabel()
        self.char_count.setStyleSheet(f"color: {TEXT_MUTED}; font-size: 10.5px; background: transparent; border: none;")
        foot.addWidget(self.char_count)
        self.input.textChanged.connect(self._update_char_count)
        self._update_char_count()

        cl.addLayout(foot)
        root.addWidget(composer)

        if hasattr(self.backend, "brain_intent_ready"):
            self.backend.brain_intent_ready.connect(self._receive_model_intent)
        self.backend.brain_advice_ready.connect(self._receive)
        self._inspect(None, None)

    def _dialogue_view(self):
        from PySide6.QtWidgets import QDialog
        desk = getattr(self.backend, 'dialogue', None)
        if not desk:
            self.advice.setText('Dialogul necesită conexiunea Bridge.')
            return
        dlg = QDialog(self)
        dlg.setWindowTitle('NEXUS și Coordonatorul')
        dlg.resize(760, 550)
        layout = QVBoxLayout(dlg)
        header = QLabel()
        header.setTextFormat(Qt.TextFormat.PlainText)
        header.setWordWrap(True)
        layout.addWidget(header)
        history = QPlainTextEdit()
        history.setReadOnly(True)
        layout.addWidget(history, 1)
        controls = QHBoxLayout()
        refresh = QPushButton('Actualizează')
        write = QPushButton('Scrie Coordonatorului')
        write.setEnabled(not self.input.toPlainText() and not self._pending_intent)
        write.setToolTip('Pregătește un mesaj în Brain. Trimiterea se confirmă separat.')
        close = QPushButton('Închide')
        controls.addWidget(refresh)
        controls.addStretch()
        controls.addWidget(write)
        controls.addWidget(close)
        layout.addLayout(controls)
        def reload_history():
            mode = self.backend.store.get_setting('nexus_dialog_mode', 'local')
            active = (self.backend.orchestrator_model() if mode == 'local' and self.backend.aml_enabled()
                      and self.backend.local_inference_allowed() else 'Reguli locale')
            state = (active if desk.enabled() else 'Consultări automate inactive')
            header.setText(state + ' · Ultimele 32 de evenimente. Mesajele lungi pot fi prescurtate. '
                           'Răspunsurile la întrebări nu confirmă livrarea rapoartelor anterioare.')
            history.setPlainText(desk.history() or 'Nicio consultare înregistrată încă.')
            history.verticalScrollBar().setValue(history.verticalScrollBar().maximum())
        refresh.clicked.connect(reload_history)
        write.clicked.connect(dlg.accept)
        close.clicked.connect(dlg.reject)
        reload_history()
        if dlg.exec() and not self.input.toPlainText() and not self._pending_intent:
            self.input.setPlainText('Spune Coordonatorului: ')
            self.input.moveCursor(QTextCursor.MoveOperation.End)
            self.input.setFocus()
        dlg.deleteLater()

    def _run_quick_command(self, cmd: str) -> None:
        self.input.setPlainText(cmd)
        self._ask()

    def _queue_refit(self):
        if not self._resize_pending:
            self._resize_pending = True
            QTimer.singleShot(0, self._refit_cards)

    def _refit_cards(self):
        self._resize_pending = False
        feed = self.feed
        if self._rebuilding_feed or not feed.isVisible():
            return
        bar = feed.verticalScrollBar()
        old = bar.value()
        follow = bar.maximum() - old <= 24
        anchor = feed.itemAt(QPoint(2, 1))
        top = feed.visualItemRect(anchor).top() if anchor else 0
        self._rebuilding_feed = True
        try:
            for i in range(feed.count()):
                item = feed.item(i)
                card = feed.itemWidget(item)
                if isinstance(card, BrainMessageCard):
                    item.setSizeHint(card.fit_width(feed.viewport().width()))
            feed.doItemsLayout()
            bar.setSingleStep(44)
            if follow:
                self._scroll_to_bottom()
            elif anchor:
                bar.setValue(bar.value() + feed.visualItemRect(anchor).top() - top)
            else:
                bar.setValue(old)
        finally:
            self._rebuilding_feed = False

    def _on_scroll_changed(self, value: int) -> None:
        if self._rebuilding_feed:
            return
        sb = self.feed.verticalScrollBar()
        if sb.maximum() - value <= 24:
            self.btn_jump_bottom.hide()

    def _scroll_to_bottom(self) -> None:
        sb = self.feed.verticalScrollBar()
        sb.setValue(sb.maximum())
        self.btn_jump_bottom.hide()

    def _update_char_count(self):
        count = len(self.input.toPlainText())
        self.char_count.setText(f"{count:,} / {MAX_MESSAGE_CHARS:,}".replace(",", " "))
        self.char_count.setStyleSheet(
            f"color: {COLOR_WARN if count > MAX_MESSAGE_CHARS else TEXT_MUTED}; "
            "font-size: 10.5px; background: transparent; border: none;"
        )

    def _populate_actions(self):
        self.actions_menu.clear()
        for button in self._action_buttons:
            if button.isEnabled():
                self.actions_menu.addAction(button.text(), button.click)
        if self.actions_menu.isEmpty():
            action = self.actions_menu.addAction("Nicio acțiune disponibilă")
            action.setEnabled(False)

    def _inline_actions_for_row(self, row: dict[str, Any]) -> list[tuple[str, str]]:
        """Compute safe, surgical inline buttons for active missions and issues."""
        key = str(row.get("key") or "")
        mid = str(row.get("mid") or "")
        agent = str(row.get("agent") or "")
        actions: list[tuple[str, str]] = []
        if key.startswith("mission:") and mid:
            m = next((x for x in self._evidence.get("missions", []) if x["id"] == mid), None)
            if m:
                st = m.get("state")
                if st in ("APPROVED", "PENDING_APPROVAL", "QUEUED") and m.get("revision"):
                    actions.append(("hold", "▶ Reia" if m.get("operator_hold") else "⏸ Pauză"))
                if st == "DISPATCHED" and m.get("revision") and m.get("tab_age_s") is not None and m["tab_age_s"] < 25 and m.get("tab_signals", {}).get("generating") is True:
                    actions.append(("stop_external", f"■ Stop {mid}"))
                local = self._local_activity.get(mid, {})
                ctrl = local.get("control") or {}
                if local.get("ok") and ctrl.get("active") and ctrl.get("attempt_id") == local.get("attempt_id"):
                    if ctrl.get("supports_pause", True) and not ctrl.get("stop_requested"):
                        actions.append(("local_continue" if ctrl.get("paused") else "local_pause", "▶ Continuă" if ctrl.get("paused") else "⏸ Pauză"))
                    if ctrl.get("supports_stop", True) and not ctrl.get("stop_requested"):
                        actions.append(("stop_local_mission", f"■ Stop {mid}"))
                elif any(x.get("id") == mid and x.get("status") == "RUNNING" and x.get("cancel_event") is not None for x in self.backend.active_executions()):
                    actions.append(("stop_local", f"■ Stop {mid}"))
                if st in ("UNCERTAIN", "BLOCKED", "FAILED") and m.get("revision"):
                    actions.append(("escalate", "↗ Escaladează"))
            if agent in self.backend.desk.mapping():
                actions.append(("browser", "🌐 Tab"))
            actions.append(("inspect", "Detalii"))
        elif key.startswith("tab:") and agent in self.backend.desk.mapping():
            actions.append(("browser", "🌐 Deschide tab"))
            actions.append(("inspect", "Semnale"))
        if not any(a[0] == "inspect" for a in actions):
            actions.append(("inspect", "Detalii"))
        return actions

    def _on_card_action(self, row_key: str, action_name: str) -> None:
        if action_name == "hide_history":
            self._hide_history_key(row_key)
            return
        for i in range(self.feed.count()):
            it = self.feed.item(i)
            if it and it.data(Qt.ItemDataRole.UserRole) == row_key:
                self.feed.setCurrentItem(it)
                break
        if action_name == "inspect":
            self.inspector_toggle.setChecked(True)
        elif action_name == "hold":
            self._hold_selected()
        elif action_name == "stop_external":
            self._stop_external()
        elif action_name == "stop_local":
            self._stop_local()
        elif action_name == "local_pause":
            self._pause_local_mission()
        elif action_name == "local_continue":
            self._continue_local_mission()
        elif action_name == "stop_local_mission":
            self._stop_local_mission()
        elif action_name == "escalate":
            self._escalate_selected()
        elif action_name == "browser":
            self._open_browser()

    def refresh_from_snapshot(self, snapshot, events, filters, answers=()):
        self._data = snapshot
        target = filters.mission_id
        self._evidence = evidence_snapshot(snapshot, target, limit=250)

        # Collect local executor activity automatically (no filter required!) plus any filtered local mission
        self._local_activity = dict(snapshot.get("local_live_activity") or {})
        if filters.agent or filters.mission_id:
            for mission in snapshot.get("active_missions", []):
                requested = str(mission.get("requested_agent") or mission.get("agent") or "")
                actual = str(mission.get("actual_executor") or mission.get("agent") or "")
                mid = str(mission.get("id") or "")
                if actual not in ("OLLAMA_LOCAL", "NEMOTRON") or mid in self._local_activity:
                    continue
                if filters.matches({"agent": requested, "requested_agent": requested, "actual_executor": actual, "mission_id": mid}):
                    act = self.backend.local_mission_activity(mid)
                    if act.get("ok"):
                        self._local_activity[mid] = act

        exchanges = [
            {"key": "reply:" + r["id"] + ":" + r["digest"], "ts": r["at"], "role": "coordinator",
             "title": ("Răspuns recuperat · " if r["recovered"] else "Răspuns primit · ") + r["id"],
             "agent": "COORDONATOR", "message": r["text"]} for r in answers]
        rows = build_brain_feed(
            snapshot,
            [e for e in events if not (e.get("kind") == "DIALOGUE_RECEIVED" and any(
                r["text"].startswith(e.get("detail") or " ") and abs(r["at"] - e.get("ts", 0)) < 3 for r in answers))],
            self._conversation + exchanges,
            filters,
            local_activities=self._local_activity,
            include_idle_tabs=False,
        )

        # Keep mission detail enriched with redacted error if present
        original = {m["id"]: m for m in snapshot.get("active_missions", [])}
        for r in rows:
            if r["key"].startswith("mission:"):
                raw = original.get(r["mid"], {})
                if raw.get("error"):
                    r["detail"] = r["detail"] + "\n\n" + redact_secrets(str(raw["error"]))[:2000]

        self._rows = {r["key"]: r for r in rows}

        # Real live decision banner (no more hiding last_decision inside a tooltip!)
        ap_on = bool(self._evidence.get("autopilot"))
        m_cnt = int(self._evidence.get("mission_count") or 0)
        issues = sum(m["state"] in ("UNCERTAIN", "BLOCKED", "FAILED") for m in self._evidence.get("missions", []))
        polls = snapshot.get("tab_polls") or {}
        tabs_total = len(polls)
        tabs_on = sum(1 for p in polls.values() if p.get("connected") and (p.get("age_s") is None or float(p["age_s"]) < 45))

        last_dec = redact_secrets(str(snapshot.get("last_decision") or "").strip())
        coord_rc = snapshot.get("coordinator_last_receipt") or {}
        coord_msg = str(coord_rc.get("message") or "").strip()

        clarification_hint = plain_reply_headline(snapshot, ap_on)
        if clarification_hint:
            headline_dec = clarification_hint
        elif last_dec and last_dec not in ("În așteptarea observațiilor.", "Oprit"):
            headline_dec = last_dec
        elif coord_msg:
            headline_dec = coord_msg
        elif ap_on and m_cnt:
            headline_dec = f"Autopilot activ · {m_cnt} misiuni în observație"
        elif ap_on:
            headline_dec = "Autopilot activ — monitorizez Coordonatorul și echipa"
        else:
            headline_dec = "Autopilot oprit · monitorizare pasivă"

        self.decision.setText(headline_dec)
        self.decision.setToolTip(headline_dec + "\n" + last_dec if clarification_hint and last_dec else last_dec or headline_dec)

        observed = snapshot.get("active_missions", [])
        running = sum(m.get("state") in ("DISPATCHED", "RUNNING", "VALIDATING") for m in observed)
        ready = sum(m.get("state") == "RESULT_READY" for m in observed)
        held = sum(bool(m.get("report_held")) for m in observed)
        self.report_review.setText(f"Restanțe ({ready})")
        self.report_review.setEnabled(bool(ready))
        meta_parts = [
            "Autopilot ACTIV" if ap_on else "Autopilot OPRIT",
            f"{running} în execuție", f"{ready} rezultate gata", f"{held} rezultate amânate",
        ]
        if issues:
            meta_parts.append(f"{issues} necesită atenție")
        if tabs_total:
            meta_parts.append(f"{tabs_on}/{tabs_total} taburi conectate")
        self.status.setText(" · ".join(meta_parts))

        self._rebuild()

    def _local_mission_rows(self, mission, activity):
        """Preserved helper for structured local-executor trace inspection & test compatibility."""
        mid = str(activity["mission_id"])
        requested = str(activity.get("assigned_agent") or activity.get("requested_agent") or mission.get("agent") or "—")
        actual = str(activity.get("actual_executor") or "OLLAMA_LOCAL")
        telemetry = {}
        progress = {}
        for item in activity.get("messages", []):
            if item.get("role") == "telemetry":
                try:
                    value = json.loads(item.get("content") or "{}")
                except (TypeError, ValueError):
                    value = {}
                if isinstance(value, dict):
                    telemetry.update(value)
            elif item.get("role") == "progress":
                try:
                    value = json.loads(item.get("content") or "{}")
                except (TypeError, ValueError):
                    value = {}
                if isinstance(value, dict):
                    progress = value

        model = str(
            telemetry.get("reported_model") or telemetry.get("configured_model") or telemetry.get("model")
            or "model neobservat"
        )
        model_source = "raportat de CLI" if telemetry.get("reported_model") else (
            "configurat în profil" if actual == "NEMOTRON" else "efectiv"
        )
        reasoning = str(telemetry.get("reasoning") or "nivel neobservat")
        step = telemetry.get("absolute_step", telemetry.get("step"))
        budget = telemetry.get("max_steps", telemetry.get("step_budget"))
        step_text = f"Pas {step}/{budget}" if step is not None and budget is not None else (
            "Execuție multi-pas nativă Codex CLI" if actual == "NEMOTRON" else "Pas neobservat"
        )
        tool_calls = telemetry.get("tool_calls")
        calls_text = f" · apeluri instrumente: {tool_calls}" if tool_calls is not None else ""
        duration = activity.get("duration_s")
        duration_text = f" · durată {duration}s" if duration is not None else ""
        if progress and progress.get("last_tool_ok") is True:
            last_progress = f"Ultimul progres confirmat: pas {progress.get('step')} · {progress.get('last_tool') or 'operație'}."
        elif progress:
            last_progress = f"Ultima etapă salvată: pas {progress.get('step')} · {progress.get('last_tool') or 'operație'}; rezultatul nu este confirmat."
        else:
            last_progress = "Ultimul progres confirmat: încă nu există o observație de progres salvată."
        mismatch = requested != actual
        summary = (
            f"Misiune {mid} · {activity.get('state') or mission.get('state')}\n"
            f"Agent desemnat: {requested} · Executant efectiv: {actual}"
            + (f"\nSubstituire înregistrată: {activity.get('reallocation_reason') or 'motiv neînregistrat'}" if mismatch else "")
            + (f"\nObiectiv: {activity.get('objective')}" if activity.get("objective") else "")
            + f"\nModel {model_source}: {model} · reasoning: {reasoning}"
            + f"\n{step_text}{calls_text}{duration_text}\n{last_progress}"
        )
        control = activity.get("control") or {}
        detail = {
            "mission_id": mid,
            "assigned_agent": requested,
            "actual_executor": actual,
            "state": activity.get("state"),
            "scope": activity.get("scope"),
            "objective": activity.get("objective"),
            "model_effective": telemetry.get("model"),
            "provider": activity.get("provider") or telemetry.get("provider"),
            "profile": telemetry.get("profile"),
            "configured_model": telemetry.get("configured_model"),
            "reported_model": telemetry.get("reported_model"),
            "reasoning_effective": telemetry.get("reasoning"),
            "latest_telemetry": telemetry,
            "last_confirmed_progress": progress,
            "checkpoint": activity.get("checkpoint"),
            "control": control,
            "error": activity.get("error"),
        }
        rows = [{
            "key": "local-summary:" + mid,
            "mid": mid,
            "agent": actual,
            "title": f"{actual} · {mid} · {'Executant substituit' if mismatch else 'Conversație de execuție'}",
            "message": summary,
            "detail": redact_secrets(json.dumps(detail, ensure_ascii=False, indent=2, default=str)),
            "technical_summary": last_progress,
            "issue": bool(activity.get("error")),
        }]

        messages = activity.get("messages") or []
        consumed: set[int] = set()
        for index, item in enumerate(messages):
            if index in consumed:
                continue
            role = str(item.get("role") or "")
            content = str(item.get("content") or "")
            at = float(item.get("at") or 0.0)
            stamp = time.strftime("%H:%M:%S", time.localtime(at)) if at else "—"
            if role in ("coord", "telemetry", "progress", "operator_queued"):
                if role == "progress":
                    try:
                        progress_item = json.loads(content)
                    except (TypeError, ValueError):
                        progress_item = {}
                    if not isinstance(progress_item, dict):
                        progress_item = {}
                    progress_message = (
                        f"Progres confirmat la pasul {progress_item.get('step', '—')}: "
                        f"{progress_item.get('last_tool') or 'operație'} "
                        f"({'confirmată' if progress_item.get('last_tool_ok') is True else 'neconfirmată'}); "
                        f"{progress_item.get('evidence_count', 0)} dovezi observate."
                    )
                    rows.append({
                        "key": f"local-progress:{mid}:{item.get('seq')}",
                        "mid": mid, "agent": actual,
                        "title": f"{stamp} · Checkpoint de execuție · {mid}",
                        "message": progress_message,
                        "detail": redact_secrets(content),
                        "issue": False,
                    })
                elif role == "operator_queued":
                    rows.append({
                        "key": f"local-intervention-queued:{mid}:{item.get('seq')}",
                        "mid": mid, "agent": actual,
                        "title": f"{stamp} · Intervenție operator pusă în coadă · {mid}",
                        "message": redact_secrets(content)[:500],
                        "detail": redact_secrets(content),
                        "issue": False,
                    })
                continue
            if role == "operator_undelivered":
                rows.append({
                    "key": f"local-intervention-undelivered:{mid}:{item.get('seq')}",
                    "mid": mid, "agent": actual,
                    "title": f"{stamp} · Intervenție operator nepredată · {mid}",
                    "message": (
                        "Misiunea s-a încheiat înainte de următorul punct sigur; intervenția nu a fost transmisă.\n"
                        + redact_secrets(content)[:500]
                    ),
                    "detail": redact_secrets(content),
                    "issue": True,
                })
                continue
            if role == "tool":
                result_index = None
                for later_index in range(index + 1, len(messages)):
                    if later_index in consumed:
                        continue
                    later_role = messages[later_index].get("role")
                    if later_role == "tool":
                        break
                    if later_role == "obs":
                        result_index = later_index
                        break
                if result_index is not None:
                    consumed.add(result_index)
                    result_item = messages[result_index]
                    detail_text = f"Apel instrument:\n{content}\n\nRezultat:\n{result_item.get('content') or ''}"
                    result_preview = str(result_item.get("content") or "")[:400]
                else:
                    detail_text = f"Apel instrument:\n{content}\n\nRezultatul nu este înregistrat încă."
                    result_preview = "Rezultatul nu este înregistrat încă."
                rows.append({
                    "key": f"local-tool:{mid}:{item.get('seq')}",
                    "mid": mid, "agent": actual,
                    "title": f"{stamp} · {content[:100]}",
                    "message": f"{content}\n{result_preview}",
                    "detail": redact_secrets(detail_text)[:12000],
                    "issue": False,
                })
                continue
            if role == "obs":
                title = "Rezultat instrument"
            elif role in ("thought", "assistant"):
                title = "Explicație furnizată de model" if role == "thought" else "Răspuns final al modelului"
            elif role == "cli_message":
                title = "Mesaj furnizat de model prin CLI"
            elif role in ("err", "diagnostic", "system"):
                title = "Eroare sau diagnostic"
            elif role in ("operator",):
                title = "Intervenție operator transmisă"
            else:
                continue
            rows.append({
                "key": f"local-trace:{mid}:{item.get('seq')}",
                "mid": mid, "agent": actual,
                "title": f"{stamp} · {title} · {mid}",
                "message": redact_secrets(content)[:700],
                "detail": redact_secrets(content)[:12000],
                "issue": role in ("err", "diagnostic"),
            })
        if not messages:
            rows.append({
                "key": f"local-no-trace:{mid}",
                "mid": mid, "agent": actual,
                "title": f"{actual} · {mid} · Nicio urmă de execuție înregistrată",
                "message": "Nu există încă apeluri de instrument sau explicații observate pentru această încercare.",
                "detail": "Activitatea modelului nu este simulată.",
                "issue": False,
            })
        return rows

    def _rebuild(self, *_args, force_scroll_bottom: bool = False):
        rows = display_order([r for r in self._rows.values()
                              if (not self.attention.isChecked() or r.get("issue"))
                              and visible_history(r, self._history_cutoff, self._history_hidden)])
        actions = {r["key"]: self._inline_actions_for_row(r) for r in rows}
        fingerprints = {r["key"]: row_signature(r, actions[r["key"]]) for r in rows}
        fp = tuple(fingerprints.items())
        if fp == self._last_fingerprint:
            self._inspect(self.feed.currentItem(), None)
            return
        self._last_fingerprint = None
        feed = self.feed
        sb = feed.verticalScrollBar()
        old_scroll = sb.value()
        was_at_bottom = force_scroll_bottom or self._initial_scroll_pending or sb.maximum() - old_scroll <= 28
        old_selected = self._selected
        old_keys = [feed.item(i).data(Qt.ItemDataRole.UserRole) for i in range(feed.count())]
        anchor = feed.itemAt(QPoint(2, 1))
        anchor_key = anchor.data(Qt.ItemDataRole.UserRole) if anchor else None
        anchor_y = feed.visualItemRect(anchor).top() if anchor else 0
        old_set = set(old_keys)
        wanted = [r["key"] for r in rows]
        by_key = {r["key"]: r for r in rows}
        self._rebuilding_feed = True
        previously_blocked = feed.blockSignals(True)
        feed.setUpdatesEnabled(False)
        try:
            # Keep unchanged widgets and remove only stale/moved rows. A moved
            # QListWidget item must receive a fresh widget (Qt owns the old one).
            for operation, index, key in reconcile_keys(old_keys, wanted):
                if operation == "remove":
                    item = feed.item(index)
                    feed.removeItemWidget(item)
                    feed.takeItem(index)
                    self._rendered_cards.pop(key, None)
                else:
                    item = QListWidgetItem()
                    item.setData(Qt.ItemDataRole.UserRole, key)
                    feed.insertItem(index, item)
            for index, key in enumerate(wanted):
                if self._rendered_cards.get(key) == fingerprints[key]:
                    continue
                item = feed.item(index)
                if feed.itemWidget(item) is not None:
                    feed.removeItemWidget(item)
                card = BrainMessageCard(by_key[key], actions[key], feed)
                card.action_triggered.connect(self._on_card_action)
                item.setSizeHint(card.fit_width(feed.viewport().width()))
                feed.setItemWidget(item, card)
                self._rendered_cards[key] = fingerprints[key]
            if not wanted:
                empty = QListWidgetItem("Nicio activitate recentă în filtrul curent.")
                empty.setFlags(Qt.ItemFlag.NoItemFlags)
                empty.setForeground(QColor(TEXT_MUTED))
                feed.addItem(empty)
            if old_selected in wanted:
                item = feed.item(wanted.index(old_selected))
                if feed.currentItem() != item:
                    feed.setCurrentItem(item)
            elif old_selected:
                feed.setCurrentRow(-1)
            feed.doItemsLayout()
            sb.setSingleStep(44)
            if was_at_bottom:
                self._initial_scroll_pending = False
                self._scroll_to_bottom()
            else:
                if anchor_key in wanted:
                    item = feed.item(wanted.index(anchor_key))
                    sb.setValue(sb.value() + feed.visualItemRect(item).top() - anchor_y)
                else:
                    sb.setValue(old_scroll)
                if any(key not in old_set and not by_key[key].get("pinned") for key in wanted):
                    self.btn_jump_bottom.show()
            self._last_fingerprint = fp
        finally:
            feed.setUpdatesEnabled(True)
            feed.blockSignals(previously_blocked)
            self._rebuilding_feed = False
        self._inspect(feed.currentItem(), None)

    def _inspect(self, current, _previous):
        self._selected = str(current.data(Qt.ItemDataRole.UserRole)) if current and current.data(Qt.ItemDataRole.UserRole) else ""
        r = self._rows.get(self._selected, {})
        self.detail_title.setText(r.get("title", "Inspector · selectează un mesaj"))
        txt = r.get("detail", "Dovezile asociate apar aici.") if self.raw_toggle.isChecked() else r.get("message", "Selectează un mesaj din flux pentru a vedea detaliile.")
        if not self.raw_toggle.isChecked() and r.get("technical_summary"):
            txt += "\n\n" + r["technical_summary"]
        if txt != self.detail.toPlainText():
            self.detail.setPlainText(txt)
        mid = r.get("mid")
        self.btn_copy.setEnabled(bool(r))
        self.btn_mission.setEnabled(bool(mid))
        self.btn_map.setEnabled(bool(mid or r.get("agent")))
        m = next((x for x in self._evidence.get("missions", []) if x["id"] == mid), None)
        self.btn_escalate.setEnabled(bool(m and m["state"] in ("UNCERTAIN", "BLOCKED", "FAILED") and m.get("revision")))
        self.btn_hold.setEnabled(bool(m and m["state"] in ("APPROVED", "PENDING_APPROVAL", "QUEUED") and m.get("revision")))
        self.btn_hold.setText("Eliberează din pauză" if m and m.get("operator_hold") else "Pauză în coadă")
        self.btn_browser.setEnabled(bool(r.get("agent") in self.backend.desk.mapping()))
        self.btn_stop_external.setEnabled(
            bool(
                m
                and m["state"] == "DISPATCHED"
                and m.get("revision")
                and m.get("tab_age_s") is not None
                and m["tab_age_s"] < 25
                and m.get("tab_signals", {}).get("generating") is True
            )
        )
        self.btn_stop.setEnabled(
            bool(
                mid
                and any(
                    x.get("id") == mid and x.get("status") == "RUNNING" and x.get("cancel_event") is not None
                    for x in self.backend.active_executions()
                )
            )
        )
        local = self._local_activity.get(mid or "", {})
        control = local.get("control") or {}
        local_active = bool(local.get("ok") and control.get("active") and control.get("attempt_id") == local.get("attempt_id"))
        self.btn_local_pause.setEnabled(local_active and control.get("supports_pause", True) and not control.get("paused") and not control.get("stop_requested"))
        self.btn_local_continue.setEnabled(local_active and control.get("supports_pause", True) and control.get("paused") and not control.get("stop_requested"))
        self.btn_local_intervene.setEnabled(local_active and control.get("supports_intervention", True) and not control.get("stop_requested"))
        self.btn_local_stop.setEnabled(local_active and control.get("supports_stop", True) and not control.get("stop_requested"))
        self.actions_button.setEnabled(any(b.isEnabled() for b in self._action_buttons))

    def _copy_selected(self):
        r = self._rows.get(self._selected, {})
        if r:
            QApplication.clipboard().setText(redact_secrets(r.get("title", "") + "\n" + r.get("message", "") + "\n" + r.get("detail", "")))
            self.advice.setText("Diagnostic copiat local.")

    def _append_conversation(self, title, message, mid=""):
        self._turn_serial += 1
        now = time.time()
        is_op = title.startswith("OPERATOR")
        is_aml = "AML" in title and not is_op
        row = {
            "key": f"brain:{self._turn_serial}",
            "ts": now,
            "stamp": time.strftime("%H:%M:%S", time.localtime(now)),
            "role": "operator" if is_op else ("aml" if is_aml else "system"),
            "mid": mid,
            "agent": "",
            "badge": "TU · OPERATOR" if is_op else ("AML · ANALIZĂ" if is_aml else "CREIER NEXUS"),
            "role_kind": "operator" if is_op else ("aml" if is_aml else "brain"),
            "title": title,
            "headline": title,
            "message": redact_secrets(message),
            "text": redact_secrets(message),
            "detail": redact_secrets(message),
            "issue": title == "AML · analiză nereușită",
            "pinned": False,
        }
        self._conversation.append(row)
        self._conversation = self._conversation[-24:]
        self._rows[row["key"]] = row
        self._rebuild()

    def _open_selected(self):
        mid = self._rows.get(self._selected, {}).get("mid")
        if mid:
            self.open_mission.emit(mid)

    def _map_selected(self):
        r = self._rows.get(self._selected, {})
        self.focus_map.emit(r.get("agent", ""), r.get("mid", ""))

    def _open_browser(self):
        import webbrowser
        from nexus_conversations import valid_url

        role = self._rows.get(self._selected, {}).get("agent")
        url = self.backend.desk.mapping().get(role)
        if url:
            try:
                webbrowser.open(valid_url(url))
                self.advice.setText("Conversație deschisă în browser.")
            except ValueError:
                self.advice.setText("Conversația nu are un URL valid.")

    def _hold_selected(self, requested_hold=None):
        mid = self._rows.get(self._selected, {}).get("mid")
        m = next((x for x in self._evidence["missions"] if x["id"] == mid), None)
        if not m or not m.get("revision"):
            return
        hold = not m.get("operator_hold", False) if requested_hold is None else requested_hold
        if hold == m.get("operator_hold", False):
            self.advice.setText("Misiunea este deja în starea solicitată.")
            return
        question = (
            f"Pune {mid} în pauză înainte de lansare?"
            if hold
            else f"Eliberează {mid} din pauză? Dacă este aprobată și Autopilot este activ, devine eligibilă conform regulilor existente."
        )
        if QMessageBox.question(self, "Confirmare", question) != QMessageBox.StandardButton.Yes:
            return
        ok = self.backend.brain_hold_mission(mid, m["revision"][0], hold)
        msg = ("Pauză în coadă înregistrată." if hold else "Pauză în coadă eliminată.") if ok else "Starea misiunii s-a schimbat; nicio modificare."
        self.advice.setText(msg)
        self.refresh_requested.emit()

    def _escalate_selected(self):
        mid = self._rows.get(self._selected, {}).get("mid")
        m = next((x for x in self._evidence["missions"] if x["id"] == mid), None)
        if not m or not m.get("revision"):
            return
        if QMessageBox.question(self, "Confirmare", f"Solicită verificarea {mid} de către Coordonator prin canalul autorizat? Nu se retransmite misiunea.") != QMessageBox.StandardButton.Yes:
            return
        ok = self.backend.brain_escalate(mid, m["revision"])
        self.advice.setText("Solicitare înregistrată; livrarea nu este încă confirmată." if ok else "Starea a fost schimbată; nu s-a înregistrat o solicitare.")
        self.refresh_requested.emit()

    def _stop_external(self):
        mid = self._rows.get(self._selected, {}).get("mid")
        m = next((x for x in self._evidence["missions"] if x["id"] == mid), None)
        if not m or not m.get("revision"):
            return
        if QMessageBox.question(self, "Confirmare", f"Solicită Stop doar pentru tura activă {mid}? Rezultatul va rămâne nevalidat; lucrul anterior poate să fi avut deja efecte.") != QMessageBox.StandardButton.Yes:
            return
        ok = self.backend.brain_stop_external(mid, m["revision"])
        self.advice.setText("Stop solicitat; aștept confirmarea browserului, maximum 40s." if ok else "Stop indisponibil: starea sau identitatea turei nu mai este confirmată.")
        self.refresh_requested.emit()

    def _stop_local(self):
        mid = self._rows.get(self._selected, {}).get("mid")
        if not mid:
            return
        token = next((x.get("cancel_event") for x in self.backend.active_executions() if x.get("id") == mid and x.get("status") == "RUNNING"), None)
        if token is None:
            return
        if QMessageBox.question(self, "Confirmare", f"Solicită oprirea cooperativă doar pentru {mid}?") != QMessageBox.StandardButton.Yes:
            return
        self.advice.setText(self.backend.brain_stop_local(mid, token))
        self.refresh_requested.emit()

    def _selected_local_control(self):
        mid = self._rows.get(self._selected, {}).get("mid")
        activity = self._local_activity.get(mid or "")
        if not activity or not activity.get("control", {}).get("active"):
            self.advice.setText("Nu există o execuție locală activă pentru misiunea selectată.")
            return None
        return mid, activity

    def _pause_local_mission(self):
        selected = self._selected_local_control()
        if selected:
            mid, activity = selected
            result = self.backend.brain_pause_local_mission(mid, activity["attempt_id"])
            self.advice.setText(result["message"])
            self.refresh_requested.emit()

    def _continue_local_mission(self):
        selected = self._selected_local_control()
        if selected:
            mid, activity = selected
            result = self.backend.brain_continue_local_mission(mid, activity["attempt_id"])
            self.advice.setText(result["message"])
            self.refresh_requested.emit()

    def _intervene_local_mission(self):
        selected = self._selected_local_control()
        if not selected:
            return
        mid, activity = selected
        text, accepted = QInputDialog.getMultiLineText(
            self,
            "Intervenție pentru executant",
            "Mesaj suplimentar pentru următorul punct sigur. Nu extinde mandatul sau permisiunile:",
        )
        if not accepted:
            return
        result = self.backend.brain_intervene_local_mission(mid, activity["attempt_id"], text)
        self.advice.setText(result["message"])
        self.refresh_requested.emit()

    def _stop_local_mission(self):
        selected = self._selected_local_control()
        if not selected:
            return
        mid, activity = selected
        if QMessageBox.question(
            self,
            "Confirmă oprirea misiunii",
            f"Solicită oprirea la următorul punct sigur pentru {mid}? Autopilotul rămâne activ; efectele deja începute pot fi finalizate.",
        ) != QMessageBox.StandardButton.Yes:
            return
        result = self.backend.brain_stop_local_mission(mid, activity["attempt_id"])
        self.advice.setText(result["message"])
        self.refresh_requested.emit()

    def _save_history_view(self):
        self.backend.store.set_setting("brain_view_history_v2", json.dumps({
            "cutoff": self._history_cutoff, "hidden": self._history_hidden
        }))
        self._rebuild()

    def _history_menu(self, pos):
        item = self.feed.itemAt(pos)
        if item is None:
            return
        menu = QMenu(self.feed)
        key = item.data(Qt.ItemDataRole.UserRole)
        row = self._rows.get(key, {})
        if row and not row.get("pinned"):
            menu.addAction("Ascunde acest mesaj", lambda: self._hide_history_key(key))
        menu.addAction("Curăță istoricul afișat", self._clear_history)
        menu.exec(self.feed.viewport().mapToGlobal(pos))

    def _hide_history_key(self, key):
        row = self._rows.get(key)
        if not row or row.get("pinned"):
            self.advice.setText("Stările curente rămân vizibile.")
            return
        self._history_hidden[history_identity(row)] = time.time()
        self._save_history_view()

    def _hide_selected_history(self):
        item = self.feed.currentItem()
        if item:
            self._hide_history_key(item.data(Qt.ItemDataRole.UserRole))

    def _clear_history(self):
        if QMessageBox.question(self, "Curăță fluxul", "Ascunzi istoricul de până acum? Stările curente, misiunile și auditul rămân intacte.") != QMessageBox.StandardButton.Yes:
            return
        self._history_cutoff = time.time()
        self._history_hidden.clear()
        self._save_history_view()

    def _delete_local_conversation(self):
        if self._request_pending:
            self.advice.setText("Așteaptă încheierea analizei curente înainte de ștergere.")
            return
        if QMessageBox.question(self, "Șterge conversația", "Ștergi conversația locală Brain Direct? Auditul operațional și misiunile rămân intacte.") != QMessageBox.StandardButton.Yes:
            return
        if self.backend.clear_brain_history():
            self._conversation.clear()
            self._rows = {k: v for k, v in self._rows.items() if not k.startswith("brain:")}
            self._rebuild()
        else:
            self.advice.setText("Conversația este ocupată; istoricul nu a fost șters.")

    def _restore_history(self):
        self._history_cutoff = 0.0
        self._history_hidden.clear()
        self._save_history_view()

    def submit_diagnostic_prompt(self, prompt: str) -> None:
        """Used by 'Explică eroarea' from Centru Operațional to ask Brain Direct directly."""
        clean = str(prompt or "").strip()
        if not clean:
            return
        self._cancel_pending_intent()
        if not self._request(clean):
            self.input.setPlainText(clean)

    def _select_mission_row(self, mid: str) -> bool:
        target = "mission:" + mid
        item = next(
            (self.feed.item(i) for i in range(self.feed.count()) if self.feed.item(i) and self.feed.item(i).data(Qt.ItemDataRole.UserRole) == target),
            None,
        )
        if item is not None:
            self.feed.setCurrentItem(item)
            return True
        return False

    def _execute_mission_stop(self, mid: str, *, confirmed: bool = False) -> tuple[bool, str]:
        """Stop a single mission across ALL execution paths (local Autopilot, manual _active_runs, browser ChatGPT)."""
        self._select_mission_row(mid)
        # 1. Autopilot local mission control (_local_mission_controls)
        local = self._local_activity.get(mid) or (self.backend.local_mission_activity(mid) if hasattr(self.backend, "local_mission_activity") else {})
        ctrl = local.get("control") or {}
        if local.get("ok") and ctrl.get("active") and ctrl.get("attempt_id") == local.get("attempt_id"):
            if not confirmed:
                self._stop_local_mission()
                return True, self.advice.text()
            res = self.backend.brain_stop_local_mission(mid, local["attempt_id"])
            return bool(res.get("ok")), str(res.get("message") or "")
        # 2. Direct local execution (_active_runs)
        token = next((x.get("cancel_event") for x in self.backend.active_executions() if x.get("id") == mid and x.get("status") == "RUNNING"), None)
        if token is not None:
            if not confirmed:
                self._stop_local()
                return True, self.advice.text()
            return True, str(self.backend.brain_stop_local(mid, token))
        # 3. External browser ChatGPT worker
        m = next((x for x in self._evidence.get("missions", []) if x["id"] == mid), None)
        if m and m["state"] == "DISPATCHED" and m.get("revision"):
            if not confirmed:
                if self.btn_stop_external.isEnabled():
                    self._stop_external()
                    return True, self.advice.text()
            else:
                ok = self.backend.brain_stop_external(mid, m["revision"])
                return ok, ("Stop solicitat; aștept confirmarea browserului, maximum 40s." if ok else "Stop extern indisponibil (generarea nu are heartbeat activ <25s).")
        # 4. Queued / Approved -> put on hold
        if m and m["state"] in ("APPROVED", "PENDING_APPROVAL", "QUEUED") and m.get("revision"):
            ok = self.backend.brain_hold_mission(mid, m["revision"][0], True)
            return ok, (f"Misiunea {mid} a fost pusă în pauză înainte de lansare." if ok else "Nu am putut pune pauză pe misiune.")
        return False, f"Nu există o execuție individuală activă pentru {mid}."

    def _execute_mission_pause_resume(self, mid: str, pause: bool, *, confirmed: bool = False) -> tuple[bool, str]:
        self._select_mission_row(mid)
        local = self._local_activity.get(mid) or (self.backend.local_mission_activity(mid) if hasattr(self.backend, "local_mission_activity") else {})
        ctrl = local.get("control") or {}
        if local.get("ok") and ctrl.get("active") and ctrl.get("attempt_id") == local.get("attempt_id"):
            res = (
                self.backend.brain_pause_local_mission(mid, local["attempt_id"])
                if pause
                else self.backend.brain_continue_local_mission(mid, local["attempt_id"])
            )
            return bool(res.get("ok")), str(res.get("message") or "")
        m = next((x for x in self._evidence.get("missions", []) if x["id"] == mid), None)
        if m and m["state"] in ("APPROVED", "PENDING_APPROVAL", "QUEUED") and m.get("revision"):
            if not confirmed:
                self._hold_selected(pause)
                return True, self.advice.text()
            ok = self.backend.brain_hold_mission(mid, m["revision"][0], pause)
            return ok, (("Pauză în coadă înregistrată." if pause else "Pauză în coadă eliminată.") if ok else "Starea misiunii s-a schimbat.")
        return False, f"Pauza/reluarea nu este disponibilă pentru starea curentă a {mid}."

    def _execute_local_intervention(self, mid: str, instruction: str) -> tuple[bool, str]:
        local = self._local_activity.get(mid) or (self.backend.local_mission_activity(mid) if hasattr(self.backend, "local_mission_activity") else {})
        ctrl = local.get("control") or {}
        if not (local.get("ok") and ctrl.get("active") and ctrl.get("attempt_id") == local.get("attempt_id")):
            return False, f"Nu există o execuție locală activă pe {mid} care să primească intervenții din mers."
        res = self.backend.brain_intervene_local_mission(mid, local["attempt_id"], instruction)
        return bool(res.get("ok")), str(res.get("message") or "")

    def _show_intent_proposal(self, proposal: dict[str, Any], raw_text: str) -> None:
        mid = str(proposal.get("target") or "") if proposal.get("kind") in MISSION_CONTROL_KINDS else ""
        binding = self.backend.brain_confirmation_context(mid)
        if mid:
            observed = next((m for m in self._evidence.get("missions", []) if m.get("id") == mid), None)
            if not observed or not observed.get("revision") or observed["revision"] != binding["revision"]:
                self.advice.setText("Starea misiunii s-a schimbat; repetă solicitarea.")
                return
        self._pending_intent = copy.deepcopy(proposal)
        self._pending_intent_raw = raw_text
        self._intent_binding = (mid, binding, time.monotonic())
        self.intent_title.setText(f"Am înțeles: {proposal.get('title', 'Intervenție operator')}")
        summary = str(proposal.get("summary") or "")
        if proposal.get("kind") in ("MESSAGE_COORDINATOR", "INTERVENE_LOCAL", "STOP_AND_MESSAGE_COORDINATOR"):
            summary += "\n\nTextul integral propus (verifică înainte de confirmare):\n" + str(proposal.get("payload") or "")
        self.intent_summary.setText(summary)
        self.btn_intent_confirm.setText(str(proposal.get("confirm_label") or "✓ Execută acum"))
        self.intent_card.show()
        self.advice.setText("Confirmă acțiunea sau alege «Doar explicație».")

    def _cancel_pending_intent(self) -> None:
        self._pending_intent = None
        self._intent_binding = None
        self._intent_request = None
        self._pending_intent_raw = ""
        self.intent_card.hide()

    def _fallback_pending_intent_to_aml(self) -> None:
        raw = self._pending_intent_raw
        self._cancel_pending_intent()
        if raw and self._request(raw):
            self.input.clear()

    def _execute_bound_control(self, kind, mid, payload, identity):
        attempt = identity.get("local_attempt")
        revision = identity.get("revision")
        if attempt:
            if kind == "STOP_MISSION":
                res = self.backend.brain_stop_local_mission(mid, attempt)
            elif kind in ("HOLD_MISSION", "PAUSE_MISSION"):
                res = self.backend.brain_pause_local_mission(mid, attempt)
            elif kind == "RESUME_MISSION":
                res = self.backend.brain_continue_local_mission(mid, attempt)
            elif kind == "INTERVENE_LOCAL":
                res = self.backend.brain_intervene_local_mission(mid, attempt, payload)
            else:
                return False, "Operație indisponibilă pentru execuția locală."
            return res.get("ok") is True, str(res.get("message") or "")
        if not revision:
            return False, "Identitatea misiunii nu mai este confirmată."
        if kind == "STOP_MISSION" and identity.get("manual_token") is not None:
            msg = self.backend.brain_stop_local(mid, identity["manual_token"])
            return msg.startswith("Oprire solicitată pentru "), msg
        if kind == "STOP_MISSION" and revision[3] == "DISPATCHED":
            ok = self.backend.brain_stop_external(mid, revision)
            return ok, "Oprire solicitată; efectul rămâne neconfirmat." if ok else "Solicitarea de oprire nu a fost acceptată."
        if kind in ("STOP_MISSION", "HOLD_MISSION", "PAUSE_MISSION", "RESUME_MISSION") and revision[3] in ("APPROVED", "PENDING_APPROVAL", "QUEUED"):
            ok = self.backend.brain_hold_mission(mid, revision[0], kind != "RESUME_MISSION", expected_revision=revision)
            return ok, "Controlul cozii a fost înregistrat." if ok else "Starea misiunii s-a schimbat."
        if kind == "ESCALATE_MISSION":
            ok = self.backend.brain_escalate(mid, revision)
            return ok, "Verificare solicitată." if ok else "Escaladare indisponibilă."
        return False, "Acțiune indisponibilă pentru starea confirmată."

    def _confirm_pending_intent(self) -> None:
        prop = self._pending_intent
        raw = self._pending_intent_raw
        bound = self._intent_binding
        self._cancel_pending_intent()
        if not prop or not bound:
            return
        mid, identity, created = bound
        if not confirmation_is_current(raw, self.input.toPlainText(), identity,
                                       self.backend.brain_confirmation_context(mid), created, time.monotonic()):
            self.advice.setText("Confirmare expirată sau stare/intenție schimbată. Repetă solicitarea; nicio acțiune executată.")
            return
        kind = str(prop.get("kind") or "")
        target = str(prop.get("target") or "")
        payload = str(prop.get("payload") or "")

        ok = False
        outcome_msg = ""
        if kind == "SWITCH_EXECUTOR":
            ok, outcome_msg = self.backend.switch_primary_executor(payload)
        elif kind == "ASK_COORDINATOR":
            if not self.backend.autopilot.enabled:
                outcome_msg = "Pornește mai întâi Autopilotul pentru a întreba Coordonatorul."
            else:
                ok = self.backend.ask_coordinator() is True
                outcome_msg = "Solicitare pusă în coadă; livrare neconfirmată." if ok else "Solicitarea nu a fost pusă în coadă."
        elif kind == "MESSAGE_COORDINATOR":
            if prop.get('continuity_token'):
                try:
                    current_status = self.backend.brain_continuity_status()
                except Exception:
                    current_status = {}
                if (current_status.get('token') != prop['continuity_token']
                        or current_status.get('draft') != payload):
                    self.advice.setText('Contextul s-a schimbat. Pregătește din nou clarificarea; nicio trimitere.')
                    return
            if prop.get('receipt_ids'):
                from nexus_ui.report_diagnostic import receipt_question
                try:
                    current = receipt_question([self.backend.coordinator_report_status(rid) for rid in prop['receipt_ids']])
                except Exception:
                    current = ''
                if not current or current != payload:
                    self.advice.setText('Rapoartele s-au schimbat. Verifică restanțele din nou. Nu am trimis întrebarea.')
                    return
            ok, outcome_msg = self.backend.send_operator_message_to_coordinator(payload)
        elif kind == "STOP_AND_MESSAGE_COORDINATOR":
            ok_s, msg_s = self._execute_bound_control("STOP_MISSION", target, "", identity)
            # This is a separate operator-approved operation, not evidence that stop succeeded.
            if not ok_s:
                ok_c, msg_c = False, "Neexecutată: prima solicitare nu a fost acceptată; replanifică explicit."
            else:
                ok_c, msg_c = self.backend.send_operator_message_to_coordinator(payload)
            status, outcome_msg = summarize_action_outcomes([("Oprire", ok_s, msg_s), ("Mesaj Coordonator", ok_c, msg_c)])
            ok = status == "PASS"
        elif kind in MISSION_CONTROL_KINDS:
            ok, outcome_msg = self._execute_bound_control(kind, target, payload, identity)
        elif kind == "OPEN_DEFERRED":
            self.open_deferred_requested.emit()
            ok, outcome_msg = True, "Am deschis inspectorul răspunsului tardiv în Centru Operațional."

        self.input.clear()
        if kind != "STOP_AND_MESSAGE_COORDINATOR":
            outcome_msg = summarize_action_outcomes([(kind, ok, outcome_msg)])[1]
        self.advice.setText(outcome_msg.splitlines()[0][:140])
        self.backend.brain_record_directive(raw, target)
        self._append_conversation("OPERATOR · intervenție confirmată", raw, target)
        self._append_conversation("NEXUS · execuție", outcome_msg, target)
        self.refresh_requested.emit()

    def _review_reports(self, *, scan=False):
        from nexus_ui.report_review import review_reports
        drafts = []
        can_draft = not self.input.toPlainText() and not self._pending_intent
        outcome = review_reports(self, self.backend, self.review_report_requested.emit, scan=scan,
                                 draft=(lambda text, ids: drafts.append((text, ids))) if can_draft else None)
        self._append_conversation("NEXUS · raportare", outcome)
        self.advice.setText(outcome.splitlines()[0][:140])
        if drafts and not self.input.toPlainText() and not self._pending_intent:
            question, ids = drafts[0]
            raw = 'Spune Coordonatorului: ' + question
            self.input.setPlainText(raw)
            self._show_intent_proposal(dict(kind='MESSAGE_COORDINATOR', payload=question, receipt_ids=ids,
                title='Verificarea primirii rapoartelor', confirm_label='Trimite întrebarea',
                summary='Întrebarea conține doar identificatori. Confirmă separat trimiterea către Coordonator.'), raw)
        self.refresh_requested.emit()

    def _ask(self):
        question = self.input.toPlainText().strip()
        if not question:
            return
        if len(question) > MAX_MESSAGE_CHARS:
            self.advice.setText(f"Mesaj prea lung ({len(question)} caractere). Limita este {MAX_MESSAGE_CHARS}; textul a fost păstrat integral.")
            return
        self._cancel_pending_intent()

        from aml.continuity_status import request_kind
        continuity_kind = request_kind(question)
        if continuity_kind:
            try:
                result = self.backend.brain_continuity_status()
            except Exception as exc:
                self._append_conversation("NEXUS · continuitate", "Diagnostic local indisponibil: " + type(exc).__name__)
                self.advice.setText("Nu am inițiat nicio acțiune.")
                return
            self._append_conversation("OPERATOR · solicitare", question)
            self._append_conversation("NEXUS · continuitate", result['text'])
            if continuity_kind == 'draft' and result['draft']:
                self._show_intent_proposal(dict(kind='MESSAGE_COORDINATOR', payload=result['draft'],
                    title='Clarificare operațională', summary='Ciornă fără mandate noi.',
                    continuity_token=result['token'], confirm_label='Trimite întrebarea'), question)
            else:
                self.input.clear()
                self.advice.setText('Diagnostic local · nicio acțiune externă inițiată')
            return

        from nexus_ui.ops_helpers import archived_review_request, restore_local_review
        archived = archived_review_request(question)
        if archived:
            rid, digest = archived
            try:
                result = restore_local_review(self.backend.store, rid, digest)
                answer = result['text']
            except Exception as exc:
                answer = 'Recuperare locală neconfirmată: ' + type(exc).__name__
            self._append_conversation('OPERATOR · solicitare', question)
            self._append_conversation('NEXUS · recuperare locală', answer)
            self.advice.setText('Recuperare locală · nicio acțiune externă inițiată')
            self.input.clear()
            self.refresh_requested.emit()
            return

        # A single explicitly named mission can be inspected without the feed's
        # filter, an AML call, or a mutation of the operational registry.
        from nexus_ui.ops_helpers import mission_inspection_request, inspect_mission_locally
        inspection = mission_inspection_request(question)
        if inspection:
            mode, mid = inspection
            try:
                bundle = inspect_mission_locally(self.backend, mid)
                answer = bundle['text']
                copied = False
                if mode == 'copy' and bundle['ok']:
                    try:
                        clipboard = QApplication.clipboard()
                        clipboard.setText(answer)
                        copied = clipboard.text() == answer
                    except Exception:
                        pass
                    answer += ('\nDiagnostic copiat în clipboard.' if copied else
                               '\nCopierea nu a putut fi confirmată.')
            except Exception as exc:
                answer = 'Diagnostic local indisponibil: ' + type(exc).__name__
            self._append_conversation('OPERATOR · solicitare', question, mid)
            self._append_conversation('NEXUS · diagnostic misiune', answer, mid)
            self.advice.setText('Diagnostic local · nicio acțiune externă inițiată')
            self.input.clear()
            return

        # A delivery request is not a request for an AML explanation. Open the
        # existing report controls with current persisted evidence.
        from aml.workspace_lookup import parse_lookup
        if parse_lookup(question):
            if self._request(question):
                self.input.clear()
                self.advice.setText('Caut local după nume în workspace. Nu citesc fișierele.')
            return
        if re.match(r'^(?:te rog[, ]+)?(?:caut[ăa]|g[ăa]se[șşs]te)\s+(?:fi[șşs]ier|[A-Za-z]:|[./\\])', question, re.I):
            self.advice.setText('Scrie „Caută fișierul README.md”. Căutarea acceptă un nume simplu în workspace.')
            return
        command = parse_command(question)
        norm = ''.join(c for c in unicodedata.normalize("NFD", question.lower()) if unicodedata.category(c) != "Mn")
        request_check = report_action_request(question)
        if (not command or (command[0] == "INSPECT" and command[1] in {"rapoartele", "rezultatele", "restantele"}
                and not any(m["id"].casefold() == command[1].casefold() for m in self._evidence.get("missions", [])))) and (request_check or re.fullmatch(
                r"(?:arata|deschide|recupereaza|reconciliaza|verifica) (?:rapoartele|rezultatele|restantele)(?: restante| amanate)?[.!]?", norm)):
            self._append_conversation("OPERATOR · solicitare", question)
            self.input.clear()
            self._review_reports(scan=request_check or norm.startswith(("recupereaza ", "reconciliaza ", "verifica ")))
            return

        if not command and re.match(r"^(?:ce (?:a |mi-a )?(?:raspuns|spus|transmis)|a raspuns|ultimul raspuns|arata(?:-mi)? raspunsul)\b", norm) and "coordonator" in norm:
            answers = self.backend.coordinator_answers()
            latest = [r for r in answers if not r['recovered']]
            msg = ('Ultimul răspuns direct salvat · ' + latest[-1]['id'] + '\n' + latest[-1]['text']
                   if latest else 'Nu am un răspuns direct verificabil în registrul conversației.')
            pending = self.backend.autopilot.pending_report
            if pending:
                msg += '\nÎncă aștept confirmarea pentru ' + pending['id'] + '.'
            self._append_conversation("OPERATOR · întrebare", question)
            self._append_conversation("NEXUS · Coordonator", msg)
            self.input.clear()
            self.advice.setText("Am verificat registrul local al conversației.")
            return

        if not command and re.match(r"^(?:te rog (?:sa )?)?intreaba(?:-l)? (?:pe )?coordonator(?:ul)?[ ,:]+", norm):
            payload = re.sub(r"^(?:te rog (?:s[aă] )?)?[iî]ntreab[aă](?:-l)? (?:pe )?coordonator(?:ul)?[ ,:]+",
                             "", question, flags=re.I).strip()
            if payload and payload != question:
                command = ("MESSAGE_COORDINATOR", payload)
        if command and command[0] in ("MESSAGE_COORDINATOR", "ASK_COORDINATOR", "SWITCH_EXECUTOR"):
            action, payload = command
            summary = {"MESSAGE_COORDINATOR": "Pregătesc mesajul pentru conversația Coordonatorului.",
                       "ASK_COORDINATOR": "Solicit următoarea decizie în conversația Coordonatorului.",
                       "SWITCH_EXECUTOR": "Schimb executantul principal în " + payload + "."}[action]
            if action != "SWITCH_EXECUTOR" and not self.backend.desk.mapping().get("COORDONATOR"):
                self.advice.setText("Conversația Coordonatorului nu este asociată. Verifică echipa.")
                return
            self._show_intent_proposal(dict(kind=action, payload=payload, title="Confirmare", summary=summary), question)
            return

        # A question about reporting never schedules delivery.
        if report_question(question) and (not command or (command[0] == "INSPECT" and
                not any(m["id"].casefold() == command[1].casefold() for m in self._evidence.get("missions", [])))):
            try:
                answer = self.backend.brain_report_diagnostic()
            except Exception as exc:
                answer = "Diagnostic indisponibil: " + redact_secrets(str(exc))[:300]
            self._append_conversation("OPERATOR · solicitare", question)
            self._append_conversation("NEXUS · diagnostic raportare", answer)
            self.advice.setText("Diagnostic local · nicio acțiune externă inițiată")
            self.input.clear()
            return

        # Tier 1: Explicit deterministic commands (instant, 0 VRAM)
        if command:
            action, wanted = command
            if action == "SELF_HEAL_STATUS":
                from nexus_self_heal import status_text

                msg = status_text(self.backend.diagnostic_snapshot())
                self.input.clear()
                self.advice.setText("Diagnostic local disponibil în conversație.")
                self._append_conversation("OPERATOR · diagnostic", question, "")
                self._append_conversation("NEXUS · stare infrastructură", msg, "")
                return
            if action == "INTERVENE":
                wanted_mid, iv_text = wanted.split("|", 1)
                matches = [m for m in self._evidence["missions"] if m["id"].lower() == wanted_mid]
                if len(matches) != 1:
                    self.advice.setText("ID de misiune absent sau ambiguu. Nu execut nicio intervenție.")
                    return
                mid = matches[0]["id"]
                self.input.clear()
                _ok, msg = self._execute_local_intervention(mid, iv_text)
                self.advice.setText(msg)
                self.backend.brain_record_directive(question, mid)
                self._append_conversation("OPERATOR · intervenție directă", question, mid)
                self._append_conversation("NEXUS · execuție", msg, mid)
                self.refresh_requested.emit()
                return

            matches = [m for m in self._evidence["missions"] if m["id"].lower() == wanted]
            if len(matches) != 1:
                self.advice.setText("ID de misiune absent sau ambiguu. Nu execut nicio directivă.")
                return
            mid = matches[0]["id"]
            if not self._select_mission_row(mid):
                self.advice.setText("Ținta nu este vizibilă în filtrul curent. Selectează misiunea și reîncearcă.")
                return
            self.input.clear()
            if action == "STOP":
                _ok, msg = self._execute_mission_stop(mid, confirmed=False)
                if msg:
                    self.advice.setText(msg)
            elif action in ("HOLD", "RELEASE"):
                _ok, msg = self._execute_mission_pause_resume(mid, action == "HOLD", confirmed=False)
                if msg:
                    self.advice.setText(msg)
            elif action == "ESCALATE":
                if self.btn_escalate.isEnabled():
                    self._escalate_selected()
                else:
                    self.advice.setText("Misiunea nu are un incident eligibil pentru escaladare.")
            elif action == "INSPECT":
                self.inspector_toggle.setChecked(True)
                self.advice.setText("Inspectorul afișează ultima observație locală pentru " + mid + ".")
                self.refresh_requested.emit()
            self.backend.brain_record_directive(question, mid)
            self._append_conversation("OPERATOR · directivă primită", question, mid)
            return

        # Tier 2: Natural-language intervention router -> 1-click inline confirmation card (never auto-executes)
        has_deferred = bool(
            self.backend.deferred_replies_for_review()
            if hasattr(self.backend, "deferred_replies_for_review")
            else []
        )
        proposal = propose_natural_intent(
            question,
            self._evidence,
            local_activities=self._local_activity,
            has_deferred_replies=has_deferred,
        )
        if proposal is not None:
            self._show_intent_proposal(proposal, question)
            return

        # Ornith interprets explicit requests independently of the mission executor.
        request_id = uuid.uuid4().hex
        evidence = copy.deepcopy(self._evidence)
        if model_intent_candidate(question, evidence) and hasattr(self.backend, "request_brain_intent"):
            # Capture only the one explicitly named mission; don't infer identity from a later selection.
            mid = next((m["id"] for m in evidence.get("missions", []) if model_intent_candidate(question, {"missions": [m]})), "")
            original = self.backend.brain_confirmation_context(mid)
            if mid and self.backend.request_brain_intent(request_id, question, evidence):
                self._intent_request = (request_id, question, evidence, time.monotonic(), mid, original)
                self.advice.setText("Modelul local interpretează solicitarea; nicio acțiune executată.")
                return
        if self._request(question):
            self.input.clear()

    def _receive_model_intent(self, result):
        pending = self._intent_request
        if not pending or pending[0] != result.get("request_id"):
            return
        self._intent_request = None
        _, question, evidence, created, bound_mid, identity = pending
        if time.monotonic() - created > 60 or self.input.toPlainText().strip() != question:
            self.advice.setText("Interpretare expirată; repetă solicitarea.")
            return
        proposal = result.get("proposal")
        if proposal:
            mid = proposal.get("target")
            previous = next((m.get("revision") for m in evidence.get("missions", []) if m.get("id") == mid), None)
            if mid != bound_mid or not previous or self.backend.brain_confirmation_context(mid) != identity or identity.get("revision") != previous:
                self.advice.setText("Misiunea s-a schimbat în timpul interpretării; repetă solicitarea.")
                return
            self._show_intent_proposal(proposal, question)
        else:
            self.advice.setText("Nu am identificat o intervenție univocă. Nicio acțiune executată.")
            if result.get("error"):
                self._append_conversation("AML · analiză nereușită", str(result["error"]))
            elif self._request(question):
                self.input.clear()

    def _request(self, question):
        if self._request_pending:
            return False
        self._question = question
        mid = self._rows.get(self._selected, {}).get("mid", "")
        if not self.backend.request_brain_advice(question, mid):
            self.advice.setText("AML indisponibil sau ocupat. Monitorizarea continuă.")
            return False
        self._request_pending = True
        self._append_conversation("OPERATOR · solicitare NEXUS", question, mid)
        self.ask.setEnabled(False)
        self.advice.setText("NEXUS analizează solicitarea; nicio acțiune externă autorizată automat.")
        return True

    def _receive(self, result):
        self._request_pending = False
        self.ask.setEnabled(True)
        if result.get("local_diagnostic"):
            self.advice.setText("Diagnostic local și recomandare disponibile în conversație.")
            self._append_conversation("NEXUS · diagnostic local", result["local_diagnostic"], result["target"])
            return
        if not result.get("ok"):
            msg = str(result.get("error", "Analiză indisponibilă."))
            if "Expecting value" in msg:
                msg = "Modelul nu a returnat un răspuns JSON valid. Cauza exactă nu este confirmată."
            self.advice.setText("Analiza AML nu a reușit. Vezi explicația în conversație.")
            if msg != self._last_error:
                self._append_conversation("AML · analiză nereușită", msg)
            self._last_error = msg
            return
        self._last_error = ""
        rec = result["recommendation"]
        self._last_advice = rec
        when = time.strftime("%H:%M:%S", time.localtime(rec["observed_at"]))
        msg = redact_secrets(rec["summary"]) + f"\nObservație: {when}" + (f" · {rec['target']}" if rec["target"] else "")
        if not result.get("automatic", False):
            decision = result.get("local_decision") or {}
            msg += "\nTip: analiză consultativă, nu mandat de execuție."
            if result.get("operator_text_used") is False:
                msg += " Furnizorul cloud a primit numai metadate, nu textul solicitării."
            msg += "\nAcțiune locală raportată: " + str(decision.get("kind") or "neconfirmată") + ". Nu confirmă trimiterea vreunui raport."
        self.advice.setText(
            "AML · "
            + str(result.get("model") or "model")
            + (" · " + result["provider"] if result.get("provider") else "")
            + (" · " + result["switch_reason"] if result.get("switch_reason") else "")
            + " · recomandare disponibilă în conversație."
        )
        self._append_conversation("AML → OPERATOR · recomandare", msg, rec["target"])

        decision = result.get("local_decision") or {}
        if decision.get("message") and decision.get("kind") not in ("OBSERVE", "WAIT"):
            self._append_conversation("NEXUS · decizie locală", decision["message"], decision.get("target", ""))
        # Passive advice must never select an item or move the viewport.
        if decision.get("kind") in ("RECHECKED", "REVIEW_QUEUED"):
            self.refresh_requested.emit()

