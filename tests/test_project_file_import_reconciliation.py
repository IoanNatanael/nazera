"""Fresh actual A1 once, independent A2 read-only evidence. No favorable mocks."""
from contextlib import contextmanager, ExitStack
from dataclasses import asdict, replace
import errno
import hashlib
import os
from pathlib import Path
import tempfile
import time
from unittest.mock import patch
import uuid

import export_guard
import project_file_import_fixture as imp
import project_file_import_reconciliation as rec
import project_file_tree_fixture as tree
import security_state as host
import test_project_file_import_fixture as prior
from test_project_file_text_preview_fixture import independent_leaf

A=prior.A
B=prior.B


class ReadOwner(rec.ReconciliationOwner):
    def __init__(self,p,f):
        self.p=p;self.f=f;self.boundary=f.boundary;self.hook=None
    def approved_read(self):return self.p
    def observe_read(self):
        if self.hook is not None:return self.hook()
        p=self.p;f=self.f
        if (f.f.observe()!=p.slot.directory_approval.pin_identity
                or tree._fingerprint(f.stage.stat())!=p.stage_parent
                or tree._fingerprint(f.destination.parent.stat())!=p.destination_parent):
            raise ValueError("current namespace lost")
        # Independent literal input digest; observe metadata only.
        if p.leaf_kind!="NONE":
            path=f.destination if p.leaf_kind=="DESTINATION" else f.stage/p.slot.stage.token
            if independent_leaf(path)!=p.leaf:raise ValueError("leaf observation lost")
        return replace(p)
    def export_boundary(self):return self.boundary


class ReconciliationTests(prior.ImportTests):
    @contextmanager
    def fixture(self,*a,**kw):
        pin=None
        with self.prepared(*a,**kw) as items:
            pin=items[0].read.pin
            yield items
        if pin in rec._BOUND:rec.retire_disposed_fixture(pin)

    def issue(self,f,o,s,kind,bind=True,ttl=90.):
        lane=imp._BOUND[f.read.pin];w=lane.witness;now=time.monotonic()
        path=f.destination if kind=="DESTINATION" else f.stage/s.stage.token
        leaf=independent_leaf(path) if kind!="NONE" else None
        p=rec.ReconciliationPermit(uuid.uuid4().hex,lane,s,o,lane.preview,w,lane.taint,
            tree._fingerprint(f.stage.stat()),tree._fingerprint(f.destination.parent.stat()),
            kind,leaf,s.intake.content_sha256,now,now+ttl)
        owner=ReadOwner(p,f)
        if bind:rec._bind_fixture(owner,p)
        return owner,p

    def outcome(self,owner,p,args):
        return rec.reconcile(owner,p,*args)

    def original(self,f):
        l=imp._BOUND[f.read.pin]
        return l,l.owner,l.slot,l.preview,l.witness,l.spent,l.taint,l.active,l.sequence

    def state(self,f):
        def files(path):
            return tuple(sorted((p.name,independent_leaf(p),p.read_bytes()) for p in path.iterdir() if p.is_file()))
        return f.parity(),files(f.stage),files(f.destination.parent),tree._fingerprint(f.stage.stat()),tree._fingerprint(f.destination.parent.stat())

    def assert_original(self,f,before):
        after=self.original(f)
        for a,b in zip(after[:5],before[:5]):self.assertIs(a,b)
        self.assertEqual(after[5:],before[5:])

    @contextmanager
    def read_only(self,f,expected_path=None):
        opened=[];reads=[];closed=[]
        real_open=os.open;real_read=os.read;real_close=os.close
        def op(name,flags,*a,dir_fd=None,**kw):
            self.assertFalse(flags&(os.O_WRONLY|os.O_RDWR|os.O_CREAT|os.O_TRUNC|os.O_APPEND))
            if not flags&os.O_DIRECTORY:
                self.assertIsNotNone(expected_path)
                self.assertIsNotNone(dir_fd)
                self.assertEqual(Path(os.readlink(f"/proc/self/fd/{dir_fd}"))/name,expected_path)
                self.assertEqual(flags,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
            fd=real_open(name,flags,*a,dir_fd=dir_fd,**kw)
            if not flags&os.O_DIRECTORY:opened.append(fd)
            return fd
        def read(fd,n):
            self.assertIn(fd,opened);value=real_read(fd,n);reads.append(len(value));return value
        def close(fd):
            if fd in opened:closed.append(fd)
            return real_close(fd)
        with ExitStack() as st:
            st.enter_context(patch.object(os,"open",side_effect=op))
            st.enter_context(patch.object(os,"read",side_effect=read))
            st.enter_context(patch.object(os,"close",side_effect=close))
            for mod,k in ((os,"write"),(os,"link"),(os,"unlink"),(os,"rename"),(os,"replace"),
                          (os,"fsync"),(os,"mkdir"),(host,"connect"),(f.store,"_view"),(f.store,"_messages"),
                          (imp,"commit_import"),(imp,"_bind_import_fixture"),(imp,"_start")):
                st.enter_context(patch.object(mod,k,side_effect=AssertionError("forbidden "+k)))
            yield opened,reads,closed

    def once(self,f,o,s,args,kind,status,verify=True):
        owner,p=self.issue(f,o,s,kind)
        original=self.original(f);before=self.state(f)
        path=None if kind=="NONE" else f.destination if kind=="DESTINATION" else f.stage/s.stage.token
        with self.read_only(f,path) as ops,patch.object(tree,"_checked_selection",wraps=tree._checked_selection) as checks:
            got=self.outcome(owner,p,args)
            self.assertEqual(got,rec.ReconciliationObservation(status))
            self.assertEqual(asdict(got),{"status":status,"operational_authority":False})
            self.assertEqual(checks.call_count,2)
            self.assertEqual(len(ops[0]),0 if path is None else 1)
            if path is None:self.assertEqual(ops[1:],([],[]))
            else:
                self.assertEqual(sum(ops[1]),p.leaf.size);self.assertEqual(ops[1][-1],0)
                self.assertEqual(ops[2],ops[0])
            self.assertEqual(self.outcome(owner,p,args),rec.ReconciliationHold())
            self.assertEqual(checks.call_count,2)
            with self.assertRaises(ValueError):rec._bind_fixture(owner,p)
        if verify:self.assertEqual(self.state(f),before)
        self.assert_original(f,original)
        # No A1 calling during reconciliation; original actual import entry
        # remains denied (assert no owner/descriptor lookup on second attempt).
        with patch.object(o,"approved_slot",side_effect=AssertionError("owner")) as own,patch.object(
                os,"open",side_effect=AssertionError("open")) as opened:
            self.assertIs(type(imp.commit_import(o,s,prior.Consent(p.witness.approval),p.witness.approval,*args)),imp.ImportHold)
            own.assert_not_called();opened.assert_not_called()
        print("ACTUAL",status,kind,"leaf opens",len(ops[0]),"bytes",sum(ops[1]),"checked exits 2; original witness/DB/file parity")
        return owner,p

    def complete(self,o,s,args):
        self.preview(o,s,args);issuer,a=self.approval(o,s)
        self.assertIs(type(self.commit(o,s,issuer,a,args)),imp.ImportVerified)
        return issuer,a

    def test_r01_alpha_complete_observed(self):
        with self.fixture() as (f,o,s,args):
            self.complete(o,s,args)
            self.once(f,o,s,args,"DESTINATION","OBSERVED_VERIFIED_PUBLICATION")
            self.assertEqual(f.destination.read_bytes(),A)

    def test_r02_beta_and_max_bound(self):
        for raw,name,peer in ((B,"child.md",True),(b"z"*65536,"large.md",False),(b"x","a.txt",False)):
            with self.subTest(size=len(raw)),self.fixture(raw,name,peer=peer) as (f,o,s,args):
                self.complete(o,s,args);self.once(f,o,s,args,"DESTINATION","OBSERVED_VERIFIED_PUBLICATION")
                self.assertEqual(f.destination.read_bytes(),raw)

    def test_r03_expired_original_consent_not_read_authority(self):
        with self.fixture() as (f,o,s,args):
            self.preview(o,s,args);issuer,a=self.approval(o,s)
            # Real short original consent, actual A1 within it; wait until it
            # expires rather than modifying the retained approval or clock.
            a=replace(a,expires_at=a.issued_at+2.0);issuer.approval=a
            self.assertIs(type(self.commit(o,s,issuer,a,args)),imp.ImportVerified)
            time.sleep(max(0,a.expires_at-time.monotonic())+.01)
            self.assertGreaterEqual(time.monotonic(),a.expires_at)
            with patch.object(issuer,"approved_import",side_effect=AssertionError("old consent")) as old:
                self.once(f,o,s,args,"DESTINATION","OBSERVED_VERIFIED_PUBLICATION")
                old.assert_not_called()

    def test_r04_source_only_f01_observation(self):
        with self.fixture() as (f,o,s,args):
            self.preview(o,s,args);issuer,a=self.approval(o,s);real=os.read;seen=[]
            def lost(fd,n):
                val=real(fd,n)
                if os.readlink(f"/proc/self/fd/{fd}")==str(f.source) and val:
                    seen.append(len(val));o.slot=replace(s)
                return val
            with patch.object(os,"read",side_effect=lost):
                got=self.commit(o,s,issuer,a,args)
            self.assertEqual(got,imp.ImportUncertain());self.assertEqual(seen,[36])
            self.assertTrue(imp._BOUND[f.read.pin].taint)
            # Fresh trusted current observation, no A1 reset. A2 never reads source.
            o.slot=s
            self.once(f,o,s,args,"NONE","OBSERVED_NO_OWN_PUBLICATION")

    def test_r05_stage_retained_on_owner_or_consent_loss(self):
        for kind in ("owner","consent"):
            with self.subTest(kind=kind),self.fixture() as (f,o,s,args):
                self.preview(o,s,args);issuer,a=self.approval(o,s);real=os.fsync
                def lost(fd):
                    real(fd)
                    if os.readlink(f"/proc/self/fd/{fd}")==str(f.stage):
                        if kind=="owner":o.slot=replace(s)
                        else:issuer.approval=replace(a)
                with patch.object(os,"fsync",side_effect=lost):
                    self.assertEqual(self.commit(o,s,issuer,a,args),imp.ImportUncertain())
                o.slot=s;issuer.approval=a
                self.once(f,o,s,args,"STAGE","OBSERVED_NO_OWN_PUBLICATION")
                self.assertEqual((f.stage/s.stage.token).stat().st_nlink,1);self.assertFalse(f.destination.exists())

    def test_r06_actual_link_then_raise_partial(self):
        with self.fixture() as (f,o,s,args):
            self.preview(o,s,args);issuer,a=self.approval(o,s);real=os.link;calls=[]
            def lost(*a,**kw):
                real(*a,**kw);calls.append(1);raise OSError("lost")
            with patch.object(os,"link",side_effect=lost):
                self.assertEqual(self.commit(o,s,issuer,a,args),imp.ImportUncertain())
            self.assertEqual(calls,[1]);self.assertEqual(f.destination.stat().st_nlink,2)
            self.once(f,o,s,args,"STAGE","OBSERVED_PARTIAL_PUBLICATION")
            self.assertEqual((f.stage/s.stage.token).stat().st_ino,f.destination.stat().st_ino)
            self.assertEqual(f.destination.stat().st_nlink,2)

    def test_r07_final_checked_exit_or_close_loss_is_observation_only(self):
        for mode in ("c3","close"):
            with self.subTest(mode=mode),self.fixture() as (f,o,s,args):
                self.preview(o,s,args);issuer,a=self.approval(o,s);calls=[]
                if mode=="c3":
                    checked=tree._checked_selection
                    def lost(*a,**kw):
                        checked(*a,**kw);calls.append(1)
                        if len(calls)==3:raise RuntimeError("checked exit acknowledgement lost")
                    ctx=patch.object(tree,"_checked_selection",side_effect=lost)
                else:
                    close=os.close
                    def lost(fd):
                        path=os.readlink(f"/proc/self/fd/{fd}");close(fd)
                        if path==str(f.source) and not calls:calls.append(1);raise OSError("close acknowledgement lost")
                    ctx=patch.object(os,"close",side_effect=lost)
                with ctx:self.assertEqual(self.commit(o,s,issuer,a,args),imp.ImportUncertain())
                self.assertEqual(imp._BOUND[f.read.pin].witness.last_phase,"PUBLISHED_VERIFIED_PENDING_EXIT")
                self.once(f,o,s,args,"DESTINATION","OBSERVED_VERIFIED_PUBLICATION")
                self.assertEqual(imp._BOUND[f.read.pin].witness.phase,"UNCERTAIN")

    def test_r08_definite_prepublication_cleanup_and_refusal(self):
        with self.fixture(b"\xff") as (f,o,s,args):
            self.preview(o,s,args);issuer,a=self.approval(o,s)
            self.assertEqual(self.commit(o,s,issuer,a,args),imp.ImportHold())
            self.once(f,o,s,args,"NONE","OBSERVED_NO_OWN_PUBLICATION")
        with self.fixture() as (f,o,s,args):
            self.preview(o,s,args);issuer,a=self.approval(o,s)
            with patch.object(os,"write",return_value=0):
                self.assertEqual(self.commit(o,s,issuer,a,args),imp.ImportHold())
            self.once(f,o,s,args,"NONE","OBSERVED_NO_OWN_PUBLICATION")

    def test_r09_eexist_or_missing_attempt_is_unknown(self):
        for mode in ("eexist","missing"):
            with self.subTest(mode=mode),self.fixture() as (f,o,s,args):
                self.preview(o,s,args);issuer,a=self.approval(o,s);real=os.link
                def race(*a,**kw):
                    if mode=="eexist":
                        f.destination.write_bytes(b"other");return real(*a,**kw)
                    raise OSError(errno.EACCES,"unconfirmed attempt")
                with patch.object(os,"link",side_effect=race):got=self.commit(o,s,issuer,a,args)
                if mode=="eexist":self.assertEqual(got,imp.ImportHold("HOLD_COLLISION"))
                else:self.assertEqual(got,imp.ImportUncertain())
                original=self.original(f);before=self.state(f)
                owner,p=self.issue(f,o,s,"NONE" if mode=="eexist" else "STAGE",bind=False)
                # EEXIST has no immutable competitor witness; missing link
                # attempt cannot certify no effect. If a valid partial plan is
                # bound, physical absent destination still refuses before read.
                if mode=="eexist":
                    with self.assertRaises(ValueError):rec._bind_fixture(owner,p)
                else:
                    # Actual stage has nlink1 and no destination. No matching
                    # partial-alias permit can be issued from actual evidence.
                    with self.assertRaises(ValueError):rec._bind_fixture(owner,p)
                with patch.object(os,"open",side_effect=AssertionError("open")) as opened:
                    self.assertEqual(self.outcome(owner,p,args),rec.ReconciliationHold());opened.assert_not_called()
                self.assertEqual(self.state(f),before);self.assert_original(f,original)

    def test_r10_scope_forged_and_expired_before_callbacks(self):
        with self.fixture() as (f,o,s,args):
            self.complete(o,s,args);owner,p=self.issue(f,o,s,"DESTINATION");before=self.state(f);original=self.original(f)
            with patch.object(owner,"approved_read",side_effect=AssertionError("owner")) as own,patch.object(
                    os,"open",side_effect=AssertionError("open")) as opened,patch.object(
                    tree,"_checked_selection",side_effect=AssertionError("SQL")) as db:
                for i,x in ((0,f.q),(1,f.d),(2,123),(3,"sub"),(4,"other.txt")):
                    wrong=list(args);wrong[i]=x
                    self.assertEqual(self.outcome(owner,p,wrong),rec.ReconciliationHold())
                for q in (replace(p),replace(p,witness=replace(p.witness)),replace(p,tainted=True),
                          replace(p,expected_sha256="0"*64),replace(p,expires_at=p.issued_at-1),
                          replace(p,read_id=s.slot_id),replace(p,leaf_kind="STAGE")):
                    self.assertEqual(self.outcome(owner,q,args),rec.ReconciliationHold())
                own.assert_not_called();opened.assert_not_called();db.assert_not_called()
            self.assertFalse(rec._BOUND[f.read.pin].spent)
            self.assertEqual(self.outcome(owner,p,args),rec.ReconciliationObservation("OBSERVED_VERIFIED_PUBLICATION"))
            self.assertEqual(self.state(f),before);self.assert_original(f,original)

    def test_r11_reentry_and_one_use(self):
        with self.fixture() as (f,o,s,args):
            self.complete(o,s,args);owner,p=self.issue(f,o,s,"DESTINATION");seen=[]
            def nested():
                seen.append(self.outcome(owner,p,args));return replace(p)
            owner.hook=nested
            original=self.original(f);before=self.state(f)
            with self.read_only(f,f.destination) as ops:
                self.assertEqual(self.outcome(owner,p,args),rec.ReconciliationObservation("OBSERVED_VERIFIED_PUBLICATION"))
                self.assertEqual(len(ops[0]),1);self.assertEqual(sum(ops[1]),36)
            self.assertTrue(seen and all(x==rec.ReconciliationHold() for x in seen))
            self.assertEqual(self.outcome(owner,p,args),rec.ReconciliationHold())
            self.assertEqual(self.state(f),before);self.assert_original(f,original)

    def test_r12_owner_stop_anchor_or_pin_loss_denied(self):
        for mode in ("import","read","directory","stop","anchor","mixed","pin"):
            with self.subTest(mode=mode),self.fixture() as (f,o,s,args):
                self.complete(o,s,args);owner,p=self.issue(f,o,s,"DESTINATION");original=self.original(f)
                d=s.directory_approval
                if mode=="import":o.slot=replace(s)
                elif mode=="read":owner.p=replace(p)
                elif mode=="directory":
                    # Exact original independent directory approval pointer lost.
                    ctx=patch.object(s.directory_owner,"approved_tree",return_value=replace(d));ctx.start()
                elif mode=="stop":f.f.latch.set()
                elif mode=="anchor":f.f.marker.write_bytes(b"{}")
                elif mode=="mixed":f.server._project_file_text_preview_fixture=object()
                else:f.read.pin.poison()
                try:
                    with patch.object(imp,"_pins",side_effect=AssertionError("root")) as root:
                        self.assertEqual(self.outcome(owner,p,args),rec.ReconciliationHold());root.assert_not_called()
                finally:
                    if mode=="directory":ctx.stop()
                self.assert_original(f,original);self.assertTrue(f.destination.exists())
                self.assertEqual(f.destination.read_bytes(),A)

    def test_r13_same_hash_replacement_extra_alias_and_root_drift(self):
        for mode in ("inode","alias","extra","root","stage"):
            with self.subTest(mode=mode),self.fixture() as (f,o,s,args):
                self.complete(o,s,args);owner,p=self.issue(f,o,s,"DESTINATION");original=self.original(f)
                if mode=="inode":
                    replacement=f.destination.with_suffix(".new");replacement.write_bytes(A)
                    self.assertNotEqual(replacement.stat().st_ino,f.destination.stat().st_ino)
                    os.replace(replacement,f.destination)
                elif mode=="alias":os.link(f.destination,f.destination.with_name("alias.txt"))
                elif mode=="extra":(f.destination.parent/"extra.txt").write_bytes(b"x")
                elif mode=="root":
                    f.a.rename(f.a.with_name("old-alpha"));f.a.mkdir()
                else:(f.stage/"extra.tmp").write_bytes(b"x")
                with self.read_only(f,None) as ops:
                    self.assertEqual(self.outcome(owner,p,args),rec.ReconciliationHold());self.assertEqual(ops,([],[],[]))
                self.assert_original(f,original)

    def test_r14_late_actual_read_owner_guard_or_bytes_loss(self):
        for mode in ("owner","guard","bytes"):
            with self.subTest(mode=mode),self.fixture() as (f,o,s,args):
                self.complete(o,s,args);owner,p=self.issue(f,o,s,"DESTINATION");original=self.original(f);real=os.read;seen=[]
                def lost(fd,n):
                    val=real(fd,n)
                    if val and os.readlink(f"/proc/self/fd/{fd}")==str(f.destination):
                        seen.append(len(val))
                        if mode=="owner":owner.p=replace(p)
                        elif mode=="guard":export_guard.checked_text=lambda _:None
                        else:f.destination.write_bytes(b"q"*len(A))
                    return val
                old=export_guard.checked_text
                try:
                    with patch.object(os,"read",side_effect=lost):
                        self.assertEqual(self.outcome(owner,p,args),rec.ReconciliationHold())
                finally:export_guard.checked_text=old
                self.assertEqual(seen,[36]);self.assert_original(f,original)
                self.assertEqual(self.outcome(owner,p,args),rec.ReconciliationHold())

    def test_r15_checked_exit_and_actual_close_loss_no_success(self):
        for mode in ("exit","close"):
            with self.subTest(mode=mode),self.fixture() as (f,o,s,args):
                self.complete(o,s,args);owner,p=self.issue(f,o,s,"DESTINATION");original=self.original(f);before=self.state(f);seen=[]
                if mode=="exit":
                    real=tree._checked_selection
                    def fault(*a,**kw):
                        real(*a,**kw);seen.append(1)
                        if len(seen)==2:raise OSError("lost checked exit")
                    ctx=patch.object(tree,"_checked_selection",side_effect=fault)
                else:
                    real=os.close
                    def fault(fd):
                        path=os.readlink(f"/proc/self/fd/{fd}");real(fd)
                        if path==str(f.destination):seen.append(1);raise OSError("close lost")
                    ctx=patch.object(os,"close",side_effect=fault)
                with ctx:self.assertEqual(self.outcome(owner,p,args),rec.ReconciliationHold())
                self.assertEqual(len(seen),2 if mode=="exit" else 1)
                self.assertEqual(self.state(f),before);self.assert_original(f,original)
                self.assertEqual(self.outcome(owner,p,args),rec.ReconciliationHold())

    def test_r16_disposed_witness_no_adoption(self):
        with self.fixture() as (f,o,s,args):
            self.complete(o,s,args);owner,p=self.issue(f,o,s,"DESTINATION")
        # Same exact objects persist as values but not live registered context.
        self.assertNotIn(p.slot.directory_approval.read.pin,imp._BOUND)
        self.assertNotIn(p.slot.directory_approval.read.pin,rec._BOUND)
        with patch.object(owner,"approved_read",side_effect=AssertionError("owner")) as own,patch.object(
                os,"open",side_effect=AssertionError("open")) as opened:
            self.assertEqual(self.outcome(owner,p,args),rec.ReconciliationHold())
            with self.assertRaises(ValueError):rec._bind_fixture(owner,p)
            own.assert_not_called();opened.assert_not_called()


    def test_r17_actual_partial_alias_disappears_after_permit(self):
        with self.fixture() as (f,o,s,args):
            self.preview(o,s,args);issuer,a=self.approval(o,s);real=os.link
            def lost(*a,**kw):
                real(*a,**kw);raise OSError("lost")
            with patch.object(os,"link",side_effect=lost):
                self.assertEqual(self.commit(o,s,issuer,a,args),imp.ImportUncertain())
            owner,p=self.issue(f,o,s,"STAGE");original=self.original(f)
            self.assertEqual(f.destination.stat().st_nlink,2)
            # External synthetic fault after permit, not reconciliation cleanup.
            f.destination.unlink()
            before=self.state(f)
            with self.read_only(f,None) as ops:
                self.assertEqual(self.outcome(owner,p,args),rec.ReconciliationHold())
                self.assertEqual(ops,([],[],[]))
            self.assertEqual(self.state(f),before);self.assert_original(f,original)
            self.assertEqual((f.stage/s.stage.token).stat().st_nlink,1)


    def test_r18_registered_expired_read_permit_no_callbacks(self):
        with self.fixture() as (f,o,s,args):
            self.complete(o,s,args);owner,p=self.issue(f,o,s,"DESTINATION",ttl=.1)
            original=self.original(f);before=self.state(f)
            time.sleep(max(0,p.expires_at-time.monotonic())+.01)
            with patch.object(owner,"approved_read",side_effect=AssertionError("owner")) as own,patch.object(
                    os,"open",side_effect=AssertionError("open")) as opened,patch.object(
                    tree,"_checked_selection",side_effect=AssertionError("SQL")) as db:
                self.assertEqual(self.outcome(owner,p,args),rec.ReconciliationHold())
                own.assert_not_called();opened.assert_not_called();db.assert_not_called()
            self.assertEqual(self.state(f),before);self.assert_original(f,original)

    def test_r19_guard_export_and_final_metadata_loss(self):
        for mode in ("export","close"):
            with self.subTest(mode=mode),self.fixture() as (f,o,s,args):
                self.complete(o,s,args);owner,p=self.issue(f,o,s,"DESTINATION");original=self.original(f);before=self.state(f);seen=[]
                if mode=="export":
                    real=rec.pm._guard_record
                    def lost(value,boundary):
                        real(value,boundary)
                        if type(value) is dict and "status" in value:seen.append(1);owner.p=replace(p)
                    ctx=patch.object(rec.pm,"_guard_record",side_effect=lost)
                else:
                    real=os.close
                    def lost(fd):
                        path=os.readlink(f"/proc/self/fd/{fd}");real(fd)
                        if path==str(f.destination):
                            seen.append(1);f.store._exclusions=tuple(list(s.directory_approval.exclusions))
                    ctx=patch.object(os,"close",side_effect=lost)
                try:
                    with ctx:self.assertEqual(self.outcome(owner,p,args),rec.ReconciliationHold())
                finally:f.store._exclusions=s.directory_approval.exclusions
                self.assertEqual(seen,[1]);self.assertEqual(self.state(f),before);self.assert_original(f,original)
                self.assertEqual(self.outcome(owner,p,args),rec.ReconciliationHold())

    def test_r20_registry_bound_no_eviction_and_disposal_only(self):
        # Keep records until trusted disposal is explicitly observed. Each A1
        # fixture is fresh; no adoption or second A1/A2 operation.
        pins=[]
        try:
            for i in range(32):
                with self.prepared(b"x") as (f,o,s,args):
                    self.complete(o,s,args);owner,p=self.issue(f,o,s,"DESTINATION")
                    pin=f.read.pin;pins.append(pin)
                    with self.assertRaises(ValueError):rec.retire_disposed_fixture(pin)
                    self.assertIs(rec._BOUND[pin].permit,p)
            self.assertEqual(len(rec._BOUND),32)
            with self.prepared(b"x") as (f,o,s,args):
                self.complete(o,s,args);owner,p=self.issue(f,o,s,"DESTINATION",bind=False)
                with patch.object(owner,"approved_read",side_effect=AssertionError("owner")) as own:
                    with self.assertRaises(ValueError):rec._bind_fixture(owner,p)
                    own.assert_not_called()
                self.assertEqual(len(rec._BOUND),32)
                self.assertTrue(all(pin in rec._BOUND for pin in pins))
        finally:
            for pin in pins:rec.retire_disposed_fixture(pin)
        self.assertEqual(len(rec._BOUND),0)
