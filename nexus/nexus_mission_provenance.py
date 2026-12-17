"""Provenance for mission obligations: never mine NEXUS-generated prompts for tools.

The original coordinator mandate is the only source of required tools.
Known appended wrappers may be shown to an executor but may not add mandates.
Missing or mismatched provenance is an explicit block, not an empty tool set.
"""
import hashlib
import re

_INTERNAL_MARKERS = (
    '[NEXUS GITHUB DELIVERY RULE]:',
    '[MANDAT NEXUS-AML |',
)
_INJECTED_LINE = re.compile(
    r'(?m)^\s*\[(?:NEXUS GITHUB DELIVERY RULE|MANDAT NEXUS-AML\s*\||CHECKPOINT_RESUME\s)'
)


def mission_requirement_source(execution_prompt, original_prompt=None):
    """Return canonical mission wording; fail closed on unbound wrappers."""
    if type(execution_prompt) is not str or not execution_prompt.strip():
        raise ValueError('MISSION_REQUIREMENTS_PROVENANCE_MISSING')
    shown = execution_prompt.strip()
    if original_prompt is None:
        if _INJECTED_LINE.search(shown):
            raise ValueError('MISSION_REQUIREMENTS_PROVENANCE_MISSING')
        return shown
    if type(original_prompt) is not str or not original_prompt.strip():
        raise ValueError('MISSION_REQUIREMENTS_PROVENANCE_MISSING')
    original = original_prompt.strip()
    if shown == original:
        return original
    if not shown.startswith(original):
        raise ValueError('MISSION_REQUIREMENTS_PROVENANCE_MISMATCH')
    suffix = shown[len(original):]
    heading = suffix.lstrip(' \t\r\n')
    spacer = suffix[:len(suffix) - len(heading)]
    # The original may end in newlines; NEXUS appends two more. Whitespace
    # may precede the known marker, but never arbitrary added task prose.
    if spacer.count('\n') < 2 or not any(heading.startswith(marker) for marker in _INTERNAL_MARKERS):
        raise ValueError('MISSION_REQUIREMENTS_PROVENANCE_MISMATCH')
    return original


def mission_requirement_digest(canonical_prompt):
    return hashlib.sha256(canonical_prompt.encode('utf-8')).hexdigest()
