"""Private, one-shot, source-pinned numerical producer and independent verifier."""
from pathlib import Path
import hashlib
import importlib
import importlib.machinery
import importlib.util
import json
import math
import re
import stat
import sys
import os
import xml.etree.ElementTree as ET
from dataclasses import asdict,replace
import project_mission_pump_schema as schema
from project_mission_handoff_schema import check as need

RECIPE='PUMP_SYSTEM_DEMAND_V1'
PINS=schema.INPUT_PINS
SUMMARY='Pump system demand verified using assumed parameters; not measured'
NAMES=frozenset(('curve.csv','curve.svg','report.md','verification.json','result.txt'))
HEADER='q_m3_h,velocity_m_s,friction_head_m,minor_head_m,head_m,hydraulic_w,shaft_w'
ROOT=Path(__file__).absolute().parent
_loaded=None
_functions=None

def identity(raw):return len(raw),hashlib.sha256(raw).hexdigest()

def _signature(st):return st.st_dev,st.st_ino,st.st_size,st.st_mtime_ns,st.st_ctime_ns
def _read(name,length,digest):
    p=ROOT/name;before=p.lstat()
    need(p.resolve(strict=True)==p and stat.S_ISREG(before.st_mode) and before.st_nlink==1 and before.st_size==length and not before.st_mode&0o222)
    with p.open('rb') as f:
        seen=os.fstat(f.fileno());raw=f.read(length+1);after=os.fstat(f.fileno())
    need(_signature(before)==_signature(seen)==_signature(after)==_signature(p.lstat()) and identity(raw)==(length,digest))
    return raw

def source_identities():
    return tuple(_signature((ROOT/name).lstat()) for name,_,_ in PINS)

def reviewed_files(pins):
    need(type(pins) is tuple and pins==PINS)
    before=source_identities()
    for name,length,digest in PINS:_read(name,length,digest)
    need(source_identities()==before)
    return before

def _module():
    global _loaded,_functions
    reviewed_files(PINS)
    path=ROOT/'pump_curve.py'
    if _loaded is None:
        need('pump_curve' not in sys.modules and sys.dont_write_bytecode)
        spec=importlib.util.find_spec('pump_curve')
        need(spec is not None and type(spec.loader) is importlib.machinery.SourceFileLoader and spec.origin==str(path))
        need(not Path(importlib.util.cache_from_source(str(path))).exists())
        module=importlib.import_module('pump_curve')
        need(module.__spec__.origin==str(path) and Path(module.__file__).absolute()==path)
        _loaded=module
        _functions=tuple(getattr(module,k) for k in ('Parameters','curve','csv_text','svg_text','report_text'))
    need(sys.modules.get('pump_curve') is _loaded and Path(_loaded.__file__).absolute()==path
         and tuple(getattr(_loaded,k) for k in ('Parameters','curve','csv_text','svg_text','report_text'))==_functions)
    reviewed_files(PINS)
    return _loaded

def _inputs(p):
    schema.canonical_goal(p)
    return dict(hstatic=p.hstatic_mm/1000,diameter=p.diameter_um/1000000,length=p.length_mm/1000,
        friction=p.friction_ppm/1000000,sum_k=p.sum_k_milli/1000,efficiency=p.efficiency_ppm/1000000,
        density=p.density_g_m3/1000,qmax=p.qmax_l_h/1000,points=p.points)

def _reference(v,q,*,d=None,f=None):
    # Independent algebraic closed form, not the producer's velocity-head pathway.
    d=v['diameter'] if d is None else d;f=v['friction'] if f is None else f
    qs=q/3600
    base=8*qs*qs/(math.pi**2*9.81*d**4)
    h=v['hstatic']+(f*v['length']/d+v['sum_k'])*base
    ph=v['density']*9.81*qs*h
    return (q,4*qs/(math.pi*d*d),f*v['length']/d*base,v['sum_k']*base,h,ph,ph/v['efficiency'])

def _numbers(s,n):
    fields=s.split(',')
    need(len(fields)==n and all(re.fullmatch(r'[+-]?(?:[0-9]+(?:\.[0-9]+)?)(?:e[+-]?[0-9]+)?',x,re.ASCII) for x in fields))
    out=tuple(float(x) for x in fields)
    need(all(math.isfinite(x) for x in out))
    return out

def _close(actual,expected,*,rel=1e-10,abs_=1e-9):
    need(len(actual)==len(expected) and all(type(x) in (float,int) and math.isfinite(x) and math.isclose(x,y,rel_tol=rel,abs_tol=abs_) for x,y in zip(actual,expected,strict=True)))

def _verify_svg(raw,rows):
    text=raw.decode('utf-8','strict')
    need('<!' not in text and '<?' not in text and 'url(' not in text.lower() and '&' not in text)
    node=ET.fromstring(text);ns='{http://www.w3.org/2000/svg}'
    allowed={
      'svg':{'width','height','viewBox','role','aria-labelledby'},'title':{'id'},'desc':{'id'},
      'rect':{'x','y','width','height','rx','fill'},'g':{'font-family','fill'},
      'text':{'x','y','font-size','font-weight','text-anchor'},'path':{'d','stroke','fill'},
      'polyline':{'points','fill','stroke','stroke-width'},'circle':{'cx','cy','r','fill'}}
    need(node.tag==ns+'svg' and node.attrib=={'width':'880','height':'680','viewBox':'0 0 880 680','role':'img','aria-labelledby':'title description'})
    for x in node.iter():
        need(x.tag.startswith(ns) and x.tag[len(ns):] in allowed and set(x.attrib)<=allowed[x.tag[len(ns):]])
        for key,value in x.attrib.items():
            need(len(value)<=2048 and not any(k in value.lower() for k in ('javascript:','http:','https:','url(','<','>')))
            if key in ('x','y','width','height','rx','font-size','stroke-width','cx','cy','r'):
                need(re.fullmatch(r'[0-9]+(?:\.[0-9]+)?',value) is not None and 0<=float(value)<=1000)
            elif key in ('fill','stroke'):need(value in ('none','white') or re.fullmatch(r'#[0-9a-f]{6}',value) is not None)
            elif key=='d':need(re.fullmatch(r'[MHV0-9. ]+',value) is not None)
    lines=list(node.iter(ns+'polyline'));dots=list(node.iter(ns+'circle'))
    need(len(lines)==2 and len(dots)==2*len(rows))
    xmax=rows[-1][0] or 1
    for i,(col,bottom) in enumerate(((4,291),(6,567))):
        ymax=max(r[col] for r in rows) or 1
        coords=[(118+710*r[0]/xmax,bottom-172*r[col]/ymax) for r in rows]
        pts=lines[i].attrib['points'].split(' ')
        need(len(pts)==len(rows))
        for j,(pt,xy) in enumerate(zip(pts,coords,strict=True)):
            _close(_numbers(pt,2),xy,rel=0,abs_=.001)
            dot=dots[i*len(rows)+j];_close((float(dot.attrib['cx']),float(dot.attrib['cy'])),xy,rel=0,abs_=.001)

def _verify_primary(p,actual):
    v=_inputs(p)
    need(set(actual)=={'curve.csv','curve.svg','report.md'})
    for raw in actual.values():
        need(type(raw) is bytes and 0<len(raw)<=16384 and b'\x00' not in raw and b'\r' not in raw and raw.endswith(b'\n'))
        raw.decode('utf-8','strict')
    lines=actual['curve.csv'].decode('ascii').splitlines()
    need(lines[0]==HEADER and len(lines)==p.points+1)
    rows=tuple(_numbers(line,7) for line in lines[1:])
    refs=tuple(_reference(v,v['qmax']*i/(p.points-1)) for i in range(p.points))
    for got,exp in zip(rows,refs,strict=True):_close(got,exp)
    report=actual['report.md'].decode('utf-8')
    need('MODEL_ASSUMPTIONS_NOT_MEASURED' in report and 'nu putere electrică' in report and 'Nicio recomandare de pompă' in report)
    numerical=[]
    for line in report.splitlines():
        if line.startswith('| ') and line.endswith(' |'):
            cells=line[2:-2].split(' | ')
            if re.fullmatch(r'[0-9]+(?:\.[0-9]+)?(?:e[+-]?[0-9]+)?',cells[0]):numerical.append(_numbers(','.join(cells),len(cells)))
    need(len(numerical)==p.points+6)
    for got,exp in zip(numerical[:p.points],refs,strict=True):_close(got,exp)
    for got,(d,f) in zip(numerical[p.points:],((d,f) for d in (.025,.032) for f in (.02,.025,.03)),strict=True):
        exp=_reference(v,v['qmax'],d=d,f=f)
        _close(got,(d,f,*exp[4:]))
    _verify_svg(actual['curve.svg'],rows)
    deltas=[max(abs(a[k]-b[k]) for a,b in zip(rows,refs,strict=True)) for k in range(7)]
    return rows,deltas

def _manifest(p,actual):
    rows,deltas=_verify_primary(p,actual)
    goal=schema.canonical_goal(p)
    return (schema.mh.canonical({'schema':'pump_system_demand_verification_v1','recipe':RECIPE,'tool_sha256':schema.TOOL_SHA,
        'goal_sha256':hashlib.sha256(goal.encode('ascii')).hexdigest(),'input_sha256':hashlib.sha256(goal[len(schema.PREFIX):].encode('ascii')).hexdigest(),
        'parameters':asdict(p),'scales':{k:scale for k,_,_,scale in schema._LIMITS},'g_m_s2':9.81,'points':p.points,
        'max_abs_deltas':dict(zip(HEADER.split(','),deltas,strict=True)),'relative_tolerance':1e-10,'absolute_tolerance':1e-9,
        'last':dict(zip(('head_m','hydraulic_w','shaft_w'),rows[-1][4:],strict=True)),
        'files':{k:{'bytes':identity(raw)[0],'sha256':identity(raw)[1]} for k,raw in actual.items()},
        'status':'MODEL_ASSUMPTIONS_NOT_MEASURED','measured':False,'operational_authority':False})+'\n').encode('ascii')

def verify_bundle(p,actual):
    need(type(actual) is dict and set(actual)==NAMES and all(type(v) is bytes and 0<len(v)<=16384 for v in actual.values()) and sum(map(len,actual.values()))<=65536)
    primary={k:actual[k] for k in ('curve.csv','curve.svg','report.md')}
    need(actual['verification.json']==_manifest(p,primary) and actual['result.txt']==SUMMARY.encode('ascii'))

def verify_pure(pins,*,_run):
    from project_mission_execution import PumpRun
    import execution_authority as authority
    need(type(_run) is PumpRun and not _run.producer_started)
    active=authority.recheck(_run=_run)
    need(active._selected_run is _run and active.execution_id==_run.eid and active.action=='pump_publish_v1')
    _run.producer_started=True
    ids=reviewed_files(pins);need(ids==_run.approval.source_identities)
    module=_module();p=_run.approval.binding.approval.binding.approval.parameters
    v=_inputs(p);par=module.Parameters(**v)
    points=module.curve(par)
    need(type(points) is tuple and len(points)==p.points)
    for i,row in enumerate(points):
        need(type(row) is module.Point)
        _close(tuple(getattr(row,k) for k in HEADER.split(',')),_reference(v,v['qmax']*i/(p.points-1)),rel=1e-12,abs_=1e-12)
    actual={}
    for name,fn in (('curve.csv',module.csv_text),('curve.svg',module.svg_text),('report.md',module.report_text)):
        authority.recheck(_run=_run);actual[name]=fn(par).encode('utf-8')
    actual.update({'verification.json':_manifest(p,actual),'result.txt':SUMMARY.encode('ascii')})
    verify_bundle(p,actual)
    need(reviewed_files(pins)==ids and _module() is module)
    authority.recheck(_run=_run)
    return tuple(actual.items())
