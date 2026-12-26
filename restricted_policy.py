"""Process-lifetime policy for native simulator execution.

Captured at application startup. Runtime UI/API and approval-registry changes
cannot change it. Unknown values fail closed to Restricted.
"""
import os
import sys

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
