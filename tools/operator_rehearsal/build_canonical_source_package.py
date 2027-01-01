"""Reproducible canonical ZIP+manifest from an explicit local SHA-1 Git tree.

Only already-authorized public/synthetic source, no checkout/refs/history,
remote, credentials, profile, launch or push. Independent exact commit/tree
are mandatory. Newly created private output; no overwrite or auto deletion.
"""
import argparse
from contextlib import contextmanager
import hashlib
import io
import json
import os
from pathlib import Path
import re
import select
import signal
import stat
import subprocess
import sys
import tempfile
import time
import zipfile
import zlib

ROOT=Path(__file__).resolve().parents[2]
MAX_TREE_BYTES=1024*1024
MAX_TREE_METADATA=8*1024*1024
TIMEOUT=45


class Hold(ValueError):
    pass


def need(ok):
    if not ok:raise Hold("HOLD_CANONICAL_PACKAGE")


def _oid(value):
    return type(value) is str and re.fullmatch(r"[a-f0-9]{40}",value) is not None and value!="0"*40


def _object_hash(kind,data):
    return hashlib.sha1(kind.encode()+b" "+str(len(data)).encode()+b"\0"+data,
                        usedforsecurity=False).hexdigest()


def _sha(data):
    return hashlib.sha256(data).hexdigest()


def _git_executable():
    path=Path("/usr/bin/git")
    real=path.resolve(strict=True)
    s=real.stat()
    need(stat.S_ISREG(s.st_mode) and s.st_uid!=os.geteuid()
         and not s.st_mode&(0o022|stat.S_ISUID|stat.S_ISGID))
    for parent in real.parents:
        if parent==Path(parent.anchor):continue
        info=parent.lstat()
        need(stat.S_ISDIR(info.st_mode) and info.st_uid!=os.geteuid() and not info.st_mode&0o022)
    return str(real)


def _paths(check,stage,repo_arg,output_arg):
    repo,output=map(check._local_absolute,(repo_arg,output_arg))
    for path in (repo,repo/".git",repo/".git"/"objects",output.parent):
        check._parents(path);check._directory(path.lstat());stage._mount_local(path)
        need(path.resolve()==path)
    gitdir=repo/".git";objects=gitdir/"objects"
    # Isolated metadata below never reads repo config/refs. Reject known
    # alternate object stores; never inspect a worktree or unrelated refs.
    for path in (objects/"info",objects/"pack"):
        try:check._directory(path.lstat())
        except FileNotFoundError:pass
    for path in (gitdir/"commondir",objects/"info"/"alternates",objects/"info"/"http-alternates"):
        try:path.lstat()
        except FileNotFoundError:pass
        else:raise Hold("HOLD_ALTERNATE_OBJECT_STORE")
    need(output!=repo and repo not in output.parents and output not in repo.parents
         and output!=ROOT and ROOT not in output.parents and output not in ROOT.parents
         and all(p.casefold() not in stage.RESERVED_PARENT for p in output.parent.parts)
         and output.name.casefold() not in stage.RESERVED_PARENT and check._segment(output.name))
    try:output.lstat()
    except FileNotFoundError:pass
    else:raise Hold("HOLD_OUTPUT_EXISTS")
    info=output.parent.lstat()
    need(info.st_uid==os.geteuid() and not info.st_mode&0o022)
    return objects,output


class _Batch:
    def __init__(self,process):
        self.p=process;self.buffer=bytearray();self.deadline=time.monotonic()+TIMEOUT
    def _fill(self):
        remaining=self.deadline-time.monotonic()
        need(remaining>0 and select.select([self.p.stdout],[],[],remaining)[0])
        data=os.read(self.p.stdout.fileno(),65536)
        need(data);self.buffer.extend(data)
    def line(self):
        while b"\n" not in self.buffer:
            need(len(self.buffer)<=128);self._fill()
        end=self.buffer.index(10)
        need(end<=128)
        raw=bytes(self.buffer[:end]);del self.buffer[:end+1]
        return raw
    def exact(self,n):
        while len(self.buffer)<n:self._fill()
        raw=bytes(self.buffer[:n]);del self.buffer[:n]
        return raw
    def object(self,oid,kind,cap):
        need(_oid(oid) and kind in ("commit","tree","blob"))
        request=oid.encode()+b"\n"
        need(self.p.stdin.write(request)==len(request));self.p.stdin.flush()
        header=self.line().split(b" ")
        need(len(header)==3 and header[0]==oid.encode() and header[1]==kind.encode()
             and re.fullmatch(rb"0|[1-9][0-9]{0,8}",header[2]))
        size=int(header[2]);need(0<=size<=cap)
        raw=self.exact(size);need(self.exact(1)==b"\n" and _object_hash(kind,raw)==oid)
        return raw


@contextmanager
def _batch(objects):
    # Avoid reading source repo's config, hooks, refs, credentials, or
    # worktree. A private minimal Git dir points only at existing objects.
    with tempfile.TemporaryDirectory(prefix="nz691-git-",dir="/tmp") as name:
        root=Path(name);(root/"objects").mkdir();(root/"refs").mkdir()
        (root/"HEAD").write_bytes(b"ref: refs/heads/unused\n")
        (root/"config").write_bytes(b"[core]\nrepositoryformatversion = 0\nbare = true\n")
        env={"PATH":"/usr/bin:/bin","HOME":str(root),"LC_ALL":"C",
             "GIT_CONFIG_NOSYSTEM":"1","GIT_CONFIG_GLOBAL":"/dev/null",
             "GIT_OPTIONAL_LOCKS":"0","GIT_NO_REPLACE_OBJECTS":"1","GIT_NO_LAZY_FETCH":"1",
             "GIT_TERMINAL_PROMPT":"0","GIT_OBJECT_DIRECTORY":str(objects),
             "GIT_CONFIG_COUNT":"2","GIT_CONFIG_KEY_0":"protocol.allow","GIT_CONFIG_VALUE_0":"never",
             "GIT_CONFIG_KEY_1":"credential.helper","GIT_CONFIG_VALUE_1":""}
        command=[_git_executable(),"--no-pager","--git-dir="+str(root),"cat-file","--batch"]
        p=subprocess.Popen(command,cwd=root,env=env,stdin=subprocess.PIPE,stdout=subprocess.PIPE,
                           stderr=subprocess.DEVNULL,bufsize=0,start_new_session=True)
        try:
            batch=_Batch(p)
            yield batch
            p.stdin.close();need(p.wait(timeout=3)==0 and not batch.buffer and p.stdout.read(1)==b"")
        except BaseException:
            if p.poll() is None:
                try:os.killpg(p.pid,signal.SIGKILL)
                except ProcessLookupError:pass
                p.wait(timeout=3)
            raise
        finally:
            p.stdin.close();p.stdout.close()


def _tree_entries(raw):
    pos=0
    while pos<len(raw):
        space=raw.find(b" ",pos);end=raw.find(b"\0",space+1)
        need(pos<space<end and end+21<=len(raw))
        mode=raw[pos:space];name=raw[space+1:end].decode("ascii");oid=raw[end+1:end+21].hex()
        need(mode in (b"40000",b"100644",b"100755") and _oid(oid))
        yield mode,name,oid
        pos=end+21
    need(pos==len(raw))


def _collect(check,batch,commit,expected_tree):
    raw=batch.object(commit,"commit",MAX_TREE_BYTES)
    need(raw.split(b"\n",1)[0]==b"tree "+expected_tree.encode())
    files={};folded={};counts={"dirs":0,"metadata":0,"total":0}
    def walk(tree,prefix,depth):
        need(depth<=check.MAX_DEPTH)
        counts["dirs"]+=1
        need(counts["dirs"]<=check.MAX_DIRS)
        raw=batch.object(tree,"tree",MAX_TREE_BYTES)
        counts["metadata"]+=len(raw);need(counts["metadata"]<=MAX_TREE_METADATA and raw)
        for mode,name,oid in _tree_entries(raw):
            need(check._segment(name))
            path=prefix+"/"+name if prefix else name
            check._path_parts(path)
            key=path.casefold()
            need(key not in folded);folded[key]=path
            if mode==b"40000":
                walk(oid,path,depth+1)
            else:
                need(len(files)<check.MAX_FILES)
                payload=batch.object(oid,"blob",check.MAX_FILE)
                counts["total"]+=len(payload);need(counts["total"]<=check.MAX_TOTAL)
                files[path]=(mode,payload)
    walk(expected_tree,"",1)
    need(files)
    return files


class _BoundedZip(io.BytesIO):
    def __init__(self,cap):
        super().__init__();self.cap=cap
    def write(self,data):
        need(self.tell()+len(data)<=self.cap)
        return super().write(data)


def _build_bytes(check,stage,commit,tree,files):
    rows=[{"path":name,"size":len(data),"sha256":_sha(data)}
          for name,(_,data) in sorted(files.items())]
    raw_manifest=(json.dumps({"version":1,"commit":commit,"tree":tree,"files":rows},
                             ensure_ascii=True,separators=(",",":"))+"\n").encode()
    need(len(raw_manifest)<=check.MAX_MANIFEST)
    expected,_=check._manifest(raw_manifest)
    buffer=_BoundedZip(stage.MAX_ARCHIVE)
    with zipfile.ZipFile(buffer,"w",compression=zipfile.ZIP_DEFLATED,compresslevel=9) as archive:
        for name,(mode,raw) in sorted(files.items()):
            # Respect NZ666 ratio cap; very compressible data is stored,
            # never create a canonical package the staging gate rejects.
            compressor=zlib.compressobj(9,zlib.DEFLATED,-15)
            compressed=compressor.compress(raw)+compressor.flush()
            method=(zipfile.ZIP_STORED if len(raw)>stage.MAX_RATIO*max(1,len(compressed))
                    else zipfile.ZIP_DEFLATED)
            info=zipfile.ZipInfo(name,date_time=(2027,1,1,0,0,0))
            info.create_system=3;info.external_attr=int(mode,8)<<16;info.compress_type=method
            archive.writestr(info,raw,compresslevel=9)
    payload=buffer.getvalue();stream=io.BytesIO(payload)
    cd=stage._eocd(stream,len(payload),len(expected))
    with zipfile.ZipFile(stream,"r") as archive:
        entries=stage._zip_inventory(check,archive,stream,expected,cd)
        for name in sorted(expected):stage._verify_member(archive,entries[name],expected[name])
    return payload,raw_manifest


def _write(stage,check,output,zipdata,manifest,attempted,created):
    oldmask=os.umask(0o077)
    try:
        with stage._absolute_dir(output.parent) as parent:
            parent_id=stage._id(os.fstat(parent))
            need(parent_id==stage._id(output.parent.lstat()) and os.fstat(parent).st_uid==os.geteuid()
                 and not os.fstat(parent).st_mode&0o022)
            vfs=os.fstatvfs(parent);need(vfs.f_bavail*vfs.f_frsize>=len(zipdata)+len(manifest)+1024*1024)
            # Exclusive mkdir can take effect before the callback is reached.
            # Record that uncertainty before the syscall, not a false absence.
            attempted()
            try:os.mkdir(output.name,0o700,dir_fd=parent)
            except FileExistsError:raise Hold("HOLD_OUTPUT_EXISTS") from None
            created()
            initial=os.stat(output.name,dir_fd=parent,follow_symlinks=False)
            stage._directory(initial,private=True)
            folder=None
            try:
                folder=os.open(output.name,stage.DIR_FLAGS,dir_fd=parent)
                need(stage._id(os.fstat(folder))==stage._id(initial) and not os.listdir(folder))
                written={}
                outputs=(("NAZERA-source-preview.zip",zipdata),("NAZERA-source-manifest.json",manifest))
                for name,raw in outputs:
                    need(stage._id(output.lstat())==stage._id(initial)
                         and stage._id(output.parent.lstat())==parent_id)
                    fd=None
                    try:
                        fd=os.open(name,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600,dir_fd=folder)
                        view=memoryview(raw)
                        while view:
                            count=os.write(fd,view);need(0<count<=len(view));view=view[count:]
                        os.fsync(fd)
                        info=os.fstat(fd)
                        need(stat.S_ISREG(info.st_mode) and info.st_nlink==1 and info.st_uid==os.geteuid()
                             and stat.S_IMODE(info.st_mode)==0o600 and info.st_size==len(raw))
                        written[name]=stage._id(info)
                    finally:
                        if fd is not None:os.close(fd)
                for name,raw in outputs:
                    digest,observed=check._read(output/name,len(raw),keep=True)
                    current=os.stat(name,dir_fd=folder,follow_symlinks=False)
                    need(digest==_sha(raw) and observed==raw and stage._id(current)==written[name]
                         and current.st_nlink==1 and stat.S_IMODE(current.st_mode)==0o600)
                need(sorted(os.listdir(folder))==["NAZERA-source-manifest.json","NAZERA-source-preview.zip"]
                     and stage._id(output.lstat())==stage._id(initial))
            finally:
                if folder is not None:os.close(folder)
    finally:os.umask(oldmask)


def build(repo,commit,tree,output,public_or_synthetic=False):
    base={"start":"HOLD_CURRENT_START","operational_authority":False,"signature":"NOT_VERIFIED",
          "launch":"NOT_STARTED","network":"NO_REMOTE_PROTOCOL_REQUESTED"}
    attempted=False;created=False;phase="PRECHECK"
    def mark_attempt():
        nonlocal attempted
        attempted=True
    def mark():
        nonlocal created
        created=True
    try:
        sys.path.insert(0,str(ROOT))
        from tools.operator_rehearsal import current_install_preflight as check,stage_portable_source as stage
        need(public_or_synthetic is True and stage._platform() and _oid(commit) and _oid(tree))
        objects,destination=_paths(check,stage,repo,output)
        phase="GIT_OBJECTS"
        with _batch(objects) as batch:files=_collect(check,batch,commit,tree)
        phase="CANONICAL_ZIP_AND_MANIFEST"
        payload,manifest=_build_bytes(check,stage,commit,tree,files)
        phase="EXCLUSIVE_OUTPUT_AND_READBACK"
        _write(stage,check,destination,payload,manifest,mark_attempt,mark)
        return {**base,"status":"CANONICAL_PACKAGE_CREATED","commit":commit,"tree":tree,
                "files":len(files),"bytes":sum(len(data) for _,data in files.values()),
                "archive_bytes":len(payload),"archive_sha256":_sha(payload),
                "manifest_sha256":_sha(manifest),"atomicity":"NO_CRASH_ATOMICITY_CLAIM"}
    except (Exception,KeyboardInterrupt) as exc:
        conflict=type(exc) is Hold and str(exc)=="HOLD_OUTPUT_EXISTS"
        status=("HOLD_PARTIAL_OUTPUT_RETAINED" if created else
                "HOLD_OUTPUT_CREATION_UNCONFIRMED_NO_RETRY" if attempted and not conflict else "HOLD_NO_OUTPUT_CREATED")
        return {**base,"status":status,
                "phase":phase,"cleanup":"NO_AUTOMATIC_OUTPUT_DELETION"}


def _audit(event,args):
    if (event.startswith("socket.") or event in
            {"os.system","os.exec","os.spawn","os.posix_spawn","os.startfile",
             "webbrowser.open","urllib.Request"}):
        raise PermissionError("offline local object builder")
    if event=="subprocess.Popen":
        executable,argv=args[:2]
        need(type(argv) in (list,tuple) and len(argv)==5
             and executable==str(Path("/usr/bin/git").resolve())
             and tuple(argv[1:2])==("--no-pager",)
             and type(argv[2]) is str and argv[2].startswith("--git-dir=/tmp/nz691-git-")
             and tuple(argv[3:])==("cat-file","--batch"))


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__,allow_abbrev=False)
    parser.add_argument("--repo",required=True,help="trusted local public/synthetic Git checkout")
    parser.add_argument("--commit",required=True,help="independently obtained full SHA-1")
    parser.add_argument("--tree",required=True,help="independently obtained exact tree SHA-1")
    parser.add_argument("--output",required=True,help="new absent output directory")
    parser.add_argument("--public-or-synthetic",action="store_true",help="acknowledge exact authorized source")
    args=parser.parse_args(argv)
    sys.addaudithook(_audit)
    result=build(args.repo,args.commit,args.tree,args.output,args.public_or_synthetic)
    print(json.dumps(result,sort_keys=True))
    return 0 if result["status"]=="CANONICAL_PACKAGE_CREATED" else 3


if __name__=="__main__":
    raise SystemExit(main())
