"""Conservative persistent reservations; no refund on uncertain execution."""
from __future__ import annotations
import json
import time
import uuid
from .contract import canonical, identifier, ContractError

DIMENSIONS=('tokens','cost_micros','calls','checks','milliseconds')

class BudgetExhausted(RuntimeError): pass


def amounts(v):
    if not isinstance(v,dict) or set(v)-set(DIMENSIONS): raise ContractError('invalid budget dimensions')
    result={k:v.get(k,0) for k in DIMENSIONS}
    if any(type(x) is not int or x<0 or x>2**53-1 for x in result.values()): raise ContractError('invalid budget amount')
    return result


def initialize(store,id,*,total,execution_reserved,learning,deadline):
    identifier(id)
    t,e,l=map(amounts,(total,execution_reserved,learning))
    if any(e[k]+l[k]>t[k] for k in DIMENSIONS): raise ContractError('learning plus execution exceeds total budget')
    if type(deadline) not in (int,float) or not time.time()<deadline<2**53: raise ContractError('invalid budget deadline')
    with store.transaction() as c:
        c.execute('INSERT INTO budgets VALUES (?,?,?,?,?,?)',(id,canonical(t),canonical(e),canonical(l),canonical(amounts({})),deadline))


def reserve(store,id,request,*,purpose):
    identifier(id); identifier(purpose); requested=amounts(request)
    if requested['milliseconds']<=0: raise ContractError('positive duration reservation required')
    with store.transaction() as c:
        row=c.execute('SELECT learning,used,deadline FROM budgets WHERE id=?',(id,)).fetchone()
        if row is None: raise BudgetExhausted('no authorized learning budget')
        limits,used=map(json.loads,row[:2]); deadline=row[2]
        if time.time()+requested['milliseconds']/1000>deadline or any(used[k]+requested[k]>limits[k] for k in DIMENSIONS):
            raise BudgetExhausted('learning budget exhausted')
        updated={k:used[k]+requested[k] for k in DIMENSIONS}; rid='reservation:'+uuid.uuid4().hex
        c.execute('UPDATE budgets SET used=? WHERE id=?',(canonical(updated),id))
        c.execute('INSERT INTO reservation VALUES (?,?,?,?,?)',(rid,id,canonical(requested),purpose,time.time()))
    return {'id':rid,'amounts':requested,'deadline':min(deadline,time.time()+requested['milliseconds']/1000)}


def usage(store,id):
    with store.read() as c:
        r=c.execute('SELECT learning,used,deadline FROM budgets WHERE id=?',(id,)).fetchone()
        if not r: return None
        return {'limit':json.loads(r[0]),'reserved':json.loads(r[1]),'deadline':r[2]}
