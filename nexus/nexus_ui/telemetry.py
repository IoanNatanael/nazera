"""Resource Monitor & Contextual Telemetry Bar/Popover (CPU, RAM, VRAM, Ollama, Codex, Bridge)."""

from __future__ import annotations

import subprocess
import threading
import urllib.request
from typing import Any

import psutil
from PySide6.QtCore import QObject, Qt, QTimer, Signal
from PySide6.QtWidgets import (
    QDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

import nexus_ollama
from nexus_orchestrator import find_codex
from nexus_ui.theme import (
    ACCENT_MINT,
    BG_SIDEBAR,
    BG_SURFACE,
    BORDER_SUBTLE,
    COLOR_ERR,
    COLOR_INFO,
    COLOR_WARN,
    TEXT_MUTED,
    TEXT_PRIMARY,
    TEXT_SECONDARY,
    svg_icon,
)


def _probe_gpu() -> dict[str, Any] | None:
    try:
        out = subprocess.check_output(
            [
                "nvidia-smi",
                "--query-gpu=name,memory.used,memory.total,utilization.gpu",
                "--format=csv,noheader,nounits",
            ],
            stderr=subprocess.DEVNULL,
            timeout=2,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        ).decode("utf-8", errors="replace").strip()
        if not out:
            return None
        parts = [p.strip() for p in out.splitlines()[0].split(",")]
        if len(parts) >= 4:
            return {
                "name": parts[0],
                "vram_used_gb": round(float(parts[1]) / 1024.0, 2),
                "vram_total_gb": round(float(parts[2]) / 1024.0, 2),
                "gpu_pct": int(float(parts[3])),
            }
    except Exception:
        pass
    return None


def _probe_ollama() -> tuple[bool, int]:
    try:
        req = urllib.request.Request(f"{nexus_ollama.OLLAMA_URL}/api/ps", method="GET")
        with urllib.request.urlopen(req, timeout=1.5) as resp:
            import json
            data = json.loads(resp.read().decode("utf-8", errors="replace"))
            return True, len(data.get("models") or [])
    except Exception:
        return False, 0


class TelemetryMonitor(QObject):
    """Lightweight background resource sampler."""

    updated = Signal(dict)

    def __init__(self, backend: Any, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self.backend = backend
        self.latest: dict[str, Any] = {}
        self._busy = False
        self._closed = False
        self._timer = QTimer(self)
        self._timer.setInterval(4000)
        self._timer.timeout.connect(self.sample_async)
        self._timer.start()
        self.destroyed.connect(self._on_destroyed)
        QTimer.singleShot(250, self.sample_async)

    def _on_destroyed(self) -> None:
        self._closed = True
        self._timer.stop()

    def sample_async(self) -> None:
        if self._busy:
            return
        self._busy = True

        def work() -> None:
            try:
                cpu_pct = psutil.cpu_percent(interval=None)
                vm = psutil.virtual_memory()
                ram_used = round(vm.used / (1024 ** 3), 1)
                ram_avail = round(vm.available / (1024 ** 3), 1)
                ram_total = round(vm.total / (1024 ** 3), 1)
                gpu = _probe_gpu()
                ollama_ok, ollama_loaded = _probe_ollama()
                try:
                    codex_exe = find_codex()
                except (ValueError, OSError):
                    codex_exe = None
                bridge_ok = self.backend.bridge is not None
                data = {
                    "cpu_pct": cpu_pct,
                    "ram_used_gb": ram_used,
                    "ram_avail_gb": ram_avail,
                    "ram_total_gb": ram_total,
                    "gpu": gpu,
                    "ollama_ok": ollama_ok,
                    "ollama_loaded": ollama_loaded,
                    "codex_ok": bool(codex_exe),
                    "codex_path": codex_exe or "Indisponibil",
                    "bridge_ok": bridge_ok,
                    "bridge_port": self.backend.port,
                }
                self.latest = data
                if not self._closed:
                    try:
                        self.updated.emit(data)
                    except RuntimeError:
                        pass
            finally:
                self._busy = False

        threading.Thread(target=work, daemon=True).start()


class TelemetryPopover(QDialog):
    """Clean contextual telemetry popup triggered from the bottom status bar."""

    def __init__(self, monitor: TelemetryMonitor, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.monitor = monitor
        self.setWindowTitle("Telemetrie sistem & servicii")
        self.setMinimumWidth(360)
        self.setStyleSheet(f"background-color: {BG_SIDEBAR}; color: {TEXT_PRIMARY};")

        lay = QVBoxLayout(self)
        lay.setContentsMargins(16, 14, 16, 14)
        lay.setSpacing(10)

        hdr = QLabel("Resurse & Servicii Detectate")
        hdr.setStyleSheet(f"font-size: 14px; font-weight: 600; color: {ACCENT_MINT};")
        lay.addWidget(hdr)

        grid = QGridLayout()
        grid.setHorizontalSpacing(14)
        grid.setVerticalSpacing(6)
        self.vals: dict[str, QLabel] = {}
        rows = [
            ("cpu", "CPU"),
            ("ram", "RAM (utilizată / disponibilă)"),
            ("gpu", "GPU"),
            ("vram", "VRAM (utilizată / disponibilă)"),
            ("ollama", "Ollama"),
            ("aml", "AML v1.0"),
            ("codex", "Codex CLI"),
            ("bridge", "Browser Bridge"),
        ]
        for idx, (k, label) in enumerate(rows):
            kl = QLabel(label)
            kl.setStyleSheet(f"color: {TEXT_SECONDARY}; font-size: 12px;")
            vl = QLabel("Indisponibil")
            vl.setStyleSheet("font-size: 12px; font-weight: 600;")
            grid.addWidget(kl, idx, 0)
            grid.addWidget(vl, idx, 1)
            self.vals[k] = vl
        lay.addLayout(grid)

        btn_row = QHBoxLayout()
        btn_row.addStretch(1)
        close_btn = QPushButton("Închide")
        close_btn.clicked.connect(self.accept)
        btn_row.addWidget(close_btn)
        lay.addLayout(btn_row)

        self.monitor.updated.connect(self.apply_data)
        if self.monitor.latest:
            self.apply_data(self.monitor.latest)

    def apply_data(self, d: dict[str, Any]) -> None:
        self.vals["cpu"].setText(f"{d.get('cpu_pct', 0):.0f}%")
        self.vals["ram"].setText(
            f"{d.get('ram_used_gb', 0)} GB / {d.get('ram_avail_gb', 0)} GB disp. (Total {d.get('ram_total_gb', 0)} GB)"
        )
        gpu = d.get("gpu")
        if gpu:
            self.vals["gpu"].setText(f"{gpu['name']} ({gpu['gpu_pct']}%)")
            avail_v = round(max(0.0, gpu["vram_total_gb"] - gpu["vram_used_gb"]), 2)
            self.vals["vram"].setText(f"{gpu['vram_used_gb']} GB / {avail_v} GB disp. (Total {gpu['vram_total_gb']} GB)")
        else:
            self.vals["gpu"].setText("Indisponibil")
            self.vals["vram"].setText("Indisponibil")

        self.vals["ollama"].setText(
            f"Activ ({d.get('ollama_loaded', 0)} modele în VRAM)" if d.get("ollama_ok") else "Oprit / Indisponibil"
        )
        if hasattr(self.monitor.backend, "aml_status_summary"):
            aml = self.monitor.backend.aml_status_summary()
            st_lbl = "Activ (Generic)" if aml.get("enabled") else "Oprit"
            self.vals["aml"].setText(
                f"{st_lbl} · {aml.get('default_model')} · {aml.get('checkpoint_count', 0)} checkpointuri"
            )
        else:
            self.vals["aml"].setText("Indisponibil")
        self.vals["codex"].setText("Detectat" if d.get("codex_ok") else "Indisponibil")
        self.vals["bridge"].setText(
            f"Activ :{d.get('bridge_port', 8765)}" if d.get("bridge_ok") else "Dezactivat"
        )


class StatusBar(QFrame):
    """Discrete bottom status bar with clickable Telemetry pill."""

    def __init__(self, monitor: TelemetryMonitor, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.monitor = monitor
        self.setObjectName("StatusBar")
        self.setFixedHeight(26)

        lay = QHBoxLayout(self)
        lay.setContentsMargins(12, 0, 12, 0)
        lay.setSpacing(10)

        self.msg_lbl = QLabel("Pregătit")
        self.msg_lbl.setStyleSheet(f"color: {TEXT_SECONDARY}; font-size: 11px;")
        lay.addWidget(self.msg_lbl, 1)

        self.telem_btn = QPushButton("CPU — · RAM — · VRAM —")
        self.telem_btn.setObjectName("GhostBtn")
        self.telem_btn.setIcon(svg_icon("cpu", ACCENT_MINT, 13))
        self.telem_btn.setStyleSheet(f"color: {TEXT_SECONDARY}; font-size: 11px; padding: 2px 6px;")
        self.telem_btn.clicked.connect(self._open_popover)
        lay.addWidget(self.telem_btn)

        self.monitor.updated.connect(self._on_telemetry)

    def set_message(self, msg: str) -> None:
        self.msg_lbl.setText(msg)

    def _on_telemetry(self, d: dict[str, Any]) -> None:
        cpu = f"{d.get('cpu_pct', 0):.0f}%"
        ram = f"{d.get('ram_used_gb', 0)}/{d.get('ram_total_gb', 0)}G"
        gpu = d.get("gpu")
        vram = f"{gpu['vram_used_gb']}/{gpu['vram_total_gb']}G" if gpu else "N/A"
        ol = "Ollama OK" if d.get("ollama_ok") else "Ollama OFF"
        self.telem_btn.setText(f"CPU {cpu} · RAM {ram} · VRAM {vram} · {ol}")

    def _open_popover(self) -> None:
        dlg = TelemetryPopover(self.monitor, self)
        dlg.exec()
