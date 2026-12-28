"""NZ477 socketless root marker, actual NZ464 owner, no content reads."""
from contextlib import ExitStack
from dataclasses import replace
import threading
import unittest
from unittest.mock import patch

import app
import execution_authority as authority
import project_context_packet as cp
import project_context_preview_http as bridge
import project_memory_scope as pm
import security_state as host
import skill_registry as reg
import test_project_context_preview_http as prior

MARK=b'data-project-context-fixture="1"'
C=b'data-budget-preview-fixture="1"'


class ContextMarkerTests(unittest.TestCase):
    def setUp(self):
        self.h=prior.ContextHTTPTests("test_exact_positive_only_public_metadata_and_no_effects")
        self.h.setUp()
        self.addCleanup(self.h.doCleanups)

    def root(self):
        status,_,html=self.h.request(path="/",token=None,raw_html=True)
        self.assertEqual(status,200)
        return html

    def absent(self):
        html=self.root()
        self.assertNotIn(MARK,html)
        return html

    def spies(self,stack,o):
        return [stack.enter_context(patch.object(obj,key,side_effect=AssertionError("marker must not read/project")))
            for obj,key in ((bridge,"_validate"),(bridge,"current_binding"),(cp,"_inputs"),(cp,"_final"),
                (cp,"compose"),(pm,"project_memory_search"),(pm,"_project_check"),(pm,"_memory_path"),
                (pm,"_file_pin"),(reg,"select"),(host,"read_transaction"),(host,"connect"),
                (host,"_anchor_bytes"),(o.roots,"recheck"),(o.store,"_owned"),(o.store,"_view"),(o.store,"_messages"))]

    def test_exact_paired_context_marker_metadata_only(self):
        with self.h.fixture() as (o,x,args,entries):
            before=o.state()
            with ExitStack() as stack:
                spies=self.spies(stack,o)
                with patch.object(bridge,"_store",wraps=bridge._store) as store, \
                     patch.object(cp,"_current",wraps=cp._current) as current:
                    html=self.root()
                    self.assertEqual(store.call_count,2);current.assert_called_once_with(x.provider,x.owner,x.approval)
                self.assertEqual(html.count(MARK),1);self.assertNotIn(C,html)
                for hidden in (o.p,o.c,o.q,o.d,str(o.path),x.permit.memory_file_sha256,args[4],
                               "same approved text","FOREIGN_PRIVATE_SENTINEL",prior.TOKEN.decode()):
                    self.assertNotIn(hidden.encode(),html)
                for spy in spies:spy.assert_not_called()
            self.assertEqual(o.state(),before)

    def test_default_unpaired_foreign_c_d_stop_and_owner_drift_no_marker(self):
        with self.h.fixture() as (o,x,args,entries),self.h.h.h.fixture() as foreign:
            before=o.state();server=self.h.server
            with ExitStack() as stack:
                spies=self.spies(stack,o)
                del server._project_context_preview_fixture;self.absent()
                for bad in (None,object(),replace(x,owner=foreign),replace(x,stop_latch=threading.Event()),
                            replace(x,permit=None),replace(x,approval=replace(x.approval,memory_permit_sha256="b"*64)),
                            replace(x,lease=object())):
                    server._project_context_preview_fixture=bad;self.absent()
                server._project_context_preview_fixture=x
                del server._project_read_only_fixture;self.absent()
                server._project_read_only_fixture=replace(x.read);self.absent()
                server._project_read_only_fixture=x.read
                with patch.object(app,"_session_token",None):self.absent()
                with patch.object(app,"_closing",True):self.absent()
                with patch.object(app,"OFFLINE_DEMO",True):self.assertIn(b'data-offline-demo="1"',self.absent())
                server._adaptive_budget_preview_fixture=None
                with patch.object(bridge,"_store",side_effect=AssertionError("mixed")) as store:
                    self.assertNotIn(C,self.absent());store.assert_not_called()
                del server._adaptive_budget_preview_fixture
                authority._STOP.set();self.absent();authority._STOP.clear()
                with patch.object(o,"observe",return_value=replace(x.permit.identity,owner_pid=0)):self.absent()
                with patch.object(o,"approved_permit",return_value=replace(x.permit)):self.absent()
                real=o.observe
                for kind in ("stop","token","binding","read","approval","c","closing"):
                    with self.subTest(kind=kind),ExitStack() as drift:
                        def changed():
                            ident=real()
                            if kind=="stop":authority._STOP.set()
                            elif kind=="token":drift.enter_context(patch.object(app,"_session_token","rotated"))
                            elif kind=="binding":server._project_context_preview_fixture=replace(x)
                            elif kind=="read":server._project_read_only_fixture=replace(x.read)
                            elif kind=="approval":args[0].approval=replace(args[2])
                            elif kind=="c":server._adaptive_budget_preview_fixture=None
                            elif kind=="closing":drift.enter_context(patch.object(app,"_closing",True))
                            return ident
                        with patch.object(o,"observe",side_effect=changed):self.absent()
                        authority._STOP.clear();server._project_context_preview_fixture=x;server._project_read_only_fixture=x.read
                        args[0].approval=args[2]
                        if hasattr(server,"_adaptive_budget_preview_fixture"):del server._adaptive_budget_preview_fixture
                for spy in spies:spy.assert_not_called()
            self.assertEqual(o.state(),before)


if __name__=="__main__":
    unittest.main()
