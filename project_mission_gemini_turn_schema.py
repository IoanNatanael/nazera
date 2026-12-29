"""Exact selected Gemini claim and prewire phases. No transport or tool lane."""
import json
import project_mission_handoff_schema as mh
import project_mission_execution_schema as ex
from autonomous_ready import GEMINI_TURN_POLICY, GEMINI_TURN_ROUTE, gemini_turn_checkpoint, dump
from security_control import POLICY, _json

POLICY_NAME=GEMINI_TURN_POLICY
DOMAIN=b'NAZERA/project-mission-gemini-turn/1\n'
FULL=ex.FULL
DDL=ex.DDL
bootstrap_check=ex.bootstrap_check
frame=ex.frame
PHASES=('gemini_decision','gemini_dispatch','gemini_effect','gemini_quota')
RECEIPT_PREFIX='selected_scope_v1:'

def settings(seconds=180):
    return {'temperature':.2,'max_output_tokens':4096,'timeout_seconds':min(180,seconds)}

def view(m):
    mh.check(not any(m[k] for k in ('evidence','reviews','observations','uncertain')) and m['routes']==[GEMINI_TURN_ROUTE])
    return {'remaining':{k:m['limits'][k]-v for k,v in m['used'].items()},'require_review':False,
        'allowed_actions':['calculate'],'cloud_routes_sample':m['routes'],'cloud_route_count':1,
        'evidence':[],'older_evidence_ids':[],'reviews':[],'recent_observations':[],'uncertain':[]}

def prompt(m):
    return ('NAZENT: synthetic PUBLIC arithmetic only. Return JSON kind, reason, args, evidence. '
            'Only calculate expression and unit; no other action or evidence. '
            'Objective: '+m['goal']+'\nState: '+dump(view(m)))

def phase(s):
    if not s[6]:return None
    if len(s[3])==2:return 'claimed'
    rows=s[7] if len(s)>7 else ()
    if not rows:return 'decision'
    r=rows[0]
    return 'quota_bound' if r[14] is not None else 'effect' if r[12] is not None else 'director'


def state(db,pin):
    mh.check(pin.metadata_policy==POLICY_NAME)
    ex.control(db)
    x=ex.claims(db)
    if not x:return (*mh.state(db,pin),())
    mh.check(len(x)==1)
    j,c,m,_,r,s=mh.rows(db)
    e=tuple(db.execute("""SELECT CASE WHEN typeof(seq)='integer' THEN seq END,
      CASE WHEN typeof(mission)='text' AND length(CAST(mission AS BLOB))=32 THEN mission END,
      CASE WHEN typeof(created)='real' THEN created END,
      CASE WHEN typeof(kind)='text' AND length(CAST(kind AS BLOB))<=32 THEN kind END,
      CASE WHEN typeof(payload)='text' AND length(CAST(payload AS BLOB))<=8192 THEN payload END
      FROM main.agent_events ORDER BY seq LIMIT 4"""))
    mh.check(len(c)==len(m)==len(r)==1 and len(e) in (2,3) and s==(('agent_events',len(e)),) and j==((1,pin._handoff_source,'1.0'),))
    claim=mh.Claim(*c[0]); a=mh.Association(*r[0]); xclaim=ex.ExecutionClaim(*x[0])
    mh.selected(db,claim,pin,current=True)
    mh.check(xclaim.mission_id==claim.mission_id==m[0][0]
             and mh.hexvalue(xclaim.execution_consent_id,32) and xclaim.execution_consent_id not in
             (claim.approval_id,claim.mission_id,pin._handoff_source)
             and xclaim.preparation_claim_sha256==mh.digest(mh.canonical(claim.row()))
             and xclaim.ready_checkpoint_sha256==a.checkpoint_sha256
             and mh.hexvalue(xclaim.execution_consent_sha256,64) and mh.positive_time(xclaim.deadline))
    payload=json.loads(m[0][1])
    original=gemini_turn_checkpoint(claim.mission_id,payload['created'])
    mh.association(claim,dump(original),e[0],a,pin=pin)
    expected={**original,'status':'running','security_granted':True,'deadline':xclaim.deadline,
              'updated':payload['updated']}
    mh.check(mh.positive_time(payload['updated']) and mh.positive_time(e[1][2])
             and original['created']<=e[0][2]<=e[1][2]<=payload['updated']<xclaim.deadline
             and xclaim.deadline<=payload['updated']+600
             and e[1]==(2,claim.mission_id,e[1][2],'started',dump({'acknowledged_interruption':False})))
    from security_state import _bounded_rows
    grant=tuple(_bounded_rows(db,'grants',(('mission',32),('policy',128),('revoked',None),
        ('capabilities',1024),('routes',1024),('cloud_data',1024),('actions',None),('calls',None),
        ('tokens',None),('seconds',None),('crossref_approvals',1024)),'mission',1))
    mh.check(grant==((claim.mission_id,POLICY.identity,0,_json(['calculate','director']),
                   _json([GEMINI_TURN_ROUTE]),'["PUBLIC"]',2,1,32768,600,'[]'),)
             and db.execute('SELECT deadline FROM grants LIMIT 2').fetchall()==[(xclaim.deadline,)]
             and tuple(_bounded_rows(db,'execution_activity',(('singleton',None),('owner',32),('kind',16)),'singleton',1))==((1,claim.mission_id,'autonomous'),)
             and db.execute('SELECT 1 FROM missions LIMIT 1').fetchone() is None)
    if len(e)==2:
        mh.check(m[0][1]==dump(expected) and db.execute('SELECT 1 FROM executions LIMIT 1').fetchone() is None)
        return j,c,m,e,r,s,x
    rows=_prewire(db,claim,expected,payload,e,xclaim)
    return j,c,m,e,r,s,x,rows

def _prewire(db,claim,m,payload,e,xclaim):
    import experience_journal as journal
    from security_control import ExecutionRequest
    import hashlib
    mid=claim.mission_id
    mh.check(all(type(row[0]) is int and row[0]==i and row[1]==mid and mh.positive_time(row[2])
             and row[2]<=payload['updated'] and (i==1 or row[2]>=e[i-2][2]) for i,row in enumerate(e,1)))
    m['used']={**m['used'],'steps':1,'cloud':1}
    f={'phase':'decision','step':1,'route':GEMINI_TURN_ROUTE,'started_event_seq':3}
    mh.check(e[2][3:]==('decision_started',dump({'phase':'decision','step':1,'route':journal.public_route(GEMINI_TURN_ROUTE),
                  'context':journal.context(m,'decision',visible=view(m),settings=settings())})))
    m['inflight']=f
    rows=_execution_rows(db)
    if not rows:
        mh.check(dump(m)==dump(payload));return ()
    mh.check(len(rows)==1)
    cols=('id','mission','policy','fingerprint','binding','action','destination','calls','tokens','seconds','expiry',
          'operation_deadline','effect_binding','effect_identity','quota_receipt','transport_started','state',
          'cleanup','observed_calls','observed_tokens','result_binding')
    r=dict(zip(cols,rows[0],strict=True));sec=r['seconds'];pr=prompt(m)
    mh.check(type(sec) is int and 1<=sec<=180 and mh.hexvalue(r['id'],32))
    req=ExecutionRequest.create(mid,'director',{'prompt':pr,'structured':True},destination=GEMINI_TURN_ROUTE,
        data_class='PUBLIC',calls=1,tokens=32768,seconds=sec)
    mh.check(all(r[k]==v for k,v in {'mission':mid,'policy':POLICY.identity,'fingerprint':req.fingerprint,
      'binding':req.binding,'action':'director','destination':GEMINI_TURN_ROUTE,'calls':1,'tokens':32768,
      'transport_started':0,'state':'started','cleanup':None,'observed_calls':None,'observed_tokens':None,'result_binding':None}.items())
      and all(type(r[k]) is int for k in ('calls','tokens','transport_started'))
      and mh.positive_time(r['expiry']) and mh.positive_time(r['operation_deadline'])
      and r['expiry']<=xclaim.deadline and r['operation_deadline']<=xclaim.deadline)
    effect={'prompt_sha256':mh.digest(pr),'settings':settings(sec)}
    ef=hashlib.sha256(_json(effect).encode('ascii')).hexdigest()
    ei=hashlib.sha256(_json({'prompt_sha256':mh.digest(pr)}).encode('ascii')).hexdigest()
    mh.check((r['effect_binding'],r['effect_identity']) in ((None,None),(ef,ei)))
    receipt=r['quota_receipt']
    mh.check(receipt is None or (r['effect_binding']==ef and type(receipt) is str
             and receipt.startswith(RECEIPT_PREFIX) and mh.hexvalue(receipt[len(RECEIPT_PREFIX):],64)))
    f.update(security_execution=r['id'],security_seconds=sec)
    mh.check(dump(m)==dump(payload))
    return rows

def transition(db,pin,component,before,after):
    if component in PHASES:
        pairs=dict(zip(PHASES,(('claimed','decision'),('decision','director'),('director','effect'),('effect','quota_bound'))))
        mh.check((phase(before),phase(after))==pairs[component] and before[:2]==after[:2] and before[4]==after[4]
                 and before[6]==after[6] and after[3][:len(before[3])]==before[3])
        old=before[7] if len(before)>7 else ();new=after[7] if len(after)>7 else ()
        if component in ('gemini_effect','gemini_quota'):
            allowed=(12,13) if component=='gemini_effect' else (14,)
            mh.check(before[2:6]==after[2:6] and len(old)==len(new)==1 and
                     all(a==b for i,(a,b) in enumerate(zip(old[0],new[0])) if i not in allowed))
        elif component=='gemini_dispatch':mh.check(not old and len(new)==1)
        else:mh.check(old==new)
        return
    mh.check(not before[6])
    if component=='gemini_claim':
        mh.check(len(before[1])==len(before[2])==len(before[3])==len(before[4])==1
                 and after[:2]==before[:2] and after[3][:1]==before[3]
                 and after[4]==before[4] and len(after[6])==1)
    else:
        mh.check(not after[6])
        mh.transition(db,pin,component,before[:6],after[:6])

def _execution_rows(db):
    cols=('id','mission','policy','fingerprint','binding','action','destination','calls','tokens','seconds','expiry',
          'operation_deadline','effect_binding','effect_identity','quota_receipt','transport_started','state',
          'cleanup','observed_calls','observed_tokens','result_binding')
    textcols={'id':32,'mission':32,'policy':64,'fingerprint':64,'binding':64,'action':16,'destination':64,'state':16,'result_binding':16384,
              'effect_binding':64,'effect_identity':64,'quota_receipt':256}
    expressions=[("CASE WHEN typeof("+k+")='null' THEN NULL WHEN typeof("+k+")='text' AND length(CAST("+k+" AS BLOB))<="+str(textcols[k])+" THEN "+k+" ELSE -1 END") if k in textcols else ("CASE WHEN typeof("+k+")='null' THEN NULL WHEN typeof("+k+")='"+("real" if k in ("expiry","operation_deadline") else "integer")+"' THEN "+k+" ELSE 'INVALID' END") for k in cols]
    rows=tuple(db.execute('SELECT '+','.join(expressions)+' FROM executions ORDER BY id LIMIT 2'))
    return rows

