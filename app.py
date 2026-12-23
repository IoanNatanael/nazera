import json, os, secrets, socket, string, webbrowser, threading, traceback
from html import escape
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import quote
from http_routes import parse as parse_route
import storage_paths

# Resolve the session before engine/quotas imports can read the registry or
# credentials. An ambiguous Windows profile must fail without a traceback
# or initialization of a second workspace.
if __name__ == '__main__':
    try:
        paths = storage_paths.session_paths()
    except (storage_paths.ProfileError, OSError) as exc:
        raise SystemExit(f'Pornirea NAZERA a fost oprită. {exc}') from None

import engine as e
import autonomous_engine as ae
import engineering_execution as engineering
import intelligence_lab as il
import external_providers as xp
import capacity
import tool_ecosystem as te
import specialist_tools as st
import semantic_memory as sm
import data_engine as de
import execution_authority as authority
import export_guard
from identity import (
    AGENT_NAME, BENCHMARK_EXPORT, ORIGIN_SLOGAN, PORT, PROJECT_NAME,
    RELEASE, SLOGAN, STARTUP_TITLE, USER_AGENT, VERSION,
)

TOKEN=secrets.token_urlsafe(24)
export_guard.register_secret(TOKEN)
MISSION_GATE=threading.RLock()
PAGE_CSP="default-src 'self'; object-src 'none'; base-uri 'none'; form-action 'self'; frame-ancestors 'none'"
DOWNLOAD_CSP="sandbox; default-src 'none'; frame-ancestors 'none'"
STATIC={'/style.css':'text/css; charset=utf-8','/ui.js':'text/javascript; charset=utf-8'}

def check_legacy_idle():
    if e.ACTIVE or any(m['status'] in ('planning','running') for m in e.all_missions()):
        raise ValueError('O misiune clasică este activă; așteaptă înainte de NAZENT')

def check_agent_idle():
    if ae.ACTIVE or any(m['status']=='running' for m in ae.list_missions()):
        raise ValueError('NAZENT este activ; oprește sau așteaptă misiunea autonomă')


def render_index():
    page = (e.ROOT / 'static/index.html').read_text(encoding='utf-8')
    for key, value in {
        'TOKEN': TOKEN,
        'PROJECT_NAME': PROJECT_NAME,
        'PROJECT_MARK': PROJECT_NAME[0],
        'AGENT_NAME': AGENT_NAME,
        'APP_VERSION': VERSION,
        'SLOGAN': SLOGAN,
        'ORIGIN_SLOGAN': ORIGIN_SLOGAN,
    }.items():
        page = page.replace(f'__{key}__', escape(value))
    return page


MAX_HTTP_WORKERS=12

class LocalServer(ThreadingHTTPServer):
    request_queue_size=16
    daemon_threads=True
    allow_reuse_address = os.name != 'nt'
    allow_reuse_port = False

    def __init__(self,*args,**kwargs):
        self._request_slots=threading.BoundedSemaphore(MAX_HTTP_WORKERS)
        super().__init__(*args,**kwargs)

    def process_request(self,request,client_address):
        if not self._request_slots.acquire(blocking=False):
            try:
                request.settimeout(.5)
                request.sendall(b'HTTP/1.1 503 Service Unavailable\r\nConnection: close\r\nContent-Length: 0\r\n\r\n')
            except OSError:pass
            finally:self.shutdown_request(request)
            return
        try:super().process_request(request,client_address)
        except BaseException:
            self._request_slots.release()
            raise

    def process_request_thread(self,request,client_address):
        try:super().process_request_thread(request,client_address)
        finally:self._request_slots.release()

    def handle_error(self,request,client_address):
        # Never log arbitrary exception data or raw HTTP request bytes.
        pass

    def server_bind(self):
        if os.name == 'nt':
            self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        super().server_bind()


class Handler(BaseHTTPRequestHandler):
    server_version = USER_AGENT
    def setup(self):
        self.request.settimeout(5)
        super().setup()
    def validated_route(self):
        # BaseHTTPRequestHandler normalizes leading // before dispatch.
        # Validate the original request-line target instead.
        words=self.requestline.split()
        if len(words)!=3 or words[0]!=self.command or words[1]!=self.path or words[2] not in ('HTTP/1.0','HTTP/1.1'):
            raise ValueError('Invalid request line')
        self.route=parse_route(self.command,words[1])
        return self.route

    def send_error(self,code,message=None,explain=None):
        # Parser/method errors never reflect attacker-controlled request text.
        self.close_connection=True
        super().send_error(code,'Invalid or unsupported HTTP request','Request rejected')

    def respond(self,status,data,mime='application/json; charset=utf-8',extra=None,csp=PAGE_CSP):
        if isinstance(data,(dict,list)): data=json.dumps(data,ensure_ascii=False).encode()
        if isinstance(data,str): data=data.encode()
        # The HTML bootstrap intentionally carries the session token. All API
        # bodies and downloads must be checked without changing artifact bytes.
        if getattr(getattr(self,'route',None),'private',False) and not export_guard.permitted(data,extra=(TOKEN,)):
            status=403;data=b'{"error":"Export blocat: credentiale cunoscute sau verificare indisponibila"}'
            mime='application/json; charset=utf-8';extra=None;csp=PAGE_CSP
        self.send_response(status); self.send_header('Content-Type',mime); self.send_header('Content-Length',str(len(data))); self.send_header('Cache-Control','no-store'); self.send_header('X-Content-Type-Options','nosniff'); self.send_header('Referrer-Policy','no-referrer')
        self.send_header('Content-Security-Policy',csp)
        for k,v in (extra or {}).items(): self.send_header(k,v)
        self.end_headers(); self.wfile.write(data)
    def download(self,data,name,mime='application/octet-stream'):
        if isinstance(data,str):data=data.encode('utf-8')
        if not export_guard.downloadable(name,data,extra=(TOKEN,)):
            return self.respond(403,{'error':'Export blocat: format opac sau verificare credențiale nereușită'})
        name=''.join(ch for ch in Path(name).name if ch.isprintable())
        safe=string.ascii_letters+string.digits+'._- '
        fallback=''.join(ch if ch in safe else '_' for ch in name).strip(' .') or 'artifact'
        disposition=f'attachment; filename="{fallback}"; filename*=UTF-8\'\'{quote(name or fallback,safe="")}'
        return self.respond(200,data,mime,{'Content-Disposition':disposition},csp=DOWNLOAD_CSP)
    def guard(self):
        if self.headers.get('Host') not in (f'127.0.0.1:{PORT}',f'localhost:{PORT}'): raise ValueError('Host invalid')
        origin=self.headers.get('Origin')
        if origin is not None and origin not in (f'http://127.0.0.1:{PORT}',f'http://localhost:{PORT}'):
            raise ValueError('Origin invalid')
        if self.headers.get('Sec-Fetch-Site')=='cross-site':raise ValueError('Cross-site request denied')
    def do_GET(self):
        try:
            route=self.validated_route();self.guard();path=route.path;parts=list(route.parts)
            if route.private and not secrets.compare_digest(self.headers.get('X-Studio-Token',''),TOKEN):return self.respond(403,{'error':'Token invalid'})
            if path=='/': return self.respond(200,render_index(),'text/html; charset=utf-8')
            if path in STATIC:return self.respond(200,(e.ROOT/'static'/path[1:]).read_bytes(),STATIC[path])
            if path=='/api/security/status':return self.respond(200,authority.status())
            if path=='/api/learning/status':
                import learning_host
                return self.respond(200,learning_host.status())
            if path=='/api/intelligence/capacity':
                return self.respond(200,capacity.forecast(headroom=route.reserve))
            if path=='/api/ecosystem':return self.respond(200,te.catalog())
            if path=='/api/ecosystem/routes':return self.respond(200,te.route_preview())
            if path=='/api/intelligence/suite':return self.respond(200,il.public())
            if path=='/api/intelligence/status':return self.respond(200,il.summary())
            if len(parts)==4 and parts[:3]==['api','intelligence','result']:return self.respond(200,il.detail(parts[3]))
            if len(parts)==4 and parts[:3]==['api','intelligence','export'] and parts[3] in ('json','csv','md','blind'):
                fmt = parts[3]
                suffix = 'blind.json' if fmt == 'blind' else fmt
                return self.download(il.export(fmt),f'{BENCHMARK_EXPORT}.{suffix}','text/plain; charset=utf-8')
            if path=='/api/health':
                return self.respond(200, {
                    'project': PROJECT_NAME, 'agent': AGENT_NAME, 'version': VERSION,
                    'release': RELEASE, 'port': PORT, 'status': 'ok',
                })
            if path=='/api/external':return self.respond(200,xp.all_status())
            if path=='/api/storage':return self.respond(200,{'workspace':str(storage_paths.workspace_data()),'providers':str(xp.root()),'intelligence':str(il.storage()),'notice':storage_paths.NOTICE})
            if path=='/api/providers': return self.respond(200,e.available())
            if path=='/api/engineering/catalog':return self.respond(200,engineering.catalog())
            if path=='/api/autonomous/options':return self.respond(200,ae.options())
            if path=='/api/autonomous':return self.respond(200,ae.list_missions())
            if len(parts)==3 and parts[:2]==['api','autonomous']:return self.respond(200,ae.detail(parts[2]))
            if len(parts)==5 and parts[:2]==['api','autonomous'] and parts[3]=='files':
                name=route.artifact;raw=ae.download(parts[2],name)
                return self.download(raw,name)
            if path=='/api/missions': return self.respond(200,[e.public_mission(m) for m in e.all_missions()])
            if len(parts)>=3 and parts[:2]==['api','missions']:
                m=e.get(parts[2]); mid=m['id']
                if len(parts)==5 and parts[3]=='prompt': return self.respond(200,{'prompt':e.manual_prompt(mid,parts[4])})
                if len(parts)==3: return self.respond(200,e.public_mission(m,include_artifacts=True))
                if len(parts)==5 and parts[3]=='files':
                    name=route.artifact
                    # read_artifact alone validates the current virtual identity
                    # or selected leaf; do not authorize from a prior listing.
                    return self.download(e.read_artifact(mid,name),name)
            self.respond(404,{'error':'Rută necunoscută'})
        except Exception as x:
            self.respond(400,{'error':export_guard.diagnostic(x)[:500],'version':VERSION})
    def do_POST(self):
        try:
            route=self.validated_route();self.guard()
            if not secrets.compare_digest(self.headers.get('X-Studio-Token',''),TOKEN): return self.respond(403,{'error':'Token invalid'})
            lengths=self.headers.get_all('Content-Length',[])
            if len(lengths)!=1 or not lengths[0].isascii() or not lengths[0].isdigit() or len(lengths[0])>9 or self.headers.get('Transfer-Encoding'):
                raise ValueError('Invalid request framing')
            if self.headers.get_content_type()!='application/json':raise ValueError('JSON required')
            n=int(lengths[0])
            if not 0<=n<=(12*1024*1024 if route.path.endswith('/dataset') else 1600000): raise ValueError('Cerere prea mare')
            raw=self.rfile.read(n)
            if len(raw)!=n:raise ValueError('Incomplete body')
            def unique(pairs):
                obj={}
                for k,v in pairs:
                    if k in obj:raise ValueError('Duplicate JSON key')
                    obj[k]=v
                return obj
            def reject_constant(value):raise ValueError('Invalid JSON constant')
            body=json.loads(raw or b'{}',object_pairs_hook=unique,parse_constant=reject_constant)
            if not isinstance(body,dict):raise ValueError('JSON object required')
            path=route.path;parts=list(route.parts)
            if path=='/api/security/crossref-approve':
                if set(body)!={'mission','query'}:raise ValueError('Exact mission and query required')
                return self.respond(201,authority.approve_crossref(body['mission'],body['query']))
            if path=='/api/security/emergency-stop':return self.respond(200,authority.emergency_stop())
            if path=='/api/security/revoke':
                mid=body.get('mission')
                if not isinstance(mid,str) or not mid:raise ValueError('Mission required')
                return self.respond(200,authority.revoke_mission(mid))
            if path=='/api/ecosystem/register':return self.respond(200,authority.operator_configuration(lambda:xp.register_nvidia()))
            if path=='/api/ecosystem/safety':return self.respond(200,authority.operator_configuration(lambda:xp.set_nvidia_safety(body.get('calls'))))
            if path=='/api/ecosystem/authorize':
                if body.get('confirmed') is not True:raise ValueError('Confirmă eligibilitatea gratuită')
                return self.respond(200,authority.operator_configuration(lambda:xp.authorize_special(body.get('model'),body.get('enabled'))))
            if path=='/api/ecosystem/call':return self.respond(200,st.call(body.get('model'),body.get('args'),body.get('confirmed'),authorized=True))
            if path=='/api/ecosystem/benchmark':return self.respond(200,te.benchmark(body.get('model'),body.get('confirmed')))
            if path=='/api/ecosystem/memory/add':return self.respond(200,sm.add(body.get('source'),body.get('text'),authorized=True))
            if path=='/api/ecosystem/memory/search':return self.respond(200,authority.operator_call('memory',{'query':body.get('query')},lambda:sm.search(body.get('query')),route='local'))
            if path=='/api/ecosystem/memory/delete':return self.respond(200,{'deleted':sm.delete(body.get('source'))})
            if path=='/api/ecosystem/data/fetch':
                if body.get('confirmed') is not True:raise ValueError('Confirmă descărcarea din sursa publică NASA POWER')
                return self.respond(200,authority.operator_call('data',body.get('args'),lambda:de.fetch(body.get('args'),True),route='nasa_power'))
            if path=='/api/ecosystem/data/verify':return self.respond(200,de.verify(body.get('id')))
            if path=='/api/ecosystem/data/attach':
                import base64
                ident=body.get('id');_,snapshots=de.verified_snapshot(ident)
                return self.respond(200,e.public_mission(e.upload_dataset(body.get('mission'),'nasa-'+ident[:12]+'.csv',base64.b64encode(snapshots['data.csv']).decode())))
            if len(parts)==4 and parts[:2]==['api','missions'] and parts[3]=='config': return self.respond(200,e.public_mission(e.configure_mission(parts[2],body.get('profile'),body.get('budget'),body.get('use_current_models',False))))
            if len(parts)==4 and parts[:2]==['api','missions'] and parts[3]=='dataset': return self.respond(200,e.public_mission(e.upload_dataset(parts[2],body.get('name'),body.get('content'))))
            if len(parts)==4 and parts[:2]==['api','external']:
                p,action=parts[2:]
                if action=='config':return self.respond(200,authority.operator_configuration(lambda:xp.configure(p,body.get('key',''),body.get('account',''),body.get('confirmed'),body.get('shared'),body.get('safety_calls'))))
                if action=='bulk':
                    if body.get('confirmed') is not True:raise ValueError('Confirmă eligibilitatea gratuită a grupului')
                    return self.respond(200,authority.operator_configuration(lambda:xp.bulk_authorize(p,body.get('models'),body.get('neuron_reserve',0))))
                if action=='forget':return self.respond(200,authority.operator_configuration(lambda:xp.forget(p)))
                if action=='discover':return self.respond(200,authority.operator_call('metadata',{'provider':p},lambda:xp.discover(p),route='metadata:'+p))
                if action=='authorize':return self.respond(200,authority.operator_configuration(lambda:xp.authorize(p,body.get('model'),body.get('enabled'),body.get('limits'),body.get('neuron_reserve',0))))
                if action=='probe':
                    import time
                    metrics={};start=time.monotonic();model=body.get('model');prompt='Reply only: CONNECTED'
                    answer=authority.operator_call('delegate',{'prompt':prompt,'model':model},
                        lambda:xp.generate(p,model,prompt,metrics,{'max_output_tokens':256,'temperature':.1}),route=p+':'+model)
                    return self.respond(200,{'answer':answer,'seconds':round(time.monotonic()-start,2),'usage':metrics})
            if path=='/api/intelligence/plan':return self.respond(200,il.plan_run(body.get('provider'),body.get('model'),body.get('tests')))
            if path=='/api/intelligence/run':return self.respond(200,il.run(body.get('provider'),body.get('model'),body.get('test'),authorized=True))
            if path=='/api/intelligence/import':return self.respond(200,authority.operator_configuration(lambda:il.store(body.get('provider','manual'),body.get('model'),body.get('test'),body.get('answer'),settings={'source':'external/manual','parameters':'unreported'})))
            if path=='/api/intelligence/grade':return self.respond(200,authority.operator_configuration(lambda:il.grade(body.get('id'),body.get('points'),body.get('notes'))))
            if path=='/api/intelligence/recheck':return self.respond(200,authority.operator_configuration(lambda:il.recheck(body.get('id'))))
            if path=='/api/intelligence/approve':return self.respond(200,authority.operator_configuration(lambda:il.approve(body.get('id'))))
            if path=='/api/intelligence/revoke':return self.respond(200,authority.operator_configuration(lambda:il.revoke(body.get('key'))))
            if path=='/api/lab/test': return self.respond(200,e.python_lab.diagnostic())
            if path=='/api/quotas/config': return self.respond(200,authority.operator_configuration(lambda:e.quotas.configure_limits(body.get('rows'))))
            if len(parts)==5 and parts[:2]==['api','missions'] and parts[3]=='params': return self.respond(200,e.public_mission(e.edit_task(parts[2],parts[4],body.get('params'))))
            if path=='/api/gemini/config': return self.respond(200,authority.operator_configuration(lambda:e.gemini_api.configure(body.get('key',''),body.get('model',''),body.get('enabled'),body.get('free'))))
            if path=='/api/gemini/forget': return self.respond(200,authority.operator_configuration(lambda:e.gemini_api.forget()))
            if path=='/api/gemini/discover': return self.respond(200,authority.operator_call('metadata',{'provider':'gemini'},e.gemini_api.discover,route='metadata:gemini'))
            if path=='/api/gemini/benchmark':
                model=body.get('model');prompt=body.get('prompt')
                return self.respond(200,authority.operator_call('delegate',{'prompt':prompt,'model':model},
                    lambda:e.gemini_api.benchmark(model,prompt),route='gemini:'+model))
            if path=='/api/gemini/profile':
                model=body.get('model');e.quotas.refresh_catalog()
                if model not in e.quotas.LIMITS:raise ValueError('Model necunoscut')
                return self.respond(200,authority.operator_configuration(lambda:e.gemini_api.registry.set_profile(model,body.get('scores'),body.get('notes',''),body.get('samples',1))))
            if path=='/api/gemini/test':
                model=body.get('model')
                return self.respond(200,authority.operator_call('delegate',{'prompt':'Reply only: CONNECTED','model':model},
                    lambda:e.gemini_api.probe(model),route='gemini:'+model))
            if len(parts)==5 and parts[:2]==['api','missions'] and parts[3]=='answer':
                with MISSION_GATE:
                    check_agent_idle();return self.respond(200,e.public_mission(e.submit_manual(parts[2],parts[4],body.get('answer'))))
            if path=='/api/autonomous':
                if not isinstance(body,dict) or set(body)-{'goal','mode','limits','routes','director','cloud_confirmed','public_network','lab','require_review','engineering'}:raise ValueError('Configurare autonomă invalidă')
                return self.respond(201,ae.create(**body))
            if len(parts)==4 and parts[:2]==['api','autonomous']:
                if parts[3]=='start':
                    with MISSION_GATE:
                        check_legacy_idle();return self.respond(200,ae.start(parts[2],body.get('acknowledge',False)))
                if parts[3]=='pause':return self.respond(200,ae.pause(parts[2]))
            if path=='/api/missions':
                with MISSION_GATE:
                    advisor=body.get('advisor',False);confirmed=body.get('advisor_confirmed',False)
                    if type(advisor) is not bool or type(confirmed) is not bool or (advisor and confirmed is not True):
                        raise ValueError('Consilierul Gemini necesită acord explicit separat')
                    check_agent_idle();return self.respond(201,e.public_mission(e.create(body.get('goal'),body.get('mode'),body.get('providers',[]),body.get('profile','balanced'),advisor,body.get('budget',60),advisor_confirmed=confirmed)))
            if len(parts)==4 and parts[:2]==['api','missions'] and parts[3] in ('start','retry'):
                with MISSION_GATE:
                    check_agent_idle();return self.respond(200,e.public_mission(e.start(parts[2],parts[3]=='retry')))
            self.respond(404,{'error':'Rută necunoscută'})
        except Exception as x:
            self.respond(400,{'error':export_guard.diagnostic(x)[:500],'version':VERSION})
    def log_message(self,*args): pass
if __name__=='__main__':
    print(f'{STARTUP_TITLE} · {RELEASE} · {AGENT_NAME}', flush=True)
    print(f'Folder: {e.ROOT}', flush=True)
    print(f'Date: {paths.workspace}', flush=True)
    if storage_paths.NOTICE: print(storage_paths.NOTICE,flush=True)
    try:
        server=LocalServer(('127.0.0.1',PORT),Handler)
    except OSError as exc:
        raise SystemExit(f'Port {PORT} unavailable. Close the other instance and try again. ({exc})')
    e.recover(); ae.recover(); authority.startup_recover(); print(f'http://127.0.0.1:{PORT} - Ctrl+C pentru oprire', flush=True)
    threading.Timer(.5,lambda:webbrowser.open(f'http://127.0.0.1:{PORT}')).start()
    done=threading.Event()
    watcher=threading.Thread(target=authority.watch_stop,args=(done,paths.workspace),daemon=True)
    watcher.start()
    try: server.serve_forever()
    except KeyboardInterrupt:authority.emergency_stop()
    finally:done.set();watcher.join(2);server.server_close()
