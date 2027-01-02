"""One-use disposable native-owner rehearsal, never START or launch receipt."""
import argparse
from contextlib import ExitStack
import hashlib
import hmac
import os
from pathlib import Path
import secrets
import stat
import sys
import threading
import time
from types import ModuleType

ROOT = Path(__file__).absolute().parents[2]
_ENTRY = "tools/restricted_demo/run_demo_v2.py"
_ENTRY_SHA = "8ad533a8a6e373f5ec7b996124a748f4270edda78a0b03796d1943ce87ce3ec8"
_PINS = {
    "tools/restricted_demo/native.py":"377eab1b783604b01cedf6738cabb50effd858f1dafe8cf071fafdc5ddc589e4",
    "tools/restricted_demo/run_demo.py":"f453b9e37c091c293f067de7b49d8b5660fca44f233445e1cce123dd0dfd8866",
    "identity.py":"bc541f1010502e1a04fd625f0cf18572b15e2ba5c5e442219f0742dafa87cc46",
    "profile_guard.py":"c3dc211a1c11945a90fd6b66404a9d7a13c438a8a2a626cbb9bc4622e1729b5e",
    "storage_paths.py":"6a28db32c86bba87b5e2c81d63a0fae35f4907484145a35f310ee0a58901278d",
    "project_session_native_owner_v2.py":"7fb70dc5624a30794b474e2963d4344136788d27b37cca7f274d3d49d21836ef",
    "project_session_native_file_identity_v2.py":"1a5a02e3e9b161c7df27ddec6ad01c39ada2643aa029b9bab3f5ba6cd8fc2e58",
}
_MAX_CONSOLE_RECORDS = 256
_LIFETIME_NS = 60_000_000_000
_ATTEMPTED = False


class Hold(ValueError):
    pass


def need(ok, reason="HOLD_DISPOSABLE_NATIVE_OWNER"):
    if not ok:
        raise Hold(reason)


def _windows():
    return os.name == "nt" and sys.platform == "win32"


def _module(name, path, raw, package=""):
    need(name not in sys.modules, "HOLD_PREEXISTING_MODULE")
    m = ModuleType(name)
    m.__file__, m.__package__ = str(path), package
    sys.modules[name] = m
    try:
        exec(compile(raw, str(path), "exec", dont_inherit=True), m.__dict__)
        return m
    except BaseException:
        sys.modules.pop(name, None)
        raise


def _identity(st):
    # Reading may legitimately update atime; keep all relevant identity fields.
    return (st.st_dev,st.st_ino,st.st_mode,st.st_nlink,st.st_size,
            st.st_mtime_ns,st.st_ctime_ns,getattr(st,"st_file_attributes",0),
            getattr(st,"st_birthtime_ns",None))


def _preflight():
    """Only the independently pinned verifier entry, never candidate import."""
    path = ROOT / _ENTRY
    for parent in path.parents:
        s = parent.lstat()
        need(stat.S_ISDIR(s.st_mode) and not getattr(s,"st_file_attributes",0)&0x400)
    before = path.lstat()
    need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
         and not getattr(before,"st_file_attributes",0)&0x400
         and 0 < before.st_size <= 1024*1024 and path.resolve(strict=True)==path)
    fd=os.open(path,os.O_RDONLY|getattr(os,"O_BINARY",0)|getattr(os,"O_NOFOLLOW",0))
    with os.fdopen(fd,"rb") as f:
        inside=os.fstat(f.fileno())
        need((inside.st_dev,inside.st_ino,inside.st_size,inside.st_nlink)
             ==(before.st_dev,before.st_ino,before.st_size,before.st_nlink))
        raw=f.read(before.st_size+1)
        need(_identity(os.fstat(f.fileno()))==_identity(inside))
    need(_identity(path.lstat())==_identity(before) and len(raw)==before.st_size
         and hmac.compare_digest(hashlib.sha256(raw).hexdigest(),_ENTRY_SHA),
         "HOLD_PREFLIGHT_PIN")
    return _module("_nazera_native_rehearsal_preflight_v1",path,raw)


def _verified_dependencies(pre, source_root):
    checker, _, _ = pre._load_ports()
    raw = {}
    # External source must contain the same independently pinned dependencies.
    # Trusted verifier copies, not candidate bytes, are the only executed code.
    for relative, digest in {**pre._PINS, _ENTRY:_ENTRY_SHA, **_PINS}.items():
        data=pre._verified_dependency(relative,digest)
        path=source_root/relative
        checker._parents(path)
        observed,_=checker._read(path,1024*1024)
        need(hmac.compare_digest(observed,digest),"HOLD_SOURCE_DEPENDENCY_PIN")
        raw[relative]=data
    return raw


class _ConsoleQueue:
    """Pure bounded prefix observation; never consumes/blocks on OS input."""
    def __init__(self, snapshot):
        self._snapshot=snapshot
        self._previous=()
        self._pending=[]
        self._baseline=True
        self.poll()
        self._baseline=False

    def poll(self):
        rows=self._snapshot()
        need(type(rows) is tuple and len(rows)<=_MAX_CONSOLE_RECORDS
             and rows[:len(self._previous)]==self._previous,"HOLD_CONSOLE_QUEUE_CHANGED")
        if not self._baseline:
            for _, char in rows[len(self._previous):]:
                if char is not None:
                    need(type(char) is str and len(char)==1,"HOLD_CONSOLE_INPUT")
                    self._pending.append(char)
        self._previous=rows
        return self._pending.pop(0) if self._pending else None


class _DedicatedConsole:
    """Actual Windows PeekConsoleInputW only, exact sole process and handles."""
    def __init__(self):
        need(_windows() and threading.active_count()==1,"HOLD_DEDICATED_WINDOWS_CONSOLE")
        import ctypes as c
        from ctypes.wintypes import BOOL,DWORD,HANDLE,WORD,WCHAR
        import msvcrt
        class Key(c.Structure):
            _fields_=[("down",BOOL),("repeat",WORD),("vk",WORD),("scan",WORD),
                      ("char",WCHAR),("state",DWORD)]
        class Union(c.Union):
            _fields_=[("key",Key),("raw",c.c_ubyte*16)]
        class Record(c.Structure):
            _fields_=[("kind",WORD),("event",Union)]
        need(c.sizeof(Key)==16 and c.sizeof(Record)==20,"HOLD_CONSOLE_LAYOUT")
        k=c.WinDLL("kernel32",use_last_error=True)
        def api(name,restype,*args):
            f=getattr(k,name);f.restype=restype;f.argtypes=args;return f
        self._processes=api("GetConsoleProcessList",DWORD,c.POINTER(DWORD),DWORD)
        self._mode=api("GetConsoleMode",BOOL,HANDLE,c.POINTER(DWORD))
        self._peek=api("PeekConsoleInputW",BOOL,HANDLE,c.POINTER(Record),DWORD,c.POINTER(DWORD))
        self._c,self._D,self._Record,self._ms=c,DWORD,Record,msvcrt
        self._streams=(sys.stdin,sys.stdout,sys.stderr)
        self._handles=tuple(msvcrt.get_osfhandle(s.fileno()) for s in self._streams)
        self._verify()
        self._queue=_ConsoleQueue(self._snapshot)

    def _verify(self):
        pids=(self._D*2)()
        need(self._processes(pids,2)==1 and pids[0]==os.getpid()
             and threading.active_count()==1
             and all(a is b for a,b in zip(self._streams,(sys.stdin,sys.stdout,sys.stderr)))
             and all(s.isatty() and self._ms.get_osfhandle(s.fileno())==h
                     and self._mode(h,self._c.byref(self._D()))
                     for s,h in zip(self._streams,self._handles)),"HOLD_DEDICATED_WINDOWS_CONSOLE")

    def _snapshot(self):
        self._verify()
        # Observe the current bounded prefix in one non-consuming snapshot.
        # A prior sampled count could omit newly appended records; the sentinel
        # slot detects overflow at sampling. Stable-prefix/sole-console checks
        # remain strict. Input arrival alone is not proof of the earlier HOLD.
        rows=(self._Record*(_MAX_CONSOLE_RECORDS+1))();observed=self._D()
        need(self._peek(self._handles[0],rows,len(rows),self._c.byref(observed)),
             "HOLD_CONSOLE_SNAPSHOT")
        need(observed.value<=_MAX_CONSOLE_RECORDS,"HOLD_CONSOLE_QUEUE_LIMIT")
        result=[]
        for row in rows[:observed.value]:
            char=None
            if row.kind==1 and row.event.key.down:
                key=row.event.key
                need(key.repeat==1,"HOLD_CONSOLE_INPUT")
                if key.char=="\x00":
                    need(key.vk in (0x10,0x14,0xA0,0xA1),"HOLD_CONSOLE_INPUT")
                else:char=key.char
            elif row.kind not in (1,2,4,8,16):
                raise Hold("HOLD_CONSOLE_INPUT")
            result.append((bytes(row),char))
        self._verify()
        return tuple(result)

    def poll(self):
        return self._queue.poll()


def _bounded_nonce(poll,deadline_ns,*,clock=time.monotonic_ns,sleep=time.sleep,feedback=None):
    """One editable, masked hex token; no acceptance before Enter, no raw echo."""
    need(type(deadline_ns) is int and clock()<deadline_ns,"HOLD_CONSOLE_TIMEOUT")
    chars=[]
    def progress():
        if feedback is not None:feedback(len(chars))
        need(clock()<deadline_ns,"HOLD_CONSOLE_TIMEOUT")
    progress()
    while True:
        now=clock()
        need(now<deadline_ns,"HOLD_CONSOLE_TIMEOUT")
        char=poll()
        need(clock()<deadline_ns,"HOLD_CONSOLE_TIMEOUT")
        if char is None:
            sleep(min(.02,max(0,deadline_ns-clock())/1e9))
            continue
        need(type(char) is str and len(char)==1,"HOLD_CONSOLE_INPUT")
        if char in ("\r","\n"):
            return "".join(chars)
        if char=="\b":
            if chars:chars.pop()
            progress()
            continue
        need(char in "0123456789abcdef" and len(chars)<32,"HOLD_CONSOLE_INPUT")
        chars.append(char)
        progress()


def _consent(pre,source,pin,console,prompt,*,clock=time.monotonic_ns,sleep=time.sleep,feedback=None):
    # The static intent label is displayed rather than retyped. The complete
    # 128-bit nonce, explicit Enter, single attempt, pinned source recheck,
    # dedicated console, and original absolute deadline remain mandatory.
    source._begin_consent()
    try:
        need(source.observe_source() is pin,"HOLD_SOURCE_OWNER_CHANGED")
        challenge=secrets.token_hex(16)
        deadline=clock()+_LIFETIME_NS
        prompt(challenge)
        line=_bounded_nonce(console.poll,deadline,clock=clock,sleep=sleep,feedback=feedback)
        need(hmac.compare_digest(line,challenge),"HOLD_REHEARSAL_CONSENT")
        need(source.observe_source() is pin and clock()<deadline,"HOLD_SOURCE_OR_CONSENT_CHANGED")
        return deadline
    except BaseException:
        source._poison()
        raise


def _native_modules(pre,raw):
    """Fixed trusted copies; same preflight private module/type identity."""
    _,_,retained=pre._load_ports()
    need(retained._NATIVE_ISSUER_WIRED is False,"HOLD_PRODUCTION_ISSUER_CHANGED")
    package=pre._NAMESPACE
    native=_module(package+".native",ROOT/"tools/restricted_demo/native.py",
                   raw["tools/restricted_demo/native.py"],package)
    legacy=_module(package+".run_demo",ROOT/"tools/restricted_demo/run_demo.py",
                   raw["tools/restricted_demo/run_demo.py"],package)
    # No normal product import path. Existing native file-ID helper uses this
    # one exact canonical relative import; alias the same module, not a copy.
    for name in ("tools","tools.restricted_demo"):
        need(name not in sys.modules,"HOLD_PREEXISTING_MODULE")
        module=ModuleType(name);module.__path__=();sys.modules[name]=module
    sys.modules["tools.restricted_demo.native"]=native
    sys.modules["tools"].restricted_demo=sys.modules["tools.restricted_demo"]
    sys.modules["tools.restricted_demo"].native=native
    for name in ("project_session_native_owner_v2","project_session_native_file_identity_v2"):
        _module(name,ROOT/(name+".py"),raw[name+".py"])
    return native,legacy,sys.modules["project_session_native_file_identity_v2"]


def _mutex(native,key,handle):
    """Same existing OpenMutexW/CompareObjectHandles protocol, no reacquire."""
    c=native.c
    open_mutex=native.api(native.kernel,"OpenMutexW",native.HANDLE,native.DWORD,native.BOOL,native.LPWSTR)
    compare=native.api(c.WinDLL("kernelbase",use_last_error=True),"CompareObjectHandles",
                       native.BOOL,native.HANDLE,native.HANDLE)
    name="Global\\NAZERA-profile-"+hashlib.sha256(key.encode("utf-8")).hexdigest()
    other=open_mutex(0x00100000,False,name)
    need(other and other!=handle,"HOLD_MUTEX_COMPARE")
    try:
        need(compare(handle,other),"HOLD_MUTEX_COMPARE")
    finally:
        native.checked(native.close(other))


def _rehearse(pre,source,pin,raw,source_root,manifest):
    # No native imports before exact source, OS and dedicated console checks.
    need(_windows(),"HOLD_WINDOWS_NATIVE_REQUIRED")
    _,receipt,retained=pre._load_ports()
    need(type(pin) is receipt._SourcePin
         and type(source).__module__==pre.__name__
         and type(source).__mro__[1] is retained._ReviewedSourceOwner
         and source.observe_source() is pin,"HOLD_SOURCE_OWNER_CHANGED")
    console=_DedicatedConsole()
    native,legacy,file_id=_native_modules(pre,raw)
    elevated=native.DWORD();returned=native.DWORD()
    native.checked(native.token_info(-4,20,native.c.byref(elevated),
                                    native.c.sizeof(elevated),native.c.byref(returned)))
    need(returned.value==native.c.sizeof(elevated) and elevated.value==0,"HOLD_NON_ELEVATED_REQUIRED")
    system=Path(os.environ["SystemRoot"]);legacy.directory_id(system)
    parent=ROOT.parent
    need(parent!=Path(parent.anchor),"HOLD_DEDICATED_SCRATCH_PARENT")
    pre._exclude_real_windows_profile(parent,parent)
    root_plan=legacy.plan(parent,[ROOT,source_root,manifest])
    api=file_id._Win32ReadOnly()
    root_native=file_id._canonical_local(root_plan[0])
    mapping=file_id._drive_mapping(api,root_native)
    print("DISPOSABLE OWNER ONLY | NO START | no echo; use a dedicated console")
    print(pin.commit,pin.tree,pin.manifest_sha256,flush=True)
    print("Proposed disposable root:",root_plan[0],flush=True)
    print("Confirmati EXCLUSIV proba owner offline. NU este START sau permisiune de lansare.",flush=True)
    print("Tastati doar codul de 32 caractere mici afisat. Backspace corecteaza; Enter confirma.",flush=True)
    print("Aveti 60 secunde. Se afiseaza doar numarul caracterelor tastate, nu caracterele.",flush=True)
    try:
        deadline=_consent(pre,source,pin,console,lambda text:print("COD:",text,flush=True),
                          feedback=lambda count:print(f"\rIntroduse: {count:02d}/32",end="",flush=True))
    finally:
        print(flush=True)
    need(source.observe_source() is pin and time.monotonic_ns()<deadline,"HOLD_SOURCE_OR_CONSENT_CHANGED")
    root_id=legacy.reserve(root_plan)
    proposal,owned=legacy.fresh_profile(root_plan,root_id)
    profile=proposal[0];root=root_plan[0]
    os.environ.clear();os.environ.update(legacy.child_env(system,profile))
    for name in ("identity","profile_guard","storage_paths"):
        _module(name,ROOT/(name+".py"),raw[name+".py"])
    guard,storage=sys.modules["profile_guard"],sys.modules["storage_paths"]
    paths=(root,profile);canonical=tuple(file_id._canonical_local(p) for p in paths)
    pair=(root_id,owned)
    with ExitStack() as stack:
        handles=tuple(stack.enter_context(native.locked(p)) for p in paths)
        def ids():
            need(file_id._drive_mapping(api,canonical[0])==mapping,"HOLD_DRIVE_CHANGED")
            return tuple(file_id._query_identity(api,h,"\\\\?\\"+str(p),True,p,mapping)
                         for h,p in zip(handles,canonical))
        original=ids()
        need(original[0]!=original[1] and original[0].volume==original[1].volume,
             "HOLD_DIRECTORY_IDENTITY")
        def verify():
            need(time.monotonic_ns()<deadline and source.observe_source() is pin
                 and dict(os.environ)=={k.upper():v for k,v in legacy.child_env(system,profile).items()}
                 and ids()==original and all(native.private(h) for h in handles)
                 and tuple(legacy.directory_id(p) for p in paths)==pair
                 and list(root.iterdir())==[profile],"HOLD_RETAINED_OWNER_CHANGED")
            legacy.verify_empty(*proposal,owned)
        verify()
        with storage.LOCK,guard._LOCK:
            need(storage._session_paths is None and not guard._HANDLES and guard._PID==os.getpid())
        selected=storage.session_paths(verify_fresh=verify)
        key=os.path.normcase(str(profile))
        with storage.LOCK,guard._LOCK:
            registry=guard._HANDLES;mutex=registry.get(key)
            def same():
                need(storage._session_paths is selected and type(selected) is storage.StoragePaths
                     and selected.profile is selected.workspace and selected.profile==profile
                     and guard._PID==os.getpid() and guard._HANDLES is registry
                     and type(mutex) is int and mutex>0 and registry=={key:mutex}
                     and len({*handles,mutex})==3,"HOLD_SELECTED_OWNER_CHANGED")
            same();_mutex(native,key,mutex);same()
        verify()
        with storage.LOCK,guard._LOCK:
            same();_mutex(native,key,mutex);same()
            native.checked(native.close(mutex))
            # Dedicated process retirement only. Do not reset selected singleton
            # or allow any second acquisition/operational entry in this process.
            del registry[key]
        verify()
        # Final identity/emptiness was measured with original handles retained.
        # Release only; post-release paths cannot prove or authorize deletion.
        cleanup = _close_without_cleanup(stack)
        return ("DISPOSABLE_NATIVE_OWNER_OBSERVED_NO_START", cleanup)


def _close_without_cleanup(stack):
    """Report closure success separately from deliberately unqualified cleanup.

    No path argument, lookup or deletion after release. Even if a cooperating
    or external process replaces a path after close, we cannot claim current
    directory identity or absence. An exception while closing is a HOLD.
    """
    need(type(stack) is ExitStack,"HOLD_RETAINED_OWNER_CHANGED")
    stack.close()
    return "DISPOSABLE_DIRECTORIES_RETAINED_CLEANUP_NOT_QUALIFIED"


def _deny_effects(event,args):
    if (event.startswith("socket.") or event in
            {"subprocess.Popen","os.system","os.startfile","os.spawn","os.exec","os.posix_spawn",
             "os.fork","os.forkpty","webbrowser.open","urllib.Request",
             "os.rmdir","os.remove","os.unlink","os.rename"}
            or event=="import" and args and args[0].split(".",1)[0] in
            {"app","engine","execution_authority","external_providers","gemini_api",
             "autonomous_engine","credentials","quotas","restricted_policy"}):
        raise PermissionError("disposable owner rehearsal only")


# Fixed public diagnostic categories, never raw exception text, paths or input.
_PUBLIC_HOLD_CODES=frozenset({
    "HOLD_CONSOLE_QUEUE_CHANGED", "HOLD_CONSOLE_QUEUE_LIMIT", "HOLD_CONSOLE_INPUT",
    "HOLD_CONSOLE_SNAPSHOT", "HOLD_CONSOLE_TIMEOUT", "HOLD_DEDICATED_WINDOWS_CONSOLE",
    "HOLD_REHEARSAL_CONSENT", "HOLD_SOURCE_OR_CONSENT_CHANGED", "HOLD_SOURCE_OWNER_CHANGED",
    "HOLD_SOURCE_OWNER_POISONED", "HOLD_CONSENT_SPENT", "HOLD_NON_ELEVATED_REQUIRED",
    "HOLD_WINDOWS_NATIVE_REQUIRED", "HOLD_PREFLIGHT_PIN", "HOLD_SOURCE_DEPENDENCY_PIN",
    "HOLD_MUTEX_COMPARE", "HOLD_RETAINED_OWNER_CHANGED", "HOLD_SELECTED_OWNER_CHANGED",
    "HOLD_DIRECTORY_IDENTITY", "HOLD_DRIVE_CHANGED", "HOLD_CONSOLE_LAYOUT",
})


def _public_hold_reason(exc):
    args=exc.args
    if len(args)==1 and type(args[0]) is str and args[0] in _PUBLIC_HOLD_CODES:
        return args[0]
    return "HOLD_UNCLASSIFIED"


def main(argv=None):
    global _ATTEMPTED
    parser=argparse.ArgumentParser(description=__doc__,allow_abbrev=False)
    parser.add_argument("--rehearse-native-owner",action="store_true",required=True)
    for name in ("distribution","manifest","commit","tree","manifest-sha256"):
        parser.add_argument("--"+name,required=True)
    args=parser.parse_args(argv)
    try:
        need(not _ATTEMPTED,"HOLD_REHEARSAL_SPENT");_ATTEMPTED=True
        need(_windows() and sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode
             and threading.active_count()==1,"HOLD_WINDOWS_NATIVE_REQUIRED")
        pre=_preflight()
        need(pre._runtime_ok(),"HOLD_CLEAN_TRUSTED_VERIFIER_REQUIRED")
        source=pre._source_owner(args.distribution,args.manifest,args.commit,args.tree,args.manifest_sha256)
        pin=source.observe_source()
        raw=_verified_dependencies(pre,Path(args.distribution))
        need(source.observe_source() is pin,"HOLD_SOURCE_OWNER_CHANGED")
        sys.addaudithook(_deny_effects)
        result=_rehearse(pre,source,pin,raw,Path(args.distribution),Path(args.manifest))
        print(*result,"NO_START; AUTHORITY_FALSE")
        return 3  # native observation only; overall cleanup HOLD
    except (Exception,KeyboardInterrupt) as exc:
        print("HOLD_NATIVE_OWNER_REHEARSAL; NO_START; NO_RETRY; DISPOSABLE_CLEANUP_UNCONFIRMED_IF_CREATED")
        print("REASON:",_public_hold_reason(exc),flush=True)
        return 3


if __name__=="__main__":
    raise SystemExit(main())
