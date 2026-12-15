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

from nexus_opencode_host import (default_config, _private_file, _digest, _host_config,
                                 _source_pin, mandate, HostBlocked, REPO, readiness)
from aml.provider_budget import PROBE_NAMES


def configure(args):
    target = Path(args.config).expanduser().absolute()
    root = Path(args.data_root).expanduser().resolve()
    cli = _private_file(Path(args.cli or shutil.which('opencode') or '/nonexistent').absolute())
    policy = _private_file(Path(args.policy).absolute())
    if _digest(cli) != args.cli_sha256 or _digest(policy) != args.policy_sha256:
        raise HostBlocked('HOST_CLI_OR_POLICY_INTEGRITY')
    if not os.access(cli,os.X_OK) or not os.access(policy,os.X_OK):
        raise HostBlocked('HOST_CLI_OR_POLICY_NOT_EXECUTABLE')
    if not math.isfinite(args.authority_expires) or args.authority_expires <= time.time():
        raise HostBlocked('PROJECT_AUTHORITY_EXPIRED')
    version = subprocess.check_output([str(cli),'--version'],env={'PATH':os.defpath},
                                      cwd=policy.parent,stderr=subprocess.DEVNULL,timeout=5).decode().strip()
    if not version or len(version)>256:
        raise HostBlocked('OPENCODE_VERSION_INVALID')
    mirror = Path(args.mirror or root/'opencode-mirror.git').expanduser().resolve()
    workspace = root/'opencode-workspaces'
    evidence = root/'opencode-evidence'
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
             policy_program=str(policy),policy_sha256=args.policy_sha256,
             provider_observation=str(Path(args.observation).expanduser().absolute()),
             stop_file=str(root/'STOP'),pause_file=str(root/'PAUSE'),model=args.model,
             max_calls=args.max_calls,authority_expires=args.authority_expires,
             source_refs=['*'],work_branch_prefixes=['candidate/'])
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
    for field in ('cli','policy_program','provider_observation','gemini_key_file','read_askpass','write_askpass','budget_db','stop_file','pause_file'):
        if field in raw and any(Path(raw[field]).resolve().is_relative_to(p) for p in roots):
            raise HostBlocked('HOST_TRUST_BOUNDARY')
    if any(target.resolve().is_relative_to(p) for p in roots):
        raise HostBlocked('HOST_TRUST_BOUNDARY')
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
        conf,cancel,_=_host_config(config,spec,job,threading.Event())
        reason=readiness(conf,conf.provider_state())
        if reason:
            raise HostBlocked(reason)
        try:
            pin=_source_pin(conf,spec,cancel)
        except HostBlocked:
            if spec['refresh_source']:
                raise HostBlocked('SOURCE_REFRESH_REQUIRED') from None
            raise
        return {'status':'OFFLINE_PREFLIGHT_PASS','source_commit':pin,'delivery':spec['delivery'],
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
    setup.add_argument('--data-root',default=os.environ.get('NEXUS_USER_DATA_DIR',str(Path.home()/'NEXUS')))
    for field in ('policy','policy-sha256','cli-sha256','observation'):
        setup.add_argument('--'+field,required=True)
    for field in ('cli','mirror','budget-db','gemini-key-file','read-askpass','write-askpass'):
        setup.add_argument('--'+field)
    setup.add_argument('--init-mirror',action='store_true')
    setup.add_argument('--allow-create-branch',action='store_true')
    setup.add_argument('--authority-expires',required=True,type=float)
    setup.add_argument('--model',required=True,choices=PROBE_NAMES)
    setup.add_argument('--max-calls',type=int,choices=range(1,41),default=20)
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
    return 2 if result['status']=='BLOCKED' else 0


if __name__=='__main__':
    raise SystemExit(main())
