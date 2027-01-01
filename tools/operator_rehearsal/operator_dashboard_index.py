"""One-command offline operator index; actual fixture generators, no START.

Creates only a new private /tmp folder with standalone relative pages and
a ZIP. Optional stdin is exactly validated NZ653/NZ656 readiness JSON;
without it the readiness page is explicitly synthetic. No arbitrary
source path, command, destination, provider, real profile or browser launch.
"""
from hashlib import sha256
from html import escape
from html.parser import HTMLParser
import json
import os
from pathlib import Path
import re
import selectors
import stat
import subprocess
import sys
import tempfile
import time
import zipfile

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
MAX_PAGE=256*1024
MAX_INPUT=16384
TIMEOUT=30
SOURCES={
 "controlled_project_visual_preview.py":"d832e679347eb6fef803784d5cc0bad94c7d702afa212bf632711026bdb1e767",
 "controlled_diagnostic_result_preview.py":"54792575f6d0fd53671182281cab3865300802a5525cd6b91882981dadbbcfce",
 "controlled_budget_planning_preview.py":"1cf69729efe693ded45b3c7329d238deb3cbdff528c3fcc0c03059c0d8000c0f",
 "operator_dashboard_director.py":"8e0e0ff7b25b689505fbea2876b8e4939674f2bd721e150667eb3586f8a485c1",
 "current_readiness_view.py":"b6c5a53f2ef71594537aa7473a5d250b861a4c22de63942d1f5b5d758d4ea193",
 "current_start_measurement.py":"83ce7ba1b05aa2d76b73dada62ae878a1526348aef256781aec34e3f98aa377d",
 "current_windows_target_preflight.py":"03a45c350257a29d8db6f46ca92b6acf622d3a30ede766e0fef9ca2af7bfdf40",
 "operator_trial_suite.py":"881ed64fdb276f2c52d5164b7eef987ee745dff4776ec5f011562d5b01cbce8c",
 "local_director_v2_walkthrough.py":"1ced8d30c606c33acf22b21282bd5bfca75fe3f664420487dd47bd50a7d9a6cc",
 "controlled_project_visual_preview.html":"4149ef5ba4a53e43e4e6470fe8daab27e762ea26bfd38e8601f234ff2cb24566",
 "controlled_project_visual_preview.js":"90c7491cbd384d29ba14ee2508f331963493e5620aad6a2f29f57699fab708c6",
 "controlled_diagnostic_result_preview.js":"5fa715fc878ca0d7f632d860cc3789cb9b6ca1cc6e4fec186ba422acdde4223a",
 "controlled_budget_planning_preview.js":"8e3e0726a549513a4a7680be1a240e4dbfdb45d129639c3f2e4586ffd7856479"}
PAGES=("index.html","proiecte.html","diagnostic.html","director.html","buget.html","pornire.html")
CHILDREN=(("proiecte.html","controlled_project_visual_preview.py"),
          ("diagnostic.html","controlled_diagnostic_result_preview.py"),
          ("director.html","operator_dashboard_director.py"),
          ("buget.html","controlled_budget_planning_preview.py"))


def need(x):
    if not x:raise ValueError("HOLD_OPERATOR_DASHBOARD")


def digest(raw):return sha256(raw).hexdigest()


def source(name):
    need(name in SOURCES)
    p=HERE/name;before=p.lstat()
    need(p.resolve()==p and stat.S_ISREG(before.st_mode) and before.st_nlink==1 and 0<before.st_size<=MAX_PAGE)
    raw=p.read_bytes()
    after=p.lstat()
    need((before.st_dev,before.st_ino,before.st_size,before.st_mtime_ns)==
         (after.st_dev,after.st_ino,after.st_size,after.st_mtime_ns) and digest(raw)==SOURCES[name])
    return p


def capture(name):
    # Reuse the audited child bootstrap and private environment contract
    # already used by the operator trial, not its fixed six-step evaluator.
    from operator_trial_suite import _BOOTSTRAP,_environment,_kill
    p=source(name);started=time.monotonic()
    with tempfile.TemporaryDirectory(prefix="nz694-child-",dir="/tmp") as name_dir:
        private=Path(name_dir);need(stat.S_IMODE(private.stat().st_mode)==0o700)
        proc=None
        try:
            proc=subprocess.Popen([sys.executable,"-I","-S","-B","-c",_BOOTSTRAP,str(p)],cwd=private,
              env=_environment(private),stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.PIPE,
              close_fds=True,start_new_session=True,umask=0o077)
            deadline=started+TIMEOUT;out={"stdout":bytearray(),"stderr":bytearray()}
            with selectors.DefaultSelector() as sel:
                for key,pipe in (("stdout",proc.stdout),("stderr",proc.stderr)):
                    os.set_blocking(pipe.fileno(),False);sel.register(pipe,selectors.EVENT_READ,key)
                while sel.get_map():
                    rem=deadline-time.monotonic();need(rem>0)
                    events=sel.select(rem);need(events)
                    for key,_ in events:
                        try:chunk=os.read(key.fd,8192)
                        except BlockingIOError:continue
                        if not chunk:sel.unregister(key.fileobj);continue
                        out[key.data].extend(chunk);need(sum(map(len,out.values()))<=MAX_PAGE)
            rem=deadline-time.monotonic();need(rem>0)
            need(proc.wait(timeout=rem)==0 and not out["stderr"])
            return bytes(out["stdout"])
        except BaseException:
            if proc is not None:_kill(proc)
            raise
        finally:
            if proc is not None:
                for pipe in (proc.stdout,proc.stderr):
                    if pipe is not None:pipe.close()


class LocalHTML(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=False);self.csp=[];self.links=[]
    def handle_starttag(self,tag,attrs):
        a=dict(attrs)
        need(len(a)==len(attrs) and tag not in ("iframe","object","embed","form","base")
             and not any(k.startswith('on') for k in a))
        if tag=="meta" and "http-equiv" in a:
            need(a["http-equiv"].lower()=="content-security-policy");self.csp.append(a.get("content",""))
        for k in ("src","srcset","href","action","formaction","poster","data"):
            if k in a:
                need(tag=="a" and k=="href" and a[k] in PAGES)
                self.links.append(a[k])


def validate_page(raw,filename):
    from controlled_project_visual_preview import _hash
    need(type(raw) is bytes and 0<len(raw)<=MAX_PAGE)
    text=raw.decode("utf-8","strict")
    need(text.lower().startswith("<!doctype html>") and "HOLD" in text and "\x00" not in text)
    parser=LocalHTML();parser.feed(text);parser.close()
    need(len(parser.csp)==1)
    csp=parser.csp[0]
    script=re.findall(r"<script>(.*?)</script>",text,re.S);style=re.findall(r"<style>(.*?)</style>",text,re.S)
    need(len(script)<=1 and len(style)==1)
    expected=("default-src 'none'; "+(("script-src '"+_hash(script[0])+"'; ") if script else "")+
      "style-src '"+_hash(style[0])+"'; connect-src 'none'; base-uri 'none'; form-action 'none'; object-src 'none'")
    need(csp==expected)
    if filename=="index.html":need(len(parser.links)==len(PAGES)-1 and set(parser.links)==set(PAGES)-{"index.html"})
    # Non-executable static pages must not contain unexpected scripts.
    if filename in ("index.html","director.html","pornire.html"):
        need("<script" not in text.lower())
    return text


def page(title,body):
    from controlled_project_visual_preview import _hash
    css=(ROOT/"static/style.css").read_text(encoding="utf-8")+"\nbody{display:block}main{max-width:980px}header{margin-bottom:26px}.dashboard-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(240px,1fr));gap:16px;margin:20px 0}.dashboard-card{background:var(--surface);border:1px solid var(--line);border-radius:14px;padding:20px}.dashboard-card h2{font-size:19px}.dashboard-card a{display:inline-block;margin-top:8px}.dashboard-card small{display:block;color:var(--muted);margin:8px 0}pre{white-space:pre-wrap;overflow-wrap:anywhere;font:13px/1.6 system-ui}"
    need("</style" not in css.lower())
    csp="default-src 'none'; style-src '"+_hash(css)+"'; connect-src 'none'; base-uri 'none'; form-action 'none'; object-src 'none'"
    return ("<!doctype html><html lang='ro'><head><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'>"
        '<meta http-equiv="Content-Security-Policy" content="'+csp+'"><title>'+escape(title)+'</title><style>'+css+
        '</style></head><body><main>'+body+'</main></body></html>').encode("utf-8")


def readiness(supplied):
    source("current_readiness_view.py")
    import current_readiness_view as v
    if supplied is None:
        reports={k:v.demo_report(k) for k in ("linux","windows")};label="Exemple sintetice, nu observații actuale. Windows fizic NOT_RUN."
    else:
        need(type(supplied) is dict and supplied.keys()=={"linux","windows"})
        reports=supplied;label="JSON-uri furnizate, validate ca schemă și pini; autenticitatea și actualitatea nu sunt dovedite."
    sections=[]
    for kind in ("linux","windows"):
        rendered=v.render(kind,reports[kind],synthetic=supplied is None)
        sections.append("<section class='dashboard-card'><h2>"+escape(kind.title())+"</h2><pre>"+escape(rendered)+"</pre></section>")
    return page("NAZERA · pornire HOLD","<header><span>NAZERA · preflight read-only</span><a href='index.html'>Înapoi la index</a></header>"
       "<h1>Pregătirea pornirii</h1><p class='project-read-status'>START HOLD · "+escape(label)+"</p>"+"".join(sections))


def index(supplied):
    cards=(
      ("1 · Proiecte și memorie","proiecte.html","Navighează Atlas/Lumen, fișiere și nota verificată. ⭐ selectează fragmentul; snapshotul nu salvează.","SNAPSHOT FIXTURE"),
      ("2 · Cercetare diagnostic","diagnostic.html","Atlas → Diagnostic G3-PLC. Verifică hash-ul și rezultatul NECONFIRMAT; nu este experiment pe hardware.","REPRODUS OFFLINE"),
      ("3 · Director LOCAL","director.html","Sumar real al cererii V2 pregătite; limite, zero utilizare, tokeni reali necunoscuți. Niciun prompt sau răspuns AI.","PREPARED_NOT_SENT"),
      ("4 · Buget adaptiv","buget.html","Scenarii specialist +3/+4, plafon total fix, rezervat vs observat sintetic și estimarea istorică.","ADVISORY / FIXTURE"),
      ("5 · Pregătirea pornirii","pornire.html","Separă paritatea sursei și prerechizitele native; următorul pas fără START.","JSON FURNIZAT · HOLD" if supplied else "DEMO · NOT_RUN"))
    body="<header><span class='eyebrow'>NAZERA · centru operator</span><span class='state waiting'>START HOLD</span></header><h1>Probe offline</h1><p class='project-read-status'>Acesta este un index local de demonstrații sintetice verificate. Nu este instalatorul, nu pornește produsul, nu accesează conturi sau furnizori și nu acordă autoritate operațională.</p><div class='dashboard-grid'>"
    for title,link,desc,status in cards:
        body+="<section class='dashboard-card'><h2>"+escape(title)+"</h2><small>"+escape(status)+"</small><p>"+escape(desc)+"</p><a href='"+link+"'>Deschide proba →</a></section>"
    body+="</div><p class='muted'>Fișiere autonome, fără resurse sau API la distanță. După extragere, păstrează toate paginile în același folder. Pentru Windows native și runtime real este necesară calificare separată. STOP persistent și producție: HOLD.</p>"
    return page("NAZERA · index operator offline",body)


def write_private(directory,name,raw):
    need(name in (*PAGES,"manifest.json"))
    path=directory/name
    with path.open("xb") as f:f.write(raw)
    need(stat.S_IMODE(path.stat().st_mode)==0o600 and path.read_bytes()==raw)


def build(supplied=None):
    for name in SOURCES:source(name)
    # Reject malformed supplied readiness before running any child.
    ready=readiness(supplied)
    outputs={name:capture(script) for name,script in CHILDREN}
    outputs["pornire.html"]=ready
    outputs["index.html"]=index(supplied is not None)
    for filename,raw in outputs.items():validate_page(raw,filename)
    out=Path(tempfile.mkdtemp(prefix="nazera-operator-dashboard-",dir="/tmp"))
    try:
        need(stat.S_IMODE(out.stat().st_mode)==0o700)
        for name in PAGES:write_private(out,name,outputs[name])
        manifest=json.dumps({"version":1,"operational_authority":False,"start":"HOLD_CURRENT_START",
            "files":[{"name":n,"size":len(outputs[n]),"sha256":digest(outputs[n])} for n in PAGES]},
            sort_keys=True,separators=(",",":"),ensure_ascii=True).encode()+b"\n"
        write_private(out,"manifest.json",manifest)
        archive=out/"nazera-operator-dashboard.zip"
        with archive.open("xb") as f,zipfile.ZipFile(f,"w",compression=zipfile.ZIP_DEFLATED) as z:
            for name in (*PAGES,"manifest.json"):z.write(out/name,name)
        with zipfile.ZipFile(archive) as z:
            need(z.namelist()==list((*PAGES,"manifest.json")) and z.testzip() is None
                 and all(z.read(n)==(out/n).read_bytes() for n in z.namelist()))
        need(stat.S_IMODE(archive.stat().st_mode)==0o600)
        return out,archive
    except BaseException:
        for name in (*PAGES,"manifest.json","nazera-operator-dashboard.zip"):
            p=out/name
            if p.exists():p.unlink()
        out.rmdir()
        raise


def main():
    if (sys.argv[1:] not in ([],["--readiness-json"]) or os.name!="posix" or os.geteuid()==0
        or not sys.flags.isolated or not sys.flags.no_site or not sys.dont_write_bytecode
        or "RSA_DATA" in os.environ or os.environ.get("NAZERA_SESSION_POLICY","restricted").strip().lower()!="restricted"):
        print("HOLD_OPERATOR_DASHBOARD",file=sys.stderr);return 3
    sys.path.insert(0,str(HERE))
    previous=os.umask(0o077)
    try:
        supplied=None
        if sys.argv[1:]:
            from current_readiness_view import unique
            raw=sys.stdin.buffer.read(MAX_INPUT+1);need(0<len(raw)<=MAX_INPUT)
            supplied=json.loads(raw.decode("utf-8","strict"),object_pairs_hook=unique)
        out,archive=build(supplied)
        print("PASS_OPERATOR_DASHBOARD | START_HOLD | OPERATIONAL_AUTHORITY_FALSE")
        print("Index:",out/"index.html")
        print("Arhivă:",archive)
        print("SHA256:",digest(archive.read_bytes()))
        return 0
    except Exception:
        print("HOLD_OPERATOR_DASHBOARD",file=sys.stderr);return 3
    finally:os.umask(previous)


if __name__=="__main__":raise SystemExit(main())
