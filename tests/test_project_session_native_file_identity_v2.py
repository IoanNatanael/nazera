"""NZ773 fixed Win32 ABI layouts and real POSIX refusal; no native success mocks."""
import ctypes as c
from dataclasses import replace
import os
from pathlib import PureWindowsPath
import sys
import threading
import unittest
from unittest.mock import patch

import project_session_native_file_identity_v2 as native
import project_session_native_owner_v2 as owner
from storage_paths import StoragePaths


class _InertLifecycle(native.ReviewedFileIdentityLifecycle):
    def __init__(self):
        super().__init__();self.calls=0
    def observe_epoch(self):
        self.calls+=1;raise AssertionError('no epoch lookup on POSIX')
    def observe_file_scope(self):
        self.calls+=1;raise AssertionError('no file scope lookup on POSIX')


class NativeFileIdentityLayoutTests(unittest.TestCase):
    def test_fixed_width_file_id_info_layout(self):
        self.assertEqual(c.sizeof(native._FileId128),16)
        self.assertEqual(c.sizeof(native._FileIdInfo),24)
        self.assertEqual(c.alignment(native._FileIdInfo),8)
        self.assertEqual(native._FileIdInfo.VolumeSerialNumber.offset,0)
        self.assertEqual(native._FileIdInfo.FileId.offset,8)
        self.assertEqual(native._FILE_ID_INFO,18)

    def test_attribute_tag_and_standard_info_layout(self):
        self.assertEqual(c.sizeof(native._FileAttributeTagInfo),8)
        self.assertEqual(native._FileAttributeTagInfo.FileAttributes.offset,0)
        self.assertEqual(native._FileAttributeTagInfo.ReparseTag.offset,4)
        self.assertEqual(native._FILE_ATTRIBUTE_TAG_INFO,9)
        self.assertEqual(c.sizeof(native._FileStandardInfo),24)
        self.assertEqual(c.alignment(native._FileStandardInfo),8)
        self.assertEqual([getattr(native._FileStandardInfo,s).offset for s in
                          ('AllocationSize','EndOfFile','NumberOfLinks','DeletePending','Directory')],
                         [0,8,16,20,21])
        self.assertEqual(native._FILE_STANDARD_INFO,1)

    def test_existing_object_flags_read_share_only_and_no_delete(self):
        self.assertEqual(native._OPEN_EXISTING,3)
        self.assertEqual(native._FILE_READ_ATTRIBUTES|native._FILE_READ_DATA_OR_LIST_DIRECTORY,0x81)
        self.assertEqual(native._FILE_SHARE_READ_WRITE,3)
        self.assertFalse(native._FILE_SHARE_READ_WRITE&4)
        self.assertEqual(native._OPEN_REPARSE_POINT|native._BACKUP_SEMANTICS,0x02200000)
        self.assertEqual(native._VOLUME_NAME_NT,2)

    def fixture_scope(self, same=False):
        p=PureWindowsPath(r'C:\Synthetic\Profile')
        w=p if same else p/'workspace'
        e=owner.SelectedHostEpoch(StoragePaths(p,w),os.getpid(),'a'*32,threading.Event(),threading.Event())
        return e,native.ApprovedFileScope(e,p,w,w/'studio.sqlite')

    def test_pure_exact_scope_plan_no_path_discovery(self):
        for same in (False,True):
            e,s=self.fixture_scope(same);chain,db=native._scope_plan(s,e)
            self.assertEqual(chain[0],PureWindowsPath('C:/'))
            self.assertEqual(chain[-1],s.workspace)
            self.assertEqual(str(db),str(s.workspace/'studio.sqlite'))
            self.assertEqual(len(chain),3 if same else 4)
        e,s=self.fixture_scope()
        for bad in (replace(s,database=s.workspace/'STUDIO.sqlite'),
                    replace(s,database=s.workspace/'foreign.sqlite'),
                    replace(s,profile=PureWindowsPath(str(s.profile))),
                    replace(s,epoch=replace(e))):
            with self.assertRaisesRegex(native._Refusal,'^HOLD_FILE_SCOPE_INVALID$'):
                native._scope_plan(bad,e)

    def test_pure_lexical_refusal_and_exact_final_spelling(self):
        for raw in (r'\\server\share\profile',r'\\?\C:\profile',r'C:relative',r'C:\a\..\b',
                    r'C:\a\file:stream',r'C:\a\NUL.txt',r'C:\a\trail.'):
            with self.assertRaisesRegex(native._Refusal,'^HOLD_FILE_SCOPE_INVALID$'):
                native._canonical_local(PureWindowsPath(raw))
        self.assertTrue(native._same_dos_spelling(r'\\?\c:\Synthetic\Profile',r'\\?\C:\Synthetic\Profile'))
        self.assertFalse(native._same_dos_spelling(r'\\?\C:\Synthetic\PROFILE',r'\\?\C:\Synthetic\Profile'))
        self.assertFalse(native._same_dos_spelling(r'\\?\D:\Synthetic\Profile',r'\\?\C:\Synthetic\Profile'))
        path=PureWindowsPath(r'C:\Synthetic\Profile')
        self.assertTrue(native._same_nt_spelling(r'\Device\HarddiskVolume2\Synthetic\Profile',path,r'\device\harddiskvolume2'))
        self.assertFalse(native._same_nt_spelling(r'\Device\HarddiskVolume3\Synthetic\Profile',path,r'\device\harddiskvolume2'))
        self.assertFalse(native._same_nt_spelling(r'\Device\HarddiskVolume2\Synthetic\PROFILE',path,r'\device\harddiskvolume2'))

    @unittest.skipUnless(os.name=='posix','actual POSIX refusal, no Windows probes')
    def test_disabled_missing_scope_and_actual_posix_refusal(self):
        lifecycle=_InertLifecycle()
        for result,status in ((native.observe_selected_file_identity(lifecycle),'OFF'),
                              (native.observe_selected_file_identity(enabled=True),'HOLD_INDEPENDENT_FILE_SCOPE_LIFECYCLE_REQUIRED'),
                              (native.observe_selected_file_identity(lifecycle,enabled=True),'HOLD_NATIVE_WINDOWS_REQUIRED')):
            self.assertEqual(result.status,status)
            self.assertFalse(result.windows_file_ids_observed)
            self.assertFalse(result.operational_authority);self.assertFalse(result.path_authority_proven)
            self.assertFalse(result.dacl_measured);self.assertFalse(result.sqlite_handle_identity_proven)
            self.assertFalse(result.native_start_authorized);self.assertFalse(result.retained_handles)
        self.assertEqual(lifecycle.calls,0);self.assertFalse(lifecycle._native_attempted)
        self.assertNotIn('tools.restricted_demo.native',sys.modules)
        with self.assertRaisesRegex(native._Refusal,'^HOLD_NATIVE_WINDOWS_REQUIRED$'):
            native._Win32ReadOnly()
        with self.assertRaisesRegex(native._Refusal,'^HOLD_NATIVE_WINDOWS_REQUIRED$'):
            native._query_identity(None,None,None,False,None,None)
        with self.assertRaisesRegex(native._Refusal,'^HOLD_NATIVE_WINDOWS_REQUIRED$'):
            native._drive_mapping(None,None)
        with self.assertRaisesRegex(native._Refusal,'^HOLD_NATIVE_WINDOWS_REQUIRED$'):
            with native._open_existing(None,None,False):pass

    def test_scope_callback_error_is_fixed_status(self):
        class Bad(_InertLifecycle):
            def observe_file_scope(self):raise native._Refusal(r'C:\private\path')
        with self.assertRaises(native._Refusal) as exc:native._scope_current(Bad())
        self.assertEqual(native._safe_status(exc.exception),'HOLD_FILE_SCOPE_UNAVAILABLE')
        self.assertEqual(native._safe_status(native._Refusal('secret path')),'HOLD_NATIVE_FILE_OBSERVATION_FAILED')


if __name__=='__main__':unittest.main()
