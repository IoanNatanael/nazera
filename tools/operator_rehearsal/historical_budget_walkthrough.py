"""Actual in-memory historical budget advisory; no provider/model/permission."""
from dataclasses import replace
import os
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[2]
HERE=Path(__file__).resolve().parent


def need(ok):
    if not ok:
        raise ValueError("HOLD")


def run():
    from test_adaptive_history_estimator_fixture import Jobs, SCOPE, BASE
    jobs=Jobs()
    try:
        cases=((1,80,10),(2,90,15),(2,100,20),(3,150,20),(4,160,20))
        evidence=tuple(jobs.job(i,*case) for i,case in enumerate(cases,1))
        foreign=jobs.job(6,1,100,10,scope=replace(SCOPE,objective="research-check"))
        uncertain=jobs.job(7,1,100,10,state="uncertain")
        expired=jobs.job(8,1,100,10,expired=True)
        result=jobs.estimate(evidence+(foreign,uncertain,expired))
        need(result.status=="ADVISORY_ONLY" and (result.jobs,result.excluded)==(5,3))
        print("5 lucrări similare, finalizate sintetic; 3 excluse: alt obiectiv, incertă, expirată.")
        for label,metric in (("Observat P90",result.observed_p90),("Rezervat P90",result.reserved_p90),
                             ("Estimare propusă",result.planning_proposal),("Plafon existent neschimbat",result.unchanged_hard)):
            print(f"{label}: {metric.calls} apeluri / {metric.tokens} tokeni / {metric.seconds} s.")
        print("Timpul observat = durată de job; rezervat = suma timeout-urilor, nu deadline.")
        tight=jobs.estimate(evidence,replace(BASE,hard=replace(BASE.hard,calls=3)))
        need(tight.status=="HOLD_HARD_CAP" and not tight.cap_change)
        print("Plafon 3 apeluri: HOLD_HARD_CAP; istoricul nu mărește permisiunile.")
        few=jobs.estimate(evidence[:4])
        need(few.status=="INSUFFICIENT_EVIDENCE" and few.planning_proposal is None)
        print("Doar 4 lucrări: dovezi insuficiente; nu inventează estimare.")
        need(jobs.estimate(evidence,stop=True).reason=="STOP_OR_OFF")
        print("STOP/OFF: HOLD. Fără modificări de cote, învățare ori facturare.")
    finally:
        jobs.close()


def main():
    if (sys.argv[1:]!=["--walkthrough"] or os.name!="posix" or os.geteuid()==0
            or not sys.flags.isolated or not sys.flags.no_site or not sys.dont_write_bytecode
            or "RSA_DATA" in os.environ
            or os.environ.get("NAZERA_SESSION_POLICY","restricted").strip().lower()!="restricted"):
        print("HOLD_HISTORICAL_BUDGET",file=sys.stderr)
        return 3
    sys.path[:0]=[str(HERE),str(ROOT),str(ROOT/"tests")]
    from controlled_project_preview import _deny_effects
    sys.addaudithook(_deny_effects)
    try:
        if hasattr(sys.stdout,"reconfigure"):
            sys.stdout.reconfigure(encoding="utf-8")
        print("NAZERA · ESTIMARE ISTORICĂ DEMO SINTETICĂ · HOLD_CURRENT_START")
        run()
        print("PASS_HISTORY_BUDGET | SQLITE_MEMORY_CLOSED | OPERATIONAL_AUTHORITY_FALSE")
        return 0
    except Exception:
        print("HOLD_HISTORICAL_BUDGET",file=sys.stderr)
        return 3


if __name__=="__main__":
    raise SystemExit(main())
