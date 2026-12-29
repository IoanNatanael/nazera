"""Exact claim-only RESEARCH metadata domain. No phases or dispatch."""
import json, hashlib, os, stat
from pathlib import Path
import project_mission_handoff_schema as mh
import project_mission_execution_schema as ex
from autonomous_ready import research_checkpoint,dump
from research_execution_policy import POLICY_NAME,IDENTITY
from security_control import _json
DOMAIN=b'NAZERA/project-mission-research-delivery/1\n'
FULL=ex.FULL
DDL=ex.DDL
INPUT_PINS=(('docs/examples/nz479-research-demo/fixture-response.json',599,'3eade0e0637a899de7aed0cffbcff14488c7570b6c3f4e2264de30383076bf8b'),('docs/examples/nz479-research-demo/verification.json',4323,'5cc8186e4d147b26b72e955275974bb4ab710977a503593377af1611a0ffce1f'))

PHASES=('research_decision','research_action','research_dispatch','research_close')
RAW_ACTION={'kind':'research_publish_v1','reason':'Fixed offline bibliography recipe','args':{'recipe':'RESEARCH_BIBLIOGRAPHY_V1'},'evidence':[]}
REASON='Research fixture bibliography verified; scientific validation unconfirmed'

def action():
    return {**RAW_ACTION,'route':None,'fingerprint':mh.digest(dump({'kind':RAW_ACTION['kind'],'args':RAW_ACTION['args'],'evidence':[]}))}

def view(m):
    mh.check(not any(m[k] for k in ('evidence','reviews','observations','uncertain')) and m['routes']==[])
    return {'remaining':{k:m['limits'][k]-v for k,v in m['used'].items()},'require_review':False,
        'allowed_actions':['research_publish_v1'],'cloud_routes_sample':[],'cloud_route_count':0,
        'evidence':[],'older_evidence_ids':[],'reviews':[],'recent_observations':[],'uncertain':[]}

def phase(s):
    if not s[6]:return None
    n=len(s[3])
    if n==2:return 'claimed'
    if n==3:return 'decision'
    if n==5:return 'tool' if s[7] else 'action'
    if n==7:return 'closed'
    mh.check(False)

def check_inputs():
    root=Path(__file__).resolve().parent
    for name,length,sha in INPUT_PINS:
        p=root/name
        before=p.lstat()
        mh.check(p.resolve(strict=True)==p and stat.S_ISREG(before.st_mode) and before.st_nlink==1 and before.st_size==length)
        with p.open('rb') as f:
            seen=os.fstat(f.fileno());raw=f.read(length+1);after=os.fstat(f.fileno())
        final=p.lstat()
        identity=lambda s:(s.st_dev,s.st_ino,s.st_uid,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
        mh.check(identity(before)==identity(seen)==identity(after)==identity(final) and len(raw)==length and hashlib.sha256(raw).hexdigest()==sha)

def bootstrap_check(db):
    from security_state import _research_catalog
    _research_catalog(db)

def state(db,pin):
    mh.check(pin.metadata_policy==POLICY_NAME)
    mh.check(db.execute('SELECT singleton,policy,stopped FROM control LIMIT 2').fetchall()==[(1,IDENTITY,0)])
    x=ex.claims(db)
    if not x:return (*mh.state(db,pin),())
    mh.check(len(x)==1)
    j,c,m,_,r,s=mh.rows(db)
    e=tuple(db.execute('''SELECT CASE WHEN typeof(seq)='integer' THEN seq END,
      CASE WHEN typeof(mission)='text' AND length(CAST(mission AS BLOB))=32 THEN mission END,
      CASE WHEN typeof(created)='real' THEN created END,
      CASE WHEN typeof(kind)='text' AND length(CAST(kind AS BLOB))<=32 THEN kind END,
      CASE WHEN typeof(payload)='text' AND length(CAST(payload AS BLOB))<=8192 THEN payload END
      FROM main.agent_events ORDER BY seq LIMIT 8'''))
    # mh.rows bounds its historical reader to two event rows.
    mh.check(len(c)==len(m)==len(r)==1 and len(e) in (2,3,5,7) and s==(('agent_events',len(e)),)
             and j==((1,pin._handoff_source,'1.0'),))
    claim=mh.Claim(*c[0]);a=mh.Association(*r[0]);xc=ex.ExecutionClaim(*x[0])
    mh.selected(db,claim,pin,current=True)
    mh.check(xc.mission_id==claim.mission_id==m[0][0]
        and mh.hexvalue(xc.execution_consent_id,32) and xc.execution_consent_id not in
        (claim.approval_id,claim.mission_id,pin._handoff_source)
        and xc.preparation_claim_sha256==mh.digest(mh.canonical(claim.row()))
        and xc.ready_checkpoint_sha256==a.checkpoint_sha256
        and mh.hexvalue(xc.execution_consent_sha256,64) and mh.positive_time(xc.deadline))
    payload=json.loads(m[0][1]);original=research_checkpoint(claim.mission_id,payload['created'])
    mh.association(claim,dump(original),e[0],a,pin=pin)
    expected={**original,'status':'running','security_granted':True,'deadline':xc.deadline,'updated':payload['updated']}
    mh.check(mh.positive_time(payload['updated']) and mh.positive_time(e[1][2])
             and original['created']<=e[0][2]<=e[1][2]<=payload['updated']<xc.deadline<=payload['updated']+180
             and e[1]==(2,claim.mission_id,e[1][2],'started',dump({'acknowledged_interruption':False})))
    from security_state import _bounded_rows
    grant=tuple(_bounded_rows(db,'grants',(('mission',32),('policy',128),('revoked',None),
        ('capabilities',1024),('routes',1024),('cloud_data',1024),('actions',None),('calls',None),
        ('tokens',None),('seconds',None),('crossref_approvals',1024)),'mission',1))
    mh.check(grant==((claim.mission_id,IDENTITY,int(len(e)==7),_json(['research_publish_v1']),'[]','[]',1,0,0,180,'[]'),)
             and db.execute('SELECT deadline FROM grants LIMIT 2').fetchall()==[(xc.deadline,)]
             and db.execute('SELECT singleton,owner,kind FROM execution_activity LIMIT 2').fetchall()==([] if len(e)==7 else [(1,claim.mission_id,'autonomous')])
             and db.execute('SELECT 1 FROM missions LIMIT 1').fetchone() is None)
    if len(e)==2:
        mh.check(m[0][1]==dump(expected) and db.execute('SELECT 1 FROM executions LIMIT 1').fetchone() is None)
        return j,c,m,e,r,s,x
    mh.check(getattr(pin,'_research_run_claim_digest',None)==xc.execution_consent_sha256)
    rows=_phases(db,claim,expected,payload,e,xc)
    return j,c,m,e,r,s,x,rows

def _phases(db,claim,m,payload,e,xc):
    import experience_journal as journal
    import research_delivery_fixture as recipe
    from security_control import ExecutionRequest,result_record_digest,_validate_result_receipt
    mid=claim.mission_id
    mh.check(all(type(row[0]) is int and row[0]==i and row[1]==mid and mh.positive_time(row[2])
             and row[2]<=payload['updated'] and (i==1 or row[2]>=e[i-2][2]) for i,row in enumerate(e,1)))
    m['used']={**m['used'],'steps':1}
    d={'phase':'decision','step':1,'route':'local','started_event_seq':3}
    mh.check(e[2][3:]==('decision_started',dump({'phase':'decision','step':1,'route':'local',
             'context':journal.context(m,'decision',visible=view(m))})))
    m['inflight']=d
    rows=_execution_rows(db)
    if len(e)==3:
        mh.check(not rows and dump(m)==dump(payload));return ()
    a=action();aid=json.loads(e[3][4]).get('id');mh.check(mh.hexvalue(aid,32))
    mh.check(e[3][3:]==('decision_accepted',dump({'id':aid,'kind':a['kind'],'fingerprint':a['fingerprint'],
                 'journal':journal.terminal(d,'succeeded',metrics={})})))
    m['used']={**m['used'],'tool':1};summary=journal.action_summary(a)
    mh.check(e[4][3:]==('action_started',dump({'id':aid,'step':1,'kind':a['kind'],'route':summary['route'],
                'evidence':summary['evidence'],'director_usage':journal.usage({}),'action':summary,
                'context':journal.context(m,'action',a)})))
    chk={k:a[k] for k in ('kind','route','evidence','fingerprint')}
    f={'phase':'action','step':1,'id':aid,'action':chk,'started_event_seq':5,'security_action_binding':mh.digest(dump(a))}
    m['inflight']=f;m['attempts']={a['fingerprint']:['running']}
    if not rows:
        mh.check(len(e)==5 and dump(m)==dump(payload));return ()
    mh.check(len(rows)==1)
    cols=('id','mission','policy','fingerprint','binding','action','destination','calls','tokens','seconds','expiry',
          'operation_deadline','effect_binding','effect_identity','quota_receipt','transport_started','state',
          'cleanup','observed_calls','observed_tokens','result_binding')
    r=dict(zip(cols,rows[0],strict=True));sec=r['seconds'];mh.check(type(sec) is int and 1<=sec<=5)
    req=ExecutionRequest.create(mid,a['kind'],a,seconds=sec)
    mh.check(mh.hexvalue(r['id'],32) and all(r[k]==v for k,v in {'mission':mid,'policy':IDENTITY,
        'fingerprint':req.fingerprint,'binding':req.binding,'action':a['kind'],'destination':'',
        'calls':0,'tokens':0,'transport_started':0,'effect_binding':None,'effect_identity':None,'quota_receipt':None}.items())
        and mh.positive_time(r['expiry']) and mh.positive_time(r['operation_deadline'])
        and r['expiry']<=xc.deadline and r['operation_deadline']<=xc.deadline)
    f.update(security_execution=r['id'],security_seconds=sec)
    pending={'mission_id':mid,'execution_id':r['id'],'action_id':aid,'kind':a['kind'],'binding':req.binding,
             'checkpoint_sha256':result_record_digest(chk),'terminal_state':'started'}
    if len(e)==5:
        mh.check(r['state']=='started' and all(r[k] is None for k in ('cleanup','observed_calls','observed_tokens'))
                 and r['result_binding']==_json(pending) and dump(m)==dump(payload));return rows
    rec=json.loads(r['result_binding']);_validate_result_receipt(rec)
    mh.check(r['state']=='succeeded' and (r['cleanup'],r['observed_calls'],r['observed_tokens'])==(1,0,0)
             and r['result_binding']==_json(rec) and all(rec[k]==v for k,v in {**pending,'terminal_state':'succeeded'}.items())
             and rec['role']=='evidence')
    prefix='steps/'+aid+'/'
    expected=recipe.FILES
    mh.check(recipe.identity(dump(summary).encode())==expected['action.json'])
    files=rec['files']
    mh.check(len(files)==6 and sum(x['size'] for x in files)==4372 and
       {x['path']:(x['size'],x['sha256']) for x in files}=={prefix+k:v for k,v in expected.items()})
    public=[{'path':x['path'],'bytes':x['size'],'sha256':x['sha256']} for x in files]
    item={'id':aid,'execution_id':r['id'],'kind':a['kind'],'route':None,'evidence':[],
          'summary':recipe.SUMMARY,'files':public,'usage':{}}
    mh.check(rec['record_sha256']==result_record_digest(item))
    m['inflight']=None;m['attempts'][a['fingerprint']]=['success'];m['evidence']=[item]
    m['observations']=[{'step':1,'kind':'action_success','message':a['kind']+' '+aid}]
    mh.check(e[5][3:]==('action_finished',dump({'id':aid,'kind':a['kind'],'status':'running','usage':{},
           'review_verdict':None,'evidence_metadata':None,'journal':journal.terminal(f,'succeeded',metrics={},files=public,
               evidence_id=aid,result_summary=None)})))
    m.update(status='paused',reason=REASON,pause_requested=False)
    mh.check(e[6][3:]==('paused',dump({'reason':REASON})) and dump(m)==dump(payload))
    return rows

def transition(db,pin,component,before,after):
    if component in PHASES:
        pairs=dict(zip(PHASES,(('claimed','decision'),('decision','action'),('action','tool'),('tool','closed'))))
        mh.check((phase(before),phase(after))==pairs[component] and before[:2]==after[:2] and before[4]==after[4]
                 and before[6]==after[6] and after[3][:len(before[3])]==before[3])
        old=before[7] if len(before)>7 else ();new=after[7] if len(after)>7 else ()
        if component=='research_dispatch':mh.check(not old and len(new)==1)
        elif component=='research_close':
            mh.check(len(old)==len(new)==1 and all(a==b for i,(a,b) in enumerate(zip(old[0],new[0])) if i not in (16,17,18,19,20)))
        else:mh.check(old==new)
        return
    mh.check(not before[6])
    if component=='research_claim':
        mh.check(len(before[1])==len(before[2])==len(before[3])==len(before[4])==1
                 and after[0:2]==before[0:2] and after[3][:1]==before[3]
                 and after[4]==before[4] and len(after[6])==1)
    else:
        mh.check(not after[6])
        mh.transition(db,pin,component,before[:6],after[:6])

def frame(h,s):
    h.update(mh.canonical(['policy_identity',IDENTITY]).encode('ascii')+b'\n')
    ex.frame(h,s)

def _execution_rows(db):
    cols=('id','mission','policy','fingerprint','binding','action','destination','calls','tokens','seconds','expiry',
          'operation_deadline','effect_binding','effect_identity','quota_receipt','transport_started','state',
          'cleanup','observed_calls','observed_tokens','result_binding')
    textcols={'id':32,'mission':32,'policy':64,'fingerprint':64,'binding':64,'action':19,'destination':8,'state':16,'result_binding':16384,
              'effect_binding':64,'effect_identity':64,'quota_receipt':1024}
    expressions=[("CASE WHEN typeof("+k+")='null' THEN NULL WHEN typeof("+k+")='text' AND length(CAST("+k+" AS BLOB))<="+str(textcols[k])+" THEN "+k+" ELSE -1 END") if k in textcols else ("CASE WHEN typeof("+k+")='null' THEN NULL WHEN typeof("+k+")='"+("real" if k in ("expiry","operation_deadline") else "integer")+"' THEN "+k+" ELSE 'INVALID' END") for k in cols]
    rows=tuple(db.execute('SELECT '+','.join(expressions)+' FROM executions ORDER BY id LIMIT 4'))
    return rows

