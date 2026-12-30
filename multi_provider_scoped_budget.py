"""Private, disabled synthetic quota lane. No transport or receipt authority."""
from abc import ABC, abstractmethod
from dataclasses import dataclass, asdict, replace
import hashlib
import errno
import fcntl
import math
import os
from pathlib import Path
import sqlite3
import stat
import threading
import time

import adaptive_resource_budget as budget
import scoped_cloud_budget as old
import security_state as host
import profile_guard
from security_control import SecurityDenied

SCOPE = "ISOLATED_SYNTHETIC_MULTI_PROVIDER_V1"
LINK = "synthetic_multi_provider_v1:"
GEMINI = frozenset(("gemini:gemini-4-hydrogen", "gemini:gemini-3.8-flash"))
GROQ = frozenset(("groq:openai/gpt-oss-20b", "groq:openai/gpt-oss-120b", "groq:qwen/qwen3.8-27b"))
GROQ_MODEL_MAX = {"rpm": 10, "tpm": 8000, "rpd": 100, "tpd": 200000}
MODES = {"gemini": "INPUT_TPM", "groq": "COMBINED_TPM_NO_SPLIT"}
need = old.need

@dataclass(frozen=True, slots=True)
class Accounting:
    provider: str
    account_id: str
    mode: str

@dataclass(frozen=True, slots=True)
class Epoch:
    at: int
    intents: tuple[old.Intent, ...]

@dataclass(frozen=True, slots=True)
class Approval:
    scope: str
    generation: str
    source_sha256: str
    identity: old.Identity
    initial_anchor_sha256: str
    as_of: int
    expires: int
    accounting: tuple[Accounting, ...]
    epochs: tuple[Epoch, ...]
    synthetic_grant_free: bool

@dataclass(frozen=True, slots=True)
class Observation:
    identity: old.Identity
    generation: str
    source_sha256: str
    policy_sha256: str
    epoch_at: int
    synthetic_grant_free: bool

class Owner(ABC):
    """Independent cooperating fixture provisioner; never a request adapter."""
    @abstractmethod
    def approved(self):
        pass

    @abstractmethod
    def observe(self):
        pass

@dataclass(frozen=True, slots=True)
class Binding:
    owner: Owner
    approval: Approval

@dataclass(frozen=True, slots=True)
class Receipt:
    status: str
    row_id: int | None = None
    operational_authority: bool = False

# Sticky, bounded, process-local admission only; durable replay denial is
# independently reconstructed from the existing anchored rows on restart.
_LOCK = threading.Lock()
_BOUND = {}
_SPENT = set()
_BLOCKED = set()
_ACTIVE = set()
_CALL = threading.local()

def _digest(a):
    raw = old._canonical(asdict(a)).encode("ascii")
    need(len(raw) <= 256 * 1024)
    return hashlib.sha256(raw).hexdigest()

def _windows(q, provider, now, model=False):
    budget._shape(q, budget.Quotas)
    metrics = budget._window_set(q, now)
    need(set(metrics) == ({"rpm", "tpm", "rpd", "tpd"} if provider == "groq" else {"rpm", "tpm", "rpd"}))
    rows = tuple(w for w in q.windows if w.applicability == "LIMITED")
    for w in rows:
        need(w.used <= w.limit and w.reset - w.start <= (60 if w.metric in ("rpm", "tpm") else 86400))
        if provider == "groq" and model:
            need(w.limit <= GROQ_MODEL_MAX[w.metric])
    return rows

def _catalogue(intents, now):
    by_id, projects, missions, accounts, groups, models, configs = ({ } for _ in range(7))
    need(type(intents) is tuple and 1 <= len(intents) <= old.MAX_INTENTS)
    for i in intents:
        budget._shape(i, old.Intent)
        need(all(budget.ident(x) for x in (i.project_id, i.mission_id, i.execution_id, i.shared_id))
             and i.execution_id not in by_id and budget.integer(i.mission_calls, 1, 30)
             and budget.integer(i.mission_tokens, 1, 2000000)
             and budget.integer(i.input_upper, 1, 32768)
             and budget.integer(i.total_upper, i.input_upper, 32768))
        r,c,p = i.route,i.account,i.project
        need(c.provider in MODES and r.route_id in (GEMINI if c.provider == "gemini" else GROQ)
             and r.eligible is True and r.tier == "FREE" and r.zero_price is True and r.no_fallback is True
             and budget.ident(r.family_id) and budget.pin(r.config_sha256)
             and budget.ident(c.account_id) and r.account_id == c.account_id
             and c.config_sha256 == r.config_sha256 and c.entitlement == "FREE"
             and c.entitlement_verified is True and c.binding_verified is True
             and r.cooldown_until is not None and r.cooldown_until <= now
             and budget.integer(r.max_output, 1, 4096) and i.total_upper >= i.input_upper + r.max_output
             and r.input_limit is not None and r.context_window is not None
             and i.input_upper <= r.input_limit <= r.context_window and i.total_upper <= r.context_window
             and r.neurons_manual is None and r.neurons_input_rate is None and r.neurons_output_rate is None)
        budget._fresh(r.as_of, now, r.expires)
        budget._fresh(c.as_of, now, c.expires)
        need(budget.integer(p.calls, 1, 6400) and budget.integer(p.cloud, 1, 1280)
             and budget.integer(p.tokens, 1, 64000000) and p.deadline > now)
        old._same(projects, i.project_id, p)
        old._same(missions, i.mission_id, (i.project_id, i.mission_calls, i.mission_tokens))
        # Account=config is one exact provider/project account association;
        # even distinct providers cannot reuse the same account/config ID.
        old._same(accounts, c.account_id, (i.shared_id,c))
        old._same(configs, c.config_sha256, c.account_id)
        old._same(groups, (c.provider,i.shared_id), c.shared)
        # Conservatively share one model bucket over all NAZERA projects
        # using this independently approved provider-project account.
        old._same(models, (c.account_id,r.route_id), r)
        _windows(c.shared,c.provider,now)
        _windows(c.account,c.provider,now)
        _windows(r.model,c.provider,now,True)
        by_id[i.execution_id] = i
    return by_id

def _rotation(first, second, at):
    """Only a preapproved synthetic minute reset, never daily reset/migration."""
    need(len(first) == len(second))
    for a,b in zip(first,second):
        need(replace(b, account=replace(b.account, shared=a.account.shared, account=a.account.account),
                     route=replace(b.route, model=a.route.model)) == a)
        for q,z in ((a.account.shared,b.account.shared),(a.account.account,b.account.account),(a.route.model,b.route.model)):
            need(z.as_of == at)
            for x,y in zip(q.windows,z.windows):
                if x.metric in ("rpm","tpm"):
                    need(x.reset == at and y.start == at and x.limit == y.limit
                         and x.applicability == y.applicability == "LIMITED")
                else:
                    need(x == y)

def _identity_shape(i):
    need(type(i) is old.Identity and type(i.profile) is str and type(i.database) is str
         and all(type(pin) is tuple and len(pin)==3 and all(type(n) is int and n>=0 for n in pin)
                 for pin in (i.profile_pin,i.database_pin)))

def _plan(a, now):
    need(type(a) is Approval and type(a.scope) is str and a.scope == SCOPE and a.synthetic_grant_free is True
         and budget.ident(a.generation) and budget.pin(a.source_sha256) and budget.pin(a.initial_anchor_sha256)
         and budget.integer(a.as_of,1,2**63-1) and budget.integer(a.expires,1,2**63-1)
         and a.as_of <= now < a.expires <= a.as_of + budget.MAX_AGE
         and type(a.epochs) is tuple and 1 <= len(a.epochs) <= 2
         and type(a.accounting) is tuple and 1 <= len(a.accounting) <= old.MAX_INTENTS)
    _identity_shape(a.identity)
    for ep in a.epochs:
        need(type(ep) is Epoch and budget.integer(ep.at,a.as_of,a.expires-1))
        _catalogue(ep.intents,ep.at)
    first = a.epochs[0]
    need(first.at == a.as_of)
    if len(a.epochs) == 2:
        second = a.epochs[1]
        need(second.at > first.at)
        _rotation(first.intents,second.intents,second.at)
    expected = {(i.account.provider,i.account.account_id,MODES[i.account.provider]) for i in first.intents}
    supplied = []
    for mode in a.accounting:
        budget._shape(mode,Accounting)
        supplied.append((mode.provider,mode.account_id,mode.mode))
    need(len(supplied)==len(set(supplied)) and set(supplied)==expected)
    ep = a.epochs[-1] if a.epochs[-1].at <= now else first
    return ep.at,_catalogue(ep.intents,now)

def _lock_pin(path):
    profile=path.parent
    need(profile.name.startswith("scoped-quota-") and profile_guard._PID == os.getpid())
    with profile_guard._LOCK:
        fd=profile_guard._HANDLES.get(str(profile))
        need(type(fd) is int)
        s=os.fstat(fd); p=(profile/".nazera-process.lock").lstat()
        need((s.st_dev,s.st_ino,s.st_uid)==(p.st_dev,p.st_ino,p.st_uid)
             and s.st_uid==os.geteuid() and stat.S_ISREG(p.st_mode) and not p.st_mode&0o077 and p.st_nlink==1)
        # A stale handle alone is not evidence that the actual existing
        # process lock is held. Probe the same existing lock, never create it.
        probe=os.open(profile/".nazera-process.lock",os.O_RDONLY|os.O_NOFOLLOW)
        try:
            t=os.fstat(probe)
            need((t.st_dev,t.st_ino,t.st_uid)==(p.st_dev,p.st_ino,p.st_uid))
            try:
                fcntl.flock(probe,fcntl.LOCK_EX|fcntl.LOCK_NB)
            except OSError as exc:
                need(exc.errno in (errno.EACCES,errno.EAGAIN))
            else:
                fcntl.flock(probe,fcntl.LOCK_UN)
                need(False)
        finally:
            os.close(probe)

def _current(b, policy):
    need(type(b) is Binding and isinstance(b.owner,Owner) and type(b.approval) is Approval
         and b.owner.approved() is b.approval)
    a=b.approval
    now=int(time.time())
    epoch,intents=_plan(a,now)
    obs=b.owner.observe()
    need(type(obs) is Observation and obs.synthetic_grant_free is True)
    _identity_shape(obs.identity)
    need(obs.identity == a.identity and type(obs.generation) is str
         and type(obs.source_sha256) is str and type(obs.policy_sha256) is str
         and obs.generation == a.generation and obs.source_sha256 == a.source_sha256
         and obs.policy_sha256 == policy and type(obs.epoch_at) is int and obs.epoch_at == epoch
         and b.owner.approved() is a)
    path=old._identity(a.identity)
    _lock_pin(path)
    now=int(time.time())
    need(_plan(a,now)==(epoch,intents) and _digest(a)==policy)
    return path,now,epoch,intents

def _charge(i):
    return i.input_upper if i.account.provider == "gemini" else i.total_upper

def _scope(a,policy,i):
    return LINK+old._canonical({"generation":a.generation,"policy_sha256":policy,
        "project":i.project_id,"mission":i.mission_id,"execution":i.execution_id,
        "provider":i.account.provider,"account":i.account.account_id,"shared":i.shared_id,
        "config":i.account.config_sha256,"route":i.route.route_id,
        "accounting":MODES[i.account.provider],"input_upper":i.input_upper,"total_upper":i.total_upper})

def _rows(db,a,policy,intents):
    catalogue=db.execute("SELECT type,name,sql FROM sqlite_master ORDER BY name LIMIT 16").fetchall()
    need({name:sql for kind,name,sql in catalogue if kind=="table"}==old.DDL
         and {name for kind,name,sql in catalogue if kind=="index" and sql is None}==old.INDEXES
         and len(catalogue)==len(old.DDL)+len(old.INDEXES))
    need(db.execute("SELECT 1 FROM external_calls LIMIT 1").fetchone() is None
         and db.execute("SELECT 1 FROM cooldown LIMIT 1").fetchone() is None)
    calls=db.execute("SELECT id,model,ts,tokens,mission FROM calls ORDER BY id LIMIT ?",(old.MAX_ROWS+1,)).fetchall()
    links=db.execute("SELECT execution_id,ledger,row_id FROM quota_execution_links LIMIT ?",(old.MAX_ROWS+1,)).fetchall()
    need(len(calls)==len(links)<=old.MAX_ROWS)
    by_row={}
    for eid,ledger,rowid in links:
        need(type(eid) is str and eid in intents and type(rowid) is int and rowid>0 and rowid not in by_row)
        i=intents[eid]
        need(type(ledger) is str and ledger==_scope(a,policy,i))
        by_row[rowid]=i
    result=[]
    for rowid,model,ts,tokens,mission in calls:
        need(rowid in by_row and type(ts) in (float,int) and math.isfinite(ts)
             and a.as_of<=ts<a.expires and ts<=time.time())
        i=by_row[rowid]
        need(type(tokens) is int and (model,tokens,mission)==(i.route.route_id.split(":",1)[1],_charge(i),i.mission_id))
        result.append((rowid,ts,i))
    return result

def _caps(rows,intents,now):
    for i in intents.values():
        project=[r for r in rows if r[2].project_id==i.project_id]
        mission=[r for r in rows if r[2].mission_id==i.mission_id]
        need(len(project)<=min(i.project.calls,i.project.cloud)
             and sum(x[2].total_upper for x in project)<=i.project.tokens
             and len(mission)<=i.mission_calls and sum(x[2].total_upper for x in mission)<=i.mission_tokens)
        c,r=i.account,i.route
        scopes=((c.shared,lambda j:j.account.provider==c.provider and j.shared_id==i.shared_id),
                (c.account,lambda j:j.account.account_id==c.account_id),
                (r.model,lambda j:j.account.account_id==c.account_id and j.route.route_id==r.route_id))
        for q,match in scopes:
            for w in _windows(q,c.provider,now):
                in_window=[entry for entry in rows if match(entry[2]) and w.start<=entry[1]<w.reset]
                charges=sum(_charge(x[2]) for x in in_window) if w.metric in ("tpm","tpd") else len(in_window)
                need(w.used+charges<=w.limit)

def _anchor(path,db):
    raw=host._anchor_bytes(path)
    need(type(db._before) is str and raw is not None and host._decode_anchor(raw)==db._before)
    return raw

def reserve(binding=None,execution_id=None,*,enabled=False):
    """Single exact synthetic reservation; no usable receipt or settlement."""
    if enabled is not True or getattr(_CALL,"active",False):return Receipt("HOLD")
    _CALL.active=True
    key=None;active=False;attempt=False;possible=False;closed=False;rows=None;before=None
    try:
        need(type(binding) is Binding and type(binding.approval) is Approval and budget.ident(execution_id))
        a=binding.approval
        epoch,intents=_plan(a,int(time.time()))
        need(execution_id in intents)
        policy=_digest(a)
        path,now,epoch,intents=_current(binding,policy)
        i=intents[execution_id];key=a.identity.database_pin
        with _LOCK:
            need(key not in _BLOCKED and key not in _ACTIVE and (key,execution_id) not in _SPENT)
            if key not in _BOUND:
                need(len(_BOUND)<32)
                _BOUND[key]=(binding.owner,a,policy)
            registered=_BOUND[key]
            need(registered[0] is binding.owner and registered[1] is a and registered[2]==policy)
            _ACTIVE.add(key);active=True
        db=host.connect(path,timeout=.25,must_exist=True)
        try:
            db.execute("BEGIN IMMEDIATE")
            path2,now,ep,cur=_current(binding,policy)
            need(path2==path and ep==epoch and cur==intents)
            before=_anchor(path,db)
            rows=_rows(db,a,policy,intents)
            if not rows:need(hashlib.sha256(before).hexdigest()==a.initial_anchor_sha256)
            need(len(rows)<old.MAX_ROWS and all(x[2].execution_id!=execution_id for x in rows))
            ts=time.time()
            need(now<=ts<a.expires and _plan(a,int(ts))==(epoch,intents))
            _caps(rows+[(0,ts,i)],intents,int(ts))
            with _LOCK:
                need(key not in _BLOCKED and (key,execution_id) not in _SPENT)
                _SPENT.add((key,execution_id))
            attempt=True
            rowid=db.execute("INSERT INTO calls(model,ts,tokens,mission) VALUES (?,?,?,?)",
                (i.route.route_id.split(":",1)[1],ts,_charge(i),i.mission_id)).lastrowid
            db.execute("INSERT INTO quota_execution_links VALUES (?,?,?)",(execution_id,_scope(a,policy,i),rowid))
            need(_rows(db,a,policy,intents)==rows+[(rowid,ts,i)])
            path3,now,ep,cur=_current(binding,policy)
            need(path3==path and ep==epoch and cur==intents and _anchor(path,db)==before)
            _caps(rows+[(rowid,ts,i)],intents,now)
            possible=True
            db.commit()
        finally:
            db.close()
            closed=True
        with host.read_transaction(path,timeout=.25) as read:
            _,now,ep,cur=_current(binding,policy)
            # If a minute boundary raced the commit, conservatively retain
            # the charge but withhold the positive result.
            need(ep==epoch and cur==intents)
            current=_rows(read,a,policy,intents)
            need((rowid,ts,i) in current)
            _caps(current,intents,now)
            after=_anchor(path,read)
        need(_current(binding,policy)[2:]==(epoch,intents) and host._anchor_bytes(path)==after)
        return Receipt("SYNTHETIC_RESERVED",rowid)
    except Exception:
        if attempt and not possible and closed and rows is not None:
            try:
                with host.read_transaction(path,timeout=.25) as read:
                    need(_current(binding,policy)[2:]==(epoch,intents)
                         and _anchor(path,read)==before and _rows(read,a,policy,intents)==rows)
                need(_current(binding,policy)[2:]==(epoch,intents) and host._anchor_bytes(path)==before)
                return Receipt("HOLD")
            except Exception:
                pass
        if attempt or possible:
            with _LOCK:_BLOCKED.add(key)
            return Receipt("HOLD_UNCERTAIN")
        return Receipt("HOLD")
    finally:
        if active:
            with _LOCK:_ACTIVE.remove(key)
        _CALL.active=False
