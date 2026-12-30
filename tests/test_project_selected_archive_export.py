"""Actual fresh original C export. Trusted oracle is supplied before origin capture."""
from contextlib import ExitStack
from dataclasses import replace
import fcntl
import hashlib
import json
import os
from pathlib import Path
import time
import uuid
from unittest.mock import patch

from test_project_pump_ready_history_http import SamePinHTTPTests,history,authority,host
import project_selected_archive_export as arc
import project_archive_shelf as shelf


def expected_pin(diameter):
    # Independently prepared by the external supervisor using the published
    # executing Git commit/tree and exact NZ538 golden body oracle. No exported
    # result or runtime code contributes to this approval.
    oracle=Path(os.environ['NZ576_EXPECTED']).read_bytes()
    root=json.loads(oracle)
    obj=root['A' if diameter==25000 else 'B']
    return shelf.PackagePin(root['commit'],root['tree'],obj['size'],obj['sha256'],obj['manifest_sha256'],
              tuple(shelf.MemberPin(r['name'],r['bytes'],r['sha256']) for r in obj['members']),diameter)


def provision(root):
    # Trusted fixture provisioner independently records actual physical chain
    # and retains the actual exclusive flock (not a product path selector).
    root=Path(root);chain=[];p=Path('/')
    chain.append(shelf.dir_identity(p.lstat()))
    for part in root.parts[1:]:
        p=p/part;chain.append(shelf.dir_identity(p.lstat()))
    fd=os.open(root,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
    try:fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
    except BaseException:os.close(fd);raise
    return shelf.DirectorySlot(str(root),tuple(chain),fd)

class ExportOwner(arc.ArchiveExportOwner):
    def __init__(self,a):super().__init__(a);self.calls=0;self.hook=None
    def observe_export(self):
        self.calls+=1
        if self.hook:self.hook()
        return replace(self._approval)

class ArchiveExportTests(SamePinHTTPTests):
    def setUp(self):
        self.package=expected_pin(self.diameter)  # before ANY origin provision/capture
        super().setUp()
        self.labels=arc.CreationLabels(self.p,self.c)  # creation-time receipt; independent of retired store

    def bind_archive(self):
        self.bind_result()
        stage=Path(os.environ['TMPDIR']).parent/'nz576-staged'
        stage.mkdir(mode=0o700);self.stage=stage;self.slot=provision(stage)
        self.addCleanup(os.close,self.slot.lock_fd)
        self.boundary=arc.SyntheticSecrets(tuple(sorted(self.secrets)))
        # Original real C scanner, with only known synthetic sentinel discovery.
        self.stack.enter_context(patch.object(self.guard,'known_secrets',self.boundary.known_secrets))
        self.a=arc.ArchiveExportApproval(self.result_binding,self.labels,self.package,self.slot,self.boundary,
               uuid.uuid4().hex,os.getpid(),min(self.cp.original.expires_ns,time.monotonic_ns()+20_000_000_000),
               self.t.identity,self.store._lease,self.t,self.t.witness,self.t.pair,self.t.raw)
        self.exporter=ExportOwner(self.a)

    def call(self,a=None,p=None,c=None,mid=None):
        return arc.export(self.exporter,a or self.a,p or self.p,c or self.c,mid or self.mid)

    def no_package(self):self.assertFalse((self.stage/shelf.FILE).exists());self.unchanged()

    def test_archive_positive(self):
        self.bind_archive()
        with ExitStack() as st:
            verified=st.enter_context(patch.object(history,'_verified',wraps=history._verified))
            capture=st.enter_context(patch.object(arc,'_get',wraps=arc._get))
            stage=st.enter_context(patch.object(arc,'_stage',wraps=arc._stage))
            term=st.enter_context(patch.object(history,'terminal',wraps=history.terminal))
            answer=self.call()
            self.assertEqual(answer,arc.ArchiveResult('ARCHIVE_EXPORTED_SYNTHETIC',False,self.package))
            self.assertEqual((verified.call_count,capture.call_count,stage.call_count,term.call_count),(11,5,1,1))
            self.assertEqual(tuple(k.args[-1] for k in capture.call_args_list),shelf.NAMES)
            self.assertEqual(arc._SLOTS[self.pin],'EXPORTED')
            for k in verified.call_args_list:self.assertIs(k.args[1],self.cp)
        actual=(self.stage/shelf.FILE).read_bytes();bodies,terminal,verification=shelf.verified(self.package,actual)
        self.assertEqual((len(actual),shelf.sha(actual)),(self.package.size,self.package.digest))
        for name,raw,m in zip(shelf.NAMES,bodies,self.package.members,strict=True):
            self.assertEqual((len(raw),shelf.sha(raw)),(m.size,m.digest))
            if name!='terminal.json':
                sample=Path(__file__).resolve().parents[1]/'docs/examples/nz538-selected-pump'/('a' if self.diameter==25000 else 'b')/name
                self.assertEqual(raw,sample.read_bytes());self.assertEqual(raw,(self.artifacts/name).read_bytes())
            print('MEMBER',name,len(raw),shelf.sha(raw),flush=True)
        for x in (self.p,self.c,self.q,self.d,self.mid,self.cp.original.read_id,self.cp.original.execution_id,
                  self.app._session_token,str(self.f.workspace),'peer private'):
            self.assertNotIn(x.encode(),actual);self.assertTrue(all(x.encode() not in r for r in bodies))
        self.assertEqual((self.stage/shelf.FILE).stat().st_mode&0o777,0o600)
        self.assertEqual((self.stage/shelf.FILE).stat().st_nlink,1)
        self.unchanged()
        with patch.object(arc,'_get',side_effect=AssertionError('replay')) as denied:
            self.assertEqual(self.call().status,'HOLD_ARCHIVE_EXPORT');denied.assert_not_called()
        self.assertEqual((self.stage/shelf.FILE).read_bytes(),actual)
        print('ARCHIVE',self.diameter,len(actual),shelf.sha(actual),self.package.manifest_digest,
              'GETS',5,'HISTORICAL',11,'PRODUCER',1,'STAGE',1,'PARENT_PID',os.getpid(),flush=True)

    def test_foreign_before_owner_or_io(self):
        self.bind_archive()
        with patch.object(self.exporter,'observe_export',side_effect=AssertionError('owner')) as own,patch.object(arc,'_get',side_effect=AssertionError('GET')) as get:
            for kw in ({'p':self.q},{'c':self.d},{'mid':'f'*32}):
                self.assertEqual(self.call(**kw).status,'HOLD_ARCHIVE_EXPORT')
            own.assert_not_called();get.assert_not_called()
        self.assertNotIn(self.pin,arc._SLOTS);self.no_package()

    def test_wrong_owner_and_approval(self):
        self.bind_archive();other=replace(self.a,labels=replace(self.labels,project_label='Peer'))
        with patch.object(arc,'_get',side_effect=AssertionError('GET')) as get:
            self.assertEqual(self.call(other).status,'HOLD_ARCHIVE_EXPORT')
            self.exporter._approval=other
            self.assertEqual(self.call(other).status,'HOLD_ARCHIVE_EXPORT');get.assert_not_called()
        self.assertNotIn(self.pin,arc._SLOTS);self.no_package()

    def test_marker_loss_sticky(self):
        self.bind_archive();b=self.result_binding;delattr(self.server,arc.http.ATTR)
        with patch.object(arc,'_get',side_effect=AssertionError('GET')) as get:
            self.assertEqual(self.call().status,'HOLD_ARCHIVE_EXPORT')
            setattr(self.server,arc.http.ATTR,b)
            self.assertEqual(self.call().status,'HOLD_ARCHIVE_EXPORT');get.assert_not_called()
        self.no_package()

    def test_stop_before_reads(self):
        self.bind_archive();authority.request_emergency_stop()
        with patch.object(arc,'_get',side_effect=AssertionError('GET')) as get,patch.object(self.exporter,'observe_export',side_effect=AssertionError('owner')) as own:
            self.assertEqual(self.call().status,'HOLD_ARCHIVE_EXPORT');get.assert_not_called();own.assert_not_called()
        self.no_package()

    def test_owner_late_loss_no_repeat(self):
        self.bind_archive();actual=arc._get
        def lost(*a):
            raw=actual(*a);self.exporter._approval=replace(self.a);return raw
        with patch.object(arc,'_get',side_effect=lost) as get:
            self.assertEqual(self.call().status,'HOLD_ARCHIVE_EXPORT');self.assertEqual(get.call_count,1)
        self.exporter._approval=self.a
        self.assertEqual(self.call().status,'HOLD_ARCHIVE_EXPORT');self.no_package()

    def test_wrong_member_pin(self):
        self.bind_archive();member=replace(self.package.members[0],digest='f'*64)
        a=replace(self.a,package=replace(self.package,members=(member,*self.package.members[1:])))
        self.exporter._approval=a
        with patch.object(arc,'_get',wraps=arc._get) as get:
            self.assertEqual(self.call(a).status,'HOLD_ARCHIVE_EXPORT');self.assertEqual(get.call_count,1)
        self.no_package()

    def test_wrong_manifest_pin(self):
        self.bind_archive();a=replace(self.a,package=replace(self.package,manifest_digest='f'*64));self.exporter._approval=a
        with patch.object(arc,'_get',wraps=arc._get) as get:
            self.assertEqual(self.call(a).status,'HOLD_ARCHIVE_EXPORT');self.assertEqual(get.call_count,5)
        self.no_package()

    def test_stage_collision_before_reads(self):
        self.bind_archive();leaf=self.stage/shelf.FILE;leaf.write_bytes(b'competitor');s=leaf.stat()
        with patch.object(arc,'_get',side_effect=AssertionError('GET')) as get:
            self.assertEqual(self.call().status,'HOLD_ARCHIVE_EXPORT');get.assert_not_called()
        self.assertEqual((leaf.read_bytes(),leaf.stat().st_ino),(b'competitor',s.st_ino));self.unchanged()

    def test_stage_symlink_before_reads(self):
        self.bind_archive();other=self.stage.parent/'unrelated';other.write_bytes(b'peer sentinel')
        (self.stage/shelf.FILE).symlink_to(other)
        with patch.object(arc,'_get',side_effect=AssertionError('GET')) as get:
            self.assertEqual(self.call().status,'HOLD_ARCHIVE_EXPORT');get.assert_not_called()
        self.assertEqual(other.read_bytes(),b'peer sentinel');self.unchanged()

    def test_late_stop_quarantine_after_stage(self):
        self.bind_archive();actual=arc._stage
        def stop(*a):
            result=actual(*a);authority.request_emergency_stop();return result
        with patch.object(arc,'_stage',side_effect=stop),patch.object(history,'terminal',side_effect=AssertionError('late C')) as term:
            self.assertEqual(self.call().status,'ARCHIVE_UNCERTAIN');term.assert_not_called()
        self.assertTrue((self.stage/shelf.FILE).is_file());self.assertEqual(arc._SLOTS[self.pin],'QUARANTINED')
        self.assertEqual(self.call().status,'HOLD_ARCHIVE_EXPORT');self.unchanged()

    def test_final_c_loss_quarantine(self):
        self.bind_archive()
        with patch.object(history,'terminal',return_value=None) as final:
            self.assertEqual(self.call().status,'ARCHIVE_UNCERTAIN');final.assert_called_once()
        self.assertEqual(arc._SLOTS[self.pin],'QUARANTINED');self.assertTrue((self.stage/shelf.FILE).exists());self.unchanged()

    def test_stage_actual_fsync_loss_quarantine(self):
        self.bind_archive();actual=os.fsync
        def fail(fd):
            actual(fd);raise OSError('synthetic stage durability acknowledgement loss')
        # Install only at actual owned stage, not original C reads.
        original=arc._stage
        def stage(*a):
            with patch.object(os,'fsync',side_effect=fail):return original(*a)
        with patch.object(arc,'_stage',side_effect=stage):self.assertEqual(self.call().status,'ARCHIVE_UNCERTAIN')
        self.assertEqual(arc._SLOTS[self.pin],'QUARANTINED');self.unchanged()

    def test_nondownloaded_original_tamper(self):
        self.bind_archive();(self.artifacts/'result.txt').write_bytes(b'tamper')
        self.assertEqual(self.call().status,'HOLD_ARCHIVE_EXPORT');self.assertFalse((self.stage/shelf.FILE).exists())
        self.assertEqual(self.parity()[:5],self.initial[:5]);self.assertEqual(self.producer.call_count,1)

class ArchiveExportBTests(ArchiveExportTests):
    diameter=32000
