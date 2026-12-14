"""Graphite & Mint Design System, QSS stylesheet, and Lucide-style SVG icons."""

from __future__ import annotations

from PySide6.QtCore import QByteArray, QSize, Qt
from PySide6.QtGui import QColor, QFont, QFontDatabase, QIcon, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer

# Design Tokens
BG_MAIN = "#141719"
BG_RAIL = "#101315"
BG_SIDEBAR = "#181C1E"
BG_SURFACE = "#202628"
BG_COMPOSER = "#23292B"
BG_USER_MSG = "#29463D"
BG_HOVER = "#262D30"
BG_SELECTED = "#1E2D29"

ACCENT_MINT = "#9CE1C4"
ACCENT_MINT_DARK = "#1E3A31"
TEXT_PRIMARY = "#E8EEEB"
TEXT_SECONDARY = "#9AA8A5"
TEXT_MUTED = "#6F7D7A"

COLOR_INFO = "#9EBAD9"
COLOR_WARN = "#E3BA76"
COLOR_ERR = "#EE9595"
BORDER_SUBTLE = "#283033"
BORDER_FOCUS = "#466B5E"

# Lucide-style 24x24 SVG paths (stroke-based, clean vector icons)
_SVG_PATHS: dict[str, str] = {
    "overview": '<rect x="3" y="3" width="7" height="7" rx="1.5"/><rect x="14" y="3" width="7" height="7" rx="1.5"/><rect x="3" y="14" width="7" height="7" rx="1.5"/><rect x="14" y="14" width="7" height="7" rx="1.5"/>',
    "missions": '<path d="M9 11l3 3L22 4"/><path d="M21 12v7a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h11"/>',
    "agent": '<path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"/>',
    "activity": '<polyline points="22 12 18 12 15 21 9 3 6 12 2 12"/>',
    "team": '<path d="M17 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/><path d="M23 21v-2a4 4 0 0 0-3-3.87"/><path d="M16 3.13a4 4 0 0 1 0 7.75"/>',
    "settings": '<circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 1 1-2.83 2.83l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 0 1-4 0v-.09A1.65 1.65 0 0 0 9 19.4a1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 1 1-2.83-2.83l.06-.06a1.65 1.65 0 0 0 .33-1.82 1.65 1.65 0 0 0-1.51-1H3a2 2 0 0 1 0-4h.09A1.65 1.65 0 0 0 4.6 9a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 1 1 2.83-2.83l.06.06a1.65 1.65 0 0 0 1.82.33H9a1.65 1.65 0 0 0 1-1.51V3a2 2 0 0 1 4 0v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 1 1 2.83 2.83l-.06.06a1.65 1.65 0 0 0-.33 1.82V9a1.65 1.65 0 0 0 1.51 1H21a2 2 0 0 1 0 4h-.09a1.65 1.65 0 0 0-1.51 1z"/>',
    "play": '<polygon points="6 3 20 12 6 21 6 3"/>',
    "pause": '<rect x="6" y="4" width="4" height="16"/><rect x="14" y="4" width="4" height="16"/>',
    "stop": '<rect x="5" y="5" width="14" height="14" rx="2"/>',
    "send": '<line x1="12" y1="19" x2="12" y2="5"/><polyline points="5 12 12 5 19 12"/>',
    "plus": '<line x1="12" y1="5" x2="12" y2="19"/><line x1="5" y1="12" x2="19" y2="12"/>',
    "search": '<circle cx="11" cy="11" r="8"/><line x1="21" y1="21" x2="16.65" y2="16.65"/>',
    "paperclip": '<path d="M21.44 11.05l-9.19 9.19a6 6 0 0 1-8.49-8.49l9.19-9.19a4 4 0 0 1 5.66 5.66l-9.2 9.19a2 2 0 0 1-2.83-2.83l8.49-8.48"/>',
    "copy": '<rect x="9" y="9" width="13" height="13" rx="2"/><path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1"/>',
    "trash": '<polyline points="3 6 5 6 21 6"/><path d="M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6m3 0V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2"/>',
    "archive": '<polyline points="21 8 21 21 3 21 3 8"/><rect x="1" y="3" width="22" height="5"/><line x1="10" y1="12" x2="14" y2="12"/>',
    "terminal": '<polyline points="4 17 10 11 4 5"/><line x1="12" y1="19" x2="20" y2="19"/>',
    "chevron-down": '<polyline points="6 9 12 15 18 9"/>',
    "chevron-up": '<polyline points="18 15 12 9 6 15"/>',
    "chevron-right": '<polyline points="9 18 15 12 9 6"/>',
    "sidebar": '<rect x="3" y="3" width="18" height="18" rx="2"/><line x1="9" y1="3" x2="9" y2="21"/>',
    "more": '<circle cx="12" cy="12" r="1"/><circle cx="19" cy="12" r="1"/><circle cx="5" cy="12" r="1"/>',
    "cpu": '<rect x="4" y="4" width="16" height="16" rx="2"/><rect x="9" y="9" width="6" height="6"/><line x1="9" y1="1" x2="9" y2="4"/><line x1="15" y1="1" x2="15" y2="4"/><line x1="9" y1="20" x2="9" y2="23"/><line x1="15" y1="20" x2="15" y2="23"/><line x1="20" y1="9" x2="23" y2="9"/><line x1="20" y1="14" x2="23" y2="14"/><line x1="1" y1="9" x2="4" y2="9"/><line x1="1" y1="14" x2="4" y2="14"/>',
    "refresh": '<polyline points="23 4 23 10 17 10"/><path d="M20.49 15a9 9 0 1 1-2.12-9.36L23 10"/>',
    "shield": '<path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/>',
    "download": '<path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><polyline points="7 10 12 15 17 10"/><line x1="12" y1="15" x2="12" y2="3"/>',
    "arrow-down": '<line x1="12" y1="5" x2="12" y2="19"/><polyline points="19 12 12 19 5 12"/>',
}

_ICON_CACHE: dict[tuple[str, str, int], QIcon] = {}


def svg_icon(name: str, color: str = TEXT_SECONDARY, size: int = 18) -> QIcon:
    """Render a crisp Lucide-style vector icon to QIcon."""
    key = (name, color, size)
    if key in _ICON_CACHE:
        return _ICON_CACHE[key]
    body = _SVG_PATHS.get(name, _SVG_PATHS["overview"])
    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{size}" height="{size}" '
        f'viewBox="0 0 24 24" fill="none" stroke="{color}" '
        f'stroke-width="1.85" stroke-linecap="round" stroke-linejoin="round">{body}</svg>'
    )
    renderer = QSvgRenderer(QByteArray(svg.encode("utf-8")))
    pm = QPixmap(QSize(size * 2, size * 2))
    pm.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pm)
    renderer.render(painter)
    painter.end()
    pm.setDevicePixelRatio(2.0)
    icon = QIcon(pm)
    _ICON_CACHE[key] = icon
    return icon


def pick_ui_font() -> QFont:
    """Select Segoe UI Variable, Inter, or Segoe UI."""
    families = set(QFontDatabase.families())
    for cand in ("Segoe UI Variable Text", "Segoe UI Variable", "Inter", "Segoe UI"):
        if cand in families:
            return QFont(cand, 10)
    return QFont("Segoe UI", 10)


def build_stylesheet() -> str:
    """Return the global Graphite & Mint QSS stylesheet."""
    return f"""
    QMainWindow, QWidget {{
        background-color: {BG_MAIN};
        color: {TEXT_PRIMARY};
        font-family: "Segoe UI Variable Text", "Segoe UI Variable", "Inter", "Segoe UI", sans-serif;
        font-size: 13px;
    }}
    QLabel {{
        background-color: transparent;
    }}
    QFrame#ActivityRail {{
        background-color: {BG_RAIL};
        border-right: 1px solid {BORDER_SUBTLE};
    }}
    QFrame#ContextSidebar {{
        background-color: {BG_SIDEBAR};
        border-right: 1px solid {BORDER_SUBTLE};
    }}
    QFrame#TopBar {{
        background-color: {BG_MAIN};
        border-bottom: 1px solid {BORDER_SUBTLE};
    }}
    QFrame#StatusBar {{
        background-color: {BG_RAIL};
        border-top: 1px solid {BORDER_SUBTLE};
    }}
    QFrame#InspectorPanel {{
        background-color: {BG_SIDEBAR};
        border-left: 1px solid {BORDER_SUBTLE};
    }}
    QFrame#ConsoleDrawer {{
        background-color: {BG_RAIL};
        border-top: 1px solid {BORDER_SUBTLE};
    }}
    QFrame#ComposerBox {{
        background-color: {BG_COMPOSER};
        border: 1px solid {BORDER_SUBTLE};
        border-radius: 14px;
    }}
    QFrame#ComposerBox:focus-within {{
        border: 1px solid {BORDER_FOCUS};
    }}
    QSplitter::handle {{
        background-color: {BORDER_SUBTLE};
    }}
    QSplitter::handle:horizontal {{
        width: 1px;
    }}
    QSplitter::handle:vertical {{
        height: 10px;
        background-color: {BG_SELECTED};
    }}
    QSplitter::handle:vertical:hover {{
        background-color: {ACCENT_MINT};
    }}
    QPushButton {{
        background-color: {BG_SURFACE};
        color: {TEXT_PRIMARY};
        border: 1px solid {BORDER_SUBTLE};
        border-radius: 7px;
        padding: 5px 11px;
    }}
    QPushButton:hover {{
        background-color: {BG_HOVER};
        border-color: #364145;
    }}
    QPushButton:pressed {{
        background-color: #1A2022;
    }}
    QPushButton:disabled {{
        color: {TEXT_MUTED};
        background-color: #181C1E;
    }}
    QPushButton#PrimaryBtn {{
        background-color: {ACCENT_MINT};
        color: {BG_RAIL};
        border: none;
        font-weight: 600;
    }}
    QPushButton#PrimaryBtn:hover {{
        background-color: #B2EAD1;
    }}
    QPushButton#DangerBtn {{
        background-color: #311D1E;
        color: {COLOR_ERR};
        border: 1px solid #4A282A;
    }}
    QPushButton#DangerBtn:hover {{
        background-color: #3E2325;
    }}
    QPushButton#GhostBtn {{
        background-color: transparent;
        border: none;
        color: {TEXT_SECONDARY};
        padding: 4px 8px;
    }}
    QPushButton#GhostBtn:hover {{
        background-color: {BG_SURFACE};
        color: {TEXT_PRIMARY};
    }}
    QLineEdit, QPlainTextEdit, QTextEdit {{
        background-color: {BG_COMPOSER};
        color: {TEXT_PRIMARY};
        border: 1px solid {BORDER_SUBTLE};
        border-radius: 7px;
        padding: 5px 9px;
        selection-background-color: {ACCENT_MINT_DARK};
        selection-color: {TEXT_PRIMARY};
    }}
    QLineEdit:focus, QPlainTextEdit:focus, QTextEdit:focus {{
        border-color: {BORDER_FOCUS};
    }}
    QListWidget, QTreeWidget {{
        background-color: transparent;
        border: none;
        outline: none;
    }}
    QListWidget::item {{
        padding: 6px 8px;
        border-radius: 7px;
        margin: 1px 0px;
    }}
    QListWidget::item:hover {{
        background-color: {BG_HOVER};
    }}
    QListWidget::item:selected {{
        background-color: {BG_SELECTED};
        color: {TEXT_PRIMARY};
    }}
    QTabWidget::pane {{
        border: none;
        border-top: 1px solid {BORDER_SUBTLE};
    }}
    QTabBar::tab {{
        background-color: transparent;
        color: {TEXT_SECONDARY};
        padding: 6px 10px;
        border: none;
        border-bottom: 2px solid transparent;
    }}
    QTabBar::tab:selected {{
        color: {ACCENT_MINT};
        border-bottom: 2px solid {ACCENT_MINT};
    }}
    QTabBar::tab:hover:!selected {{
        color: {TEXT_PRIMARY};
    }}
    QMenu {{
        background-color: {BG_SIDEBAR};
        color: {TEXT_PRIMARY};
        border: 1px solid {BORDER_SUBTLE};
        border-radius: 8px;
        padding: 4px;
    }}
    QMenu::item {{
        padding: 6px 14px;
        border-radius: 5px;
    }}
    QMenu::item:selected {{
        background-color: {BG_SELECTED};
        color: {ACCENT_MINT};
    }}
    QScrollBar:vertical {{
        background: transparent;
        width: 8px;
        margin: 0px;
    }}
    QScrollBar::handle:vertical {{
        background: #2C3437;
        min-height: 24px;
        border-radius: 4px;
    }}
    QScrollBar::handle:vertical:hover {{
        background: #3D484C;
    }}
    QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
        height: 0px;
    }}
    QScrollBar:horizontal {{
        background: transparent;
        height: 8px;
    }}
    QScrollBar::handle:horizontal {{
        background: #2C3437;
        min-width: 24px;
        border-radius: 4px;
    }}
    QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{
        width: 0px;
    }}
    QToolTip {{
        background-color: {BG_SURFACE};
        color: {TEXT_PRIMARY};
        border: 1px solid {BORDER_SUBTLE};
        border-radius: 5px;
        padding: 4px 8px;
    }}
    """
