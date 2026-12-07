"""Process-lifetime policy for native simulator execution.

Captured at application startup. Runtime UI/API and approval-registry changes
cannot change it. Unknown values fail closed to Restricted.
"""
import os

_STARTUP_POLICY = os.environ.get('NAZERA_SESSION_POLICY', 'restricted').strip().lower()
RESTRICTED_SESSION = _STARTUP_POLICY != 'standard'


def native_simulation_denied():
    return RESTRICTED_SESSION
