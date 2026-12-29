"""Gemini REST adapter, explicit allowlist, local quota reservations, Windows DPAPI protected credentials."""
import hashlib, json, os, threading, time
from urllib.parse import urlencode
import model_registry as registry
from urllib.request import Request
from secure_http import urlopen
from urllib.error import HTTPError, URLError
import quotas, credentials
LOCK=threading.RLock();KEY=os.environ.get('GEMINI_API_KEY','');MODEL='gemini-4-hydrogen';TESTED=False
ENABLED=set(quotas.CONFIRMED);FREE=False;VERIFIED=set()
PERSISTED=False; STORAGE_WARNING=""
USAGE={'requests':0,'prompt_tokens':0,'output_tokens':0,'total_tokens':0}
class ModelUnavailable(RuntimeError): pass

def validate(key,model,enabled,free):
    quotas.refresh_catalog()
    if model not in quotas.LIMITS: raise ValueError('Model invalid')
    if not isinstance(key,str) or not key or len(key)>500 or any(c.isspace() for c in key): raise ValueError('Cheie invalidă')
    if not isinstance(enabled,list) or not enabled or any(x not in quotas.LIMITS for x in enabled) or model not in enabled: raise ValueError('Selectează modelele permise')
    if free is not True: raise ValueError('Confirmă că proiectul este Free Tier, fără billing')


def restore():
    global KEY,MODEL,TESTED,ENABLED,FREE,PERSISTED,STORAGE_WARNING
    with LOCK:
        try:
            record=credentials.load()
            if record is None: return
            key,model,enabled=record
            validate(key,model,enabled,True)
            KEY=key;MODEL=model;ENABLED=set(enabled);FREE=True;PERSISTED=True
            VERIFIED.clear();TESTED=False;STORAGE_WARNING=''
        except Exception:
            STORAGE_WARNING='Configurația salvată nu poate fi citită. Reintrodu cheia API.'


def configure(key,model,enabled=None,free=False):
    global KEY,MODEL,TESTED,ENABLED,FREE,PERSISTED,STORAGE_WARNING
    with LOCK:
        if not isinstance(key,str): raise ValueError('Cheie invalidă')
        key=key or KEY
        validate(key,model,enabled,free)
        try:
            persisted=credentials.save(key,model,enabled)
        except Exception:
            raise RuntimeError('Nu s-a putut salva cheia în Windows. Configurația anterioară a fost păstrată.') from None
        if key!=KEY: VERIFIED.clear()
        KEY=key;MODEL=model;ENABLED=set(enabled);FREE=True;TESTED=model in VERIFIED
        PERSISTED=persisted;STORAGE_WARNING='' if persisted else 'Stocarea DPAPI nu este disponibilă; cheia rămâne în sesiune.'
    return status()


def forget():
    global KEY,MODEL,TESTED,ENABLED,FREE,PERSISTED,STORAGE_WARNING
    with LOCK:
        try: credentials.forget()
        except Exception: raise RuntimeError('Nu s-a putut șterge configurația salvată.') from None
        KEY='';MODEL='gemini-4-hydrogen';ENABLED=set(quotas.CONFIRMED);FREE=False
        PERSISTED=False;TESTED=False;VERIFIED.clear();STORAGE_WARNING=''
    return status()


def status():
    with LOCK: return {'configured':bool(KEY) and FREE,'model':MODEL,'tested':TESTED,'usage':dict(USAGE),'enabled':sorted(ENABLED),'verified':sorted(VERIFIED),'quotas':quotas.snapshot(),'free_confirmed':FREE,'persisted':PERSISTED,'storage_warning':STORAGE_WARNING,'registry':registry.load()}


def discover():
    import execution_authority as authority
    authority.tool_sink('metadata','metadata:gemini',{'provider':'gemini'})
    return _discover_impl(checked=True)

def _discover_impl(checked=False):
    import execution_authority as authority
    with LOCK:key=KEY
    if not key:raise ValueError('Configurează mai întâi cheia Gemini')
    rows=[];page=None;seen=set()
    for _ in range(50):
        url='https://generativelanguage.googleapis.com/v1beta/models?'+urlencode({'pageSize':100,**({'pageToken':page} if page else {})})
        try:
            if checked:authority.recheck()
            with urlopen(Request(url,headers={'x-goog-api-key':key}),timeout=30) as r:obj=json.load(r)
        except HTTPError as exc:raise RuntimeError(f'Catalog API: HTTP {exc.code}') from None
        rows.extend(obj.get('models',[]));page=obj.get('nextPageToken')
        if not page:break
        if page in seen:raise RuntimeError('Paginare catalog repetată')
        seen.add(page)
    else:raise RuntimeError('Catalog prea mare; reîncearcă')
    registry.replace_catalog(rows);quotas.refresh_catalog();return status()

def probe(model):
    start=time.monotonic()
    try:
        metrics={};answer=generate('Reply only: CONNECTED',test=True,model=model,metrics=metrics)
        ok=answer.strip()=='CONNECTED';registry.record_probe(model,time.monotonic()-start,ok,usage=metrics,error='' if ok else 'Răspuns diferit de CONNECTED')
        return {'answer':answer,'status':status(),'probe':registry.load()['probes'][model]}
    except Exception as exc:
        if model in quotas.LIMITS:registry.record_probe(model,time.monotonic()-start,False,error=str(exc))
        raise

def benchmark(model,prompt):
    if not isinstance(model,str) or model not in quotas.LIMITS:raise ValueError('Model invalid')
    if not isinstance(prompt,str) or not 1<=len(prompt.strip())<=30000:raise ValueError('Prompt: 1–30.000 caractere')
    start=time.monotonic();metrics={};answer=generate(prompt,model=model,metrics=metrics)
    return registry.save_benchmark(model,prompt,answer,time.monotonic()-start,metrics)

def generate(prompt,test=False,model=None,mission=None,cap=60,metrics=None,benchmark_settings=None):
    import execution_authority as authority
    active=authority.recheck()
    from project_mission_execution import _full_gemini
    if _full_gemini(active._selected_run):
        return _selected_generate(prompt,test,model,mission,cap,metrics,benchmark_settings)
    with LOCK: selected=model or MODEL
    settings=dict(benchmark_settings or {'max_output_tokens':4096,'temperature':.2})
    settings['timeout_seconds']=min(settings.get('timeout_seconds',120),active.seconds)
    authority.provider_sink('gemini:'+selected,prompt,settings)
    return _generate_impl(prompt,test,selected,mission,cap,metrics,settings,checked=True)

def _director_json_pairs(rows):
    result={}
    for k,v in rows:
        if k in result:raise ModelUnavailable('Director Gemini: răspuns neconfirmat')
        result[k]=v
    return result


def _director_json_constant(_):
    raise ModelUnavailable('Director Gemini: răspuns neconfirmat')


def _director_response(obj,model,maxout,input_limit):
    """Checked Director only: reject before settling or publishing usage.
    Exact model equality deliberately does not infer a provider alias.
    """
    from security_control import MAX_OPERATION_TOKENS
    def need(ok):
        if not ok:raise ModelUnavailable('Director Gemini: răspuns neconfirmat')
    def counter(value,lo=0,hi=MAX_OPERATION_TOKENS):
        return type(value) is int and lo<=value<=hi
    def unblocked(value):
        if type(value) is not dict:return False
        ratings=value.get('safetyRatings',[])
        return (type(ratings) is list and len(ratings)<=64
                and all(type(r) is dict and r.get('blocked',False) is False for r in ratings)
                and value.get('blockReason','BLOCK_REASON_UNSPECIFIED')=='BLOCK_REASON_UNSPECIFIED')
    need(type(obj) is dict and type(obj.get('modelVersion')) is str and obj['modelVersion']==model)
    need(unblocked(obj.get('promptFeedback',{})))
    u=obj.get('usageMetadata')
    need(type(u) is dict)
    a,z,total=(u.get(k) for k in ('promptTokenCount','candidatesTokenCount','totalTokenCount'))
    thought=u.get('thoughtsTokenCount',0);cached=u.get('cachedContentTokenCount',0)
    need(counter(a,1) and counter(z,1) and counter(total,1)
         and counter(thought) and counter(cached) and cached<=a
         and total==a+z+thought and z+thought<=maxout
         and (input_limit is None or a<=input_limit))
    candidates=obj.get('candidates')
    need(type(candidates) is list and len(candidates)==1)
    c=candidates[0]
    need(type(c) is dict and c.get('finishReason')=='STOP' and unblocked(c))
    content=c.get('content')
    need(type(content) is dict and content.get('role','model')=='model')
    parts=content.get('parts')
    need(type(parts) is list and 1<=len(parts)<=32)
    texts=[]
    for part in parts:
        need(type(part) is dict and set(part)<= {'text','thought'}
             and type(part.get('text')) is str and type(part.get('thought',False)) is bool)
        if not part.get('thought',False):texts.append(part['text'])
    output='\n'.join(texts)
    need(0<len(output)<=250000 and bool(output.strip()))
    # The actual decision admission required a structured response. Reject
    # malformed/duplicate-key response text before any positive settlement.
    try:
        decision=json.loads(output,object_pairs_hook=_director_json_pairs,parse_constant=_director_json_constant)
    except (ValueError,TypeError,RecursionError,OverflowError):
        raise ModelUnavailable('Director Gemini: răspuns neconfirmat') from None
    need(type(decision) is dict and set(decision)=={'kind','reason','args','evidence'}
         and type(decision['kind']) is str and bool(decision['kind'])
         and type(decision['reason']) is str and bool(decision['reason'].strip())
         and type(decision['args']) is dict and type(decision['evidence']) is list)
    return u,output


def _request(prompt,model,maxout,settings,key):
    body={'contents':[{'parts':[{'text':prompt}]}],'generationConfig':{'maxOutputTokens':maxout}}
    if settings is not None:body['generationConfig']['temperature']=settings['temperature']
    return Request(f'https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent',
                   data=json.dumps(body).encode(),headers={'Content-Type':'application/json','x-goog-api-key':key})

def _selected_generate(prompt,test,model,mission,cap,metrics,settings):
    import execution_authority as authority
    from project_mission_gemini_turn_schema import RAW_ACTION,USAGE
    if test is not False or type(cap) is not int or cap!=1 or type(metrics) is not dict or metrics:
        raise ModelUnavailable('Selected synthetic request denied')
    active=authority.selected_gemini_sink(prompt,model,mission,settings)
    run=active._selected_run;proof=run.approval.binding.approval.proof
    req=_request(prompt,model,4096,settings,'SYNTHETIC-NOT-A-KEY')
    with urlopen(req,timeout=settings['timeout_seconds']) as r:
        if r.status!=200:raise ModelUnavailable('Selected synthetic response denied')
        raw=r.read(16385)
    authority.recheck()
    if not 1<=len(raw)<=16384 or hashlib.sha256(raw).hexdigest()!=run.approval.response_sha256:
        raise ModelUnavailable('Selected synthetic response denied')
    obj=json.loads(raw.decode('utf-8','strict'),object_pairs_hook=_director_json_pairs,parse_constant=_director_json_constant)
    u,output=_director_response(obj,model,4096,proof.input_upper)
    decision=json.loads(output,object_pairs_hook=_director_json_pairs,parse_constant=_director_json_constant)
    if (u['totalTokenCount']>proof.total_upper or decision!=RAW_ACTION
        or {**u,'requests':1,'modelVersion':model,'finishReason':'STOP'}!=USAGE):
        raise ModelUnavailable('Selected synthetic response denied')
    authority.recheck()
    run.response_checked=True
    metrics.update(USAGE)
    return output

def _generate_impl(prompt,test=False,model=None,mission=None,cap=60,metrics=None,benchmark_settings=None,checked=False):
    global TESTED
    import execution_authority as authority
    active=authority.current()
    if active is not None:
        from project_mission_execution import GeminiRun
        if type(active._selected_run) is GeminiRun:raise ModelUnavailable('Selected synthetic request denied')
    director=False
    if checked:
        import execution_authority as authority
        director=authority.recheck().action=='director'
    with LOCK: key,model=KEY,model or MODEL;allowed=FREE and model in ENABLED
    if not key or not allowed: raise RuntimeError('Configurează cheia și confirmă Free Tier / modelul permis')
    catalog=registry.load();meta=catalog['catalog'].get(model,{})
    if catalog['updated'] and not meta:raise ModelUnavailable(f'{model}: modelul nu apare în catalogul API sincronizat')
    if meta and (not meta.get('present') or not meta.get('candidate') or meta.get('alias')):raise ModelUnavailable(f'{model}: model retras, specializat sau alias neautorizat')
    # TPM is input only; settle with actual input usage when returned.
    maxout=min((benchmark_settings or {}).get('max_output_tokens',4096),meta.get('output') or 4096); estimated=quotas.estimate_input(prompt)
    if meta.get('input') and estimated>meta['input']:raise ModelUnavailable(f'{model}: context prea mare')
    req=_request(prompt,model,maxout,benchmark_settings,key)
    for i in range(1):
        if checked:
            import execution_authority as authority
            ident=authority.provider_reservation('gemini:'+model)
            call=quotas.reserve(model,estimated,mission,cap,execution_id=ident)
            authority.record_quota('gemini:'+model,'gemini:'+str(call))
        else:call=quotas.reserve(model,estimated,mission,cap)
        try:
            with LOCK: USAGE['requests']+=1
            if metrics is not None and benchmark_settings is not None:metrics['requests']=metrics.get('requests',0)+1
            if checked:
                import execution_authority as authority
                authority.recheck()
            with urlopen(req,timeout=(benchmark_settings or {}).get('timeout_seconds',120)) as r:
                if director:
                    try:
                        obj=json.load(r,object_pairs_hook=_director_json_pairs,parse_constant=_director_json_constant)
                    except (ValueError,TypeError,RecursionError,OverflowError):
                        raise ModelUnavailable('Director Gemini: răspuns neconfirmat') from None
                else:obj=json.load(r)
            break
        except HTTPError as exc:
            if exc.code in (429,500,502,503,504):
                try: delay=max(1,min(3600,int(exc.headers.get('Retry-After',60 if exc.code==429 else 20))))
                except (TypeError,ValueError,AttributeError): delay=60 if exc.code==429 else 20
                quotas.cooldown(model,delay,f'HTTP {exc.code}');raise ModelUnavailable(f'{model}: HTTP {exc.code}; pauză {delay}s') from None
            if exc.code==404:raise ModelUnavailable(f'{model}: HTTP 404; model indisponibil') from None
            raise RuntimeError(f'{model}: HTTP {exc.code}; verifică accesul/configurația') from None
        except (URLError,TimeoutError) as exc:
            if isinstance(getattr(exc,'reason',exc),TimeoutError):raise ModelUnavailable(f'{model}: timp de răspuns API depășit') from None
            raise ModelUnavailable(f'{model}: conexiune indisponibilă') from None
    if director:
        u,output=_director_response(obj,model,maxout,meta.get('input'))
        # No affirmative usage or quota down-settlement on unconfirmed wire.
        # The existing launch gate and running lease guard this local settle.
        with authority.LAUNCH_GATE:
            authority.recheck()
            quotas.settle(call,u['promptTokenCount'])
            authority.recheck()
        if metrics is not None:
            metrics.update({k:v for k,v in u.items() if k in ('promptTokenCount','candidatesTokenCount','totalTokenCount','thoughtsTokenCount','cachedContentTokenCount')})
            metrics.update(modelVersion=model,finishReason='STOP')
        with LOCK:
            for a,b in [('prompt_tokens','promptTokenCount'),('output_tokens','candidatesTokenCount'),('total_tokens','totalTokenCount')]:USAGE[a]+=u[b]
            if KEY==key:
                VERIFIED.add(model);TESTED=MODEL in VERIFIED
        return output
    u=obj.get('usageMetadata',{})
    if metrics is not None:metrics.update({k:v for k,v in u.items() if k in ('promptTokenCount','candidatesTokenCount','totalTokenCount','thoughtsTokenCount','cachedContentTokenCount') and type(v) is int})
    quotas.settle(call,int(u.get('promptTokenCount',0)))
    with LOCK:
        for a,b in [('prompt_tokens','promptTokenCount'),('output_tokens','candidatesTokenCount'),('total_tokens','totalTokenCount')]:USAGE[a]+=int(u.get(b,0))
    candidates=obj.get('candidates',[]);parts=candidates[0].get('content',{}).get('parts',[]) if candidates else []
    if metrics is not None and benchmark_settings is not None:
        if isinstance(obj.get('modelVersion'),str):metrics['modelVersion']=obj['modelVersion']
        if candidates and isinstance(candidates[0].get('finishReason'),str):metrics['finishReason']=candidates[0]['finishReason']
    output='\n'.join(p['text'] for p in parts if isinstance(p.get('text'),str) and not p.get('thought'))
    if not output.strip(): raise ModelUnavailable(f'{model}: răspuns fără text final')
    with LOCK:
        if KEY==key:
            VERIFIED.add(model);TESTED=MODEL in VERIFIED
    return output

def routed(prompt,role,profile,mission=None,cap=60,allowed=None,*,task=None,source_binding=None):
    with LOCK: enabled=set(ENABLED)
    if allowed is not None: enabled &= set(allowed)
    errors=[]; waits=[]
    order=quotas.route(role,profile,enabled)
    if task is not None and mission is None:raise ValueError('Classic task mission required')
    if mission is not None:
        # Exact route chosen before admission. No hidden retry or fallback after
        # a possibly delivered external request.
        import execution_authority as authority
        if not order:raise authority.SecurityDenied('route_denied')
        model=order[0]
        settings={'max_output_tokens':4096,'temperature':.2,'timeout_seconds':120}
        answer=authority.classic_call(mission,'delegate',{'prompt':prompt,'settings':settings},
            lambda:generate(prompt,model=model,mission=mission,cap=cap,benchmark_settings=settings),
            route='gemini:'+model,task=task,source_binding=source_binding)
        return answer,model,[]
    for model in order:
        try: return generate(prompt,model=model,mission=mission,cap=cap),model,errors
        except quotas.QuotaError as exc:
            errors.append(str(exc))
            if exc.wait is not None: waits.append((exc.wait,model))
        except ModelUnavailable as exc: errors.append(str(exc))
    # Only one bounded wait when every immediately available route was exhausted.
    if waits:
        wait,model=min(waits)
        if wait<=65:
            time.sleep(wait)
            try: return generate(prompt,model=model,mission=mission,cap=cap),model,errors
            except (quotas.QuotaError,ModelUnavailable) as exc: errors.append(str(exc))
    raise RuntimeError('Niciun model autorizat disponibil: '+'; '.join(errors))

from restricted_policy import OFFLINE_DEMO
if not OFFLINE_DEMO:
    restore()
