"""Read-only benchmark capacity forecast and exact-endpoint campaign runner.
All budgets are local estimates, never a promise of account entitlements.
"""
import argparse, json, math, time, shutil, http.client
import external_providers as xp
import intelligence_lab as il
import benchmark_policy as bp
import gemini_api as g
import quotas
from secure_http import local_inventory
from security_control import SecurityDenied

MAX_OUT=bp.EXTENDED_OUTPUT
# Explicit equivalences, not fuzzy names or claims of identical inference.
GROUPS={
 'GPT-OSS 120B':{'openai/gpt-oss-120b','@cf/openai/gpt-oss-120b'},
 'GPT-OSS 20B':{'openai/gpt-oss-20b','@cf/openai/gpt-oss-20b'},
 'Qwen 3.8 27B':{'qwen/qwen3.8-27b','@cf/qwen/qwen3.8-27b'},
 'Gemma 4 31B':{'gemma-4-31b-it','google/gemma-4-31b-it:free'},
 'Gemma 4 26B A4B':{'gemma-4-26b-a4b-it','google/gemma-4-26b-a4b-it:free','@cf/google/gemma-4-26b-a4b-it'},
 'Nemotron 3 Ultra':{'nvidia/nemotron-3-ultra-550b-a55b','nvidia/nemotron-3-ultra-550b-a55b:free'},
 'Nemotron 3 Nano Omni':{'nvidia/nemotron-3-nano-omni-30b-a3b-reasoning','nvidia/nemotron-3-nano-omni-30b-a3b-reasoning:free'},
 'Nemotron 3.5 Lightning':{'nvidia/nemotron-3.5-lightning-30b-a3b','nvidia/nemotron-3.5-lightning:free'},
 'Nemotron 3.5 Super VL':{'nvidia/nemotron-3.5-super-vl-120b-a12b','nvidia/nemotron-3.5-super-vl:free'},
}

def group(p,m):return next((k for k,v in GROUPS.items() if m in v),p+':'+m)

def inventory():
    out=[]
    for p,s in xp.all_status().items():
        for m,v in s['models'].items():
            if not v.get('enabled') or not v.get('present'):continue
            reason='' if s['configured'] and v.get('candidate') and v.get('zero_price') is not False else 'specializat / neeligibil / neconectat'
            out.append(dict(provider=p,model=m,limits=v['limits'],usage=v['usage'],shared=({**s['shared'],'rpd':min(s['shared'].get('rpd') or s['safety_calls'],s['safety_calls']),'rpm':min(s['shared'].get('rpm') or 30,30)} if s.get('safety_calls') else s['shared']),shared_usage=s['usage'],safety_calls=s.get('safety_calls',0),neurons=v.get('neuron_reserve',0),reason=reason,scope='text' if v.get('candidate') else 'specialized',context=v.get('context'),telemetry=v.get('telemetry',{}),cooldown=max(0,v.get('telemetry',{}).get('cooldown_until',0)-time.time())))
    s=g.status()
    if s['configured']:
        for q in s['quotas']:
            m=q['model'];meta=s['registry']['catalog'].get(m,{})
            if m not in s['enabled']:continue
            reason='model neeligibil / cote zero' if not all(q['limits']) or (meta and (not meta.get('present') or not meta.get('candidate') or meta.get('alias'))) else ''
            if s['registry'].get('updated') and not meta:reason='model absent din catalog'
            out.append(dict(provider='gemini',model=m,limits=dict(zip(('rpm','tpm','rpd'),q['limits'])),usage={'rpm':q['rpm'],'tpm':q['tpm'],'rpd':q['rpd']+q['external']},shared={},shared_usage={},neurons=0,reason=reason,context=meta.get('input'),output=meta.get('output'),cooldown=q['cooldown_seconds']))
    try:
        models=local_inventory()['models']
        if not isinstance(models,list):raise ValueError('Invalid local inventory')
        for m in models:
            if not isinstance(m,dict) or not isinstance(m.get('name'),str) or not m['name']:
                continue
            if 'embed' in m['name'].lower():continue
            out.append(dict(provider='ollama',model=m['name'],limits={},usage={},shared={},shared_usage={},neurons=0,reason='',context=8192))
    except (http.client.IncompleteRead,OSError,ValueError,KeyError,TypeError,SecurityDenied):
        # Do not parse IncompleteRead.partial; inventory is all-or-nothing.
        pass
    if shutil.which('codex'):out.append(dict(provider='codex',model='default',limits={},usage={},shared={},shared_usage={},neurons=0,reason='cotă abonament necuantificată; separat',scope='separate',context=None))
    return out

def effective_limits(row):
    limits=dict(row['limits']); used=row['usage']
    for k,v in row.get('telemetry',{}).items():
        if k not in ('rpd','tpm'):continue
        # Cap by observed API remaining; never enlarge configured budget.
        # TPM is enforced at runtime; do not treat a depleted minute as a permanent cap.
        if k=='rpd':
            n=used.get(k,0)+v['remaining'];limits[k]=min(limits[k],n) if limits.get(k) else n
    return limits

def cost(row,tid):
    n=quotas.estimate_input(il.TESTS[tid]['prompt']);p=row['provider']
    output=il.benchmark_settings(p,row['model'],row).get('max_output_tokens',bp.BASE_OUTPUT)
    tokens=n if p=='gemini' else n+output
    neurons=xp.neuron_budget(row['model'],n,output,row.get('neurons',0)) if p=='cloudflare' else 0
    return {'rpm':1,'rpd':1,'monthly':1,'tpm':tokens,'tpd':tokens,'neurons':neurons}

def budget(lim,used,inc,minute=False):
    fields=('rpm','tpm') if minute else ('rpd','tpd','monthly','neurons')
    options=[(max(0,int(lim[k])-int(used.get(k,0)))//inc[k],k) for k in fields if lim.get(k) and inc.get(k)]
    return min(options) if options else (None,None)

def feasible(row,inc):
    if row['reason']:return False,row['reason']
    if row['provider']=='cloudflare' and not inc['neurons']:return False,'rezervă Neurons neconfirmată'
    if type(row['context']) is int and row['context']>0 and inc['tpm']>row['context']:return False,'context insuficient'
    for lim in (row['limits'],row['shared']):
        for k in ('rpm','tpm','rpd','tpd','monthly','neurons'):
            if lim.get(k) and inc[k]>lim[k]:return False,'un apel depășește '+k
    return True,''

def forecast(rows=None,tests=None,headroom=10,completed=None):
    if type(headroom) is not int or not 0<=headroom<=90:raise ValueError('Rezervă 0–90%')
    tests=list(il.TESTS) if tests is None else list(dict.fromkeys(tests))
    if not tests or any(t not in il.TESTS for t in tests):raise ValueError('Teste invalide')
    rows=inventory() if rows is None else rows
    expected={(r['provider'],r['model']):il.benchmark_settings(r['provider'],r['model'],r) for r in rows}
    exhausted=set()
    if completed is None:
        completed,exhausted=bp.campaign_state(il.records(),il.VERSION,expected)
    results=[];by={};shared={};model_used={};model_lim={};shared_lim={}
    def usable(lim):return {k:max(1,math.floor(v*(100-headroom)/100)) if v and k not in ('rpm','tpm') else v for k,v in lim.items()}
    for r in rows:
        p,m=r['provider'],r['model'];key=p+':'+m
        if p not in shared:shared[p]=dict(r['shared_usage']);shared_lim[p]=usable(r['shared'])
        model_used[key]=dict(r['usage']);model_lim[key]=usable(effective_limits(r))
        costs=[cost(r,t) for t in tests]
        feasibility=[feasible(r,c) for c in costs]
        allowed=[c for c,(ok,_) in zip(costs,feasibility) if ok]
        chosen=allowed or costs
        worst={k:max(c[k] for c in chosen) for k in costs[0]}
        ok=bool(allowed);reason='' if ok else feasibility[0][1]
        ds=[budget(model_lim[key],r['usage'],worst),budget(shared_lim[p],r['shared_usage'],worst)]
        ds=[x for x in ds if x[0] is not None];cap,lim=min(ds) if ds else (None,None)
        mins=[budget(l,{},worst,True)[0] for l in (r['limits'],r['shared'])];mins=[x for x in mins if x is not None]
        if mins and cap is not None:cap=min(cap,min(mins)*1440)
        if r.get('telemetry',{}).get('rpd',{}).get('remaining')==0:ok=False;reason='RPD raportat epuizat'
        if ok and cap is None and p!='ollama':ok=False;reason='nu există buget finit confirmat'
        if not ok:cap=0
        pending=[t for t in tests if (p,m,t) not in completed] if r.get('scope','text')=='text' else []
        rec={**r,'key':key,'group':group(p,m),'reason':reason,'max_tokens_reserved':worst['tpm'],'output_tokens_reserved':expected[(p,m)].get('max_output_tokens'),'timeout_seconds':expected[(p,m)].get('timeout_seconds'),'retry_exhausted':sum((p,m,t) in exhausted for t in pending),'neurons_reserved':worst['neurons'],'neuron_rate_source':('published + manual floor' if m in xp.CF_NEURONS else 'manual only') if p=='cloudflare' else None,'max_calls_budget':cap,'limiting':lim,'max_calls_per_minute':min(mins) if mins else None,'pending':len(pending),'done':len(tests)-len(pending) if r.get('scope','text')=='text' else 0,'planned':0}
        results.append(rec);by[key]=rec
        if ok and (cap is not None or p=='ollama'):rec['_pending']=[t for t in pending if (p,m,t) not in exhausted]
    # Round-robin across endpoints by test round, shared budgets decremented exactly once.
    jobs=[]
    for tid in tests:
        for rec in results:
            if tid not in rec.get('_pending',[]):continue
            p,key=rec['provider'],rec['key'];inc=cost(rec,tid)
            if not feasible(rec,inc)[0]:continue
            def fits(l,u):return all(not l.get(k) or u.get(k,0)+inc[k]<=l[k] for k in ('rpd','tpd','monthly','neurons'))
            if not fits(model_lim[key],model_used[key]) or not fits(shared_lim[p],shared[p]):continue
            if rec['max_calls_per_minute'] is not None and rec['planned']>=rec['max_calls_per_minute']*1440:continue
            for u in (model_used[key],shared[p]):
                for k in inc:u[k]=u.get(k,0)+inc[k]
            rec['planned']+=1;jobs.append({'provider':p,'model':rec['model'],'test':tid,'cost':inc})
    groups={}
    for r in results:
        r.pop('_pending',None);groups.setdefault(r['group'],[]).append(r['key'])
    group_summary=[]
    for name,keys in groups.items():
        if len(keys)<2:continue
        members=[by[k] for k in keys];caps={}
        for r in members:
            if r['max_calls_budget'] is not None:caps[r['provider']]=max(caps.get(r['provider'],0),r['max_calls_budget'])
        group_summary.append({'name':name,'routes':keys,'combined_exclusive_budget_estimate':sum(caps.values()) if len(caps)==len({r['provider'] for r in members}) else None,'planned':sum(r['planned'] for r in members),'pending':sum(r['pending'] for r in members)})
    return {'suite':il.VERSION,'tests':tests,'headroom':headroom,'max_output_tokens':max((s.get('max_output_tokens',0) for s in expected.values()),default=bp.BASE_OUTPUT),'retry_exhausted':sum(r['retry_exhausted'] for r in results),'rows':results,'groups':{k:v for k,v in groups.items() if len(v)>1},'group_summary':group_summary,'jobs':jobs,'planned':len(jobs),'pending':sum(r['pending'] for r in results),'provider_plan':{p:sum(j['provider']==p for j in jobs) for p in shared},'note':'Buget local, estimări conservatoare; fără apeluri cloud de generare. Cotele lunare și zilnice nu se adună. Cap per model presupune folosirea exclusivă a cotei comune. Planul distribuie cota comună între modele.'}

def execute(max_calls,headroom):
    if not 1<=max_calls<=1000:raise ValueError('max-calls 1..1000')
    plan=forecast(headroom=headroom);blocked=set();count=0
    for j in plan['jobs']:
        p,m,t=j['provider'],j['model'],j['test'];key=(p,m)
        if count>=max_calls:break
        if key in blocked:continue
        # Re-evaluate current ledger before every test. Do not retry failed generation.
        rs=inventory();r=next((x for x in rs if (x['provider'],x['model'])==key),None)
        if not r:continue
        inc=cost(r,t)
        if not feasible(r,inc)[0]:blocked.add(key);continue
        def fits_now(r,minute=True):
            fields=('rpm','tpm') if minute else ('rpd','tpd','monthly','neurons')
            if minute and r.get('telemetry',{}).get('tpm',{}).get('remaining',10**12)<inc['tpm']:return False
            if not minute and r.get('telemetry',{}).get('rpd',{}).get('remaining',10**12)<1:return False
            return all(not l.get(k) or u.get(k,0)+inc[k]<=(l[k] if minute else max(1,math.floor(l[k]*(100-headroom)/100))) for l,u in ((r['limits'],r['usage']),(r['shared'],r['shared_usage'])) for k in fields)
        if not fits_now(r,False):blocked.add(key);continue
        if r.get('cooldown') or not fits_now(r):
            # At most one bounded wait for local minute windows, no request sent.
            time.sleep(61)
            r=next((x for x in inventory() if (x['provider'],x['model'])==key),None)
            if not r or r.get('cooldown') or not fits_now(r) or not fits_now(r,False):blocked.add(key);continue
        result=il.run(p,m,t,authorized=True);count+=1
        import export_guard
        print(export_guard.checked_text(json.dumps({k:v for k,v in result.items() if k!='answer'},ensure_ascii=False)),flush=True)
        if result.get('error') or result.get('outcome','scored') not in bp.DELIVERED:blocked.add(key)
    return count

if __name__=='__main__':
    a=argparse.ArgumentParser();a.add_argument('command',choices=['plan','run']);a.add_argument('--headroom',type=int,default=10);a.add_argument('--max-calls',type=int,default=20);a.add_argument('--execute',action='store_true');args=a.parse_args()
    if args.command=='run' and args.execute:print('Executions:',execute(args.max_calls,args.headroom))
    else:
        import export_guard
        print(export_guard.checked_text(json.dumps(forecast(headroom=args.headroom),ensure_ascii=False,indent=2)))
