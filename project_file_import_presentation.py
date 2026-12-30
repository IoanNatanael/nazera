"""Host-only presentation of an untouched registered NZ566 synthetic slot.

No HTTP adapter, listener, public renderer or operation permission.
"""
from html import escape
from html.parser import HTMLParser
from pathlib import Path
import re
import sys
import hashlib

import project_file_import_http as bridge
import project_file_import_fixture as imp
import project_file_tree_fixture as tree
import project_memory_scope as pm
from http_routes import parse

_need=imp._need
_TEMPLATE=Path(__file__).parent/"static"/"index.html"
_VOID=frozenset(("meta","link","input","br","hr","img","area","base","col","embed","param","source","track","wbr"))


def _metadata(b):
    actual,state=bridge._registered(b.server)
    _need(actual is b and bridge._app_current(b))
    bridge._original(b)
    with bridge._LOCK:
        _need(state.phase=="FRESH" and state.active is None and state.consent is None
              and state.reconciliation is None and state.preview is None)
    with imp._LOCK:
        l=b.lane
        _need(l.active is None and l.preview is None and l.witness is None
              and not l.spent and not l.taint and l.sequence==0)
    d=b.slot.directory_approval
    tree._ordinary(d);tree._anchor(d)
    tree.host._require_policy_owner(d.lease.db,d.read.pin)
    raw=tree.host._anchor_bytes(d.lease.db)
    _need(str(d.lease.db)==d.pin_identity.database
          and hashlib.sha256(raw).hexdigest()==d.anchor_sha256
          and tree.host._decode_anchor(raw)==d.pair)
    return state


def _observe(b,seen):
    _metadata(b)
    s=b.slot;d=s.directory_approval;o=b.owner;do=s.directory_owner
    _need(o.approved_slot() is s and do.approved_tree() is d)
    f=o.observe_slot();g=do.observe_tree()
    _need(type(f) is imp.ImportSlot and f is not s and f==s
          and all(f is not x[0] for x in seen)
          and all(getattr(f,k) is getattr(s,k) for k in ("directory_owner","directory_approval","intake","stage","custody"))
          and type(g) is tree.FileTreeApproval and g is not d and g==d
          and all(g is not x[1] for x in seen)
          and all(getattr(g,k) is getattr(d,k) for k in ("server","read","lease","verifier","exclusions","stop_latch")))
    seen.append((f,g))
    imp._shape(o,f,*imp._scope_args(s));tree._shape(g,*imp._scope_args(s)[:4],"P")
    store=tree._checked_store(d.read)
    boundary=o.export_boundary()
    _need(store is d.read.store and store._lease is d.lease
          and do.export_boundary() is boundary and pm._boundary_bound(boundary)
          and o.approved_slot() is s and do.approved_tree() is d)
    _metadata(b)
    return boundary


class _Shell(HTMLParser):
    """Edit only known shell boundary start tags, not an HTML renderer/router.

    All original unrelated subtrees remain in the full template but are
    hidden AND inert. The ordinary template retains its original script.
    """
    def __init__(self,page):
        super().__init__(convert_charrefs=False)
        self.page=page;self.stack=[];self.edits=[];self.seen=set()
        self.lines=[0]
        for line in page.splitlines(keepends=True):self.lines.append(self.lines[-1]+len(line))

    def handle_starttag(self,tag,attrs):
        a=dict(attrs);ident=a.get("id");cls=a.get("class")
        parent=self.stack[-1] if self.stack else None
        raw=self.get_starttag_text()
        key=None;show=False;hide=False
        if parent==("body",None):
            if tag in ("aside","main"):
                key=tag;show=True
            elif tag=="script":
                _need(raw=='<script src="/ui.js">')
                key="script"
            else:hide=True
        elif parent==("aside",None):
            if ident=="project-sidebar":key=ident;show=True
            elif cls not in ("brand","brand-origin"):hide=True
        elif parent==("div","project-sidebar"):
            if ident=="project-file-tree-panel":key=ident;show=True
            else:hide=True
        elif parent==("section","project-file-tree-panel"):
            if ident=="project-file-import-panel":key=ident;show=True
            elif ident!="project-file-tree-title":hide=True
        elif parent==("main",None):
            if tag=="header":key="header"
            elif ident=="project-file-import-guide":key=ident;show=True
            else:hide=True
        if key is not None:
            _need(key not in self.seen);self.seen.add(key)
        new=raw
        if show:
            _need("hidden" in a and "inert" in a)
            new=re.sub(r"\s(?:hidden|inert)(?=[\s>])","",raw)
        if hide:
            _need("data-import-isolated-hidden" not in a)
            new=raw[:-1]+(' hidden' if "hidden" not in a else '')+(' inert' if "inert" not in a else '')+' data-import-isolated-hidden="1">'
        if key=="script":new='<script src="/project_file_import_ui.js">'
        if new!=raw:
            line,col=self.getpos();offset=self.lines[line-1]+col
            _need(self.page[offset:offset+len(raw)]==raw)
            self.edits.append((offset,offset+len(raw),new))
        if tag not in _VOID:self.stack.append((tag,ident))

    def handle_endtag(self,tag):
        for i in range(len(self.stack)-1,-1,-1):
            if self.stack[i][0]==tag:
                self.stack=self.stack[:i];break

    def result(self):
        _need(self.seen=={"aside","main","header","project-sidebar","project-file-tree-panel",
                          "project-file-import-panel","project-file-import-guide","script"})
        page=self.page
        for start,end,new in reversed(self.edits):page=page[:start]+new+page[end:]
        return page


def render_import_fixture(binding):
    """Exact trusted binding -> full inert-isolated HTML, or None.

    Metadata-only; no selected DB read, root acquisition, leaf read, preview,
    consent/permit creation, spend or new binding. Public app routes remain
    denied. Trusted harness supplies the already paired session in memory.
    """
    try:
        _need(type(binding) is bridge.Binding)
        b=binding;seen=[]
        boundary=_observe(b,seen)
        page=_TEMPLATE.read_text(encoding="utf-8")
        _need(_observe(b,seen) is boundary and page.count("<html ")==1
              and page.count('<script src="/ui.js">')==1
              and "data-project-file-import-fixture" not in page
              and "data-project-file-import-route" not in page)
        d=b.slot.directory_approval
        prefix=f"/api/projects/{d.project_id}/conversations/{d.conversation_id}/file-import/{d.revision}/{b.slot.slot_id}"
        for method,suffix in (("GET","preview"),("POST","confirm"),("GET","reconcile")):
            _need(bridge.is_route(parse(method,prefix+"/"+suffix),method=="POST"))
        shell=_Shell(page);shell.feed(page);shell.close();page=shell.result()
        page=page.replace("<html ",f'<html data-project-file-import-fixture="1" data-project-file-import-route="{prefix}" ',1)
        app=sys.modules["app"]
        for key,value in {"PROJECT_NAME":app.PROJECT_NAME,"PROJECT_MARK":app.PROJECT_NAME[0],
                          "AGENT_NAME":app.AGENT_NAME,"APP_VERSION":app.VERSION,
                          "SLOGAN":app.SLOGAN,"ORIGIN_SLOGAN":app.ORIGIN_SLOGAN}.items():
            page=page.replace(f"__{key}__",escape(value))
        _need(b.token not in page and page.count('<script src="/project_file_import_ui.js">')==1
              and '<script src="/ui.js">' not in page)
        _need(_observe(b,seen) is boundary)
        # Last metadata-only fence; no observer/callback after it.
        _metadata(b);_need(pm._boundary_bound(boundary))
        return page
    except Exception:return None
