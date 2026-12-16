#!/usr/bin/env python3
"""Full RC3 offline qualification from one pinned Git checkout (Linux/WSL).

Test tooling only. No installation, live inference, production browser or Git push.
"""
import argparse
import json
import os
from pathlib import Path
import platform
import re
import shutil
import signal
import subprocess
import sys
import tarfile
import tempfile
import time

PYTHON_SUITES = (
    'test_f12_rc3_m146_authority',
    'test_f12_rc3_m148_directive_core',
    'test_f12_rc3_m148_directive_integration',
    'test_f12_rc3_m150_recovery_core',
    'test_m151_executor_integration',
    'test_f12_rc3_m152_integrated_core',
    'test_f12_rc3_m154_host_core',
    'test_f12_rc3_continuity',
    'test_f12_rc3_fallback_order',
    'test_f12_rc3_m133',
    'test_f12_rc3_phase2',
    'test_f12_rc3_opencode_quota',
    'test_m147_project_adapter',
    'test_m147_provider_workspace',
    'test_m147_namespace',
    'test_m149_engineering',
    'test_m149_runtime',
    'test_m151_host',
    'test_m153_host',
    'test_m153_pilot',
    'test_m155_host',
    'test_m159_ledger',
    'test_m162_bootstrap',
    'test_m163_provider_http',
    'test_recovery_0911',
    'test_artifact_transfer_reliability',
    'test_report_reconciliation',
    'test_coordinator_decision_update',
    'test_cco_local_recovery',
    'test_dialogue',
    'test_self_heal',
    'test_adaptive_0912',
    'test_chat_rotation',
    'test_rotation_ui',
)
NODE_SUITES = (
    'test_recovery_0911_browser.cjs',
    'test_artifact_bridge.cjs',
    'test_f12_rc3_m150_recovery_browser.cjs',
    'test_coordinator_decision_browser.cjs',
    'test_dom_0922_browser.cjs',
    'test_rotation_tabs.cjs',
    'test_rotation_manual_guard.cjs',
    'test_chat_rotation.cjs',
    'test_adaptive_0912_browser.cjs',
    'test_r3_browser_bridge.cjs',
)


def command(args, cwd=None, timeout=30):
    return subprocess.check_output(args,cwd=cwd,timeout=timeout,text=True).strip()


def write_summary(out, summary):
    (out/'summary.json').write_text(json.dumps(summary,indent=2,ensure_ascii=False)+'\n',encoding='utf-8')


def run_group(name, argv, cwd, out, timeout, kind):
    log=out/(name+'.log')
    started=time.monotonic()
    record={'suite':name,'command':argv,'log':str(log),'exit':None}
    proc=None
    try:
        with log.open('wb') as stream:
            proc=subprocess.Popen(argv,cwd=cwd,stdout=stream,stderr=subprocess.STDOUT,start_new_session=True)
            try:
                record['exit']=proc.wait(timeout=timeout)
            except subprocess.TimeoutExpired:
                record['timeout']=True
    except OSError as exc:
        record['launch_error']=type(exc).__name__+': '+str(exc)
    finally:
        if proc is not None:
            # Remove any remaining descendants in this test's process group.
            try:
                os.killpg(proc.pid,signal.SIGKILL)
            except ProcessLookupError:
                pass
            proc.wait(timeout=10)
        record['seconds']=round(time.monotonic()-started,3)
    body=log.read_text(encoding='utf-8',errors='replace') if log.exists() else ''
    if kind=='python':
        counts=re.findall(r'^Ran (\d+) tests? in ',body,re.M)
        record['tests']=int(counts[-1]) if counts else 0
        record['skipped']=sum(int(n) for n in re.findall(r'(?m)^(?:OK|FAILED) \([^\n]*?skipped=(\d+)',body))
        record['expected_failures']=sum(int(n) for n in re.findall(r'(?m)^(?:OK|FAILED) \([^\n]*?expected failures=(\d+)',body))
        complete=bool(re.search(r'^OK(?:\s*\([^\n]*\))?$',body,re.M))
    else:
        for label in ('tests','pass','fail','cancelled','skipped','todo'):
            counts=re.findall(r'^# '+label+r' (\d+)\s*$',body,re.M)
            record[label]=int(counts[-1]) if counts else None
        complete=record['pass']==record['tests'] and all(record[k]==0 for k in ('fail','cancelled','skipped','todo'))
    record['status']='PASS' if (record['exit']==0 and record['tests'] and complete
        and not record['skipped'] and not record.get('expected_failures')
        and not record.get('timeout')) else 'FAIL'
    print(f"{record['status']} {name}: exit={record['exit']} tests={record['tests']} log={log}",flush=True)
    return record


def worker(args, out, summary):
    # Fail closed if the namespace has any interface other than its own loopback.
    links=json.loads(command(['ip','-j','link','show']))
    if {link['ifname'] for link in links}!={'lo'}:
        raise RuntimeError('Offline network namespace not isolated')
    subprocess.run(['ip','link','set','lo','up'],check=True,timeout=10)
    nexus=Path(__file__).resolve().parent
    missing=[name+'.py' for name in PYTHON_SUITES if not (nexus/(name+'.py')).is_file()]
    missing += [name for name in NODE_SUITES if not (nexus/name).is_file()]
    if missing:
        summary.update(status='BLOCKED',missing=missing)
        write_summary(out,summary)
        return 2
    summary.update(status='RUNNING',python=sys.version,node=command(['node','--version']),
                   platform=platform.platform(),network='isolated loopback only',groups=[])
    write_summary(out,summary)
    for name in PYTHON_SUITES:
        summary['groups'].append(run_group(name,[sys.executable,'-B','-X','utf8','-m','unittest','-v',name],
                                           nexus,out,args.timeout,'python'))
        write_summary(out,summary)
    for name in NODE_SUITES:
        summary['groups'].append(run_group(name,['node','--test',name],nexus,out,args.timeout,'node'))
        write_summary(out,summary)
    passed=all(g['status']=='PASS' for g in summary['groups'])
    summary.update(status='PASS' if passed else 'FAIL',
                   test_count=sum(g['tests'] or 0 for g in summary['groups']),
                   groups_passed=sum(g['status']=='PASS' for g in summary['groups']))
    write_summary(out,summary)
    return 0 if passed else 1


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--expect',required=True,help='Exact 40-character candidate commit SHA')
    parser.add_argument('--output',help='New directory for evidence; default: retained temp directory')
    parser.add_argument('--timeout',type=int,default=240,help='Timeout per suite in seconds (30..600)')
    parser.add_argument('--worker',action='store_true',help=argparse.SUPPRESS)
    args=parser.parse_args()
    if not re.fullmatch(r'[0-9a-f]{40}',args.expect) or not 30<=args.timeout<=600:
        parser.error('Invalid SHA or timeout')
    if args.worker:
        out=Path(args.output).resolve(strict=True)
        summary=json.loads((out/'summary.json').read_text(encoding='utf-8'))
    else:
        out=Path(args.output).resolve() if args.output else Path(tempfile.mkdtemp(prefix='nexus-rc3-evidence-'))
        if args.output:
            out.mkdir(parents=True,exist_ok=False)
        summary={'commit':args.expect,'status':'NOT_RUN','groups':[]}
        write_summary(out,summary)
        print('Evidence:',out,flush=True)
    try:
        if args.worker:
            return worker(args,out,summary)
        if sys.platform!='linux' or sys.version_info<(3,12):
            raise RuntimeError('Use Linux/WSL with preinstalled Python >=3.12')
        for exe in ('git','node','unshare','ip'):
            if not shutil.which(exe):
                raise RuntimeError('Required executable missing: '+exe)
        root=Path(command(['git','rev-parse','--show-toplevel'],cwd=Path(__file__).resolve().parent))
        head=command(['git','rev-parse','HEAD'],cwd=root)
        if head!=args.expect:
            raise RuntimeError('Checkout HEAD does not equal --expect: '+head)
        summary['tree']=command(['git','rev-parse','HEAD^{tree}'],cwd=root)
        write_summary(out,summary)
        # Reconstruct the tracked commit, not a dirty tree, local state or
        # installed profile. No remote, Git credentials or production config.
        with tempfile.TemporaryDirectory(prefix='nexus-rc3-checkout-') as tmp:
            work=Path(tmp)
            archive=work/'source.tar'
            subprocess.run(['git','archive','--format=tar','-o',str(archive),head],
                           cwd=root,check=True,timeout=120)
            snapshot=work/'snapshot'
            snapshot.mkdir()
            with tarfile.open(archive) as tf:
                tf.extractall(snapshot,filter='data')
            archive.unlink()
            entry=snapshot/'nexus'/'qualify_rc3.py'
            if not entry.is_file():
                raise RuntimeError('Qualification entrypoint absent from pinned commit')
            home=work/'home'; home.mkdir()
            temp=work/'tmp'; temp.mkdir()
            env={
                'PATH':os.environ.get('PATH',os.defpath),'HOME':str(home),'USER':'fixture','LOGNAME':'fixture',
                'XDG_CONFIG_HOME':str(home/'config'),'XDG_DATA_HOME':str(home/'data'),
                'XDG_CACHE_HOME':str(home/'cache'),'XDG_STATE_HOME':str(home/'state'),
                'TMPDIR':str(temp),'LANG':'C.UTF-8','LC_ALL':'C.UTF-8',
                'PYTHONUTF8':'1','PYTHONDONTWRITEBYTECODE':'1','PYTHONNOUSERSITE':'1',
                'QT_QPA_PLATFORM':'offscreen','GIT_CONFIG_NOSYSTEM':'1',
                'GIT_CONFIG_GLOBAL':'/dev/null','GIT_ALLOW_PROTOCOL':'file','GIT_TERMINAL_PROMPT':'0',
            }
            argv=['unshare','--user','--map-root-user','--net','--pid','--fork','--kill-child','--mount-proc',
                sys.executable,'-B',str(entry),'--worker','--expect',head,'--output',str(out),
                '--timeout',str(args.timeout)]
            with (out/'launcher.log').open('wb') as log:
                proc=subprocess.Popen(argv,cwd=snapshot,env=env,stdout=log,stderr=subprocess.STDOUT,start_new_session=True)
                try:
                    code=proc.wait(timeout=(len(PYTHON_SUITES)+len(NODE_SUITES))*(args.timeout+15)+120)
                except subprocess.TimeoutExpired:
                    os.killpg(proc.pid,signal.SIGKILL)
                    proc.wait(timeout=10)
                    raise RuntimeError('Qualification total timeout')
                except KeyboardInterrupt:
                    os.killpg(proc.pid,signal.SIGKILL)
                    proc.wait(timeout=10)
                    raise
            summary=json.loads((out/'summary.json').read_text(encoding='utf-8'))
            summary['launcher_exit']=code
            if summary.get('status') not in ('PASS','FAIL','BLOCKED'):
                summary.update(status='BLOCKED',reason='Worker did not complete; see launcher.log')
            write_summary(out,summary)
            print('Qualification:',summary['status'],'—',out/'summary.json')
            return 0 if code==0 and summary['status']=='PASS' else (code if code>0 else 2)
    except (OSError,ValueError,RuntimeError,subprocess.SubprocessError,KeyboardInterrupt) as exc:
        summary.update(status='BLOCKED',reason=type(exc).__name__+': '+str(exc))
        write_summary(out,summary)
        print('BLOCKED:',summary['reason'],'—',out/'summary.json',file=sys.stderr)
        return 2


if __name__=='__main__':
    raise SystemExit(main())
