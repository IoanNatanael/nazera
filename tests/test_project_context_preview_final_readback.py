"""Actual socketless context GET: last owner callback cannot leave stale data."""
from contextlib import ExitStack
from dataclasses import replace
import unittest
import threading
import execution_authority as authority
from unittest.mock import patch

import export_guard
import project_context_packet as cp
import project_memory_scope as pm
import security_state as host
import test_project_context_preview_http as prior


class FinalReadbackTests(unittest.TestCase):
    def setUp(self):
        self.h=prior.ContextHTTPTests('test_exact_positive_only_public_metadata_and_no_effects')
        self.h.setUp()
        self.addCleanup(self.h.doCleanups)

    def test_post_export_owner_callback_drift_refuses_stale_summary(self):
        for kind in ('memory_bytes','root','boundary','provider_approval','owner_permit','policy','latch'):
            with self.subTest(kind=kind),self.h.fixture() as (o,binding,args,entries):
                before=o.state()
                old_final=cp._final
                old_current=cp._current
                old_export=export_guard.permitted
                exported=False
                after_positive_read=False
                injected=False

                def export(raw,extra):
                    nonlocal exported
                    result=old_export(raw,extra=extra)
                    self.assertTrue(result)
                    self.assertIn(b'"combined_token_upper_bound":688',raw)
                    exported=True
                    return result

                def final(*a):
                    nonlocal after_positive_read
                    result=old_final(*a)
                    # Only the last HTTP post-export fence, after the real
                    # protected read and semantic file/anchor pin passed.
                    if exported:after_positive_read=True
                    return result

                def observe(*a):
                    nonlocal injected
                    result=old_current(*a)
                    if after_positive_read and not injected:
                        injected=True
                        if kind=='memory_bytes':
                            o.path.write_bytes(before[0]+b'\0')
                        elif kind=='root':
                            o.roots.missing=True
                        elif kind=='boundary':
                            o.boundary=pm.FixtureExportBoundary()
                        elif kind=='provider_approval':
                            args[0].approval=replace(args[2],approval_id='f'*32)
                        elif kind=='owner_permit':
                            o.approved=None
                        elif kind=='policy':
                            stack.enter_context(patch.object(authority,'RESTRICTED_SESSION',False))
                        else:
                            stack.enter_context(patch.object(authority,'_STOP',threading.Event()))
                    return result

                with ExitStack() as stack:
                    stack.enter_context(patch.object(export_guard,'permitted',side_effect=export))
                    stack.enter_context(patch.object(cp,'_final',side_effect=final))
                    stack.enter_context(patch.object(cp,'_current',side_effect=observe))
                    compose=stack.enter_context(patch.object(cp,'compose',wraps=cp.compose))
                    search=stack.enter_context(patch.object(pm,'project_memory_search',wraps=pm.project_memory_search))
                    denied=[stack.enter_context(patch.object(obj,key,side_effect=AssertionError(key)))
                            for obj,key in ((host,'connect'),(host,'write_anchor'),
                                            (o.store,'_view'),(o.store,'_messages'),
                                            (o.store,'save_draft'),(o.store,'append_message'))]
                    status,_,body=self.h.request(o.p,o.c)
                    self.assertTrue(exported and after_positive_read and injected)
                    self.assertEqual((status,body),(503,{'error':'HOLD_DENIED'}))
                    compose.assert_called_once();search.assert_called_once()
                    for spy in denied:spy.assert_not_called()
                after=o.state()
                self.assertEqual(after[1:],before[1:])
                self.assertEqual(after[0],before[0]+b'\0' if kind=='memory_bytes' else before[0])


if __name__=='__main__':
    unittest.main()
