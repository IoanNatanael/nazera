"""Existing hybrid selection, exact PUBLIC advisory and synthetic quota ledger.

No provider access, transport, model discovery or inference. Fixed independent
synthetic proof builders from existing validated fixtures; all routes are
example names, not claims about current models or real free eligibility.
Actual quota reservation is on an isolated disposable fixture only and is not
a usable receipt or operational authority.
"""
from dataclasses import replace
import os
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[2]
HERE=Path(__file__).resolve().parent


def need(ok):
    if not ok:
        raise ValueError("HOLD_PROVIDER_ROUTER")


def run(emit):
    import adaptive_resource_budget as b
    import hybrid_director as hybrid
    from test_hybrid_director import cases,approval,SOURCE,GOAL
    from test_adaptive_resource_budget import h,grant_pin,approved,fixture,execution,NOW,LOCAL
    from test_multi_provider_scoped_budget import G1,G2,Q1,Q2,intent,make,reserve,state
    from test_scoped_cloud_budget import fixture as quota_fixture

    def choose(proofs,*,data="PUBLIC",offline=False,now=NOW):
        a=approval(NOW,proofs,data=data,offline=offline)
        result=hybrid.select(a,proofs,enabled=True,now=now)
        need(result.operational_authority is False)
        return result

    # Narrow exact selected PUBLIC path with independent export/source/goal
    # pins and original fixed one-call grant, not generic cloud selection.
    _,proofs=cases((G1,),now=NOW,limits=b.MissionLimits(4,0,1,1,600))
    proof=proofs[0]
    g=grant_pin(replace(proof.snapshot.grant,cloud_data=("PUBLIC",)))
    p=replace(proof.proposal,grant_sha256=g.grant_sha256)
    s=replace(proof.snapshot,grant=g,approved_next=p)
    proof=replace(proof,snapshot=s,proposal=p)
    public=b.SelectedPublicAdvisory("SELECTED_SYNTHETIC_GEMINI_PUBLIC_V1",s.project_id,s.mission_id,
        s.checkpoint_sha256,g.grant_sha256,s.inventory_sha256,p.payload_sha256,h(GOAL),
        h("synthetic explicit export"),SOURCE,s.accounts[0].account_id,s.accounts[0].config_sha256,
        2000,6096,NOW+30)
    a=approval(NOW,(proof,),data="PUBLIC")
    chosen=hybrid.select_selected_public(a,(proof,),public,enabled=True,now=NOW)
    d=b.evaluate_selected_public(s,p,public)
    need(chosen.status=="SYNTHETIC_CHOSEN" and chosen.route==G1 and not chosen.operational_authority
         and d.status=="ADVISORY_CONTINUE" and d.route==G1 and d.hard_remaining.grant_calls==1
         and d.hard_remaining.grant_tokens==32768)
    emit(f"PUBLIC explicit, export aprobat: {chosen.route} (exemplu sintetic).")
    emit(f"  Estimare: {chosen.estimated_calls} apel / {chosen.estimated_tokens} tokeni / "
         f"{chosen.estimated_seconds}s timeout; grant fix: 1 apel / 32768 tokeni.")
    denied=hybrid.select_selected_public(approval(NOW,(proof,),data="PRIVATE"),(proof,),public,
                                        enabled=True,now=NOW)
    need(denied.status=="HOLD")
    emit("Același export cu date PRIVATE: HOLD, fără cloud.")

    _,pool=cases((G1,Q1,LOCAL),now=NOW)
    need(choose(pool,data="PRIVATE").route==LOCAL and choose(pool,offline=True).route==LOCAL)
    emit("Pool aprobat, PRIVATE sau offline: LOCAL, fără export.")
    need(choose(pool).route==G1)
    emit("Pool PUBLIC, înainte de orice efect: Gemini selectat din dovezile fixe.")
    def altered(changes, names=(G1,Q1,LOCAL)):
        _,ps=cases(names,now=NOW,transform=lambda snap:replace(snap,routes=tuple(
            replace(r,**changes) if r.route_id==G1 else r for r in snap.routes)))
        return ps
    need(choose(altered({"eligible":False})).route==Q1)
    emit("Gemini indisponibil înainte de apel: alt model FREE aprobat poate fi ales (Groq sintetic).")
    for changes,label in (({"zero_price":None},"preț necunoscut"),
                          ({"zero_price":False},"preț nenul"),
                          ({"eligible":False},"indisponibil"),
                          ({"expires":NOW},"dovadă expirată")):
        need(choose(altered(changes,(G1,))).status=="HOLD")
        emit(f"Ruta unică, {label}: HOLD.")
    need(choose(pool,now=NOW+31).status=="HOLD")
    emit("Aprobarea întregului pool expirată: HOLD.")

    # Existing evaluator still refuses a prospective continuation after an
    # uncertain attempt, even when another route has fresh positive proof.
    rows=(execution("director",1,"uncertain example",G1,1,state="uncertain"),)
    s,p=fixture(rows,role="director",ordinal=1,requested=Q1,director=Q1,
                route_ids=(G1,Q1,LOCAL))
    blocked=b.evaluate(s,p)
    need(blocked.reason=="UNCERTAIN" and blocked.route is None)
    emit("După rezultat UNCERTAIN: evaluatorul refuză altă rută; fără fallback/replay.")

    # Actual existing scoped quota fixture (not production). Same-account
    # Gemini models share one window; independent Groq can use its own
    # approved window but both consume the same project/mission aggregate.
    with quota_fixture() as (identity,_,now):
        common=dict(project_calls=2,project_tokens=600,mission_calls=2,mission_tokens=600)
        g1=intent(now,"pool-first",route=G1,shared={"rpm":1},account_windows={"rpm":1},**common)
        g2=intent(now,"pool-same-account",route=G2,shared={"rpm":1},account_windows={"rpm":1},**common)
        q1=intent(now,"pool-other-provider",route=Q1,shared={"rpm":1},account_windows={"rpm":1},**common)
        extra=intent(now,"pool-unspent-independent",route=Q2,account="independent",group="independent",
                     shared={"rpm":1},account_windows={"rpm":1},**common)
        binding=make(identity,now,(g1,g2,q1,extra))
        first=reserve(binding,g1)
        need(first.status=="SYNTHETIC_RESERVED" and not first.operational_authority)
        before=state(identity)
        need(len(before[1])==len(before[2])==1 and before[1][0][2]==100)
        second=reserve(binding,g2)
        need(second.status=="HOLD" and state(identity)==before)
        emit("SQLite quota: primul model Gemini rezervat sintetic; al doilea pe același cont: HOLD.")
        emit("  Fereastră comună/cont: 1/1 consumat; două modele NU înseamnă două cote.")
        third=reserve(binding,q1)
        need(third.status=="SYNTHETIC_RESERVED" and not third.operational_authority)
        after=state(identity)
        need(len(after[1])==len(after[2])==2 and [row[2] for row in after[1]]==[100,300])
        need(reserve(binding,g1).status=="HOLD" and state(identity)==after)
        emit("  Groq independent: rezervare sintetică permisă; proiect total 2/2 apeluri.")
        emit("  Limite: Gemini input 100, Groq input+output 300; proiect total superior 600/600.")
        need(reserve(binding,extra).status=="HOLD" and state(identity)==after)
        emit("  Cont separat cu cotă disponibilă: HOLD la plafonul global 2/2.")
        emit("  Repetarea primei rezervări: HOLD, fără rând suplimentar.")
    need(not Path(identity.profile).exists())
    emit("Date, prețuri și ferestre strict sintetice; nicio eligibilitate de producție dovedită.")


def main():
    if (sys.argv[1:]!=["--walkthrough"] or os.name!="posix" or os.geteuid()==0
            or not sys.flags.isolated or not sys.flags.no_site or not sys.dont_write_bytecode
            or "RSA_DATA" in os.environ
            or os.environ.get("NAZERA_SESSION_POLICY","restricted").strip().lower()!="restricted"):
        print("HOLD_PROVIDER_ROUTER",file=sys.stderr)
        return 3
    sys.path[:0]=[str(HERE),str(ROOT),str(ROOT/"tests")]
    from controlled_project_preview import _deny_effects
    sys.addaudithook(_deny_effects)
    previous_umask=os.umask(0o077)
    try:
        if hasattr(sys.stdout,"reconfigure"):
            sys.stdout.reconfigure(encoding="utf-8")
        print("NAZERA · ROUTER MODELE FREE DEMO SINTETIC · HOLD_CURRENT_START")
        run(lambda item:print(item,flush=True))
        print("PASS_PROVIDER_ROUTER | TEMP_FIXTURE_CLOSED | OPERATIONAL_AUTHORITY_FALSE")
        return 0
    except Exception:
        print("HOLD_PROVIDER_ROUTER",file=sys.stderr)
        return 3
    finally:
        os.umask(previous_umask)


if __name__=="__main__":
    raise SystemExit(main())
