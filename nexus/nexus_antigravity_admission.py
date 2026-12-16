"""M166 read-only native admission evidence, not a permission grant.

The existing M164 launcher and its test children use the host's token.
A Windows build, quota, account login or JSON setting cannot change that.
"""
import hashlib
import json
import math
import os
from pathlib import Path
import re
import stat
import time

from nexus_antigravity_quota import VERSION, Observation, balances, read_usage, unique_object, reject_constant

MODEL = 'gemini-4-hydrogen-low'
FAMILY = 'gemini'
PILOT_EXE_SHA256 = '398ebccb80f95b5f181b8217efaa871d32ef98b4675b1d1188327102325e9c8b'
REPO = 'IoanNatanael/nazera'
MAX_CONFIG = 262144
PAID_ENV = ('GEMINI_API_KEY', 'GOOGLE_API_KEY', 'GOOGLE_GEMINI_BASE_URL',
            'AGY_ADC_AUTH', 'GOOGLE_APPLICATION_CREDENTIALS',
            'GOOGLE_CLOUD_QUOTA_PROJECT', 'GOOGLE_CLOUD_PROJECT',
            'GOOGLE_CLOUD_LOCATION')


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
        if env.get('NEXUS_AGY_QUOTA_VERSION')!=VERSION:
            raise ValueError('version pin')
        pin=env.get('NEXUS_AGY_QUOTA_SHA256','')
        exe=_path(env.get('NEXUS_AGY_QUOTA_EXE',''),directory=False)
        if (exe.name.lower()!='agy.exe' or pin!=PILOT_EXE_SHA256
                or _sha(exe)!=pin):
            raise ValueError('executable pin')
        note('cli_identity','HASH_MATCH')
    except (OSError,ValueError,TypeError):
        exe=None
        note('cli_identity','UNVERIFIED')

    note('paid_env','PRESENT' if any(env.get(k) for k in PAID_ENV) else 'NOT_OBSERVED')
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
    if (read_only_quota and exe is not None and checks.get('paid_env')=='NOT_OBSERVED'
            and checks.get('cli_settings') not in ('PAID_OR_ALTERNATE_ROUTE','UNVERIFIED')
            and checks.get('shared_adc')!='PRESENT'):
        # Existing quota reader, one read only, no prompt or inference.
        # Recheck executable hash after reading; do not retain raw usage output.
        obs=read_usage(exe,verified_version=VERSION)
        checks,_=inspect_config(os.environ,Path.home(),spec=spec,deadline=deadline,quota=obs)
    return checks


if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser(description='Read-only AGY admission facts; never authorizes inference')
    parser.add_argument('--read-only-quota',action='store_true')
    args=parser.parse_args()
    print(json.dumps(inspect_native(read_only_quota=args.read_only_quota),sort_keys=True,indent=2))
