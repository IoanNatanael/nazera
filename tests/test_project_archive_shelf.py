"""Detached reader qualification. Actual B positives require retained A bytes."""
from contextlib import ExitStack
from dataclasses import replace
import base64
import fcntl
import json
import os
from pathlib import Path
import sys
import threading
import time
import unittest
import uuid
from unittest.mock import patch

import project_archive_shelf as shelf
from tools.operator_rehearsal.open_archive import run_session


def approved_pin(case):
    oracle=json.loads(Path(os.environ['NZ576_EXPECTED']).read_bytes());p=oracle[case]
    return shelf.PackagePin(oracle['commit'],oracle['tree'],p['size'],p['sha256'],p['manifest_sha256'],
              tuple(shelf.MemberPin(r['name'],r['bytes'],r['sha256']) for r in p['members']),25000 if case=='A' else 32000)


def provision(root):
    p=Path('/');chain=[shelf.dir_identity(p.lstat())]
    for k in root.parts[1:]:p=p/k;chain.append(shelf.dir_identity(p.lstat()))
    fd=os.open(root,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
    try:fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
    except BaseException:os.close(fd);raise
    return shelf.DirectorySlot(str(root),tuple(chain),fd)


class ReadOwner(shelf.ArchiveReadOwner):
    def __init__(self,p):super().__init__(p);self.calls=0;self.hook=None
    def observe_read(self):
        self.calls+=1
        if self.hook:self.hook()
        return replace(self._approval)


class ShelfTests(unittest.TestCase):
    case='A'
    def setUp(self):self.pin=approved_pin(self.case)

    def bind(self,root,pin=None):
        slot=provision(root);self.addCleanup(os.close,slot.lock_fd)
        leaf=shelf.leaf_identity((root/shelf.FILE).lstat())
        p=shelf.ReaderPermit(pin or self.pin,slot,leaf,uuid.uuid4().hex,os.getpid(),time.monotonic_ns()+60_000_000_000,threading.Event())
        return ReadOwner(p),p

    def _actual(self,stop):
        # B1/B2 only: external supervisor provisioned the *actual* positive A
        # capture, checked receipt+bytes, and has not recreated it since B1.
        root=Path(os.environ['NZ576_TARGET']);leaf=root/shelf.FILE
        before=(shelf.leaf_identity(leaf.lstat()),leaf.read_bytes());self.assertEqual((len(before[1]),shelf.sha(before[1])),(self.pin.size,self.pin.digest))
        bodies,t,v=shelf.verified(self.pin,before[1]);owner,p=self.bind(root)
        cmds=(('OPEN',None),('RESULT',None),*(('READ',n) for n in shelf.NAMES[1:]))
        if stop:cmds+=(('STOP',None),('RESULT',None),('READ','report.md'))
        cmds+=(('CLOSE',None),)
        actual_open=os.open;actual_read=os.read;actual_stat=os.stat;counts={'leaf_open':0,'leaf_read':0,'eof':0,'stat':0};fds=set()
        def op(path,flags,*a,**kw):
            fd=actual_open(path,flags,*a,**kw)
            if path==shelf.FILE:counts['leaf_open']+=1;fds.add(fd)
            return fd
        def read(fd,n):
            result=actual_read(fd,n)
            if fd in fds:counts['leaf_read']+=1;counts['eof']+=int(not result)
            return result
        def st(*a,**kw):counts['stat']+=1;return actual_stat(*a,**kw)
        with patch.object(os,'open',side_effect=op),patch.object(os,'read',side_effect=read),patch.object(os,'stat',side_effect=st):
            actual=run_session(owner,p,cmds)
        self.assertEqual(len(actual),len(cmds));self.assertEqual(actual[-1],'CLOSED')
        self.assertEqual(json.loads(actual[0]),json.loads(actual[1]));self.assertEqual(json.loads(actual[0])['terminal'],t)
        self.assertEqual(tuple(actual[2:6]),bodies[1:]);self.assertEqual((counts['leaf_open'],counts['eof']),(6,6))
        if stop:
            self.assertTrue(p.latch.is_set());self.assertEqual(actual[6]['state'],'STOP_REQUESTED');self.assertEqual(actual[7:9],(None,None))
        self.assertEqual((shelf.leaf_identity(leaf.lstat()),leaf.read_bytes()),before)
        self.assertFalse(any(n in sys.modules for n in ('sqlite3','app','project_scope','security_state','execution_authority','pump_delivery_fixture','autonomous_engine','project_selected_archive_export')))
        print('REOPEN',self.case,'PID',os.getpid(),'PACKAGE',len(before[1]),shelf.sha(before[1]),'MANIFEST',self.pin.manifest_digest,
              'REPORT',len(bodies[3]),shelf.sha(bodies[3]),'LEAF_OPENS',counts['leaf_open'],'EOF',counts['eof'],'STOP',stop,'CLOSE',actual[-1],flush=True)

    def test_b1_actual_retained_archive(self):self._actual(False)
    def test_b2_actual_reopened_stop(self):self._actual(True)

    def golden(self):
        # Negative/parser oracles ONLY; never used by B1/B2 or origin export.
        return Path(os.environ['NZ576_ORACLE_'+self.case]).read_bytes()

    def local(self,raw=None,pin=None):
        root=Path(os.environ['TMPDIR']).parent/'nz576-negative'
        root.mkdir(mode=0o700);leaf=root/shelf.FILE
        leaf.write_bytes(self.golden() if raw is None else raw);leaf.chmod(0o400)
        return root,*self.bind(root,pin)

    def test_stop_denies_before_any_file_or_owner(self):
        root,owner,p=self.local();s=shelf.ArchiveShelf(owner,p)
        self.assertEqual(s.command('STOP')['state'],'STOP_REQUESTED')
        with patch.object(os,'stat',side_effect=AssertionError('stat')) as st,patch.object(os,'open',side_effect=AssertionError('open')) as op,patch.object(owner,'observe_read',side_effect=AssertionError('owner')) as own:
            self.assertIsNone(s.command('OPEN'));self.assertIsNone(s.command('RESULT'));self.assertIsNone(s.command('READ','report.md'))
            st.assert_not_called();op.assert_not_called();own.assert_not_called()
        self.assertEqual(s.command('CLOSE'),'CLOSED')
        with self.assertRaises(shelf.Denied):shelf.ArchiveShelf(owner,p)

    def test_foreign_name_and_permit_before_io(self):
        root,owner,p=self.local();s=shelf.ArchiveShelf(owner,p)
        with patch.object(os,'open',side_effect=AssertionError('open')) as op,patch.object(owner,'observe_read',side_effect=AssertionError('owner')) as own:
            for name in ('../report.md','action.json','result.txt','REPORT.MD','terminal.json','/etc/passwd',None):self.assertIsNone(s.command('READ',name))
            self.assertIsNone(s.command('EXECUTE'));self.assertIsNone(s.command('RESULT'))
            with self.assertRaises(shelf.Denied):shelf.ArchiveShelf(owner,replace(p,pid=os.getpid()+1))
            op.assert_not_called();own.assert_not_called()

    def test_expired_before_io(self):
        root,owner,p=self.local();s=shelf.ArchiveShelf(owner,p)
        with patch.object(shelf,'_expiry',return_value=False),patch.object(os,'open',side_effect=AssertionError('open')) as op:
            self.assertIsNone(s.command('OPEN'));op.assert_not_called()

    def test_wrong_owner_fresh_distinct(self):
        root,owner,p=self.local();s=shelf.ArchiveShelf(owner,p)
        owner._approval=replace(p)
        with patch.object(os,'open',side_effect=AssertionError('open')) as op:
            self.assertIsNone(s.command('OPEN'));op.assert_not_called()
        owner._approval=p;self.assertIsNone(s.command('OPEN'))

    def test_same_bytes_inode_replacement(self):
        root,owner,p=self.local();s=shelf.ArchiveShelf(owner,p);leaf=root/shelf.FILE
        new=root/'other';new.write_bytes(leaf.read_bytes());new.chmod(0o400);os.replace(new,leaf)
        self.assertIsNone(s.command('OPEN'));self.assertIsNone(s.command('OPEN'))

    def test_same_bytes_directory_replacement(self):
        root,owner,p=self.local();s=shelf.ArchiveShelf(owner,p)
        old=root.with_name('old-synthetic');root.rename(old);root.mkdir(mode=0o700)
        leaf=root/shelf.FILE;leaf.write_bytes((old/shelf.FILE).read_bytes());leaf.chmod(0o400)
        self.assertIsNone(s.command('OPEN'))

    def test_extra_file_before_leaf(self):
        root,owner,p=self.local();s=shelf.ArchiveShelf(owner,p);(root/'extra').write_bytes(b'x')
        self.assertIsNone(s.command('OPEN'))

    def test_hardlink_after_approval(self):
        root,owner,p=self.local();s=shelf.ArchiveShelf(owner,p);os.link(root/shelf.FILE,root.parent/'other')
        self.assertIsNone(s.command('OPEN'))

    def test_symlink_after_approval(self):
        root,owner,p=self.local();s=shelf.ArchiveShelf(owner,p);leaf=root/shelf.FILE;other=root.parent/'other'
        leaf.rename(other);leaf.symlink_to(other);self.assertIsNone(s.command('OPEN'))
        self.assertEqual(shelf.sha(other.read_bytes()),self.pin.digest)

    def test_fifo_after_approval(self):
        root,owner,p=self.local();s=shelf.ArchiveShelf(owner,p);leaf=root/shelf.FILE;leaf.unlink();os.mkfifo(leaf,0o400)
        self.assertIsNone(s.command('OPEN'))

    def test_lost_lock(self):
        root,owner,p=self.local();s=shelf.ArchiveShelf(owner,p);fcntl.flock(p.slot.lock_fd,fcntl.LOCK_UN)
        self.assertIsNone(s.command('OPEN'))

    def test_late_stop_after_full_guard(self):
        root,owner,p=self.local();s=shelf.ArchiveShelf(owner,p);original=shelf.literal_guard
        def stop(*args):original(*args);s.command('STOP')
        with patch.object(shelf,'literal_guard',side_effect=stop):self.assertIsNone(s.command('OPEN'))
        self.assertTrue(p.latch.is_set());self.assertIsNone(s.command('READ','report.md'))

    def test_late_owner_loss_after_guard(self):
        root,owner,p=self.local();s=shelf.ArchiveShelf(owner,p);original=shelf.literal_guard
        def lose(*args):original(*args);owner._approval=replace(p)
        with patch.object(shelf,'literal_guard',side_effect=lose):self.assertIsNone(s.command('OPEN'))
        owner._approval=p;self.assertIsNone(s.command('OPEN'))

    def test_actual_close_loss_no_readback(self):
        root,owner,p=self.local();s=shelf.ArchiveShelf(owner,p);actual=os.close;actual_open=os.open;tracked=set()
        def op(path,flags,*a,**kw):
            fd=actual_open(path,flags,*a,**kw)
            if path==shelf.FILE:tracked.add(fd)
            return fd
        def close(fd):
            actual(fd)
            if fd in tracked:tracked.remove(fd);raise OSError('synthetic close acknowledgement loss')
        with patch.object(os,'open',side_effect=op),patch.object(os,'close',side_effect=close):self.assertIsNone(s.command('OPEN'))
        self.assertIsNone(s.command('OPEN'))

    def test_nested_read_refused(self):
        root,owner,p=self.local();s=shelf.ArchiveShelf(owner,p);calls=[]
        owner.hook=lambda:calls.append(s.command('OPEN'))
        # Independently permitted main negative fixture; nested operation denied.
        self.assertIsNotNone(s.command('OPEN'));self.assertTrue(calls and all(x is None for x in calls));s.command('CLOSE')

    def test_malformed_and_noncanonical(self):
        raw=self.golden();obj=json.loads(raw)
        variants=[raw+b'\n',raw[:-1],b' '*131073,b'{"manifest":{},"manifest":{},"members":[]}',b'['*13+b'0'+b']'*13]
        for mutate in ('extra','missing','reorder','wrongname','b64','length','forged_status','extra_action','bool'):
            v=json.loads(raw)
            if mutate=='extra':v['other']=0
            elif mutate=='missing':v['members'].pop()
            elif mutate=='reorder':v['members'][1],v['members'][2]=v['members'][2],v['members'][1]
            elif mutate=='wrongname':v['members'][1]['name']='../curve.csv'
            elif mutate=='b64':v['members'][1]['data']+='\n'
            elif mutate=='length':v['manifest']['files'][1]['bytes']+=1
            elif mutate=='forged_status':v['manifest']['status']='RUNNING'
            elif mutate=='extra_action':v['members'].append({'name':'action.json','data':'eA=='})
            elif mutate=='bool':v['manifest']['saved_revision']=True
            variants.append(json.dumps(v,sort_keys=True,ensure_ascii=True,separators=(',',':')).encode('ascii'))
        for v in variants:
            with self.subTest(length=len(v)),self.assertRaises(Exception):
                shelf.verified(replace(self.pin,size=len(v),digest=shelf.sha(v)),v)
        for p in (replace(self.pin,digest='0'*64),replace(self.pin,tree='0'*40),replace(self.pin,manifest_digest='0'*64)):
            with self.assertRaises(Exception):shelf.verified(p,raw)

    def test_decoded_guard_and_all_members_tamper(self):
        raw=self.golden();bodies,_,_=shelf.verified(self.pin,raw)
        for forbidden in ('SENSITIVE_FIXTURE_SENTINEL','SYNTHETIC_KNOWN_SECRET','peer private'):
            with self.assertRaises(shelf.Denied):shelf.literal_guard(base64.b64encode(forbidden.encode()),(forbidden.encode(),))
        for i in range(5):
            obj=json.loads(raw);v=bytearray(bodies[i]);v[0]^=1;obj['members'][i]['data']=base64.b64encode(v).decode('ascii')
            changed=json.dumps(obj,sort_keys=True,ensure_ascii=True,separators=(',',':')).encode('ascii')
            with self.assertRaises(Exception):shelf.verified(replace(self.pin,size=len(changed),digest=shelf.sha(changed)),changed)

class ShelfBTests(ShelfTests):case='B'
