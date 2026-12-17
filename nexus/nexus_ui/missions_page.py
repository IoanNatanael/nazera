"""Missions Page — Searchable, filterable mission list with contextual right Inspector."""

from __future__ import annotations

import re
from typing import Any

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMenu,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QSplitter,
    QVBoxLayout,
    QWidget,
)

from nexus_ollama import SCOPES, WORKER_AGENTS
from aml.operation_actions import withdrawn_uncertain_authorized
from nexus_ui.components import MissionInspectorWidget, format_ts
from nexus_ui.theme import (
    ACCENT_MINT,
    BG_SIDEBAR,
    BG_SURFACE,
    TEXT_MUTED,
    TEXT_PRIMARY,
    TEXT_SECONDARY,
    svg_icon,
)


class NewMandateDialog(QDialog):
    """Compact dialog enabling explicit Operator/Coordinator mandate submission."""

    def __init__(self, parent: QWidget | None = None, backend: Any | None = None) -> None:
        super().__init__(parent)
        self.backend = backend
        self.setWindowTitle("Mandat nou (Operator / Coordonator)")
        self.setMinimumWidth(480)
        self.setStyleSheet(f"background-color: {BG_SIDEBAR}; color: {TEXT_PRIMARY};")

        lay = QVBoxLayout(self)
        lay.setContentsMargins(16, 14, 16, 14)
        lay.setSpacing(10)

        form = QFormLayout()
        form.setSpacing(8)
        self.id_edit = QLineEdit()
        self.id_edit.setPlaceholderText("Opțional (ex. M-050; altfel auto-generat)")
        form.addRow("ID Misiune:", self.id_edit)

        self.title_edit = QLineEdit()
        self.title_edit.setPlaceholderText("Titlu scurt al mandatului")
        form.addRow("Titlu:", self.title_edit)

        self.agent_cb = QComboBox()
        agents = ["OLLAMA_LOCAL"] + [a for a in WORKER_AGENTS if a != "OLLAMA_LOCAL"]
        dynamic_agents = getattr(self.backend, "dynamic_team_agents", lambda: {})() if self.backend else {}
        agents.extend(
            role for role, cfg in dynamic_agents.items()
            if cfg.get("enabled") and cfg.get("available") and not cfg.get("archived")
        )
        self.agent_cb.addItems(agents)
        form.addRow("Executor:", self.agent_cb)

        self.scope_cb = QComboBox()
        self.scope_cb.addItems(["LOCAL_AND_GIT", *[s for s in SCOPES if s != "LOCAL_AND_GIT"]])
        form.addRow("Scope:", self.scope_cb)
        lay.addLayout(form)

        lbl = QLabel("Mandat / Instrucțiuni (limbaj natural):")
        lbl.setStyleSheet(f"color: {TEXT_SECONDARY}; font-size: 12px;")
        lay.addWidget(lbl)

        self.prompt_edit = QPlainTextEdit()
        self.prompt_edit.setMinimumHeight(130)
        self.prompt_edit.setPlaceholderText("Descrie sarcina, verificările cerute și eventualele restricții…")
        lay.addWidget(self.prompt_edit)

        self.auto_approve_chk = QCheckBox("Aprobă imediat pentru execuție (autorizare explicită)")
        self.auto_approve_chk.setChecked(False)
        lay.addWidget(self.auto_approve_chk)

        btns = QHBoxLayout()
        btns.addStretch(1)
        cancel_btn = QPushButton("Anulează")
        cancel_btn.clicked.connect(self.reject)
        ok_btn = QPushButton("Creează mandat")
        ok_btn.setObjectName("PrimaryBtn")
        ok_btn.clicked.connect(self.accept)
        btns.addWidget(cancel_btn)
        btns.addWidget(ok_btn)
        lay.addLayout(btns)


class MissionsPage(QWidget):
    """Misiuni page without legacy 3-pane clutter or duplicate Ollama Chat."""

    trace_mission_requested = Signal(str)

    def __init__(self, backend: Any, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.backend = backend
        self._state_filter = "Toate"
        self._agent_filter = "Toți"

        root = QHBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        self.splitter = QSplitter(Qt.Orientation.Horizontal)
        root.addWidget(self.splitter)

        left = QWidget()
        left_lay = QVBoxLayout(left)
        left_lay.setContentsMargins(20, 16, 16, 12)
        left_lay.setSpacing(10)

        # Header + contextual batch actions menu
        hdr = QHBoxLayout()
        title = QLabel("Misiuni")
        title.setStyleSheet("font-size: 18px; font-weight: 600;")
        hdr.addWidget(title)
        hdr.addStretch(1)

        self.batch_btn = QPushButton("Acțiuni")
        self.batch_btn.setIcon(svg_icon("more", TEXT_SECONDARY, 14))
        self.batch_btn.clicked.connect(self._open_batch_menu)
        hdr.addWidget(self.batch_btn)
        left_lay.addLayout(hdr)

        self.deferred_btn = QPushButton()
        self.deferred_btn.setObjectName("GhostBtn")
        self.deferred_btn.clicked.connect(self._review_deferred_reply)
        self.deferred_btn.setVisible(False)
        left_lay.addWidget(self.deferred_btn)

        # Search + modern filter popovers (no ugly native comboboxes)
        filt = QHBoxLayout()
        filt.setSpacing(8)
        self.search_edit = QLineEdit()
        self.search_edit.setPlaceholderText("Caută după ID, titlu, prompt sau agent…")
        self.search_edit.textChanged.connect(self.refresh)
        filt.addWidget(self.search_edit, 1)

        self.btn_state_filt = QPushButton("Stare: Toate")
        self.btn_state_filt.clicked.connect(self._pick_state_filter)
        filt.addWidget(self.btn_state_filt)

        self.btn_agent_filt = QPushButton("Agent: Toți")
        self.btn_agent_filt.clicked.connect(self._pick_agent_filter)
        filt.addWidget(self.btn_agent_filt)

        self.btn_trace = QPushButton("Urmărește în Neural Flow")
        self.btn_trace.setObjectName("GhostBtn")
        self.btn_trace.setToolTip("Deschide harta Neural Flow focalizată pe misiunea selectată")
        self.btn_trace.clicked.connect(self._open_selected_trace)
        filt.addWidget(self.btn_trace)
        left_lay.addLayout(filt)

        self.archive_btn = QPushButton("Arhivează retrasă")
        self.archive_btn.setObjectName("GhostBtn")
        self.archive_btn.setToolTip("Ascunde o misiune UNCERTAIN retrasă definitiv. Istoricul rămâne accesibil.")
        self.archive_btn.clicked.connect(self._archive_selected_withdrawn)
        self.archive_btn.setVisible(False)
        left_lay.addWidget(self.archive_btn)

        self.mission_list = QListWidget()
        self.mission_list.currentItemChanged.connect(self._on_select)
        left_lay.addWidget(self.mission_list, 1)

        self.inspector = MissionInspectorWidget(self.backend)
        self.inspector.close_requested.connect(lambda: self.inspector.setVisible(False))

        self.splitter.addWidget(left)
        self.splitter.addWidget(self.inspector)
        self.splitter.setSizes([600, 360])

        self.backend.missions_changed.connect(self.refresh)
        self.refresh()

    def _pick_state_filter(self) -> None:
        menu = QMenu(self)
        states = ["Toate", "PENDING_APPROVAL", "APPROVED", "DISPATCHED", "WAITING", "RESULT_READY", "UNCERTAIN", "REPORTED", "BLOCKED", "FAILED", "CANCELLED", "Arhivate"]
        for s in states:
            act = menu.addAction(s)
            act.setCheckable(True)
            act.setChecked(s == self._state_filter)
            act.triggered.connect(lambda _=False, val=s: self._set_state_filter(val))
        menu.exec(self.btn_state_filt.mapToGlobal(self.btn_state_filt.rect().bottomLeft()))

    def _open_selected_trace(self) -> None:
        cur = self.mission_list.currentItem()
        mid = cur.data(Qt.ItemDataRole.UserRole) if cur else None
        self.trace_mission_requested.emit(str(mid or ""))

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

    def _open_batch_menu(self) -> None:
        menu = QMenu(self)
        if hasattr(self.backend, "create_operator_mandate"):
            act_new = menu.addAction("Mandat nou (Operator / Coordonator)…")
            act_new.triggered.connect(self._on_new_mandate)
            menu.addSeparator()
        act_app = menu.addAction("Aprobă toate misiunile în așteptare")
        act_app.triggered.connect(lambda: (self.backend.store.approve_all(), self.backend.missions_changed.emit()))
        menu.exec(self.batch_btn.mapToGlobal(self.batch_btn.rect().bottomRight()))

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
            self.inspector.setVisible(True)
            self.inspector.set_mission(mid)
        except Exception as exc:
            QMessageBox.warning(self, "Mandat invalid", str(exc))

    def _archive_selected_withdrawn(self) -> None:
        cur = self.mission_list.currentItem()
        mid = cur.data(Qt.ItemDataRole.UserRole) if cur else None
        row = self.backend.store.get(mid) if mid else None
        if not withdrawn_uncertain_authorized(self.backend.store, row) or row.get("archived"):
            QMessageBox.warning(self, "Arhivare indisponibilă",
                                "Misiunea UNCERTAIN nu are retragere definitivă verificată.")
            self.refresh()
            return
        answer = QMessageBox.question(
            self, "Arhivare administrativă",
            f"Arhivezi {mid}? Rezultatul rămâne UNCERTAIN, iar dovezile și rapoartele nu sunt șterse.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No)
        if answer != QMessageBox.StandardButton.Yes:
            return
        try:
            self.backend.store.archive_withdrawn_uncertain(mid)
        except (ValueError, KeyError) as exc:
            QMessageBox.warning(self, "Arhivare indisponibilă", str(exc))
        self.refresh()
        self.backend.missions_changed.emit()

    def refresh(self) -> None:
        pending = self.backend.deferred_replies_for_review() if hasattr(self.backend, 'deferred_replies_for_review') else []
        self.deferred_btn.setVisible(bool(pending))
        if pending:
            self.deferred_btn.setText(f"Răspuns tardiv conservat · verifică proveniența ({len(pending)})")
        missions = self.backend.store.list_missions(include_archived=self._state_filter == "Arhivate")
        q = self.search_edit.text().strip().lower()
        filtered = []
        for m in missions:
            if self._state_filter == "Arhivate":
                if not m.get("archived"):
                    continue
            elif self._state_filter != "Toate" and m.get("state") != self._state_filter:
                continue
            if self._agent_filter != "Toți" and m.get("agent") != self._agent_filter:
                continue
            hay = f"{m['id']} {m.get('title', '')} {m.get('prompt', '')} {m.get('agent', '')}".lower()
            if q and q not in hay:
                continue
            filtered.append(m)

        sel_id = self.mission_list.currentItem().data(Qt.ItemDataRole.UserRole) if self.mission_list.currentItem() else None
        self.mission_list.clear()
        for m in filtered:
            raw_t = m.get("title") or m.get("prompt") or m["id"]
            title = re.sub(r"\s+", " ", re.sub(r"[#*`]+", "", str(raw_t))).strip()
            if len(title) > 68:
                title = title[:67] + "…"
            ag = m.get("actual_executor") or m.get("agent", "")
            model_txt = f" · {m.get('model')}" if m.get("model") else ""
            upd = format_ts(m.get("updated_at"))
            display_state = ("Arhivată · " if m.get("archived") else "") + m.get("state", "")
            item = QListWidgetItem(f"{title}\n{m['id']} · {ag}{model_txt} · {display_state} · {upd}")
            item.setData(Qt.ItemDataRole.UserRole, m["id"])
            item.setToolTip(f"{m['id']}\n\n{(m.get('prompt') or '')[:700]}")
            self.mission_list.addItem(item)
            if m["id"] == sel_id:
                self.mission_list.setCurrentItem(item)

        selected = self.backend.store.get(sel_id) if sel_id and any(m["id"] == sel_id for m in filtered) else None
        self.archive_btn.setVisible(bool(selected and not selected.get("archived")
                                         and withdrawn_uncertain_authorized(self.backend.store, selected)))
        if selected:
            self.inspector.set_mission(sel_id)
        else:
            self.inspector.setVisible(False)

    def _review_deferred_reply(self) -> None:
        pending = self.backend.deferred_replies_for_review()
        if not pending:
            self.refresh()
            return
        item = pending[0]
        dlg = QDialog(self)
        dlg.setWindowTitle("Verifică răspunsul tardiv")
        dlg.resize(640, 480)
        layout = QVBoxLayout(dlg)
        explanation = QLabel(
            "Acest răspuns a sosit după amânarea raportului. Verifică în conversația "
            "Coordonatorului că răspunsul aparține raportului indicat. Confirmarea îl "
            "reconciliază o singură dată; misiunile rezultate vor cere aprobarea obișnuită."
        )
        explanation.setWordWrap(True)
        layout.addWidget(explanation)
        layout.addWidget(QLabel(f"Raport: {item['report_id']} · Misiuni: {', '.join(item['mission_ids'])}"))
        layout.addWidget(QLabel(f"Conversația înregistrată: {item['conversation_url'] or 'necunoscută'}"))
        response = QPlainTextEdit()
        response.setReadOnly(True)
        response.setPlainText(item['response'])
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
        verified.toggled.connect(confirm.setEnabled)
        confirm.clicked.connect(dlg.accept)
        buttons.addWidget(cancel)
        buttons.addWidget(confirm)
        layout.addLayout(buttons)
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return
        try:
            self.backend.reconcile_deferred_reply(item['report_id'], item['response_hash'], item['conversation_url'])
        except (ValueError, KeyError, TypeError) as exc:
            QMessageBox.warning(self, "Verificare necesară", str(exc))
        self.refresh()

    def _on_select(self, cur: QListWidgetItem | None, _prev: QListWidgetItem | None) -> None:
        if not cur:
            self.archive_btn.setVisible(False)
            return
        mid = cur.data(Qt.ItemDataRole.UserRole)
        row = self.backend.store.get(mid) if mid else None
        self.archive_btn.setVisible(bool(row and not row.get("archived")
                                         and withdrawn_uncertain_authorized(self.backend.store, row)))
        if row:
            self.inspector.setVisible(True)
            self.inspector.set_mission(mid)
