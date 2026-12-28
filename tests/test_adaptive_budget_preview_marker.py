"""NZ463 public root presentation only; actual independent C owner, socketless wire."""
from contextlib import ExitStack
from dataclasses import replace
from io import BytesIO
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import app
import adaptive_budget_preview_http as preview
import continuation_history_projection as history
import adaptive_budget_snapshot as native
import adaptive_resource_budget as budget
import execution_authority as authority
import security_state as host
import test_adaptive_budget_preview_http as harness
from test_adaptive_budget_snapshot import MID
from test_stop_admission import FakeSocket

MARK=b'data-budget-preview-fixture="1"'


class MarkerTests(unittest.TestCase):
    def setUp(self):
        self.h=harness.PreviewTests("test_one_partial_exact_estimate_and_residual")
        self.h.setUp()
        self.addCleanup(self.h.doCleanups)

    def root(self):
        h=app.Handler.__new__(app.Handler)
        h.request=FakeSocket(b"GET / HTTP/1.1\r\nHost: localhost:8773\r\n\r\n")
        h.rfile=h.request.input;h.wfile=BytesIO();h.server=self.h.server
        h.client_address=("127.0.0.1",1);h.close_connection=True
        h.handle_one_request()
        raw=b"".join(h.request.sent)+h.wfile.getvalue()
        head,body=raw.split(b"\r\n\r\n",1)
        self.assertIn(b" 200 ",head.split(b"\r\n",1)[0])
        self.assertIn(b"Cache-Control: no-store",head)
        return body

    def marker_spies(self,stack):
        return [stack.enter_context(patch.object(obj,key,side_effect=AssertionError("marker must not project/read")))
                for obj,key in ((history,"project"),(budget,"evaluate"),(host,"read_transaction"),
                                (native,"_anchor"),(app.authority,"status"))]

    def test_exact_c_marker_no_data_no_projection_or_database(self):
        with self.h.h.fixture() as f:
            args,_=self.h.h.inputs(f,[self.h.h.add(f,1)])
            with self.h.no_effect(f),ExitStack() as stack:
                spies=self.marker_spies(stack)
                self.assertNotIn(MARK,self.root())
                self.h.bind(f,args)
                with patch.object(native,"_owner",wraps=native._owner) as own, \
                     patch.object(history,"_authority_inputs",wraps=history._authority_inputs) as inputs:
                    html=self.root()
                    own.assert_called_once_with(f,args[0].identity)
                    inputs.assert_called_once_with(*args)
                self.assertEqual(html.count(MARK),1)
                for sentinel in (MID,str(f.path),str(f.profile),args[0].anchor_sha256,"SYNTHETIC_PRIVATE_SENTINEL_DO_NOT_PROJECT"):
                    self.assertNotIn(sentinel.encode(),html)
                for spy in spies:spy.assert_not_called()

    def test_default_p_offline_stop_foreign_and_invalid_inputs_no_marker(self):
        with self.h.h.fixture() as f:
            args,_=self.h.h.inputs(f,[self.h.h.add(f,1)])
            binding=self.h.bind(f,args);server=self.h.server
            with self.h.no_effect(f),ExitStack() as stack:
                spies=self.marker_spies(stack)
                for attr in ('_project_read_only_fixture','_project_create_conversation_fixture','_project_append_note_fixture'):
                    setattr(server,attr,None)
                    self.assertNotIn(MARK,self.root())
                    delattr(server,attr)
                with patch.object(app,'OFFLINE_DEMO',True):
                    html=self.root();self.assertNotIn(MARK,html);self.assertIn(b'data-offline-demo="1"',html)
                for bad in (object(),replace(binding,mission_id="a"*32),
                            replace(binding,approval=replace(binding.approval,expires_at=1)),
                            replace(binding,witnesses=())):
                    server._adaptive_budget_preview_fixture=bad
                    self.assertNotIn(MARK,self.root())
                server._adaptive_budget_preview_fixture=binding
                with patch.object(f,'observe',return_value=replace(args[0].identity,owner_pid=0)):
                    self.assertNotIn(MARK,self.root())
                with patch.object(f,'observe',side_effect=RuntimeError("unavailable")):
                    self.assertNotIn(MARK,self.root())
                authority._STOP.set();self.assertNotIn(MARK,self.root());authority._STOP.clear()
                # STOP during owner metadata verification must also remove marker.
                original=native._owner
                def stop_after(*a):
                    result=original(*a);authority._STOP.set();return result
                with patch.object(native,'_owner',side_effect=stop_after):
                    self.assertNotIn(MARK,self.root())
                authority._STOP.clear()
                for spy in spies:spy.assert_not_called()
