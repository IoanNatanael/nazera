"""Shared, presentation-only quota panel for Settings and Operational Center."""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QBoxLayout, QHBoxLayout, QLabel, QProgressBar, QVBoxLayout, QWidget

from nexus_ui.quota_display import quota_details
from nexus_ui.theme import ACCENT_MINT, BORDER_SUBTLE, TEXT_PRIMARY, TEXT_SECONDARY


class QuotaPanel(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAccessibleName('Limite Codex')
        self.setStyleSheet('QuotaPanel, QWidget#QuotaWindow { background: transparent; border: none; }')
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 4, 0, 4)
        root.setSpacing(8)
        title = QLabel('Limite Codex')
        title.setStyleSheet(f'color: {TEXT_SECONDARY}; font-size: 12px; font-weight: 600;')
        root.addWidget(title)
        self._layout = QBoxLayout(QBoxLayout.Direction.TopToBottom)
        self._layout.setSpacing(18)
        root.addLayout(self._layout)
        self._widgets = []
        self._last = None
        for row in quota_details(None):
            section = QWidget()
            section.setObjectName('QuotaWindow')
            section.setAccessibleName(f'Cotă Codex {row.label}')
            layout = QVBoxLayout(section)
            layout.setContentsMargins(0, 0, 0, 0)
            layout.setSpacing(4)
            top = QHBoxLayout()
            label = QLabel(row.label)
            label.setStyleSheet(f'color: {TEXT_PRIMARY}; font-size: 13px; font-weight: 600;')
            top.addWidget(label, 1)
            value = QLabel('—')
            value.setStyleSheet(f'color: {ACCENT_MINT}; font-size: 15px; font-weight: 600;')
            top.addWidget(value)
            layout.addLayout(top)
            bar = QProgressBar()
            bar.setRange(0, 100)
            bar.setTextVisible(False)
            bar.setFixedHeight(4)
            bar.setAccessibleName(f'Procent disponibil {row.label}')
            bar.setStyleSheet(f'QProgressBar {{ background: {BORDER_SUBTLE}; border: none; border-radius: 2px; }}'
                              f'QProgressBar::chunk {{ background: {ACCENT_MINT}; border-radius: 2px; }}')
            layout.addWidget(bar)
            reset = QLabel()
            reset.setTextFormat(Qt.TextFormat.PlainText)
            reset.setWordWrap(True)
            reset.setStyleSheet(f'color: {TEXT_SECONDARY}; font-size: 12px;')
            layout.addWidget(reset)
            self._layout.addWidget(section, 1)
            self._widgets.append((section, value, bar, reset))
        self.set_rows(quota_details(None))

    def resizeEvent(self, event):
        super().resizeEvent(event)
        direction = QBoxLayout.Direction.LeftToRight if event.size().width() >= 440 else QBoxLayout.Direction.TopToBottom
        if self._layout.direction() != direction:
            self._layout.setDirection(direction)

    def set_rows(self, rows):
        if rows == self._last:
            return
        self._last = rows
        for (section, value, bar, reset), row in zip(self._widgets, rows):
            value.setText('—' if row.remaining is None else f'{row.remaining}%')
            bar.setVisible(row.remaining is not None)
            if row.remaining is not None:
                bar.setValue(row.remaining)
            reset.setText(row.message)
            section.setToolTip(row.tooltip)
            section.setAccessibleDescription(row.summary)
