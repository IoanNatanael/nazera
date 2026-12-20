"""Native standing LOCAL admission and read-only profile facts.

M168 accepts the existing Windows user's broad access by operator decision.
M166 inspect_config/inspect_native remain historical diagnostic functions.
The actual trusted-user binding is load_native_binding; no OS isolation claim.
"""
import hashlib
import json
import math
import os
from pathlib import Path
import re
import stat
import time

from nexus_antigravity_quota import VERSION, SUPPORTED_VERSIONS, is_supported_version, Observation, balances, read_usage, unique_object, reject_constant

MODEL = 'gemini-4-hydrogen-low'
FAMILY = 'gemini'
PILOT_EXE_SHA256 = 'bf14c83056131bbb96e0c33ce2596483664cfe94cd3702744f1644f41280902a'
PILOT_EXE_PINS = {
    '1.5.32': PILOT_EXE_SHA256,
    '1.6.1': 'd198efc2f2b164e5f8662646967354df2ff73f7d36180ff4d5d9833a2190060b',
}


def expected_exe_sha256(version):
    if version == VERSION:
        return PILOT_EXE_SHA256
    return PILOT_EXE_PINS.get(version) if is_supported_version(version) else None
REPO = 'IoanNatanael/nazera'
MAX_CONFIG = 262144
OPENCODE_ONLY_PAID_ENV = ('GEMINI_API_KEY',)
PAID_ENV = ('GEMINI_API_KEY', 'GOOGLE_API_KEY', 'GOOGLE_GEMINI_BASE_URL',
            'AGY_ADC_AUTH', 'GOOGLE_APPLICATION_CREDENTIALS',
            'GOOGLE_CLOUD_QUOTA_PROJECT', 'GOOGLE_CLOUD_PROJECT',
            'GOOGLE_CLOUD_LOCATION')
HARD_PAID_ENV = tuple(k for k in PAID_ENV if k not in OPENCODE_ONLY_PAID_ENV)


def _path(value, *, directory):
    p = Path(value)
    if (not p.is_absolute() or '..' in p.parts
            or (os.name=='nt' and not re.fullmatch(r'[A-Za-z]:',p.drive))):
        raise ValueError('native absolute path required')
    for part in (p, *p.parents):
        info = part.lstat()
        if (stat.S_ISLNK(info.st_mode) or getattr(info,'st_file_attributes',0) & 0x400):
            raise ValueError('redirected path')
    info = p.lstat()
    if directory:
        if not stat.S_ISDIR(info.st_mode):
            raise ValueError('directory required')
    elif not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
        raise ValueError('regular single-link file required')
    if p.resolve(strict=True) != p:
        raise ValueError('noncanonical path')
    return p


def _json(path):
    path = _path(path, directory=False)
    with path.open('rb') as f:
        data = f.read(MAX_CONFIG+1)
    if len(data) > MAX_CONFIG:
        raise ValueError('configuration size')
    raw = json.loads(data,object_pairs_hook=unique_object,parse_constant=reject_constant)
    if type(raw) is not dict:
        raise ValueError('configuration object required')
    return raw


def _overlap(a,b):
    return a.is_relative_to(b) or b.is_relative_to(a)


def _sha(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()


def inspect_config(env, home, *, spec=None, deadline=None, quota=None, now=None):
    """Inspect actual existing standing config and profile; no writes/calls.

    Paths and settings are never returned or printed. Positive individual
    checks are facts only, not a replacement for independently enforced scope.
    """
    now=time.time() if now is None else now
    checks={}
    def note(name,value):
        checks[name]=value

    try:
        home=_path(home,directory=True)
        for key in ('USERPROFILE','HOME'):
            if env.get(key) and _path(env[key],directory=True)!=home:
                raise ValueError('profile disagreement')
        note('profile_path','CONSISTENT')
    except (OSError,ValueError,TypeError):
        note('profile_path','UNVERIFIED')
        home=None

    raw=None
    config=None
    try:
        if home is None:
            raise ValueError('profile')
        # This is the existing OpenCode standing authority config selector.
        # A WSL-only path is not a native grant and is never translated.
        config=_path(env.get('NEXUS_OPENCODE_PROJECT_CONFIG') or
                     home/'.config'/'nexus'/'opencode-operational.json',directory=False)
        raw=_json(config)
        note('standing_config','READ')
        if (raw.get('repo')!=REPO or raw.get('standing_project_authority') is not True
                or raw.get('project_export_authorized') is not True or raw.get('free_only') is not True):
            note('standing_authority','DENIED')
        else:
            expiry=raw.get('authority_expires')
            if (type(expiry) not in (int,float) or not math.isfinite(expiry)
                    or expiry<=now or (deadline is not None and
                    (type(deadline) not in (int,float) or not math.isfinite(deadline) or deadline<=now))):
                note('standing_authority','EXPIRED_OR_INVALID')
            else:
                note('standing_authority','CONFIG_PRESENT_NOT_NATIVE_GRANT')
        if spec is not None:
            refs=raw.get('source_refs', ['*'])
            prefixes=raw.get('work_branch_prefixes', [])
            ok=(spec.get('delivery')=='LOCAL' and not spec.get('refresh_source')
                and isinstance(spec.get('source_commit'),str)
                and re.fullmatch(r'[0-9a-f]{40}',spec['source_commit'])
                and spec.get('tests') and isinstance(refs,list)
                and ('*' in refs or spec.get('source_ref') in refs)
                and isinstance(prefixes,list) and any(isinstance(p,str)
                    and p.startswith('candidate/') and p.endswith('/')
                    and spec.get('work_branch','').startswith(p) for p in prefixes))
            note('mandate_scope','MATCH' if ok else 'DENIED')
    except (OSError,ValueError,TypeError,KeyError,OverflowError):
        note('standing_config','NATIVE_CONFIG_UNAVAILABLE')

    # Recovery root is based on the existing native user data location,
    # never on a mandate, and never created by this read-only check.
    try:
        if home is None or raw is None or config is None:
            raise ValueError('root binding')
        data=_path(env.get('NEXUS_USER_DATA_DIR') or
                   Path(env.get('LOCALAPPDATA') or home)/'NEXUS',directory=True)
        expected=_path(data/'orchestrator-data'/'engineering-evidence',directory=True)
        roots=[_path(raw[k],directory=True) for k in ('mirror','workspace_root','evidence_root')]
        if roots[2]!=expected or any(_overlap(a,b) for i,a in enumerate(roots) for b in roots[i+1:]):
            raise ValueError('root binding')
        if any(config.is_relative_to(r) for r in roots):
            raise ValueError('config in worker scope')
        note('native_roots','MATCH_NOT_PROTECTED')
        stop=_path(raw['stop_file'],directory=False) if Path(raw['stop_file']).exists() else Path(raw['stop_file'])
        pause=_path(raw['pause_file'],directory=False) if Path(raw['pause_file']).exists() else Path(raw['pause_file'])
        if (not stop.is_absolute() or not pause.is_absolute() or
                any('..' in p.parts or any(p.is_relative_to(r) for r in roots) for p in (stop,pause))):
            raise ValueError('stop path')
        note('external_stop_pause','ACTIVE' if stop.exists() or pause.exists() else 'NOT_PRESENT')
    except (OSError,ValueError,TypeError,KeyError):
        note('native_roots','UNVERIFIED')

    exe=None
    try:
        ver=env.get('NEXUS_AGY_QUOTA_VERSION')
        expected_pin=expected_exe_sha256(ver)
        if not is_supported_version(ver) or not expected_pin:
            raise ValueError('version pin')
        pin=env.get('NEXUS_AGY_QUOTA_SHA256','')
        exe=_path(env.get('NEXUS_AGY_QUOTA_EXE',''),directory=False)
        if (exe.name.lower()!='agy.exe' or pin!=expected_pin
                or _sha(exe)!=pin):
            raise ValueError('executable pin')
        note('cli_identity','HASH_MATCH')
    except (OSError,ValueError,TypeError):
        exe=None
        note('cli_identity','UNVERIFIED')

    note('paid_env','PRESENT' if any(env.get(k) for k in HARD_PAID_ENV) else ('SEPARATED_FOR_CHILD' if any(env.get(k) for k in OPENCODE_ONLY_PAID_ENV) else 'NOT_OBSERVED'))
    if home is not None:
        try:
            settings=home/'.gemini'/'antigravity-cli'/'settings.json'
            if not settings.exists() and not settings.is_symlink():
                note('cli_settings','SPARSE_OR_MISSING_NOT_PROOF')
            else:
                cfg=_json(settings)
                paid=(cfg.get('useG1Credits',False) is not False
                      or cfg.get('modelProvider','') not in ('',None)
                      or bool(cfg.get('gcp')) or bool(cfg.get('customModelsConfig')))
                note('cli_settings','PAID_OR_ALTERNATE_ROUTE' if paid else 'NO_KNOWN_PAID_OVERRIDE_NOT_PROOF')
                note('permission_overrides','PRESENT' if cfg.get('permissions') or
                     cfg.get('allowNonWorkspaceAccess') else 'NOT_OBSERVED_NOT_PROOF')
            shared=home/'.gemini'/'config'
            config_json=shared/'config.json'
            if config_json.exists() or config_json.is_symlink():
                common=_json(config_json)
                user=common.get('userSettings',{})
                note('shared_adc','PRESENT' if type(user) is not dict or user.get('enableAdc') else 'NOT_OBSERVED_NOT_PROOF')
            else:
                note('shared_adc','UNKNOWN')
            note('plugin_scope','REQUIRES_EFFECTIVE_LIST_AND_CANARY')
        except (OSError,ValueError,TypeError):
            note('cli_settings','UNVERIFIED')
    note('selected_model',MODEL)
    note('quota_family',FAMILY)
    note('quota',balances(quota if isinstance(quota,Observation) else Observation(),now=now)[FAMILY])
    note('account','EFFECTIVE_OAUTH_PROFILE_UNVERIFIED')
    # This is a concrete implementation finding: M164 Popen + Job Object
    # does not change token. Both AGY and baseline/final test commands inherit
    # the host's security context. No ACL setting in a JSON file changes it.
    note('process_scope','AGY_SHARED_HOST_TOKEN')
    note('recovery_root','UNTRUSTED_WITH_SHARED_HOST_TOKEN')
    note('admission','BLOCKED')
    return checks,exe


def inspect_native(*, spec=None, deadline=None, quota=None, read_only_quota=False):
    """Host configuration only. Explicit operator diagnostic may read quota."""
    if os.name!='nt':
        return {'admission':'BLOCKED','process_scope':'AGY_NATIVE_WINDOWS_REQUIRED'}
    checks,exe=inspect_config(os.environ,Path.home(),spec=spec,deadline=deadline,quota=quota)
    if (read_only_quota and exe is not None and checks.get('paid_env') in ('NOT_OBSERVED','SEPARATED_FOR_CHILD')
            and checks.get('cli_settings') not in ('PAID_OR_ALTERNATE_ROUTE','UNVERIFIED')
            and checks.get('shared_adc')!='PRESENT'):
        # Existing quota reader, one read only, no prompt or inference.
        # Recheck executable hash after reading; do not retain raw usage output.
        raw_ver=os.environ.get('NEXUS_AGY_QUOTA_VERSION')
        ver=raw_ver if is_supported_version(raw_ver) else VERSION
        obs=read_usage(exe,verified_version=ver,env=native_environment(os.environ,Path.home()),cwd=Path.home())
        checks,_=inspect_config(os.environ,Path.home(),spec=spec,deadline=deadline,quota=obs)
    return checks

# M168: a one-time native projection of standing LOCAL authority, not a
# separate quota ledger, a new OS account or a per-mission permission.
# The same Windows user is trusted by explicit operator decision. No claim
# of isolation or cryptographic authenticity against that user/process.
TRUST = 'NATIVE_TRUSTED_USER_V1'
ACCOUNT = 'PERSONAL_GOOGLE_OAUTH_INCLUDED'
CONFIG_ENV = 'NEXUS_AGY_NATIVE_CONFIG'
FINGERPRINTS = ('login_sha256','plugins_sha256','mcp_sha256')
ENV_KEYS = frozenset(('SYSTEMROOT','WINDIR','PATH','PATHEXT','COMSPEC',
    'TEMP','TMP','USERPROFILE','HOME','HOMEDRIVE','HOMEPATH','LOCALAPPDATA',
    'APPDATA','PROGRAMDATA','USERNAME','USERDOMAIN','OS','NUMBER_OF_PROCESSORS',
    'PROCESSOR_ARCHITECTURE','PROGRAMFILES','PROGRAMFILES(X86)','PROGRAMW6432'))


def is_windows():
    return os.name == 'nt'


def native_environment(environ, home):
    # Explicit allowlist; never forward API keys, Git tokens, injected
    # interpreter/Git config, proxy credentials, or arbitrary AGY overrides.
    env = {k.upper():v for k,v in environ.items() if k.upper() in ENV_KEYS}
    if any(v for k,v in environ.items() if k.upper() in HARD_PAID_ENV):
        raise ValueError('AGY_PAID_ENV_PRESENT')
    assert not any(k in env for k in PAID_ENV)
    home = _path(home,directory=True)
    for k in ('HOME','USERPROFILE'):
        if env.get(k) and _path(env[k],directory=True)!=home:
            raise ValueError('AGY_PROFILE_MISMATCH')
        env[k]=str(home)
    if is_windows() and not all(env.get(k) for k in ('SYSTEMROOT','LOCALAPPDATA','APPDATA','PATH')):
        raise ValueError('AGY_PROFILE_ENV_INCOMPLETE')
    # Never resolve an executable via a relative or empty PATH entry.
    paths=[]
    for part in env.get('PATH','').split(os.pathsep):
        p=Path(part)
        if part and p.is_absolute() and '..' not in p.parts:
            paths.append(str(p))
    if not paths:
        raise ValueError('AGY_PATH_EMPTY')
    env['PATH']=os.pathsep.join(paths)
    env.update(PYTHONDONTWRITEBYTECODE='1',GIT_CONFIG_NOSYSTEM='1',
               GIT_CONFIG_GLOBAL=os.devnull,GIT_TERMINAL_PROMPT='0',
               GIT_NO_REPLACE_OBJECTS='1')
    return env


def _fingerprint(path):
    if not path.exists() and not path.is_symlink():
        return None
    p=_path(path,directory=False)
    return _sha(p)


def profile_settings(home):
    # Documented settings locations; sparse settings use defaults. Missing
    # files are not account proof; login status, reviewed profile and current
    # provider quota are separately required. No credentials are read/exported.
    settings=home/'.gemini'/'antigravity-cli'/'settings.json'
    shared=home/'.gemini'/'config'/'config.json'
    marks={}
    for path in (settings,shared):
        before=_fingerprint(path)
        raw=_json(path) if before is not None else {}
        if _fingerprint(path)!=before:
            raise ValueError('AGY_SETTINGS_CHANGED')
        marks[path]=before
        if path==settings:
            if (raw.get('useG1Credits',False) is not False
                    or raw.get('modelProvider','') not in ('',None)
                    or raw.get('gcp') or raw.get('customModelsConfig')):
                raise ValueError('AGY_PAID_OR_ALTERNATE_ROUTE')
        else:
            user=raw.get('userSettings',{})
            if type(user) is not dict or user.get('enableAdc',False) is not False:
                raise ValueError('AGY_ADC_ENABLED')
    return marks


def native_cli(environ):
    ver=environ.get('NEXUS_AGY_QUOTA_VERSION')
    expected_pin=expected_exe_sha256(ver)
    if not is_supported_version(ver) or not expected_pin:
        raise ValueError('AGY_VERSION_PIN')
    exe=_path(environ.get('NEXUS_AGY_QUOTA_EXE',''),directory=False)
    if (exe.name.lower()!='agy.exe' or environ.get('NEXUS_AGY_QUOTA_SHA256')!=expected_pin
            or _sha(exe)!=expected_pin):
        raise ValueError('AGY_EXECUTABLE_PIN')
    return exe


def canonical_evidence_root(environ,home):
    # Independent of the launch configuration, account, expiry and quota.
    # This is the existing user-data/orchestrator-data area, read-only lookup.
    data=_path(environ.get('NEXUS_USER_DATA_DIR') or
               Path(environ.get('LOCALAPPDATA') or home)/'NEXUS',directory=True)
    return _path(data/'orchestrator-data'/'engineering-evidence',directory=True)


def recovery_root():
    if not is_windows():
        return None
    try:
        return canonical_evidence_root(os.environ,Path.home())
    except (OSError,ValueError,TypeError):
        return None


def _stop_path(value,roots):
    p=Path(value)
    if not p.is_absolute() or '..' in p.parts:
        raise ValueError('AGY_STOP_PATH')
    _path(p.parent,directory=True)
    if p.exists() or p.is_symlink():
        _path(p,directory=False)
    if any(p.is_relative_to(r) for r in roots):
        raise ValueError('AGY_STOP_PATH_SCOPE')
    return p


def _probe(exe,args,home,env,deadline,cancel):
    from nexus_antigravity_native import run_windows
    r=run_windows([str(exe),*args],workspace=home,env=env,
                  deadline=min(deadline,time.time()+15),cancel=cancel)
    if (not r.started or not r.tree_stopped or r.exit_code!=0
            or r.reason!='AGY_NATIVE_EXIT_OBSERVED' or cancel.is_set()):
        raise ValueError('AGY_READ_ONLY_PROBE_FAILED')
    return r.stdout


def review_metadata(exe,home,env,deadline,cancel):
    # Fixed documented CLI commands only. Do not retain or print raw output.
    # Status exit confirms signed-in, not necessarily a unique account ID.
    outputs={}
    for key,args in (
        ('login_sha256',['login','--status']),
        ('models_sha256',['models']),
        ('plugins_sha256',['plugin','list']),
        ('mcp_sha256',['mcp','list'])):
        raw=_probe(exe,args,home,env,deadline,cancel)
        if key=='models_sha256' and not re.search(
                rb'(?<![A-Za-z0-9_-])'+MODEL.encode()+rb'(?![A-Za-z0-9_-])',raw):
            raise ValueError('AGY_MODEL_UNAVAILABLE')
        outputs[key]=hashlib.sha256(raw).hexdigest()
    from nexus_antigravity_quota import parse_usage
    quota=parse_usage(_probe(exe,['usage','--json'],home,env,deadline,cancel),
                      observed_at=time.time())
    return outputs,quota


def _stamp(path):
    s=path.lstat()
    return (s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns,s.st_mode,
            getattr(s,'st_file_attributes',0))


def _settings_stamps(marks):
    return {p:_stamp(p) if mark is not None else None for p,mark in marks.items()}


def _unchanged(path,stamp):
    try:
        return _stamp(path)==stamp
    except FileNotFoundError:
        return stamp is None


def load_native_binding(job,spec,cancel):
    """Actual admission; config belongs to the existing trusted Windows host.

    Preflight (no attempt_id) checks local authority only; controller already
    owns fresh quota telemetry. The claimed dispatch rechecks account, model,
    reviewed plugin inventory and actual included balance in the same env.
    """
    from nexus_antigravity_host import NativeAuthority
    from nexus_opencode_project import HEX, _valid_branch
    from nexus_opencode_workspace import valid_source_branch
    import subprocess
    if not is_windows() or cancel.is_set():
        return None
    try:
        home=_path(Path.home(),directory=True)
        env=native_environment(os.environ,home)
        exe=native_cli(os.environ)
        marks=profile_settings(home)
        cfg=_path(os.environ.get(CONFIG_ENV,''),directory=False)
        cfg_hash=_sha(cfg)
        raw=_json(cfg)
        if _sha(cfg)!=cfg_hash:
            raise ValueError('AGY_CONFIG_CHANGED')
        if (raw.get('repo')!=REPO or raw.get('standing_project_authority') is not True
                or raw.get('policy_mode')!='STANDING_LOCAL_V1'
                or raw.get('project_export_authorized') is not True
                or raw.get('free_only') is not True or raw.get('native_trust')!=TRUST
                or raw.get('account_mode')!=ACCOUNT or raw.get('useG1Credits') is not False
                or raw.get('model')!=MODEL or raw.get('effort')!='low'
                or raw.get('allow_git_delivery',False) is not False
                or _path(raw['profile'],directory=True)!=home
                or any(not isinstance(raw.get(k),str) or not re.fullmatch(r'[0-9a-f]{64}',raw[k])
                       for k in FINGERPRINTS)):
            raise ValueError('AGY_STANDING_AUTHORITY_DENIED')
        expiry=raw.get('authority_expires')
        if (type(expiry) not in (int,float) or not math.isfinite(expiry)
                or type(job.get('deadline')) not in (int,float) or not math.isfinite(job['deadline'])):
            raise ValueError('AGY_AUTHORITY_EXPIRY')
        deadline=min(expiry,job['deadline'])
        if deadline<=time.time():
            raise ValueError('AGY_AUTHORITY_EXPIRED')
        refs=raw.get('source_refs')
        prefixes=raw.get('work_branch_prefixes')
        if (job.get('scope')!='LOCAL_AND_GIT' or job.get('executor')!='ANTIGRAVITY'
                or job.get('mode')!='ENGINEERING' or job.get('model') not in ('default','',None,MODEL)
                or spec.get('delivery')!='LOCAL' or spec.get('refresh_source')
                or not HEX.fullmatch(spec.get('source_commit','')) or not spec.get('tests')
                or not valid_source_branch(spec.get('source_ref')) or not _valid_branch(spec.get('work_branch',''))
                or not isinstance(refs,list) or ('*' not in refs and spec['source_ref'] not in refs)
                or not isinstance(prefixes,list) or not any(isinstance(p,str)
                    and p.startswith('candidate/') and p.endswith('/')
                    and spec['work_branch'].startswith(p) for p in prefixes)):
            raise ValueError('AGY_MANDATE_SCOPE')
        mirror,work,root=(_path(raw[k],directory=True) for k in ('mirror','workspace_root','evidence_root'))
        if root!=canonical_evidence_root(os.environ,home):
            raise ValueError('AGY_EVIDENCE_ROOT_MISMATCH')
        roots=(mirror,work,root)
        if any(_overlap(a,b) for i,a in enumerate(roots) for b in roots[i+1:]):
            raise ValueError('AGY_ROOT_OVERLAP')
        git=_path(raw['git_exe'],directory=False)
        if (is_windows() and git.name.lower()!='git.exe') or _sha(git)!=raw.get('git_sha256'):
            raise ValueError('AGY_GIT_IDENTITY')
        runtime=Path(__file__).resolve().parent
        for p in (cfg,exe,git,home,runtime):
            if any(p.is_relative_to(r) for r in roots):
                raise ValueError('AGY_TRUSTED_PATH_SCOPE')
        if any(_overlap(runtime,r) for r in roots):
            raise ValueError('AGY_RUNTIME_OVERLAP')
        if any(any(Path(p).is_relative_to(r) for r in roots)
               for p in env['PATH'].split(os.pathsep)):
            raise ValueError('AGY_WORKSPACE_PATH_INJECTION')
        stops=tuple(_stop_path(raw[k],roots) for k in ('stop_file','pause_file'))
        stamps={p:_stamp(p) for p in (cfg,exe,git)}
        stamps.update(_settings_stamps(marks))
        def ready():
            try:
                return (not cancel.is_set() and time.time()<deadline
                        and not any(p.exists() or p.is_symlink() for p in stops)
                        and all(_unchanged(p,s) for p,s in stamps.items())
                        and canonical_evidence_root(os.environ,home)==root)
            except (OSError,ValueError,TypeError):
                return False
        class Fence:
            def is_set(self):
                return not ready()
        fence=Fence()
        exe_expected_pin=expected_exe_sha256(os.environ.get('NEXUS_AGY_QUOTA_VERSION'))
        def verify():
            try:
                if not ready() or _sha(cfg)!=cfg_hash or not exe_expected_pin or _sha(exe)!=exe_expected_pin or _sha(git)!=raw['git_sha256']:
                    return False
                if profile_settings(home)!=marks:
                    return False
                observed,quota=review_metadata(exe,home,env,deadline,fence)
                return (ready() and all(observed.get(k)==raw[k] for k in FINGERPRINTS)
                        and balances(quota)[FAMILY]=='POSITIVE_BALANCE')
            except (OSError,ValueError,TypeError,KeyError,RuntimeError):
                return False
        def launch_check():
            # Recheck the account and selected model/quota after baseline
            # tests; they may take minutes. No provider inference is performed.
            return verify()
        if not ready() or (job.get('attempt_id') and not verify()):
            return None

        # Preserve the standing project/history clearance. Native OAuth has no
        # Gemini API key to hand to the WSL policy. Reuse its signature/name
        # rules and bounds without changing OpenCode or forwarding credentials.
        from nexus_opencode_policy import SECRET,BAD_NAME,MAX_HISTORY
        from nexus_redaction import redact_secrets
        def allowed(data):
            try:
                b=data.encode('utf-8') if isinstance(data,str) else data
                return (isinstance(b,bytes) and len(b)<=2_500_000
                        and not SECRET.search(b) and redact_secrets(b.decode('utf-8'))==b.decode('utf-8'))
            except (ValueError,TypeError,UnicodeError):
                return False
        def clearance(clone,base):
            try:
                if (not ready() or base!=spec['source_commit'] or Path(clone).parent!=work
                        or not re.fullmatch(r'[0-9a-f]{64}',Path(clone).name)):
                    return False
                def run(*args):
                    if not ready():
                        raise ValueError('AGY_AUTHORITY_REVOKED')
                    return subprocess.check_output([str(git),'-c','core.hooksPath='+os.devnull,*args],
                        cwd=clone,env=env,stderr=subprocess.DEVNULL,
                        timeout=max(.1,min(25,deadline-time.time())))
                if (run('rev-parse','HEAD').decode().strip()!=base or
                        run('branch','--show-current').decode().strip()!=spec['work_branch']):
                    return False
                names=run('log','--all','--format=','--name-only','-z')
                if len(names)>MAX_HISTORY or any(BAD_NAME.search(n.decode('utf-8','replace').strip('\n'))
                                                  for n in names.split(b'\0')):
                    return False
                listing=run('cat-file','--batch-all-objects','--batch-check')
                total=0
                for line in listing.splitlines():
                    oid,kind,size=line.split()
                    if kind not in (b'blob',b'tree',b'commit',b'tag'):
                        return False
                    total+=int(size)+128
                    if total>MAX_HISTORY:
                        return False
                contents=run('cat-file','--batch-all-objects','--batch')
                return ready() and len(contents)<=MAX_HISTORY and not SECRET.search(contents)
            except (OSError,ValueError,TypeError,subprocess.SubprocessError):
                return False
        return NativeAuthority(mirror,work,exe,git,MODEL,'low',FAMILY,env,env,
                               deadline,ready,clearance,allowed,launch_check,TRUST)
    except (OSError,ValueError,TypeError,KeyError,RuntimeError,OverflowError):
        return None


def native_review():
    """Operator-only, bounded read-only metadata. Hashes, no account text."""
    import threading
    try:
        if not is_windows():
            raise ValueError('AGY_NATIVE_WINDOWS_REQUIRED')
        home=_path(Path.home(),directory=True)
        env=native_environment(os.environ,home)
        exe=native_cli(os.environ)
        profile_settings(home)
        hashes,quota=review_metadata(exe,home,env,time.time()+90,threading.Event())
        return dict(hashes,model=MODEL,quota=balances(quota)[FAMILY],
                    account='SIGNED_IN_STATUS_ONLY_OPERATOR_REVIEW_REQUIRED',
                    trust=TRUST,admission='REVIEW_NOT_EXECUTION_AUTHORITY')
    except (OSError,ValueError,TypeError,RuntimeError) as exc:
        code=str(exc)
        return dict(admission='BLOCKED',reason=code if re.fullmatch(r'AGY_[A-Z0-9_]{1,100}',code)
                    else 'AGY_READ_ONLY_REVIEW_FAILED')


if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser(description='Read-only AGY facts; use --review-native for M168')
    parser.add_argument('--read-only-quota',action='store_true')
    parser.add_argument('--review-native',action='store_true')
    args=parser.parse_args()
    facts=native_review() if args.review_native else inspect_native(read_only_quota=args.read_only_quota)
    print(json.dumps(facts,sort_keys=True,indent=2))
