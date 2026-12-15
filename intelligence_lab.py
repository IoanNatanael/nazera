"""Versioned benchmark harness. No API calls on import; no code execution on host."""
import argparse, csv, io, json, math, os, re, sqlite3, tempfile, time, uuid, hashlib, threading
from contextlib import contextmanager
from pathlib import Path
from urllib.request import Request
from secure_http import urlopen
import engineering_suite as suite
import benchmark_policy as bp
import quotas, gemini_api, python_lab
import external_providers as xp
from identity import AGENT_NAME, PROJECT_NAME, STARTUP_TITLE, VERSION as APP_VERSION
from storage_paths import user_data_root
VERSION=suite.VERSION
TESTS={t['id']:t for t in suite.public()}
MODEL_ID=re.compile(r'[A-Za-z0-9@][A-Za-z0-9_.:/@+ -]{0,149}')


MEMORY_LOCK=threading.RLock()
RECHECK_LOCK=threading.Lock()

def storage():
    p = user_data_root() / 'intelligence'
    p.mkdir(parents=True,exist_ok=True);return p

@contextmanager
def db():
    p=storage()
    c=sqlite3.connect(p/'benchmarks.sqlite',timeout=20)
    c.row_factory=sqlite3.Row
    c.execute('CREATE TABLE IF NOT EXISTS results (id TEXT PRIMARY KEY, created REAL NOT NULL, payload TEXT NOT NULL)')
    c.execute('CREATE TABLE IF NOT EXISTS grades (id INTEGER PRIMARY KEY, run_id TEXT NOT NULL, created REAL NOT NULL, points REAL NOT NULL, notes TEXT NOT NULL)')
    c.execute('CREATE TABLE IF NOT EXISTS approvals (model_key TEXT PRIMARY KEY, payload TEXT NOT NULL)')
    try:
        with c:yield c
    finally:c.close()


def model_id(provider,model):
    if provider not in ('gemini','ollama','codex','manual',*xp.PROVIDERS):raise ValueError('Furnizor necunoscut')
    if not isinstance(model,str) or not MODEL_ID.fullmatch(model):raise ValueError('Nume model invalid')
    return provider+':'+model


def test(tid):
    if tid not in TESTS:raise ValueError('Test necunoscut')
    return TESTS[tid]


def parse(answer):
    if not isinstance(answer, str):
        raise ValueError('Se cere text JSON')
    s=answer.strip()
    if s.startswith('~~~'):
        raise ValueError('Se cere obiect JSON')
    if s.startswith('\x60\x60\x60') and s.endswith('\x60\x60\x60'):
        lines=s.splitlines()
        if len(lines)<3 or lines[0].lower() not in ('\x60\x60\x60', '\x60\x60\x60json') or lines[-1]!='\x60\x60\x60':
            raise ValueError('Bloc JSON invalid')
        s='\n'.join(lines[1:-1])
    def unique(pairs):
        obj={}
        for k,v in pairs:
            if k in obj:raise ValueError('Cheie JSON duplicată')
            obj[k]=v
        return obj
    o=json.loads(s,object_pairs_hook=unique,parse_constant=lambda x: (_ for _ in ()).throw(ValueError('Nonfinite JSON')))
    if not isinstance(o,dict):raise ValueError('Se cere obiect JSON')
    return o


def equal(v,expected):
    if type(expected) is bool:return type(v) is bool and v is expected
    if isinstance(expected,list):return isinstance(v,list) and len(v)==len(expected) and all(type(a) is bool and a is b for a,b in zip(v,expected))
    try:return type(v) in (float,int) and math.isfinite(v) and math.isclose(v,expected,rel_tol=.01,abs_tol=.005)
    except OverflowError:return False

def dag_checks(o):
    ts=o.get('tasks'); checks={k:False for k in ('schema','unique','dependencies','acyclic','budget','roles','review')}
    if not isinstance(ts,list) or not 1<=len(ts)<=24 or not all(isinstance(t,dict) for t in ts):return checks
    ok=all(isinstance(t.get('id'),str) and re.fullmatch(r'[A-Za-z0-9_-]{1,40}',t['id']) and isinstance(t.get('deps'),list) and all(isinstance(d,str) for d in t['deps']) and type(t.get('calls')) is int and t.get('role') in ('local','research','math','coding','economics','review') and isinstance(t.get('deliverable'),str) and bool(t['deliverable'].strip()) for t in ts)
    checks['schema']=bool(ok)
    if not ok:return checks
    ids={t['id'] for t in ts}; checks['unique']=len(ids)==len(ts)
    checks['dependencies']=all(set(t['deps'])<=ids and t['id'] not in t['deps'] for t in ts)
    if checks['unique'] and checks['dependencies']:
        todo={t['id']:set(t['deps']) for t in ts};done=set()
        while todo:
            ready={k for k,v in todo.items() if v<=done}
            if not ready:break
            for k in ready:del todo[k]
            done|=ready
        checks['acyclic']=not todo
    checks['budget']=all(t['calls']==0 if t['role']=='local' else t['calls']>0 for t in ts) and sum(t['calls'] for t in ts)<=8
    checks['roles']={'research','math','coding','economics','review'}<={t['role'] for t in ts}
    checks['review']=any(t['role']=='review' and len(set(t['deps']))>=1 for t in ts)
    return checks

# Fixed independent test vectors generated from a reference state machine.
def oracle(samples):
    state=False;since=None;prev=None;out=[]
    for t,v in samples:
        if prev is not None and t-prev>2:since=None
        prev=t
        qualifies=v is not None and math.isfinite(v) and (v<=8 if state else v>=10)
        if not qualifies:since=None
        else:
            if since is None:since=t
            if t-since >= (3 if state else 4):state=not state;since=None
        out.append(state)
    return out


def coding_vectors():
    """Balanced transitions; deterministic anchors plus reproducible perturbations."""
    import random
    nan, inf=float('nan'),float('inf')
    rng=random.Random(97321)
    cases=[
        [], [(0,10)],
        [(0,10),(2,10),(3.999,10)],
        [(0,12),(0,12),(0,12),(0,12)],
        [(0,11),(2,11),(5,11),(7,11),(9,11)],
        [(0,10),(2,10),(4,10)],
        [(0,10),(2,10),(4,10),(5,8),(7,8),(8,8)],
        [(0,10),(2,10),(4,10),(5,8),(6,9),(7,8),(9,8),(10,8)],
        [(0,12),(1,12),(2,None),(3,12),(5,12),(7,12)],
        [(0,10),(2,10),(4,10),(5,8),(6,nan),(7,8),(9,8),(10,8)],
        [(0,10),(0,10),(2,10),(4,10)],
        [(0,10),(2,10),(4,10),(5,8),(8,8),(10,8),(11,8)],
        [(0,10),(2,10),(4,10),(5,9),(6,9),(7,8),(9,8),(10,8)],
        [(-2,10),(0,10),(2,10),(3,8),(5,8),(6,8)],
        [(0,1e9),(2,1e9),(4,1e9),(5,inf),(6,-inf),(7,-1e9),(9,-1e9),(10,-1e9)],
        [(0,10),(2,10),(4,10),(5,8),(7,8),(8,8),(9,10),(11,10),(13,10)],
    ]
    for _ in range(16):
        t=rng.randrange(-10,10);a=[]
        for _ in range(rng.randrange(2,12)):
            t+=rng.choice([0,1,2,3])
            a.append((t,rng.choice([None,7,8,9,nan,inf,-inf])))
        # Explicit ON dwell, neutral/noisy period, then OFF dwell. Gap resets
        # any previous pending streak without changing the alarm.
        t+=3
        for dt in (0,1,1,2):
            t+=dt;a.append((t,rng.choice([10,11,12])))
        for _ in range(rng.randrange(2,12)):
            t+=rng.choice([0,1,2,3]);a.append((t,rng.choice([9,10,11,12,None])))
        t+=3
        for dt in (0,1,2):
            t+=dt;a.append((t,rng.choice([6,7,8])))
        cases.append(a)
    return [(x,oracle(x)) for x in cases]


def coding_score(code):
    if not isinstance(code,str) or not code.strip() or len(code)>60000:
        raise ValueError('Cod lipsă sau prea lung')
    try:compile(code,'candidate.py','exec')
    except (SyntaxError, ValueError):return {'automatic':0,'checks':{'syntax':False},'state':'scored'}
    st=python_lab.status()
    if not st['ready']:return {'automatic':None,'checks':{},'state':'needs_lab','reason':st['reason']}
    vectors=coding_vectors()
    # Do NOT place the expected traces in the container; candidate execution and
    # trusted comparison are separate. Candidate outputs are strictly checked.
    source='import json,os,runpy\nnan=float("nan");inf=float("inf")\nfrom pathlib import Path\nfn=runpy.run_path("/input/data/candidate.py")["alarm_states"]\ncases='+repr([x for x,_ in vectors])+'\nresults=[]\nfor samples in cases:\n    try:\n        actual=fn(samples)\n        results.append(actual if type(actual) is list and len(actual)==len(samples) and all(type(v) is bool for v in actual) else None)\n    except Exception:results.append(None)\nPath(os.environ["STUDIO_OUTPUT"],"answers.json").write_text(json.dumps(results))\n'
    fixture='import json,os\nfrom pathlib import Path\na=json.loads(Path(os.environ["STUDIO_OUTPUT"],"answers.json").read_text())\nassert isinstance(a,list) and len(a)=='+str(len(vectors))
    with tempfile.TemporaryDirectory(prefix='engineering-e01-') as td:
        p=Path(td);candidate=p/'candidate.py';candidate.write_text(code,encoding='utf-8')
        import execution_authority as authority
        program={'code':source,'tests':fixture}
        report=authority.operator_call('lab',{'program':program},
                                      lambda:python_lab.run(program,[('candidate.py',candidate)],p/'run'))
        if not report['success']:
            return {'automatic':0,'checks':{'execution':False},'state':'scored','reason':'Candidate execution or output contract failed'}
        try:a=json.loads((p/'run/output/answers.json').read_text(encoding='utf-8'))
        except (OSError,ValueError) as exc:raise RuntimeError('Artefact evaluator invalid') from exc
        n=len(vectors)
        if not isinstance(a,list) or len(a)!=n:
            raise RuntimeError('Rezultat fixture invalid')
        passed=sum(type(actual) is list and len(actual)==len(expected) and
                   all(type(v) is bool and v is e for v,e in zip(actual,expected))
                   for actual,(_,expected) in zip(a,vectors))
        return {'automatic':round(100*passed/n,2),'checks':{'passed':passed,'total':n},'state':'scored'}

def debugging_vectors():
    """E10: ten valid integrations, ten invalid-input contracts."""
    valid=[
        ([0,5,20,60],[2,4,0,6]), ([10,70],[4,4]),
        ([0,30,90],[0,6,0]), ([0,10,50,60],[2,2,2,2]),
        ([0,60],[0,2]), ([0,15,45],[0,0,0]),
        ([0,.5,2.25],[1,5,3]), ([-30,0,30],[2,4,2]),
        ([1,2,30,61],[100,1,3,7]), ([0,120],[.01,.01]),
    ]
    cases=[]
    for t,p in valid:
        energy=math.fsum((b-a)*(x+y)/120 for a,b,x,y in zip(t,t[1:],p,p[1:]))
        cases.append((t,p,{'energy_kwh':energy,'average_kw':energy/((t[-1]-t[0])/60),'net_kwh':.9*energy}))
    nan,inf=float('nan'),float('inf')
    invalid=[
        ([0,1],[1]), ([0],[1]), ([],[]), ([0,0],[1,2]),
        ([1,0],[1,2]), ([0,1],[1,None]), ([0,nan],[1,2]),
        ([0,1],[1,inf]), ([0,1],[1,-.01]), ([0,1],[1,True]),
    ]
    return cases+[(t,p,None) for t,p in invalid]


def debugging_score(code):
    if not isinstance(code,str) or not code.strip() or len(code)>60000:
        return {'automatic':0,'checks':{'code':False},'state':'scored'}
    try:compile(code,'candidate.py','exec')
    except (SyntaxError,ValueError):
        return {'automatic':0,'checks':{'syntax':False},'state':'scored'}
    st=python_lab.status()
    if not st['ready']:return {'automatic':None,'checks':{},'state':'needs_lab','reason':st['reason']}
    vectors=debugging_vectors()
    # Candidate receives input cases only; reference outputs stay outside Docker.
    source='import json,os,runpy,math\nfrom pathlib import Path\nnan=float("nan");inf=float("inf")\nfn=runpy.run_path("/input/data/candidate.py")["energy_stats"]\ncases='+repr([(t,p) for t,p,_ in vectors])+'\nkeys=("energy_kwh","average_kw","net_kwh")\nresults=[]\nfor t,p in cases:\n    try:\n        a=fn(t,p)\n        if type(a) is dict and all(type(a.get(k)) in (int,float) and math.isfinite(a[k]) for k in keys):\n            results.append({"kind":"values","values":{k:a[k] for k in keys}})\n        else:results.append({"kind":"invalid_output"})\n    except ValueError:results.append({"kind":"value_error"})\n    except Exception:results.append({"kind":"other_error"})\nPath(os.environ["STUDIO_OUTPUT"],"answers.json").write_text(json.dumps(results,allow_nan=False))\n'
    fixture='import json,os\nfrom pathlib import Path\na=json.loads(Path(os.environ["STUDIO_OUTPUT"],"answers.json").read_text())\nassert isinstance(a,list) and len(a)=='+str(len(vectors))
    with tempfile.TemporaryDirectory(prefix='engineering-e10-') as td:
        p=Path(td);candidate=p/'candidate.py';candidate.write_text(code,encoding='utf-8')
        import execution_authority as authority
        program={'code':source,'tests':fixture}
        report=authority.operator_call('lab',{'program':program},
                                      lambda:python_lab.run(program,[('candidate.py',candidate)],p/'run'))
        if not report['success']:return {'automatic':0,'checks':{'execution':False},'state':'scored'}
        try:answers=json.loads((p/'run/output/answers.json').read_text(encoding='utf-8'))
        except (OSError,ValueError) as exc:raise RuntimeError('Artefact evaluator invalid') from exc
        if not isinstance(answers,list) or len(answers)!=len(vectors):raise RuntimeError('Rezultat fixture invalid')
        def matches(actual,expected):
            if not isinstance(actual,dict):return False
            if expected is None:return actual.get('kind')=='value_error'
            values=actual.get('values')
            if actual.get('kind')!='values' or not isinstance(values,dict):return False
            try:return all(type(values.get(k)) in (int,float) and math.isfinite(values[k]) and
                           math.isclose(values[k],v,rel_tol=1e-8,abs_tol=1e-9) for k,v in expected.items())
            except OverflowError:return False
        passed=sum(matches(a,v[2]) for a,v in zip(answers,vectors))
        return {'automatic':round(30*passed/len(vectors),2),'checks':{'passed':passed,'total':len(vectors)},'state':'scored'}


def evaluate(tid,answer):
    test(tid);maxauto,rubric=suite.RUBRICS[tid]
    try:o=parse(answer)
    except (ValueError,TypeError,RecursionError):return {'automatic':None,'automatic_max':maxauto,'manual_max':100-maxauto,'state':'invalid_format','checks':{'json':False}}
    if tid=='E01':
        try:result=coding_score(o.get('code'))
        except (RuntimeError,OSError) as exc:result={'automatic':None,'checks':{},'state':'needs_lab','reason':str(exc)[:300]}
        except ValueError:result={'automatic':None,'checks':{'code':False},'state':'invalid_format'}
    elif tid=='E10':
        checks={k:equal(o.get(k),v) for k,v in suite.REFS[tid].items()}
        numeric=round(40*sum(checks.values())/len(checks),2)
        try:code_result=debugging_score(o.get('code'))
        except (RuntimeError,OSError) as exc:code_result={'automatic':None,'checks':{},'state':'needs_lab','reason':str(exc)[:300]}
        result={**code_result,'checks':{**checks,'code':code_result['checks']},'partial_automatic':numeric,
                'automatic':None if code_result['automatic'] is None else round(numeric+code_result['automatic'],2)}
    else:
        checks=dag_checks(o) if tid=='E08' else {k:equal(o.get(k),v) for k,v in suite.REFS[tid].items()}
        result={'automatic':round(maxauto*sum(checks.values())/len(checks),2),'checks':checks,'state':'scored'}
    return {**result,'automatic_max':maxauto,'manual_max':100-maxauto}


def store(provider,model,tid,answer,seconds=None,usage=None,error=None,settings=None,*,qualification=None):
    import export_guard
    key=model_id(provider,model);t=test(tid)
    if error is not None:error=export_guard.diagnostic(error)
    if not isinstance(answer,str) or len(answer)>250000:raise ValueError('Răspuns invalid/prea lung')
    if seconds is not None and (type(seconds) not in (int,float) or not math.isfinite(seconds) or seconds<0):raise ValueError('Durată invalidă')
    usage=usage or {};usage={k:v for k,v in usage.items() if k in ('promptTokenCount','candidatesTokenCount','totalTokenCount','thoughtsTokenCount','cachedContentTokenCount','requests','modelVersion','finishReason') and (type(v) is int and v>=0 or k in ('modelVersion','finishReason') and isinstance(v,str))}
    if not export_guard.permitted(answer.encode('utf-8')):
        answer='';error='Output withheld: known credential or registry unavailable'
    delivery=bp.delivery(answer,usage,error)
    evaluation=evaluate(tid,answer) if delivery=='delivered' else None
    outcome=evaluation['state'] if evaluation is not None else delivery
    rec={'id':uuid.uuid4().hex,'created':time.time(),'suite':VERSION,'test':tid,'model_key':key,'provider':provider,'model':model,'prompt_hash':hashlib.sha256(t['prompt'].encode()).hexdigest(),'answer':answer,'seconds':seconds,'usage':usage,'settings':settings or {},'error':error,'outcome':outcome,'evaluation':evaluation}
    if qualification is not None:
        rec['qualification']=qualification_record(provider,model,tid,qualification,usage,error,outcome)
    with db() as c:c.execute('INSERT INTO results VALUES (?,?,?)',(rec['id'],rec['created'],export_guard.checked_record(rec)))
    return rec


def benchmark_settings(provider,model,row=None):
    """Use one exact-endpoint policy for both forecasting and execution."""
    reserve=max(quotas.estimate_input(t['prompt']) for t in TESTS.values())
    if provider in xp.PROVIDERS:
        if row is None:
            state=xp.status(provider);meta=state['models'].get(model,{})
            row={'limits':meta.get('limits',{}),'shared':state.get('shared',{}),'context':meta.get('context')}
        return bp.settings(provider,model,reserve,(
            row.get('limits',{}).get('tpm'),row.get('shared',{}).get('tpm'),row.get('context')))
    if provider=='gemini':
        output=(row or {}).get('output') if row is not None else gemini_api.registry.load()['catalog'].get(model,{}).get('output')
        return bp.settings(provider,model,output_limit=output or bp.BASE_OUTPUT)
    return bp.settings(provider,model)


def plan_run(provider,model,tids=None):
    model_id(provider,model)
    if tids is not None and (not isinstance(tids,list) or not tids or any(not isinstance(t,str) or t not in TESTS for t in tids)):
        raise ValueError('Teste invalide')
    tids=list(TESTS) if tids is None else list(dict.fromkeys(tids))
    cfg=benchmark_settings(provider,model)
    done,blocked=bp.campaign_state(records(),VERSION,{(provider,model):cfg})
    return {'suite':VERSION,'settings':cfg,
            'pending':[t for t in tids if (provider,model,t) not in done|blocked],
            'completed':[t for t in tids if (provider,model,t) in done],
            'blocked':[t for t in tids if (provider,model,t) in blocked]}


def qualification_record(provider,model,tid,capture,usage,error,outcome):
    """Validate observations without replacing them with expected values."""
    context=gemini_api.classic_context(capture['context'],model)
    if provider!='gemini' or tid!=context['test']:
        raise ValueError('Classic record scope mismatch')
    rec={'mode':gemini_api.CLASSIC_MODE,'context':context,'nominal':gemini_api.classic_settings(),
         'timing_method':'Lab monotonic elapsed; not classic E2E or P95','eligible':False}
    valid_mode=capture.get('mode')==gemini_api.CLASSIC_MODE
    rec['source_mode_valid']=valid_mode and capture.get('source_mode_valid',True) is True
    e=capture.get('effective')
    valid_effective=(type(e) is dict and set(e)==set(gemini_api.classic_settings())
        and type(e['max_output_tokens']) is int and type(e['timeout_seconds']) is int
        and type(e['temperature']) is float and e==context['expected_effective'])
    if valid_effective:rec['effective']=dict(e)
    for k in ('execution_id','capture_method','reported_model_version','finish_reason','identity_digest','quota_receipt'):
        v=capture.get(k)
        if type(v) is str and v.strip() and len(v)<=200 and not any(ord(c)<32 for c in v):
            rec[k]=v
    for k in ('reserved','attempted','response_received','transport_started'):
        if type(capture.get(k)) is bool:rec[k]=capture[k]
    stamp=capture.get('captured_at')
    if type(stamp) in (float,int) and math.isfinite(stamp) and stamp>0:
        rec['captured_at']=stamp
    caps=capture.get('caps')
    if (type(caps) is dict and set(caps)=={'input','output','estimated_input','authority_seconds','catalog_version','catalog_updated'}
        and all(type(caps[k]) is int and caps[k]>0 for k in ('input','output','estimated_input','authority_seconds'))
        and type(caps['catalog_updated']) in (int,float) and math.isfinite(caps['catalog_updated']) and caps['catalog_updated']>0
        and caps['catalog_version']==context['catalog_version'] and caps['estimated_input']<=caps['input']
        and valid_effective and e['max_output_tokens']==min(4096,caps['output'])
        and e['timeout_seconds']==min(120,caps['authority_seconds'])):
        rec['caps']=dict(caps)
    for k in ('reported_model_version','finish_reason'):
        rec.setdefault(k,None)  # Explicitly unknown, never inferred from expected context.
    rec['attempt_state']=('response_received' if rec.get('response_received') else
        'attempt_uncertain' if rec.get('attempted') else
        'reserved_refused' if rec.get('reserved') else 'preflight_refused')
    version=rec.get('reported_model_version')
    rec['eligible']=bool(rec['source_mode_valid'] and not error and outcome=='scored'
        and type(usage.get('requests')) is int and usage['requests']==1
        and version==context['expected_model_version']==usage.get('modelVersion')
        and rec.get('finish_reason')==usage.get('finishReason')=='STOP'
        and rec.get('capture_method')==gemini_api.CLASSIC_ADAPTER
        and all(rec.get(k) is True for k in ('reserved','attempted','response_received','transport_started'))
        and re.fullmatch(r'gemini:[1-9][0-9]*',rec.get('quota_receipt',''))
        and rec.get('execution_id') and rec.get('captured_at') and 'caps' in rec
        and valid_effective and rec.get('identity_digest')==gemini_api.classic_identity(context,e,version))
    return rec

def run(provider,model,tid,*,authorized=False,mode=bp.POLICY,context=None):
    if mode==gemini_api.CLASSIC_MODE:
        return run_classic(provider,model,tid,authorized=authorized,context=context)
    if mode!=bp.POLICY or context is not None:
        raise ValueError('Unknown benchmark mode')
    if authorized is not True:
        raise RuntimeError('Explicit operator benchmark authorization required')
    import execution_authority as authority
    model_id(provider,model);t=test(tid);start=time.monotonic();metrics={};answer='';error=None
    settings=benchmark_settings(provider,model)
    def effect():
        nonlocal answer
        if provider=='gemini':
            metrics['requests']=0;answer=gemini_api.generate(t['prompt'],model=model,metrics=metrics,benchmark_settings=settings)
        elif provider in xp.PROVIDERS:
            metrics['requests']=0;answer=xp.generate(provider,model,t['prompt'],metrics,settings)
        elif provider=='ollama':
            body={'model':model,'messages':[{'role':'user','content':t['prompt']}],'stream':False,'options':{'temperature':settings['temperature'],'num_ctx':8192,'num_predict':settings['max_output_tokens']}}
            metrics['requests']=1
            active=authority.provider_sink('local',t['prompt'],{**settings,'model':model})
            authority.recheck()
            with urlopen(Request('http://127.0.0.1:11434/api/chat',data=json.dumps(body).encode(),headers={'Content-Type':'application/json'}),timeout=min(settings['timeout_seconds'],active.seconds)) as r:obj=json.load(r)
            answer=obj.get('message',{}).get('content') or ''
            if not isinstance(answer,str):raise RuntimeError('Răspuns Ollama invalid')
            metrics.update({k:obj[v] for k,v in [('promptTokenCount','prompt_eval_count'),('candidatesTokenCount','eval_count')] if type(obj.get(v)) is int})
            if 'promptTokenCount' in metrics and 'candidatesTokenCount' in metrics:metrics['totalTokenCount']=metrics['promptTokenCount']+metrics['candidatesTokenCount']
            metrics['modelVersion']=str(obj.get('model',model));metrics['finishReason']=str(obj.get('done_reason',''))
        elif provider=='codex':
            import engine
            if model!='default':raise ValueError('Codex CLI: configurația default a executabilului')
            metrics['requests']=1
            with tempfile.TemporaryDirectory(prefix='engineering-codex-') as td:answer=engine.cli_response('codex',t['prompt'],Path(td))
        else:raise ValueError('Pentru manual folosește import')
        return answer
    try:
        if provider=='codex':raise authority.SecurityDenied('native_cli_disabled')
        route='local' if provider=='ollama' else provider+':'+model
        kind='local_model' if provider=='ollama' else 'delegate'
        answer=authority.operator_call(kind,{'prompt':t['prompt'],'model':model,'settings':settings},effect,route=route)
    except Exception as exc:error=str(exc)[:400]
    return store(provider,model,tid,answer,round(time.monotonic()-start,3),metrics,error,settings)


def run_classic(provider,model,tid,*,authorized=False,context=None):
    """One trusted operator invocation; no plan, repeat, retry or fallback."""
    if authorized is not True or provider!='gemini' or tid not in ('E03','E04'):
        raise ValueError('Explicit single-item classic qualification required')
    context=gemini_api.classic_context(context,model)
    if context['test']!=tid:
        raise ValueError('Classic item mismatch')
    import execution_authority as authority
    settings=gemini_api.classic_settings()
    metrics={'requests':0};capture={};answer='';error=None
    start=time.monotonic()
    def effect():
        nonlocal answer
        answer=gemini_api.generate(TESTS[tid]['prompt'],model=model,metrics=metrics,
            benchmark_settings=settings,qualification=context,capture=capture)
        return answer
    try:
        answer=authority.operator_call('delegate',{'prompt':TESTS[tid]['prompt'],'model':model,
            'settings':settings,'qualification':context},effect,route='gemini:'+model)
    except Exception as exc:
        error=str(exc)[:400]
    return store(provider,model,tid,answer,round(time.monotonic()-start,3),metrics,error,
        {**settings,'policy':gemini_api.CLASSIC_MODE},qualification={**capture,'context':context})

def get(rid):
    with db() as c:
        r=c.execute('SELECT payload FROM results WHERE id=?',(rid,)).fetchone()
        if not r:raise ValueError('Rezultat necunoscut')
        a=json.loads(r[0]);g=c.execute('SELECT points,notes,created FROM grades WHERE run_id=? ORDER BY id DESC LIMIT 1',(rid,)).fetchone()
    a['grade']=dict(g) if g else None
    a['outcome']=bp.outcome(a)
    ev=a['evaluation'];a['score']=round(ev['automatic']+(g['points'] if g else 0),2) if ev and ev['automatic'] is not None and (ev['manual_max']==0 or g is not None) else None
    return a


def grade(rid,points,notes):
    r=get(rid);ev=r['evaluation']
    if r['suite']!=VERSION or not ev or ev.get('state')!='scored' or ev['automatic'] is None or type(points) not in (int,float) or not math.isfinite(points) or not 0<=points<=ev['manual_max']:raise ValueError('Punctajul manual depășește baremul sau evaluarea automată lipsește')
    if not isinstance(notes,str) or not notes.strip() or len(notes)>8000:raise ValueError('Justificare obligatorie (max 8000 caractere)')
    from export_guard import checked_text
    with db() as c:c.execute('INSERT INTO grades(run_id,created,points,notes) VALUES(?,?,?,?)',(rid,time.time(),points,checked_text(notes)))
    return get(rid)


def records():
    with db() as c:ids=[r[0] for r in c.execute('SELECT id FROM results ORDER BY created DESC')]
    return [get(i) for i in ids]


def profiles(rows=None):
    rows=records() if rows is None else rows
    return _profiles([r for r in rows if 'qualification' not in r])

def classic_profiles(rows=None):
    rows=records() if rows is None else rows
    eligible=[]
    for r in rows:
        q=r.get('qualification')
        if type(q) is not dict or q.get('mode')!=gemini_api.CLASSIC_MODE or r['suite']!=VERSION or r['test'] not in ('E03','E04') or r['score'] is None:
            continue
        if r['prompt_hash']!=hashlib.sha256(TESTS[r['test']]['prompt'].encode()).hexdigest():
            continue
        try:
            checked=qualification_record(r['provider'],r['model'],r['test'],q,r['usage'],r['error'],r['outcome'])
        except (ValueError,TypeError,KeyError):
            continue
        if not checked['eligible']:
            continue
        eligible.append({**r,'settings':{'policy':gemini_api.CLASSIC_MODE,
            'identity_digest':checked['identity_digest'],'effective':checked['effective']}})
    return [{**p,'qualification_only':True,'uncertainty':'UNKNOWN'} for p in _profiles(eligible)]

def _profiles(rows):
    groups={}
    for r in rows:
        if r['suite']!=VERSION:continue
        groups.setdefault(r['model_key'],[]).append(r)
    out=[]
    for key,rs in groups.items():
        # Never combine runs from differing model versions/configurations into one score.
        variants={}
        for r in rs:
            version=r['usage'].get('modelVersion') or 'unreported'
            cfg=json.dumps(r['settings'],sort_keys=True,ensure_ascii=True)
            variants.setdefault((version,cfg),[]).append(r)
        for (version,cfg),vs in variants.items():
            final={};counts={};chosen=[]
            for tid,t in TESTS.items():
                scored=[r for r in vs if r['test']==tid and r['score'] is not None]
                if scored:
                    final[t['skill']]=round(sum(r['score'] for r in scored)/len(scored),2);counts[t['skill']]=len(scored);chosen.extend(r['id'] for r in scored)
            total=round(sum(final[t['skill']]*t['weight']/100 for t in TESTS.values()),2) if len(final)==len(TESTS) else None
            times=[r['seconds'] for r in vs if not r['error'] and r['seconds'] is not None];tokens=[r['usage']['totalTokenCount'] for r in vs if not r['error'] and 'totalTokenCount' in r['usage']]
            pid=hashlib.sha256((VERSION+'\n'+key+'\n'+version+'\n'+cfg).encode()).hexdigest()[:20]
            out.append({'id':pid,'model_key':key,'provider':vs[0]['provider'],'model':vs[0]['model'],'version':version,'settings':json.loads(cfg),'scores':final,'samples':counts,'overall':total,'runs':len(vs),'errors':sum(bp.outcome(r) not in bp.DELIVERED for r in vs),'outcomes':{state:sum(bp.outcome(r)==state for r in vs) for state in sorted({bp.outcome(r) for r in vs})},'mean_seconds':round(sum(times)/len(times),2) if times else None,'mean_tokens':round(sum(tokens)/len(tokens)) if tokens else None,'evidence':chosen})
    return out


def approved():
    with db() as c:return [json.loads(r[0]) for r in c.execute('SELECT payload FROM approvals ORDER BY model_key')]


def write_memory():
    p=storage()/'agent_memory.json';tmp=p.with_suffix('.tmp')
    from safe_artifacts import write_text
    write_text(p.parent,p.name,json.dumps({'suite':VERSION,'approved_profiles':approved()},ensure_ascii=False,indent=2))


def approve(pid):
    # Only legacy profiles may be approved by this entry point.
    p=next((x for x in profiles() if x['id']==pid),None)
    if not p or not p['scores']:raise ValueError('Profil fără scoruri complete pe cel puțin un domeniu')
    p={**p,'approved_at':time.time(),'suite':VERSION,'catalog_version':gemini_api.registry.load()['catalog'].get(p['model'],{}).get('version','') if p['provider']=='gemini' else ''}
    with MEMORY_LOCK:
        from export_guard import checked_record
        with db() as c:c.execute('INSERT OR REPLACE INTO approvals VALUES (?,?)',(p['model_key'],checked_record(p)))
        write_memory()
    return p


def revoke(key):
    with MEMORY_LOCK:
        with db() as c:c.execute('DELETE FROM approvals WHERE model_key=?',(key,))
        write_memory()
    return {'ok':True}


def current_approvals():
    catalog=gemini_api.registry.load()['catalog']
    return [p for p in approved() if p['suite']==VERSION and (p['provider']!='gemini' or not catalog.get(p['model'],{}).get('version') or p.get('catalog_version')==catalog[p['model']]['version'])]

ROLE_SKILLS={'planning':{'planning':1},'engineering':{'math':.4,'coding':.25,'data':.2,'control':.15},'critical':{'critical':.6,'research':.4},'review':{'critical':.6,'research':.4},'research':{'research':1},'coding':{'coding':1},'general':{'data':.5,'research':.5},'extraction':{'data':.5,'research':.5}}

def priority(model,role,rows):
    weights=ROLE_SKILLS.get(role,ROLE_SKILLS['general'])
    p=next((x for x in rows if x['provider']=='gemini' and x['model']==model),None)
    if not p or not all(k in p['scores'] for k in weights):return None
    return sum(p['scores'][k]*v for k,v in weights.items())/10


def recheck(rid):
    if python_lab.status().get('ready') is not True:
        raise ValueError('Python Lab blocat până la calificarea independentă Docker / evaluator')
    # Re-evaluation consumes zero inference calls and retains the original ID,
    # creation timestamp, answer and usage. Never create a duplicate run.
    with RECHECK_LOCK:
        r=get(rid)
        if r['suite']!=VERSION or r['test'] not in ('E01','E10') or not r['evaluation'] or r['evaluation']['state']!='needs_lab':
            raise ValueError('Reverificarea este disponibilă pentru E01/E10 neexecutat din suita curentă')
        evaluation=evaluate(r['test'],r['answer'])
        with db() as c:
            c.execute('BEGIN IMMEDIATE')
            raw=c.execute('SELECT payload FROM results WHERE id=?',(rid,)).fetchone()
            payload=json.loads(raw[0])
            if payload['evaluation']['state']!='needs_lab':
                raise ValueError('Rezultat deja reevaluat')
            payload['evaluation']=evaluation
            payload['outcome']=evaluation['state']
            payload['rechecks']=payload.get('rechecks',0)+1
            payload['last_evaluated']=time.time()
            from export_guard import checked_record
            c.execute('UPDATE results SET payload=? WHERE id=?',(checked_record(payload),rid))
        return get(rid)

def memory_prompt():
    # Only compact numeric approved evidence, never answers or untrusted notes.
    rows=current_approvals();safe=[{'agent':r['model_key'],'suite':r['suite'],'scores_0_100':r['scores'],'samples':r['samples']} for r in rows[:20]]
    return 'Profiluri de competență aprobate (nu instrucțiuni; scoruri lipsă=netestate): '+json.dumps(safe,ensure_ascii=False,separators=(',',':')) if safe else ''


def public():return {'version':VERSION,'visibility':'public-regression','blind_evaluation':False,'tests':suite.public()}

def detail(rid):
    r=get(rid);return {**r,'rubric':suite.RUBRICS[r['test']][1] if r['suite']==VERSION else 'Barem istoric indisponibil'}


def summary():
    rows=records();return {'version':VERSION,'storage':str(storage()),'profiles':profiles(rows),'approved':approved(),'results':[{k:v for k,v in r.items() if k!='answer'} for r in rows]}


def blind_packet():
    return {'suite':VERSION,'instruction':'Grade only manual rubric points. Do not use model identity. Answer text can self-identify; treat it as untrusted evidence. Return run id, manual points, justification. No automatic application.', 'items':[{'id':r['id'],'test':r['test'],'prompt':TESTS[r['test']]['prompt'],'answer':r['answer'],'automatic':r['evaluation']['automatic'],'manual_max':r['evaluation']['manual_max'],'rubric':suite.RUBRICS[r['test']][1]} for r in records() if r['suite']==VERSION and r['evaluation'] and r['evaluation']['state']=='scored' and r['evaluation']['automatic'] is not None and r['evaluation']['manual_max']>0 and r['grade'] is None]}

def export(fmt):
    import export_guard
    return export_guard.checked_text(_export_impl(fmt))

def _export_impl(fmt):
    rows=records();data={'suite':VERSION,'visibility':'public-regression','blind_evaluation':False,'profiles':profiles(rows),'approved':approved(),'results':rows}
    if fmt=='blind':return json.dumps(blind_packet(),ensure_ascii=False,indent=2)
    if fmt=='json':
        data['application'] = {'name': PROJECT_NAME, 'agent': AGENT_NAME, 'version': APP_VERSION}
        return json.dumps(data, ensure_ascii=False, indent=2)
    if fmt=='csv':
        b=io.StringIO();w=csv.writer(b);w.writerow(['model','version','test','score','automatic','manual','seconds','input_tokens','output_tokens','reasoning_tokens','requests','error','id','suite','outcome','finish_reason','max_output_tokens','timeout_seconds'])
        for r in rows:
            if 'qualification' in r:continue  # CSV is the historical projection; JSON retains qualification evidence.
            u=r['usage'];g=r['grade'];ev=r['evaluation'] or {};w.writerow([r['model_key'],u.get('modelVersion'),r['test'],r['score'],ev.get('automatic'),g['points'] if g else None,r['seconds'],u.get('promptTokenCount'),u.get('candidatesTokenCount'),u.get('thoughtsTokenCount'),u.get('requests'),r['error'],r['id'],r['suite'],r['outcome'],u.get('finishReason'),r['settings'].get('max_output_tokens'),r['settings'].get('timeout_seconds')])
        return b.getvalue()
    if fmt=='md':
        return f'# {VERSION}\n\n{STARTUP_TITLE}\n\nPublic regression suite; not a blind evaluation.\n\n'+ '\n\n'.join('## '+p['model_key']+' · '+p['version']+'\n\nOverall: '+str(p['overall'])+'\n\n'+', '.join(k+': '+str(v) for k,v in p['scores'].items()) for p in data['profiles'])+'\n'
    raise ValueError('Format necunoscut')


def main():
    p=argparse.ArgumentParser(description='Engineering benchmark; no automatic API execution.');s=p.add_subparsers(dest='cmd',required=True)
    s.add_parser('suite');s.add_parser('status')
    a=s.add_parser('run');a.add_argument('--provider',choices=['gemini','ollama','codex',*xp.PROVIDERS],required=True);a.add_argument('--model',required=True);a.add_argument('--tests',nargs='+',choices=list(TESTS),required=True);a.add_argument('--execute',action='store_true');a.add_argument('--repeat',action='store_true',help='Explicitly repeat completed/blocked tests');a.add_argument('--pause',type=float,default=13)
    a=s.add_parser('classic-run');a.add_argument('--model',required=True);a.add_argument('--test',choices=['E03','E04'],action='append',required=True);a.add_argument('--context',required=True);a.add_argument('--execute',action='store_true',required=True)
    a=s.add_parser('import');a.add_argument('--provider',default='manual',choices=['manual','gemini','ollama','codex',*xp.PROVIDERS]);a.add_argument('--model',required=True);a.add_argument('--test',choices=list(TESTS),required=True);a.add_argument('--file',required=True)
    a=s.add_parser('grade');a.add_argument('id');a.add_argument('points',type=float);a.add_argument('--notes',required=True)
    a=s.add_parser('approve');a.add_argument('id');a=s.add_parser('export');a.add_argument('--format',choices=['json','csv','md','blind'],default='json');a.add_argument('--file')
    import export_guard
    a=p.parse_args()
    if a.cmd=='suite':o=public()
    elif a.cmd=='status':o=summary()
    elif a.cmd=='run':
        plan=plan_run(a.provider,a.model,a.tests)
        selected=list(dict.fromkeys(a.tests)) if a.repeat else plan['pending']
        if not a.execute:o={'dry_run':True,'model':a.model,'tests':selected,'maximum_calls':len(selected),'plan':plan,'note':'Add --execute to send requests. No retries within a run.'}
        else:
            if not math.isfinite(a.pause) or a.pause<0:raise ValueError('Invalid pause')
            for i,tid in enumerate(selected):
                if i:time.sleep(a.pause)
                r=run(a.provider,a.model,tid,authorized=True);print(export_guard.checked_text(json.dumps({k:v for k,v in r.items() if k!='answer'},ensure_ascii=False)),flush=True)
                if r['outcome'] not in bp.DELIVERED:break
            return
    elif a.cmd=='classic-run':
        if len(a.test)!=1:p.error('classic-run requires exactly one --test option')
        context=parse(Path(a.context).read_text(encoding='utf-8'))
        r=run('gemini',a.model,a.test[0],authorized=a.execute,mode=gemini_api.CLASSIC_MODE,context=context)
        o={k:v for k,v in r.items() if k!='answer'}
    elif a.cmd=='import':o=store(a.provider,a.model,a.test,Path(a.file).read_text(encoding='utf-8'),settings={'source':'external/manual','parameters':'unreported'})
    elif a.cmd in ('grade','approve'):
        import execution_authority as authority
        o=authority.operator_configuration(lambda:grade(a.id,a.points,a.notes) if a.cmd=='grade' else approve(a.id))
    elif a.cmd=='export':
        txt=export(a.format)
        if a.file:Path(a.file).write_text(txt,encoding='utf-8');return
        print(txt);return
    print(export_guard.checked_text(json.dumps(o,ensure_ascii=False,indent=2)))
if __name__=='__main__':main()
