"""Fresh detached review on independently pinned synthetic archive data."""
from dataclasses import replace
import base64
from contextlib import redirect_stdout
import io
import json
import os
from pathlib import Path
import runpy
import sys
import threading
import time
import unittest
import uuid
from unittest.mock import patch

import project_archive_shelf as shelf
from tools.operator_rehearsal import archive_review as review
from test_project_archive_shelf import approved_pin,provision,ReadOwner

EXPECTED_LAST={'A':('10.2849896312','55.9410871032','86.063210928'),
               'B':('8.69162028856','47.2745919115','72.7301414023')}

def no_runtime(test):
    test.assertFalse(any(n in sys.modules for n in ('sqlite3','app','project_scope','security_state',
        'execution_authority','pump_delivery_fixture','autonomous_engine','project_selected_archive_export',
        'learning_core','learning_host','credentials','gemini_api','external_providers')))

class ReviewTests(unittest.TestCase):
    case='A'
    def setUp(self):self.pin=approved_pin(self.case)

    def bind(self,root,pin=None):
        slot=provision(root);self.addCleanup(os.close,slot.lock_fd)
        p=shelf.ReaderPermit(pin or self.pin,slot,shelf.leaf_identity((root/shelf.FILE).lstat()),
            uuid.uuid4().hex,os.getpid(),time.monotonic_ns()+60_000_000_000,threading.Event())
        return ReadOwner(p),p

    def local(self,raw=None,pin=None):
        root=Path(os.environ['TMPDIR']).parent/'nz576-review-negative'
        root.mkdir(mode=0o700);leaf=root/shelf.FILE
        original=Path(os.environ['NZ576_ORACLE_'+self.case]).read_bytes()
        leaf.write_bytes(original if raw is None else raw);leaf.chmod(0o400)
        owner,p=self.bind(root,pin)
        return root,owner,p

    def new(self):
        root,owner,p=self.local();r=review.open_review(owner,p)
        self.assertIs(type(r),review.ArchiveReview)
        return root,owner,p,r

    def check_view(self,result):
        self.assertEqual(result.state,'HISTORICAL_SYNTHETIC_RESULT_ONLY')
        self.assertIsNone(result.body);self.assertIsNone(result.member)
        v=result.view;self.assertIs(type(v),review.HistoricalView)
        self.assertEqual((v.title,v.project,v.conversation,v.history),('Rezultat istoric sintetic','Atlas','Same name','NOT_EXPORTED'))
        self.assertIs(v.operational_authority,False);self.assertIs(v.measured,False)
        self.assertEqual(v.execution,'PAUSED_NO_FURTHER_DISPATCH')
        self.assertEqual(v.recipe,'PUMP_SYSTEM_DEMAND_V1')
        self.assertEqual((v.events,v.receipts,v.used,v.captured_files),(7,1,(1,1,0,0),6))
        self.assertEqual(tuple(q.value for q in v.last),EXPECTED_LAST[self.case])
        self.assertEqual(tuple(q.unit for q in v.last),('m','W','W'))
        self.assertEqual(tuple((q.value,q.unit) for q in v.parameters),
            (('8','m'),('0.025' if self.case=='A' else '0.032','m'),('30','m'),('0.025',''),('5',''),('0.65',''),('998','kg/m³'),('2','m³/h'),('5','')))
        self.assertEqual((v.terminal.name,v.terminal.size,v.terminal.sha256),
            (self.pin.members[0].name,self.pin.members[0].size,self.pin.members[0].digest))
        self.assertEqual(tuple((m.name,m.size,m.sha256) for m in v.attachments),
            tuple((m.name,m.size,m.digest) for m in self.pin.members[1:]))
        self.assertEqual(v.package_label,'SHA-256 '+self.pin.digest[:12])
        text=v.plain_text()
        for word in ('Rezultat istoric sintetic','Atlas','Same name','NOT_EXPORTED','nu sunt măsurători',
                     'Autoritate operațională: NU','Terminal separat','Atașamente disponibile: 4',*EXPECTED_LAST[self.case]):
            self.assertIn(word,text)
        self.assertNotIn(self.pin.commit,text);self.assertNotIn(self.pin.tree,text)
        self.assertNotIn('<svg',text);self.assertNotIn('http://',text);self.assertNotIn('https://',text)
        return v

    def positive(self,root,provenance):
        # The trusted supervisor supplies the declared generated OR separately
        # retained archive. Do not construct/replace it in the reader.
        leaf=root/shelf.FILE
        before=(shelf.leaf_identity(leaf.lstat()),leaf.read_bytes())
        self.assertEqual((len(before[1]),shelf.sha(before[1])),(self.pin.size,self.pin.digest))
        bodies=tuple(base64.b64decode(x['data'],validate=True) for x in json.loads(before[1])['members'])
        self.assertEqual(tuple((len(b),shelf.sha(b)) for b in bodies),tuple((p.size,p.digest) for p in self.pin.members))
        owner,p=self.bind(root)
        actual_open=os.open;actual_read=os.read;actual_stat=os.stat
        counts={'leaf_open':0,'leaf_read':0,'eof':0,'stat':0};fds=set()
        def op(path,flags,*a,**kw):
            fd=actual_open(path,flags,*a,**kw)
            if path==shelf.FILE:counts['leaf_open']+=1;fds.add(fd)
            return fd
        def read(fd,n):
            raw=actual_read(fd,n)
            if fd in fds:counts['leaf_read']+=1;counts['eof']+=int(not raw)
            return raw
        def st(*a,**kw):counts['stat']+=1;return actual_stat(*a,**kw)
        with patch.object(os,'open',side_effect=op),patch.object(os,'read',side_effect=read),patch.object(os,'stat',side_effect=st):
            r=review.open_review(owner,p);self.assertIs(type(r),review.ArchiveReview)
            self.assertEqual((counts['leaf_open'],owner.calls),(0,0))
            a=self.check_view(r.command('OPEN'));b=self.check_view(r.command('RESULT'))
            self.assertEqual(a,b);self.assertEqual(counts['leaf_open'],2)
            for i,name in enumerate(shelf.NAMES[1:],1):
                got=r.command('READ',name)
                self.assertEqual(got.state,'MEMBER_READ_ONLY');self.assertIsNone(got.view)
                self.assertEqual((got.member.name,got.member.size,got.member.sha256),(name,len(bodies[i]),shelf.sha(bodies[i])))
                self.assertEqual(got.body,bodies[i])
            self.assertEqual((counts['leaf_open'],counts['eof'],owner.calls),(6,6,12))
            before_stop=dict(counts);calls=owner.calls
            self.assertEqual(r.command('STOP'),review.STOPPED)
            self.assertTrue(p.latch.is_set())
            self.assertEqual(r.command('RESULT'),review.HOLD)
            self.assertEqual(r.command('READ','report.md'),review.HOLD)
            self.assertEqual(r.command('OPEN'),review.HOLD)
            self.assertEqual(r.command('CLOSE'),review.CLOSED)
            self.assertEqual(counts,before_stop);self.assertEqual(owner.calls,calls)
        self.assertIsNone(review.open_review(owner,p))
        self.assertEqual((shelf.leaf_identity(leaf.lstat()),leaf.read_bytes()),before)
        no_runtime(self)
        print(provenance,self.case,'PID',os.getpid(),'PACKAGE',len(before[1]),shelf.sha(before[1]),
              'INODE',before[0][1],'MEMBERS',sum(map(len,bodies[1:])),'OPENS',counts['leaf_open'],
              'EOF',counts['eof'],'STOP extra IO/owner 0','LAST',tuple(q.value for q in a.last),flush=True)

    def test_generated_session(self):
        self.positive(Path(os.environ['NZ584_TARGET']),'GENERATED_NOT_RETAINED')
    def test_generated_reopened_new_process(self):
        self.positive(Path(os.environ['NZ584_TARGET']),'GENERATED_NOT_RETAINED_REOPEN')
    def test_retained_session(self):
        self.positive(Path(os.environ['NZ584_RETAINED_TARGET']),'RETAINED_EXTERNAL')
    def test_retained_reopened_new_process(self):
        self.positive(Path(os.environ['NZ584_RETAINED_TARGET']),'RETAINED_EXTERNAL_REOPEN')

    def test_wrong_name_type_and_owner_before_io(self):
        root,owner,p=self.local()
        bad=ReadOwner(replace(p))
        with patch.object(os,'open',side_effect=AssertionError('open')) as op,patch.object(owner,'observe_read',side_effect=AssertionError('owner')) as own:
            self.assertIsNone(review.open_review(bad,p))
            self.assertIsNone(review.open_review(owner,replace(p)))
            r=review.open_review(owner,p);self.assertIsNotNone(r)
            for name in ('../report.md','/etc/passwd','action.json','result.txt','REPORT.MD','terminal.json',None,True):
                self.assertEqual(r.command('READ',name),review.HOLD)
            for cmd in ((None,None),('OPEN','x'),('READ',b'report.md'),('EXECUTE',None),('STOP','x')):
                self.assertEqual(r.command(*cmd),review.HOLD)
            op.assert_not_called();own.assert_not_called()
        self.check_view(r.command('OPEN'))
        self.assertEqual(r.command('READ','../report.md'),review.HOLD)
        self.assertEqual(r.command('RESULT').state,'HISTORICAL_SYNTHETIC_RESULT_ONLY')
        self.assertEqual(r.command('CLOSE'),review.CLOSED)

    def test_stop_before_open(self):
        _,owner,p,r=self.new()
        with patch.object(os,'stat',side_effect=AssertionError('stat')) as st,patch.object(os,'open',side_effect=AssertionError('open')) as op,patch.object(owner,'observe_read',side_effect=AssertionError('owner')) as own:
            self.assertEqual(r.command('STOP'),review.STOPPED)
            self.assertTrue(p.latch.is_set())
            for cmd in (('OPEN',None),('RESULT',None),('READ','curve.svg')):
                self.assertEqual(r.command(*cmd),review.HOLD)
            self.assertEqual(r.command('CLOSE'),review.CLOSED)
            st.assert_not_called();op.assert_not_called();own.assert_not_called()
    def test_result_before_open_denied(self):
        _,owner,_,r=self.new()
        with patch.object(os,'open',side_effect=AssertionError('open')) as op:
            self.assertEqual(r.command('READ','report.md'),review.HOLD)
            self.assertEqual(r.command('OPEN'),review.HOLD);op.assert_not_called()
        self.assertEqual(owner.calls,0)
    def test_expired_before_io(self):
        _,owner,p=self.local()
        p=replace(p,expires_ns=time.monotonic_ns()+100_000_000);owner._approval=p
        r=review.open_review(owner,p);self.assertIsNotNone(r);time.sleep(.12)
        with patch.object(os,'open',side_effect=AssertionError('open')) as op:
            self.assertEqual(r.command('OPEN'),review.HOLD);op.assert_not_called()
        self.assertEqual(owner.calls,0)
    def test_late_stop_during_actual_guard(self):
        _,owner,p,r=self.new();original=shelf.literal_guard
        def stop(*args):original(*args);self.assertEqual(r.command('STOP'),review.STOPPED)
        with patch.object(shelf,'literal_guard',side_effect=stop):self.assertEqual(r.command('OPEN'),review.HOLD)
        self.assertTrue(p.latch.is_set());calls=owner.calls
        self.assertEqual(r.command('RESULT'),review.HOLD);self.assertEqual(owner.calls,calls)
    def test_late_stop_after_actual_presentation(self):
        _,owner,p,r=self.new();original=review._present
        def stop(*args):
            result=original(*args);self.assertEqual(r.command('STOP'),review.STOPPED);return result
        with patch.object(review,'_present',side_effect=stop):self.assertEqual(r.command('OPEN'),review.HOLD)
        self.assertTrue(p.latch.is_set());calls=owner.calls
        self.assertEqual(r.command('READ','report.md'),review.HOLD);self.assertEqual(owner.calls,calls)
    def test_late_stop_after_actual_read(self):
        _,owner,p,r=self.new();self.check_view(r.command('OPEN'));original=shelf.ArchiveShelf.command
        seen=[]
        def stop(s,op,name=None):
            raw=original(s,op,name)
            if op=='READ':
                seen.append((len(raw),shelf.sha(raw)))
                self.assertEqual(r.command('STOP'),review.STOPPED)
            return raw
        with patch.object(shelf.ArchiveShelf,'command',stop):
            self.assertEqual(r.command('READ','report.md'),review.HOLD)
        self.assertEqual(seen,[(self.pin.members[3].size,self.pin.members[3].digest)])
        self.assertTrue(p.latch.is_set());calls=owner.calls
        self.assertEqual(r.command('READ','report.md'),review.HOLD);self.assertEqual(owner.calls,calls)
    def test_late_close_after_presentation(self):
        _,owner,_,r=self.new();original=review._present
        def close(*args):
            result=original(*args);self.assertEqual(r.command('CLOSE'),review.CLOSED);return result
        with patch.object(review,'_present',side_effect=close):self.assertEqual(r.command('OPEN'),review.HOLD)
        calls=owner.calls;self.assertEqual(r.command('RESULT'),review.HOLD);self.assertEqual(owner.calls,calls)
    def test_late_owner_loss_after_presentation(self):
        _,owner,p,r=self.new();original=review._present
        def lose(*args):
            result=original(*args);owner._approval=replace(p);return result
        with patch.object(review,'_present',side_effect=lose):self.assertEqual(r.command('OPEN'),review.HOLD)
        owner._approval=p;calls=owner.calls
        self.assertEqual(r.command('OPEN'),review.HOLD);self.assertEqual(owner.calls,calls)
    def test_late_expiry_after_presentation(self):
        _,owner,p,r=self.new();original=review._present;expiry=shelf._expiry;expired=[False]
        def expire(*args):
            result=original(*args);expired[0]=True;return result
        with patch.object(review,'_present',side_effect=expire),patch.object(shelf,'_expiry',side_effect=lambda n: not expired[0] and expiry(n)):
            self.assertEqual(r.command('OPEN'),review.HOLD)
        calls=owner.calls;self.assertEqual(r.command('OPEN'),review.HOLD);self.assertEqual(owner.calls,calls)
    def test_same_bytes_inode_replaced_after_open(self):
        root,_,_,r=self.new();self.check_view(r.command('OPEN'))
        leaf=root/shelf.FILE;new=root/'other';new.write_bytes(leaf.read_bytes());new.chmod(0o400);os.replace(new,leaf)
        self.assertEqual(r.command('RESULT'),review.HOLD);self.assertEqual(r.command('READ','report.md'),review.HOLD)
    def test_extra_after_open(self):
        root,_,_,r=self.new();self.check_view(r.command('OPEN'))
        (root/'extra').write_bytes(b'x')
        self.assertEqual(r.command('READ','curve.csv'),review.HOLD);self.assertEqual(r.command('RESULT'),review.HOLD)
    def test_hash_mismatch(self):
        _,owner,p=self.local(pin=replace(self.pin,digest='0'*64))
        r=review.open_review(owner,p);self.assertIsNotNone(r)
        self.assertEqual(r.command('OPEN'),review.HOLD);self.assertEqual(r.command('RESULT'),review.HOLD)
    def test_actual_tampered_member_package(self):
        raw=Path(os.environ['NZ576_ORACLE_'+self.case]).read_bytes()
        obj=json.loads(raw);v=bytearray(base64.b64decode(obj['members'][4]['data']));v[0]^=1
        obj['members'][4]['data']=base64.b64encode(v).decode('ascii')
        changed=json.dumps(obj,sort_keys=True,ensure_ascii=True,separators=(',',':')).encode('ascii')
        _,owner,p=self.local(changed,replace(self.pin,size=len(changed),digest=shelf.sha(changed)))
        r=review.open_review(owner,p);self.assertIsNotNone(r)
        self.assertEqual(r.command('OPEN'),review.HOLD);self.assertEqual(r.command('READ','curve.csv'),review.HOLD)
    def test_actual_leaf_close_ack_loss_after_read(self):
        _,owner,_,r=self.new();self.check_view(r.command('OPEN'))
        actual_close=os.close;actual_open=os.open;tracked=set()
        def op(path,flags,*a,**kw):
            fd=actual_open(path,flags,*a,**kw)
            if path==shelf.FILE:tracked.add(fd)
            return fd
        def close(fd):
            actual_close(fd)
            if fd in tracked:tracked.remove(fd);raise OSError('synthetic close acknowledgement loss')
        with patch.object(os,'open',side_effect=op),patch.object(os,'close',side_effect=close):
            self.assertEqual(r.command('READ','report.md'),review.HOLD)
        calls=owner.calls
        self.assertFalse(tracked);self.assertEqual(r.command('RESULT'),review.HOLD);self.assertEqual(owner.calls,calls)
    def test_unknown_close_reply_loss(self):
        _,owner,_,r=self.new();self.check_view(r.command('OPEN'));original=shelf.ArchiveShelf.command
        def lost(s,op,name=None):
            result=original(s,op,name)
            if op=='CLOSE':raise OSError('synthetic local response loss')
            return result
        with patch.object(shelf.ArchiveShelf,'command',lost):self.assertEqual(r.command('CLOSE'),review.HOLD)
        calls=owner.calls;self.assertEqual(r.command('RESULT'),review.HOLD);self.assertEqual(owner.calls,calls)
    def test_forged_metadata_after_real_read(self):
        _,_,_,r=self.new();original=shelf.ArchiveShelf.command
        def forged(s,op,name=None):
            result=original(s,op,name);obj=json.loads(result);obj['project']='Peer'
            return shelf.canonical(obj)
        with patch.object(shelf.ArchiveShelf,'command',forged):self.assertEqual(r.command('OPEN'),review.HOLD)
        self.assertEqual(r.command('RESULT'),review.HOLD)
    def test_forged_numeric_terminal_after_real_read(self):
        _,_,_,r=self.new();original=shelf.ArchiveShelf.command
        def forged(s,op,name=None):
            result=original(s,op,name);obj=json.loads(result);obj['terminal']['last']['head_m']=123.0
            return shelf.canonical(obj)
        with patch.object(shelf.ArchiveShelf,'command',forged):self.assertEqual(r.command('OPEN'),review.HOLD)
        self.assertEqual(r.command('RESULT'),review.HOLD)
    def test_forged_parameter_after_real_read(self):
        _,_,_,r=self.new();original=shelf.ArchiveShelf.command
        def forged(s,op,name=None):
            result=original(s,op,name);obj=json.loads(result);obj['parameters']['length_mm']=31000
            return shelf.canonical(obj)
        with patch.object(shelf.ArchiveShelf,'command',forged):self.assertEqual(r.command('OPEN'),review.HOLD)
        self.assertEqual(r.command('RESULT'),review.HOLD)
    def test_nested_callback_refused(self):
        _,owner,_,r=self.new();results=[]
        owner.hook=lambda:results.append(r.command('OPEN'))
        self.check_view(r.command('OPEN'));self.assertEqual(results,[review.HOLD,review.HOLD])
        self.assertEqual(r.command('CLOSE'),review.CLOSED)
    def test_default_entry_holds(self):
        no_runtime(self);out=io.StringIO()
        with redirect_stdout(out),self.assertRaises(SystemExit) as denied:runpy.run_path(review.__file__,run_name='__main__')
        self.assertEqual(denied.exception.code,3);self.assertIn('HOLD_ARCHIVE',out.getvalue());no_runtime(self)

class ReviewBTests(ReviewTests):case='B'
