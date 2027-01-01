"""Existing text skill registry, exact bundles and actual local context preview.

Only fixed synthetic nominations with existing independent fixture pins.
No skill installation, execution, model call, network, production eligibility
or license determination. Text stays untrusted data; output metadata only.
"""
from dataclasses import replace
import json
import os
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[2]
HERE=Path(__file__).resolve().parent


def need(ok):
    if not ok:
        raise ValueError("HOLD_SKILL_WALKTHROUGH")


def run(emit):
    import skill_registry as reg
    import project_skill_bundle as bundle
    import project_local_bundle_prompt as preview
    from test_skill_registry import RAW,CATALOG_PIN,host,request,review,budget,entries,find,rehash
    from test_project_skill_bundle import fixture as bundle_fixture,CASES
    from test_project_local_bundle_prompt_v2 import FullFramingTests
    from test_project_local_bundle_prompt import OBJECTIVE

    catalog=reg.list_catalog(RAW)
    need(catalog["status"]=="CATALOG_METADATA_ONLY" and catalog["catalog_sha256"]==CATALOG_PIN
         and len(catalog["inventory"])==10 and catalog["selection"] is None)
    inventory={r["skill_id"]:r for r in catalog["inventory"]}
    emit(f"Catalog original: 10 carduri TEXT_ONLY; SHA256 {catalog['catalog_sha256']}.")
    emit(f"Proveniență: ORIGINAL_NZ449_CANDIDATE · design {reg.DESIGN_COMMIT}.")
    emit("Licență: REVIEW_REQUIRED; evaluarea demo nu acordă drepturi de runtime.")

    # Stable AUTO selects one exact nominated topic with pre-frozen independent
    # review pins. It is not a semantic search over arbitrary goals.
    single=reg.select(RAW,review(),host(),request(),budget())
    need(single["status"]=="SELECTED_SYNTHETIC_DATA_ONLY"
         and single["selection"]["skill_id"]=="evidence-validation"
         and single["scripts"]=="NOT_AUTHORIZED")
    emit("AUTO, subiectul fix security-review: 1 candidat, evidence-validation; fără execuție.")

    for category in ("ENGINEERING","SOFTWARE","RESEARCH"):
        args=bundle_fixture(category)
        result=bundle.select_bundle(*args)
        wanted=tuple(n for n,_ in CASES[category])
        need(type(result) is bundle.SkillBundle and tuple(x.skill_id for x in result.sections)==wanted
             and result.operational_authority is False and result.admission=="NOT_AUTHORIZED"
             and result.runtime_eligibility=="NOT_VERIFIED" and result.actual_token_count=="UNKNOWN"
             and 1<=len(result.sections)<=3)
        emit(f"{category}: bundle {len(result.sections)} carduri, limită sintetică "
             f"{result.supplied_upper_sum}/{result.available} sloturi; tokeni reali necunoscuți.")
        for section in result.sections:
            meta=inventory[section.skill_id]
            need(section.manifest_sha256==meta["manifest_sha256"]
                 and section.content_sha256==meta["content_sha256"]
                 and section.license_status=="REVIEWED_SYNTHETIC_ONLY"
                 and section.kind=="UNTRUSTED_DATA_CANDIDATE")
            emit(f"  {section.skill_id} v{meta['version']} · {meta['scope']} · "
                 f"manifest {section.manifest_sha256} · conținut {section.content_sha256}")

    # Actual protected selected-project context builder V2, including exact
    # goal and local memory reads, current independent review and framing.
    # This calls existing fixture provisioning, not a second registry.
    harness=FullFramingTests("test_v01_engineering_two_equality")
    try:
        harness.setUp()
        for category,count,framing in (("ENGINEERING",2,663),("SOFTWARE",3,810),("RESEARCH",3,813)):
            with harness.fixture() as owner:
                args,wanted=harness.issue(owner,category,count,framing)
                before=owner.state()
                result=preview.preview_v2(*args)
                need(type(result) is preview.PreviewV2 and result.prompt==wanted
                     and result.operational_authority is False and result.cloud_export is False
                     and result.admission=="NOT_AUTHORIZED" and result.actual_token_count=="UNKNOWN"
                     and result.runtime_eligibility=="NOT_VERIFIED")
                parsed=json.loads(result.prompt)
                need(parsed["objective"]==OBJECTIVE and len(parsed["memory"])==3
                     and tuple(row[0] for row in parsed["skills"])==tuple(n for n,_ in CASES[category])
                     and "PEER_DRAFT_SENTINEL" not in result.prompt
                     and "PEER_MEMORY_SENTINEL" not in result.prompt
                     and owner.state()==before)
                emit(f"Context LOCAL selectat {category}: {count} carduri + 3 fragmente memorie; "
                     f"rezervă framing {framing}; fără export sau scriere.")
                if category=="ENGINEERING":
                    altered=list(args)
                    altered[2]=replace(args[2],conversation_id=owner.d)
                    need(preview.preview_v2(*altered)==preview.PreviewHold() and owner.state()==before)
                    emit("  Conversație străină: HOLD; fără conținut.")
                    owner.f.latch.set()
                    need(preview.preview_v2(*args)==preview.PreviewHold())
                    emit("  STOP: HOLD; fără context.")
        with harness.fixture() as owner:
            args,_=harness.issue(owner,"ENGINEERING",2,663,window=1024+128+2*512+663-1)
            before=owner.state()
            need(preview.preview_v2(*args)==preview.PreviewHold() and owner.state()==before)
            emit("Buget framing/carduri cu un slot insuficient: HOLD; fără trunchiere ascunsă.")
    finally:
        harness.doCleanups()

    missing=reg.select(RAW,review(),host(),request(skill_id="missing-skill"),budget())
    need(missing["status"]=="NO_MATCH" and missing["selection"] is None)
    emit("Skill inexistent: NO_MATCH; fără fallback.")
    wrong=reg.select(RAW,review(),host(),request(skill_id="python-review"),budget())
    need(wrong["status"]=="NO_MATCH" and wrong["selection"] is None)
    emit("Skill din alt domeniu: NO_MATCH; fără fallback.")
    altered=entries()
    row=find(altered)
    row["manifest"]["scripts"]=["synthetic-forbidden.py"]
    denied=reg.select(rehash(altered,row),review(),host(),request(),budget())
    need(denied["status"]=="HOLD" and denied["selection"] is None and denied["scripts"]=="NOT_AUTHORIZED")
    emit("Manifest cu script neautorizat: HOLD; niciun cod instalat/executat.")
    denied=reg.select(RAW,review(license_status="UNKNOWN"),host(),request(),budget())
    need(denied["status"]=="HOLD" and denied["selection"] is None)
    emit("Licență necunoscută: HOLD.")
    emit("Selecțiile sunt nominații text sintetice, nu selecție semantică de 550 skill-uri sau instalare.")


def main():
    if (sys.argv[1:]!=["--walkthrough"] or os.name!="posix" or os.geteuid()==0
            or not sys.flags.isolated or not sys.flags.no_site or not sys.dont_write_bytecode
            or "RSA_DATA" in os.environ
            or os.environ.get("NAZERA_SESSION_POLICY","restricted").strip().lower()!="restricted"):
        print("HOLD_SKILL_WALKTHROUGH",file=sys.stderr)
        return 3
    sys.path[:0]=[str(HERE),str(ROOT),str(ROOT/"tests")]
    from controlled_project_preview import _deny_effects
    sys.addaudithook(_deny_effects)
    previous=os.umask(0o077)
    try:
        if hasattr(sys.stdout,"reconfigure"):
            sys.stdout.reconfigure(encoding="utf-8")
        print("NAZERA · SELECȚIE SKILL-URI DEMO SINTETICĂ · HOLD_CURRENT_START")
        run(lambda item:print(item,flush=True))
        print("PASS_SKILL_SELECTION | LOCAL_DATA_ONLY | OPERATIONAL_AUTHORITY_FALSE")
        return 0
    except Exception:
        print("HOLD_SKILL_WALKTHROUGH",file=sys.stderr)
        return 3
    finally:
        os.umask(previous)


if __name__=="__main__":
    raise SystemExit(main())
