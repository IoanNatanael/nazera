"""Exact selected PUBLIC Gemini prewire and separately approved synthetic single turn."""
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
PHASES=('gemini_decision','gemini_dispatch','gemini_effect','gemini_quota','gemini_transport','gemini_action','gemini_tool_dispatch','gemini_close')
RECEIPT_PREFIX='selected_scope_v1:'
USAGE={'requests':1,'finishReason':'STOP','modelVersion':'gemini-4-hydrogen','promptTokenCount':190,'candidatesTokenCount':42,'totalTokenCount':232}
RAW_ACTION={'kind':'calculate','reason':'Synthetic bounded arithmetic','args':{'expression':'2+2','unit':'1'},'evidence':[]}
REASON='Synthetic single-turn cutoff'

def action():
    return {**RAW_ACTION,'route':None,'fingerprint':mh.digest(dump({'kind':'calculate','args':RAW_ACTION['args'],'evidence':[]}))}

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

def calculation_text():
    return json.dumps({'expression':'2+2','value':4.0,'unit_label':'1',
           'limitation':'Numeric inputs and unit label supplied by agent; dimensional validity not checked.'},ensure_ascii=False)

def phase(s):
    if not s[6]:return None
    n=len(s[3]);rows=s[7] if len(s)>7 else ()
    if n==2:return 'claimed'
    if n==3:
        if not rows:return 'decision'
        r=rows[0]
        return 'transport' if r[15]==1 else 'quota_bound' if r[14] is not None else 'effect' if r[12] is not None else 'director'
    if n==5:return 'tool' if len(rows)==2 else 'action'
    if n==7:return 'closed'
    mh.check(False)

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
      FROM main.agent_events ORDER BY seq LIMIT 8"""))
    mh.check(len(c)==len(m)==len(r)==1 and len(e) in (2,3,5,7)
             and s==(('agent_events',len(e)),) and j==((1,pin._handoff_source,'1.0'),))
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
    mh.check(grant==((claim.mission_id,POLICY.identity,int(len(e)==7),_json(['calculate','director']),
                   _json([GEMINI_TURN_ROUTE]),'["PUBLIC"]',2,1,32768,600,'[]'),)
             and db.execute('SELECT deadline FROM grants LIMIT 2').fetchall()==[(xclaim.deadline,)]
             and tuple(_bounded_rows(db,'execution_activity',(('singleton',None),('owner',32),('kind',16)),'singleton',1))==(() if len(e)==7 else ((1,claim.mission_id,'autonomous'),))
             and db.execute('SELECT 1 FROM missions LIMIT 1').fetchone() is None)
    if len(e)==2:
        mh.check(m[0][1]==dump(expected) and db.execute('SELECT 1 FROM executions LIMIT 1').fetchone() is None)
        return j,c,m,e,r,s,x
    rows=_phases(db,claim,expected,payload,e,xclaim)
    return j,c,m,e,r,s,x,rows

def _phases(db,claim,m,payload,e,xclaim):
    import experience_journal as journal
    from security_control import ExecutionRequest,result_record_digest,_validate_result_receipt
    import evidence_integrity as integrity
    mid=claim.mission_id
    mh.check(all(type(row[0]) is int and row[0]==i and row[1]==mid and mh.positive_time(row[2])
                 and row[2]<=payload['updated'] and (i==1 or row[2]>=e[i-2][2]) for i,row in enumerate(e,1)))
    m['used']={**m['used'],'steps':1,'cloud':1}
    d={'phase':'decision','step':1,'route':GEMINI_TURN_ROUTE,'started_event_seq':3}
    inv=settings()
    mh.check(e[2][3:]==('decision_started',dump({'phase':'decision','step':1,'route':journal.public_route(GEMINI_TURN_ROUTE),
             'context':journal.context(m,'decision',visible=view(m),settings=inv)})))
    m['inflight']=d
    allrows=_execution_rows(db)
    mh.check(len(allrows)<=2)
    if not allrows:
        mh.check(len(e)==3 and dump(m)==dump(payload));return ()
    cols=('id','mission','policy','fingerprint','binding','action','destination','calls','tokens','seconds','expiry',
          'operation_deadline','effect_binding','effect_identity','quota_receipt','transport_started','state',
          'cleanup','observed_calls','observed_tokens','result_binding')
    rr=[dict(zip(cols,row,strict=True)) for row in allrows]
    directors=[r for r in rr if r['action']=='director'];tools=[r for r in rr if r['action']=='calculate']
    mh.check(len(directors)==1 and len(tools)==len(rr)-1)
    r=directors[0];sec=r['seconds'];pr=prompt(m)
    mh.check(type(sec) is int and 1<=sec<=180)
    req=ExecutionRequest.create(mid,'director',{'prompt':pr,'structured':True},destination=GEMINI_TURN_ROUTE,
        data_class='PUBLIC',calls=1,tokens=32768,seconds=sec)
    _request_row(r,req,xclaim)
    mh.check(r['result_binding'] is None and type(r['transport_started']) is int
             and r['transport_started'] in (0,1))
    effect={'prompt_sha256':mh.digest(pr),'settings':settings(sec)}
    import hashlib
    ef=hashlib.sha256(_json(effect).encode('ascii')).hexdigest()
    ei=hashlib.sha256(_json({'prompt_sha256':mh.digest(pr)}).encode('ascii')).hexdigest()
    mh.check((r['effect_binding'],r['effect_identity']) in ((None,None),(ef,ei))
             and (r['transport_started']==0 or r['effect_binding']==ef))
    receipt=r['quota_receipt']
    mh.check(receipt is None or (r['effect_binding']==ef and type(receipt) is str
             and receipt.startswith(RECEIPT_PREFIX) and mh.hexvalue(receipt[len(RECEIPT_PREFIX):],64)))
    mh.check(r['transport_started']==0 or receipt is not None)
    d.update(security_execution=r['id'],security_seconds=sec)
    first=allrows[rr.index(r)]
    if len(e)==3:
        mh.check(not tools and r['state']=='started' and all(r[k] is None for k in ('cleanup','observed_calls','observed_tokens'))
                 and dump(m)==dump(payload));return (first,)
    mh.check(r['transport_started']==1 and r['state']=='succeeded' and
        (r['cleanup'],r['observed_calls'],r['observed_tokens'])==(1,1,232))
    a=action();aid=json.loads(e[3][4]).get('id');mh.check(mh.hexvalue(aid,32))
    mh.check(e[3][3:]==('decision_accepted',dump({'id':aid,'kind':'calculate','fingerprint':a['fingerprint'],
                'journal':journal.terminal(d,'succeeded',metrics=USAGE)})))
    m['used']={**m['used'],'tool':1};summary=journal.action_summary(a)
    mh.check(e[4][3:]==('action_started',dump({'id':aid,'step':1,'kind':'calculate','route':summary['route'],
                'evidence':summary['evidence'],'director_usage':journal.usage(USAGE),'action':summary,
                'context':journal.context(m,'action',a)})))
    chk={k:a[k] for k in ('kind','route','evidence','fingerprint')}
    f={'phase':'action','step':1,'id':aid,'action':chk,'started_event_seq':5,'security_action_binding':mh.digest(dump(a))}
    m['inflight']=f;m['attempts']={a['fingerprint']:['running']}
    if not tools:
        mh.check(len(e)==5 and dump(m)==dump(payload));return (first,)
    t=tools[0];sec=t['seconds'];mh.check(type(sec) is int and 1<=sec<=5)
    req=ExecutionRequest.create(mid,'calculate',a,destination='',references=(),data_class='LOCAL',calls=0,tokens=0,seconds=sec)
    _request_row(t,req,xclaim)
    mh.check(t['effect_binding'] is None and t['effect_identity'] is None and t['quota_receipt'] is None and t['transport_started']==0)
    f.update(security_execution=t['id'],security_seconds=sec)
    pending={'mission_id':mid,'execution_id':t['id'],'action_id':aid,'kind':'calculate','binding':req.binding,
             'checkpoint_sha256':result_record_digest(chk),'terminal_state':'started'}
    second=allrows[rr.index(t)]
    if len(e)==5:
        mh.check(t['state']=='started' and all(t[k] is None for k in ('cleanup','observed_calls','observed_tokens'))
                 and t['result_binding']==_json(pending) and dump(m)==dump(payload));return first,second
    rec=json.loads(t['result_binding']);_validate_result_receipt(rec)
    mh.check(t['state']=='succeeded' and (t['cleanup'],t['observed_calls'],t['observed_tokens'])==(1,0,0)
             and t['result_binding']==_json(rec) and all(rec[k]==v for k,v in {**pending,'terminal_state':'succeeded'}.items())
             and rec['role']=='evidence')
    files=rec['files'];prefix='steps/'+aid+'/'
    text=calculation_text()
    mh.check([x['path'] for x in files]==[prefix+'action.json',prefix+'result.txt']
         and files[0]['sha256']==mh.digest(dump(summary)) and files[0]['size']==len(dump(summary).encode())
         and files[1]['sha256']==mh.digest(text) and files[1]['size']==len(text.encode()))
    meta=integrity.build_evidence('calculate',aid,[],[],[],'sha256:'+files[1]['sha256'],local_model='')
    from evidence_integrity import export_evidence
    meta=export_evidence({'id':aid,'evidence':[],'evidence_metadata':meta})
    public=[{'path':x['path'],'bytes':x['size'],'sha256':x['sha256']} for x in files]
    item={'id':aid,'execution_id':t['id'],'kind':'calculate','route':None,'evidence':[],'summary':text,
          'files':public,'usage':{},'evidence_metadata':meta}
    mh.check(rec['record_sha256']==result_record_digest(item))
    m['inflight']=None;m['attempts'][a['fingerprint']]=['success'];m['evidence']=[item]
    m['observations']=[{'step':1,'kind':'action_success','message':'calculate '+aid}]
    mh.check(e[5][3:]==('action_finished',dump({'id':aid,'kind':'calculate','status':'running','usage':{},
           'review_verdict':None,'evidence_metadata':meta,'journal':journal.terminal(f,'succeeded',metrics={},files=public,
               evidence_id=aid,result_summary=journal.result_summary('calculate',{'summary':text}))})))
    m.update(status='paused',reason=REASON,pause_requested=False)
    mh.check(e[6][3:]==('paused',dump({'reason':REASON})) and dump(m)==dump(payload))
    return first,second

def _request_row(r,req,xclaim):
    mh.check(mh.hexvalue(r['id'],32) and all(r[k]==v for k,v in {
       'mission':req.mission_id,'policy':POLICY.identity,'fingerprint':req.fingerprint,'binding':req.binding,
       'action':req.action,'destination':req.destination,'calls':req.calls,'tokens':req.tokens,'seconds':req.seconds}.items())
       and all(type(r[k]) is int for k in ('calls','tokens','seconds','transport_started'))
       and mh.positive_time(r['expiry']) and mh.positive_time(r['operation_deadline'])
       and r['expiry']<=xclaim.deadline and r['operation_deadline']<=xclaim.deadline)

def transition(db,pin,component,before,after):
    if component in PHASES:
        pairs=dict(zip(PHASES,(('claimed','decision'),('decision','director'),('director','effect'),
                   ('effect','quota_bound'),('quota_bound','transport'),('transport','action'),('action','tool'),('tool','closed'))))
        mh.check((phase(before),phase(after))==pairs[component] and before[:2]==after[:2]
             and before[4]==after[4] and before[6]==after[6] and after[3][:len(before[3])]==before[3])
        old=before[7] if len(before)>7 else ();new=after[7] if len(after)>7 else ()
        if component in ('gemini_effect','gemini_quota','gemini_transport','gemini_action','gemini_close'):
            allowed={'gemini_effect':(12,13),'gemini_quota':(14,),'gemini_transport':(15,), 'gemini_action':(16,17,18,19),
                     'gemini_close':(16,17,18,19,20)}[component]
            mh.check(len(old)==len(new) and old[:-1]==new[:-1] and
                     all(a==b for i,(a,b) in enumerate(zip(old[-1],new[-1])) if i not in allowed))
        elif component in ('gemini_dispatch','gemini_tool_dispatch'):
            mh.check(new[:-1]==old and len(new)==len(old)+1)
        else:mh.check(old==new)
        if component in ('gemini_effect','gemini_quota','gemini_transport'):mh.check(before[2:6]==after[2:6])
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

