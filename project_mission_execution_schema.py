"""Exact Gate A + first selected deterministic calculator failure only."""
import json
from dataclasses import dataclass
import project_mission_handoff_schema as mh
from autonomous_ready import dump, fixture_checkpoint
from security_control import POLICY, _json
from project_native_transaction_owner import _CLASSIC, _FULL

POLICY_NAME = 'PROJECT_MISSION_DEMO_EXECUTION_V1'
DOMAIN = b'NAZERA/project-mission-demo-execution/1\n'
CLAIM_TABLE = 'project_agent_execution_claim'
DDL = """CREATE TABLE project_agent_execution_claim (
    mission_id TEXT PRIMARY KEY NOT NULL REFERENCES project_agent_ready(mission_id),
    execution_consent_id TEXT NOT NULL UNIQUE,
    preparation_claim_sha256 TEXT NOT NULL,
    ready_checkpoint_sha256 TEXT NOT NULL,
    execution_consent_sha256 TEXT NOT NULL,
    deadline REAL NOT NULL
)"""
CLASSIC = frozenset((t,n,b,s[:-1]+', result_binding TEXT)' if t=='table' and n=='executions' else s)
                    for t,n,b,s in _CLASSIC)
CATALOG = mh.CATALOG | frozenset({('table',CLAIM_TABLE,CLAIM_TABLE,DDL),
        ('index','sqlite_autoindex_'+CLAIM_TABLE+'_1',CLAIM_TABLE,None),
        ('index','sqlite_autoindex_'+CLAIM_TABLE+'_2',CLAIM_TABLE,None)})
FULL = (CLASSIC | (_FULL - _CLASSIC) | CATALOG)

@dataclass(frozen=True)
class ExecutionClaim:
    mission_id: str
    execution_consent_id: str
    preparation_claim_sha256: str
    ready_checkpoint_sha256: str
    execution_consent_sha256: str
    deadline: float

    def row(self):
        return tuple(self.__dict__[k] for k in self.__dataclass_fields__)

def control(db):
    mh.check(db.execute('SELECT singleton,policy,stopped FROM control LIMIT 2').fetchall()==[(1,POLICY.identity,0)])

def bootstrap_check(db):
    from security_state import _catalog
    _catalog(db,CLASSIC)
    control(db)
    mh.empty_ledger(db)

def claims(db):
    # REAL typed separately; cap all text before materialization.
    return tuple(db.execute("""SELECT
      CASE WHEN typeof(mission_id)='text' AND length(CAST(mission_id AS BLOB))=32 THEN mission_id END,
      CASE WHEN typeof(execution_consent_id)='text' AND length(CAST(execution_consent_id AS BLOB))=32 THEN execution_consent_id END,
      CASE WHEN typeof(preparation_claim_sha256)='text' AND length(CAST(preparation_claim_sha256 AS BLOB))=64 THEN preparation_claim_sha256 END,
      CASE WHEN typeof(ready_checkpoint_sha256)='text' AND length(CAST(ready_checkpoint_sha256 AS BLOB))=64 THEN ready_checkpoint_sha256 END,
      CASE WHEN typeof(execution_consent_sha256)='text' AND length(CAST(execution_consent_sha256 AS BLOB))=64 THEN execution_consent_sha256 END,
      CASE WHEN typeof(deadline)='real' THEN deadline END
      FROM project_agent_execution_claim ORDER BY mission_id LIMIT 2"""))

def state(db,pin):
    control(db)
    x=claims(db)
    if not x:
        return (*mh.state(db,pin),())
    mh.check(len(x)==1)
    j,c,m,_,r,s=mh.rows(db)
    e=tuple(db.execute("""SELECT CASE WHEN typeof(seq)='integer' THEN seq END,
      CASE WHEN typeof(mission)='text' AND length(CAST(mission AS BLOB))=32 THEN mission END,
      CASE WHEN typeof(created)='real' THEN created END,
      CASE WHEN typeof(kind)='text' AND length(CAST(kind AS BLOB))<=32 THEN kind END,
      CASE WHEN typeof(payload)='text' AND length(CAST(payload AS BLOB))<=8192 THEN payload END
      FROM main.agent_events ORDER BY seq LIMIT 7"""))
    mh.check(len(c)==len(m)==len(r)==1 and len(e) in (2,3,5,6) and s==(('agent_events',len(e)),)
             and j==((1,pin._handoff_source,'1.0'),))
    claim=mh.Claim(*c[0]); a=mh.Association(*r[0]); ex=ExecutionClaim(*x[0])
    mh.selected(db,claim,pin,current=True)
    mh.check(ex.mission_id==claim.mission_id==m[0][0]
             and mh.hexvalue(ex.execution_consent_id,32) and ex.execution_consent_id not in
             (claim.approval_id,claim.mission_id,pin._handoff_source)
             and ex.preparation_claim_sha256==mh.digest(mh.canonical(claim.row()))
             and ex.ready_checkpoint_sha256==a.checkpoint_sha256
             and mh.hexvalue(ex.execution_consent_sha256,64) and mh.positive_time(ex.deadline))
    payload=json.loads(m[0][1])
    original=fixture_checkpoint(claim.mission_id,payload['created'])
    mh.association(claim,dump(original),e[0],a)
    # Exact canonical claimed checkpoint; no execution/decision/tool or mutable fields.
    expected={**original,'status':'running','security_granted':True,'deadline':ex.deadline,
              'updated':payload['updated']}
    mh.check(mh.positive_time(payload['updated'])
             and original['created']<=e[0][2]<=e[1][2]<=payload['updated']<ex.deadline
             and ex.deadline<=payload['updated']+180
             and e[1]==(2,claim.mission_id,e[1][2],'started',dump({'acknowledged_interruption':False}))
             and mh.positive_time(e[1][2]))
    # Bound ledger rows before hash; exact expected values avoid arbitrary text.
    from security_state import _bounded_rows
    grant=tuple(_bounded_rows(db,'grants',(('mission',32),('policy',128),('revoked',None),
        ('capabilities',1024),('routes',1024),('cloud_data',1024),('actions',None),('calls',None),
        ('tokens',None),('seconds',None),('crossref_approvals',1024)),'mission',1))
    mh.check(grant==((claim.mission_id,POLICY.identity,0,_json(['calculate','finish','isa','stop']),
                   '[]','["PUBLIC"]',8,0,0,180,'[]'),))
    mh.check(db.execute('SELECT deadline FROM grants LIMIT 2').fetchall()==[(ex.deadline,)]
             and tuple(_bounded_rows(db,'execution_activity',(('singleton',None),('owner',32),('kind',16)),'singleton',1))==((1,claim.mission_id,'autonomous'),)
             and db.execute('SELECT 1 FROM missions LIMIT 1').fetchone() is None)
    if len(e)==2:
        mh.check(m[0][1]==dump(expected) and db.execute('SELECT 1 FROM executions LIMIT 1').fetchone() is None)
        return j,c,m,e,r,s,x
    execution=_first_phase(db,claim,expected,payload,e,ex)
    mh.check(m[0][1]==dump(payload))
    return j,c,m,e,r,s,x,execution

# Deliberately only calculator 1/0. No second decision or ISA transition.
def action():
    args={'expression':'1/0','unit':'1'}
    return {'kind':'calculate','args':args,'evidence':[],'route':None,
            'reason':'Control negativ: împărțire la zero',
            'fingerprint':mh.digest(dump({'kind':'calculate','args':args,'evidence':[]}))}

def _first_phase(db,claim,expected,m,e,ex):
    import experience_journal as journal
    import experience_errors as errors
    from security_control import ExecutionRequest,result_record_digest,_validate_result_receipt
    mid=claim.mission_id; a=action(); fp=a['fingerprint']
    mh.check(all(type(row[0]) is int and row[0]==i and row[1]==mid
                 and mh.positive_time(row[2]) and row[2]<=m['updated'] and
                 (i==1 or row[2]>=e[i-2][2]) and type(row[4]) is str
                 for i,row in enumerate(e,1)))
    d={'phase':'decision','step':1,'route':'local','started_event_seq':3}
    expected['used']={**expected['used'],'steps':1}
    visible={'remaining':{k:expected['limits'][k]-v for k,v in expected['used'].items()},
             'allowed_actions':['calculate','delegate','finish','inspect','isa','review','stop'],
             'evidence':[],'older_evidence_ids':[],'recent_observations':[],'reviews':[],'uncertain':[]}
    ctx=journal.context(expected,'decision',visible=visible)
    mh.check(e[2][3:] == ('decision_started',dump({'phase':'decision','step':1,'route':'local','context':ctx})))
    expected['inflight']=d
    if len(e)==3:
        mh.check(dump(m)==dump(expected) and db.execute('SELECT 1 FROM executions LIMIT 1').fetchone() is None)
        return ()
    # Actual new action id is taken only from the appended bounded event.
    accepted=json.loads(e[3][4]);aid=accepted.get('id')
    mh.check(mh.hexvalue(aid,32) and e[3][3:]==('decision_accepted',dump(
        {'id':aid,'kind':'calculate','fingerprint':fp,'journal':journal.terminal(d,'succeeded',metrics={})})))
    expected['used']={**expected['used'],'tool':1}
    summary=journal.action_summary(a)
    mh.check(e[4][3:]==('action_started',dump({'id':aid,'step':1,'kind':'calculate','route':summary['route'],
        'evidence':[],'director_usage':{},'action':summary,'context':journal.context(expected,'action',a)})))
    checkpoint={k:a[k] for k in ('kind','route','evidence','fingerprint')}
    f={'phase':'action','step':1,'id':aid,'action':checkpoint,'started_event_seq':5,'security_action_binding':mh.digest(dump(a))}
    expected['inflight']=f; expected['attempts']={fp:['running']}
    # Bound total text BEFORE SQLite values cross into Python; missing/oversize
    # maps to a sentinel that cannot satisfy the exact typed checks below.
    cols=('id','mission','policy','fingerprint','binding','action','destination','calls','tokens','seconds','expiry',
          'operation_deadline','effect_binding','effect_identity','quota_receipt','transport_started','state',
          'cleanup','observed_calls','observed_tokens','result_binding')
    textcols={'id':32,'mission':32,'policy':64,'fingerprint':64,'binding':64,'action':16,'destination':8,'state':16,'result_binding':16384,
              'effect_binding':64,'effect_identity':64,'quota_receipt':1024}
    expressions=[("CASE WHEN typeof("+k+")='null' THEN NULL WHEN typeof("+k+")='text' AND length(CAST("+k+" AS BLOB))<="+str(textcols[k])+" THEN "+k+" ELSE -1 END") if k in textcols else ("CASE WHEN typeof("+k+")='null' THEN NULL WHEN typeof("+k+")='"+("real" if k in ("expiry","operation_deadline") else "integer")+"' THEN "+k+" ELSE 'INVALID' END") for k in cols]
    rows=tuple(db.execute('SELECT '+','.join(expressions)+' FROM executions ORDER BY id LIMIT 2'))
    if len(e)==5 and not rows:
        mh.check(dump(m)==dump(expected));return ()
    mh.check(len(rows)==1);r=dict(zip(cols,rows[0],strict=True))
    eid=r['id'];sec=r['seconds']
    mh.check(mh.hexvalue(eid,32) and type(sec) is int and 1<=sec<=5)
    req=ExecutionRequest.create(mid,'calculate',a,destination='',references=(),data_class='LOCAL',calls=0,tokens=0,seconds=sec)
    mh.check(all(r[k]==v for k,v in {'mission':mid,'policy':POLICY.identity,'fingerprint':req.fingerprint,'binding':req.binding,
             'action':'calculate','destination':'','calls':0,'tokens':0,'effect_binding':None,'effect_identity':None,
             'quota_receipt':None,'transport_started':0}.items()) and all(type(r[k]) is int for k in ('calls','tokens','transport_started'))
             and mh.positive_time(r['expiry']) and mh.positive_time(r['operation_deadline'])
             and r['expiry']<=ex.deadline and r['operation_deadline']<=ex.deadline)
    pending={'mission_id':mid,'execution_id':eid,'action_id':aid,'kind':'calculate','binding':req.binding,
             'checkpoint_sha256':result_record_digest(checkpoint),'terminal_state':'started'}
    f.update(security_execution=eid,security_seconds=sec)
    if len(e)==5:
        mh.check(dump(m)==dump(expected) and r['state']=='started' and r['cleanup'] is None and r['observed_calls'] is None
                 and r['observed_tokens'] is None and r['result_binding']==_json(pending))
        return rows
    # Only the observed exact failed arithmetic diagnostic can seal phase one.
    receipt=json.loads(r['result_binding']);_validate_result_receipt(receipt)
    mh.check(r['state']=='failed' and all(type(r[k]) is int for k in ('cleanup','observed_calls','observed_tokens'))
             and (r['cleanup'],r['observed_calls'],r['observed_tokens'])==(1,0,0)
             and r['result_binding']==_json(receipt)
             and all(receipt[k]==v for k,v in {**pending,'terminal_state':'failed'}.items())
             and receipt['role']=='diagnostic' and len(receipt['files'])==1)
    entry=receipt['files'][0]
    raw=dump(summary).encode('utf-8')
    import hashlib
    mh.check(entry['path']=='steps/'+aid+'/action.json' and entry['size']==len(raw)
             and entry['sha256']==hashlib.sha256(raw).hexdigest())
    rows_public=[{'path':entry['path'],'bytes':entry['size'],'sha256':entry['sha256']}]
    cause=(errors.Cause('tool','division_by_zero'),);reason=errors.message(cause)
    record={'id':aid,'execution_id':eid,'kind':'calculate','reason':reason,'files':rows_public}
    mh.check(receipt['record_sha256']==result_record_digest(record))
    expected.update(inflight=None,attempts={fp:['failed']},diagnostics=[record],
                    observations=[{'step':1,'kind':'action_failed','message':reason}])
    mh.check(dump(m)==dump(expected) and e[5][3:]==('action_failed',dump({'id':aid,'kind':'calculate','reason':reason,
        'diagnostic_files':1,'journal':journal.terminal(f,'failed',errors=errors.records(cause),files=rows_public)})))
    return rows

PHASES=('demo_decision','demo_action','demo_dispatch','demo_failed')

def phase(s):
    if not s[6]:return None
    n=len(s[3])
    return 'claimed' if n==2 else 'decision' if n==3 else ('dispatched' if len(s)>7 and s[7] else 'action') if n==5 else 'failed'

def transition(db,pin,component,before,after):
    if component in PHASES:
        expected={'demo_decision':('claimed','decision'),'demo_action':('decision','action'),
                  'demo_dispatch':('action','dispatched'),'demo_failed':('dispatched','failed')}
        mh.check((phase(before),phase(after))==expected[component] and before[0:2]==after[0:2]
                 and before[4]==after[4] and before[6]==after[6]
                 and after[3][:len(before[3])]==before[3])
        if component=='demo_failed':
            # Only terminal state/observations and result binding may change.
            old,new=before[7][0],after[7][0]
            mh.check(all(old[i]==new[i] for i in range(len(old)) if i not in (16,17,18,19,20)))
        return
    mh.check(not before[6])  # all ordinary writers immutable after Gate A
    if component=='selected_claim':
        mh.check(len(before[1])==len(before[2])==len(before[3])==len(before[4])==1
                 and after[0:2]==before[0:2] and after[3][:1]==before[3]
                 and after[4]==before[4] and len(after[6])==1)
    else:
        mh.check(not after[6])
        mh.transition(db,pin,component,before[:6],after[:6])

def frame(h,s):
    mh.frame(h,s[:6])
    for row in sorted(CATALOG-mh.CATALOG,key=lambda x:x[:3]):
        h.update(mh.canonical(['schema',row]).encode('ascii')+b'\n')
    h.update(mh.canonical(['table',CLAIM_TABLE]).encode('ascii')+b'\n')
    for row in s[6]:
        typed=[['real',v.hex()] if type(v) is float else ['integer',v] if type(v) is int else ['text',v] for v in row]
        h.update(mh.canonical(['row',CLAIM_TABLE,typed]).encode('ascii')+b'\n')
