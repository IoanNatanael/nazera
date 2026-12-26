"""Conservative local ledger, rolling 60s and Pacific day (rolling 24h fallback); not provider billing data."""
from contextlib import contextmanager
import os, sqlite3, time, threading, json, math, calendar
import model_registry as registry
from datetime import datetime, timezone, timedelta
from pathlib import Path
# Limits supplied by the user, not guaranteed provider entitlements.
LIMITS={
 'gemini-4-hydrogen':(5,250000,20), 'gemini-3.8-flash':(5,250000,20),
 'gemini-3.6-flash':(5,250000,20), 'gemini-3.5-flash-lite':(15,250000,500),
 'gemini-3.1-flash-lite':(15,250000,500), 'gemini-2.5-flash':(5,250000,20),
 'gemini-2.5-flash-lite':(10,250000,20), 'gemma-4-31b-it':(30,16000,14400),
 'gemma-4-26b-a4b-it':(30,16000,14400), 'gemini-3-flash-preview':(5,250000,20), 'gemini-robotics-er-2-preview':(5,250000,20)}
DEFAULT_LIMITS=dict(LIMITS)
CONFIRMED={'gemini-4-hydrogen','gemma-4-31b-it'}
LOCK=threading.RLock()
class QuotaError(RuntimeError):
    def __init__(self,message,wait=None): super().__init__(message);self.wait=wait

def data_path():
    from storage_paths import workspace_data
    return workspace_data()

def pacific_start(now):
    # Windows may lack IANA tzdata; modern US DST rule (since 2007), no external dependency.
    def first_sunday(y,m): return 1+(6-calendar.weekday(y,m,1))%7
    def offset(ts):
        y=datetime.fromtimestamp(ts,timezone.utc).year
        start=datetime(y,3,first_sunday(y,3)+7,10,tzinfo=timezone.utc).timestamp()
        end=datetime(y,11,first_sunday(y,11),9,tzinfo=timezone.utc).timestamp()
        return -7 if start<=ts<end else -8
    local=datetime.fromtimestamp(now,timezone.utc)+timedelta(hours=offset(now))
    midnight=datetime(local.year,local.month,local.day,tzinfo=timezone.utc).timestamp()
    return midnight-offset(midnight+8*3600)*3600

def estimate_input(prompt):
    # Approximation until usageMetadata arrives; Romanian/code tokenization varies.
    return max(1,math.ceil(len(prompt.encode('utf-8'))/2.5)+64)

def refresh_catalog():
    with LOCK:
        for m,v in registry.load()['catalog'].items():
            if v.get('candidate') and not v.get('alias'):
                DEFAULT_LIMITS.setdefault(m,(0,0,0));LIMITS.setdefault(m,(0,0,0))

def configuration():
    with LOCK:
        refresh_catalog()
        f=data_path()/'quota_settings.json'
        if not f.exists(): return {'limits':dict(DEFAULT_LIMITS),'external':{},'day':None}
        try:
            obj=json.loads(f.read_text(encoding='utf-8'));limits=dict(DEFAULT_LIMITS)
            for k,v in obj.get('limits',{}).items():
                if k in DEFAULT_LIMITS and isinstance(v,list) and len(v)==3 and all(type(x) is int and 0<=x<=1000000000 for x in v): limits[k]=tuple(v)
            ext=obj.get('external',{})
            return {'limits':limits,'external':ext if isinstance(ext,dict) else {},'day':obj.get('day')}
        except (OSError,ValueError,TypeError): raise QuotaError('Configurația cotelor nu poate fi citită. Repară fișierul quota_settings.json.') from None

def configure_limits(rows):
    refresh_catalog()
    if not isinstance(rows,dict) or set(rows)!=set(DEFAULT_LIMITS): raise ValueError('Configurația trebuie să includă toate modelele')
    limits={};external={}
    for m,row in rows.items():
        if not isinstance(row,dict): raise ValueError('Cote invalide')
        a=[row.get(x) for x in ('rpm','tpm','rpd')]; ext=row.get('external',0)
        if any(type(x) is not int or not 0<=x<=1000000000 for x in a+[ext]): raise ValueError(f'{m}: cote întregi nenegative necesare')
        limits[m]=a;external[m]=ext
    with LOCK:
        f=data_path()/'quota_settings.json';tmp=f.with_suffix('.tmp');tmp.write_text(json.dumps({'limits':limits,'external':external,'day':pacific_start(time.time())},indent=2),encoding='utf-8');os.replace(tmp,f)
    return snapshot()


@contextmanager
def connection():
    from security_state import connect
    c=connect(data_path()/'quota.sqlite',timeout=15)
    c.execute('BEGIN IMMEDIATE')
    c.execute('CREATE TABLE IF NOT EXISTS calls (id INTEGER PRIMARY KEY, model TEXT, ts REAL, tokens INTEGER, mission TEXT)')
    c.execute('CREATE TABLE IF NOT EXISTS external_calls (mission TEXT, ts REAL)')
    c.execute('CREATE TABLE IF NOT EXISTS quota_execution_links (execution_id TEXT PRIMARY KEY, ledger TEXT NOT NULL, row_id INTEGER NOT NULL, UNIQUE(ledger,row_id))')
    c.execute('CREATE TABLE IF NOT EXISTS cooldown (model TEXT PRIMARY KEY, until REAL, reason TEXT)')
    try:
        c.commit()
        with c: yield c
    finally: c.close()

def stats(c,model,now):
    minute=c.execute('SELECT count(*),coalesce(sum(tokens),0) FROM calls WHERE model=? AND ts>?',(model,now-60)).fetchone()
    day=c.execute('SELECT count(*) FROM calls WHERE model=? AND ts>?',(model,pacific_start(now))).fetchone()[0]
    return minute[0],minute[1],day

def cooldown(model,seconds,reason):
    with LOCK,connection() as c:
        from export_guard import diagnostic
        c.execute('BEGIN IMMEDIATE')
        c.execute('INSERT OR REPLACE INTO cooldown VALUES (?,?,?)',(model,time.time()+seconds,diagnostic(reason)))

def mission_count(c,mission):
    return sum(c.execute('SELECT COUNT(*) FROM '+table+' WHERE mission=?',(mission,)).fetchone()[0] for table in ('calls','external_calls'))

def _revision_quota_links(c,old,proof):
    for link in proof:
        if not c.execute("SELECT 1 FROM quota_execution_links l JOIN calls c ON c.id=l.row_id WHERE l.execution_id=? AND l.ledger='calls' AND l.row_id=? AND c.model=? AND c.mission=?",
                         (link['execution_id'],link['row_id'],link['model'],old)).fetchone():
            raise QuotaError('Classic revision quota evidence missing')

def revision_capacity(old,new,routes,cap,proof):
    """Read-only pre-admission bound. Real reservation revalidates the
    anchored lineage independently; this is not a quota authorization."""
    from security_state import read_transaction,anchor_path
    path=data_path()/'quota.sqlite'
    if not path.exists() and not anchor_path(path).exists():
        return False
    with LOCK,read_transaction(path) as c:
        _revision_quota_links(c,old,proof)
        if sum(mission_count(c,m) for m in (old,new))+len(routes)>cap:return False
        for model in {r[7:] for r in routes}:
            needed=sum(r[7:]==model for r in routes)
            if model in ('gemini-4-hydrogen','gemini-3.8-flash') and sum(
                    c.execute('SELECT count(*) FROM calls WHERE mission=? AND model=?',(m,model)).fetchone()[0] for m in (old,new))+needed>8:
                return False
            now=time.time();cfg=configuration();rpm,tpm,rpd=cfg['limits'][model];a,b,d=stats(c,model,now)
            external=cfg['external'].get(model,0) if cfg['day']==pacific_start(now) else 0
            cd=c.execute('SELECT until FROM cooldown WHERE model=?',(model,)).fetchone()
            if d+external+needed>rpd or min(rpm,tpm,rpd)<=0 or (cd and cd[0]>now):return False
        return True


def reserve_external_mission(mission,cap,*,execution_id=None):
    from execution_authority import quota_lineage
    lineage,_,_=quota_lineage(mission,execution_id,'',cap)
    if len(lineage)!=1:raise QuotaError('Classic revision cannot use external providers')
    with LOCK,connection() as c:
        c.execute('BEGIN IMMEDIATE')
        if mission_count(c,mission)>=cap:raise QuotaError('Bugetul comun al misiunii a fost consumat')
        row=c.execute('INSERT INTO external_calls VALUES (?,?)',(mission,time.time())).lastrowid
        if execution_id is not None:_link(c,execution_id,'external_calls',row)

def _link(c,execution_id,ledger,row):
    try:c.execute('INSERT INTO quota_execution_links VALUES (?,?,?)',(execution_id,ledger,row))
    except sqlite3.IntegrityError:raise QuotaError('Execution reservation already recorded') from None

def reserve(model,tokens,mission=None,cap=60,*,execution_id=None):
    if model not in DEFAULT_LIMITS: raise QuotaError('Model nepermis')
    from execution_authority import quota_lineage,LAUNCH_GATE
    missions,cap,proof=quota_lineage(mission,execution_id,model,cap)
    if len(missions)==1:return _reserve_scoped(model,tokens,mission,missions,cap,execution_id,proof)
    with LAUNCH_GATE:
        missions,cap,proof=quota_lineage(mission,execution_id,model,cap)
        return _reserve_scoped(model,tokens,mission,missions,cap,execution_id,proof)

def _reserve_scoped(model,tokens,mission,missions,cap,execution_id,proof):
    with LOCK,connection() as c:
        c.execute('BEGIN IMMEDIATE');now=time.time();cfg=configuration();rpm,tpm,rpd=cfg['limits'][model];a,b,d=stats(c,model,now)
        if proof:_revision_quota_links(c,missions[0],proof)
        external=cfg['external'].get(model,0) if cfg['day']==pacific_start(now) else 0
        if min(rpm,tpm,rpd)==0: raise QuotaError(f'{model}: model dezactivat prin cote zero')
        if tokens>tpm: raise QuotaError(f'{model}: prompt estimat {tokens} tokenuri > TPM {tpm}; necesită fragmentare sau alt model')
        if d+external>=rpd: raise QuotaError(f'{model}: RPD {d+external}/{rpd} (reset la 00:00 Pacific)')
        if mission and sum(mission_count(c,m) for m in missions)>=cap: raise QuotaError('Bugetul misiunii a fost consumat')
        if mission and model in ('gemini-4-hydrogen','gemini-3.8-flash') and sum(c.execute('SELECT count(*) FROM calls WHERE mission=? AND model=?',(m,model)).fetchone()[0] for m in missions)>=8: raise QuotaError('Buget premium pe misiune consumat')
        cd=c.execute('SELECT until,reason FROM cooldown WHERE model=?',(model,)).fetchone()
        if cd and cd[0]>now: raise QuotaError(f'{model}: {cd[1]}, pauză {math.ceil(cd[0]-now)}s',cd[0]-now)
        if a>=rpm or b+tokens>tpm:
            rows=c.execute('SELECT ts,tokens FROM calls WHERE model=? AND ts>? ORDER BY ts',(model,now-60)).fetchall()
            wait=60
            for ts,n in rows:
                a-=1;b-=n
                if a<rpm and b+tokens<=tpm: wait=max(.1,ts+60-now+.2);break
            raise QuotaError(f'{model}: limită temporară RPM/TPM; reîncearcă în {math.ceil(wait)}s',wait)
        row=c.execute('INSERT INTO calls(model,ts,tokens,mission) VALUES(?,?,?,?)',(model,now,tokens,mission)).lastrowid
        if execution_id is not None:_link(c,execution_id,'calls',row)
        return row

def settle(call,actual):
    if actual>0:
        with LOCK,connection() as c:
            c.execute('BEGIN IMMEDIATE')
            c.execute('UPDATE calls SET tokens=? WHERE id=?',(actual,call))

def snapshot():
    with LOCK,connection() as c:
        now=time.time();cfg=configuration();out=[]
        for m,(r,t,p) in cfg['limits'].items():
            a,b,d=stats(c,m,now);ext=cfg['external'].get(m,0) if cfg['day']==pacific_start(now) else 0
            cd=c.execute('SELECT until,reason FROM cooldown WHERE model=?',(m,)).fetchone()
            out.append({'model':m,'rpm':a,'tpm':b,'rpd':d,'external':ext,'limits':[r,t,p],'confirmed':m in CONFIRMED,'cooldown_seconds':max(0,math.ceil(cd[0]-now)) if cd else 0,'cooldown_reason':cd[1] if cd and cd[0]>now else ''})
        return out

def route(role,profile,enabled):
    if role=='planning': order=['gemma-4-31b-it','gemma-4-26b-a4b-it','gemini-3.5-flash-lite','gemini-4-hydrogen']
    elif role in ('critical','review'): order=['gemini-4-hydrogen','gemini-3.8-flash','gemma-4-31b-it']
    elif role in ('engineering','coding'): order=['gemini-3.8-flash','gemini-3.6-flash','gemma-4-31b-it','gemini-4-hydrogen']
    else: order=['gemini-3.5-flash-lite','gemini-3.1-flash-lite','gemma-4-26b-a4b-it','gemma-4-31b-it']
    if profile=='eco' and role!='planning': order=['gemma-4-31b-it','gemini-3.5-flash-lite']+order
    if profile=='max' and role in ('critical','engineering'): order=['gemini-4-hydrogen']+order
    return registry.reorder([m for m in dict.fromkeys(order+sorted(enabled)) if m in enabled and m in LIMITS],role)

from restricted_policy import OFFLINE_DEMO
if not OFFLINE_DEMO:
    refresh_catalog()

def reservation_matches(execution_id,model,row):
    """Validate the actual durable quota row, not just a receipt string."""
    with LOCK,connection() as c:
        return c.execute("SELECT 1 FROM quota_execution_links l JOIN calls c ON c.id=l.row_id "
                         "WHERE l.execution_id=? AND l.ledger='calls' AND l.row_id=? AND c.model=?",
                         (execution_id,row,model)).fetchone() is not None
