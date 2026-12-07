"""Discovered model metadata and user-rated capability profiles, without secrets."""
import json, os, re, threading, time, math, uuid
from pathlib import Path
LOCK=threading.RLock()
DIMENSIONS=('planning','reasoning','math','coding','research','review','extraction','instruction')
ROLE_WEIGHTS={'planning':{'planning':.55,'reasoning':.25,'instruction':.2},'engineering':{'math':.35,'coding':.35,'reasoning':.2,'instruction':.1},'critical':{'review':.45,'reasoning':.35,'math':.2},'general':{'extraction':.4,'instruction':.35,'reasoning':.25},'research':{'research':.55,'reasoning':.25,'instruction':.2},'review':{'review':.5,'reasoning':.3,'instruction':.2},'coding':{'coding':.6,'reasoning':.2,'instruction':.2},'extraction':{'extraction':.65,'instruction':.35}}

def path():
    from storage_paths import workspace_data
    return workspace_data()/'model_registry.json'

def load():
    with LOCK:
        f=path()
        if not f.exists():return {'catalog':{},'profiles':{},'probes':{},'updated':None}
        x=json.loads(f.read_text(encoding='utf-8'))
        if not isinstance(x,dict):raise ValueError('Registru invalid')
        return {k:x.get(k,{} if k!='updated' else None) for k in ('catalog','profiles','probes','updated')}

def save(x):
    from safe_artifacts import write_text
    f=path();write_text(f.parent,f.name,json.dumps(x,ensure_ascii=False,indent=2))

def normalize(raw):
    name=raw.get('name','')
    if not isinstance(name,str) or not re.fullmatch(r'models/[a-zA-Z0-9._-]{1,150}',name):return None
    m=name.split('/',1)[1];methods=raw.get('supportedGenerationMethods',[])
    if not isinstance(methods,list):methods=[]
    methods=[s for s in methods if isinstance(s,str)]
    # Conservative name filter: generateContent alone does not guarantee text output.
    specialized=any(s in m.lower() for s in ('image','tts','audio','live','embedding','lyria','nano-banana','omni','transcribe','computer-use','robotics','antigravity','deep-research','decision','genie','imagen','veo'))
    candidate='generateContent' in methods and not specialized and m.startswith(('gemini-','gemma-'))
    def limit(k):
        v=raw.get(k);return v if type(v) is int and v>0 else None
    return m,{'name':str(raw.get('displayName',m))[:160],'version':str(raw.get('version',''))[:100],'methods':methods,'input':limit('inputTokenLimit'),'output':limit('outputTokenLimit'),'thinking':raw.get('thinking') is True,'candidate':candidate,'present':True,'alias':m.endswith('-latest')}

def replace_catalog(raw):
    rows=dict(r for item in raw if isinstance(item,dict) and (r:=normalize(item)) is not None)
    if not rows:raise ValueError('Catalog gol; registrul anterior este păstrat')
    with LOCK:
        x=load()
        old=x['catalog'];x['catalog']={**{k:{**v,'present':False} for k,v in old.items()},**rows};x['updated']=time.time();save(x)
    return rows

def set_profile(model,scores,notes='',samples=1):
    if not isinstance(scores,dict) or not scores or not set(scores)<=set(DIMENSIONS):raise ValueError('Scoruri invalide')
    if any(type(v) not in (int,float) or not math.isfinite(v) or not 0<=v<=10 for v in scores.values()):raise ValueError('Scorurile trebuie să fie între 0 și 10')
    if type(samples) is not int or not 1<=samples<=10000:raise ValueError('Număr de teste invalid')
    if not isinstance(notes,str) or len(notes)>4000:raise ValueError('Note prea lungi')
    with LOCK:
        x=load();x['profiles'][model]={'scores':scores,'notes':notes,'samples':samples,'updated':time.time(),'version':x['catalog'].get(model,{}).get('version','')};save(x)
    return x['profiles'][model]

def record_probe(model,seconds,ok,usage=None,error=''):
    from export_guard import diagnostic
    error=diagnostic(error)
    with LOCK:
        x=load();p=x['probes'].get(model,{});n=p.get('attempts',0)+1;success=p.get('success',0)+int(ok)
        avg=p.get('mean_success_seconds',0)
        if ok:avg+=(seconds-avg)/success
        x['probes'][model]={'attempts':n,'success':success,'mean_success_seconds':round(avg,3),'last_seconds':round(seconds,3),'last_ok':ok,'last_usage':usage or {},'last_error':error[:200],'updated':time.time()};save(x)

def score(profile,role):
    weights=ROLE_WEIGHTS.get(role,ROLE_WEIGHTS['general']);scores=profile.get('scores',{})
    # Require all relevant dimensions; untested is not zero or a measured score.
    if not all(k in scores for k in weights):return None
    return sum(scores[k]*v for k,v in weights.items())

def reorder(order,role):
    x=load();profiles=x['profiles'];ranked=[]
    import intelligence_lab as il
    approved=il.current_approvals()
    for m in order:
        p=profiles.get(m,{});v=x['catalog'].get(m,{}).get('version','')
        s=score(p,role) if not v or p.get('version')==v else None
        b=il.priority(m,role,approved)
        ranked.append((b if b is not None else s,m))
    measured=sorted([(s,m) for s,m in ranked if s is not None],key=lambda t:-t[0])
    # Explicit measured capability takes priority; unmeasured retain default routing.
    return [m for _,m in measured]+[m for s,m in ranked if s is None]


def save_benchmark(model,prompt,answer,seconds,usage):
    if not re.fullmatch(r'[a-zA-Z0-9._-]{1,150}',model) or model in ('.','..'):raise ValueError('Model invalid')
    run=uuid.uuid4().hex;folder=path().parent/'model_benchmarks'/model;folder.mkdir(parents=True,exist_ok=True)
    record={'id':run,'model':model,'prompt':prompt,'answer':answer,'seconds':round(seconds,3),'usage':usage,'created':time.time()}
    import export_guard
    target=folder/(run+'.json');target.write_text(export_guard.checked_text(json.dumps(record,ensure_ascii=False,indent=2)),encoding='utf-8');return record
