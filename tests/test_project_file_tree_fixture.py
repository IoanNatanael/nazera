"""Fresh disposable real POSIX directories; independent root and read approvals."""
from contextlib import contextmanager, ExitStack
from dataclasses import asdict, replace
import builtins
import hashlib
import io
import os
from pathlib import Path
import stat
import tempfile
import unittest
from unittest.mock import patch
import uuid

import execution_authority as authority
import restricted_policy
import export_guard
import project_memory_scope as pm
import project_file_tree_fixture as tree
import project_native_transaction_owner as native
from project_scope import RootProof
import project_read_only_http as read_http
import security_state as host
from test_project_metadata_bounds import BoundedFixture


def identity(path):
    st=path.lstat()
    if not stat.S_ISDIR(st.st_mode):raise ValueError("fixture directory")
    return tree.DirectoryIdentity(st.st_dev,st.st_ino,st.st_uid)


def proof(path):
    # Independent host test oracle: actual lstat, never the listing helpers.
    paths=tuple(reversed(path.parents))
    def oid(p):
        s=p.lstat()
        if not stat.S_ISDIR(s.st_mode):raise ValueError("not a real directory")
        return "posix:%d:%d:%d"%(s.st_dev,s.st_ino,s.st_uid)
    return RootProof(str(path),str(path),oid(path),tuple(map(str,paths)),
                     tuple(oid(p) for p in paths),"VERIFIED")


class Roots:
    def __init__(self,base):
        self.paths={"alpha":base/"projects"/"alpha",
                    "beta":base/"projects"/"beta","excluded":base/"profile"}
    def verify(self,key):
        if key not in self.paths:return "DENIED"
        try:return proof(self.paths[key])
        except (OSError,ValueError):return "CHANGED"
    def recheck(self,p):
        for path in self.paths.values():
            if p.canonical_key==str(path) and p.canonical_path==str(path):
                try:
                    current=proof(path)
                    return current if current.object_identity==p.object_identity else "CHANGED"
                except (OSError,ValueError):return "CHANGED"
        return "DENIED"


class Owner(tree.FileTreeOwner):
    def __init__(self,a,boundary):
        self.approval=a;self.boundary=boundary;self.hook=None
    def approved_tree(self):return self.approval
    def observe_tree(self):return replace(self.approval) if self.hook is None else self.hook()
    def export_boundary(self):return self.boundary


class Server:
    pass


class Fixture:
    def __init__(self,base,boundary,count):
        self.base=base;self.f=BoundedFixture(base);self.f.enable()
        self.roots=Roots(base)
        (base/"projects").mkdir()
        self.a=self.roots.paths["alpha"];self.b=self.roots.paths["beta"]
        self.a.mkdir();self.b.mkdir()
        (self.b/"peer-only.txt").write_bytes(b"PEER_CONTENT")
        self.files={self.b/"peer-only.txt":b"PEER_CONTENT"}
        if count is None:
            (self.a/"sub").mkdir();(self.a/"empty").mkdir()
            for path,data in ((self.a/"zeta.txt",b"abcdef"),(self.a/"A.txt",b"123"),
                              (self.a/"sub"/"child.md",b"hello")):
                path.write_bytes(data);self.files[path]=data
        else:
            for i in range(count):
                path=self.a/f"f{i:03}.txt";path.write_bytes(b"x");self.files[path]=b"x"
        self.store=native.ProtectedFixtureStore(self.f.pin,self.roots,(self.roots.verify("excluded"),))
        self.p=self.store.create_project("Alpha","alpha").id
        self.q=self.store.create_project("Beta","beta").id
        self.c=self.store.create_conversation(self.p,"Chat").id
        self.d=self.store.create_conversation(self.q,"Chat").id
        self.store.save_draft(self.q,self.d,0,"peer local draft")
        self.read=read_http._bind_fixture(self.store)
        self.server=Server();self.server._project_read_only_fixture=self.read
        self.boundary=boundary;self.generation=uuid.uuid4().hex

    def issue(self,relative="",*,peer=False):
        root,p,c,rev=(self.b,self.q,self.d,1) if peer else (self.a,self.p,self.c,0)
        nodes=[root]
        if relative:
            for token in relative.split("/"):nodes.append(nodes[-1]/token)
        a=tree.FileTreeApproval(uuid.uuid4().hex,self.server,self.read,self.store._lease,
              self.f.observe(),self.generation,self.roots,self.store._exclusions,self.f.latch,
              p,c,rev,self.f.pair(),hashlib.sha256(self.f.marker.read_bytes()).hexdigest(),
              proof(root),relative,tuple(identity(n) for n in nodes))
        owner=Owner(a,self.boundary)
        return owner,a,p,c,rev,relative

    def state(self):
        return (self.f.path.read_bytes(),self.f.marker.read_bytes(),self.f.rows(),
                tuple((str(p),p.lstat().st_ino,p.read_bytes()) for p in sorted(self.files)))

    def close(self):
        self.f.close()


class FileTreeTests(unittest.TestCase):
    def setUp(self):
        self.boundary=pm.FixtureExportBoundary()
        self.enterContext(patch.object(export_guard,"checked_text",self.boundary.checked_text))

    @contextmanager
    def fixture(self,count=None):
        with tempfile.TemporaryDirectory(prefix="nz556-") as directory:
            f=Fixture(Path(directory),self.boundary,count)
            try:
                with patch.object(authority,"_STOP",f.f.latch):yield f
            finally:f.close()
        host.retire_bounded_fixture(f.f.pin)

    def hold(self,args,*,mode="P"):
        self.assertEqual(tree.list_directory(*args,mode=mode),tree.FileTreeHold())
        self.assertEqual(asdict(tree.FileTreeHold()),{"status":"HOLD","operational_authority":False})

    def assert_rows(self,args,expected):
        result=tree.list_directory(*args)
        self.assertIs(type(result),tree.FileTree)
        self.assertEqual([(r.name,r.kind,r.size) for r in result.entries],expected)
        self.assertFalse(result.operational_authority)
        return result

    def test_01_actual_two_projects_root_child_empty_no_content(self):
        with self.fixture() as f:
            a=f.issue();b=f.issue(peer=True);sub=f.issue("sub");empty=f.issue("empty")
            before=f.state()
            calls=[];real_open=os.open;real_builtin=builtins.open;real_io=io.open
            def check_file(x):
                if isinstance(x,int):return
                p=Path(os.fsdecode(x))
                if p==f.base/"projects" or (f.base/"projects") in p.parents:
                    raise AssertionError("content open")
            def plain(x,*a,**kw):
                check_file(x);return real_builtin(x,*a,**kw)
            def stream(x,*a,**kw):
                check_file(x);return real_io(x,*a,**kw)
            def open_dir(x,flags,*a,dir_fd=None,**kw):
                # Product's directory handles are read-only; any attempt to
                # open selected/root descendant content is rejected by spy.
                p=Path(os.fsdecode(x))
                if dir_fd is not None:
                    p=Path(os.readlink(f"/proc/self/fd/{dir_fd}"))/p
                if p==f.base/"projects" or (f.base/"projects") in p.parents:
                    self.assertTrue(flags&os.O_DIRECTORY and flags&os.O_NOFOLLOW)
                    self.assertFalse(flags&(os.O_WRONLY|os.O_RDWR|os.O_CREAT|os.O_TRUNC))
                return real_open(x,flags,*a,dir_fd=dir_fd,**kw)
            real_scan=os.scandir
            def scan(fd):
                self.assertIs(type(fd),int)
                calls.append(os.readlink(f"/proc/self/fd/{fd}"))
                return real_scan(fd)
            with patch.object(os,"open",side_effect=open_dir),patch.object(os,"scandir",side_effect=scan),patch.object(
                    builtins,"open",side_effect=plain),patch.object(io,"open",side_effect=stream),patch.object(
                    f.store,"_view",side_effect=AssertionError("draft")),patch.object(
                    f.store,"_messages",side_effect=AssertionError("messages")),patch.object(
                    host,"connect",side_effect=AssertionError("writer")):
                self.assert_rows(a,[("A.txt","FILE",3),("empty","DIRECTORY",0),("sub","DIRECTORY",0),("zeta.txt","FILE",6)])
                self.assertNotIn(str(f.b),calls)
                self.assert_rows(sub,[("child.md","FILE",5)])
                self.assert_rows(empty,[])
                self.assertNotIn(str(f.b),calls)
                self.assert_rows(b,[("peer-only.txt","FILE",12)])
            self.assertEqual(f.state(),before)
            print("ACTUAL selected alpha root 4 child 1 empty 0 beta root 1; descriptor-only scans",len(calls),"parity True")

    def test_02_foreign_and_unapproved_before_owner_root_io(self):
        with self.fixture() as f:
            args=list(f.issue())
            for index,value in ((2,f.q),(3,f.d),(4,1),(5,"sub")):
                bad=list(args);bad[index]=value
                with patch.object(args[0],"approved_tree",side_effect=AssertionError("owner")) as owner,patch.object(
                        f.roots,"recheck",side_effect=AssertionError("root")) as root,patch.object(
                        os,"scandir",side_effect=AssertionError("scan")) as scan:
                    self.hold(bad);owner.assert_not_called();root.assert_not_called();scan.assert_not_called()
            # Even a maliciously preapproved composite which does not exist
            # must fail _owned before _scope, actual protected query only.
            args[1]=replace(args[1],conversation_id=f.d,revision=1)
            args[0].approval=args[1];args[3]=f.d;args[4]=1
            with patch.object(f.roots,"recheck",side_effect=AssertionError("root")) as root:
                self.hold(args);root.assert_not_called()

    def test_03_path_tokens(self):
        with self.fixture() as f:
            args=list(f.issue())
            for path in ("/","../sub","sub/..","sub//x","sub/","./sub","a:b","a%2fb",
                         "\\\\host\\share","a\\b",".hidden","CON","com1.txt","LPT²","NUL",
                         "foo.","foo ","a\x00b","a\nb","é","a/b/c/d/e/f","x"*513,""):
                if path=="":continue
                bad=list(args);bad[1]=replace(args[1],relative_dir=path);bad[5]=path
                with patch.object(args[0],"approved_tree",side_effect=AssertionError("owner")) as owner:
                    self.hold(bad);owner.assert_not_called()
            # Original synthetic string proof cannot be elevated to a root.
            bad=list(args);bad[1]=replace(args[1],root=RootProof("synthetic:root","root","object:root",("x",),("y",),"VERIFIED"))
            self.hold(bad)

    def test_04_bad_names_case_and_hidden(self):
        for name in (".hidden","NUL.txt","a.","a ","a:b","a%b","a\\b","café","a\nb","a.TXT"):
            with self.subTest(name=name),self.fixture() as f:
                args=f.issue();(f.a/name).write_bytes(b"unsafe")
                with patch.object(os,"open",wraps=os.open) as op:
                    self.hold(args)
                self.assertTrue((f.a/name).is_file())
        with self.fixture() as f:
            args=f.issue("sub");(f.a/"SUB").mkdir();self.hold(args)

    def test_05_symlink_hardlink_fifo_no_content_open(self):
        for fault in ("symlink","hardlink","fifo"):
            with self.subTest(fault=fault),self.fixture() as f:
                args=f.issue();p=f.a/"unsafe.txt"
                if fault=="symlink":p.symlink_to(f.b/"peer-only.txt")
                elif fault=="hardlink":os.link(f.b/"peer-only.txt",p)
                else:os.mkfifo(p)
                self.hold(args)
                self.assertTrue(p.lstat().st_ino>0)

    def test_06_exact_128(self):
        with self.fixture(128) as f:
            args=f.issue();before=f.state()
            result=self.assert_rows(args,[(f"f{i:03}.txt","FILE",1) for i in range(128)])
            self.assertEqual(len(result.entries),128);self.assertEqual(f.state(),before)
            print("ACTUAL 128 entries, two bounded passes, parity True")

    def test_07_129_hold(self):
        with self.fixture(129) as f:
            args=f.issue();before=f.state()
            self.hold(args);self.assertEqual(f.state(),before)
            print("ACTUAL 129 entries HOLD, no partial")

    def test_08_root_and_subdir_replacement(self):
        for root in (True,False):
            with self.subTest(root=root),self.fixture() as f:
                args=f.issue("" if root else "sub");path=f.a if root else f.a/"sub"
                path.rename(path.with_name("old"));path.mkdir()
                self.hold(args)

    def test_09_late_drift_during_enum(self):
        for fault in ("root","subdir","entry","extra"):
            with self.subTest(fault=fault),self.fixture() as f:
                args=f.issue("sub");real=tree._entries;calls=[]
                def drift(fd):
                    result=real(fd);calls.append(1)
                    if len(calls)>1:return result
                    if fault=="root":f.a.rename(f.a.with_name("old"));f.a.mkdir()
                    elif fault=="subdir":(f.a/"sub").rename(f.a/"old");(f.a/"sub").mkdir()
                    elif fault=="entry":(f.a/"sub"/"child.md").write_bytes(b"other")
                    else:(f.a/"sub"/"extra").write_bytes(b"x")
                    return result
                with patch.object(tree,"_entries",side_effect=drift) as scan:
                    self.hold(args);self.assertEqual(scan.call_count,2 if fault=="entry" else 1)

    def test_10_owner_stop_and_mixed(self):
        with self.fixture() as f:
            args=f.issue();a=args[1]
            for mode in ("C","D",None):self.hold(args,mode=mode)
            for attr in ("_adaptive_budget_preview_fixture","_project_mission_handoff_fixture","_closing"):
                setattr(f.server,attr,True);self.hold(args);delattr(f.server,attr)
            args[0].hook=lambda:a;self.hold(args)
            args[0].hook=None
            f.f.latch.set();self.hold(args)

    def test_11_late_owner_stop_export(self):
        for fault in ("owner","stop","secret","content"):
            with self.subTest(fault=fault),self.fixture() as f:
                args=f.issue();real=pm._guard_record
                if fault=="secret":(f.a/"SYNTHETIC_KNOWN_SECRET").write_bytes(b"x")
                def drift(value,boundary):
                    real(value,boundary)
                    if "entries" in value:
                        if fault=="owner":args[0].approval=replace(args[1])
                        elif fault=="stop":f.f.latch.set()
                        elif fault=="content":(f.a/"A.txt").write_bytes(b"456")
                with patch.object(pm,"_guard_record",side_effect=drift):
                    self.hold(args)

    def test_12_checked_exit_loss_before_and_after_enumeration(self):
        for fail in (1,2,3):
            with self.subTest(fail=fail),self.fixture() as f:
                args=f.issue();before=f.state();real=f.store._transaction;calls=[]
                @contextmanager
                def lost(*a,**kw):
                    with real(*a,**kw) as result:yield result
                    calls.append(1)
                    if len(calls)==fail:raise RuntimeError("checked exit loss")
                with patch.object(f.store,"_transaction",side_effect=lost),patch.object(
                        tree,"_entries",wraps=tree._entries) as scan:
                    self.hold(args)
                    self.assertEqual(scan.call_count,0 if fail==1 else 1)
                self.assertEqual(f.state(),before)

    def test_13_stale_revision_pair_and_root_proof(self):
        with self.fixture() as f:
            args=f.issue();f.store.save_draft(f.p,f.c,0,"changed")
            self.hold(args)
        with self.fixture() as f:
            args=list(f.issue());args[1]=replace(args[1],anchor_sha256="0"*64);args[0].approval=args[1]
            self.hold(args)
        with self.fixture() as f:
            args=list(f.issue());args[1]=replace(args[1],root=proof(f.b),directories=(identity(f.b),));args[0].approval=args[1]
            with patch.object(os,"scandir",side_effect=AssertionError("scan")) as spy:
                self.hold(args);spy.assert_not_called()

    def test_14_late_same_bytes_inode_and_stop_marker(self):
        with self.fixture() as f:
            args=f.issue();real=pm._guard_record
            def swap(value,boundary):
                real(value,boundary)
                if "entries" in value:
                    p=f.a/"A.txt"
                    p.rename(f.a/"old.txt")
                    p.write_bytes(b"123")
                    (f.a/"old.txt").unlink()
            with patch.object(pm,"_guard_record",side_effect=swap):self.hold(args)
        with self.fixture() as f:
            import stop_signal
            args=f.issue();(f.f.workspace/stop_signal.NAME).write_bytes(b"STOP\n")
            with patch.object(os,"scandir",side_effect=AssertionError("scan")) as scan:
                self.hold(args);scan.assert_not_called()

    def test_15_owner_observation_anchor_and_unbound_guard(self):
        with self.fixture() as f:
            args=list(f.issue());a=args[1]
            args[0].hook=lambda:replace(a,exclusions=tuple(list(a.exclusions)))
            self.hold(args);args[0].hook=None
            a1=replace(a,generation="0"*32);args[1]=a1;args[0].approval=a1
            self.hold(args)
            args[1]=a;args[0].approval=a
            with patch.object(export_guard,"checked_text",side_effect=AssertionError("credential seam")) as spy:
                self.hold(args);spy.assert_not_called()
            self.assert_rows(args,[("A.txt","FILE",3),("empty","DIRECTORY",0),("sub","DIRECTORY",0),("zeta.txt","FILE",6)])

    def test_16_root_and_child_symlink_and_wrong_identity(self):
        for root in (True,False):
            with self.subTest(root=root),self.fixture() as f:
                args=f.issue("" if root else "sub");path=f.a if root else f.a/"sub"
                old=path.with_name("old");path.rename(old);path.symlink_to(old,target_is_directory=True)
                self.hold(args)
        with self.fixture() as f:
            args=list(f.issue("sub"));a=args[1]
            args[1]=replace(a,directories=(a.directories[0],replace(a.directories[1],ino=a.directories[1].ino+1)))
            args[0].approval=args[1];self.hold(args)

    def test_17_orphan_isolation_and_forged_profile_no_marker_io(self):
        with self.fixture() as f:
            args=list(f.issue());a=args[1]
            fake=str(f.base.parent/"nz556-other"/"profile")
            ident=replace(a.pin_identity,profile=fake,workspace=fake+"/workspace",database=fake+"/workspace/studio.sqlite")
            args[1]=replace(a,pin_identity=ident);args[0].approval=args[1]
            with patch.object(tree.stop_signal,"requested",side_effect=AssertionError("foreign stat")) as spy:
                self.hold(args);spy.assert_not_called()
            args[1]=a;args[0].approval=a
            f.server._project_mission_handoff_fixture=None
            self.hold(args);del f.server._project_mission_handoff_fixture
            self.hold(args)
