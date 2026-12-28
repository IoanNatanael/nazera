"""Exact selected deterministic calculator failure → ISA → terminal report."""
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
      FROM main.agent_events ORDER BY seq LIMIT 16"""))
    mh.check(len(c)==len(m)==len(r)==1 and len(e) in (2,3,5,6,7,9,10,11,13,15) and s==(('agent_events',len(e)),)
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
    mh.check(grant==((claim.mission_id,POLICY.identity,int(len(e)==15),_json(['calculate','finish','isa','stop']),
                   '[]','["PUBLIC"]',8,0,0,180,'[]'),))
    mh.check(db.execute('SELECT deadline FROM grants LIMIT 2').fetchall()==[(ex.deadline,)]
             and tuple(_bounded_rows(db,'execution_activity',(('singleton',None),('owner',32),('kind',16)),'singleton',1))==(() if len(e)==15 else ((1,claim.mission_id,'autonomous'),))
             and db.execute('SELECT 1 FROM missions LIMIT 1').fetchone() is None)
    if len(e)==2:
        mh.check(m[0][1]==dump(expected) and db.execute('SELECT 1 FROM executions LIMIT 1').fetchone() is None)
        return j,c,m,e,r,s,x
    all_rows=_execution_rows(db)
    if len(e)<=6:
        execution=_phase(db,claim,expected,payload,e,ex,all_rows,1,True)
    else:
        first=tuple(r for r in all_rows if r[5]=='calculate')
        second=tuple(r for r in all_rows if r[5]=='isa')
        third=tuple(r for r in all_rows if r[5]=='finish')
        mh.check(len(first)==1 and len(first)+len(second)+len(third)==len(all_rows)
                 and len(second)<=1 and len(third)<=1)
        _phase(db,claim,expected,payload,e[:6],ex,first,1,False)
        if len(e)<=10:
            mh.check(not third)
            _phase(db,claim,expected,payload,e,ex,second,2,True)
        else:
            mh.check(len(second)==1)
            _phase(db,claim,expected,payload,e[:10],ex,second,2,False)
            _phase(db,claim,expected,payload,e,ex,third,3,True)
        execution=first+second+third
    mh.check(m[0][1]==dump(payload))
    return j,c,m,e,r,s,x,execution

# Exact deterministic recipe; older cutoffs enforced by the private run.
# Independent fixed recipe byte references. Fail closed on serialization drift.
ISA_FILES={
    'parameters.json':(104,'f864d1c5d3eca997f8ed5349a7dc14ca4ae561fe9fbe9729f247c91e58832ae9'),
    'wind.csv':(255,'37ac223d07192b46c1ae6256eec9eb85da1c69171f2113e689e5d0ba0a8aab15'),
    'result.txt':(706,'6653a93eaf51a5b04fb3302120a473e03427d2f08a12cb0c1069ff8965816feb'),
}

FINISH_CLAIM='Scenariile ISA au fost calculate fără a presupune viteze de vânt. Consultă wind.csv; nu sunt măsurători și nu demonstrează fezabilitatea.'
def action(step=1,isa_id=None):
    if step==3:
        mh.check(mh.hexvalue(isa_id,32))
        args={'claim':FINISH_CLAIM};ids=[isa_id]
        return {'kind':'finish','args':args,'evidence':ids,'route':None,
                'reason':'Rezultatul determinist este disponibil',
                'fingerprint':mh.digest(dump({'kind':'finish','args':args,'evidence':ids}))}
    if step==2:
        args={'altitudes_m':[0,1000,2000],'wind_ms':None,'area_m2':None,'cp':None}
        return {'kind':'isa','args':args,'evidence':[],'route':None,
                'reason':'Replanificare după eroarea numerică observată',
                'fingerprint':mh.digest(dump({'kind':'isa','args':args,'evidence':[]}))}
    mh.check(step==1)
    args={'expression':'1/0','unit':'1'}
    return {'kind':'calculate','args':args,'evidence':[],'route':None,
            'reason':'Control negativ: împărțire la zero',
            'fingerprint':mh.digest(dump({'kind':'calculate','args':args,'evidence':[]}))}

def _execution_rows(db):
    cols=('id','mission','policy','fingerprint','binding','action','destination','calls','tokens','seconds','expiry',
          'operation_deadline','effect_binding','effect_identity','quota_receipt','transport_started','state',
          'cleanup','observed_calls','observed_tokens','result_binding')
    textcols={'id':32,'mission':32,'policy':64,'fingerprint':64,'binding':64,'action':16,'destination':8,'state':16,'result_binding':16384,
              'effect_binding':64,'effect_identity':64,'quota_receipt':1024}
    expressions=[("CASE WHEN typeof("+k+")='null' THEN NULL WHEN typeof("+k+")='text' AND length(CAST("+k+" AS BLOB))<="+str(textcols[k])+" THEN "+k+" ELSE -1 END") if k in textcols else ("CASE WHEN typeof("+k+")='null' THEN NULL WHEN typeof("+k+")='"+("real" if k in ("expiry","operation_deadline") else "integer")+"' THEN "+k+" ELSE 'INVALID' END") for k in cols]
    rows=tuple(db.execute('SELECT '+','.join(expressions)+' FROM executions ORDER BY id LIMIT 4'))
    return rows

def _phase(db,claim,expected,m,e,ex,rows,step,latest):
    import experience_journal as journal
    import experience_errors as errors
    from security_control import ExecutionRequest,result_record_digest,_validate_result_receipt
    mid=claim.mission_id; a=action(step,expected['evidence'][0]['id'] if step==3 else None); fp=a['fingerprint'];kind=a['kind'];off=4*(step-1)
    cols=('id','mission','policy','fingerprint','binding','action','destination','calls','tokens','seconds','expiry','operation_deadline','effect_binding','effect_identity','quota_receipt','transport_started','state','cleanup','observed_calls','observed_tokens','result_binding')
    mh.check(all(type(row[0]) is int and row[0]==i and row[1]==mid
                 and mh.positive_time(row[2]) and row[2]<=m['updated'] and
                 (i==1 or row[2]>=e[i-2][2]) and type(row[4]) is str
                 for i,row in enumerate(e,1)))
    d={'phase':'decision','step':step,'route':'local','started_event_seq':3+off}
    expected['used']={**expected['used'],'steps':step}
    visible={'remaining':{k:expected['limits'][k]-v for k,v in expected['used'].items()},
             'allowed_actions':['calculate','delegate','finish','inspect','isa','review','stop'],
             'evidence':[{'id':x['id'],'summary':x['summary'][:500],'paths':[f['path'] for f in x['files'][:5]]} for x in expected['evidence']],'older_evidence_ids':[],'recent_observations':([{'kind':'history','provenance':'UNCONFIRMED'}] if step>=2 else []),'reviews':[],'uncertain':[]}
    ctx=journal.context(expected,'decision',visible=visible)
    mh.check(e[2+off][3:] == ('decision_started',dump({'phase':'decision','step':step,'route':'local','context':ctx})))
    expected['inflight']=d
    if len(e)==3+off:
        mh.check(dump(m)==dump(expected) and not rows)
        return ()
    # Actual new action id is taken only from the appended bounded event.
    accepted=json.loads(e[3+off][4]);aid=accepted.get('id')
    mh.check(mh.hexvalue(aid,32) and e[3+off][3:]==('decision_accepted',dump(
        {'id':aid,'kind':kind,'fingerprint':fp,'journal':journal.terminal(d,'succeeded',metrics={})})))
    expected['used']={**expected['used'],'tool':min(step,2)}
    summary=journal.action_summary(a)
    mh.check(e[4+off][3:]==('action_started',dump({'id':aid,'step':step,'kind':kind,'route':summary['route'],
        'evidence':summary['evidence'],'director_usage':{},'action':summary,'context':journal.context(expected,'action',a)})))
    checkpoint={k:a[k] for k in ('kind','route','evidence','fingerprint')}
    f={'phase':'action','step':step,'id':aid,'action':checkpoint,'started_event_seq':5+off,'security_action_binding':mh.digest(dump(a))}
    expected['inflight']=f; expected['attempts'][fp]=['running']
    # Bound total text BEFORE SQLite values cross into Python; missing/oversize
    # maps to a sentinel that cannot satisfy the exact typed checks below.
    if len(e)==5+off and not rows:
        mh.check(dump(m)==dump(expected));return ()
    mh.check(len(rows)==1);r=dict(zip(cols,rows[0],strict=True))
    eid=r['id'];sec=r['seconds']
    mh.check(mh.hexvalue(eid,32) and type(sec) is int and 1<=sec<=5)
    req=ExecutionRequest.create(mid,kind,a,destination='',references=tuple(a['evidence']),data_class='LOCAL',calls=0,tokens=0,seconds=sec)
    mh.check(all(r[k]==v for k,v in {'mission':mid,'policy':POLICY.identity,'fingerprint':req.fingerprint,'binding':req.binding,
             'action':kind,'destination':'','calls':0,'tokens':0,'effect_binding':None,'effect_identity':None,
             'quota_receipt':None,'transport_started':0}.items()) and all(type(r[k]) is int for k in ('calls','tokens','transport_started'))
             and mh.positive_time(r['expiry']) and mh.positive_time(r['operation_deadline'])
             and r['expiry']<=ex.deadline and r['operation_deadline']<=ex.deadline)
    pending={'mission_id':mid,'execution_id':eid,'action_id':aid,'kind':kind,'binding':req.binding,
             'checkpoint_sha256':result_record_digest(checkpoint),'terminal_state':'started'}
    f.update(security_execution=eid,security_seconds=sec)
    if len(e)==5+off:
        mh.check(dump(m)==dump(expected) and r['state']=='started' and r['cleanup'] is None and r['observed_calls'] is None
                 and r['observed_tokens'] is None and r['result_binding']==_json(pending))
        return rows
    if step==2:
        receipt=json.loads(r['result_binding']);_validate_result_receipt(receipt)
        mh.check(r['state']=='succeeded' and all(type(r[k]) is int for k in ('cleanup','observed_calls','observed_tokens'))
                 and (r['cleanup'],r['observed_calls'],r['observed_tokens'])==(1,0,0)
                 and r['result_binding']==_json(receipt)
                 and all(receipt[k]==v for k,v in {**pending,'terminal_state':'succeeded'}.items())
                 and receipt['role']=='evidence')
        files=receipt['files'];prefix='steps/'+aid+'/'
        mh.check([x['path'] for x in files]==[prefix+n for n in ('action.json','parameters.json','result.txt','wind.csv')])
        mh.check(files[0]['sha256']==mh.digest(dump(summary)) and files[0]['size']==len(dump(summary).encode())
                 and all((x['size'],x['sha256'])==ISA_FILES[x['path'][len(prefix):]] for x in files[1:]))
        mh.check(type(m['evidence']) is list and len(m['evidence'])==1)
        text=m['evidence'][0]['summary']
        mh.check(type(text) is str and 0<len(text)<=1400 and len(text.encode())==files[2]['size']
                 and mh.digest(text)==files[2]['sha256'])
        import evidence_integrity as integrity
        meta=integrity.build_evidence('isa',aid,[],[],[],'sha256:'+files[2]['sha256'])
        public=[{'path':x['path'],'bytes':x['size'],'sha256':x['sha256']} for x in files]
        rec={'id':aid,'execution_id':eid,'kind':'isa','route':None,'evidence':[],
             'summary':text,'files':public,'usage':{},'evidence_metadata':meta}
        mh.check(receipt['record_sha256']==result_record_digest(rec))
        expected['inflight']=None;expected['attempts'][fp]=['success'];expected['evidence']=[rec]
        expected['observations'].append({'step':2,'kind':'action_success','message':'isa '+aid})
        mh.check((not latest or dump(m)==dump(expected)) and e[9][3:]==('action_finished',dump({'id':aid,'kind':'isa','status':'running',
            'usage':{},'review_verdict':None,'evidence_metadata':meta,
            'journal':journal.terminal(f,'succeeded',metrics={},files=public,evidence_id=aid)})))
        return rows
    if step==3:
        receipt=json.loads(r['result_binding']);_validate_result_receipt(receipt)
        mh.check(r['state']=='succeeded' and all(type(r[k]) is int for k in ('cleanup','observed_calls','observed_tokens'))
                 and (r['cleanup'],r['observed_calls'],r['observed_tokens'])==(1,0,0)
                 and r['result_binding']==_json(receipt)
                 and all(receipt[k]==v for k,v in {**pending,'terminal_state':'succeeded'}.items())
                 and receipt['role']=='report')
        files=receipt['files'];prefix='steps/'+aid+'/'
        mh.check([x['path'] for x in files]==[prefix+'action.json',prefix+'report.md']
                 and files[0]['sha256']==mh.digest(dump(summary)) and files[0]['size']==len(dump(summary).encode())
                 and 0<files[1]['size']<=65536)
        public=[{'path':x['path'],'bytes':x['size'],'sha256':x['sha256']} for x in files]
        report={**public[1],'id':aid,'execution_id':eid,'files':public,
                'evidence':a['evidence'],'review_id':None,'claim':FINISH_CLAIM}
        mh.check(receipt['record_sha256']==result_record_digest(report))
        reason='Raport salvat; validare științifică separată'
        expected['inflight']=None;expected['attempts'][fp]=['success']
        expected.update(report=report,status='completed_unreviewed',reason=reason,pause_requested=False)
        mh.check(dump(m)==dump(expected)
                 and e[13][3:]==('action_finished',dump({'id':aid,'kind':'finish','status':'completed_unreviewed',
                     'usage':{},'review_verdict':None,'evidence_metadata':None,
                     'journal':journal.terminal(f,'succeeded',metrics={},files=public)}))
                 and e[14][3:]==('completed_unreviewed',dump({'reason':reason})))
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
    mh.check((not latest or dump(m)==dump(expected)) and e[5][3:]==('action_failed',dump({'id':aid,'kind':'calculate','reason':reason,
        'diagnostic_files':1,'journal':journal.terminal(f,'failed',errors=errors.records(cause),files=rows_public)})))
    return rows

PHASES=('demo_decision','demo_action','demo_dispatch','demo_failed')

def phase(s):
    if not s[6]:return None
    n=len(s[3])
    return {2:'claimed',3:'decision',6:'failed',7:'decision2',10:'isa_done',11:'decision3',15:'complete'}.get(n) or {5:('dispatched' if len(s[7])==1 else 'action'),9:('dispatched2' if len(s[7])==2 else 'action2'),13:('dispatched3' if len(s[7])==3 else 'action3')}[n]

def transition(db,pin,component,before,after):
    if component in (*PHASES,'demo_close'):
        expected={'demo_decision':('claimed','decision'),'demo_action':('decision','action'),
                  'demo_dispatch':('action','dispatched'),'demo_failed':('dispatched','failed')}
        second={'demo_decision':('failed','decision2'),'demo_action':('decision2','action2'),
                'demo_dispatch':('action2','dispatched2'),'demo_failed':('dispatched2','isa_done')}
        third={'demo_decision':('isa_done','decision3'),'demo_action':('decision3','action3'),
               'demo_dispatch':('action3','dispatched3'),'demo_close':('dispatched3','complete')}
        mh.check((phase(before),phase(after)) in (expected.get(component),second.get(component),third.get(component)) and before[0:2]==after[0:2]
                 and before[4]==after[4] and before[6]==after[6]
                 and after[3][:len(before[3])]==before[3])
        oldrows=before[7] if len(before)>7 else ()
        newrows=after[7] if len(after)>7 else ()
        if phase(before) in ('failed','decision2','action2','dispatched2'):
            mh.check(oldrows[0]==newrows[0])
        if phase(before) in ('isa_done','decision3','action3','dispatched3'):
            mh.check(oldrows[:2]==newrows[:2])
        if component in ('demo_failed','demo_close'):
            # Only terminal state/observations and result binding may change.
            old,new=oldrows[-1],newrows[-1]
            mh.check(all(old[i]==new[i] for i in range(len(old)) if i not in (16,17,18,19,20)))
        elif component!='demo_dispatch':mh.check(oldrows==newrows)
        else:mh.check(newrows[:-1]==oldrows and len(newrows)==len(oldrows)+1)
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
