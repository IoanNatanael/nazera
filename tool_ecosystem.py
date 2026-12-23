"""Unified capability registry; only executable routes are marked ready. No arbitrary shell."""
import shutil, json, math, time, uuid
from pathlib import Path
import external_providers as xp
import semantic_memory as sm
import specialist_tools as st
import data_engine as de
import storage_paths
import engineering_execution as engineering

TOOLS=[('python-lab','Simulare numerică','lab','Docker: NumPy, SciPy, Pandas, SymPy, Xarray'),('isa','Atmosferă ISA','python','0–20 km, fără date de vânt inventate'),('crossref','Bibliografie','research','Metadate DOI'),('memory','Memorie semantică','memory','EmbeddingGemma local, index persistent'),('nasa-power','Date atmosferice NASA','data','Orar, UTC, CSV și manifest SHA-256'),('openmodelica','OpenModelica','omc','Sisteme dinamice'),('freecad','FreeCAD','FreeCADCmd','CAD'),('gmsh','Gmsh','gmsh','Mesh'),('calculix','CalculiX','ccx','FEM'),('openfoam','OpenFOAM','simpleFoam','CFD'),('ngspice','ngspice','ngspice','Circuite'),('paraview','ParaView','pvpython','Integrare volumică')]
def catalog():
    import engine
    a=engine.available();rows=[]
    native=engineering.catalog();native_by={x['id']:x for x in native['tools']}
    for i,name,exe,desc in TOOLS:
        if i in native_by:
            item=native_by[i]
            rows.append({'id':i,'name':name,'description':desc,'ready':False,'installed':item['installed'],'mode':'bounded-template','state':item['state']})
            continue
        ready=(bool(a.get(exe)) if exe in ('lab','python','research') else 'embeddinggemma' in a.get('models',[]) or 'embeddinggemma:latest' in a.get('models',[]) if exe=='memory' else True if exe=='data' else False)
        rows.append({'id':i,'name':name,'description':desc,'ready':ready,'installed':bool(shutil.which(exe)) if exe not in ('lab','python','research','memory','data') else ready,'mode':'integrated' if exe in ('lab','python','research','memory','data') else 'detection-only'})
    n=xp.status('nvidia')
    return {'tools':rows,'engineering':native,'nvidia_candidates':[{'id':m,'kind':st.SPEC.get(m,'text'),'registered':m in n['models'],'authorized':n['models'].get(m,{}).get('enabled',False)} for m in (*xp.NVIDIA_CHAT,*st.SPEC)],'memory':sm.status(),'datasets':de.inventory(),'benchmarks':benchmarks(),'nvidia_safety':n['safety_calls']}

def route_preview(role='general',providers=None,exclude=None):
    import intelligence_lab as il
    import capacity, gemini_api
    providers=set(providers if providers is not None else [*xp.PROVIDERS,'gemini']);exclude=set(exclude or [])
    profiles=il.current_approvals()
    # Use only approved current-suite profiles; prefer domain-specific scores when available.
    scored={}
    for r in profiles:
        if r.get('suite')!=il.VERSION:continue
        scores=r.get('scores',{});weights=il.ROLE_SKILLS.get(role,il.ROLE_SKILLS['general'])
        if all(isinstance(scores.get(k),(float,int)) for k in weights):scored[(r['provider'],r['model'])]=sum(scores[k]*w for k,w in weights.items())
    rows=[]
    for p,s in xp.all_status().items():
        if p not in providers or not s['configured']:continue
        for m,v in s['models'].items():
            if not v['enabled'] or not v['present'] or not v['candidate'] or v['zero_price'] is False or p+':'+m in exclude:continue
            if v.get('telemetry',{}).get('cooldown_until',0)>time.time():continue
            # Quota ledger remains authoritative at reservation; preview is advisory.
            if s.get('safety_calls') and s['usage']['rpd']>=s['safety_calls']:continue
            if any(l and u.get(k,0)>=l for lim,u in ((s['shared'],s['usage']),(v['limits'],v['usage'])) for k,l in lim.items()):continue
            rows.append({'provider':p,'model':m,'family':capacity.group(p,m),'approved_score':scored.get((p,m)),'remaining_rpd':max(0,v['limits']['rpd']-v['usage']['rpd']) if v['limits'].get('rpd') else None})
    if 'gemini' in providers:
        g=gemini_api.status()
        if g['configured']:
            for q in g['quotas']:
                m=q['model'];rpm,tpm,rpd=q['limits']
                if m not in g['enabled'] or 'gemini:'+m in exclude or not min(rpm,tpm,rpd) or q['cooldown_seconds'] or q['rpm']>=rpm or q['tpm']>=tpm or q['rpd']+q['external']>=rpd:continue
                rows.append({'provider':'gemini','model':m,'family':capacity.group('gemini',m),'approved_score':scored.get(('gemini',m)),'remaining_rpd':rpd-q['rpd']-q['external']})
    return sorted(rows,key=lambda x:(x['approved_score'] is None,-(x['approved_score'] or 0),x['provider'],x['model']))

def routed(prompt,role,providers,mission_id,budget,exclude=None,allowed=None,*,task=None,source_binding=None):
    import quotas, gemini_api
    import execution_authority as authority
    for r in route_preview(role,providers,exclude):
        p,m=r['provider'],r['model']
        if allowed is not None and p+':'+m not in allowed:continue
        metrics={};settings={'max_output_tokens':4096,'temperature':.2,'timeout_seconds':120}
        def effect():
            if p=='gemini':
                return gemini_api.generate(prompt,model=m,mission=mission_id,cap=budget,metrics=metrics,benchmark_settings=settings)
            quotas.reserve_external_mission(mission_id,budget,execution_id=authority.recheck().execution_id)
            return xp.generate(p,m,prompt,metrics,settings)
        answer=authority.classic_call(mission_id,'delegate',{'prompt':prompt,'settings':settings},
                                      effect,route=p+':'+m,task=task,source_binding=source_binding)
        return answer,p+':'+m,[]
    raise authority.SecurityDenied('route_denied')


PASSAGES=['A pump converts mechanical energy into hydraulic energy. Cavitation occurs when local pressure falls below vapour pressure.','The price of a train ticket depends on the route and fare class.','A photovoltaic panel converts sunlight into electricity.','In a pump, increasing the available net positive suction head reduces cavitation risk.']
QUERY='How can low pressure in a pump cause cavitation?'
def bench_root():
    p=sm.root()/'specialist_benchmarks';p.mkdir(exist_ok=True);return p

def benchmarks():
    rows=[]
    for p in sorted(bench_root().glob('*.json')):
        try:
            r=json.loads(p.read_text(encoding='utf-8'));rows.append({k:v for k,v in r.items() if k!='result'})
        except (OSError,ValueError):continue
    return rows

def benchmark(model,confirmed=False):
    if confirmed is not True:raise ValueError('Confirmă benchmarkul specialist')
    kind=st.SPEC[model];start=time.monotonic();calls=0;score=None;result=None;error=None
    try:
        if kind=='embedding':
            calls+=1;p=st.call(model,{'texts':PASSAGES,'input_type':'passage'},True,authorized=True)['vectors'];calls+=1;q=st.call(model,{'texts':[QUERY],'input_type':'query'},True,authorized=True)['vectors'][0]
            if any(len(v)!=len(q) for v in p):raise ValueError('Dimensiuni diferite')
            scores=[sum(a*b for a,b in zip(q,v)) for v in p];order=sorted(range(len(scores)),key=lambda i:-scores[i]);result={'order':order,'similarities':scores};score=100*len(set(order[:2])&{0,3})/2
        elif kind=='rerank':
            calls+=1;result=st.call(model,{'query':QUERY,'passages':PASSAGES},True,authorized=True);order=[x['index'] for x in result['rankings']];score=100*len(set(order[:2])&{0,3})/2
        elif kind in ('parse','vision'):
            import base64
            image=base64.b64encode((Path(__file__).parent/'fixtures'/'engineering.png').read_bytes()).decode();calls+=1;result=st.call(model,{'image_base64':image,'prompt':'Return the equipment tag, flow in L/s, pressure in kPa, and temperature in C shown in the table.'},True,authorized=True)
            # Exact field presence is a basic check; no claim of general accuracy.
            text=result['content'].lower();score=25*sum(x in text for x in ('p-204','3.7','245','62'))
        else:
            calls+=1;payload=kumo_fixture(model);result=st.call(model,{'payload':payload},True,authorized=True);pred=result['predictions'];score=100*sum(str(x.get('prediction')).lower() in ('yes','true') for x in pred)/len(pred) if len(pred)==1 else None
    except Exception as exc:
        from export_guard import diagnostic
        error=diagnostic(exc)[:500]
    rec={'id':uuid.uuid4().hex,'version':'Specialist Smoke 1.0','model':model,'kind':kind,'score':score,'seconds':round(time.monotonic()-start,3),'calls_attempted':calls,'result':result,'error':error,'created':time.time(),'note':'Small deterministic synthetic fixture; not a full capability benchmark.'}
    from safe_artifacts import write_text
    write_text(bench_root(),rec['id']+'.json',json.dumps(rec,ensure_ascii=False,indent=2),exclusive=True);return rec

def kumo_fixture(model):
    rel=model.endswith('relational');key='instance_id' if rel else 'row_id'
    cols={key:{'dtype':'int64','stype':'ID'},'pressure':{'dtype':'float64','stype':'numerical'},'label':{'dtype':'string','stype':'categorical'}}
    schema={'instance_table':{'columns':cols,'primary_key':key},'related_tables':{}}
    ctx={'instance_table':{'format':'arrays','columns':[key,'pressure','label'],'rows':[[i,100.0+i*10,'yes' if i<6 else 'no'] for i in range(12)]},'related_tables':{}}
    pred={'instance_table':{'format':'arrays','columns':[key,'pressure'],'rows':[[99,115.0]]},'related_tables':{}}
    task={'kind':'classification','target':{'column_name':'label','dtype':'string','classes':['no','yes'],'positive_class':'yes'}}
    if rel:
        # Relational fixture intentionally includes one related entity table per instance.
        schema['related_tables']['measurements']={'columns':{'instance_id':{'dtype':'int64','stype':'ID','nullable':False},'sensor_id':{'dtype':'int64','stype':'ID','nullable':False},'flow':{'dtype':'float64','stype':'numerical'}},'primary_key':['instance_id','sensor_id']}
        schema['relationships']=[{'source_columns':['instance_id','sensor_id'],'target_table':'measurements','target_columns':['instance_id','sensor_id']}]
        cols[key]['nullable']=False
        cols.update({
            'sensor_id':{'dtype':'int64','stype':'ID','nullable':False},
            'anchor_time':{'dtype':'timestamp[us]','stype':'timestamp','nullable':False},
            'label':{'dtype':'bool','stype':'categorical'},
        })
        ctx['instance_table']['columns']=[key,'pressure','sensor_id','anchor_time','label'];ctx['instance_table']['rows']=[[i,100.0+i*10,1,'2025-01-02T00:00:00Z',i<6] for i in range(12)]
        pred['instance_table']['columns']=[key,'pressure','sensor_id','anchor_time'];pred['instance_table']['rows']=[[99,115.0,1,'2025-01-02T00:00:00Z']]
        task={'kind':'binary_classification','target':{'column_name':'label','dtype':'bool','classes':['false','true'],'positive_class':'true'},'entity_table_names':['measurements'],'anchor_time_column':'anchor_time'}
        ctx['related_tables']['measurements']={'format':'arrays','columns':['instance_id','sensor_id','flow'],'rows':[[i,1,1.0 if i<6 else 5.0] for i in range(12)]}
        pred['related_tables']['measurements']={'format':'arrays','columns':['instance_id','sensor_id','flow'],'rows':[[99,1,1.0]]}
    return {'task':task,'schema':schema,'context':ctx,'predict':pred,'output':{'fields':['prediction','probabilities']}}
