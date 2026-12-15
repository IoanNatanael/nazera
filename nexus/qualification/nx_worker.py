"""Runs only inside the disposable Linux namespace. No real credentials."""
import os, json, sys, threading, subprocess, base64, socket, resource, stat
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

def emit(**event):
    print(json.dumps(event), flush=True)

class Relay(BaseHTTPRequestHandler):
    def log_message(self,*a): pass
    def do_POST(self):
        size=int(self.headers.get("Content-Length",0))
        if not 0<size<=1500000 or self.path!='/v1/chat/completions':
            emit(rejected=self.path[:120],size=size)
            return self.send_error(403)
        emit(call=json.loads(self.rfile.read(size)))
        answer=json.loads(input())
        self.send_response(answer['status'])
        self.send_header("Content-Type","text/event-stream" if answer['status']==200 else "application/json")
        self.send_header("Connection","close")
        self.end_headers()
        self.wfile.write(base64.b64decode(answer['body']))

def run():
    assert not any(Path(p).exists() for p in ['/mnt/c','/home','/root','/run','/etc/passwd'])
    assert socket.if_nameindex()==[(1,'lo')]
    assert not any('KEY' in k or 'TOKEN' in k for k in os.environ)
    assert not list(Path.cwd().iterdir())
    resource.setrlimit(resource.RLIMIT_FSIZE,(64000000,64000000))
    server=HTTPServer(('127.0.0.1',0),Relay)
    job=json.loads(input())
    global allowed, original
    allowed=job.get('write',[])
    original=job.get('source',{})
    if original:
        for name,value in original.items():
            dest=Path(name)
            dest.parent.mkdir(parents=True,exist_ok=True)
            dest.write_bytes(base64.b64decode(value))
        os.environ.update(GIT_CONFIG_NOSYSTEM='1',GIT_AUTHOR_NAME='NEXUS',GIT_AUTHOR_EMAIL='nx@example.invalid',
                          GIT_COMMITTER_NAME='NEXUS',GIT_COMMITTER_EMAIL='nx@example.invalid',PYTHONDONTWRITEBYTECODE='1')
        for args in (['init','-q','-b','nx-snapshot'],['add','-f','.'],['commit','-qm','Authorized snapshot']):
            subprocess.run(['git',*args],check=True,stdout=subprocess.DEVNULL)
    model=job['model']
    cfg={'providers':{'nx':{'name':'NX','env':['NX_DUMMY'],'package':'@opencode/ai/providers/openai-compatible',
         'settings':{'baseURL':'http://127.0.0.1:%s/v1'%server.server_port},
         'models':{model:{'name':model,'limit':{'context':64000,'output':8192}}}}}}
    if original:
        cfg['permissions']=[dict(action=a,resource='*',effect='deny') for a in ('shell','subagent','external_directory','webfetch','websearch')]
        cfg['permissions'] += [dict(action='shell',resource=c,effect='allow') for c in job['commands']]
    if job.get('text_only'):
        cfg['permissions'] = [dict(action='*',resource='*',effect='deny')]
    home=Path('/tmp/.config/opencode')
    home.mkdir(parents=True)
    (home/'opencode.json').write_text(json.dumps(cfg))
    os.environ.update(NX_DUMMY='placeholder',OPENCODE_DISABLE_AUTOUPDATE='true',OPENCODE_DISABLE_MODELS_FETCH='true',OPENCODE_DISABLE_LSP_DOWNLOAD='true',LANG='C.UTF-8')
    threading.Thread(target=server.serve_forever,daemon=True).start()
    emit(isolated=True)
    p=subprocess.Popen(['/opencode','run','--standalone','--format','json','--auto','-m','nx/'+model,job['task']],
                       stdout=subprocess.PIPE,stderr=subprocess.STDOUT,stdin=subprocess.DEVNULL)
    for line in p.stdout:
        emit(event=line.decode(errors='replace')[:24000])
        if b'tool_use' in line:
            snapshot()
    emit(exit=p.wait())
    snapshot()

def snapshot():
    if original:
        changed=[]
        output={}
        for path in Path('.').rglob('*'):
            name=str(path)
            if path.parts[0]=='.git': continue
            if path.is_symlink() or not (path.is_dir() or path.is_file()):
                changed.append(name)
                continue
            if path.is_dir(): continue
            if path.stat().st_size>500000:
                changed.append(name)
                continue
            val=base64.b64encode(path.read_bytes()).decode()
            if name in allowed: output[name]=val
            elif original.get(name)!=val: changed.append(name)
        changed.extend(name for name in original if not Path(name).is_file())
        emit(snapshot=output,violations=changed[:20])
        return
    for name in ['energy_monitor.py','test_energy_monitor.py','example_data.json','REPORT.md']:
        path=Path(name)
        if path.is_file() and not path.is_symlink() and path.stat().st_size<=500000:
            emit(file=name,data=base64.b64encode(path.read_bytes()).decode())
if __name__=='__main__':
    run()

