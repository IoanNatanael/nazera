"""Offline contract checks: isolated directories, no providers or simulator runs."""
import hashlib
import uuid
from contextlib import contextmanager
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import engineering_execution as execution
import safe_artifacts


class EngineeringPublicationContract(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name).resolve()
        self.scratch = root / "scratch"
        self.output = root / "output"
        self.scratch.mkdir()
        self.output.mkdir()
        self.base_output=self.output
        self.source = self.scratch / "case" / "result.txt"
        self.source.parent.mkdir()
        self.source.write_bytes(b"synthetic result\n")
        # No credential registry: these tests isolate filesystem publication.
        scanner = patch("export_guard.checked_bytes", side_effect=lambda raw: raw)
        scanner.start()
        self.addCleanup(scanner.stop)


    @contextmanager
    def bound_capture(self,primitive=None):
        import execution_authority as authority
        mid=uuid.uuid4().hex;action=uuid.uuid4().hex;execution_id=uuid.uuid4().hex
        root=self.base_output/mid;root.mkdir()
        with safe_artifacts.capture_result(root,mid,action) as capture:
            safe_artifacts.bind_result_execution(mid,execution_id,action)
            folder=root/capture.prefix;self.output=folder
            active=SimpleNamespace(mission_id=mid,execution_id=execution_id,
                                   action='simulate',route='',effect_used=True)
            pending={'id':mid,'status':'running','pause_requested':False,
                     'inflight':{'phase':'action','id':action,'security_execution':execution_id,
                                 'action':{'kind':'simulate'}}}
            with patch.object(authority,'recheck',return_value=active), \
                 patch.object(safe_artifacts,'_publication_checkpoint',return_value=pending), \
                 patch.object(safe_artifacts,'_engineering_noreplace_port',
                              return_value=fixture_noreplace if primitive is None else primitive):
                yield capture,folder

    def publish(self,files):
        with self.bound_capture():
            return execution.publish(files,self.scratch,self.output)

    def test_published_bytes_and_receipt_match(self):
        raw = self.source.read_bytes()
        manifest = self.publish([self.source])
        self.assertEqual(len(manifest), 1)
        self.assertEqual(manifest[0], {
            "path": "artifacts/case/result.txt",
            "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
        })
        self.assertEqual((self.output / manifest[0]["path"]).read_bytes(), raw)

    def test_common_source_reader_verifies_digest(self):
        raw = self.source.read_bytes()
        self.assertEqual(safe_artifacts.read_snapshot(
            self.scratch, "case/result.txt", 1024,
            digest=hashlib.sha256(raw).hexdigest(), size=len(raw),
        ), raw)

    def test_reader_refusal_has_no_publication(self):
        with patch("safe_artifacts.open_source", side_effect=ValueError("source rejected")):
            with self.assertRaises(execution.runtime.EngineeringFailure) as error:
                self.publish([self.source])
        self.assertEqual(error.exception.code, "output")
        self.assertFalse((self.output / "artifacts").exists())

    def test_size_limit_has_no_publication(self):
        with patch.object(execution, "MAX_ARTIFACT", 4):
            with self.assertRaises(execution.runtime.EngineeringFailure) as error:
                self.publish([self.source])
        self.assertEqual(error.exception.code, "resource")
        self.assertFalse((self.output / "artifacts").exists())


# NZ159: keep the original four donor bodies exact. The additional tests
# exercise the actual shared adapters with bounded, private or fake handles.
import os
import stat
import sys
from io import BytesIO
from types import ModuleType, SimpleNamespace
from unittest.mock import Mock



def fixture_noreplace(parent,stage,stage_fd,identity,target):
    """SYNTHETIC ONLY: deterministic private fixture effect under controlled
    schedule. Not atomic OS no-replace and never installed in product.
    """
    assert target=='artifacts' and stage.startswith('.artifact-stage-')
    assert (os.fstat(stage_fd).st_dev,os.fstat(stage_fd).st_ino)==identity
    st=os.stat(stage,dir_fd=parent,follow_symlinks=False)
    assert (st.st_dev,st.st_ino)==identity and stat.S_ISDIR(st.st_mode)
    try:os.stat(target,dir_fd=parent,follow_symlinks=False)
    except FileNotFoundError:pass
    else:raise FileExistsError('synthetic competing target')
    os.rename(stage,target,src_dir_fd=parent,dst_dir_fd=parent)

def staged(pub,raw=b'captured data'):
    path='nested/result.bin'
    digest=safe_artifacts.write_snapshot(pub.stage,path,raw,exclusive=True)
    return [{'path':'artifacts/'+path,'bytes':len(raw),'sha256':digest}]

class _OSProxy:
    def __init__(self,**overrides):
        self.__dict__.update(overrides)
    def __getattr__(self,key):
        return getattr(os,key)


class _Buffer:
    def __init__(self,size):
        self.size=size;self.value=''
    def __len__(self):return self.size


class _DWORD:
    def __mul__(self,count):
        return lambda:[0]*count


class _WindowsMock:
    """No ctypes import, no Win32 or CRT call: fake API/handle ownership trace."""
    def __init__(self,*,reparse=None,mismatch=None,fd=None):
        self.reparse=reparse;self.mismatch=mismatch;self.handles={};self.closed=[]
        self.ctypes=ModuleType('ctypes');self.wt=ModuleType('ctypes.wintypes')
        self.crt=ModuleType('msvcrt')
        for name in ('LPCWSTR','LPWSTR','LPVOID','HANDLE','BOOL'):setattr(self.wt,name,object())
        self.wt.DWORD=_DWORD()
        self.ctypes.wintypes=self.wt
        self.ctypes.c_int=int;self.ctypes.c_void_p=lambda value:SimpleNamespace(value=value)
        self.ctypes.create_unicode_buffer=_Buffer
        self.ctypes.sizeof=lambda value:len(value)*4
        self.ctypes.byref=lambda value:value  # fake output buffer only
        self.ctypes.WinError=lambda _:OSError('synthetic Win32 error')
        self.ctypes.get_last_error=lambda:1
        self.api=SimpleNamespace(
            CreateFileW=Mock(side_effect=self.create),
            GetFileInformationByHandleEx=Mock(side_effect=self.attrs),
            GetFinalPathNameByHandleW=Mock(side_effect=self.final),
            GetLongPathNameW=Mock(side_effect=self.long),
            CloseHandle=Mock(side_effect=self.close))
        self.ctypes.WinDLL=Mock(return_value=self.api)
        self.crt.open_osfhandle=Mock(return_value=fd)
    def create(self,name,*args):
        ident=len(self.handles)+100;self.handles[ident]=name
        return ident
    def attrs(self,handle,kind,info,size):
        name=self.handles[handle]
        info[0]=stat.FILE_ATTRIBUTE_DIRECTORY if not name.endswith('result.txt') else 0
        if self.reparse and name.endswith(self.reparse):
            info[0]|=stat.FILE_ATTRIBUTE_REPARSE_POINT
        return True
    def final(self,handle,buf,size,flags):
        name=self.handles[handle]
        buf.value=name+'-different' if self.mismatch and name.endswith(self.mismatch) else name
        return len(buf.value)
    def long(self,name,buf,size):
        buf.value=name;return len(name)
    def close(self,handle):
        if handle in self.closed:raise AssertionError('duplicate HANDLE close')
        self.closed.append(handle);return True
    @contextmanager
    def active(self,**safe_overrides):
        with patch.dict(sys.modules,{'ctypes':self.ctypes,'ctypes.wintypes':self.wt,'msvcrt':self.crt}), \
             patch.object(safe_artifacts,'os',_OSProxy(name='nt',**safe_overrides)), \
             patch.object(execution,'os',_OSProxy(name='nt',O_BINARY=0)):
            yield self


class ExtendedPublicationContract(EngineeringPublicationContract):
    def assert_no_publication(self):
        self.assertFalse((self.output/'artifacts').exists())
        self.assertFalse(any(self.output.glob('.artifact-stage-*')))

    def test_h03_05_parent_substitution_uses_pinned_directory(self):
        raw=self.source.read_bytes();real_open=os.open
        def substitute(name,flags,*args,**kwargs):
            if name=='result.txt':
                self.source.parent.rename(self.scratch/'old-case')
                self.source.parent.mkdir()
                self.source.write_bytes(b'substituted')
                self.assertIsNotNone(kwargs.get('dir_fd'))
            return real_open(name,flags,*args,**kwargs)
        with patch.object(safe_artifacts,'os',_OSProxy(open=Mock(side_effect=substitute))):
            self.assertEqual(safe_artifacts.read_snapshot(self.scratch,'case/result.txt',1024),raw)
        self.assertEqual(self.source.read_bytes(),b'substituted')

    def test_h03_06_windows_parent_reparse_refused(self):
        win=_WindowsMock(reparse='case')
        with win.active(),self.assertRaises(ValueError):
            with safe_artifacts.open_source(self.scratch,'case/result.txt'):self.fail('reparse opened')
        self.assertEqual(set(win.closed),set(win.handles))
        self.assertTrue(win.handles)
        self.assertFalse(any(p.endswith('result.txt') for p in win.handles.values()))
        win.crt.open_osfhandle.assert_not_called()

    def test_h03_07_windows_leaf_wrong_final_path_refused(self):
        win=_WindowsMock(mismatch='result.txt')
        with win.active(),self.assertRaises(execution.runtime.EngineeringFailure):
            execution.open_windows_artifact(self.source)
        self.assertEqual(len(win.handles),1)
        self.assertEqual(win.closed,list(win.handles))
        win.crt.open_osfhandle.assert_not_called()

    def test_h03_08_same_windows_handle_no_reopen(self):
        raw=self.source.read_bytes();fd=os.open(self.source,os.O_RDONLY)
        win=_WindowsMock(fd=fd);no_open=Mock(side_effect=AssertionError('path reopen'))
        try:
            with win.active(open=no_open):
                with safe_artifacts.open_source(self.scratch,'case/result.txt') as reader:
                    self.assertEqual(reader.read(),raw)
                    self.assertEqual(reader.fileno(),fd)
                    self.assertEqual(win.closed,[])
                    leaf=[h for h,p in win.handles.items() if p.endswith('result.txt')]
                    self.assertEqual(len(leaf),1)
                    win.crt.open_osfhandle.assert_called_once_with(leaf[0],os.O_RDONLY)
                self.assertEqual(set(win.closed),set(win.handles)-set(leaf))
            no_open.assert_not_called()
            with self.assertRaises(OSError):os.fstat(fd)
        finally:
            try:os.fstat(fd)
            except OSError:pass
            else:os.close(fd)

    def test_h03_09_identity_and_ctime_drift_denied_publication(self):
        orig=self.source.stat()
        fields={k:getattr(orig,k) for k in ('st_size','st_mode','st_nlink','st_dev','st_ino','st_mtime_ns','st_ctime_ns')}
        for field in ('st_dev','st_ino','st_ctime_ns'):
            after=dict(fields);after[field]+=1
            fake=Mock(side_effect=[SimpleNamespace(**fields),SimpleNamespace(**after)])
            with patch.object(execution,'os',_OSProxy(fstat=fake)),self.assertRaises(execution.runtime.EngineeringFailure) as error:
                self.publish([self.source])
            self.assertEqual(error.exception.code,'output');self.assert_no_publication()

    def test_h03_10_hardlink_nonregular_denied(self):
        other=self.scratch/'link.txt';os.link(self.source,other)
        with self.assertRaises(execution.runtime.EngineeringFailure) as error:
            self.publish([self.source])
        self.assertEqual(error.exception.code,'output');self.assert_no_publication()
        other.unlink()
        with patch.object(execution,'os',_OSProxy(fstat=Mock(return_value=SimpleNamespace(st_mode=stat.S_IFIFO,st_nlink=1)))),self.assertRaises(execution.runtime.EngineeringFailure) as error:
            self.publish([self.source])
        self.assertEqual(error.exception.code,'output');self.assert_no_publication()

    def test_h03_11_growth_aggregate_bounds(self):
        f=Mock();f.fileno.return_value=789;f.read.return_value=b'x'*9
        @contextmanager
        def source(*args):yield f
        orig=self.source.stat()
        st=SimpleNamespace(st_size=4,st_mode=orig.st_mode,st_nlink=1)
        with patch.object(execution,'open_artifact',source),patch.object(execution,'MAX_ARTIFACT',8), \
             patch.object(execution,'os',_OSProxy(fstat=Mock(return_value=st))),self.assertRaises(execution.runtime.EngineeringFailure) as error:
            self.publish([self.source])
        f.read.assert_called_once_with(9)
        self.assertEqual(error.exception.code,'resource');self.assert_no_publication()
        second=self.source.parent/'second.txt';second.write_bytes(b'xx')
        with patch.object(execution,'MAX_PUBLISHED',orig.st_size+1),self.assertRaises(execution.runtime.EngineeringFailure) as error:
            self.publish([self.source,second])
        self.assertEqual(error.exception.code,'resource');self.assert_no_publication()

    def test_h03_12_second_file_refusal_no_partial_final(self):
        second=self.source.parent/'second.txt';second.write_bytes(b'second')
        real=safe_artifacts.open_source
        def source(root,name):
            if name.endswith('second.txt'):raise ValueError('synthetic second refusal')
            return real(root,name)
        with patch.object(safe_artifacts,'open_source',side_effect=source) as reader,self.assertRaises(execution.runtime.EngineeringFailure):
            self.publish([self.source,second])
        self.assertEqual(reader.call_count,2);self.assert_no_publication()

    def test_h03_13_fdopen_failure_single_close_posix(self):
        opened=[];closed=[];real_open=os.open;real_close=os.close
        def opening(name,flags,*args,**kwargs):
            fd=real_open(name,flags,*args,**kwargs);opened.append((name,fd));return fd
        def closing(fd):
            closed.append(fd);real_close(fd)
        fail=Mock(side_effect=OSError('synthetic fdopen failure'))
        with patch.object(safe_artifacts,'os',_OSProxy(open=opening,close=closing,fdopen=fail)),self.assertRaises(OSError):
            with safe_artifacts.open_source(self.scratch,'case/result.txt'):self.fail('fdopen failed')
        leaf=[fd for name,fd in opened if name=='result.txt']
        self.assertEqual(len(leaf),1)
        fail.assert_called_once_with(leaf[0],'rb',closefd=False)
        self.assertEqual(closed.count(leaf[0]),1)
        self.assertEqual(sorted(closed),sorted(fd for _,fd in opened))

    def test_h03_14_windows_parent_release_if_fdopen_fails(self):
        fd=os.open(self.source,os.O_RDONLY);win=_WindowsMock(fd=fd)
        close=Mock(wraps=os.close);fail=Mock(side_effect=OSError('synthetic stream error'))
        try:
            with win.active(fdopen=fail,close=close),self.assertRaises(OSError):
                with safe_artifacts.open_source(self.scratch,'case/result.txt'):self.fail('stream failed')
            leaf=[h for h,p in win.handles.items() if p.endswith('result.txt')]
            self.assertEqual(len(leaf),1)
            self.assertEqual(set(win.closed),set(win.handles)-set(leaf))
            fail.assert_called_once_with(fd,'rb',closefd=False)
            close.assert_called_once_with(fd)
            with self.assertRaises(OSError):os.fstat(fd)
        finally:
            try:os.fstat(fd)
            except OSError:pass
            else:os.close(fd)

    def test_h03_15_h07_identity_and_ctime_preserved(self):
        st=self.source.stat();raw=self.source.read_bytes()
        with self.assertRaises(ValueError):
            safe_artifacts.read_snapshot(self.scratch,'case/result.txt',1024,identity=(st.st_dev,st.st_ino+1))
        fields={k:getattr(st,k) for k in ('st_size','st_mode','st_nlink','st_dev','st_ino','st_mtime_ns','st_ctime_ns')}
        after=dict(fields);after['st_ctime_ns']+=1
        fake=Mock(side_effect=[SimpleNamespace(**fields),SimpleNamespace(**after)])
        with patch.object(safe_artifacts,'os',_OSProxy(fstat=fake)),self.assertRaises(ValueError):
            safe_artifacts.read_snapshot(self.scratch,'case/result.txt',1024,identity=(st.st_dev,st.st_ino))
        self.assertEqual(safe_artifacts.read_snapshot(self.scratch,'case/result.txt',1024,identity=(st.st_dev,st.st_ino),digest=hashlib.sha256(raw).hexdigest()),raw)

    def test_h03_16_verified_staging_rekeys_capture(self):
        with self.bound_capture() as (capture,folder):
            manifest=execution.publish([self.source],self.scratch,folder)
            self.assertEqual((folder/manifest[0]['path']).read_bytes(),self.source.read_bytes())
        self.assertFalse(any('.artifact-stage-' in p for p in capture.entries))
        row,=capture.rows('evidence')
        self.assertEqual(row['path'],capture.prefix+'/'+manifest[0]['path'])
        self.assertEqual(row['sha256'],manifest[0]['sha256'])
        self.assertEqual((row['dev'],row['ino']),((folder/manifest[0]['path']).stat().st_dev,(folder/manifest[0]['path']).stat().st_ino))

    def test_h03_16b_raw_rename_still_unattributed(self):
        # Original negative preserved independently, without using the new port.
        with self.bound_capture() as (capture,folder):
            stage=folder/'.artifact-stage-legacy'
            safe_artifacts.write_snapshot(stage,'case/result.txt',self.source.read_bytes(),exclusive=True)
            stage.rename(folder/'artifacts')
            self.assertEqual((folder/'artifacts/case/result.txt').read_bytes(),self.source.read_bytes())
        self.assertTrue(any('.artifact-stage-' in p for p in capture.entries))
        with self.assertRaisesRegex(ValueError,'Unattributed result file'):
            capture.rows('evidence')

    def test_h03_17_restricted_simulate_deny_before_effect(self):
        import restricted_policy
        import execution_authority as authority
        self.assertTrue(restricted_policy.native_simulation_denied())
        with patch.object(execution.models,'run') as simulator,patch.object(authority,'tool_sink') as sink:
            for fn in (execution.run,execution._run_impl):
                with self.assertRaisesRegex(authority.SecurityDenied,'restricted_native_simulation'):
                    fn({},self.output)
            simulator.assert_not_called();sink.assert_not_called()
        self.assert_no_publication()

    def test_h03_18_competing_target_not_replaced(self):
        def competitor(parent,stage,fd,identity,target):
            os.mkdir(target,dir_fd=parent)
            (self.output/target/'competitor.txt').write_bytes(b'other')
            fixture_noreplace(parent,stage,fd,identity,target)
        with self.bound_capture(competitor) as (cap,folder):
            with self.assertRaises(execution.runtime.EngineeringFailure):
                execution.publish([self.source],self.scratch,folder)
            self.assertEqual((folder/'artifacts/competitor.txt').read_bytes(),b'other')
            self.assertTrue(cap.invalid)
            self.assertTrue(any(folder.glob('.artifact-stage-*')))
        with self.assertRaises(ValueError):cap.rows('evidence')

    def test_h03_19_uncaptured_extra_missing_and_empty_dir(self):
        for kind in ('uncaptured','extra','missing','empty'):
            with self.bound_capture() as (cap,folder):
                with self.assertRaises(ValueError):
                    with safe_artifacts.engineering_publication(folder) as pub:
                        rows=staged(pub)
                        if kind=='uncaptured':
                            (pub.stage/'raw.bin').write_bytes(b'x')
                            rows.append({'path':'artifacts/raw.bin','bytes':1,'sha256':hashlib.sha256(b'x').hexdigest()})
                        elif kind=='extra':(pub.stage/'raw.bin').write_bytes(b'x')
                        elif kind=='missing':(pub.stage/'nested/result.bin').unlink()
                        elif kind=='empty':(pub.stage/'empty').mkdir()
                        pub.commit(rows)
                self.assertFalse((folder/'artifacts').exists())
                self.assertTrue(cap.invalid)

    def test_h03_20_same_byte_replacement_inode_denied(self):
        with self.bound_capture() as (cap,folder):
            with self.assertRaises(ValueError):
                with safe_artifacts.engineering_publication(folder) as pub:
                    rows=staged(pub);leaf=pub.stage/'nested/result.bin'
                    old=leaf.stat().st_ino
                    new=pub.stage/'replacement'
                    new.write_bytes(leaf.read_bytes())
                    new.replace(leaf);self.assertNotEqual(leaf.stat().st_ino,old)
                    pub.commit(rows)
            self.assertTrue(cap.invalid);self.assertFalse((folder/'artifacts').exists())
        # A nonregular replacement is denied before attempting a leaf open.
        with self.bound_capture() as (cap,folder):
            with self.assertRaises(ValueError):
                with safe_artifacts.engineering_publication(folder) as pub:
                    rows=staged(pub);leaf=pub.stage/'nested/result.bin'
                    leaf.unlink();leaf.mkdir()
                    real_open=os.open
                    def opening(name,*args,**kw):
                        if name=='result.bin':self.fail('nonregular leaf opened')
                        return real_open(name,*args,**kw)
                    with patch.object(safe_artifacts,'os',_OSProxy(open=opening)):
                        pub.commit(rows)
            self.assertTrue(cap.invalid);self.assertFalse((folder/'artifacts').exists())

    def test_h03_21_drift_before_and_after_effect(self):
        for after in (False,True):
            def drift(parent,stage,fd,identity,target):
                fixture_noreplace(parent,stage,fd,identity,target)
                (self.output/target/'nested/result.bin').write_bytes(b'changed')
            with self.bound_capture(drift if after else None) as (cap,folder):
                with self.assertRaises(ValueError):
                    with safe_artifacts.engineering_publication(folder) as pub:
                        rows=staged(pub)
                        if not after:(pub.stage/'nested/result.bin').write_bytes(b'changed')
                        pub.commit(rows)
                self.assertTrue(cap.invalid)
                self.assertEqual((folder/'artifacts').exists(),after)
                self.assertFalse(any('/artifacts/' in p for p in cap.entries))

    def test_h03_22_parent_and_final_directory_substitution(self):
        for kind in ('parent','final'):
            def substitute(parent,stage,fd,identity,target):
                fixture_noreplace(parent,stage,fd,identity,target)
                if kind=='parent':
                    moved=self.output.with_name('old-action')
                    self.output.rename(moved);self.output.mkdir()
                else:
                    moved=self.output/'previous'
                    (self.output/target).rename(moved);(self.output/target).mkdir()
            with self.bound_capture(substitute) as (cap,folder):
                with self.assertRaises(execution.runtime.EngineeringFailure):
                    execution.publish([self.source],self.scratch,folder)
                self.assertTrue(cap.invalid)
                self.assertFalse(any('/artifacts/' in p for p in cap.entries))
                if kind=='parent':self.assertTrue((folder.with_name('old-action')/'artifacts/case/result.txt').is_file())
                else:self.assertTrue((folder/'previous/case/result.txt').is_file())

    def test_h03_23_failure_after_effect_retains_output_and_no_replay(self):
        calls=[]
        def lost(parent,stage,fd,identity,target):
            calls.append(1)
            fixture_noreplace(parent,stage,fd,identity,target)
            raise OSError('synthetic uncertain publication')
        with self.bound_capture(lost) as (cap,folder):
            for _ in range(2):
                with self.assertRaises(execution.runtime.EngineeringFailure):
                    execution.publish([self.source],self.scratch,folder)
            self.assertEqual(calls,[1])
            self.assertTrue(cap.invalid)
            self.assertEqual((folder/'artifacts/case/result.txt').read_bytes(),self.source.read_bytes())
            self.assertTrue(any('.artifact-stage-' in p for p in cap.entries))
        with self.assertRaises(ValueError):cap.rows('evidence')

    def test_h03_24_scope_mismatch_platform_refusal_and_replay(self):
        import execution_authority as authority
        calls=Mock(side_effect=fixture_noreplace)
        with self.bound_capture(calls) as (cap,folder):
            with patch.object(authority,'recheck',return_value=SimpleNamespace(
                    mission_id=cap.mission,execution_id='f'*32,action='simulate',route='',effect_used=True)):
                with self.assertRaises(execution.runtime.EngineeringFailure):
                    execution.publish([self.source],self.scratch,folder)
            with self.assertRaises(execution.runtime.EngineeringFailure):
                execution.publish([self.source],self.scratch,self.base_output)
            # Same mission and execution lease, different live action checkpoint.
            with patch.object(safe_artifacts,'_publication_checkpoint',return_value={
                    'id':cap.mission,'status':'running','inflight':{'phase':'action','id':'e'*32,
                    'security_execution':cap.execution,'action':{'kind':'simulate'}}}):
                with self.assertRaises(execution.runtime.EngineeringFailure):
                    execution.publish([self.source],self.scratch,folder)
            with patch.object(safe_artifacts,'_engineering_noreplace_port',return_value=None):
                with self.assertRaises(execution.runtime.EngineeringFailure):
                    execution.publish([self.source],self.scratch,folder)
                import restricted_policy
                # Explicit test of a hypothetical nonrestricted operator policy;
                # no real policy changes or simulator effect.
                with patch.object(restricted_policy,'native_simulation_denied',return_value=False), \
                     patch.object(authority,'tool_sink') as sink,patch.object(execution.runtime,'discover') as discover:
                    for fn in (execution.run,execution._run_impl):
                        with self.assertRaises(execution.runtime.EngineeringFailure):fn({},folder)
                    sink.assert_not_called();discover.assert_not_called()
            calls.assert_not_called();self.assertFalse((folder/'artifacts').exists())
            execution.publish([self.source],self.scratch,folder)
            with self.assertRaises(execution.runtime.EngineeringFailure):
                execution.publish([self.source],self.scratch,folder)
            calls.assert_called_once();self.assertTrue(cap.invalid)
        with self.assertRaises(ValueError):cap.rows('evidence')
