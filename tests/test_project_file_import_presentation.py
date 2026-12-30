"""Actual host full-template presentation and actual socketless C captures."""
from contextlib import ExitStack
from dataclasses import replace
import hashlib
import json
import os
from pathlib import Path
from unittest.mock import patch

import project_file_import_presentation as presentation
import project_file_import_http as bridge
import project_file_import_fixture as imp
import project_file_import_reconciliation as rec
import project_file_tree_fixture as tree
import security_state as host
import test_project_file_import_http as prior
from test_project_file_import_reconciliation import A,B


class ImportPresentationTests(prior.ImportHTTPTests):
    def page(self,f,b):
        old=self.state(f);original=self.original(f)
        with ExitStack() as st:
            spies=[st.enter_context(patch.object(mod,k,side_effect=AssertionError(k))) for mod,k in
                   ((host,"read_transaction"),(tree,"_checked_selection"),(f.roots,"recheck"),
                    (imp,"_pins"),(os,"scandir"),(os,"open"),(imp,"preview_import"),
                    (imp,"commit_import"),(rec,"reconcile"),(bridge,"_authorize_confirm"),
                    (bridge,"_authorize_reconciliation"))]
            page=presentation.render_import_fixture(b)
            self.assertIs(type(page),str)
            for spy in spies:spy.assert_not_called()
        self.assertIn('data-project-file-import-fixture="1"',page)
        self.assertIn(f'data-project-file-import-route="{self.path}"',page)
        self.assertEqual(page.count('<script src="/project_file_import_ui.js">'),1)
        self.assertNotIn('<script src="/ui.js">',page)
        self.assertNotIn('data-project-file-tree-fixture=',page)
        self.assertNotIn('data-project-file-text-preview-fixture=',page)
        for secret in (b.token,str(f.base),b.slot.intake.content_sha256,b.slot.intake.name,b.slot.session_id,
                       b.slot.custody.namespace_id,b.slot.stage.token):
            self.assertNotIn(secret,page)
        self.assertIn('id="project-file-import-panel" class="project-file-import-panel" aria-labelledby=',page)
        self.assertIn('id="legacy-workspace" hidden inert data-import-isolated-hidden="1"',page)
        self.assertEqual(self.state(f),old);self.assert_original(f,original)
        return page

    def decode(self,raw,code):
        self.assertEqual(raw.count(b"HTTP/1."),1)
        head,body=raw.split(b"\r\n\r\n",1)
        self.assertEqual(int(head.split(b" ",2)[1]),code)
        self.assertIn(b"Content-Length: "+str(len(body)).encode()+b"\r\n",head+b"\r\n")
        return json.loads(body)

    def capture(self,page,wires):
        dest=Path(os.environ["TMPDIR"]).parent/"returned";dest.mkdir()
        (dest/"page.html").write_bytes(page.encode())
        print("ACTUAL HTML",len(page.encode()),hashlib.sha256(page.encode()).hexdigest())
        for key,data in wires.items():
            (dest/(key+".http")).write_bytes(data)
            print("ACTUAL WIRE",key,len(data),hashlib.sha256(data).hexdigest(),
                  "body sha256",hashlib.sha256(data.split(b"\r\n\r\n",1)[1]).hexdigest())

    def journey_capture(self,raw=A,name="notes.txt",peer=False,partial=False):
        with self.bound(raw,name,peer=peer) as (f,o,s,args,b):
            page=self.page(f,b);baseline=f.parity()
            # Existing public renderer and static/global routes remain denied.
            self.assertEqual(self.response(path="/")[0],403)
            self.assertEqual(self.response(path="/ui.js")[0],403)
            self.assertEqual(self.response(path="/style.css")[0],403)
            self.assertEqual(self.response(path="/api/projects")[0],403)
            with self.assertRaises(RuntimeError):self.app.render_index(f.server)
            wires={}
            with self.audit_ops(f) as ops,patch.object(tree,"_checked_selection",wraps=tree._checked_selection) as checks:
                wires["preview"]=self.request()
                self.assertEqual(self.decode(wires["preview"],200),{"name":name,"size":len(raw),
                    "relative_dir":s.directory_approval.relative_dir,"collision":False,
                    "status":"PREVIEW_READY","operational_authority":False})
                self.assertEqual(ops[:6],([],[],[],[],[],[]));self.assertEqual(checks.call_count,3)
            self.assertIsNone(presentation.render_import_fixture(b))
            issuer,a=self.approval(o,s);bridge._authorize_confirm(b,issuer,a)
            if partial:
                real=os.link;linked=[]
                def lost(*a,**kw):
                    real(*a,**kw);linked.append(1);raise OSError("actual link then loss")
                with patch.object(os,"link",side_effect=lost):wires["confirm"]=self.request("confirm")
                self.assertEqual(self.decode(wires["confirm"],503),json.loads(bridge.UNCERTAIN))
                self.assertEqual(linked,[1]);self.assertEqual(f.destination.stat().st_nlink,2)
                self.assertTrue(b.lane.spent and b.lane.taint);self.assertEqual(b.lane.witness.phase,"UNCERTAIN")
                kind="STAGE";result="OBSERVED_PARTIAL_PUBLICATION"
            else:
                with self.audit_ops(f) as ops,patch.object(tree,"_checked_selection",wraps=tree._checked_selection) as checks:
                    wires["confirm"]=self.request("confirm")
                    self.assertEqual(self.decode(wires["confirm"],200),{"name":name,"size":len(raw),
                        "status":"IMPORTED_VERIFIED","operational_authority":False})
                    self.assertEqual(checks.call_count,4)
                    opens,reads,writes,links,unlinks,syncs,closes=ops
                    self.assertEqual([x[0].parent for x in opens],[f.intake,f.stage])
                    self.assertEqual([n for p,_,n in reads if p==f.source],[len(raw),0])
                    self.assertEqual([n for p,_,n in reads if p.parent==f.stage],[len(raw),0,len(raw),0])
                    self.assertEqual(writes,[len(raw)]);self.assertEqual(links,[(s.stage.token,name)])
                    self.assertEqual(unlinks,[s.stage.token]);self.assertEqual(len(syncs),6)
                self.assertEqual(f.destination.stat().st_nlink,1);self.assertEqual(list(f.stage.iterdir()),[])
                kind="DESTINATION";result="OBSERVED_VERIFIED_PUBLICATION"
            self.assertEqual(f.destination.read_bytes(),raw)
            self.assertEqual(f.parity(),baseline)
            old=self.state(f);original=self.original(f)
            self.assertEqual(self.response("confirm")[0],403)
            self.assertEqual(self.response("reconcile")[0],403)
            reader,p=self.issue(f,o,s,kind);bridge._authorize_reconciliation(b,reader,p)
            path=f.destination if kind=="DESTINATION" else f.stage/s.stage.token
            with self.read_only(f,path) as ops,patch.object(tree,"_checked_selection",wraps=tree._checked_selection) as checks:
                wires["reconcile"]=self.request("reconcile")
                self.assertEqual(self.decode(wires["reconcile"],200),{"status":result,"operational_authority":False})
                self.assertEqual(checks.call_count,3);self.assertEqual(len(ops[0]),1)
                self.assertEqual(ops[1],[len(raw),0]);self.assertEqual(ops[2],ops[0])
            self.assertEqual(self.response("reconcile")[0],403)
            self.assert_original(f,original);self.assertEqual(self.state(f),old)
            self.capture(page,wires)
            print("ACTUAL",result,len(raw),"final nlink",f.destination.stat().st_nlink,"source/peer/DB/anchor/witness parity")

    def test_p01_alpha_actual_page_and_three_wires(self):self.journey_capture()
    def test_p02_beta_actual_page_and_three_wires(self):self.journey_capture(B,"child.md",True)
    def test_p03_actual_link_loss_page_and_partial_read(self):self.journey_capture(partial=True)

    def test_p04_invalid_marker_orphan_and_mixed(self):
        for fault in ("remove","replace","mixed","orphan"):
            with self.subTest(fault=fault),self.bound() as (f,o,s,args,b):
                if fault=="remove":delattr(f.server,bridge.ATTR)
                elif fault=="replace":setattr(f.server,bridge.ATTR,replace(b))
                elif fault=="mixed":f.server._project_file_text_preview_fixture=object()
                else:
                    # An unregistered server carrying the original marker is
                    # never a presentation binding.
                    other=type(f.server)();setattr(other,bridge.ATTR,b)
                    self.assertTrue(bridge.observed(other))
                    self.assertIsNone(presentation.render_import_fixture(replace(b,server=other)))
                    continue
                with patch.object(o,"approved_slot",side_effect=AssertionError("owner")) as owner,patch.object(
                        host,"read_transaction",side_effect=AssertionError("SQL")) as read:
                    self.assertIsNone(presentation.render_import_fixture(b))
                    setattr(f.server,bridge.ATTR,b)
                    if fault=="mixed":del f.server._project_file_text_preview_fixture
                    self.assertIsNone(presentation.render_import_fixture(b))
                    owner.assert_not_called();read.assert_not_called()

    def test_p05_bad_proof_stop_token_and_current_phase(self):
        for fault in ("forged","stop","token","closing","phase"):
            with self.subTest(fault=fault),self.bound() as (f,o,s,args,b):
                target=b
                if fault=="forged":target=replace(b)
                elif fault=="stop":f.f.latch.set()
                elif fault=="token":self.app._session_token="rotated"
                elif fault=="closing":f.server._closing=True
                else:self.assertEqual(self.response()[0],200)
                with patch.object(o,"approved_slot",side_effect=AssertionError("owner")) as owner:
                    self.assertIsNone(presentation.render_import_fixture(target));owner.assert_not_called()
                self.app._session_token=prior.TOKEN

    def test_p06_current_observations_and_late_template_drift(self):
        for fault in ("stale","template","substitution","anchor"):
            with self.subTest(fault=fault),self.bound() as (f,o,s,args,b):
                with ExitStack() as st:
                    if fault=="stale":
                        old=replace(s);st.enter_context(patch.object(o,"observe_slot",return_value=old))
                    elif fault=="template":
                        real=Path.read_text
                        def lost(path,*a,**kw):
                            text=real(path,*a,**kw)
                            if path==presentation._TEMPLATE:o.slot=replace(s)
                            return text
                        st.enter_context(patch.object(Path,"read_text",lost))
                    elif fault=="substitution":
                        real=presentation._Shell.result
                        def late(shell):
                            out=real(shell);f.f.latch.set();return out
                        st.enter_context(patch.object(presentation._Shell,"result",late))
                    else:
                        real=presentation._Shell.result
                        def bad(shell):
                            out=real(shell);f.f.marker.write_bytes(b"{}");return out
                        st.enter_context(patch.object(presentation._Shell,"result",bad))
                    self.assertIsNone(presentation.render_import_fixture(b))
                self.assertFalse(b.lane.spent);self.assertIsNone(b.lane.preview)
                self.assertFalse(f.destination.exists())
