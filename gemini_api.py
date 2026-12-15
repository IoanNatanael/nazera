"""Gemini REST adapter, explicit allowlist, local quota reservations, Windows DPAPI protected credentials."""
import json, os, threading, time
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

CLASSIC_MODE='classic-compatible/1.0'
CLASSIC_MODEL='gemini-3.5-flash-lite'
CLASSIC_ADAPTER='gemini-rest-generateContent/classic-capture-1'
CLASSIC_FORM='single-user-text/no-tools/no-grounding/no-explicit-cache'
CLASSIC_DEFAULTS='provider-default-unspecified'

def classic_settings():
    return {'max_output_tokens':4096,'temperature':.2,'timeout_seconds':120}

def classic_context(context,model):
    """Validate independent operator evidence; references are not authenticated by this helper."""
    fields={'provider','model','test','expected_model_version','catalog_version',
            'config_ref','adapter_revision','method_revision','authorization_ref',
            'expected_effective','request_form','defaults'}
    if type(context) is not dict or set(context)!=fields:
        raise ValueError('Incomplete classic qualification context')
    for k in fields-{'expected_effective'}:
        v=context[k]
        if type(v) is not str or not v.strip() or len(v)>200 or any(ord(c)<32 for c in v):
            raise ValueError('Invalid qualification reference')
    if (model!=CLASSIC_MODEL or context['model']!=model or context['provider']!='gemini'
            or context['test'] not in ('E03','E04') or context['adapter_revision']!=CLASSIC_ADAPTER
            or context['method_revision']!='classic-capture-1' or context['request_form']!=CLASSIC_FORM
            or context['defaults']!=CLASSIC_DEFAULTS or context['expected_model_version']=='unreported'):
        raise ValueError('Invalid classic qualification identity')
    e=context['expected_effective']
    if (type(e) is not dict or set(e)!=set(classic_settings())
            or type(e['max_output_tokens']) is not int or not 1<=e['max_output_tokens']<=4096
            or type(e['timeout_seconds']) is not int or not 1<=e['timeout_seconds']<=120
            or type(e['temperature']) is not float or e['temperature']!=.2):
        raise ValueError('Invalid expected effective settings')
    import export_guard
    export_guard.checked_record(context)
    return json.loads(json.dumps(context,allow_nan=False))

def _classic_effective(model,context,seconds,catalog,estimated=None):
    meta=catalog['catalog'].get(model,{})
    if (not catalog.get('updated') or meta.get('present') is not True
            or meta.get('candidate') is not True or meta.get('alias') is not False
            or meta.get('version')!=context['catalog_version']
            or type(meta.get('output')) is not int or meta['output']<=0
            or type(meta.get('input')) is not int or meta['input']<=0
            or type(seconds) is not int or seconds<=0
            or (estimated is not None and (type(estimated) is not int or estimated>meta['input']))):
        raise ValueError('Classic catalog/authority mismatch')
    settings=classic_settings()
    settings['max_output_tokens']=min(settings['max_output_tokens'],meta['output'])
    settings['timeout_seconds']=min(settings['timeout_seconds'],seconds)
    if settings!=context['expected_effective']:
        raise ValueError('Classic effective settings mismatch')
    return settings

def classic_identity(context,effective,version):
    from resource_management.contracts import digest
    # RM canonical values exclude floats. Fixed .2 is encoded in millionths.
    return digest({'provider':'gemini','native_model':context['model'],
        'model_version':version,'catalog_version':context['catalog_version'],
        'config_ref':context['config_ref'],'adapter_revision':context['adapter_revision'],
        'method_revision':context['method_revision'],'request_form':context['request_form'],
        'defaults':context['defaults'],'effective':{
            'max_output_tokens':effective['max_output_tokens'],
            'temperature_millionths':int(round(effective['temperature']*1000000)),
            'timeout_seconds':effective['timeout_seconds']}})

def generate(prompt,test=False,model=None,mission=None,cap=60,metrics=None,benchmark_settings=None,qualification=None,capture=None):
    import execution_authority as authority
    with LOCK: selected=model or MODEL
    active=authority.recheck()
    settings=dict(benchmark_settings or {'max_output_tokens':4096,'temperature':.2})
    settings['timeout_seconds']=min(settings.get('timeout_seconds',120),active.seconds)
    if qualification is not None:
        context=classic_context(qualification,selected)
        if (type(capture) is not dict or capture or metrics is None or test or mission is not None
                or benchmark_settings!=classic_settings() or active.action!='delegate'
                or not active.mission_id.startswith('operator:')
                or active.arguments.get('qualification')!=context):
            raise ValueError('Classic qualification requires one explicit operator item')
        import intelligence_lab as il
        if prompt!=il.TESTS[context['test']]['prompt']:
            raise ValueError('Classic prompt mismatch')
        if type(metrics) is not dict:
            raise ValueError('Classic metrics must be a dict')
        metrics.clear()
        metrics['requests']=0
        capture.update(mode=CLASSIC_MODE,context=context,execution_id=active.execution_id,
                       reserved=False,attempted=False,response_received=False)
        settings=_classic_effective(selected,context,active.seconds,registry.load(),quotas.estimate_input(prompt))
        authority.provider_sink('gemini:'+selected,prompt,settings)
        return _generate_impl(prompt,test,selected,mission,cap,metrics,settings,checked=True,
                              qualification=context,capture=capture)
    authority.provider_sink('gemini:'+selected,prompt,settings)
    return _generate_impl(prompt,test,selected,mission,cap,metrics,settings,checked=True)

def _generate_impl(prompt,test=False,model=None,mission=None,cap=60,metrics=None,benchmark_settings=None,checked=False,qualification=None,capture=None):
    global TESTED
    with LOCK: key,model=KEY,model or MODEL;allowed=FREE and model in ENABLED
    if not key or not allowed: raise RuntimeError('Configurează cheia și confirmă Free Tier / modelul permis')
    catalog=registry.load();meta=catalog['catalog'].get(model,{})
    if catalog['updated'] and not meta:raise ModelUnavailable(f'{model}: modelul nu apare în catalogul API sincronizat')
    if meta and (not meta.get('present') or not meta.get('candidate') or meta.get('alias')):raise ModelUnavailable(f'{model}: model retras, specializat sau alias neautorizat')
    # TPM is input only; settle with actual input usage when returned.
    maxout=min((benchmark_settings or {}).get('max_output_tokens',4096),meta.get('output') or 4096); estimated=quotas.estimate_input(prompt)
    if meta.get('input') and estimated>meta['input']:raise ModelUnavailable(f'{model}: context prea mare')
    body={'contents':[{'parts':[{'text':prompt}]}],'generationConfig':{'maxOutputTokens':maxout}}
    if benchmark_settings is not None:body['generationConfig']['temperature']=benchmark_settings['temperature']
    if qualification is not None:
        import execution_authority as authority
        active=authority.recheck()
        final=_classic_effective(model,qualification,active.seconds,catalog,estimated)
        if (not checked or final!=benchmark_settings or maxout!=final['max_output_tokens']
                or body['generationConfig']!={'maxOutputTokens':final['max_output_tokens'],'temperature':final['temperature']}
                or authority.effect_payload()['settings']!=final):
            raise ValueError('Classic bound request changed')
        capture['execution_id']=active.execution_id
    req=Request(f'https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent',data=json.dumps(body).encode(),headers={'Content-Type':'application/json','x-goog-api-key':key})
    for i in range(1):
        if checked:
            import execution_authority as authority
            ident=authority.provider_reservation('gemini:'+model)
            call=quotas.reserve(model,estimated,mission,cap,execution_id=ident)
            if qualification is not None:
                capture.update(reserved=True,quota_receipt='gemini:'+str(call))
            authority.record_quota('gemini:'+model,'gemini:'+str(call))
        else:call=quotas.reserve(model,estimated,mission,cap)
        try:
            if qualification is None:
                with LOCK: USAGE['requests']+=1
                if metrics is not None and benchmark_settings is not None:metrics['requests']=metrics.get('requests',0)+1
            if checked:
                import execution_authority as authority
                authority.recheck()
            if qualification is not None:
                active=authority.recheck()
                latest=registry.load()
                final=_classic_effective(model,qualification,active.seconds,latest,estimated)
                if (final!=benchmark_settings or authority.effect_payload()['settings']!=final
                        or active.arguments.get('qualification')!=qualification
                        or json.loads(req.data)!=body
                        or body['generationConfig']!={'maxOutputTokens':final['max_output_tokens'],'temperature':final['temperature']}):
                    raise ValueError('Classic bound request changed before transport')
                with LOCK:
                    if KEY!=key or not FREE or model not in ENABLED:
                        raise ValueError('Classic configuration changed before transport')
                    USAGE['requests']+=1
                observed=latest['catalog'][model]
                capture.update(effective=final,captured_at=time.time(),capture_method=CLASSIC_ADAPTER,
                    caps={'input':observed['input'],'output':observed['output'],'estimated_input':estimated,
                          'authority_seconds':active.seconds,'catalog_version':observed['version'],
                          'catalog_updated':latest['updated']},attempted=True)
                metrics['requests']=1
            with urlopen(req,timeout=(benchmark_settings or {}).get('timeout_seconds',120)) as r: obj=json.load(r)
            if qualification is not None:
                capture['response_received']=True
                capture['transport_started']=active.transport_claimed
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
        finally:
            if qualification is not None:
                # Local first-send claim, including failures; not a provider receipt.
                capture['transport_started']=active.transport_claimed
    u=obj.get('usageMetadata',{})
    if metrics is not None:metrics.update({k:v for k,v in u.items() if k in ('promptTokenCount','candidatesTokenCount','totalTokenCount','thoughtsTokenCount','cachedContentTokenCount') and type(v) is int})
    quotas.settle(call,int(u.get('promptTokenCount',0)))
    with LOCK:
        for a,b in [('prompt_tokens','promptTokenCount'),('output_tokens','candidatesTokenCount'),('total_tokens','totalTokenCount')]:USAGE[a]+=int(u.get(b,0))
    candidates=obj.get('candidates',[]);parts=candidates[0].get('content',{}).get('parts',[]) if candidates else []
    if metrics is not None and benchmark_settings is not None:
        if isinstance(obj.get('modelVersion'),str):metrics['modelVersion']=obj['modelVersion']
        if candidates and isinstance(candidates[0].get('finishReason'),str):metrics['finishReason']=candidates[0]['finishReason']
    if qualification is not None:
        version=obj.get('modelVersion')
        version=version if isinstance(version,str) and version.strip() else None
        reason=candidates[0].get('finishReason') if candidates else None
        reason=reason if isinstance(reason,str) and reason.strip() else None
        for k,v in (('modelVersion',version),('finishReason',reason)):
            metrics.pop(k,None)
            if v is not None:metrics[k]=v
        capture['reported_model_version']=version
        capture['finish_reason']=reason
        capture['identity_digest']=classic_identity(qualification,capture['effective'],version) if version else None
    output='\n'.join(p['text'] for p in parts if isinstance(p.get('text'),str) and not p.get('thought'))
    if not output.strip(): raise ModelUnavailable(f'{model}: răspuns fără text final')
    with LOCK:
        if KEY==key:
            VERIFIED.add(model);TESTED=MODEL in VERIFIED
    return output

def routed(prompt,role,profile,mission=None,cap=60,allowed=None):
    with LOCK: enabled=set(ENABLED)
    if allowed is not None: enabled &= set(allowed)
    errors=[]; waits=[]
    order=quotas.route(role,profile,enabled)
    if mission is not None:
        # Exact route chosen before admission. No hidden retry or fallback after
        # a possibly delivered external request.
        import execution_authority as authority
        if not order:raise authority.SecurityDenied('route_denied')
        model=order[0]
        settings=classic_settings()
        answer=authority.classic_call(mission,'delegate',{'prompt':prompt,'settings':settings},
            lambda:generate(prompt,model=model,mission=mission,cap=cap,benchmark_settings=settings),
            route='gemini:'+model)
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

restore()
