"""Native Qt Neural Flow — Interactive radial operational map with NEXUS hub, curved Bézier links & contextual inspector."""

from __future__ import annotations

import math
import time
import webbrowser
from typing import Any

from PySide6.QtCore import QPointF, QRectF, QSettings, Qt, QTimer, Signal
from PySide6.QtGui import (
    QBrush,
    QColor,
    QFont,
    QImage,
    QPainter,
    QPainterPath,
    QPainterPathStroker,
    QPen,
    QRadialGradient,
)
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QFileDialog,
    QFrame,
    QGraphicsItem,
    QGraphicsPathItem,
    QGraphicsScene,
    QGraphicsView,
    QHBoxLayout,
    QLabel,
    QMenu,
    QPlainTextEdit,
    QPushButton,
    QSplitter,
    QVBoxLayout,
    QWidget,
)

from nexus_observability import DiagnosticFilters, format_duration_mmss
from nexus_ui.components import PillBadge, format_ts
from nexus_ui.theme import (
    ACCENT_MINT,
    ACCENT_MINT_DARK,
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
COLOR_INACTIVE = "#879591"

# Preferred stable angles (in degrees, -90 = top) so roles maintain familiar positions
_PREFERRED_ANGLES: dict[str, float] = {
    "COORDONATOR": -90.0,
    "WORKER_GPT_I": -28.0,
    "WORKER_GPT_II": 12.0,
    "ARHITECT_II": 35.0,
    "ARHITECT_I": 58.0,
    "OLLAMA_LOCAL": 90.0,
    "CODEX_1": 115.0,
    "CODEX_2": 130.0,
    "NEMOTRON": 145.0,
    "RESPONSE_CAPTURE": 152.0,
    "ARTIFACT_TRANSFER": 175.0,
    "SECURITY": -125.0,
    "BROWSER_BRIDGE": -152.0,
    "DESIGNER": -60.0,
    "AML_ENGINE": -175.0,
    "PERSISTENCE": 72.0,
}

_STATE_ACCENT: dict[str, str] = {
    "READY": ACCENT_MINT,
    "RESULT_READY": ACCENT_MINT,
    "REPORTED": ACCENT_MINT,
    "RUNNING": COLOR_INFO,
    "GENERATING": COLOR_INFO,
    "PROCESSING": COLOR_INFO,
    "WAITING": COLOR_WARN,
    "BLOCKED": COLOR_WARN,
    "STOPPING": COLOR_WARN,
    "FAILED": COLOR_ERR,
    "UNCERTAIN": COLOR_UNCERTAIN,
    "STANDBY": COLOR_INACTIVE,
    "OFFLINE": COLOR_INACTIVE,
    "STOPPED": COLOR_INACTIVE,
    "UNKNOWN": COLOR_INACTIVE,
}

_RO_STATE_LABEL: dict[str, str] = {
    "READY": "Pregătit",
    "RESULT_READY": "Rezultat gata",
    "REPORTED": "Raportat",
    "RUNNING": "Execută",
    "GENERATING": "Generează",
    "PROCESSING": "Procesează",
    "WAITING": "Așteaptă",
    "BLOCKED": "Blocat",
    "FAILED": "Eroare",
    "UNCERTAIN": "Incert",
    "STANDBY": "Standby",
    "OFFLINE": "Neconectat",
    "STOPPED": "Oprit",
    "UNKNOWN": "Necunoscut",
}


class NexusHubItem(QGraphicsItem):
    """Central circular NEXUS hub node."""

    RADIUS = 62.0

    def __init__(self, data: dict[str, Any], on_select: Any) -> None:
        super().__init__()
        self.data_dict = data
        self._on_select = on_select
        self._selected_flag = False
        self._dimmed = False
        self.setZValue(10)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setAcceptedMouseButtons(Qt.MouseButton.LeftButton)

    def set_hub_data(self, data: dict[str, Any]) -> None:
        self.data_dict = data
        self.update()

    def set_focus_state(self, selected: bool, dimmed: bool) -> None:
        self._selected_flag = selected
        self._dimmed = dimmed
        self.setOpacity(0.35 if dimmed else 1.0)
        self.update()

    def boundingRect(self) -> QRectF:
        r = self.RADIUS + 18.0
        return QRectF(-r, -r, r * 2, r * 2)

    def paint(self, painter: QPainter, _option: Any, _widget: QWidget | None = None) -> None:
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = self.RADIUS
        has_inc = int(self.data_dict.get("incidents_count") or 0) > 0
        ring_col = QColor(COLOR_WARN if has_inc else ACCENT_MINT)

        # Subtle radial halo
        grad = QRadialGradient(QPointF(0, 0), r + 16)
        halo_c = QColor(ring_col)
        halo_c.setAlpha(48 if self._selected_flag else 26)
        grad.setColorAt(0.65, halo_c)
        grad.setColorAt(1.0, QColor(0, 0, 0, 0))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(grad))
        painter.drawEllipse(QPointF(0, 0), r + 16, r + 16)

        # Outer subtle ring
        outer_pen = QPen(QColor(ring_col.red(), ring_col.green(), ring_col.blue(), 80), 1.2)
        painter.setPen(outer_pen)
        painter.setBrush(QColor("#16211F"))
        painter.drawEllipse(QPointF(0, 0), r, r)

        # Inner crisp ring
        inner_pen = QPen(ring_col, 2.0 if self._selected_flag else 1.4)
        painter.setPen(inner_pen)
        painter.setBrush(QColor("#131B1A"))
        painter.drawEllipse(QPointF(0, 0), r - 6, r - 6)

        # Geometric "N" emblem
        f_emblem = QFont("Segoe UI", 16, QFont.Weight.DemiBold)
        painter.setFont(f_emblem)
        painter.setPen(ring_col)
        painter.drawText(QRectF(-r, -38, r * 2, 26), Qt.AlignmentFlag.AlignCenter, "N")

        # NEXUS title
        f_title = QFont("Segoe UI", 11, QFont.Weight.Bold)
        f_title.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, 1.4)
        painter.setFont(f_title)
        painter.setPen(QColor(TEXT_PRIMARY))
        painter.drawText(QRectF(-r, -11, r * 2, 20), Qt.AlignmentFlag.AlignCenter, "NEXUS")

        # State subtitle
        f_sub = QFont("Segoe UI", 8, QFont.Weight.DemiBold)
        painter.setFont(f_sub)
        painter.setPen(ring_col)
        st_lbl = str(self.data_dict.get("state_label") or "Standby")
        painter.drawText(QRectF(-r + 6, 9, (r - 6) * 2, 16), Qt.AlignmentFlag.AlignCenter, st_lbl)

        # AML level badge
        f_aml = QFont("Segoe UI", 7)
        painter.setFont(f_aml)
        painter.setPen(QColor(TEXT_SECONDARY))
        aml_txt = str(self.data_dict.get("aml_badge") or "AML · L0")
        painter.drawText(QRectF(-r + 6, 25, (r - 6) * 2, 14), Qt.AlignmentFlag.AlignCenter, aml_txt)

    def mousePressEvent(self, event: Any) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self._on_select("hub", self.data_dict)
            event.accept()
            return
        super().mousePressEvent(event)


class NeuralNodeItem(QGraphicsItem):
    """Compact radial peripheral node for an AI Agent or Infrastructure Component."""

    W = 182.0
    H = 68.0

    def __init__(
        self,
        data: dict[str, Any],
        on_select: Any,
        on_double: Any,
        on_context: Any,
        on_moved: Any,
    ) -> None:
        super().__init__()
        self.data_dict = data
        self._on_select = on_select
        self._on_double = on_double
        self._on_context = on_context
        self._on_moved = on_moved
        self._selected_flag = False
        self._dimmed = False
        self._suppress_move_save = False

        self.setZValue(8)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsMovable, True)
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemSendsGeometryChanges, True)
        self._update_tooltip()

    def set_node_data(self, data: dict[str, Any]) -> None:
        self.data_dict = data
        self._update_tooltip()
        self.update()

    def set_pos_programmatic(self, pt: QPointF) -> None:
        self._suppress_move_save = True
        self.setPos(pt)
        self._suppress_move_save = False

    def set_focus_state(self, selected: bool, dimmed: bool) -> None:
        self._selected_flag = selected
        self._dimmed = dimmed
        st = str(self.data_dict.get("state") or "STANDBY").upper()
        base_op = 0.62 if (st in ("STANDBY", "OFFLINE") and not self.data_dict.get("incidents")) else 1.0
        self.setOpacity(0.24 if dimmed else base_op)
        self.update()

    def _update_tooltip(self) -> None:
        d = self.data_dict
        conn = "Conectat" if d.get("connected") else "Neconectat / Necunoscut"
        cap = "Disponibil" if d.get("can_accept") else "Ocupat / Indisponibil"
        lines = [
            f"{d.get('name')} ({d.get('id')})",
            f"Stare: {d.get('state')} | Conexiune: {conn} | Preluare: {cap}",
        ]
        if d.get("model"):
            lines.append(f"Model: {d['model']}")
        if d.get("mission_id"):
            lines.append(f"Misiune: {d['mission_id']} ({d.get('duration_txt') or '—'})")
        if d.get("assigned_agent"):
            lines.append(f"Atribuit: {d['assigned_agent']}")
        if d.get("actual_executor"):
            lines.append(f"Executant efectiv: {d['actual_executor']}")
        if d.get("reallocation_reason"):
            lines.append(f"Motiv realocare: {d['reallocation_reason'][:160]}")
        if d.get("reason"):
            lines.append(f"Detaliu: {d['reason'][:160]}")
        if d.get("incidents"):
            lines.append(f"Incidente active: {len(d['incidents'])}")
        self.setToolTip("\n".join(lines))

    def boundingRect(self) -> QRectF:
        return QRectF(-self.W / 2 - 4, -self.H / 2 - 4, self.W + 8, self.H + 8)

    def paint(self, painter: QPainter, _option: Any, _widget: QWidget | None = None) -> None:
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        d = self.data_dict
        st = str(d.get("state") or "STANDBY").upper()
        incs = d.get("incidents") or []
        is_infra = bool(d.get("is_infra"))
        accent_hex = COLOR_ERR if incs else _STATE_ACCENT.get(st, COLOR_INACTIVE)
        accent = QColor(accent_hex)

        rect = QRectF(-self.W / 2, -self.H / 2, self.W, self.H)
        bg = QColor("#171C1E" if is_infra else "#1B2124")
        if self._selected_flag:
            bg = QColor("#202B29")

        border_col = QColor(accent)
        if not self._selected_flag and not incs and st in ("STANDBY", "OFFLINE"):
            border_col = QColor(BORDER_SUBTLE)
        elif not self._selected_flag:
            border_col.setAlpha(150)

        pen = QPen(border_col, 1.8 if self._selected_flag else 1.15)
        if is_infra and not incs and not self._selected_flag:
            pen.setStyle(Qt.PenStyle.DashLine)
        painter.setPen(pen)
        painter.setBrush(bg)
        painter.drawRoundedRect(rect, 10.0, 10.0)

        # Status dot
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(accent)
        painter.drawEllipse(QPointF(rect.left() + 14, rect.top() + 17), 3.6, 3.6)

        # Line 1: Agent / Component Name
        f_name = QFont("Segoe UI", 9, QFont.Weight.DemiBold)
        painter.setFont(f_name)
        painter.setPen(QColor(TEXT_PRIMARY))
        name_txt = str(d.get("name") or d.get("id") or "")
        painter.drawText(
            QRectF(rect.left() + 24, rect.top() + 7, self.W - 34, 18),
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
            name_txt,
        )

        # Incident badge on top-right if present
        if incs:
            b_rect = QRectF(rect.right() - 22, rect.top() + 8, 14, 14)
            painter.setBrush(QColor(COLOR_ERR))
            painter.drawEllipse(b_rect)
            painter.setFont(QFont("Segoe UI", 7, QFont.Weight.Bold))
            painter.setPen(QColor("#101315"))
            painter.drawText(b_rect, Qt.AlignmentFlag.AlignCenter, "!")

        # Line 2: State + Real Duration
        f_st = QFont("Segoe UI", 8, QFont.Weight.Medium)
        painter.setFont(f_st)
        painter.setPen(accent)
        if d.get("rerouted_from") == d.get("id"):
            line2 = f"Atribuit → {d.get('rerouted_to') or d.get('actual_executor') or 'alt executant'}"
        elif incs:
            line2 = "Anomalie detectată"
        elif is_infra:
            line2 = "Conectat" if d.get("connected") else str(d.get("activity") or "Inactiv")
        else:
            ro_st = _RO_STATE_LABEL.get(st, st.title())
            dur_txt = str(d.get("duration_txt") or "")
            line2 = f"{ro_st} · {dur_txt}" if dur_txt else ro_st
        painter.drawText(
            QRectF(rect.left() + 12, rect.top() + 26, self.W - 22, 18),
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
            line2[:28],
        )

        # Line 3: Mission ID or Local Model or short context
        f_meta = QFont("Segoe UI", 8)
        painter.setFont(f_meta)
        painter.setPen(QColor(TEXT_SECONDARY))
        meta = str(d.get("mission_id") or "")
        if not meta:
            mod = str(d.get("model") or "")
            if mod and mod != "ChatGPT Web":
                meta = mod
            elif is_infra:
                meta = str(d.get("reason") or "Infrastructură")
            else:
                meta = str(d.get("activity") or "Standby")
        painter.drawText(
            QRectF(rect.left() + 12, rect.top() + 44, self.W - 22, 16),
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
            meta[:28],
        )

    def itemChange(self, change: QGraphicsItem.GraphicsItemChange, value: Any) -> Any:
        if change == QGraphicsItem.GraphicsItemChange.ItemPositionHasChanged:
            self._on_moved(self.data_dict.get("id", ""), self.pos(), not self._suppress_move_save)
        return super().itemChange(change, value)

    def mousePressEvent(self, event: Any) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self._on_select("node", self.data_dict)
        elif event.button() == Qt.MouseButton.RightButton:
            self._on_context(self.data_dict, event.screenPos())
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseDoubleClickEvent(self, event: Any) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self._on_double(self.data_dict)
            event.accept()
            return
        super().mouseDoubleClickEvent(event)


class NeuralEdgeItem(QGraphicsPathItem):
    """Smooth curved cubic Bézier connection between NEXUS hub and a peripheral node."""

    def __init__(self, data: dict[str, Any], on_select: Any) -> None:
        super().__init__()
        self.data_dict = data
        self._on_select = on_select
        self._selected_flag = False
        self._dimmed = False
        self._pulse_phase = 0.0
        self.setZValue(3)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def set_edge_data(self, data: dict[str, Any]) -> None:
        self.data_dict = data
        self.update()

    def set_pulse_phase(self, phase: float) -> None:
        self._pulse_phase = phase
        if self.data_dict.get("pulse"):
            self.update()

    def set_focus_state(self, selected: bool, dimmed: bool) -> None:
        self._selected_flag = selected
        self._dimmed = dimmed
        self.setOpacity(0.18 if dimmed else 1.0)
        self.update()

    def update_geometry(self, hub_pos: QPointF, node_pos: QPointF) -> None:
        dx = node_pos.x() - hub_pos.x()
        dy = node_pos.y() - hub_pos.y()
        dist = math.hypot(dx, dy) or 1.0
        # Start outside hub circle (r=64)
        sx = hub_pos.x() + (dx / dist) * 64.0
        sy = hub_pos.y() + (dy / dist) * 64.0

        # End cleanly on nearest side of node rectangle
        hw, hh = NeuralNodeItem.W / 2.0, NeuralNodeItem.H / 2.0
        if abs(dx) > abs(dy) * 1.15:
            ex = node_pos.x() - math.copysign(hw, dx)
            ey = node_pos.y()
            c1 = QPointF(sx + (ex - sx) * 0.48, sy)
            c2 = QPointF(sx + (ex - sx) * 0.52, ey)
        else:
            ex = node_pos.x()
            ey = node_pos.y() - math.copysign(hh, dy)
            c1 = QPointF(sx, sy + (ey - sy) * 0.48)
            c2 = QPointF(ex, sy + (ey - sy) * 0.52)

        path = QPainterPath(QPointF(sx, sy))
        path.cubicTo(c1, c2, QPointF(ex, ey))
        self.setPath(path)

    def shape(self) -> QPainterPath:
        stroker = QPainterPathStroker()
        stroker.setWidth(14.0)
        return stroker.createStroke(self.path())

    def _edge_color(self) -> QColor:
        st = str(self.data_dict.get("state") or "configured")
        if st == "error":
            return QColor(COLOR_ERR)
        if st == "waiting":
            return QColor(COLOR_WARN)
        if st == "uncertain":
            return QColor(COLOR_UNCERTAIN)
        if st == "in_progress":
            return QColor(COLOR_INFO)
        if st in ("confirmed", "observed"):
            return QColor(ACCENT_MINT)
        c = QColor(COLOR_INACTIVE)
        c.setAlpha(95)
        return c

    def paint(self, painter: QPainter, _option: Any, _widget: QWidget | None = None) -> None:
        path = self.path()
        if path.isEmpty():
            return
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        col = self._edge_color()
        st = str(self.data_dict.get("state") or "configured")
        width = 2.4 if self._selected_flag else (1.75 if st != "configured" else 1.15)
        pen = QPen(col, width)
        if st == "uncertain":
            pen.setStyle(Qt.PenStyle.DashLine)
        painter.setPen(pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawPath(path)

    def mousePressEvent(self, event: Any) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self._on_select("edge", self.data_dict)
            event.accept()
            return
        super().mousePressEvent(event)


class NeuralFlowCanvas(QGraphicsView):
    """Graphite dot-grid QGraphicsView with smooth pan, zoom, and Fit to View."""

    background_clicked = Signal()
    zoom_changed = Signal(int)

    def __init__(self, scene: QGraphicsScene, parent: QWidget | None = None) -> None:
        super().__init__(scene, parent)
        self._zoom_pct = 100
        self.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.TextAntialiasing)
        self.setDragMode(QGraphicsView.DragMode.ScrollHandDrag)
        self.setTransformationAnchor(QGraphicsView.ViewportAnchor.AnchorUnderMouse)
        self.setResizeAnchor(QGraphicsView.ViewportAnchor.AnchorViewCenter)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setStyleSheet(f"background-color: {BG_MAIN}; border: none;")

    def drawBackground(self, painter: QPainter, rect: QRectF) -> None:
        painter.fillRect(rect, QColor(BG_MAIN))
        step = 34
        left = int(math.floor(rect.left() / step) * step)
        top = int(math.floor(rect.top() / step) * step)
        pen = QPen(QColor("#222A2D"), 1.3)
        painter.setPen(pen)
        # Draw subtle dot grid (capped for ultra-zoomed-out safety)
        max_x = min(int(rect.right()) + step, left + step * 95)
        max_y = min(int(rect.bottom()) + step, top + step * 70)
        for x in range(left, max_x, step):
            for y in range(top, max_y, step):
                painter.drawPoint(x, y)

    def set_zoom_percent(self, pct: int) -> None:
        pct = max(45, min(220, pct))
        self._zoom_pct = pct
        self.resetTransform()
        s = pct / 100.0
        self.scale(s, s)
        self.zoom_changed.emit(self._zoom_pct)

    def wheelEvent(self, event: Any) -> None:
        delta = 12 if event.angleDelta().y() > 0 else -12
        self.set_zoom_percent(self._zoom_pct + delta)

    def mousePressEvent(self, event: Any) -> None:
        it = self.itemAt(event.pos())
        if it is None and event.button() == Qt.MouseButton.LeftButton:
            self.background_clicked.emit()
        super().mousePressEvent(event)


class NeuralFlowWidget(QWidget):
    """Complete Neural Flow Operational Map + Contextual Node/Edge/Capture Inspector + Compact Map Controls."""

    navigate_perspective = Signal(str, str, str)  # perspective_key, agent_id, mission_id
    configure_agent_requested = Signal(str)
    open_local_agent_requested = Signal()
    open_mission_requested = Signal(str)
    mission_filter_changed = Signal(str)

    def __init__(self, backend: Any, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.backend = backend
        self._show_all = False
        self._mission_filter = ""
        self.agent_filter = ""
        self.search_query = ""
        self._focus_target: tuple[str, str] | None = None  # ("node"|"edge"|"hub", id)
        self._pulse_phase = 0.0
        self._custom_positions = self._load_saved_positions()
        self._session_positions = {}
        self._fullscreen_dlg: QDialog | None = None

        self._node_items: dict[str, NeuralNodeItem] = {}
        self._edge_items: dict[str, NeuralEdgeItem] = {}

        self.outer_lay = QVBoxLayout(self)
        self.outer_lay.setContentsMargins(0, 0, 0, 0)
        self.outer_lay.setSpacing(0)

        self.body_wrap = QWidget()
        body_v = QVBoxLayout(self.body_wrap)
        body_v.setContentsMargins(0, 0, 0, 0)
        body_v.setSpacing(0)

        self.splitter = QSplitter(Qt.Orientation.Horizontal)
        self.scene = QGraphicsScene(-620, -400, 1240, 800, self)
        self.canvas = NeuralFlowCanvas(self.scene)
        self.canvas.background_clicked.connect(self.clear_focus)
        self.canvas.zoom_changed.connect(lambda p: self.lbl_zoom.setText(f"{p}%"))

        self.hub_item = NexusHubItem({}, self._on_item_selected)
        self.hub_item.setPos(QPointF(0, 0))
        self.scene.addItem(self.hub_item)
        self.splitter.addWidget(self.canvas)

        # Retractable Contextual Inspector (hidden until click!)
        self.inspector = QFrame()
        self.inspector.setObjectName("InspectorPanel")
        self.inspector.setMinimumWidth(280)
        self.inspector.setMaximumWidth(420)
        i_lay = QVBoxLayout(self.inspector)
        i_lay.setContentsMargins(12, 10, 12, 10)
        i_lay.setSpacing(6)

        ihdr = QHBoxLayout()
        self.insp_title = QLabel("Inspector")
        self.insp_title.setStyleSheet("font-size: 13px; font-weight: 700;")
        ihdr.addWidget(self.insp_title, 1)
        self.insp_pill = PillBadge("—")
        ihdr.addWidget(self.insp_pill)
        btn_close_i = QPushButton("✕")
        btn_close_i.setObjectName("GhostBtn")
        btn_close_i.setFixedSize(24, 24)
        btn_close_i.clicked.connect(self.clear_focus)
        ihdr.addWidget(btn_close_i)
        i_lay.addLayout(ihdr)

        self.insp_body = QPlainTextEdit()
        self.insp_body.setReadOnly(True)
        self.insp_body.setStyleSheet(
            f"background-color: {BG_SIDEBAR}; border: none; font-family: Consolas, 'Segoe UI', monospace; font-size: 11px;"
        )
        i_lay.addWidget(self.insp_body, 1)

        i_actions = QHBoxLayout()
        self.btn_jump_timeline = QPushButton("Timeline")
        self.btn_jump_timeline.setObjectName("GhostBtn")
        self.btn_jump_timeline.clicked.connect(lambda: self._jump_from_inspector("timeline"))
        i_actions.addWidget(self.btn_jump_timeline)

        self.btn_jump_msgs = QPushButton("Mesaje")
        self.btn_jump_msgs.setObjectName("GhostBtn")
        self.btn_jump_msgs.clicked.connect(lambda: self._jump_from_inspector("messages"))
        i_actions.addWidget(self.btn_jump_msgs)

        self.btn_jump_inc = QPushButton("Incidente")
        self.btn_jump_inc.setObjectName("GhostBtn")
        self.btn_jump_inc.clicked.connect(lambda: self._jump_from_inspector("incidents"))
        i_actions.addWidget(self.btn_jump_inc)
        i_lay.addLayout(i_actions)

        self.inspector.setVisible(False)
        self.splitter.addWidget(self.inspector)
        self.splitter.setSizes([860, 320])
        body_v.addWidget(self.splitter, 1)

        # Compact Bottom Map Control Bar
        ctrl = QFrame()
        ctrl.setFixedHeight(32)
        ctrl.setStyleSheet(f"background-color: {BG_SIDEBAR}; border-top: 1px solid {BORDER_SUBTLE};")
        c_lay = QHBoxLayout(ctrl)
        c_lay.setContentsMargins(12, 0, 12, 0)
        c_lay.setSpacing(8)

        self.btn_active_only = QPushButton("Activi")
        self.btn_active_only.setCheckable(True)
        self.btn_active_only.setChecked(True)
        self.btn_active_only.setFixedHeight(22)
        self.btn_active_only.clicked.connect(lambda: self.set_show_all(False))
        c_lay.addWidget(self.btn_active_only)

        self.btn_show_all = QPushButton("Toți")
        self.btn_show_all.setCheckable(True)
        self.btn_show_all.setFixedHeight(22)
        self.btn_show_all.clicked.connect(lambda: self.set_show_all(True))
        c_lay.addWidget(self.btn_show_all)

        self.btn_anomaly = QPushButton("● System Health")
        self.btn_anomaly.setObjectName("GhostBtn")
        self.btn_anomaly.clicked.connect(lambda: self.navigate_perspective.emit("system", "", ""))
        c_lay.addWidget(self.btn_anomaly)

        self.mission_cb = QComboBox()
        self.mission_cb.setFixedWidth(135)
        self.mission_cb.setFixedHeight(22)
        self.mission_cb.addItem("Misiune: Toate", "")
        self.mission_cb.currentIndexChanged.connect(self._on_mission_combo)
        c_lay.addWidget(self.mission_cb)

        c_lay.addStretch(1)

        btn_z_out = QPushButton("−")
        btn_z_out.setObjectName("GhostBtn")
        btn_z_out.setFixedSize(22, 22)
        btn_z_out.clicked.connect(lambda: self.canvas.set_zoom_percent(self.canvas._zoom_pct - 15))
        c_lay.addWidget(btn_z_out)

        self.lbl_zoom = QLabel("100%")
        self.lbl_zoom.setStyleSheet(f"color: {TEXT_SECONDARY}; font-size: 11px;")
        c_lay.addWidget(self.lbl_zoom)

        btn_z_in = QPushButton("+")
        btn_z_in.setObjectName("GhostBtn")
        btn_z_in.setFixedSize(22, 22)
        btn_z_in.clicked.connect(lambda: self.canvas.set_zoom_percent(self.canvas._zoom_pct + 15))
        c_lay.addWidget(btn_z_in)

        btn_fit = QPushButton("Fit")
        btn_fit.setObjectName("GhostBtn")
        btn_fit.setFixedHeight(22)
        btn_fit.clicked.connect(self.fit_to_view)
        c_lay.addWidget(btn_fit)

        btn_reset = QPushButton("Reset")
        btn_reset.setObjectName("GhostBtn")
        btn_reset.setFixedHeight(22)
        btn_reset.setToolTip("Resetează pozițiile nodurilor la layoutul radial stabil")
        btn_reset.clicked.connect(self.reset_positions)
        c_lay.addWidget(btn_reset)

        btn_png = QPushButton("PNG")
        btn_png.setObjectName("GhostBtn")
        btn_png.setFixedHeight(22)
        btn_png.setToolTip("Exportă imaginea hărții Neural Flow")
        btn_png.clicked.connect(self._export_png_dialog)
        c_lay.addWidget(btn_png)

        self.btn_full = QPushButton("Fullscreen")
        self.btn_full.setObjectName("GhostBtn")
        self.btn_full.setFixedHeight(22)
        self.btn_full.clicked.connect(self.toggle_fullscreen)
        c_lay.addWidget(self.btn_full)

        body_v.addWidget(ctrl)
        self.outer_lay.addWidget(self.body_wrap, 1)

        # Lightweight pulse animation timer (runs ONLY when active pulses exist & Reduced Motion is OFF)
        self._pulse_timer = QTimer(self)
        self._pulse_timer.setInterval(55)
        self._pulse_timer.timeout.connect(self._tick_pulse)

        self._last_graph: dict[str, Any] = {}

    def _load_saved_positions(self) -> dict[str, tuple[float, float]]:
        qs = QSettings("NEXUS", "OperationsStudio_v010")
        raw = qs.value("neural_flow_positions", "")
        out: dict[str, tuple[float, float]] = {}
        if isinstance(raw, str) and raw:
            for part in raw.split(";"):
                if ":" in part and "," in part:
                    nid, xy = part.split(":", 1)
                    xs, ys = xy.split(",", 1)
                    try:
                        out[nid] = (float(xs), float(ys))
                    except ValueError:
                        pass
        return out

    def _save_positions(self) -> None:
        if getattr(self.backend, "_closed", False):
            return
        qs = QSettings("NEXUS", "OperationsStudio_v010")
        enc = ";".join(f"{k}:{v[0]:.1f},{v[1]:.1f}" for k, v in self._custom_positions.items())
        qs.setValue("neural_flow_positions", enc)

    def reset_positions(self) -> None:
        self._custom_positions.clear()
        self._session_positions.clear()
        self._save_positions()
        self.refresh_from_graph(self._last_graph, force_relayout=True)
        self.fit_to_view()

    def set_show_all(self, show_all: bool) -> None:
        self._show_all = bool(show_all)
        self.btn_active_only.setChecked(not self._show_all)
        self.btn_show_all.setChecked(self._show_all)
        if hasattr(self.backend, "observability"):
            g = self.backend.observability.build_neural_graph(
                show_all=self._show_all, mission_filter=self._mission_filter,
                agent_filter=self.agent_filter, query=self.search_query,
            )
            self.refresh_from_graph(g)

    def set_mission_filter(self, mission_id: str, *, notify: bool = True) -> None:
        previous = self._mission_filter
        self._mission_filter = mission_id.strip()
        if hasattr(self.backend, "observability"):
            g = self.backend.observability.build_neural_graph(
                show_all=self._show_all, mission_filter=self._mission_filter,
                agent_filter=self.agent_filter, query=self.search_query,
            )
            self.refresh_from_graph(g)
        if notify and previous != self._mission_filter:
            self.mission_filter_changed.emit(self._mission_filter)

    def focus_on_agent(self, agent_id: str) -> None:
        aid = agent_id.strip().upper()
        if aid and aid not in self._node_items and not self._show_all:
            self.set_show_all(True)
        if aid in self._node_items:
            self._on_item_selected("node", self._node_items[aid].data_dict)

    def _on_mission_combo(self) -> None:
        self.set_mission_filter(str(self.mission_cb.currentData() or ""))

    def fit_to_view(self) -> None:
        rect = self.scene.itemsBoundingRect().adjusted(-60, -50, 60, 50)
        if rect.width() > 10 and rect.height() > 10:
            self.canvas.fitInView(rect, Qt.AspectRatioMode.KeepAspectRatio)
            m = self.canvas.transform().m11()
            self.canvas._zoom_pct = max(45, min(220, int(round(m * 100))))
            self.lbl_zoom.setText(f"{self.canvas._zoom_pct}%")

    def export_png(self, path: str) -> None:
        rect = self.scene.itemsBoundingRect().adjusted(-70, -60, 70, 60)
        if rect.isEmpty():
            rect = QRectF(-500, -340, 1000, 680)
        img = QImage(int(max(800, rect.width())), int(max(520, rect.height())), QImage.Format.Format_ARGB32)
        img.fill(QColor(BG_MAIN))
        p = QPainter(img)
        p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.TextAntialiasing)
        self.scene.render(p, QRectF(0, 0, img.width(), img.height()), rect)
        p.end()
        img.save(path, "PNG")

    def _export_png_dialog(self) -> None:
        default_name = f"nexus_neural_flow_{time.strftime('%Y%m%d_%H%M%S')}.png"
        path, _ = QFileDialog.getSaveFileName(self, "Exportă harta Neural Flow (PNG)", default_name, "PNG (*.png)")
        if path:
            self.export_png(path)

    def toggle_fullscreen(self) -> None:
        if self._fullscreen_dlg is not None:
            self._fullscreen_dlg.close()
            return
        dlg = QDialog(self.window())
        dlg.setWindowTitle("NEXUS Neural Flow — Fullscreen")
        dlg.setStyleSheet(f"background-color: {BG_MAIN};")
        lay = QVBoxLayout(dlg)
        lay.setContentsMargins(0, 0, 0, 0)
        self.outer_lay.removeWidget(self.body_wrap)
        lay.addWidget(self.body_wrap)
        self.btn_full.setText("Ieși Fullscreen")
        self._fullscreen_dlg = dlg

        def _restore(_res: int = 0) -> None:
            lay.removeWidget(self.body_wrap)
            self.outer_lay.addWidget(self.body_wrap, 1)
            self.btn_full.setText("Fullscreen")
            self._fullscreen_dlg = None

        dlg.finished.connect(_restore)
        dlg.showMaximized()

    def _compute_stable_positions(self, nodes: list[dict[str, Any]]) -> dict[str, QPointF]:
        """Compute non-overlapping radial positions preserving role slots."""
        if not nodes:
            return {}
        n = len(nodes)
        rx = 295.0 if n <= 7 else (360.0 if n <= 10 else 475.0)
        ry = 195.0 if n <= 7 else (245.0 if n <= 10 else 335.0)

        # Sort nodes by preferred angle so angular order never flips unexpectedly
        ordered = sorted(
            nodes,
            key=lambda x: _PREFERRED_ANGLES.get(str(x.get("id") or ""), 180.0),
        )
        positions: dict[str, QPointF] = {}
        # Reserve existing positions before placing new nodes, even when the filter changes.
        retained = {**self._session_positions, **self._custom_positions}
        used_pts: list[QPointF] = [QPointF(*xy) for xy in retained.values()]

        for idx, nd in enumerate(ordered):
            nid = str(nd.get("id") or "")
            if nid in retained:
                cx, cy = retained[nid]
                positions[nid] = QPointF(cx, cy)
                continue

            pref_deg = _PREFERRED_ANGLES.get(nid)
            if pref_deg is None or n > 8:
                deg = -90.0 + (360.0 * idx / max(1, n))
            else:
                deg = pref_deg
            rad = math.radians(deg)
            pt = QPointF(math.cos(rad) * rx, math.sin(rad) * ry)

            # Guarantee zero bounding-box overlap with already placed nodes
            for attempt in range(48):
                overlap = any(
                    abs(pt.x() - u.x()) < (NeuralNodeItem.W + 18)
                    and abs(pt.y() - u.y()) < (NeuralNodeItem.H + 16)
                    for u in used_pts
                )
                if not overlap:
                    break
                rad += math.radians(23.0)
                scale = 1.0 + 0.16 * ((attempt + 1) // 6)
                pt = QPointF(math.cos(rad) * rx * scale, math.sin(rad) * ry * scale)

            positions[nid] = pt
            used_pts.append(pt)
        return positions

    def refresh_from_graph(self, graph: dict[str, Any], force_relayout: bool = False) -> None:
        if not graph:
            return
        self._last_graph = graph
        hub_data = graph.get("hub") or {}
        self.hub_item.set_hub_data(hub_data)

        # Update System Health / Anomaly bottom summary
        open_incs = [i for i in (graph.get("incidents") or []) if i.get("status") == "OPEN"]
        hs = graph.get("health_summary") or {}
        if open_incs:
            self.btn_anomaly.setText(f"● {len(open_incs)} anomalie" if len(open_incs) == 1 else f"● {len(open_incs)} anomalii")
            self.btn_anomaly.setStyleSheet(f"color: {COLOR_ERR}; font-size: 11px; font-weight: 600;")
        else:
            self.btn_anomaly.setText(f"● System Health ({hs.get('healthy', 0)}/{hs.get('total', 10)} OK)")
            self.btn_anomaly.setStyleSheet(f"color: {ACCENT_MINT}; font-size: 11px;")

        # Keep the actual IDs available even if the corresponding nodes are hidden.
        known_mids = graph.get("mission_ids", [])
        current_ids = [self.mission_cb.itemData(i) for i in range(1, self.mission_cb.count())]
        self.mission_cb.blockSignals(True)
        if current_ids != known_mids:
            self.mission_cb.clear()
            self.mission_cb.addItem("Misiune: Toate", "")
            for mid in known_mids:
                self.mission_cb.addItem(mid, mid)
        idx = next((i for i in range(self.mission_cb.count())
                    if self.mission_cb.itemData(i).casefold() == self._mission_filter.casefold()), -1)
        self.mission_cb.setCurrentIndex(idx)
        self.mission_cb.blockSignals(False)

        nodes = graph.get("nodes") or []
        edges = graph.get("edges") or []
        new_ids = {str(n["id"]) for n in nodes}

        # Remove disappeared nodes & edges
        for old_id in list(self._node_items.keys()):
            if old_id not in new_ids:
                self.scene.removeItem(self._node_items.pop(old_id))
        new_edge_ids = {str(e["id"]) for e in edges}
        for old_eid in list(self._edge_items.keys()):
            if old_eid not in new_edge_ids:
                self.scene.removeItem(self._edge_items.pop(old_eid))

        positions = self._compute_stable_positions(nodes)
        for nd in nodes:
            nid = str(nd["id"])
            pt = positions.get(nid, QPointF(220, 0))
            if nid not in self._node_items:
                item = NeuralNodeItem(
                    nd,
                    on_select=self._on_item_selected,
                    on_double=self._on_node_double,
                    on_context=self._on_node_context,
                    on_moved=self._on_node_moved,
                )
                item.set_pos_programmatic(pt)
                self.scene.addItem(item)
                self._node_items[nid] = item
            else:
                item = self._node_items[nid]
                item.set_node_data(nd)
                if force_relayout:
                    item.set_pos_programmatic(pt)
            self._session_positions[nid] = (item.pos().x(), item.pos().y())

        for ed in edges:
            eid = str(ed["id"])
            peer = str(ed.get("peer_id") or "")
            if peer not in self._node_items:
                continue
            if eid not in self._edge_items:
                e_item = NeuralEdgeItem(ed, on_select=self._on_item_selected)
                self.scene.addItem(e_item)
                self._edge_items[eid] = e_item
            else:
                e_item = self._edge_items[eid]
                e_item.set_edge_data(ed)
            e_item.update_geometry(self.hub_item.pos(), self._node_items[peer].pos())

        # Static map: no animated pulses, no automatic repositioning.
        self._pulse_timer.stop()

        self._apply_focus_visuals()
        if self._focus_target and self.inspector.isVisible():
            self._populate_inspector()

    def _tick_pulse(self) -> None:
        self._pulse_phase = (self._pulse_phase + 0.035) % 1.0
        for e_item in self._edge_items.values():
            e_item.set_pulse_phase(self._pulse_phase)

    def _on_node_moved(self, node_id: str, new_pos: QPointF, persist: bool) -> None:
        if persist and node_id:
            self._session_positions[node_id] = (new_pos.x(), new_pos.y())
            self._custom_positions[node_id] = (new_pos.x(), new_pos.y())
            self._save_positions()
        for e_item in self._edge_items.values():
            if e_item.data_dict.get("peer_id") == node_id:
                e_item.update_geometry(self.hub_item.pos(), new_pos)

    def _on_item_selected(self, kind: str, data: dict[str, Any]) -> None:
        tid = str(data.get("id") or "NEXUS")
        self._focus_target = (kind, tid)
        self.inspector.setVisible(True)
        self._apply_focus_visuals()
        self._populate_inspector()

    def clear_focus(self) -> None:
        self._focus_target = None
        self.inspector.setVisible(False)
        self._apply_focus_visuals()

    def _apply_focus_visuals(self) -> None:
        if not self._focus_target:
            self.hub_item.set_focus_state(False, False)
            for n_it in self._node_items.values():
                n_it.set_focus_state(False, False)
            for e_it in self._edge_items.values():
                e_it.set_focus_state(False, False)
            return

        kind, tid = self._focus_target
        if kind == "hub":
            self.hub_item.set_focus_state(True, False)
            for n_it in self._node_items.values():
                n_it.set_focus_state(False, False)
            for e_it in self._edge_items.values():
                e_it.set_focus_state(False, False)
        elif kind == "node":
            self.hub_item.set_focus_state(False, False)
            for nid, n_it in self._node_items.items():
                n_it.set_focus_state(nid == tid, nid != tid)
            for e_it in self._edge_items.values():
                conn = e_it.data_dict.get("peer_id") == tid
                e_it.set_focus_state(conn, not conn)
        elif kind == "edge":
            edge_it = self._edge_items.get(tid)
            peer = edge_it.data_dict.get("peer_id") if edge_it else ""
            self.hub_item.set_focus_state(False, False)
            for nid, n_it in self._node_items.items():
                n_it.set_focus_state(False, nid != peer)
            for eid, e_it in self._edge_items.items():
                e_it.set_focus_state(eid == tid, eid != tid)

    def _populate_inspector(self) -> None:
        if not self._focus_target:
            return
        kind, tid = self._focus_target
        obs = getattr(self.backend, "observability", None)

        if kind == "hub":
            d = self.hub_item.data_dict
            self.insp_title.setText("Orchestrator NEXUS")
            self.insp_pill.set_pill(str(d.get("state_label") or "Standby"), ACCENT_MINT)
            lines = [
                f"Model Orchestrator: {d.get('model') or '—'}",
                f"Strat AML: {d.get('aml_badge') or '—'}",
                f"Decizie curentă: {d.get('decision') or '—'}",
                f"Incidente deschise: {d.get('incidents_count', 0)}",
                "",
                "=== Suboperații observabile ===",
            ]
            sub_ops = d.get("sub_ops") or []
            lines.extend([f"  ├─ {op}" for op in sub_ops] if sub_ops else ["  (nicio suboperație activă)"])
            if obs:
                lines.extend(["", "=== Ultimele evenimente orchestrator ==="])
                scope = DiagnosticFilters(mission_id=self._mission_filter, agent=self.agent_filter, query=self.search_query)
                scoped_events = [ev for ev in obs.collect_events(limit=120) if scope.matches(ev)]
                for ev in scoped_events[:8]:
                    hm = time.strftime("%H:%M:%S", time.localtime(ev["ts"])) if ev.get("ts") else "—"
                    lines.append(f"  {hm} [{ev['kind']}] {ev['detail'][:90]}")
            self.insp_body.setPlainText("\n".join(lines))

        elif kind == "node" and tid in self._node_items:
            d = self._node_items[tid].data_dict
            st = str(d.get("state") or "STANDBY")
            self.insp_title.setText(str(d.get("name") or tid))
            self.insp_pill.set_pill(st, _STATE_ACCENT.get(st, COLOR_INACTIVE))
            lines = [
                f"ID: {tid} ({'Infrastructură' if d.get('is_infra') else 'Agent AI'})",
                f"Conexiune: {'CONECTAT' if d.get('connected') else 'NECONECTAT / NECUNOSCUT'}",
                f"Capacitate sarcină nouă: {'DA' if d.get('can_accept') else 'NU (ocupat/indisponibil)'}",
                f"Model efectiv: {d.get('model') or '—'}",
                f"Misiune curentă: {d.get('mission_id') or '—'}",
                f"Durată stare curentă: {d.get('duration_txt') or 'necunoscută'}",
            ]
            if d.get("reason"):
                lines.append(f"Motiv / Detaliu: {d['reason']}")
            if d.get("last_sent"):
                lines.extend(["", f"Ultimul mesaj NEXUS → {tid}:", f"  {d['last_sent'][:200]}"])
            if d.get("last_received"):
                lines.extend(["", f"Ultimul mesaj {tid} → NEXUS:", f"  {d['last_received'][:200]}"])

            # Response Capture 10-stage monitor when inspecting RESPONSE_CAPTURE or mission node
            if obs and (tid == "RESPONSE_CAPTURE" or d.get("mission_id")):
                caps = obs.build_response_capture_details()
                if d.get("mission_id"):
                    caps = [c for c in caps if c["mission_id"] == d["mission_id"]]
                if caps:
                    c0 = caps[0]
                    lines.extend(["", f"=== Response Capture ({c0['mission_id']}) ===", f"Motiv: {c0['reason']}"])
                    for stg in c0["stages"]:
                        mark = "✓" if stg["confirmed"] else "○"
                        lines.append(f"  {mark} {stg['label']}")

            # State transition chain if mission exists
            if obs and d.get("mission_id"):
                chain = obs.build_mission_state_chain(d["mission_id"])
                if chain:
                    lines.extend(["", f"=== Tranziții stare ({d['mission_id']}) ==="])
                    for c in chain[-8:]:
                        lines.append(f"  ↓ {c['state']} ({c['spent_s']}s)")

            if d.get("incidents"):
                lines.extend(["", "=== Incidente active ==="])
                for inc in d["incidents"]:
                    lines.append(f"  ! [{inc['incident_id']}] {inc['category']}: {inc['observed']}")
            self.insp_body.setPlainText("\n".join(lines))

        elif kind == "edge" and tid in self._edge_items:
            d = self._edge_items[tid].data_dict
            st = str(d.get("state") or "configured")
            self.insp_title.setText(f"{d.get('source')} → {d.get('target')}")
            self.insp_pill.set_pill(st.upper(), self._edge_items[tid]._edge_color().name())
            lines = [
                f"Expeditor: {d.get('source')}",
                f"Destinatar: {d.get('target')}",
                f"Mission ID: {d.get('mission_id') or '—'}",
                f"Trace ID: {d.get('trace_id') or '—'}",
                f"Tip comunicare: {d.get('comm_type') or '—'}",
                f"Moment: {format_ts(d.get('ts')) if d.get('ts') else '—'}",
                f"Durată: {format_duration_mmss(d.get('duration_s'))}",
                f"Confirmare recepție: {'DA (verificată)' if d.get('ack_confirmed') else 'NECONFIRMATĂ / ÎN AȘTEPTARE'}",
                "",
                "Mesaj / Detaliu asociat:",
                str(d.get("message") or "—"),
            ]
            if obs and d.get("peer_id"):
                hist = obs.build_communications(filters=DiagnosticFilters(
                    agent=str(d["peer_id"]), mission_id=self._mission_filter, query=self.search_query,
                ))[:6]
                if hist:
                    lines.extend(["", "=== Istoric comunicații recente ==="])
                    for h in hist:
                        hm = time.strftime("%H:%M:%S", time.localtime(h["ts"])) if h.get("ts") else "—"
                        lines.append(f"  {hm} {h['sender']} → {h['recipient']} [{h['status']}]: {h['message'][:80]}")
            self.insp_body.setPlainText("\n".join(lines))

    def _jump_from_inspector(self, target_perspective: str) -> None:
        ag, mid = "", ""
        if self._focus_target:
            kind, tid = self._focus_target
            if kind == "node" and tid in self._node_items:
                d = self._node_items[tid].data_dict
                ag = "" if d.get("is_infra") else tid
                mid = str(d.get("mission_id") or "")
            elif kind == "edge" and tid in self._edge_items:
                d = self._edge_items[tid].data_dict
                ag = str(d.get("peer_id") or "")
                mid = str(d.get("mission_id") or "")
        self.navigate_perspective.emit(target_perspective, ag, mid)

    def _on_node_double(self, data: dict[str, Any]) -> None:
        url = str(data.get("url") or "")
        if url:
            webbrowser.open(url)
        elif data.get("id") == "OLLAMA_LOCAL":
            self.open_local_agent_requested.emit()

    def _on_node_context(self, data: dict[str, Any], screen_pos: Any) -> None:
        menu = QMenu(self)
        nid = str(data.get("id") or "")
        mid = str(data.get("mission_id") or "")
        if data.get("url"):
            act_open = menu.addAction("Deschide conversația")
            act_open.triggered.connect(lambda: webbrowser.open(data["url"]))
        if mid:
            act_m = menu.addAction(f"Vezi misiunea {mid}")
            act_m.triggered.connect(lambda: self.open_mission_requested.emit(mid))
        act_tl = menu.addAction("Vezi Timeline")
        act_tl.triggered.connect(lambda: self.navigate_perspective.emit("timeline", "" if data.get("is_infra") else nid, mid))
        act_ms = menu.addAction("Vezi mesajele asociate")
        act_ms.triggered.connect(lambda: self.navigate_perspective.emit("messages", "" if data.get("is_infra") else nid, mid))
        act_in = menu.addAction("Vezi incidentele")
        act_in.triggered.connect(lambda: self.navigate_perspective.emit("incidents", "" if data.get("is_infra") else nid, mid))
        if not data.get("is_infra"):
            menu.addSeparator()
            act_cfg = menu.addAction("Configurează agentul")
            act_cfg.triggered.connect(lambda: self.configure_agent_requested.emit(nid))
        menu.exec(screen_pos)
