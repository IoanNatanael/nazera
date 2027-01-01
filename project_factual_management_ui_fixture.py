"""Detached typed UI adapter for NZ658's fixed synthetic memory console.

Caller owns an exclusive idle fixture session, serializes selection and DB
access, and independently confirms one exact action after UI preview. No
network, handler, production profile, arbitrary edit or default authority.
"""
from dataclasses import dataclass, field, replace
import re
import threading
from tools.operator_rehearsal.controlled_memory_preview import MemoryConsole, Change, NOTE, CORRECTION


@dataclass(frozen=True, slots=True)
class Binding:
    console: MemoryConsole=field(repr=False)
    connection: object=field(repr=False)
    owner: object=field(repr=False)
    session: str=field(repr=False)


@dataclass(frozen=True, slots=True)
class Request:
    operation: str
    project: str
    conversation: str
    generation: int
    session: str
    source: str
    revision: int
    original: str
    proposed: str


@dataclass(frozen=True, slots=True)
class Intent:
    binding: Binding=field(repr=False)
    request: Request
    confirmed: bool
    _lock: object=field(default_factory=threading.Lock,init=False,repr=False,compare=False)
    _used: threading.Event=field(default_factory=threading.Event,init=False,repr=False,compare=False)

    def take(self):
        with self._lock:
            if self._used.is_set():return False
            self._used.set();return True


@dataclass(frozen=True, slots=True)
class Authority:
    binding: Binding
    owner: object
    project: str
    conversation: str
    generation: int
    session: str
    enabled: bool
    stop: bool
    visible: bool
    intent: Intent|None=field(repr=False)


def _need(x):
    if not x:raise ValueError('HOLD')


def _id(x):return type(x) is str and re.fullmatch('[a-f0-9]{32}',x) is not None


def _uint(x,minv=0):return type(x) is int and minv<=x<=2**53-1


def _result(value):return {'status':value,'operational_authority':False}


def bind(console,session):
    _need(type(console) is MemoryConsole and _id(session))
    console._scope()
    return Binding(console,console.db,console.preview.read,session)


def _current(binding,intent,observe):
    _need(type(binding) is Binding and type(binding.console) is MemoryConsole)
    c=binding.console;s=observe()
    _need(type(s) is Authority and s.binding is binding and s.owner is binding.owner is c.preview.read
          and c.db is binding.connection and s.intent is intent and s.enabled is True and s.stop is False
          and s.visible is True and _id(s.project) and _id(s.conversation) and _id(s.session)
          and _uint(s.generation) and s.session==binding.session
          and (s.project,s.conversation,s.generation)==(c.preview.p,c.preview.c,c.generation))
    scope=c._scope();_need(scope=='project:'+s.project)
    return c,s,scope


def _record(c,scope):
    rec=c._row(scope)
    active=c.store.read(c.db,scope=scope,enabled=True,stop=False,now=100)
    _need((rec.status=='active' and active==(rec,)) or (rec.status=='deleted' and active==()))
    atlas=c.preview.name=='Atlas'
    return rec,{'source':rec.source_message_id,'revision':rec.revision,'value':rec.value,
        'status':rec.status,'provenance':'USER_REPORTED',
        'canCorrect':atlas and rec.status=='active' and rec.value==NOTE,
        'canForget':atlas and rec.status=='active' and rec.value in (NOTE,CORRECTION)}


def selected_memory(binding,observe):
    """Receipt-origin selected memory projection; tombstone has no old text."""
    try:
        c,s,scope=_current(binding,None,observe)
        rec,record=_record(c,scope)
        _,same,scope2=_current(binding,None,observe)
        _need(same==s and scope2==scope and _record(c,scope)==(rec,record))
        return {**_result('DATA_READY'),'selection':{'fixture':'MEMORY_MANAGEMENT_FIXTURE',
            'project':s.project,'conversation':s.conversation,'generation':s.generation,
            'session':s.session,'enabled':True,'stop':False,'visible':True,'record':record}}
    except Exception:return _result('HOLD')


def parse_request(payload):
    try:
        _need(type(payload) is dict and all(type(k) is str for k in payload)
              and set(payload)==set(Request.__dataclass_fields__)|{'status','operational_authority'}
              and type(payload['status']) is str and payload['status']=='MEMORY_CHANGE_CONFIRMATION_REQUIRED' and payload['operational_authority'] is False)
        r=Request(**{k:payload[k] for k in Request.__dataclass_fields__})
        _need(type(r.operation) is str and r.operation in ('CORRECT','FORGET') and all(_id(x) for x in (r.project,r.conversation,r.session,r.source))
              and _uint(r.generation) and _uint(r.revision,1)
              and type(r.original) is str and r.original in (NOTE,CORRECTION)
              and type(r.proposed) is str
              and ((r.operation=='CORRECT' and r.original==NOTE and r.proposed==CORRECTION)
                   or (r.operation=='FORGET' and r.proposed=='')))
        return r
    except Exception:return None


def confirm_change(binding,payload,intent,observe):
    attempted=False;created=None;c=None
    try:
        r=parse_request(payload)
        _need(r is not None and type(intent) is Intent and intent.binding is binding
              and intent.confirmed is True and intent.request==r and intent.take())
        c,s,scope=_current(binding,intent,observe)
        old,record=_record(c,scope)
        _need(c.pending is None and (r.project,r.conversation,r.generation,r.session)==
          (s.project,s.conversation,s.generation,s.session) and
          (r.source,r.revision,r.original)==(old.source_message_id,old.revision,old.value)
          and (record['canCorrect'] if r.operation=='CORRECT' else record['canForget']))
        c.propose(r.operation);created=c.pending
        expected=replace(old,value=r.proposed,status='active' if r.operation=='CORRECT' else 'deleted',
                         revision=old.revision+1,timestamp=old.timestamp+1)
        _need(type(created) is Change and created.original==old and created.replacement==expected)
        _,again,_=_current(binding,intent,observe)
        _need(again==s and c.pending is created and _record(c,scope)==(old,record))
        attempted=True
        outcome=c.confirm()
        if outcome.startswith('UNCERTAIN'):
            return _result('UNCERTAIN')
        _need(outcome.startswith('SAVED_VERIFIED'))
        _,again,_=_current(binding,intent,observe)
        _need(again==s and _record(c,scope)[0]==expected and c._scope()==scope)
        return _result('SAVED_VERIFIED')
    except Exception:
        if c is not None and created is not None and c.pending is created:c.cancel()
        if attempted and c is not None:c.uncertain=True
        return _result('UNCERTAIN' if attempted else 'HOLD')
