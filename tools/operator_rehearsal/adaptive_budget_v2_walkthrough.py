"""Actual synthetic V2 extension fixture walkthrough; no production authority.

Reuses NZ677 typed admission/receipt and its synthetic test scenario builder,
not a new evaluator or alternate runtime. SQLite in-memory only, actual
reserve/dispatch/finalize and receipt transaction; synthetic observations.
"""
import os
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[2]
HERE=Path(__file__).resolve().parent


def need(condition):
    if not condition:
        raise ValueError("HOLD_BUDGET_V2_WALKTHROUGH")


def run(emit):
    import adaptive_resource_budget as b
    import adaptive_extension_admission_fixture as v2
    from test_adaptive_extension_admission_fixture import Journey
    from test_adaptive_resource_budget import fixture,account_change,quotas,LOCAL,GEM,GEM2

    def initial(j):
        for i in (1,2):
            for role in ("director","delegate"):
                need(j.step(role,i)==v2.Result("QUALIFIED_FIXTURE_STEP"))
        need(j.fixture.accounting()==(4,4,131072,400))

    for additional in (3,4):
        j=Journey(additional)
        try:
            emit(f"Scenariu +{additional}: plafon inițial FIX {j.cap} apeluri totale, "
                 f"{j.cap*32768} tokeni rezervați.")
            initial(j)
            emit("  Inițial: 2 Director + 2 specialist = 4 apeluri; 2 dovezi parțiale.")
            need(j.arm()==v2.Result("PLAN_ARMED_FIXTURE"))
            emit(f"  Operator demo aprobă planul +{additional}; plafonul global rămâne {j.cap}.")
            for i in range(3,3+additional):
                if i==5:
                    s,p,_=j.inputs("director",i)
                    decision=b.evaluate(s,p)
                    need(decision.status=="PARTIAL_HOLD" and decision.reason=="SOFT_LIMIT")
                    emit("  V1: tentativa pentru specialist 5 rămâne SOFT_LIMIT.")
                for role in ("director","delegate"):
                    need(j.step(role,i)==v2.Result("QUALIFIED_FIXTURE_STEP"))
                actual=j.fixture.accounting()
                need(actual==(2*i,2*i,2*i*32768,2*i*100))
                emit(f"  V2 fixture: specialist {i}, Director {i}; SQLite {actual[1]}/{j.cap} apeluri, "
                     f"{actual[2]} tokeni rezervați.")
            rows=j.fixture.rows()
            need(len(rows)==j.cap and len({r.execution_id for r in rows})==j.cap
                 and sum(r.role=="delegate" for r in rows)==2+additional
                 and all(r.state=="succeeded" for r in rows))
            before=j.fixture.accounting()
            need(j.step("director",3+additional)==v2.Result("HOLD") and j.fixture.accounting()==before)
            emit(f"  Rezultat: 2→{2+additional} specialist; {before[1]}/{j.cap} apeluri, "
                 f"{before[2]} rezervați / {before[3]} tokeni observați sintetic.")
            emit("  Încă un apel: HOLD; nicio depășire și nicio restituire implicită.")
        finally:
            j.close()

    # Fixed original grant of 10 total cannot accommodate +4, independent
    # claim of more allowances never raises the real original cap.
    class TightJourney(Journey):
        def __init__(self):
            self.n=4
            self.cap=10
            self.plan=None
            s,_=fixture((),role="director",ordinal=1,requested=LOCAL,route_ids=(GEM,GEM2,LOCAL),
                        grant_calls=self.cap)
            self.fixture=v2.Fixture(s)
    tight=TightJourney()
    try:
        initial(tight)
        before=tight.fixture.accounting()
        need(tight.arm()==v2.Result("HOLD") and tight.fixture.accounting()==before)
        emit("Plafon global 10: +4 ar cere 12 apeluri totale. HOLD; rămân 4 rezervări.")
    finally:
        tight.close()

    quota=Journey(4)
    try:
        initial(quota)
        need(quota.arm()==v2.Result("PLAN_ARMED_FIXTURE"))
        need(quota.step("director",3)==v2.Result("QUALIFIED_FIXTURE_STEP"))
        s,p,req=quota.inputs("delegate",3)
        # Exact same shared limits, but fresh observation shows exhaustion.
        s=account_change(s,"gemini",shared=quotas({"rpm":20,"rpd":10},{"rpm":2,"rpd":10}))
        consent,state=quota.intent(s,p,req)
        before=quota.fixture.accounting()
        need(quota.fixture.execute(s,p,req,consent,lambda:state)==v2.Result("HOLD")
             and quota.fixture.accounting()==before)
        need(quota.step("delegate",3,GEM2)==v2.Result("HOLD"))
        emit("Fereastră comună: 10/10 consumate în observația sintetică. HOLD; "
             "nu se adaugă alte cote și nu se schimbă modelul/contul.")
        quota.fixture.stop()
        need(quota.step("delegate",3)==v2.Result("HOLD") and quota.fixture.accounting()==before)
        emit("STOP activ: HOLD; nicio rezervare nouă.")
    finally:
        quota.close()

    uncertain=Journey(4)
    try:
        initial(uncertain)
        need(uncertain.arm()==v2.Result("PLAN_ARMED_FIXTURE"))
        s,p,req=uncertain.inputs("director",3)
        consent,state=uncertain.intent(s,p,req)
        result=uncertain.fixture.execute(s,p,req,consent,lambda:state,synthetic_uncertain=True)
        need(result==v2.Result("UNCERTAIN_FIXTURE"))
        before=uncertain.fixture.accounting()
        need(before==(5,5,163840,500) and uncertain.step("delegate",3)==v2.Result("HOLD")
             and uncertain.fixture.accounting()==before)
        emit("Rezultat incert: UNCERTAIN; rămân 5 apeluri și 163840 tokeni rezervați. "
             "Continuare automată refuzată.")
    finally:
        uncertain.close()
    emit("Fără model, furnizor, facturare, fallback plătit sau admitere în producție.")


def main(argv=None):
    argv=sys.argv[1:] if argv is None else argv
    if (argv!=["--walkthrough"] or os.name!="posix" or os.geteuid()==0
            or not sys.flags.isolated or not sys.flags.no_site or not sys.dont_write_bytecode
            or "RSA_DATA" in os.environ
            or os.environ.get("NAZERA_SESSION_POLICY","restricted").strip().lower()!="restricted"):
        print("HOLD_BUDGET_V2_WALKTHROUGH",file=sys.stderr)
        return 3
    sys.path[:0]=[str(HERE),str(ROOT),str(ROOT/"tests")]
    from controlled_project_preview import _deny_effects
    sys.addaudithook(_deny_effects)
    try:
        if hasattr(sys.stdout,"reconfigure"):
            sys.stdout.reconfigure(encoding="utf-8")
        print("NAZERA · EXTENSIE BUGET V2 DEMO SINTETIC · HOLD_CURRENT_START")
        run(lambda item:print(item,flush=True))
        print("PASS_BUDGET_V2_FIXTURE | SQLITE_MEMORY_CLOSED | PRODUCTION_ADMISSION_FALSE")
        return 0
    except Exception:
        print("HOLD_BUDGET_V2_WALKTHROUGH",file=sys.stderr)
        return 3


if __name__=="__main__":
    raise SystemExit(main())
