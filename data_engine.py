"""Bounded acquisition from an explicit scientific source. Raw data and hash preserved."""
import csv, datetime as dt, hashlib, json, math, uuid, io
import safe_artifacts as safe
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request
from secure_http import build_opener
from external_providers import NoRedirect
from identity import USER_AGENT
import storage_paths

PARAMS={'WS10M','WS50M','WD10M','T2M','RH2M','PS','ALLSKY_SFC_SW_DWN'}
BASE='https://power.larc.nasa.gov/api/temporal/hourly/point'
def root():
    p=storage_paths.workspace_data()/'datasets_library';p.mkdir(parents=True,exist_ok=True);return p

def request_url(args):
    if not isinstance(args,dict):raise ValueError('Parametri invalizi')
    lat,lon=args.get('latitude'),args.get('longitude')
    if type(lat) not in (int,float) or type(lon) not in (int,float) or not -90<=lat<=90 or not -180<=lon<=180:raise ValueError('Coordonate invalide')
    start,end=[dt.date.fromisoformat(args[k]) for k in ('start','end')]
    if not 0<=(end-start).days<=30 or end>=dt.date.today():raise ValueError('Interval istoric de maximum 31 zile')
    ps=args.get('parameters',['WS10M','T2M'])
    if not isinstance(ps,list) or not 1<=len(ps)<=7 or any(p not in PARAMS for p in ps):raise ValueError('Parametri POWER nesuportați')
    ps=list(dict.fromkeys(ps))
    url=BASE+'?'+urlencode({'parameters':','.join(ps),'community':'RE','latitude':lat,'longitude':lon,'start':start.strftime('%Y%m%d'),'end':end.strftime('%Y%m%d'),'format':'JSON','time-standard':'UTC'})
    return url,ps,start,end

def fetch(args,confirmed=False):
    if confirmed is not True:raise ValueError('Confirmă descărcarea din sursa publică NASA POWER')
    request_url(args)
    import execution_authority as authority
    active=authority.tool_sink('data','nasa_power',args)
    return _fetch_impl(args,timeout=min(90,active.seconds))

def _fetch_impl(args,timeout=90):
    url,ps,start,end=request_url(args)
    with build_opener(NoRedirect()).open(Request(url,headers={'Accept':'application/json','User-Agent':USER_AGENT}),timeout=timeout) as r:
        raw=r.read(8*1024*1024+1)
    if len(raw)>8*1024*1024:raise ValueError('Date prea mari')
    obj=json.loads(raw);values=obj['properties']['parameter'];header=obj.get('header',{});fill=header.get('fill_value',-999)
    expected=[(dt.datetime.combine(start,dt.time())+dt.timedelta(hours=i)).strftime('%Y%m%d%H') for i in range(((end-start).days+1)*24)]
    if any(not isinstance(values.get(p),dict) for p in ps):raise ValueError('Parametri absenți din răspuns')
    ident=uuid.uuid4().hex;folder=root()/ident
    raw_digest=safe.write_snapshot(folder,'raw.json',raw,exclusive=True)
    missing={p:0 for p in ps}
    with io.StringIO(newline='') as f:
        w=csv.writer(f);w.writerow(['time_utc',*ps]);
        for t in expected:
            row=[]
            for p in ps:
                v=values[p].get(t)
                if type(v) not in (int,float) or not math.isfinite(v) or v==fill or v==-999:missing[p]+=1;v=''
                row.append(v)
            w.writerow([t,*row])
        csv_digest=safe.write_text(folder,'data.csv',f.getvalue(),exclusive=True)
    meta={'id':ident,'source':'NASA POWER','url':url,'retrieved_at':dt.datetime.now(dt.timezone.utc).isoformat(),'sha256':{'raw.json':raw_digest,'data.csv':csv_digest},'rows':len(expected),'missing':missing,'parameters':{p:obj.get('parameters',{}).get(p,{}) for p in ps},'header':header,'geometry':obj.get('geometry'),'kind':'gridded/reanalysis-derived estimates; not direct site observations; not high-altitude wind','request':args}
    safe.write_text(folder,'manifest.json',json.dumps(meta,ensure_ascii=False,indent=2),exclusive=True);return meta

def _snapshots(ident):
    from safe_artifacts import read_snapshot
    if not isinstance(ident,str) or len(ident)!=32 or any(c not in '0123456789abcdef' for c in ident):raise ValueError('ID invalid')
    base=root()
    manifest=read_snapshot(base,ident+'/manifest.json',1024*1024)
    meta=json.loads(manifest)
    if meta.get('id')!=ident or set(meta.get('sha256',{}))!={'raw.json','data.csv'}:
        raise ValueError('Manifest invalid')
    snapshots={'manifest.json':manifest}
    for n in ('raw.json','data.csv'):
        snapshots[n]=read_snapshot(base,ident+'/'+n,16*1024*1024)
    checks={n:hashlib.sha256(snapshots[n]).hexdigest()==meta['sha256'][n] for n in ('raw.json','data.csv')}
    return meta,snapshots,checks

def verify(ident):
    meta,_,checks=_snapshots(ident)
    return {'manifest':meta,'checks':checks,'integrity':all(checks.values())}

def verified_snapshot(ident,expected_hashes=None):
    meta,snapshots,checks=_snapshots(ident)
    if not all(checks.values()) or (expected_hashes is not None and meta['sha256']!=expected_hashes):
        raise ValueError('Dataset integrity mismatch')
    return meta,snapshots

def inventory():
    result=[]
    for p in sorted(root().glob('*/manifest.json')):
        try:result.append(json.loads(p.read_text(encoding='utf-8')))
        except (OSError,ValueError):continue
    return result
