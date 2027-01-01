"""NZ794 v2 build a read-only Windows preflight ZIP, not an installer or launcher.

Explicit trusted source pins, exact canonical archive, and reviewed verifier
root. New private output only. No product imports, network, startup, or admin.
"""
import argparse
import hashlib
import hmac
import io
import json
import os
from pathlib import Path
import re
import stat
import sys
import zipfile
import zlib

ROOT=Path(__file__).resolve().parents[2]
MAX_BUNDLE=24*1024*1024
VERIFIER_PINS={
    "tools/operator_rehearsal/independent_windows_target_preflight_v2.py":"aa1fec9da0c8962d04221959555fa7c13f9894afc8175044965167753f4b5e12",
    "tools/operator_rehearsal/current_install_preflight_v2.py":"064afed398b480390dd3ca2f0441770c837b1ba5fe9e69d194b5dd6eeede163e",
    "tools/operator_rehearsal/current_windows_target_preflight.py":"03a45c350257a29d8db6f46ca92b6acf622d3a30ede766e0fef9ca2af7bfdf40",
    "tools/operator_rehearsal/current_windows_preflight_nz695.py":"3b122e209c4cc85ad6b88a9d44487771ae7e0cdcee8529fb0b138406fd222a1b",
    "tools/operator_rehearsal/current_install_preflight.py":"ff2ddb8acea8b29130bc8f9be205e02bd5f5992f3f0ece03f8d1d425ad52a1f8",
    "tools/restricted_demo/native.py":"377eab1b783604b01cedf6738cabb50effd858f1dafe8cf071fafdc5ddc589e4",
    "tools/restricted_demo/run_demo.py":"f453b9e37c091c293f067de7b49d8b5660fca44f233445e1cce123dd0dfd8866",
    "app.py":"f90d1a8612d24b05a98021ca008e2b29e5d8fe97d6f0d7e6d6ebc4daa510bc55",
    "project_file_import_rehearsal.py":"f0b5ae6501150737152f436ababbb2108c06003586a7ef3d7361d7fbd8161f93",
    "project_file_import_rehearsal_fixture.py":"7ed8eb0786a3d3c2468217de890159fc9c836362305c05eed9805472b3a170eb",
    "tools/operator_rehearsal/run_import.py":"9a7a3783c86d295437c1658cdbdb8d31a652840b8a26daf55776770524a14645",
}
MANIFEST_NAME="NAZERA-source-manifest.json"
CMD_NAME="VERIFICA-NAZERA.cmd"
README_NAME="CITESTE-VERIFICARE.txt"


class Hold(ValueError):pass


def need(ok):
    if not ok:raise Hold("HOLD_WINDOWS_PREFLIGHT_BUNDLE")


def _hex(value,width):
    return type(value) is str and re.fullmatch(r"[a-f0-9]{%d}"%width,value) is not None and value!="0"*width


def _sha(raw):return hashlib.sha256(raw).hexdigest()


def _overlaps(a,b):
    x,y=tuple(p.casefold() for p in a.parts),tuple(p.casefold() for p in b.parts)
    return x[:len(y)]==y or y[:len(x)]==x


def _verifier(check,stage,root_arg):
    root=check._local_absolute(root_arg)
    check._parents(root);check._directory(root.lstat());stage._mount_local(root)
    need(root.resolve()==root)
    files={}
    for name,pin in VERIFIER_PINS.items():
        path=root/name;check._parents(path)
        need(not (path.parent/"__pycache__").exists())
        digest,raw=check._read(path,1024*1024,keep=True)
        need(bool(raw) and hmac.compare_digest(digest,pin))
        files["verifier/"+name]=raw
    return root,files


def _manifest(check,path,commit,tree,digest):
    check._parents(path)
    observed,raw=check._read(path,check.MAX_MANIFEST,keep=True)
    check._parents(path)
    need(hmac.compare_digest(observed,digest))
    files,_=check._manifest(raw)
    metadata=json.loads(raw)
    need((metadata["commit"],metadata["tree"])==(commit,tree))
    return raw,files


def _cmd(commit,tree,digest):
    need(_hex(commit,40) and _hex(tree,40) and _hex(digest,64))
    # No PATH lookup or install-on-demand Python launcher. Operator supplies
    # an already installed, trusted absolute python.exe path in ordinary CMD.
    lines=["@echo off","setlocal DisableDelayedExpansion",
           'if "%~1"=="" goto usage','if not "%~2"=="" goto usage',
           'if /I not "%~nx1"=="python.exe" goto usage',
           'if /I not "%~f1"=="%~1" goto usage',
           'set "NAZERA_VERIFY_PYTHON=%~1"',
           'if not "%NAZERA_VERIFY_PYTHON:~1,2%"==":\\" goto usage',
           'if not exist "%NAZERA_VERIFY_PYTHON%" goto usage',
           '"%NAZERA_VERIFY_PYTHON%" -I -S -B "%~dp0verifier\\tools\\operator_rehearsal\\independent_windows_target_preflight_v2.py" '
           ' --distribution "%~dp0source" --manifest "%~dp0'+MANIFEST_NAME+'"'
           ' --commit '+commit+' --tree '+tree+' --manifest-sha256 '+digest,
           'exit /b %errorlevel%',':usage',
           'echo Usage: VERIFICA-NAZERA.cmd "C:\\Path\\To\\Installed\\python.exe"',
           'echo Read-only preflight; no automatic Python installation or startup.', 'exit /b 3']
    return ("\r\n".join(lines)+"\r\n").encode("ascii")


def _readme(commit,tree,digest,count):
    text=f"""NAZERA — verificare read-only pe laptop, NU instalare / NU pornire.

1. Verifică digestul ZIP primit separat, apoi extrage într-un director NOU,
   local, de exemplu C:\\NZ-VERIFICARE. Nu suprascrie instalări/profiluri.
2. În CMD normal (nu administrator), folosește un Python CPython 3.12–3.14
   deja instalat, de încredere, cu cale absolută. De exemplu:
   C:\\NZ-VERIFICARE\\VERIFICA-NAZERA.cmd "C:\\Python313\\python.exe"
   Dacă Python nu există, oprește-te; această comandă nu îl instalează.
3. Nu activa RSA_DATA și nu modifica setări de sistem. Nu rula START.bat,
   app.py, run_demo.py sau alte fișiere incluse drept sursă verificată.
   Nu muta fișiere din verifier/ în source/ sau invers.

Pachetele sunt distincte: source/ = {count} fișiere exacte; verifier/ = {len(VERIFIER_PINS)}
fișiere ale verificatorului revizuit și dependențele sale istorice. Numai
verificatorul independent este punct de intrare; nu lansa dependențele.
Manifestul este extern ambelor. Pinii trebuie comparați cu cei comunicați
independent de editor/coordonator; hashul din același ZIP NU este semnătură.
Commit: {commit}
Tree: {tree}
Manifest SHA-256: {digest}

Comanda execută numai verificatorul read-only cu pinii de mai sus. Câmpul
JSON next indică pasul de verificare potrivit blocajului, nu o aprobare.
Exit 3 este intenționat chiar la MATCH: START și RC3 rămân HOLD, autoritate false.
Pe Windows poate observa token non-elevated, console, DACL pe sursa existentă
și snapshot numeric port 8773; nu deschide port, nu pornește produsul, nu
instalează, nu creează profil, nu modifică setări. Nu termina procese automat.
Pe Linux: verificare sursă numai, Windows nativ NOT_RUN.
Profil nou, lock-uri, izolare fără egress, browser, pairing, STOP persistent
și consimțământ live necesită calificare separată. Fără chei, plată sau model.
"""
    return text.replace("\n","\r\n").encode("utf-8")


class _BoundedZip(io.BytesIO):
    def write(self,data):
        need(self.tell()+len(data)<=MAX_BUNDLE)
        return super().write(data)


def _zip(check,stage,files):
    expected={name:(len(raw),_sha(raw)) for name,raw in files.items()}
    buffer=_BoundedZip()
    with zipfile.ZipFile(buffer,"w",compression=zipfile.ZIP_DEFLATED,compresslevel=9,allowZip64=False) as archive:
        for name,raw in sorted(files.items()):
            check._path_parts(name)
            compressor=zlib.compressobj(9,zlib.DEFLATED,-15)
            compressed=compressor.compress(raw)+compressor.flush()
            info=zipfile.ZipInfo(name,(1980,1,1,0,0,0));info.create_system=3;info.external_attr=0o100644<<16
            info.compress_type=(zipfile.ZIP_STORED if len(raw)>stage.MAX_RATIO*max(1,len(compressed)) else zipfile.ZIP_DEFLATED)
            archive.writestr(info,raw,compresslevel=9)
    payload=buffer.getvalue();need(len(payload)<=MAX_BUNDLE)
    # Existing strict framing/parser and SHA oracle also validate this output,
    # with a separately constructed expected inventory (fixed extra names).
    stream=io.BytesIO(payload);offset=stage._eocd(stream,len(payload),len(expected))
    with zipfile.ZipFile(stream,"r") as archive:
        entries=stage._zip_inventory(check,archive,stream,expected,offset)
        for name in sorted(expected):stage._verify_member(archive,entries[name],expected[name])
    return payload


def _write(check,stage,output,payload,on_attempted,on_created):
    oldmask=os.umask(0o077)
    try:
        with stage._absolute_dir(output.parent) as parent:
            parent_id=stage._id(os.fstat(parent))
            need(parent_id==stage._id(output.parent.lstat()) and os.fstat(parent).st_uid==os.geteuid()
                 and not os.fstat(parent).st_mode&0o022)
            on_attempted()
            fd=None
            try:
                try:
                    fd=os.open(output.name,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600,dir_fd=parent)
                except FileExistsError:raise Hold("HOLD_OUTPUT_EXISTS") from None
                # The assigned descriptor is already inside its cleanup
                # boundary, including interruption before this callback.
                on_created()
                before=os.fstat(fd);need(stat.S_ISREG(before.st_mode) and before.st_nlink==1
                                         and before.st_uid==os.geteuid() and stat.S_IMODE(before.st_mode)==0o600)
                view=memoryview(payload)
                while view:
                    count=os.write(fd,view);need(0<count<=len(view));view=view[count:]
                os.fsync(fd);final=os.fstat(fd)
                need(stage._id(final)==stage._id(before) and final.st_nlink==1 and final.st_size==len(payload)
                     and final.st_uid==os.geteuid() and stat.S_IMODE(final.st_mode)==0o600)
                digest,raw=check._read(output,MAX_BUNDLE,keep=True)
                need(raw==payload and digest==_sha(payload) and stage._id(output.lstat())==stage._id(final)
                     and stage._id(output.parent.lstat())==parent_id)
            finally:
                if fd is not None:os.close(fd)
    finally:os.umask(oldmask)


def build(archive_arg,manifest_arg,commit,tree,digest,verifier_arg,output_arg):
    base={"start":"HOLD_CURRENT_START","rc3":"HOLD_NO_LIVE_QUALIFICATION","operational_authority":False,
          "launch":"NOT_STARTED","windows_native":"NOT_RUN","signature":"NOT_VERIFIED"}
    attempted=False;created=False;phase="PRECHECK"
    def mark_attempt():
        nonlocal attempted
        attempted=True
    def mark():
        nonlocal created
        created=True
    try:
        sys.path.insert(0,str(ROOT))
        from tools.operator_rehearsal import current_install_preflight_v2 as check,stage_portable_source as stage
        need(stage._platform() and _hex(commit,40) and _hex(tree,40) and _hex(digest,64))
        archive,manifest,output=stage._paths(check,archive_arg,manifest_arg,output_arg)
        need(output.suffix.lower()==".zip")
        verifier=check._local_absolute(verifier_arg)
        need(not any(_overlaps(verifier,p) for p in (archive,manifest,output)))
        phase="VERIFIER_AND_EXTERNAL_MANIFEST"
        _,verified=_verifier(check,stage,verifier_arg)
        raw_manifest,expected=_manifest(check,manifest,commit,tree,digest)
        phase="SOURCE_ZIP_INVENTORY_AND_CONTENT"
        with stage._archive(check,archive) as (stream,size,current):
            offset=stage._eocd(stream,size,len(expected))
            with zipfile.ZipFile(stream,"r") as source:
                entries=stage._zip_inventory(check,source,stream,expected,offset)
                files={}
                for name in sorted(expected):
                    stage._verify_member(source,entries[name],expected[name])
                    length,sha=expected[name]
                    with source.open(entries[name]) as member:raw=member.read(length+1)
                    need(len(raw)==length and hmac.compare_digest(_sha(raw),sha))
                    files["source/"+name]=raw
            current()
            files.update(verified)
            files[MANIFEST_NAME]=raw_manifest;files[CMD_NAME]=_cmd(commit,tree,digest)
            files[README_NAME]=_readme(commit,tree,digest,len(expected))
            need(len(files)==len(expected)+len(VERIFIER_PINS)+3)
            phase="BUNDLE_FRAMING_AND_CONTENT_CHECK"
            payload=_zip(check,stage,files)
            current();need(_manifest(check,manifest,commit,tree,digest)==(raw_manifest,expected)
                           and _verifier(check,stage,verifier_arg)[1]==verified)
            phase="EXCLUSIVE_OUTPUT_AND_READBACK"
            _write(check,stage,output,payload,mark_attempt,mark)
            current();need(_manifest(check,manifest,commit,tree,digest)==(raw_manifest,expected)
                           and _verifier(check,stage,verifier_arg)[1]==verified)
        return {**base,"status":"WINDOWS_READ_ONLY_PREFLIGHT_BUNDLE_CREATED","commit":commit,"tree":tree,
                "manifest_sha256":digest,"source_files":len(expected),"verifier_files":len(verified),
                "bundle_files":len(files),"bundle_bytes":len(payload),"bundle_sha256":_sha(payload),
                "atomicity":"NO_CRASH_ATOMICITY_CLAIM"}
    except (Exception,KeyboardInterrupt) as exc:
        conflict=type(exc) is Hold and str(exc)=="HOLD_OUTPUT_EXISTS"
        status=("HOLD_PARTIAL_OUTPUT_RETAINED" if created else
                "HOLD_OUTPUT_CREATION_UNCONFIRMED_NO_RETRY" if attempted and not conflict else "HOLD_NO_OUTPUT_CREATED")
        return {**base,"status":status,
                "phase":phase,"cleanup":"NO_AUTOMATIC_DELETION"}


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__,allow_abbrev=False)
    for name in ("archive","manifest","commit","tree","manifest-sha256","verifier-root","output"):
        parser.add_argument("--"+name,required=True)
    args=parser.parse_args(argv)
    sys.path.insert(0,str(ROOT))
    from tools.operator_rehearsal import stage_portable_source as stage
    sys.addaudithook(stage._audit)
    result=build(args.archive,args.manifest,args.commit,args.tree,args.manifest_sha256,args.verifier_root,args.output)
    print(json.dumps(result,sort_keys=True))
    return 0 if result["status"]=="WINDOWS_READ_ONLY_PREFLIGHT_BUNDLE_CREATED" else 3


if __name__=="__main__":raise SystemExit(main())
