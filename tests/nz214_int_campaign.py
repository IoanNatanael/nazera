"""NZ214: one offline INT campaign, exact-call POSIX descriptor guard.

This is a trusted synthetic qualification harness, not a hostile-code sandbox.
Run only with the exact staged NZ174 files and an empty, private TMPDIR.
"""
import os
import sys
import stat
import unittest
import socket
import subprocess
from collections import Counter
from contextvars import ContextVar
from pathlib import Path
from urllib.parse import urlsplit, unquote
from importlib.abc import MetaPathFinder

NODE_PRELOAD = r"""
'use strict';
const Module = require('node:module');
const load = Module._load;
const built = process.getBuiltinModule.bind(process);
const allowed = new Set(['node:fs','node:vm','node:assert/strict']);
const main = process.argv[1];
const denied = [];
function refuse(kind) { denied.push(kind); throw Error('NZ214 denied '+kind); }
Module._load = function(request, parent, isMain) {
  if (!(allowed.has(request) || (isMain && request === main))) refuse('module');
  return load.apply(this, arguments);
};
process.getBuiltinModule = function(name) {
  if (!allowed.has(name)) refuse('builtin');
  return built(name);
};
globalThis.fetch = () => refuse('fetch');
process.on('exit', () => {
  console.error('NODE_FORBIDDEN_ATTEMPTS', denied.length, JSON.stringify(denied));
  if (denied.length) process.exitCode = 1;
});
"""

if sys.argv[1:] == ["--emit-node-guard"]:
    print(NODE_PRELOAD.strip())
    raise SystemExit(0)

work = Path.cwd().resolve()
private = Path(os.environ["TMPDIR"]).resolve(strict=True)
if not private.is_dir() or private.stat().st_uid != os.getuid() or private.stat().st_mode & 0o077:
    raise SystemExit("private TMPDIR required")
if private == work or private.is_relative_to(work) or work.is_relative_to(private):
    raise SystemExit("separate source and private fixture required")
sys.path.insert(0,str(work)); sys.path.insert(0,str(work/"tests"))
sys.dont_write_bytecode = True

DENIED_MODULES = frozenset({
    "credentials","cle_active_profile","learning_host","engineering_execution","intelligence_lab",
    "external_providers","capacity","tool_ecosystem","specialist_tools","semantic_memory","data_engine",
    "export_guard","gemini_api","research_tools","python_lab",
})
DENIED_PARTS = frozenset({"credentials.py",".env",".aws",".ssh"})
WRITE = os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND
CLOEXEC = getattr(os,"O_CLOEXEC",0)
current = "preflight"
blocked = []
accepted = Counter()
permit = ContextVar("nz214_exact_open",default=None)
real_open = os.open


def deny(code):
    blocked.append((current,code))
    raise PermissionError("NZ214 denied "+code)


class DenyEffects(MetaPathFinder):
    def find_spec(self,fullname,path=None,target=None):
        if fullname.split(".")[0] in DENIED_MODULES:
            blocked.append((current,"import:"+fullname.split(".")[0]))
            raise ImportError("Forbidden effect module")


def safe_component(name):
    if (type(name) is not str or not name or name in (".","..") or "/" in name
            or "\\" in name or ":" in name or name.endswith((" ","."))
            or any(ord(c)<32 or 127<=ord(c)<=159 for c in name)
            or name in DENIED_PARTS):
        deny("unsafe_component")
    return name


def info_key(st):
    return st.st_dev,st.st_ino,stat.S_IFMT(st.st_mode)


def pinned_directory(fd):
    if type(fd) is not int or fd<0:
        deny("invalid_dir_fd")
    try:
        info=os.fstat(fd)
        named=os.readlink("/proc/self/fd/"+str(fd))
        p=Path(named)
        if not p.is_absolute() or ".." in p.parts or named.endswith(" (deleted)"):
            deny("unresolved_dir_fd")
        if not stat.S_ISDIR(info.st_mode) or p.resolve(strict=True)!=p:
            deny("not_pinned_directory")
        actual=p.lstat()
        if info_key(info)!=info_key(actual):
            deny("descriptor_identity")
        if any(part in DENIED_PARTS for part in p.parts):
            deny("credential_path")
        return p,info_key(info)
    except PermissionError:
        raise
    except (OSError,ValueError,TypeError):
        deny("invalid_dir_fd")


def child(path,fd):
    name=safe_component(os.fsdecode(path))
    parent,key=pinned_directory(fd)
    return parent/name,parent,key


def inspect_leaf(path):
    try:
        return path.lstat()
    except FileNotFoundError:
        return None


def inspect_child(path,fd,flags):
    target,parent,key=child(path,fd)
    leaf=inspect_leaf(target)
    inside=parent.is_relative_to(private)
    # _directory pins '/' then the existing ancestors of TMPDIR. No other
    # exterior relative access; this narrow read-only directory walk cannot
    # publish data or inspect an unrelated directory.
    ancestor=(private.is_relative_to(target)
              and private.is_relative_to(parent)
              and not flags & WRITE
              and flags & os.O_DIRECTORY and flags & os.O_NOFOLLOW
              and leaf is not None and stat.S_ISDIR(leaf.st_mode))
    if not inside and not ancestor:
        deny("exterior_dir_fd")
    if leaf is not None:
        if stat.S_ISLNK(leaf.st_mode):
            deny("symlink_leaf")
        if flags & WRITE and (not stat.S_ISREG(leaf.st_mode) or leaf.st_nlink!=1):
            deny("unsafe_write_leaf")
        if not (stat.S_ISDIR(leaf.st_mode) or stat.S_ISREG(leaf.st_mode)):
            deny("unsafe_open_leaf")
    return target,key


def guarded_open(path,flags,mode=0o777,*,dir_fd=None):
    if dir_fd is None:
        return real_open(path,flags,mode)
    name=os.fsdecode(path)
    target,key=inspect_child(name,dir_fd,flags)
    if permit.get() is not None:
        deny("nested_open_permit")
    claim={"name":name,"flags":flags & ~CLOEXEC,"fd":dir_fd,
           "target":target,"key":key,"consumed":False}
    token=permit.set(claim)
    try:
        # Keep the actual original dir_fd call, not a pathname substitute.
        result=real_open(path,flags,mode,dir_fd=dir_fd)
        if not claim["consumed"]:
            os.close(result)
            deny("missing_open_audit")
        return result
    finally:
        permit.reset(token)


def absolute_path(path,*,namespace=False):
    p=Path(os.fsdecode(path))
    if not p.is_absolute() or ".." in p.parts:
        deny("unbound_relative_path")
    if any(part in DENIED_PARTS for part in p.parts):
        deny("credential_path")
    if (p.parent.resolve()!=p.parent if namespace else p.resolve()!=p):
        deny("symlink_path")
    return p


def namespace_path(path,fd,op):
    if fd is None or fd==-1:
        target=absolute_path(path,namespace=True)
        parent=target.parent
    else:
        target,parent,_=child(path,fd)
    leaf=inspect_leaf(target)
    if not parent.is_relative_to(private):
        # The real artifact walk attempts mkdir on already existing ancestors
        # and handles EEXIST. Only that exact existing directory is admissible.
        if (op=="mkdir" and private.is_relative_to(target)
                and private.is_relative_to(parent) and leaf is not None
                and stat.S_ISDIR(leaf.st_mode)):
            return target
        deny("exterior_namespace")
    if leaf is not None and stat.S_ISLNK(leaf.st_mode) and op!="remove":
        deny("symlink_namespace")
    return target


def audit(event,args):
    if event=="sqlite3.connect":
        value=str(args[0]); name=unquote(urlsplit(value).path) if value.startswith("file:") else value
        p=absolute_path(name)
        if not p.is_relative_to(private):
            deny("sqlite_exterior")
    elif event.startswith("socket.") or event in {
            "subprocess.Popen","os.system","os.exec","os.posix_spawn","os.fork",
            "os.forkpty","ctypes.dlopen","os.startfile"}:
        deny(event)
    elif event=="open" and isinstance(args[0],(str,bytes,os.PathLike)):
        path,mode,flags=args
        n=os.fsdecode(path); flags=flags or 0
        claim=permit.get()
        if claim is not None:
            if (claim["consumed"] or n!=claim["name"] or flags & ~CLOEXEC!=claim["flags"]
                    or mode is not None):
                deny("open_permit_mismatch")
            target,key=inspect_child(n,claim["fd"],flags)
            if (target,key)!=(claim["target"],claim["key"]):
                deny("open_identity_drift")
            claim["consumed"]=True
            accepted[(current,"relative_write" if flags & WRITE else "relative_read")]+=1
        else:
            p=Path(n)
            if any(part in DENIED_PARTS for part in p.parts):
                deny("credential_path")
            if not p.is_absolute():
                deny("unbound_relative_open")
            if flags & WRITE:
                p=absolute_path(n)
                if not p.is_relative_to(private):
                    deny("exterior_write")
    elif event in ("os.mkdir","os.remove","os.rmdir"):
        fd=args[-1]
        op={"os.mkdir":"mkdir","os.remove":"remove","os.rmdir":"rmdir"}[event]
        namespace_path(args[0],fd,op)
        accepted[(current,event)]+=1
    elif event in ("os.rename","os.link"):
        src=namespace_path(args[0],args[2],event)
        dst=namespace_path(args[1],args[3],event)
        if event=="os.link":
            st=inspect_leaf(src)
            if st is None or not stat.S_ISREG(st.st_mode) or st.st_nlink!=1 or inspect_leaf(dst) is not None:
                deny("unsafe_link")
        accepted[(current,event)]+=1
    elif event=="os.symlink":
        # Negative control fixture is made BEFORE installing the hook. No
        # campaign symlink creation or arbitrary redirection is authorized.
        deny("symlink_creation")
    elif event in ("os.chmod","os.chown","os.truncate"):
        p=namespace_path(args[0],args[-1] if event!="os.truncate" else None,event)
        if not p.is_relative_to(private):
            deny("exterior_metadata")


# Prepare a private, harmless symlink-negative fixture before installing hooks.
probe=private/"nz214-guard-probe";probe.mkdir(mode=0o700)
(probe/"target").write_bytes(b"fixture")
(probe/"linked").symlink_to(probe/"target")

sys.meta_path.insert(0,DenyEffects())
sys.addaudithook(audit)
os.open=guarded_open


def expect_denial(name,call,code):
    before=len(blocked)
    try:
        call()
    except PermissionError as exc:
        if str(exc)!="NZ214 denied "+code:
            raise AssertionError("wrong denial "+name) from None
    else:
        raise AssertionError("negative control permitted "+name)
    if len(blocked)!=before+1 or permit.get() is not None:
        raise AssertionError("negative control count/context "+name)
    print("NEGATIVE_PASS",name,code,flush=True)


def preflight():
    fd=os.open(probe,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
    exterior=os.open(work,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
    closed=os.open(probe,os.O_RDONLY|os.O_DIRECTORY);os.close(closed)
    try:
        flags=os.O_WRONLY|os.O_CREAT|os.O_EXCL
        created=os.open("stage",flags,0o600,dir_fd=fd)
        try:
            os.write(created,b"preflight")
        finally:
            os.close(created)
        try:
            os.open("stage",flags,0o600,dir_fd=fd)
        except FileExistsError:
            pass
        else:
            raise AssertionError("exclusive original call was not preserved")
        assert permit.get() is None
        os.link("stage","published",src_dir_fd=fd,dst_dir_fd=fd,follow_symlinks=False)
        os.unlink("stage",dir_fd=fd)
        os.replace("published","renamed",src_dir_fd=fd,dst_dir_fd=fd)
        assert (probe/"renamed").read_bytes()==b"preflight"
        print("POSITIVE_PASS real descriptor open/exclusive/link/replace/unlink",flush=True)
        expect_denial("exterior descriptor",lambda:os.open("forbidden",flags,0o600,dir_fd=exterior),"exterior_dir_fd")
        expect_denial("closed descriptor",lambda:os.open("bad",flags,0o600,dir_fd=closed),"invalid_dir_fd")
        expect_denial("traversal",lambda:os.open("../escape",flags,0o600,dir_fd=fd),"unsafe_component")
        expect_denial("multi-component",lambda:os.open("a/b",flags,0o600,dir_fd=fd),"unsafe_component")
        expect_denial("symlink",lambda:os.open("linked",os.O_RDONLY,dir_fd=fd),"symlink_leaf")
        expect_denial("contextless relative write",lambda:real_open("bypass",flags,0o600,dir_fd=fd),"unbound_relative_open")
        expect_denial("exterior rename",lambda:os.replace("renamed","outside",src_dir_fd=fd,dst_dir_fd=exterior),"exterior_namespace")
        expect_denial("exterior link",lambda:os.link("renamed","outside",src_dir_fd=fd,dst_dir_fd=exterior),"exterior_namespace")
        expect_denial("exterior cleanup",lambda:os.unlink("outside",dir_fd=exterior),"exterior_namespace")
        expect_denial("synthetic socket audit",lambda:sys.audit("socket.connect",None,None),"socket.connect")
        expect_denial("synthetic subprocess audit",lambda:sys.audit("subprocess.Popen",None,None,None,None),"subprocess.Popen")
        expect_denial("synthetic credential audit",lambda:sys.audit("open",str(probe/".env"),None,0),"credential_path")
        expect_denial("synthetic exterior sqlite audit",lambda:sys.audit("sqlite3.connect",str(work/"outside.sqlite")),"sqlite_exterior")
        assert not (work/"forbidden").exists() and not (work/"outside").exists()
        assert (probe/"target").read_bytes()==b"fixture"
    finally:
        os.close(fd);os.close(exterior)
        for p in (probe/"renamed",probe/"linked",probe/"target"):
            p.unlink(missing_ok=True)
        probe.rmdir()
    assert permit.get() is None and not probe.exists()
    print("PREFLIGHT_EXPECTED_DENIALS",len(blocked),blocked,flush=True)


try:
    preflight()
except BaseException:
    print("PREFLIGHT_FAILED",len(blocked),blocked,flush=True)
    raise
blocked.clear()
current="import_and_collect"
import test_hardening_integration as test
entered=[]


def profile(frame,event,arg):
    if (event=="call" and frame.f_code.co_filename==str(work/"tests/test_hardening_integration.py")
            and frame.f_code.co_name.startswith("test_int")):
        entered.append(frame.f_code.co_name)


class PerOracle(unittest.TextTestResult):
    def startTest(self,test):
        global current
        current=test._testMethodName
        super().startTest(test)
    def stopTest(self,test):
        global current
        name=test._testMethodName
        status=("ERROR" if any(t is test for t,_ in self.errors) else
                "FAIL" if any(t is test for t,_ in self.failures) else
                "SKIP" if any(t is test for t,_ in self.skipped) else "PASS")
        print("ORACLE",name,status,"entered",entered.count(name),
              "denied",sum(1 for n,_ in blocked if n==name),
              "relative_write",accepted[(name,"relative_write")],flush=True)
        current="between_oracles"
        super().stopTest(test)


suite=unittest.defaultTestLoader.loadTestsFromTestCase(test.HardeningIntegration)
print("PYTHON",sys.version.replace("\n"," "),flush=True)
print("COLLECTED",suite.countTestCases(),flush=True)
if suite.countTestCases()!=7 or blocked:
    raise SystemExit("pre-campaign collection/guard mismatch")
sys.setprofile(profile)
try:
    result=unittest.TextTestRunner(verbosity=2,resultclass=PerOracle).run(suite)
finally:
    sys.setprofile(None)
    os.open=real_open
print("METHODS",result.testsRun,"PASS",result.testsRun-len(result.failures)-len(result.errors)-len(result.skipped),
      "FAIL",len(result.failures),"ERROR",len(result.errors),"SKIP",len(result.skipped))
print("BODIES_ENTERED",len(entered),entered)
print("FORBIDDEN_AUDIT_ATTEMPTS",len(blocked),blocked)
print("EXACT_CALL_CONTEXT_CLEARED",permit.get() is None)
print("PRIVATE_TMP_REMAINING",len(list(private.iterdir())))
print("INT04_CALLBACK_ONCE_ORIGINAL_ASSERTION",
      "PASS" if result.wasSuccessful() and not blocked and entered.count("test_int04_stop_in_callback")==1 else "NOT_QUALIFIED")
raise SystemExit(0 if result.wasSuccessful() and len(entered)==7 and len(set(entered))==7
                 and not blocked and not result.skipped and permit.get() is None
                 and not list(private.iterdir()) else 1)
