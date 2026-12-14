#!/usr/bin/env python3
"""NX-HW-005: two local inference servers, no generated code execution."""
import argparse
import concurrent.futures as cf
import csv
import ctypes as C
import datetime as dt
import json
import pathlib
import shutil
import subprocess
import threading
import time
import urllib.request

PROMPT = 'Write a detailed technical explanation of how a PID controller works, including equations and practical Python examples.'
MODELS = [('ornith', 8080, 'ornith:9b', 26.929818), ('gemma', 8081, 'gemma4:e4b', 12.695439)]
HTTP = urllib.request.build_opener(urllib.request.ProxyHandler({}))

class Mem(C.Structure):
    _fields_ = [('length', C.c_ulong), ('load', C.c_ulong)] + [(n, C.c_ulonglong) for n in ('total','available','page_total','page_available','virtual_total','virtual_available','extended')]

def memory():
    m = Mem(); m.length = C.sizeof(m)
    if not C.windll.kernel32.GlobalMemoryStatusEx(C.byref(m)):
        raise OSError('GlobalMemoryStatusEx failed')
    return round(m.available / 2**30, 3), round(m.total / 2**30, 3), m.load

def get(port, path, body=None, timeout=10):
    data = None if body is None else json.dumps(body).encode('utf-8')
    req = urllib.request.Request(f'http://127.0.0.1:{port}{path}', data=data, headers={'Content-Type':'application/json'})
    with HTTP.open(req, timeout=timeout) as resp:
        return json.load(resp)

def save(path, data):
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding='utf-8')

def main():
    p=argparse.ArgumentParser(); p.add_argument('--tokens', type=int, default=1024, choices=[512,1024]); p.add_argument('--timeout', type=int, default=300); p.add_argument('--min-free-gib', type=float, default=2.0); a=p.parse_args()
    root=pathlib.Path.home()/'NX-HW-005'; root.mkdir(exist_ok=True)
    folder=root/dt.datetime.now().strftime('DUAL_%Y%m%d_%H%M%S_%f'); folder.mkdir()
    print('REPORT DIRECTORY:',folder,flush=True)
    save(folder/'config.json', {'tokens':a.tokens,'timeout':a.timeout,'min_free_gib':a.min_free_gib,'models':MODELS,'prompt':PROMPT,'note':'Historical standalone baselines, one run each. No model launch or code execution.'})
    for name,port,alias,_ in MODELS:
        try:
            h=get(port,'/health'); m=get(port,'/v1/models'); save(folder/f'{name}-health.json',h); save(folder/f'{name}-models.json',m)
            if h.get('status')!='ok' or alias not in [x.get('id') for x in m.get('data',[])]:
                raise ValueError(f'Expected healthy server with model {alias}')
        except Exception as exc:
            print(f'BLOCKED: {name} port {port}: {exc}'); save(folder/'blocked.json',{'error':str(exc),'server':name}); print('REPORT ZIP:',shutil.make_archive(str(folder),'zip',folder)); return 2
    free,total,load=memory(); print(f'RAM free: {free:.2f} / {total:.2f} GiB',flush=True)
    if free < a.min_free_gib:
        print('BLOCKED: insufficient available RAM; close unused applications before retrying.')
        save(folder/'blocked.json',{'available_gib':free,'min_free_gib':a.min_free_gib}); print('REPORT ZIP:',shutil.make_archive(str(folder),'zip',folder)); return 2
    done=threading.Event(); barrier=threading.Barrier(2); start=time.monotonic(); samples=[]
    def monitor():
        with (folder/'telemetry.csv').open('w',newline='',encoding='utf-8') as f:
            w=csv.writer(f); w.writerow(['seconds','ram_free_gib','ram_total_gib','ram_load_pct','gpu_used_mib','gpu_total_mib','gpu_util_pct','gpu_temp_c','gpu_power_w'])
            while not done.is_set():
                free,total,load=memory(); gpu=['']*5
                try:
                    r=subprocess.run(['nvidia-smi','--query-gpu=memory.used,memory.total,utilization.gpu,temperature.gpu,power.draw','--format=csv,noheader,nounits'],capture_output=True,text=True,timeout=4,check=True)
                    vals=[s.strip() for s in r.stdout.splitlines()[0].split(',')]
                    if len(vals)==5: gpu=vals
                except (OSError,subprocess.SubprocessError,IndexError): pass
                elapsed=round(time.monotonic()-start,2); w.writerow([elapsed,free,total,load,*gpu]); f.flush(); samples.append(free)
                done.wait(2)
    def run(model):
        name,port,alias,base=model; body={'prompt':PROMPT,'n_predict':a.tokens,'temperature':0.1,'seed':42,'stream':False,'cache_prompt':False}
        save(folder/f'{name}-request.json',body)
        barrier.wait(timeout=15); s=time.monotonic()-start
        print(f'{name}: started',flush=True)
        try:
            r=get(port,'/completion',body,a.timeout); e=time.monotonic()-start; save(folder/f'{name}-response.json',r)
            t=r.get('timings',{}); n=t.get('predicted_n'); speed=t.get('predicted_per_second'); status='OK' if isinstance(speed,(float,int)) and speed>0 and n==a.tokens else 'PARTIAL_OR_INVALID'
            result={'model':alias,'status':status,'start_s':s,'end_s':e,'wall_s':round(e-s,3),'prompt_tokens':t.get('prompt_n'),'generated_tokens':n,'generation_tps':speed,'prompt_tps':t.get('prompt_per_second'),'historical_tps':base,'change_pct':round((speed/base-1)*100,2) if isinstance(speed,(float,int)) and speed>0 else None,'stop_type':r.get('stop_type')}
        except Exception as exc:
            e=time.monotonic()-start; result={'model':alias,'status':'ERROR','start_s':s,'end_s':e,'wall_s':round(e-s,3),'error':str(exc)}
        print(f'{name}: {result["status"]}, {result.get("generation_tps")} t/s',flush=True); return result
    mon=threading.Thread(target=monitor,daemon=True); mon.start()
    try:
        with cf.ThreadPoolExecutor(max_workers=2) as pool:
            futures=[pool.submit(run,m) for m in MODELS]; results=[f.result() for f in futures]
    finally:
        done.set(); mon.join(timeout=8)
    overlap=max(0,min(r['end_s'] for r in results)-max(r['start_s'] for r in results)); report={'results':results,'request_overlap_seconds':round(overlap,3),'minimum_sampled_free_ram_gib':min(samples) if samples else None,'status':'COMPLETED' if overlap>0 and all(r['status']=='OK' for r in results) else 'INCONCLUSIVE','limitations':'TPS is averaged over each complete request; requests may finish at different times, so not an overlap-only throughput measure. Telemetry is sampled, not peak. Historical baselines are single runs. Does not verify GPU offload settings or intelligence.'}
    save(folder/'report.json',report); print(json.dumps(report,indent=2)); print('REPORT ZIP:',shutil.make_archive(str(folder),'zip',folder)); return 0

if __name__=='__main__': raise SystemExit(main())
