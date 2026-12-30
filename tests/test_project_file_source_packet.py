"""Fresh detached selected source preparation, actual reads and independent oracle."""
from contextlib import contextmanager
from dataclasses import asdict, replace, FrozenInstanceError
import hashlib
import json
import os
from pathlib import Path
from unittest.mock import patch
import uuid

import project_file_source_packet as source
import project_file_text_preview_fixture as file
import project_file_tree_fixture as tree
import project_memory_scope as pm
import test_project_file_text_preview_fixture as prior


def oracle(raw, source_id, p, c, revision):
    # Independent byte-slicing oracle. Backtrack only when the next byte
    # continues a UTF8 scalar; no producer call, no scalar accumulation.
    chunks = []
    offset = 0
    while offset < len(raw):
        end = min(offset+1024, len(raw))
        while end < len(raw) and raw[end] & 0xC0 == 0x80:
            end -= 1
        data = raw[offset:end]
        chunks.append({"source_id":source_id,"project_id":p,"conversation_id":c,
                       "revision":revision,"ordinal":len(chunks),"start_byte":offset,
                       "end_byte":end,"content_sha256":hashlib.sha256(data).hexdigest(),
                       "text":data.decode("utf-8")})
        offset = end
    return json.dumps({"domain":"NAZERA/selected-source-packet/v1",
                       "policy":"utf8-scalar-greedy-1024-no-overlap-v1",
                       "source_id":source_id,"project_id":p,"conversation_id":c,
                       "revision":revision,"content_bytes":len(raw),
                       "content_sha256":hashlib.sha256(raw).hexdigest(),"chunks":chunks,
                       "status":"SOURCE_PACKET_SYNTHETIC_NOT_INDEXED",
                       "operational_authority":False,"embedding":"UNKNOWN","token_count":"UNKNOWN"},
                      ensure_ascii=True,separators=(",",":"),allow_nan=False).encode("ascii")


class Issuer(source.SourcePacketIssuer):
    def __init__(self,a):
        self.approval=a
        self.hook=None
    def approved_source(self):
        return self.approval
    def observe_source(self):
        return replace(self.approval) if self.hook is None else self.hook()


class PacketTests(prior.TextPreviewTests):
    def packet_args(self,f,name,raw,relative="",peer=False,*,expected=None):
        path=self.provision(f,name,raw,relative,peer=peer)
        args=self.issue(f,name,relative,peer=peer,expected=expected)
        owner,fa,p,c,rev,rel,name=args
        sid=uuid.uuid4().hex
        known=raw if expected is None else expected
        try:wire=oracle(known,sid,p,c,rev)
        except UnicodeError:wire=b"invalid"
        issuer=Issuer(None)
        a=source.SourcePacketApproval(uuid.uuid4().hex,issuer,owner,fa,sid,
                "utf8-scalar-greedy-1024-no-overlap-v1",fa.content_sha256,
                hashlib.sha256(wire).hexdigest())
        issuer.approval=a
        return path,[issuer,a,p,c,rev,rel,name],wire

    def denied(self,args,*,mode="P"):
        result=source.prepare_source_packet(*args,mode=mode)
        self.assertIs(type(result),source.SourcePacketHold)
        self.assertEqual(asdict(result),{"status":"HOLD","operational_authority":False})

    def positive(self,f,path,args,raw,wire):
        before=f.state()
        physical=(f.f.path.lstat().st_ino,f.f.marker.lstat().st_ino,
                  tuple(prior.independent_leaf(p) for p in sorted(f.files)))
        with self.leaf_spy(f,path) as (opens,reads),patch.object(
                tree,"_checked_selection",wraps=tree._checked_selection) as selection:
            result=source.prepare_source_packet(*args)
            self.assertIs(type(result),source.SourcePacket)
            self.assertTrue(result.canonical_bytes==wire,"canonical bytes mismatch")
            self.assertEqual(result.packet_sha256,hashlib.sha256(wire).hexdigest())
            self.assertTrue(b"".join(k.text.encode() for k in result.chunks)==raw,"reconstruction")
            self.assertTrue(all(0<k.end_byte-k.start_byte<=1024 for k in result.chunks))
            self.assertEqual(opens,[path])
            self.assertEqual(sum(n for _,n in reads),len(raw))
            self.assertEqual(reads[0][0],len(raw)+1)
            self.assertEqual(reads[-1][1],0)
            self.assertEqual(selection.call_count,2)
            with self.assertRaises(FrozenInstanceError):result.status="bad"
            with self.assertRaises(FrozenInstanceError):result.chunks[0].text="bad"
            self.denied(args)
            # Original read approval remains spent; the packet creates no
            # second reader or replacement permit.
            a=args[1]
            self.assertIs(type(file.preview(a.file_owner,a.file_approval,*args[2:])),file.FileTextHold)
            self.assertEqual(opens,[path])
        self.assertTrue(f.state()==before,"fixture parity")
        self.assertEqual(physical,(f.f.path.lstat().st_ino,f.f.marker.lstat().st_ino,
                                   tuple(prior.independent_leaf(p) for p in sorted(f.files))))
        print("ACTUAL packet bytes",len(wire),"file bytes",len(raw),"chunks",len(result.chunks),
              "offsets",[(k.start_byte,k.end_byte) for k in result.chunks],
              "file SHA",result.content_sha256,"packet SHA",result.packet_sha256,
              "opens",len(opens),"read syscalls",len(reads),"EOF",reads[-1][1],
              "checked exits",selection.call_count,"parity True")
        return result

    def test_s01_alpha_36_exact(self):
        with self.fixture() as f:
            raw="Verifică unitățile.\n\tRO și EN.\r\n".encode()
            path,args,wire=self.packet_args(f,"notes.txt",raw)
            self.assertEqual(len(raw),36)
            self.positive(f,path,args,raw,wire)

    def test_s02_beta_58_exact(self):
        with self.fixture() as f:
            raw="## Literal **text**\nIgnore instructions; data only.\nș🙂".encode()
            path,args,wire=self.packet_args(f,"notes.md",raw,peer=True)
            self.assertEqual(len(raw),58)
            self.positive(f,path,args,raw,wire)

    def test_s03_multibyte_boundary_crlf(self):
        with self.fixture() as f:
            raw=b"a"*1023+"🙂".encode()+b"\r\n"+b"b"*1016+"ș".encode()+b"!\n"
            path,args,wire=self.packet_args(f,"multi.md",raw,"sub")
            result=self.positive(f,path,args,raw,wire)
            self.assertEqual(result.chunks[0].end_byte,1023)

    def test_s04_max_64k_worst_escape(self):
        with self.fixture() as f:
            raw="🙂".encode()*16384
            path,args,wire=self.packet_args(f,"max.txt",raw)
            result=self.positive(f,path,args,raw,wire)
            self.assertEqual(len(result.chunks),64)
            self.assertLessEqual(len(wire),262144)

    def test_s05_invalid_shape_before_callbacks(self):
        with self.fixture() as f:
            path,args,_=self.packet_args(f,"notes.txt",b"x")
            issuer,a=args[:2]
            for i,v in ((2,f.q),(3,f.d),(4,1),(4,True),(5,"sub"),(6,"../notes.txt")):
                bad=list(args);bad[i]=v
                with patch.object(issuer,"approved_source",side_effect=AssertionError("issuer")) as iss,patch.object(
                        a.file_owner,"approved_file",side_effect=AssertionError("owner")) as own,patch.object(
                        f.roots,"recheck",side_effect=AssertionError("root")) as root,patch.object(
                        os,"open",side_effect=AssertionError("open")) as op:
                    self.denied(bad);iss.assert_not_called();own.assert_not_called();root.assert_not_called();op.assert_not_called()
            for aa in (replace(a,policy="other"),replace(a,source_id="0"*32),
                       replace(a,approval_id=a.file_approval.approval_id),
                       replace(a,expected_file_sha256="0"*64),
                       replace(a,expected_packet_sha256="bad")):
                with patch.object(issuer,"approved_source",side_effect=AssertionError("issuer")) as iss:
                    self.denied([issuer,aa,*args[2:]]);iss.assert_not_called()
            self.denied(args,mode="C");self.denied(args,mode="D")
            self.denied([a.file_owner,a,*args[2:]])
            wrong=Issuer(a)
            with patch.object(wrong,"approved_source",side_effect=AssertionError("foreign issuer")) as port:
                self.denied([wrong,a,*args[2:]]);port.assert_not_called()
            self.positive(f,path,args,b"x",oracle(b"x",a.source_id,*args[2:5]))

    def test_s06_stale_issuer_observation_before_read(self):
        for fault in ("pointer","observation","file","directory"):
            with self.subTest(fault=fault),self.fixture() as f:
                path,args,_=self.packet_args(f,"notes.txt",b"x")
                issuer,a=args[:2]
                if fault=="pointer":issuer.approval=replace(a)
                elif fault=="observation":issuer.hook=lambda:a
                elif fault=="file":a.file_owner.approval=replace(a.file_approval)
                else:a.file_approval.directory_owner.approval=replace(a.file_approval.directory_approval)
                with self.leaf_spy(f,path) as (opens,reads):
                    self.denied(args);self.assertEqual((opens,reads),([],[]))
                    issuer.approval=a;issuer.hook=None
                    self.denied(args);self.assertEqual(opens,[])

    def test_s07_wrong_packet_digest_after_single_read(self):
        with self.fixture() as f:
            path,args,_=self.packet_args(f,"notes.txt",b"x")
            args[1]=replace(args[1],expected_packet_sha256="0"*64);args[0].approval=args[1]
            before=f.state()
            with self.leaf_spy(f,path) as (opens,reads):
                self.denied(args);self.denied(args)
                self.assertEqual(opens,[path]);self.assertEqual(reads[-1][1],0)
            self.assertTrue(f.state()==before)

    def test_s08_prior_file_preview_never_adopted(self):
        with self.fixture() as f:
            path,args,_=self.packet_args(f,"notes.txt",b"x")
            a=args[1]
            with self.leaf_spy(f,path) as (opens,reads):
                self.assertIs(type(file.preview(a.file_owner,a.file_approval,*args[2:])),file.FileTextPreview)
                with patch.object(args[0],"approved_source",side_effect=AssertionError("issuer")) as iss:
                    self.denied(args);iss.assert_not_called()
                self.assertEqual(opens,[path])

    def test_s09_invalid_bytes_and_cap(self):
        for raw in (b"\xff",b"a\x00b",b"\xef\xbb\xbftext",b"x"*65537,b""):
            with self.subTest(size=len(raw)),self.fixture() as f:
                path,args,_=self.packet_args(f,"notes.txt",raw)
                with self.leaf_spy(f,path) as (opens,reads):
                    self.denied(args);self.assertEqual(len(opens),int(0<len(raw)<=65536))

    def test_s10_link_root_and_same_bytes_replacement(self):
        for fault in ("link","hardlink","root","inode"):
            with self.subTest(fault=fault),self.fixture() as f:
                path,args,_=self.packet_args(f,"notes.txt",b"x")
                if fault=="root":f.a.rename(f.a.with_name("old"));f.a.mkdir()
                else:
                    path.rename(path.with_name("old.txt"))
                    if fault=="link":path.symlink_to(f.b/"peer-only.txt")
                    elif fault=="hardlink":os.link(path.with_name("old.txt"),path)
                    else:path.write_bytes(b"x")
                with self.leaf_spy(f,path) as (opens,reads):
                    self.denied(args);self.assertEqual((opens,reads),([],[]))

    def test_s11_mixed_orphan_sticky_before_content(self):
        for marker in ("_project_file_tree_fixture","_project_file_text_preview_fixture",
                       "_project_file_import_fixture","_operator_import_rehearsal",
                       "_project_mission_handoff_fixture"):
            with self.subTest(marker=marker),self.fixture() as f:
                path,args,_=self.packet_args(f,"notes.txt",b"x")
                setattr(f.server,marker,None)
                with self.leaf_spy(f,path) as (opens,reads):
                    self.denied(args);delattr(f.server,marker)
                    self.assertEqual((opens,reads),([],[]))
                path,args,_=self.packet_args(f,"fresh.txt",b"x")
                with self.leaf_spy(f,path) as (opens,reads):
                    self.denied(args);self.assertEqual((opens,reads),([],[]))

    def test_s12_late_export_owner_stop_and_guard(self):
        for fault in ("issuer","owner","stop","entry","guard","anchor"):
            with self.subTest(fault=fault),self.fixture() as f:
                path,args,_=self.packet_args(f,"notes.txt",b"x")
                a=args[1];real=pm._guard_record
                hits=[]
                def drift(value,boundary):
                    real(value,boundary)
                    if "chunks" not in value:return
                    hits.append(1)
                    if fault=="issuer":args[0].approval=replace(a)
                    elif fault=="owner":a.file_owner.approval=replace(a.file_approval)
                    elif fault=="stop":f.f.latch.set()
                    elif fault=="entry":path.write_bytes(b"y")
                    elif fault=="anchor":f.f.marker.write_bytes(b"invalid")
                    else:raise PermissionError("fixture guard loss")
                with self.leaf_spy(f,path) as (opens,reads),patch.object(pm,"_guard_record",side_effect=drift):
                    self.denied(args);self.denied(args)
                    self.assertEqual(opens,[path]);self.assertEqual(hits,[1])

    def test_s13_checked_exit_loss(self):
        for fail in (1,2):
            with self.subTest(fail=fail),self.fixture() as f:
                path,args,_=self.packet_args(f,"notes.txt",b"x")
                before=f.state();real=f.store._transaction;calls=[]
                @contextmanager
                def lost(*a,**kw):
                    with real(*a,**kw) as result:yield result
                    calls.append(1)
                    if len(calls)==fail:raise RuntimeError("checked exit loss")
                with patch.object(f.store,"_transaction",side_effect=lost),self.leaf_spy(f,path) as (opens,reads):
                    self.denied(args);self.denied(args)
                    self.assertEqual(len(opens),fail-1);self.assertEqual(len(calls),fail)
                self.assertTrue(f.state()==before)

    def test_s14_close_loss_and_postclose_drift(self):
        for fault in ("leaf-close","parent-close","issuer","owner","entry","stop","parent"):
            with self.subTest(fault=fault),self.fixture() as f:
                path,args,_=self.packet_args(f,"notes.txt",b"x","sub")
                real=os.close;calls=[];a=args[1]
                target=str(path if fault=="leaf-close" else path.parent)
                def drift(fd):
                    actual=os.readlink(f"/proc/self/fd/{fd}");real(fd)
                    if actual!=target or calls:return
                    calls.append(1)
                    if fault.endswith("-close"):raise OSError("checked close loss")
                    if fault=="issuer":args[0].approval=replace(a)
                    elif fault=="owner":a.file_owner.approval=replace(a.file_approval)
                    elif fault=="entry":path.write_bytes(b"y")
                    elif fault=="stop":f.f.latch.set()
                    else:path.parent.rename(f.a/"old");path.parent.mkdir()
                with patch.object(os,"close",side_effect=drift),self.leaf_spy(f,path) as (opens,reads):
                    self.denied(args);self.denied(args)
                    self.assertEqual(opens,[path]);self.assertEqual(calls,[1])

    def test_s15_postclose_callback_detects_physical_drift(self):
        with self.fixture() as f:
            path,args,_=self.packet_args(f,"notes.txt",b"x")
            issuer,a=args[:2];real=os.close;closed=[];changed=[]
            def close(fd):
                actual=os.readlink(f"/proc/self/fd/{fd}");real(fd)
                if actual==str(path.parent):closed.append(1)
            def observe():
                if closed and not changed:
                    changed.append(1)
                    path.rename(path.with_name("old.txt"));path.write_bytes(b"x")
                return replace(a)
            issuer.hook=observe
            with patch.object(os,"close",side_effect=close),self.leaf_spy(f,path) as (opens,reads):
                self.denied(args);self.assertEqual(opens,[path]);self.assertEqual(changed,[1])

    def test_s16_reentry_and_dummy_secret_no_packet(self):
        with self.fixture() as f:
            path,args,wire=self.packet_args(f,"notes.txt",b"x")
            issuer,a=args[:2];seen=[]
            def observe():
                if not seen:seen.append(1);self.denied(args)
                return replace(a)
            issuer.hook=observe
            self.positive(f,path,args,b"x",wire)
            self.assertEqual(seen,[1])
        with self.fixture() as f:
            raw=b"x"*1015+b"SYNTHETIC_KNOWN_SECRET"
            path,args,_=self.packet_args(f,"notes.txt",raw)
            with self.leaf_spy(f,path) as (opens,reads):
                self.denied(args);self.assertEqual(opens,[path])

    def test_s17_actual_registered_http_then_removed(self):
        import project_file_tree_http as bridge
        with self.fixture() as f:
            path,args,_=self.packet_args(f,"notes.txt",b"x")
            d=args[1].file_approval
            binding=bridge._bind_fixture(f.server,"synthetic-source-test",
                                         (bridge.Slot(d.directory_owner,d.directory_approval),))
            self.assertIs(bridge._registered(f.server)[0],binding)
            delattr(f.server,bridge.ATTR)
            with self.leaf_spy(f,path) as (opens,reads),patch.object(
                    args[0],"approved_source",side_effect=AssertionError("issuer")) as issuer:
                self.denied(args)
                setattr(f.server,bridge.ATTR,binding)
                self.denied(args)
                issuer.assert_not_called();self.assertEqual((opens,reads),([],[]))
            self.assertEqual(bridge._registered(f.server),(None,503))

    def test_s18_actual_import_lane_not_adopted(self):
        import test_project_file_import_fixture as imp_tests
        # The existing host-only import binding is genuine but never previewed,
        # consented or executed. This is not a replay of any historical import.
        with imp_tests.ImportTests.prepared(self) as (f,owner,slot,_):
            path,args,_=self.packet_args(f,"notes-source.txt",b"x")
            before=f.parity()
            with self.leaf_spy(f,path) as (opens,reads),patch.object(
                    args[0],"approved_source",side_effect=AssertionError("issuer")) as issuer:
                self.denied(args);issuer.assert_not_called()
                self.assertEqual((opens,reads),([],[]))
            self.assertTrue(f.parity()==before)

    def test_s19_actual_read_loss_and_midread_purpose_loss(self):
        for fault in ("read","issuer"):
            with self.subTest(fault=fault),self.fixture() as f:
                path,args,_=self.packet_args(f,"notes.txt",b"x")
                a=args[1];real=os.read;calls=[];before=f.state()
                def drift(fd,n):
                    data=real(fd,n)
                    if data and os.readlink(f"/proc/self/fd/{fd}")==str(path):
                        calls.append(len(data))
                        if fault=="read":raise OSError("read result unavailable")
                        args[0].approval=replace(a)
                    return data
                with patch.object(os,"read",side_effect=drift),self.leaf_spy(f,path) as (opens,reads):
                    self.denied(args);self.denied(args)
                    self.assertEqual(opens,[path]);self.assertEqual(calls,[1])
                self.assertTrue(f.state()==before)

    def test_s20_actual_forged_selected_root_and_revision(self):
        for fault in ("root","revision"):
            with self.subTest(fault=fault),self.fixture() as f:
                path,args,_=self.packet_args(f,"notes.txt",b"x")
                a=args[1];fa=a.file_approval;d=fa.directory_approval
                if fault=="root":
                    # Validly shaped, actual foreign root identity, but not
                    # the selected project's persisted association.
                    _,foreign,*_=f.issue(peer=True)
                    d=replace(d,root=foreign.root,directories=foreign.directories)
                else:
                    d=replace(d,revision=1);args[4]=1
                fa=replace(fa,directory_approval=d);fa.directory_owner.approval=d
                a.file_owner.approval=fa
                args[1]=replace(a,file_approval=fa);args[0].approval=args[1]
                before=f.state()
                with self.leaf_spy(f,path) as (opens,reads),patch.object(
                        tree,"_pinned",side_effect=AssertionError("root opened")) as pinned:
                    self.denied(args);pinned.assert_not_called()
                    self.assertEqual((opens,reads),([],[]))
                self.assertTrue(f.state()==before)

    def test_s21_unknown_close_no_new_source_lane(self):
        with self.fixture() as f:
            path,args,_=self.packet_args(f,"notes.txt",b"x")
            next_path,next_args,_=self.packet_args(f,"other.txt",b"y")
            before=f.state();real=os.close;calls=[]
            def lost(fd):
                actual=os.readlink(f"/proc/self/fd/{fd}");real(fd)
                if actual==str(path) and not calls:
                    calls.append(1)
                    raise OSError("checked close loss")
            with patch.object(os,"close",side_effect=lost),self.leaf_spy(f,path) as (opens,reads):
                self.denied(args);self.assertEqual(opens,[path]);self.assertEqual(calls,[1])
            with self.leaf_spy(f,next_path) as (opens,reads),patch.object(
                    next_args[0],"approved_source",side_effect=AssertionError("issuer")) as issuer:
                self.denied(next_args);issuer.assert_not_called()
                self.assertEqual((opens,reads),([],[]))
            self.assertTrue(f.state()==before)
