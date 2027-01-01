"""Actual current evaluator + independently approved historical context demo."""
import os
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[2]
HERE=Path(__file__).resolve().parent


def need(ok):
    if not ok:
        raise ValueError("HOLD")


def run():
    from test_adaptive_history_planning_bridge_fixture import current,baseline_for,five_jobs,evaluate
    from test_adaptive_history_estimator_fixture import Jobs
    from test_adaptive_resource_budget import account_change,quotas
    jobs=Jobs()
    try:
        s,p=current()
        base=baseline_for(s,p)
        receipts=five_jobs(jobs,base.scope)
        result=evaluate(jobs,s,p,base,receipts)
        need(result.status=="ADVISORY_CONTEXT_ONLY")
        d=result.current; h=result.historical
        print(f"Următorul apel Director: {d.estimated_calls} apel, {d.estimated_tokens} tokeni estimat, "
              f"timeout per apel {d.estimated_seconds}s (evaluator neschimbat).")
        print(f"Istoric: {h.jobs} lucrări similare, P90 observat {h.observed_p90.calls} apeluri / "
              f"{h.observed_p90.tokens} tokeni / {h.observed_p90.seconds}s durată de job.")
        print(f"P90 rezervat: {h.reserved_p90.calls} apeluri / {h.reserved_p90.tokens} tokeni / "
              f"{h.reserved_p90.seconds}s sumă timeout-uri, NU durata jobului.")
        f=h.planning_proposal; cap=h.unchanged_hard
        print(f"Plan consultativ: {f.calls} apeluri / {f.tokens} tokeni / {f.seconds}s; "
              f"rezervare conservatoare dacă ar fi admis: {result.full_token_reservation_if_planned} tokeni.")
        print(f"Plafon existent: {cap.calls} apeluri / {cap.tokens} tokeni / {cap.seconds}s; neschimbat.")
        few=evaluate(jobs,s,p,base,receipts[:4])
        need(few.status=="INSUFFICIENT_EVIDENCE" and few.historical.planning_proposal is None)
        print("Doar 4 lucrări: INSUFFICIENT_EVIDENCE, fără estimare istorică.")
        tight,p2=current(3)
        cap_hold=evaluate(jobs,tight,p2,baseline_for(tight,p2),receipts)
        need(cap_hold.status=="HOLD_HARD_CAP")
        print("Plafon 3 apeluri: HOLD_HARD_CAP, fără extindere implicită.")
        limited=account_change(s,"gemini",shared=quotas({"rpm":20,"rpd":100},{"rpm":18,"rpd":5}))
        q=evaluate(jobs,limited,p,baseline_for(limited,p),receipts)
        need(q.status=="HOLD_QUOTA")
        print("Fereastră comună cu numai 2 apeluri rămase: HOLD_QUOTA, fără adunarea cotelor.")
        need(evaluate(jobs,s,p,base,receipts,stop=True).reason=="STOP_OR_OFF")
        print("STOP/OFF: HOLD. Istoricul nu este permisiune de execuție.")
    finally:
        jobs.close()


def main():
    if (sys.argv[1:]!=["--walkthrough"] or os.name!="posix" or os.geteuid()==0
            or not sys.flags.isolated or not sys.flags.no_site or not sys.dont_write_bytecode
            or "RSA_DATA" in os.environ
            or os.environ.get("NAZERA_SESSION_POLICY","restricted").strip().lower()!="restricted"):
        print("HOLD_HISTORICAL_DIRECTOR",file=sys.stderr)
        return 3
    sys.path[:0]=[str(HERE),str(ROOT),str(ROOT/"tests")]
    from controlled_project_preview import _deny_effects
    sys.addaudithook(_deny_effects)
    try:
        if hasattr(sys.stdout,"reconfigure"):
            sys.stdout.reconfigure(encoding="utf-8")
        print("NAZERA · PLAN DIRECTOR CU ISTORIC DEMO SINTETIC · HOLD_CURRENT_START")
        run()
        print("PASS_HISTORICAL_DIRECTOR | SQLITE_MEMORY_CLOSED | OPERATIONAL_AUTHORITY_FALSE")
        return 0
    except Exception:
        print("HOLD_HISTORICAL_DIRECTOR",file=sys.stderr)
        return 3


if __name__=="__main__":
    raise SystemExit(main())
