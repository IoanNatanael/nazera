"""Distinct selected Gemini CLAIM ONLY. No quota, execution or effect lane."""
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

def state(db,pin):
    mh.check(pin.metadata_policy==POLICY_NAME)
    ex.control(db)
    x=ex.claims(db)
    if not x:return (*mh.state(db,pin),())
    mh.check(len(x)==1)
    j,c,m,e,r,s=mh.rows(db)
    mh.check(len(c)==len(m)==len(r)==1 and len(e)==2
             and db.execute('SELECT seq FROM agent_events ORDER BY seq LIMIT 3').fetchall()==[(1,),(2,)]
             and s==(('agent_events',2),) and j==((1,pin._handoff_source,'1.0'),))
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
    mh.check(m[0][1]==dump(expected) and db.execute('SELECT 1 FROM executions LIMIT 1').fetchone() is None)
    return j,c,m,e,r,s,x

def transition(db,pin,component,before,after):
    mh.check(not before[6])
    if component=='gemini_claim':
        mh.check(len(before[1])==len(before[2])==len(before[3])==len(before[4])==1
                 and after[:2]==before[:2] and after[3][:1]==before[3]
                 and after[4]==before[4] and len(after[6])==1)
    else:
        mh.check(not after[6])
        mh.transition(db,pin,component,before[:6],after[:6])
