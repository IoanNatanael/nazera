"""Settings Page (Stage 1 Overhaul) — 4 clear sections with synchronized primary executor control."""

from __future__ import annotations

import re
from typing import Any

from PySide6.QtCore import QEvent, Qt, Signal, QTimer
from PySide6.QtWidgets import (
    QBoxLayout,
    QCheckBox,
    QComboBox,
    QFileDialog,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QMenu,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSpinBox,
    QTabWidget,
    QSplitter,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from nexus_orchestrator import DEFAULT_NEMOTRON_MODEL, VALID_SANDBOXES, find_codex
from nexus_ui.backend import BROWSER_MODES
from nexus_ui.ops_helpers import (
    EXECUTOR_PRESETS,
    SANDBOX_OPTIONS,
    plan_protected_settings,
    apply_executor_preset,
    sandbox_label_for,
)
from nexus_ui.team_page import TeamPage
from nexus_ui.quota_display import quota_details
from nexus_ui.quota_widget import QuotaPanel
from nexus_ui.theme import (
    ACCENT_MINT,
    BG_SIDEBAR,
    BORDER_SUBTLE,
    TEXT_MUTED,
    TEXT_PRIMARY,
    TEXT_SECONDARY,
    svg_icon,
)


class SettingsPage(QWidget):
    """Simplified 4-section Settings view preserving all NEXUS SQLite keys."""

    reset_layout_requested = Signal()

    CATEGORIES = (
        "Creier & Executanți",
        "Echipa AI & Browser",
        "Workspace & Permisiuni",
        "Avansat & Sistem",
    )

    def __init__(self, backend: Any, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.backend = backend
        self._models: list[str] = []
        self._on_models(getattr(backend, "_cached_models", None) or [])

        root = QHBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)

        splitter = QSplitter(Qt.Orientation.Horizontal)
        root.addWidget(splitter)

        self.cat_list = QListWidget()
        self.cat_list.setObjectName("SettingsCategoryList")
        self.cat_list.setAccessibleName("Categorii setări")
        self.cat_list.setStyleSheet(f"QListWidget#SettingsCategoryList:focus {{ border: 1px solid {ACCENT_MINT}; }}")
        self.cat_list.setMaximumWidth(230)
        self.cat_list.setMinimumWidth(170)
        for c in self.CATEGORIES:
            self.cat_list.addItem(c)
        self.cat_list.currentRowChanged.connect(self._on_cat_changed)
        splitter.addWidget(self.cat_list)

        right = QWidget()
        r_lay = QVBoxLayout(right)
        r_lay.setContentsMargins(20, 14, 20, 14)
        r_lay.setSpacing(10)

        self.stack = QStackedWidget()
        self._build_pages()
        r_lay.addWidget(self.stack, 1)

        save_row = QHBoxLayout()
        save_row.addStretch(1)
        self.save_lbl = QLabel("")
        self.save_lbl.setWordWrap(True)
        self.save_lbl.setStyleSheet(f"color: {ACCENT_MINT}; font-size: 12px; font-weight: 600;")
        save_row.addWidget(self.save_lbl)
        btn_save = QPushButton("Salvează setările")
        btn_save.setObjectName("PrimaryBtn")
        btn_save.setStyleSheet(f"QPushButton#PrimaryBtn:focus {{ border: 2px solid {TEXT_PRIMARY}; }}")
        btn_save.clicked.connect(self.save_all)
        save_row.addWidget(btn_save)
        r_lay.addLayout(save_row)

        splitter.addWidget(right)
        splitter.setSizes([205, 760])

        self._protected_widgets = {
            "codex_workspace": (self.ws_edit, lambda w: w.text().strip()),
            "nemotron_data_transfer_approved": (self.nemotron_data_transfer_chk, lambda w: "1" if w.isChecked() else "0"),
            "nemotron_free_only_confirmed": (self.nemotron_free_only_chk, lambda w: "1" if w.isChecked() else "0"),
            "aml_enabled": (self.aml_enabled_chk, lambda w: "1" if w.isChecked() else "0"),
            "nexus_dialog_mode": (self.dialog_mode_combo, lambda w: w.currentData()),
            "auto_sync_coordinator": (self.coord_sync_chk, lambda w: "1" if w.isChecked() else "0"),
            "opencode_text_fallback": (self.opencode_text, lambda w: "1" if w.isChecked() else "0"),
            "ollama_fallback": (self.reserve_combo, lambda w: self._reserve_value("ollama_fallback")),
            "secondary_provider": (self.reserve_combo, lambda w: self._reserve_value("secondary_provider")),
            "local_fallback_night_off": (self.reserve_combo, lambda w: self._reserve_value("local_fallback_night_off")),
        }
        self._protected_initial = {k: read(w) for k, (w, read) in self._protected_widgets.items()}
        self._protected_store = {k: self.backend.store.get_setting(k) for k in self._protected_widgets}
        self.aml_enabled_chk.toggled.connect(self._refresh_roles)
        self._refresh_roles()
        self.cat_list.setCurrentRow(0)
        self.backend.models_updated.connect(self._on_models)
        if hasattr(self.backend, "aml_state_changed"):
            self.backend.aml_state_changed.connect(self._sync_executor_from_store)

    def _on_cat_changed(self, row: int) -> None:
        if 0 <= row < self.stack.count():
            self.stack.setCurrentIndex(row)

    def _on_models(self, models: list[dict[str, Any]]) -> None:
        self._models = [m["name"] for m in models if m.get("name")]

    def _sync_executor_from_store(self) -> None:
        if getattr(self.backend, "_closed", False):
            return
        if getattr(self, "_executor_dirty", False):
            return
        pair = (self.backend.primary_provider(), self.backend.codex_mode())
        cur = next((k for k, _, pp, cm in EXECUTOR_PRESETS if (pp, cm) == pair), "keep_existing")
        idx = self.executor_preset_combo.findData(cur)
        if idx >= 0 and idx != self.executor_preset_combo.currentIndex():
            self.executor_preset_combo.blockSignals(True)
            self.executor_preset_combo.setCurrentIndex(idx)
            self.executor_preset_combo.blockSignals(False)
        self._executor_original = (self.backend.primary_provider(), self.backend.codex_mode())
        self.primary_provider_combo.setCurrentText(self._executor_original[0])
        self._codex_mode_key = self._executor_original[1]
        self._executor_dirty = False
        self._refresh_roles()

    def _make_scroll_page(self, title: str, subtitle: str = "", *, width: int = 860) -> tuple[QScrollArea, QVBoxLayout]:
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setStyleSheet("QScrollArea { background: transparent; border: none; }")

        container = QWidget()
        outer = QVBoxLayout(container)
        outer.setContentsMargins(0, 0, 10, 12)
        outer.setSpacing(14)

        wrap = QWidget()
        wrap.setMaximumWidth(width)
        lay = QVBoxLayout(wrap)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(16)

        hdr = QLabel(title)
        hdr.setWordWrap(True)
        hdr.setStyleSheet(f"color: {TEXT_PRIMARY}; font-size: 22px; font-weight: 600;")
        if title:
            lay.addWidget(hdr)
        if subtitle:
            sub = QLabel(subtitle)
            sub.setWordWrap(True)
            sub.setStyleSheet(f"color: {TEXT_MUTED}; font-size: 12px;")
            lay.addWidget(sub)

        outer.addWidget(wrap)
        outer.addStretch(1)
        scroll.setWidget(container)
        return scroll, lay

    def _make_group_card(self, title: str) -> tuple[QFrame, QFormLayout]:
        return self._executor_card(title)

    @staticmethod
    def _executor_card(title: str) -> tuple[QFrame, QFormLayout]:
        card = QFrame()
        card.setObjectName("SettingsSection")
        card.setStyleSheet(
            f"QFrame#SettingsSection {{ background: transparent; border: none; border-top: 1px solid {BORDER_SUBTLE}; }}"
            "QCheckBox { background: transparent; }"
            f"QComboBox, QLineEdit, QSpinBox, QPushButton#ModelPicker {{ background: {BG_SIDEBAR};"
            f"border: 1px solid {BORDER_SUBTLE}; border-radius: 6px; padding: 5px 8px; min-height: 19px; }}"
            f"QComboBox:focus, QLineEdit:focus, QSpinBox:focus, QPushButton#ModelPicker:focus, QPushButton#ModelPicker:hover {{ border-color: {ACCENT_MINT}; }}"
            "QPushButton#ModelPicker { text-align: left; }"
        )
        layout = QVBoxLayout(card)
        layout.setContentsMargins(0, 14, 0, 6)
        layout.setSpacing(10)
        label = QLabel(title)
        label.setWordWrap(True)
        label.setStyleSheet(f"color: {TEXT_PRIMARY}; font-size: 15px; font-weight: 600;")
        layout.addWidget(label)
        form = QFormLayout()
        form.setRowWrapPolicy(QFormLayout.RowWrapPolicy.WrapLongRows)
        form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow)
        form.setSpacing(10)
        layout.addLayout(form)
        return card, form

    @staticmethod
    def _hint(text: str = "") -> QLabel:
        label = QLabel(text)
        label.setTextFormat(Qt.TextFormat.PlainText)
        label.setWordWrap(True)
        label.setStyleSheet(f"color: {TEXT_SECONDARY}; font-size: 12px;")
        return label

    def _model_picker(self, model: str, purpose: str) -> QPushButton:
        button = QPushButton(model)
        button.setObjectName("ModelPicker")
        button.setIcon(svg_icon("chevron-down", ACCENT_MINT, 15))
        button.setToolTip(purpose)
        button.setAccessibleName(purpose)
        button.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
        button.clicked.connect(lambda: self._pick_model(button))
        return button

    def eventFilter(self, watched, event):
        if watched is getattr(self, "_exec_viewport", None) and event.type() == QEvent.Type.Resize:
            direction = QBoxLayout.Direction.LeftToRight if event.size().width() >= 930 else QBoxLayout.Direction.TopToBottom
            if direction != self._exec_pair.direction():
                self._exec_pair.setDirection(direction)
                self._exec_pair.setStretch(0, 1 if direction == QBoxLayout.Direction.LeftToRight else 0)
                self._exec_pair.setStretch(1, 1 if direction == QBoxLayout.Direction.LeftToRight else 0)
        return super().eventFilter(watched, event)

    def _reserve_value(self, key: str) -> str:
        # Legacy installations may have only one of the two transfer flags
        # switched off. Saving an unrelated preference must preserve both.
        choice = self.reserve_combo.currentData()
        if choice == self._reserve_original or (choice == "off" and key == "local_fallback_night_off"):
            return self._reserve_stored[key]
        return {
            "ollama_fallback": "0" if choice == "off" else "1",
            "secondary_provider": "dezactivat" if choice == "off" else "ollama",
            "local_fallback_night_off": "0" if choice == "always" else "1",
        }[key]

    def _refresh_roles(self, *_args: Any) -> None:
        mode = self.dialog_mode_combo.currentData()
        if not self.coord_sync_chk.isChecked():
            advice = "Sincronizarea automată este oprită. Poți contacta Coordonatorul din Brain."
        elif mode == "off":
            advice = "NEXUS nu inițiază consultări noi. Sincronizarea obișnuită a misiunilor rămâne activă."
        elif mode == "rules" or not self.aml_enabled_chk.isChecked():
            advice = "Cu Autopilot activ, NEXUS consultă Coordonatorul pe baza regulilor."
            if mode == "local":
                advice += " Activează AML în Avansat & Sistem pentru analiza locală."
        else:
            advice = ("Cu Autopilot activ, NEXUS răspunde la întrebări, semnalează blocaje și propune executanți. "
                      "Dacă Ornith este indisponibil, NEXUS folosește regulile.")
        self.dialog_hint.setText(advice)
        preset = self.executor_preset_combo.currentData()
        provider = "Codex" if self.primary_provider_combo.currentText() == "codex" else "Ollama"
        role = {"primary": "principal", "secondary": "secundar", "disabled": "dezactivat"}.get(self._codex_mode_key, "necunoscut")
        codex_first = preset == "codex" or (preset == "keep_existing" and provider == "Codex" and self._codex_mode_key == "primary")
        self.opencode_text.setEnabled(codex_first)
        route = ["Codex CLI"]
        if self.opencode_text.isChecked():
            route.append("OpenCode (Gemini)")
        if self.reserve_combo.currentData() != "off":
            route.append("Ornith 9B" + (" (07:00–22:00)" if self.reserve_combo.currentData() == "day" else ""))
        self.aml_route_hint.setText(
            "Ornith 9B · llama.cpp CUDA (Q4-128) · rezervă Ollama."
            if self.aml_enabled_chk.isChecked() else "Diagnosticul AML este oprit.")
        if codex_first:
            self.exec_hint.setText("Ordinea pentru misiuni locale eligibile\n" + " → ".join(route))
            return
        self.exec_hint.setText({
            "ollama": "Ollama este executantul principal. Codex rămâne disponibil ca executant secundar.",
            "ollama_only": "Ollama execută local. Codex este dezactivat.",
        }.get(preset, f"Configurație existentă cu {provider} ca furnizor principal și Codex {role}. Alege o opțiune pentru a sincroniza rolurile."))

    def open_executors_section(self) -> None:
        self.cat_list.setCurrentRow(0)
        self.executor_tabs.setCurrentIndex(0)

    def open_team_section(self) -> None:
        self.cat_list.setCurrentRow(1)

    def open_workspace_section(self) -> None:
        self.cat_list.setCurrentRow(2)

    def open_system_section(self) -> None:
        self.cat_list.setCurrentRow(3)

    def _build_pages(self) -> None:
        # The model advising NEXUS and the executors running approved work are independent.
        self.executor_tabs = QTabWidget()
        self.executor_tabs.setDocumentMode(True)
        self.executor_tabs.setAccessibleName("Configurare executanți și modele")
        self.executor_tabs.tabBar().setStyleSheet(f"QTabBar::tab:focus {{ border-top: 1px solid {ACCENT_MINT}; }}")
        self.executor_tabs.tabBar().setExpanding(False)
        self.executor_tabs.setUsesScrollButtons(True)
        p_exec, l_exec = self._make_scroll_page(
            "Creier & Executanți",
            "NEXUS propune pașii următori. Coordonatorul decide misiunile, iar NEXUS le distribuie echipei.",
            width=1220,
        )
        self.executor_tabs.addTab(p_exec, "Configurare")
        self._exec_pair = QBoxLayout(QBoxLayout.Direction.TopToBottom)
        self._exec_pair.setSpacing(12)
        l_exec.addLayout(self._exec_pair)
        self._exec_viewport = p_exec.viewport()
        self._exec_viewport.installEventFilter(self)

        brain, form = self._executor_card("NEXUS și Coordonatorul")
        form.setRowWrapPolicy(QFormLayout.RowWrapPolicy.WrapAllRows)
        form.setVerticalSpacing(7)
        self.dialog_mode_combo = QComboBox()
        for key, label in (("local", "Model local și reguli"), ("rules", "Doar reguli"), ("off", "Consultări oprite")):
            self.dialog_mode_combo.addItem(label, key)
        mode_idx = self.dialog_mode_combo.findData(self.backend.store.get_setting("nexus_dialog_mode", "local"))
        self.dialog_mode_combo.setCurrentIndex(mode_idx if mode_idx >= 0 else self.dialog_mode_combo.findData("off"))
        form.addRow("Inițiativa NEXUS", self.dialog_mode_combo)
        form.addRow("Orchestrator permanent", QLabel("Ornith 9B · llama.cpp CUDA · Q4-128"))
        form.addRow(self._hint("NEXUS menține serverul llama.cpp pornit și în standby. Rezerva runtime pentru Ornith este Ollama; Gemma este candidat AML separat. "
                               "Programul rezervei locale se aplică doar misiunilor."))
        self.coord_sync_chk = QCheckBox("Sincronizare automată")
        self.coord_sync_chk.setToolTip("Permite sincronizarea existentă când Autopilot este activ. Un răspuns fără mandat nou nu confirmă finalizarea; folosește Clarifică starea în Diagnostic Live.")
        self.coord_sync_chk.setChecked(self.backend.store.get_setting("auto_sync_coordinator", "1") != "0")
        form.addRow(self.coord_sync_chk)
        self.dialog_hint = self._hint()
        form.addRow(self.dialog_hint)
        self._exec_pair.addWidget(brain)

        c_main, f_main = self._executor_card("Execuția misiunilor locale")
        f_main.setRowWrapPolicy(QFormLayout.RowWrapPolicy.WrapAllRows)
        f_main.setVerticalSpacing(7)
        pair = (self.backend.primary_provider(), self.backend.codex_mode())
        cur_preset = next((k for k, _, pp, cm in EXECUTOR_PRESETS if (pp, cm) == pair), "keep_existing")
        self.executor_preset_combo = QComboBox()
        labels = {"codex": "Codex CLI", "ollama": "Ollama și Codex secundar", "ollama_only": "Doar Ollama"}
        for p_key, p_lbl, _pp, _cm in EXECUTOR_PRESETS:
            self.executor_preset_combo.addItem(labels.get(p_key, p_lbl), p_key)
        self.executor_preset_combo.addItem("Păstrează configurația existentă", "keep_existing")
        idx_p = self.executor_preset_combo.findData(cur_preset)
        if idx_p >= 0:
            self.executor_preset_combo.setCurrentIndex(idx_p)
        self.executor_preset_combo.currentIndexChanged.connect(self._on_executor_preset_changed)
        f_main.addRow("Executant principal", self.executor_preset_combo)
        self.opencode_text = QCheckBox("Autorizez Gemini și confirm proiectul gratuit")
        self.opencode_text.setChecked(self.backend.store.get_setting("opencode_text_fallback", "0") == "1")
        f_main.addRow("Prima rezervă · OpenCode cu Gemini", self.opencode_text)
        f_main.addRow(self._hint(
            "Gemini poate primi textul misiunilor locale eligibile. "
            "Maximum 3 apeluri per transfer. Cotele se configurează în Alternative."))

        self.primary_provider_combo = QComboBox()
        self.primary_provider_combo.addItems(["codex", "ollama"])
        self.primary_provider_combo.setCurrentText(self.backend.primary_provider())
        self.primary_provider_combo.hide()
        self._codex_mode_key = self.backend.codex_mode()
        self._executor_dirty = False
        self._executor_original = (self.backend.primary_provider(), self.backend.codex_mode())

        # One selector expresses the effective policy. Existing values are only
        # written when the operator changes the choice, even for legacy pairs.
        self.reserve_combo = QComboBox()
        self.reserve_combo.addItem("Doar între 07:00 și 22:00", "day")
        self.reserve_combo.addItem("Oricând", "always")
        self.reserve_combo.addItem("Fără rezervă locală", "off")
        self._reserve_stored = {k: self.backend.store.get_setting(k, default) for k, default in (
            ("local_fallback_night_off", "1"), ("secondary_provider", "ollama"), ("ollama_fallback", "1"))}
        reserve = "day" if self._reserve_stored["local_fallback_night_off"] == "1" else "always"
        if self._reserve_stored["secondary_provider"] != "ollama" or self._reserve_stored["ollama_fallback"] != "1":
            reserve = "off"
        self._reserve_original = reserve
        self.reserve_combo.setCurrentIndex(self.reserve_combo.findData(reserve))
        f_main.addRow("Ultima rezervă · Ornith 9B", self.reserve_combo)
        self.exec_hint = self._hint()
        f_main.addRow(self.exec_hint)
        f_main.addRow(self._hint("Coordonatorul poate alege un alt executant autorizat pentru o misiune."))
        self._exec_pair.addWidget(c_main)
        self.dialog_mode_combo.currentIndexChanged.connect(self._refresh_roles)
        self.coord_sync_chk.toggled.connect(self._refresh_roles)
        self.executor_preset_combo.currentIndexChanged.connect(self._refresh_roles)
        self.opencode_text.toggled.connect(self._refresh_roles)
        self.reserve_combo.currentIndexChanged.connect(self._refresh_roles)

        try:
            codex_exe = find_codex()
        except (OSError, ValueError):
            codex_exe = None
        nemo_rt = self.backend.nemotron_runtime_status() if hasattr(self.backend, "nemotron_runtime_status") else {}
        status_card = QFrame()
        status_card.setObjectName("ExecutorStatus")
        status_card.setStyleSheet(f"QFrame#ExecutorStatus {{ background: transparent; border-top: 1px solid {BORDER_SUBTLE}; }}")
        sl = QHBoxLayout(status_card)
        sl.setContentsMargins(0, 8, 0, 8)
        nemo_state = "conectat" if nemo_rt.get("connected") else ("configurat" if nemo_rt.get("configured") else "neconfigurat")
        from nexus_opencode import LAB
        opencode_state = "detectat" if (LAB / "opencode").is_file() else "lipsește executabilul izolat"
        self.exec_status_lbl = self._hint(f"Codex CLI {'detectat' if codex_exe else 'nedetectat'}   ·   OpenCode {opencode_state}   ·   Nemotron {nemo_state}")
        sl.addWidget(self.exec_status_lbl, 1)
        btn_reset_cx = QPushButton("Reset blocaj Codex")
        btn_reset_cx.setObjectName("GhostBtn")
        btn_reset_cx.clicked.connect(self.backend.reset_codex_block)
        sl.addWidget(btn_reset_cx)
        l_exec.addWidget(status_card)

        p_models, l_models = self._make_scroll_page("Codex", "Model și nivel de raționament pentru misiunile Codex.")
        self.executor_tabs.addTab(p_models, "Codex")
        c_mod, f_mod = self._executor_card("Codex CLI")
        quota_panel = QuotaPanel()
        f_mod.addRow(quota_panel)
        def refresh_quota():
            ap = getattr(self.backend, 'autopilot', None)
            quota_panel.set_rows(quota_details(getattr(ap, 'quota', None)))
        refresh_quota()
        timer = QTimer(quota_panel)
        timer.timeout.connect(refresh_quota)
        timer.start(1000)
        self.codex_mission_model_combo = QComboBox()
        self.codex_mission_model_combo.setEditable(True)
        self.codex_mission_model_combo.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)
        codex_model = self.backend.store.get_setting("codex_model", "default")
        codex_chat_model = self.backend.store.get_setting("codex_chat_model", "gpt-6-sol")
        for model in dict.fromkeys(("default", codex_chat_model, codex_model)):
            self.codex_mission_model_combo.addItem(model)
        self.codex_mission_model_combo.setCurrentText(codex_model)
        f_mod.addRow("Model pentru misiuni", self.codex_mission_model_combo)

        self.codex_mission_reasoning_combo = QComboBox()
        self.codex_mission_reasoning_combo.addItems(["default", "low", "medium", "high", "xhigh", "max"])
        self.codex_mission_reasoning_combo.setCurrentText(self.backend.store.get_setting("codex_reasoning", "default"))
        f_mod.addRow("Nivel de raționament", self.codex_mission_reasoning_combo)
        f_mod.addRow(self._hint("Coordonatorul poate alege modelul și nivelul de raționament pentru fiecare misiune."))
        f_mod.addRow(self._hint(f"Executabil Codex CLI · {codex_exe or 'Nedetectat'}"))
        l_models.addWidget(c_mod)

        p_local, l_local = self._make_scroll_page("AI Local", "Modelele locale și rolurile lor. Starea de calificare nu este o confirmare a disponibilității curente.")
        self.executor_tabs.addTab(p_local, "AI Local")
        local_info, local_form = self._executor_card("Orchestrare locală")
        local_form.addRow("Ornith 9B · llama.cpp CUDA · Q4-128", self._hint("Coordonează NEXUS și analizează local diagnosticul AML. "
                                                       "Poate prelua și misiuni eligibile după Codex și OpenCode."))
        l_local.addWidget(local_info)
        chat_card, chat_form = self._executor_card("Conversații")
        self.chat_model_btn = self._model_picker(self.backend.chat_model(), "Alege modelul de chat local")
        chat_form.addRow("Chat local", self.chat_model_btn)
        chat_form.addRow(self._hint("Modelul de chat se alege separat de orchestrator și de executanții misiunilor."))
        l_local.addWidget(chat_card)

        p_candidates, l_candidates = self._make_scroll_page(
            "OpenCode & API", "Candidați și furnizori externi. Verificarea disponibilității nu acordă aprobări.")
        self.executor_tabs.addTab(p_candidates, "Alternative")
        self.executor_tabs.setTabToolTip(3, "OpenCode, Gemini și NVIDIA · calificare și aprobări")
        self._alternatives_scroll = p_candidates
        c_nemo, f_nemo = self._executor_card("Execuție prin NVIDIA")
        self.nemotron_model_edit = QLineEdit(self.backend.store.get_setting("nemotron_model", DEFAULT_NEMOTRON_MODEL))
        self.nemotron_model_edit.setMaxLength(160)
        f_nemo.addRow("Model", self.nemotron_model_edit)

        self.nemotron_reasoning_combo = QComboBox()
        self.nemotron_reasoning_combo.addItems(["default", "low", "medium", "high", "xhigh", "max"])
        self.nemotron_reasoning_combo.setCurrentText(self.backend.store.get_setting("nemotron_reasoning", "default"))
        f_nemo.addRow("Nivel de raționament", self.nemotron_reasoning_combo)

        self.nemotron_timeout_spin = QSpinBox()
        self.nemotron_timeout_spin.setRange(60, 28800)
        self.nemotron_timeout_spin.setSingleStep(300)
        self.nemotron_timeout_spin.setSuffix(" s")
        self.nemotron_timeout_spin.setValue(self._bounded_setting_int("nemotron_timeout_seconds", 3600, 60, 28800))
        f_nemo.addRow("Durată maximă", self.nemotron_timeout_spin)

        approval_card, approval = self._executor_card("Aprobări pentru Nemotron")
        self.nemotron_data_transfer_chk = QCheckBox("Autorizez transferul la NVIDIA")
        self.nemotron_data_transfer_chk.setChecked(self.backend.store.get_setting("nemotron_data_transfer_approved", "0") == "1")
        approval.addRow(self.nemotron_data_transfer_chk)
        approval.addRow(self._hint("Aprobarea permite transmiterea conținutului misiunilor către NVIDIA."))

        self.nemotron_free_only_chk = QCheckBox("Confirm FREE_ONLY la NVIDIA")
        self.nemotron_free_only_chk.setChecked(self.backend.store.get_setting("nemotron_free_only_confirmed", "0") == "1")
        approval.addRow(self.nemotron_free_only_chk)
        approval.addRow(self._hint("Confirmă politica de cost pentru contul NVIDIA configurat. Nemotron necesită ambele aprobări."))
        l_candidates.addWidget(self._hint("Autorizează OpenCode în Configurare → Prima rezervă. Aici poți verifica instalarea și modifica limitele Gemini."))
        from aml.provider_qualification import candidate_inventory
        candidate_status = QLabel("Apasă Verifică local pentru a detecta OpenCode și cheia Gemini din mediu.")
        candidate_status.setWordWrap(True)
        l_candidates.addWidget(candidate_status)
        qualification_status = self._hint("OpenCode · verifică rezultatele locale ale probelor izolate.")
        l_candidates.addWidget(qualification_status)
        def refresh_candidates():
            inventory = candidate_inventory()
            try:
                from nexus_opencode import qualification_summary
                qualification_status.setText(qualification_summary())
            except (OSError, ValueError, KeyError, TypeError, ImportError):
                qualification_status.setText("Rezultatele OpenCode nu sunt disponibile local.")
            from aml.provider_budget import ProbeBudget, default_budget_path
            try:
                budget_state = ProbeBudget(default_budget_path()).status()
            except (OSError, ValueError):
                budget_state = {"status": "BUDGET_UNAVAILABLE"}
            budget_labels = {"BUDGET_REQUIRED": "neautorizat", "BUDGET_AVAILABLE": "disponibil",
                             "BUDGET_EXPIRED": "expirat", "BUDGET_EXHAUSTED": "epuizat",
                             "BUDGET_UNAVAILABLE": "indisponibil"}
            budget_label = budget_labels.get(budget_state["status"], "necunoscut")
            budget_remaining = budget_state.get("remaining_local")
            budget_summary = (f" · {budget_remaining} apeluri locale rămase în lot" if budget_remaining is not None else "")
            opencode = inventory.get("opencode_detected")
            gemini = inventory.get("gemini_key_present")
            opencode_label = "detectat" if opencode is True else "nedetectat" if opencode is False else "necunoscut"
            gemini_label = "prezentă" if gemini is True else "absentă" if gemini is False else "necunoscută"
            candidate_status.setText(
                f"OpenCode: {opencode_label} · "
                f"Cheie Gemini în mediu: {gemini_label}\n"
                "Acces API, tarif și calificare: neverificate. Rutarea operațională rămâne neschimbată.\n"
                f"Buget local de probe: {budget_label}{budget_summary}. Nu reprezintă cota Google.")
        check_candidates = QPushButton("Verifică local")
        check_candidates.setObjectName("GhostBtn")
        check_candidates.clicked.connect(refresh_candidates)
        l_candidates.addWidget(check_candidates)
        from aml.provider_budget import limits, PROBE_NAMES, usage, default_budget_path
        import sqlite3
        import time
        self.gemini_limits = {}
        try:
            policy = limits()
            l_candidates.addWidget(self._hint(
                "OpenCode · model implicit: Hydrogen → Flash → Flash Lite la epuizarea cotei zilnice. "
                "Contor local NEXUS, resetat la miezul nopții în California. 0 RPD dezactivează modelul."))
            grid = QFormLayout()
            counters = {}
            for ident, name in [*PROBE_NAMES.items(), ('antigravity', 'Antigravity')]:
                limit = policy['gemini'][name]
                row = QHBoxLayout()
                counter = QLabel()
                counters[ident] = counter
                field = QSpinBox()
                field.setRange(0, 1000000)
                field.setValue(limit['rpd'])
                field.setSuffix(" RPD")
                self.gemini_limits[name] = (field, limit)
                row.addWidget(counter)
                row.addWidget(field)
                row.addWidget(QLabel(f"{limit['rpm']} RPM · {limit['tpm']} TPM"))
                grid.addRow(name, row)
            l_candidates.addLayout(grid)
            def refresh_usage():
                try:
                    totals, exhausted = usage(default_budget_path(), time.time())
                except (sqlite3.Error, OSError, RuntimeError):
                    totals, exhausted = None, set()
                for ident, label in counters.items():
                    if ident == 'antigravity':
                        label.setText("Agent separat")
                    elif ident in exhausted:
                        label.setText("Cotă zilnică epuizată la Google")
                    else:
                        label.setText("Indisponibil" if totals is None else f"{totals.get(ident, 0)} folosite azi")
            refresh_usage()
            quota_timer = QTimer(counter)
            quota_timer.timeout.connect(refresh_usage)
            quota_timer.start(10000)
            l_candidates.addWidget(self._hint("Antigravity · cotă de referință. Agentul găzduit de Google necesită o integrare separată."))
        except (OSError,ValueError,KeyError,TypeError):
            l_candidates.addWidget(self._hint("Configurație de cote invalidă. Verifică provider_limits.json."))
        l_candidates.addWidget(c_nemo)
        l_candidates.addWidget(approval_card)
        self.stack.addWidget(self.executor_tabs)

        # 1: Echipa AI & Browser
        # The team table must not impose its minimum width on the other tabs.
        self.team_container = QScrollArea()
        self.team_container.setFrameShape(QFrame.Shape.NoFrame)
        self.team_container.setWidgetResizable(True)
        team_contents = QWidget()
        self.team_container.setWidget(team_contents)
        tc_lay = QVBoxLayout(team_contents)
        tc_lay.setContentsMargins(0, 0, 0, 0)
        tc_lay.setSpacing(10)

        b_card = QFrame()
        b_card.setObjectName("BrowserSettingsRow")
        b_card.setStyleSheet(
            f"QFrame#BrowserSettingsRow {{ background: transparent; border-bottom: 1px solid {BORDER_SUBTLE}; }}"
        )
        bh = QHBoxLayout(b_card)
        bh.setContentsMargins(0, 8, 0, 8)
        bh.setSpacing(10)
        b_lbl = QLabel("Mod browser:")
        b_lbl.setStyleSheet(f"color: {TEXT_SECONDARY}; font-size: 12px; font-weight: 600; background: transparent; border: none;")
        bh.addWidget(b_lbl)
        self.browser_btn = QPushButton(self.backend.browser_mode())
        self.browser_btn.clicked.connect(self._pick_browser_mode)
        bh.addWidget(self.browser_btn)
        bh.addStretch(1)
        port_lbl = QLabel(f"Local Bridge: 127.0.0.1:{self.backend.port}")
        port_lbl.setStyleSheet(f"color: {TEXT_MUTED}; font-size: 11.5px; background: transparent; border: none;")
        bh.addWidget(port_lbl)
        tc_lay.addWidget(b_card)

        self.team_page = TeamPage(self.backend)
        tc_lay.addWidget(self.team_page, 1)
        self.stack.addWidget(self.team_container)

        # 2: Workspace & Permisiuni
        p_ws, l_ws = self._make_scroll_page(
            "Workspace & Permisiuni",
            "Definește directorul proiectului și nivelul de acces pe PC pentru executantul local.",
        )

        c_ws, f_ws = self._make_group_card("Director de lucru")
        ws_row = QHBoxLayout()
        self.ws_edit = QLineEdit(self.backend.workspace())
        btn_ws = QPushButton("Alege folder…")
        btn_ws.clicked.connect(self._browse_workspace)
        ws_row.addWidget(self.ws_edit, 1)
        ws_row.addWidget(btn_ws)
        f_ws.addRow("Workspace proiect:", ws_row)
        l_ws.addWidget(c_ws)

        c_perm, f_perm = self._make_group_card("Nivel de acces PC (Sandbox)")
        self.sandbox_combo = QComboBox()
        cur_sb = self.backend.sandbox()
        for sb_code, sb_lbl in SANDBOX_OPTIONS:
            if sb_code in VALID_SANDBOXES:
                self.sandbox_combo.addItem(sb_lbl, sb_code)
        sb_idx = self.sandbox_combo.findData(cur_sb)
        if sb_idx >= 0:
            self.sandbox_combo.setCurrentIndex(sb_idx)
        self.sandbox_combo.currentIndexChanged.connect(self._on_sandbox_changed)
        f_perm.addRow("Permisiuni executant local:", self.sandbox_combo)

        self.sandbox_btn = QPushButton(cur_sb)
        self.sandbox_btn.hide()
        self._sandbox_dirty = False
        self._sandbox_original = self.backend.sandbox()

        pol_lbl = QLabel("Politică Coordinator First: Activă — agenții secundari nu pot distribui direct sarcini.")
        pol_lbl.setWordWrap(True)
        pol_lbl.setStyleSheet(f"color: {TEXT_MUTED}; font-size: 11.5px; background: transparent; border: none;")
        f_perm.addRow("", pol_lbl)
        l_ws.addWidget(c_perm)

        self.stack.addWidget(p_ws)

        # 3: Avansat & Sistem
        p_sys, l_sys = self._make_scroll_page(
            "Avansat & Sistem",
            "Configurează diagnosticul AML, resursele pentru misiunile locale și interfața.",
        )

        c_lim, f_lim = self._make_group_card("Misiuni cu modele locale")
        f_lim.addRow(self._hint("Ornith Q4-128 folosește cel mult 16.384 de tokeni de context. "
                                 "Cotele Gemini se găsesc în Creier & Executanți → Alternative."))
        self.mission_step_cap_spin = QSpinBox()
        self.mission_step_cap_spin.setRange(15, 200)
        self.mission_step_cap_spin.setSingleStep(5)
        self.mission_step_cap_spin.setValue(self._bounded_setting_int("ollama_mission_max_steps", 200, 15, 200))
        f_lim.addRow("Pași maximi pe misiune", self.mission_step_cap_spin)

        self.mission_timeout_spin = QSpinBox()
        self.mission_timeout_spin.setRange(60, 28800)
        self.mission_timeout_spin.setSingleStep(60)
        self.mission_timeout_spin.setSuffix(" s")
        self.mission_timeout_spin.setValue(self._bounded_setting_int("ollama_mission_timeout_seconds", 3600, 60, 28800))
        f_lim.addRow("Durată maximă", self.mission_timeout_spin)

        self.mission_context_spin = QSpinBox()
        self.mission_context_spin.setRange(4096, 65536)
        self.mission_context_spin.setSingleStep(4096)
        self.mission_context_spin.setSuffix(" tokeni")
        self.mission_context_spin.setValue(self._bounded_setting_int("ollama_mission_context_cap", 65536, 4096, 65536))
        f_lim.addRow("Context maxim", self.mission_context_spin)

        c_aml, f_aml = self._make_group_card("Diagnostic și supraveghere AML")
        self.aml_enabled_chk = QCheckBox("Activează AML")
        self.aml_enabled_chk.setChecked(
            self.backend.aml_enabled() if hasattr(self.backend, "aml_enabled") else (self.backend.store.get_setting("aml_enabled", "1") == "1")
        )
        f_aml.addRow("", self.aml_enabled_chk)

        self.aml_route_hint = self._hint()
        f_aml.addRow(self.aml_route_hint)
        l_sys.addWidget(c_aml)

        proposals, proposal_form = self._make_group_card("Modele locale propuse de AML")
        proposal_form.addRow(self._hint(
            "Dacă verificarea unei misiuni locale eșuează, AML poate propune un alt model pentru preluare. "
            "Aceste propuneri nu schimbă ordinea automată a executanților."))

        alt_default = self.backend.aml_alternative_model() if hasattr(self.backend, "aml_alternative_model") else "qwen3.5:4b"
        self.aml_alt_btn = self._model_picker(alt_default, "Model local pentru propuneri de preluare")
        proposal_form.addRow("Model alternativ", self.aml_alt_btn)

        spec_default = self.backend.aml_specialist_model() if hasattr(self.backend, "aml_specialist_model") else "ministral-3:8b"
        self.aml_spec_btn = self._model_picker(spec_default, "Model local pentru recuperare specializată")
        proposal_form.addRow("Model specialist", self.aml_spec_btn)
        l_sys.addWidget(proposals)
        l_sys.addWidget(c_lim)

        c_ui, f_ui = self._make_group_card("Interfață & Date locale")
        self.agent_bar_auto_chk = QCheckBox("Extinde automat bara dinamică a agenților la activitate nouă")
        self.agent_bar_auto_chk.setChecked(self.backend.store.get_setting("agent_bar_auto_expand", "1") == "1")
        f_ui.addRow("", self.agent_bar_auto_chk)

        self.reduced_motion_chk = QCheckBox("Redu animațiile din Neural Flow")
        self.reduced_motion_chk.setChecked(self.backend.store.get_setting("reduced_motion", "0") == "1")
        f_ui.addRow("", self.reduced_motion_chk)

        btn_reset_lay = QPushButton("Resetează aranjarea ferestrei")
        btn_reset_lay.clicked.connect(self.reset_layout_requested.emit)
        f_ui.addRow("Fereastră", btn_reset_lay)

        f_ui.addRow("Date orchestrator:", QLabel(str(getattr(self.backend.store, "root", "orchestrator-data"))))
        f_ui.addRow("Date handoff:", QLabel(str(getattr(self.backend.desk, "root", "handoff-data"))))
        if hasattr(self.backend, "aml"):
            f_ui.addRow("Date AML:", QLabel(str(self.backend.aml.aml_store.aml_root)))

        l_sys.addWidget(c_ui)

        self.stack.addWidget(p_sys)

    def _on_executor_preset_changed(self, *_args: Any) -> None:
        preset_key = str(self.executor_preset_combo.currentData() or "keep_existing")
        if preset_key == "keep_existing":
            pp, cm = self.backend.primary_provider(), self.backend.codex_mode()
            self.primary_provider_combo.setCurrentText(pp)
            self._codex_mode_key = cm
            self._executor_dirty = False
            return
        pp, cm = apply_executor_preset(preset_key)
        self.primary_provider_combo.setCurrentText(pp)
        self._codex_mode_key = cm
        self._executor_dirty = True

    def _on_sandbox_changed(self, *_args: Any) -> None:
        code = str(self.sandbox_combo.currentData() or "workspace-write")
        self.sandbox_btn.setText(code)
        self._sandbox_dirty = True

    def _pick_model(self, btn: QPushButton) -> None:
        menu = QMenu(self)
        for m in dict.fromkeys([btn.text(), *self._models, self.backend.orchestrator_model()]):
            act = menu.addAction(m)
            act.setCheckable(True)
            act.setChecked(m == btn.text())
            act.triggered.connect(lambda _=False, val=m, b=btn: b.setText(val))
        if hasattr(self.backend, "refresh_models_async"):
            menu.addSeparator()
            menu.addAction("Actualizează lista Ollama").triggered.connect(self.backend.refresh_models_async)
        menu.exec(btn.mapToGlobal(btn.rect().bottomLeft()))
        menu.deleteLater()

    def _bounded_setting_int(self, key: str, default: int, minimum: int, maximum: int) -> int:
        try:
            return max(minimum, min(maximum, int(self.backend.store.get_setting(key, str(default)))))
        except (TypeError, ValueError):
            return default

    def _pick_browser_mode(self) -> None:
        menu = QMenu(self)
        for m in BROWSER_MODES:
            act = menu.addAction(m)
            act.triggered.connect(lambda _=False, val=m: self.browser_btn.setText(val))
        menu.exec(self.browser_btn.mapToGlobal(self.browser_btn.rect().bottomLeft()))

    def _browse_workspace(self) -> None:
        d = QFileDialog.getExistingDirectory(self, "Selectează Workspace", self.ws_edit.text())
        if d:
            self.ws_edit.setText(d)

    def save_all(self) -> None:
        nemo_model = self.nemotron_model_edit.text().strip()
        if not nemo_model or len(nemo_model) > 160 or not re.fullmatch(r"[A-Za-z0-9._/-]+", nemo_model):
            self.open_executors_section()
            self.executor_tabs.setCurrentIndex(3)
            self.nemotron_model_edit.setFocus()
            self._alternatives_scroll.ensureWidgetVisible(self.nemotron_model_edit)
            self.save_lbl.setText("Identificatorul modelului Nemotron este invalid.")
            return
        codex_model = self.codex_mission_model_combo.currentText().strip()
        if not codex_model or len(codex_model) > 160 or not re.fullmatch(r"[A-Za-z0-9._/-]+", codex_model):
            self.open_executors_section()
            self.executor_tabs.setCurrentIndex(1)
            self.codex_mission_model_combo.setFocus()
            self.save_lbl.setText("Identificatorul modelului Codex pentru misiuni este invalid.")
            return

        with self.backend.store._lock:
            pp, cm = self.backend.primary_provider(), self.backend.codex_mode()
            sb = self.backend.sandbox()
            widget_values = {k: read(w) for k, (w, read) in self._protected_widgets.items()}
            stored_values = {k: self.backend.store.get_setting(k) for k in self._protected_widgets}
            changes = plan_protected_settings(
                (pp, cm), self._executor_original, str(self.executor_preset_combo.currentData()), self._executor_dirty,
                sb, self._sandbox_original, str(self.sandbox_combo.currentData()), self._sandbox_dirty,
                widget_values, self._protected_initial, stored_values, self._protected_store,
            )
            reserve_changed = self.reserve_combo.currentData() != self._reserve_original
            if changes is None or (reserve_changed and any(
                    stored_values[k] != self._protected_store[k] for k in self._reserve_stored)):
                self.save_lbl.setText("Setări schimbate între timp. Redeschide setările înainte de a salva.")
                return
            if "codex_sandbox" in changes and changes["codex_sandbox"] not in VALID_SANDBOXES:
                self.save_lbl.setText("Nivel de acces nevalid.")
                return
            edits = {name: field.value() for name, (field, limit) in self.gemini_limits.items()
                     if field.value() != limit['rpd']}
            if edits:
                from aml.provider_budget import save_rpd
                try:
                    save_rpd(edits)
                except (OSError, ValueError, KeyError, TypeError):
                    self.save_lbl.setText("Nu am putut salva cotele RPD. Verifică provider_limits.json.")
                    return
                for name, value in edits.items():
                    self.gemini_limits[name][1]['rpd'] = value
            # Persist explicit edits as one transaction, without overwriting untouched permission settings.
            if changes:
                with self.backend.store.db:
                    self.backend.store.db.executemany(
                        "INSERT INTO settings(key,value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                        [(key, str(value)) for key, value in changes.items()],
                    )
            pp, cm = self.backend.primary_provider(), self.backend.codex_mode()
            sb = self.backend.sandbox()
        self.backend.store.set_setting("ollama_mission_max_steps", str(self.mission_step_cap_spin.value()))
        self.backend.store.set_setting("ollama_mission_timeout_seconds", str(self.mission_timeout_spin.value()))
        self.backend.store.set_setting("ollama_mission_context_cap", str(self.mission_context_spin.value()))
        self.backend.store.set_setting("chat_model", self.chat_model_btn.text().strip())
        self.backend.store.set_setting("codex_model", codex_model)
        self.backend.store.set_setting("codex_reasoning", self.codex_mission_reasoning_combo.currentText())
        self.backend.store.set_setting("aml_alt_model", self.aml_alt_btn.text().strip())
        self.backend.store.set_setting("aml_specialist_model", self.aml_spec_btn.text().strip())
        self.backend.store.set_setting("nemotron_model", nemo_model)
        self.backend.store.set_setting("nemotron_reasoning", self.nemotron_reasoning_combo.currentText())
        self.backend.store.set_setting("nemotron_timeout_seconds", str(self.nemotron_timeout_spin.value()))
        self.backend.invalidate_nemotron_runtime_status()
        self.backend.store.set_setting("browser_mode", self.browser_btn.text().strip())
        self.backend.store.set_setting("agent_bar_auto_expand", "1" if self.agent_bar_auto_chk.isChecked() else "0")
        self.backend.store.set_setting("reduced_motion", "1" if self.reduced_motion_chk.isChecked() else "0")

        self._reserve_stored = {k: widget_values[k] for k in self._reserve_stored}
        self._reserve_original = self.reserve_combo.currentData()
        self._executor_dirty = self._sandbox_dirty = False
        self._executor_original = (pp, cm)
        self._sandbox_original = sb
        self._protected_initial = {k: read(w) for k, (w, read) in self._protected_widgets.items()}
        self._protected_store = {k: self.backend.store.get_setting(k) for k in self._protected_widgets}
        self._refresh_roles()
        self.save_lbl.setText("Salvat.")
        if hasattr(self.backend, "aml_state_changed"):
            self.backend.aml_state_changed.emit()
        self.backend.status_message.emit(f"Setări salvate (executant: {pp}, acces: {sandbox_label_for(sb).split('(')[0].strip()}).")
