"""Actual NZ557 P binding and socketless whole page / bodies; no listener."""
from contextlib import ExitStack
from dataclasses import replace
import json
import os
from pathlib import Path
from unittest.mock import patch
import project_file_tree_http as bridge
import project_file_tree_fixture as tree
import security_state as host
import test_project_file_tree_http as prior

MARK=b'data-project-file-tree-fixture="1"'

class FileTreePresentationTests(prior.FileTreeHTTPTests):
    def capture(self,path):
        raw=self.request(path);head,body=raw.split(b"\r\n\r\n",1)
        self.assertIn(b" 200 ",head);return body

    def page(self,f,expected):
        self.app.e.ROOT=Path(__file__).parent.parent
        with self.no_io(f),patch.object(f.store,"_transaction",side_effect=AssertionError("transaction")) as tx:
            html=self.capture("/")
            tx.assert_not_called()
        self.assertEqual(MARK in html,expected)
        if expected:self.assertEqual(html.count(MARK),1)
        for hidden in (f.p,f.q,f.c,f.d,str(f.base),prior.TOKEN):
            self.assertNotIn(hidden.encode(),html)
        return html

    def test_p01_actual_page_and_three_http_bodies(self):
        with self.bound() as (f,b,approved):
            before=f.state();page=self.page(f,True)
            out=Path(os.environ["TMPDIR"]).parent/"returned";out.mkdir()
            (out/"page.html").write_bytes(page)
            # Actual ordinary project selection data, not DOM-assigned IDs.
            for name,path in (("projects","/api/projects"),("project","/api/projects/"+f.p),
                 ("conversations","/api/projects/"+f.p+"/conversations"),("history","/api/projects/"+f.p+"/conversations/"+f.c),
                 ("peer-project","/api/projects/"+f.q),("peer-conversations","/api/projects/"+f.q+"/conversations"),
                 ("peer-history","/api/projects/"+f.q+"/conversations/"+f.d)):
                (out/(name+".json")).write_bytes(self.capture(path))
            for name,suffix,count in (("root","",4),("sub","/sub",1),("empty","/empty",0)):
                raw=self.capture(self.path+suffix);self.assertEqual(len(json.loads(raw)["entries"]),count)
                (out/(name+".json")).write_bytes(raw)
            self.assertEqual(f.state(),before)
            print("ACTUAL rendered marker + root4/sub1/empty0 GET200; prior fixture parity True")

    def test_p02_actual_beta_page_and_body(self):
        with self.bound(peer=True) as (f,b,approved):
            before=f.state();page=self.page(f,True)
            out=Path(os.environ["TMPDIR"]).parent/"returned";out.mkdir()
            (out/"page.html").write_bytes(page)
            for name,path in (("projects","/api/projects"),("project","/api/projects/"+f.q),
                 ("conversations","/api/projects/"+f.q+"/conversations"),("history","/api/projects/"+f.q+"/conversations/"+f.d),
                 ("peer-project","/api/projects/"+f.p),("peer-conversations","/api/projects/"+f.p+"/conversations"),
                 ("peer-history","/api/projects/"+f.p+"/conversations/"+f.c),("root",self.path)):
                (out/(name+".json")).write_bytes(self.capture(path))
            self.assertEqual(len(json.loads((out/"root.json").read_bytes())["entries"]),1)
            self.assertEqual(f.state(),before)
            print("ACTUAL separate Beta render + root1 GET200; parity True")

    def test_p03_absent_orphan_no_root_slot(self):
        with self.fixture() as f:
            self.server=f.server;self.page(f,False)
            f.server._project_file_tree_fixture=object();self.page(f,False)
        with self.fixture() as f:
            self.server=f.server;a=f.issue("sub")
            bridge._bind_fixture(f.server,prior.TOKEN,(bridge.Slot(a[0],a[1]),))
            self.page(f,False)

    def test_p04_removed_and_replaced_sticky(self):
        for fault in ("remove","replace","read"):
            with self.subTest(fault=fault),self.bound() as (f,b,approved):
                self.page(f,True)
                if fault=="remove":delattr(f.server,bridge.ATTR)
                elif fault=="replace":setattr(f.server,bridge.ATTR,replace(b))
                else:f.server._project_read_only_fixture=replace(f.read)
                self.page(f,False)
                setattr(f.server,bridge.ATTR,b);f.server._project_read_only_fixture=f.read
                self.page(f,False)

    def test_p05_owner_token_stop_and_mixed(self):
        for fault in ("owner","token","unpaired","stop","closing","C","D"):
            with self.subTest(fault=fault),self.bound() as (f,b,approved),ExitStack() as st:
                if fault=="owner":approved[0][0].approval=replace(approved[0][1])
                elif fault=="token":st.enter_context(patch.object(self.app,"_session_token","rotated"))
                elif fault=="unpaired":st.enter_context(patch.object(self.app,"_session_token",None))
                elif fault=="stop":f.f.latch.set()
                elif fault=="closing":st.enter_context(patch.object(self.app,"_closing",True))
                elif fault=="C":f.server._adaptive_budget_preview_fixture=None
                else:st.enter_context(patch.object(self.app,"OFFLINE_DEMO",True))
                self.page(f,False)

    def test_p06_late_owner_observation_drift(self):
        with self.bound() as (f,b,approved):
            o,a=approved[0][:2];calls=[]
            def drift():
                calls.append(1)
                if len(calls)==2:o.approval=replace(a)
                return replace(a)
            o.hook=drift
            self.page(f,False)
