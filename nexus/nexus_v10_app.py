"""NEXUS v0.10.0 — Operations Studio (PySide6) Entry Point."""

from __future__ import annotations

import argparse
from pathlib import Path
import sys

from PySide6.QtCore import QTimer, Qt
from PySide6.QtWidgets import QApplication

from nexus_paths import ensure_migrated_user_data
from nexus_ui.backend import BackendAdapter
from nexus_ui.main_window import NexusMainWindow
from nexus_ui.theme import build_stylesheet, pick_ui_font


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="NEXUS v0.10.0 — Operations Studio")
    parser.add_argument("--handoff-root", default=None)
    parser.add_argument("--data-root", default=None)
    parser.add_argument("--aml-root", default=None)
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--no-bridge", action="store_true")
    parser.add_argument("--smoke", action="store_true")
    args = parser.parse_args(argv)

    base = Path(__file__).resolve().parent
    if args.smoke:
        if not args.handoff_root or not args.data_root:
            print("Smoke mode requires isolated --handoff-root and --data-root.", file=sys.stderr)
            return 2
        handoff_root = Path(args.handoff_root)
        data_root = Path(args.data_root)
        if handoff_root.resolve() == (base / "handoff-data").resolve() or data_root.resolve() == (base / "orchestrator-data").resolve():
            print("Smoke mode requires isolated --handoff-root and --data-root.", file=sys.stderr)
            return 2
        aml_root = Path(args.aml_root) if args.aml_root else (data_root.resolve().parent / "aml-data")
    elif args.handoff_root and args.data_root:
        handoff_root = Path(args.handoff_root)
        data_root = Path(args.data_root)
        aml_root = Path(args.aml_root) if args.aml_root else (data_root.resolve().parent / "aml-data")
    else:
        paths = ensure_migrated_user_data(base)
        handoff_root = Path(args.handoff_root) if args.handoff_root else paths["handoff_root"]
        data_root = Path(args.data_root) if args.data_root else paths["data_root"]
        aml_root = Path(args.aml_root) if args.aml_root else paths["aml_root"]

    QApplication.setHighDpiScaleFactorRoundingPolicy(Qt.HighDpiScaleFactorRoundingPolicy.PassThrough)
    app = QApplication(sys.argv if argv is None else ["nexus_v10_app.py", *argv])
    app.setApplicationName("NEXUS Operations Studio")
    app.setFont(pick_ui_font())
    app.setStyleSheet(build_stylesheet())

    backend = BackendAdapter(
        handoff_root=handoff_root,
        data_root=data_root,
        aml_root=aml_root,
        port=args.port,
        start_bridge=not args.no_bridge,
    )
    win = NexusMainWindow(backend)
    win.show()

    if args.smoke:
        QTimer.singleShot(350, app.quit)

    rc = app.exec()
    backend.close()
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
