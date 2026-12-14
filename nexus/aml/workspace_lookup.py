"""Brain filename lookup. No file contents, subprocesses or external calls."""
from collections import deque
import os
from pathlib import Path
import re
import stat
import time

from nexus_protected_workspace import _check_name, _check_stat, checked_root, checked_target


_COMMAND = re.compile(
    r'(?:te rog[, ]+)?(?:caut[ăa]|g[ăa]se[șşs]te)\s+'
    r'(?:(fi[șşs]ier(?:ul|e|ele)?)(?:\s+(?:numit|cu numele))?\s+)?'
    r'(?:"([^"]+)"|„([^”"]+)[”"]|«([^»]+)»|(\S+))[?!]?', re.I)
_EXCLUDED = {'cache', 'caches', 'venv', 'site-packages', 'dist', 'build', 'vendor',
             'private', 'tokens', 'passwords', 'keys', 'profiles', 'user data'}
_SENSITIVE = re.compile(r'(?:^|[._ -])(?:secrets?|tokens?|credentials?|passwords?|api[_-]?key|id_rsa|id_ed25519)(?:[._ -]|$)', re.I)
_MAX_ENTRIES = 8000
_MAX_RESULTS = 12
_SECONDS = 1.5


def _valid_query(name):
    return (isinstance(name, str) and 1 <= len(name) <= 120 and name == name.strip()
            and re.fullmatch(r'[\w][\w .-]*', name) and '..' not in name
            and not name.endswith('.') and not _SENSITIVE.search(name))


def parse_lookup(text):
    """Recognize only a direct request for a filename or quoted fragment."""
    if not isinstance(text, str) or len(text) > 200 or not text.isprintable():
        return None
    match = _COMMAND.fullmatch(text.strip())
    if not match:
        return None
    noun, straight, romanian, angled, bare = match.groups()
    if bare:
        bare = bare.rstrip('?!')
        if not noun and '.' not in bare:
            return None
    name = straight or romanian or angled or bare
    return name if _valid_query(name) else None


def _visible(path):
    name = path.name
    _check_name(name)
    if (name.startswith('.') or name.casefold() in _EXCLUDED or _SENSITIVE.search(name)
            or name.casefold().endswith(('.p12', '.kdbx', '.jks', '.der', '.db-wal', '.db-shm'))):
        raise ValueError('Element exclus.')
    info = _check_stat(path)
    if getattr(info, 'st_file_attributes', 0) & (stat.FILE_ATTRIBUTE_HIDDEN | stat.FILE_ATTRIBUTE_SYSTEM):
        raise ValueError('Element ascuns.')
    return info


def lookup_files(workspace, query):
    """Search by name under the configured project only. Run on a worker thread."""
    if not _valid_query(query):
        return 'Scrie un nume sau fragment de nume de fișier, fără cale sau comandă.'
    deadline = time.monotonic() + _SECONDS
    try:
        path = Path(workspace)
        if not path.is_absolute() or '..' in path.parts:
            raise ValueError('Workspace invalid.')
        root = checked_root(path)
        if root in Path.home().resolve().parents:
            raise ValueError('Workspace prea larg.')
        for part in (*reversed(root.parents), root):
            if part != Path(part.anchor):
                _visible(part)
    except (OSError, ValueError, TypeError, RuntimeError):
        return 'Workspace indisponibil sau nepermis. Alege un director local de proiect.'

    folders = deque([root])
    scanned = skipped = length = 0
    partial = False
    matches = []
    needle = query.casefold()
    while folders and not partial:
        if time.monotonic() >= deadline:
            partial = True
            break
        folder = folders.popleft()
        try:
            checked_target(root, folder.relative_to(root).as_posix(), allow_root=True)
            _visible(folder)
            with os.scandir(folder) as entries:
                for entry in entries:
                    if scanned >= _MAX_ENTRIES or time.monotonic() >= deadline:
                        partial = True
                        break
                    scanned += 1
                    target = Path(entry.path)
                    try:
                        info = _visible(target)
                    except (OSError, ValueError):
                        skipped += 1
                        continue
                    if stat.S_ISDIR(info.st_mode):
                        folders.append(target)
                    elif needle in entry.name.casefold():
                        relative = target.relative_to(root).as_posix()
                        length += len(relative)
                        if length > 1800:
                            partial = True
                            break
                        matches.append(relative)
                        if len(matches) >= _MAX_RESULTS:
                            partial = True
                            break
        except (OSError, ValueError):
            skipped += 1
    summary = f'Căutare locală după nume · {len(matches)} potriviri · {scanned} elemente examinate.'
    if partial:
        summary += ' Rezultate parțiale. Restrânge numele.'
    if skipped:
        summary += f' {skipped} elemente excluse sau inaccesibile.'
    return '\n'.join([summary, *sorted(matches, key=str.casefold)])
