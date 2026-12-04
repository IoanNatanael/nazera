"""Explicit native solver acceptance; no inference, installs, downloads or production mission writes."""
import argparse
import contextlib
import json
import tempfile
import time
from pathlib import Path

import engineering_execution as ex
import engineering_specs as es
import engineering_runtime as rt


def agent_probe(root):
    """Run one actual solver through the real journal/permission loop, with a scripted director."""
    import os
    from unittest.mock import patch
    import storage_paths
    from native_registry import registry_path
    registry=registry_path().read_bytes()
    with tempfile.TemporaryDirectory(prefix='nazera-agent-engineering-') as td:
        with patch.dict(os.environ,{'RSA_DATA':str(Path(td)/'data'),'LOCALAPPDATA':td,'GEMINI_API_KEY':''}),patch.object(storage_paths,'_session_paths',None):
            registry_path().write_bytes(registry)
            import autonomous_engine as ae
            import autonomous_tools as at
            m=ae.create('Synthetic RC verification through the autonomous executor.',engineering=True,limits={'steps':4,'local':4})
            mid=m['id']
            def decide(state):
                if state['used']['steps']==1:
                    return {'kind':'simulate','reason':'Scripted acceptance','args':{'model':'rc_charge','parameters':{}},'evidence':[]},{}
                if not state['evidence']:
                    return {'kind':'stop','reason':'No verified solver result','args':{'message':'Native probe failed.'},'evidence':[]},{}
                return {'kind':'finish','reason':'Verified template','args':{'claim':'Synthetic RC template passed its numerical checks.'},'evidence':[state['evidence'][0]['id']]},{}
            with patch.object(ae,'decide',side_effect=decide),patch.object(at,'invoke',side_effect=AssertionError('AI inference forbidden during selftest')) as invoke:
                ae.claim(mid);ae.run_loop(mid)
                saved=ae.detail(mid)
            checks={'completed':saved['status']=='completed_unreviewed','zero_inference':invoke.call_count==0,
                    'simulation_recorded':len(saved['evidence'])==1 and saved['evidence'][0].get('simulation',{}).get('status')=='verified_template',
                    'tool_reserved':saved['used']['tool']==1,'report_verified':bool(saved['report'] and ae.download(mid,saved['report']['path']))}
            report={'status':'pass' if all(checks.values()) else 'failed','checks':checks,'scripted_director_reservations':saved['used']['local'],
                    'actual_model_calls':invoke.call_count,'mission_status':saved['status']}
            (root/'agent-acceptance.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
            print('AGENT '+json.dumps(report,ensure_ascii=False),flush=True)
            return all(checks.values())


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--execute',action='store_true',help='Run real local solvers with synthetic defaults')
    parser.add_argument('--models',nargs='+',choices=list(es.MODELS),default=list(es.MODELS))
    parser.add_argument('--keep',action='store_true',help='Keep diagnostics under the active NAZERA local profile')
    parser.add_argument('--agent',action='store_true',help='Also run a real RC solver through the autonomous engine with a scripted director')
    args=parser.parse_args()
    if not args.execute:
        print(json.dumps(ex.catalog(),ensure_ascii=False,indent=2))
        print('Detection only. Use --execute for real solver probes.',flush=True)
        return 0
    import os
    if not os.environ.get('RSA_DATA'):
        parser.error('--execute requires explicit isolated RSA_DATA; never use the live profile')
    selected=list(dict.fromkeys(args.models))
    with contextlib.ExitStack() as stack:
        if args.keep:
            import storage_paths
            parent=storage_paths.user_data_root()/'engineering-diagnostics';parent.mkdir(parents=True,exist_ok=True)
            root=Path(tempfile.mkdtemp(prefix='v012-',dir=parent))
        else:
            root=Path(stack.enter_context(tempfile.TemporaryDirectory(prefix='nazera-acceptance-')))
        print('Native solver probes. No AI. Diagnostics: '+str(root),flush=True)
        records=[];start=time.monotonic()
        for model in selected:
            folder=root/model;folder.mkdir()
            print('RUN '+model,flush=True)
            try:
                import execution_authority as authority
                action=ex.validate({'model':model,'parameters':{}})
                record=authority.operator_call('simulate',action,lambda:ex.run(action,folder))
            except rt.EngineeringFailure as exc:
                path=folder/'engineering.json'
                record=json.loads(path.read_text(encoding='utf-8')) if path.is_file() else {'status':'failed','error':exc.code,'metrics':[]}
            except Exception as exc:
                record={'status':'failed','error':type(exc).__name__,'metrics':[]}
            summary={'model':model,'status':record['status'],'seconds':record.get('seconds'),
                     'metrics':[{k:m[k] for k in ('name','value','reference','unit','passed')} for m in record.get('metrics',[])]}
            if 'error' in record:summary['error']=record['error']
            if 'diagnostic' in record:summary['diagnostic']=record['diagnostic']
            records.append(summary)
            print(json.dumps(summary,ensure_ascii=False),flush=True)
            if summary['status']!='verified_template':
                for command in record.get('commands',[]):
                    if command.get('status')!='ok':
                        print('PROCESS '+json.dumps({k:command[k] for k in ('label','status','returncode','limits','scratch_last','diagnostic') if k in command},ensure_ascii=False),flush=True)
                        path=folder/'logs'/(command['label']+'.log')
                        if path.is_file():
                            import export_guard
                            print(command['label']+' log tail:\n'+export_guard.diagnostic(path.read_bytes()[-1400:].decode('utf-8','replace')),flush=True)
        passed=sum(r['status']=='verified_template' for r in records)
        report={'version':es.VERSION,'passed':passed,'total':len(records),'seconds':round(time.monotonic()-start,2),'results':records}
        (root/'acceptance.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
        print(('PASS' if passed==len(records) else 'FAIL')+f': {passed}/{len(records)} engineering template probes',flush=True)
        agent_ok=True
        if args.agent:
            if any(r['model']=='rc_charge' and r['status']=='verified_template' for r in records):
                try:agent_ok=agent_probe(root)
                except Exception as exc:
                    print('AGENT failed: '+type(exc).__name__,flush=True);agent_ok=False
            else:
                print('AGENT skipped: requires a passing rc_charge probe in this run.',flush=True);agent_ok=False
        if args.keep:print('Preserved diagnostics: '+str(root),flush=True)
        return 0 if passed==len(records) and agent_ok else 1


if __name__=='__main__':
    raise SystemExit(main())
