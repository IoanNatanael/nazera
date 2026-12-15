"""One-time native/WSL host setup and offline preflight; never invokes inference."""
import argparse
import json
import math
import os
from pathlib import Path
import shutil
import subprocess
import threading
import time

from nexus_opencode_host import (default_config, _private_file, _json_file, _digest, _host_config,
                                 _source_pin, mandate, HostBlocked, REPO, readiness)
from aml.provider_budget import PROBE_NAMES


def configure(args):
    target = Path(args.config).expanduser().absolute()
    old = None
    if getattr(args,'reuse_config',None):
        _,old = _json_file(Path(args.reuse_config).expanduser().absolute())
        if old.get('repo')!=REPO or old.get('standing_project_authority') is not True:
            raise HostBlocked('REUSE_CONFIG_SCOPE_MISMATCH')
        for field in ('cli','cli_sha256','mirror','budget_db','gemini_key_file','read_askpass','model','authority_expires','max_calls'):
            if getattr(args,field,None) is None and old.get(field) is not None:
                setattr(args,field,old[field])
    root = Path(args.data_root or (Path(old['workspace_root']).parent if old else os.environ.get('NEXUS_USER_DATA_DIR',str(Path.home()/'NEXUS')))).expanduser().resolve()
    if args.max_calls is None:
        args.max_calls=20
    if args.model not in PROBE_NAMES or args.cli_sha256 is None or args.authority_expires is None:
        raise HostBlocked('HOST_CONFIG_REQUIRED_FIELDS')
    cli = _private_file(Path(args.cli or shutil.which('opencode') or '/nonexistent').absolute())
    builtin = not args.policy
    policy = _private_file(Path(args.policy).absolute() if args.policy else Path(__file__).with_name('nexus_opencode_policy.py').resolve())
    if builtin and getattr(args,'approve_project_export',False) is not True:
        raise HostBlocked('PROJECT_EXPORT_AUTHORITY_REQUIRED')
    if _digest(cli) != args.cli_sha256 or _digest(policy) != args.policy_sha256:
        raise HostBlocked('HOST_CLI_OR_POLICY_INTEGRITY')
    if not os.access(cli,os.X_OK) or (not builtin and not os.access(policy,os.X_OK)):
        raise HostBlocked('HOST_CLI_OR_POLICY_NOT_EXECUTABLE')
    if not math.isfinite(args.authority_expires) or args.authority_expires <= time.time():
        raise HostBlocked('PROJECT_AUTHORITY_EXPIRED')
    version = subprocess.check_output([str(cli),'--version'],env={'PATH':os.defpath},
                                      cwd=policy.parent,stderr=subprocess.DEVNULL,timeout=5).decode().strip()
    if not version or len(version)>256:
        raise HostBlocked('OPENCODE_VERSION_INVALID')
    mirror = Path(args.mirror or root/'opencode-mirror.git').expanduser().resolve()
    workspace = Path(old['workspace_root']).resolve() if old else root/'opencode-workspaces'
    evidence = Path(old['evidence_root']).resolve() if old else root/'opencode-evidence'
    # Never overwrite existing settings or a checkout. An empty mirror can be
    # populated later by the existing fixed-remote exact-ref refresh broker.
    if target.exists() or target.is_symlink():
        raise HostBlocked('CONFIG_ALREADY_EXISTS')
    for path in (root,workspace,evidence,target.parent):
        path.mkdir(mode=0o700,parents=True,exist_ok=True)
    if args.init_mirror and not mirror.exists():
        subprocess.run(['git','init','--bare',str(mirror)],check=True,
                       env={'PATH':os.defpath,'GIT_CONFIG_NOSYSTEM':'1','GIT_CONFIG_GLOBAL':os.devnull},
                       stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=10)
    if not mirror.is_dir():
        raise HostBlocked('HOST_MIRROR_MISSING')
    raw=dict(repo=REPO,standing_project_authority=True,free_only=True,mirror=str(mirror),
             workspace_root=str(workspace),evidence_root=str(evidence),
             budget_db=str(Path(args.budget_db).expanduser().resolve() if args.budget_db else root/'aml-data'/'provider_probe_budget.sqlite3'),
             cli=str(cli),cli_sha256=args.cli_sha256,cli_version=version,
             policy_sha256=args.policy_sha256,
             stop_file=str(root/'STOP'),pause_file=str(root/'PAUSE'),model=args.model,
             max_calls=args.max_calls,authority_expires=args.authority_expires,
             source_refs=old.get('source_refs',['*']) if old else ['*'],
             work_branch_prefixes=old.get('work_branch_prefixes',['candidate/']) if old else ['candidate/'])
    if old:
        raw.update(stop_file=old['stop_file'],pause_file=old['pause_file'])
    if builtin:
        raw.update(policy_mode='STANDING_LOCAL_V1',project_export_authorized=True)
        if args.write_askpass:
            raise HostBlocked('GIT_DELIVERY_REQUIRES_SCOPED_BROKER')
    else:
        raw['policy_program']=str(policy)
    if args.observation:
        raw['provider_observation']=str(Path(args.observation).expanduser().absolute())
    else:
        import re
        project=getattr(args,'project_number',None)
        if (not isinstance(project,str) or not re.fullmatch(r'[0-9]{6,20}',project)
                or getattr(args,'confirm_dedicated_unbilled_project',False) is not True):
            raise HostBlocked('DEDICATED_NONBILLABLE_PROJECT_REQUIRED')
        gcloud=_private_file(Path(getattr(args,'gcloud',None) or shutil.which('gcloud') or '/nonexistent').resolve())
        account=_private_file(Path(__file__).with_name('nexus_opencode_account.py').resolve())
        if (_digest(gcloud)!=getattr(args,'gcloud_sha256',None) or
                _digest(account)!=getattr(args,'account_sha256',None) or not os.access(gcloud,os.X_OK)):
            raise HostBlocked('ACCOUNT_METADATA_INTEGRITY')
        raw.update(provider_mode='ACCOUNT_METADATA_V1',google_project_number=project,
                   gcloud=str(gcloud),gcloud_sha256=args.gcloud_sha256,account_sha256=args.account_sha256,
                   billing_lock_confirmed=True,metadata_authorized=getattr(args,'metadata_authorized',False) is True)
    for field in ('gemini_key_file','read_askpass','write_askpass'):
        value=getattr(args,field)
        if value:
            raw[field]=str(_private_file(Path(value).expanduser().absolute()))
    raw['allow_refresh']=bool(args.read_askpass)
    raw['allow_git_delivery']=bool(args.write_askpass)
    raw['allow_create_branch']=bool(args.write_askpass and args.allow_create_branch)
    roots=(mirror,workspace,evidence)
    if any(a.is_relative_to(b) or b.is_relative_to(a) for i,a in enumerate(roots) for b in roots[i+1:]):
        raise HostBlocked('HOST_PROJECT_PATHS_OVERLAP')
    for field in ('cli','policy_program','provider_observation','gcloud','gemini_key_file','read_askpass','write_askpass','budget_db','stop_file','pause_file'):
        if field in raw and any(Path(raw[field]).resolve().is_relative_to(p) for p in roots):
            raise HostBlocked('HOST_TRUST_BOUNDARY')
    if any(target.resolve().is_relative_to(p) or policy.is_relative_to(p) or (not args.observation and account.is_relative_to(p)) for p in roots):
        raise HostBlocked('HOST_TRUST_BOUNDARY')
    token_file=getattr(args,'github_read_token_file',None)
    if token_file:
        if raw.get('read_askpass'):
            raise HostBlocked('CHOOSE_ONE_READ_CREDENTIAL_SOURCE')
        token_path=_private_file(Path(token_file).expanduser().absolute())
        if token_path.stat().st_mode & 0o077 or any(token_path.is_relative_to(p) for p in roots):
            raise HostBlocked('HOST_CREDENTIAL_SCOPE')
        helper=target.with_name(target.name+'.read-askpass')
        if helper.exists() or helper.is_symlink():
            raise HostBlocked('READ_ASKPASS_ALREADY_EXISTS')
        script = "#!/usr/bin/python3 -I\n" + r"""import os, stat, sys
from pathlib import Path
p=Path(TOKEN_PATH)
if len(sys.argv)!=2:
    raise SystemExit(1)
prompt=sys.argv[1].strip()
if prompt=="Username for 'https://github.com':":
    print('x-access-token')
elif prompt=="Password for 'https://x-access-token@github.com':":
    info=p.lstat()
    if not stat.S_ISREG(info.st_mode) or info.st_mode & 0o077 or info.st_uid!=os.getuid() or info.st_size>4096:
        raise SystemExit(1)
    token=p.read_text(encoding='utf-8').strip()
    if not token or any(c in token for c in '\r\n'):
        raise SystemExit(1)
    print(token)
else:
    raise SystemExit(1)
""".replace('TOKEN_PATH',repr(str(token_path)))
        fd=os.open(helper,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o700)
        with os.fdopen(fd,'w',encoding='utf-8') as f:
            f.write(script); f.flush(); os.fsync(f.fileno())
        raw.update(read_askpass=str(helper),allow_refresh=True)
    fd=os.open(target,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    with os.fdopen(fd,'w',encoding='utf-8') as f:
        json.dump(raw,f,indent=2); f.write('\n'); f.flush(); os.fsync(f.fileno())
    return {'status':'CONFIG_CREATED_NOT_QUALIFIED','config':str(target),
            'wsl_entry':str(Path(__file__).with_name('nexus_opencode_host.py').resolve()),
            'provider_called':False,'git_network_called':False}


def check(config, job):
    try:
        if not Path(config).is_file():
            raise HostBlocked('PROJECT_HOST_CONFIG_MISSING')
        spec=mandate(dict(id=job['mission_id'],scope=job['scope'],prompt=job['prompt']))
        conf,cancel,_=_host_config(config,spec,job,threading.Event(),offline=True)
        reason=readiness(conf,conf.provider_state())
        if reason and reason!='ACCOUNT_METADATA_NOT_RUN_OFFLINE':
            raise HostBlocked(reason)
        try:
            pin=_source_pin(conf,spec,cancel)
        except HostBlocked:
            if spec['refresh_source']:
                raise HostBlocked('SOURCE_REFRESH_REQUIRED') from None
            raise
        return {'status':'OFFLINE_PREFLIGHT_PARTIAL' if reason else 'OFFLINE_PREFLIGHT_PASS',
                'reason':reason,'source_commit':pin,'delivery':spec['delivery'],
                'provider_called':False,'namespace_qualified':False}
    except HostBlocked as exc:
        return {'status':'BLOCKED','reason':exc.code,'provider_called':False}
    except (OSError,ValueError,TypeError,KeyError,subprocess.SubprocessError):
        return {'status':'BLOCKED','reason':'HOST_CONFIG_OR_SOURCE_UNAVAILABLE','provider_called':False}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--config',default=default_config())
    sub=p.add_subparsers(dest='action',required=True)
    setup=sub.add_parser('configure')
    setup.add_argument('--data-root')
    setup.add_argument('--reuse-config',help='Read an existing M153 config; write a separate new config, preserve journal and budget paths')
    setup.add_argument('--policy-sha256',required=True)
    setup.add_argument('--cli-sha256')
    for field in ('policy','observation','project-number','gcloud','gcloud-sha256','account-sha256'):
        setup.add_argument('--'+field)
    setup.add_argument('--approve-project-export',action='store_true')
    setup.add_argument('--confirm-dedicated-unbilled-project',action='store_true')
    setup.add_argument('--metadata-authorized',action='store_true',help='Only after explicit approval of live read-only account metadata checks')
    for field in ('cli','mirror','budget-db','gemini-key-file','read-askpass','write-askpass'):
        setup.add_argument('--'+field)
    setup.add_argument('--github-read-token-file',help='Existing private file with a NAZERA-only contents-read token; generates fixed-host askpass')
    setup.add_argument('--init-mirror',action='store_true')
    setup.add_argument('--allow-create-branch',action='store_true')
    setup.add_argument('--authority-expires',type=float)
    setup.add_argument('--model',choices=PROBE_NAMES)
    setup.add_argument('--max-calls',type=int,choices=range(1,41))
    verify=sub.add_parser('check')
    verify.add_argument('job',type=Path)
    args=p.parse_args()
    try:
        result=configure(args) if args.action=='configure' else check(args.config,json.loads(args.job.read_text(encoding='utf-8')))
    except HostBlocked as exc:
        result={'status':'BLOCKED','reason':exc.code}
    except (OSError,ValueError,TypeError,KeyError,subprocess.SubprocessError):
        result={'status':'BLOCKED','reason':'HOST_SETUP_UNAVAILABLE'}
    print(json.dumps(result,indent=2))
    return 2 if result['status'] in ('BLOCKED','OFFLINE_PREFLIGHT_PARTIAL') else 0


if __name__=='__main__':
    raise SystemExit(main())
