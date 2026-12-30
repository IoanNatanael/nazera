"""Process-lifetime policy for native simulator execution.

Captured at application startup. Runtime UI/API and approval-registry changes
cannot change it. Unknown values fail closed to Restricted.
"""
import os
import sys
from dataclasses import dataclass, fields
from enum import Enum

_STARTUP_POLICY = os.environ.get('NAZERA_SESSION_POLICY', 'restricted').strip().lower()
RESTRICTED_SESSION = _STARTUP_POLICY != 'standard'
OFFLINE_DEMO = False


def _deny_outbound(event, args):
    if event in ('socket.connect', 'socket.sendto', 'socket.sendmsg',
                 'socket.getaddrinfo', 'socket.gethostbyname', 'socket.gethostbyaddr',
                 'socket.getnameinfo', 'subprocess.Popen', 'os.system', 'os.startfile',
                 'os.spawn', 'os.exec', 'webbrowser.open', 'urllib.Request'):
        raise PermissionError('Offline demo')


def arm_offline_demo(proposal, owned_id, console, output, pin, *, launch_check=None):
    """Internal, one way, before application imports. No HTTP or environment switch."""
    global OFFLINE_DEMO
    from tools.restricted_demo import run_demo
    profile, parent_id = proposal
    if (OFFLINE_DEMO or not RESTRICTED_SESSION or os.name != 'nt'
            or set(map(str.upper, os.environ)) != {'SYSTEMROOT', 'RSA_DATA'}
            or os.environ['RSA_DATA'] != str(profile)
            or any(name in sys.modules for name in
                   ('app', 'engine', 'storage_paths', 'gemini_api', 'quotas', 'export_guard'))):
        raise RuntimeError('Offline startup refused')
    paths = run_demo.confirm_handoff(profile, parent_id, owned_id, console, output, pin,
                                     launch_check=launch_check)
    sys.addaudithook(_deny_outbound)
    OFFLINE_DEMO = True
    return paths


def native_simulation_denied():
    return RESTRICTED_SESSION


class FixtureObservation(Enum):
    """Synthetic observation only; never an operational grant."""

    VERIFIED = 'VERIFIED'
    FALSE = 'FALSE'
    UNKNOWN = 'UNKNOWN'


@dataclass(frozen=True, slots=True)
class CurrentStartFixture:
    """Independent host-supplied synthetic observations.

    This type does not establish provenance or inspect a real host.
    No CLI, environment, HTTP or registry conversion is provided.
    """

    source_pin: FixtureObservation
    prerequisite: FixtureObservation
    owner_current: FixtureObservation
    profile_fresh: FixtureObservation
    lock_current: FixtureObservation
    isolation: FixtureObservation
    port_available: FixtureObservation
    restricted_policy: FixtureObservation
    stop_clear: FixtureObservation
    expiry_current: FixtureObservation
    consent_current: FixtureObservation


@dataclass(frozen=True, slots=True)
class CurrentStartDecision:
    state: str
    operational_authority: bool = False
    synthetic_only: bool = True


_CURRENT_START_HOLD = CurrentStartDecision('HOLD_CURRENT_START')
_CURRENT_START_READY = CurrentStartDecision('READY_ONLY')


def current_start_preflight(observations=None):
    """Pure synthetic fixture decision, never startup authorization.

    The independent fixture host must supply all observations.
    This function does not measure source, host, time or ownership.
    Unknown, false, absent and non-exact shapes fail closed.
    No profile access, recovery, listener, native arm or I/O.
    """
    if type(observations) is not CurrentStartFixture:
        return _CURRENT_START_HOLD
    try:
        for field in fields(CurrentStartFixture):
            value = getattr(observations, field.name)
            if type(value) is not FixtureObservation:
                return _CURRENT_START_HOLD
            if value is not FixtureObservation.VERIFIED:
                return _CURRENT_START_HOLD
    except Exception:
        return _CURRENT_START_HOLD
    return _CURRENT_START_READY
