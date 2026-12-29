"""Detached, default-off synthetic aggregate reservation on quota.sqlite.

Only independently provisioned, fresh private fixture owners. The existing
anchored calls/links transaction is used, not a second counter or schema.
A reserved link namespace deliberately cannot satisfy legacy calls receipts.
"""
from abc import ABC, abstractmethod
from dataclasses import dataclass, asdict
import hashlib
import json
import math
import os
from pathlib import Path
import sqlite3
import stat
import time

import adaptive_resource_budget as budget
import security_state as host
import stop_signal
from security_control import SecurityDenied

SCOPE = "ISOLATED_SYNTHETIC_SCOPED_CLOUD_V1"
LINK = "synthetic_scope_v1:"
MAX_ROWS = 128
MAX_INTENTS = 32
# Exact existing quota.sqlite catalogue (no additional table or column).
DDL = {
    "calls": "CREATE TABLE calls (id INTEGER PRIMARY KEY, model TEXT, ts REAL, tokens INTEGER, mission TEXT)",
    "external_calls": "CREATE TABLE external_calls (mission TEXT, ts REAL)",
    "quota_execution_links": "CREATE TABLE quota_execution_links (execution_id TEXT PRIMARY KEY, ledger TEXT NOT NULL, row_id INTEGER NOT NULL, UNIQUE(ledger,row_id))",
    "cooldown": "CREATE TABLE cooldown (model TEXT PRIMARY KEY, until REAL, reason TEXT)",
}
INDEXES = {"sqlite_autoindex_quota_execution_links_1",
           "sqlite_autoindex_quota_execution_links_2", "sqlite_autoindex_cooldown_1"}


@dataclass(frozen=True, slots=True)
class Identity:
    profile: str
    database: str
    profile_pin: tuple[int, int, int]
    database_pin: tuple[int, int, int]


@dataclass(frozen=True, slots=True)
class Intent:
    project_id: str
    mission_id: str
    execution_id: str
    shared_id: str
    mission_calls: int
    mission_tokens: int
    project: budget.ProjectLimit
    account: budget.Account
    route: budget.Route
    input_upper: int
    total_upper: int


@dataclass(frozen=True, slots=True)
class Approval:
    scope: str
    generation: str
    source_sha256: str
    identity: Identity
    as_of: int
    expires: int
    intents: tuple[Intent, ...]


class Owner(ABC):
    """Private provisioning port; not a user/request-supplied authority."""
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


def need(ok):
    if not ok:raise ValueError("scoped_cloud_budget_hold")


def _canonical(value):
    return json.dumps(value,ensure_ascii=True,sort_keys=True,separators=(",",":"),allow_nan=False)


def _identity(identity):
    need(type(identity) is Identity and type(identity.profile) is str
         and type(identity.database) is str and os.name=="posix" and os.geteuid()!=0)
    for pin in (identity.profile_pin,identity.database_pin):
        need(type(pin) is tuple and len(pin)==3 and all(type(x) is int and x>=0 for x in pin))
    profile,db=Path(identity.profile),Path(identity.database)
    need(profile.is_absolute() and db==profile/"quota.sqlite")
    for p,pin,directory in ((profile,identity.profile_pin,True),(db,identity.database_pin,False)):
        info=p.lstat()
        need(p.resolve(strict=True)==p and info.st_uid==os.geteuid() and not info.st_mode&0o077
             and (info.st_dev,info.st_ino,info.st_uid)==pin
             and (stat.S_ISDIR(info.st_mode) if directory else stat.S_ISREG(info.st_mode) and info.st_nlink==1))
    need(not stop_signal.requested(profile))
    marker=host.anchor_path(db);s=marker.lstat()
    need(stat.S_ISREG(s.st_mode) and s.st_nlink==1 and s.st_uid==os.geteuid() and not s.st_mode&0o077)
    return db


def _current(binding):
    need(type(binding) is Binding and isinstance(binding.owner,Owner)
         and type(binding.approval) is Approval and binding.owner.approved() is binding.approval)
    a=binding.approval
    observed=binding.owner.observe()
    need(type(a.identity) is Identity and type(observed) is Identity and observed==a.identity)
    path=_identity(a.identity)
    now=int(time.time())
    need(type(a.scope) is str and a.scope==SCOPE and budget.ident(a.generation) and budget.pin(a.source_sha256)
         and budget.integer(a.as_of,1,2**63-1) and budget.integer(a.expires,1,2**63-1)
         and a.as_of<=now<a.expires<=a.as_of+budget.MAX_AGE
         and type(a.intents) is tuple and 1<=len(a.intents)<=MAX_INTENTS)
    return path,now


def _windows(q,now):
    # This first slice covers only known RPM, input TPM, RPD, not neurons,
    # monthly billing, rollover, provider reconciliation or unknown windows.
    budget._shape(q,budget.Quotas)
    residual=budget._window_set(q,now)
    need(set(residual)=={"rpm","tpm","rpd"})
    return tuple(w for w in q.windows if w.applicability=="LIMITED")


def _same(mapping,key,value):
    if key in mapping:need(mapping[key]==value)
    else:mapping[key]=value


def _catalogue(a,now):
    intents={};projects={};missions={};accounts={};groups={};models={};configs={}
    for i in a.intents:
        budget._shape(i,Intent)
        need(all(budget.ident(x) for x in (i.project_id,i.mission_id,i.execution_id,i.shared_id))
             and i.execution_id not in intents and budget.integer(i.mission_calls,1,30)
             and budget.integer(i.mission_tokens,1,2000000)
             and budget.integer(i.input_upper,1,32768)
             and budget.integer(i.total_upper,i.input_upper,32768))
        r,c,p=i.route,i.account,i.project
        need(r.route_id.startswith("gemini:") and budget.route_name(r.route_id)
             and r.eligible is True and r.tier=="FREE" and r.zero_price is True and r.no_fallback is True
             and budget.ident(r.family_id) and budget.pin(r.config_sha256)
             and c.provider=="gemini" and budget.ident(c.account_id) and r.account_id==c.account_id
             and c.config_sha256==r.config_sha256 and c.entitlement=="FREE"
             and c.entitlement_verified is True and c.binding_verified is True
             and r.cooldown_until is not None and r.cooldown_until<=now
             and budget.integer(r.max_output,1,4096) and i.total_upper>=i.input_upper+r.max_output
             and r.input_limit is not None and r.context_window is not None
             and i.input_upper<=r.input_limit<=r.context_window
             and i.total_upper<=r.context_window)
        budget._fresh(r.as_of,now,r.expires);budget._fresh(c.as_of,now,c.expires)
        need(budget.integer(p.calls,1,6400) and budget.integer(p.cloud,1,1280)
             and budget.integer(p.tokens,1,64000000) and p.deadline>now)
        # One independently fixed association per identity, never scope or
        # cap inflation by proposing a second mission/model/account.
        _same(projects,i.project_id,p)
        _same(missions,i.mission_id,(i.project_id,i.mission_calls,i.mission_tokens))
        _same(accounts,c.account_id,(i.shared_id,c))
        _same(configs,c.config_sha256,c.account_id)
        _same(groups,(c.provider,i.shared_id),c.shared)
        _same(models,(c.account_id,r.route_id),r)
        _windows(c.shared,now);_windows(c.account,now);_windows(r.model,now)
        intents[i.execution_id]=i
    return intents


def _scope(a,policy,i):
    return LINK+_canonical({"generation":a.generation,"policy_sha256":policy,
        "project":i.project_id,"mission":i.mission_id,"execution":i.execution_id,
        "provider":i.account.provider,"account":i.account.account_id,"shared":i.shared_id,
        "config":i.account.config_sha256,"route":i.route.route_id,
        "input_upper":i.input_upper,"total_upper":i.total_upper})


def _rows(db,a,policy,intents):
    # HostConnection checks anchor before this. Require exact existing schema,
    # no extra trigger/table/view; only scoped rows in this fresh fixture.
    catalogue=db.execute("SELECT type,name,sql FROM sqlite_master ORDER BY name LIMIT 16").fetchall()
    need({name:sql for kind,name,sql in catalogue if kind=="table"}==DDL
         and {name for kind,name,sql in catalogue if kind=="index" and sql is None}==INDEXES
         and len(catalogue)==len(DDL)+len(INDEXES))
    need(db.execute("SELECT 1 FROM external_calls LIMIT 1").fetchone() is None
         and db.execute("SELECT 1 FROM cooldown LIMIT 1").fetchone() is None)
    calls=db.execute("SELECT id,model,ts,tokens,mission FROM calls ORDER BY id LIMIT ?",(MAX_ROWS+1,)).fetchall()
    links=db.execute("SELECT execution_id,ledger,row_id FROM quota_execution_links LIMIT ?",(MAX_ROWS+1,)).fetchall()
    need(len(calls)==len(links)<=MAX_ROWS)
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
        need((model,tokens,mission)==(i.route.route_id.split(":",1)[1],i.input_upper,i.mission_id)
             and type(tokens) is int)
        result.append((rowid,ts,i))
    return result


def _caps(rows,intents,now):
    # Each reservation appears once in each independent scope. No sum of
    # shared+account+model as charges, nor optimistic down-settle/refund.
    for i in intents.values():
        project=[r for r in rows if r[2].project_id==i.project_id]
        mission=[r for r in rows if r[2].mission_id==i.mission_id]
        need(len(project)<=min(i.project.calls,i.project.cloud)
             and sum(r[2].total_upper for r in project)<=i.project.tokens
             and len(mission)<=i.mission_calls
             and sum(r[2].total_upper for r in mission)<=i.mission_tokens)
        c=i.account;r=i.route
        scopes=((c.shared,lambda j:j.account.provider==c.provider and j.shared_id==i.shared_id),
                (c.account,lambda j:j.account.account_id==c.account_id),
                (r.model,lambda j:j.account.account_id==c.account_id and j.route.route_id==r.route_id))
        for q,match in scopes:
            for w in _windows(q,now):
                in_window=[entry for entry in rows if match(entry[2]) and w.start<=entry[1]<w.reset]
                charges=sum(x[2].input_upper for x in in_window) if w.metric=="tpm" else len(in_window)
                # 'used' is independently pinned preexisting external usage,
                # not a measurement that already includes this fixture.
                need(w.used+charges<=w.limit)


def reserve(binding=None,execution_id=None,*,enabled=False,expected_anchor_sha256=None):
    """One exact synthetic reservation; no transport/settle or replay.

    No legacy calls receipt is created: scoped links are deliberately tagged,
    so existing authority.reservation_matches cannot activate this fixture.
    """
    if enabled is not True:return Receipt("HOLD")
    possible=False
    try:
        # Refuse unknown/default or unapproved execution before opening DB.
        need(type(binding) is Binding and type(binding.approval) is Approval
             and budget.ident(execution_id) and type(binding.approval.intents) is tuple
             and 1<=len(binding.approval.intents)<=MAX_INTENTS
             and any(type(i) is Intent and i.execution_id==execution_id for i in binding.approval.intents))
        path,now=_current(binding);a=binding.approval
        intents=_catalogue(a,now);i=intents[execution_id]
        raw=_canonical(asdict(a)).encode("ascii");need(len(raw)<=256*1024)
        policy=hashlib.sha256(raw).hexdigest()
        db=host.connect(path,timeout=.25,must_exist=True)
        try:
            db.execute("BEGIN IMMEDIATE")
            path2,now=_current(binding);need(path2==path and type(db._before) is str)
            if expected_anchor_sha256 is not None:
                raw_anchor=host._anchor_bytes(path)
                need(budget.pin(expected_anchor_sha256) and hashlib.sha256(raw_anchor).hexdigest()==expected_anchor_sha256
                     and host._decode_anchor(raw_anchor)==db._before)
            need(_catalogue(a,now)==intents)
            rows=_rows(db,a,policy,intents)
            need(len(rows)<MAX_ROWS and all(x[2].execution_id!=execution_id for x in rows))
            ts=time.time();need(now<=ts<a.expires)
            now=int(ts);need(_catalogue(a,now)==intents)
            _caps(rows+[(0,ts,i)],intents,now)
            rowid=db.execute("INSERT INTO calls(model,ts,tokens,mission) VALUES (?,?,?,?)",
                (i.route.route_id.split(":",1)[1],ts,i.input_upper,i.mission_id)).lastrowid
            db.execute("INSERT INTO quota_execution_links VALUES (?,?,?)",
                       (execution_id,_scope(a,policy,i),rowid))
            need(_rows(db,a,policy,intents)==rows+[(rowid,ts,i)])
            path3,now=_current(binding);need(path3==path and _catalogue(a,now)==intents)
            _caps(rows+[(rowid,ts,i)],intents,now)
            possible=True
            db.commit()  # old actual anchor includes the tagged link and calls row
        finally:
            db.close()
        # Readback may see other completed serialized reservations; require
        # exact own row, complete valid inventory and a current owner.
        with host.read_transaction(path,timeout=.25) as read:
            _,now=_current(binding);need(_catalogue(a,now)==intents)
            current=_rows(read,a,policy,intents)
            need((rowid,ts,i) in current)
            _caps(current,intents,now)
        _,now=_current(binding);need(_catalogue(a,now)==intents)
        return Receipt("SYNTHETIC_RESERVED",rowid)
    except (ValueError,TypeError,AttributeError,KeyError,OverflowError,RecursionError,
            OSError,sqlite3.Error,SecurityDenied):
        return Receipt("HOLD_UNCERTAIN" if possible else "HOLD")

@dataclass(frozen=True,slots=True)
class VerifiedReservation:
    execution_id: str
    row_id: int
    policy_sha256: str
    anchor_sha256: str
    ledger_sha256: str
    record_sha256: str
    reference: str
    operational_authority: bool=False

def verify_reservation(binding,execution_id,row_id):
    """Read-only exact anchored tagged reservation, never a legacy receipt.

    The selected host separately joins this witness to its current generated
    EID, owner and context; this function confers no transport authorization.
    """
    try:
        need(type(row_id) is int and row_id>0 and budget.ident(execution_id))
        path,now=_current(binding);a=binding.approval
        intents=_catalogue(a,now);i=intents[execution_id]
        policy=hashlib.sha256(_canonical(asdict(a)).encode('ascii')).hexdigest()
        with host.read_transaction(path,timeout=.25) as db:
            rows=_rows(db,a,policy,intents);_caps(rows,intents,now)
            found=[r for r in rows if r[0]==row_id and r[2]==i]
            need(len(found)==1 and type(db._before) is str)
            raw=host._anchor_bytes(path)
            need(host._decode_anchor(raw)==db._before)
            ledger=db._before
            record=hashlib.sha256(_canonical([row_id,found[0][1],_scope(a,policy,i)]).encode('ascii')).hexdigest()
        need(_current(binding)[0]==path and host._anchor_bytes(path)==raw)
        anchor=hashlib.sha256(raw).hexdigest()
        ref='selected_scope_v1:'+hashlib.sha256(_canonical([execution_id,row_id,policy,anchor,ledger,record]).encode('ascii')).hexdigest()
        return VerifiedReservation(execution_id,row_id,policy,anchor,ledger,record,ref)
    except (ValueError,TypeError,AttributeError,KeyError,OverflowError,RecursionError,OSError,sqlite3.Error,SecurityDenied):
        return None


def reference_matches(w):
    if (type(w) is not VerifiedReservation or w.operational_authority is not False
            or not budget.ident(w.execution_id) or type(w.row_id) is not int or w.row_id<1
            or not all(budget.pin(x) for x in (w.policy_sha256,w.anchor_sha256,w.ledger_sha256,w.record_sha256))):
        return False
    expected='selected_scope_v1:'+hashlib.sha256(_canonical([w.execution_id,w.row_id,w.policy_sha256,
                         w.anchor_sha256,w.ledger_sha256,w.record_sha256]).encode('ascii')).hexdigest()
    return type(w.reference) is str and w.reference==expected
