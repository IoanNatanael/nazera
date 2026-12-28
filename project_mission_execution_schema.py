"""Gate A only: exact prepared -> claimed state, not an execution validator."""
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
    j,c,m,e,r,s=mh.rows(db)
    mh.check(len(c)==len(m)==len(r)==1 and len(e)==2 and s==(('agent_events',2),)
             and db.execute('SELECT seq FROM agent_events ORDER BY seq LIMIT 1 OFFSET 2').fetchone() is None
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
    mh.check(m[0][1]==dump(expected) and mh.positive_time(payload['updated'])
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
             and db.execute('SELECT 1 FROM executions LIMIT 1').fetchone() is None
             and db.execute('SELECT 1 FROM missions LIMIT 1').fetchone() is None)
    return j,c,m,e,r,s,x

def transition(db,pin,component,before,after):
    mh.check(not before[6])  # immutable after Gate A, even metadata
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
