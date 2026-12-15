"""Agent Local Workspace — ChatGPT-style conversation experience, Universal Composer, and Access Control."""

from __future__ import annotations

import os
import base64
import hashlib
import time
import sqlite3
import unicodedata
from pathlib import Path
from typing import Any

from PySide6.QtCore import QBuffer, QByteArray, QIODevice, QEvent, QPoint, Qt, QTimer, Signal, QUrl
from PySide6.QtGui import QImage, QPixmap, QKeyEvent, QTextOption, QTextCursor, QDesktopServices
from PySide6.QtWidgets import (
    QApplication,
    QDialog,
    QTabWidget,
    QCheckBox,
    QFileDialog,
    QFrame,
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
    QScrollArea,
    QSizePolicy,
    QSplitter,
    QTextBrowser,
    QVBoxLayout,
    QWidget,
)

from nexus_chat_continuity import operation_stats
from nexus_desktop_documents import FORMATS, MAX_DOCUMENTS, selected_bytes
from nexus_ui.components import PillBadge, safe_markdown_to_html
from nexus_ui.theme import (
    ACCENT_MINT,
    ACCENT_MINT_DARK,
    BG_COMPOSER,
    BG_HOVER,
    BG_MAIN,
    BG_RAIL,
    BG_SELECTED,
    BG_SIDEBAR,
    BG_SURFACE,
    BG_USER_MSG,
    BORDER_SUBTLE,
    COLOR_ERR,
    COLOR_INFO,
    COLOR_WARN,
    TEXT_MUTED,
    TEXT_PRIMARY,
    TEXT_SECONDARY,
    svg_icon,
)

VISION_EXTS = {".png", ".jpg", ".jpeg", ".webp", ".bmp"}

SUPPORTED_EXTS = {
    ".txt", ".md", ".py", ".js", ".ts", ".json", ".yaml", ".yml",
    ".toml", ".csv", ".log", ".html", ".css", ".sql", ".sh", ".bat", ".ps1", ".zip",
}


def _date_group(ts: float | None) -> str:
    if not ts:
        return "Mai vechi"
    now = time.time()
    lt_now = time.localtime(now)
    lt_msg = time.localtime(float(ts))
    if (lt_msg.tm_year, lt_msg.tm_yday) == (lt_now.tm_year, lt_now.tm_yday):
        return "Astăzi"
    diff_days = int((now - float(ts)) // 86400)
    if diff_days <= 1:
        return "Ieri"
    if diff_days <= 7:
        return "Ultimele 7 zile"
    return "Mai vechi"


class ModelPopoverDialog(QDialog):
    """Modern searchable popover for real detected Ollama models."""

    model_picked = Signal(str)

    def __init__(self, models: list[dict[str, Any]], current: str, parent: QWidget | None = None) -> None:
        super().__init__(parent, Qt.WindowType.Popup | Qt.WindowType.FramelessWindowHint)
        self.models = models
        self.current = current
        self.setMinimumWidth(310)
        self.setMaximumHeight(360)
        self.setStyleSheet(
            f"QDialog {{ background-color: {BG_SIDEBAR}; border: 1px solid {BORDER_SUBTLE}; border-radius: 10px; }}"
        )

        lay = QVBoxLayout(self)
        lay.setContentsMargins(10, 10, 10, 10)
        lay.setSpacing(6)

        hdr = QLabel("Modele Ollama detectate")
        hdr.setStyleSheet(f"color: {TEXT_SECONDARY}; font-size: 11px; font-weight: 600;")
        lay.addWidget(hdr)

        self.search = QLineEdit()
        self.search.setPlaceholderText("Caută model…")
        self.search.textChanged.connect(self._populate)
        self.search.setVisible(len(models) > 5)
        lay.addWidget(self.search)

        self.list_w = QListWidget()
        self.list_w.itemClicked.connect(self._on_pick)
        lay.addWidget(self.list_w, 1)

        self._populate()

    def _populate(self) -> None:
        q = self.search.text().strip().lower()
        self.list_w.clear()
        if not self.models:
            item = QListWidgetItem("Niciun model Ollama detectat (verifică serviciul Ollama)")
            item.setFlags(Qt.ItemFlag.NoItemFlags)
            self.list_w.addItem(item)
            return
        for m in self.models:
            name = m.get("name", "")
            if q and q not in name.lower():
                continue
            params = m.get("params") or "?"
            size_gb = m.get("size_gb") or 0.0
            status = "Activ" if m.get("loaded") else "Disponibil"
            mark = "✓ " if name == self.current else "   "
            item = QListWidgetItem(f"{mark}{name}\n      {params} · {size_gb} GB · Ollama · {status}")
            item.setData(Qt.ItemDataRole.UserRole, name)
            self.list_w.addItem(item)

    def _on_pick(self, item: QListWidgetItem) -> None:
        name = item.data(Qt.ItemDataRole.UserRole)
        if name:
            self.model_picked.emit(name)
            self.accept()


class ComposerTextEdit(QPlainTextEdit):
    """Multiline composer editor: Enter sends, Shift+Enter newline, Esc cancels."""

    send_triggered = Signal()
    escape_triggered = Signal()
    image_pasted = Signal(object)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setPlaceholderText("Scrie un mesaj sau o sarcină pentru Nexus Agent…")
        self.setWordWrapMode(QTextOption.WrapMode.WordWrap)
        self.setStyleSheet("border: none; background: transparent; padding: 4px 2px;")
        self.setMinimumHeight(40)
        self.setMaximumHeight(160)
        self.textChanged.connect(self._adjust_height)

    def _adjust_height(self) -> None:
        doc_h = int(self.document().size().height() * 18) + 12
        self.setFixedHeight(max(42, min(160, doc_h)))

    def canInsertFromMimeData(self, source):
        return source.hasImage() or super().canInsertFromMimeData(source)

    def insertFromMimeData(self, source):
        if source.hasImage():
            image = source.imageData()
            if isinstance(image, QPixmap):
                image = image.toImage()
            if isinstance(image, QImage) and not image.isNull():
                self.image_pasted.emit(image)
                return
        super().insertFromMimeData(source)

    def keyPressEvent(self, event: QKeyEvent) -> None:
        if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            if event.modifiers() & Qt.KeyboardModifier.ShiftModifier:
                super().keyPressEvent(event)
            else:
                self.send_triggered.emit()
            return
        if event.key() == Qt.Key.Key_Escape:
            self.escape_triggered.emit()
            return
        super().keyPressEvent(event)


class ToolActivityGroup(QFrame):
    """Compact collapsible summary for real tool calls / thought steps."""

    def __init__(self, items: list[dict[str, Any]], parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._expanded = False
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 2, 0, 4)
        lay.setSpacing(4)

        counts = operation_stats(items)
        caption = f"{counts['observed']}/{counts['started']} operațiuni cu rezultat"
        if counts['failed']:
            caption += f" · {counts['failed']} erori"
        if counts['unconfirmed']:
            caption += f" · {counts['unconfirmed']} neconfirmate"
        if not counts['started']:
            caption = "Jurnal de activitate (fără apeluri confirmate)"
        self.toggle_btn = QPushButton(caption)
        self.toggle_btn.setObjectName("GhostBtn")
        self.toggle_btn.setIcon(svg_icon("chevron-right", ACCENT_MINT, 13))
        self.toggle_btn.setStyleSheet(
            f"color: {TEXT_SECONDARY}; font-size: 12px; text-align: left; padding: 3px 6px;"
        )
        self.toggle_btn.clicked.connect(self._toggle)
        lay.addWidget(self.toggle_btn, 0, Qt.AlignmentFlag.AlignLeft)

        self.details = QPlainTextEdit()
        self.details.setReadOnly(True)
        from nexus_protected_workspace import format_preview_observation
        lines = [f"[{it.get('role', 'tool').upper()}] " + (format_preview_observation((it.get('content') or '').strip()) if it.get('role') == 'obs' else (it.get('content') or '').strip()) for it in items]
        self.details.setPlainText("\n".join(lines))
        self.details.setMaximumHeight(160)
        self.details.setStyleSheet(
            f"background-color: {BG_RAIL}; color: {TEXT_SECONDARY}; border: 1px solid {BORDER_SUBTLE}; "
            f"border-radius: 8px; font-family: Consolas, monospace; font-size: 11px; padding: 6px;"
        )
        self.details.setVisible(False)
        lay.addWidget(self.details)

    def _toggle(self) -> None:
        self._expanded = not self._expanded
        self.details.setVisible(self._expanded)
        self.toggle_btn.setIcon(
            svg_icon("chevron-down" if self._expanded else "chevron-right", ACCENT_MINT, 13)
        )


class MessageWidget(QWidget):
    """Renders a single User or Assistant/System message cleanly."""

    def __init__(self, role: str, content: str, parent: QWidget | None = None, *, feedback=None, rating=None) -> None:
        super().__init__(parent)
        self._content = content
        self._expanded = len(content) <= 1800

        outer = QHBoxLayout(self)
        outer.setContentsMargins(0, 4, 0, 4)

        if role == "user":
            outer.addStretch(1)
            u_col = QWidget()
            u_lay = QVBoxLayout(u_col)
            u_lay.setContentsMargins(0, 0, 0, 0)
            u_lay.setSpacing(3)

            bubble = QFrame()
            bubble.setStyleSheet(
                f"background-color: {BG_USER_MSG}; border-radius: 14px; padding: 8px 12px;"
            )
            bubble.setMaximumWidth(640)
            b_lay = QVBoxLayout(bubble)
            b_lay.setContentsMargins(10, 8, 10, 8)
            b_lay.setSpacing(4)

            lbl = QLabel(content)
            lbl.setWordWrap(True)
            lbl.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            lbl.setStyleSheet(f"background: transparent; color: {TEXT_PRIMARY}; font-size: 13px;")
            b_lay.addWidget(lbl)
            u_lay.addWidget(bubble, 0, Qt.AlignmentFlag.AlignRight)

            btn_u_copy = QPushButton("Copiază")
            btn_u_copy.setObjectName("GhostBtn")
            btn_u_copy.setIcon(svg_icon("copy", TEXT_MUTED, 12))
            btn_u_copy.setStyleSheet(f"color: {TEXT_MUTED}; font-size: 11px; padding: 2px 6px;")
            btn_u_copy.clicked.connect(lambda: QApplication.clipboard().setText(self._content))
            u_lay.addWidget(btn_u_copy, 0, Qt.AlignmentFlag.AlignRight)

            outer.addWidget(u_col, 0, Qt.AlignmentFlag.AlignRight)
            return

        # Assistant / System: left-aligned, integrated seamlessly into background
        col = QWidget()
        col_lay = QVBoxLayout(col)
        col_lay.setContentsMargins(0, 2, 0, 2)
        col_lay.setSpacing(4)

        hdr = QHBoxLayout()
        who = "NEXUS" if role == "assistant" else "Sistem"
        who_col = ACCENT_MINT if role == "assistant" else COLOR_WARN
        lbl_who = QLabel(who)
        lbl_who.setStyleSheet(f"color: {who_col}; font-size: 11px; font-weight: 600;")
        hdr.addWidget(lbl_who)
        hdr.addStretch(1)
        col_lay.addLayout(hdr)

        self.browser = QTextBrowser()
        self.browser.setOpenExternalLinks(False)
        self.browser.setTextInteractionFlags(
            Qt.TextInteractionFlag.TextSelectableByMouse | Qt.TextInteractionFlag.TextSelectableByKeyboard
        )
        self.browser.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.browser.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.browser.setStyleSheet("background: transparent; border: none; padding: 0px;")
        self._render_body()
        self.browser.document().contentsChanged.connect(self._sync_height)
        QTimer.singleShot(0, self._sync_height)
        col_lay.addWidget(self.browser)

        foot = QHBoxLayout()
        foot.setSpacing(8)
        btn_copy = QPushButton("Copiază")
        btn_copy.setObjectName("GhostBtn")
        btn_copy.setIcon(svg_icon("copy", TEXT_MUTED, 12))
        btn_copy.setStyleSheet(f"color: {TEXT_MUTED}; font-size: 11px; padding: 2px 6px;")
        btn_copy.clicked.connect(lambda: QApplication.clipboard().setText(self._content))
        foot.addWidget(btn_copy)
        if role == "assistant" and feedback is not None:
            btn_feedback = QPushButton({"positive": "Util · evaluat", "negative": "De corectat · evaluat"}.get(rating, "Feedback"))
            btn_feedback.setObjectName("GhostBtn")
            btn_feedback.setStyleSheet(f"color: {TEXT_MUTED}; font-size: 11px; padding: 2px 6px;")
            btn_feedback.clicked.connect(lambda: feedback(btn_feedback))
            foot.addWidget(btn_feedback)

        if len(content) > 1800:
            self.more_btn = QPushButton("Afișează mai mult")
            self.more_btn.setObjectName("GhostBtn")
            self.more_btn.setStyleSheet(f"color: {ACCENT_MINT}; font-size: 11px;")
            self.more_btn.clicked.connect(self._toggle_long)
            foot.addWidget(self.more_btn)
        foot.addStretch(1)
        col_lay.addLayout(foot)

        outer.addWidget(col, 1)

    def _render_body(self) -> None:
        shown = self._content if self._expanded else (self._content[:1400] + "\n\n…")
        self.browser.setHtml(safe_markdown_to_html(shown))

    def _toggle_long(self) -> None:
        self._expanded = not self._expanded
        self.more_btn.setText("Restrânge" if self._expanded else "Afișează mai mult")
        self._render_body()
        QTimer.singleShot(0, self._sync_height)

    def _sync_height(self) -> None:
        doc = self.browser.document()
        doc.setTextWidth(max(200, self.browser.viewport().width()))
        h = int(doc.size().height()) + 8
        self.browser.setFixedHeight(max(26, h))


class AgentWorkspacePage(QWidget):
    """Modern ChatGPT-style Agent Local workspace."""

    def __init__(self, backend: Any, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.backend = backend
        self._current_mid: str | None = None
        self._show_archived = False
        self._models_info: list[dict[str, Any]] = []
        self._drafts: dict[str, str] = {}
        self._scroll_pos: dict[str, int] = {}
        self._attachments: list[dict[str, Any]] = []
        self._attachments_by_mid: dict[str, list[dict[str, Any]]] = {}
        self._requested_access = self._default_access_level()
        self._user_scrolled_up = False

        root = QHBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        self.splitter = QSplitter(Qt.Orientation.Horizontal)
        root.addWidget(self.splitter)

        self._build_sidebar()
        self._build_main_chat()

        self.splitter.addWidget(self.sidebar)
        self.splitter.addWidget(self.main_area)
        self.splitter.setSizes([240, 760])

        # Wire backend signals
        self.backend.models_updated.connect(self._on_models_updated)
        self.backend.local_agent_step.connect(self._on_agent_step)
        self.backend.local_agent_trace.connect(self._on_agent_trace)
        self.backend.local_agent_done.connect(self._on_agent_done)
        self.backend.execution_state_changed.connect(self._update_run_controls)

        self.backend.refresh_models_async()
        self.refresh_history()
        self._select_initial_chat()

    def _default_access_level(self) -> str:
        ws = self.backend.workspace()
        if ws and os.path.isdir(ws):
            return "read-only"
        return "chat"

    def _effective_access_label(self) -> str:
        if self._requested_access == "chat":
            return "Conversație"
        if self._requested_access == "pc-files":
            row = (self.backend.store.get(self._current_mid) or {}) if self._current_mid else {}
            if not row.get("chat_pc_root"):
                return "Alege directorul PC"
            return ("PC · citire + aplicare aprobată (HIGH)" if self.backend.sandbox() != "read-only" else "PC · numai citire (politică globală)")
        ws = self.backend.workspace()
        if not ws or not os.path.isdir(ws):
            return "Workspace necesar"
        if self._requested_access in ("workspace-write", "full-pc") and self.backend.sandbox() != "read-only":
            return "Analiză + propuneri (aprobare manuală)"
        return "Read-only protejat"

    # ------------------------------------------------------------------
    # Left Context Sidebar
    # ------------------------------------------------------------------
    def _build_sidebar(self) -> None:
        self.sidebar = QFrame()
        self.sidebar.setObjectName("ContextSidebar")
        self.sidebar.setMinimumWidth(190)
        self.sidebar.setMaximumWidth(320)

        lay = QVBoxLayout(self.sidebar)
        lay.setContentsMargins(10, 10, 10, 10)
        lay.setSpacing(8)

        top = QHBoxLayout()
        btn_new = QPushButton("Conversație nouă")
        btn_new.setObjectName("PrimaryBtn")
        btn_new.setIcon(svg_icon("plus", "#101315", 14))
        btn_new.clicked.connect(self.create_new_conversation)
        top.addWidget(btn_new, 1)
        lay.addLayout(top)

        self.search_edit = QLineEdit()
        self.search_edit.setPlaceholderText("Caută conversații…")
        self.search_edit.textChanged.connect(self.refresh_history)
        lay.addWidget(self.search_edit)

        filt = QHBoxLayout()
        self.btn_active = QPushButton("Active")
        self.btn_active.setCheckable(True)
        self.btn_active.setChecked(True)
        self.btn_active.clicked.connect(lambda: self._set_archive_view(False))

        self.btn_arch = QPushButton("Arhivate")
        self.btn_arch.setCheckable(True)
        self.btn_arch.clicked.connect(lambda: self._set_archive_view(True))
        filt.addWidget(self.btn_active)
        filt.addWidget(self.btn_arch)
        lay.addLayout(filt)

        self.hist_list = QListWidget()
        self.hist_list.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.hist_list.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.hist_list.customContextMenuRequested.connect(self._open_hist_context_menu)
        self.hist_list.itemClicked.connect(self._on_hist_clicked)
        lay.addWidget(self.hist_list, 1)

    def _set_archive_view(self, archived: bool) -> None:
        self._show_archived = archived
        self.btn_active.setChecked(not archived)
        self.btn_arch.setChecked(archived)
        self.refresh_history()

    def set_sidebar_visible(self, visible: bool) -> None:
        self.sidebar.setVisible(visible)

    def toggle_sidebar(self) -> None:
        self.sidebar.setVisible(not self.sidebar.isVisible())

    # ------------------------------------------------------------------
    # Center Conversation + Universal Composer
    # ------------------------------------------------------------------
    def _build_main_chat(self) -> None:
        self.main_area = QWidget()
        lay = QVBoxLayout(self.main_area)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)

        # Minimal top strip inside Agent workspace
        strip = QHBoxLayout()
        strip.setContentsMargins(14, 8, 14, 6)
        self.btn_toggle_sb = QPushButton()
        self.btn_toggle_sb.setObjectName("GhostBtn")
        self.btn_toggle_sb.setIcon(svg_icon("sidebar", TEXT_SECONDARY, 16))
        self.btn_toggle_sb.setToolTip("Ascunde / Arată istoricul conversațiilor")
        self.btn_toggle_sb.clicked.connect(self.toggle_sidebar)
        strip.addWidget(self.btn_toggle_sb)

        self.conv_title_lbl = QLabel("Agent local")
        self.conv_title_lbl.setStyleSheet("font-size: 14px; font-weight: 600;")
        strip.addWidget(self.conv_title_lbl, 1)

        self.access_status_lbl = QLabel("")
        self.access_status_lbl.setStyleSheet(f"color: {TEXT_MUTED}; font-size: 11px;")
        strip.addWidget(self.access_status_lbl)
        self.btn_file_review = QPushButton("Revizuiește modificările")
        self.btn_file_review.setVisible(False)
        self.btn_file_review.clicked.connect(self._review_file_proposal)
        strip.addWidget(self.btn_file_review)
        self.btn_file_history = QPushButton("Backup-uri")
        self.btn_file_history.setVisible(False)
        self.btn_file_history.clicked.connect(self._restore_file_dialog)
        strip.addWidget(self.btn_file_history)
        lay.addLayout(strip)

        # Scrollable messages area (max readable column 800px centered)
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.scroll.verticalScrollBar().valueChanged.connect(self._on_scroll_moved)

        scroll_host = QWidget()
        host_h = QHBoxLayout(scroll_host)
        host_h.setContentsMargins(16, 8, 16, 12)
        host_h.addStretch(1)

        self.msg_col = QWidget()
        self.msg_col.setMaximumWidth(820)
        self.msg_col.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        self.msg_lay = QVBoxLayout(self.msg_col)
        self.msg_lay.setContentsMargins(0, 0, 0, 0)
        self.msg_lay.setSpacing(6)
        self.msg_lay.addStretch(1)

        host_h.addWidget(self.msg_col, 10)
        host_h.addStretch(1)
        self.scroll.setWidget(scroll_host)
        lay.addWidget(self.scroll, 1)

        # Discrete "Scroll to bottom" button
        self.jump_btn = QPushButton("Ultimul mesaj")
        self.jump_btn.setIcon(svg_icon("arrow-down", ACCENT_MINT, 13))
        self.jump_btn.setVisible(False)
        self.jump_btn.clicked.connect(self._scroll_to_bottom)
        lay.addWidget(self.jump_btn, 0, Qt.AlignmentFlag.AlignCenter)

        # Universal Composer centered (max 820px)
        comp_outer = QHBoxLayout()
        comp_outer.setContentsMargins(16, 4, 16, 14)
        comp_outer.addStretch(1)

        self.composer_box = QFrame()
        self.composer_box.setObjectName("ComposerBox")
        self.composer_box.setMaximumWidth(820)
        self.composer_box.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        comp_lay = QVBoxLayout(self.composer_box)
        comp_lay.setContentsMargins(12, 8, 12, 8)
        comp_lay.setSpacing(6)

        # Attachment chips row
        self.attach_row = QHBoxLayout()
        self.attach_row.setSpacing(6)
        self.attach_wrap = QWidget()
        self.attach_wrap.setLayout(self.attach_row)
        self.attach_wrap.setVisible(False)
        comp_lay.addWidget(self.attach_wrap)

        self.composer_edit = ComposerTextEdit()
        self.composer_edit.image_pasted.connect(self._paste_image)
        self.composer_edit.send_triggered.connect(self._on_send)
        self.composer_edit.escape_triggered.connect(self._on_stop_local)
        self.composer_edit.textChanged.connect(self._save_current_draft)
        comp_lay.addWidget(self.composer_edit)

        # Bottom controls bar inside composer
        ctrl = QHBoxLayout()
        ctrl.setSpacing(6)

        self.btn_attach = QPushButton()
        self.btn_attach.setObjectName("GhostBtn")
        self.btn_attach.setIcon(svg_icon("paperclip", TEXT_SECONDARY, 15))
        self.btn_attach.setToolTip("Atașează fișiere")
        self.btn_attach.setFixedSize(28, 28)
        self.btn_attach.clicked.connect(self._pick_attachments)
        ctrl.addWidget(self.btn_attach)

        self.btn_desktop = QPushButton("Desktop")
        self.btn_desktop.setObjectName("GhostBtn")
        self.btn_desktop.setToolTip("Captură la cerere, analiză desktop, verificare fișiere și deschidere workspace. Acțiuni inițiate de utilizator.")
        self.btn_desktop.clicked.connect(self._open_desktop_menu)
        ctrl.addWidget(self.btn_desktop)

        self.btn_model = QPushButton(self.backend.active_chat_label())
        self.btn_model.setObjectName("GhostBtn")
        self.btn_model.setIcon(svg_icon("chevron-down", TEXT_SECONDARY, 13))
        self.btn_model.setToolTip("Selectează modelul AI")
        self.btn_model.clicked.connect(self._open_model_popover)
        ctrl.addWidget(self.btn_model)

        self.btn_access = QPushButton()
        self.btn_access.setObjectName("GhostBtn")
        self.btn_access.setIcon(svg_icon("shield", ACCENT_MINT, 13))
        self.btn_access.setToolTip("Nivel de acces solicitat (nu acordă permisiuni peste politica sistemului)")
        self.btn_access.clicked.connect(self._open_access_menu)
        ctrl.addWidget(self.btn_access)

        self.btn_reasoning = QPushButton()
        self.btn_reasoning.setObjectName("GhostBtn")
        self.btn_reasoning.setIcon(svg_icon("cpu", TEXT_SECONDARY, 13))
        self.btn_reasoning.setToolTip("Nivel de reasoning / thinking pentru Ollama")
        self.btn_reasoning.clicked.connect(self._open_reasoning_menu)
        ctrl.addWidget(self.btn_reasoning)

        self.step_lbl = QLabel("")
        self.step_lbl.setStyleSheet(f"color: {TEXT_MUTED}; font-size: 11px;")
        self.step_lbl.setWordWrap(True)
        self.step_lbl.setToolTip("Pași model: iterații ale agentului (nu numărul apelurilor HTTP). Operații: apeluri instrument cu rezultat observat / apeluri începute.")
        comp_lay.addWidget(self.step_lbl)
        ctrl.addStretch(1)

        self.btn_stop_local = QPushButton()
        self.btn_stop_local.setObjectName("DangerBtn")
        self.btn_stop_local.setIcon(svg_icon("stop", COLOR_ERR, 14))
        self.btn_stop_local.setFixedSize(32, 32)
        self.btn_stop_local.setToolTip("Oprește generarea (Esc)")
        self.btn_stop_local.setVisible(False)
        self.btn_stop_local.clicked.connect(self._on_stop_local)
        ctrl.addWidget(self.btn_stop_local)

        self.btn_send = QPushButton()
        self.btn_send.setFixedSize(32, 32)
        self.btn_send.setIcon(svg_icon("send", BG_RAIL, 15))
        self.btn_send.setStyleSheet(
            f"QPushButton {{ background-color: {ACCENT_MINT}; border: none; border-radius: 16px; }}"
            f"QPushButton:hover {{ background-color: #B4EBD3; }}"
            f"QPushButton:disabled {{ background-color: {BG_SURFACE}; }}"
        )
        self.btn_send.setToolTip("Trimite (Enter)")
        self.btn_send.clicked.connect(self._on_send)
        ctrl.addWidget(self.btn_send)

        comp_lay.addLayout(ctrl)
        comp_outer.addWidget(self.composer_box, 10)
        comp_outer.addStretch(1)
        lay.addLayout(comp_outer)

        self._update_access_ui()
        self._update_reasoning_ui()

    # ------------------------------------------------------------------
    # History & Conversations CRUD
    # ------------------------------------------------------------------
    def _select_initial_chat(self) -> None:
        missions = self.backend.store.list_missions()
        for m in missions:
            if not m.get("archived") and m.get("agent") == "OLLAMA_LOCAL":
                self.select_conversation(m["id"])
                return
        if missions:
            for m in missions:
                if not m.get("archived"):
                    self.select_conversation(m["id"])
                    return

    def create_new_conversation(self) -> str:
        title = "Conversație nouă"
        # Expanded access is never inherited by a new conversation.
        if self._requested_access == "pc-files":
            self._requested_access = self._default_access_level()
        store_mode = "chat" if self._requested_access == "chat" else "agent"
        mid = self.backend.store.create_local_chat(
            mode=store_mode,
            model=self.backend.chat_model(),
            workspace=self.backend.workspace(),
            sandbox=self.backend.sandbox(),
        )
        self.backend.store.set_mission_meta(mid, title=title, chat_mode=self._requested_access)
        self.refresh_history()
        self.select_conversation(mid)
        return mid

    def refresh_history(self) -> None:
        q = self.search_edit.text().strip().lower()
        missions = self.backend.store.list_missions()
        filtered = []
        for m in missions:
            if bool(m.get("archived")) != self._show_archived:
                continue
            title = (m.get("title") or m.get("prompt") or m["id"]).strip()
            hay = f"{m['id']} {title} {m.get('agent', '')}".lower()
            if q and q not in hay:
                continue
            filtered.append(m)

        filtered.sort(key=lambda x: float(x.get("updated_at") or 0), reverse=True)
        self.hist_list.clear()
        last_group = None
        for m in filtered[:120]:
            grp = _date_group(m.get("updated_at"))
            if grp != last_group:
                hdr = QListWidgetItem(grp)
                hdr.setFlags(Qt.ItemFlag.NoItemFlags)
                hdr.setForeground(Qt.GlobalColor.gray)
                self.hist_list.addItem(hdr)
                last_group = grp

            title = (m.get("title") or m.get("prompt") or m["id"]).replace("\n", " ").strip()
            if len(title) > 32:
                title = title[:31] + "…"
            item = QListWidgetItem(title)
            item.setData(Qt.ItemDataRole.UserRole, m["id"])
            item.setToolTip(f"{m['id']} · {m.get('state', '')}")
            self.hist_list.addItem(item)
            if m["id"] == self._current_mid:
                self.hist_list.setCurrentItem(item)

    def _on_hist_clicked(self, item: QListWidgetItem) -> None:
        mid = item.data(Qt.ItemDataRole.UserRole)
        if mid:
            self.select_conversation(mid)

    def select_conversation(self, mid: str) -> None:
        if self._current_mid and self._current_mid != mid:
            self._scroll_pos[self._current_mid] = self.scroll.verticalScrollBar().value()
            self._attachments_by_mid[self._current_mid] = list(self._attachments)
            self._attachments = list(self._attachments_by_mid.get(mid, []))
        elif self._current_mid is None and not self._attachments:
            self._attachments = list(self._attachments_by_mid.get(mid, []))
        self._current_mid = mid
        self._render_attachments()
        m = self.backend.store.get(mid)
        if m:
            t = (m.get("title") or m.get("prompt") or mid).splitlines()[0][:64]
            self.conv_title_lbl.setText(t)
            if m.get("chat_mode") in ("chat", "read-only", "workspace-write", "full-pc", "pc-files"):
                self._requested_access = m["chat_mode"]
                self._update_access_ui()
                self._update_reasoning_ui()
            draft = self._drafts.get(mid, m.get("draft_text") or "")
            self.composer_edit.blockSignals(True)
            self.composer_edit.setPlainText(draft)
            self.composer_edit.blockSignals(False)
        self._render_messages()
        self.refresh_history()
        self._update_run_controls()
        QTimer.singleShot(20, lambda: self._restore_scroll(mid))

    def _restore_scroll(self, mid: str) -> None:
        bar = self.scroll.verticalScrollBar()
        if mid in self._scroll_pos:
            bar.setValue(self._scroll_pos[mid])
        else:
            bar.setValue(bar.maximum())

    def _save_current_draft(self) -> None:
        if not self._current_mid:
            return
        txt = self.composer_edit.toPlainText()
        self._drafts[self._current_mid] = txt
        self.backend.store.set_chat_draft(self._current_mid, txt)

    def _open_hist_context_menu(self, pos: QPoint) -> None:
        item = self.hist_list.itemAt(pos)
        if not item:
            return
        mid = item.data(Qt.ItemDataRole.UserRole)
        if not mid:
            return
        m = self.backend.store.get(mid)
        if not m:
            return
        menu = QMenu(self)

        act_ren = menu.addAction("Redenumește")
        act_ren.triggered.connect(lambda: self._rename_conv(mid, m.get("title") or ""))

        is_arch = bool(m.get("archived"))
        act_arch = menu.addAction("Restaurează din arhivă" if is_arch else "Arhivează")
        act_arch.triggered.connect(lambda: self._archive_conv(mid, not is_arch))

        act_exp = menu.addAction("Exportă (.md)")
        act_exp.triggered.connect(lambda: self._export_conv(mid))

        if m.get("source") == "ui:local_chat":
            menu.addAction("Experiențe / feedback…", lambda: self._show_feedback(mid))
        menu.addSeparator()
        act_del = menu.addAction("Șterge")
        act_del.triggered.connect(lambda: self._delete_conv(mid))

        menu.exec(self.hist_list.mapToGlobal(pos))

    def _rename_conv(self, mid: str, old_title: str) -> None:
        new_t, ok = QInputDialog.getText(self, "Redenumește conversația", "Titlu:", text=old_title)
        if ok and new_t.strip():
            self.backend.store.set_mission_meta(mid, title=new_t.strip())
            if mid == self._current_mid:
                self.conv_title_lbl.setText(new_t.strip())
            self.refresh_history()

    def _archive_conv(self, mid: str, archived: bool) -> None:
        self.backend.store.set_mission_meta(mid, archived=archived)
        if archived and mid == self._current_mid:
            self._attachments_by_mid[mid] = list(self._attachments)
            self._attachments.clear()
            self._current_mid = None
            self._render_attachments()
            self._render_messages()
        self.refresh_history()

    def _export_conv(self, mid: str) -> None:
        msgs = self.backend.store.get_chat(mid, limit=500)
        path, _ = QFileDialog.getSaveFileName(self, "Exportă conversația", f"{mid}.md", "Markdown (*.md)")
        if not path:
            return
        lines = [f"# {mid}\n"]
        for msg in msgs:
            lines.append(f"## {msg.get('role', '').upper()}\n\n{msg.get('content', '')}\n")
        with open(path, "w", encoding="utf-8") as f:
            f.write("\n".join(lines))

    def _delete_conv(self, mid: str) -> None:
        m = self.backend.store.get(mid)
        if not m:
            return
        # Block deletion if mission is active or not a local chat
        active = any(r["id"] == mid for r in self.backend.active_executions())
        if active or m.get("state") in ("DISPATCHED", "RUNNING"):
            QMessageBox.warning(self, "Operație blocată", "Nu poți șterge o conversație/misiune aflată în execuție activă.")
            return
        reply = QMessageBox.question(
            self,
            "Confirmare ștergere",
            f"Ștergi conversația {mid}? Acțiunea nu afectează jurnalul de audit.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if reply == QMessageBox.StandardButton.Yes:
            self.backend.store.delete_mission(mid)
            self._attachments_by_mid.pop(mid, None)
            if mid == self._current_mid:
                self._current_mid = None
                self._attachments.clear()
                self._render_attachments()
                self._render_messages()
            self.refresh_history()

    # ------------------------------------------------------------------
    # Message Rendering & Scroll Tracking
    # ------------------------------------------------------------------
    def _on_scroll_moved(self, val: int) -> None:
        bar = self.scroll.verticalScrollBar()
        at_bottom = val >= (bar.maximum() - 24)
        self._user_scrolled_up = not at_bottom
        self.jump_btn.setVisible(self._user_scrolled_up and bar.maximum() > 40)

    def _scroll_to_bottom(self) -> None:
        bar = self.scroll.verticalScrollBar()
        bar.setValue(bar.maximum())
        self._user_scrolled_up = False
        self.jump_btn.setVisible(False)

    def _clear_messages_layout(self) -> None:
        while self.msg_lay.count() > 1:
            item = self.msg_lay.takeAt(0)
            w = item.widget()
            if w is not None:
                w.deleteLater()

    def _render_messages(self) -> None:
        self._clear_messages_layout()
        if not self._current_mid:
            lbl = QLabel("Selectează o conversație sau începe una nouă.")
            lbl.setStyleSheet(f"color: {TEXT_MUTED}; padding: 24px;")
            lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
            self.msg_lay.insertWidget(0, lbl)
            return

        msgs = self.backend.store.get_chat(self._current_mid, limit=250)
        if not msgs:
            lbl = QLabel("Conversație goală. Scrie mai jos pentru a începe.")
            lbl.setStyleSheet(f"color: {TEXT_MUTED}; padding: 24px;")
            lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
            self.msg_lay.insertWidget(0, lbl)
            return

        mid = self._current_mid
        local = (self.backend.store.get(mid) or {}).get("source") == "ui:local_chat"
        ratings = {r["message_seq"]: r["rating"] for r in self.backend.store.list_chat_feedback(mid)} if local else {}
        grouped: list[tuple[str, Any]] = []
        buf: list[dict[str, Any]] = []
        for msg in msgs:
            if msg.get("role") == "diagnostic":
                continue
            if msg.get("role") in ("tool", "thought", "obs"):
                buf.append(msg)
            else:
                if buf:
                    grouped.append(("tools", list(buf)))
                    buf.clear()
                grouped.append(("msg", msg))
        if buf:
            grouped.append(("tools", list(buf)))

        for kind, payload in grouped:
            idx = self.msg_lay.count() - 1
            if kind == "tools":
                self.msg_lay.insertWidget(idx, ToolActivityGroup(payload))
            else:
                callback = None
                seq = payload.get("seq")
                content = payload.get("content", "")
                if local and payload.get("role") == "assistant" and type(seq) is int:
                    digest = hashlib.sha256(content.encode("utf-8")).hexdigest()
                    callback = lambda button, m=mid, q=seq, d=digest: self._edit_feedback(m, q, d, button)
                self.msg_lay.insertWidget(idx, MessageWidget(payload.get("role", "assistant"), content,
                    feedback=callback, rating=ratings.get(seq)))

    def _edit_feedback(self, mid, seq, digest, button):
        """Feedback is user-only and is never passed to an agent or an inference."""
        if mid != self._current_mid or any(r["id"] == mid for r in self.backend.active_executions()):
            self.step_lbl.setText("Feedback disponibil după terminarea conversației active.")
            return
        try:
            old = next((r for r in self.backend.store.list_chat_feedback(mid) if r["message_seq"] == seq), {})
            choices = ["Util", "De corectat", "Elimină evaluarea"]
            choice, ok = QInputDialog.getItem(self, "Feedback local", "Evaluarea acestui răspuns (nu antrenează modelul):", choices,
                                            1 if old.get("rating") == "negative" else 0, False)
            if not ok or mid != self._current_mid or any(r["id"] == mid for r in self.backend.active_executions()):
                return
            if choice == choices[2]:
                self.backend.store.delete_chat_feedback(mid, seq)
                try:
                    button.setText("Feedback")
                except RuntimeError:  # Message widgets may have been rebuilt during the dialog.
                    pass
                return
            note, ok = QInputDialog.getMultiLineText(self, "Notă opțională", "Ce a fost util sau ce trebuie corectat? (max. 1000 caractere)", old.get("note", ""))
            if not ok or mid != self._current_mid or any(r["id"] == mid for r in self.backend.active_executions()):
                return
            rating = "positive" if choice == choices[0] else "negative"
            self.backend.store.set_chat_feedback(mid, seq, digest, rating, note)
            try:
                button.setText("Util · evaluat" if rating == "positive" else "De corectat · evaluat")
            except RuntimeError:
                pass
        except (ValueError, sqlite3.Error) as exc:
            QMessageBox.warning(self, "Feedback nesalvat", str(exc))

    def _show_feedback(self, mid):
        try:
            rows = self.backend.store.list_chat_feedback(mid)
        except (ValueError, sqlite3.Error) as exc:
            QMessageBox.warning(self, "Feedback indisponibil", str(exc))
            return
        dlg = QDialog(self)
        dlg.setWindowTitle("Experiențe confirmate de utilizator")
        dlg.resize(620, 420)
        lay = QVBoxLayout(dlg)
        label = QLabel("Evaluări locale ale răspunsurilor, nu dovezi tehnice și nu date de antrenare. Nu sunt transmise automat modelului.")
        label.setWordWrap(True)
        lay.addWidget(label)
        search = QLineEdit()
        search.setPlaceholderText("Caută în evaluări…")
        lay.addWidget(search)
        viewer = QPlainTextEdit()
        viewer.setReadOnly(True)
        lay.addWidget(viewer)
        def render(query=""):
            lines = [f"Mesaj #{r['message_seq']} · {'Util' if r['rating'] == 'positive' else 'De corectat'}\n{r['note'] or '(fără notă)'}" for r in rows]
            viewer.setPlainText("\n\n".join(line for line in lines if query.casefold() in line.casefold()) or "Nicio evaluare corespunzătoare.")
        search.textChanged.connect(render)
        render()
        dlg.exec()


    # ------------------------------------------------------------------
    # Model & Access Selectors + Attachments
    # ------------------------------------------------------------------
    def _on_models_updated(self, models: list[dict[str, Any]]) -> None:
        if getattr(self.backend, "_closed", False):
            return
        self._models_info = models
        self.btn_model.setText(self.backend.active_chat_label())

    def _open_model_popover(self) -> None:
        if not self._models_info:
            self.backend.refresh_models_async()
        menu = QMenu(self)
        cur = self.backend.chat_model()
        cloud = menu.addAction("Codex · gpt-6-sol · Low")
        cloud.triggered.connect(lambda: self._set_chat_provider('codex'))
        local = menu.addAction(f"Ollama · {cur}")
        local.triggered.connect(lambda: self._set_chat_provider('ollama'))
        menu.addSeparator()
        if not self._models_info:
            act_cur = menu.addAction(f"✓ {cur} (se încarcă lista…)")
            act_cur.setEnabled(False)
            act_ref = menu.addAction("Reîncarcă modelele Ollama")
            act_ref.triggered.connect(self.backend.refresh_models_async)
        else:
            for m in self._models_info:
                name = m.get("name", "")
                params = m.get("params") or "?"
                size_gb = m.get("size_gb") or 0.0
                status = "Activ" if m.get("loaded") else "Disponibil"
                act = menu.addAction(f"{name}  ·  {params} · {size_gb} GB · {status}")
                act.setCheckable(True)
                act.setChecked(name == cur)
                act.triggered.connect(lambda _=False, n=name: self._on_model_picked(n))
        menu.addSeparator()
        advice = menu.addMenu("Recomandare model")
        for purpose, title in (("quick", "Conversație rapidă"), ("vision", "Imagini"), ("complex", "Raționament complex")):
            advice.addAction(title, lambda _=False, p=purpose: self._show_model_advice(p))
        menu.exec(self.btn_model.mapToGlobal(self.btn_model.rect().topLeft()))

    def _show_model_advice(self, purpose):
        from nexus_adaptive import model_advice
        QMessageBox.information(self, "Recomandare orientativă", model_advice(self._models_info, purpose))

    def _on_model_picked(self, model_name: str) -> None:
        self.backend.store.set_setting("chat_model", model_name)
        self._set_chat_provider('ollama')

    def _set_chat_provider(self, provider: str) -> None:
        self.backend.store.set_setting('chat_provider_override', provider)
        self.btn_model.setText(self.backend.active_chat_label())

    def _open_reasoning_menu(self) -> None:
        menu = QMenu(self)
        cur = self.backend.chat_reasoning()
        opts = [
            ("off", "Instant (fără thinking)"),
            ("low", "Low (ușor / rapid)"),
            ("medium", "Medium (echilibrat)"),
            ("high", "High (raționament profund)"),
        ]
        for key, label in opts:
            act = menu.addAction(label)
            act.setCheckable(True)
            act.setChecked(cur == key)
            act.triggered.connect(lambda _=False, k=key: self._set_reasoning(k))
        menu.exec(self.btn_reasoning.mapToGlobal(self.btn_reasoning.rect().topLeft()))

    def _set_reasoning(self, key: str) -> None:
        self.backend.store.set_setting("chat_reasoning", key)
        self._update_reasoning_ui()

    def _update_reasoning_ui(self) -> None:
        labels = {"off": "Instant", "low": "Low", "medium": "Medium", "high": "High"}
        level = self.backend.chat_reasoning()
        pc_high = self._requested_access == "pc-files" and self.backend.sandbox() != "read-only"
        self.btn_reasoning.setText("Reasoning: High (PC)" if pc_high else f"Reasoning: {labels.get(level, 'Medium')}")
        self.btn_reasoning.setEnabled(not pc_high)
        if pc_high:
            level = "high"
        from nexus_local_agent import interactive_step_budget
        review_hint = " HIGH: verificare suplimentară a răspunsului, fără instrumente. În chat, bugetul se adaptează contextului declarat de model." if level == "high" else ""
        self.btn_reasoning.setToolTip(f"Buget agent manual: {interactive_step_budget(level)} pași (ultimul rezervat raportului). Drepturile de acces rămân separate de reasoning." + review_hint)

    def _open_access_menu(self) -> None:
        menu = QMenu(self)
        opts = [
            ("chat", "Conversație (fără instrumente)"),
            ("read-only", "Read-only (analiză fără modificări)"),
            ("workspace-write", "Propune modificări (workspace)"),
            ("pc-files", "Acces PC · caută și modifică (director ales)"),
        ]
        for key, label in opts:
            act = menu.addAction(label)
            act.setCheckable(True)
            act.setChecked(self._requested_access == key)
            act.triggered.connect(lambda _=False, k=key: self._set_access_level(k))
        menu.exec(self.btn_access.mapToGlobal(self.btn_access.rect().topLeft()))

    def _set_access_level(self, level: str) -> None:
        if self.backend.has_any_running():
            self.step_lbl.setText("Oprește execuțiile și Autopilot înainte de a schimba accesul.")
            return
        if level == "pc-files":
            row = (self.backend.store.get(self._current_mid) or {}) if self._current_mid else {}
            path = QFileDialog.getExistingDirectory(self, "Alege directorul PC autorizat", row.get("chat_pc_root") or str(Path.home()))
            if not path:
                return
            if QMessageBox.question(self, "Acces PC · director autorizat",
                "NEXUS va putea căuta și citi fișiere în acest director și subdirectoare:\n" + path +
                "\n\nModificările text necesită verificare HIGH, revizuire, aprobare și backup. Fără comenzi shell, directoare private sau acces în afara selecției.",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No) != QMessageBox.StandardButton.Yes:
                return
            if not self._current_mid or row.get("source") != "ui:local_chat":
                self.create_new_conversation()
            try:
                self.backend.select_chat_pc_root(self._current_mid, path)
            except (ValueError, OSError) as exc:
                QMessageBox.warning(self, "Acces neacordat", str(exc))
                return
            self._requested_access = level
            self._update_access_ui()
            self._update_reasoning_ui()
            self._update_file_controls()
            return
        if self._current_mid:
            self.backend.controlled_files.clear(self._current_mid)
        self._requested_access = level
        if self._current_mid:
            self.backend.store.set_mission_meta(self._current_mid, chat_mode=level)
        self._update_access_ui()
        self._update_reasoning_ui()
        self._update_file_controls()

    def _update_access_ui(self) -> None:
        labels = {
            "chat": "Conversație",
            "read-only": "Read-only",
            "workspace-write": "Previzualizare",
            "full-pc": "Previzualizare (mod vechi)",
            "pc-files": "Acces PC",
        }
        req = labels.get(self._requested_access, "Conversație")
        eff = self._effective_access_label()
        self.btn_access.setText(req)
        stored_scope = (self.backend.store.get(self._current_mid) or {}).get("chat_workspace") if self._current_mid else None
        self.btn_access.setToolTip("NICE: analiza nu execută comenzi și nu modifică fișiere. Aplicarea eligibilă necesită dialog de aprobare separat.\nWorkspace: " + str(stored_scope or self.backend.workspace()) + "\nMemorie: /memorie cheie = valoare; /memorie cheie; /memorie; /uita cheie.\nPlan consultativ: /planifica cerere; /stadiu-plan; /pas-plan ID P1 | notă; /redeschide-pas ID P1; /dependente [\"a.py\", \"b.py\"].")
        visual_active = any(r.get("id") == self._current_mid and r.get("visual") for r in self.backend.active_executions())
        if visual_active or any(Path(att["name"]).suffix.lower() in VISION_EXTS for att in self._attachments):
            eff = "Analiză vizuală (fără instrumente)"
        elif self._attachments and all(Path(a["name"]).suffix.lower() in FORMATS for a in self._attachments):
            eff = "Analiză documente (fără instrumente)"
        if self._requested_access == "pc-files":
            row = (self.backend.store.get(self._current_mid) or {}) if self._current_mid else {}
            scope = row.get("chat_pc_root") or "neales"
            self.btn_access.setToolTip("Director PC autorizat: " + scope + "\nClick pentru a schimba directorul. Scrierile necesită aprobare și backup.")
            eff += " · " + scope
        self.access_status_lbl.setText(f"Acces solicitat: {req} · Efectiv: {eff}")

    @staticmethod
    def _vision_bytes(image):
        # Bounded image encoding; no temporary files or clipboard data sent before Send.
        if image.isNull():
            raise ValueError("Imagine invalidă")
        if image.width() > 1600 or image.height() > 1600:
            image = image.scaled(1600, 1600, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
        array = QByteArray()
        buffer = QBuffer(array)
        if not buffer.open(QIODevice.OpenModeFlag.WriteOnly):
            raise ValueError("Nu pot codifica imaginea")
        if not image.save(buffer, "PNG"):
            raise ValueError("Nu pot codifica imaginea PNG")
        buffer.close()
        data = bytes(array)
        if len(data) > 5 * 1024 * 1024:
            raise ValueError("Imaginea depășește 5 MB după redimensionare")
        return data

    def _paste_image(self, image):
        try:
            data = self._vision_bytes(image)
            digest = hashlib.sha256(data).hexdigest()
            if any(att.get("clipboard_sha") == digest for att in self._attachments):
                self.step_lbl.setText("Imaginea este deja atașată.")
                return
            self._attachments.append({"name": f"clipboard-{digest[:10]}.png", "path": None,
                                      "size": len(data), "data": data, "clipboard_sha": digest})
            self._render_attachments()
            self.step_lbl.setText("Imagine atașată. Va fi trimisă modelului local la trimiterea mesajului.")
        except (ValueError, OSError) as exc:
            self.step_lbl.setText(str(exc))

    def _open_desktop_menu(self) -> None:
        menu = QMenu(self)
        for command, label in (("/desktop", "Analizează o captură"),
                               ("/desktop-verifica", "Compară înainte / după")):
            act = menu.addAction(label)
            act.triggered.connect(lambda _=False, c=command: self._prepare_desktop_request(c))
        menu.addSeparator()
        menu.addAction("Capturează un monitor…", self._capture_desktop)
        menu.addSeparator()
        menu.addAction("Verifică fișiere locale…", self._review_local_files)
        menu.addAction("Deschide directorul de lucru…", self._open_local_workspace)
        menu.exec(self.btn_desktop.mapToGlobal(self.btn_desktop.rect().topLeft()))

    def _local_scope(self):
        from nexus_practical_local import selected_root
        if self.backend.has_any_running():
            raise ValueError("Oprește execuțiile și Autopilot înainte de inspecția locală.")
        row = (self.backend.store.get(self._current_mid) or {}) if self._current_mid else {}
        if self._requested_access == "pc-files":
            return Path(self.backend.store.chat_file_scope(self._current_mid, "pc-files", self.backend.workspace()))
        return selected_root(self.backend.workspace(), row.get("chat_workspace"))

    def _open_local_workspace(self):
        # A user-only menu action. No model-supplied path, command, or file launch.
        try:
            root = self._local_scope()
            if QMessageBox.question(self, "Deschide directorul de lucru", str(root),
                    QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                    QMessageBox.StandardButton.No) != QMessageBox.StandardButton.Yes:
                return
            if self._local_scope() != root:
                raise ValueError("Workspace-ul s-a schimbat după confirmare.")
            accepted = QDesktopServices.openUrl(QUrl.fromLocalFile(str(root)))
            self.step_lbl.setText("Cerere de deschidere transmisă sistemului; fereastra nu este confirmată."
                                  if accepted else "Sistemul nu a acceptat deschiderea directorului.")
        except (OSError, ValueError, RuntimeError) as exc:
            QMessageBox.warning(self, "Director nedeschis", str(exc))

    def _review_local_files(self):
        from nexus_practical_local import review_files, compare_reviews, report_text
        try:
            root = self._local_scope()
            paths, _ = QFileDialog.getOpenFileNames(self, "Alege maximum patru fișiere text", str(root),
                        "Fișiere text (*.py *.json *.csv *.txt *.md *.ini *.cfg *.toml *.yaml *.yml *.js *.ts *.css *.html *.xml *.sql)")
            if not paths:
                return
            if self._local_scope() != root:
                raise ValueError("Workspace-ul s-a schimbat după selecție.")
            initial = review_files(root, paths)
        except (OSError, ValueError, RuntimeError) as exc:
            QMessageBox.warning(self, "Inspecție neefectuată", str(exc))
            return
        dialog = QDialog(self)
        dialog.setWindowTitle("Verificare locală · numai citire")
        dialog.resize(780, 520)
        layout = QVBoxLayout(dialog)
        report = QPlainTextEdit(dialog)
        report.setReadOnly(True)
        report.setPlainText(report_text(initial))
        layout.addWidget(report, 1)
        tabs = QTabWidget(dialog)
        layout.addWidget(tabs, 2)
        def clear_sources():
            while tabs.count():
                widget = tabs.widget(0)
                tabs.removeTab(0)
                widget.deleteLater()
        def show_sources(review):
            clear_sources()
            for f in review.files:
                source = QPlainTextEdit(tabs)
                source.setReadOnly(True)
                source.setPlainText(f.text)
                tabs.addTab(source, f.path)
        show_sources(initial)
        controls = QHBoxLayout()
        refresh = QPushButton("Verifică din nou", dialog)
        copy = QPushButton("Copiază raportul", dialog)
        close = QPushButton("Închide", dialog)
        def recheck():
            try:
                if self._local_scope() != root:
                    raise ValueError("Workspace-ul s-a schimbat.")
                now = review_files(root, paths)
                changes = compare_reviews(initial, now)
                report.setPlainText(report_text(now, changes))
                show_sources(now)
            except (OSError, ValueError, RuntimeError) as exc:
                clear_sources()
                report.setPlainText("Verificare neconfirmată: " + str(exc))
        refresh.clicked.connect(recheck)
        copy.clicked.connect(lambda: QApplication.clipboard().setText(report.toPlainText()))
        close.clicked.connect(dialog.accept)
        controls.addWidget(refresh)
        controls.addWidget(copy)
        controls.addStretch()
        controls.addWidget(close)
        layout.addLayout(controls)
        dialog.exec()

    def _grab_desktop_png(self):
        # Exactly one capture, explicitly selected by the user. No timers,
        # background polling, input injection, active-window discovery or upload.
        screens = list(QApplication.screens())
        if not screens:
            raise ValueError("Nu există un monitor disponibil.")
        labels = [f"{i+1}. {screen.name()} · {screen.size().width()}×{screen.size().height()}"
                  for i, screen in enumerate(screens)]
        label, ok = QInputDialog.getItem(self, "Selectează monitorul", "Monitor:", labels, 0, False)
        if not ok:
            return None
        if QMessageBox.question(self, "Confirmă captura", "Va fi capturat întregul monitor selectat, inclusiv ferestrele vizibile. Ascunde datele sensibile. Vei revizui captura înainte de atașare.",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No) != QMessageBox.StandardButton.Yes:
            return None
        screen = screens[labels.index(label)]
        if screen not in QApplication.screens():
            raise ValueError("Monitorul selectat nu mai este disponibil.")
        return self._vision_bytes(screen.grabWindow(0).toImage())

    def _confirm_desktop_png(self, data):
        dialog = QDialog(self)
        dialog.setWindowTitle("Revizuiește captura înainte de atașare")
        layout = QVBoxLayout(dialog)
        layout.addWidget(QLabel("Verifică dacă sunt vizibile date sensibile. Captura rămâne în draft până la Send."))
        label = QLabel(dialog)
        pix = QPixmap()
        if not pix.loadFromData(data, "PNG"):
            raise ValueError("Captură invalidă.")
        label.setPixmap(pix.scaled(900, 520, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation))
        layout.addWidget(label)
        row = QHBoxLayout()
        cancel = QPushButton("Renunță", dialog)
        attach = QPushButton("Atașează captura", dialog)
        cancel.clicked.connect(dialog.reject)
        attach.clicked.connect(dialog.accept)
        attach.setAutoDefault(False)
        cancel.setDefault(True)
        cancel.setFocus()
        row.addStretch()
        row.addWidget(cancel)
        row.addWidget(attach)
        layout.addLayout(row)
        return dialog.exec() == QDialog.DialogCode.Accepted

    def _capture_desktop(self):
        from nexus_practical_local import capture_draft, capture_attachment
        try:
            mid = self._current_mid
            if self.backend.has_any_running():
                raise ValueError("Oprește execuțiile înainte de captură.")
            original = self.composer_edit.toPlainText()
            attachments = list(self._attachments)
            prepared = capture_draft(original, attachments)
            data = self._grab_desktop_png()
            if data is None or not self._confirm_desktop_png(data):
                return
            if (self._current_mid != mid or self.backend.has_any_running()
                    or self.composer_edit.toPlainText() != original or self._attachments != attachments):
                raise ValueError("Conversația sau draftul s-a schimbat; captura nu a fost atașată.")
            self._attachments.append(capture_attachment(data, attachments, approved=True))
            self.composer_edit.setPlainText(prepared)
            self.composer_edit.moveCursor(QTextCursor.MoveOperation.End)
            self._render_attachments()
            self.step_lbl.setText("Captură atașată în draft. Scrie obiectivul și apasă Send pentru analiză HIGH.")
        except (OSError, ValueError, RuntimeError) as exc:
            self.step_lbl.setText("Captură neatașată: " + str(exc))

    def _prepare_desktop_request(self, command: str) -> None:
        from nexus_desktop_interaction import desktop_command, expected_count
        expected_count(command)
        draft = self.composer_edit.toPlainText().strip()
        old = desktop_command(draft)
        if draft.startswith("/") and old is None:
            self.step_lbl.setText("Finalizează sau șterge comanda existentă înainte de analiza desktop.")
            return
        request = old[1] if old else draft
        self.composer_edit.setPlainText(command + " " + request)
        self.composer_edit.moveCursor(QTextCursor.MoveOperation.End)
        self.composer_edit.setFocus()
        hint = ("Atașează întâi captura ÎNAINTE, apoi captura DUPĂ (ordinea atașării). "
                if command == "/desktop-verifica" else "Atașează o captură a zonei relevante. ")
        self.step_lbl.setText(hint + "Scrie obiectivul. Poți lipi captura cu Ctrl+V. Ascunde datele sensibile; la trimitere, PNG-urile sunt salvate local și analizate cu HIGH. Nicio acțiune automată.")

    def _pick_attachments(self) -> None:
        paths, _ = QFileDialog.getOpenFileNames(self, "Atașează fișiere")
        for p_str in paths:
            p = Path(p_str)
            if p.is_file() and not any(att.get("path") == str(p) for att in self._attachments):
                self._attachments.append({"name": p.name, "path": str(p), "size": p.stat().st_size})
        self._render_attachments()

    def _render_attachments(self) -> None:
        while self.attach_row.count():
            w = self.attach_row.takeAt(0).widget()
            if w:
                w.deleteLater()
        self.attach_wrap.setVisible(bool(self._attachments))
        self._update_access_ui()
        for idx, att in enumerate(self._attachments):
            chip = QPushButton(f"{att['name']} ({max(1, att['size']//1024)} KB) ×")
            chip.setObjectName("GhostBtn")
            chip.setStyleSheet(
                f"background-color: {BG_SURFACE}; color: {ACCENT_MINT}; border-radius: 6px; padding: 2px 8px; font-size: 11px;"
            )
            chip.clicked.connect(lambda _=False, i=idx: self._remove_attachment(i))
            self.attach_row.addWidget(chip)

    def _remove_attachment(self, idx: int) -> None:
        if 0 <= idx < len(self._attachments):
            self._attachments.pop(idx)
            self._render_attachments()

    # ------------------------------------------------------------------
    # Send & Execution
    # ------------------------------------------------------------------
    def _on_send(self) -> None:
        txt = self.composer_edit.toPlainText().strip()
        if not txt and not self._attachments:
            return
        if not self._current_mid:
            self.create_new_conversation()
        mid = self._current_mid
        assert mid is not None

        # Prevent duplicate execution while running
        if any(r["id"] == mid for r in self.backend.active_executions()):
            self.step_lbl.setText("Generarea este deja activă.")
            return

        if self._requested_access == "pc-files":
            try:
                self.backend.store.chat_file_scope(mid, "pc-files", self.backend.workspace())
            except (ValueError, OSError) as exc:
                self.step_lbl.setText(str(exc))
                return
        from nexus_memory import command_kind
        from nexus_task_planning import planning_command
        if planning_command(txt) and self._attachments:
            self.step_lbl.setText("Comenzile de planificare se trimit fără atașamente.")
            return
        if command_kind(txt) and self._attachments:
            self.step_lbl.setText("Comenzile de memorie se trimit fără atașamente.")
            return
        image_flags = [Path(att["name"]).suffix.lower() in VISION_EXTS for att in self._attachments]
        if any(image_flags) and not all(image_flags):
            self.step_lbl.setText("Trimite imaginile și fișierele în mesaje separate: analiza vizuală nu utilizează instrumente.")
            return
        from nexus_desktop_interaction import desktop_command, describe_snapshots, desktop_messages, expected_count
        desktop_cmd = desktop_command(txt)
        desktop_prepared = []
        if desktop_cmd:
            try:
                command, request = desktop_cmd
                if len(self._attachments) != expected_count(command) or not all(image_flags):
                    raise ValueError("Atașează exact o imagine pentru analiză sau două imagini în ordinea înainte/după pentru comparație.")
                for att in self._attachments:
                    data = att["data"] if "data" in att else selected_bytes(att["path"])
                    if att.get("clipboard_sha"):
                        if hashlib.sha256(data).hexdigest() != att["clipboard_sha"] or QImage.fromData(data).isNull():
                            raise ValueError("Captura revizuită nu mai corespunde octeților atașați.")
                        visual = data  # preserve exact normalized PNG approved in the draft
                    else:
                        visual = self._vision_bytes(QImage.fromData(data))
                    desktop_prepared.append((visual, base64.b64encode(visual).decode("ascii")))
                preflight_images = [x[1] for x in desktop_prepared]
                snapshots = describe_snapshots(command, preflight_images)
                desktop_messages(command, request, preflight_images, snapshots)
            except (OSError, ValueError, UnicodeError) as exc:
                self.step_lbl.setText(str(exc))
                return
        full_prompt = txt
        images = []
        documents = []
        doc_mode = bool(self._attachments and not any(image_flags) and all(Path(a["name"]).suffix.lower() in FORMATS for a in self._attachments))
        if doc_mode and len(self._attachments) > MAX_DOCUMENTS:
            self.step_lbl.setText("Maximum 3 documente per mesaj.")
            return
        if self._attachments and not any(image_flags) and not doc_mode and not all(Path(a["name"]).suffix.lower() == ".zip" for a in self._attachments):
            self.step_lbl.setText("Tip neacceptat sau atașamente mixte. Trimite documente, imagini sau ZIP separat.")
            return
        if self._attachments:
            att_lines = ["\n[Atașamente:]"]
            seen_digests = set()
            vision_total = 0
            for index, att in enumerate(self._attachments):
                try:
                    data = desktop_prepared[index][0] if desktop_cmd else (att["data"] if "data" in att else selected_bytes(att["path"]))
                    digest = hashlib.sha256(data).hexdigest()
                    if digest in seen_digests:
                        continue
                    seen_digests.add(digest)
                    if Path(att["name"]).suffix.lower() in VISION_EXTS:
                        visual = data if desktop_cmd or "clipboard_sha" in att else self._vision_bytes(QImage.fromData(data))
                        vision_total += len(visual)
                        if len(images) >= 4 or vision_total > 10 * 1024 * 1024:
                            raise ValueError("Maximum 4 imagini și 10 MB per mesaj (după redimensionare)")
                        images.append(base64.b64encode(visual).decode("ascii"))
                    if doc_mode:
                        documents.append((att["name"], data))
                    saved = self.backend.store.artifacts.save_artifact(
                        mission_id=mid,
                        name=(f"desktop-{index+1}-{digest[:16]}.png" if desktop_cmd else att["name"]),
                        content=data,
                        artifact_type="attachment",
                        source_agent="USER",
                        recipient="OLLAMA_LOCAL",
                    )
                    verified, reason = self.backend.store.artifacts.verify_artifact(saved["artifact_id"])
                    if not verified:
                        raise ValueError(reason)
                except (OSError, ValueError, sqlite3.Error) as exc:
                    self.step_lbl.setText(f"Atașamentul {att['name']} nu a fost salvat: {exc}")
                    return
                if desktop_cmd:
                    att_lines.append(f"- Captură {index+1} [PNG NEXUS: {saved['artifact_id']}, SHA-256: {saved['sha256']}]")
                elif doc_mode:
                    att_lines.append(f"- {att['name']} [copie NEXUS: {saved['artifact_id']}, SHA-256: {saved['sha256']}]")
                else:
                    att_lines.append(
                        f"- {att['name']} ({att.get('path') or saved['file_path']}) [copie NEXUS: {saved['artifact_id']}, SHA-256: {saved['sha256']}; cale copie: {saved['file_path']}]"
                    )
            full_prompt = (txt + "\n" + "\n".join(att_lines)).strip()
            self._attachments.clear()
            self._attachments_by_mid.pop(mid, None)
            self._render_attachments()

        m = self.backend.store.get(mid)
        if m and (m.get("title") in (None, "", "Conversație nouă")):
            self.backend.store.set_mission_meta(mid, title=txt.splitlines()[0][:52] if txt else "Atașament")
            self.conv_title_lbl.setText(txt.splitlines()[0][:52] if txt else "Atașament")

        self.composer_edit.clear()
        self._drafts[mid] = ""
        self.backend.store.set_chat_draft(mid, "")
        self.backend.store.add_chat_msg(mid, "user", full_prompt)

        history = self.backend.store.get_chat(mid, limit=120)
        self._user_scrolled_up = False
        self._render_messages()
        QTimer.singleShot(20, self._scroll_to_bottom)
        self.refresh_history()

        self.backend.run_agent_chat_turn(
            mid,
            full_prompt,
            mode=self._requested_access,
            model=self.backend.chat_model(),
            workspace=self.backend.workspace(),
            history_msgs=history,
            reasoning=self.backend.chat_reasoning(),
            images=images or None,
            user_request=txt if images or documents else None,
            documents=documents or None,
        )

    def _review_file_proposal(self) -> None:
        mid = self._current_mid
        if not mid:
            return
        p = self.backend.controlled_files.get(mid)
        if not p:
            return
        dialog = QDialog(self)
        files = p.get("files") or [dict(p, operation="replace")]
        dialog.setWindowTitle(f"Aprobare manuală · {len(files)} fișier(e)")
        dialog.resize(860, 620)
        layout = QVBoxLayout(dialog)
        scope = QLabel("Workspace: " + p["root"] + f"\n{len(files)} fișier(e) · nimic aplicat încă")
        scope.setTextFormat(Qt.TextFormat.PlainText)
        scope.setWordWrap(True)
        layout.addWidget(scope)
        file_tabs = QTabWidget()
        file_checks = []
        for f in files:
            pane = QWidget()
            pane_layout = QVBoxLayout(pane)
            label = QLabel(("CREARE" if f["operation"] == "create" else "ÎNLOCUIRE") +
                           " · " + f["path"] + "\nOriginal SHA-256: " +
                           (f["original_sha256"] or "ABSENT") + "\nPropus SHA-256: " + f["proposed_sha256"])
            label.setTextFormat(Qt.TextFormat.PlainText)
            label.setWordWrap(True)
            label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            pane_layout.addWidget(label)
            tabs = QTabWidget()
            for title, key in (("Diferențe", "diff"), ("Original integral", "original"), ("Propus integral", "proposed")):
                edit = QPlainTextEdit()
                edit.setReadOnly(True)
                text = ''.join(c if c in '\n\t' or unicodedata.category(c) not in ('Cc', 'Cf')
                               else f'⟦U+{ord(c):04X}⟧' for c in f[key])
                if key == "original" and f["operation"] == "create":
                    text = "⟦FIȘIER INEXISTENT⟧"
                edit.setPlainText(text + ("\n⟦SFÂRȘIT FIȘIER⟧" if key != "diff" else ""))
                tabs.addTab(edit, title)
            pane_layout.addWidget(tabs, 1)
            if len(files) > 1:
                file_check = QCheckBox("Am verificat acest fișier și operația propusă.")
                file_checks.append(file_check)
                pane_layout.addWidget(file_check)
            file_tabs.addTab(pane, f["path"].replace('&', '&&'))
        layout.addWidget(file_tabs, 1)
        warning = QLabel("Folosește pe copii de lucru. Închide editorii/procesele care scriu aici. Backup-ul păstrează conținutul, nu toate metadatele/ACL. Nu se rulează teste sau cod automat.")
        warning.setWordWrap(True)
        layout.addWidget(warning)
        check = QCheckBox("Am verificat toate căile și conținuturile. Autorizez întregul set, inclusiv creările indicate, cu backup.")
        layout.addWidget(check)
        actions = QHBoxLayout()
        actions.addStretch(1)
        cancel = QPushButton("Anulează")
        apply = QPushButton("Aplică setul aprobat")
        apply.setEnabled(False)
        def update_apply(_checked=False):
            apply.setEnabled(check.isChecked() and all(c.isChecked() for c in file_checks))
        check.toggled.connect(update_apply)
        for file_check in file_checks:
            file_check.toggled.connect(update_apply)
        cancel.clicked.connect(dialog.reject)
        apply.clicked.connect(dialog.accept)
        actions.addWidget(cancel)
        actions.addWidget(apply)
        layout.addLayout(actions)
        if dialog.exec() != QDialog.DialogCode.Accepted or not check.isChecked() or not all(c.isChecked() for c in file_checks):
            return
        # No model decision or text command invokes this method.
        try:
            self.backend.apply_file_proposal(mid, p["id"], confirmed=True)
        except (OSError, ValueError, RuntimeError) as exc:
            QMessageBox.warning(self, "Modificare neconfirmată", str(exc))
        self._render_messages()
        self._update_run_controls()

    def _restore_file_dialog(self) -> None:
        mid = self._current_mid
        if not mid:
            return
        try:
            rows = self.backend.controlled_files.records(mid)
        except (OSError, ValueError) as exc:
            QMessageBox.warning(self, "Jurnal indisponibil", str(exc))
            return
        labels = [r["state"] + " · " + r["path"] + " · " + r["id"] for r in rows]
        if not labels:
            return
        label, ok = QInputDialog.getItem(self, "Jurnal modificări", "Selectează o operație", labels, 0, False)
        if not ok:
            return
        r = rows[labels.index(label)]
        if r["state"] != "APPLIED":
            details = "\n".join(f"{f['path']} · {f['state']}" for f in r.get("items", []))
            QMessageBox.information(self, "Jurnal NICE", "Stare: " + r["state"] + "\nBackup: " + r["backup"] +
                ("\n\n" + details if details else "") + "\nRestaurarea automată nu este disponibilă pentru această stare.")
            return
        if r.get("items"):
            details = "\n\n".join(("Elimină doar fișierul creat (copie în jurnal)" if f["operation"] == "create" else "Restaurează originalul") +
                ": " + f["path"] + "\nSHA-256 curent: " + f["after"] + "\nSHA-256 original: " + (f["before"] or "ABSENT") for f in r["items"])
            prompt = ("Restaurezi întregul set?\nWorkspace: " + r["root"] + "\n\n" + details + "\n\nJurnal: " + r["backup"] +
                      "\nDacă o țintă a fost modificată ulterior, restaurarea inițială este refuzată. În caz de eroare în timpul restaurării, inspectează jurnalul.")
        else:
            prompt = ("Restaurare exactă a conținutului original?\n\nWorkspace: " + r["root"] +
                  "\nFișier: " + r["path"] + "\nSHA-256 curent așteptat: " + r["after"] +
                  "\nSHA-256 restaurat: " + r["before"] + "\nBackup: " + r["backup"] +
                  "\n\nDacă fișierul a fost modificat ulterior, restaurarea va fi refuzată.")
        if QMessageBox.question(self, "Confirmă restaurarea", prompt,
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No) != QMessageBox.StandardButton.Yes:
            return
        try:
            self.backend.restore_file_backup(mid, r["id"], confirmed=True)
        except (OSError, ValueError, RuntimeError) as exc:
            QMessageBox.warning(self, "Restaurare neconfirmată", str(exc))
        self._render_messages()
        self._update_run_controls()

    def _update_file_controls(self):
        mid = self._current_mid
        if not mid or not hasattr(self.backend, "controlled_files"):
            self.btn_file_review.hide()
            self.btn_file_history.hide()
            return
        idle = not self.backend.has_any_running()
        writable = self.backend.sandbox() != "read-only" and self._requested_access in ("workspace-write", "full-pc", "pc-files")
        self.btn_file_review.setVisible(bool(self.backend.controlled_files.get(mid)))
        self.btn_file_review.setEnabled(idle and writable)
        try:
            self.btn_file_history.setVisible(bool(self.backend.controlled_files.records(mid)))
        except (OSError, ValueError):
            self.btn_file_history.hide()
        self.btn_file_history.setEnabled(idle and writable)

    def _on_stop_local(self) -> None:
        if self._current_mid:
            self.backend.stop_target(self._current_mid)

    def _update_run_controls(self) -> None:
        running_here = bool(
            self._current_mid and any(r["id"] == self._current_mid for r in self.backend.active_executions())
        )
        self.btn_stop_local.setVisible(running_here)
        self.btn_send.setEnabled(not running_here)
        self._update_file_controls()
        self._update_access_ui()
        if not running_here:
            self.step_lbl.setText("")

    def _on_agent_step(self, mid: str, msg: str) -> None:
        if mid == self._current_mid:
            self.step_lbl.setText(msg)

    def _on_agent_trace(self, mid: str, _role: str, _content: str) -> None:
        if mid == self._current_mid:
            self._render_messages()
            if not self._user_scrolled_up:
                QTimer.singleShot(20, self._scroll_to_bottom)

    def _on_agent_done(self, mid: str, res: dict[str, Any]) -> None:
        provider = res.get('provider')
        if provider in ('codex', 'ollama'):
            self.btn_model.setToolTip(("Codex · Low" if provider == 'codex' else "Gemma · local")
                                      + (" · " + res['switch_reason'] if res.get('switch_reason') else ''))
        self._update_file_controls()
        if mid == self._current_mid:
            self._render_messages()
            if not self._user_scrolled_up:
                QTimer.singleShot(20, self._scroll_to_bottom)
        self.refresh_history()
