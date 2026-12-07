"""Explicit NVIDIA specialist adapters. Fixed hosts, same persistent quota ledger as text.
No inference on import or registry inspection. All input is untrusted data.
"""
import base64, json, time, uuid, math
from urllib.request import Request
from secure_http import build_opener
from urllib.error import HTTPError, URLError
import external_providers as xp
import semantic_memory as sm

SPEC=xp.NVIDIA_SPECIAL
AI='https://ai.api.nvidia.com/v1/'

def image_bytes(value):
    if not isinstance(value,str) or len(value)>1400000:raise ValueError('Imagine PNG/JPEG, maximum ~1 MB')
    b=base64.b64decode(value,validate=True)
    if b.startswith(b'\x89PNG\r\n\x1a\n'):mime='image/png'
    elif b.startswith(b'\xff\xd8\xff'):mime='image/jpeg'
    else:raise ValueError('Imagine invalidă')
    # Scan the decoded attachment, not only its compound base64 representation.
    import export_guard
    from security_control import SecurityDenied
    if not export_guard.permitted(b):
        raise SecurityDenied('known_secret_or_registry_unavailable')
    return b,mime

def text_list(xs):
    if not isinstance(xs,list) or not 1<=len(xs)<=32 or any(not isinstance(x,str) or not x or len(x)>12000 for x in xs):raise ValueError('1–32 texte, max 12000 caractere fiecare')
    return xs

def build(model,args):
    if model not in SPEC or not isinstance(args,dict):raise ValueError('Instrument invalid')
    kind=SPEC[model];url=None;mime='application/json'
    if kind=='embedding':
        typ=args.get('input_type','passage')
        if typ not in ('query','passage'):raise ValueError('input_type invalid')
        body={'model':model,'input':text_list(args.get('texts')),'input_type':typ,'encoding_format':'float','truncate':'NONE'};path='embeddings';base=xp.PROVIDERS['nvidia'][1]+'/'
    elif kind=='rerank':
        q=text_list([args.get('query')])[0];body={'model':model,'query':{'text':q},'passages':[{'text':x} for x in text_list(args.get('passages'))],'truncate':'NONE'};base=AI;path='retrieval/'+model+'/reranking'
    elif kind=='parse':
        raw,im=image_bytes(args.get('image_base64'));boundary='rsa-'+uuid.uuid4().hex;mime='multipart/form-data; boundary='+boundary
        ext='png' if im=='image/png' else 'jpg'
        data=(f'--{boundary}\r\nContent-Disposition: form-data; name="document"; filename="page.{ext}"\r\nContent-Type: {im}\r\n\r\n'.encode()+raw+f'\r\n--{boundary}\r\nContent-Disposition: form-data; name="options"\r\nContent-Type: application/json\r\n\r\n'.encode()+b'{"decoding":{"max_output_tokens":2048}}'+f'\r\n--{boundary}--\r\n'.encode())
        return AI+'retrieval/'+model+'/parse',data,mime
    elif kind=='vision':
        raw,im=image_bytes(args.get('image_base64'));prompt=text_list([args.get('prompt')])[0];body={'model':model,'messages':[{'role':'user','content':[{'type':'text','text':prompt},{'type':'image_url','image_url':{'url':'data:'+im+';base64,'+base64.b64encode(raw).decode()}}]}],'max_tokens':2048,'stream':False};base=xp.PROVIDERS['nvidia'][1]+'/';path='chat/completions'
    else:
        payload=args.get('payload');required=('task','schema','context','predict','output')
        if not isinstance(payload,dict) or not all(isinstance(payload.get(k),dict) for k in required):raise ValueError('Kumo necesită task/schema/context/predict/output conform documentației')
        # Never pass remote references, URLs, credentials or other executable options.
        def validate(v):
            if isinstance(v,dict):
                for k,x in v.items():
                    if k.lower() in ('url','uri','path','file','api_key','token','authorization'):raise ValueError('Kumo acceptă doar date inline')
                    if k=='format' and x!='arrays':raise ValueError('Numai format arrays')
                    validate(x)
            elif isinstance(v,list):
                for x in v:validate(x)
        validate(payload);body={k:payload[k] for k in required};body['model']=model.split('/')[-1];base=AI;path='structured-data/'+model+'/predictions'
    data=json.dumps(body,allow_nan=False).encode();
    if len(data)>1600000:raise ValueError('Cerere prea mare')
    return base+path,data,mime

def call(model,args,confirmed=False,*,authorized=False):
    if confirmed is not True:raise ValueError('Confirmă trimiterea datelor și consumul NVIDIA')
    if authorized is not True:raise PermissionError('Explicit operator authorization required')
    import hashlib
    import execution_authority as authority
    digest=hashlib.sha256(json.dumps(args,sort_keys=True,allow_nan=False).encode()).hexdigest()
    wire=build(model,args)
    def effect():
        active=authority.provider_sink('nvidia:'+model,digest,{'specialist':model,'wire_url':wire[0],
                        'wire_sha256':hashlib.sha256(wire[1]).hexdigest(),'wire_mime':wire[2]})
        return _call_impl(model,args,active.seconds,wire=wire)
    import export_guard
    if not export_guard.permitted(json.dumps(args,ensure_ascii=False,allow_nan=False).encode()):
        raise authority.SecurityDenied('known_secret_or_registry_unavailable')
    return authority.operator_call('delegate',{'prompt':digest,'model':model},effect,route='nvidia:'+model)

def _call_impl(model,args,seconds=120,*,wire=None):
    if wire is None:raise PermissionError('Wire binding required')
    url,data,mime=wire
    # Count the actual request once; reserve text conservatively, image tokens unknown.
    import execution_authority as authority
    ident=authority.provider_reservation('nvidia:'+model)
    x=xp.reserve('nvidia',model,json.dumps({k:v for k,v in args.items() if k!='image_base64'}),2048,special=True,execution_id=ident)
    authority.record_quota('nvidia:'+model,'nvidia:'+str(x['_reservation_id']))
    key=xp.secret('nvidia',x);req=Request(url,data=data,headers={'Authorization':'Bearer '+key,'Content-Type':mime,'Accept':'application/json','User-Agent':xp.USER_AGENT})
    try:
        with build_opener(xp.NoRedirect()).open(req,timeout=min(120,seconds)) as r:
            raw=r.read(8*1024*1024+1)
            if len(raw)>8*1024*1024:raise RuntimeError('Răspuns prea mare')
            if getattr(r,'status',200)!=200:raise RuntimeError('Răspuns asincron/nefinalizat; fără retry automat')
            obj=json.loads(raw)
    except HTTPError as e:
        if e.code==429:xp.record_rate_headers('nvidia',model,e.headers,True)
        raise RuntimeError('NVIDIA HTTP '+str(e.code)+' '+xp.http_error_detail(e,key)) from None
    except (URLError,TimeoutError):raise RuntimeError('NVIDIA indisponibil') from None
    if not isinstance(obj,dict):raise RuntimeError('Răspuns invalid')
    kind=SPEC[model]
    if kind=='embedding':
        rows=obj.get('data',[]);vectors=[sm.vector(r['embedding']) for r in sorted(rows,key=lambda a:a['index'])];
        if len(vectors)!=len(args['texts']) or len({len(v) for v in vectors})!=1:raise RuntimeError('Vectori incompleți')
        return {'vectors':vectors,'usage':obj.get('usage')}
    if kind=='rerank':
        rows=obj.get('rankings');n=len(args['passages'])
        if not isinstance(rows,list) or sorted(r.get('index',-1) for r in rows)!=list(range(n)):raise RuntimeError('Clasament incomplet')
        return {'rankings':rows,'usage':obj.get('usage')}
    if kind=='parse':
        if not isinstance(obj.get('content'),str) or not obj['content']:raise RuntimeError('Document fără text extras')
        return obj
    if kind=='vision':
        choice=obj['choices'][0];answer=choice['message'].get('content')
        if not isinstance(answer,str) or not answer:raise RuntimeError('Răspuns vizual absent')
        return {'content':answer,'finish_reason':choice.get('finish_reason'),'usage':obj.get('usage')}
    if not isinstance(obj.get('predictions'),list) or not obj['predictions']:raise RuntimeError('Predicții absente')
    return obj
