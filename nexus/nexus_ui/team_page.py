"""AI Team Page — Seamless list of AI agents with contextual detail panel."""

from __future__ import annotations

from typing import Any

from PySide6.QtCore import Qt, QTimer, QSignalBlocker
from PySide6.QtGui import QColor, QPainter
from PySide6.QtWidgets import (
    QApplication,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QSplitter,
    QVBoxLayout,
    QWidget,
    QDialog,
    QDialogButtonBox,
    QComboBox,
    QCheckBox,
    QFormLayout,
    QMenu,
    QTextEdit,
)

import nexus_ollama
from nexus_conversations import ROLES, valid_url
from nexus_orchestrator import find_codex
from nexus_ui.components import PillBadge
from nexus_ui.theme import (
    ACCENT_MINT,
    BG_SIDEBAR,
    COLOR_ERR,
    COLOR_INFO,
    COLOR_WARN,
    TEXT_MUTED,
    TEXT_PRIMARY,
    TEXT_SECONDARY,
    svg_icon,
)


class ActivityPulseDot(QWidget):
    """Lightweight mini status dot with smooth Mint pulse when agent is working."""

    def __init__(self, state: str = "standby", parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._state = state  # "working" | "standby" | "blocked"
        self._phase = 0.0
        self.setFixedSize(18, 18)

    def set_state(self, state: str, phase: float = 0.0) -> None:
        self._state = state
        self._phase = phase
        self.update()

    def paintEvent(self, _event: Any) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        cx, cy = self.width() / 2.0, self.height() / 2.0

        if self._state == "working":
            # Soft expanding halo ring
            halo_r = 4.0 + 4.2 * self._phase
            halo_alpha = int(150 * (1.0 - self._phase))
            halo_col = QColor(ACCENT_MINT)
            halo_col.setAlpha(max(0, halo_alpha))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(halo_col)
            p.drawEllipse(int(cx - halo_r), int(cy - halo_r), int(halo_r * 2), int(halo_r * 2))

            p.setBrush(QColor(ACCENT_MINT))
            p.drawEllipse(int(cx - 3.5), int(cy - 3.5), 7, 7)
        elif self._state == "blocked":
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(COLOR_WARN))
            p.drawEllipse(int(cx - 3.5), int(cy - 3.5), 7, 7)
        else:
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(TEXT_MUTED))
            p.drawEllipse(int(cx - 3), int(cy - 3), 6, 6)
        p.end()


class AgentRowWidget(QWidget):
    """Seamless agent row with mini activity indicator."""

    def __init__(self, role: str, kind: str, sub: str, status_label: str, dot_state: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setStyleSheet("background: transparent;")
        lay = QHBoxLayout(self)
        lay.setContentsMargins(6, 5, 8, 5)
        lay.setSpacing(10)

        self.dot = ActivityPulseDot(dot_state)
        lay.addWidget(self.dot)

        text_col = QVBoxLayout()
        text_col.setContentsMargins(0, 0, 0, 0)
        text_col.setSpacing(1)
        top = QLabel(f"{role}  ·  {kind}")
        top.setStyleSheet(f"color: {TEXT_PRIMARY}; font-size: 13px; font-weight: 600;")
        bot = QLabel(sub)
        bot.setStyleSheet(f"color: {TEXT_SECONDARY}; font-size: 11px;")
        text_col.addWidget(top)
        text_col.addWidget(bot)
        lay.addLayout(text_col, 1)

        st_col = ACCENT_MINT if dot_state == "working" else (COLOR_WARN if dot_state == "blocked" else TEXT_MUTED)
        st_lbl = QLabel(status_label)
        st_lbl.setStyleSheet(f"color: {st_col}; font-size: 11px; font-weight: 600;")
        lay.addWidget(st_lbl)


class TeamPage(QWidget):
    """Seamless Echipa AI list + contextual detail drawer."""

    def __init__(self, backend: Any, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.backend = backend
        self._selected_role: str | None = None
        # A draft belongs to its role and the exact mapping it was edited against.
        self._url_drafts: dict[str, tuple[str, str]] = {}
        self._assigned_url = ""

        root = QHBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        self.splitter = QSplitter(Qt.Orientation.Horizontal)
        root.addWidget(self.splitter)

        left = QWidget()
        left_lay = QVBoxLayout(left)
        left_lay.setContentsMargins(20, 16, 16, 12)
        left_lay.setSpacing(10)

        hdr = QHBoxLayout()
        title = QLabel("Echipa AI")
        title.setStyleSheet("font-size: 18px; font-weight: 600;")
        hdr.addWidget(title)
        hdr.addStretch(1)

        btn_add = QPushButton("+ Adaugă agent")
        btn_add.clicked.connect(self._add_agent)
        hdr.addWidget(btn_add)

        btn_proto = QPushButton("Copiază Protocol Coordonator")
        btn_proto.setIcon(svg_icon("copy", TEXT_SECONDARY, 14))
        btn_proto.clicked.connect(self._copy_protocol)
        hdr.addWidget(btn_proto)

        btn_open = QPushButton("Deschide chaturi")
        btn_open.setObjectName("PrimaryBtn")
        btn_open.clicked.connect(self.backend.open_all_chats)
        hdr.addWidget(btn_open)
        left_lay.addLayout(hdr)

        self.agent_list = QListWidget()
        self.agent_list.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.agent_list.customContextMenuRequested.connect(self._agent_context_menu)
        self.agent_list.currentItemChanged.connect(self._on_select)
        left_lay.addWidget(self.agent_list, 1)

        # Contextual detail panel
        self.detail = QFrame()
        self.detail.setObjectName("InspectorPanel")
        self.detail.setMinimumWidth(270)
        d_lay = QVBoxLayout(self.detail)
        d_lay.setContentsMargins(14, 14, 14, 14)
        d_lay.setSpacing(8)

        self.d_name = QLabel("Selectează un agent")
        self.d_name.setStyleSheet("font-size: 15px; font-weight: 600;")
        d_lay.addWidget(self.d_name)

        self.d_pill = PillBadge("—")
        d_lay.addWidget(self.d_pill, 0, Qt.AlignmentFlag.AlignLeft)

        self.d_meta = QLabel("")
        self.d_meta.setWordWrap(True)
        self.d_meta.setStyleSheet(f"color: {TEXT_SECONDARY}; font-size: 12px;")
        d_lay.addWidget(self.d_meta)

        self.url_lbl = QLabel("Link conversație ChatGPT:")
        self.url_lbl.setStyleSheet(f"color: {TEXT_MUTED}; font-size: 11px;")
        d_lay.addWidget(self.url_lbl)

        self.url_edit = QLineEdit()
        self.url_edit.setPlaceholderText("https://chatgpt.com/...")
        self.url_edit.textChanged.connect(self._remember_url)
        d_lay.addWidget(self.url_edit)

        self.url_conflict = QLabel()
        self.url_conflict.setWordWrap(True)
        self.url_conflict.setTextFormat(Qt.TextFormat.PlainText)
        self.url_conflict.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.url_conflict.setStyleSheet(f"color: {COLOR_WARN}; font-size: 12px;")
        self.url_conflict.hide()
        d_lay.addWidget(self.url_conflict)
        self.btn_use_url = QPushButton("Renunță la ciornă și afișează linkul actual")
        self.btn_use_url.clicked.connect(self._discard_url_draft)
        self.btn_use_url.hide()
        d_lay.addWidget(self.btn_use_url, 0, Qt.AlignmentFlag.AlignLeft)

        self.btn_save_url = QPushButton("Salvează link")
        self.btn_save_url.clicked.connect(self._save_url)
        d_lay.addWidget(self.btn_save_url, 0, Qt.AlignmentFlag.AlignLeft)

        self.btn_continuity = QPushButton("Copiază Snapshot Continuitate")
        self.btn_continuity.setIcon(svg_icon("copy", TEXT_SECONDARY, 14))
        self.btn_continuity.clicked.connect(self._copy_continuity)
        d_lay.addWidget(self.btn_continuity, 0, Qt.AlignmentFlag.AlignLeft)
        d_lay.addStretch(1)

        self.splitter.addWidget(left)
        self.splitter.addWidget(self.detail)
        self.splitter.setSizes([620, 340])

        self.backend.missions_changed.connect(self._refresh_if_visible)
        self.backend.execution_state_changed.connect(self._refresh_if_visible)

        self._anim_phase = 0.0
        self._pulse_dots: list[ActivityPulseDot] = []
        self._anim_timer = QTimer(self)
        self._anim_timer.setInterval(100)
        self._anim_timer.timeout.connect(self._tick_animation)

    def _refresh_if_visible(self):
        if self.isVisible():
            self.refresh()

    def showEvent(self, event):
        super().showEvent(event)
        self.refresh()

    def hideEvent(self, event):
        self._anim_timer.stop()
        super().hideEvent(event)

    def _tick_animation(self) -> None:
        if not self._pulse_dots:
            self._anim_timer.stop()
            return
        self._anim_phase = (self._anim_phase + 0.08) % 1.0
        for dot in list(self._pulse_dots):
            dot.set_state("working", self._anim_phase)

    def _copy_protocol(self) -> None:
        protocol = getattr(self.backend, "coordinator_team_protocol", None)
        QApplication.clipboard().setText(protocol() if protocol else nexus_ollama.COORDINATOR_PROTOCOL)
        self.backend.status_message.emit("Protocolul Coordonatorului a fost copiat în clipboard.")

    def refresh(self) -> None:
        if getattr(self.backend, "_closed", False):
            return
        mapping = self.backend.desk.mapping()
        missions = self.backend.store.list_missions()
        codex_ok = bool(self.backend.display_codex_path() if hasattr(self.backend, "display_codex_path") else find_codex())

        all_roles = [*[r for r in ROLES if not r.startswith("CODEX")], "OLLAMA_LOCAL", *[r for r in ROLES if r.startswith("CODEX")]]
        dynamic = self.backend.dynamic_team_agents()
        all_roles.extend(r for r in dynamic if r not in all_roles)
        sel = self._selected_role
        self.agent_list.clear()
        self._pulse_dots.clear()
        cx_mode = self.backend.codex_mode()
        active_runs = self.backend.active_executions()

        for role in all_roles:
            active_m = next(
                (m for m in missions if (m.get("actual_executor") or m.get("agent")) == role and m.get("state") in ("DISPATCHED", "RUNNING", "APPROVED")),
                None,
            )
            local_running = role == "OLLAMA_LOCAL" and any(
                r.get("kind") in ("local_agent", "ollama_mission") and r.get("status") == "RUNNING"
                for r in active_runs
            )
            local_running = local_running or (
                role == "NEMOTRON" and any(
                    r.get("kind") == "nemotron" and r.get("status") == "RUNNING" for r in active_runs
                )
            )
            url = mapping.get(role, "")
            if role.startswith("CODEX"):
                cx_tag = "Secundar" if cx_mode == "secondary" else ("Dezactivat" if cx_mode == "disabled" else "Principal")
                kind = f"CLI Local & Git ({cx_tag})"
                model_cfg = active_m.get("model") if active_m else "Per misiune"
                avail = "Disponibil" if (codex_ok and cx_mode != "disabled") else ("Dezactivat" if cx_mode == "disabled" else "Indisponibil")
            elif role == "OLLAMA_LOCAL":
                kind = f"Executor local PRINCIPAL ({self.backend.sandbox()})"
                model_cfg = self.backend.orchestrator_model()
                avail = "Local"
            elif role == "NEMOTRON":
                status = self.backend.nemotron_runtime_status()
                kind = "NVIDIA Nemotron · Codex CLI"
                model_cfg = str(active_m.get("model") or status["model"]) if active_m else status["model"]
                avail = "Disponibil" if status["available"] else (
                    "Necesită autorizare" if status["configured"] else "Indisponibil"
                )
            elif role in dynamic:
                cfg = dynamic[role]
                kind = str(cfg.get("type") or "ChatGPT Browser")
                model_cfg = str(cfg.get("model") or "default")
                if cfg.get("archived"):
                    avail = "Arhivat"
                elif not cfg.get("enabled"):
                    avail = "Dezactivat"
                elif not cfg.get("available"):
                    avail = "Indisponibil"
                else:
                    avail = "Disponibil" if kind != "ChatGPT Browser" or url else "Fără link"
            else:
                kind = "ChatGPT Browser"
                model_cfg = "ChatGPT Web"
                avail = "Link configurat" if url else "Fără link"

            is_working = bool(active_m or local_running)
            if is_working:
                dot_state = "working"
                status_label = f"LUCREAZĂ ({active_m['id']})" if active_m else "LUCREAZĂ"
            elif avail in ("Indisponibil", "Fără link", "Dezactivat", "Necesită autorizare"):
                dot_state = "blocked"
                status_label = avail.upper()
            else:
                dot_state = "standby"
                status_label = "STANDBY"

            sub = f"Model: {model_cfg}  ·  {avail}"
            item = QListWidgetItem()
            row_w = AgentRowWidget(role, kind, sub, status_label, dot_state)
            item.setSizeHint(row_w.sizeHint())
            item.setData(Qt.ItemDataRole.UserRole, {
                "role": role,
                "name": dynamic.get(role, {}).get("name", "NVIDIA Nemotron" if role == "NEMOTRON" else role),
                "description": dynamic.get(role, {}).get("description", ROLES.get(role, "")),
                "permissions": dynamic.get(role, {}).get("permissions", "LOCAL_AND_GIT · sandbox configurat" if role == "NEMOTRON" else "standard"),
                "kind": kind,
                "model": model_cfg,
                "reasoning": (active_m.get("reasoning") if active_m else "—") or "—",
                "avail": avail,
                "active_mission": active_m["id"] if active_m else ("Activ local" if local_running else "Niciuna"),
                "state": status_label,
                "url": url,
            })
            self.agent_list.addItem(item)
            self.agent_list.setItemWidget(item, row_w)
            if dot_state == "working":
                self._pulse_dots.append(row_w.dot)
            if role == sel:
                self.agent_list.setCurrentItem(item)

        if self._pulse_dots and not self._anim_timer.isActive():
            self._anim_timer.start()
        elif not self._pulse_dots:
            self._anim_timer.stop()

    def _copy_continuity(self) -> None:
        role = self._selected_role or "GLOBAL"
        if hasattr(self.backend, "generate_continuity_snapshot"):
            path, txt = self.backend.generate_continuity_snapshot(role)
            QApplication.clipboard().setText(txt)
            self.backend.status_message.emit(f"Snapshot continuitate copiat pentru {role} ({path}).")

    def _on_select(self, cur: QListWidgetItem | None, _prev: QListWidgetItem | None) -> None:
        if not cur:
            return
        d = cur.data(Qt.ItemDataRole.UserRole)
        if not isinstance(d, dict):
            return
        self._selected_role = d["role"]
        self.d_name.setText(str(d.get("name") or d["role"]))
        col = ACCENT_MINT if "Disponibil" in d["avail"] or "configurat" in d["avail"] or d["avail"] == "Local" else COLOR_WARN
        self.d_pill.set_pill(d["state"], col)
        self.d_meta.setText(
            f"Identificator: {d['role']}\n"
            f"Rol: {d['kind']}\n"
            f"Responsabilități: {d.get('description') or '—'}\n"
            f"Permisiuni: {d.get('permissions') or 'standard'}\n"
            f"Model configurat: {d['model']}\n"
            f"Reasoning: {d['reasoning']}\n"
            f"Disponibilitate: {d['avail']}\n"
            f"Misiune activă: {d['active_mission']}"
        )
        is_browser = d["kind"] == "ChatGPT Browser"
        self.url_lbl.setVisible(is_browser)
        self.url_edit.setVisible(is_browser)
        self.btn_save_url.setVisible(is_browser)
        self._assigned_url = d.get("url") or ""
        if not is_browser:
            self.url_conflict.hide()
            self.btn_use_url.hide()
            return
        draft = self._url_drafts.get(d["role"])
        value = draft[1] if draft else self._assigned_url
        if self.url_edit.text() != value:
            with QSignalBlocker(self.url_edit):
                self.url_edit.setText(value)
        self._remember_url(value)

    def _remember_url(self, text: str) -> None:
        role = self._selected_role
        if not role:
            return
        baseline = self._url_drafts.get(role, (self._assigned_url, ""))[0]
        changed = text.strip() != self._assigned_url
        if changed:
            self._url_drafts[role] = (baseline, text)
        else:
            self._url_drafts.pop(role, None)
        conflict = changed and baseline != self._assigned_url
        self.url_edit.setToolTip(self._assigned_url)
        self.btn_save_url.setEnabled(changed and bool(text.strip()) and not conflict)
        self.url_conflict.setVisible(conflict)
        self.btn_use_url.setVisible(conflict)
        if conflict:
            self.url_conflict.setText("Conversația s-a schimbat între timp. Ciorna ta a fost păstrată. "
                                      "Linkul activ este\n" + self._assigned_url)

    def _discard_url_draft(self) -> None:
        self._url_drafts.pop(self._selected_role, None)
        self.refresh()

    def _save_url(self) -> None:
        role = self._selected_role
        draft = self._url_drafts.get(role)
        if not draft or not self.btn_save_url.isEnabled():
            return
        try:
            u = valid_url(draft[1].strip())
            if role in self.backend.dynamic_team_agents():
                self.backend.save_dynamic_team_agent(role, {"url": u}, expected_url=draft[0])
            else:
                self.backend.desk.register(role, u, expected_url=draft[0])
                self.backend.missions_changed.emit()
            self._url_drafts.pop(role, None)
            self.backend.status_message.emit(f"Link salvat pentru {role}.")
            self.refresh()
        except Exception as exc:
            self.refresh()
            self.backend.status_message.emit(f"Linkul nu a fost salvat. {exc}")

    def _agent_context_menu(self, pos) -> None:
        item = self.agent_list.itemAt(pos)
        if not item:
            return
        data = item.data(Qt.ItemDataRole.UserRole)
        role = data.get("role") if isinstance(data, dict) else None
        if not role or role not in self.backend.dynamic_team_agents():
            return
        cfg = self.backend.dynamic_team_agents()[role]
        menu = QMenu(self)
        menu.addAction("Editează configurația", lambda: self._edit_agent(role))
        menu.addAction("Activează", lambda: self._set_dynamic_state(role, True))
        menu.addAction("Dezactivează", lambda: self._set_dynamic_state(role, False))
        menu.addAction("Arhivează", lambda: self._archive_dynamic(role))
        menu.addAction("Șterge", lambda: self._delete_dynamic(role))
        menu.exec(self.agent_list.viewport().mapToGlobal(pos))

    def _set_dynamic_state(self, role: str, enabled: bool) -> None:
        try:
            self.backend.set_dynamic_team_agent_available(role, enabled)
            self.backend.status_message.emit(f"{role}: {'activat' if enabled else 'dezactivat'}.")
            self.refresh()
        except Exception as exc:
            self.backend.status_message.emit(str(exc))

    def _archive_dynamic(self, role: str) -> None:
        try:
            self.backend.archive_dynamic_team_agent(role)
            self.backend.status_message.emit(f"{role} arhivat.")
            self.refresh()
        except Exception as exc:
            self.backend.status_message.emit(str(exc))

    def _delete_dynamic(self, role: str) -> None:
        try:
            self.backend.delete_dynamic_team_agent(role)
            self.backend.status_message.emit(f"{role} șters.")
            self.refresh()
        except Exception as exc:
            self.backend.status_message.emit(str(exc))

    def _add_agent(self) -> None:
        self._edit_agent(None)

    def _edit_agent(self, role: str | None) -> None:
        registry = self.backend.dynamic_team_agents()
        cfg = registry.get(role, {}) if role else {}
        dialog = QDialog(self)
        dialog.setWindowTitle("Editează agent" if role else "Adaugă agent")
        layout = QFormLayout(dialog)

        name = QLineEdit(str(cfg.get("name") or ""))
        identifier = QLineEdit(str(role or ""))
        identifier.setEnabled(role is None)
        description = QTextEdit(str(cfg.get("description") or ""))
        description.setMaximumHeight(90)
        agent_type = QComboBox()
        agent_type.addItems(["ChatGPT Browser", "Codex CLI", "Ollama"])
        current_type = str(cfg.get("type") or "ChatGPT Browser")
        agent_type.setCurrentText(current_type)
        original_url = self.backend.desk.mapping().get(role, "") if role else ""
        url = QLineEdit(original_url)
        model = QLineEdit(str(cfg.get("model") or "default"))
        reasoning = QComboBox()
        reasoning.setEditable(True)
        reasoning.addItems(["default", "low", "medium", "high", "xhigh", "max"])
        reasoning.setCurrentText(str(cfg.get("reasoning") or "default"))
        permissions = QComboBox()
        permissions.setEditable(True)
        permissions.addItems(["standard", "review_only", "documentation", "browser_chat"])
        permissions.setCurrentText(str(cfg.get("permissions") or "standard"))
        available = QCheckBox("Disponibil pentru misiuni")
        available.setChecked(bool(cfg.get("available", True)))
        enabled = QCheckBox("Activ")
        enabled.setChecked(bool(cfg.get("enabled", True)))

        layout.addRow("Nume afișat", name)
        layout.addRow("Identificator unic", identifier)
        layout.addRow("Rol / responsabilități", description)
        layout.addRow("Tip agent", agent_type)
        layout.addRow("Link conversație", url)
        layout.addRow("Model", model)
        layout.addRow("Reasoning", reasoning)
        layout.addRow("Permisiuni", permissions)
        layout.addRow(available)
        layout.addRow(enabled)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel)
        error = QLabel()
        error.setTextFormat(Qt.TextFormat.PlainText)
        error.setWordWrap(True)
        error.setStyleSheet(f"color: {COLOR_WARN};")
        error.hide()
        reload_url = QPushButton("Înlocuiește ciorna cu linkul actual")
        reload_url.hide()
        layout.addRow(error)
        layout.addRow(reload_url)
        buttons.rejected.connect(dialog.reject)
        layout.addRow(buttons)

        def use_current():
            nonlocal original_url
            original_url = self.backend.desk.mapping().get(role, "")
            url.setText(original_url)
            error.hide()
            reload_url.hide()

        def save():
            try:
                self.backend.save_dynamic_team_agent(
                    identifier.text().strip().upper(),
                    {
                        "name": name.text().strip(),
                        "description": description.toPlainText().strip(),
                        "type": agent_type.currentText(),
                        "url": url.text().strip(),
                        "model": model.text().strip() or "default",
                        "reasoning": reasoning.currentText().strip(),
                        "permissions": permissions.currentText().strip(),
                        "available": available.isChecked(),
                        "enabled": enabled.isChecked(),
                        "archived": bool(cfg.get("archived", False)),
                    },
                    expected_url=original_url,
                )
            except Exception as exc:
                error.setText(str(exc))
                error.show()
                reload_url.setVisible(bool(role and original_url != self.backend.desk.mapping().get(role, "")))
                return
            dialog.accept()

        reload_url.clicked.connect(use_current)
        buttons.accepted.connect(save)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            self.backend.status_message.emit("Configurarea agentului a fost salvată.")
            self.refresh()
        dialog.deleteLater()
