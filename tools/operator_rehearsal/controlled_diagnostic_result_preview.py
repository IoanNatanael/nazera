"""Offline selected-project diagnostic result preview from exact NZ674 source.

No selected historical research HTTP contract is repurposed: it pins a
different fixed bibliographic artifact set. This separate static snapshot
uses actual protected fixture history/file readback; never a mission run.
"""
from dataclasses import asdict
from hashlib import sha256
import importlib.util
import json
import os
from pathlib import Path
import sys
import uuid

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
EXAMPLE=ROOT/"docs/examples/nz532-g3-plc-reference"
SOURCE_SHA="f21edd18d7f0c78d618f7157e5efb96c3657dd59e530c20d150112955ab1373e"
REPORT_SHA="c1c988e96cf2a40747990327dda440febd894614704646769b08101e90801e9b"
NAME="diagnostic_results.md"


def need(value):
    if not value:raise ValueError("HOLD_DIAGNOSTIC_RESULT")


def experiment():
    source=EXAMPLE/"diagnostic_experiment.py"
    need(sha256(source.read_bytes()).hexdigest()==SOURCE_SHA)
    spec=importlib.util.spec_from_file_location("nz674_exact_diagnostic",source)
    module=importlib.util.module_from_spec(spec);sys.modules[spec.name]=module
    spec.loader.exec_module(module)
    raw=module.report().encode("utf-8")
    need(len(raw)<=8192 and sha256(raw).hexdigest()==REPORT_SHA
         and raw==(EXAMPLE/NAME).read_bytes() and sha256(source.read_bytes()).hexdigest()==SOURCE_SHA)
    runs=module.generate(module.HOLDOUT_SEEDS)
    pairs=module.predict_pair(runs)
    a,b=(module.metrics(runs,v) for v in zip(*pairs));ci=module.paired_ci(runs,pairs)
    values={"known":a["known"],"correct_a":a["correct"],"correct_b":b["correct"],
        "accuracy_a":round(100*a["accuracy"],1),"accuracy_b":round(100*b["accuracy"],1),
        "ci_low_pp":round(100*ci[0],1),"ci_high_pp":round(100*ci[1],1),
        "congestion_a":round(100*a["per_class"]["congestie"]["recall"],1),
        "congestion_b":round(100*b["per_class"]["congestie"]["recall"],1),
        "coverage_a":round(100*a["coverage"],1),"coverage_b":round(100*b["coverage"],1),
        "holdout_sha256":module.digest(runs)}
    need(ci[0]<=0<=ci[1] and "NECONFIRMAT" in raw.decode() and
         values["congestion_b"]<values["congestion_a"])
    return raw,values


def attach(preview,snapshot,raw,values):
    preview.select("Atlas")
    conversation=preview.store.create_conversation(preview.p,"Diagnostic G3-PLC")
    preview.c=conversation.id
    preview.store.append_message(preview.p,preview.c,conversation.revision,
        "Rezultat diagnostic sintetic: raportul de experiment se verifică separat.")
    current,messages=preview.history()
    need(current.id==preview.c and current.project_id==preview.p)
    root,_=preview.files["Atlas"]
    path=root/NAME
    with path.open("xb") as f:f.write(raw)
    owner,directory,rev=preview._tree_ticket()
    listing=preview.tree.list_directory(owner,directory,preview.p,preview.c,rev,"")
    need(type(listing) is preview.tree.FileTree and listing.operational_authority is False)
    entry,=tuple(e for e in listing.entries if e.name==NAME)
    need(entry.size==len(raw))
    appro=preview.text.FileTextApproval(uuid.uuid4().hex,uuid.uuid4().hex,owner,directory,NAME,
        preview.independent_leaf(path),REPORT_SHA)
    result=preview.text.preview(preview.FileOwner(appro,preview.boundary),appro,
        preview.p,preview.c,rev,"",NAME)
    need(type(result) is preview.text.FileTextPreview and result.operational_authority is False
         and result.text.encode("utf-8")==raw and result.size==len(raw) and not preview.f.latch.is_set())
    atlas,=tuple(p for p in snapshot["projects"] if p["id"]==preview.p)
    atlas["conversations"].append({"id":current.id,"name":current.name,"revision":current.revision,
                                  "messages":[asdict(m) for m in messages]})
    snapshot["diagnostic"]={"project":preview.p,"conversation":preview.c,"revision":current.revision,
      "artifact":{"name":NAME,"sha256":REPORT_SHA,"size":len(raw),"text":result.text},
      "source_sha256":SOURCE_SHA,"metrics":values,"status":"NECONFIRMAT",
      "domain":"SYNTHETIC_DIAGNOSTIC_ONLY","operational_authority":False}
    return snapshot


def render(snapshot):
    from controlled_project_visual_preview import _hash
    data=json.dumps(snapshot,ensure_ascii=True,separators=(",",":")).replace("<","\\u003c").replace(">","\\u003e").replace("&","\\u0026")
    script="const visualFixtureData = "+data+";\n"+"\n".join(p.read_text(encoding="utf-8") for p in (
      ROOT/"static/memory_pin_selection.js",ROOT/"static/memory_pin_fixture_ui.js",
      HERE/"controlled_diagnostic_result_preview.js",HERE/"controlled_project_visual_preview.js"))
    css=(ROOT/"static/style.css").read_text(encoding="utf-8")+"\nbody.visual-preview aside{gap:12px;overflow:auto}#diagnostic-report{white-space:pre-wrap;overflow-wrap:anywhere;max-height:380px;overflow:auto;font:13px/1.5 system-ui}"
    need("</script" not in script.lower() and "</style" not in css.lower())
    csp="default-src 'none'; script-src '"+_hash(script)+"'; style-src '"+_hash(css)+"'; connect-src 'none'; base-uri 'none'; form-action 'none'; object-src 'none'"
    template=(HERE/"controlled_project_visual_preview.html").read_text(encoding="utf-8")
    insertion="""<section class="project-draft-panel" id="diagnostic-card" hidden><h2>Rezultat cercetare · diagnostic sintetic</h2><p class="muted">Rezultat reprodus offline, nu hardware sau misiune executată.</p><button id="diagnostic-verify" type="button">Verifică raportul selectat</button><p id="diagnostic-status" role="status"></p><p id="diagnostic-provenance" class="muted"></p><pre id="diagnostic-report" hidden></pre></section>"""
    anchor='<section class="project-draft-panel" id="preview-pin-card" hidden>'
    need(template.count(anchor)==1)
    template=template.replace(anchor,insertion+"\n"+anchor)
    return template.replace("@@CSP@@",csp).replace("@@STYLE@@",css).replace("@@SCRIPT@@",script)


def main():
    if (len(sys.argv)!=1 or os.name!="posix" or os.geteuid()==0 or not sys.flags.isolated
        or not sys.flags.no_site or not sys.dont_write_bytecode or "RSA_DATA" in os.environ
        or os.environ.get("NAZERA_SESSION_POLICY","restricted").strip().lower()!="restricted"):
        print("HOLD_DIAGNOSTIC_RESULT",file=sys.stderr);return 3
    sys.path.insert(0,str(HERE))
    from controlled_project_preview import _deny_effects,_session
    from controlled_project_visual_preview import _snapshot
    sys.addaudithook(_deny_effects)
    try:
        # Exact safe source executes offline; its report is actual output.
        raw,values=experiment()
        with _session() as preview:
            snapshot=attach(preview,_snapshot(preview),raw,values)
        sys.stdout.buffer.write(render(snapshot).encode("utf-8"));return 0
    except Exception:
        print("HOLD_DIAGNOSTIC_RESULT",file=sys.stderr);return 3


if __name__=="__main__":raise SystemExit(main())
