"""One-command split browser launcher for NEXUS:
- Brave izolat: ChatGPT worker/reviewer tabs + COORDONATOR (NAZIR)
- Chrome izolat: DOT-WORKER only

Reads mapped URLs read-only from handoff.sqlite3 so rotated chats stay up to date.
"""
from __future__ import annotations

import argparse
import os
import shutil
import sqlite3
import subprocess
import sys
from pathlib import Path

from nexus_paths import resolve_user_data_root

BASE_DIR = Path(__file__).resolve().parent
CHROME_ROLES = frozenset({"DOT-WORKER"})
BRAVE_TAB_ORDER = (
    "WORKER_GPT_I",
    "WORKER_GPT_II",
    "SECURITY",
    "ARHITECT_I",
    "ARHITECT_II",
    "DESIGNER",
    "KNOWLEDGE",
    "COORDONATOR",
)


def find_browser_exe(kind: str) -> str | None:
    if kind == "brave":
        cands = [
            shutil.which("brave"),
            shutil.which("brave-browser"),
            os.path.expandvars(r"%ProgramFiles%\BraveSoftware\Brave-Browser\Application\brave.exe"),
            os.path.expandvars(r"%LocalAppData%\BraveSoftware\Brave-Browser\Application\brave.exe"),
        ]
    else:
        cands = [
            shutil.which("chrome"),
            shutil.which("google-chrome"),
            os.path.expandvars(r"%ProgramFiles%\Google\Chrome\Application\chrome.exe"),
            os.path.expandvars(r"%LocalAppData%\Google\Chrome\Application\chrome.exe"),
        ]
    for c in cands:
        if c and os.path.isfile(c):
            return c
    return None


def resolve_prof_dir(kind: str, *, base_dir: Path = BASE_DIR, data_root: Path | None = None) -> Path:
    parent_prof = (base_dir.parent / f"browser-profile-{kind}").resolve()
    legacy_prof = (base_dir / f"browser-profile-{kind}").resolve()
    if parent_prof.is_dir():
        return parent_prof
    if legacy_prof.is_dir():
        return legacy_prof
    root = data_root if data_root is not None else resolve_user_data_root()
    return (Path(root).resolve() / f"browser-profile-{kind}").resolve()


def read_mapped_urls(handoff_db: Path) -> dict[str, str]:
    if not handoff_db.is_file():
        return {}
    con = sqlite3.connect(f"file:{handoff_db}?mode=ro", uri=True)
    try:
        rows = con.execute("SELECT role, url FROM agents").fetchall()
        return {str(r): str(u).strip() for r, u in rows if r and u and str(u).strip()}
    finally:
        con.close()


def split_urls(mapping: dict[str, str]) -> tuple[list[str], list[str]]:
    brave_pairs: list[tuple[str, str]] = []
    chrome_urls: list[str] = []
    for role, raw_url in mapping.items():
        if role.startswith("CODEX") or not raw_url:
            continue
        url = raw_url.strip()
        if not url.startswith(("https://", "http://")):
            continue
        if role in CHROME_ROLES:
            chrome_urls.append(url)
        else:
            brave_pairs.append((role, url))
    order_idx = {r: i for i, r in enumerate(BRAVE_TAB_ORDER)}
    brave_pairs.sort(key=lambda item: (order_idx.get(item[0], len(order_idx)), item[0]))
    return [u for _, u in brave_pairs], chrome_urls


def close_isolated_browser(kind: str, prof_dir: Path) -> int:
    if os.name != "nt":
        return 0
    proc_name = "brave.exe" if kind == "brave" else "chrome.exe"
    prof_str = str(prof_dir.resolve()).replace("'", "''")
    ps_script = (
        f"$target = '{prof_str}'; "
        f"$procs = Get-CimInstance Win32_Process -Filter \"Name='{proc_name}'\" "
        f"| Where-Object {{ $_.CommandLine -and $_.CommandLine.IndexOf($target, [System.StringComparison]::OrdinalIgnoreCase) -ge 0 }}; "
        f"$count = @($procs).Count; "
        f"foreach ($p in $procs) {{ Stop-Process -Id $p.ProcessId -Force -ErrorAction SilentlyContinue }}; "
        f"Write-Output $count"
    )
    try:
        res = subprocess.run(
            ["powershell", "-NoProfile", "-Command", ps_script],
            capture_output=True, text=True, timeout=8,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        return int((res.stdout or "0").strip().splitlines()[-1]) if (res.stdout or "").strip() else 0
    except Exception:
        return 0


def launch_split(
    *,
    base_dir: Path = BASE_DIR,
    data_root: Path | None = None,
    restart: bool = True,
    popen=subprocess.Popen,
    find_exe=find_browser_exe,
    close_fn=close_isolated_browser,
) -> dict[str, int]:
    root = data_root if data_root is not None else resolve_user_data_root()
    handoff_db = Path(root) / "handoff-data" / "handoff.sqlite3"
    brave_urls, chrome_urls = split_urls(read_mapped_urls(handoff_db))
    ext_dir = (base_dir / "browser_bridge").resolve()
    launched = {"brave": 0, "chrome": 0}
    for kind, urls in (("brave", brave_urls), ("chrome", chrome_urls)):
        if not urls:
            continue
        exe = find_exe(kind)
        if not exe:
            continue
        prof_dir = resolve_prof_dir(kind, base_dir=base_dir, data_root=root)
        prof_dir.mkdir(parents=True, exist_ok=True)
        if restart:
            close_fn(kind, prof_dir)
        cmd = [
            exe,
            f"--user-data-dir={prof_dir}",
            f"--load-extension={ext_dir}",
            "--process-per-site",
            "--no-first-run",
            "--no-default-browser-check",
            "--disable-session-crashed-bubble",
            "--hide-crash-restore-bubble",
            "--new-window",
            *urls,
        ]
        popen(cmd, close_fds=True)
        launched[kind] = len(urls)
    return launched


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Open NEXUS ChatGPT tabs in Brave and DOT-WORKER in Chrome.")
    parser.add_argument("--no-restart", action="store_true", help="Do not close existing isolated browser instances first.")
    args = parser.parse_args(argv)
    res = launch_split(restart=not args.no_restart)
    print(f"Brave: {res['brave']} taburi ChatGPT | Chrome: {res['chrome']} tab DOT-WORKER")
    return 0 if (res["brave"] or res["chrome"]) else 1


if __name__ == "__main__":
    raise SystemExit(main())
