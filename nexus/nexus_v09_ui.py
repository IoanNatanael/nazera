"""NEXUS v0.9 · Operations Studio — Graphite & Mint HiDPI UI with full Autopilot."""
import argparse
import os
from pathlib import Path
import queue
import subprocess
import sys
import threading
import time
import tkinter as tk
from tkinter import filedialog, messagebox, simpledialog, ttk
import webbrowser

from nexus_chat_page import ChatOllamaPage
from nexus_paths import ensure_migrated_user_data
from nexus_conversations import Desk, ROLES, valid_url
from nexus_governance import preflight_local_execution
from aml.operation_actions import withdrawn_uncertain_authorized
from nexus_local_agent import run_ollama_local_agent, decode_local_text
from nexus_ollama import (
    COORDINATOR_PROTOCOL,
    DEFAULT_MODEL,
    extract_missions,
    list_models,
)
from nexus_orchestrator import (
    AutopilotController,
    LocalBridgeServer,
    OrchestratorStore,
    VALID_SANDBOXES,
    DEFAULT_NEMOTRON_MODEL,
    find_codex,
    nemotron_authorization_error,
    persist_nemotron_event,
    run_codex_mission, manual_codex_allowed,
)

# Graphite & Mint Palette
BG = '#141719'
SIDE = '#101315'
PANEL = '#1b2022'
INPUT = '#23292b'
LINE = '#303638'
FG = '#e8eeeb'
MUTED = '#9aa8a5'
MINT = '#9ce1c4'
MINT_HOVER = '#7fd4b1'
DARK = '#10251e'
AMBER = '#e3ba76'
RED = '#ee9595'
BLUE = '#a4c6e7'
CONSOLE_BG = '#0c0f10'

BROWSER_MODES = ('Brave izolat (RAM redus)', 'Chrome izolat (RAM redus)', 'Browser normal')
STATE_LABELS = {
    'PENDING_APPROVAL': 'De aprobat',
    'APPROVED': 'Aprobată',
    'DISPATCHED': 'În execuție',
    'RESULT_READY': 'Rezultat gata',
    'REPORTED': 'Raportată',
    'FAILED': 'Eșuată',
    'BLOCKED': 'Blocată',
}


def _enable_windows_hidpi():
    if sys.platform != 'win32':
        return
    try:
        import ctypes
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        try:
            import ctypes
            ctypes.windll.user32.SetProcessDPIAware()
        except Exception:
            pass


def _enable_dark_titlebar(win):
    if sys.platform != 'win32':
        return
    try:
        import ctypes
        win.update_idletasks()
        hwnd = ctypes.windll.user32.GetParent(win.winfo_id())
        val = ctypes.c_int(1)
        ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, 20, ctypes.byref(val), ctypes.sizeof(val))
    except Exception:
        pass


def _find_browser_exe(kind):
    if kind == 'brave':
        candidates = [
            Path(os.environ.get('ProgramFiles', '')) / 'BraveSoftware/Brave-Browser/Application/brave.exe',
            Path(os.environ.get('ProgramFiles(x86)', '')) / 'BraveSoftware/Brave-Browser/Application/brave.exe',
            Path(os.environ.get('LocalAppData', '')) / 'BraveSoftware/Brave-Browser/Application/brave.exe',
        ]
    elif kind == 'chrome':
        candidates = [
            Path(os.environ.get('ProgramFiles', '')) / 'Google/Chrome/Application/chrome.exe',
            Path(os.environ.get('ProgramFiles(x86)', '')) / 'Google/Chrome/Application/chrome.exe',
            Path(os.environ.get('LocalAppData', '')) / 'Google/Chrome/Application/chrome.exe',
        ]
    else:
        return None
    for p in candidates:
        if p.is_file():
            return str(p)
    return None


def main():
    _enable_windows_hidpi()

    p = argparse.ArgumentParser(description='NEXUS v0.9 · Operations Studio')
    p.add_argument('--handoff-root', default=None)
    p.add_argument('--data-root', default=None)
    p.add_argument('--port', type=int, default=8765)
    p.add_argument('--no-bridge', action='store_true')
    p.add_argument('--smoke', action='store_true', help='Start UI in isolated smoke-test mode')
    args = p.parse_args()

    if args.smoke:
        if not args.handoff_root or not args.data_root:
            p.error('Smoke mode requires non-existent isolated directories')
        handoff_root = Path(args.handoff_root).resolve()
        data_root = Path(args.data_root).resolve()
        if handoff_root.exists() or data_root.exists():
            p.error('Smoke mode requires non-existent isolated directories')
    else:
        paths = ensure_migrated_user_data()
        handoff_root = Path(args.handoff_root).resolve() if args.handoff_root else paths['handoff_root']
        data_root = Path(args.data_root).resolve() if args.data_root else paths['data_root']

    desk = Desk(handoff_root)
    store = OrchestratorStore(data_root)
    ui_queue = queue.Queue()

    app = tk.Tk()
    app.title('NEXUS · Operations Studio (v0.9)')
    app.geometry('1280x860')
    app.minsize(1020, 700)
    app.configure(bg=BG)
    _enable_dark_titlebar(app)

    # Crisp Graphite & Mint ttk styling
    style = ttk.Style(app)
    style.theme_use('clam')
    style.configure(
        'Nexus.Treeview',
        background=BG,
        fieldbackground=BG,
        foreground=FG,
        borderwidth=0,
        relief='flat',
        rowheight=32,
        font=('Segoe UI', 10),
    )
    style.configure(
        'Nexus.Treeview.Heading',
        background=PANEL,
        foreground=MUTED,
        borderwidth=0,
        padding=(8, 6),
        font=('Segoe UI', 9, 'bold'),
    )
    style.map('Nexus.Treeview', background=[('selected', '#1e352d')], foreground=[('selected', FG)])
    style.configure(
        'TCombobox',
        fieldbackground=INPUT,
        background=INPUT,
        foreground=FG,
        arrowcolor=MINT,
        borderwidth=0,
        padding=5,
    )
    style.map('TCombobox', fieldbackground=[('readonly', INPUT)], selectbackground=[('readonly', INPUT)])

    def lbl(parent, text='', size=10, color=FG, bold=False, bg=BG, **kw):
        return tk.Label(
            parent, text=text, bg=bg, fg=color, font=('Segoe UI', size, 'bold' if bold else 'normal'),
            anchor='w', justify='left', **kw,
        )

    def hline(parent, bg=LINE):
        return tk.Frame(parent, bg=bg, height=1, bd=0, highlightthickness=0)

    def safe(fn):
        def call():
            try:
                fn()
            except Exception as exc:
                messagebox.showerror('NEXUS · Operations Studio', str(exc), parent=app)
        return call

    def btn(parent, text, fn, variant='secondary', pack_side='left', padx=(0, 8)):
        styles = {
            'primary': (MINT, DARK, MINT_HOVER),
            'amber': (AMBER, '#211809', '#d4a65e'),
            'secondary': (INPUT, FG, '#2c3336'),
            'ghost': (PANEL, MUTED, INPUT),
        }
        bg_c, fg_c, hover_c = styles[variant]
        b = tk.Button(
            parent,
            text=text,
            command=safe(fn),
            bg=bg_c,
            fg=fg_c,
            activebackground=hover_c,
            activeforeground=fg_c,
            relief='flat',
            bd=0,
            cursor='hand2',
            padx=14,
            pady=7,
            font=('Segoe UI', 10, 'bold' if variant in ('primary', 'amber') else 'normal'),
        )
        b.bind('<Enter>', lambda _e: b.configure(bg=hover_c))
        b.bind('<Leave>', lambda _e: b.configure(bg=bg_c))
        if pack_side:
            b.pack(side=pack_side, padx=padx)
        return b

    codex_path = None
    try:
        codex_path = find_codex()
    except Exception:
        codex_path = None

    models = list_models() if not args.smoke else [DEFAULT_MODEL]
    saved_model = store.get_setting('ollama_model', models[0] if models else DEFAULT_MODEL)
    if saved_model not in models and models:
        saved_model = models[0]
    model_var = tk.StringVar(value=saved_model)
    ws_var = tk.StringVar(value=store.get_setting('codex_workspace', str(Path.cwd().resolve())))
    sb_var = tk.StringVar(value=store.get_setting('codex_sandbox', 'workspace-write'))
    fallback_var = tk.BooleanVar(value=store.get_setting('ollama_fallback', '1') == '1')
    browser_var = tk.StringVar(value=store.get_setting('browser_mode', BROWSER_MODES[0]))
    status_var = tk.StringVar(value='Pregătit · apasă "PORNEȘTE AUTOPILOT"')
    query_var = tk.StringVar()
    filter_var = tk.StringVar(value='Toate')

    autopilot = AutopilotController(
        store,
        on_status=lambda msg: ui_queue.put(('status', msg)),
        on_change=lambda: ui_queue.put(('refresh', None)),
    )

    # =========================================================================
    # SHELL: Left Sidebar + Right Workspace (Pages + Resizable Console)
    # =========================================================================
    shell = tk.Frame(app, bg=BG)
    shell.pack(fill='both', expand=True)

    sidebar = tk.Frame(shell, bg=SIDE, width=224)
    sidebar.pack(side='left', fill='y')
    sidebar.pack_propagate(False)
    tk.Frame(shell, bg=LINE, width=1).pack(side='left', fill='y')

    # Brand block
    brand = tk.Frame(sidebar, bg=SIDE, padx=18, pady=18)
    brand.pack(fill='x')
    tk.Label(brand, text='NEXUS', bg=SIDE, fg=FG, font=('Segoe UI', 18, 'bold')).pack(anchor='w')
    tk.Label(brand, text='Operations Studio · v0.9', bg=SIDE, fg=MINT, font=('Segoe UI', 9, 'bold')).pack(anchor='w')
    hline(sidebar).pack(fill='x', padx=14, pady=(0, 10))

    nav_buttons = {}
    pages = {}
    current_page = {'name': 'Misiuni'}

    right_area = tk.Frame(shell, bg=BG)
    right_area.pack(side='left', fill='both', expand=True)

    # Top global action bar
    topbar = tk.Frame(right_area, bg=PANEL, padx=18, pady=10)
    topbar.pack(fill='x')
    hline(right_area).pack(fill='x')

    auto_btn = tk.Button(
        topbar,
        text='▶  PORNEȘTE AUTOPILOT',
        bg=MINT,
        fg=DARK,
        activebackground=MINT_HOVER,
        relief='flat',
        bd=0,
        cursor='hand2',
        padx=16,
        pady=8,
        font=('Segoe UI', 10, 'bold'),
    )
    auto_btn.pack(side='left', padx=(0, 10))

    def toggle_autopilot():
        if not Path(ws_var.get()).is_dir():
            raise ValueError('Alege un folder Workspace valid în Setări.')
        store.set_setting('ollama_model', model_var.get().strip() or DEFAULT_MODEL)
        store.set_setting('codex_workspace', ws_var.get())
        store.set_setting('codex_sandbox', sb_var.get())
        store.set_setting('ollama_fallback', '1' if fallback_var.get() else '0')
        if autopilot.enabled:
            autopilot.set_enabled(False)
            auto_btn.configure(text='▶  PORNEȘTE AUTOPILOT', bg=MINT, fg=DARK)
            auto_pill.configure(text='  AUTOPILOT OPRIT  ', fg=MUTED, bg=PANEL)
        else:
            store.approve_all()
            autopilot.set_enabled(True)
            auto_btn.configure(text='⏸  OPREȘTE AUTOPILOT', bg=AMBER, fg='#211809')
            auto_pill.configure(text='  ● AUTOPILOT ACTIV  ', fg=MINT, bg=DARK)
            refresh_queue()

    auto_btn.configure(command=safe(toggle_autopilot))

    def open_all_chats():
        mapping = desk.mapping()
        urls = [valid_url(u) for r, u in mapping.items() if not r.startswith('CODEX') and u]
        if not urls:
            raise ValueError('Configurează linkurile ChatGPT în Echipa AI.')
        mode = browser_var.get()
        store.set_setting('browser_mode', mode)
        base_dir = Path(__file__).resolve().parent
        ext_dir = (base_dir / 'browser_bridge').resolve()
        if mode.startswith('Brave izolat') or mode.startswith('Chrome izolat'):
            kind = 'brave' if mode.startswith('Brave') else 'chrome'
            exe = _find_browser_exe(kind)
            if not exe:
                raise RuntimeError(f'Nu am găsit executabilul {kind}.')
            prof_dir = (base_dir / f'browser-profile-{kind}').resolve()
            prof_dir.mkdir(parents=True, exist_ok=True)
            cmd = [
                exe,
                f'--user-data-dir={prof_dir}',
                f'--load-extension={ext_dir}',
                '--process-per-site',
                '--no-first-run',
                '--no-default-browser-check',
                '--new-window',
                *urls,
            ]
            subprocess.Popen(cmd, close_fds=True)
            msg = f'Deschis {kind.title()} izolat ({len(urls)} taburi, RAM redus, extensie încărcată).'
            status_var.set(msg)
            console_log(msg)
            return
        for u in urls:
            webbrowser.open(u)
            time.sleep(0.15)
        status_var.set(f'Deschise {len(urls)} taburi ChatGPT.')

    btn(topbar, 'Deschide Chaturi', open_all_chats)
    b_combo = ttk.Combobox(topbar, textvariable=browser_var, values=list(BROWSER_MODES), width=20, state='readonly')
    b_combo.pack(side='left', padx=(0, 8))
    b_combo.bind('<<ComboboxSelected>>', lambda _e: store.set_setting('browser_mode', browser_var.get()))
    btn(
        topbar,
        'Întreabă Coordonator',
        lambda: (
            autopilot.reset_empty_nudge(),
            autopilot.maybe_queue_standby_nudge('') if autopilot.enabled else None,
            refresh_queue(),
            status_var.set('Întrebare trimisă la COORDONATOR.' if autopilot.enabled else 'Pornește mai întâi Autopilotul.'),
        ),
        variant='ghost',
    )
    btn(topbar, 'Reset Codex', autopilot.reset_codex_block, variant='ghost')

    # Vertical split: Page Content (top) + Resizable Live Console (bottom)
    main_pane = tk.PanedWindow(right_area, orient='vertical', bg=BG, sashwidth=7, sashrelief='flat', bd=0)
    main_pane.pack(fill='both', expand=True)

    page_host = tk.Frame(main_pane, bg=BG)
    main_pane.add(page_host, minsize=300, stretch='always')

    # Console pane at bottom
    console_wrap = tk.Frame(main_pane, bg=BG)
    sash_bar = tk.Frame(console_wrap, bg=PANEL)
    sash_bar.pack(fill='x')
    lbl(sash_bar, '  CONSOLĂ TEHNICĂ', 8, MUTED, bold=True, bg=PANEL).pack(
        side='left', pady=4
    )
    tk.Label(sash_bar, textvariable=status_var, bg=PANEL, fg=MINT, font=('Segoe UI', 8, 'bold')).pack(
        side='right', padx=12, pady=4
    )
    console_inner = tk.Frame(console_wrap, bg=CONSOLE_BG, highlightbackground=LINE, highlightthickness=1)
    console_inner.pack(fill='both', expand=True)
    console_scroll = tk.Scrollbar(console_inner, bg=INPUT, troughcolor=CONSOLE_BG)
    console_scroll.pack(side='right', fill='y')
    console_txt = tk.Text(
        console_inner,
        bg=CONSOLE_BG,
        fg='#cbd5e1',
        height=7,
        wrap='word',
        relief='flat',
        padx=12,
        pady=8,
        font=('Consolas', 10),
        yscrollcommand=console_scroll.set,
        state='disabled',
    )
    console_txt.pack(fill='both', expand=True)
    console_scroll.config(command=console_txt.yview)
    console_txt.tag_config('ts', foreground='#64748b')
    console_txt.tag_config('info', foreground=MINT)
    console_txt.tag_config('warn', foreground=AMBER)
    console_txt.tag_config('err', foreground=RED)
    main_pane.add(console_wrap, minsize=34, stretch='never')
    chat_page_ref = [None]

    def _collapse_console_default():
        try:
            h = main_pane.winfo_height()
            if h > 100:
                main_pane.sash_place(0, 0, max(120, h - 34))
        except Exception:
            pass

    app.after(150, _collapse_console_default)

    def _toggle_console():
        h = main_pane.winfo_height()
        try:
            y = main_pane.sash_coord(0)[1]
            main_pane.sash_place(0, 0, max(120, h - 220) if h - y < 70 else max(120, h - 34))
        except tk.TclError:
            pass

    def _copy_console():
        app.clipboard_clear()
        app.clipboard_append(console_txt.get('1.0','end-1c'))

    def _export_console():
        path = filedialog.asksaveasfilename(parent=app, defaultextension='.log', filetypes=[('Log','*.log'),('Text','*.txt')])
        if path:
            Path(path).write_text(console_txt.get('1.0','end-1c'), encoding='utf-8')

    btn(sash_bar, '⌃ Consolă', _toggle_console, variant='ghost', pack_side='left', padx=(2,2))
    btn(sash_bar, 'Copiază', _copy_console, variant='ghost', pack_side='left', padx=(2,2))
    btn(sash_bar, 'Export', _export_console, variant='ghost', pack_side='left', padx=(2,2))

    def console_log(msg, level='info', at=None):
        ts = time.strftime('%H:%M:%S', time.localtime(at or time.time()))
        console_txt.configure(state='normal')
        console_txt.insert('end', f'[{ts}] ', 'ts')
        console_txt.insert('end', f'{msg}\n', level)
        lines = int(console_txt.index('end-1c').split('.')[0])
        if lines > 400:
            console_txt.delete('1.0', f'{lines - 400}.0')
        console_txt.see('end')
        console_txt.configure(state='disabled')

    # =========================================================================
    # PAGES
    # =========================================================================
    for name in ('Overview', 'Misiuni', 'Chat Ollama', 'Echipa AI', 'Activitate', 'Setări'):
        pg = tk.Frame(page_host, bg=BG, padx=8 if name == 'Chat Ollama' else 20,
                      pady=6 if name == 'Chat Ollama' else 14)
        pages[name] = pg

    def show_page(name):
        current_page['name'] = name
        # Preserve a usable chat viewport when the console sash is dragged.
        min_page = 390 if name == 'Chat Ollama' else 300
        main_pane.paneconfigure(page_host, minsize=min_page)
        try:
            if main_pane.sash_coord(0)[1] < min_page:
                main_pane.sash_place(0, 0, min_page)
        except tk.TclError:
            pass
        for k, pg in pages.items():
            if k == name:
                pg.pack(fill='both', expand=True)
            else:
                pg.pack_forget()
        for k, (row_f, bar_f, b_lbl) in nav_buttons.items():
            active = k == name
            row_f.configure(bg=PANEL if active else SIDE)
            bar_f.configure(bg=MINT if active else SIDE)
            b_lbl.configure(bg=PANEL if active else SIDE, fg=MINT if active else MUTED, font=('Segoe UI', 10, 'bold' if active else 'normal'))

    for name in ('Overview', 'Misiuni', 'Chat Ollama', 'Echipa AI', 'Activitate', 'Setări'):
        row = tk.Frame(sidebar, bg=SIDE, cursor='hand2')
        row.pack(fill='x', pady=2)
        bar = tk.Frame(row, bg=SIDE, width=4)
        bar.pack(side='left', fill='y')
        b_lbl = tk.Label(row, text=f'  {name}', bg=SIDE, fg=MUTED, font=('Segoe UI', 10), anchor='w', padx=12, pady=10)
        b_lbl.pack(side='left', fill='x', expand=True)
        for w in (row, bar, b_lbl):
            w.bind('<Button-1>', lambda _e, n=name: show_page(n))
        nav_buttons[name] = (row, bar, b_lbl)

    # Sidebar status footer
    side_foot = tk.Frame(sidebar, bg=SIDE, padx=14, pady=14)
    side_foot.pack(side='bottom', fill='x')
    hline(side_foot).pack(fill='x', pady=(0, 10))

    def side_pill(text, fg_col=MUTED, bg_col=PANEL):
        p_lbl = tk.Label(
            side_foot,
            text=f'  {text}  ',
            bg=bg_col,
            fg=fg_col,
            font=('Segoe UI', 8, 'bold'),
            anchor='w',
            pady=5,
        )
        p_lbl.pack(fill='x', pady=3)
        return p_lbl

    auto_pill = side_pill('AUTOPILOT OPRIT', MUTED)
    side_pill('Ollama · 127.0.0.1:11434', MINT)
    side_pill(f'Codex · {Path(codex_path).name}' if codex_path else 'Codex · lipsă', MINT if codex_path else AMBER)
    side_pill('Bridge · OFF' if args.no_bridge else f'Bridge · :{args.port}', BLUE if not args.no_bridge else MUTED)

    # ---- PAGE 1: OVERVIEW ----
    pg_ov = pages['Overview']
    lbl(pg_ov, 'Centru Operațional', 16, FG, bold=True).pack(fill='x')
    lbl(pg_ov, 'Stare generală, contoare live și ultimele misiuni', 10, MUTED).pack(fill='x', pady=(2, 14))

    kpi_row = tk.Frame(pg_ov, bg=BG)
    kpi_row.pack(fill='x', pady=(0, 16))
    kpi_vars = {}
    for key, title, col in [
        ('active', 'ÎN LUCRU', BLUE),
        ('ready', 'REZULTATE GATA', MINT),
        ('reported', 'RAPORTATE', MUTED),
        ('attention', 'ATENȚIE / EȘUATE', AMBER),
    ]:
        c = tk.Frame(kpi_row, bg=PANEL, highlightbackground=LINE, highlightthickness=1, padx=16, pady=12)
        c.pack(side='left', fill='x', expand=True, padx=(0, 10))
        v = tk.StringVar(value='0')
        kpi_vars[key] = v
        lbl(c, title, 8, MUTED, bold=True, bg=PANEL).pack(fill='x')
        tk.Label(c, textvariable=v, bg=PANEL, fg=col, font=('Segoe UI', 22, 'bold'), anchor='w').pack(fill='x', pady=(4, 0))

    ov_stats_var = tk.StringVar(value='Statistici măsurate: 0 misiuni')
    lbl(pg_ov, '', 9, MINT).configure(textvariable=ov_stats_var)
    tk.Label(pg_ov, textvariable=ov_stats_var, bg=PANEL, fg=MINT, font=('Segoe UI', 9, 'bold'), anchor='w', padx=14, pady=8, highlightbackground=LINE, highlightthickness=1).pack(fill='x', pady=(0, 12))

    ov_box = tk.Frame(pg_ov, bg=PANEL, highlightbackground=LINE, highlightthickness=1, padx=14, pady=12)
    ov_box.pack(fill='both', expand=True)
    lbl(ov_box, 'MISIUNI RECENTE (dublu-click pentru inspector)', 9, MUTED, bold=True, bg=PANEL).pack(fill='x', pady=(0, 8))
    ov_tree = ttk.Treeview(ov_box, columns=('id', 'agent', 'state', 'prompt'), show='headings', style='Nexus.Treeview')
    for k, t, w in [('id', 'ID', 90), ('agent', 'AGENT', 140), ('state', 'STARE', 130), ('prompt', 'MISIUNE', 540)]:
        ov_tree.heading(k, text=t)
        ov_tree.column(k, width=w)
    ov_tree.pack(fill='both', expand=True)

    # ---- PAGE 2: MISIUNI (Resizable Table + 3-Pane Inspector) ----
    pg_mis = pages['Misiuni']
    mis_top = tk.Frame(pg_mis, bg=BG)
    mis_top.pack(fill='x', pady=(0, 8))
    lbl(mis_top, 'Misiuni & Inspector Live', 15, FG, bold=True).pack(side='left')

    filter_bar = tk.Frame(mis_top, bg=BG)
    filter_bar.pack(side='right')
    lbl(filter_bar, 'Caută:', 9, MUTED, bg=BG).pack(side='left', padx=(0, 4))
    q_ent = tk.Entry(filter_bar, textvariable=query_var, bg=INPUT, fg=FG, insertbackground=FG, relief='flat', width=20, font=('Segoe UI', 9))
    q_ent.pack(side='left', padx=(0, 8), ipady=4)
    f_cmb = ttk.Combobox(filter_bar, textvariable=filter_var, values=['Toate', 'În lucru', 'Rezultate', 'Atenție', 'Arhivate'], width=12, state='readonly')
    f_cmb.pack(side='left')

    tab_pane = tk.PanedWindow(pg_mis, orient='vertical', bg=BG, sashwidth=7, sashrelief='flat', bd=0)
    tab_pane.pack(fill='both', expand=True, pady=(0, 8))

    tree_card = tk.Frame(tab_pane, bg=PANEL, highlightbackground=LINE, highlightthickness=1, padx=2, pady=2)
    q_cols = [
        ('id', 'ID', 90),
        ('agent', 'AGENT', 130),
        ('cfg', 'MODEL / REASONING', 165),
        ('state', 'STARE', 130),
        ('prompt', 'MISIUNE', 520),
    ]
    q_tree = ttk.Treeview(tree_card, columns=tuple(c[0] for c in q_cols), show='headings', selectmode='browse', style='Nexus.Treeview')
    for k, title, w in q_cols:
        q_tree.heading(k, text=title)
        q_tree.column(k, width=w, minwidth=60)
    q_tree.tag_configure('RESULT_READY', foreground=MINT)
    q_tree.tag_configure('DISPATCHED', foreground=BLUE)
    q_tree.tag_configure('FAILED', foreground=RED)
    q_tree.tag_configure('BLOCKED', foreground=AMBER)
    q_tree.tag_configure('REPORTED', foreground=MUTED)
    q_tree.pack(fill='both', expand=True)
    tab_pane.add(tree_card, minsize=120, stretch='always')

    detail_pane = tk.PanedWindow(tab_pane, orient='horizontal', bg=BG, sashwidth=7, sashrelief='flat', bd=0)

    p_card = tk.Frame(detail_pane, bg=PANEL, highlightbackground=LINE, highlightthickness=1, padx=10, pady=8)
    lbl(p_card, 'PROMPT MISIUNE', 8, MUTED, bold=True, bg=PANEL).pack(fill='x', pady=(0, 4))
    prompt_view = tk.Text(p_card, bg=INPUT, fg=FG, height=6, wrap='word', relief='flat', font=('Segoe UI', 9), padx=8, pady=6)
    prompt_view.pack(fill='both', expand=True)
    detail_pane.add(p_card, minsize=180, stretch='always')

    r_card = tk.Frame(detail_pane, bg=PANEL, highlightbackground=LINE, highlightthickness=1, padx=10, pady=8)
    lbl(r_card, 'RĂSPUNS / DIAGNOSTIC', 8, MUTED, bold=True, bg=PANEL).pack(fill='x', pady=(0, 4))
    resp_view = tk.Text(r_card, bg=INPUT, fg=MINT, height=6, wrap='word', relief='flat', font=('Segoe UI', 9), padx=8, pady=6)
    resp_view.pack(fill='both', expand=True)
    detail_pane.add(r_card, minsize=180, stretch='always')

    chat_card = tk.Frame(detail_pane, bg=PANEL, highlightbackground=LINE, highlightthickness=1, padx=10, pady=8)
    chat_hdr = tk.Frame(chat_card, bg=PANEL)
    chat_hdr.pack(fill='x', pady=(0, 4))
    lbl(chat_hdr, 'CHAT OLLAMA · LIVE & INTERVENȚIE', 8, MINT, bold=True, bg=PANEL).pack(side='left')
    tk.Button(
        chat_hdr,
        text='⤢ Full',
        command=lambda: show_page('Chat Ollama'),
        bg=INPUT,
        fg=MINT,
        relief='flat',
        bd=0,
        cursor='hand2',
        padx=8,
        pady=1,
        font=('Segoe UI', 8, 'bold'),
    ).pack(side='right')
    chat_box = tk.Frame(chat_card, bg=CONSOLE_BG)
    chat_box.pack(fill='both', expand=True)
    chat_scroll = tk.Scrollbar(chat_box, bg=INPUT, troughcolor=CONSOLE_BG)
    chat_scroll.pack(side='right', fill='y')
    chat_view = tk.Text(
        chat_box,
        bg=CONSOLE_BG,
        fg=FG,
        height=6,
        wrap='word',
        relief='flat',
        font=('Segoe UI', 9),
        padx=8,
        pady=6,
        yscrollcommand=chat_scroll.set,
        state='disabled',
    )
    chat_view.pack(fill='both', expand=True)
    chat_scroll.config(command=chat_view.yview)
    chat_view.tag_config('coord', foreground=BLUE, font=('Segoe UI', 9, 'bold'))
    chat_view.tag_config('user', foreground=AMBER, font=('Segoe UI', 9, 'bold'))
    chat_view.tag_config('thought', foreground=MUTED, font=('Segoe UI', 9, 'italic'))
    chat_view.tag_config('tool', foreground='#38bdf8', font=('Consolas', 9, 'bold'))
    chat_view.tag_config('obs', foreground='#cbd5e1', font=('Consolas', 8))
    chat_view.tag_config('assistant', foreground=MINT, font=('Segoe UI', 9, 'bold'))
    chat_view.tag_config('err', foreground=RED, font=('Segoe UI', 9, 'bold'))
    chat_view.tag_config('body', foreground=FG)

    chat_files = []
    attach_var = tk.StringVar(value='')
    tk.Label(chat_card, textvariable=attach_var, bg=PANEL, fg=MINT, font=('Segoe UI', 8), anchor='w').pack(fill='x')

    chat_in = tk.Frame(chat_card, bg=PANEL)
    chat_in.pack(fill='x', pady=(4, 0))
    chat_entry = tk.Entry(chat_in, bg=INPUT, fg=FG, insertbackground=FG, relief='flat', font=('Segoe UI', 9))
    chat_entry.pack(side='left', fill='x', expand=True, padx=(0, 6), ipady=5)

    detail_pane.add(chat_card, minsize=260, stretch='always')
    tab_pane.add(detail_pane, minsize=160, stretch='always')

    def selected_mission_id():
        sel = q_tree.selection()
        if not sel:
            raise ValueError('Selectează o misiune din tabel.')
        return sel[0]

    def render_mission_chat(mid):
        msgs = store.get_chat(mid)
        role_labels = {
            'coord': 'COORDONATOR → OLLAMA',
            'user': 'TU (INTERVENȚIE) → OLLAMA',
            'thought': 'GÂNDIRE OLLAMA',
            'tool': 'EXECUTĂ TOOL',
            'obs': 'REZULTAT TOOL',
            'assistant': 'OLLAMA → PREDAT',
            'err': 'EROARE',
        }
        for target_view in (chat_view,):
            target_view.configure(state='normal')
            target_view.delete('1.0', 'end')
            if not msgs:
                target_view.insert('end', 'Nicio conversație Ollama înregistrată încă pentru această misiune.\n', 'thought')
            else:
                for item in msgs:
                    ts = time.strftime('%H:%M:%S', time.localtime(item['at']))
                    r = item['role']
                    tag = r if r in role_labels else 'body'
                    target_view.insert('end', f"[{ts}] {role_labels.get(r, r.upper())}\n", tag)
                    target_view.insert('end', f"{item['content']}\n\n", 'obs' if r == 'obs' else ('thought' if r == 'thought' else 'body'))
            target_view.see('end')
            target_view.configure(state='disabled')
        if chat_page_ref[0] is not None:
            chat_page_ref[0].refresh()

    def on_select_mission(_ev=None):
        sel = q_tree.selection()
        if not sel:
            return
        m = store.get(sel[0])
        if not m:
            return
        prompt_view.delete('1.0', 'end')
        prompt_view.insert('1.0', m['prompt'])
        req_ag = m.get('requested_agent') or m['agent']
        act_ag = m.get('actual_executor') or req_ag
        meta = f"Executor: {act_ag}" + (f" (din {req_ag})" if act_ag != req_ag else '')
        meta += f"  |  Încercări: {m.get('attempts') or 0}"
        if m.get('artifacts_json'):
            meta += f"  |  Artefacte: {m['artifacts_json']}"
        body = m['response'] or m['error'] or f"(Stare: {m['state']})"
        resp_view.delete('1.0', 'end')
        resp_view.insert('1.0', f"{meta}\n{'─'*40}\n{body}")
        render_mission_chat(m['id'])

    q_tree.bind('<<TreeviewSelect>>', on_select_mission)

    def _matches_filter(m):
        q = query_var.get().strip().lower()
        if q and q not in m['id'].lower() and q not in m['agent'].lower() and q not in m['prompt'].lower():
            return False
        f = filter_var.get()
        st = m['state']
        if f == 'În lucru':
            return st in ('PENDING_APPROVAL', 'APPROVED', 'DISPATCHED')
        if f == 'Rezultate':
            return st in ('RESULT_READY', 'REPORTED')
        if f == 'Atenție':
            return st in ('FAILED', 'BLOCKED', 'UNCERTAIN')
        if f == 'Arhivate':
            return bool(m.get('archived'))
        return True

    def refresh_queue():
        sel = q_tree.selection()
        for item in q_tree.get_children():
            q_tree.delete(item)
        all_rows = store.list_missions(include_archived=filter_var.get() == 'Arhivate')
        live_rows = [m for m in all_rows if not m.get('archived')]
        filtered = [m for m in all_rows if _matches_filter(m)]
        for m in filtered:
            preview = m['prompt'].replace('\n', ' ')[:110]
            cfg = f"{m.get('model') or 'default'} / {m.get('reasoning') or 'default'}"
            req_ag = m.get('requested_agent') or m['agent']
            act_ag = m.get('actual_executor') or req_ag
            ag_disp = f'{req_ag} → {act_ag}' if act_ag != req_ag else act_ag
            shown_state = m['state'] + (' · ARHIVATĂ' if m.get('archived') else '')
            q_tree.insert('', 'end', iid=m['id'], values=(m['id'], ag_disp, cfg, shown_state, preview),
                          tags=('REPORTED',) if m.get('archived') else (m['state'],))
        if chat_page_ref[0] is not None:
            chat_page_ref[0].refresh()
        if sel and q_tree.exists(sel[0]):
            q_tree.selection_set(sel[0])
        elif filtered:
            q_tree.selection_set(filtered[0]['id'])
        on_select_mission()

        # Update Overview KPIs & recent table
        kpi_vars['active'].set(str(sum(1 for r in live_rows if r['state'] in ('PENDING_APPROVAL', 'APPROVED', 'DISPATCHED'))))
        kpi_vars['ready'].set(str(sum(1 for r in live_rows if r['state'] == 'RESULT_READY')))
        kpi_vars['reported'].set(str(sum(1 for r in live_rows if r['state'] == 'REPORTED')))
        kpi_vars['attention'].set(str(sum(1 for r in live_rows if r['state'] in ('FAILED', 'BLOCKED', 'UNCERTAIN'))))
        st = store.get_operational_stats()
        ov_stats_var.set(
            f"Misiuni unice: {st['unique_missions']}  ·  Execuții: {st['total_attempts']}  ·  "
            f"Retry-uri: {st['retries']}  ·  Fallback Codex→Ollama: {st['fallbacks']}  ·  "
            f"Duplicate prevenite: {st['duplicates_prevented']}  ·  Artefacte: {st['artifacts_verified']}  ·  "
            f"Finalizare: {st['completion_rate']}%  ·  Durată medie: {st['avg_duration_s']}s"
        )
        for item in ov_tree.get_children():
            ov_tree.delete(item)
        for m in live_rows[:12]:
            ov_tree.insert('', 'end', iid='ov_' + m['id'], values=(m['id'], m['agent'], STATE_LABELS.get(m['state'], m['state']), m['prompt'].replace('\n', ' ')[:95]))

    query_var.trace_add('write', lambda *_: refresh_queue())
    f_cmb.bind('<<ComboboxSelected>>', lambda _e: refresh_queue())

    def _jump_from_ov(_ev=None):
        sel = ov_tree.selection()
        if not sel:
            return
        mid = sel[0].replace('ov_', '', 1)
        show_page('Misiuni')
        if q_tree.exists(mid):
            q_tree.selection_set(mid)
            on_select_mission()

    ov_tree.bind('<Double-1>', _jump_from_ov)

    manual_workers = []
    manual_cancel = threading.Event()

    def start_manual_worker(target):
        manual_workers[:] = [worker for worker in manual_workers if worker.is_alive()]
        worker = threading.Thread(target=target, daemon=True)
        worker.start()
        manual_workers.append(worker)

    def _run_ollama_bg(mid, prompt_text):
        if autopilot.enabled:
            raise ValueError('Oprește Autopilot înaintea unei execuții manuale.')
        current = store.get(mid)
        if not current or current['state'] != 'APPROVED' or current['agent'] != 'OLLAMA_LOCAL' or current['source'] in ('ui:local_chat','chat_ui'):
            raise ValueError('Misiunea trebuie aprobată și inactivă; sesiunile locale se rulează din Chat.')
        workspace, sandbox, model = ws_var.get(), sb_var.get(), model_var.get().strip() or DEFAULT_MODEL
        if not store.mark_dispatched(mid, 'Ollama Local Agent'):
            raise ValueError('Misiunea este deja revendicată sau indisponibilă.')
        refresh_queue()

        def worker():
            def _trace(role, content):
                store.add_chat_msg(mid, role, content)
                ui_queue.put(('refresh', None))

            res = run_ollama_local_agent(
                prompt_text,
                workspace=workspace,
                sandbox=sandbox,
                model=model,
                on_step=lambda st, tl, arg: ui_queue.put(('status', f'Ollama [{mid}] pas {st}: {tl} {str(arg)[:40]}')),
                on_trace=_trace,
                cancel_event=manual_cancel,
            )
            if not res['ok'] and res.get('error'):
                store.add_chat_msg(mid, 'err', res['error'])
            store.record_result(
                mid,
                res.get('response', ''),
                state='CANCELLED' if manual_cancel.is_set() else ('RESULT_READY' if res['ok'] else ('BLOCKED' if res.get('state') == 'BLOCKED' else 'FAILED')),
                error=res.get('error'),
            )
            ui_queue.put(('refresh', None))
            ui_queue.put(('status', f'Finalizat {mid}.'))

        start_manual_worker(worker)

    def attach_chat_file():
        selected_mission_id()
        paths = filedialog.askopenfilenames(
            parent=app,
            title='Alege fișiere pentru misiunea selectată',
            filetypes=[('Toate fișierele', '*.*'), ('Text / Cod / JSON', '*.txt *.md *.json *.py *.log *.yml *.yaml'), ('Arhive', '*.zip')],
        )
        if not paths:
            return
        for p in paths:
            fp = Path(p)
            if fp not in chat_files:
                chat_files.append(fp)
        attach_var.set('Atașat: ' + ', '.join(p.name for p in chat_files))

    def intervene_mission(_ev=None):
        mid = selected_mission_id()
        msg = chat_entry.get().strip()
        if not msg and not chat_files:
            return
        m = store.get(mid)
        if autopilot.enabled or m['state'] in ('DISPATCHED','RUNNING','VALIDATING') or m['agent'] != 'OLLAMA_LOCAL' or m['source'] in ('ui:local_chat','chat_ui'):
            raise ValueError('Intervenție refuzată: oprește Autopilot și selectează o misiune locală inactivă.')
        if m['state'] in ('BLOCKED','FAILED') and not messagebox.askyesno('Încercare manuală', 'Ai reconciliat rezultatele anterioare și autorizezi o nouă încercare explicită?', parent=app):
            return
        chat_entry.delete(0, 'end')
        attached_blocks = []
        attached_names = []
        for fp in list(chat_files):
            raw_bytes = fp.read_bytes()
            art = store.artifacts.save_artifact(
                mid,
                fp.name,
                raw_bytes,
                artifact_type='archive' if fp.suffix.lower() == '.zip' else 'document',
                source_agent='USER',
                recipient='OLLAMA_LOCAL',
            )
            attached_names.append(f"{fp.name} ({art['artifact_id']}, sha256={art['sha256'][:12]})")
            if fp.suffix.lower() in ('.txt', '.md', '.json', '.py', '.csv', '.log', '.yml', '.yaml', '.bat'):
                try:
                    txt = decode_local_text(raw_bytes)
                    if len(txt) > 16000:
                        raise ValueError('Text prea mare pentru context.')
                    attached_blocks.append(f"--- Fișier atașat: {fp.name} ---\n{txt}")
                except ValueError:
                    attached_blocks.append(f"--- {fp.name}: doar metadate, citire text refuzată. ---")
            else:
                attached_blocks.append(
                    f"--- Fișier binar atașat: {fp.name} (path: {art['file_path']}, sha256: {art['sha256']}, {art['size_bytes']} bytes) ---"
                )
        chat_files.clear()
        attach_var.set('')

        if m['state'] in ('PENDING_APPROVAL', 'FAILED', 'BLOCKED'):
            store.approve(mid)
        user_log = msg or '(Fișiere atașate)'
        if attached_names:
            user_log += '\n[Fișiere: ' + ', '.join(attached_names) + ']'
        store.add_chat_msg(mid, 'user', user_log)
        files_section = ('\n\n' + '\n\n'.join(attached_blocks)) if attached_blocks else ''
        combined = (
            f"Sarcina inițială [{mid}]:\n{m['prompt']}\n\n"
            f"Rezultat/stare anterioară:\n{m.get('response') or m.get('error') or '(în curs)'}\n\n"
            f"INSTRUCȚIUNE NOUĂ DE LA UTILIZATOR (prioritară):\n{msg or 'Analizează fișierele atașate.'}{files_section}"
        )
        _run_ollama_bg(mid, combined)

    chat_entry.bind('<Return>', safe(intervene_mission))
    btn(chat_in, '+', attach_chat_file, variant='secondary', padx=(0, 6))
    btn(chat_in, 'Trimite', intervene_mission, variant='primary', padx=(0, 0))

    def manual_paste_analyze():
        clip = app.clipboard_get()
        model = model_var.get().strip() or DEFAULT_MODEL
        status_var.set(f'Ollama ({model}) analizează clipboard-ul...')

        def worker():
            try:
                ext = extract_missions(clip, model=model)
                res = store.add_missions(ext['missions'], source=f"manual:{ext['source']}", auto_approve=True)
                ui_queue.put(('status', f"Extrase {len(ext['missions'])}, adăugate {len(res['added'])} misiuni."))
                ui_queue.put(('refresh', None))
            except Exception as exc:
                ui_queue.put(('error', str(exc)))

        start_manual_worker(worker)

    def manual_run_local():
        mid = selected_mission_id()
        m = store.get(mid)
        if (m['agent'].startswith('CODEX') or m['agent']=='NEMOTRON') and not manual_codex_allowed(store):
            raise PermissionError('Codex rezervat înainte de revendicare')
        if autopilot.enabled or m['state'] in ('DISPATCHED','RUNNING','VALIDATING') or m['source'] in ('ui:local_chat','chat_ui'):
            raise ValueError('Execuție manuală indisponibilă: Autopilot activ, misiune activă/incertă sau sesiune Chat.')
        if m['state'] in ('BLOCKED','FAILED') and not messagebox.askyesno('Încercare manuală', 'Ai reconciliat efectele anterioare înaintea unei noi încercări?', parent=app):
            return
        if not (m['agent'].startswith('CODEX') or m['agent'] in ('OLLAMA_LOCAL', 'NEMOTRON')):
            raise ValueError('Selectează o misiune CODEX, NEMOTRON sau OLLAMA_LOCAL.')
        if m['agent'] == 'NEMOTRON':
            authorization_error = nemotron_authorization_error(store)
            if authorization_error:
                raise ValueError(authorization_error)
            preflight_ok, preflight_reason = preflight_local_execution(
                m, ws_var.get(), sb_var.get(), artifact_store=store.artifacts
            )
            if not preflight_ok:
                raise ValueError(f'Preflight NEMOTRON eșuat: {preflight_reason}')
        if m['state'] in ('PENDING_APPROVAL', 'FAILED', 'BLOCKED'):
            store.approve(mid)
        if m['agent'] == 'OLLAMA_LOCAL':
            store.add_chat_msg(mid, 'coord', m['prompt'])
            _run_ollama_bg(mid, m['prompt'])
            return
        profile_args = {}
        if m['agent'] != 'NEMOTRON':
            reg = autopilot.resource_registry
            reg.sync_codex_profiles_from_store(store)
            prof = reg.codex_profile(m['agent'])
            if not (prof['configured'] and prof['identity_verified'] and prof['profile_dir']):
                raise PermissionError('Unverified Codex profile')
            profile_args = dict(executor=m['agent'], profile_revision=prof['profile_rev'],
                                codex_home=prof['profile_dir'])
        if not store.mark_dispatched(mid, f"Manual {m['agent']}"):
            raise ValueError('Misiunea este deja revendicată sau indisponibilă.')
        workspace, sandbox = ws_var.get(), sb_var.get()
        refresh_queue()

        def worker():
            try:
                nemo_model = (
                    m.get('model') if m.get('model') not in (None, '', 'default')
                    else store.get_setting('nemotron_model', DEFAULT_NEMOTRON_MODEL)
                )
                res = run_codex_mission(
                    m['prompt'], policy_store=store, workspace=workspace, sandbox=sandbox,
                    model=nemo_model if m['agent'] == 'NEMOTRON' else (m.get('model') or 'default'),
                    reasoning=m.get('reasoning') or (
                        store.get_setting('nemotron_reasoning', 'default')
                        if m['agent'] == 'NEMOTRON' else 'default'
                    ),
                    timeout=(
                        max(60, min(int(store.get_setting('nemotron_timeout_seconds', '3600')), 28800))
                        if m['agent'] == 'NEMOTRON' else 300
                    ),
                    profile='nvidia' if m['agent'] == 'NEMOTRON' else None,
                    event_callback=(
                        lambda event: persist_nemotron_event(store, mid, event, lambda: ui_queue.put(('refresh', None)))
                    ) if m['agent'] == 'NEMOTRON' else None,
                    cancel_event=manual_cancel, **profile_args,
                )
            except Exception as exc:
                res = {'ok': False, 'response': '', 'error': str(exc)}
            store.record_result(
                mid,
                res.get('response', ''),
                session_id=res.get('session_id'),
                state='CANCELLED' if res.get('cancelled') else ('RESULT_READY' if res['ok'] else 'FAILED'),
                error=res.get('error'),
            )
            ui_queue.put(('refresh', None))
            ui_queue.put(('status', f'Finalizat {mid}.'))

        start_manual_worker(worker)

    def requeue_stuck():
        # Never bulk-requeue uncertain work; require deliberate selection and reconciliation.
        mid = selected_mission_id()
        m = store.get(mid)
        if autopilot.enabled or not m or m['state'] not in ('FAILED','BLOCKED') or m['source'] in ('ui:local_chat','chat_ui'):
            raise ValueError('Selectează o misiune blocată/eșuată și oprește Autopilot.')
        if messagebox.askyesno('Reaprobare manuală', 'Ai verificat efectele încercării anterioare? Reaprobarea autorizează o nouă execuție, nu reluarea exactă.', parent=app):
            store.approve(mid)
            refresh_queue()
            status_var.set(f'Reaprobată {mid}.')

    mis_actions = tk.Frame(pg_mis, bg=BG)
    mis_actions.pack(fill='x')
    btn(mis_actions, 'Preia din Clipboard (Ollama)', manual_paste_analyze)
    btn(mis_actions, 'Aprobă toate', lambda: (store.approve_all(), refresh_queue()))
    btn(mis_actions, 'Reaprobă selectată', requeue_stuck)
    btn(mis_actions, 'Rulează Local (Codex / Ollama)', manual_run_local)
    def archive_or_delete_selected():
        try:
            mid = selected_mission_id()
        except (ValueError, KeyError, TypeError):
            messagebox.showwarning('Misiune indisponibilă', 'Selectează o misiune existentă.', parent=app)
            return
        row = store.get(mid)
        if not row:
            messagebox.showwarning('Misiune indisponibilă', 'Selectează o misiune existentă.', parent=app)
            return
        if row['state'] == 'UNCERTAIN':
            if not withdrawn_uncertain_authorized(store, row):
                messagebox.showwarning(
                    'Arhivare indisponibilă',
                    'Rezultatul UNCERTAIN rămâne vizibil până la retragerea definitivă '
                    'confirmată de Coordonator. Istoricul nu poate fi șters.',
                    parent=app)
                return
            if row.get('archived'):
                messagebox.showinfo('Deja arhivată', 'Dovezile istorice sunt păstrate.', parent=app)
                return
            if not messagebox.askyesno(
                'Arhivare fără ștergere',
                f'Arhivezi {mid}? Starea UNCERTAIN, rapoartele și dovezile rămân păstrate. '
                'Nu poate fi reactivată ori reexecutată sub același ID.', parent=app):
                return
            try:
                changed = store.archive_withdrawn_uncertain(mid)
            except ValueError as exc:
                messagebox.showwarning('Arhivare indisponibilă', str(exc), parent=app)
                refresh_queue()
                return
            refresh_queue()
            status_var.set(f'Arhivată {mid}. Istoricul și dovezile sunt păstrate.'
                           if changed else f'Misiunea {mid} este deja arhivată.')
            return
        if row['state'] in ('DISPATCHED','RUNNING','VALIDATING'):
            messagebox.showwarning('Execuție activă', 'Execuțiile active nu pot fi șterse.', parent=app)
            return
        if row.get('archived'):
            messagebox.showwarning('Istoric păstrat', 'Misiunea arhivată nu se șterge din acest ecran.', parent=app)
            return
        if messagebox.askyesno('Șterge misiunea', f'Ștergi {mid}?', parent=app):
            store.delete_mission(mid)
            refresh_queue()

    btn(mis_actions, 'Arhivează / Șterge', archive_or_delete_selected, variant='ghost')

    # ---- PAGE 2.5: FULL CHAT OLLAMA ----
    pg_chat = pages['Chat Ollama']
    chat_page = ChatOllamaPage(
        pg_chat,
        store,
        ui_queue,
        get_workspace=lambda: ws_var.get().strip() or str(Path.cwd().resolve()),
        get_sandbox=lambda: sb_var.get(),
        on_refresh=refresh_queue,
    )
    chat_page.pack(fill='both', expand=True)
    chat_page_ref[0] = chat_page

    # ---- PAGE 3: ECHIPA AI ----
    pg_team = pages['Echipa AI']
    lbl(pg_team, 'Echipa AI & Linkuri ChatGPT', 16, FG, bold=True).pack(fill='x')
    lbl(pg_team, 'Linkurile conversațiilor salvate în handoff-data/handoff.sqlite3 + protocol Coordonator', 10, MUTED).pack(
        fill='x', pady=(2, 12)
    )
    team_box = tk.Frame(pg_team, bg=PANEL, highlightbackground=LINE, highlightthickness=1, padx=4, pady=4)
    team_box.pack(fill='both', expand=True, pady=(0, 10))
    team_tree = ttk.Treeview(team_box, columns=('role', 'purpose', 'url'), show='headings', selectmode='browse', style='Nexus.Treeview')
    for k, t, w in [('role', 'ROL', 160), ('purpose', 'RESPONSABILITATE', 240), ('url', 'LINK CHATGPT', 560)]:
        team_tree.heading(k, text=t)
        team_tree.column(k, width=w)
    team_tree.pack(fill='both', expand=True)

    def refresh_team():
        mapping = desk.mapping()
        for item in team_tree.get_children():
            team_tree.delete(item)
        for k, v in ROLES.items():
            team_tree.insert('', 'end', iid=k, values=(k, v, mapping.get(k, 'Neconfigurată')))

    def cfg_link():
        sel = team_tree.selection()
        if not sel:
            raise ValueError('Selectează un rol.')
        role = sel[0]
        url = simpledialog.askstring(
            f'Link {role}',
            'Lipește URL-ul conversației ChatGPT (https://chatgpt.com/c/...):',
            initialvalue=desk.mapping().get(role, ''),
            parent=app,
        )
        if url is not None and url.strip():
            desk.register(role, url.strip())
            refresh_team()
            status_var.set(f'Link salvat pentru {role}.')

    def open_selected_team():
        sel = team_tree.selection()
        if not sel:
            raise ValueError('Selectează un rol.')
        url = desk.mapping().get(sel[0])
        if not url:
            raise ValueError('Link neconfigurat.')
        webbrowser.open(valid_url(url))

    team_bar = tk.Frame(pg_team, bg=BG)
    team_bar.pack(fill='x')
    btn(team_bar, 'Configurează Link', cfg_link, variant='primary')
    btn(team_bar, 'Deschide Conversația', open_selected_team)
    btn(
        team_bar,
        'Copiază Protocol Coordonator',
        lambda: (
            app.clipboard_clear(),
            app.clipboard_append(COORDINATOR_PROTOCOL),
            status_var.set('Protocol Coordonator copiat în clipboard.'),
        ),
    )

    # ---- PAGE 4: ACTIVITATE ----
    pg_act = pages['Activitate']
    lbl(pg_act, 'Jurnal Operațional & Extensie', 16, FG, bold=True).pack(fill='x')
    lbl(pg_act, 'Evenimente SQLite în timp real + configurare extensie Brave/Chrome', 10, MUTED).pack(fill='x', pady=(2, 12))
    log_box = tk.Frame(pg_act, bg=PANEL, highlightbackground=LINE, highlightthickness=1, padx=4, pady=4)
    log_box.pack(fill='both', expand=True, pady=(0, 10))
    log_tree = ttk.Treeview(log_box, columns=('at', 'mission', 'event', 'detail'), show='headings', style='Nexus.Treeview')
    for k, t, w in [('at', 'ORA', 110), ('mission', 'MISIUNE', 110), ('event', 'EVENIMENT', 160), ('detail', 'DETALII', 620)]:
        log_tree.heading(k, text=t)
        log_tree.column(k, width=w)
    log_tree.pack(fill='both', expand=True)

    def refresh_logs():
        for item in log_tree.get_children():
            log_tree.delete(item)
        for ev in store.list_events(120):
            ts = time.strftime('%H:%M:%S', time.localtime(ev['at']))
            log_tree.insert('', 'end', values=(ts, ev['mission'] or '-', ev['event'], ev['detail'] or ''))

    ext_path = (Path(__file__).resolve().parent / 'browser_bridge').resolve()
    ext_card = tk.Frame(pg_act, bg=PANEL, highlightbackground=LINE, highlightthickness=1, padx=14, pady=10)
    ext_card.pack(fill='x')
    lbl(
        ext_card,
        f'Extensie Browser (încărcată automat în Brave/Chrome izolat): {ext_path}',
        9,
        MINT,
        bg=PANEL,
    ).pack(fill='x')

    # ---- PAGE 5: SETĂRI ----
    pg_set = pages['Setări']
    lbl(pg_set, 'Setări Ollama, Workspace & Codex', 16, FG, bold=True).pack(fill='x')
    lbl(pg_set, 'Configurările se salvează local în orchestrator-data/nexus_v09.sqlite3', 10, MUTED).pack(
        fill='x', pady=(2, 14)
    )

    set_card = tk.Frame(pg_set, bg=PANEL, highlightbackground=LINE, highlightthickness=1, padx=18, pady=16)
    set_card.pack(fill='x')

    def set_row(label_text):
        r = tk.Frame(set_card, bg=PANEL)
        r.pack(fill='x', pady=6)
        lbl(r, label_text, 10, MUTED, bold=True, bg=PANEL, width=22).pack(side='left')
        return r

    r1 = set_row('Model Ollama Local:')
    ttk.Combobox(r1, textvariable=model_var, values=models or [DEFAULT_MODEL], width=28, state='readonly').pack(side='left')

    r2 = set_row('Workspace Proiect (Git):')
    tk.Entry(r2, textvariable=ws_var, bg=INPUT, fg=FG, insertbackground=FG, relief='flat', font=('Segoe UI', 10), width=48).pack(
        side='left', padx=(0, 8), ipady=5
    )
    btn(r2, 'Alege Folder...', lambda: ws_var.set(filedialog.askdirectory(parent=app) or ws_var.get()))

    r3 = set_row('Sandbox Execuție:')
    ttk.Combobox(r3, textvariable=sb_var, values=list(VALID_SANDBOXES), width=20, state='readonly').pack(side='left')

    r4 = set_row('Fallback Ollama:')
    tk.Checkbutton(
        r4,
        text='Preia automat cu OLLAMA_LOCAL când Codex rămâne fără credite',
        variable=fallback_var,
        bg=PANEL,
        fg=MINT,
        selectcolor=INPUT,
        activebackground=PANEL,
        activeforeground=MINT,
        font=('Segoe UI', 10),
        command=lambda: store.set_setting('ollama_fallback', '1' if fallback_var.get() else '0'),
    ).pack(side='left')

    r5 = set_row('Browser Mod Noapte:')
    ttk.Combobox(r5, textvariable=browser_var, values=list(BROWSER_MODES), width=26, state='readonly').pack(side='left')

    def save_settings():
        if not Path(ws_var.get()).is_dir():
            raise ValueError('Directorul Workspace nu există.')
        store.set_setting('ollama_model', model_var.get().strip() or DEFAULT_MODEL)
        store.set_setting('codex_workspace', ws_var.get())
        store.set_setting('codex_sandbox', sb_var.get())
        store.set_setting('ollama_fallback', '1' if fallback_var.get() else '0')
        store.set_setting('browser_mode', browser_var.get())
        status_var.set('Setările au fost salvate.')
        console_log(f'Setări salvate · Workspace: {ws_var.get()} · Sandbox: {sb_var.get()}')

    r6 = tk.Frame(set_card, bg=PANEL)
    r6.pack(fill='x', pady=(14, 0))
    btn(r6, 'Salvează Setările', save_settings, variant='primary')

    # =========================================================================
    # BRIDGE & EVENT LOOP
    # =========================================================================
    bridge = None
    if not args.no_bridge and not args.smoke:
        bridge = LocalBridgeServer(
            store,
            desk=desk,
            port=args.port,
            on_change=lambda: ui_queue.put(('refresh', None)),
            get_model=lambda: model_var.get().strip() or DEFAULT_MODEL,
            autopilot=autopilot,
        )
        bridge.start()

    last_state = {'seq': 0, 'status': ''}

    def sync_events_to_console():
        evs = store.list_events(50)
        new_evs = [e for e in reversed(evs) if e['seq'] > last_state['seq']]
        for ev in new_evs:
            last_state['seq'] = max(last_state['seq'], ev['seq'])
            m_tag = f"[{ev['mission']}] " if ev['mission'] else ''
            lvl = 'err' if ev['event'] in ('FAILED', 'BLOCKED') else ('warn' if 'QUOTA' in ev['event'] else 'info')
            console_log(f"{ev['event']}: {m_tag}{ev['detail'] or ''}".strip(), level=lvl, at=ev['at'])

    def poll_ui():
        while True:
            try:
                kind, *payload = ui_queue.get_nowait()
            except queue.Empty:
                break
            if kind == 'status':
                msg = payload[0]
                status_var.set(msg)
                if msg != last_state['status']:
                    last_state['status'] = msg
                    lvl = 'warn' if ('pauză' in msg.lower() or 'fără credite' in msg.lower()) else 'info'
                    console_log(msg, level=lvl)
            elif kind == 'refresh':
                refresh_queue()
                refresh_logs()
                sync_events_to_console()
            elif kind == 'error':
                status_var.set('Eroare: ' + payload[0])
                console_log('EROARE: ' + payload[0], level='err')
                messagebox.showerror('NEXUS · Operations Studio', payload[0], parent=app)
        app.after(500, poll_ui)

    if not args.smoke:
        rec = store.recover_after_restart()
        if rec['recovered'] or rec['uncertain']:
            console_log(
                f"Recuperare repornire · reluate: {len(rec['recovered'])}, incerte (Codex): {len(rec['uncertain'])}",
                level='warn',
            )
    show_page('Misiuni')
    refresh_team()
    refresh_queue()
    refresh_logs()
    console_log(f'NEXUS · Operations Studio v0.9 pornit · Bridge :{args.port}')
    sync_events_to_console()

    def _close_window():
        if chat_page_ref[0] is not None:
            page = chat_page_ref[0]
            page._save_draft()
            if page._running_mid:
                if not messagebox.askyesno('Execuție activă', 'Închiderea poate lăsa o stare incertă. Soliciți oprirea și închizi?', parent=app):
                    return
                page._on_stop()
        app.destroy()

    app.protocol('WM_DELETE_WINDOW', _close_window)
    if args.smoke:
        app.after(250, app.destroy)

    app.after(300, poll_ui)
    try:
        app.mainloop()
    finally:
        manual_cancel.set()
        autopilot.stop()
        if bridge:
            bridge.stop()
        for worker in manual_workers:
            worker.join()
        if chat_page_ref[0] is not None:
            chat_page_ref[0].stop_and_wait()
        desk.close()
        store.close()


if __name__ == '__main__':
    main()
