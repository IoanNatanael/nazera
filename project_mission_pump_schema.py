"""Exact PUMP A0/READY-only metadata. No calculation, claim or dispatch."""
import json
from dataclasses import dataclass
from pump_execution_policy import CANONICAL, IDENTITY, POLICY_NAME
import project_mission_handoff_schema as mh
import project_mission_execution_schema as ex

DOMAIN=b'NAZERA/project-mission-pump-demand/1\n'
FULL=ex.FULL
DDL=ex.DDL
PREFIX='PUMP_SYSTEM_DEMAND_V1\n'
TOOL_SHA='cca14c9f0e9d1ff2329eca117478fdb4958adacd6cc5a5f9119a73861c0de742'
_LIMITS=tuple((k,*v) for k,v in json.loads(CANONICAL)['input_limits'].items())

@dataclass(frozen=True,slots=True)
class Parameters:
    density_g_m3:int
    diameter_um:int
    efficiency_ppm:int
    friction_ppm:int
    hstatic_mm:int
    length_mm:int
    points:int
    qmax_l_h:int
    sum_k_milli:int

def canonical_goal(params):
    mh.check(type(params) is Parameters)
    obj={}
    for k,lo,hi,_ in _LIMITS:
        v=getattr(params,k)
        mh.check(type(v) is int and lo<=v<=hi)
        obj[k]=v
    return PREFIX+mh.canonical(obj)

def parse_goal(raw):
    mh.check(type(raw) is str and raw.isascii() and len(raw)<=512 and raw.startswith(PREFIX))
    def pairs(items):
        d={}
        for k,v in items:
            mh.check(k not in d)
            d[k]=v
        return d
    def integer(s):
        mh.check(s.isascii() and s.isdecimal() and len(s)<=8)
        return int(s)
    def invalid(_):mh.check(False)
    try:
        d=json.loads(raw[len(PREFIX):],object_pairs_hook=pairs,parse_int=integer,parse_float=invalid,parse_constant=invalid)
        mh.check(type(d) is dict and set(d)=={k for k,*_ in _LIMITS})
        p=Parameters(**d)
        mh.check(raw==canonical_goal(p))
        return p
    except (TypeError,ValueError,RecursionError):mh.check(False)

def bootstrap_check(db):
    from security_state import _pump_catalog
    _pump_catalog(db)

def state(db,pin):
    mh.check(pin.metadata_policy==POLICY_NAME)
    mh.check(db.execute('SELECT singleton,policy,stopped FROM control LIMIT 2').fetchall()==[(1,IDENTITY,0)])
    mh.check(not ex.claims(db))
    return (*mh.state(db,pin),())

def transition(db,pin,component,before,after):
    mh.check(len(before)==len(after)==7 and not before[6] and not after[6])
    mh.transition(db,pin,component,before[:6],after[:6])

def frame(h,s):
    h.update(mh.canonical(['policy_identity',IDENTITY]).encode('ascii')+b'\n')
    ex.frame(h,s)
