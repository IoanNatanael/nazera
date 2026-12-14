"""Application Shell — MainWindow with Activity Rail, Dual-Sidebar Workspace, Console Drawer, and Responsive Resize."""

from __future__ import annotations

from typing import Any

from PySide6.QtCore import QSettings, Qt
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QMainWindow,
    QPushButton,
    QSizePolicy,
    QSplitter,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from nexus_ui.activity_page import ActivityPage
from nexus_ui.agent_status_bar import DynamicAgentStatusBar
from nexus_ui.agent_workspace import AgentWorkspacePage
from nexus_ui.console_drawer import ConsoleDrawer
from nexus_ui.overview_page import OverviewPage
from nexus_ui.settings_page import SettingsPage
from nexus_ui.telemetry import StatusBar, TelemetryMonitor
from nexus_ui.theme import (
    ACCENT_MINT,
    BG_RAIL,
    BG_SELECTED,
    TEXT_MUTED,
    TEXT_SECONDARY,
    svg_icon,
)
from nexus_ui.topbar import TopBar

NAV_TOP_ITEMS = [
    ("overview", "Centru Operațional", "overview"),
    ("agent", "Agent local", "agent"),
    ("activity", "Brain Interface", "activity"),
]

NAV_ITEMS = [
    *NAV_TOP_ITEMS,
    ("settings", "Setări", "settings"),
]


class RailButton(QPushButton):
    """Compact 50px Activity Rail icon button with subtle active indicator."""

    def __init__(self, icon_name: str, tooltip: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.icon_name = icon_name
        self.setToolTip(tooltip)
        self.setCheckable(True)
        self.setFixedSize(40, 40)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.toggled.connect(self._update_visual)
        self._update_visual(False)

    def _update_visual(self, active: bool) -> None:
        col = ACCENT_MINT if active else TEXT_SECONDARY
        self.setIcon(svg_icon(self.icon_name, col, 19))
        bg = BG_SELECTED if active else "transparent"
        border_left = f"2px solid {ACCENT_MINT}" if active else "2px solid transparent"
        self.setStyleSheet(
            f"QPushButton {{ background-color: {bg}; border: none; border-left: {border_left}; border-radius: 8px; padding: 0px; }}"
            f"QPushButton:hover {{ background-color: #1A2022; }}"
        )


class NexusMainWindow(QMainWindow):
    """NEXUS v0.10.0 — Operations Studio Main Window."""

    def __init__(self, backend: Any, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.backend = backend
        self.setWindowTitle("NEXUS v0.11.0 — Unified Intelligence (RC2 · NICE 1.2)")
        self.setMinimumSize(960, 560)
        self.resize(1280, 780)

        self.telemetry = TelemetryMonitor(self.backend, self)

        central = QWidget()
        self.setCentralWidget(central)
        root_v = QVBoxLayout(central)
        root_v.setContentsMargins(0, 0, 0, 0)
        root_v.setSpacing(0)

        # Global Topbar + Dynamic Agent Status Bar immediately below
        self.topbar = TopBar(self.backend)
        self.topbar.reset_layout_requested.connect(self.reset_layout)
        self.topbar.open_executor_settings_requested.connect(self._open_executor_settings)
        root_v.addWidget(self.topbar)

        self.deferred_notice = QPushButton("⚠ Răspuns tardiv conservat · click pentru inspectare și rezolvare")
        self.deferred_notice.setObjectName("GhostBtn")
        self.deferred_notice.setStyleSheet("color: #E3BA76; font-weight: 600; padding: 4px 12px;")
        self.deferred_notice.clicked.connect(self._open_deferred_review)
        self.deferred_notice.setVisible(False)
        root_v.addWidget(self.deferred_notice)

        self.agent_bar = DynamicAgentStatusBar(self.backend)
        self.topbar.agent_bar_toggled.connect(lambda exp: self.agent_bar.set_expanded(exp, animate=True))
        self.agent_bar.summary_changed.connect(self.topbar.set_agent_bar_summary)
        self.agent_bar.open_diagnostic_requested.connect(self._open_diagnostic_filtered)
        self.agent_bar.open_local_agent_requested.connect(lambda: self.navigate_to("agent"))
        self.agent_bar.configure_agent_requested.connect(self._open_team_settings)
        self.agent_bar.open_mission_requested.connect(self._open_mission_in_missions)
        root_v.addWidget(self.agent_bar)

        # Middle: Activity Rail + (Workspace / Console Splitter)
        mid_h = QHBoxLayout()
        mid_h.setContentsMargins(0, 0, 0, 0)
        mid_h.setSpacing(0)

        self.rail = QFrame()
        self.rail.setObjectName("ActivityRail")
        self.rail.setFixedWidth(50)
        rail_v = QVBoxLayout(self.rail)
        rail_v.setContentsMargins(5, 10, 5, 10)
        rail_v.setSpacing(6)

        self.nav_buttons: dict[str, RailButton] = {}
        for key, label, icon_name in NAV_TOP_ITEMS:
            btn = RailButton(icon_name, label)
            btn.clicked.connect(lambda _chk=False, k=key: self.navigate_to(k))
            rail_v.addWidget(btn)
            self.nav_buttons[key] = btn
        rail_v.addStretch(1)

        # Bottom rail controls: Consolă + Setări
        self.rail_console_btn = RailButton("terminal", "Consolă tehnică")
        self.rail_console_btn.clicked.connect(lambda checked: self.console.set_expanded(checked))
        rail_v.addWidget(self.rail_console_btn)

        btn_settings = RailButton("settings", "Setări")
        btn_settings.clicked.connect(lambda _chk=False: self.navigate_to("settings"))
        rail_v.addWidget(btn_settings)
        self.nav_buttons["settings"] = btn_settings

        mid_h.addWidget(self.rail)

        # Vertical splitter: Pages Stack + Global Console Drawer
        self.main_v_splitter = QSplitter(Qt.Orientation.Vertical)
        self.main_v_splitter.setHandleWidth(10)
        self._console_expanded_height = 220
        self.stack = QStackedWidget()
        self.stack.setMinimumHeight(180)
        self.stack.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Ignored)

        ov_pg = OverviewPage(self.backend)
        ov_pg.open_diagnostic_requested.connect(lambda: self._open_diagnostic_filtered("", ""))
        ov_pg.trace_mission_requested.connect(lambda mid: self._open_diagnostic_filtered("", mid, "neural"))
        ov_pg.explain_error_requested.connect(self._explain_error_in_brain)

        act_pg = ActivityPage(self.backend)
        act_pg.diag_widget.configure_agent_requested.connect(self._open_team_settings)
        act_pg.diag_widget.open_local_agent_requested.connect(lambda: self.navigate_to("agent"))
        act_pg.diag_widget.open_mission_requested.connect(self._open_mission_in_missions)
        if hasattr(act_pg.diag_widget.brain_stream, "open_deferred_requested"):
            act_pg.diag_widget.brain_stream.open_deferred_requested.connect(self._open_deferred_review)
            act_pg.diag_widget.brain_stream.review_report_requested.connect(self._open_deferred_review)

        st_pg = SettingsPage(self.backend)
        st_pg.reset_layout_requested.connect(self.reset_layout)

        self.pages: dict[str, QWidget] = {
            "overview": ov_pg,
            "agent": AgentWorkspacePage(self.backend),
            "activity": act_pg,
            "settings": st_pg,
        }
        for key, _lbl, _ic in NAV_ITEMS:
            self.stack.addWidget(self.pages[key])
        # Backwards-compatible alias for older callers/tests referencing pages['missions']
        self.pages["missions"] = ov_pg

        self.console = ConsoleDrawer(backend=self.backend)
        self.console.toggle_requested.connect(self._on_console_toggled)

        self.main_v_splitter.addWidget(self.stack)
        self.main_v_splitter.addWidget(self.console)
        self.main_v_splitter.handle(1).setCursor(Qt.CursorShape.SplitVCursor)
        self.main_v_splitter.splitterMoved.connect(self._remember_console_height)
        self.main_v_splitter.setChildrenCollapsible(False)
        self.main_v_splitter.setStretchFactor(0, 1)
        self.main_v_splitter.setStretchFactor(1, 0)
        self.main_v_splitter.setSizes([700, 34])

        mid_h.addWidget(self.main_v_splitter, 1)
        root_v.addLayout(mid_h, 1)

        # Global Status Bar
        self.status_bar = StatusBar(self.telemetry)
        root_v.addWidget(self.status_bar)

        # Wire signals
        self.backend.console_event.connect(self.console.append_log)
        self.backend.status_message.connect(self.status_bar.set_message)
        self.backend.missions_changed.connect(self._refresh_deferred_notice)

        self._refresh_deferred_notice()

        self.navigate_to("activity")
        self._restore_layout()

    def _refresh_deferred_notice(self) -> None:
        pending = self.backend.deferred_replies_for_review() if hasattr(self.backend, 'deferred_replies_for_review') else []
        self.deferred_notice.setVisible(bool(pending))

    def _open_diagnostic_filtered(self, agent: str, mission_id: str, perspective: str = "stream") -> None:
        self.navigate_to("activity")
        act_pg: ActivityPage = self.pages["activity"]  # type: ignore[assignment]
        act_pg.show_diagnostic(agent=agent, mission_id=mission_id, perspective=perspective)

    def _open_executor_settings(self) -> None:
        self.navigate_to("settings")
        st_pg: SettingsPage = self.pages["settings"]  # type: ignore[assignment]
        st_pg.open_executors_section()

    def _open_team_settings(self, _agent: str = "") -> None:
        self.navigate_to("settings")
        st_pg: SettingsPage = self.pages["settings"]  # type: ignore[assignment]
        st_pg.open_team_section()

    def _open_deferred_review(self, report_id="") -> None:
        self.navigate_to("overview")
        ov_pg: OverviewPage = self.pages["overview"]  # type: ignore[assignment]
        ov_pg.open_first_deferred_reply(report_id if isinstance(report_id, str) else "")

    def _explain_error_in_brain(self, prompt: str) -> None:
        self.navigate_to("activity")
        act_pg: ActivityPage = self.pages["activity"]  # type: ignore[assignment]
        act_pg.show_diagnostic(perspective="stream")
        if hasattr(act_pg.diag_widget.brain_stream, "submit_diagnostic_prompt"):
            act_pg.diag_widget.brain_stream.submit_diagnostic_prompt(prompt)

    def _open_mission_in_missions(self, mission_id: str) -> None:
        self.navigate_to("overview")
        ov_pg: OverviewPage = self.pages["overview"]  # type: ignore[assignment]
        ov_pg.search_edit.setText(mission_id)
        ov_pg.focus_mission(mission_id)

    def navigate_to(self, key: str) -> None:
        if key == "missions":
            key = "overview"
        if key not in self.pages:
            return
        self.stack.setCurrentWidget(self.pages[key])
        activity = self.pages.get("activity")
        if activity is not None:
            if key == "activity" and activity.mode_stack.currentIndex() == 0:
                activity.diag_widget.start_live()
            else:
                activity.diag_widget.stop_live()
        for k, btn in self.nav_buttons.items():
            active = (k == key)
            btn.blockSignals(True)
            btn.setChecked(active)
            btn._update_visual(active)
            btn.blockSignals(False)

    def _on_console_toggled(self, expanded: bool) -> None:
        self.rail_console_btn.blockSignals(True)
        self.rail_console_btn.setChecked(expanded)
        self.rail_console_btn._update_visual(expanded)
        self.rail_console_btn.blockSignals(False)
        total = max(300, self.main_v_splitter.height())
        if expanded:
            con_h = min(self._console_expanded_height, max(80, int(total * 0.65)))
            self.main_v_splitter.setSizes([total - con_h, con_h])
        else:
            self.main_v_splitter.setSizes([total - 30, 30])

    def _remember_console_height(self, _position: int, _index: int) -> None:
        if self.console.is_expanded():
            sizes = self.main_v_splitter.sizes()
            if len(sizes) == 2 and sizes[1] >= 80:
                self._console_expanded_height = sizes[1]

    def resizeEvent(self, event: Any) -> None:
        super().resizeEvent(event)
        w = self.width()
        ov: OverviewPage = self.pages["overview"]  # type: ignore[assignment]
        ov.set_compact_width(w < 1120)
        # Preserve a usable page area while keeping the console freely resizable.
        if self.console.is_expanded():
            sizes = self.main_v_splitter.sizes()
            if len(sizes) == 2 and sizes[0] < 180:
                total = sum(sizes)
                self.main_v_splitter.setSizes([total - 80, 80])

    def _restore_layout(self) -> None:
        qs = QSettings("NEXUS", "OperationsStudio_v010")
        geom = qs.value("geometry")
        if geom:
            self.restoreGeometry(geom)
        exp = qs.value("agent_bar_expanded")
        if exp is not None:
            self.agent_bar.set_expanded(str(exp).lower() in ("1", "true"), animate=False)

    def reset_layout(self) -> None:
        qs = QSettings("NEXUS", "OperationsStudio_v010")
        qs.clear()
        self.resize(1280, 780)
        self.console.set_expanded(False)
        self.agent_bar.set_expanded(False, animate=False)
        agent_pg: AgentWorkspacePage = self.pages["agent"]  # type: ignore[assignment]
        agent_pg.set_sidebar_visible(True)
        self.status_bar.set_message("Layout resetat la valorile implicite.")

    def closeEvent(self, event: Any) -> None:
        qs = QSettings("NEXUS", "OperationsStudio_v010")
        qs.setValue("geometry", self.saveGeometry())
        qs.setValue("agent_bar_expanded", "1" if self.agent_bar.is_expanded() else "0")
        self.agent_bar.stop()
        act_pg: ActivityPage = self.pages["activity"]  # type: ignore[assignment]
        act_pg.diag_widget.stop_live()
        self.backend.close()
        super().closeEvent(event)
