"""Discovery and benchmark adapters. No calls on import; no paid-model fallback.
Free eligibility is user attested except OpenRouter catalog price checks. Local limits
are conservative rolling windows, not provider billing/account telemetry.
"""
import base64, json, os, re, sqlite3, time
from contextlib import contextmanager
from types import MappingProxyType
from urllib.request import Request, HTTPRedirectHandler
from secure_http import build_opener
from urllib.parse import urlencode
from urllib.error import HTTPError, URLError
import credentials, quotas
from identity import USER_AGENT
from storage_paths import user_data_root

PROVIDERS={
 'groq':('Groq','https://api.groq.com/openai/v1'),
 'nvidia':('NVIDIA NIM','https://integrate.api.nvidia.com/v1'),
 'openrouter':('OpenRouter','https://openrouter.ai/api/v1'),
 'cohere':('Cohere','https://api.cohere.com'),
 'cloudflare':('Cloudflare Workers AI','https://api.cloudflare.com/client/v4/accounts'),
}
FIELDS=('rpm','tpm','rpd','tpd','monthly','neurons')
DEFAULT_SHARED={'openrouter':{'rpm':20,'rpd':50},'cohere':{'monthly':1000},'cloudflare':{'neurons':10000}}
GROQ_DEFAULT={'openai/gpt-oss-120b','openai/gpt-oss-20b','qwen/qwen3.8-27b'}
# Public Free-plan model ceilings, checked 2026-12-30. Not account entitlement,
# organization/project limits or live remaining quota. Exact model IDs only.
# Values are RPM, RPD, TPM, TPD; no additional candidate or route.
GROQ_PUBLIC_LIMITS=MappingProxyType({
 'openai/gpt-oss-20b':(10,100,8000,200000),
 'openai/gpt-oss-120b':(10,100,8000,200000),
 'qwen/qwen3.8-27b':(10,100,8000,200000),
 'openai/gpt-oss-safeguard-20b':(3,100,2000,200000),
 'meta-llama/llama-prompt-guard-2-22m':(10,100,15000,500000),
 'meta-llama/llama-prompt-guard-2-86m':(10,100,15000,500000),
 'canopylabs/orpheus-arabic-saudi':(10,100,1200,3600),
 'canopylabs/orpheus-v1-english':(10,100,1200,3600),
})
MAX_RESPONSE_BYTES=8*1024*1024
NVIDIA_CHAT=('moonshotai/kimi-k3.1-pro','minimaxai/minimax-m3.1-flash','z-ai/glm-5.3-flash')
NVIDIA_SPECIAL={'nvidia/nemotron-3.5-embed-1b':'embedding','nvidia/nemotron-3.5-embed-8b':'embedding','nvidia/nemotron-3.5-rerank-1b':'rerank','nvidia/nemotron-3.5-rerank-8b':'rerank','nvidia/nemotron-3.5-parse':'parse','nvidia/cosmos3-nano-reasoner':'vision','nvidia/kumo-tabular':'prediction','nvidia/kumo-relational':'prediction'}
NVIDIA_SAFETY_DEFAULT=300

def safety(x,p):
    return x.get('safety_calls',NVIDIA_SAFETY_DEFAULT) if p=='nvidia' else 0

def finite_budget(p,x,l):
    return bool(safety(x,p) or any(l.get(k) or x['shared'].get(k) for k in ('rpd','monthly','neurons')))


SESSION={}
# Volatile fence only. A new process requires separately qualified recovery of
# the persisted provider config; this is not a durable recovery record.
_UNCERTAIN_PROVIDER_KEYS=set()
class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*a,**kw):return None

def root():
    p = user_data_root() / 'providers'
    p.mkdir(parents=True,exist_ok=True);return p

@contextmanager
def db():
    from security_state import connect
    c=connect(root()/'providers.sqlite',timeout=30)
    c.execute('BEGIN IMMEDIATE')
    c.execute('CREATE TABLE IF NOT EXISTS config (provider TEXT PRIMARY KEY, payload TEXT NOT NULL)')
    c.execute('CREATE TABLE IF NOT EXISTS usage (provider TEXT, model TEXT, ts REAL, tokens INTEGER, neurons INTEGER)')
    c.execute('CREATE TABLE IF NOT EXISTS usage_execution_links (execution_id TEXT PRIMARY KEY, usage_id INTEGER NOT NULL UNIQUE)')
    c.execute('CREATE TABLE IF NOT EXISTS telemetry (provider TEXT, model TEXT, payload TEXT, PRIMARY KEY(provider,model))')
    try:
        c.commit()
        with c:yield c
    finally:c.close()

def check(p):
    if p not in PROVIDERS:raise ValueError('Furnizor necunoscut')

def read(c,p):
    check(p);r=c.execute('SELECT payload FROM config WHERE provider=?',(p,)).fetchone()
    x=json.loads(r[0]) if r else {'models':{},'shared':DEFAULT_SHARED.get(p,{}).copy(),'confirmed':False,'account':'','updated':None}
    if p=='nvidia' and not x.get('v010_quota_migrated'):
        x['legacy_rpd']={}
        if x['shared'].get('rpd')==100:x['legacy_rpd']['shared']=100;x['shared']['rpd']=0
        for mid,m in x['models'].items():
            if m.get('limits',{}).get('rpd')==100:x['legacy_rpd'][mid]=100;m['limits']['rpd']=0
        x.setdefault('safety_calls',NVIDIA_SAFETY_DEFAULT);x['v010_quota_migrated']=True
    return x

def write(c,p,x):c.execute('INSERT OR REPLACE INTO config VALUES (?,?)',(p,json.dumps(x,ensure_ascii=False)))

def secret(p,x):
    # Fail closed before both stores, including the Windows DPAPI fallback.
    # Raise rather than hide a known secret from the export scanner.
    if p in _UNCERTAIN_PROVIDER_KEYS:
        raise ValueError('Provider configuration uncertain; explicit reconfiguration required')
    if p in SESSION:return SESSION[p]
    if os.name=='nt' and x.get('encrypted_key'):
        return credentials._dpapi(base64.b64decode(x['encrypted_key'],validate=True),decrypt=True).decode('utf-8')
    return ''

def limits(raw,fields=FIELDS):
    if not isinstance(raw,dict):raise ValueError('Limite invalide')
    out={}
    for k in fields:
        v=raw.get(k,0)
        if type(v) is not int or not 0<=v<=1000000000:raise ValueError('Limită invalidă: '+k)
        out[k]=v
    return out

def configure(p,key='',account='',confirmed=False,shared=None,safety_calls=None):
    check(p)
    if confirmed is not True:raise ValueError('Confirmă contul gratuit/trial, fără facturare activă.')
    if not isinstance(key,str) or len(key)>4096 or any(ord(a)<33 or ord(a)>126 for a in key):raise ValueError('Cheie invalidă')
    windows=os.name=='nt'
    rotation_attempted=False
    try:
        with db() as c:
            c.execute('BEGIN IMMEDIATE');x=read(c,p)
            if p=='cloudflare':
                account=account or x.get('account','')
                if not isinstance(account,str) or not re.fullmatch('[a-fA-F0-9]{32}',account):raise ValueError('Cloudflare: Account ID (32 caractere hex) obligatoriu')
            else:account=''
            # Cloudflare's account selector is part of the transport identity,
            # independently of whether a different credential is supplied.
            identity_changed=bool(key) or (p=='cloudflare' and account!=x['account'])
            # Validate the proposal without changing the live session key. An
            # uncertain identity requires an explicit key, or explicit forget.
            if not key and not secret(p,x):raise ValueError('Introdu cheia API')
            x.update(account=account,confirmed=True)
            if shared is not None:
                s=limits(shared)
                for k,v in DEFAULT_SHARED.get(p,{}).items():
                    if not 0<s[k]<=v:raise ValueError(f'{k}: limita maximă implicită este {v}; confirmă o valoare pozitivă mai mică sau egală')
                x['shared']=s
            if p=='nvidia' and safety_calls is not None:
                if type(safety_calls) is not int or not 1<=safety_calls<=10000:raise ValueError('Buget local NVIDIA: 1–10000 apeluri/24h')
                x['safety_calls']=safety_calls
            if key and windows:
                encrypted=credentials._dpapi(key.encode())
                # Preserve the existing DPAPI readback validation without
                # removing any current in-memory key before persistence.
                if credentials._dpapi(encrypted,decrypt=True).decode('utf-8')!=key:
                    raise ValueError('Cheie invalidă')
                x['encrypted_key']=base64.b64encode(encrypted).decode()
            if identity_changed:
                rotation_attempted=True
                _UNCERTAIN_PROVIDER_KEYS.add(p)
                c.execute('DELETE FROM telemetry WHERE provider=?',(p,))
                # Previous account/model authorization never transfers to a
                # new credential or distinct Cloudflare account selector.
                for m in x['models'].values():m['enabled']=False
            write(c,p,x)
        # Positive commit/close plus exact row readback/close before credential
        # publication. Existing exclusive operator activity excludes transport.
        if rotation_attempted:
            with db() as c:
                if read(c,p)!=x:raise ValueError('Provider configuration readback unconfirmed')
        if key:
            if windows:SESSION.pop(p,None)
            else:
                SESSION[p]=key
                if SESSION.get(p)!=key:raise ValueError('Provider configuration publication unconfirmed')
        if rotation_attempted:_UNCERTAIN_PROVIDER_KEYS.discard(p)
        result=status(p)
        if rotation_attempted and (result['configured'] is not True or result['account']!=account
                or any(m['enabled'] for m in result['models'].values())):
            raise ValueError('Provider configuration readback unconfirmed')
        return result
    except BaseException:
        # Once the rotation has touched persistence, completion may be unknown.
        # Do not keep a usable volatile key paired with an uncertain config.
        # Pre-write validation failures leave the previous key/state unchanged.
        if rotation_attempted:
            _UNCERTAIN_PROVIDER_KEYS.add(p)
            SESSION.pop(p,None)
        raise

def set_nvidia_safety(calls):
    if type(calls) is not int or not 1<=calls<=10000:raise ValueError('Buget local NVIDIA: 1–10000 apeluri/24h')
    with db() as c:
        c.execute('BEGIN IMMEDIATE');x=read(c,'nvidia');x['safety_calls']=calls;write(c,'nvidia',x)
    return status('nvidia')

def forget(p):
    check(p)
    attempted=False
    try:
        with db() as c:
            c.execute('BEGIN IMMEDIATE');x=read(c,p);x.pop('encrypted_key',None);x['confirmed']=False
            for m in x['models'].values():m['enabled']=False
            attempted=True
            _UNCERTAIN_PROVIDER_KEYS.add(p)
            write(c,p,x)
        with db() as c:
            if read(c,p)!=x:raise ValueError('Provider removal readback unconfirmed')
        SESSION.pop(p,None)
        # Only independently completed explicit forget clears the fence.
        _UNCERTAIN_PROVIDER_KEYS.discard(p)
        result=status(p)
        if (result['configured'] is not False or result['persisted'] is not False
                or any(m['enabled'] for m in result['models'].values())):
            raise ValueError('Provider removal readback unconfirmed')
        return result
    except BaseException:
        if attempted:
            _UNCERTAIN_PROVIDER_KEYS.add(p)
            SESSION.pop(p,None)
        raise


def http_error_detail(error,key):
    """Only return a short, sanitized API error; never show full HTML or headers."""
    try:
        raw=error.read(8192).decode('utf-8',errors='replace')
    except Exception:
        return ''
    if re.search(r'(?:error(?:\s+code)?[:\s]+1010|(?:error|reference)\s+(?:number|code)[:\s]+1010)',raw,re.I):
        return 'Cloudflare 1010 — clientul HTTP a fost refuzat; verifică accesul API.'
    try:
        obj=json.loads(raw)
        err=obj.get('error',{}) if isinstance(obj,dict) else {}
        if not err and isinstance(obj,dict) and isinstance(obj.get('errors'),list) and obj['errors']:
            err=obj['errors'][0]
        if not err and isinstance(obj,dict):
            problem=obj.get('detail')
            if isinstance(problem,str):
                err={'message':problem}
            elif isinstance(problem,list) and problem and isinstance(problem[0],dict):
                err={'type':problem[0].get('type'),'message':problem[0].get('msg')}
        if not isinstance(err,dict):return ''
        fields=[str(err.get(k)) for k in ('code','type','message') if isinstance(err.get(k),(str,int))]
        detail=' — '.join(fields)
        if key:detail=detail.replace(key,'[redacted]')
        detail=re.sub(r'(?i)Bearer\s+[^\s,;]+','Bearer [redacted]',detail)
        detail=re.sub(r'(?i)\b(?:gsk_|sk-|nvapi-)[A-Za-z0-9_-]+','[redacted]',detail)
        return ' '.join(detail.split())[:400]
    except (ValueError,TypeError,AttributeError):
        return ''

def reset_seconds(value):
    if not isinstance(value,str):return None
    if re.fullmatch(r'\d+(?:\.\d+)?',value):return float(value)
    if not re.fullmatch(r'(?:\d+(?:\.\d+)?(?:h|m|s|ms))+',value):return None
    return sum(float(n)*{'h':3600,'m':60,'s':1,'ms':.001}[u] for n,u in re.findall(r'(\d+(?:\.\d+)?)(ms|h|m|s)',value))

def record_rate_headers(p,model,headers,failed=False):
    if not model or headers is None:return
    now=time.time();obj={}
    if p=='groq':
        for field,suffix in (('rpd','requests'),('tpm','tokens')):
            vals=[headers.get('x-ratelimit-'+a+'-'+suffix) for a in ('limit','remaining','reset')]
            try:
                limit,remaining=int(vals[0]),int(vals[1]);seconds=reset_seconds(vals[2])
                if seconds is not None and 0<=seconds<=172800 and 0<=remaining<=limit<=1000000000:
                    obj[field]={'limit':limit,'remaining':remaining,'until':now+seconds,'at':now}
            except (TypeError,ValueError):pass
    if failed:
        delay=reset_seconds(headers.get('retry-after'))
        obj['cooldown_until']=now+min(86400,max(1,delay if delay is not None else 60))
    if not obj:return
    with db() as c:
        c.execute('BEGIN IMMEDIATE');c.execute('INSERT OR REPLACE INTO telemetry VALUES (?,?,?)',(p,model,json.dumps(obj)))

def live_limits(c,p,model,now):
    r=c.execute('SELECT payload FROM telemetry WHERE provider=? AND model=?',(p,model)).fetchone()
    if not r:return {}
    raw=json.loads(r[0]);out={}
    for k in ('rpd','tpm'):
        v=raw.get(k)
        if v and v['until']>now:
            a=c.execute('SELECT COUNT(*),COALESCE(SUM(tokens),0) FROM usage WHERE provider=? AND model=? AND ts>?',(p,model,v['at'])).fetchone()
            out[k]={**v,'remaining':max(0,v['remaining']-a[0 if k=='rpd' else 1])}
    if raw.get('cooldown_until',0)>now:out['cooldown_until']=raw['cooldown_until']
    return out

def read_inference_response(response,deadline):
    # A provider can keep the connection active with small chunks while the result is pending.
    raw=bytearray()
    while time.monotonic()<deadline:
        chunk=response.read1(min(65536,MAX_RESPONSE_BYTES-len(raw)+1))
        if not chunk:
            return raw
        raw.extend(chunk)
        if len(raw)>MAX_RESPONSE_BYTES:
            raise RuntimeError('Răspuns API prea mare')
    raise TimeoutError()

def request(p,x,path,body=None,timeout_seconds=None):
    import execution_authority as authority
    import hashlib
    active=authority.recheck()
    if body is None:
        if active.action=='metadata' and active.route=='metadata:'+p and active.effect_used:
            if not (path=='/models' or path.startswith('/models/search?') or path.startswith('/v1/models?')):
                raise authority.SecurityDenied('metadata_path_denied')
        elif not (p=='openrouter' and path=='/models' and active.route.startswith('openrouter:') and active.effect_used and not active.transport_used):
            raise authority.SecurityDenied('metadata_effect_denied')
    else:
        expected_path='/v2/chat' if p=='cohere' else '/v1/chat/completions' if p=='cloudflare' else '/chat/completions'
        prompt=body.get('messages',[{}])
        if (path!=expected_path or not active.effect_used or active.transport_used or active.route!=p+':'+str(body.get('model')) or
            not isinstance(prompt,list) or len(prompt)!=1 or not isinstance(prompt[0],dict) or prompt[0].get('role')!='user' or
            not isinstance(prompt[0].get('content'),str) or hashlib.sha256(prompt[0]['content'].encode()).hexdigest()!=active.prompt_digest):
            raise authority.SecurityDenied('transport_effect_denied')
        active.transport_used=True
    return _request_impl(p,x,path,body,min(timeout_seconds or 120,active.seconds))

def _request_impl(p,x,path,body=None,timeout_seconds=None):
    base=PROVIDERS[p][1]
    if p=='cloudflare':base+='/'+x['account']+'/ai'
    key=secret(p,x)
    if not key or not x.get('confirmed'):raise ValueError('Configurează mai întâi furnizorul')
    req=Request(base+path,data=None if body is None else json.dumps(body).encode(),headers={'Authorization':'Bearer '+key,'Content-Type':'application/json','Accept':'application/json','User-Agent':USER_AGENT})
    timeout=(timeout_seconds if type(timeout_seconds) is int and 1<=timeout_seconds<=300 else 120) if body is not None else 35
    deadline=time.monotonic()+timeout
    try:
        with build_opener(NoRedirect()).open(req,timeout=timeout) as r:
            raw=r.read(MAX_RESPONSE_BYTES+1) if body is None else read_inference_response(r,deadline)
            if len(raw)>MAX_RESPONSE_BYTES:raise RuntimeError('Răspuns API prea mare')
            if body is not None:record_rate_headers(p,body.get('model'),getattr(r,'headers',None))
            return json.loads(raw)
    except HTTPError as e:
        if body is not None and e.code==429:record_rate_headers(p,body.get('model'),e.headers,True)
        detail=http_error_detail(e,key)
        raise RuntimeError(f'{p}: HTTP {e.code} (fără retry automat)'+(f' — {detail}' if detail else '')) from None
    except (URLError,TimeoutError) as error:
        if isinstance(getattr(error,'reason',error),TimeoutError):
            raise RuntimeError(f'{p}: timp de răspuns API depășit') from None
        raise RuntimeError(f'{p}: conexiune indisponibilă') from None

def zero_priced(row):
    price=row.get('pricing') or {}
    if not isinstance(price,dict) or not all(k in price for k in ('prompt','completion')):return False
    try:return all(float(v)==0 for v in price.values() if v is not None) and all(price[k] is not None for k in ('prompt','completion'))
    except (ValueError,TypeError):return False

def classify(p,row):
    if p == 'cloudflare':
        # Cloudflare uses the model name for inference and a UUID for catalog metadata.
        mid = row.get('name')
        if not isinstance(mid, str) or not re.fullmatch(r'@(?:cf|hf)/[A-Za-z0-9._-]+/[A-Za-z0-9._-]+', mid):
            return None
    else:
        mid = row.get('id') or row.get('name')
    if not isinstance(mid,str) or not re.fullmatch(r'[A-Za-z0-9@][A-Za-z0-9_.:/@+ -]{0,149}',mid):return None
    desc=' '.join(str(row.get(k,'')) for k in ('task','type','endpoints','architecture')).lower()
    name=mid.lower();candidate=not any(s in name for s in ('embed','rerank','whisper','tts','transcribe','moderation','guard','speech','diffusion','image-generation','ocr','safeguard','orpheus','span-01','decision','voice-turbo','fish-audio','lyria'))
    if p=='nvidia' and mid in NVIDIA_SPECIAL:candidate=False
    if p=='cohere':candidate='chat' in (row.get('endpoints') or []) and not row.get('is_deprecated',False)
    if p=='cloudflare':candidate='text generation' in desc or 'text-generation' in desc
    if p=='openrouter':
        arch=row.get('architecture') or {};candidate=candidate and 'text' in (arch.get('output_modalities') or []) and 'text' in (arch.get('input_modalities') or []) and mid!='openrouter/free' and not mid.startswith('openrouter/auto')
    free=(zero_priced(row) and mid.endswith(':free')) if p=='openrouter' else None
    if p=='cloudflare' and (row.get('requires_paid_plan') is True or row.get('paid') is True):candidate=False;free=False
    preset={}
    if p=='groq' and mid in GROQ_PUBLIC_LIMITS:
        preset=model_limits(p,mid,{})
        if mid not in GROQ_DEFAULT:candidate=False
    if p=='cohere' and candidate:preset={'rpm':20}
    return mid,{'candidate':bool(candidate),'zero_price':free,'present':True,'enabled':False,'limits':preset,'neuron_reserve':0,'context':row.get('context_length') or row.get('context_window'),'label':str(row.get('name') or mid)[:160]}

def discover(p):
    import execution_authority as authority
    authority.tool_sink('metadata','metadata:'+p,{'provider':p})
    return _discover_impl(p)

def _discover_impl(p):
    check(p)
    with db() as c:x=read(c,p)
    rows=[]
    if p=='cloudflare':
        for page in range(1,101):
            obj=request(p,x,'/models/search?'+urlencode({'page':page,'per_page':50}));items=obj.get('result',[])
            if obj.get('success') is False:raise RuntimeError('Cloudflare: catalog indisponibil')
            rows.extend(items);info=obj.get('result_info') or {}
            if len(items)<50 or page>=info.get('total_pages',999999):break
    elif p=='cohere':
        next_token=None;seen=set()
        for _ in range(100):
            obj=request(p,x,'/v1/models?'+urlencode({'page_size':100,**({'page_token':next_token} if next_token else {})}));rows.extend(obj.get('models',[]));next_token=obj.get('next_page_token')
            if not next_token or next_token in seen:break
            seen.add(next_token)
    else:
        rows=request(p,x,'/models').get('data',[])
    if not isinstance(rows,list) or not rows:raise RuntimeError('Catalog gol sau format necunoscut; păstrez catalogul anterior')
    new=dict(filter(None,(classify(p,r) for r in rows if isinstance(r,dict))))
    if not new:raise RuntimeError('Niciun ID valid în catalog')
    with db() as c:
        c.execute('BEGIN IMMEDIATE');x=read(c,p)
        for m,v in x['models'].items():
            if p=='nvidia' and v.get('documented_endpoint') and m not in new:continue
            v['present']=False;v['enabled']=False if m not in new else v['enabled']
        for m,v in new.items():
            old=x['models'].get(m,{})
            for k in ('neuron_reserve','enabled'):
                if k in old:v[k]=old[k]
            v['limits']={**v['limits'],**old.get('limits',{})}
            if (not v['candidate'] and not (p=='nvidia' and m in NVIDIA_SPECIAL)) or v['zero_price'] is False:v['enabled']=False
            x['models'][m]=v
        x['updated']=time.time();write(c,p,x)
    return status(p)

def authorize(p,model,enabled,raw,neuron_reserve=0):
    check(p)
    if type(enabled) is not bool:raise ValueError('Stare invalidă')
    l=limits(raw)
    if type(neuron_reserve) is not int or not 0<=neuron_reserve<=10000:raise ValueError('Rezervă Neurons invalidă')
    with db() as c:
        c.execute('BEGIN IMMEDIATE');x=read(c,p);m=x['models'].get(model)
        if not m:raise ValueError('Sincronizează catalogul mai întâi')
        if enabled:
            if p=='openrouter' and (not model.endswith(':free') or m['zero_price'] is not True):raise ValueError('Numai variante OpenRouter :free cu preț zero')
            if not x['confirmed'] or not secret(p,x) or not m['present'] or not is_text_candidate(p,model,m) or m['zero_price'] is False:raise ValueError('Model neeligibil pentru test text gratuit')
            s=x['shared']
            if not finite_budget(p,x,l):raise ValueError('Setează o limită reală zilnică/lunară sau Neurons')
            if p=='cloudflare' and not 0<neuron_reserve<=s.get('neurons',0):raise ValueError('Confirmă eligibilitatea Free a modelului și o rezervă conservatoare Neurons/apel')
        m.update(enabled=enabled,limits=l,neuron_reserve=neuron_reserve);write(c,p,x)
    return status(p)

def register_nvidia():
    with db() as c:
        c.execute('BEGIN IMMEDIATE');x=read(c,'nvidia')
        for mid in (*NVIDIA_CHAT,*NVIDIA_SPECIAL):
            if mid not in x['models']:
                x['models'][mid]={'candidate':mid in NVIDIA_CHAT,'zero_price':None,'present':True,'enabled':False,'limits':{},'neuron_reserve':0,'context':None,'label':mid,'documented_endpoint':True}
        write(c,'nvidia',x)
    return status('nvidia')

def authorize_special(model,enabled):
    if model not in NVIDIA_SPECIAL or type(enabled) is not bool:raise ValueError('Instrument invalid')
    with db() as c:
        c.execute('BEGIN IMMEDIATE');x=read(c,'nvidia');m=x['models'].get(model)
        if not m or not m.get('present'):raise ValueError('Înregistrează catalogul documentat')
        if enabled and (not x['confirmed'] or not secret('nvidia',x) or m['zero_price'] is False):raise ValueError('Confirmă contul gratuit NVIDIA')
        m['enabled']=enabled;write(c,'nvidia',x)
    return status('nvidia')

def model_limits(p,model,raw):
    if p=='groq' and model in GROQ_PUBLIC_LIMITS:
        if type(raw) is not dict:raise ValueError('Limite invalide')
        out=dict(raw)
        for k,ceiling in zip(('rpm','rpd','tpm','tpd'),GROQ_PUBLIC_LIMITS[model]):
            v=out.get(k,0)
            if type(v) is not int or v<0:raise ValueError('Limită invalidă: '+k)
            out[k]=min(v,ceiling) if v else ceiling
        return out
    return dict(raw)

def usage(c,p,model=None,now=None):
    now=time.time() if now is None else now
    def q(window):
        sql='SELECT COUNT(*),COALESCE(SUM(tokens),0),COALESCE(SUM(neurons),0) FROM usage WHERE provider=? AND ts>?';args=[p,now-window]
        if model is not None:sql+=' AND model=?';args.append(model)
        return c.execute(sql,args).fetchone()
    minute=q(60);day=q(86400);month=q(31*86400)
    # Cloudflare Neurons reset at midnight UTC; other local windows remain rolling.
    neurons=q(now%86400)[2] if p=='cloudflare' else day[2]
    return dict(rpm=minute[0],tpm=minute[1],rpd=day[0],tpd=day[1],monthly=month[0],neurons=neurons)

def is_text_candidate(p,mid,m):
    if p=='nvidia' and mid in NVIDIA_SPECIAL:return False
    return bool(m.get('candidate')) and not (p=='groq' and any(x in mid.lower() for x in ('orpheus','whisper','prompt-guard','safeguard')))

def eligibility(p,mid,m):
    if m.get('zero_price') is False:return 'paid'
    if m.get('zero_price') is True:return 'free'
    if m.get('enabled'):return 'free'
    if p=='groq' and (mid in GROQ_DEFAULT or m.get('limits',{}).get('rpd') and not m.get('candidate')):return 'free'
    if p=='cohere' and m.get('candidate'):return 'trial'
    return 'unknown'

def status(p):
    with db() as c:
        x=read(c,p);models={m:{**v,'limits':model_limits(p,m,v['limits']),'candidate':is_text_candidate(p,m,v),'usage':usage(c,p,m),'telemetry':live_limits(c,p,m,time.time()),'eligibility':eligibility(p,m,v)} for m,v in x['models'].items()}
        try:configured=bool(secret(p,x)) and x['confirmed']
        except Exception:configured=False
        return {'provider':p,'name':PROVIDERS[p][0],'configured':configured,'persisted':bool(x.get('encrypted_key')),'account':x['account'],'shared':x['shared'],'safety_calls':safety(x,p),'legacy_rpd':x.get('legacy_rpd',{}),'defaults':DEFAULT_SHARED.get(p,{}),'usage':usage(c,p),'models':models,'updated':x['updated']}

def all_status():return {p:status(p) for p in PROVIDERS}

# Published Cloudflare Neurons per million tokens, 2026-11-18 pricing snapshot.
# https://developers.cloudflare.com/workers-ai/platform/pricing/ — not live billing.
CF_NEURONS={
 '@cf/meta/llama-3.2-11b-vision-instruct':(4410,61493),
 '@cf/meta/llama-3.3-70b-instruct-fp8-fast':(26668,204805),
 '@cf/meta/llama-4-scout-17b-16e-instruct':(24545,77273),
 '@cf/mistralai/mistral-small-3.1-24b-instruct':(31876,50488),
 '@cf/qwen/qwen2.5-coder-32b-instruct':(60000,90909),
 '@cf/qwen/qwen3.8-27b':(40909,290909),
 '@cf/openai/gpt-oss-120b':(31818,68182),
 '@cf/openai/gpt-oss-20b':(18182,27273),
 '@cf/aisingapore/gemma-sea-lion-v4-27b-it':(31876,50488),
 '@cf/ibm-granite/granite-4.0-h-micro':(1542,10158),
 '@cf/zai-org/glm-4.7-flash':(5500,36400),
 '@cf/google/gemma-4-26b-a4b-it':(9091,27273),
}
def neuron_budget(model,input_tokens,output_tokens,manual):
    import math
    rate=CF_NEURONS.get(model)
    return max(manual,math.ceil(1.2*(input_tokens*rate[0]+output_tokens*rate[1])/1000000)) if rate else manual

def reserve(p,model,prompt,max_output,special=False,*,execution_id=None):
    with db() as c:
        c.execute('BEGIN IMMEDIATE');x=read(c,p);m=x['models'].get(model)
        if not m or not m['enabled'] or not m['present'] or not (is_text_candidate(p,model,m) or (special and p=='nvidia' and model in NVIDIA_SPECIAL)) or m['zero_price'] is False or not x['confirmed'] or not secret(p,x):raise ValueError('Model neautorizat')
        if p=='openrouter' and (not model.endswith(':free') or m['zero_price'] is not True):raise ValueError('Numai variante OpenRouter :free cu preț zero')
        if not finite_budget(p,x,m['limits']):raise ValueError('Buget finit obligatoriu')
        if p=='cloudflare' and not 0<m['neuron_reserve']<=x['shared'].get('neurons',0):raise ValueError('Rezervă Neurons obligatorie')
        tokens=quotas.estimate_input(prompt)+max_output;neurons=neuron_budget(model,quotas.estimate_input(prompt),max_output,m['neuron_reserve']) if p=='cloudflare' else m['neuron_reserve'];now=time.time()
        inc={'rpm':1,'rpd':1,'monthly':1,'tpm':tokens,'tpd':tokens,'neurons':neurons}
        for lim,u in ((x['shared'],usage(c,p,now=now)),(model_limits(p,model,m['limits']),usage(c,p,model,now))):
            for k,v in lim.items():
                if v and u[k]+inc[k]>v:raise RuntimeError(f'Limită locală {k} — {p}/{model}')
        if p=='nvidia' and usage(c,p,now=now)['rpm']>=30:raise RuntimeError('Limită operațională locală NVIDIA: 30 RPM (nu cotă furnizor)')
        if safety(x,p) and usage(c,p,now=now)['rpd']>=safety(x,p):raise RuntimeError('Buget local de siguranță NVIDIA epuizat (nu cotă furnizor)')
        live=live_limits(c,p,model,now)
        if live.get('cooldown_until',0)>now:raise RuntimeError('Pauză după HTTP 429 — '+p+'/'+model)
        for k in ('rpd','tpm'):
            if k in live and inc[k]>live[k]['remaining']:raise RuntimeError('Limită raportată de API '+k+' — '+p+'/'+model)
        x['_reservation_id']=c.execute('INSERT INTO usage VALUES (?,?,?,?,?)',(p,model,now,tokens,neurons)).lastrowid
        if execution_id is not None:
            try:c.execute('INSERT INTO usage_execution_links VALUES (?,?)',(execution_id,x['_reservation_id']))
            except sqlite3.IntegrityError:raise RuntimeError('Execution reservation already recorded') from None
    return x

def generate(p,model,prompt,metrics,settings):
    import execution_authority as authority
    active=authority.recheck()
    settings={**settings,'timeout_seconds':min(settings.get('timeout_seconds',120),active.seconds)}
    authority.provider_sink(p+':'+model,prompt,settings)
    return _generate_impl(p,model,prompt,metrics,settings,checked=True)

def _generate_impl(p,model,prompt,metrics,settings,checked=False):
    max_output=settings.get('max_output_tokens',4096)
    # Price may have changed since discovery. Refresh exact catalog pricing before each OpenRouter inference.
    if p=='openrouter':
        _discover_impl(p)
    if checked:
        import execution_authority as authority
        ident=authority.provider_reservation(p+':'+model)
        x=reserve(p,model,prompt,max_output,execution_id=ident)
        authority.record_quota(p+':'+model,p+':'+str(x['_reservation_id']))
    else:x=reserve(p,model,prompt,max_output)
    metrics['requests']=1
    body={'model':model,'messages':[{'role':'user','content':prompt}],'temperature':settings.get('temperature',.1),'max_tokens':max_output,'stream':False}
    if p=='groq':body['max_completion_tokens']=body.pop('max_tokens')
    if p=='openrouter':body['provider']={'max_price':{'prompt':0,'completion':0,'request':0,'image':0},'allow_fallbacks':False}
    transport={'timeout_seconds':settings['timeout_seconds']} if 'timeout_seconds' in settings else {}
    if p=='cohere':
        obj=request(p,x,'/v2/chat',body,**transport);answer='\n'.join(v['text'] for v in obj.get('message',{}).get('content',[]) if v.get('type')=='text');u=obj.get('usage',{}).get('tokens',{});pairs={'promptTokenCount':u.get('input_tokens'),'candidatesTokenCount':u.get('output_tokens')};finish=obj.get('finish_reason')
    else:
        obj=request(p,x,'/v1/chat/completions' if p=='cloudflare' else '/chat/completions',body,**transport);choice=obj['choices'][0];answer=choice.get('message',{}).get('content');u=obj.get('usage') or {};pairs={'promptTokenCount':u.get('prompt_tokens'),'candidatesTokenCount':u.get('completion_tokens'),'totalTokenCount':u.get('total_tokens'),'thoughtsTokenCount':(u.get('completion_tokens_details') or {}).get('reasoning_tokens'),'cachedContentTokenCount':(u.get('prompt_tokens_details') or {}).get('cached_tokens')};finish=choice.get('finish_reason')
    actual=pairs.get('totalTokenCount')
    if type(actual) is int and actual>0 and actual>=(pairs.get('promptTokenCount') or 0)+(pairs.get('candidatesTokenCount') or 0):
        with db() as c:
            c.execute('BEGIN IMMEDIATE')
            c.execute('UPDATE usage SET tokens=? WHERE rowid=?',(actual,x['_reservation_id']))
            # Release excess reserved Neurons only for a published rate and complete usage.
            if p=='cloudflare' and model in CF_NEURONS and type(pairs.get('promptTokenCount')) is int and type(pairs.get('candidatesTokenCount')) is int:
                n=pairs['promptTokenCount'];cfg=x['models'][model]
                c.execute('UPDATE usage SET neurons=? WHERE rowid=?',(neuron_budget(model,n,actual-n,cfg['neuron_reserve']),x['_reservation_id']))
    if obj.get('model'):metrics['modelVersion']=str(obj['model'])
    if finish:metrics['finishReason']=str(finish)
    metrics.update({k:v for k,v in pairs.items() if type(v) is int and v>=0})
    if p=='openrouter' and isinstance(u.get('cost'),(float,int)) and u['cost']>0:
        # Freeze authorization immediately if provider reports unexpected billing.
        with db() as c:
            c.execute('BEGIN IMMEDIATE');cfg=read(c,p);cfg['confirmed']=False;write(c,p,cfg)
        raise RuntimeError('Cost neașteptat raportat; furnizor blocat')
    if not isinstance(answer,str) or not answer.strip():raise RuntimeError('Răspuns text absent')
    if p=='openrouter' and obj.get('model') and obj['model']!=model:raise RuntimeError('Model diferit de cel cerut; rezultat necomparabil')
    return answer


def bulk_authorize(p, selected=None, neuron_reserve=0):
    """One explicit confirmation. Unknown providers require individually selected IDs.
    No generation; only present text candidates with finite budgets may be enabled.
    """
    check(p)
    if selected is not None and (not isinstance(selected,list) or len(selected)>1000 or not all(isinstance(m,str) for m in selected)):
        raise ValueError('Selecție invalidă')
    if p in ('nvidia','cloudflare') and not selected:raise ValueError('Selectează explicit modelele confirmate gratuite')
    if type(neuron_reserve) is not int or not 0<=neuron_reserve<=10000:raise ValueError('Rezervă Neurons invalidă')
    with db() as c:
        c.execute('BEGIN IMMEDIATE');x=read(c,p)
        if not x['confirmed'] or not secret(p,x):raise ValueError('Configurează furnizorul')
        count=0;skipped=[];shared=x['shared']
        for mid,m in x['models'].items():
            if selected is not None and mid not in selected:continue
            if not m['present'] or not is_text_candidate(p,mid,m) or m['zero_price'] is False:continue
            if p=='groq' and mid not in GROQ_DEFAULT and selected is None:continue
            if p=='openrouter' and (m['zero_price'] is not True or not mid.endswith(':free')):continue
            if not finite_budget(p,x,m['limits']):skipped.append(mid);continue
            if p=='cloudflare':
                nr=neuron_reserve or m.get('neuron_reserve',0)
                if not 0<nr<=shared.get('neurons',0):skipped.append(mid);continue
                m['neuron_reserve']=nr
            if not m['enabled']:count+=1
            m['enabled']=True
        write(c,p,x)
    return {'authorized':count,'skipped':skipped,'status':status(p)}

if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser(description='Cataloguri și cote locale, fără afișarea cheilor')
    parser.add_argument('command',choices=['status','discover']);parser.add_argument('--provider',choices=list(PROVIDERS));args=parser.parse_args()
    if args.command=='discover' and not args.provider:parser.error('--provider este obligatoriu')
    import export_guard
    if args.command=='discover':
        import execution_authority as authority
        result=authority.operator_call('metadata',{'provider':args.provider},lambda:discover(args.provider),route='metadata:'+args.provider)
    else:result=status(args.provider) if args.provider else all_status()
    print(export_guard.checked_text(json.dumps(result,ensure_ascii=False,indent=2)))

def reservation_matches(execution_id,provider,model,row):
    with db() as c:
        return c.execute("SELECT 1 FROM usage_execution_links l JOIN usage u ON u.rowid=l.usage_id "
                         "WHERE l.execution_id=? AND l.usage_id=? AND u.provider=? AND u.model=?",
                         (execution_id,row,provider,model)).fetchone() is not None
