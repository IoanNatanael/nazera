"""Read-only preflight for the extracted NX-E7 cumulative patch."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import stat

MANIFEST = 'NX_E7_MANIFEST.json'


def digest(root: Path, name: str) -> str | None:
    """Hash only a regular, non-linked file beneath the explicit root."""
    rel = PurePosixPath(name)
    if (not rel.parts or rel.is_absolute() or '..' in rel.parts
            or '\\' in name or ':' in name or rel.as_posix() != name):
        raise ValueError('unsafe relative path')
    p = root
    for part in rel.parts:
        p = p / part
        try:
            info = p.lstat()
        except FileNotFoundError:
            return None
        if stat.S_ISLNK(info.st_mode) or getattr(info, 'st_file_attributes', 0) & 0x400:
            raise ValueError('linked or reparse path')
    if not stat.S_ISREG(info.st_mode):
        raise ValueError('not a regular file')
    h = hashlib.sha256()
    with p.open('rb') as f:
        for chunk in iter(lambda: f.read(65536), b''):
            h.update(chunk)
    return h.hexdigest()


def inspect(staging: Path, installed: Path, manifest: dict) -> dict:
    """No writes, no file copies, no app launch. Check only listed files."""
    if not staging.is_dir() or not installed.is_dir():
        raise ValueError('both roots must exist as directories')
    if staging.resolve() == installed.resolve():
        raise ValueError('staging and installation must be separate')
    files = manifest['files']
    if not isinstance(files, dict) or not files:
        raise ValueError('missing file inventory')
    rows = []
    for name, metadata in files.items():
        expected = metadata['sha256']
        try:
            source = digest(staging, name)
            if source != expected:
                state = 'PATCH_MISMATCH'
            else:
                current = digest(installed, name)
                if current == expected:
                    state = 'CURRENT'
                elif current is None:
                    state = 'MISSING_BASELINE' if metadata['baseline_sha256'] else 'NEW_FILE'
                elif current in metadata['known_previous_sha256']:
                    state = 'KNOWN_PREVIOUS'
                else:
                    state = 'LOCAL_CONFLICT'
        except (OSError, ValueError):
            state = 'PATH_UNREADABLE_OR_UNSAFE'
        rows.append({'file': name, 'state': state})
    safe_states = {'CURRENT', 'NEW_FILE', 'KNOWN_PREVIOUS'}
    counts = {s: sum(r['state'] == s for r in rows) for s in sorted({r['state'] for r in rows})}
    return {'status': 'LISTED_FILES_COMPATIBLE' if all(r['state'] in safe_states for r in rows) else 'REVIEW_REQUIRED',
            'scope': 'listed files only; not an installation or runtime qualification',
            'counts': counts, 'files': rows}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--installed-root', type=Path, required=True)
    args = parser.parse_args()
    staging = Path(__file__).resolve().parent
    try:
        manifest = json.loads((staging / MANIFEST).read_text(encoding='utf-8'))
        result = inspect(staging, args.installed_root, manifest)
    except (OSError, ValueError, KeyError, TypeError):
        print(json.dumps({'status': 'PREFLIGHT_UNAVAILABLE'}))
        return 2
    print(json.dumps(result, indent=2))
    return 0 if result['status'] == 'LISTED_FILES_COMPATIBLE' else 1


if __name__ == '__main__':
    raise SystemExit(main())
