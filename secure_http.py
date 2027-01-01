"""Application-owned transport fence; no automatic redirects or proxy inheritance.

The request is checked before connecting; each actual socket write is fenced
against grant revocation and stop. DNS/TLS setup takes place outside the fence
and carries no application request body. Already transmitted remote work is
not cancellable by this module and must remain uncertain on interruption.
"""
import hashlib
import http.client
import json
import time
from urllib.parse import urlsplit, unquote
from urllib.request import (Request, build_opener as _build_opener, ProxyHandler,
                            HTTPHandler, HTTPSHandler, HTTPRedirectHandler)
from security_control import SecurityDenied, LAUNCH_GATE

_MAX_REQUEST=2*1024*1024
_MAX_RESPONSE=8*1024*1024
_MAX_LOCAL_INVENTORY=1024*1024
_MAX_CHUNK_FRAMING=64*1024

# Fixed host and path prefixes owned by adapters, not by model output.
_PROVIDERS={
    'groq':('api.groq.com','/openai/v1/'),
    'nvidia':('integrate.api.nvidia.com','/v1/'),
    'openrouter':('openrouter.ai','/api/v1/'),
    'cohere':('api.cohere.com','/v1/'),
    'cloudflare':('api.cloudflare.com','/client/v4/accounts/'),
    'gemini':('generativelanguage.googleapis.com','/v1beta/models'),
}

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):
        return None

def _body(raw):
    def unique(items):
        result={}
        for k,v in items:
            if k in result:raise ValueError('duplicate key')
            result[k]=v
        return result
    def reject(_):raise ValueError('invalid constant')
    try:
        obj=json.loads(raw,object_pairs_hook=unique,parse_constant=reject)
        if not isinstance(obj,dict):raise ValueError('body')
        return obj
    except (ValueError,TypeError,UnicodeError,RecursionError):
        raise SecurityDenied('transport_body_denied') from None


def _deny_local_cloud_model(model):
    """Refuse explicit Ollama cloud tags on the LOCAL route (not local proof)."""
    if type(model) is str:
        _,separator,tag=model.rsplit('/',1)[-1].rpartition(':')
        tag=tag.casefold()
        if separator and (tag=='cloud' or tag.endswith('-cloud')):
            raise SecurityDenied('local_cloud_model_denied')


def _wire_effect(active,request,url,method,path):
    import execution_authority as authority
    effect=authority.effect_payload()
    if method=='GET':
        if active.route=='crossref':
            from identity import USER_AGENT
            expected,_,_,_=authority.crossref_transport()
            if (request.full_url!=expected or request.data is not None
                    or {k.lower():v for k,v in request.header_items()}!={"user-agent":f"{USER_AGENT} (local research)"}):
                raise SecurityDenied('transport_effect_denied')
        elif active.route=='nasa_power':
            import data_engine
            if request.full_url!=data_engine.request_url(effect)[0]:raise SecurityDenied('transport_effect_denied')
        else:
            # Catalog reads only. No arbitrary provider GET paths or payloads.
            if active.action!='metadata' and active.route.split(':',1)[0]!='openrouter':raise SecurityDenied('transport_effect_denied')
            provider=active.route.split(':',1)[1] if active.action=='metadata' else 'openrouter'
            permitted={'gemini':'/v1beta/models','groq':'/openai/v1/models','nvidia':'/v1/models',
                       'openrouter':'/api/v1/models','cohere':'/v1/models'}
            import re
            if provider=='cloudflare':
                ok=re.fullmatch(r'/client/v4/accounts/[0-9a-fA-F]{32}/ai/models/search',path) is not None
            else:ok=path==permitted.get(provider)
            if not ok or request.data is not None:raise SecurityDenied('metadata_path_denied')
        return
    settings=effect.get('settings',{})
    local_body=None
    if active.route=='local':
        local_body=_body(request.data)
        _deny_local_cloud_model(local_body.get('model'))
    if settings.get('specialist'):
        if (settings.get('wire_url')!=request.full_url or settings.get('wire_sha256')!=hashlib.sha256(request.data or b'').hexdigest()
                or settings.get('wire_mime')!=request.get_header('Content-type')):
            raise SecurityDenied('transport_effect_denied')
        # Recheck the exact bound visual attachment against the current registry
        # at the transport admission point. Multipart raw bytes are also scanned
        # by _admit; vision embeds a compound base64 object inside JSON.
        import specialist_tools as st
        if not isinstance(settings['specialist'],str):
            raise SecurityDenied('transport_body_denied')
        if st.SPEC.get(settings['specialist'])=='vision':
            try:
                obj=_body(request.data)
                messages=obj['messages']
                content=messages[0]['content']
                if (not isinstance(messages,list) or len(messages)!=1
                        or not isinstance(content,list) or len(content)!=2
                        or content[0].get('type')!='text'
                        or not isinstance(content[0].get('text'),str)
                        or content[1].get('type')!='image_url'):
                    raise ValueError
                value=content[1]['image_url']['url']
                if not isinstance(value,str):raise ValueError
                prefix,sep,encoded=value.partition(';base64,')
                if not sep or prefix not in ('data:image/png','data:image/jpeg'):
                    raise ValueError
                _,mime=st.image_bytes(encoded)
                if prefix!='data:'+mime:raise ValueError
            except (KeyError,IndexError,TypeError,ValueError,AttributeError):
                raise SecurityDenied('transport_body_denied') from None
        return
    body=local_body if local_body is not None else _body(request.data)
    if active.action=='memory':
        if body!={'model':'embeddinggemma','input':effect.get('texts'),'truncate':False}:
            raise SecurityDenied('transport_effect_denied')
        return
    def text_digest(text):
        if not isinstance(text,str):raise SecurityDenied('transport_effect_denied')
        return hashlib.sha256(text.encode('utf-8')).hexdigest()
    if active.route.startswith('gemini:'):
        contents=body.get('contents')
        try:text=contents[0]['parts'][0]['text']
        except (KeyError,IndexError,TypeError):raise SecurityDenied('transport_effect_denied') from None
        cfg=body.get('generationConfig')
        if (set(body)!={'contents','generationConfig'} or contents!=[{'parts':[{'text':text}]}]
                or not isinstance(cfg,dict) or set(cfg)!={'maxOutputTokens','temperature'}
                or type(cfg['maxOutputTokens']) is not int or not 1<=cfg['maxOutputTokens']<=settings.get('max_output_tokens',4096)
                or cfg['temperature']!=settings.get('temperature',.2)):
            raise SecurityDenied('transport_effect_denied')
    else:
        messages=body.get('messages')
        try:text=messages[0]['content']
        except (KeyError,IndexError,TypeError):raise SecurityDenied('transport_effect_denied') from None
        if messages!=[{'role':'user','content':text}] or body.get('stream') is not False:
            raise SecurityDenied('transport_effect_denied')
        if active.route=='local':
            expected={'model':settings.get('model'),'messages':messages,'stream':False,
                      'options':{'temperature':settings.get('temperature',.2),'num_ctx':settings.get('context_window_tokens',8192),'num_predict':settings.get('max_output_tokens',3000)}}
            if settings.get('json_mode',settings.get('structured',False)):expected['format']='json'
        else:
            provider,model=active.route.split(':',1)
            token_key='max_completion_tokens' if provider=='groq' else 'max_tokens'
            expected={'model':model,'messages':messages,'stream':False,'temperature':settings.get('temperature',.1),
                      token_key:settings.get('max_output_tokens',4096)}
            if provider=='openrouter':expected['provider']={'max_price':{'prompt':0,'completion':0,'request':0,'image':0},'allow_fallbacks':False}
        if body!=expected:raise SecurityDenied('transport_effect_denied')
    if text_digest(text)!=effect.get('prompt_sha256'):raise SecurityDenied('transport_effect_denied')


def _admit(request):
    import execution_authority as authority
    import export_guard
    active=authority.recheck()
    if not active.effect_used:raise SecurityDenied('effect_not_bound')
    url=urlsplit(request.full_url)
    method=request.get_method()
    path=unquote(url.path)
    if (url.username or url.password or url.fragment or not url.hostname
            or '\\' in path or '..' in path.split('/') or '%' in path):
        raise SecurityDenied('transport_destination_denied')
    local=active.route=='local'
    if local:
        expected='/api/embed' if active.action=='memory' else '/api/chat'
        if (url.scheme,url.hostname,url.port,path,method)!=('http','127.0.0.1',11434,expected,'POST') or url.query:
            raise SecurityDenied('transport_destination_denied')
    elif url.scheme!='https' or url.port not in (443,None):
        raise SecurityDenied('transport_destination_denied')
    elif active.route=='crossref':
        if (url.hostname,path,method)!=('api.crossref.org','/works','GET'):
            raise SecurityDenied('transport_destination_denied')
    elif active.route=='nasa_power':
        if (url.hostname,path,method)!=('power.larc.nasa.gov','/api/temporal/hourly/point','GET'):
            raise SecurityDenied('transport_destination_denied')
    else:
        provider=active.route.split(':',1)[1] if active.action=='metadata' else active.route.split(':',1)[0]
        if provider not in _PROVIDERS:
            raise SecurityDenied('transport_destination_denied')
        host,prefix=_PROVIDERS[provider]
        specialist=provider=='nvidia' and url.hostname=='ai.api.nvidia.com' and path.startswith('/v1/')
        cohere=provider=='cohere' and path=='/v2/chat'
        if not (specialist or (url.hostname==host and (path.startswith(prefix) or cohere))):
            raise SecurityDenied('transport_destination_denied')
        if active.action=='metadata' and method!='GET':
            raise SecurityDenied('metadata_method_denied')
        if active.action!='metadata' and method!='POST' and not (
                provider=='openrouter' and method=='GET' and path=='/api/v1/models' and not active.transport_claimed):
            raise SecurityDenied('transport_method_denied')
        if provider=='gemini' and method=='POST':
            if path!='/v1beta/models/'+active.route.split(':',1)[1]+':generateContent':
                raise SecurityDenied('transport_model_denied')
    data=request.data
    if data is not None and (not isinstance(data,bytes) or len(data)>_MAX_REQUEST):
        raise SecurityDenied('transport_body_denied')
    # Only payload/query, not authorization headers containing adapter credentials.
    if not export_guard.permitted((url.query.encode('utf-8')+b'\n'+(data or b''))):
        raise SecurityDenied('known_secret_or_registry_unavailable')
    _wire_effect(active,request,url,method,path)
    return active,method

def _crossref_first_bytes(data):
    """Check actual HTTP request line and the fixed adapter header envelope."""
    import execution_authority as authority
    from identity import USER_AGENT
    _,line,_,_=authority.crossref_transport()
    raw=bytes(data)
    if not raw.startswith(line) or not raw.endswith(b"\r\n\r\n"):
        raise SecurityDenied("crossref_wire_denied")
    headers={}
    for item in raw[len(line):-4].split(b"\r\n"):
        key,sep,value=item.partition(b": ")
        key=key.lower()
        if not sep or key in headers:raise SecurityDenied("crossref_wire_denied")
        headers[key]=value
    if headers!={b"host":b"api.crossref.org",b"accept-encoding":b"identity",
                 b"user-agent":f"{USER_AGENT} (local research)".encode("ascii"),
                 b"connection":b"close"}:
        raise SecurityDenied("crossref_wire_denied")


class _FencedSend:
    def send(self,data):
        import execution_authority as authority
        active=authority.recheck()
        if active.route=="crossref":
            if getattr(self,'_request_started',False):raise SecurityDenied("crossref_wire_denied")
            if not isinstance(data,(bytes,bytearray,memoryview)):raise SecurityDenied("transport_stream_denied")
            _crossref_first_bytes(data)
        if self.sock is None:
            self.connect()
        if not isinstance(data,(bytes,bytearray,memoryview)):
            raise SecurityDenied('transport_stream_denied')
        with LAUNCH_GATE:
            active=authority.recheck()
            if active.route=="crossref":
                if self._metadata or getattr(self,'_request_started',False):raise SecurityDenied("crossref_wire_denied")
                _crossref_first_bytes(data)
            if not getattr(self,'_request_started',False):
                if not self._metadata:
                    authority.begin_transport()
                self._request_started=True
            # Bound lock hold time; send timeout is an uncertain delivery.
            old=self.sock.gettimeout()
            try:
                self.sock.settimeout(min(1.0,old) if old is not None else 1.0)
                self.sock.sendall(data)
            finally:
                self.sock.settimeout(old)

class _HTTP(_FencedSend,http.client.HTTPConnection):
    pass
class _HTTPS(_FencedSend,http.client.HTTPSConnection):
    pass

class _Handler(HTTPHandler):
    def __init__(self,metadata):
        super().__init__();self.metadata=metadata
    def http_open(self,request):
        def factory(*args,**kwargs):
            c=_HTTP(*args,**kwargs);c._metadata=self.metadata;return c
        return self.do_open(factory,request)

class _TLSHandler(HTTPSHandler):
    def __init__(self,metadata):
        super().__init__();self.metadata=metadata
    def https_open(self,request):
        def factory(*args,**kwargs):
            c=_HTTPS(*args,**kwargs);c._metadata=self.metadata;return c
        return self.do_open(factory,request,context=self._context)

class _BoundedResponse:
    """Only expose bytes after the complete explicitly framed body is verified.

    Product callers consume finite JSON, including read1 loops that collect the
    final JSON before interpreting it. No prefix is a successful read(n).
    """
    def __init__(self,response,deadline):
        self._response=response;self._deadline=deadline
        self._data=None;self._offset=0;self._closed=False;self._failed=False

    @property
    def headers(self):return self._response.headers

    @property
    def status(self):return self._response.status

    def __enter__(self):return self

    def __exit__(self,*args):self.close()

    def close(self):
        if not self._closed:
            self._closed=True
            self._data=None
            self._response.close()

    def _abort(self):
        self._failed=True
        try:self.close()
        except Exception:pass  # retain failure; never retry the response

    def _guard(self):
        import execution_authority as authority
        if self._closed or self._failed:raise SecurityDenied('response_unavailable')
        authority.recheck()
        if time.monotonic()>=self._deadline:raise TimeoutError('response_deadline')

    def _read_checked(self,reader,count):
        self._guard()
        value=reader(count)
        self._guard()
        if type(value) is not bytes or len(value)>count:
            raise SecurityDenied('response_framing_denied')
        return value

    def _exact(self,reader,size,output):
        # A partial successful read is legitimate; an early empty read is not.
        remaining=size
        while remaining:
            value=self._read_checked(reader,min(remaining,65536))
            if not value:raise SecurityDenied('response_truncated')
            output.extend(value)
            remaining-=len(value)

    def _chunked(self,limit):
        # The inventory reader is deliberately unchanged. Its 1 MiB cap and
        # unfenced local metadata reads cannot be reused for common responses.
        # Read raw chunk delimiters: HTTPResponse.read/read1 normalize them
        # and may swallow a truncated trailer as EOF.
        stream=getattr(self._response,'fp',None)
        reader=getattr(stream,'read1',None)
        if not callable(reader):reader=getattr(stream,'read',None)
        readline=getattr(stream,'readline',None)
        if not callable(reader) or not callable(readline):
            raise SecurityDenied('response_framing_denied')
        raw=bytearray()
        framing=0

        def line():
            nonlocal framing
            value=self._read_checked(readline,_MAX_CHUNK_FRAMING-framing+1)
            framing+=len(value)
            if framing>_MAX_CHUNK_FRAMING:raise SecurityDenied('response_framing_limit')
            if not value.endswith(b'\r\n'):raise SecurityDenied('response_framing_denied')
            return value[:-2]

        while True:
            size_line=line()
            # As with local inventory, only plain hex sizes are supported;
            # extensions/ambiguous whitespace fail closed.
            if (not size_line or len(size_line)>16
                    or any(c not in b'0123456789abcdefABCDEF' for c in size_line)):
                raise SecurityDenied('response_framing_denied')
            size=int(size_line,16)
            if size==0:
                trailers=set()
                while True:
                    trailer=line()
                    if not trailer:return bytes(raw)
                    name,sep,value=trailer.partition(b':')
                    key=name.lower()
                    if (not sep or not name
                            or any(c not in b"!#$%&'*+-.^_\x60|~0123456789abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ" for c in name)
                            or any(c<32 and c!=9 or c==127 for c in value)
                            or key in trailers or key in (b'content-length',b'transfer-encoding',b'trailer',b'host')):
                        raise SecurityDenied('response_framing_denied')
                    trailers.add(key)
            if len(raw)+size>limit:raise SecurityDenied('response_size_limit')
            self._exact(reader,size,raw)
            framing+=2
            if framing>_MAX_CHUNK_FRAMING:raise SecurityDenied('response_framing_limit')
            delimiter=bytearray()
            self._exact(reader,2,delimiter)
            if delimiter!=b'\r\n':raise SecurityDenied('response_framing_denied')

    def _load(self,limit):
        self._guard()
        if self._data is not None:return
        headers=getattr(self._response,'headers',None)
        get_all=getattr(headers,'get_all',None)
        if not callable(get_all) or getattr(headers,'defects',()):
            raise SecurityDenied('response_framing_denied')
        lengths=get_all('Content-Length',[])
        encodings=get_all('Transfer-Encoding',[])
        if (type(lengths) is not list or type(encodings) is not list
                or len(lengths)>1 or len(encodings)>1 or (lengths and encodings)):
            raise SecurityDenied('response_framing_denied')
        if lengths:
            value=lengths[0]
            if (type(value) is not str or len(value)>20 or not value.isascii()
                    or not value.isdecimal()):
                raise SecurityDenied('response_framing_denied')
            expected=int(value)
            if expected>limit:raise SecurityDenied('response_size_limit')
            # Header and HTTPResponse's parsed state must agree.
            if getattr(self._response,'chunked',None) is not False or getattr(self._response,'length',None)!=expected:
                raise SecurityDenied('response_framing_denied')
            raw=bytearray()
            self._exact(self._response.read1,expected,raw)
            if self._response.length!=0:raise SecurityDenied('response_truncated')
            data=bytes(raw)
        elif encodings:
            value=encodings[0]
            if (type(value) is not str or value.strip().lower()!='chunked'
                    or getattr(self._response,'chunked',None) is not True
                    or getattr(self._response,'length',0) is not None
                    or getattr(self._response,'chunk_left',0) is not None):
                raise SecurityDenied('response_framing_denied')
            data=self._chunked(limit)
        else:
            # Close-delimited EOF is not evidence that the sender completed.
            raise SecurityDenied('response_framing_denied')
        self._guard()
        self._data=data

    def read1(self,n=-1):
        try:
            if type(n) is not int or n==0:raise SecurityDenied('response_read_size_denied')
            self._load(_MAX_RESPONSE)
            count=min(65536,n if n>0 else 65536)
            data=self._data[self._offset:self._offset+count]
            self._guard()
            self._offset+=len(data)
            return data
        except BaseException:
            self._abort()
            raise

    def read(self,n=-1):
        try:
            if type(n) is not int:raise SecurityDenied('response_read_size_denied')
            # For these finite JSON consumers n is an upper bound, not a
            # request to return a potentially valid-looking partial JSON.
            limit=_MAX_RESPONSE if n<0 else min(n,_MAX_RESPONSE)
            self._load(limit)
            if len(self._data)-self._offset>limit:raise SecurityDenied('response_size_limit')
            data=self._data[self._offset:]
            self._guard()
            self._offset=len(self._data)
            return data
        except BaseException:
            self._abort()
            raise


def urlopen(request,timeout=120):
    import execution_authority as authority
    if not isinstance(request,Request):request=Request(request)
    # Copy the validated request into an application-owned object; never retain
    # the caller's mutable Request through the transport boundary.
    request=Request(request.full_url,data=request.data,headers=dict(request.header_items()),method=request.get_method())
    active,method=_admit(request)
    metadata=active.action=='metadata' or (active.route.startswith('openrouter:') and method=='GET')
    if metadata:
        count=getattr(active,'metadata_requests',0)
        if count>=100 or (active.action!='metadata' and count>=1):
            raise SecurityDenied('metadata_request_limit')
        active.metadata_requests=count+1
    timeout=min(float(timeout),float(active.seconds))
    if timeout<=0:raise SecurityDenied('deadline')
    if active._selected_run is not None:
        from project_mission_execution import LocalRun,GeminiRun,_full_gemini
        if type(active._selected_run) is LocalRun:return _local_memory_response(active._selected_run,request,timeout)
        if type(active._selected_run) is GeminiRun:
            if not _full_gemini(active._selected_run):raise SecurityDenied('selected_memory_transport')
            return _gemini_memory_response(active._selected_run,request,timeout)
    opener=_build_opener(ProxyHandler({}),NoRedirect(),_Handler(metadata),_TLSHandler(metadata))
    deadline=time.monotonic()+timeout
    response=opener.open(request,timeout=timeout)
    return _BoundedResponse(response,deadline)

class _Opener:
    def open(self,request,timeout=120):return urlopen(request,timeout=timeout)

def build_opener(*_handlers):
    """Adapter compatibility wrapper; caller cannot install a redirect/proxy handler."""
    return _Opener()


def _read_local_inventory(response):
    """Read one fully framed local inventory response, bounded to 1 MiB."""
    headers=getattr(response,'headers',None)
    get_all=getattr(headers,'get_all',None)
    if not callable(get_all):raise SecurityDenied('response_framing_denied')
    lengths=get_all('Content-Length',[])
    encodings=get_all('Transfer-Encoding',[])
    if len(lengths)>1 or len(encodings)>1 or (lengths and encodings):
        raise SecurityDenied('response_framing_denied')
    if lengths:
        value=lengths[0]
        if not isinstance(value,str) or not value.isascii() or not value.isdecimal():
            raise SecurityDenied('response_framing_denied')
        expected=int(value)
        if expected>_MAX_LOCAL_INVENTORY:raise SecurityDenied('response_size_limit')
        raw=response.read(expected+1)
        if not isinstance(raw,bytes):raise SecurityDenied('response_framing_denied')
        remaining=getattr(response,'length',None)
        if len(raw)!=expected or (remaining is not None and remaining!=0):
            raise http.client.IncompleteRead(raw,max(0,expected-len(raw)))
        return raw
    if encodings:
        tokens=[token.strip().lower() for value in encodings for token in value.split(',')]
        if tokens!=['chunked']:
            raise SecurityDenied('response_framing_denied')
        return _read_chunked_inventory(response)
    # Close-delimited bodies cannot distinguish a valid end from truncation.
    raise SecurityDenied('response_framing_denied')


def _read_chunked_inventory(response):
    """Validate raw HTTP chunk delimiters before exposing JSON bytes."""
    stream=getattr(response,'fp',None)
    if stream is None or not callable(getattr(stream,'readline',None)):
        raise SecurityDenied('response_framing_denied')
    raw=bytearray()
    framing=0

    def line():
        nonlocal framing
        value=stream.readline(_MAX_CHUNK_FRAMING-framing+1)
        if not isinstance(value,bytes) or not value.endswith(b'\r\n'):
            raise SecurityDenied('response_framing_denied')
        framing+=len(value)
        if framing>_MAX_CHUNK_FRAMING:
            raise SecurityDenied('response_framing_limit')
        return value[:-2]

    def exact(size, *, is_framing=True):
        nonlocal framing
        value=stream.read(size)
        if not isinstance(value,bytes) or len(value)!=size:
            raise SecurityDenied('response_framing_denied')
        if is_framing:
            framing+=size
            if framing>_MAX_CHUNK_FRAMING:
                raise SecurityDenied('response_framing_limit')
        return value

    while True:
        size_line=line()
        # Ollama's Go HTTP server emits plain hexadecimal chunk sizes; reject
        # extensions and whitespace rather than accepting ambiguous syntax.
        if not size_line or any(c not in b'0123456789abcdefABCDEF' for c in size_line):
            raise SecurityDenied('response_framing_denied')
        size=int(size_line,16)
        if size==0:
            # Validate complete trailer fields and the mandatory empty line.
            while True:
                trailer=line()
                if not trailer:
                    return bytes(raw)
                name,sep,value=trailer.partition(b':')
                if (not sep or not name or name[:1] in b' \t'
                        or any(c not in b"!#$%&'*+-.^_`|~0123456789abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ" for c in name)
                        or any(c<32 and c!=9 or c==127 for c in value)):
                    raise SecurityDenied('response_framing_denied')
        if len(raw)+size>_MAX_LOCAL_INVENTORY:
            raise SecurityDenied('response_size_limit')
        raw.extend(exact(size,is_framing=False))
        if exact(2)!=b'\r\n':
            raise SecurityDenied('response_framing_denied')


def _inventory_name(name):
    if (type(name) is not str or not name or not name.isascii()
            or any(ord(c)<=32 or ord(c)==127 for c in name)):
        raise SecurityDenied('inventory_identity_denied')
    # Ollama's default tag is latest. Only this bare/tagged spelling is
    # equivalent; do not strip registries, namespaces or other tags.
    return name if ':' in name.rsplit('/',1)[-1] else name+':latest'


def _inventory_rows(obj):
    if type(obj) is not dict or 'error' in obj or type(obj.get('models')) is not list:
        raise SecurityDenied('inventory_identity_denied')
    indexed={}
    for row in obj['models']:
        if type(row) is not dict:raise SecurityDenied('inventory_identity_denied')
        name=_inventory_name(row.get('name'))
        if name in indexed or ('model' in row and _inventory_name(row['model'])!=name):
            raise SecurityDenied('inventory_identity_denied')
        if 'digest' in row:
            digest=row['digest']
            if type(digest) is not str or len(digest)!=64 or any(c not in '0123456789abcdef' for c in digest):
                raise SecurityDenied('inventory_identity_denied')
        indexed[name]=row
    return indexed


def local_inventory_model_identity(inventory,target):
    """Project one exact reported catalogue identity, not a loaded-model proof."""
    row=_inventory_rows(inventory).get(_inventory_name(target))
    if row is None:return {'status':'NOT_LISTED','reported_name':None,'reported_digest':None}
    digest=row.get('digest')
    return {'status':'NAME_ONLY' if digest is None else 'DIGEST_REPORTED',
            'reported_name':row['name'],'reported_digest':digest}


def local_inventory():
    """Unauthenticated fixed GET only, no candidate data or inference."""
    opener=_build_opener(ProxyHandler({}),NoRedirect())
    with opener.open('http://127.0.0.1:11434/api/tags',timeout=2) as response:
        raw=_read_local_inventory(response)
    try:obj=_body(raw.decode('utf-8'))
    except (UnicodeError,SecurityDenied):raise SecurityDenied('inventory_identity_denied') from None
    _inventory_rows(obj)
    return obj

class _LocalMemorySocket:
    """Concrete inert sendall port, never a socket or arbitrary callback."""
    def __init__(self,run,expected):
        self.run=run;self.expected=expected
    def gettimeout(self):return 1.0
    def settimeout(self,value):pass
    def sendall(self,data):
        from project_mission_execution import _run_current
        _run_current(self.run)
        if self.run.sent or self.run.phase!='transport' or bytes(data)!=self.expected:raise SecurityDenied('selected_memory_send')
        self.run.sent=True

class _LocalMemoryReply:
    status=200
    chunked=False
    def __init__(self,raw):
        from email.message import Message
        from io import BytesIO
        self.headers=Message();self.headers['Content-Length']=str(len(raw))
        self.length=len(raw);self.stream=BytesIO(raw)
    def read1(self,n):
        data=self.stream.read(n);self.length-=len(data);return data
    def close(self):self.stream.close()

def _local_memory_response(run,request,timeout):
    from project_mission_execution import LocalRun,_run_current
    import execution_authority as authority
    active=authority.recheck()
    if (type(run) is not LocalRun or active._selected_run is not run or run.phase!='effect'
            or run.sent or type(request.data) is not bytes or len(request.data)>16384):raise SecurityDenied('selected_memory_transport')
    _run_current(run)
    deadline=time.monotonic()+timeout
    sender=_FencedSend();sender.sock=_LocalMemorySocket(run,request.data);sender._metadata=False
    sender.send(request.data)
    _run_current(run)
    if not run.sent or not active.transport_claimed:raise SecurityDenied('selected_memory_transport')
    return _BoundedResponse(_LocalMemoryReply(run.approval.response),deadline)

class _GeminiMemorySocket:
    """Concrete inert sendall port, never a socket or caller callback."""
    def __init__(self,run,expected):
        self.run=run;self.expected=expected
    def gettimeout(self):return 1.0
    def settimeout(self,value):pass
    def sendall(self,data):
        import execution_authority as authority
        active=authority.recheck()
        if (active._selected_run is not self.run or not active.transport_claimed
                or self.run.sent or self.run.phase!='transport' or bytes(data)!=self.expected):
            raise SecurityDenied('selected_memory_send')
        self.run.sent=True

def _gemini_memory_response(run,request,timeout):
    from project_mission_execution import _full_gemini
    import execution_authority as authority
    active=authority.recheck()
    expected={'contents':[{'parts':[{'text':run.prompt}]}],
              'generationConfig':{'maxOutputTokens':4096,'temperature':.2}}
    if (not _full_gemini(run) or active._selected_run is not run or run.phase!='quota_bound'
            or run.sent or type(request.data) is not bytes or len(request.data)>16384
            or request.full_url!='https://generativelanguage.googleapis.com/v1beta/models/gemini-4-hydrogen:generateContent'
            or request.get_method()!='POST'
            or {k.lower():v for k,v in request.header_items()}!={'content-type':'application/json','x-goog-api-key':'SYNTHETIC-NOT-A-KEY'}
            or _body(request.data)!=expected):raise SecurityDenied('selected_memory_transport')
    deadline=time.monotonic()+timeout
    sender=_FencedSend();sender.sock=_GeminiMemorySocket(run,request.data);sender._metadata=False
    sender.send(request.data)
    authority.recheck()
    if not run.sent or not active.transport_claimed:raise SecurityDenied('selected_memory_transport')
    return _BoundedResponse(_LocalMemoryReply(run.approval.response),deadline)
