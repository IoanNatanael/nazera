"""Explicit inventory and version-pinned candidate for the existing scientific lab.

No image is rebuilt or retagged automatically. No model calls or production data.
"""
import argparse
import json
import re
import shutil
import subprocess
import tempfile
import uuid
from pathlib import Path
from identity import LAB_IMAGE

ROOT=Path(__file__).resolve().parent
LOCK=ROOT/'lab-lock.local.json'
CANDIDATE=LAB_IMAGE+'-locked-candidate'
BASE_RE=re.compile(r'(?:docker\.io/library/|library/)?python@sha256:[a-f0-9]{64}')
IMAGE_RE=re.compile(r'sha256:[a-f0-9]{64}')
NAME_RE=re.compile(r'[a-z0-9]+(?:-[a-z0-9]+)*')
VERSION_RE=re.compile(r'[0-9][A-Za-z0-9.!+_-]{0,100}')
PYTHON_RE=re.compile(r'3\.\d+\.\d+')
REQUIRED={'numpy','scipy','pandas','matplotlib','sympy','openpyxl','pyarrow','xarray','netcdf4'}
INVENTORY_CODE="""import importlib.metadata as m,json,platform,re
rows=[]
for d in m.distributions():
    name=re.sub(r'[-_.]+','-',d.metadata['Name']).lower()
    rows.append([name,d.version])
print(json.dumps({'python':platform.python_version(),'packages':rows}))
"""

def call(args,timeout=30):
    exe=shutil.which('docker')
    if not exe:raise RuntimeError('Docker indisponibil')
    r=subprocess.run([exe,*args],capture_output=True,encoding='utf-8',errors='replace',timeout=timeout)
    if r.returncode:raise RuntimeError('Docker command failed: '+args[0]+'; check local Docker and image')
    if len(r.stdout)>256*1024:raise RuntimeError('Docker output too large')
    return r.stdout.strip()

def local_host():
    # Bind all invocations to a known local daemon, never a remote context.
    host=json.loads(call(['context','inspect','--format','{{json .Endpoints.docker.Host}}']))
    if host not in ('unix:///var/run/docker.sock','npipe:////./pipe/docker_engine','npipe:////./pipe/dockerDesktopLinuxEngine'):
        raise RuntimeError('Local Docker context required')
    return host

def docker(host,args,timeout=30):
    return call(['--host',host,*args],timeout)

def packages(raw):
    if not isinstance(raw,list) or not 1<=len(raw)<=500:raise ValueError('Invalid package inventory')
    result={}
    for row in raw:
        if not isinstance(row,list) or len(row)!=2 or not all(isinstance(x,str) for x in row):
            raise ValueError('Invalid package record')
        name,version=row
        if not NAME_RE.fullmatch(name) or not VERSION_RE.fullmatch(version) or name in result:
            raise ValueError('Invalid or duplicate package')
        result[name]=version
    if not REQUIRED<=result.keys():raise ValueError('Required lab dependencies missing')
    return dict(sorted(result.items()))

def validate(record):
    keys={'format','image_id','platform','python','packages'}
    if not isinstance(record,dict) or set(record)!=keys or type(record['format']) is not int or record['format']!=1:
        raise ValueError('Invalid lock inventory format')
    if not isinstance(record['image_id'],str) or not IMAGE_RE.fullmatch(record['image_id']):
        raise ValueError('Invalid image ID')
    if record['platform']!='linux/amd64' or not isinstance(record['python'],str) or not PYTHON_RE.fullmatch(record['python']):
        raise ValueError('Expected Linux amd64 Python 3 inventory')
    if not isinstance(record['packages'],dict):raise ValueError('Invalid package map')
    return {**record,'packages':packages([[k,v] for k,v in record['packages'].items()])}

def inventory(host,image):
    # Image argument is internal, either fixed production/candidate tag or verified image ID.
    if image not in (LAB_IMAGE,CANDIDATE) and not IMAGE_RE.fullmatch(image):
        raise ValueError('Unexpected image')
    info=json.loads(docker(host,['image','inspect','--format','{{json .}}',image]))
    ident=info['Id']
    if not IMAGE_RE.fullmatch(ident) or info['Os']!='linux' or info['Architecture']!='amd64':
        raise ValueError('Expected local Linux amd64 image')
    name='nazera-inventory-'+uuid.uuid4().hex
    try:
        raw=json.loads(docker(host,['run','--name',name,'--rm','--pull','never','--network','none','--read-only',
                          '--cap-drop','ALL','--security-opt','no-new-privileges','--user','65534:65534',
                          '--memory','256m','--pids-limit','32','--entrypoint','python',ident,'-I','-B','-c',INVENTORY_CODE],60))
    finally:
        try:docker(host,['rm','-f',name],15)
        except RuntimeError:pass # --rm already removes on normal completion
    return validate({'format':1,'image_id':ident,'platform':'linux/amd64','python':raw['python'],'packages':packages(raw['packages'])})

def requirements(record):
    return ''.join(f'{name}=={version}\n' for name,version in validate(record)['packages'].items())

def read_lock():
    if not LOCK.is_file() or LOCK.is_symlink() or LOCK.stat().st_size>128*1024:
        raise ValueError('Capture local image inventory first')
    return validate(json.loads(LOCK.read_text(encoding='utf-8')))

def capture(host):
    data=inventory(host,LAB_IMAGE)
    # No overwrite: inspect previous inventory first.
    with LOCK.open('x',encoding='utf-8') as f:json.dump(data,f,indent=2,sort_keys=True)
    return data

def build(host,base):
    if not isinstance(base,str) or not BASE_RE.fullmatch(base):
        raise ValueError('Explicit official Python base digest required: python@sha256:...')
    record=read_lock()
    if inventory(host,LAB_IMAGE)!=record:
        raise ValueError('Production image differs from captured inventory')
    # Require base locally available: build does not pull a base automatically.
    info=json.loads(docker(host,['image','inspect','--format','{{json .}}',base]))
    if (info.get('Os'),info.get('Architecture'))!=('linux','amd64'):
        raise ValueError('Base image architecture differs')
    with tempfile.TemporaryDirectory(prefix='nazera-lab-build-') as td:
        folder=Path(td)
        shutil.copyfile(ROOT/'lab'/'Dockerfile.locked',folder/'Dockerfile')
        shutil.copyfile(ROOT/'lab'/'runner.py',folder/'runner.py')
        (folder/'requirements.lock').write_text(requirements(record),encoding='utf-8')
        # Candidate tag only. Explicit build may download pinned wheels.
        docker(host,['build','--pull=false','--platform','linux/amd64','--build-arg','BASE_IMAGE='+base,
                     '-t',CANDIDATE,str(folder)],1200)
    candidate=inventory(host,CANDIDATE)
    compare(record,candidate)
    return {'candidate':CANDIDATE,'image_id':candidate['image_id'],'python':candidate['python'],'package_count':len(candidate['packages']),
            'status':'version_match_not_acceptance'}

def compare(original,candidate):
    original=validate(original);candidate=validate(candidate)
    if any(original[k]!=candidate[k] for k in ('python','platform','packages')):
        raise ValueError('Candidate versions differ from baseline')
    return True

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=['inventory','capture','build','verify'])
    parser.add_argument('--base')
    parser.add_argument('--execute',action='store_true',help='Explicitly authorize candidate build or validation')
    args=parser.parse_args()
    if args.action in ('build','verify') and not args.execute:
        parser.error('Use --execute for candidate build or validation')
    if args.action=='build' and not args.base:parser.error('Explicit --base digest required')
    host=local_host()
    if args.action=='inventory':data=inventory(host,LAB_IMAGE)
    elif args.action=='capture':data=capture(host)
    elif args.action=='build':data=build(host,args.base)
    else:
        candidate=inventory(host,CANDIDATE)
        compare(read_lock(),candidate)
        data={'candidate':CANDIDATE,'image_id':candidate['image_id'],'status':'version_match_not_acceptance'}
    print(json.dumps(data,ensure_ascii=False,indent=2,sort_keys=True))
    return 0

if __name__=='__main__':
    try:raise SystemExit(main())
    except (OSError,ValueError,RuntimeError,subprocess.TimeoutExpired) as exc:
        print('FAIL: '+str(exc));raise SystemExit(1)
