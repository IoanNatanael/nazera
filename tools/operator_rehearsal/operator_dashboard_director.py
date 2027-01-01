"""Exact NZ679/NZ686 Director metadata page from an actual disposable fixture.

No raw request, proof, source IDs, model response or profile is emitted.
Uses the same deny-only synthetic app fixture as NZ689, not product START.
"""
from contextlib import ExitStack,redirect_stdout,redirect_stderr
from html import escape
import json
import os
from pathlib import Path
import sys
import tempfile
from unittest.mock import patch

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]


def need(x):
    if not x:raise ValueError("HOLD_DASHBOARD_DIRECTOR")


def build():
    from test_project_director_prepared_preview_fixture import Tests
    import project_director_prepared_preview_fixture as preview
    harness=Tests('test_metadata_only_from_real_prepared_ready_no_model')
    try:
        with harness.fixture() as (owner,args,*_):
            v,a=harness.make_view(owner,args)
            result=preview.preview(v,a)
            need(result.get("status")=="PREPARED_NOT_SENT" and result.get("operational_authority") is False
                 and preview.preview(v,a)==preview.hold())
            p=result["preview"]
            need(p["role"]=="director" and p["route"]=="local" and p["model"]=="fixture-inert"
                 and p["actual_token_count"]=="UNKNOWN" and p["transport_started"] is False
                 and p["cloud_export"] is False and p["billing_inference"] is False
                 and p["runtime_admission"]=="NOT_AUTHORIZED_NEW_PROTECTED_POLICY_REQUIRED")
            # Whitelist only numerical aggregate metadata; no scope/session,
            # prompt, hashes or receipt identities leave the fixture.
            keys=("input_bytes","overhead_tokens","input_limit","output_limit","context_window")
            data={k:p[k] for k in keys}
            need(all(type(v) is int and 0<=v<=8192 for v in data.values()))
            data["limits"]=dict(p["limits"]);data["used"]=dict(p["used"])
            need(data["limits"]=={"steps":4,"local":1,"cloud":0,"tool":1,"seconds":600}
                 and data["used"]=={"steps":0,"local":0,"cloud":0,"tool":0})
            return data
    finally:
        need(harness.doCleanups())


def render(data):
    from controlled_project_visual_preview import _hash
    css=(ROOT/"static/style.css").read_text(encoding="utf-8")+"\nbody{display:block}main{max-width:780px}.budget-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:12px}.budget-grid div{background:var(--surface);padding:14px;border-radius:10px}.budget-grid strong{display:block;font-size:19px}"
    need("</style" not in css.lower())
    rows=[("Rol / rută","Director / LOCAL"),("Model","fixture-inert (nerulat)"),
          ("Intrare · octeți UTF-8",data["input_bytes"]),("Overhead conservator",data["overhead_tokens"]),
          ("Cap intrare conservator",data["input_limit"]),("Limită ieșire",data["output_limit"]),
          ("Fereastră context",data["context_window"]),("Tokeni reali","Necunoscuți"),
          ("Apeluri locale","0 / "+str(data["limits"]["local"])),("Apeluri cloud","0 / 0"),
          ("Pași","0 / "+str(data["limits"]["steps"])),("Tool","0 / "+str(data["limits"]["tool"])),
          ("Durată maximă",str(data["limits"]["seconds"])+" s"),("Admitere runtime","NEAUTORIZATĂ")]
    row_html="".join("<div><small>"+escape(label)+"</small><strong>"+escape(str(value))+"</strong></div>" for label,value in rows)
    csp="default-src 'none'; style-src '"+_hash(css)+"'; connect-src 'none'; base-uri 'none'; form-action 'none'; object-src 'none'"
    return """<!doctype html><html lang="ro"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta http-equiv="Content-Security-Policy" content="@@CSP@@"><title>NAZERA · Director pregătit</title><style>@@CSS@@</style></head>
<body><main><header><span>NAZERA · fixture Director</span><a href="index.html">Înapoi la index</a></header><h1>Director LOCAL</h1><p class="project-read-status">PREPARED_NOT_SENT · cerere real pregătită în fixture NZ679, sumar autorizat separat NZ686. START HOLD. Niciun transport, model real, răspuns AI sau cost dedus.</p><div class="budget-grid">@@ROWS@@</div><p class="muted">Snapshot metadata citit din fixture și apoi închis. Nu reprezintă o sesiune live sau autorizație de runtime.</p></main></body></html>""".replace("@@CSP@@",csp).replace("@@CSS@@",css).replace("@@ROWS@@",row_html)


def main():
    if (len(sys.argv)!=1 or os.name!="posix" or os.geteuid()==0 or not sys.flags.isolated
        or not sys.flags.no_site or not sys.dont_write_bytecode or "RSA_DATA" in os.environ
        or os.environ.get("NAZERA_SESSION_POLICY","restricted").strip().lower()!="restricted"):
        print("HOLD_DASHBOARD_DIRECTOR",file=sys.stderr);return 3
    sys.path[:0]=[str(HERE),str(ROOT),str(ROOT/"tests")]
    from local_director_v2_walkthrough import _deny_effects,_denied,_Silent
    sys.addaudithook(_deny_effects)
    previous=os.umask(0o077)
    temp=None
    try:
        temp=tempfile.TemporaryDirectory(prefix="nz694-director-",dir="/tmp");home=Path(temp.name)
        env={"LANG":"C.UTF-8","LC_ALL":"C.UTF-8","TZ":"UTC","HOME":str(home),"NAZERA_SESSION_POLICY":"restricted",
             "TMPDIR":str(home),"XDG_CONFIG_HOME":str(home),"XDG_DATA_HOME":str(home),"XDG_CACHE_HOME":str(home)}
        with ExitStack() as stack:
            stack.enter_context(patch.dict(os.environ,env,clear=True))
            stack.enter_context(patch.object(tempfile,"tempdir",str(home)))
            import storage_paths,export_guard
            need(storage_paths._session_paths is None)
            for name in ("session_paths","user_data_root","workspace_data","migrate_workspace"):
                stack.enter_context(patch.object(storage_paths,name,side_effect=_denied))
            stack.enter_context(patch.object(export_guard,"known_secrets",side_effect=_denied))
            quiet=_Silent()
            with redirect_stdout(quiet),redirect_stderr(quiet):data=build()
            need(quiet.count==0 and storage_paths._session_paths is None)
        temp.cleanup();need(not home.exists())
        sys.stdout.buffer.write(render(data).encode("utf-8"));return 0
    except Exception:
        print("HOLD_DASHBOARD_DIRECTOR",file=sys.stderr);return 3
    finally:
        if temp is not None:temp.cleanup()
        os.umask(previous)


if __name__=="__main__":raise SystemExit(main())
