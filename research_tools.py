"""Restricted deterministic tools; never execute model-generated code."""
import csv,json,math,io
import safe_artifacts as safe
from urllib.parse import urlencode
from urllib.request import Request
from secure_http import urlopen
from identity import USER_AGENT

def literature(query,folder):
    import execution_authority as authority
    active=authority.tool_sink('research','crossref',{'query':query})
    return _literature_impl(query,folder,timeout=min(30,active.seconds))

def _literature_impl(query,folder,timeout=30):
    url='https://api.crossref.org/works?'+urlencode({'query.bibliographic':query[:500],'rows':8,'select':'DOI,title,author,published,URL,type'})
    with urlopen(Request(url,headers={'User-Agent':f'{USER_AGENT} (local research)'}),timeout=timeout) as r: data=json.loads(r.read(2_000_000))
    items=data['message']['items']; records=[]
    for i in items:
        records.append({'title':(i.get('title') or [''])[0],'doi':i.get('DOI'),'url':i.get('URL'),'year':(i.get('published',{}).get('date-parts') or [[None]])[0][0],'type':i.get('type')})
    if not records: raise RuntimeError('Crossref: fără rezultate')
    safe.write_text(folder,'sources.json',json.dumps({'query':query,'endpoint':url,'records':records},ensure_ascii=False,indent=2))
    return 'Metadate Crossref (nu text integral, nu confirmă concluzii):\n'+json.dumps(records,ensure_ascii=False,indent=2)

def validate_wind(params):
    if not isinstance(params,dict): raise ValueError('Parametri lab: obiect JSON obligatoriu')
    def num(x,name,lo,hi):
        if isinstance(x,str):
            try: x=float(x.strip().replace(',','.'))
            except ValueError: pass
        if isinstance(x,bool) or not isinstance(x,(int,float)) or not math.isfinite(x) or not lo<=x<=hi:
            raise ValueError(f'{name}: valoare numerică necesară în intervalul {lo}–{hi}; primit {str(x)[:80]}')
        return x
    hs=params.get('altitudes_m'); vs=params.get('wind_ms')
    if not isinstance(hs,list) or not 1<=len(hs)<=200: raise ValueError('altitudes_m: listă de 1–200 altitudini în metri')
    hs=[num(h,f'altitudes_m[{i}]',0,20000) for i,h in enumerate(hs)]
    # Density-only calculation is useful without wind assumptions; never fabricate a wind series.
    if vs is None or vs==[]:
        return {'altitudes_m':hs,'wind_ms':None,'area_m2':None,'cp':None}
    if not isinstance(vs,list) or len(hs)!=len(vs): raise ValueError('wind_ms: exact o viteză (m/s) pentru fiecare altitudine')
    vs=[num(v,f'wind_ms[{i}]',0,100) for i,v in enumerate(vs)]
    return {'altitudes_m':hs,'wind_ms':vs,'area_m2':num(params.get('area_m2'),'area_m2',.01,1e7),'cp':num(params.get('cp'),'cp',0,16/27)}

def atmosphere(h):
    # ISA geopotential altitude, troposphere and lower isothermal stratosphere.
    g=9.80665; R=287.05287; L=.0065
    if h<=11000:
        T=288.15-L*h; p=101325*(T/288.15)**(g/(R*L))
    else:
        T=216.65; p11=101325*(T/288.15)**(g/(R*L)); p=p11*math.exp(-g*(h-11000)/(R*T))
    return T,p,p/(R*T)

def wind(params,folder):
    params=validate_wind(params); rows=[]
    for i,h in enumerate(params['altitudes_m']):
        T,p,rho=atmosphere(h);v=params['wind_ms'][i] if params['wind_ms'] is not None else None
        power=.5*rho*params['area_m2']*params['cp']*v**3/1000 if v is not None else None
        assert 0<rho<=1.23 and (power is None or math.isfinite(power) and power>=0)
        rows.append(dict(altitude_m=h,temperature_k=T,pressure_pa=p,density_kg_m3=rho,wind_ms=v,gross_power_kw=power,data_type='assumed' if v is not None else 'ISA_only'))
    f=io.StringIO(newline='');w=csv.DictWriter(f,fieldnames=rows[0]);w.writeheader();w.writerows(rows)
    safe.write_text(folder,'wind.csv',f.getvalue())
    safe.write_text(folder,'parameters.json',json.dumps(params,indent=2))
    return 'Python ISA 0–20 km: '+str(len(rows))+' scenarii. '+('Vânt presupus (nu observat), putere brută.' if params['wind_ms'] is not None else 'Numai atmosferă standard; puterea și vântul nu au fost calculate din lipsa datelor.')+' Altitudinea ISA este geopotențială, nu AGL.\n'+json.dumps(rows[:30],ensure_ascii=False)
