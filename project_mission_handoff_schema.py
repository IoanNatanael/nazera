"""Fresh READY_ONLY host schema. No file, consent, engine or runtime authority."""
from dataclasses import asdict, dataclass
import hashlib
import json
import math
from autonomous_ready import DEMO_GOAL, dump, fixture_checkpoint, created_payload, fixture_goal, GEMINI_TURN_POLICY, PUMP_POLICY
from project_scope_adapter import LEGACY_CATALOG, LEGACY_TABLES

POLICY = "PROJECT_MISSION_HANDOFF_V1"
DOMAIN = b'NAZERA/project-mission-handoff/1\n'
CLAIMS = """CREATE TABLE project_agent_claims (
    approval_id TEXT PRIMARY KEY NOT NULL,
    mission_id TEXT NOT NULL UNIQUE,
    project_id TEXT NOT NULL, conversation_id TEXT NOT NULL,
    saved_revision INTEGER NOT NULL CHECK(saved_revision>=0),
    draft_sha256 TEXT NOT NULL, owner_generation TEXT NOT NULL,
    owner_pin_sha256 TEXT NOT NULL, consent_sha256 TEXT NOT NULL,
    root_identity TEXT NOT NULL, root_binding_sha256 TEXT NOT NULL,
    UNIQUE(project_id,conversation_id,saved_revision),
    FOREIGN KEY(project_id,conversation_id) REFERENCES conversations(project_id,id)
)"""
READY = """CREATE TABLE project_agent_ready (
    mission_id TEXT PRIMARY KEY NOT NULL REFERENCES project_agent_claims(mission_id),
    checkpoint_sha256 TEXT NOT NULL,
    created_seq INTEGER NOT NULL UNIQUE REFERENCES agent_events(seq),
    created_event_sha256 TEXT NOT NULL,
    mission_file_sha256 TEXT NOT NULL,
    mission_file_bytes INTEGER NOT NULL CHECK(mission_file_bytes BETWEEN 1 AND 16384),
    directory_identity TEXT NOT NULL, file_identity TEXT NOT NULL,
    FOREIGN KEY(mission_id) REFERENCES agent_missions(id)
)"""
INDEX = "CREATE INDEX agent_events_mission ON agent_events(mission,seq)"
DDL = (LEGACY_TABLES["agent_missions"], LEGACY_TABLES["agent_events"], INDEX,
       LEGACY_TABLES["agent_journal_meta"], CLAIMS, READY)
CATALOG = frozenset(r for r in LEGACY_CATALOG if r[2] != "missions") | frozenset(
    (("table","project_agent_claims","project_agent_claims",CLAIMS),
     ("table","project_agent_ready","project_agent_ready",READY))) | frozenset(
    ("index",f"sqlite_autoindex_{table}_{i}",table,None)
    for table,n in (("project_agent_claims",3),("project_agent_ready",2))
    for i in range(1,n+1))
TABLE_NAMES = frozenset(r[1] for r in CATALOG if r[0] == "table")
CLAIM_TABLE = 'project_agent_claims'
READY_TABLE = 'project_agent_ready'

def check(ok):
    if not ok:
        from security_state import deny
        raise deny()

def digest(text):
    return hashlib.sha256(text.encode('utf-8')).hexdigest()

def canonical(value):
    return json.dumps(value,ensure_ascii=True,allow_nan=False,sort_keys=True,separators=(',',':'))

def hexvalue(v,n):
    return type(v) is str and len(v)==n and all(c in '0123456789abcdef' for c in v)

def pin_digest(pin):
    return digest(canonical(asdict(pin.identity)))

def root_digest(project_row):
    return digest(canonical([project_row[0],*project_row[2:]]))

def identity(v):
    return type(v) is str and 0<len(v.encode('utf-8'))<=256 and v.strip()==v and all(ord(c)>=32 and ord(c)!=127 for c in v)

def positive_time(v):
    return type(v) is float and math.isfinite(v) and 0<v<1e12

def empty_ledger(db):
    for table in ('missions','grants','executions','execution_activity'):
        check(db.execute('SELECT 1 FROM '+table+' LIMIT 1').fetchone() is None)

@dataclass(frozen=True)
class Claim:
    approval_id: str
    mission_id: str
    project_id: str
    conversation_id: str
    saved_revision: int
    draft_sha256: str
    owner_generation: str
    owner_pin_sha256: str
    consent_sha256: str
    root_identity: str
    root_binding_sha256: str

    def row(self):
        return tuple(self.__dict__[k] for k in self.__dataclass_fields__)

@dataclass(frozen=True)
class Association:
    mission_id: str
    checkpoint_sha256: str
    created_seq: int
    created_event_sha256: str
    mission_file_sha256: str
    mission_file_bytes: int
    directory_identity: str
    file_identity: str

    def row(self):
        return tuple(self.__dict__[k] for k in self.__dataclass_fields__)

def claim_fields(c,pin):
    check(type(c) is Claim and all(hexvalue(x,32) for x in
          (c.approval_id,c.mission_id,c.project_id,c.conversation_id,c.owner_generation))
          and type(c.saved_revision) is int and 0<=c.saved_revision<=2**63-1
          and all(hexvalue(x,64) for x in (c.draft_sha256,c.owner_pin_sha256,c.consent_sha256,c.root_binding_sha256))
          and c.approval_id!=pin._handoff_source
          and c.owner_pin_sha256==pin_digest(pin) and (pin.metadata_policy==PUMP_POLICY or c.draft_sha256==digest(fixture_goal(pin.metadata_policy)))
          and identity(c.root_identity))

def selected(db,c,pin,*,current):
    claim_fields(c,pin)
    # Composite and revision before selected root/draft projection.
    summary=db.execute('SELECT revision FROM conversations WHERE project_id=? AND id=?',
                       (c.project_id,c.conversation_id)).fetchone()
    check(summary is not None and type(summary[0]) is int and
          (summary[0]==c.saved_revision if current else summary[0]>=c.saved_revision))
    project=db.execute('SELECT id,name,root_path,root_key,root_identity FROM projects WHERE id=?',(c.project_id,)).fetchone()
    check(project is not None and project[4]==c.root_identity and root_digest(project)==c.root_binding_sha256)
    if current or pin.metadata_policy==PUMP_POLICY:
        draft=db.execute('SELECT draft FROM conversations WHERE project_id=? AND id=? AND revision=?',
                         (c.project_id,c.conversation_id,c.saved_revision)).fetchone()
        if pin.metadata_policy==PUMP_POLICY:
            from project_mission_pump_schema import parse_goal
            check(draft is not None and type(draft[0]) is str and digest(draft[0])==c.draft_sha256)
            parse_goal(draft[0])
        else:check(draft==(fixture_goal(pin.metadata_policy),) and digest(draft[0])==c.draft_sha256)

def payloads(c,checkpoint,event,*,pin=None):
    # Exact current ae.create ready shape, not an engine constructor or execution.
    check(type(checkpoint) is str and len(checkpoint.encode('utf-8'))<=32768)
    try:
        m=json.loads(checkpoint)
        now=m['created']
        check(positive_time(now))
        params=None
        if pin is not None and pin.metadata_policy==PUMP_POLICY:
            from project_mission_pump_schema import parse_goal
            params=parse_goal(m['goal']);check(digest(m['goal'])==c.draft_sha256)
        expected=fixture_checkpoint(c.mission_id,now,policy=pin.metadata_policy if pin is not None else None,parameters=params)
        # Canonical byte equality also rejects duplicates, bool/int substitutions,
        # additional fields, variants and unknown/nonfinite values.
        check(checkpoint==dump(expected))
        seq,mid,created,kind,raw=event
        check(type(seq) is int and seq==1 and mid==c.mission_id and
              positive_time(created) and created>=now and kind=='created' and
              raw==created_payload(expected))
    except (ValueError,TypeError,KeyError,RecursionError,OverflowError):
        check(False)

def association(c,checkpoint,event,a,*,pin=None):
    check(type(a) is Association)
    if c.draft_sha256==digest(fixture_goal(GEMINI_TURN_POLICY)):
        check(pin is not None and pin.metadata_policy==GEMINI_TURN_POLICY)
    from autonomous_ready import SOFTWARE_POLICY
    if c.draft_sha256==digest(fixture_goal(SOFTWARE_POLICY)):
        check(pin is not None and pin.metadata_policy==SOFTWARE_POLICY)
    from autonomous_ready import RESEARCH_POLICY
    if c.draft_sha256==digest(fixture_goal(RESEARCH_POLICY)):
        check(pin is not None and pin.metadata_policy==RESEARCH_POLICY)
    payloads(c,checkpoint,event,pin=pin)
    check(a.mission_id==c.mission_id and type(a.created_seq) is int and a.created_seq==1
          and a.checkpoint_sha256==digest(checkpoint) and a.created_event_sha256==digest(canonical(event))
          and a.mission_file_sha256==c.draft_sha256 and type(a.mission_file_bytes) is int
          and a.mission_file_bytes==len((json.loads(checkpoint)['goal'] if pin is not None and pin.metadata_policy==PUMP_POLICY else fixture_goal(pin.metadata_policy if pin is not None else None)).encode('utf-8'))
          and identity(a.directory_identity) and identity(a.file_identity)
          and a.directory_identity!=a.file_identity)

def rows(db):
    from security_state import _bounded_rows
    def read(table,cls,caps):
        return tuple(_bounded_rows(db,table,tuple(zip(cls.__dataclass_fields__,caps)),
                                   next(iter(cls.__dataclass_fields__)),1))
    journal=tuple(_bounded_rows(db,'agent_journal_meta',
                  (('singleton',None),('source_id',32),('schema_version',8)),'singleton',1))
    claims=read(CLAIM_TABLE,Claim,(32,32,32,32,None,64,32,64,64,256,64))
    missions=tuple(_bounded_rows(db,'agent_missions',(('id',32),('payload',32768)),'id',1))
    # REAL must be finite and typed. Bound all text before materialization.
    events=tuple(db.execute("""SELECT CASE WHEN typeof(seq)='integer' THEN seq END,
      CASE WHEN typeof(mission)='text' AND length(CAST(mission AS BLOB))<=32 THEN mission END,
      CASE WHEN typeof(created)='real' THEN created END,
      CASE WHEN typeof(kind)='text' AND length(CAST(kind AS BLOB))<=16 THEN kind END,
      CASE WHEN typeof(payload)='text' AND length(CAST(payload AS BLOB))<=4096 THEN payload END
      FROM main.agent_events ORDER BY seq LIMIT 2"""))
    ready=read(READY_TABLE,Association,(32,64,None,64,64,None,256,256))
    seq=tuple(_bounded_rows(db,'sqlite_sequence',(('name',32),('seq',None)),'name',1))
    return journal,claims,missions,events,ready,seq

def state(db,pin):
    empty_ledger(db)
    s=rows(db)
    journal,claims,missions,events,ready,seq=s
    check(journal==((1,pin._handoff_source,'1.0'),) and hexvalue(pin._handoff_source,32))
    check(len(claims)<=1 and len(missions)==len(events)==len(ready)<=len(claims))
    check(seq==(('agent_events',1),) if ready else seq==())
    if claims:
        c=Claim(*claims[0])
        selected(db,c,pin,current=False)
        if ready:
            check(missions[0][0]==c.mission_id)
            association(c,missions[0][1],events[0],Association(*ready[0]),pin=pin)
    return s

def transition(db,pin,component,before,after):
    j,c,m,e,r,s=before
    check(after[0]==j)
    if component=='metadata':
        check(before==after)
    elif component=='handoff_claim':
        check(not any((c,m,e,r,s)) and len(after[1])==1 and not any(after[2:]))
        selected(db,Claim(*after[1][0]),pin,current=True)
    elif component=='handoff_publish':
        check(len(c)==1 and not any((m,e,r,s)) and after[1]==c and
              all(len(x)==1 for x in after[2:]))
        selected(db,Claim(*c[0]),pin,current=True)
    else:
        check(False)

def frame(h,s):
    for row in sorted(CATALOG,key=lambda x:x[:3]):
        h.update(canonical(['schema',row]).encode('ascii')+b'\n')
    for table,records in zip(('agent_journal_meta',CLAIM_TABLE,'agent_missions',
                             'agent_events',READY_TABLE,'sqlite_sequence'),s):
        h.update(canonical(['table',table]).encode('ascii')+b'\n')
        for row in records:
            typed=[['integer',v] if type(v) is int else ['real',v.hex()] if type(v) is float else ['text',v]
                   for v in row]
            h.update(canonical(['row',table,typed]).encode('ascii')+b'\n')
