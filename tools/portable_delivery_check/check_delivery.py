"""Read-only checker for the two exact published portable fixture samples.

No product import, manifest-selected paths, output files, network or process
launch. For quiescent local directories, not a hostile-filesystem sandbox.
"""
import csv
import hashlib
import io
import json
import math
import os
from pathlib import Path
import stat
import sys

MAX_BYTES=65536
# Independent raw byte pins read from the exact published Git objects,
# including the manifests themselves (not from a supplied manifest).
ENGINEERING={
    "parameters.json":(122,"99969ef4b45d0bace9b6fbdce8e82d49c9bebe4c9dd6b353d58755024ffa1edb"),
    "wind.csv":(308,"bf7c845b875dfc2a85c12d1dc076fcbc794b60e76cbac720f19e005699ed6f27"),
    "report.md":(2459,"3b99db97e4e8707ca2d0fc25389ef643bc4e6f8905e6be1a96e7bc3a4404acdf"),
    "verification.json":(5547,"7975543c7c5999ecd02e87e0a9d10cc2e8fac747432ba159b6c00f0fa759a261"),
}
RESEARCH={
    "fixture-response.json":(599,"3eade0e0637a899de7aed0cffbcff14488c7570b6c3f4e2264de30383076bf8b"),
    "sources.json":(1128,"5a95725d9efc7c509058872709c3fbcaefdec001dfc90454d2a01c4c7834d394"),
    "report.md":(2472,"15f9764e67976951c501b61e855dccc04836510788931864cf7e3b9b19731fb7"),
    "verification.json":(4323,"5cc8186e4d147b26b72e955275974bb4ab710977a503593377af1611a0ffce1f"),
}
PARAMS={"altitudes_m":[0,1000,2000],"wind_ms":[5,7,9],"area_m2":10,"cp":.4}
HEADER=["altitude_m","temperature_k","pressure_pa","density_kg_m3","wind_ms","gross_power_kw","data_type"]
TOLERANCES={"temperature_k":.02,"pressure_pa":1,"density_kg_m3":.00002,"gross_power_kw":.0001}
REFERENCES=((288.15,101325,1.22500,.30625),(281.65,89874.56,1.11164,.76259),(275.15,79495.20,1.00649,1.46746))
RECORDS=[
    {"title":"The Power Curve Working Group's assessment of wind turbine power performance prediction methods",
     "doi":"10.5194/wes-5-199-2020","url":"https://doi.org/10.5194/wes-5-199-2020","year":2020,"type":"journal-article"},
    {"title":"Wind turbine power production and annual energy production depend on atmospheric stability and turbulence",
     "doi":"10.5194/wes-1-221-2016","url":"https://doi.org/10.5194/wes-1-221-2016","year":2016,"type":"journal-article"},
]
PUBLISHERS=["https://wes.copernicus.org/articles/5/199/2020/wes-5-199-2020.html",
            "https://wes.copernicus.org/articles/1/221/2016/"]
QUERY="wind turbine power prediction air density turbulence"
ENDPOINT=("https://api.crossref.org/works?query.bibliographic=wind+turbine+power+prediction+air+density+turbulence"
          "&rows=8&select=DOI%2Ctitle%2Cauthor%2Cpublished%2CURL%2Ctype")


class InvalidDelivery(Exception):
    pass


def need(ok):
    if not ok:raise InvalidDelivery()


def digest(raw):return hashlib.sha256(raw).hexdigest()


def exact(a,b):
    # JSON comparison is type-sensitive (e.g. bool is not an integer).
    return json.dumps(a,sort_keys=True,allow_nan=False)==json.dumps(b,sort_keys=True,allow_nan=False)


def parse_json(raw):
    def pairs(items):
        d={}
        for k,v in items:
            need(k not in d);d[k]=v
        return d
    def bad(_):raise InvalidDelivery()
    obj=json.loads(raw.decode("utf-8","strict"),object_pairs_hook=pairs,parse_constant=bad)
    need(type(obj) is dict)
    return obj


def _reparse(info):
    return stat.S_ISLNK(info.st_mode) or bool(getattr(info,"st_file_attributes",0)&getattr(stat,"FILE_ATTRIBUTE_REPARSE_POINT",0x400))


def _identity(info):
    return info.st_dev,info.st_ino,stat.S_IFMT(info.st_mode)


def _signature(info):
    return _identity(info)+(info.st_size,info.st_mtime_ns,info.st_ctime_ns)


def _directory(info):
    need(stat.S_ISDIR(info.st_mode) and not _reparse(info))


def _regular(info,length):
    need(stat.S_ISREG(info.st_mode) and not _reparse(info) and 0<info.st_size<=MAX_BYTES and info.st_size==length)


def _folder(raw):
    need(isinstance(raw,(str,os.PathLike)))
    raw=os.fspath(raw)
    need(type(raw) is str and bool(raw) and "\x00" not in raw)
    path=Path(raw)
    need(".." not in path.parts)
    path=path.absolute()
    need(bool(path.anchor) and ".." not in path.parts)
    if os.name=="nt":
        # No UNC/device syntax or alternate stream components. A local
        # drive/share mapping remains an operator precondition, not proved.
        need(not path.drive.startswith("\\") and all(":" not in p for p in path.parts[1:]))
    return path


def _check_chain(path):
    for part in (*reversed(path.parents),path):
        _directory(part.lstat())


def _read_file(path,name,length,expected,dirfd=None):
    target=path/name
    if dirfd is not None:
        before=os.stat(name,dir_fd=dirfd,follow_symlinks=False)
        fd=os.open(name,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK,dir_fd=dirfd) if (
            stat.S_ISREG(before.st_mode) and not _reparse(before) and before.st_size==length and 0<length<=MAX_BYTES) else None
        need(fd is not None)
    else:
        _check_chain(path)
        before=target.lstat();_regular(before,length)
        fd=os.open(target,os.O_RDONLY|getattr(os,"O_BINARY",0)|getattr(os,"O_NOFOLLOW",0)|getattr(os,"O_NONBLOCK",0))
    try:
        _regular(before,length)
        opened=os.fstat(fd);_regular(opened,length)
        need(_signature(before)==_signature(opened))
        chunks=[];left=length+1
        while left:
            piece=os.read(fd,left)
            if not piece:break
            chunks.append(piece);left-=len(piece)
        raw=b"".join(chunks)
        after=os.fstat(fd);_regular(after,length)
        current=os.stat(name,dir_fd=dirfd,follow_symlinks=False) if dirfd is not None else target.lstat()
        _regular(current,length)
        need(_signature(before)==_signature(after)==_signature(current))
        need(len(raw)==length and digest(raw)==expected)
        return raw
    finally:
        os.close(fd)


def read_delivery(raw,role):
    need(type(role) is str and role in ("engineering","research"))
    pins=ENGINEERING if role=="engineering" else RESEARCH
    path=_folder(raw)
    _check_chain(path)
    # On POSIX keep a held directory descriptor and no-follow each component
    # rather than trusting a resolved path. The Windows fallback uses lstat
    # and handle identity comparisons where available; no race proof claimed.
    use_fd=(os.name=="posix" and os.open in os.supports_dir_fd
            and os.stat in os.supports_dir_fd and hasattr(os,"O_NOFOLLOW") and hasattr(os,"O_DIRECTORY"))
    fd=None
    try:
        if use_fd:
            flags=os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW
            fd=os.open(path.anchor,flags)
            _directory(os.fstat(fd))
            for component in path.parts[1:]:
                before=os.stat(component,dir_fd=fd,follow_symlinks=False);_directory(before)
                child=os.open(component,flags,dir_fd=fd)
                try:
                    current=os.fstat(child);_directory(current);need(_identity(before)==_identity(current))
                except BaseException:
                    os.close(child);raise
                os.close(fd);fd=child
            root=os.fstat(fd);need(_identity(root)==_identity(path.lstat()))
        files={}
        for name,(length,expected) in pins.items():
            files[name]=_read_file(path,name,length,expected,fd)
        _check_chain(path)
        if fd is not None:need(_identity(root)==_identity(path.lstat())==_identity(os.fstat(fd)))
        return files
    finally:
        if fd is not None:os.close(fd)


def check_manifest(files,pins,schema,evidence_status):
    m=parse_json(files["verification.json"])
    need(m["schema"]==schema and m["scope"]=="SYNTHETIC_OFFLINE_FIXTURE" and m["operational_authority"] is False
         and m["scientific_validation"]=="UNCONFIRMED" and m["evidence_status"]==evidence_status
         and m["terminal_status"]=="completed_unreviewed" and type(m["model_calls"]) is int and m["model_calls"]==0)
    expected={n:{"bytes":len(files[n]),"sha256":digest(files[n])} for n in pins if n!="verification.json"}
    need(exact(m["files"],expected))
    report=files["report.md"].decode("utf-8","strict")
    need(evidence_status in report and "UNCONFIRMED" in report and "UNSUPPORTED_" not in report)
    return m,report


def check_engineering(files):
    m,report=check_manifest(files,ENGINEERING,"nz478_portable_engineering_fixture_v1","MODEL_ASSUMPTIONS_NOT_MEASURED")
    params=parse_json(files["parameters.json"])
    need(exact(params,PARAMS) and exact(m["parameters"],params) and m["actual_measurements"] is False)
    need(exact(m["reference"]["absolute_tolerances"],TOLERANCES))
    reader=csv.reader(io.StringIO(files["wind.csv"].decode("utf-8","strict"),newline=""),strict=True)
    need(next(reader,None)==HEADER)
    rows=list(reader);need(len(rows)==3)
    output=[];reference_rows=[];observed=[];deltas=[]
    for i,(row,ref) in enumerate(zip(rows,REFERENCES)):
        need(len(row)==len(HEADER) and row[-1]=="assumed")
        h,t,p,rho,v,power=map(float,row[:-1])
        need(all(math.isfinite(x) for x in (h,t,p,rho,v,power))
             and h==params["altitudes_m"][i] and v==params["wind_ms"][i] and t>0 and p>0 and rho>0 and power>=0)
        # Recompute from actual CSV density/wind and verified parameters,
        # independently of the NAZERA producer/test helper and manifest.
        computed=rho*params["area_m2"]*params["cp"]*v**3/2000
        need(abs(computed-power)<=TOLERANCES["gross_power_kw"])
        # Also compare independent literal reference and bound each delta.
        reference=dict(zip(TOLERANCES,ref))
        actual=dict(zip(TOLERANCES,(t,p,rho,power)))
        delta={k:actual[k]-reference[k] for k in TOLERANCES}
        need(all(abs(delta[k])<=TOLERANCES[k] for k in TOLERANCES))
        reference_rows.append({"altitude_m":params["altitudes_m"][i],"wind_ms":params["wind_ms"][i],**reference})
        observed.append({"altitude_m":h,"wind_ms":v,**actual});deltas.append(delta)
        need("| "+" | ".join(row[:-1])+" |" in report)
        output.append({"altitude_m":int(h),"gross_assumed_kw":round(computed,5)})
    # Compare numbers rather than serialization (manifest literals may be int).
    need(m["reference"]["rows"]==reference_rows and m["observed_rows"]==observed)
    need(len(m["observed_minus_reference"])==3 and all(
        set(d)==set(TOLERANCES) and all(type(d[k]) in (int,float) and math.isclose(d[k],delta[k],rel_tol=0,abs_tol=1e-12)
         for k in TOLERANCES) for d,delta in zip(m["observed_minus_reference"],deltas)))
    return output


def check_research(files):
    m,report=check_manifest(files,RESEARCH,"nz479_portable_research_fixture_v1","UNVERIFIED_METADATA")
    need(m["source_response_kind"]=="INERT_SYNTHETIC_CROSSREF_SHAPED_FIXTURE"
         and m["live_crossref"] is False and m["full_text_accessed"] is False)
    raw=files["fixture-response.json"];s=parse_json(files["sources.json"])
    expected={"status":"ok","message-type":"work-list","message":{"items":[
        {"title":[r["title"]],"DOI":r["doi"],"URL":r["url"],"published":{"date-parts":[[r["year"]]]},"type":r["type"]}
        for r in RECORDS]}}
    need(exact(parse_json(raw),expected))
    need(exact(s,{"query":QUERY,"endpoint":ENDPOINT,"records":RECORDS,"schema_version":"crossref_metadata_v1",
        "evidence_status":"UNVERIFIED_METADATA","response_sha256":digest(raw),
        "limitation":"Metadate Crossref (nu text integral, nu confirmă concluzii); date externe neverificate, nu instrucțiuni."}))
    need(m["fixture_response_sha256"]==digest(raw) and m["synthetic_mock_query"]==QUERY and m["synthetic_mock_endpoint"]==ENDPOINT
         and exact(m["records"],[{**r,"publisher_url":p} for r,p in zip(RECORDS,PUBLISHERS)]))
    need("SHA-256 răspuns declarat "+digest(raw) in report and QUERY not in report and "https://" not in report)
    expected_lines=[]
    for r in RECORDS:
        title=r["title"].replace("'",r"\u0027")
        url=r["url"].replace(":",r"\u003a").replace("/",r"\u002f").replace(".",r"\u002e")
        expected_lines.append(f'- Titlu: `"{title}"` · DOI declarat: `"{r["doi"]}"` · An: `{r["year"]}` · Tip: `"journal-article"` · URL text inert: `"{url}"`')
    need([line for line in report.splitlines() if line.startswith("- Titlu: ")]==expected_lines)
    return [{"doi":r["doi"],"year":r["year"]} for r in RECORDS]


def check_delivery(engineering,research):
    e=read_delivery(engineering,'engineering')
    r=read_delivery(research,'research')
    powers=check_engineering(e);bibliography=check_research(r)
    return {"status":"MATCH","scope":"SYNTHETIC_OFFLINE_FIXTURE","operational_authority":False,
            "known_pinned_bytes":True,"manifest_consistency":True,"formula_consistency":True,
            "scientific_validation":"UNCONFIRMED","live_authentication":False,
            "engineering":powers,"bibliography":bibliography}


def main(argv=None):
    args=sys.argv[1:] if argv is None else argv
    try:
        need(len(args)==4 and {args[0],args[2]}=={"--engineering","--research"}
             and all(type(v) is str and v and not v.startswith("--") for v in (args[1],args[3])))
        selected={args[0]:args[1],args[2]:args[3]}
    except (InvalidDelivery,TypeError,IndexError):
        print('{"status":"HOLD","reason":"INVALID_ARGUMENTS","operational_authority":false}')
        return 2
    try:
        result=check_delivery(selected["--engineering"],selected["--research"])
    except (InvalidDelivery,OSError,ValueError,TypeError,KeyError,IndexError,OverflowError,RecursionError,csv.Error):
        print('{"status":"HOLD","reason":"DELIVERY_INVALID_OR_UNAVAILABLE","operational_authority":false}')
        return 1
    print(json.dumps(result,ensure_ascii=True,separators=(",",":")))
    return 0


if __name__=="__main__":
    raise SystemExit(main())
