"""Refusals and pure console/source behavior only. Native Windows NOT_RUN."""
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from tools.restricted_demo import run_native_owner_rehearsal_v1 as r


class RehearsalTests(unittest.TestCase):
    def source(self):
        pre=r._preflight()
        root=Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        source=root/"source";source.mkdir()
        (source/"x.py").write_bytes(b"raise AssertionError('not executed')")
        b=(source/"x.py").read_bytes()
        manifest=root/"manifest.json"
        raw=json.dumps({"version":1,"commit":"a"*40,"tree":"b"*40,
                        "files":[{"path":"x.py","size":len(b),"sha256":hashlib.sha256(b).hexdigest()}]}).encode()
        manifest.write_bytes(raw)
        owner=pre._source_owner(str(source),str(manifest),"a"*40,"b"*40,hashlib.sha256(raw).hexdigest())
        return pre,owner,source

    def test_exact_preflight_module_and_no_native_for_missing_dependency(self):
        pre,source,dir=self.source()
        _,receipt,retained=pre._load_ports()
        pin=source.observe_source()
        self.assertIs(type(pin),receipt._SourcePin)
        self.assertIs(type(source).__mro__[1],retained._ReviewedSourceOwner)
        self.assertFalse(retained._NATIVE_ISSUER_WIRED)
        with self.assertRaises(Exception):
            r._verified_dependencies(pre,dir)
        with patch.object(r,"_windows",return_value=False),patch.object(r,"_native_modules") as mod:
            with self.assertRaisesRegex(r.Hold,"HOLD_WINDOWS_NATIVE_REQUIRED"):
                r._rehearse(pre,source,pin,{},dir,dir.parent/"manifest.json")
            mod.assert_not_called()

    def test_console_snapshot_ignores_baseline_returns_only_new_chars(self):
        rows=[(b"old","x")]
        q=r._ConsoleQueue(lambda:tuple(rows))
        self.assertIsNone(q.poll())
        rows.extend([(b"a","A"),(b"keyup",None),(b"b","\r")])
        self.assertEqual(q.poll(),"A")
        self.assertEqual(q.poll(),"\r")
        self.assertIsNone(q.poll())
        rows[0]=(b"changed","x")
        with self.assertRaisesRegex(r.Hold,"HOLD_CONSOLE_QUEUE_CHANGED"):
            q.poll()

    def test_console_queue_shrink_and_cap_refuse(self):
        rows=[(b"x",None)]
        q=r._ConsoleQueue(lambda:tuple(rows))
        rows.clear()
        with self.assertRaisesRegex(r.Hold,"HOLD_CONSOLE_QUEUE_CHANGED"):
            q.poll()
        with self.assertRaisesRegex(r.Hold,"HOLD_CONSOLE_QUEUE_CHANGED"):
            r._ConsoleQueue(lambda:tuple((b"x",None) for _ in range(257)))

    def test_single_peek_accepts_growing_prefix_without_count_race(self):
        import ctypes as c
        class Record(c.Structure):
            _fields_=[("kind",c.c_uint16),("tag",c.c_uint16)]
        obj=r._DedicatedConsole.__new__(r._DedicatedConsole)
        obj._D=c.c_uint32;obj._c=c;obj._Record=Record;obj._handles=(1,2,3)
        obj._verify=lambda:None
        events=[];calls=[]
        def peek(handle,rows,n,observed):
            calls.append(n)
            self.assertEqual(handle,1)
            self.assertEqual(n,r._MAX_CONSOLE_RECORDS+1)
            for i,tag in enumerate(events):
                rows[i].kind=2;rows[i].tag=tag
            c.cast(observed,c.POINTER(c.c_uint32))[0]=len(events)
            return 1
        obj._peek=peek
        q=r._ConsoleQueue(obj._snapshot)
        events.extend([1,2]);self.assertIsNone(q.poll())
        events.append(3);self.assertIsNone(q.poll())
        self.assertEqual(calls,[257,257,257])
        events[0]=4
        with self.assertRaisesRegex(r.Hold,"HOLD_CONSOLE_QUEUE_CHANGED"):
            q.poll()

    def test_single_peek_overflow_or_failure_refused(self):
        import ctypes as c
        class Record(c.Structure):
            _fields_=[("kind",c.c_uint16)]
        obj=r._DedicatedConsole.__new__(r._DedicatedConsole)
        obj._D=c.c_uint32;obj._c=c;obj._Record=Record;obj._handles=(1,2,3)
        obj._verify=lambda:None
        def overflow(handle,rows,n,observed):
            c.cast(observed,c.POINTER(c.c_uint32))[0]=n
            return 1
        obj._peek=overflow
        with self.assertRaisesRegex(r.Hold,"HOLD_CONSOLE_QUEUE_LIMIT"):
            obj._snapshot()
        obj._peek=lambda *args:0
        with self.assertRaisesRegex(r.Hold,"HOLD_CONSOLE_SNAPSHOT"):
            obj._snapshot()

    def test_diagnostic_only_fixed_allowlist_no_raw_exception(self):
        self.assertEqual(r._public_hold_reason(r.Hold("HOLD_CONSOLE_TIMEOUT")),"HOLD_CONSOLE_TIMEOUT")
        self.assertEqual(r._public_hold_reason(ValueError("private/path / token")),"HOLD_UNCLASSIFIED")
        self.assertEqual(r._public_hold_reason(ValueError("HOLD_CONSOLE_INPUT", "private")),"HOLD_UNCLASSIFIED")
        import io
        from contextlib import redirect_stdout
        args=["--rehearse-native-owner","--distribution","bad","--manifest","bad",
              "--commit","a"*40,"--tree","b"*40,"--manifest-sha256","c"*64]
        for exc,code in ((r.Hold("HOLD_CONSOLE_QUEUE_CHANGED"),"HOLD_CONSOLE_QUEUE_CHANGED"),(ValueError("private"),"HOLD_UNCLASSIFIED")):
            out=io.StringIO()
            with patch.object(r,"_ATTEMPTED",False),patch.object(r,"_windows",return_value=True),patch.object(r,"_preflight",side_effect=exc),redirect_stdout(out),patch.object(r.sys,"flags",type("F",(),{"isolated":True,"no_site":True,"dont_write_bytecode":True})()):
                self.assertEqual(r.main(args),3)
            self.assertIn("NO_START; NO_RETRY",out.getvalue())
            self.assertIn("REASON: "+code,out.getvalue())
            self.assertNotIn("private",out.getvalue())

    def test_actual_source_consent_wrong_never_replay(self):
        pre,source,_=self.source()
        pin=source.observe_source()
        class Console:
            def poll(self):return "\r"
        with self.assertRaisesRegex(r.Hold,"HOLD_REHEARSAL_CONSENT"):
            r._consent(pre,source,pin,Console(),lambda _:None)
        with self.assertRaisesRegex(pre.Hold,"HOLD_SOURCE_OWNER_POISONED"):
            source.observe_source()
        with self.assertRaisesRegex(pre.Hold,"HOLD_CONSENT_SPENT"):
            r._consent(pre,source,pin,Console(),lambda _:None)

    def test_feedback_counts_no_input_disclosure_and_exact_nonce_still_required(self):
        pre,source,_=self.source();pin=source.observe_source();chars=[];feedback=[]
        def prompt(text):chars.extend(text+"\r")
        class Console:
            def poll(self):return chars.pop(0)
        deadline=r._consent(pre,source,pin,Console(),prompt,feedback=feedback.append)
        self.assertIs(type(deadline),int)
        self.assertEqual(feedback,list(range(33)))
        self.assertFalse(chars)

    def test_editable_nonce_masks_counts_and_requires_enter(self):
        chars=iter("ab\bc"+"0"*30+"\r")
        feedback=[]
        actual=r._bounded_nonce(lambda:next(chars),100,clock=lambda:0,feedback=feedback.append)
        self.assertEqual(actual,"ac"+"0"*30)
        self.assertEqual(feedback[:5],[0,1,2,1,2])
        self.assertEqual(feedback[-1],32)
        self.assertTrue(all(type(x) is int and 0<=x<=32 for x in feedback))

    def test_nonce_rejects_nonhex_uppercase_and_overflow(self):
        for raw in ("R", "A", " ", "0"*33):
            chars=iter(raw)
            with self.assertRaisesRegex(r.Hold,"HOLD_CONSOLE_INPUT"):
                r._bounded_nonce(lambda:next(chars),100,clock=lambda:0)

    def test_nonce_deadline_even_full_without_enter(self):
        chars=list("0"*32);now=[0]
        def poll():
            if chars:return chars.pop(0)
            return None
        def sleep(_):now[0]+=10
        with self.assertRaisesRegex(r.Hold,"HOLD_CONSOLE_TIMEOUT"):
            r._bounded_nonce(poll,10,clock=lambda:now[0],sleep=sleep)

    def test_nonce_deadline_after_feedback_or_char_observation(self):
        now=[0]
        def feedback(n):
            if n==1:now[0]=10
        with self.assertRaisesRegex(r.Hold,"HOLD_CONSOLE_TIMEOUT"):
            r._bounded_nonce(lambda:"a",10,clock=lambda:now[0],feedback=feedback)
        now[0]=0
        def delayed_enter():now[0]=10;return "\r"
        with self.assertRaisesRegex(r.Hold,"HOLD_CONSOLE_TIMEOUT"):
            r._bounded_nonce(delayed_enter,10,clock=lambda:now[0])

    def test_full_wrong_nonce_poisoned_no_second_attempt(self):
        pre,source,_=self.source();pin=source.observe_source();chars=iter("0"*32+"\r")
        class Console:
            def poll(self):return next(chars)
        with patch.object(r.secrets,"token_hex",return_value="f"*32) as nonce:
            with self.assertRaisesRegex(r.Hold,"HOLD_REHEARSAL_CONSENT"):
                r._consent(pre,source,pin,Console(),lambda _:None)
            nonce.assert_called_once_with(16)
        with self.assertRaisesRegex(pre.Hold,"HOLD_SOURCE_OWNER_POISONED"):
            source.observe_source()
        with self.assertRaisesRegex(pre.Hold,"HOLD_CONSENT_SPENT"):
            r._consent(pre,source,pin,Console(),lambda _:None)

    def test_source_change_after_rehearsal_nonce_never_accepted(self):
        pre,source,dir=self.source()
        pin=source.observe_source();chars=[]
        def prompt(text):
            self.assertRegex(text,r"^[0-9a-f]{32}$")
            chars.extend(text+"\r")
        class Console:
            def poll(self):
                ch=chars.pop(0)
                if ch=="\r":(dir/"x.py").write_bytes(b"changed")
                return ch
        with self.assertRaises(Exception):
            r._consent(pre,source,pin,Console(),prompt)
        with self.assertRaisesRegex(pre.Hold,"HOLD_SOURCE_OWNER_POISONED"):
            source.observe_source()

    def test_main_non_windows_refuses_before_read_or_native(self):
        args=["--rehearse-native-owner","--distribution","bad","--manifest","bad",
              "--commit","a"*40,"--tree","b"*40,"--manifest-sha256","c"*64]
        with patch.object(r,"_ATTEMPTED",False),patch.object(r,"_windows",return_value=False),patch.object(r,"_preflight") as pre:
            self.assertEqual(r.main(args),3)
            pre.assert_not_called()
        for event,values in (("subprocess.Popen",()),("socket.connect",()),("import",("app",))):
            with self.assertRaises(PermissionError):r._deny_effects(event,values)

    def test_rehearsal_consent_timeout_refuses_actual_source_owner(self):
        pre,source,_=self.source()
        pin=source.observe_source(); now=[0]
        class Console:
            def poll(self):return None
        def sleep(_):now[0]+=30_000_000_000
        with self.assertRaisesRegex(r.Hold,"HOLD_CONSOLE_TIMEOUT"):
            r._consent(pre,source,pin,Console(),lambda _:None,clock=lambda:now[0],sleep=sleep)
        with self.assertRaisesRegex(pre.Hold,"HOLD_SOURCE_OWNER_POISONED"):
            source.observe_source()

    def test_every_fixed_verifier_dependency_matches_actual_bytes(self):
        pre=r._preflight()
        allpins={**pre._PINS,r._ENTRY:r._ENTRY_SHA,**r._PINS}
        self.assertEqual(len(allpins),11)
        for relative,digest in allpins.items():
            self.assertEqual(len(digest),64)
            self.assertTrue(pre._verified_dependency(relative,digest))

    def test_swapped_path_after_handle_release_never_deleted_or_cleanup_claimed(self):
        from contextlib import ExitStack
        root=Path(self.enterContext(tempfile.TemporaryDirectory()))
        proposed=root/"disposable";proposed.mkdir();(proposed/"profile").mkdir()
        former=root/"original"
        # Deliberately model the actual race at the exact context-close boundary.
        # Only this synthetic test mutates its own directories.
        def replacement():
            proposed.rename(former)
            proposed.mkdir()
            (proposed/"profile").mkdir()
        stack=ExitStack()
        stack.callback(replacement)
        result=r._close_without_cleanup(stack)
        self.assertEqual(result,"DISPOSABLE_DIRECTORIES_RETAINED_CLEANUP_NOT_QUALIFIED")
        self.assertTrue((former/"profile").is_dir() and (proposed/"profile").is_dir())
        for event in ("os.remove","os.rmdir","os.unlink","os.rename"):
            with self.assertRaises(PermissionError):
                r._deny_effects(event,())

    def test_failed_handle_close_never_returns_native_owner_observation(self):
        from contextlib import ExitStack
        stack=ExitStack()
        def fail():
            raise OSError("synthetic close failure")
        stack.callback(fail)
        with self.assertRaises(OSError):
            r._close_without_cleanup(stack)
