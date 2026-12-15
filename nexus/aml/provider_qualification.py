"""Offline candidate inventory and conservative quota estimates. No routing or execution."""
from __future__ import annotations

import os
import shutil
from typing import Mapping

from aml.provider_budget import PROBE_NAMES
GEMINI_MODELS = tuple(PROBE_NAMES)


def estimate_capacity(remaining: int | None, calls_per_mission: int, reserve: int) -> int | None:
    """Estimate using remaining shared project calls, minus an absolute reserve."""
    if type(calls_per_mission) is not int or calls_per_mission <= 0:
        raise ValueError('calls_per_mission must be a positive integer')
    if type(reserve) is not int or reserve < 0:
        raise ValueError('reserve must be a nonnegative integer')
    if remaining is None:
        return None
    if type(remaining) is not int or remaining < 0:
        raise ValueError('remaining must be a nonnegative integer')
    return max(0, remaining - reserve) // calls_per_mission


def candidate_inventory(environ: Mapping[str, str] | None = None, *, which=None) -> dict:
    """Explicit local check only. Never invoke binaries, inspect key files or print secrets."""
    env = os.environ if environ is None else environ
    lookup = shutil.which if which is None else which
    key = env.get('GEMINI_API_KEY', '')
    key_present = bool(key.strip()) if isinstance(key, str) else None
    try:
        found = bool(lookup('opencode'))
    except OSError:
        found = None  # Unknown, not a confirmed missing executable.
    return {
        'opencode_detected': found,
        'gemini_key_present': key_present,
        'gemini_models': GEMINI_MODELS,
        'qualification': 'NOT_QUALIFIED',
        'billing': 'NOT_VERIFIED',
        'quota': 'UNKNOWN',
        'operational_routing': False,
    }
