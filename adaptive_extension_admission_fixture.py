"""Explicit synthetic V2 extension rehearsal, never production admission.

Owns a fresh in-memory SQLite ledger only; existing SecurityControl reserve,
dispatch and finalize mutate that ledger, with no tool/model/transport. The
versioned receipt and reservation share a transaction. No arbitrary DB path,
lease, provider or dispatch handle escapes. V1 evaluator and persistent V1
qualification remain unchanged; this fixture's V2 receipt is NOT V1 evidence.
A cooperating independent issuer approves the exact current snapshot/request,
scope, proof chain and policy version for each individual synthetic step.
"""
from dataclasses import dataclass, field, asdict, replace
from hashlib import sha256
import json
import sqlite3
import threading

import adaptive_resource_budget as b
import adaptive_extension_plan_fixture as plan_api
from security_control import (
    SecurityControl, MissionGrant, ExecutionRequest, ExecutionOutcome, SecurityDenied,
)

VERSION = "synthetic_extension_admission_v2"
TOKEN = b.MAX_TOKEN_RESERVATION


@dataclass(frozen=True, slots=True)
class StepConsent:
    version: str
    fixture: object = field(repr=False)
    snapshot_sha256: str
    proposal_sha256: str
    request_binding: str
    plan_sha256: str | None
    prior_receipts: tuple
    now: int
    confirmed: bool
    _used: threading.Event = field(default_factory=threading.Event,init=False,repr=False,compare=False)
    _lock: object = field(default_factory=threading.Lock,init=False,repr=False,compare=False)

    def take(self):
        with self._lock:
            if self._used.is_set():
                return False
            self._used.set()
            return True


@dataclass(frozen=True, slots=True)
class StepAuthority:
    fixture: object = field(repr=False)
    consent: StepConsent = field(repr=False)
    snapshot: b.Snapshot = field(repr=False)
    proposal: b.Proposal = field(repr=False)
    enabled: bool
    stop: bool
    now: int


@dataclass(frozen=True, slots=True)
class Result:
    status: str
    operational_authority: bool = False
    production_admission: bool = False


def need(ok):
    if not ok:
        raise ValueError("HOLD")


def digest(v):
    return plan_api.digest(v)


def payload_digest(request):
    return sha256(request.arguments.encode("ascii")).hexdigest()


class Fixture:
    """Exclusive fresh in-memory fixture, with immutable original grant/caps."""
    def __init__(self, initial):
        need(type(initial) is b.Snapshot and not initial.executions
             and initial.scope=="ISOLATED_SYNTHETIC" and initial.used==b.Counters(0,0,0,0)
             and initial.missions==(b.MissionUsage(initial.mission_id,initial.project_id,initial.used),)
             and initial.director_route=="local" and initial.stop is False
             and initial.grant.grant_sha256==b._grant_pin(initial.grant))
        self._initial=initial
        self._db=sqlite3.connect(":memory:")
        self._db.execute("PRAGMA foreign_keys=ON")
        self._db.execute("BEGIN IMMEDIATE")
        g=initial.grant
        c=SecurityControl.in_transaction(self._db,install=True,clock=lambda:initial.now)
        c.register_grant(MissionGrant(g.mission_id,frozenset(g.capabilities),frozenset(g.routes),
                         g.actions,g.calls,g.tokens,g.seconds,g.deadline,frozenset(g.cloud_data)))
        self._db.execute("CREATE TABLE extension_receipts (seq INTEGER PRIMARY KEY, version TEXT NOT NULL,"
                         " execution_id TEXT UNIQUE NOT NULL REFERENCES executions(id), canonical TEXT NOT NULL)")
        self._db.execute("CREATE TABLE extension_plan (singleton INTEGER PRIMARY KEY CHECK(singleton=1), digest TEXT NOT NULL)")
        self._db.commit()
        self._plan=None
        self._anchor=None
        self._stopped=False
        self._uncertain=False

    def close(self):
        self._db.close()

    def rows(self):
        rows=self._db.execute("SELECT version,canonical FROM extension_receipts ORDER BY seq").fetchall()
        need(all(version==VERSION for version,_ in rows))
        return tuple(b.Execution(**json.loads(raw)) for _,raw in rows)

    def accounting(self):
        return self._db.execute("SELECT COUNT(*),COALESCE(SUM(calls),0),COALESCE(SUM(tokens),0),"
                                "COALESCE(SUM(observed_tokens),0) FROM executions").fetchone()

    def stop(self):
        self._stopped=True
        with self._db:
            self._db.execute("BEGIN IMMEDIATE")
            SecurityControl.in_transaction(self._db,clock=lambda:self._initial.now).emergency_stop()

    def _inventory(self,s):
        original=self._initial
        rows=self.rows()
        need(type(s) is b.Snapshot and s.scope==original.scope and s.project_id==original.project_id
             and s.mission_id==original.mission_id and s.work_id==original.work_id
             and s.checkpoint_sha256==original.checkpoint_sha256
             and s.project_binding_sha256==original.project_binding_sha256
             and s.grant==original.grant and s.limits==original.limits
             and s.project_limit==original.project_limit and s.deadline==original.deadline
             and s.director_route==original.director_route and s.approved_routes==original.approved_routes
             and s.excluded_families==original.excluded_families
             and s.executions==rows and s.stop is False and not self._stopped and not self._uncertain)
        used=b.Counters(sum(e.role=="director" for e in rows),sum(e.route=="local" for e in rows),
                        sum(e.route!="local" for e in rows),0)
        need(s.used==used and s.missions==(b.MissionUsage(s.mission_id,s.project_id,used),)
             and s.inventory_sha256==b._inventory_pin(s.missions,rows))
        actual=self._db.execute("SELECT id,state,fingerprint,binding,action,destination,calls,tokens,seconds,"
                                "observed_calls,observed_tokens FROM executions ORDER BY rowid").fetchall()
        expected=[(e.execution_id,e.state,e.fingerprint,e.binding_sha256,e.role,e.route,
                   e.reserved_calls,e.reserved_tokens,e.reserved_seconds,e.observed_calls,e.observed_tokens) for e in rows]
        need(actual==expected and all(e.state=="succeeded" for e in rows))
        refs=[]
        for i,e in enumerate(rows):
            role="director" if i%2==0 else "delegate"
            ordinal=i//2+1
            need(e.role==role and e.ordinal==ordinal and e.step==ordinal
                 and e.work_id==s.work_id and e.mission_id==s.mission_id
                 and e.metrics_complete is True and e.observed_calls==1
                 and e.observed_tokens==100)
            if role=="delegate":
                policy_plan=digest(self._plan) if ordinal>2 and self._plan is not None else None
                expected_receipt=b._hash({"version":VERSION,"execution":e.execution_id,
                    "binding":e.binding_sha256,"scope":s.project_id,"work":s.work_id,
                    "ordinal":ordinal,"state":"succeeded","action":e.action_id,
                    "payload":e.payload_sha256,"previous":tuple(refs),"plan":policy_plan})
                need(e.receipt_sha256==expected_receipt and e.receipt_verified is True
                     and e.partial is True)
                refs.append(expected_receipt)
            else:
                need(e.route=="local" and e.receipt_sha256 is None
                     and e.receipt_verified is None and e.partial is None)
        return rows

    def arm(self,owner,approval,snapshot,proposal,plan):
        """Actual NZ671 plan check, once after two completed specialist steps."""
        try:
            need(self._plan is None and not self._stopped and not self._uncertain)
            rows=self._inventory(snapshot)
            need(len(rows)==4 and tuple(e.role for e in rows)==("director","delegate")*2)
            result=plan_api.evaluate_extension_plan(owner,approval,snapshot,proposal,plan,
                        now=snapshot.now,enabled=True,stop=False)
            need(result.status=="PLANNING_CANDIDATE_ONLY" and not result.operational_authority
                 and not result.execution_admission)
            with self._db:
                self._db.execute("INSERT INTO extension_plan VALUES(1,?)",(digest(plan),))
            self._plan=plan
            self._anchor=snapshot
            return Result("PLAN_ARMED_FIXTURE")
        except Exception:
            return Result("HOLD")

    def _quota(self,s,rows):
        # No account/route substitution, no reset, no changed caps or lowered
        # observed usage. Additional fixture cloud charges are included in
        # every applicable shared/account/model observation, never summed.
        anchor=self._anchor
        plan=self._plan
        r=next(x for x in s.routes if x.route_id==plan.delegate_route)
        old=next(x for x in anchor.routes if x.route_id==plan.delegate_route)
        a=next(x for x in s.accounts if x.account_id==plan.delegate_account)
        old_a=next(x for x in anchor.accounts if x.account_id==plan.delegate_account)
        need(replace(r,model=old.model,as_of=old.as_of)==old
             and replace(a,shared=old_a.shared,account=old_a.account,as_of=old_a.as_of)==old_a)
        delta=sum(e.role=="delegate" for e in rows)-2
        for current,prior in ((a.shared,old_a.shared),(a.account,old_a.account),(r.model,old.model)):
            b._window_set(current,s.now)
            need(len(current.windows)==len(prior.windows))
            for w,old_w in zip(current.windows,prior.windows):
                need(replace(w,used=old_w.used)==old_w)
                if old_w.applicability=="LIMITED":
                    increment=delta*(TOKEN if w.metric in ("tpm","tpd") else 1)
                    need(w.used>=old_w.used+increment)
                    if w.metric in ("tpm","tpd"):
                        need(w.limit-w.used>=TOKEN)
                    else:
                        need(w.limit-w.used>=1)
        # Recheck original zero-price/account/context/window semantics for
        # the individual selected request using existing cost helper later.

    def _observe(self,consent,s,p,request,observe):
        state=observe()
        need(type(state) is StepAuthority and state.fixture is self and state.consent is consent
             and state.snapshot==s and state.proposal==p and state.enabled is True
             and state.stop is False and state.now==s.now and consent.now==s.now
             and consent.version==VERSION and consent.fixture is self and consent.confirmed is True
             and consent.snapshot_sha256==digest(s) and consent.proposal_sha256==digest(p)
             and consent.request_binding==request.binding and type(consent.prior_receipts) is tuple
             and not self._stopped and not self._uncertain)

    def execute(self,s,p,request,consent,observe,*,synthetic_uncertain=False):
        """One synthetic step. Atomic SQLite reserve+terminal+V2 receipt or HOLD."""
        committed=False
        try:
            need(type(consent) is StepConsent and consent.take() and type(request) is ExecutionRequest
                 and type(synthetic_uncertain) is bool)
            self._observe(consent,s,p,request,observe)
            self._db.execute("BEGIN IMMEDIATE")
            rows=self._inventory(s)
            ordinal=len(rows)//2+1
            role="director" if len(rows)%2==0 else "delegate"
            refs=tuple(e.receipt_sha256 for e in rows if e.role=="delegate")
            need(consent.prior_receipts==refs and p.role==request.action==role and p.ordinal==ordinal
                 and p.step==(len(rows)//2+1 if role=="director" else s.used.steps)
                 and p.continuation==(ordinal>2) and request.mission_id==s.mission_id
                 and request.calls==1 and request.tokens==TOKEN and request.data_class=="PUBLIC"
                 and len(p.proofs)==1 and p.requested_route==request.destination
                 and p.payload_sha256==payload_digest(request)
                 and p.proofs[0].payload_sha256==p.payload_sha256
                 and p.proofs[0].fingerprint==request.fingerprint and p.proofs[0].binding_sha256==request.binding)
            b._shape(s,b.Snapshot); b._shape(p,b.Proposal); b._proposal(p); b._snapshot(s,p)
            need(all(e.action_id!=p.action_id and e.fingerprint!=request.fingerprint
                     and e.payload_sha256!=p.payload_sha256 for e in rows))
            if ordinal<=2:
                need(self._plan is None and consent.plan_sha256 is None and
                     b.evaluate(s,p).status=="ADVISORY_CONTINUE")
            else:
                plan=self._plan
                need(plan is not None and consent.plan_sha256==digest(plan)
                     and self._db.execute("SELECT digest FROM extension_plan").fetchone()==(digest(plan),)
                     and plan.issued_at<=s.now<plan.expires and ordinal<=2+plan.additional
                     and refs[:2]==plan.prior_receipts and
                     request.destination==("local" if role=="director" else plan.delegate_route))
                if ordinal==3 and role=="director":
                    need(digest(s)==plan.snapshot_sha256 and digest(p)==plan.next_proposal_sha256)
                self._quota(s,rows)
                if ordinal<=4:
                    need(b.evaluate(s,p).status=="ADVISORY_CONTINUE")
                else:
                    # Explicit V2 fixture-only policy, not a call to a
                    # weakened/mutated evaluator. Verify actual ledger-backed
                    # sequential receipts and exact remaining hard ceilings.
                    need(len(refs)==ordinal-1 and s.status=="running" and p.resume_ack is False
                         and all(b.pin(x) for x in refs) and len(set(refs))==len(refs))
                    calls=len(rows)
                    hard=b._residual(s,{s.mission_id:s.used},{s.mission_id:(calls,calls,calls*TOKEN,0)})
                    route=next(x for x in s.routes if x.route_id==request.destination)
                    accounts={a.provider:a for a in s.accounts}
                    _,seconds,_=b._route_cost(s,p,route,p.proofs[0],accounts,hard,rows)
                    need(seconds==request.seconds)
            self._observe(consent,s,p,request,observe)
            control=SecurityControl.in_transaction(self._db,clock=lambda:s.now)
            lease=control.reserve(request)
            need(control.dispatch(lease,request)==lease.execution_id)
            terminal=control.finalize(lease.execution_id,ExecutionOutcome("succeeded",not synthetic_uncertain,
                                                                           synthetic_uncertain,1,100))
            need(terminal==("uncertain" if synthetic_uncertain else "succeeded"))
            receipt=b._hash({"version":VERSION,"execution":lease.execution_id,"binding":request.binding,
                            "scope":s.project_id,"work":s.work_id,"ordinal":ordinal,"state":terminal,
                            "action":p.action_id,"payload":p.payload_sha256,"previous":refs,
                            "plan":consent.plan_sha256})
            e=b.Execution(s.mission_id,lease.execution_id,p.action_id,p.step,role,request.destination,
                         request.fingerprint,request.binding,p.payload_sha256,terminal,1,TOKEN,request.seconds,
                         1,100,True,s.work_id,ordinal,receipt if role=="delegate" and terminal=="succeeded" else None,
                         True if role=="delegate" and terminal=="succeeded" else None,
                         True if role=="delegate" and terminal=="succeeded" else None)
            self._db.execute("INSERT INTO extension_receipts VALUES(?,?,?,?)",
                             (len(rows)+1,VERSION,e.execution_id,json.dumps(asdict(e),sort_keys=True)))
            self._observe(consent,s,p,request,observe)
            self._db.commit()
            committed=True
            if terminal=="uncertain":
                self._uncertain=True
                return Result("UNCERTAIN_FIXTURE")
            return Result("QUALIFIED_FIXTURE_STEP")
        except Exception:
            if self._db.in_transaction:
                self._db.rollback()
            if committed:
                self._uncertain=True
                return Result("UNCERTAIN_FIXTURE")
            return Result("HOLD")
