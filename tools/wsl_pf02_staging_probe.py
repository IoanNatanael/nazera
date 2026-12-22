"""NZ-099 offline builder for the fixed, non-admitting PF02 staging diagnostic.

Building/compiling never executes the generated ASCII script. The script is
standalone and has no launcher. A future host invocation is separately gated.
"""
import ast
import hashlib
import inspect
import json

from tools import wsl_pf02_contract as contract
from tools import wsl_pf02_diagnostic as diagnostic
from tools import wsl_pf02_sealed_staging as staging

START = "NZ098_START"
END = "NZ098_END"
CAPTURE_LIMIT = 8192
EXPECTED_BYTES = 11590679
EXPECTED_ID = 65534
EXPECTED_SEALS = 15
# Pin the exact NZ-091 helper implementations; drift requires a new review.
_DIAG_SHA = "c673adc683ea1ed85974b81be3a55566fd47c483b217b74ef8089a1448ac97ec"
_STAGE_SHA = "4f984a9cada219f6f1acaa481656d99ea2e20e8f366fc0e0bbae92c0e39f5a8d"


def _fixed_rows():
    rows = tuple((r.path, r.size, r.sha256, r.kind) for r in diagnostic.PROFILE)
    expected = tuple(("/"+p, n, h, k) for p,n,h,k,_ in contract.CANONICAL_PROFILE)
    if (rows != expected or len(rows) != 13 or len({r[0] for r in rows}) != 13
            or sum(r[1] for r in rows) != EXPECTED_BYTES
            or diagnostic.MAX_FILE_BYTES != staging.MAX_OBJECT_BYTES
            or diagnostic.MAX_TOTAL_BYTES != staging.MAX_TOTAL_BYTES
            or diagnostic.CHUNK_BYTES != staging.CHUNK_BYTES):
        raise ValueError("fixed_profile_drift")
    return rows


def _helpers(module, expected, names):
    # Extract only named top-level definitions from checked source, never eval
    # that source here. The resulting script needs no repository on the guest.
    source = inspect.getsource(module)
    if hashlib.sha256(source.encode("utf-8")).hexdigest() != expected:
        raise ValueError("helper_source_drift")
    lines = source.splitlines(keepends=True)
    by_name = {node.name: node for node in ast.parse(source).body
               if isinstance(node, (ast.FunctionDef, ast.ClassDef))}
    out = []
    for name in names:
        node = by_name[name]
        first = min([node.lineno] + [n.lineno for n in node.decorator_list])
        out.append("".join(lines[first-1:node.end_lineno]))
    return "\n\n".join(out)


_HEADER = """import codecs
import ctypes
import errno
from dataclasses import dataclass
import hashlib
import json
import os
import stat
import struct
import sys
"""

_BODY = """
PROFILE = tuple(ProfileObject(*row) for row in PROFILE_ROWS)
ALLOWED = frozenset(row.path for row in PROFILE)
_PREFIXES = frozenset("/".join(row.path[1:].split("/")[:i])
                      for row in PROFILE for i in range(1,len(row.path[1:].split("/"))+1))
_SYS_OPENAT2 = 437
_RESOLVE = 0x0d

class ProbeError(Exception):
    def __init__(self, code):
        self.code = code

class Owned:
    def __init__(self):
        self.fds = []
        self.identities = {}
        self.uncertain = False
        self.close_errno = None
        self.close_results = {}
    def add(self, fd):
        if type(fd) is not int or fd < 0 or fd in self.fds:
            self.uncertain = True
            raise ProbeError("invalid_descriptor")
        self.fds.append(fd)
        return fd
    def close_one(self, fd):
        # Remove before close: numeric fd must never be retried on uncertainty.
        self.fds.remove(fd)
        identity=self.identities.pop(fd,None)
        closed=False
        try:
            if identity is not None:
                current=os.fstat(fd)
                if (current.st_dev,current.st_ino)!=identity:
                    raise ProbeError("cleanup_identity_mismatch")
            closed=os.close(fd) is None
            if not closed:
                self.uncertain = True
        except BaseException as exc:
            self.uncertain = True
            number=getattr(exc,"errno",None)
            if self.close_errno is None and type(number) is int and 0<=number<=4095:
                self.close_errno=number
        finally:
            self.close_results[fd] = "CLEAN" if closed else "UNCERTAIN"
        if self.uncertain:
            raise ProbeError("cleanup_uncertain")
    def finish(self):
        for fd in tuple(reversed(self.fds)):
            try:
                self.close_one(fd)
            except ProbeError:
                pass

def profile_ok():
    return (len(PROFILE)==13 and len(ALLOWED)==13
            and tuple((r.path,r.size,r.sha256,r.kind) for r in PROFILE)==PROFILE_ROWS
            and sum(r.size for r in PROFILE)==EXPECTED_BYTES
            and all(0<r.size<=MAX_FILE_BYTES for r in PROFILE)
            and EXPECTED_BYTES+len(PROFILE)<=MAX_TOTAL_BYTES)

def lookup(root, path, owned):
    fd=owned.add(_openat2(root,path,os.O_PATH|os.O_CLOEXEC))
    try:
        return os.fstat(fd)
    finally:
        owned.close_one(fd)

def read_source(root, info, spec, owned):
    # Do NOT slice rows (tuples) to derive paths: row.path is the allowlist.
    if spec.path not in ALLOWED or spec not in PROFILE:
        raise ProbeError("unknown_source")
    if _identity(os.fstat(root)) != _identity(info):
        raise ProbeError("root_stale")
    parts=spec.path[1:].split("/")
    chain=[]
    for i in range(1,len(parts)):
        path="/".join(parts[:i])
        before=lookup(root,path,owned)
        if not _directory(before,info):
            raise ProbeError("directory_metadata")
        fd=owned.add(_openat2(root,path,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW|os.O_CLOEXEC))
        current=os.fstat(fd)
        if not _directory(current,info) or _identity(current)!=_identity(before):
            raise ProbeError("directory_replaced")
        chain.append((path,fd,_identity(current)))
    path=spec.path[1:]
    before=lookup(root,path,owned)
    if not _file(before,info,spec):
        raise ProbeError("file_metadata")
    fd=owned.add(_openat2(root,path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK|os.O_CLOEXEC))
    opened=os.fstat(fd)
    if not _file(opened,info,spec) or _identity(before)!=_identity(opened):
        raise ProbeError("file_replaced")
    if _identity(os.fstat(root))!=_identity(info):
        raise ProbeError("root_stale")
    raw=bytearray()
    while len(raw)<spec.size:
        count=min(CHUNK_BYTES,spec.size-len(raw))
        chunk=os.read(fd,count)
        if type(chunk) is not bytes or not 0<len(chunk)<=count:
            raise ProbeError("bounded_source_read")
        raw.extend(chunk)
    if os.read(fd,1)!=b"":
        raise ProbeError("source_grew")
    data=bytes(raw)
    if not _validate_type(spec.kind,data[:64]):
        raise ProbeError("source_type")
    if spec.kind=="PY_SOURCE":
        data.decode("utf-8","strict")
        if b"\\0" in data:
            raise ProbeError("source_type")
    if hashlib.sha256(data).hexdigest()!=spec.sha256:
        raise ProbeError("source_hash")
    if (_identity(opened)!=_identity(os.fstat(fd))
            or _identity(opened)!=_identity(lookup(root,path,owned))):
        raise ProbeError("source_changed")
    for name,child,initial in reversed(chain):
        if _identity(os.fstat(child))!=initial or _identity(lookup(root,name,owned))!=initial:
            raise ProbeError("ancestor_changed")
    if _identity(os.fstat(root))!=_identity(info):
        raise ProbeError("root_stale")
    identity=(opened.st_dev,opened.st_ino)
    owned.close_one(fd)
    for _,child,_ in reversed(chain):
        owned.close_one(child)
    return data,identity

def _fcntl_module():
    import fcntl
    return fcntl

def _error_code(exc):
    # No raw OS exception or host path in captures. Only bounded internal code.
    number=getattr(exc,"errno",None)
    if isinstance(exc,ProbeError):
        code=exc.code
    elif isinstance(exc,_Refused):
        value=str(exc)
        prefix="openat2_refused_"
        if value.startswith(prefix):
            name=value[len(prefix):]
            number=getattr(errno,name,None) if name in errno.errorcode.values() else None
            code="openat2_refused"
        else:
            code="resolution_refused"
    else:
        code="operation_failed"
    return code,number if type(number) is int and 0<=number<=4095 else None

def run_probe():
    source=Owned()
    staged=Owned()
    checked=[]
    objects=[]
    staged_rows={}
    euid=egid=None
    attempts=created=sealed=0
    byte_count=0
    stage="identity"
    index=None
    error=None
    try:
        euid=os.geteuid()
        egid=os.getegid()
        if type(euid) is not int or type(egid) is not int or euid!=EXPECTED_ID or egid!=EXPECTED_ID:
            raise ProbeError("effective_identity_refused")
        stage="profile"
        if not profile_ok() or not _supported():
            raise ProbeError("profile_or_abi")
        stage="root"
        # Current distribution root only; this observation does NOT establish
        # independent root trust. Host must authorize/designate it separately.
        root=source.add(os.open("/",os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW|os.O_CLOEXEC))
        info=os.fstat(root)
        if not _directory(info,info) or info.st_uid!=0:
            raise ProbeError("root_metadata")
        buffers=[]
        identities=set()
        stage="source"
        for index,spec in enumerate(PROFILE):
            data,identity=read_source(root,info,spec,source)
            if identity in identities:
                raise ProbeError("duplicate_source_identity")
            identities.add(identity)
            buffers.append(data)
            checked.append(spec.path)
            byte_count+=len(data)
            objects.append({"path":spec.path,"size":len(data),
                            "sha256":hashlib.sha256(data).hexdigest(),
                            "source":list(identity),"source_cleanup":"CLEAN",
                            "memfd":None,"seals":None,"readback":False,
                            "memfd_cleanup":"NOT_ATTEMPTED"})
        if byte_count!=EXPECTED_BYTES or _identity(os.fstat(root))!=_identity(info):
            raise ProbeError("profile_incomplete")
        source.close_one(root)
        if source.fds or source.uncertain:
            raise ProbeError("cleanup_uncertain")
        # No memfd or write until ALL public source bytes have been validated
        # and ALL source descriptors closed successfully.
        index=None
        stage="staging_support"
        fcntl_module=_fcntl_module()
        if not _staging_supported(fcntl_module):
            raise ProbeError("staging_unavailable")
        required=_required_seals(fcntl_module)
        if required!=EXPECTED_SEALS:
            raise ProbeError("seal_abi")
        mem_identities=set()
        for index,(spec,data) in enumerate(zip(PROFILE,buffers)):
            stage="create"
            row=objects[index]
            row["memfd_cleanup"]="UNCONFIRMED"
            attempts+=1
            fd=staged.add(os.memfd_create("nz098-pf02-object",os.MFD_CLOEXEC|os.MFD_ALLOW_SEALING))
            created+=1
            staged_rows[fd]=row
            stage="write"
            begun=os.fstat(fd)
            ident=(begun.st_dev,begun.st_ino)
            staged.identities[fd]=ident
            if (not stat.S_ISREG(begun.st_mode) or begun.st_size!=0
                    or ident in mem_identities or ident in identities):
                raise ProbeError("staging_identity")
            mem_identities.add(ident)
            row["memfd"]=list(ident)
            if fcntl_module.fcntl(fd,fcntl_module.F_GETFD)&fcntl_module.FD_CLOEXEC==0:
                raise ProbeError("missing_cloexec")
            _write_bounded(fd,data)
            st=os.fstat(fd)
            if (not stat.S_ISREG(st.st_mode) or st.st_size!=spec.size
                    or (st.st_dev,st.st_ino)!=ident):
                raise ProbeError("staging_identity")
            stage="seal"
            fcntl_module.fcntl(fd,fcntl_module.F_ADD_SEALS,required)
            row["seals"]=fcntl_module.fcntl(fd,fcntl_module.F_GET_SEALS)
            if row["seals"]!=required:
                raise ProbeError("seal_mismatch")
            stage="readback"
            _readback(fd,data)
            after=os.fstat(fd)
            row["seals"]=fcntl_module.fcntl(fd,fcntl_module.F_GET_SEALS)
            if (not stat.S_ISREG(after.st_mode) or after.st_size!=spec.size
                    or (after.st_dev,after.st_ino)!=ident
                    or row["seals"]!=required):
                raise ProbeError("staging_changed")
            row["readback"]=True
            sealed+=1
    except BaseException as exc:
        code,number=_error_code(exc)
        error={"stage":stage,"object":index,"code":code,"errno":number}
    finally:
        source.finish()
        staged.finish()
        for fd,row in staged_rows.items():
            row["memfd_cleanup"]=staged.close_results.get(fd,"UNCERTAIN")
    clean=not source.uncertain and not staged.uncertain
    passed=(error is None and clean and len(checked)==13 and attempts==created==sealed==13)
    if not clean:
        rc=22
        if error is not None and error["code"]=="cleanup_uncertain":
            error["errno"]=source.close_errno if source.close_errno is not None else staged.close_errno
        if error is None:
            error={"stage":"cleanup","object":None,"code":"cleanup_uncertain",
                   "errno":source.close_errno if source.close_errno is not None else staged.close_errno}
    elif passed:
        rc=0
    else:
        rc=21 if attempts else 20
    report={"status":"DIAGNOSTIC_ONLY" if passed else "HOLD",
            "root_trust":"UNQUALIFIED","native_admission":"HOLD_NATIVE",
            "validated":checked,"objects":objects,"euid":euid,"egid":egid,
            "bytes":byte_count,"attempted":attempts,
            "created":created,"sealed":sealed,"cleanup":"CLEAN" if clean else "UNCERTAIN",
            "effects":"ZERO_STAGING_EFFECTS" if not attempts else
                      ("ALL_STAGED" if passed else "PARTIAL_OR_UNCERTAIN"),
            "error":error,"exit":rc}
    return report,rc

def main():
    print(START,flush=True)
    report,rc=run_probe()
    payload=json.dumps(report,ensure_ascii=True,separators=(",",":"),sort_keys=True)
    if len(payload.encode("ascii"))>CAPTURE_LIMIT-128:
        return 22
    print(payload,flush=True)
    print(END,flush=True)
    return rc

if __name__=="__main__":
    sys.exit(main())
"""


def build_script():
    rows = _fixed_rows()
    diag = _helpers(diagnostic,_DIAG_SHA,("ProfileObject","_Refused","_OpenHow",
        "_supported","_syscall","_openat2","_identity","_safe_owner","_directory","_file","_validate_type"))
    stage = _helpers(staging,_STAGE_SHA,("_supported","_required_seals","_write_bounded","_readback"))
    stage = stage.replace("def _supported(", "def _staging_supported(", 1)
    constants = (
        "PROFILE_ROWS="+repr(rows)+"\n"
        "EXPECTED_BYTES="+str(EXPECTED_BYTES)+"\n"
        "EXPECTED_ID="+str(EXPECTED_ID)+"\n"
        "EXPECTED_SEALS="+str(EXPECTED_SEALS)+"\n"
        "MAX_FILE_BYTES="+str(diagnostic.MAX_FILE_BYTES)+"\n"
        "MAX_TOTAL_BYTES="+str(diagnostic.MAX_TOTAL_BYTES)+"\n"
        "CHUNK_BYTES="+str(diagnostic.CHUNK_BYTES)+"\n"
        "START="+repr(START)+"\nEND="+repr(END)+"\nCAPTURE_LIMIT="+str(CAPTURE_LIMIT)+"\n")
    script = (_HEADER + "\n" + constants + "\n" + diag + "\n\n" + stage + "\n" + _BODY).encode("ascii")
    compile(script,"<nz098-fixed-stdin>","exec")
    return script


def _unique_pairs(pairs):
    out={}
    for k,v in pairs:
        if k in out:
            raise ValueError("duplicate_key")
        out[k]=v
    return out


def _identity_pair(value):
    return (type(value) is list and len(value)==2
            and all(type(n) is int and 0<=n<=2**64-1 for n in value)
            and value[1]>0)


def inspect_capture(stdout, stderr, exit_code):
    """Recognize only complete, internally consistent diagnostic self-reports.

    With stderr, retain explicit observed components but keep global HOLD.
    Neither outcome is independent evidence or native admission.
    """
    hold={"status":"HOLD","components":"UNCONFIRMED","objects":[]}
    if (type(stdout) is not bytes or type(stderr) is not bytes
            or len(stdout)+len(stderr)>CAPTURE_LIMIT
            or type(exit_code) is not int or exit_code!=0):
        return hold
    try:
        lines=stdout.decode("ascii").split("\n")
        if len(lines)!=4 or lines[0]!=START or lines[2]!=END or lines[3]!="":
            return hold
        report=json.loads(lines[1],object_pairs_hook=_unique_pairs)
        rows=_fixed_rows()
        expected={"status":"DIAGNOSTIC_ONLY","root_trust":"UNQUALIFIED","native_admission":"HOLD_NATIVE",
                  "validated":[r[0] for r in rows],"bytes":EXPECTED_BYTES,
                  "attempted":13,"created":13,"sealed":13,"cleanup":"CLEAN",
                  "effects":"ALL_STAGED","error":None,"exit":0,
                  "euid":EXPECTED_ID,"egid":EXPECTED_ID}
        if type(report) is not dict or set(report)!=set(expected)|{"objects"}:
            return hold
        if any(report[key]!=value or type(report[key]) is not type(value)
               for key,value in expected.items()):
            return hold
        objects=report["objects"]
        if type(objects) is not list or len(objects)!=len(rows):
            return hold
        source_ids=set()
        memfd_ids=set()
        for row,(path,size,digest,_) in zip(objects,rows):
            fixed={"path":path,"size":size,"sha256":digest,"source_cleanup":"CLEAN",
                   "seals":EXPECTED_SEALS,"readback":True,"memfd_cleanup":"CLEAN"}
            if type(row) is not dict or set(row)!=set(fixed)|{"source","memfd"}:
                return hold
            if any(row[key]!=value or type(row[key]) is not type(value)
                   for key,value in fixed.items()):
                return hold
            if not _identity_pair(row["source"]) or not _identity_pair(row["memfd"]):
                return hold
            source=tuple(row["source"])
            memfd=tuple(row["memfd"])
            if source in source_ids or memfd in memfd_ids:
                return hold
            source_ids.add(source)
            memfd_ids.add(memfd)
        if (source_ids & memfd_ids or len({pair[0] for pair in source_ids})!=1
                or sum(row["size"] for row in objects)!=report["bytes"]):
            return hold
        return {"status":"HOLD" if stderr else "DIAGNOSTIC_ONLY",
                "components":"OBSERVED_WITH_STDERR" if stderr else "OBSERVED",
                "objects":objects}
    except (ValueError,TypeError,UnicodeError,RecursionError):
        return hold


def classify_capture(stdout, stderr, exit_code):
    """Existing status interface: stderr always prevents diagnostic success."""
    return inspect_capture(stdout,stderr,exit_code)["status"]
