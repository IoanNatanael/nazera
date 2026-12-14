"""NICE 1.1: small user-initiated read-only desktop/workspace helpers.
Not an agent tool, shell runner, OS sandbox, or an authorization for edits.
Only explicit UI selections are passed here. No model or network calls.
"""
from __future__ import annotations

import ast
import base64
import csv
import hashlib
import io
from dataclasses import dataclass
from pathlib import Path

from nexus_adaptive import strict_json
from nexus_controlled_files import read_snapshot
from nexus_desktop_interaction import desktop_command, describe_snapshots, expected_count, MAX_IMAGE
from nexus_protected_workspace import checked_root, checked_target

MAX_FILES = 4
IMAGE_SUFFIXES = {'.png', '.jpg', '.jpeg', '.webp', '.bmp'}


def selected_root(configured, bound=None):
    root = checked_root(configured)
    if bound and checked_root(bound) != root:
        raise ValueError('Workspace-ul conversației nu mai corespunde celui selectat.')
    return root


def capture_draft(draft, attachments):
    """Return proposed composer text without mutating draft or attachments."""
    draft = str(draft or '').strip()
    parsed = desktop_command(draft)
    if draft.startswith('/') and parsed is None:
        raise ValueError('Finalizează comanda curentă înainte de captură.')
    command, objective = parsed or ('/desktop', draft)
    if len(attachments) >= expected_count(command):
        raise ValueError('Numărul de capturi este deja complet.')
    if any(Path(a['name']).suffix.lower() not in IMAGE_SUFFIXES for a in attachments):
        raise ValueError('Trimite documentele separat de capturile desktop.')
    return command + ' ' + objective


def capture_attachment(data, attachments, *, approved=False):
    if approved is not True:
        raise ValueError('Previzualizarea capturii trebuie aprobată explicit.')
    if not isinstance(data, bytes) or len(data) > MAX_IMAGE:
        raise ValueError('Captura trebuie să fie PNG normalizat.')
    snap, = describe_snapshots('/desktop', [base64.b64encode(data).decode('ascii')])
    if any(a.get('clipboard_sha') == snap.digest or a.get('data') == data for a in attachments):
        raise ValueError('Captura este deja atașată.')
    return {'name': f'desktop-{snap.digest[:12]}.png', 'path': None, 'size': len(data),
            'data': data, 'clipboard_sha': snap.digest}


def selected_relative(root, path):
    """The picker supplies an absolute path. Reject aliases/traversal, never broaden scope."""
    root = checked_root(root)
    p = Path(path)
    if not p.is_absolute() or '..' in p.parts:
        raise ValueError('Selectează explicit un fișier din workspace.')
    try:
        rel = p.relative_to(root).as_posix()
    except ValueError:
        raise ValueError('Fișierul selectat este în afara workspace-ului.') from None
    target = checked_target(root, rel)
    if not target.is_file():
        raise ValueError('Este necesar un fișier regulat.')
    return rel


@dataclass(frozen=True)
class FileReview:
    path: str
    digest: str
    size: int
    status: str
    detail: str
    text: str


@dataclass(frozen=True)
class Review:
    root: str
    files: tuple[FileReview, ...]


def check_text(relative, text):
    """Static checks only: no import, execution, or test discovery in the workspace."""
    suffix = Path(relative).suffix.lower()
    try:
        if suffix == '.py':
            # compile creates a code object but does not execute it. Use both AST
            # and compiler to catch invalid contexts such as top-level return.
            ast.parse(text, filename=relative)
            compile(text, relative, 'exec', dont_inherit=True)
            return 'STATIC_PASS', 'Python: sintaxă validă; codul nu a fost executat.'
        if suffix == '.json':
            strict_json(text)
            return 'STATIC_PASS', 'JSON strict: sintaxă validă; chei duplicate respinse.'
        if suffix == '.csv':
            rows = list(csv.reader(io.StringIO(text, newline=''), strict=True))
            if not rows or not rows[0] or any(len(row) != len(rows[0]) for row in rows):
                return 'STATIC_FAIL', 'CSV cu virgulă: tabel gol sau număr inegal de coloane.'
            return 'STATIC_PASS', f'CSV cu virgulă: {len(rows)} rânduri, {len(rows[0])} coloane.'
        return 'NOT_CHECKED', 'Format text: conținut disponibil, fără validator specializat.'
    except (ValueError, SyntaxError, RecursionError, csv.Error) as exc:
        # Avoid dumping an entire source line or traceback into the status area.
        detail = getattr(exc, 'msg', str(exc)).splitlines()[0][:240]
        if isinstance(exc, SyntaxError) and exc.lineno:
            detail = f'Linia {exc.lineno}: {detail}'
        return 'STATIC_FAIL', detail


def review_files(root, paths):
    root = checked_root(root)
    if not isinstance(paths, (tuple, list)) or not 1 <= len(paths) <= MAX_FILES:
        raise ValueError(f'Selectează între 1 și {MAX_FILES} fișiere text existente.')
    relative = [selected_relative(root, p) for p in paths]
    if len({p.casefold() for p in relative}) != len(relative):
        raise ValueError('Selecția conține aceeași țintă de mai multe ori.')
    results = []
    for rel in relative:
        _, data, _ = read_snapshot(root, rel)
        text = data.decode('utf-8', errors='strict')
        status, detail = check_text(rel, text)
        results.append(FileReview(rel, hashlib.sha256(data).hexdigest(), len(data), status, detail, text))
    return Review(str(root), tuple(results))


def compare_reviews(before, after):
    if before.root != after.root or tuple(f.path for f in before.files) != tuple(f.path for f in after.files):
        raise ValueError('Comparația necesită același workspace și aceleași fișiere, în aceeași ordine.')
    return tuple((a.path, 'IDENTIC' if a.digest == b.digest else 'SCHIMBAT')
                 for a, b in zip(before.files, after.files))


def report_text(review, changes=()):
    lines = ['Verificare locală — doar citire', 'Workspace: ' + review.root,
             'Fișiere executate: 0 · Modificări efectuate: 0',
             'Validarea sintactică nu demonstrează corectitudinea funcțională.']
    change = dict(changes)
    for f in review.files:
        lines.extend(('', f'{f.path} · {f.status}' + (f' · {change[f.path]}' if f.path in change else ''),
                      f'{f.size} octeți · SHA-256: {f.digest}', f.detail))
    return '\n'.join(lines)
