"""Detached metadata classifier; no content access or operational authority."""
from enum import StrEnum
import math
import re


class RowKind(StrEnum):
    LEGACY = 'LEGACY'
    PROJECT_VECTOR = 'PROJECT_VECTOR'
    FACTUAL = 'FACTUAL'
    HOLD = 'HOLD'


def _hex(value, size):
    return type(value) is str and re.fullmatch(r'[0-9a-f]{%d}' % size, value) is not None


def _text(value, cap):
    if type(value) is not str:
        return False
    try:
        return 0 < len(value.encode('utf-8')) <= cap
    except UnicodeError:
        return False


def _size(value, cap):
    return type(value) is int and 1 <= value <= cap


def classify_row(row, registered_projects):
    """Return a category only. Caller supplies a trusted project-ID tuple.

    This is metadata shape validation, not authorization or content validation.
    """
    if (type(registered_projects) is not tuple
            or len(registered_projects) > 256
            or not all(_hex(p, 32) for p in registered_projects)
            or len(set(registered_projects)) != len(registered_projects)
            or type(row) is not tuple or len(row) != 9):
        return RowKind.HOLD
    cid, space, source, scope, ct, cb, vt, vb, ts = row
    if not (_hex(cid, 64) and _text(space, 256) and _text(source, 500)
            and _text(scope, 64) and type(ct) is str and ct == 'text'
            and _size(cb, 4096) and type(ts) is float
            and math.isfinite(ts) and ts >= 0):
        return RowKind.HOLD
    factual_prefix = 'project:v1:factual:'
    if space == 'fixture:factual:v1' or scope.startswith(factual_prefix):
        suffix = scope[len(factual_prefix):]
        if (space == 'fixture:factual:v1' and scope.startswith(factual_prefix)
                and (suffix == 'personal' or suffix in registered_projects)
                and _hex(source, 32) and type(vt) is str and vt == 'null'
                and vb is None):
            return RowKind.FACTUAL
        return RowKind.HOLD
    if not (type(vt) is str and vt == 'text' and _size(vb, 1024)):
        return RowKind.HOLD
    if scope.startswith('project:v1:') or space == 'fixture:project-vector:v1':
        if (scope.startswith('project:v1:') and scope[11:] in registered_projects
                and space == 'fixture:project-vector:v1' and _hex(source, 32)):
            return RowKind.PROJECT_VECTOR
        return RowKind.HOLD
    if scope == 'global' or _hex(scope, 12):
        return RowKind.LEGACY
    return RowKind.HOLD
