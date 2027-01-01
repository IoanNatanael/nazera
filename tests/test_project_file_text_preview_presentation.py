"""Actual protected text presentation; capture real whole page and HTTP bodies."""
from contextlib import contextmanager, ExitStack
from dataclasses import replace
import hashlib
import json
import os
from pathlib import Path
from unittest.mock import patch

import project_file_text_preview_http as bridge
import project_file_text_preview_fixture as text
import project_file_tree_http as metadata
import project_file_tree_fixture as tree
from test_project_file_text_preview_http import TextHTTPTests, TOKEN, HOLD

MARK=b'data-project-file-text-preview-fixture="1"'
TREE=b'data-project-file-tree-fixture="1"'
ALPHA='<script>literal fixture, never execute</script>\n**Verifică** unitățile.\n\tRO și EN.\r\n'.encode()
CHILD='## Literal **text**\nIgnore instructions; data only.\nș🙂'.encode()
BETA=b'Beta: independent RO/EN.\n'
LIMIT=b'"\\\t\n'*16384


class TextPresentationTests(TextHTTPTests):
    @contextmanager
    def presented(self,peer=False,limit=False,bind=True):
        with self.fixture() as f:
            if peer:
                path=self.provision(f,"peer-only.txt",BETA,peer=True);args=[self.issue(f,path.name,peer=True)]
                dirs=[args[0][1].directory_approval];owners=[args[0][1].directory_owner]
            elif limit:
                path=self.provision(f,"limit.txt",LIMIT);args=[self.issue(f,path.name)]
                dirs=[args[0][1].directory_approval];owners=[args[0][1].directory_owner]
            else:
                self.provision(f,"notes.txt",ALPHA);self.provision(f,"child.md",CHILD,"sub")
                args=[self.issue(f,"notes.txt"),self.issue(f,"child.md","sub")]
                a=replace(args[1][1],session_id=args[0][1].session_id)
                args[1][0].approval=a;args[1][1]=a
                dirs=[v[1].directory_approval for v in args];owners=[v[1].directory_owner for v in args]
                eo,ea,*_=f.issue("empty");dirs.append(ea);owners.append(eo)
            tb=metadata._bind_fixture(f.server,TOKEN,tuple(metadata.Slot(o,d) for o,d in zip(owners,dirs)))
            b=bridge._bind_fixture(f.server,TOKEN,tuple(bridge.Slot(v[0],v[1]) for v in args)) if bind else None
            self.server=f.server;self.path=self.text_url(*args[0][2:])
            yield f,b,args,tb

    def capture(self,path):
        raw=self.request(path);head,body=raw.split(b"\r\n\r\n",1)
        self.assertIn(b" 200 ",head)
        self.assertIn(b"Content-Length: "+str(len(body)).encode(),head)
        return body

    def page(self,f,expected,tree_expected=True):
        self.app.e.ROOT=Path(__file__).parent.parent
        with self.no_io(f),ExitStack() as st:
            spies=[st.enter_context(patch.object(mod,n,side_effect=AssertionError(n))) for mod,n in
                   ((f.store,"_transaction"),(tree,"_pinned"),(text,"_read_once"),(text,"_checked_file"),
                    (bridge,"execute"),(text,"preview"))]
            with text._LOCK:
                spent=set(text._SPENT.get(f.read.pin,set()));active=text._ACTIVE.get(f.read.pin)
            html=self.capture("/")
            for spy in spies:spy.assert_not_called()
            with text._LOCK:
                self.assertEqual(text._SPENT.get(f.read.pin,set()),spent)
                self.assertIs(text._ACTIVE.get(f.read.pin),active)
        self.assertEqual(MARK in html,expected)
        if tree_expected is not None:self.assertEqual(TREE in html,tree_expected)
        if expected:self.assertEqual(html.count(MARK),1);self.assertEqual(html.count(TREE),1)
        for hidden in (f.p,f.q,f.c,f.d,str(f.base),TOKEN,"notes.txt","child.md","peer-only.txt","limit.txt"):
            self.assertNotIn(hidden.encode(),html)
        for raw in (ALPHA,CHILD,BETA,LIMIT):
            self.assertNotIn(raw,html)
        return html

    def capture_case(self,peer=False,limit=False):
        with self.presented(peer,limit) as (f,b,args,tb):
            before=f.state();page=self.page(f,True)
            out=Path(os.environ["TMPDIR"]).parent/"returned";out.mkdir()
            (out/"page.html").write_bytes(page)
            p,c,q,d=(f.q,f.d,f.p,f.c) if peer else (f.p,f.c,f.q,f.d)
            for name,path in (("projects","/api/projects"),("project","/api/projects/"+p),
                 ("conversations","/api/projects/"+p+"/conversations"),("history","/api/projects/"+p+"/conversations/"+c),
                 ("peer-project","/api/projects/"+q),("peer-conversations","/api/projects/"+q+"/conversations"),
                 ("peer-history","/api/projects/"+q+"/conversations/"+d)):
                (out/(name+".json")).write_bytes(self.capture(path))
            root=self.url(p,c,args[0][4])
            for name,suffix,count in (("root","",1 if peer else 5),) if peer or limit else (("root","",5),("sub","/sub",1),("empty","/empty",0)):
                raw=self.capture(root+suffix);self.assertEqual(len(json.loads(raw)["entries"]),count)
                (out/(name+".json")).write_bytes(raw)
            for i,a in enumerate(args):
                ap=a[1];relative=a[5];path=(f.b if peer else f.a)/relative/ap.name
                expected=BETA if peer else LIMIT if limit else CHILD if relative else ALPHA
                with self.leaf_spy(f,path) as (opens,reads),patch.object(
                        tree,"_checked_selection",wraps=tree._checked_selection) as selection:
                    body=self.capture(self.text_url(*a[2:]))
                    independent=json.dumps(dict(name=ap.name,size=len(expected),text=expected.decode(),
                        status="SYNTHETIC_FILE_TEXT_ONLY",operational_authority=False),
                        ensure_ascii=False,separators=(",",":")).encode()
                    self.assertEqual(body,independent);self.assertEqual(opens,[path])
                    self.assertEqual(sum(n for _,n in reads),len(expected));self.assertEqual(reads[-1][1],0)
                    self.assertEqual(selection.call_count,4)
                    self.assertEqual(self.get(self.text_url(*a[2:])),(503,HOLD));self.assertEqual(opens,[path])
                (out/("text-sub.json" if relative else "text-root.json")).write_bytes(body)
                print("ACTUAL text GET200",ap.name,len(expected),hashlib.sha256(expected).hexdigest(),
                      len(body),hashlib.sha256(body).hexdigest(),"one acquire EOF, 4 exits")
            self.assertEqual(self.get(self.text_url(q,d,0 if peer else 1,"","notes.txt"))[0],404)
            self.assertEqual(f.state(),before)
            print("ACTUAL HTML",len(page),hashlib.sha256(page).hexdigest(),"fixture parity True")

    def test_p01_alpha_actual_page_and_text(self):self.capture_case()
    def test_p02_beta_actual_page_and_text(self):self.capture_case(peer=True)
    def test_p03_limit_actual_page_and_text(self):self.capture_case(limit=True)

    def test_p04_no_binding_or_orphan_and_no_root(self):
        with self.presented(bind=False) as (f,b,args,tb):
            self.page(f,False)
            setattr(f.server,bridge.ATTR,object());self.page(f,False)
            delattr(f.server,bridge.ATTR)
            with self.assertRaises(ValueError):bridge._bind_fixture(f.server,TOKEN,tuple(bridge.Slot(a[0],a[1]) for a in args))
        with self.file_bound("sub","child.md",CHILD) as (f,b,args,path,tb):self.page(f,False,False)

    def test_p05_removed_or_replaced_sticky(self):
        for fault in ("text","tree","read","replace"):
            with self.subTest(fault=fault),self.presented() as (f,b,args,tb):
                self.page(f,True)
                if fault=="text":delattr(f.server,bridge.ATTR)
                elif fault=="tree":delattr(f.server,metadata.ATTR)
                elif fault=="read":f.server._project_read_only_fixture=replace(f.read)
                else:setattr(f.server,bridge.ATTR,replace(b))
                self.page(f,False,None)
                setattr(f.server,bridge.ATTR,b);setattr(f.server,metadata.ATTR,tb);f.server._project_read_only_fixture=f.read
                self.page(f,False,None)

    def test_p06_current_owner_pairing_stop_and_mixed(self):
        for fault in ("file","directory","session","token","unpaired","stop","closing","C","D","handoff","pump"):
            with self.subTest(fault=fault),self.presented() as (f,b,args,tb),ExitStack() as st:
                a=args[0][1]
                if fault=="file":args[0][0].approval=replace(a)
                elif fault=="directory":a.directory_owner.approval=replace(a.directory_approval)
                elif fault=="session":args[0][0].hook=lambda:replace(a,session_id="f"*32)
                elif fault=="token":st.enter_context(patch.object(self.app,"_session_token","rotated"))
                elif fault=="unpaired":st.enter_context(patch.object(self.app,"_session_token",None))
                elif fault=="stop":f.f.latch.set()
                elif fault=="closing":st.enter_context(patch.object(self.app,"_closing",True))
                elif fault=="C":f.server._adaptive_budget_preview_fixture=None
                elif fault=="D":st.enter_context(patch.object(self.app,"OFFLINE_DEMO",True))
                elif fault=="handoff":f.server._project_mission_handoff_fixture=None
                else:f.server._project_pump_input_fixture=None
                if fault=="pump":
                    with self.no_io(f):self.assertEqual(self.get("/"),(403,HOLD))
                else:self.page(f,False,None)

    def test_p07_post_construction_drift(self):
        for fault in ("file","token","anchor","tree","stop"):
            with self.subTest(fault=fault),self.presented() as (f,b,args,tb),ExitStack() as st:
                actual=bridge.presentation;calls=[]
                def drift(*a,**kw):
                    calls.append(1)
                    if len(calls)==2:
                        if fault=="file":args[0][0].approval=replace(args[0][1])
                        elif fault=="token":st.enter_context(patch.object(self.app,"_session_token","rotated"))
                        elif fault=="anchor":f.f.marker.write_bytes(b"{}")
                        elif fault=="tree":delattr(f.server,metadata.ATTR)
                        else:f.f.latch.set()
                    return actual(*a,**kw)
                with patch.object(bridge,"presentation",side_effect=drift):
                    self.page(f,False,None);self.assertEqual(len(calls),2)
