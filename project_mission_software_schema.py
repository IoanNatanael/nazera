"""Claim-only selected SOFTWARE; no execution rows or dispatch phases."""
import json
import project_mission_handoff_schema as mh
import project_mission_execution_schema as ex
from autonomous_ready import software_checkpoint,dump
from software_execution_policy import POLICY_NAME,IDENTITY
from security_control import _json

DOMAIN=b'NAZERA/project-mission-software-delivery/1\n'
SOURCE_SHA256='4b2b5798be45b379679009491395737a2803233b0422a630f181155fed3400ae'
FULL=ex.FULL
DDL=ex.DDL

def bootstrap_check(db):
    from security_state import _software_catalog
    _software_catalog(db)

def state(db,pin):
    mh.check(pin.metadata_policy==POLICY_NAME)
    mh.check(db.execute('SELECT singleton,policy,stopped FROM control LIMIT 2').fetchall()==[(1,IDENTITY,0)])
    x=ex.claims(db)
    if not x:return (*mh.state(db,pin),())
    mh.check(len(x)==1)
    j,c,m,e,r,s=mh.rows(db)
    # mh.rows bounds its historical reader to two event rows.
    mh.check(len(c)==len(m)==len(r)==1 and len(e)==2 and s==(('agent_events',2),)
             and j==((1,pin._handoff_source,'1.0'),) and db.execute('SELECT 1 FROM agent_events LIMIT 1 OFFSET 2').fetchone() is None)
    claim=mh.Claim(*c[0]);a=mh.Association(*r[0]);xc=ex.ExecutionClaim(*x[0])
    mh.selected(db,claim,pin,current=True)
    mh.check(xc.mission_id==claim.mission_id==m[0][0]
        and mh.hexvalue(xc.execution_consent_id,32) and xc.execution_consent_id not in
        (claim.approval_id,claim.mission_id,pin._handoff_source)
        and xc.preparation_claim_sha256==mh.digest(mh.canonical(claim.row()))
        and xc.ready_checkpoint_sha256==a.checkpoint_sha256
        and mh.hexvalue(xc.execution_consent_sha256,64) and mh.positive_time(xc.deadline))
    payload=json.loads(m[0][1]);original=software_checkpoint(claim.mission_id,payload['created'])
    mh.association(claim,dump(original),e[0],a,pin=pin)
    expected={**original,'status':'running','security_granted':True,'deadline':xc.deadline,'updated':payload['updated']}
    mh.check(m[0][1]==dump(expected) and mh.positive_time(payload['updated']) and mh.positive_time(e[1][2])
             and original['created']<=e[0][2]<=e[1][2]<=payload['updated']<xc.deadline<=payload['updated']+180
             and e[1]==(2,claim.mission_id,e[1][2],'started',dump({'acknowledged_interruption':False})))
    from security_state import _bounded_rows
    grant=tuple(_bounded_rows(db,'grants',(('mission',32),('policy',128),('revoked',None),
        ('capabilities',1024),('routes',1024),('cloud_data',1024),('actions',None),('calls',None),
        ('tokens',None),('seconds',None),('crossref_approvals',1024)),'mission',1))
    mh.check(grant==((claim.mission_id,IDENTITY,0,_json(['software_publish_v1']),'[]','[]',1,0,0,180,'[]'),)
             and db.execute('SELECT deadline FROM grants LIMIT 2').fetchall()==[(xc.deadline,)]
             and db.execute('SELECT singleton,owner,kind FROM execution_activity LIMIT 2').fetchall()==[(1,claim.mission_id,'autonomous')]
             and db.execute('SELECT 1 FROM executions LIMIT 1').fetchone() is None
             and db.execute('SELECT 1 FROM missions LIMIT 1').fetchone() is None)
    return j,c,m,e,r,s,x

def transition(db,pin,component,before,after):
    mh.check(not before[6])
    if component=='software_claim':
        mh.check(len(before[1])==len(before[2])==len(before[3])==len(before[4])==1
                 and after[0:2]==before[0:2] and after[3][:1]==before[3]
                 and after[4]==before[4] and len(after[6])==1)
    else:
        mh.check(not after[6])
        mh.transition(db,pin,component,before[:6],after[:6])

def frame(h,s):
    h.update(mh.canonical(['policy_identity',IDENTITY]).encode('ascii')+b'\n')
    ex.frame(h,s)
