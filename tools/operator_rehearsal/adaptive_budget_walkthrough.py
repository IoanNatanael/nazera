"""Actual offline advisory evaluator + disposable authority ledger rehearsal.

Synthetic director/delegate receipts and provider window observations;
SecurityControl.reserve/dispatch/finalize mutate only disposable SQLite.
No actual model or provider is invoked. No new grant/continuation policy.
The current evaluator supports two initial delegate calls + two extra, not
the desired three/four extra. This demo makes that limitation explicit.
"""
from contextlib import closing
from dataclasses import replace
import os
from pathlib import Path
import sqlite3
import sys
import tempfile

ROOT=Path(__file__).resolve().parents[2]
HERE=Path(__file__).resolve().parent
MAX_CALLS=8
MAX_TOKENS=32768*MAX_CALLS


def need(condition):
    if not condition:
        raise ValueError("HOLD_ADAPTIVE_BUDGET")


def run(path,uncertain_path,emit):
    import adaptive_resource_budget as budget
    from security_control import SecurityControl,SecurityDenied,MissionGrant,ExecutionRequest,ExecutionOutcome
    from test_adaptive_resource_budget import (
        fixture,record,approved,quotas,account_change,route_change,NOW,END,MID,GEM,GEM2,LOCAL,
    )

    class Scenario:
        def __init__(self,path):
            self.path=path
            self.control=SecurityControl.initialize(path,clock=lambda:NOW)
            self.control.register_grant(MissionGrant(MID,frozenset({"director","delegate","review","calculate"}),
                 frozenset({LOCAL,GEM,GEM2}),24,MAX_CALLS,MAX_TOKENS,600,END,
                 frozenset({"PUBLIC","LOCAL"})))
            self.rows=[]

        def ledger(self):
            with closing(sqlite3.connect(self.path)) as db:
                return db.execute("SELECT COUNT(*),COALESCE(SUM(calls),0),COALESCE(SUM(tokens),0),"
                                  "COALESCE(SUM(observed_tokens),0) FROM executions").fetchone()

        def proposal(self,role,ordinal,route,label,*,shared_cap=4):
            request=ExecutionRequest.create(MID,role,{"synthetic":label},destination=route,
                                          data_class="PUBLIC",calls=1,tokens=32768,
                                          seconds=240 if route==LOCAL else 180)
            s,p=fixture(tuple(self.rows),role=role,ordinal=ordinal,requested=route,
                        route_ids=(GEM,GEM2,LOCAL),grant_calls=MAX_CALLS,label=label)
            # Existing fixture approval generator; rebind authoritative request
            # identity to the exact actual SecurityControl request.
            q=replace(p.proofs[0],fingerprint=request.fingerprint,binding_sha256=request.binding)
            s,p=approved(s,p,proofs=(q,))
            cloud_count=sum(e.reserved_calls for e in self.rows if e.route!=LOCAL)
            shared=quotas({"rpm":20,"rpd":shared_cap},{"rpm":cloud_count,"rpd":cloud_count})
            account=quotas({"rpd":6},{"rpd":cloud_count})
            s=account_change(s,"gemini",shared=shared,account=account)
            for name in (GEM,GEM2):
                count=sum(e.reserved_calls for e in self.rows if e.route==name)
                model=quotas({"rpm":10,"tpm":100000,"rpd":10},
                             {"rpm":count,"tpm":count*100,"rpd":count})
                s=route_change(s,name,model=model)
            return s,p,request

        def execute(self,role,ordinal,route,label,*,uncertain=False):
            s,p,request=self.proposal(role,ordinal,route,label)
            before=self.ledger()
            decision=budget.evaluate(s,p)
            need(decision.status=="ADVISORY_CONTINUE" and decision.route==route
                 and decision.estimated_calls==1 and decision.hard_remaining.grant_calls==MAX_CALLS-before[1]
                 and decision.hard_remaining.grant_tokens==MAX_TOKENS-before[2]
                 and self.ledger()==before)
            # These are actual SQLite reservation/state transitions only,
            # without a transport, tool or model operation after dispatch.
            lease=self.control.reserve(request)
            need(self.control.dispatch(lease,request)==lease.execution_id)
            terminal=self.control.finalize(lease.execution_id,
                         ExecutionOutcome("succeeded",not uncertain,uncertain,1,100))
            need(terminal==("uncertain" if uncertain else "succeeded"))
            row=replace(record(s,p,decision,label),execution_id=lease.execution_id)
            if uncertain:
                row=replace(row,state="uncertain",receipt_sha256=None,receipt_verified=False,partial=False)
            self.rows.append(row)
            need(self.ledger()==(before[0]+1,before[1]+1,before[2]+32768,before[3]+100))
            with closing(sqlite3.connect(self.path)) as db:
                stored=db.execute("SELECT state,fingerprint,binding,calls,tokens,observed_calls,observed_tokens "
                                  "FROM executions WHERE id=?",(lease.execution_id,)).fetchone()
            need(stored==(terminal,request.fingerprint,request.binding,1,32768,1,100))
            return decision

        def reject(self,s,p,reason):
            before=self.ledger()
            decision=budget.evaluate(s,p)
            need(decision.status in ("HOLD","PARTIAL_HOLD") and decision.reason==reason
                 and decision.route is None and decision.estimated_calls is None
                 and self.ledger()==before)
            return decision

    scenario=Scenario(path)
    emit("Buget fix: 8 apeluri totale, 262144 tokeni rezervați; FREE-only sintetic.")
    emit("Specialist: plafon inițial 2 apeluri; Directorul are cost separat.")
    for ordinal,route in ((1,GEM),(2,GEM2)):
        scenario.execute("director",ordinal,LOCAL,f"director-{ordinal}")
        decision=scenario.execute("delegate",ordinal,route,f"delegate-{ordinal}")
        need(decision.soft_remaining==3-ordinal)
    need(scenario.ledger()==(4,4,131072,400))
    emit("După 2 rezultate parțiale: 2 Director + 2 specialist = 4/8 apeluri.")
    s,p,request=scenario.proposal("director",3,LOCAL,"director-3")
    need(len(budget.evaluate(s,p).evidence_refs)==2)
    no_extension,bad=approved(s,p,continuation=False)
    scenario.reject(no_extension,bad,"CONTINUATION")
    emit("Fără propunere explicită de continuare: HOLD.")
    exhausted=replace(s,project_limit=replace(s.project_limit,calls=4))
    scenario.reject(exhausted,p,"HARD_CAP")
    emit("Dacă proiectul are plafon 4: HARD_CAP, extensia refuzată.")
    director=scenario.execute("director",3,LOCAL,"director-3")
    need(director.soft_remaining==0)
    emit("Propunere de continuare: două rezultate parțiale păstrate; fără restart.")
    for route,label in ((GEM,"held-a"),(GEM2,"held-b")):
        s,p,_=scenario.proposal("delegate",3,route,label,shared_cap=2)
        scenario.reject(s,p,"QUOTA_EXHAUSTED")
    emit("Același cont, 2 modele: fereastra comună epuizată le blochează pe ambele.")
    s,p,_=scenario.proposal("delegate",3,GEM,"delegate-3")
    d=budget.evaluate(s,p)
    windows=dict(((scope,metric),left) for scope,metric,left in d.hard_remaining.windows)
    need(windows[("SHARED","rpd")]==2 and windows[("ACCOUNT","rpd")]==4)
    emit("Fereastră disponibilă: comună 2, cont 4; NU se adună la 6.")
    # Same approved account, no fallback on an explicitly selected route.
    paid=route_change(s,GEM,zero_price=False)
    scenario.reject(paid,p,"FREE_UNKNOWN")
    emit("Rută fără preț zero dovedit: FREE_UNKNOWN, fără fallback plătit.")
    scenario.execute("delegate",3,GEM,"delegate-3")
    scenario.execute("director",4,LOCAL,"director-4")
    scenario.execute("delegate",4,GEM2,"delegate-4")
    need(scenario.ledger()==(8,8,262144,800))
    emit("Extensie admisă de evaluator: +2 specialist; 4 Director + 4 specialist = 8/8.")
    emit("Tokeni: 262144 rezervați, 800 observați sintetic; diferența nu se restituie automat.")
    s,p,request=scenario.proposal("director",5,LOCAL,"director-5")
    result=scenario.reject(s,p,"SOFT_LIMIT")
    need(len(result.evidence_refs)==4 and result.hard_remaining.grant_calls==0)
    emit("Al 5-lea apel specialist: SOFT_LIMIT. +3/+4 suplimentare NU sunt încă implementate.")
    try:
        scenario.control.reserve(request)
    except SecurityDenied as exc:
        need(str(exc)=="budget_exhausted")
    else:
        raise ValueError("HOLD")
    need(scenario.ledger()==(8,8,262144,800))
    emit("Rezervare SQLite peste plafonul global: budget_exhausted.")
    scenario.control.emergency_stop()
    scenario.reject(replace(s,stop=True),p,"STOP")
    try:
        scenario.control.reserve(request)
    except SecurityDenied as exc:
        need(str(exc)=="emergency_stop")
    else:
        raise ValueError("HOLD")
    need(scenario.ledger()==(8,8,262144,800))
    emit("STOP activ: evaluator și rezervare refuzate.")

    isolated=Scenario(uncertain_path)
    isolated.execute("director",1,LOCAL,"uncertain-director")
    isolated.execute("delegate",1,GEM,"uncertain-delegate",uncertain=True)
    s,p,_=isolated.proposal("director",2,LOCAL,"uncertain-next")
    isolated.reject(s,p,"UNCERTAIN")
    need(isolated.ledger()==(2,2,65536,200))
    emit("Rezultat incert în alt fixture: UNCERTAIN, rezerva rămâne, fără reluare.")
    emit("Decizii strict consultative; observații quota și rezultate sintetice, nu apeluri reale.")


def main(argv=None):
    argv=sys.argv[1:] if argv is None else argv
    if (argv!=["--walkthrough"] or os.name!="posix" or os.geteuid()==0
            or not sys.flags.isolated or not sys.flags.no_site or not sys.dont_write_bytecode
            or "RSA_DATA" in os.environ
            or os.environ.get("NAZERA_SESSION_POLICY","restricted").strip().lower()!="restricted"):
        print("HOLD_ADAPTIVE_BUDGET",file=sys.stderr)
        return 3
    sys.path[:0]=[str(HERE),str(ROOT),str(ROOT/"tests")]
    from controlled_project_preview import _deny_effects
    sys.addaudithook(_deny_effects)
    try:
        if hasattr(sys.stdout,"reconfigure"):
            sys.stdout.reconfigure(encoding="utf-8")
        print("NAZERA · BUGET ADAPTIV DEMO SINTETIC · HOLD_CURRENT_START")
        with tempfile.TemporaryDirectory(prefix="nz668-budget-",dir="/tmp") as name:
            run(Path(name)/"ledger.sqlite",Path(name)/"uncertain.sqlite",lambda item:print(item,flush=True))
        need(not Path(name).exists())
        print("PASS_ADAPTIVE_BUDGET | TEMP_REMOVED | OPERATIONAL_AUTHORITY_FALSE")
        return 0
    except Exception:
        print("HOLD_ADAPTIVE_BUDGET",file=sys.stderr)
        return 3


if __name__=="__main__":
    raise SystemExit(main())
