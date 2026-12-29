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
      FROM main.agent_events ORDER BY seq LIMIT 3'''))
    # mh.rows bounds its historical reader to two event rows.
    mh.check(len(c)==len(m)==len(r)==1 and len(e)==2 and s==(('agent_events',len(e)),)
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
    mh.check(grant==((claim.mission_id,IDENTITY,0,_json(['research_publish_v1']),'[]','[]',1,0,0,180,'[]'),)
             and db.execute('SELECT deadline FROM grants LIMIT 2').fetchall()==[(xc.deadline,)]
             and db.execute('SELECT singleton,owner,kind FROM execution_activity LIMIT 2').fetchall()==[(1,claim.mission_id,'autonomous')]
             and db.execute('SELECT 1 FROM missions LIMIT 1').fetchone() is None)
    if len(e)==2:
        mh.check(m[0][1]==dump(expected) and db.execute('SELECT 1 FROM executions LIMIT 1').fetchone() is None)
        return j,c,m,e,r,s,x
    mh.check(False)

def transition(db,pin,component,before,after):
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

