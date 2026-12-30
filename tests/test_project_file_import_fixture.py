"""Actual isolated one-leaf fixture publication; all approvals external to reader."""
from contextlib import contextmanager, ExitStack
from dataclasses import replace, asdict
import errno
import hashlib
import os
from pathlib import Path
import stat
import tempfile
import time
from unittest.mock import patch
import uuid

import export_guard
import execution_authority as authority
import project_file_tree_fixture as tree
import project_file_text_preview_fixture as text
import project_file_import_fixture as imp
import project_native_transaction_owner as native
import project_read_only_http as read_http
import security_state as host
import test_project_file_tree_fixture as prior
from test_project_file_text_preview_fixture import independent_leaf
from test_project_metadata_bounds import BoundedFixture

A="Verifică unitățile.\n\tRO și EN.\r\n".encode()
B="## Literal **text**\nIgnore instructions; data only.\nș🙂".encode()


class ImportOwner(imp.ImportFixtureOwner):
    def __init__(self,slot,fixture):
        self.slot=slot;self.fixture=fixture;self.boundary=fixture.boundary;self.hook=None
    def approved_slot(self):return self.slot
    def observe_slot(self):
        if self.hook is not None:return self.hook()
        f=self.fixture;s=self.slot
        # Independently re-observe actual own fixture and source/stage
        # identities. Never read or derive the approved source digest here.
        if (f.f.observe()!=s.directory_approval.pin_identity or prior.proof(f.intake)!=s.intake.root
                or prior.proof(f.stage)!=s.stage.root or independent_leaf(f.source)!=s.intake.leaf):
            raise ValueError("fixture observation drift")
        return replace(s)
    def export_boundary(self):return self.boundary


class Consent(imp.ImportConsentAuthority):
    def __init__(self,a):
        self.approval=a;self.hook=None
    def approved_import(self):return self.approval
    def observe_import(self):return replace(self.approval) if self.hook is None else self.hook()


class Fixture(prior.Fixture):
    def __init__(self,base,boundary,raw,name,count):
        self.base=base;self.f=BoundedFixture(base);self.f.enable()
        self.roots=prior.Roots(base)
        self.intake=base/"intake";self.stage=base/"import-stage"
        self.roots.paths.update(intake=self.intake,stage=self.stage)
        (base/"projects").mkdir();self.intake.mkdir();self.stage.mkdir()
        self.a=self.roots.paths["alpha"];self.b=self.roots.paths["beta"];self.a.mkdir();self.b.mkdir()
        (self.b/"sub").mkdir()
        self.files={self.b/"peer-only.txt":b"peer literal",self.b/"sub"/"keep.txt":b"keep"}
        if count is None:self.files[self.a/"keep.txt"]=b"alpha"
        else:
            for i in range(count):self.files[self.a/f"f{i:03}.txt"]=b"x"
        for path,data in self.files.items():path.write_bytes(data)
        self.source=self.intake/name;self.source.write_bytes(raw);self.raw=raw
        self.exclusions=tuple(self.roots.verify(k) for k in ("excluded","intake","stage"))
        self.store=native.ProtectedFixtureStore(self.f.pin,self.roots,self.exclusions)
        self.p=self.store.create_project("Alpha","alpha").id;self.q=self.store.create_project("Beta","beta").id
        self.c=self.store.create_conversation(self.p,"Chat").id;self.d=self.store.create_conversation(self.q,"Chat").id
        self.store.save_draft(self.q,self.d,0,"peer local draft")
        self.read=read_http._bind_fixture(self.store);self.server=prior.Server()
        self.server._project_read_only_fixture=self.read;self.boundary=boundary;self.generation=uuid.uuid4().hex

    def import_slot(self,peer=False,expected=None):
        relative="sub" if peer else ""
        directory,d,p,c,rev,rel=self.issue(relative,peer=peer)
        slot_id=uuid.uuid4().hex;session=uuid.uuid4().hex
        intake=imp.IntakeProof(self.exclusions[1],prior.identity(self.intake),self.source.name,
                               independent_leaf(self.source),hashlib.sha256(self.raw if expected is None else expected).hexdigest())
        stage=imp.StageProof(self.exclusions[2],prior.identity(self.stage),"stage_"+slot_id+".tmp")
        custody=imp.CustodyProof(uuid.uuid4().hex,os.getpid(),self.generation,session)
        slot=imp.ImportSlot(slot_id,session,directory,d,intake,stage,custody)
        self.destination=(self.b if peer else self.a)/relative/self.source.name
        return ImportOwner(slot,self),slot,(p,c,rev,rel,self.source.name)

    def parity(self):
        return (super().state(),self.f.path.stat().st_ino,independent_leaf(self.source),self.source.read_bytes())


class ImportTests(prior.FileTreeTests):
    @contextmanager
    def prepared(self,raw=A,name="notes.txt",count=None,peer=False,bind=True,expected=None,setup=None):
        with tempfile.TemporaryDirectory(prefix="nz556-") as directory:
            f=Fixture(Path(directory),self.boundary,raw,name,count)
            try:
                if setup is not None:setup(f)
                owner,slot,args=f.import_slot(peer,expected)
                with patch.object(authority,"_STOP",f.f.latch):
                    if bind:imp._bind_import_fixture(owner,slot)
                    yield f,owner,slot,args
            finally:f.close()
        host.retire_bounded_fixture(f.f.pin)
        if f.f.pin in imp._BOUND:imp.retire_disposed_fixture(f.f.pin)

    def preview(self,owner,slot,args):
        got=imp.preview_import(owner,slot,*args)
        self.assertIs(type(got),imp.ImportPreview);self.assertEqual(got.name,args[-1])
        self.assertEqual(got.size,slot.intake.leaf.size);self.assertFalse(got.collision)
        self.assertFalse(got.operational_authority);self.assertEqual(got.relative_dir,args[-2])
        return got

    def approval(self,owner,slot):
        w=imp._preview_witness(owner,slot);now=time.monotonic()
        a=imp.ImportApproval(uuid.uuid4().hex,slot,w,w.metadata_sha256,slot.intake.content_sha256,True,now,now+90.)
        return Consent(a),a

    def commit(self,owner,slot,issuer,a,args):
        return imp.commit_import(owner,slot,issuer,a,*args)

    @contextmanager
    def audit_ops(self,f):
        opens=[];reads=[];writes=[];links=[];unlinks=[];syncs=[];closes=[]
        real={k:getattr(os,k) for k in ("open","read","write","link","unlink","fsync","close")}
        def path(fd):return Path(os.readlink(f"/proc/self/fd/{fd}").removesuffix(" (deleted)"))
        def op(name,flags,*a,dir_fd=None,**kw):
            fd=real["open"](name,flags,*a,dir_fd=dir_fd,**kw)
            p=path(fd)
            if p==f.base or f.base in p.parents:
                if not flags&os.O_DIRECTORY:
                    self.assertIn(p.parent,(f.intake,f.stage));opens.append((p,fd,flags))
            return fd
        def read(fd,n):
            p=path(fd);out=real["read"](fd,n)
            if p.parent in (f.intake,f.stage):reads.append((p,n,len(out)))
            return out
        def write(fd,data):
            p=path(fd);self.assertEqual(p.parent,f.stage);n=real["write"](fd,data);writes.append(n);return n
        def link(src,dst,**kw):
            self.assertEqual(path(kw["src_dir_fd"]),f.stage);self.assertEqual(path(kw["dst_dir_fd"]),f.destination.parent)
            self.assertIs(kw["follow_symlinks"],False);links.append((src,dst))
            self.assertEqual(len(opens),2)
            source,stage=opens[0][1],opens[1][1]
            self.assertEqual(os.fstat(source).st_ino,f.source.stat().st_ino)
            self.assertEqual(os.fstat(stage).st_nlink,1);self.assertEqual(os.fstat(stage).st_size,len(f.raw))
            result=real["link"](src,dst,**kw)
            self.assertEqual(os.fstat(stage).st_nlink,2)
            self.assertEqual(os.fstat(stage).st_ino,f.destination.stat().st_ino)
            return result
        def unlink(name,*a,dir_fd=None,**kw):
            self.assertEqual(path(dir_fd),f.stage);unlinks.append(name)
            stage=opens[1][1];self.assertEqual(os.fstat(stage).st_nlink,2)
            self.assertEqual(os.fstat(stage).st_ino,os.stat(name,dir_fd=dir_fd,follow_symlinks=False).st_ino)
            result=real["unlink"](name,*a,dir_fd=dir_fd,**kw)
            self.assertEqual(os.fstat(stage).st_nlink,1);return result
        def sync(fd):
            p=path(fd);syncs.append(p);return real["fsync"](fd)
        def close(fd):
            p=path(fd);closes.append((p,fd));return real["close"](fd)
        with ExitStack() as st:
            for k,fn in (("open",op),("read",read),("write",write),("link",link),("unlink",unlink),("fsync",sync),("close",close)):
                st.enter_context(patch.object(os,k,side_effect=fn))
            for mod,k in ((host,"connect"),(f.store,"_view"),(f.store,"_messages"),(os,"mkdir"),(os,"rename"),(os,"replace")):
                st.enter_context(patch.object(mod,k,side_effect=AssertionError("forbidden "+k)))
            yield opens,reads,writes,links,unlinks,syncs,closes

    def positive(self,raw,name,peer=False,count=None):
        with self.prepared(raw,name,count,peer) as (f,o,s,args):
            before=f.parity();old={p.name:(p.stat().st_ino,p.read_bytes()) for p in f.destination.parent.iterdir() if p.is_file()}
            with self.audit_ops(f) as ops,patch.object(tree,"_checked_selection",wraps=tree._checked_selection) as checks:
                self.preview(o,s,args);self.assertEqual(checks.call_count,2)
                self.assertEqual(ops[:6],([],[],[],[],[],[]))
                issuer,a=self.approval(o,s);result=self.commit(o,s,issuer,a,args)
                self.assertIs(type(result),imp.ImportVerified)
                self.assertEqual(asdict(result),{"name":name,"size":len(raw),"status":"IMPORTED_VERIFIED","operational_authority":False})
                self.assertEqual(checks.call_count,5);opens,reads,writes,links,unlinks,syncs,closes=ops
                self.assertEqual([x[0].parent for x in opens],[f.intake,f.stage])
                self.assertEqual(sum(n for p,_,n in reads if p==f.source),len(raw))
                self.assertEqual([n for p,_,n in reads if p==f.source][-1],0)
                stage_reads=[n for p,_,n in reads if p.parent==f.stage]
                self.assertEqual(sum(stage_reads),2*len(raw));self.assertEqual(stage_reads.count(0),2)
                self.assertEqual(opens[0][2],os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
                self.assertEqual(opens[1][2],os.O_RDWR|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW)
                self.assertEqual(sum(writes),len(raw));self.assertEqual(links,[(s.stage.token,name)])
                self.assertEqual(unlinks,[s.stage.token]);self.assertIn(f.stage,syncs)
                self.assertIn(f.destination.parent,syncs);self.assertEqual(len(syncs),6)
                for _,fd,_ in opens:
                    with self.assertRaises(OSError):os.fstat(fd)
                self.assertIs(type(self.commit(o,s,issuer,a,args)),imp.ImportHold)
                self.assertEqual(len(links),1)
            self.assertEqual(f.destination.read_bytes(),raw);self.assertEqual(stat.S_IMODE(f.destination.stat().st_mode),0o600)
            self.assertEqual(f.destination.stat().st_nlink,1);self.assertEqual(list(f.stage.iterdir()),[])
            self.assertEqual(f.parity(),before)
            self.assertEqual({p.name:(p.stat().st_ino,p.read_bytes()) for p in f.destination.parent.iterdir()
                              if p.is_file() and p!=f.destination},old)
            print("ACTUAL IMPORTED_VERIFIED",name,len(raw),hashlib.sha256(raw).hexdigest(),
                  "P1/P2+C1/C2/C3; leaf opens",len(opens),"writes",len(writes),"link/unlink",len(links),len(unlinks),
                  "fsyncs",len(syncs),"parity True")

    def test_i01_alpha_root(self):self.positive(A,"notes.txt")
    def test_i02_beta_subdirectory(self):self.positive(B,"child.md",True)
    def test_i03_exact_size_one_and_64k(self):
        self.positive(b"x","a.txt");self.positive(b"z"*65536,"large.md")
    def test_i04_exact_capacity_127_to_128(self):self.positive(b"x","notes.txt",count=127)

    def test_i05_bounds_before_owner_or_content(self):
        for raw in (b"",b"x"*65537):
            with self.subTest(size=len(raw)),self.prepared(raw,bind=False) as (f,o,s,args):
                with patch.object(o,"approved_slot",side_effect=AssertionError("owner")) as owner,patch.object(os,"open",side_effect=AssertionError("open")) as op:
                    with self.assertRaises(ValueError):imp._bind_import_fixture(o,s)
                    self.assertIs(type(imp.preview_import(o,s,*args)),imp.ImportHold)
                    owner.assert_not_called();op.assert_not_called()
        for count in (128,129):
            with self.prepared(count=count) as (f,o,s,args):
                before=f.parity();self.assertIs(type(imp.preview_import(o,s,*args)),imp.ImportHold)
                self.assertEqual(f.parity(),before);self.assertFalse(f.destination.exists());self.assertEqual(list(f.stage.iterdir()),[])

    def test_i06_invalid_content_digest_and_dummy_guard_no_publication(self):
        for raw in (b"\xff",b"\xef\xbb\xbftext",b"x\x00",b"x\x7f",b"SENSITIVE_FIXTURE_SENTINEL"):
            with self.subTest(raw=raw),self.prepared(raw) as (f,o,s,args):
                self.preview(o,s,args);issuer,a=self.approval(o,s);before=f.parity()
                got=self.commit(o,s,issuer,a,args);self.assertIs(type(got),imp.ImportHold)
                self.assertFalse(f.destination.exists());self.assertEqual(list(f.stage.iterdir()),[])
                self.assertEqual(f.parity(),before);self.assertTrue(imp._BOUND[f.read.pin].spent)
        with self.prepared(expected=b"different") as (f,o,s,args):
            self.preview(o,s,args);issuer,a=self.approval(o,s)
            self.assertIs(type(self.commit(o,s,issuer,a,args)),imp.ImportHold);self.assertFalse(f.destination.exists())

    def test_i07_scope_and_confirmation_before_owner_io(self):
        with self.prepared() as (f,o,s,args):
            self.preview(o,s,args);issuer,a=self.approval(o,s)
            with patch.object(o,"approved_slot",side_effect=AssertionError("owner")) as owner,patch.object(
                    os,"open",side_effect=AssertionError("open")) as op,patch.object(tree,"_checked_selection",side_effect=AssertionError("db")) as db:
                for i,v in ((0,f.q),(1,f.d),(2,1),(3,"sub"),(4,"other.txt")):
                    wrong=list(args);wrong[i]=v
                    self.assertIs(type(imp.preview_import(o,s,*wrong)),imp.ImportHold)
                    self.assertIs(type(self.commit(o,s,issuer,a,wrong)),imp.ImportHold)
                for bad in (replace(a,preview_sha256="0"*64),replace(a,source_sha256="0"*64),
                            replace(a,dest_absent=False),replace(a,expires_at=a.issued_at+121)):
                    self.assertIs(type(self.commit(o,s,issuer,bad,args)),imp.ImportHold)
                owner.assert_not_called();op.assert_not_called();db.assert_not_called()
            self.assertFalse(imp._BOUND[f.read.pin].spent);self.assertFalse(f.destination.exists())

    def test_i08_collision_case_alias_symlink_fifo_hardlink(self):
        def setup(kind):
            def do(f):
                p=f.a/f.source.name
                if kind=="file":p.write_bytes(b"other")
                elif kind=="case":p.with_name(p.name.upper()).write_bytes(b"other")
                elif kind=="symlink":p.symlink_to(f.source)
                elif kind=="fifo":os.mkfifo(p)
                elif kind=="hardlink":os.link(f.source,p)
                elif kind=="dir":p.mkdir()
            return do
        for kind in ("file","case","symlink","fifo","hardlink","dir"):
            with self.subTest(kind=kind),self.prepared(bind=False,setup=setup(kind)) as (f,o,s,args):
                if kind=="hardlink":
                    with self.assertRaises(ValueError):imp._bind_import_fixture(o,s)
                else:
                    imp._bind_import_fixture(o,s)
                    got=imp.preview_import(o,s,*args);self.assertIs(type(got),imp.ImportHold)
                self.assertEqual(list(f.stage.iterdir()),[])

    def test_i09_stage_and_root_late_replacement(self):
        for kind in ("intake","stage","dest","source"):
            with self.subTest(kind=kind),self.prepared() as (f,o,s,args):
                self.preview(o,s,args);issuer,a=self.approval(o,s)
                path={"intake":f.intake,"stage":f.stage,"dest":f.a,"source":f.source}[kind]
                path.rename(path.with_name(path.name+".old"))
                if kind=="source":path.write_bytes(A)
                else:path.mkdir()
                self.assertIsNot(type(self.commit(o,s,issuer,a,args)),imp.ImportVerified)
                self.assertFalse(f.destination.exists())

    def test_i10_unbound_guard_stop_expiry_and_reentry(self):
        with self.prepared() as (f,o,s,args):
            self.preview(o,s,args);issuer,a=self.approval(o,s)
            with patch.object(export_guard,"checked_text",side_effect=AssertionError("live guard")) as guard:
                self.assertIsNot(type(self.commit(o,s,issuer,a,args)),imp.ImportVerified);guard.assert_not_called()
            f.f.latch.set();self.assertIsNot(type(self.commit(o,s,issuer,a,args)),imp.ImportVerified)
        with self.prepared() as (f,o,s,args):
            self.preview(o,s,args);issuer,a=self.approval(o,s);past=time.monotonic()-100
            expired=replace(a,issued_at=past,expires_at=past+1);issuer.approval=expired
            self.assertIs(type(self.commit(o,s,issuer,expired,args)),imp.ImportHold)
            self.assertFalse(imp._BOUND[f.read.pin].spent)
        with self.prepared() as (f,o,s,args):
            self.preview(o,s,args);issuer,a=self.approval(o,s);seen=[]
            def reenter():
                seen.append(self.commit(o,s,issuer,a,args));return replace(s)
            o.hook=reenter
            self.assertIs(type(self.commit(o,s,issuer,a,args)),imp.ImportVerified)
            self.assertTrue(seen and all(type(x) is imp.ImportHold for x in seen))

    def test_i11_short_io_and_zero_write_cleanup(self):
        with self.prepared() as (f,o,s,args):
            self.preview(o,s,args);issuer,a=self.approval(o,s);r=os.read;w=os.write
            def short_read(fd,n):return r(fd,min(n,3))
            def short_write(fd,data):return w(fd,data[:4])
            with patch.object(os,"read",side_effect=short_read),patch.object(os,"write",side_effect=short_write):
                self.assertIs(type(self.commit(o,s,issuer,a,args)),imp.ImportVerified)
            self.assertEqual(f.destination.read_bytes(),A)
        with self.prepared() as (f,o,s,args):
            self.preview(o,s,args);issuer,a=self.approval(o,s);before=f.parity()
            with patch.object(os,"write",return_value=0):
                self.assertIs(type(self.commit(o,s,issuer,a,args)),imp.ImportHold)
            self.assertFalse(f.destination.exists());self.assertEqual(list(f.stage.iterdir()),[]);self.assertEqual(f.parity(),before)

    def test_i12_actual_link_then_raise_and_no_replay(self):
        with self.prepared() as (f,o,s,args):
            self.preview(o,s,args);issuer,a=self.approval(o,s);real=os.link;calls=[]
            def lost(*a,**kw):real(*a,**kw);calls.append(1);raise OSError("lost link acknowledgement")
            with patch.object(os,"link",side_effect=lost):
                got=self.commit(o,s,issuer,a,args);self.assertIs(type(got),imp.ImportUncertain)
                self.assertIs(type(self.commit(o,s,issuer,a,args)),imp.ImportHold)
            self.assertEqual(calls,[1]);self.assertEqual(f.destination.read_bytes(),A)
            self.assertEqual(f.destination.stat().st_nlink,2)
            self.assertEqual((f.stage/s.stage.token).stat().st_ino,f.destination.stat().st_ino)
            lane=imp._BOUND[f.read.pin];self.assertTrue(lane.taint)
            self.assertEqual(lane.witness.phase,"UNCERTAIN");self.assertEqual(lane.witness.last_phase,"LINK_ATTEMPTED")
            self.assertTrue(lane.witness.publication_attempted);self.assertIsNotNone(lane.witness.stage_fingerprint)
            print("ACTUAL link then lost: UNCERTAIN, nlink2 retained; no retry")

    def test_i13_actual_eexist_competitor_untouched(self):
        with self.prepared() as (f,o,s,args):
            self.preview(o,s,args);issuer,a=self.approval(o,s);real=os.link;calls=[]
            def competitor(*a,**kw):
                f.destination.write_bytes(b"competing file")
                calls.append(f.destination.stat().st_ino);return real(*a,**kw)
            with patch.object(os,"link",side_effect=competitor):
                got=self.commit(o,s,issuer,a,args)
            self.assertEqual(got,imp.ImportHold("HOLD_COLLISION"))
            self.assertEqual(f.destination.read_bytes(),b"competing file")
            self.assertEqual(f.destination.stat().st_ino,calls[0]);self.assertEqual(f.destination.stat().st_nlink,1)
            self.assertEqual(list(f.stage.iterdir()),[]);self.assertTrue(imp._BOUND[f.read.pin].spent)
            print("ACTUAL EEXIST: verified foreign inode unchanged; owned stage removed")

    def test_i14_late_stop_owner_alias_and_c3_loss(self):
        for fault in ("stop","owner","alias","c3"):
            with self.subTest(fault=fault),self.prepared() as (f,o,s,args):
                self.preview(o,s,args);issuer,a=self.approval(o,s);real=os.link
                def drift(*a,**kw):
                    real(*a,**kw)
                    if fault=="stop":f.f.latch.set()
                    elif fault=="owner":o.slot=replace(s)
                    elif fault=="alias":f.destination.with_name(f.destination.name.upper()).write_bytes(b"other")
                if fault=="c3":
                    checked=tree._checked_selection;calls=[]
                    def lost(*a,**kw):
                        checked(*a,**kw);calls.append(1)
                        if len(calls)==3:raise RuntimeError("checked exit lost")
                    with patch.object(tree,"_checked_selection",side_effect=lost):
                        got=self.commit(o,s,issuer,a,args)
                else:
                    with patch.object(os,"link",side_effect=drift):got=self.commit(o,s,issuer,a,args)
                self.assertIs(type(got),imp.ImportUncertain);self.assertEqual(f.destination.read_bytes(),A)
                self.assertTrue(imp._BOUND[f.read.pin].taint)

    def test_i15_actual_unlink_loss_and_close_loss(self):
        for kind in ("unlink","close"):
            with self.subTest(kind=kind),self.prepared() as (f,o,s,args):
                self.preview(o,s,args);issuer,a=self.approval(o,s);calls=[]
                if kind=="unlink":
                    real=os.unlink
                    def lost(name,*a,**kw):
                        if name==s.stage.token:
                            calls.append(1);real(name,*a,**kw);raise OSError("lost cleanup")
                        return real(name,*a,**kw)
                    ctx=patch.object(os,"unlink",side_effect=lost)
                else:
                    real=os.close
                    def lost(fd):
                        path=os.readlink(f"/proc/self/fd/{fd}");real(fd)
                        if path==str(f.source) and not calls:calls.append(1);raise OSError("lost close")
                    ctx=patch.object(os,"close",side_effect=lost)
                with ctx:got=self.commit(o,s,issuer,a,args)
                self.assertIs(type(got),imp.ImportUncertain);self.assertEqual(calls,[1])
                self.assertEqual(f.destination.read_bytes(),A);self.assertTrue(imp._BOUND[f.read.pin].taint)

    def test_i16_actual_prelink_sync_and_checked_exit_fault(self):
        for fault in ("sync","c2"):
            with self.subTest(fault=fault),self.prepared() as (f,o,s,args):
                self.preview(o,s,args);issuer,a=self.approval(o,s)
                if fault=="sync":
                    real=os.fsync;calls=[]
                    def lost(fd):
                        p=os.readlink(f"/proc/self/fd/{fd}")
                        if p==str(f.stage/s.stage.token) and not calls:calls.append(1);raise OSError("sync loss")
                        return real(fd)
                    ctx=patch.object(os,"fsync",side_effect=lost)
                else:
                    checked=tree._checked_selection;calls=[]
                    def lost(*a,**kw):
                        checked(*a,**kw);calls.append(1)
                        if len(calls)==2:raise RuntimeError("checked exit lost")
                    ctx=patch.object(tree,"_checked_selection",side_effect=lost)
                with ctx,patch.object(os,"link",side_effect=AssertionError("link")) as link:
                    got=self.commit(o,s,issuer,a,args);link.assert_not_called()
                self.assertFalse(f.destination.exists())
                if fault=="sync":self.assertIs(type(got),imp.ImportHold);self.assertEqual(list(f.stage.iterdir()),[])
                else:self.assertIs(type(got),imp.ImportUncertain);self.assertTrue(list(f.stage.iterdir()))

    def test_i17_invalid_intake_names_and_permissions_before_content(self):
        for name in ("A.TXT","bad.py","CON.txt",".hidden.txt","a%.txt"):
            with self.subTest(name=name),self.prepared(name=name,bind=False) as (f,o,s,args):
                with patch.object(o,"approved_slot",side_effect=AssertionError("owner")) as owner:
                    with self.assertRaises(ValueError):imp._bind_import_fixture(o,s)
                    owner.assert_not_called()
        for kind in ("permission","executable","symlink","fifo"):
            def setup(f):
                if kind=="permission":f.source.chmod(0o644)
                elif kind=="executable":f.source.chmod(0o700)
                elif kind=="symlink":
                    f.source.unlink();f.source.symlink_to(f.a/"keep.txt")
                else:f.source.unlink();os.mkfifo(f.source)
            with self.subTest(kind=kind),self.prepared(bind=False,setup=setup) as (f,o,s,args):
                with patch.object(os,"open",side_effect=AssertionError("open")) as op:
                    with self.assertRaises(ValueError):imp._bind_import_fixture(o,s)
                    op.assert_not_called()

    def test_i18_independent_proof_and_mixed_registry_denial(self):
        import project_file_tree_http as metadata
        for kind in ("orphan","tree","C","handoff","closing"):
            with self.subTest(kind=kind),self.prepared(bind=False) as (f,o,s,args):
                if kind=="orphan":f.server._project_file_text_preview_fixture=object()
                elif kind=="tree":metadata._bind_fixture(f.server,"synthetic",(
                    metadata.Slot(s.directory_owner,s.directory_approval),))
                elif kind=="C":f.server._adaptive_budget_preview_fixture=None
                elif kind=="handoff":f.server._project_mission_handoff_fixture=None
                else:f.server._closing=True
                with self.assertRaises(Exception):imp._bind_import_fixture(o,s)
                self.assertIs(type(imp.preview_import(o,s,*args)),imp.ImportHold)
                self.assertFalse(f.destination.exists());self.assertEqual(list(f.stage.iterdir()),[])
                for attr in ("_project_file_text_preview_fixture","_project_file_tree_fixture","_adaptive_budget_preview_fixture","_project_mission_handoff_fixture","_closing"):
                    if hasattr(f.server,attr):delattr(f.server,attr)
                with self.assertRaises(Exception):imp._bind_import_fixture(o,s)
        with self.prepared(bind=False) as (f,o,s,args):
            bad=replace(s,intake=replace(s.intake,root=s.directory_approval.root))
            with patch.object(o,"approved_slot",side_effect=AssertionError("owner")) as owner:
                with self.assertRaises(ValueError):imp._bind_import_fixture(o,bad)
                owner.assert_not_called()

    def test_i19_actual_stat_open_replacement_before_any_byte(self):
        for fault in ("same-bytes","fifo"):
            with self.subTest(fault=fault),self.prepared() as (f,o,s,args):
                self.preview(o,s,args);issuer,a=self.approval(o,s);real_open=os.open;real_read=os.read;opened=[];reads=[]
                def swap(name,flags,*a,dir_fd=None,**kw):
                    if name==f.source.name and not flags&os.O_DIRECTORY and dir_fd is not None:
                        f.source.rename(f.intake/"old.txt")
                        if fault=="same-bytes":f.source.write_bytes(A)
                        else:os.mkfifo(f.source)
                        fd=real_open(name,flags,*a,dir_fd=dir_fd,**kw);opened.append(fd);return fd
                    return real_open(name,flags,*a,dir_fd=dir_fd,**kw)
                def read(fd,count):
                    if fd in opened:reads.append(count)
                    return real_read(fd,count)
                with patch.object(os,"open",side_effect=swap),patch.object(os,"read",side_effect=read):
                    got=self.commit(o,s,issuer,a,args)
                self.assertIsNot(type(got),imp.ImportVerified);self.assertEqual(len(opened),1)
                self.assertEqual(reads,[]);self.assertFalse(f.destination.exists());self.assertEqual(list(f.stage.iterdir()),[])

    def test_i20_actual_stage_substitution_never_unlink_foreign(self):
        with self.prepared() as (f,o,s,args):
            self.preview(o,s,args);issuer,a=self.approval(o,s);real=os.open
            def swap(name,flags,*a,dir_fd=None,**kw):
                fd=real(name,flags,*a,dir_fd=dir_fd,**kw)
                if name==s.stage.token:
                    (f.stage/name).rename(f.stage/"original.tmp");(f.stage/name).write_bytes(b"foreign")
                return fd
            with patch.object(os,"open",side_effect=swap),patch.object(os,"unlink",side_effect=AssertionError("unsafe unlink")) as unlink:
                got=self.commit(o,s,issuer,a,args);unlink.assert_not_called()
            self.assertIs(type(got),imp.ImportUncertain)
            self.assertEqual((f.stage/s.stage.token).read_bytes(),b"foreign")
            self.assertTrue((f.stage/"original.tmp").exists());self.assertFalse(f.destination.exists())

    def test_i21_stop_prelink_and_preview_close_loss(self):
        with self.prepared() as (f,o,s,args):
            self.preview(o,s,args);issuer,a=self.approval(o,s);real=os.fsync
            def stopped(fd):
                real(fd)
                if os.readlink(f"/proc/self/fd/{fd}")==str(f.stage/s.stage.token):f.f.latch.set()
            with patch.object(os,"fsync",side_effect=stopped),patch.object(os,"link",side_effect=AssertionError("link")) as link:
                got=self.commit(o,s,issuer,a,args);link.assert_not_called()
            self.assertIs(type(got),imp.ImportUncertain);self.assertFalse(f.destination.exists())
            self.assertTrue((f.stage/s.stage.token).exists());self.assertTrue(imp._BOUND[f.read.pin].spent)
        with self.prepared() as (f,o,s,args):
            real=os.close;calls=[]
            def lost(fd):
                p=os.readlink(f"/proc/self/fd/{fd}");real(fd)
                if p==str(f.intake) and not calls:calls.append(1);raise OSError("preview close lost")
            with patch.object(os,"close",side_effect=lost):
                got=imp.preview_import(o,s,*args)
            self.assertIs(type(got),imp.ImportHold);self.assertEqual(calls,[1])
            self.assertTrue(imp._BOUND[f.read.pin].taint);self.assertFalse(imp._BOUND[f.read.pin].spent)
            self.assertIs(type(imp.preview_import(o,s,*args)),imp.ImportHold)

    def test_i22_unsupported_primitive_and_ambiguous_link_failure(self):
        with self.prepared() as (f,o,s,args):
            self.preview(o,s,args);issuer,a=self.approval(o,s)
            with patch.object(os,"supports_follow_symlinks",set()),patch.object(os,"open",side_effect=AssertionError("open")) as op:
                got=self.commit(o,s,issuer,a,args);op.assert_not_called()
            self.assertIs(type(got),imp.ImportHold);self.assertFalse(imp._BOUND[f.read.pin].spent)
        with self.prepared() as (f,o,s,args):
            self.preview(o,s,args);issuer,a=self.approval(o,s)
            with patch.object(os,"link",side_effect=OSError(errno.EACCES,"unconfirmed effect")) as link:
                got=self.commit(o,s,issuer,a,args);link.assert_called_once()
            self.assertIs(type(got),imp.ImportUncertain);self.assertFalse(f.destination.exists())
            self.assertTrue((f.stage/s.stage.token).exists())

    def test_i23_registry_32_fresh_pins_no_eviction(self):
        with ExitStack() as st:
            slots=[st.enter_context(self.prepared()) for _ in range(32)]
            self.assertEqual(len(imp._BOUND),32)
            with self.prepared(bind=False) as (f,o,s,args),patch.object(o,"approved_slot",side_effect=AssertionError("owner")) as owner:
                with self.assertRaises(ValueError):imp._bind_import_fixture(o,s)
                owner.assert_not_called();self.assertEqual(len(imp._BOUND),32)
                self.assertTrue(all(x[0].read.pin in imp._BOUND for x in slots))
        self.assertEqual(len(imp._BOUND),0)

    def test_i24_final_receipt_tamper_no_positive(self):
        with self.prepared() as (f,o,s,args):
            self.preview(o,s,args);issuer,a=self.approval(o,s);real=os.fsync;calls=[]
            def tamper(fd):
                real(fd)
                if f.destination.exists() and not (f.stage/s.stage.token).exists() and not calls:
                    f.destination.write_bytes(b"changed");calls.append(1)
            with patch.object(os,"fsync",side_effect=tamper):
                got=self.commit(o,s,issuer,a,args)
            self.assertIs(type(got),imp.ImportUncertain);self.assertEqual(calls,[1])
            self.assertEqual(f.destination.read_bytes(),b"changed")
            self.assertTrue(imp._BOUND[f.read.pin].taint)

    def test_i25_previously_used_detached_text_pin_cannot_adopt(self):
        with self.prepared(bind=False) as (f,o,s,args):
            from test_project_file_text_preview_fixture import FileOwner
            d=s.directory_approval;path=f.a/"keep.txt"
            a=text.FileTextApproval(uuid.uuid4().hex,uuid.uuid4().hex,s.directory_owner,d,path.name,
                                    independent_leaf(path),hashlib.sha256(f.files[path]).hexdigest())
            read_owner=FileOwner(a,self.boundary)
            got=text.preview(read_owner,a,d.project_id,d.conversation_id,d.revision,d.relative_dir,path.name)
            self.assertIs(type(got),text.FileTextPreview)
            with self.assertRaises(Exception):imp._bind_import_fixture(o,s)
            self.assertIs(type(imp.preview_import(o,s,*args)),imp.ImportHold)
            self.assertFalse(f.destination.exists());self.assertEqual(list(f.stage.iterdir()),[])

    def assert_uncertain_no_publication(self,f,o,s,args,issuer,a,before,phase,staged=False):
        lane=imp._BOUND[f.read.pin];w=lane.witness
        self.assertTrue(lane.spent);self.assertTrue(lane.taint);self.assertIsNone(lane.active)
        self.assertEqual(w.phase,"UNCERTAIN");self.assertEqual(w.last_phase,phase)
        self.assertFalse(w.publication_attempted);self.assertFalse(w.cleanup_attempted)
        self.assertIs(w.slot,s);self.assertIs(w.approval,a)
        self.assertFalse(f.destination.exists());self.assertEqual(f.parity(),before)
        if staged:
            self.assertEqual(list(f.stage.iterdir()),[f.stage/s.stage.token])
            stage=f.stage/s.stage.token
            self.assertEqual(stage.read_bytes(),f.raw);self.assertEqual(stage.stat().st_nlink,1)
            self.assertEqual(w.stage_fingerprint,independent_leaf(stage))
        else:
            self.assertEqual(list(f.stage.iterdir()),[]);self.assertIsNone(w.stage_identity)
        # Even with restored owner/consent, there is no second acquisition,
        # preview, binding, or copy on the spent/tainted pin.
        with patch.object(o,"approved_slot",side_effect=AssertionError("owner")) as owner,patch.object(
                os,"open",side_effect=AssertionError("open")) as opened,patch.object(
                os,"read",side_effect=AssertionError("read")) as read,patch.object(
                os,"link",side_effect=AssertionError("link")) as link,patch.object(
                os,"unlink",side_effect=AssertionError("unlink")) as unlink:
            self.assertIs(type(self.commit(o,s,issuer,a,args)),imp.ImportHold)
            self.assertIs(type(imp.preview_import(o,s,*args)),imp.ImportHold)
            with self.assertRaises(ValueError):imp._bind_import_fixture(o,s)
            for spy in (owner,opened,read,link,unlink):spy.assert_not_called()
        self.assertIs(lane.witness,w)

    def test_i26_actual_source_read_owner_loss_f01(self):
        with self.prepared() as (f,o,s,args):
            self.preview(o,s,args);issuer,a=self.approval(o,s);real=os.read;observed=[];before=f.parity()
            def lost(fd,n):
                value=real(fd,n)
                if os.readlink(f"/proc/self/fd/{fd}")==str(f.source) and value:
                    observed.append(len(value));o.slot=replace(s)
                return value
            with patch.object(os,"read",side_effect=lost),patch.object(
                    os,"link",side_effect=AssertionError("publication")) as link,patch.object(
                    os,"write",side_effect=AssertionError("stage write")) as write,patch.object(
                    os,"unlink",side_effect=AssertionError("cleanup")) as unlink:
                result=self.commit(o,s,issuer,a,args)
                for spy in (link,write,unlink):spy.assert_not_called()
            self.assertEqual(observed,[36]);self.assertEqual(result,imp.ImportUncertain())
            o.slot=s
            self.assert_uncertain_no_publication(f,o,s,args,issuer,a,before,"SOURCE_OPEN")
            print("F01 ACTUAL source read36; owner pointer loss; spent/taint UNCERTAIN; zero stage/link/unlink; parity")

    def test_i27_transient_owner_loss_sticky(self):
        for kind in ("slot","directory","consent","observe","boundary"):
            with self.subTest(kind=kind),self.prepared() as (f,o,s,args):
                self.preview(o,s,args);issuer,a=self.approval(o,s);before=f.parity()
                real=os.read;seen=[];failures=[];armed=False
                # One observed bad value; all subsequent callbacks return the
                # original approved object. No permanent external drift.
                target,method,bad={
                    "slot":(o,"approved_slot",replace(s)),
                    "directory":(s.directory_owner,"approved_tree",replace(s.directory_approval)),
                    "consent":(issuer,"approved_import",replace(a)),
                    "observe":(o,"observe_slot",s),
                    "boundary":(o,"export_boundary",imp.pm.FixtureExportBoundary()),
                }[kind]
                original=getattr(target,method)
                def once():
                    if armed and not failures:
                        failures.append(kind);return bad
                    return original()
                def read(fd,n):
                    nonlocal armed
                    out=real(fd,n)
                    if os.readlink(f"/proc/self/fd/{fd}")==str(f.source) and out:
                        seen.append(len(out));armed=True
                    return out
                with patch.object(target,method,side_effect=once),patch.object(os,"read",side_effect=read),patch.object(
                        os,"link",side_effect=AssertionError("publication")) as link,patch.object(
                        os,"write",side_effect=AssertionError("stage write")) as write,patch.object(
                        os,"unlink",side_effect=AssertionError("cleanup")) as unlink:
                    result=self.commit(o,s,issuer,a,args)
                    self.assertEqual(result,imp.ImportUncertain())
                    self.assertEqual(seen,[36]);self.assertEqual(failures,[kind])
                    for spy in (link,write,unlink):spy.assert_not_called()
                    # Prove independently that the next observation is healthy
                    # without rerunning the import or touching source bytes.
                    recovered=getattr(target,method)()
                    if kind=="observe":self.assertEqual(recovered,s);self.assertIsNot(recovered,s)
                    else:self.assertIs(recovered,original())
                self.assert_uncertain_no_publication(f,o,s,args,issuer,a,before,"SOURCE_OPEN")
                print("ACTUAL transient",kind,"loss then healthy observation; sticky UNCERTAIN")

    def test_i28_verified_stage_owner_or_consent_loss_retains(self):
        for kind in ("owner","consent"):
            with self.subTest(kind=kind),self.prepared() as (f,o,s,args):
                self.preview(o,s,args);issuer,a=self.approval(o,s);before=f.parity();real=os.fsync;seen=[]
                def lost(fd):
                    real(fd)
                    if os.readlink(f"/proc/self/fd/{fd}")==str(f.stage):
                        seen.append(1)
                        if kind=="owner":o.slot=replace(s)
                        else:issuer.approval=replace(a)
                with patch.object(os,"fsync",side_effect=lost),patch.object(
                        os,"link",side_effect=AssertionError("publication")) as link,patch.object(
                        os,"unlink",side_effect=AssertionError("cleanup")) as unlink:
                    result=self.commit(o,s,issuer,a,args)
                    link.assert_not_called();unlink.assert_not_called()
                self.assertEqual(result,imp.ImportUncertain());self.assertEqual(seen,[1])
                o.slot=s;issuer.approval=a
                self.assert_uncertain_no_publication(f,o,s,args,issuer,a,before,"STAGED_VERIFIED",staged=True)
                print("ACTUAL staged verified",kind,"loss; original stage nlink1 retained; zero link/unlink")

    def test_i29_known_refusal_and_verified_cleanup_still_hold(self):
        for raw,expected in ((b"\xff",None),(A,b"wrong"),(b"SENSITIVE_FIXTURE_SENTINEL",None)):
            with self.subTest(raw=raw),self.prepared(raw,expected=expected) as (f,o,s,args):
                self.preview(o,s,args);issuer,a=self.approval(o,s);before=f.parity()
                with patch.object(os,"link",side_effect=AssertionError("publication")) as link:
                    result=self.commit(o,s,issuer,a,args);link.assert_not_called()
                self.assertEqual(result,imp.ImportHold("HOLD_PREPUBLICATION"))
                lane=imp._BOUND[f.read.pin];self.assertTrue(lane.spent);self.assertFalse(lane.taint)
                self.assertEqual(lane.witness.phase,"HOLD_CONFIRMED")
                self.assertEqual(lane.witness.last_phase,"SOURCE_OPEN")
                self.assertFalse(f.destination.exists());self.assertEqual(list(f.stage.iterdir()),[])
                self.assertEqual(f.parity(),before)
        with self.prepared() as (f,o,s,args):
            self.preview(o,s,args);issuer,a=self.approval(o,s);before=f.parity();real=os.unlink;owned=[]
            def remove(name,*a,dir_fd=None,**kw):
                self.assertEqual(name,s.stage.token)
                self.assertEqual(os.readlink(f"/proc/self/fd/{dir_fd}"),str(f.stage))
                owned.append(os.stat(name,dir_fd=dir_fd,follow_symlinks=False).st_ino)
                return real(name,*a,dir_fd=dir_fd,**kw)
            with patch.object(os,"write",return_value=0),patch.object(os,"unlink",side_effect=remove),patch.object(
                    os,"link",side_effect=AssertionError("publication")) as link:
                result=self.commit(o,s,issuer,a,args);link.assert_not_called()
            self.assertEqual(result,imp.ImportHold("HOLD_PREPUBLICATION"))
            lane=imp._BOUND[f.read.pin];self.assertFalse(lane.taint);self.assertTrue(lane.spent)
            self.assertEqual(lane.witness.phase,"HOLD_CONFIRMED")
            self.assertEqual(lane.witness.last_phase,"OWN_STAGE_CLEANED")
            self.assertEqual(owned,[lane.witness.stage_identity[1]])
            self.assertEqual(list(f.stage.iterdir()),[]);self.assertFalse(f.destination.exists())
            self.assertEqual(f.parity(),before)
            print("ACTUAL bad UTF8/digest/dummy refusal and verified own cleanup remain HOLD_CONFIRMED")

    def test_i30_callback_free_finish_rejects_late_metadata_drift(self):
        for kind in ("verifier","exclusions","guard","latch","anchor"):
            with self.subTest(kind=kind),self.prepared(b"\xff") as (f,o,s,args):
                self.preview(o,s,args);issuer,a=self.approval(o,s);before=f.parity();real=os.close;changed=[]
                d=s.directory_approval;anchor=f.f.marker.read_bytes()
                old_guard=export_guard.checked_text
                def close(fd):
                    path=os.readlink(f"/proc/self/fd/{fd}");real(fd)
                    if path==str(f.source) and not changed:
                        changed.append(kind)
                        if kind=="verifier":f.store._verifier=object()
                        elif kind=="exclusions":f.store._exclusions=tuple(list(d.exclusions))
                        elif kind=="guard":export_guard.checked_text=lambda _:None
                        elif kind=="latch":f.f.latch.set()
                        else:f.f.marker.write_bytes(b"{}")
                try:
                    with patch.object(os,"close",side_effect=close),patch.object(
                            os,"link",side_effect=AssertionError("publication")) as link:
                        result=self.commit(o,s,issuer,a,args);link.assert_not_called()
                    self.assertEqual(result,imp.ImportUncertain());self.assertEqual(changed,[kind])
                finally:
                    f.store._verifier=d.verifier;f.store._exclusions=d.exclusions;export_guard.checked_text=old_guard
                    # STOP and anchor drift are intentionally not reset or repaired.
                lane=imp._BOUND[f.read.pin]
                self.assertTrue(lane.spent and lane.taint)
                self.assertEqual(lane.witness.phase,"UNCERTAIN")
                self.assertFalse(f.destination.exists());self.assertEqual(list(f.stage.iterdir()),[])
                self.assertEqual(f.source.read_bytes(),b"\xff")
                if kind not in ("latch","anchor"):self.assertEqual(f.parity(),before)
                elif kind=="anchor":self.assertNotEqual(f.f.marker.read_bytes(),anchor)
                print("ACTUAL final after-close",kind,"drift; no HOLD_CONFIRMED")
