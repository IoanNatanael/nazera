"""Offline demonstration of reusable, account-scoped factual proof.

Only fixed synthetic observations from two separately labelled simulated
observers. They do NOT demonstrate actual API account eligibility. Real
protected fixture conversations and dedicated SQLite event persistence.
Simulated UTC clock; no actual billing, provider, credentials or live app.
"""
from contextlib import closing
from dataclasses import replace
from datetime import datetime, timezone
import os
from pathlib import Path
import sqlite3
import sys
import tempfile

HERE = Path(__file__).resolve().parent
PRIMARY = "fixture-api-a"
SECONDARY = "fixture-api-b"
CLAIM = "free-tier-eligibility"
DAY = 86400
T0 = 1798761600   # Fixed demo clock, 2027-01-01 00:00 UTC
T1 = T0 + DAY
T3 = T0 + 3*DAY
EXPIRY = T0 + 7*DAY


def need(condition):
    if not condition:
        raise ValueError("HOLD_PROOF_WALKTHROUGH")


def utc(ts):
    return datetime.fromtimestamp(ts,timezone.utc).strftime("%Y-%m-%d %H:%M UTC")


def scoped(p, account):
    return (account,p.p,CLAIM)


def make_owner(p, db, serial, scope, action, event, now, enabled=True):
    """Selected synthetic conversation and consent-bound one-use fixture owner."""
    import memory_proof_store_fixture as store
    selection,messages = p.history()
    stop = p.f.latch.is_set()
    need(selection.project_id==scope[1] and selection.id==p.c)
    approval = store.Approval(store.VERSION,f"demo-approval-{serial}",db,*scope,action,
                              event,now,enabled,stop,True)

    class Owner(store.FixtureAuthority):
        claimed = False

        def approved(self):
            return approval

        def observe(self):
            current,history = p.history()
            need(current==selection and history==messages and p.p==scope[1]
                 and p.c==selection.id and p.f.latch.is_set() is stop)
            return replace(approval)

        def claim(self, candidate):
            if candidate is not approval or self.claimed:
                return False
            self.claimed=True
            return True

    return Owner(),approval


def record(p,db,serial,event,now):
    import memory_proof_store_fixture as store
    scope = scoped(p,event.account)
    need((event.account,event.project,event.proposition)==scope)
    db.execute("PRAGMA query_only=0")
    owner,approval = make_owner(p,db,serial,scope,"RECORD",event,now)
    args = dict(account=scope[0],project=scope[1],proposition=scope[2],
                now=now,enabled=True,stop=p.f.latch.is_set())
    result=store.append_event(owner,approval,db,event,**args)
    need(result==store.WriteResult("STORED"))
    need(store.append_event(owner,approval,db,event,**args)==store.HOLD)
    return result


def lookup(p,db,serial,account,now,enabled=True):
    """Internal memory lookup, no new user affirmation/request asserted."""
    import memory_proof_store_fixture as store
    db.execute("PRAGMA query_only=1")
    scope=scoped(p,account)
    owner,approval=make_owner(p,db,serial,scope,"REUSE",None,now,enabled)
    args=dict(account=scope[0],project=scope[1],proposition=scope[2],
              now=now,enabled=enabled,stop=p.f.latch.is_set())
    changes=db.total_changes
    result=store.reuse(owner,approval,db,**args)
    need(result.operational_authority is False and result.billing_inference is False
         and db.total_changes==changes)
    if enabled and not p.f.latch.is_set():
        need(store.reuse(owner,approval,db,**args)==
             store.ReuseProjection("REVERIFY_SPECIFIC","INVALID_APPROVAL_OR_STORE"))
    return result


def check_reverify(result,reason):
    import memory_proof_store_fixture as store
    need(result==store.ReuseProjection("REVERIFY_SPECIFIC",reason))


def observation(p,number,source,checked,expiry,result="CONFIRMED"):
    import memory_proof_store_fixture as store
    # Fixed example observation, not an actual provider check. Source names
    # denote distinct cooperating synthetic observer identities, not URLs.
    return store.Evidence(f"demo-observation-{number}",*scoped(p,PRIMARY),source,
                          checked,expiry,result,store.VERIFIED)


def new_chat(p,name):
    previous=p.c
    p.c=p.store.create_conversation(p.p,name).id
    view,messages=p.history()
    need(p.c!=previous and view.id==p.c and messages==())


def run(p,path,emit):
    import memory_proof_store_fixture as store
    p.select("Atlas")
    first_chat=p.c
    emit("Cont sintetic A · proiect Atlas · eligibilitate Free-tier (NU facturare).")
    with closing(sqlite3.connect(path)) as db:
        db.execute(store.SCHEMA)
        one=observation(p,1,"fixture-observer-a",T0,EXPIRY)
        record(p,db,1,one,T0)
        check_reverify(lookup(p,db,2,PRIMARY,T0),"INSUFFICIENT_INDEPENDENT_EVIDENCE")
        emit("Conversația 1: observator sintetic A, "+utc(T0)+"; o dovadă nu este suficientă.")

        new_chat(p,"Conversație demo 2 verificare")
        second_chat=p.c
        two=observation(p,2,"fixture-observer-b",T1,EXPIRY)
        record(p,db,3,two,T1)
        need(db.execute("SELECT COUNT(*) FROM proof_events").fetchone()==(2,))
        emit("Conversația 2: observator sintetic B, "+utc(T1)+"; dovadă independentă stocată.")

    # Real SQLite close/reopen followed by an actual new protected conversation.
    with closing(sqlite3.connect(path)) as db:
        new_chat(p,"Conversație demo 3 reutilizare")
        need(p.c not in (first_chat,second_chat))
        before=path.read_bytes()
        result=lookup(p,db,4,PRIMARY,T3)
        need((result.state,result.reason,result.independent_count)==
             ("REUSE_FACT","EXACT_VERIFIED_PROOFS",2))
        want=tuple(store.EvidenceMetadata(e.event_id,e.source,e.checked,e.expiry,e.provenance)
                   for e in (two,one))
        need(result.evidence==want and path.read_bytes()==before)
        emit("Conversația 3, după redeschidere și 3 zile simulate: REUSE_FACT.")
        emit("Același cont A / Atlas: Free-tier confirmat în exemplul sintetic; fără o a treia întrebare.")
        for item in result.evidence:
            emit("  "+item.source+": "+utc(item.checked)+"; valabil până la "+utc(item.expiry)+".")

        check_reverify(lookup(p,db,5,SECONDARY,T3),"MISSING_OR_INVALID_EVIDENCE")
        emit("Cont nou B: REVERIFY_SPECIFIC — nicio dovadă pentru acest cont.")
        p.select("Lumen")
        check_reverify(lookup(p,db,6,PRIMARY,T3),"MISSING_OR_INVALID_EVIDENCE")
        emit("Proiect Lumen: REVERIFY_SPECIFIC — dovada Atlas nu se transferă.")
        p.select("Atlas")

        check_reverify(lookup(p,db,7,PRIMARY,EXPIRY),"EXPIRED_OR_FUTURE_PROOF")
        emit("Expirare: REVERIFY_SPECIFIC — data de valabilitate a trecut.")
        three=observation(p,3,"fixture-observer-c",EXPIRY+1,EXPIRY+7*DAY)
        four=observation(p,4,"fixture-observer-d",EXPIRY+2,EXPIRY+7*DAY)
        record(p,db,8,three,three.checked)
        record(p,db,9,four,four.checked)
        renewed=lookup(p,db,10,PRIMARY,four.checked)
        need(renewed.state=="REUSE_FACT" and renewed.independent_count==2
             and {e.evidence_id for e in renewed.evidence}=={three.event_id,four.event_id})
        emit("Două observații noi, independente: reutilizare restabilită.")

        bad=observation(p,5,"fixture-observer-e",EXPIRY+3,EXPIRY+7*DAY,"CONTRADICTED")
        record(p,db,11,bad,bad.checked)
        check_reverify(lookup(p,db,12,PRIMARY,bad.checked),"CONFLICT_OR_INVALIDATION")
        emit("Contradicție: REVERIFY_SPECIFIC — dovada veche nu este folosită.")
        check_reverify(lookup(p,db,13,PRIMARY,bad.checked,enabled=False),"STOP_OR_OFF")
        p.stop()
        check_reverify(lookup(p,db,14,PRIMARY,bad.checked),"STOP_OR_OFF")
        emit("OFF / STOP: blocat; nu se cere și nu se execută verificarea acum.")
        need(db.execute("SELECT COUNT(*) FROM proof_events").fetchone()==(5,))
        emit("5 observații istorice păstrate; fără deducții de facturare și fără autoritate operațională.")


def main(argv=None):
    argv=sys.argv[1:] if argv is None else argv
    if (argv!=["--walkthrough"] or os.name!="posix" or os.geteuid()==0
            or not sys.flags.isolated or not sys.flags.no_site or not sys.dont_write_bytecode
            or "RSA_DATA" in os.environ
            or os.environ.get("NAZERA_SESSION_POLICY","restricted").strip().lower()!="restricted"):
        print("HOLD_PROOF_WALKTHROUGH",file=sys.stderr)
        return 3
    sys.path.insert(0,str(HERE))
    from controlled_project_preview import _deny_effects,_session
    sys.addaudithook(_deny_effects)
    try:
        if hasattr(sys.stdout,"reconfigure"):
            sys.stdout.reconfigure(encoding="utf-8")
        print("NAZERA · REUTILIZARE DOVEZI DEMO SINTETICĂ · HOLD_CURRENT_START")
        with _session() as p,tempfile.TemporaryDirectory(prefix="nz664-proof-",dir="/tmp") as name:
            run(p,Path(name)/"proof.sqlite",lambda item:print(item,flush=True))
        need(not Path(name).exists())
        print("PASS_PROOF_REUSE | TEMP_REMOVED | OPERATIONAL_AUTHORITY_FALSE")
        return 0
    except Exception:
        print("HOLD_PROOF_WALKTHROUGH",file=sys.stderr)
        return 3


if __name__=="__main__":
    raise SystemExit(main())
