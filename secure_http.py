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
    return active,method

class _FencedSend:
    def send(self,data):
        import execution_authority as authority
        authority.recheck()
        if self.sock is None:
            self.connect()
        if not isinstance(data,(bytes,bytearray,memoryview)):
            raise SecurityDenied('transport_stream_denied')
        with LAUNCH_GATE:
            authority.recheck()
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
    def __init__(self,response,deadline):
        self._response=response;self._deadline=deadline;self._remaining=_MAX_RESPONSE
    def __getattr__(self,name):
        return getattr(self._response,name)
    def __enter__(self):return self
    def __exit__(self,*args):self._response.close()
    def read1(self,n=-1):
        import execution_authority as authority
        authority.recheck()
        if time.monotonic()>=self._deadline:raise TimeoutError('response_deadline')
        chunk=self._response.read1(min(65536,self._remaining+1,n if n>=0 else 65536))
        self._remaining-=len(chunk)
        if self._remaining<0:raise SecurityDenied('response_size_limit')
        return chunk
    def read(self,n=-1):
        result=bytearray()
        while n<0 or len(result)<n:
            chunk=self.read1(65536 if n<0 else min(65536,n-len(result)))
            if not chunk:break
            result.extend(chunk)
        return bytes(result)

def urlopen(request,timeout=120):
    import execution_authority as authority
    if not isinstance(request,Request):request=Request(request)
    active,method=_admit(request)
    metadata=active.action=='metadata' or (active.route.startswith('openrouter:') and method=='GET')
    if metadata:
        count=getattr(active,'metadata_requests',0)
        if count>=100 or (active.action!='metadata' and count>=1):
            raise SecurityDenied('metadata_request_limit')
        active.metadata_requests=count+1
    timeout=min(float(timeout),float(active.seconds))
    if timeout<=0:raise SecurityDenied('deadline')
    opener=_build_opener(ProxyHandler({}),NoRedirect(),_Handler(metadata),_TLSHandler(metadata))
    deadline=time.monotonic()+timeout
    response=opener.open(request,timeout=timeout)
    return _BoundedResponse(response,deadline)

class _Opener:
    def open(self,request,timeout=120):return urlopen(request,timeout=timeout)

def build_opener(*_handlers):
    """Adapter compatibility wrapper; caller cannot install a redirect/proxy handler."""
    return _Opener()

def local_inventory():
    """Unauthenticated fixed GET only, no candidate data or inference."""
    opener=_build_opener(ProxyHandler({}),NoRedirect())
    with opener.open('http://127.0.0.1:11434/api/tags',timeout=2) as response:
        raw=response.read(1024*1024+1)
    if len(raw)>1024*1024:raise SecurityDenied('response_size_limit')
    return json.loads(raw)
