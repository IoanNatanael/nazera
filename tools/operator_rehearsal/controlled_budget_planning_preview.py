"""Standalone synthetic budget UI from real typed V2 and history fixtures."""
from dataclasses import asdict,replace
import json
import os
from pathlib import Path
import sys
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]

def need(x):
    if not x:raise ValueError("HOLD")
def snapshot():
    import adaptive_resource_budget as b
    import adaptive_extension_admission_fixture as v
    from test_adaptive_extension_admission_fixture import Journey
    from test_adaptive_resource_budget import fixture,GEM,GEM2,LOCAL
    from test_adaptive_history_estimator_fixture import Jobs,SCOPE,BASE
    def state(j):
        rows=j.fixture.rows();a=j.fixture.accounting()
        need(len(rows)==a[0]==a[1] and len({r.execution_id for r in rows})==len(rows)
             and all(r.state=="succeeded" for r in rows))
        return {"director":sum(r.role=="director" for r in rows),"specialist":sum(r.role=="delegate" for r in rows),
                "total_calls":a[1],"reserved_tokens":a[2],"observed_tokens":a[3]}
    def base(j):
        for i in (1,2):
            for role in ("director","delegate"):need(j.step(role,i)==v.Result("QUALIFIED_FIXTURE_STEP"))
        return state(j)
    scenarios=[]
    for added in (3,4):
        j=Journey(added)
        try:
            original=j.fixture._initial;stages=[base(j)]
            need(j.arm()==v.Result("PLAN_ARMED_FIXTURE"))
            soft=False
            for i in range(3,3+added):
                if i==5:
                    s,p,_=j.inputs("director",i);decision=b.evaluate(s,p)
                    need(decision.status=="PARTIAL_HOLD" and decision.reason=="SOFT_LIMIT");soft=True
                for role in ("director","delegate"):need(j.step(role,i)==v.Result("QUALIFIED_FIXTURE_STEP"))
                stages.append(state(j))
            done=state(j);need(j.step("director",3+added)==v.Result("HOLD") and state(j)==done and soft)
            j.fixture.stop();need(j.step("director",3+added)==v.Result("HOLD") and state(j)==done)
            need(j.fixture._initial is original and original.grant.calls==j.cap)
            scenarios.append({"project":original.project_id,"mission":original.mission_id,"additional":added,
             "global_cap":original.grant.calls,"global_token_cap":original.grant.tokens,"stages":stages,
             "plan":"PLAN_ARMED_FIXTURE","v1":"SOFT_LIMIT","extra":"HOLD","stop":"HOLD","cap_change":False})
        finally:j.close()
    class Tight(Journey):
        def __init__(self):
            self.n=4;self.cap=10;self.plan=None
            s,_=fixture((),role="director",ordinal=1,requested=LOCAL,route_ids=(GEM,GEM2,LOCAL),grant_calls=10)
            self.fixture=v.Fixture(s)
    tight=Tight()
    try:
        before=base(tight);need(tight.arm()==v.Result("HOLD") and state(tight)==before)
        denial={"requested_additional":4,"global_cap":tight.cap,"would_need":12,"retained_calls":before["total_calls"],"status":"HOLD"}
    finally:tight.close()
    jobs=Jobs()
    try:
        cases=((1,80,10),(2,90,15),(2,100,20),(3,150,20),(4,160,20))
        evidence=tuple(jobs.job(i,*case) for i,case in enumerate(cases,1))
        foreign=jobs.job(6,1,100,10,scope=replace(SCOPE,objective="research-check"))
        uncertain=jobs.job(7,1,100,10,state="uncertain");expired=jobs.job(8,1,100,10,expired=True)
        result=jobs.estimate(evidence+(foreign,uncertain,expired))
        need(result.status=="ADVISORY_ONLY" and (result.jobs,result.excluded)==(5,3)
             and result.unchanged_hard==BASE.hard and result.cap_change is False and result.operational_authority is False)
        restricted=jobs.estimate(evidence,replace(BASE,hard=replace(BASE.hard,calls=3)))
        need(restricted.status=="HOLD_HARD_CAP" and not restricted.cap_change)
        history={"project":SCOPE.project,"jobs":result.jobs,"excluded":result.excluded,
         "observed":asdict(result.observed_p90),"reserved":asdict(result.reserved_p90),"proposal":asdict(result.planning_proposal),
         "hard":asdict(result.unchanged_hard),"status":result.status,"tight_status":restricted.status,"cap_change":False}
    finally:jobs.close()
    return {"version":"budget_planning_visual_fixture_v1","scope":"ISOLATED_SYNTHETIC","production_admission":False,
            "operational_authority":False,"provider_usage":"NOT_RUN","scenarios":scenarios,"denial":denial,"history":history}

def render(d):
    from controlled_project_visual_preview import _hash
    raw=json.dumps(d,ensure_ascii=True,separators=(",",":")).replace("<","\\u003c").replace(">","\\u003e").replace("&","\\u0026")
    script="const budgetFixtureData="+raw+";\n"+(HERE/"controlled_budget_planning_preview.js").read_text()
    css=(ROOT/"static/style.css").read_text()+"\nbody{display:block}main{max-width:880px}.budget-table{width:100%;border-collapse:collapse}.budget-table th,.budget-table td{text-align:left;padding:8px;border-bottom:1px solid var(--line);font-size:13px}.budget-box{overflow:auto}.budget-box button{margin:5px}"
    need("</script" not in script.lower() and "</style" not in css.lower())
    csp="default-src 'none'; script-src '"+_hash(script)+"'; style-src '"+_hash(css)+"'; connect-src 'none'; base-uri 'none'; form-action 'none'; object-src 'none'"
    return """<!doctype html><html lang="ro"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta http-equiv="Content-Security-Policy" content="@@CSP@@"><title>NAZERA · buget fixture</title><style>@@CSS@@</style></head><body><main>
<header><span>NAZERA · Director și specialist</span><button id="stop" type="button">STOP preview</button></header>
<h1>Buget adaptiv · fixture sintetic</h1><p class="project-read-status">START HOLD · Fără apeluri la modele, furnizori, prețuri sau cotă reală. Observațiile sunt sintetice; registrele SQLite demonstrative sunt închise.</p>
<div class="budget-box"><button id="scenario3" type="button">Extensie +3</button><button id="scenario4" type="button">Extensie +4</button><button id="history" type="button">Estimare istorică</button></div>
<section class="project-draft-panel"><h2 id="heading">Alege un scenariu</h2><button id="inspect" type="button" disabled>Verifică sumarul selectat</button><p id="status" role="status">Fără selecție.</p><div id="rows" class="budget-box"></div></section>
<p class="muted">STOP local în această pagină; nu este STOP persistent. Fixture-ul și estimarea nu acordă permisiuni.</p>
<script>@@SCRIPT@@</script></main></body></html>""".replace("@@CSP@@",csp).replace("@@CSS@@",css).replace("@@SCRIPT@@",script)

def main():
    if (len(sys.argv)!=1 or os.name!="posix" or os.geteuid()==0 or not sys.flags.isolated or not sys.flags.no_site or not sys.dont_write_bytecode
        or "RSA_DATA" in os.environ or os.environ.get("NAZERA_SESSION_POLICY","restricted").strip().lower()!="restricted"):
        print("HOLD_BUDGET_PLANNING_PREVIEW",file=sys.stderr);return 3
    sys.path[:0]=[str(HERE),str(ROOT),str(ROOT/"tests")]
    from controlled_project_preview import _deny_effects
    sys.addaudithook(_deny_effects)
    try:sys.stdout.buffer.write(render(snapshot()).encode("utf-8"));return 0
    except Exception:print("HOLD_BUDGET_PLANNING_PREVIEW",file=sys.stderr);return 3
if __name__=="__main__":raise SystemExit(main())
