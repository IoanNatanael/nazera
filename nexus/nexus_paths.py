"""NEXUS User Data Separation & Non-Destructive Legacy Migration."""

from __future__ import annotations

import json
import os
from pathlib import Path
import shutil
import sqlite3
import time

APP_DIR = Path(__file__).resolve().parent


def resolve_user_data_root(explicit_root: str | Path | None = None) -> Path:
    """Resolve persistent user data directory strictly outside the application directory."""
    if explicit_root is not None:
        target = Path(explicit_root).resolve()
    elif os.environ.get("NEXUS_USER_DATA_DIR"):
        target = Path(os.environ["NEXUS_USER_DATA_DIR"]).resolve()
    else:
        base = Path(os.environ.get("LOCALAPPDATA") or Path.home()).resolve()
        target = base / "NEXUS"

    app_res = APP_DIR.resolve()
    if target == app_res or app_res in target.parents:
        raise ValueError(
            f"Directorul de date utilizator ({target}) trebuie să fie separat de directorul aplicației ({app_res})."
        )

    for sub in ("orchestrator-data", "handoff-data", "aml-data"):
        (target / sub).mkdir(parents=True, exist_ok=True)
    return target


def _backup_sqlite_if_needed(src_db: Path, dst_db: Path) -> bool:
    """Safely migrate a SQLite DB using sqlite3 backup API without modifying src."""
    if not src_db.is_file() or dst_db.exists():
        return False
    dst_db.parent.mkdir(parents=True, exist_ok=True)
    tmp_db = dst_db.with_suffix(".migrating.tmp")
    src_conn = sqlite3.connect(str(src_db))
    dst_conn = sqlite3.connect(str(tmp_db))
    try:
        src_conn.backup(dst_conn)
        chk = dst_conn.execute("PRAGMA integrity_check").fetchone()[0]
        if chk != "ok":
            raise RuntimeError(f"Verificare integritate SQLite eșuată la migrarea {src_db.name}: {chk}")
    finally:
        dst_conn.close()
        src_conn.close()
    tmp_db.replace(dst_db)
    return True


def ensure_migrated_user_data(
    app_dir: Path | None = None,
    user_data_root: str | Path | None = None,
) -> dict[str, Path]:
    """Migrate legacy SQLite DBs & artifacts from app_dir into separated user_data_root non-destructively."""
    app_root = Path(app_dir).resolve() if app_dir else APP_DIR
    ud = resolve_user_data_root(user_data_root)

    data_root = ud / "orchestrator-data"
    handoff_root = ud / "handoff-data"
    aml_root = ud / "aml-data"

    migrated: list[str] = []
    if _backup_sqlite_if_needed(app_root / "orchestrator-data" / "nexus_v09.sqlite3", data_root / "nexus_v09.sqlite3"):
        migrated.append("orchestrator-data/nexus_v09.sqlite3")
    if _backup_sqlite_if_needed(app_root / "handoff-data" / "handoff.sqlite3", handoff_root / "handoff.sqlite3"):
        migrated.append("handoff-data/handoff.sqlite3")

    legacy_artifacts = app_root / "orchestrator-data" / "artifacts"
    target_artifacts = data_root / "artifacts"
    if legacy_artifacts.is_dir():
        copied_any = False
        for src_f in legacy_artifacts.rglob("*"):
            if src_f.is_file():
                rel = src_f.relative_to(legacy_artifacts)
                dst_f = target_artifacts / rel
                if not dst_f.exists():
                    dst_f.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(src_f, dst_f)
                    copied_any = True
        if copied_any:
            migrated.append("orchestrator-data/artifacts")

    state_file = ud / "MIGRATION_STATE.json"
    if migrated or not state_file.is_file():
        payload = {
            "app_dir": str(app_root),
            "user_data_root": str(ud),
            "migrated_at": time.time(),
            "migrated_items": migrated,
        }
        state_file.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")

    return {
        "user_data_root": ud,
        "data_root": data_root,
        "handoff_root": handoff_root,
        "aml_root": aml_root,
    }
