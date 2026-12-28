"""Initial presentation through actual socketless root and NZ418 owned fixtures."""
from contextlib import ExitStack
from dataclasses import replace
from io import BytesIO
import threading
import unittest
from unittest.mock import patch

import app
import initial_director_budget_preview as initial
import adaptive_budget_snapshot as native
import adaptive_resource_budget as budget
import continuation_history_projection as history
import execution_authority as authority
import security_state as host
import stop_signal
import storage_paths
import test_initial_director_budget_preview_http as harness
import test_adaptive_budget_snapshot as fixture
from test_stop_admission import FakeSocket

MARK=b'data-budget-preview-fixture="1"'
KIND=b'data-budget-preview-kind="initial"'


class InitialMarkerTests(unittest.TestCase):
    def setUp(self):
        self.h=harness.InitialHTTPTests("test_exact_initial_positive_real_once_and_no_effects")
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

    def absent(self):
        html=self.root()
        self.assertNotIn(MARK,html)
        self.assertNotIn(b"data-budget-preview-kind=",html)
        return html

    def spies(self,stack):
        return [stack.enter_context(patch.object(obj,key,side_effect=AssertionError("marker must not read/project")))
                for obj,key in ((initial,"preview"),(native,"project"),(history,"project"),(budget,"evaluate"),
                                (host,"read_transaction"),(host,"connect"),(host,"write_anchor"),
                                (native,"_anchor"),(authority,"status"),(storage_paths,"workspace_data"))]

    def test_exact_paired_initial_kind_metadata_only_no_sensitive_content(self):
        f,x=self.h.bind();before=f.state()
        with ExitStack() as stack:
            spies=self.spies(stack)
            with patch.object(native,"_owner",wraps=native._owner) as own, \
                 patch.object(initial,"_inputs",wraps=initial._inputs) as inputs:
                html=self.root()
                own.assert_called_once_with(f,x.permit.identity)
                self.assertEqual(inputs.call_count,2)
            self.assertEqual(html.count(MARK),1);self.assertEqual(html.count(KIND),1)
            for private in (fixture.MID,fixture.PROJECT,fixture.WORK,str(f.path),x.permit.anchor_sha256,
                            fixture.PRIVATE,harness.TOKEN.decode()):
                self.assertNotIn(private.encode(),html)
            for spy in spies:spy.assert_not_called()
        self.assertEqual(f.state(),before)

    def test_default_unpaired_stale_foreign_p_d_closing_and_stop_drift_absent(self):
        f,x=self.h.bind();before=f.state();server=self.h.server
        other=fixture.SnapshotTests.fixture(self)
        with ExitStack() as stack:
            spies=self.spies(stack)
            del server._adaptive_budget_preview_fixture;self.absent()
            for bad in (None,object(),replace(x,owner=other),replace(x,stop_latch=threading.Event()),
                        replace(x,approval=replace(x.approval,permit_sha256="b"*64)),
                        replace(x,proposal=replace(x.proposal,step=2)),
                        replace(x,permit=replace(x.permit,now=fixture.NOW+31))):
                server._adaptive_budget_preview_fixture=bad;self.absent()
            server._adaptive_budget_preview_fixture=x
            for key in harness.P_ATTRS:
                setattr(server,key,None);self.absent();delattr(server,key)
            for obj,key,value in ((app,"_session_token",None),(app,"_closing",True),(authority,"_STOP",threading.Event())):
                with patch.object(obj,key,value):self.absent()
            with patch.object(app,"OFFLINE_DEMO",True):self.assertIn(b'data-offline-demo="1"',self.absent())
            with patch.object(f,"observe",return_value=replace(x.permit.identity,owner_pid=0)):self.absent()
            with patch.object(f,"observe",side_effect=RuntimeError("unavailable")):self.absent()
            authority._STOP.set();self.absent();authority._STOP.clear()
            real=native._owner
            for kind in ("stop","token","binding","p","closing","offline"):
                with self.subTest(kind=kind),ExitStack() as drift:
                    def changed(*args):
                        path=real(*args)
                        if kind=="stop":authority._STOP.set()
                        elif kind=="token":drift.enter_context(patch.object(app,"_session_token","rotated"))
                        elif kind=="binding":server._adaptive_budget_preview_fixture=replace(x)
                        elif kind=="p":server._project_draft_fixture=None
                        elif kind=="closing":drift.enter_context(patch.object(app,"_closing",True))
                        elif kind=="offline":drift.enter_context(patch.object(app,"OFFLINE_DEMO",True))
                        return path
                    with patch.object(native,"_owner",side_effect=changed):self.absent()
                    authority._STOP.clear();server._adaptive_budget_preview_fixture=x
                    if hasattr(server,"_project_draft_fixture"):del server._project_draft_fixture
            stop_signal.request(f.workspace);self.absent()
            for spy in spies:spy.assert_not_called()
        self.assertEqual(f.state(),before)


if __name__=="__main__":
    unittest.main()
