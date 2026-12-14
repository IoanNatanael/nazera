"""Read-only interactive review and bounded, non-applying file proposals.

This is an application policy, not an operating-system sandbox. No subprocesses
or writes are provided here. An untrusted/concurrently mutated workspace cannot
be fully isolated by portable path checks alone.
"""
from __future__ import annotations

import difflib
import hashlib
import json
import ntpath
import os
from pathlib import Path
import stat
import time
import unicodedata

READ_TOOLS = frozenset({'list_files', 'read_file', 'file_info', 'sha256_file', 'zip_inspect', 'zip_read_entry', 'search_files'})
PROPOSAL_TOOL = 'preview_file_change'
MAX_PREVIEW_BYTES = 64 * 1024
MAX_PREVIEW_LINES = 2500
MAX_DIFF_CHARS = 10000
# Conservative exclusions, not a complete detector of confidential information.
_PRIVATE = {'.git', '.ssh', '.aws', '.gnupg', '.env', 'browser-profile-brave', 'login data', 'cookies', 'local state', 'orchestrator-data', 'appdata', 'node_modules', '__pycache__', '.nice-file-journal', 'windows', 'program files', 'program files (x86)', 'programdata', 'system volume information', '$recycle.bin', '.config', '.cache', '.mozilla', '.password-store', '.kube', '.docker', 'handoff-data', 'aml-data', 'credentials', 'credential manager', 'ntuser.dat', 'secrets', '.git-credentials', '.netrc'}
_TEXT = {'.txt', '.md', '.json', '.py', '.csv', '.yaml', '.yml', '.toml', '.ini', '.cfg', '.js', '.ts', '.css', '.html', '.xml', '.sql'}


def _check_name(name):
    n = name.casefold()
    if n in _PRIVATE or n.startswith('.env.') or n.endswith(('.pem', '.key', '.pfx', '.sqlite', '.sqlite3', '.db')):
        raise ValueError('Cale privată sau tip sensibil exclus din analiza protejată.')
    if name.endswith((' ', '.')) or any(c in name for c in '<>:"|?*\x00') or any(unicodedata.category(c) in ('Cc','Cf') for c in name):
        raise ValueError('Nume de cale ambiguu sau nepermis.')
    if ntpath.basename(name).split('.')[0].casefold() in {'con','prn','aux','nul',*(f'com{i}' for i in range(1,10)),*(f'lpt{i}' for i in range(1,10))}:
        raise ValueError('Nume de dispozitiv Windows refuzat.')


def _check_stat(p):
    st = p.lstat()
    if stat.S_ISLNK(st.st_mode) or getattr(st, 'st_file_attributes', 0) & 0x400:
        raise ValueError('Legătură simbolică sau punct de reparsare refuzat.')
    if not (stat.S_ISDIR(st.st_mode) or stat.S_ISREG(st.st_mode)):
        raise ValueError('Tip de fișier special refuzat.')
    return st


def checked_root(workspace):
    raw = os.fspath(workspace)
    if raw.startswith(('\\\\', '//')):
        raise ValueError('Workspace de rețea refuzat.')
    p = Path(os.path.abspath(raw))
    for component in (*reversed(p.parents), p):
        _check_stat(component)
    if not p.is_dir():
        raise ValueError('Workspace-ul nu este un director.')
    # Do not use a drive root or the entire home folder as an implicit scope.
    if p == Path(p.anchor) or p == Path.home().resolve():
        raise ValueError('Selectează un director de proiect, nu rădăcina discului sau profilul utilizatorului.')
    for part in p.parts[1:]:
        _check_name(part)
    return p


def checked_target(root, relative, *, allow_missing=False, allow_root=False):
    root = checked_root(root)
    if not isinstance(relative, str) or not relative.strip() or len(relative) > 1024:
        raise ValueError('Cale relativă lipsă sau invalidă.')
    raw = relative.replace('\\', '/')
    if raw == '.' and allow_root:
        return root
    if raw.startswith('/') or ntpath.splitdrive(raw)[0]:
        raise ValueError('Căile absolute nu sunt permise; folosește o cale relativă în workspace.')
    pieces = raw.split('/')
    p = root
    for i, part in enumerate(pieces):
        if part in ('', '.', '..'):
            raise ValueError('Cale relativă ambiguă sau traversare refuzată.')
        _check_name(part)
        p = p / part
        try:
            st = _check_stat(p)
        except FileNotFoundError:
            if allow_missing and i == len(pieces) - 1:
                return p
            raise ValueError('Calea sau directorul părinte nu există.') from None
        if i < len(pieces)-1 and not stat.S_ISDIR(st.st_mode):
            raise ValueError('Componenta intermediară nu este un director.')
    return p


def list_visible(root, relative):
    p = checked_target(root, relative, allow_root=True)
    if not p.is_dir():
        raise ValueError('Nu este director.')
    names = []
    for entry in p.iterdir():
        try:
            _check_name(entry.name)
            st = _check_stat(entry)
        except (ValueError, OSError):
            continue
        names.append(entry.name + ('/' if stat.S_ISDIR(st.st_mode) else ''))
        if len(names) >= 120:
            return '\n'.join(sorted(names)) + '\n... (inventar parțial)'
    return '\n'.join(sorted(names)) or '(gol)'


def search_visible(root, relative, name):
    """Bounded filename search, no content reads, links, private paths or shell."""
    if not isinstance(name, str) or not name.strip() or len(name) > 160 or any(c in name for c in '/\\\x00'):
        raise ValueError('Introdu un nume sau fragment de nume, nu o cale.')
    root = checked_root(root)
    start = checked_target(root, relative, allow_root=True)
    if not start.is_dir():
        raise ValueError('Căutarea necesită un director.')
    needle = name.casefold().strip()
    stack = [start]
    matches = []
    output_chars = 0
    scanned = skipped = 0
    deadline = time.monotonic() + 2.0
    partial = False
    while stack and not partial:
        if time.monotonic() >= deadline:
            partial = True
            break
        folder = stack.pop()
        try:
            # Recheck the complete path before entering each directory.
            checked_target(root, folder.relative_to(root).as_posix(), allow_root=True)
            with os.scandir(folder) as entries:
                for entry in entries:
                    if scanned >= 10000 or len(matches) >= 60 or time.monotonic() >= deadline:
                        partial = True
                        break
                    scanned += 1
                    try:
                        _check_name(entry.name)
                        p = Path(entry.path)
                        st = _check_stat(p)
                    except (OSError, ValueError):
                        skipped += 1
                        continue
                    if stat.S_ISDIR(st.st_mode):
                        stack.append(p)
                    elif needle in entry.name.casefold():
                        rel = p.relative_to(root).as_posix()
                        if len(rel) > 1024 or output_chars + len(rel) > 6000:
                            partial = True
                            break
                        matches.append(rel)
                        output_chars += len(rel)
        except (OSError, ValueError):
            skipped += 1
    return json.dumps({'matches': sorted(matches), 'scanned': scanned, 'excluded_or_unreadable': skipped,
                       'partial': partial, 'scope': relative, 'note': 'Numai nume; rezultatele sunt căi relative. Fără acces în afara directorului.'}, ensure_ascii=False)


def preview_change(root, relative, content):
    """Return a reviewable diff; never creates, overwrites, renames or deletes a file."""
    if not isinstance(content, str):
        raise ValueError('Conținutul propus trebuie să fie text.')
    p = checked_target(root, relative, allow_missing=True)
    if p.suffix.lower() not in _TEXT:
        raise ValueError('Previzualizarea acceptă numai tipuri text aprobate.')
    new = content.encode('utf-8')
    if len(new) > MAX_PREVIEW_BYTES or '\x00' in content or len(content.splitlines()) > MAX_PREVIEW_LINES:
        raise ValueError('Propunerea depășește limitele pentru previzualizare text.')
    try:
        st = _check_stat(p)
    except FileNotFoundError:
        old = None
    else:
        if not stat.S_ISREG(st.st_mode) or st.st_size > MAX_PREVIEW_BYTES:
            raise ValueError('Fișierul existent nu este text regulat de dimensiune acceptată.')
        with p.open('rb') as f:
            old = f.read(MAX_PREVIEW_BYTES + 1)
        if len(old) > MAX_PREVIEW_BYTES or b'\x00' in old:
            raise ValueError('Fișier binar sau prea mare.')
    before = '' if old is None else old.decode('utf-8', errors='strict')
    if len(before.splitlines()) > MAX_PREVIEW_LINES:
        raise ValueError('Fișierul existent are prea multe linii pentru previzualizare.')
    diff = '\n'.join(difflib.unified_diff(before.splitlines(), content.splitlines(),
                                        fromfile='existent/' + relative, tofile='propus/' + relative, lineterm=''))
    return {'status': 'PREVIEW_ONLY', 'applied': False, 'path': relative,
            'operation': 'create' if old is None else 'unchanged' if old == new else 'replace',
            'original_sha256': None if old is None else hashlib.sha256(old).hexdigest(),
            'proposed_sha256': hashlib.sha256(new).hexdigest(),
            'diff': diff[:MAX_DIFF_CHARS], 'diff_truncated': len(diff) > MAX_DIFF_CHARS,
            'line_endings': {'original_crlf': before.count('\r\n'), 'proposed_crlf': content.count('\r\n'),
                             'original_final_newline': before.endswith(('\r','\n')), 'proposed_final_newline': content.endswith(('\r','\n'))},
            'note': 'Nicio modificare aplicată. Diferența și identitatea fișierului trebuie revizuite de utilizator.'}


def execute_protected(tool, args, root, *, allow_preview, read_runner):
    """Independent policy at the execution boundary, not a model instruction."""
    if tool == PROPOSAL_TOOL:
        if not allow_preview:
            raise ValueError('Previzualizarea nu este autorizată în Read-only.')
        return json.dumps(preview_change(root, args.get('path'), args.get('content')), ensure_ascii=False)
    if tool not in READ_TOOLS:
        raise ValueError('Operație refuzată: analiza protejată nu execută comenzi sau scrieri.')
    if tool == 'search_files':
        return search_visible(root, args.get('path', '.'), args.get('name'))
    if tool == 'list_files':
        return list_visible(root, args.get('path', '.'))
    p = checked_target(root, args.get('path'))
    if tool != 'file_info' and not p.is_file():
        raise ValueError('Este necesar un fișier regulat.')
    if tool != 'file_info' and p.stat().st_size > 64 * 1024 * 1024:
        raise ValueError('Fișier peste limita analizei protejate (64 MiB).')
    return read_runner(tool, dict(args, path=p.relative_to(root).as_posix()), root)


def format_preview_observation(text):
    """Display preview data without altering the underlying recorded observation."""
    try:
        obj = json.loads(text)
        if not isinstance(obj, dict) or obj.get('status') != 'PREVIEW_ONLY' or obj.get('applied') is not False:
            return text
        lines = ['PREVIZUALIZARE — NEAPLICATĂ', 'Fișier: ' + str(obj['path']),
                 'Operație propusă: ' + str(obj['operation']),
                 'SHA-256 existent: ' + str(obj.get('original_sha256') or 'fișier nou'),
                 'SHA-256 propus: ' + str(obj['proposed_sha256']),
                 'Diferențe text:', str(obj.get('diff') or '(fără diferențe de linii; verifică hashurile și terminatorii de linie)')]
        if obj.get('diff_truncated'):
            lines.append('[Previzualizare trunchiată; nu reprezintă diferențele complete.]')
        if obj.get('line_endings'):
            lines.append('Terminatori de linie: ' + json.dumps(obj['line_endings'], ensure_ascii=False))
        return '\n'.join(lines)
    except (ValueError, KeyError, TypeError):
        return text
