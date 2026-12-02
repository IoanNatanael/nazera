"""Container-side runner. Not a security boundary; Docker is required."""
import base64, json, os, re, stat, subprocess, sys
from pathlib import Path

MAX_FILE=2*1024*1024
MAX_TOTAL=6*1024*1024
EXT={'.csv','.json','.txt','.md','.png','.pdf','.xlsx','.npz','.parquet','.nc'}

def run(input_dir=Path('/input'), work=Path('/work')):
    output=work/'output'; output.mkdir(exist_ok=True)
    results=[]
    env={**os.environ,'STUDIO_INPUT':str(input_dir/'data'),'STUDIO_OUTPUT':str(output)}
    for name in ('main','tests'):
        log=work/(name+'.log')
        try:
            with log.open('wb') as f:
                p=subprocess.run([sys.executable,'-I',str(input_dir/(name+'.py'))],cwd=work,env=env,stdout=f,stderr=subprocess.STDOUT,timeout=45)
            status=p.returncode
        except subprocess.TimeoutExpired: status=124
        with log.open('rb') as f: content=f.read(16000).decode('utf-8','replace')
        results.append({'stage':name,'exit_code':status,'log':content})
        if status: break
    files={};total=0; warnings=[]
    for p in sorted(output.iterdir()):
        if len(files)>=24: warnings.append('Limita de 24 fișiere.');break
        if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.-]{0,100}',p.name) or p.suffix.lower() not in EXT or not stat.S_ISREG(p.lstat().st_mode): continue
        size=p.stat().st_size
        if size>MAX_FILE or total+size>MAX_TOTAL: warnings.append('Artefact prea mare: '+p.name);continue
        raw=p.read_bytes();total+=len(raw);files[p.name]=base64.b64encode(raw).decode('ascii')
    return {'stages':results,'files':files,'warnings':warnings}

if __name__=='__main__':
    try: print(json.dumps(run(),ensure_ascii=True))
    except Exception as e: print(json.dumps({'error':str(e)[:1000]}))
