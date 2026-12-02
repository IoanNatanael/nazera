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


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--execute',action='store_true',help='Run real local solvers with synthetic defaults')
    parser.add_argument('--models',nargs='+',choices=list(es.MODELS),default=list(es.MODELS))
    parser.add_argument('--keep',action='store_true',help='Keep diagnostics under the active NAZERA local profile')
    args=parser.parse_args()
    if not args.execute:
        print(json.dumps(ex.catalog(),ensure_ascii=False,indent=2))
        print('Detection only. Use --execute for real solver probes.',flush=True)
        return 0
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
                record=ex.run({'model':model,'parameters':{}},folder)
            except rt.EngineeringFailure as exc:
                path=folder/'engineering.json'
                record=json.loads(path.read_text(encoding='utf-8')) if path.is_file() else {'status':'failed','error':exc.code,'metrics':[]}
            except Exception as exc:
                record={'status':'failed','error':type(exc).__name__,'metrics':[]}
            summary={'model':model,'status':record['status'],'seconds':record.get('seconds'),
                     'metrics':[{k:m[k] for k in ('name','value','reference','unit','passed')} for m in record.get('metrics',[])]}
            if 'error' in record:summary['error']=record['error']
            records.append(summary)
            print(json.dumps(summary,ensure_ascii=False),flush=True)
            if summary['status']!='verified_template':
                for command in record.get('commands',[]):
                    if command.get('status')!='ok':
                        path=folder/'logs'/(command['label']+'.log')
                        if path.is_file():
                            print(command['label']+' log tail:\n'+path.read_bytes()[-1400:].decode('utf-8','replace'),flush=True)
        passed=sum(r['status']=='verified_template' for r in records)
        report={'version':es.VERSION,'passed':passed,'total':len(records),'seconds':round(time.monotonic()-start,2),'results':records}
        (root/'acceptance.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
        print(('PASS' if passed==len(records) else 'FAIL')+f': {passed}/{len(records)} engineering template probes',flush=True)
        if args.keep:print('Preserved diagnostics: '+str(root),flush=True)
        return 0 if passed==len(records) else 1


if __name__=='__main__':
    raise SystemExit(main())
