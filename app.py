import sys

# Current direct entry is CHECK/READY_ONLY, never operational startup.
# No argv or environment value constitutes independent startup evidence.
# Historical in-process imports remain separate and unchanged.
if __name__ == '__main__':
    print('HOLD_CURRENT_START')
    if sys.argv[1:] != ['--check-ready-only']:
        print('Intrare directa refuzata. Folositi START.bat pentru verificare.')
    else:
        print('CHECK/READY_ONLY: dovada independenta necalificata.')
    print('Neverificate: sursa, prerechizite, proprietar, profil nou, lock.')
    print('Neverificate: izolare, port, politica, STOP, expirare, consimtamant.')
    print('Niciun profil accesat. Niciun serviciu pornit.')
    raise SystemExit(3)


import io, json, os, re, secrets, socket, string, time, webbrowser, threading, traceback
from email.message import Message
from html import escape
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import quote
from http_routes import parse as parse_route
import storage_paths
from restricted_policy import OFFLINE_DEMO

# Only an independently initialized in-process R1 host may skip ordinary services.
_rehearsal_fixture=sys.modules.get("project_file_import_rehearsal_fixture")
_REHEARSAL=(_rehearsal_fixture.app_intent() if _rehearsal_fixture is not None else False)
if _REHEARSAL and __name__=="__main__":
    raise SystemExit("HOLD: R2 not authorized")

# Resolve the session before engine/quotas imports can read the registry or
# credentials. An ambiguous Windows profile must fail without a traceback
# or initialization of a second workspace.
if __name__ == '__main__':
    try:
        paths = storage_paths.session_paths()
    except (storage_paths.ProfileError, OSError) as exc:
        raise SystemExit(f'Pornirea NAZERA a fost oprită. {exc}') from None

if not _REHEARSAL:
    import engine as e
    import autonomous_engine as ae
    import engineering_execution as engineering
    import intelligence_lab as il
    import external_providers as xp
    import capacity
    import tool_ecosystem as te
    import specialist_tools as st
    import semantic_memory as sm
    import data_engine as de
import execution_authority as authority
import export_guard
from identity import (
    AGENT_NAME, BENCHMARK_EXPORT, ORIGIN_SLOGAN, PORT, PROJECT_NAME,
    RELEASE, SLOGAN, STARTUP_TITLE, USER_AGENT, VERSION,
)

# Volatile operator session. No bootstrap credential, no persisted token.
_session_token=None
_pair_lock=threading.Lock()
_pair_pending=None
PAIR_PATH='/api/security/pair'
PAIR_PREFIX=b'POST /api/security/pair '
PAIR_TTL=120.0
PAIR_ATTEMPTS=5


def _valid_token(value):
    if _REHEARSAL:
        from project_file_import_rehearsal import token_current
        if not token_current(value):return False
    return _lexical_token(value)

def _lexical_token(value):
    # STOP remains independent of all rehearsal owner/registry checks.
    token=_session_token
    return (token is not None and type(value) is str and value.isascii()
            and len(value)<=128 and secrets.compare_digest(value,token))


def _header_token(headers):
    values=headers.get_all('X-Studio-Token',[])
    return values[0] if len(values)==1 else ''


def _issue_pair():
    global _pair_pending
    with _pair_lock:
        if _closing:return None
        _pair_pending=None
        code=secrets.token_urlsafe(16)  # 128 random bits, 22 ASCII characters
        export_guard.register_secret(code)
        if _closing:return None
        _pair_pending=(code,time.monotonic()+PAIR_TTL,PAIR_ATTEMPTS)
        return code


def _consume_pair(code,deadline):
    global _pair_pending,_session_token
    if not _pair_lock.acquire(timeout=_remaining(deadline)):
        raise TimeoutError
    try:
        if _closing or _pair_pending is None:return None
        expected,expires,tries=_pair_pending
        if time.monotonic()>=expires:
            _pair_pending=None;return None
        # Attempts are shared across all clients, not per source address.
        tries-=1
        match=(type(code) is str and code.isascii() and len(code)==22
               and secrets.compare_digest(code,expected))
        _pair_pending=None if match or tries<=0 else (expected,expires,tries)
        if not match:return None
        token=secrets.token_urlsafe(32)
        export_guard.register_secret(token)
        # No I/O, export registry or pairing lock acquisition inside STOP's fence.
        if not _stop_admission.acquire(timeout=_remaining(deadline)):
            raise TimeoutError
        try:
            if _closing or time.monotonic()>=min(expires,deadline):return None
            _session_token=token
            return token
        finally:_stop_admission.release()
    finally:_pair_lock.release()


class _ConsolePort:
    """Raw terminal descriptors avoid buffered stream locks at interpreter exit."""
    def __init__(self,stdin,stdout):
        self.input=stdin.fileno();self.output=stdout.fileno()
        self.stdin=stdin;self.stdout=stdout

    def interactive(self):
        return (self.stdin.isatty() and self.stdout.isatty()
                and os.isatty(self.input) and os.isatty(self.output))

    def read(self):
        # Poll rather than use a buffered blocking readline. Neither OS poll
        # nor console write has a physical hard-deadline guarantee.
        if os.name=='nt':
            import msvcrt
            # kbhit alone cannot distinguish an invalid console from idle.
            import ctypes
            count=ctypes.c_ulong()
            handle=ctypes.c_void_p(msvcrt.get_osfhandle(self.input))
            if not ctypes.windll.kernel32.GetNumberOfConsoleInputEvents(handle,ctypes.byref(count)):
                raise OSError
            if not msvcrt.kbhit():return None
            char=msvcrt.getwch()
            if char=='\r':return b'\n'
            return char.encode('ascii') if char.isascii() else b'\xff'
        import select
        if not select.select([self.input],[],[],.1)[0]:return None
        return os.read(self.input,1)

    def write(self,raw):
        if os.write(self.output,raw)!=len(raw):raise OSError

    def prompt(self):
        self.write(b'Asociere: tasteaza pair apoi Enter in aceasta consola. '
                   b'Pe Windows tastele nu se afiseaza. Nu introduce codul aici.\n')

    def publish(self,code):
        self.write(('Pairing code (120s, single use): '+code+'\n').encode('ascii'))


def _console_pair_reader(port,done,startup=None):
    """First poll and prompt precede rendezvous. No console I/O under locks."""
    global _pair_pending
    try:
        if not port.interactive():return
        matched=0
        first=True
        while not done.is_set() and not _closing:
            part=port.read()
            if done.is_set() or _closing:return
            if part is not None and (type(part) is not bytes or len(part)!=1):return
            if first:
                if startup is not None and startup.broken:return
                port.prompt()
                if startup is not None:startup.wait(timeout=2)
                first=False
            if part is None:
                done.wait(.1);continue
            if part!=b'\n':
                # Store only progress through the exact command. Reject to EOL.
                if matched>=0:
                    matched=matched+1 if b'pair\r'[matched:matched+1]==part else -1
                continue
            command=matched in (4,5)
            matched=0
            if not command:
                port.write(b'Comanda nerecunoscuta.\n')
                port.prompt()
                continue
            if not port.interactive():return
            code=_issue_pair()
            if code is None:return
            try:
                if done.is_set() or _closing or not port.interactive():raise OSError
                port.publish(code)
            except Exception:
                with _pair_lock:
                    if _pair_pending and _pair_pending[0]==code:_pair_pending=None
                return
    except Exception:
        # Never reflect terminal contents or exception arguments.
        return
    finally:
        if startup is not None and not done.is_set() and not _closing:
            startup.abort()
            with _pair_lock:_pair_pending=None
            try:
                port.write(b'HOLD: consola de asociere indisponibila. Ctrl+C pentru oprire.\n')
            except Exception:
                try:os.write(2,b'HOLD: pairing console unavailable. Ctrl+C to stop.\n')
                except OSError:pass


def start_pair_console(stdin,stdout,done):
    try:
        port=_ConsolePort(stdin,stdout)
        if not port.interactive():return False
        startup=threading.Barrier(2)
        threading.Thread(target=_console_pair_reader,args=(port,done,startup),daemon=True).start()
        startup.wait(timeout=2)
        return not done.is_set() and not _closing
    except Exception:return False

MISSION_GATE=threading.RLock()
PAGE_CSP="default-src 'self'; object-src 'none'; base-uri 'none'; form-action 'self'; frame-ancestors 'none'"
DOWNLOAD_CSP="sandbox; default-src 'none'; frame-ancestors 'none'"
STATIC={'/style.css':'text/css; charset=utf-8','/ui.js':'text/javascript; charset=utf-8'}

def check_legacy_idle():
    if e.ACTIVE or any(m['status'] in ('planning','running') for m in e.all_missions()):
        raise ValueError('O misiune clasică este activă; așteaptă înainte de NAZENT')

def check_agent_idle():
    if ae.ACTIVE or any(m['status']=='running' for m in ae.list_missions()):
        raise ValueError('NAZENT este activ; oprește sau așteaptă misiunea autonomă')


def _handoff_session(server):
    import project_mission_handoff as hand
    from project_mission_software_http import isolated as software_isolated
    from project_mission_execution_http import isolated
    if software_isolated(server) or isolated(server):return True
    # An independently injected receipt pointer without its handoff binding
    # is also an orphan. Classification is sticky and grants no permission.
    if hasattr(server,'_project_mission_handoff_read_permit'):
        try:
            with hand._SERVERS_LOCK:hand._SERVERS.add(server)
        except TypeError:pass
        return True
    return hand.isolated_server(server)

def _handoff_project_allowed(server):
    if OFFLINE_DEMO or _closing:return False
    from project_mission_handoff import project_allowed
    return project_allowed(server,_session_token)

def _file_text_fixture_observed(server):
    if server is None:return False
    if not hasattr(server,'_project_file_text_preview_fixture') and 'project_file_text_preview_http' not in sys.modules:
        return False
    from project_file_text_preview_http import _registered,_known
    try:
        _registered(server)
        return _known(server) or hasattr(server,'_project_file_text_preview_fixture')
    except Exception:
        return hasattr(server,'_project_file_text_preview_fixture')


def _file_import_fixture_observed(server):
    if server is None:return False
    if not hasattr(server,'_project_file_import_fixture') and 'project_file_import_http' not in sys.modules:
        return False
    from project_file_import_http import observed
    return observed(server)


def render_index(server=None):
    if _REHEARSAL:raise RuntimeError('Rehearsal HOLD')
    if _file_import_fixture_observed(server):raise RuntimeError('Private import fixture')
    from project_mission_software_http import isolated as software_isolated
    from project_mission_execution_http import isolated
    if software_isolated(server) or isolated(server):raise RuntimeError('Private selected execution fixture')
    page = (e.ROOT / 'static/index.html').read_text(encoding='utf-8')
    if OFFLINE_DEMO:
        if page.count('<html ') != 1:raise RuntimeError('Offline UI unavailable')
        page = page.replace('<html ', '<html data-offline-demo="1" ')
    elif (getattr(server,'_project_create_conversation_fixture',None) is not None
          and getattr(server,'_project_read_only_fixture',None) is not None):
        # Presentation only. Ordinary/read-only root never imports the adapter.
        try:
            from project_fixture_create_conversation_http import _store
            _store(server._project_create_conversation_fixture,server._project_read_only_fixture)
            if page.count('<html ')==1:
                page=page.replace('<html ', '<html data-project-create-fixture="1" ')
        except Exception:
            pass  # No marker on unavailable, mismatched, poisoned or stopped fixture.
    if (not OFFLINE_DEMO and getattr(server,'_project_append_note_fixture',None) is not None
            and getattr(server,'_project_read_only_fixture',None) is not None):
        # Independent presentation only; create permission is neither required
        # nor sufficient. Existing append binding remains the sole authority.
        try:
            from project_fixture_append_note_http import _store as append_store
            append_store(server._project_append_note_fixture,server._project_read_only_fixture)
            if page.count('<html ')==1:
                page=page.replace('<html ', '<html data-project-append-fixture="1" ')
        except Exception:
            pass
    # NZ471: independent non-content marker, never a draft read or permission.
    draft=getattr(server,'_project_draft_fixture',None)
    read=getattr(server,'_project_read_only_fixture',None)
    current=_session_token
    if (not OFFLINE_DEMO and not _closing and current and _valid_token(current)
            and not authority._STOP.is_set()
            and not hasattr(server,'_adaptive_budget_preview_fixture')
            and draft is not None and read is not None):
        try:
            from project_fixture_draft_http import _store as draft_store
            draft_store(draft,read)
            if (not OFFLINE_DEMO and not _closing and _session_token==current
                    and _valid_token(current) and not authority._STOP.is_set()
                    and getattr(server,'_project_draft_fixture',None) is draft
                    and getattr(server,'_project_read_only_fixture',None) is read
                    and not hasattr(server,'_adaptive_budget_preview_fixture')
                    and page.count('<html ')==1):
                page=page.replace('<html ', '<html data-project-draft-fixture="1" ')
        except Exception:
            pass  # No marker on uncertain, stopped, mismatched or unpaired fixture.
    # NZ477: P context summary presentation only, never inspect a packet.
    context=getattr(server,'_project_context_preview_fixture',None)
    current=_session_token
    if (not OFFLINE_DEMO and not _closing and current and _valid_token(current)
            and not authority._STOP.is_set()
            and not hasattr(server,'_adaptive_budget_preview_fixture')
            and context is not None and read is not None):
        try:
            from dataclasses import asdict
            from project_context_preview_http import _FixtureContextBinding,_store as context_store,capture,_same,cp,pm
            if type(context) is _FixtureContextBinding:
                pins=capture(context)
                store=context_store(context,read)
                permit=context.permit
                cp._current(context.provider,context.owner,context.approval)
                observed=context.owner.observe()
                if (type(permit) is pm.ProjectMemoryPermit
                        and type(permit.identity) is pm.MemoryFixtureIdentity
                        and pm._hex(permit.project_id,32) and pm._hex(permit.conversation_id,32)
                        and permit.identity.project_identity==read.pin.identity
                        and cp._digest(asdict(permit))==context.approval.memory_permit_sha256
                        and type(observed) is pm.MemoryFixtureIdentity and observed==permit.identity
                        and context.provider.approved_context() is context.approval
                        and context.owner.approved_permit() is permit
                        and context.provider.memory_owner() is context.owner
                        and context.owner.project_store() is store
                        and context_store(context,read) is store and _same(context,pins)
                        and context.provider.approved_context() is context.approval
                        and context.owner.approved_permit() is permit
                        and context.provider.memory_owner() is context.owner
                        and context.owner.export_boundary() is context.boundary
                        and pm._boundary_bound(context.boundary)
                        and not OFFLINE_DEMO and not _closing and _session_token==current
                        and _valid_token(current) and not authority._STOP.is_set()
                        and getattr(server,'_project_context_preview_fixture',None) is context
                        and getattr(server,'_project_read_only_fixture',None) is read
                        and not hasattr(server,'_adaptive_budget_preview_fixture')
                        and page.count('<html ')==1):
                    page=page.replace('<html ', '<html data-project-context-fixture="1" ')
        except Exception:
            pass  # No marker on any unavailable or ambiguous fixture.
    # NZ484: paired explicit registration presentation only; no root/DB query.
    registration=getattr(server,'_project_register_fixture',None)
    current=_session_token
    if (registration is not None and read is not None and current
            and not OFFLINE_DEMO and not _closing and _valid_token(current)
            and not authority._STOP.is_set() and not hasattr(server,'_adaptive_budget_preview_fixture')):
        try:
            from project_fixture_register_http import current_binding
            def still_current():
                return (not OFFLINE_DEMO and not _closing and _session_token==current
                        and _valid_token(current) and not authority._STOP.is_set()
                        and getattr(server,'_project_register_fixture',None) is registration
                        and getattr(server,'_project_read_only_fixture',None) is read
                        and not hasattr(server,'_adaptive_budget_preview_fixture'))
            current_binding(registration,read,server,current,still_current)
            if still_current() and page.count('<html ')==1:
                page=page.replace('<html ', '<html data-project-register-fixture="1" ')
        except Exception:
            pass
    # NZ488: presentation only; never read the approved saved goal.
    current=_session_token
    if (getattr(server,'_project_goal_preflight_fixture',None) is not None
            and current and not OFFLINE_DEMO and not _closing
            and not authority._STOP.is_set() and not hasattr(server,'_adaptive_budget_preview_fixture')):
        try:
            from project_goal_preflight_marker import present
            def goal_session_current():
                return (not OFFLINE_DEMO and not _closing and _session_token==current
                        and _valid_token(current) and not authority._STOP.is_set()
                        and not hasattr(server,'_adaptive_budget_preview_fixture'))
            if present(server,current,goal_session_current) and goal_session_current() and page.count('<html ')==1:
                page=page.replace('<html ', '<html data-project-goal-preflight-fixture="1" ')
        except Exception:
            pass
    # NZ493: marker only, exact current independent fixture bindings.
    current=_session_token
    if (getattr(server,'_project_mission_handoff_fixture',None) is not None
            and getattr(server,'_project_mission_handoff_read_permit',None) is not None
            and current and not OFFLINE_DEMO and not _closing
            and not authority._STOP.is_set() and not hasattr(server,'_adaptive_budget_preview_fixture')):
        try:
            from project_mission_handoff_marker import present as handoff_present
            def handoff_session_current():
                return (not OFFLINE_DEMO and not _closing and _session_token==current
                        and _valid_token(current) and not authority._STOP.is_set()
                        and not hasattr(server,'_adaptive_budget_preview_fixture'))
            if handoff_present(server,current,handoff_session_current) and handoff_session_current() and page.count('<html ')==1:
                page=page.replace('<html ', '<html data-project-mission-handoff-fixture="1" ')
        except Exception:
            pass
    # NZ558: metadata-only independent file-tree marker, not a read or grant.
    # Observe a formerly registered server even if its marker was removed.
    if hasattr(server,'_project_file_tree_fixture') or 'project_file_tree_http' in sys.modules:
        try:
            from project_file_tree_http import presentation as file_tree_present
            captured_token=_session_token
            def file_tree_current():
                return (not OFFLINE_DEMO and not _closing and captured_token
                        and _valid_token(captured_token) and _session_token==captured_token
                        and not authority._STOP.is_set()
                        and not hasattr(server,'_adaptive_budget_preview_fixture'))
            if file_tree_present(server,captured_token,file_tree_current) and page.count('<html ')==1:
                marked=page.replace('<html ', '<html data-project-file-tree-fixture="1" ')
                if file_tree_present(server,captured_token,file_tree_current):page=marked
        except Exception:
            pass
    # NZ561: independent literal text presentation, never a content grant.
    # Observe orphan/removal even without the tree marker, but advertise
    # only when the actual NZ558 marker and both registrations are current.
    if _file_text_fixture_observed(server):
        try:
            from project_file_text_preview_http import presentation as text_present
            text_token=_session_token
            def text_current():
                return (not OFFLINE_DEMO and not _closing and text_token
                        and _valid_token(text_token) and _session_token==text_token
                        and not authority._STOP.is_set()
                        and not hasattr(server,'_adaptive_budget_preview_fixture'))
            if ('data-project-file-tree-fixture="1"' in page and page.count('<html ')==1
                    and text_present(server,text_token,text_current)):
                marked=page.replace('<html ', '<html data-project-file-text-preview-fixture="1" ')
                if text_present(server,text_token,text_current):page=marked
        except Exception:
            pass
    # NZ463: non-sensitive C presentation marker only. Never read a ledger,
    # evaluate a preview, discover an owner or co-enable a P fixture here.
    p_attrs=('_project_read_only_fixture','_project_create_conversation_fixture',
             '_project_append_note_fixture','_project_draft_fixture','_project_context_preview_fixture','_project_register_fixture','_project_goal_preflight_fixture','_project_mission_handoff_fixture','_project_file_tree_fixture','_project_file_text_preview_fixture')
    if not OFFLINE_DEMO and not _handoff_session(server) and not _file_text_fixture_observed(server) and not any(hasattr(server,key) for key in p_attrs):
        binding=getattr(server,'_adaptive_budget_preview_fixture',None)
        if binding is not None:
            try:
                from adaptive_budget_preview_http import _valid, history, native
                if _valid(binding) and not binding.stop_latch.is_set():
                    history._authority_inputs(binding.permit,binding.verifier,binding.witnesses,
                        binding.approval,binding.observations,binding.proposal)
                    native._owner(binding.owner,binding.permit.identity)
                    if (_valid(binding) and not binding.stop_latch.is_set()
                            and getattr(server,'_adaptive_budget_preview_fixture',None) is binding
                            and not _handoff_session(server) and not any(hasattr(server,key) for key in p_attrs)
                            and page.count('<html ')==1):
                        page=page.replace('<html ', '<html data-budget-preview-fixture="1" ')
                else:
                    # NZ475 initial kind: presentation only, independently
                    # pinned exact owner/approval and already paired page.
                    from initial_director_budget_preview import FixtureBinding,_inputs,stop_signal
                    from initial_director_budget_preview_http import capture
                    session=_session_token
                    if (type(binding) is FixtureBinding and session and _valid_token(session)
                            and not _closing and not authority._STOP.is_set()):
                        pins=capture(binding)
                        permit,_,_=_inputs(binding,'C_INITIAL',False,False,False)
                        path=native._owner(binding.owner,permit.identity)
                        # Marker existence only: no ledger, anchor or payload read.
                        if (not stop_signal.requested(path.parent)
                                and all(x is y for x,y in zip(capture(binding),pins))
                                and _inputs(binding,'C_INITIAL',False,False,False)
                                and not OFFLINE_DEMO and not _closing and _session_token==session
                                and _valid_token(session) and not authority._STOP.is_set()
                                and getattr(server,'_adaptive_budget_preview_fixture',None) is binding
                                and not _handoff_session(server) and not any(hasattr(server,key) for key in p_attrs)
                                and page.count('<html ')==1):
                            page=page.replace('<html ', '<html data-budget-preview-fixture="1" data-budget-preview-kind="initial" ')
            except Exception:
                pass  # No marker on invalid/foreign/unavailable C binding.
    for key, value in {
        'PROJECT_NAME': PROJECT_NAME,
        'PROJECT_MARK': PROJECT_NAME[0],
        'AGENT_NAME': AGENT_NAME,
        'APP_VERSION': VERSION,
        'SLOGAN': SLOGAN,
        'ORIGIN_SLOGAN': ORIGIN_SLOGAN,
    }.items():
        page = page.replace(f'__{key}__', escape(value))
    return page


def _render_selected_offline_fixture(server):
    """Private in-process presentation. Not a route, pairing or launch path."""
    from project_mission_execution_http import presentation,isolated
    from project_mission_handoff import research_isolated,pump_isolated
    session=_session_token
    def current():
        return (not pump_isolated(server) and not research_isolated(server) and not OFFLINE_DEMO and not _closing and not authority._STOP.is_set()
                and isinstance(session,str) and _valid_token(session) and isolated(server))
    if not current():return None
    ids=presentation(server,session,current)
    if ids is None:return None
    page=(e.ROOT/'static/index.html').read_text(encoding='utf-8')
    if page.count('<html ')!=1 or presentation(server,session,current)!=ids or not current():return None
    p,c,mid=ids
    page=page.replace('<html ',f'<html data-selected-offline-fixture="1" data-selected-offline-project="{p}" data-selected-offline-conversation="{c}" data-selected-offline-mid="{mid}" ',1)
    for key,value in {'PROJECT_NAME':PROJECT_NAME,'PROJECT_MARK':PROJECT_NAME[0],
                      'AGENT_NAME':AGENT_NAME,'APP_VERSION':VERSION,'SLOGAN':SLOGAN,
                      'ORIGIN_SLOGAN':ORIGIN_SLOGAN}.items():
        page=page.replace(f'__{key}__',escape(value))
    return page if presentation(server,session,current)==ids and current() else None


def _render_selected_software_fixture(server):
    """Private in-process historical presentation; never a served shell."""
    from project_mission_software_http import presentation,isolated
    from project_mission_handoff import research_isolated,pump_isolated
    session=_session_token
    def current():
        return (not pump_isolated(server) and not research_isolated(server) and not OFFLINE_DEMO and not _closing and not authority._STOP.is_set()
                and isinstance(session,str) and _valid_token(session) and isolated(server))
    if not current():return None
    ids=presentation(server,session,current)
    if ids is None:return None
    page=(e.ROOT/'static/index.html').read_text(encoding='utf-8')
    if page.count('<html ')!=1 or presentation(server,session,current)!=ids or not current():return None
    p,c,mid=ids
    page=page.replace('<html ',f'<html data-selected-software-fixture="1" data-selected-software-project="{p}" data-selected-software-conversation="{c}" data-selected-software-mid="{mid}" ',1)
    for key,value in {'PROJECT_NAME':PROJECT_NAME,'PROJECT_MARK':PROJECT_NAME[0],
                      'AGENT_NAME':AGENT_NAME,'APP_VERSION':VERSION,'SLOGAN':SLOGAN,
                      'ORIGIN_SLOGAN':ORIGIN_SLOGAN}.items():
        page=page.replace(f'__{key}__',escape(value))
    return page if presentation(server,session,current)==ids and current() else None


def _render_selected_research_fixture(server):
    """Private in-process historical RESEARCH presentation; never a served shell."""
    from project_mission_research_http import presentation,isolated
    from project_mission_handoff import pump_isolated
    session=_session_token
    def current():
        return (not pump_isolated(server) and not OFFLINE_DEMO and not _closing and not authority._STOP.is_set()
                and isinstance(session,str) and _valid_token(session) and isolated(server))
    if not current():return None
    ids=presentation(server,session,current)
    if ids is None:return None
    page=(e.ROOT/'static/index.html').read_text(encoding='utf-8')
    if page.count('<html ')!=1 or presentation(server,session,current)!=ids or not current():return None
    p,c,mid=ids
    page=page.replace('<html ',f'<html data-selected-research-fixture="1" data-selected-research-project="{p}" data-selected-research-conversation="{c}" data-selected-research-mid="{mid}" ',1)
    for key,value in {'PROJECT_NAME':PROJECT_NAME,'PROJECT_MARK':PROJECT_NAME[0],
                      'AGENT_NAME':AGENT_NAME,'APP_VERSION':VERSION,'SLOGAN':SLOGAN,
                      'ORIGIN_SLOGAN':ORIGIN_SLOGAN}.items():
        page=page.replace(f'__{key}__',escape(value))
    return page if presentation(server,session,current)==ids and current() else None


def _render_selected_pump_fixture(server):
    """Private in-process historical PUMP presentation; never a served shell."""
    from project_mission_handoff import research_isolated,pump_input_isolated
    same_pin=pump_input_isolated(server)
    if same_pin:
        from project_pump_ready_history_http import presentation,isolated
    else:
        from project_mission_pump_http import presentation,isolated
    session=_session_token
    def current():
        return (pump_input_isolated(server)==same_pin and not research_isolated(server) and not OFFLINE_DEMO and not _closing and not authority._STOP.is_set()
                and isinstance(session,str) and _valid_token(session) and isolated(server))
    if not current():return None
    ids=presentation(server,session,current)
    if ids is None:return None
    try:page=(e.ROOT/'static/index.html').read_text(encoding='utf-8')
    except (OSError,UnicodeError):return None
    if page.count('<html ')!=1 or presentation(server,session,current)!=ids or not current():return None
    p,c,mid=ids
    page=page.replace('<html ',f'<html data-selected-pump-fixture="1" data-selected-pump-project="{p}" data-selected-pump-conversation="{c}" data-selected-pump-mid="{mid}" ',1)
    for key,value in {'PROJECT_NAME':PROJECT_NAME,'PROJECT_MARK':PROJECT_NAME[0],
                      'AGENT_NAME':AGENT_NAME,'APP_VERSION':VERSION,'SLOGAN':SLOGAN,
                      'ORIGIN_SLOGAN':ORIGIN_SLOGAN}.items():
        page=page.replace(f'__{key}__',escape(value))
    return page if presentation(server,session,current)==ids and current() else None


def _render_selected_pump_input_fixture(server):
    """Private in-process metadata only; never a public renderer or route."""
    from project_pump_input_http import presentation
    from project_mission_handoff import pump_input_http_isolated
    session=_session_token
    def current():
        return (not OFFLINE_DEMO and not _closing and not authority._STOP.is_set()
                and isinstance(session,str) and _valid_token(session) and pump_input_http_isolated(server))
    if not current():return None
    ids=presentation(server,session,current)
    if ids is None:return None
    try:page=(e.ROOT/'static/index.html').read_text(encoding='utf-8')
    except (OSError,UnicodeError):return None
    if page.count('<html ')!=1 or presentation(server,session,current)!=ids or not current():return None
    p,c,phase=ids
    page=page.replace('<html ',f'<html data-selected-pump-input-fixture="1" data-selected-pump-input-project="{p}" data-selected-pump-input-conversation="{c}" data-selected-pump-input-phase="{phase}" ',1)
    for key,value in {'PROJECT_NAME':PROJECT_NAME,'PROJECT_MARK':PROJECT_NAME[0],
                      'AGENT_NAME':AGENT_NAME,'APP_VERSION':VERSION,'SLOGAN':SLOGAN,
                      'ORIGIN_SLOGAN':ORIGIN_SLOGAN}.items():
        page=page.replace(f'__{key}__',escape(value))
    return page if presentation(server,session,current)==ids and current() else None


MAX_HTTP_WORKERS=12
STOP_PATH='/api/security/emergency-stop'
STOP_PREFIX=b'POST /api/security/emergency-stop '
STOP_LINE_LIMIT=4096
STOP_HEADER_LIMIT=8192
STOP_BODY_LIMIT=256
STOP_SECONDS=1.0
ORDINARY_READ_SECONDS=30.0
ORDINARY_IDLE_SECONDS=5.0


def _guard_headers(headers):
    if headers.get('Host') not in (f'127.0.0.1:{PORT}',f'localhost:{PORT}'):raise ValueError('Host invalid')
    origin=headers.get('Origin')
    if origin is not None and origin not in (f'http://127.0.0.1:{PORT}',f'http://localhost:{PORT}'):
        raise ValueError('Origin invalid')
    if headers.get('Sec-Fetch-Site')=='cross-site':raise ValueError('Cross-site request denied')


def _remaining(deadline):
    remaining=deadline-time.monotonic()
    if remaining<=0:raise TimeoutError('STOP deadline')
    return remaining


class _OrdinaryRaw(io.RawIOBase):
    """One read deadline beneath the existing buffered request parser.

    Inactive during canonical STOP/pair classification and handling; their
    existing _StopReader owns the socket timing. No execution/write deadline.
    """
    def __init__(self,source,request):
        super().__init__()
        self.source=source;self.request=request;self.deadline=None;self.failed=False

    def readable(self):return True

    def check(self):
        if self.deadline is None:return None
        if self.failed:raise TimeoutError('Ordinary input expired')
        try:return _remaining(self.deadline)
        except TimeoutError:
            self.failed=True
            raise

    def readinto(self,target):
        if self.deadline is None:return self.source.readinto(target)
        self.request.settimeout(min(ORDINARY_IDLE_SECONDS,self.check()))
        try:
            count=self.source.readinto(target)
            self.check()
            return count
        except TimeoutError:
            self.failed=True
            raise
        finally:
            # Keep response writes on the existing inactivity budget, even
            # when input admission expires. Never reset the read deadline.
            self.request.settimeout(ORDINARY_IDLE_SECONDS)

    def close(self):
        if not self.closed:
            try:super().close()
            finally:self.source.close()


class _OrdinaryInput(io.BufferedReader):
    """Preserve buffered read semantics, also checking cached-byte reads."""
    def __init__(self,source,request):super().__init__(_OrdinaryRaw(source,request))

    def begin(self,deadline):
        if self.raw.deadline is not None:raise ValueError('Ordinary read already active')
        self.raw.deadline=deadline
        self.raw.check()

    def end(self):self.raw.deadline=None

    def read(self,*args):
        self.raw.check();value=super().read(*args);self.raw.check();return value

    def readline(self,*args):
        self.raw.check();value=super().readline(*args);self.raw.check();return value


class _StopReader:
    """One bounded classification/read budget, even with fragmented I/O."""
    def __init__(self,request,read,deadline):
        self.request=request;self.read=read;self.deadline=deadline

    def byte(self):
        self.request.settimeout(_remaining(self.deadline))
        data=self.read(1)
        _remaining(self.deadline)
        if len(data)!=1:raise ValueError('Incomplete STOP request')
        return data

    def prefix(self,ordinary=False):
        data=bytearray()
        prefixes=(STOP_PREFIX,PAIR_PREFIX) if ordinary else (STOP_PREFIX,)
        while True:
            data.extend(self.byte())
            current=bytes(data)
            if current in prefixes or not any(p.startswith(current) for p in prefixes):
                return current

    def line(self,limit,prefix=b''):
        data=bytearray(prefix)
        while not data.endswith(b'\n'):
            if len(data)>=limit:raise ValueError('STOP line limit')
            data.extend(self.byte())
        if len(data)>limit or not data.endswith(b'\r\n'):raise ValueError('STOP line framing')
        return bytes(data)

    def body(self,count):
        return b''.join(self.byte() for _ in range(count))


def _stop_reply(request,deadline,status,body):
    # Fixed trusted response only; no reflection, no DB/credential/export lookup.
    reasons={200:'OK',202:'Accepted',400:'Bad Request',403:'Forbidden',503:'Service Unavailable'}
    raw=json.dumps(body,ensure_ascii=True,separators=(',',':')).encode('ascii')
    header=(f'HTTP/1.1 {status} {reasons[status]}\r\nConnection: close\r\n'
            f'Content-Length: {len(raw)}\r\nContent-Type: application/json; charset=utf-8\r\n'
            'Cache-Control: no-store\r\nX-Content-Type-Options: nosniff\r\n'
            'Referrer-Policy: no-referrer\r\nContent-Security-Policy: '+PAGE_CSP+'\r\n\r\n').encode('ascii')
    request.settimeout(_remaining(deadline))
    request.sendall(header+raw)
    _remaining(deadline)


_stop_admission = threading.Lock()
_closing = False


def _stop_exchange(reader,prefix):
    """The only STOP parser on both slot classes; no route dispatch fallback."""
    status=400;body={'error':'STOP request rejected'}
    try:
        if prefix!=STOP_PREFIX:raise ValueError('Reserved STOP only')
        line=reader.line(STOP_LINE_LIMIT,prefix)
        if line not in (STOP_PREFIX+b'HTTP/1.0\r\n',STOP_PREFIX+b'HTTP/1.1\r\n'):
            raise ValueError('Canonical STOP required')
        route=parse_route('POST',STOP_PATH)
        if not route.private or route.path!=STOP_PATH:raise ValueError('STOP route invalid')
        headers=Message();seen=set();total=0
        while True:
            raw=reader.line(STOP_HEADER_LIMIT-total);total+=len(raw)
            if raw==b'\r\n':break
            name,sep,value=raw[:-2].partition(b':')
            if (not sep or not re.fullmatch(rb"[!#$%&'*+.^_\x60|~0-9A-Za-z-]+",name)
                    or any(c<32 and c!=9 or c>126 for c in value)):
                raise ValueError('Invalid STOP header')
            key=name.decode('ascii').lower()
            if key in seen:raise ValueError('Duplicate STOP header')
            seen.add(key);headers[key]=value.decode('ascii').strip(' \t')
        _guard_headers(headers)
        if _REHEARSAL and (headers.get('Host')!='127.0.0.1:8773'
                or headers.get('Origin') not in (None,'http://127.0.0.1:8773')
                or headers.get('Sec-Fetch-Site') not in (None,'same-origin','none')):
            raise ValueError('Rehearsal STOP origin')
        if not _lexical_token(_header_token(headers)):
            status=403;body={'error':'Token invalid'}
        else:
            lengths=headers.get_all('Content-Length',[])
            if (len(lengths)!=1 or not lengths[0].isascii() or not lengths[0].isdigit()
                    or len(lengths[0])>9 or 'transfer-encoding' in seen or 'expect' in seen
                    or headers.get_content_type()!='application/json'):
                raise ValueError('Invalid STOP framing')
            count=int(lengths[0])
            if not 2<=count<=STOP_BODY_LIMIT:raise ValueError('STOP body limit')
            def unique(pairs):
                obj={}
                for k,v in pairs:
                    if k in obj:raise ValueError('Duplicate JSON key')
                    obj[k]=v
                return obj
            def reject(value):raise ValueError('Invalid JSON constant')
            obj=json.loads(reader.body(count).decode('utf-8'),object_pairs_hook=unique,parse_constant=reject)
            if type(obj) is not dict or obj:raise ValueError('Empty STOP object required')
            if not _stop_admission.acquire(timeout=_remaining(reader.deadline)):
                raise TimeoutError
            try:
                if _closing:
                    status,body=503,{'error':'Server closing'}
                else:
                    if not _lexical_token(_header_token(headers)):
                        status,body=403,{'error':'Token invalid'}
                    else:
                        body=authority.request_emergency_stop()
                        status=202
            finally:
                _stop_admission.release()
    except (TimeoutError,OSError):
        return
    except (ValueError,TypeError,UnicodeError,RecursionError):
        pass
    try:_stop_reply(reader.request,reader.deadline,status,body)
    except OSError:pass

    

def _pair_exchange(reader,prefix):
    """Only on the ordinary slot, exact canonical target and bounded framing."""
    status,body=400,{'error':'Pairing rejected'}
    try:
        if prefix!=PAIR_PREFIX or reader.line(STOP_LINE_LIMIT,prefix) not in (
                PAIR_PREFIX+b'HTTP/1.0\r\n',PAIR_PREFIX+b'HTTP/1.1\r\n'):
            raise ValueError
        if parse_route('POST',PAIR_PATH).private:raise ValueError
        headers=Message();seen=set();total=0
        while True:
            raw=reader.line(STOP_HEADER_LIMIT-total);total+=len(raw)
            if raw==b'\r\n':break
            name,sep,value=raw[:-2].partition(b':')
            if (not sep or not re.fullmatch(rb"[!#$%&'*+.^_\x60|~0-9A-Za-z-]+",name)
                    or any(c<32 and c!=9 or c>126 for c in value)):
                raise ValueError
            key=name.decode('ascii').lower()
            if key in seen:raise ValueError
            seen.add(key);headers[key]=value.decode('ascii').strip(' \t')
        _guard_headers(headers)
        if headers.get('Origin')!='http://'+headers['Host']:
            raise ValueError
        lengths=headers.get_all('Content-Length',[])
        if (len(lengths)!=1 or not lengths[0].isascii() or not lengths[0].isdigit()
                or len(lengths[0])>9 or seen & {'transfer-encoding','expect','x-studio-token','cookie'}
                or headers.get_content_type()!='application/json'):
            raise ValueError
        count=int(lengths[0])
        if not 2<=count<=STOP_BODY_LIMIT:raise ValueError
        def unique(pairs):
            obj={}
            for k,v in pairs:
                if k in obj:raise ValueError
                obj[k]=v
            return obj
        def reject(value):raise ValueError
        obj=json.loads(reader.body(count).decode('utf-8'),object_pairs_hook=unique,parse_constant=reject)
        if type(obj) is not dict or set(obj)!={'code'} or type(obj['code']) is not str:raise ValueError
        token=_consume_pair(obj['code'],reader.deadline)
        status,body=(200,{'token':token}) if token else (403,{'error':'Pairing rejected'})
    except (TimeoutError,OSError):return
    except Exception:pass
    # Deliberately dedicated fixed response only. No ordinary export bypass.
    try:_stop_reply(reader.request,reader.deadline,status,body)
    except OSError:pass


class LocalServer(ThreadingHTTPServer):
    request_queue_size=16
    daemon_threads=True
    allow_reuse_address = os.name != 'nt'
    allow_reuse_port = False

    def __init__(self,*args,**kwargs):
        if _REHEARSAL:raise RuntimeError('R2 HOLD')
        self._request_slots=threading.BoundedSemaphore(MAX_HTTP_WORKERS)
        self._stop_slot=threading.BoundedSemaphore(1)
        super().__init__(*args,**kwargs)

    def process_request(self,request,client_address):
        if not self._request_slots.acquire(blocking=False):
            if self._stop_slot.acquire(blocking=False):
                deadline=time.monotonic()+STOP_SECONDS
                try:
                    threading.Thread(target=self._stop_request_thread,args=(request,deadline),daemon=True).start()
                except BaseException:
                    self._stop_slot.release()
                    raise
                return
            try:
                request.settimeout(.5)
                request.sendall(b'HTTP/1.1 503 Service Unavailable\r\nConnection: close\r\nContent-Length: 0\r\n\r\n')
            except OSError:pass
            finally:self.shutdown_request(request)
            return
        try:super().process_request(request,client_address)
        except BaseException:
            self._request_slots.release()
            raise

    def _stop_request_thread(self,request,deadline):
        try:
            reader=_StopReader(request,request.recv,deadline)
            _stop_exchange(reader,reader.prefix())
        except (OSError,ValueError):
            pass
        except Exception:
            self.handle_error(request,None)
        finally:
            try:self.shutdown_request(request)
            finally:self._stop_slot.release()

    def process_request_thread(self,request,client_address):
        try:super().process_request_thread(request,client_address)
        finally:self._request_slots.release()

    def handle_error(self,request,client_address):
        # Never log arbitrary exception data or raw HTTP request bytes.
        pass

    def server_bind(self):
        if OFFLINE_DEMO and (os.name != 'nt' or self.server_address != ('127.0.0.1', PORT)):
            raise OSError('Offline loopback required')
        if os.name == 'nt':
            self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        if OFFLINE_DEMO:
            # HTTPServer.server_bind would perform a reverse DNS lookup.
            from socketserver import TCPServer
            TCPServer.server_bind(self)
            self.server_name,self.server_port=self.server_address
            return
        super().server_bind()


class Handler(BaseHTTPRequestHandler):
    server_version = USER_AGENT
    def setup(self):
        self.request.settimeout(5)
        # Preserve the independent rehearsal stream. For ordinary handlers,
        # install the guard beneath buffering before any prefix bytes arrive.
        if not _REHEARSAL:self.rbufsize=0
        super().setup()
        if not _REHEARSAL:self.rfile=_OrdinaryInput(self.rfile,self.request)
    def handle_one_request(self):
        if _REHEARSAL:
            from project_file_import_rehearsal import handle
            return handle(self)
        # The canonical prefix gets the same bounded parser on an ordinary
        # slot. Once the prefix diverges, retain the standard HTTP dispatch.
        reader=_StopReader(self.request,self.rfile.read,time.monotonic()+STOP_SECONDS)
        ordinary=None
        try:
            prefix=reader.prefix(ordinary=True)
            if prefix==PAIR_PREFIX:
                self.close_connection=True
                from project_mission_handoff import research_isolated,pump_isolated
                if (_file_import_fixture_observed(getattr(self,'server',None)) or pump_isolated(getattr(self,'server',None)) or research_isolated(getattr(self,'server',None))):
                    _stop_reply(reader.request,reader.deadline,403,{'error':'Pairing rejected'})
                    return
                _pair_exchange(reader,prefix)
                return
            if prefix==STOP_PREFIX:
                self.close_connection=True
                _stop_exchange(reader,prefix)
                return
            from project_mission_handoff import research_isolated,pump_isolated
            research_scope=(_file_import_fixture_observed(getattr(self,'server',None)) or pump_isolated(getattr(self,'server',None)) or research_isolated(getattr(self,'server',None)))
            # Direct in-memory Handler fixtures have never called setup.
            # Only exact BytesIO is safe to wrap here without losing buffered
            # prefix data; a real unguarded socket stream fails closed.
            if type(self.rfile) is io.BytesIO:
                self.rfile=_OrdinaryInput(self.rfile,self.request)
            if type(self.rfile) is not _OrdinaryInput:raise ValueError('Ordinary input guard unavailable')
            ordinary=self.rfile
            ordinary.begin(reader.deadline-STOP_SECONDS+ORDINARY_READ_SECONDS)
            self.request.settimeout(ORDINARY_IDLE_SECONDS)
            self.raw_requestline=prefix if prefix.endswith(b'\n') else prefix+self.rfile.readline(65537-len(prefix))
            if len(self.raw_requestline)>65536:
                self.requestline='';self.request_version='';self.command=''
                self.send_error(414);return
            if not self.parse_request():return
            method='do_'+self.command
            if research_scope and self.command not in ('GET','POST'):
                self.close_connection=True
                self.respond(400,{'error':'INVALID'},handoff_wire=True);return
            if not hasattr(self,method):
                self.send_error(501);return
            getattr(self,method)()
            self.wfile.flush()
        except (OSError,ValueError):
            self.close_connection=True
        finally:
            if ordinary is not None:
                if ordinary.raw.failed:self.close_connection=True
                ordinary.end()

    def validated_route(self):
        # BaseHTTPRequestHandler normalizes leading // before dispatch.
        # Validate the original request-line target instead.
        words=self.requestline.split()
        if len(words)!=3 or words[0]!=self.command or words[1]!=self.path or words[2] not in ('HTTP/1.0','HTTP/1.1'):
            raise ValueError('Invalid request line')
        self.route=parse_route(self.command,words[1])
        return self.route

    def send_error(self,code,message=None,explain=None):
        # Parser/method errors never reflect attacker-controlled request text.
        self.close_connection=True
        super().send_error(code,'Invalid or unsupported HTTP request','Request rejected')

    def respond(self,status,data,mime='application/json; charset=utf-8',extra=None,csp=PAGE_CSP,*,mutation_effect_possible=False,draft_fence=None,handoff_wire=False,handoff_status_fence=None):
        if isinstance(data,(dict,list)): data=json.dumps(data,ensure_ascii=False).encode()
        if isinstance(data,str): data=data.encode()
        # Private responses remain under the existing export boundary.
        if getattr(getattr(self,'route',None),'private',False):
            try: permitted=export_guard.permitted(data,extra=(_session_token,))
            except Exception:
                if not mutation_effect_possible and not handoff_wire and handoff_status_fence is None:raise
                permitted=False
            if not permitted:
                if handoff_status_fence is not None:
                    # Only the fixed, non-content negative wire can survive
                    # an export denial. No positive fixture observation.
                    from project_mission_handoff_status import wire
                    data=wire()
                elif mutation_effect_possible:
                    status=503;data=b'{"error":"HOLD_DENIED","outcome":"UNCERTAIN"}'
                elif handoff_wire:
                    status=403;data=b'{"error":"HOLD_DENIED"}'
                else:
                    status=403;data=b'{"error":"Export blocat: credentiale cunoscute sau verificare indisponibila"}'
                mime='application/json; charset=utf-8';extra=None;csp=PAGE_CSP
        if draft_fence is not None and status==200:
            try: current=draft_fence()
            except Exception: current=False
            if current is not True:
                status=503
                data=(b'{"error":"HOLD_DENIED","outcome":"UNCERTAIN"}' if mutation_effect_possible
                      else b'{"error":"HOLD_DENIED"}')
                mime='application/json; charset=utf-8';extra=None;csp=PAGE_CSP
        if handoff_status_fence is not None and status==200:
            try: current=handoff_status_fence()
            except Exception: current=False
            if current is not True:
                from project_mission_handoff_status import wire
                data=wire()
        self.send_response(status); self.send_header('Content-Type',mime); self.send_header('Content-Length',str(len(data))); self.send_header('Cache-Control','no-store'); self.send_header('X-Content-Type-Options','nosniff'); self.send_header('Referrer-Policy','no-referrer')
        self.send_header('Content-Security-Policy',csp)
        for k,v in (extra or {}).items(): self.send_header(k,v)
        self.end_headers(); self.wfile.write(data)
    def download(self,data,name,mime='application/octet-stream'):
        if isinstance(data,str):data=data.encode('utf-8')
        if not export_guard.downloadable(name,data,extra=(_session_token,)):
            return self.respond(403,{'error':'Export blocat: format opac sau verificare credențiale nereușită'})
        name=''.join(ch for ch in Path(name).name if ch.isprintable())
        safe=string.ascii_letters+string.digits+'._- '
        fallback=''.join(ch if ch in safe else '_' for ch in name).strip(' .') or 'artifact'
        disposition=f'attachment; filename="{fallback}"; filename*=UTF-8\'\'{quote(name or fallback,safe="")}'
        return self.respond(200,data,mime,{'Content-Disposition':disposition},csp=DOWNLOAD_CSP)
    def guard(self):
        _guard_headers(self.headers)
    def _draft_request(self,route,*,write):
        # NZ470: separate explicitly trusted P fixture, no draft in any old GET.
        # Authentication and OFFLINE_DEMO were checked before this dispatch.
        self.close_connection=True
        try:
            lengths=self.headers.get_all('Content-Length',[])
            types=self.headers.get_all('Content-Type',[])
            if (len(self.headers.get_all('Host',[]))!=1 or len(self.headers.get_all('Origin',[]))>1
                    or len(self.headers.get_all('Sec-Fetch-Site',[]))>1
                    or self.headers.get_all('Transfer-Encoding',[])
                    or self.headers.get_all('Content-Encoding',[])
                    or self.headers.get_all('Expect',[])):
                return self.respond(400,{'error':'INVALID'})
            if write:
                if (len(lengths)!=1 or not re.fullmatch(r'[1-9][0-9]{0,8}',lengths[0])
                        or types not in (['application/json'],['application/json; charset=utf-8'])):
                    return self.respond(400,{'error':'INVALID'})
                n=int(lengths[0])
                if n>100000:return self.respond(413,{'error':'LIMIT'})
            elif lengths not in ([],['0']) or types:
                return self.respond(400,{'error':'INVALID'})
            server=getattr(self,'server',None)
            if OFFLINE_DEMO or hasattr(server,'_adaptive_budget_preview_fixture'):
                return self.respond(403,{'error':'HOLD_DENIED'})
            binding=getattr(server,'_project_draft_fixture',None)
            read_binding=getattr(server,'_project_read_only_fixture',None)
            if binding is None:return self.respond(403,{'error':'HOLD_DENIED'})
            token=_header_token(self.headers)
            def current():
                return (not OFFLINE_DEMO and not authority._STOP.is_set()
                        and _valid_token(token) and getattr(self,'server',None) is server
                        and not hasattr(server,'_adaptive_budget_preview_fixture')
                        and getattr(server,'_project_draft_fixture',None) is binding
                        and getattr(server,'_project_read_only_fixture',None) is read_binding)
            if not current():return self.respond(503,{'error':'HOLD_DENIED'})
            from project_fixture_draft_http import fixture_get,fixture_save,_store
            def fence():
                if not current():return False
                _store(binding,read_binding)
                return current()
            if write:
                raw=self.rfile.read(n)
                if len(raw)!=n:return self.respond(400,{'error':'INVALID'})
                if not current():return self.respond(503,{'error':'HOLD_DENIED'})
                status,data=fixture_save(route,binding,read_binding,raw)
            else:
                status,data=fixture_get(route,binding,read_binding)
            # If binding, pairing, STOP or owner changes during export, withhold
            # positive bytes; a possibly committed save must remain UNCERTAIN.
            return self.respond(status,data,mutation_effect_possible=write and status in (200,503),
                                draft_fence=fence)
        except Exception:
            # Wire/export loss can follow a committed CAS. Never emit a second
            # response, retry, or fall back to another store.
            self.close_connection=True
            return
    def _registration_request(self,route,*,write):
        # NZ482: one explicit paired protected P fixture; no ordinary owner.
        self.close_connection=True
        try:
            lengths=self.headers.get_all('Content-Length',[])
            types=self.headers.get_all('Content-Type',[])
            if (len(self.headers.get_all('Host',[]))!=1 or len(self.headers.get_all('Origin',[]))>1
                    or len(self.headers.get_all('Sec-Fetch-Site',[]))>1
                    or self.headers.get_all('Transfer-Encoding',[])
                    or self.headers.get_all('Content-Encoding',[])
                    or self.headers.get_all('Expect',[])):
                return self.respond(400,{'error':'INVALID'})
            if write:
                if (len(lengths)!=1 or not re.fullmatch(r'[1-9][0-9]{0,8}',lengths[0])
                        or types not in (['application/json'],['application/json; charset=utf-8'])):
                    return self.respond(400,{'error':'INVALID'})
                n=int(lengths[0])
                if n>1024:return self.respond(413,{'error':'LIMIT'})
            elif lengths not in ([],['0']) or types:
                return self.respond(400,{'error':'INVALID'})
            server=getattr(self,'server',None)
            binding=getattr(server,'_project_register_fixture',None)
            read=getattr(server,'_project_read_only_fixture',None)
            token=_header_token(self.headers)
            def current():
                return (not OFFLINE_DEMO and not _closing and not authority._STOP.is_set()
                        and _valid_token(token) and _header_token(self.headers)==token
                        and getattr(self,'server',None) is server
                        and not hasattr(server,'_adaptive_budget_preview_fixture')
                        and getattr(server,'_project_register_fixture',None) is binding
                        and getattr(server,'_project_read_only_fixture',None) is read)
            if binding is None or read is None or not current():
                return self.respond(403,{'error':'HOLD_DENIED'})
            from project_fixture_register_http import current_binding,fixture_slot,fixture_register
            claim=None
            def fence():
                try:
                    current_binding(binding,read,server,token,current,claim)
                    return current()
                except Exception:
                    return False
            if write:
                if not fence():return self.respond(403,{'error':'HOLD_DENIED'})
                raw=self.rfile.read(n)
                if len(raw)!=n:return self.respond(400,{'error':'INVALID'})
                status,data,claim=fixture_register(route,binding,read,server,token,current,raw)
            else:
                status,data=fixture_slot(route,binding,read,server,token,current)
            if status==200 and not fence():
                status=503
                data={'error':'HOLD_DENIED','outcome':'UNCERTAIN'} if write else {'error':'HOLD_DENIED'}
            return self.respond(status,data,mutation_effect_possible=write and claim is not None,draft_fence=fence)
        except Exception:
            # Possible effect; close on wire loss, never retry or send twice.
            self.close_connection=True
            return

    def _mission_preparation_request(self,route,*,write):
        # Exact private route. Dispatch before generic P owner checks so a
        # mismatched pair/mid never calls the owner or selected store.
        self.close_connection=True
        try:
            from project_mission_handoff_http import (MAX_BODY_BYTES,capture,execute,release,
                                                      HOLD,INVALID)
            lengths=self.headers.get_all('Content-Length',[])
            types=self.headers.get_all('Content-Type',[])
            if (len(self.headers.get_all('Host',[]))!=1 or len(self.headers.get_all('Origin',[]))>1
                    or len(self.headers.get_all('Sec-Fetch-Site',[]))>1
                    or self.headers.get_all('Transfer-Encoding',[])
                    or self.headers.get_all('Content-Encoding',[])
                    or self.headers.get_all('Expect',[])):
                return self.respond(400,INVALID,handoff_wire=True)
            raw=None
            if write:
                if (len(lengths)!=1 or not re.fullmatch(r'[1-9][0-9]{0,8}',lengths[0])
                        or types not in (['application/json'],['application/json; charset=utf-8'])):
                    return self.respond(400,INVALID,handoff_wire=True)
                n=int(lengths[0])
                if n>MAX_BODY_BYTES:return self.respond(413,{'error':'LIMIT'},handoff_wire=True)
                raw=self.rfile.read(n)
                if len(raw)!=n:return self.respond(400,INVALID,handoff_wire=True)
            elif lengths not in ([],['0']) or types:
                return self.respond(400,INVALID,handoff_wire=True)
            server=getattr(self,'server',None)
            token=_header_token(self.headers)
            def current():
                return (not OFFLINE_DEMO and not _closing and not authority._STOP.is_set()
                        and _valid_token(token) and _header_token(self.headers)==token
                        and getattr(self,'server',None) is server
                        and not hasattr(server,'_adaptive_budget_preview_fixture')
                        and _handoff_session(server))
            if not current():return self.respond(403,HOLD,handoff_wire=True)
            status,data,pinned=capture(route,server,write,raw)
            if pinned is None:return self.respond(status,data,handoff_wire=True)
            status,data,effect=execute(pinned,current)
            def fence():return release(pinned,data,current)
            return self.respond(status,data,mutation_effect_possible=effect,draft_fence=fence,handoff_wire=True)
        except Exception:
            # Possible effect or wire loss: close, never send a second
            # response, replay, or fall back to another owner/store.
            self.close_connection=True
            return

    def _selected_offline_request(self,route,*,write):
        # Only the canonical selected route enters the explicit fixture bridge.
        # All other paths on this registered fixture still fail closed.
        self.close_connection=True
        try:
            from project_mission_execution_http import (MAX_BODY_BYTES,capture,execute,release,
                                                        HOLD,INVALID,MIME,isolated)
            lengths=self.headers.get_all('Content-Length',[])
            types=self.headers.get_all('Content-Type',[])
            if (len(self.headers.get_all('Host',[]))!=1 or len(self.headers.get_all('Origin',[]))>1
                    or len(self.headers.get_all('Sec-Fetch-Site',[]))>1
                    or any(self.headers.get_all(k,[]) for k in ('Transfer-Encoding','Content-Encoding','Expect'))):
                return self.respond(400,INVALID,handoff_wire=True)
            server=getattr(self,'server',None);token=_header_token(self.headers)
            def current():
                return (not OFFLINE_DEMO and not _closing and not authority._STOP.is_set()
                        and _valid_token(token) and _header_token(self.headers)==token
                        and getattr(self,'server',None) is server
                        and not hasattr(server,'_adaptive_budget_preview_fixture')
                        and isolated(server))
            if not current():return self.respond(403,HOLD,handoff_wire=True)
            raw=None
            if write:
                if (len(lengths)!=1 or not re.fullmatch(r'[1-9][0-9]{0,8}',lengths[0])
                        or types not in (['application/json'],['application/json; charset=utf-8'])):
                    return self.respond(400,INVALID,handoff_wire=True)
                n=int(lengths[0])
                if n>MAX_BODY_BYTES:return self.respond(413,{'error':'LIMIT'},handoff_wire=True)
                raw=self.rfile.read(n)
                if len(raw)!=n:return self.respond(400,INVALID,handoff_wire=True)
            elif lengths not in ([],['0']) or types:
                return self.respond(400,INVALID,handoff_wire=True)
            status,data,pinned=capture(route,server,write,token,raw)
            if pinned is None:return self.respond(status,data,handoff_wire=True)
            status,data,effect,proof=execute(pinned,current)
            def fence():return release(pinned,data,proof,current)
            if status==200 and pinned.artifact is not None:
                name=pinned.artifact
                try:allowed=export_guard.downloadable(name,data,extra=(token,pinned.binding.approval.consent_id))
                except Exception:allowed=False
                if allowed is not True:return self.respond(403,HOLD,handoff_wire=True)
                return self.respond(200,data,MIME[name],{'Content-Disposition':f'attachment; filename="{name}"'},
                                    csp=DOWNLOAD_CSP,draft_fence=fence,handoff_wire=True)
            return self.respond(status,data,mutation_effect_possible=effect,draft_fence=fence,handoff_wire=True)
        except Exception:
            # Possible mutation or wire loss: close; no second response/replay.
            self.close_connection=True
            return

    def _software_result_request(self,route):
        # Exact authenticated GET only, no consent or execution path.
        self.close_connection=True
        try:
            from project_mission_software_http import capture,execute,release,HOLD,INVALID,MIME,isolated
            if (len(self.headers.get_all('Host',[]))!=1 or len(self.headers.get_all('Origin',[]))>1
                    or len(self.headers.get_all('Sec-Fetch-Site',[]))>1
                    or self.headers.get_all('Content-Length',[]) not in ([],['0'])
                    or any(self.headers.get_all(k,[]) for k in ('Content-Type','Transfer-Encoding','Content-Encoding','Expect'))):
                return self.respond(400,INVALID,handoff_wire=True)
            server=getattr(self,'server',None);token=_header_token(self.headers)
            def current():
                return (not OFFLINE_DEMO and not _closing and not authority._STOP.is_set()
                        and _valid_token(token) and _header_token(self.headers)==token
                        and getattr(self,'server',None) is server
                        and not hasattr(server,'_adaptive_budget_preview_fixture') and isolated(server))
            if not current():return self.respond(403,HOLD,handoff_wire=True)
            status,data,pinned=capture(route,server,token)
            if pinned is None:return self.respond(status,data,handoff_wire=True)
            status,data,proof=execute(pinned,current)
            def fence():return release(pinned,data,proof,current)
            if status==200 and pinned.artifact is not None:
                name=pinned.artifact
                try:allowed=export_guard.software_fixture_downloadable(pinned,name,data,current=current)
                except Exception:allowed=False
                if allowed is not True:return self.respond(403,HOLD,handoff_wire=True)
                return self.respond(200,data,MIME[name],{'Content-Disposition':f'attachment; filename="{name}"'},
                                    csp=DOWNLOAD_CSP,draft_fence=fence,handoff_wire=True)
            return self.respond(status,data,draft_fence=fence,handoff_wire=True)
        except Exception:
            # Wire loss is not permission to send another response.
            self.close_connection=True
            return

    def _research_result_request(self,route):
        # Exact authenticated GET only, no consent or execution path.
        self.close_connection=True
        try:
            from project_mission_research_http import capture,execute,release,HOLD,INVALID,MIME,isolated,downloadable
            try:self.guard()
            except (TypeError,ValueError):return self.respond(400,INVALID,handoff_wire=True)
            if not _valid_token(_header_token(self.headers)):return self.respond(403,HOLD,handoff_wire=True)
            if (len(self.headers.get_all('Host',[]))!=1 or len(self.headers.get_all('Origin',[]))>1
                    or len(self.headers.get_all('Sec-Fetch-Site',[]))>1
                    or self.headers.get_all('Content-Length',[]) not in ([],['0'])
                    or any(self.headers.get_all(k,[]) for k in ('Content-Type','Transfer-Encoding','Content-Encoding','Expect'))
                    or len(list(self.headers.keys()))!=len({k.lower() for k in self.headers.keys()})
                    or self.headers.get('Origin') not in (None,'http://'+self.headers['Host'])):
                return self.respond(400,INVALID,handoff_wire=True)
            server=getattr(self,'server',None);token=_header_token(self.headers)
            def current():
                return (not OFFLINE_DEMO and not _closing and not authority._STOP.is_set()
                        and _valid_token(token) and _header_token(self.headers)==token
                        and getattr(self,'server',None) is server
                        and not hasattr(server,'_adaptive_budget_preview_fixture') and isolated(server))
            if not current():return self.respond(403,HOLD,handoff_wire=True)
            status,data,pinned=capture(route,server,token)
            if pinned is None:return self.respond(status,data,handoff_wire=True)
            status,data,proof=execute(pinned,current)
            def fence():return release(pinned,data,proof,current)
            if status==200 and pinned.artifact is not None:
                name=pinned.artifact
                try:allowed=downloadable(pinned,name,data,current)
                except Exception:allowed=False
                if allowed is not True:return self.respond(403,HOLD,handoff_wire=True)
                return self.respond(200,data,MIME[name],{'Content-Disposition':f'attachment; filename="{name}"'},
                                    csp=DOWNLOAD_CSP,draft_fence=fence,handoff_wire=True)
            return self.respond(status,data,draft_fence=fence,handoff_wire=True)
        except Exception:
            # Wire loss is not permission to send another response.
            self.close_connection=True
            return

    def _pump_input_request(self,route,*,write):
        self.close_connection=True
        captured=None
        try:
            from project_pump_input_http import capture,execute,release,finish,HOLD,INVALID
            from project_pump_input import parse_body,MAX_BODY_BYTES
            try:self.guard()
            except (TypeError,ValueError):return self.respond(400,INVALID,handoff_wire=True)
            token=_header_token(self.headers)
            if not _valid_token(token):return self.respond(403,HOLD,handoff_wire=True)
            lengths=self.headers.get_all('Content-Length',[])
            types=self.headers.get_all('Content-Type',[])
            if (len(self.headers.get_all('Host',[]))!=1 or len(self.headers.get_all('Origin',[]))>1
                    or len(self.headers.get_all('Sec-Fetch-Site',[]))>1
                    or any(self.headers.get_all(k,[]) for k in ('Transfer-Encoding','Content-Encoding','Expect'))
                    or len(list(self.headers.keys()))!=len({k.lower() for k in self.headers.keys()})
                    or self.headers.get('Origin') not in (None,'http://'+self.headers['Host'])):
                return self.respond(400,INVALID,handoff_wire=True)
            raw=None
            if write:
                if (len(lengths)!=1 or not re.fullmatch(r'[1-9][0-9]{0,8}',lengths[0])
                        or types not in (['application/json'],['application/json; charset=utf-8'])):
                    return self.respond(400,INVALID,handoff_wire=True)
                n=int(lengths[0])
                if n>MAX_BODY_BYTES:return self.respond(400,INVALID,handoff_wire=True)
                raw=self.rfile.read(n)
                if len(raw)!=n:return self.respond(400,INVALID,handoff_wire=True)
                try:parse_body(raw)
                except Exception:return self.respond(400,INVALID,handoff_wire=True)
            elif lengths not in ([],['0']) or types:
                return self.respond(400,INVALID,handoff_wire=True)
            server=getattr(self,'server',None)
            def current():
                return (not OFFLINE_DEMO and not _closing and not authority._STOP.is_set()
                        and _valid_token(token) and _header_token(self.headers)==token
                        and getattr(self,'server',None) is server)
            if not current():return self.respond(403,HOLD,handoff_wire=True)
            status,data,captured=capture(route,server,token,write)
            if captured is None:return self.respond(status,data,handoff_wire=True)
            status,data,proof=execute(captured,raw,current,write)
            return self.respond(status,data,mutation_effect_possible=write and (status==200 or data=={"error":"HOLD_DENIED","outcome":"UNCERTAIN"}),
                draft_fence=lambda:release(captured,data,proof,current,write,export_guard.permitted),handoff_wire=True)
        except Exception:
            self.close_connection=True
        finally:
            if captured is not None:finish(captured)

    def _pump_result_request(self,route):
        # Exact authenticated GET only, no consent or execution path.
        self.close_connection=True
        try:
            from project_mission_handoff import pump_input_isolated
            if pump_input_isolated(getattr(self,'server',None)):
                from project_pump_ready_history_http import capture,execute,release,HOLD,INVALID,MIME,isolated,downloadable
            else:
                from project_mission_pump_http import capture,execute,release,HOLD,INVALID,MIME,isolated,downloadable
            try:self.guard()
            except (TypeError,ValueError):return self.respond(400,INVALID,handoff_wire=True)
            if not _valid_token(_header_token(self.headers)):return self.respond(403,HOLD,handoff_wire=True)
            if (len(self.headers.get_all('Host',[]))!=1 or len(self.headers.get_all('Origin',[]))>1
                    or len(self.headers.get_all('Sec-Fetch-Site',[]))>1
                    or self.headers.get_all('Content-Length',[]) not in ([],['0'])
                    or any(self.headers.get_all(k,[]) for k in ('Content-Type','Transfer-Encoding','Content-Encoding','Expect'))
                    or len(list(self.headers.keys()))!=len({k.lower() for k in self.headers.keys()})
                    or self.headers.get('Origin') not in (None,'http://'+self.headers['Host'])):
                return self.respond(400,INVALID,handoff_wire=True)
            server=getattr(self,'server',None);token=_header_token(self.headers)
            def current():
                return (not OFFLINE_DEMO and not _closing and not authority._STOP.is_set()
                        and _valid_token(token) and _header_token(self.headers)==token
                        and getattr(self,'server',None) is server
                        and not hasattr(server,'_adaptive_budget_preview_fixture') and isolated(server))
            if not current():return self.respond(403,HOLD,handoff_wire=True)
            status,data,pinned=capture(route,server,token)
            if pinned is None:return self.respond(status,data,handoff_wire=True)
            status,data,proof=execute(pinned,current)
            def fence():return release(pinned,data,proof,current)
            if status==200 and pinned.artifact is not None:
                name=pinned.artifact
                try:allowed=downloadable(pinned,name,data,current)
                except Exception:allowed=False
                if allowed is not True:return self.respond(403,HOLD,handoff_wire=True)
                return self.respond(200,data,MIME[name],{'Content-Disposition':f'attachment; filename="{name}"'},
                                    csp=DOWNLOAD_CSP,draft_fence=fence,handoff_wire=True)
            return self.respond(status,data,draft_fence=fence,handoff_wire=True)
        except Exception:
            # Wire loss is not permission to send another response.
            self.close_connection=True
            return

    def _file_tree_request(self,route):
        # NZ557: strict private GET, one typed descriptor-backed read. Keep
        # the context alive through the original 200-only post-export fence.
        self.close_connection=True
        try:
            if route.parts[5]=='file-text':
                from project_file_text_preview_http import capture,execute,HOLD,INVALID
            else:
                from project_file_tree_http import capture,execute,HOLD,INVALID
            try:self.guard()
            except (TypeError,ValueError):return self.respond(400,INVALID,handoff_wire=True)
            if (len(self.headers.get_all('Host',[]))!=1 or len(self.headers.get_all('Origin',[]))>1
                    or len(self.headers.get_all('Sec-Fetch-Site',[]))>1
                    or self.headers.get_all('Content-Length',[]) not in ([],['0'])
                    or any(self.headers.get_all(k,[]) for k in ('Content-Type','Transfer-Encoding','Content-Encoding','Expect'))
                    or len(list(self.headers.keys()))!=len({k.lower() for k in self.headers.keys()})
                    or self.headers.get('Origin') not in (None,'http://'+self.headers['Host'])
                    or self.headers.get('Sec-Fetch-Site') not in (None,'same-origin','none')):
                return self.respond(400,INVALID,handoff_wire=True)
            token=_header_token(self.headers)
            if not _valid_token(token):return self.respond(403,HOLD,handoff_wire=True)
            server=getattr(self,'server',None)
            if OFFLINE_DEMO:return self.respond(403,HOLD,handoff_wire=True)
            def current():
                return (not OFFLINE_DEMO and not _closing and not authority._STOP.is_set()
                        and _valid_token(token) and _header_token(self.headers)==token
                        and getattr(self,'server',None) is server
                        and not hasattr(server,'_adaptive_budget_preview_fixture'))
            status,data,pinned=capture(route,server,token)
            if pinned is None:return self.respond(status,data,handoff_wire=True)
            if not current():return self.respond(503,HOLD,handoff_wire=True)
            with execute(pinned,current) as (status,data,fence):
                return self.respond(status,data,draft_fence=fence,handoff_wire=True)
        except Exception:
            # Wire or checked context cleanup loss: only close; no replay or
            # second response, including after a possibly delivered payload.
            self.close_connection=True
            return

    def _file_import_request(self,route,*,write):
        self.close_connection=True
        if _REHEARSAL:
            from project_file_import_rehearsal import c_request_current
            if not c_request_current(self,route,write):return
        try:
            from project_file_import_http import capture,execute,HOLD,INVALID,CONFIRM
            try:self.guard()
            except (TypeError,ValueError):return self.respond(400,INVALID,handoff_wire=True)
            lengths=self.headers.get_all('Content-Length',[])
            types=self.headers.get_all('Content-Type',[])
            if (len(self.headers.get_all('Host',[]))!=1
                    or len(list(self.headers.keys()))!=len({k.lower() for k in self.headers.keys()})
                    or any(self.headers.get_all(k,[]) for k in ('Transfer-Encoding','Content-Encoding','Expect'))
                    or self.headers.get('Origin') not in (None,'http://'+self.headers['Host'])
                    or self.headers.get('Sec-Fetch-Site') not in (None,'same-origin','none')
                    or (not write and (lengths not in ([],['0']) or types))
                    or (write and (len(lengths)!=1 or not re.fullmatch(r'[1-9][0-9]{0,3}',lengths[0])
                                  or int(lengths[0])>1024
                                  or types not in (['application/json'],['application/json; charset=utf-8'])))):
                return self.respond(400,INVALID,handoff_wire=True)
            token=_header_token(self.headers)
            if not _valid_token(token):return self.respond(403,HOLD,handoff_wire=True)
            if OFFLINE_DEMO:return self.respond(403,HOLD,handoff_wire=True)
            if write:
                raw=self.rfile.read(int(lengths[0]))
                if len(raw)!=int(lengths[0]) or raw!=CONFIRM:return self.respond(400,INVALID,handoff_wire=True)
            status,data,ticket=capture(route,self,token,write)
            if ticket is None:return self.respond(status,data,handoff_wire=True)
            with execute(ticket) as (status,data,fence,effect):
                return self.respond(status,data,draft_fence=fence,handoff_wire=True,
                                    mutation_effect_possible=effect)
        except Exception:
            # At most one wire response, never repeat a possible publication.
            self.close_connection=True
            return

    def do_GET(self):
        research_scope=False
        try:
            server=getattr(self,'server',None)
            _file_text_fixture_observed(server)  # metadata-only sticky observation
            import_scope=_file_import_fixture_observed(server)
            if import_scope or '/file-import/' in self.path:
                from project_file_import_http import is_route as import_route,HOLD,INVALID
                try:route=self.validated_route()
                except ValueError:return self.respond(400,INVALID,handoff_wire=True)
                if import_route(route,False):return self._file_import_request(route,write=False)
                return self.respond(403,HOLD,handoff_wire=True)


            from project_mission_software_http import isolated as software_isolated,is_route as software_route
            from project_mission_handoff import research_isolated,pump_isolated
            from project_mission_research_http import is_route as research_route
            from project_mission_pump_http import is_route as pump_route
            pump_scope=pump_isolated(server)
            research_scope=pump_scope or research_isolated(server)
            software_scope=software_isolated(server)  # classification only, even before auth
            route=self.validated_route()
            if (7<=len(route.parts)<=12 and route.parts[:2]==('api','projects')
                    and route.parts[3]=='conversations' and route.parts[5] in ('file-tree','file-text')):
                return self._file_tree_request(route)
            from project_pump_input_http import is_route as pump_input_route
            if pump_input_route(route):return self._pump_input_request(route,write=False)
            if pump_route(route):
                return self._pump_result_request(route)
            if pump_scope or pump_isolated(server):
                return self.respond(403,{"error":"HOLD_DENIED"},handoff_wire=True)
            if research_route(route):
                # Dedicated handler validates exact framing and pairing before scope or I/O.
                return self._research_result_request(route)
            self.guard();path=route.path;parts=list(route.parts)
            if route.private and not _valid_token(_header_token(self.headers)):return self.respond(403,{'error':'Token invalid'})
            if research_scope or research_isolated(server):return self.respond(403,{"error":"HOLD_DENIED"},handoff_wire=True)
            if software_route(route):return self._software_result_request(route)
            if software_scope or software_isolated(server):return self.respond(403,{'error':'HOLD_DENIED'})
            from project_mission_execution_http import isolated,is_route
            if is_route(route,False):return self._selected_offline_request(route,write=False)
            if isolated(server):return self.respond(403,{'error':'HOLD_DENIED'})
            handoff=_handoff_session(server)
            if path=='/': return self.respond(200,render_index(server),'text/html; charset=utf-8')
            if path in STATIC:return self.respond(200,(e.ROOT/'static'/path[1:]).read_bytes(),STATIC[path])
            if path=='/api/security/status':
                if handoff:
                    # Only the explicitly owned READY_ONLY fixture may
                    # observe preparation clearance. Global STOP/authority
                    # remain unavailable, with existing separate admission.
                    from project_mission_handoff_status import observe,wire
                    self.close_connection=True
                    token=_header_token(self.headers)
                    def current():
                        return (not OFFLINE_DEMO and not _closing
                                and not hasattr(server,'_adaptive_budget_preview_fixture')
                                and getattr(self,'server',None) is server
                                and _valid_token(token) and _header_token(self.headers)==token
                                and _handoff_session(server))
                    if (len(self.headers.get_all('Host',[]))!=1
                            or len(self.headers.get_all('Origin',[]))>1
                            or len(self.headers.get_all('Sec-Fetch-Site',[]))>1
                            or self.headers.get_all('Content-Length',[]) not in ([],['0'])
                            or any(self.headers.get_all(k,[]) for k in
                                   ('Transfer-Encoding','Content-Encoding','Content-Type','Expect'))):
                        return self.respond(400,wire(),handoff_status_fence=lambda:False)
                    data,fence=observe(server,token,current)
                    return self.respond(200,data,handoff_status_fence=fence or (lambda:False))
                return self.respond(200,authority.status())
            if (len(route.parts)==7 and route.parts[:2]==('api','projects')
                    and route.parts[3]=='conversations' and route.parts[5]=='mission-preparation'):
                return self._mission_preparation_request(route,write=False)
            if handoff and path!='/api/health':
                if parts[:2]!=['api','projects'] or not _handoff_project_allowed(server):
                    return self.respond(403,{'error':'HOLD_DENIED'})
            if OFFLINE_DEMO:return self.respond(403,{'error':'Offline demo'})
            if path=='/api/projects/registration-slot':return self._registration_request(route,write=False)
            if len(parts)==4 and parts[:2]==['api','autonomous'] and parts[3]=='budget-preview':
                # NZ462: strictly bodyless, explicit C fixture, never ordinary
                # autonomous dispatch or project/P co-enablement.
                self.close_connection=True
                if (len(self.headers.get_all('Host',[]))!=1 or len(self.headers.get_all('Origin',[]))>1
                        or len(self.headers.get_all('Sec-Fetch-Site',[]))>1
                        or self.headers.get_all('Transfer-Encoding',[])
                        or self.headers.get_all('Content-Encoding',[])
                        or self.headers.get_all('Expect',[])
                        or self.headers.get_all('Content-Type',[])
                        or self.headers.get_all('Content-Length',[]) not in ([],['0'])):
                    return self.respond(400,{'error':'INVALID'})
                server=getattr(self,'server',None)
                if _file_text_fixture_observed(server) or any(hasattr(server,key) for key in ('_project_read_only_fixture',
                        '_project_create_conversation_fixture','_project_append_note_fixture',
                        '_project_draft_fixture','_project_context_preview_fixture','_project_register_fixture','_project_goal_preflight_fixture','_project_mission_handoff_fixture','_project_file_tree_fixture','_project_file_text_preview_fixture')):
                    return self.respond(403,{'error':'HOLD_DENIED'})
                binding=getattr(server,'_adaptive_budget_preview_fixture',None)
                if binding is None:return self.respond(403,{'error':'HOLD_DENIED'})
                try:
                    from adaptive_budget_preview_http import _FixtureBudgetBinding,fixture_preview
                    if type(binding) is _FixtureBudgetBinding:
                        return self.respond(*fixture_preview(route,binding))
                    from initial_director_budget_preview_http import (
                        FixtureBinding,capture,current_binding,fixture_preview as initial_preview,hold)
                    if type(binding) is not FixtureBinding:
                        return self.respond(403,{'error':'HOLD_DENIED'})
                    pinned=capture(binding)
                    token=_header_token(self.headers)
                    def current():
                        return (not OFFLINE_DEMO and not _closing and not authority._STOP.is_set()
                                and _valid_token(token) and _header_token(self.headers)==token
                                and getattr(self,'server',None) is server
                                and getattr(server,'_adaptive_budget_preview_fixture',None) is binding
                                and not _handoff_session(server) and not _file_text_fixture_observed(server) and not any(hasattr(server,key) for key in ('_project_read_only_fixture',
                                   '_project_create_conversation_fixture','_project_append_note_fixture',
                                   '_project_draft_fixture','_project_context_preview_fixture','_project_register_fixture','_project_goal_preflight_fixture','_project_mission_handoff_fixture','_project_file_tree_fixture','_project_file_text_preview_fixture')))
                    def fence():
                        return current() and current_binding(binding,pinned) and current()
                    status,data=initial_preview(route,binding,pinned,current)
                    if status==200 and not fence():status,data=hold()
                    # Reuse the existing export boundary and its post-export
                    # fail-closed fence. No second serialization/response.
                    return self.respond(status,data,draft_fence=fence)
                except Exception:
                    self.close_connection=True
                    return
            if (route.parts[:2]==('api','projects') and len(route.parts)==7
                    and route.parts[3]=='conversations' and route.parts[5]=='goal-preflight'):
                self.close_connection=True
                if (len(self.headers.get_all('Host',[]))!=1 or len(self.headers.get_all('Origin',[]))>1
                        or len(self.headers.get_all('Sec-Fetch-Site',[]))>1
                        or self.headers.get_all('Transfer-Encoding',[])
                        or self.headers.get_all('Content-Encoding',[])
                        or self.headers.get_all('Expect',[])
                        or self.headers.get_all('Content-Type',[])
                        or self.headers.get_all('Content-Length',[]) not in ([],['0'])):
                    return self.respond(400,{'error':'INVALID'})
                server=getattr(self,'server',None)
                if OFFLINE_DEMO or hasattr(server,'_adaptive_budget_preview_fixture'):
                    return self.respond(403,{'error':'HOLD_DENIED'})
                binding=getattr(server,'_project_goal_preflight_fixture',None)
                read=getattr(server,'_project_read_only_fixture',None)
                draft=getattr(server,'_project_draft_fixture',None)
                if binding is None or read is None or draft is None:return self.respond(403,{'error':'HOLD_DENIED'})
                try:
                    from project_goal_preflight_http import GoalBinding,capture,current_binding,fixture_get
                    if type(binding) is not GoalBinding:
                        return self.respond(403,{'error':'HOLD_DENIED'})
                    pinned=capture(binding)
                    token=_header_token(self.headers)
                    def current():
                        return (not OFFLINE_DEMO and not _closing and not authority._STOP.is_set()
                                and _valid_token(token) and _header_token(self.headers)==token
                                and getattr(self,'server',None) is server
                                and not hasattr(server,'_adaptive_budget_preview_fixture')
                                and getattr(server,'_project_goal_preflight_fixture',None) is binding
                                and getattr(server,'_project_read_only_fixture',None) is read
                                and getattr(server,'_project_draft_fixture',None) is draft)
                    def fence():
                        return current() and current_binding(binding,read,draft,server,pinned,current) and current()
                    status,data=fixture_get(route,binding,read,draft,server,pinned,current)
                    # Exactly one fresh protected read in the existing post-export
                    # 200-only fence; no second preview and no writer.
                    return self.respond(status,data,draft_fence=fence)
                except Exception:
                    self.close_connection=True
                    return
            if (route.parts[:2]==('api','projects') and len(route.parts)==6
                    and route.parts[3]=='conversations' and route.parts[5]=='context-preview'):
                self.close_connection=True
                if (len(self.headers.get_all('Host',[]))!=1 or len(self.headers.get_all('Origin',[]))>1
                        or len(self.headers.get_all('Sec-Fetch-Site',[]))>1
                        or self.headers.get_all('Transfer-Encoding',[])
                        or self.headers.get_all('Content-Encoding',[])
                        or self.headers.get_all('Expect',[])
                        or self.headers.get_all('Content-Type',[])
                        or self.headers.get_all('Content-Length',[]) not in ([],['0'])):
                    return self.respond(400,{'error':'INVALID'})
                server=getattr(self,'server',None)
                if OFFLINE_DEMO or hasattr(server,'_adaptive_budget_preview_fixture'):
                    return self.respond(403,{'error':'HOLD_DENIED'})
                binding=getattr(server,'_project_context_preview_fixture',None)
                read=getattr(server,'_project_read_only_fixture',None)
                if binding is None or read is None:return self.respond(403,{'error':'HOLD_DENIED'})
                try:
                    from project_context_preview_http import _FixtureContextBinding,capture,current_binding,fixture_get,hold
                    if type(binding) is not _FixtureContextBinding:
                        return self.respond(403,{'error':'HOLD_DENIED'})
                    pinned=capture(binding)
                    token=_header_token(self.headers)
                    def current():
                        return (not OFFLINE_DEMO and not _closing and not authority._STOP.is_set()
                                and _valid_token(token) and _header_token(self.headers)==token
                                and getattr(self,'server',None) is server
                                and not hasattr(server,'_adaptive_budget_preview_fixture')
                                and getattr(server,'_project_context_preview_fixture',None) is binding
                                and getattr(server,'_project_read_only_fixture',None) is read)
                    def fence():
                        return current() and current_binding(binding,read,pinned) and current()
                    status,data=fixture_get(route,binding,read,pinned,current)
                    if status==200 and not fence():status,data=hold()
                    return self.respond(status,data,draft_fence=fence)
                except Exception:
                    self.close_connection=True
                    return
            if (route.parts[:2]==('api','projects') and len(route.parts)==6
                    and route.parts[3]=='conversations' and route.parts[5]=='draft'):
                return self._draft_request(route,write=False)
            if parts[:2]==['api','projects']:
                # Existing request-line, Host/Origin and pairing guard already
                # ran. New GETs have no body, path/config selector or real store.
                lengths=self.headers.get_all('Content-Length',[])
                if (len(self.headers.get_all('Host',[]))!=1 or len(self.headers.get_all('Origin',[]))>1
                        or len(self.headers.get_all('Sec-Fetch-Site',[]))>1
                        or self.headers.get_all('Transfer-Encoding',[]) or lengths not in ([],['0'])):
                    return self.respond(400,{'error':'INVALID'})
                from project_read_only_http import fixture_get
                binding=getattr(getattr(self,'server',None),'_project_read_only_fixture',None)
                return self.respond(*fixture_get(route,binding))
            if path=='/api/learning/status':
                import learning_host
                return self.respond(200,learning_host.status())
            if path=='/api/intelligence/capacity':
                return self.respond(200,capacity.forecast(headroom=route.reserve))
            if path=='/api/ecosystem':return self.respond(200,te.catalog())
            if path=='/api/ecosystem/routes':return self.respond(200,te.route_preview())
            if path=='/api/intelligence/suite':return self.respond(200,il.public())
            if path=='/api/intelligence/status':return self.respond(200,il.summary())
            if len(parts)==4 and parts[:3]==['api','intelligence','result']:return self.respond(200,il.detail(parts[3]))
            if len(parts)==4 and parts[:3]==['api','intelligence','export'] and parts[3] in ('json','csv','md','blind'):
                fmt = parts[3]
                suffix = 'blind.json' if fmt == 'blind' else fmt
                return self.download(il.export(fmt),f'{BENCHMARK_EXPORT}.{suffix}','text/plain; charset=utf-8')
            if path=='/api/health':
                return self.respond(200, {
                    'project': PROJECT_NAME, 'agent': AGENT_NAME, 'version': VERSION,
                    'release': RELEASE, 'port': PORT, 'status': 'ok',
                })
            if path=='/api/external':return self.respond(200,xp.all_status())
            if path=='/api/storage':return self.respond(200,{'workspace':str(storage_paths.workspace_data()),'providers':str(xp.root()),'intelligence':str(il.storage()),'notice':storage_paths.NOTICE})
            if path=='/api/providers': return self.respond(200,e.available())
            if path=='/api/engineering/catalog':return self.respond(200,engineering.catalog())
            if path=='/api/autonomous/options':return self.respond(200,ae.options())
            if path=='/api/autonomous':return self.respond(200,ae.list_missions())
            if len(parts)==3 and parts[:2]==['api','autonomous']:return self.respond(200,ae.detail(parts[2]))
            if len(parts)==5 and parts[:2]==['api','autonomous'] and parts[3]=='files':
                name=route.artifact;raw=ae.download(parts[2],name)
                return self.download(raw,name)
            if path=='/api/missions': return self.respond(200,e.public_missions())
            if len(parts)>=3 and parts[:2]==['api','missions']:
                m=e.get(parts[2]); mid=m['id']
                if len(parts)==5 and parts[3]=='prompt': return self.respond(200,{'prompt':e.manual_prompt(mid,parts[4])})
                if len(parts)==3: return self.respond(200,e.public_mission(m,include_artifacts=True))
                if len(parts)==5 and parts[3]=='files':
                    # The handle is an identifier, not authority. Rebuild the
                    # exact current verified selection; return its captured bytes.
                    raw,name=e.read_public_artifact(mid,route.artifact)
                    return self.download(raw,name)
            self.respond(404,{'error':'Rută necunoscută'})
        except Exception as x:
            if research_scope:
                self.close_connection=True
                if isinstance(x,OSError):return
                return self.respond(400,{'error':'INVALID'},handoff_wire=True)
            self.respond(400,{'error':export_guard.diagnostic(x)[:500],'version':VERSION})
    def do_POST(self):
        research_scope=False
        try:
            server=getattr(self,'server',None)
            _file_text_fixture_observed(server)  # metadata-only sticky observation
            import_scope=_file_import_fixture_observed(server)
            if import_scope or '/file-import/' in self.path:
                from project_file_import_http import is_route as import_route,HOLD,INVALID
                try:route=self.validated_route()
                except ValueError:return self.respond(400,INVALID,handoff_wire=True)
                if import_route(route,True):return self._file_import_request(route,write=True)
                return self.respond(403,HOLD,handoff_wire=True)


            from project_mission_software_http import isolated as software_isolated
            from project_mission_handoff import research_isolated,pump_isolated
            pump_scope=pump_isolated(server)
            research_scope=pump_scope or research_isolated(server)
            if pump_scope:
                route=self.validated_route()
                from project_pump_input_http import is_route as pump_input_route
                if pump_input_route(route,True):return self._pump_input_request(route,write=True)
                return self.respond(403,{"error":"HOLD_DENIED"},handoff_wire=True)
            route=self.validated_route()
            from project_pump_input_http import is_route as pump_input_route
            if pump_input_route(route,True):return self._pump_input_request(route,write=True)
            research_scope=research_isolated(server)
            software_scope=software_isolated(server)
            self.guard()
            if route.path==PAIR_PATH:return self.respond(400,{'error':'Pairing rejected'})
            if not _valid_token(_header_token(self.headers)): return self.respond(403,{'error':'Token invalid'})
            # Canonical pairing and STOP are handled before ordinary dispatch.
            if research_scope or research_isolated(server):return self.respond(403,{"error":"HOLD_DENIED"},handoff_wire=True)
            if software_scope or software_isolated(server):return self.respond(403,{'error':'HOLD_DENIED'})
            from project_mission_execution_http import isolated,is_route
            if is_route(route,True):return self._selected_offline_request(route,write=True)
            if isolated(server):return self.respond(403,{'error':'HOLD_DENIED'})
            if (len(route.parts)==6 and route.parts[:2]==('api','projects')
                    and route.parts[3]=='conversations' and route.parts[5]=='mission-preparation'):
                return self._mission_preparation_request(route,write=True)
            if _handoff_session(server) and (route.parts[:2]!=('api','projects') or not _handoff_project_allowed(server)):
                return self.respond(403,{'error':'HOLD_DENIED'})
            if OFFLINE_DEMO:return self.respond(403,{'error':'Offline demo'})
            if route.path=='/api/projects':return self._registration_request(route,write=True)
            if (route.parts[:2]==('api','projects') and len(route.parts)==6
                    and route.parts[3]=='conversations' and route.parts[5]=='draft'):
                return self._draft_request(route,write=True)
            if (route.parts[:2]==('api','projects') and len(route.parts)==6
                    and route.parts[3]=='conversations' and route.parts[5]=='messages'):
                # NZ460 local note only, separate explicit fixture binding.
                self.close_connection=True
                from project_fixture_append_note_http import fixture_append, MAX_BODY_BYTES
                lengths=self.headers.get_all('Content-Length',[])
                types=self.headers.get_all('Content-Type',[])
                if (len(self.headers.get_all('Host',[]))!=1 or len(self.headers.get_all('Origin',[]))>1
                        or len(self.headers.get_all('Sec-Fetch-Site',[]))>1
                        or self.headers.get_all('Transfer-Encoding',[])
                        or self.headers.get_all('Content-Encoding',[])
                        or self.headers.get_all('Expect',[])
                        or len(lengths)!=1 or not re.fullmatch(r'[1-9][0-9]{0,8}',lengths[0])
                        or types not in (['application/json'],['application/json; charset=utf-8'])):
                    return self.respond(400,{'error':'INVALID'})
                n=int(lengths[0])
                if n>MAX_BODY_BYTES:return self.respond(413,{'error':'LIMIT'})
                binding=getattr(self.server,'_project_append_note_fixture',None)
                read_binding=getattr(self.server,'_project_read_only_fixture',None)
                if binding is None:return self.respond(403,{'error':'HOLD_DENIED'})
                try:
                    raw=self.rfile.read(n)
                    if len(raw)!=n:return self.respond(400,{'error':'INVALID'})
                    status,data=fixture_append(route,binding,read_binding,raw)
                    return self.respond(status,data,mutation_effect_possible=status in (201,503))
                except Exception:
                    # An interrupted response may follow a committed append.
                    # Close, never send a second response or retry the mutation.
                    self.close_connection=True
                    return
            if route.parts[:2]==('api','projects'):
                # Exact canonical POST added by NZ458. No ordinary binding.
                self.close_connection=True
                from project_fixture_create_conversation_http import fixture_create, MAX_BODY_BYTES
                lengths=self.headers.get_all('Content-Length',[])
                types=self.headers.get_all('Content-Type',[])
                if (len(self.headers.get_all('Host',[]))!=1 or len(self.headers.get_all('Origin',[]))>1
                        or len(self.headers.get_all('Sec-Fetch-Site',[]))>1
                        or self.headers.get_all('Transfer-Encoding',[])
                        or self.headers.get_all('Content-Encoding',[])
                        or self.headers.get_all('Expect',[])
                        or len(lengths)!=1 or not re.fullmatch(r'[1-9][0-9]{0,3}',lengths[0])
                        or types not in (['application/json'],['application/json; charset=utf-8'])):
                    return self.respond(400,{'error':'INVALID'})
                n=int(lengths[0])
                if n>MAX_BODY_BYTES:return self.respond(413,{'error':'LIMIT'})
                # Refusal without body consumption or database access.
                binding=getattr(self.server,'_project_create_conversation_fixture',None)
                read_binding=getattr(self.server,'_project_read_only_fixture',None)
                if binding is None:return self.respond(403,{'error':'HOLD_DENIED'})
                try:
                    raw=self.rfile.read(n)
                    if len(raw)!=n:return self.respond(400,{'error':'INVALID'})
                    status,data=fixture_create(route,binding,read_binding,raw)
                    # A wire failure cannot be turned into a second response.
                    # No retry or reconstruction of a possibly committed row.
                    return self.respond(status,data,mutation_effect_possible=status in (201,503))
                except Exception:
                    self.close_connection=True
                    return
            lengths=self.headers.get_all('Content-Length',[])
            if len(lengths)!=1 or not lengths[0].isascii() or not lengths[0].isdigit() or len(lengths[0])>9 or self.headers.get('Transfer-Encoding'):
                raise ValueError('Invalid request framing')
            if self.headers.get_content_type()!='application/json':raise ValueError('JSON required')
            n=int(lengths[0])
            if not 0<=n<=(12*1024*1024 if route.path.endswith('/dataset') else 1600000): raise ValueError('Cerere prea mare')
            raw=self.rfile.read(n)
            if len(raw)!=n:raise ValueError('Incomplete body')
            def unique(pairs):
                obj={}
                for k,v in pairs:
                    if k in obj:raise ValueError('Duplicate JSON key')
                    obj[k]=v
                return obj
            def reject_constant(value):raise ValueError('Invalid JSON constant')
            body=json.loads(raw or b'{}',object_pairs_hook=unique,parse_constant=reject_constant)
            if not isinstance(body,dict):raise ValueError('JSON object required')
            path=route.path;parts=list(route.parts)
            if path=='/api/security/crossref-approve':
                if set(body)!={'mission','query'}:raise ValueError('Exact mission and query required')
                return self.respond(201,authority.approve_crossref(body['mission'],body['query']))
            if path==STOP_PATH:raise ValueError('Canonical STOP parser required')
            if path=='/api/security/revoke':
                mid=body.get('mission')
                if not isinstance(mid,str) or not mid:raise ValueError('Mission required')
                return self.respond(200,authority.revoke_mission(mid))
            if path=='/api/ecosystem/register':return self.respond(200,authority.operator_configuration(lambda:xp.register_nvidia()))
            if path=='/api/ecosystem/safety':return self.respond(200,authority.operator_configuration(lambda:xp.set_nvidia_safety(body.get('calls'))))
            if path=='/api/ecosystem/authorize':
                if body.get('confirmed') is not True:raise ValueError('Confirmă eligibilitatea gratuită')
                return self.respond(200,authority.operator_configuration(lambda:xp.authorize_special(body.get('model'),body.get('enabled'))))
            if path=='/api/ecosystem/call':return self.respond(200,st.call(body.get('model'),body.get('args'),body.get('confirmed'),authorized=True))
            if path=='/api/ecosystem/benchmark':return self.respond(200,te.benchmark(body.get('model'),body.get('confirmed')))
            if path=='/api/ecosystem/memory/add':return self.respond(200,sm.add(body.get('source'),body.get('text'),authorized=True))
            if path=='/api/ecosystem/memory/search':return self.respond(200,authority.operator_call('memory',{'query':body.get('query')},lambda:sm.search(body.get('query')),route='local'))
            if path=='/api/ecosystem/memory/delete':return self.respond(200,{'deleted':sm.delete(body.get('source'))})
            if path=='/api/ecosystem/data/fetch':
                if body.get('confirmed') is not True:raise ValueError('Confirmă descărcarea din sursa publică NASA POWER')
                return self.respond(200,authority.operator_call('data',body.get('args'),lambda:de.fetch(body.get('args'),True),route='nasa_power'))
            if path=='/api/ecosystem/data/verify':return self.respond(200,de.verify(body.get('id')))
            if path=='/api/ecosystem/data/attach':
                return self.respond(200,e.public_mission(e.attach_nasa_dataset(body.get('mission'),body.get('id'))))
            if len(parts)==4 and parts[:2]==['api','missions'] and parts[3] in ('revision-preview','revision-prepare','revision-start'):
                action=parts[3]
                if action=='revision-preview':
                    if body:raise ValueError('Exact empty body required')
                    return self.respond(200,e.revision_preview(parts[2]))
                if set(body)!={'approval'}:raise ValueError('Exact approval required')
                with MISSION_GATE:
                    check_agent_idle()
                    result=e.prepare_revision(parts[2],body['approval']) if action=='revision-prepare' else e.start_revision(parts[2],body['approval'])
                    return self.respond(200,e.public_mission(result))
            if len(parts)==4 and parts[:2]==['api','missions'] and parts[3]=='config': return self.respond(200,e.public_mission(e.configure_mission(parts[2],body.get('profile'),body.get('budget'),body.get('use_current_models',False))))
            if len(parts)==4 and parts[:2]==['api','missions'] and parts[3]=='dataset': return self.respond(200,e.public_mission(e.upload_dataset(parts[2],body.get('name'),body.get('content'))))
            if len(parts)==4 and parts[:2]==['api','external']:
                p,action=parts[2:]
                if action=='config':return self.respond(200,authority.operator_configuration(lambda:xp.configure(p,body.get('key',''),body.get('account',''),body.get('confirmed'),body.get('shared'),body.get('safety_calls'))))
                if action=='bulk':
                    if body.get('confirmed') is not True:raise ValueError('Confirmă eligibilitatea gratuită a grupului')
                    return self.respond(200,authority.operator_configuration(lambda:xp.bulk_authorize(p,body.get('models'),body.get('neuron_reserve',0))))
                if action=='forget':return self.respond(200,authority.operator_configuration(lambda:xp.forget(p)))
                if action=='discover':return self.respond(200,authority.operator_call('metadata',{'provider':p},lambda:xp.discover(p),route='metadata:'+p))
                if action=='authorize':return self.respond(200,authority.operator_configuration(lambda:xp.authorize(p,body.get('model'),body.get('enabled'),body.get('limits'),body.get('neuron_reserve',0))))
                if action=='probe':
                    import time
                    metrics={};start=time.monotonic();model=body.get('model');prompt='Reply only: CONNECTED'
                    answer=authority.operator_call('delegate',{'prompt':prompt,'model':model},
                        lambda:xp.generate(p,model,prompt,metrics,{'max_output_tokens':256,'temperature':.1}),route=p+':'+model)
                    return self.respond(200,{'answer':answer,'seconds':round(time.monotonic()-start,2),'usage':metrics})
            if path=='/api/intelligence/plan':return self.respond(200,il.plan_run(body.get('provider'),body.get('model'),body.get('tests')))
            if path=='/api/intelligence/run':return self.respond(200,il.run(body.get('provider'),body.get('model'),body.get('test'),authorized=True))
            if path=='/api/intelligence/import':return self.respond(200,authority.operator_configuration(lambda:il.store(body.get('provider','manual'),body.get('model'),body.get('test'),body.get('answer'),settings={'source':'external/manual','parameters':'unreported'})))
            if path=='/api/intelligence/grade':return self.respond(200,authority.operator_configuration(lambda:il.grade(body.get('id'),body.get('points'),body.get('notes'))))
            if path=='/api/intelligence/recheck':return self.respond(200,authority.operator_configuration(lambda:il.recheck(body.get('id'))))
            if path=='/api/intelligence/approve':return self.respond(200,authority.operator_configuration(lambda:il.approve(body.get('id'))))
            if path=='/api/intelligence/revoke':return self.respond(200,authority.operator_configuration(lambda:il.revoke(body.get('key'))))
            if path=='/api/lab/test': return self.respond(200,e.python_lab.diagnostic())
            if path=='/api/quotas/config': return self.respond(200,authority.operator_configuration(lambda:e.quotas.configure_limits(body.get('rows'))))
            if len(parts)==5 and parts[:2]==['api','missions'] and parts[3]=='params': return self.respond(200,e.public_mission(e.edit_task(parts[2],parts[4],body.get('params'))))
            if path=='/api/gemini/config': return self.respond(200,authority.operator_configuration(lambda:e.gemini_api.configure(body.get('key',''),body.get('model',''),body.get('enabled'),body.get('free'))))
            if path=='/api/gemini/forget': return self.respond(200,authority.operator_configuration(lambda:e.gemini_api.forget()))
            if path=='/api/gemini/discover': return self.respond(200,authority.operator_call('metadata',{'provider':'gemini'},e.gemini_api.discover,route='metadata:gemini'))
            if path=='/api/gemini/benchmark':
                model=body.get('model');prompt=body.get('prompt')
                return self.respond(200,authority.operator_call('delegate',{'prompt':prompt,'model':model},
                    lambda:e.gemini_api.benchmark(model,prompt),route='gemini:'+model))
            if path=='/api/gemini/profile':
                model=body.get('model');e.quotas.refresh_catalog()
                if model not in e.quotas.LIMITS:raise ValueError('Model necunoscut')
                return self.respond(200,authority.operator_configuration(lambda:e.gemini_api.registry.set_profile(model,body.get('scores'),body.get('notes',''),body.get('samples',1))))
            if path=='/api/gemini/test':
                model=body.get('model')
                return self.respond(200,authority.operator_call('delegate',{'prompt':'Reply only: CONNECTED','model':model},
                    lambda:e.gemini_api.probe(model),route='gemini:'+model))
            if len(parts)==5 and parts[:2]==['api','missions'] and parts[3]=='answer':
                with MISSION_GATE:
                    check_agent_idle();return self.respond(200,e.public_mission(e.submit_manual(parts[2],parts[4],body.get('answer'))))
            if path=='/api/autonomous':
                if not isinstance(body,dict) or set(body)-{'goal','mode','limits','routes','director','cloud_confirmed','public_network','lab','require_review','engineering'}:raise ValueError('Configurare autonomă invalidă')
                return self.respond(201,ae.create(**body))
            if len(parts)==4 and parts[:2]==['api','autonomous']:
                if parts[3]=='start':
                    with MISSION_GATE:
                        check_legacy_idle();return self.respond(200,ae.start(parts[2],body.get('acknowledge',False)))
                if parts[3]=='pause':return self.respond(200,ae.pause(parts[2]))
            if path=='/api/missions':
                with MISSION_GATE:
                    advisor=body.get('advisor',False);confirmed=body.get('advisor_confirmed',False)
                    if type(advisor) is not bool or type(confirmed) is not bool or (advisor and confirmed is not True):
                        raise ValueError('Consilierul Gemini necesită acord explicit separat')
                    check_agent_idle();return self.respond(201,e.public_mission(e.create(body.get('goal'),body.get('mode'),body.get('providers',[]),body.get('profile','balanced'),advisor,body.get('budget',60),advisor_confirmed=confirmed)))
            if len(parts)==4 and parts[:2]==['api','missions'] and parts[3] in ('start','retry'):
                with MISSION_GATE:
                    check_agent_idle();return self.respond(200,e.public_mission(e.start(parts[2],parts[3]=='retry')))
            self.respond(404,{'error':'Rută necunoscută'})
        except Exception as x:
            if research_scope:
                self.close_connection=True
                if isinstance(x,OSError):return
                return self.respond(400,{'error':'INVALID'},handoff_wire=True)
            self.respond(400,{'error':export_guard.diagnostic(x)[:500],'version':VERSION})
    def log_message(self,*args): pass

def close_server(server, done, watcher, timeout=2.0):
    global _closing,_pair_pending
    deadline=time.monotonic()+timeout
    fenced=_stop_admission.acquire(timeout=timeout)
    _closing=True
    if fenced:
        _stop_admission.release()
    # Closing revokes redemption even if pairing is busy. Never wait for console I/O.
    if _pair_lock.acquire(blocking=False):
        try:_pair_pending=None
        finally:_pair_lock.release()
    try:
        recorded=authority.finish_stop(done, watcher, max(0,deadline-time.monotonic()))
        if not fenced or not recorded:
            print('WARNING: RECONCILIATION_UNCONFIRMED. STOP persistence or completion '
                  'was not confirmed; verify marker and ledger manually before restart. '
                  'Termination unconfirmed.', file=sys.stderr, flush=True)
            raise SystemExit(1)
    finally:
        server.server_close()


def run_offline_demo(paths):
    if not OFFLINE_DEMO or PORT != 8773 or storage_paths.session_paths() is not paths:
        raise RuntimeError('Offline handoff required')
    server = LocalServer(('127.0.0.1', PORT), Handler)
    _serve(server, paths)


def _serve(server, paths):
    if _REHEARSAL:raise RuntimeError('R2 HOLD')
    try:
        from security_state import deny_software_workspace
        deny_software_workspace(paths.workspace)
        from security_state import deny_research_workspace
        deny_research_workspace(paths.workspace)
        from security_state import deny_pump_workspace
        deny_pump_workspace(paths.workspace)
        if _handoff_session(server):raise RuntimeError('READY_ONLY fixture cannot start')
        e.recover()
        ae.recover()
        authority.startup_recover()
        if not OFFLINE_DEMO:
            threading.Timer(.5,lambda:webbrowser.open(f'http://127.0.0.1:{PORT}')).start()
        done=threading.Event()
        watcher=threading.Thread(target=authority.watch_stop,args=(done,paths.workspace),daemon=True)
        watcher.start()
    except BaseException:
        server.server_close()
        raise
    try:
        if not start_pair_console(sys.stdin,sys.stdout,done):
            if OFFLINE_DEMO:
                raise RuntimeError('Interactive pairing unavailable')
            print('HOLD: asociere indisponibilă fără consolă interactivă.',flush=True)
        print(f'http://127.0.0.1:{PORT} - Ctrl+C pentru oprire', flush=True)
        server.serve_forever()
    except KeyboardInterrupt:authority.request_emergency_stop()
    finally:close_server(server,done,watcher)


if __name__=='__main__':
    print(f'{STARTUP_TITLE} · {RELEASE} · {AGENT_NAME}', flush=True)
    print(f'Folder: {e.ROOT}', flush=True)
    print(f'Date: {paths.workspace}', flush=True)
    if storage_paths.NOTICE: print(storage_paths.NOTICE,flush=True)
    try:
        server=LocalServer(('127.0.0.1',PORT),Handler)
    except OSError as exc:
        raise SystemExit(f'Port {PORT} unavailable. Close the other instance and try again. ({exc})')
    _serve(server, paths)
