"""Actual socketless file GETs: late post-export cooperating owner drift."""
from contextlib import ExitStack
import builtins
from dataclasses import replace
import unittest
from unittest.mock import patch

import export_guard
import project_file_tree_fixture as tree
import project_memory_scope as pm
import security_state as host
import test_project_file_tree_http as tree_prior
import test_project_file_text_preview_http as text_prior


class FinalReadbackTests(unittest.TestCase):
    def test_tree_post_read_root_or_approval_drift(self):
        for kind in ('root','approval'):
            with self.subTest(kind=kind):
                h=tree_prior.FileTreeHTTPTests('test_h01_actual_get_root_child_empty_same_descriptors')
                h.setUp()
                try:
                    with h.bound() as (f,b,approved):
                        owner,a=approved[0][:2];before=f.state()
                        old_selection=tree._checked_selection
                        old_export=export_guard.permitted
                        old_observe=owner.observe_tree
                        old_boundary=owner.export_boundary
                        old_recheck=f.roots.recheck
                        exported=False;readback=False;injected=False
                        def exporting(raw,extra):
                            nonlocal exported
                            result=old_export(raw,extra)
                            exported=True
                            return result
                        def checked(*args):
                            nonlocal readback
                            result=old_selection(*args)
                            if exported:readback=True
                            return result
                        def observe():
                            nonlocal injected
                            result=old_observe()
                            if kind=='root' and readback and not injected:injected=True
                            return result
                        def recheck(proof):
                            if kind=='root' and injected and proof.canonical_key==a.root.canonical_key:
                                return 'DENIED'
                            return old_recheck(proof)
                        def boundary():
                            nonlocal injected
                            result=old_boundary()
                            if kind=='approval' and readback and not injected:
                                injected=True;owner.approval=replace(a)
                            return result
                        with ExitStack() as st:
                            for mod,key,fn in ((export_guard,'permitted',exporting),
                                (tree,'_checked_selection',checked),(owner,'observe_tree',observe),
                                (owner,'export_boundary',boundary),(f.roots,'recheck',recheck)):
                                st.enter_context(patch.object(mod,key,side_effect=fn))
                            writers=[st.enter_context(patch.object(obj,key,side_effect=AssertionError(key)))
                                     for obj,key in ((host,'connect'),(host,'write_anchor'),
                                                     (f.store,'_view'),(f.store,'_messages'))]
                            status,body=h.get()
                            self.assertTrue(exported and readback and injected)
                            self.assertEqual((status,body),(503,tree_prior.HOLD))
                            for spy in writers:spy.assert_not_called()
                        self.assertEqual(f.state(),before)
                finally:h.doCleanups()

    def test_text_post_read_root_or_boundary_drift_single_content_acquisition(self):
        for kind in ('root','boundary'):
            with self.subTest(kind=kind):
                h=text_prior.TextHTTPTests('test_x01_alpha_root')
                h.setUp()
                try:
                    with h.file_bound() as (f,b,args,path,tb):
                        owner,a=args[:2];before=f.state()
                        d=a.directory_approval
                        old_selection=tree._checked_selection
                        old_export=export_guard.permitted
                        old_observe=owner.observe_file
                        old_recheck=f.roots.recheck
                        exported=False;readback=False;injected=False;observations=0
                        def exporting(raw,extra):
                            nonlocal exported
                            result=old_export(raw,extra)
                            exported=True
                            return result
                        def checked(*args):
                            nonlocal readback
                            result=old_selection(*args)
                            if exported:readback=True
                            return result
                        def observe():
                            nonlocal observations,injected
                            result=old_observe()
                            if readback:
                                observations+=1
                                # Last owner fence's second current observation
                                # occurs after its positive boundary check.
                                if observations==2:
                                    injected=True
                                    if kind=='boundary':owner.boundary=pm.FixtureExportBoundary()
                            return result
                        def recheck(proof):
                            if kind=='root' and injected and proof.canonical_key==d.root.canonical_key:
                                return 'DENIED'
                            return old_recheck(proof)
                        with ExitStack() as st:
                            for mod,key,fn in ((export_guard,'permitted',exporting),
                                (tree,'_checked_selection',checked),(owner,'observe_file',observe),
                                (f.roots,'recheck',recheck)):
                                st.enter_context(patch.object(mod,key,side_effect=fn))
                            opens,reads=st.enter_context(h.leaf_spy(f,path))
                            status,body=h.get()
                            self.assertTrue(exported and readback and injected)
                            self.assertEqual((status,body),(503,text_prior.HOLD))
                            self.assertEqual(opens,[path])
                            self.assertEqual(sum(n for _,n in reads),len(text_prior.ROOT))
                            self.assertEqual(reads[-1][1],0)
                        self.assertEqual(f.state(),before)
                finally:h.doCleanups()


    def test_new_final_selected_read_cannot_leave_late_byte_drift(self):
        for kind in ('tree','text'):
            with self.subTest(kind=kind):
                h=(tree_prior.FileTreeHTTPTests('test_h01_actual_get_root_child_empty_same_descriptors')
                   if kind=='tree' else text_prior.TextHTTPTests('test_x01_alpha_root'))
                h.setUp()
                try:
                    with (h.bound() if kind=='tree' else h.file_bound()) as fixture:
                        f=fixture[0]
                        path=f.a/'A.txt' if kind=='tree' else fixture[3]
                        raw=path.read_bytes()
                        changed=b'z'*len(raw)
                        real_open=builtins.open
                        real_selection=tree._checked_selection
                        observed=[]
                        def selected(*args):
                            result=real_selection(*args)
                            observed.append(1)
                            if len(observed)==4:
                                # Actual fault injection in the disposable
                                # selected file, outside product I/O spies.
                                with real_open(path,'wb') as stream:stream.write(changed)
                            return result
                        with ExitStack() as st:
                            st.enter_context(patch.object(tree,'_checked_selection',side_effect=selected))
                            if kind=='text':
                                opens,reads=st.enter_context(h.leaf_spy(f,path))
                            else:
                                scans=st.enter_context(patch.object(tree,'_entries',wraps=tree._entries))
                            self.assertEqual(h.get(),(503,tree_prior.HOLD))
                            self.assertEqual(len(observed),4)
                            if kind=='text':
                                self.assertEqual(opens,[path])
                                self.assertEqual(sum(n for _,n in reads),len(raw))
                                self.assertEqual(reads[-1][1],0)
                            else:self.assertEqual(scans.call_count,2)
                        self.assertEqual(path.read_bytes(),changed)
                finally:h.doCleanups()


if __name__=='__main__':
    unittest.main()
