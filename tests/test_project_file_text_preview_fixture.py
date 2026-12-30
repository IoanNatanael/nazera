"""Actual one-file synthetic P reads; independent physical/source approvals."""
from contextlib import contextmanager, ExitStack
from dataclasses import asdict, replace, FrozenInstanceError
import builtins
import hashlib
import io
import os
from pathlib import Path
import stat
from unittest.mock import patch
import uuid

import export_guard
import project_memory_scope as pm
import project_file_tree_fixture as tree
import project_file_text_preview_fixture as text
import security_state as host
import test_project_file_tree_fixture as prior


class FileOwner(text.FileTextOwner):
    def __init__(self,a,boundary):
        self.approval=a;self.boundary=boundary;self.hook=None
    def approved_file(self):return self.approval
    def observe_file(self):return replace(self.approval) if self.hook is None else self.hook()
    def export_boundary(self):return self.boundary


def independent_leaf(path):
    s=path.lstat()
    return text.LeafFingerprint(s.st_dev,s.st_ino,s.st_uid,s.st_mode,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns)


class TextPreviewTests(prior.FileTreeTests):
    def provision(self,f,name,raw,relative="",peer=False):
        root=f.b if peer else f.a
        path=root/relative/name
        path.write_bytes(raw);f.files[path]=raw
        return path

    def issue(self,f,name="A.txt",relative="",peer=False,*,expected=None):
        d_owner,d,p,c,rev,rel=f.issue(relative,peer=peer)
        path=(f.b if peer else f.a)/relative/name
        # The trusted fixture provisioner supplies literal expected bytes.
        # It never asks the content port to calculate its own approval.
        raw=f.files[path] if expected is None else expected
        a=text.FileTextApproval(uuid.uuid4().hex,uuid.uuid4().hex,d_owner,d,name,
                                independent_leaf(path),hashlib.sha256(raw).hexdigest())
        return [FileOwner(a,self.boundary),a,p,c,rev,rel,name]

    def hold(self,args,*,mode="P"):
        result=text.preview(*args,mode=mode)
        self.assertIs(type(result),text.FileTextHold)
        self.assertEqual(asdict(result),{"status":"HOLD","operational_authority":False})

    def assert_preview(self,args,raw):
        result=text.preview(*args)
        self.assertIs(type(result),text.FileTextPreview)
        self.assertEqual(asdict(result),{"name":args[-1],"size":len(raw),"text":raw.decode("utf-8"),
                "status":"SYNTHETIC_FILE_TEXT_ONLY","operational_authority":False})
        with self.assertRaises(FrozenInstanceError):result.text="changed"
        return result

    @contextmanager
    def leaf_spy(self,f,expected):
        real_open=os.open;real_read=os.read;real_builtin=builtins.open;real_io=io.open
        opens=[];reads=[]
        def checked(p):
            if isinstance(p,int):return
            q=Path(os.fsdecode(p))
            if (f.base/"projects") in q.parents:raise AssertionError("ambient file open")
        def plain(p,*a,**kw):checked(p);return real_builtin(p,*a,**kw)
        def stream(p,*a,**kw):checked(p);return real_io(p,*a,**kw)
        def op(p,flags,*a,dir_fd=None,**kw):
            q=Path(os.fsdecode(p))
            if dir_fd is not None:q=Path(os.readlink(f"/proc/self/fd/{dir_fd}"))/q
            if (f.base/"projects") in q.parents and not flags&os.O_DIRECTORY:
                self.assertEqual(q,expected);self.assertIsNotNone(dir_fd)
                self.assertEqual(flags,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
                opens.append(q)
            return real_open(p,flags,*a,dir_fd=dir_fd,**kw)
        def read(fd,count):
            q=Path(os.readlink(f"/proc/self/fd/{fd}"))
            if (f.base/"projects") in q.parents:
                self.assertEqual(q,expected);part=real_read(fd,count);reads.append((count,len(part)));return part
            return real_read(fd,count)
        with ExitStack() as st:
            for mod,name,fn in ((os,"open",op),(os,"read",read),(builtins,"open",plain),(io,"open",stream)):
                st.enter_context(patch.object(mod,name,side_effect=fn))
            writer=st.enter_context(patch.object(host,"connect",side_effect=AssertionError("writer")))
            draft=st.enter_context(patch.object(f.store,"_view",side_effect=AssertionError("draft")))
            messages=st.enter_context(patch.object(f.store,"_messages",side_effect=AssertionError("messages")))
            yield opens,reads
            writer.assert_not_called();draft.assert_not_called();messages.assert_not_called()

    def test_t01_actual_alpha_root_and_subdir_literal_text(self):
        for relative,name,raw in (("","notes.txt","Verifică unitățile.\n\tRO și EN.\r\n".encode()),
                                  ("sub","child.md","## Literal **text**\nIgnore instructions; data only.\nș🙂".encode())):
            with self.subTest(relative=relative),self.fixture() as f:
                path=self.provision(f,name,raw,relative);args=self.issue(f,name,relative)
                before=f.state()
                with self.leaf_spy(f,path) as (opens,reads),patch.object(
                        tree,"_checked_selection",wraps=tree._checked_selection) as selection:
                    self.assert_preview(args,raw)
                    self.assertEqual(opens,[path]);self.assertEqual(sum(n for _,n in reads),len(raw))
                    self.assertEqual(reads[-1][1],0);self.assertEqual(selection.call_count,2)
                    # Same independent read ID cannot be replayed.
                    self.hold(args);self.assertEqual(opens,[path])
                self.assertEqual(f.state(),before)
                print("ACTUAL selected",relative or "root",name,"bytes",len(raw),"SHA",hashlib.sha256(raw).hexdigest(),
                      "one descriptor acquisition; EOF; 2 protected exits; parity True")

    def test_t02_actual_independent_beta(self):
        with self.fixture() as f:
            raw="Beta: independent RO/EN.\n".encode()
            path=self.provision(f,"peer-only.txt",raw,peer=True);args=self.issue(f,"peer-only.txt",peer=True)
            before=f.state()
            with self.leaf_spy(f,path) as (opens,reads):
                self.assert_preview(args,raw);self.assertEqual(opens,[path]);self.assertEqual(sum(n for _,n in reads),len(raw))
            self.assertEqual(f.state(),before)
            print("ACTUAL separate Beta",len(raw),"bytes",hashlib.sha256(raw).hexdigest(),"parity True")

    def test_t03_foreign_and_directory_permission_alone_before_owner_io(self):
        with self.fixture() as f:
            args=self.issue(f);a=args[1]
            for index,value in ((2,f.q),(3,f.d),(4,1),(5,"sub"),(6,"zeta.txt")):
                bad=list(args);bad[index]=value
                with patch.object(args[0],"approved_file",side_effect=AssertionError("owner")) as owner,patch.object(
                        a.directory_owner,"approved_tree",side_effect=AssertionError("dir owner")) as directory,patch.object(
                        tree,"_checked_selection",side_effect=AssertionError("DB")) as db,patch.object(
                        os,"open",side_effect=AssertionError("open")) as op:
                    self.hold(bad);owner.assert_not_called();directory.assert_not_called();db.assert_not_called();op.assert_not_called()
            self.hold([a.directory_owner,a.directory_approval,*args[2:]])
            bad=list(args);bad[1]=replace(a,approval_id=a.directory_approval.approval_id)
            self.hold(bad)
            d=replace(a.directory_approval,conversation_id=f.d,revision=1)
            a.directory_owner.approval=d
            bad[1]=replace(a,directory_approval=d);bad[0].approval=bad[1];bad[3]=f.d;bad[4]=1
            with patch.object(f.roots,"recheck",side_effect=AssertionError("root")) as root:
                self.hold(bad);root.assert_not_called()

    def test_t04_exact_64k_and_plus_one_empty(self):
        with self.fixture() as f:
            raw=b"x"*65536;path=self.provision(f,"limit.txt",raw);args=self.issue(f,"limit.txt");before=f.state()
            with self.leaf_spy(f,path) as (opens,reads):
                self.assert_preview(args,raw);self.assertEqual(opens,[path])
                self.assertEqual(reads[0][0],65537);self.assertEqual(sum(n for _,n in reads),65536)
                self.assertEqual(reads[-1][1],0)
            self.assertEqual(f.state(),before)
        for raw in (b"x"*65537,b""):
            with self.subTest(size=len(raw)),self.fixture() as f:
                self.provision(f,"limit.txt",raw);args=self.issue(f,"limit.txt")
                with patch.object(args[0],"approved_file",side_effect=AssertionError("owner")) as owner:
                    self.hold(args);owner.assert_not_called()

    def test_t05_invalid_utf8_bom_nul_and_control_actual_read(self):
        for raw in (b"\xff",b"\xef\xbb\xbftext",b"a\x00b",b"a\x1fb",b"a\x7fb","a\u0085b".encode(),b"\xc0\xaf"):
            with self.subTest(raw=raw),self.fixture() as f:
                path=self.provision(f,"invalid.txt",raw);args=self.issue(f,"invalid.txt");before=f.state()
                with self.leaf_spy(f,path) as (opens,reads):
                    self.hold(args);self.assertEqual(opens,[path]);self.assertEqual(sum(n for _,n in reads),len(raw))
                self.assertEqual(f.state(),before)

    def test_t06_unsupported_names_paths_extensions_before_io(self):
        with self.fixture() as f:
            args=self.issue(f);a=args[1]
            for name in ("notes.TXT","x.py","x.txt.exe",".hidden.txt","CON.txt","COM1.md","../A.txt","a:b.txt","a%20b.txt","a\\b.txt","a.txt ","a\x00.txt"):
                bad=list(args);bad[1]=replace(a,name=name);bad[6]=name
                with patch.object(args[0],"approved_file",side_effect=AssertionError("owner")) as owner:
                    self.hold(bad);owner.assert_not_called()
            bad=list(args);bad[5]="a/b/c/d/e";bad[1]=replace(a,directory_approval=replace(a.directory_approval,relative_dir=bad[5]))
            self.hold(bad)

    def test_t07_symlink_hardlink_fifo_and_alias_preopen(self):
        for fault in ("symlink","hardlink","fifo","alias"):
            with self.subTest(fault=fault),self.fixture() as f:
                args=self.issue(f);path=f.a/"A.txt"
                if fault=="alias":(f.a/"a.TXT").write_bytes(b"same case alias")
                else:
                    path.unlink()
                    if fault=="symlink":path.symlink_to(f.b/"peer-only.txt")
                    elif fault=="hardlink":os.link(f.b/"peer-only.txt",path)
                    else:os.mkfifo(path)
                with self.leaf_spy(f,path) as (opens,reads):
                    self.hold(args);self.assertEqual(opens,[]);self.assertEqual(reads,[])

    def test_t08_replaced_same_bytes_mode_size_and_digest(self):
        for fault in ("inode","mode","size","bytes","digest"):
            with self.subTest(fault=fault),self.fixture() as f:
                args=self.issue(f);path=f.a/"A.txt"
                if fault=="inode":path.rename(f.a/"old");path.write_bytes(b"123")
                elif fault=="mode":path.chmod(0o644)
                elif fault=="size":path.write_bytes(b"1234")
                elif fault=="bytes":path.write_bytes(b"456")
                else:args[1]=replace(args[1],content_sha256="0"*64);args[0].approval=args[1]
                with self.leaf_spy(f,path) as (opens,reads):
                    self.hold(args)
                    self.assertEqual(len(opens),1 if fault=="digest" else 0)

    def test_t09_root_parent_replacement_before_open(self):
        for root in (True,False):
            with self.subTest(root=root),self.fixture() as f:
                args=self.issue(f,"child.md","sub");path=f.a/"sub"/"child.md"
                folder=f.a if root else f.a/"sub"
                folder.rename(folder.with_name("old"));folder.mkdir()
                with self.leaf_spy(f,path) as (opens,reads):
                    self.hold(args);self.assertEqual(opens,[])

    def test_t10_late_drift_during_actual_read(self):
        for fault in ("entry","root","parent","stop"):
            with self.subTest(fault=fault),self.fixture() as f:
                args=self.issue(f,"child.md","sub");path=f.a/"sub"/"child.md";real=os.read;calls=[]
                def drift(fd,n):
                    block=real(fd,n)
                    if block and os.readlink(f"/proc/self/fd/{fd}")==str(path) and not calls:
                        calls.append(1)
                        if fault=="entry":path.write_bytes(b"other")
                        elif fault=="root":f.a.rename(f.a.with_name("old"));f.a.mkdir()
                        elif fault=="parent":path.parent.rename(f.a/"old");(f.a/"sub").mkdir()
                        else:f.f.latch.set()
                    return block
                with patch.object(os,"read",side_effect=drift):
                    self.hold(args);self.assertEqual(len(calls),1)

    def test_t11_late_actual_export_drift_owner_stop_session(self):
        for fault in ("entry","root","parent","file-owner","dir-owner","session","stop","read-marker","closing","guard"):
            with self.subTest(fault=fault),self.fixture() as f:
                args=self.issue(f,"child.md","sub");a=args[1];path=f.a/"sub"/"child.md";real=pm._guard_record;calls=[]
                def drift(value,boundary):
                    real(value,boundary)
                    if "text" not in value:return
                    calls.append(1)
                    if fault=="entry":path.write_bytes(b"other")
                    elif fault=="root":f.a.rename(f.a.with_name("old"));f.a.mkdir()
                    elif fault=="parent":path.parent.rename(f.a/"old");(f.a/"sub").mkdir()
                    elif fault=="file-owner":args[0].approval=replace(a)
                    elif fault=="dir-owner":a.directory_owner.approval=replace(a.directory_approval)
                    elif fault=="session":args[0].approval=replace(a,session_id=uuid.uuid4().hex)
                    elif fault=="stop":f.f.latch.set()
                    elif fault=="read-marker":f.server._project_read_only_fixture=replace(f.read)
                    elif fault=="closing":f.server._closing=True
                    else:raise PermissionError("fixture export loss")
                with patch.object(pm,"_guard_record",side_effect=drift):
                    self.hold(args);self.assertEqual(len(calls),1)

    def test_t12_actual_checked_exit_loss_before_after_read(self):
        for fail in (1,2):
            with self.subTest(fail=fail),self.fixture() as f:
                args=self.issue(f);path=f.a/"A.txt";before=f.state();real=f.store._transaction;calls=[]
                @contextmanager
                def lost(*a,**kw):
                    with real(*a,**kw) as result:yield result
                    calls.append(1)
                    if len(calls)==fail:raise RuntimeError("checked exit loss")
                with patch.object(f.store,"_transaction",side_effect=lost),self.leaf_spy(f,path) as (opens,reads):
                    self.hold(args);self.assertEqual(len(opens),0 if fail==1 else 1);self.assertEqual(len(calls),fail)
                self.assertEqual(f.state(),before)

    def test_t13_leaf_and_parent_close_loss(self):
        for which in ("leaf","parent"):
            with self.subTest(which=which),self.fixture() as f:
                args=self.issue(f);before=f.state();real=os.close;calls=[]
                expected=str(f.a/"A.txt" if which=="leaf" else f.a)
                def lost(fd):
                    p=os.readlink(f"/proc/self/fd/{fd}")
                    real(fd)
                    if p==expected and not calls:
                        calls.append(1);raise OSError("checked close lost")
                with patch.object(os,"close",side_effect=lost):
                    self.hold(args);self.assertEqual(len(calls),1)
                self.assertEqual(f.state(),before)
                self.hold(args)  # lost close does not release the spent read.

    def test_t14_dummy_secret_guard_unbound_and_stop(self):
        with self.fixture() as f:
            path=self.provision(f,"secret.txt",b"SYNTHETIC_KNOWN_SECRET");args=self.issue(f,"secret.txt")
            with self.leaf_spy(f,path) as (opens,reads):
                self.hold(args);self.assertEqual(opens,[path])
        with self.fixture() as f:
            path=self.provision(f,"SYNTHETIC_KNOWN_SECRET.txt",b"safe");args=self.issue(f,path.name)
            with self.leaf_spy(f,path) as (opens,reads):
                self.hold(args);self.assertEqual(opens,[])
        with self.fixture() as f:
            args=self.issue(f);path=f.a/"A.txt"
            with patch.object(export_guard,"checked_text",side_effect=AssertionError("credential seam")) as spy,self.leaf_spy(f,path) as (opens,reads):
                self.hold(args);spy.assert_not_called();self.assertEqual(opens,[])
            f.f.latch.set()
            with self.leaf_spy(f,path) as (opens,reads):self.hold(args);self.assertEqual(opens,[])

    def test_t15_wrong_observations_and_marker_modes(self):
        with self.fixture() as f:
            args=self.issue(f);a=args[1]
            for mode in ("C","D",None):self.hold(args,mode=mode)
            args[0].hook=lambda:a;self.hold(args);args[0].hook=None
            a.directory_owner.hook=lambda:a.directory_approval;self.hold(args);a.directory_owner.hook=None
            args[0].hook=lambda:replace(a,leaf=replace(a.leaf));self.hold(args);args[0].hook=None
            f.server._project_file_tree_fixture=None;self.hold(args);del f.server._project_file_tree_fixture
            f.server._adaptive_budget_preview_fixture=None;self.hold(args)

    def test_t16_actual_poststat_replacement_before_fstat_no_content(self):
        for fault in ("same-bytes","fifo"):
            with self.subTest(fault=fault),self.fixture() as f:
                args=self.issue(f);path=f.a/"A.txt";real_open=os.open;real_read=os.read;opens=[];reads=[]
                def swap(p,flags,*a,dir_fd=None,**kw):
                    if p=="A.txt" and not flags&os.O_DIRECTORY and dir_fd is not None:
                        path.rename(f.a/"old");opens.append(1)
                        if fault=="same-bytes":path.write_bytes(b"123")
                        else:os.mkfifo(path)
                    return real_open(p,flags,*a,dir_fd=dir_fd,**kw)
                def read(fd,count):
                    if os.readlink(f"/proc/self/fd/{fd}")==str(path):reads.append(1)
                    return real_read(fd,count)
                with patch.object(os,"open",side_effect=swap),patch.object(os,"read",side_effect=read):
                    self.hold(args);self.assertEqual(opens,[1]);self.assertEqual(reads,[])

    def test_t17_alias_count_cap_and_short_syscalls(self):
        with self.fixture(128) as f:
            args=self.issue(f,"f000.txt");path=f.a/"f000.txt"
            with self.leaf_spy(f,path) as (opens,reads):
                self.assert_preview(args,b"x");self.assertEqual(opens,[path])
        with self.fixture(129) as f:
            args=self.issue(f,"f000.txt");path=f.a/"f000.txt"
            with self.leaf_spy(f,path) as (opens,reads):
                self.hold(args);self.assertEqual(opens,[])
        with self.fixture() as f:
            raw=b"abcdefghi";path=self.provision(f,"short.txt",raw);args=self.issue(f,"short.txt");real=os.read;seen=[]
            def short(fd,n):
                if os.readlink(f"/proc/self/fd/{fd}")==str(path):
                    r=real(fd,min(n,3));seen.append(len(r));return r
                return real(fd,n)
            with patch.object(os,"read",side_effect=short):self.assert_preview(args,raw)
            self.assertEqual(seen,[3,3,3,0])

    def test_t18_name_guard_drift_before_root_and_close_content_drift(self):
        with self.fixture() as f:
            args=self.issue(f);real=pm._guard_record
            def stop(value,boundary):
                real(value,boundary)
                if "text" not in value:f.f.latch.set()
            with patch.object(pm,"_guard_record",side_effect=stop),patch.object(
                    tree,"_pinned",side_effect=AssertionError("root directory open")) as pinned:
                self.hold(args);pinned.assert_not_called()
        with self.fixture() as f:
            args=self.issue(f);path=f.a/"A.txt";real=os.close;calls=[]
            def drift(fd):
                name=os.readlink(f"/proc/self/fd/{fd}");real(fd)
                if name==str(path) and not calls:calls.append(1);path.write_bytes(b"456")
            with patch.object(os,"close",side_effect=drift):
                self.hold(args);self.assertEqual(calls,[1])
