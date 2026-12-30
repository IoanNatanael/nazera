"""OFF means no Learning effects at actual runtime boundaries, not no imports."""
import ast
from contextlib import ExitStack, closing
import hashlib
import http.client
import inspect
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import textwrap
import threading
import unittest
from unittest.mock import patch

from learning_core import LearningEngine, LearningStore, Mode, budget
from experience_journal import ExperienceReader
from storage_fixtures import isolated_storage

ROOT=Path(__file__).resolve().parents[1]
CONTRACT_BLOBS={
    'experience_journal.py':'43cc47b7922d65d7b5b3582b5ed3440cce0f7055',
    'experience_errors.py':'eabdba12f90d5823392188de59e35f8ae6a48da5',
    'evidence_integrity.py':'961c675c3d18b029feb94ac84179d6f6a8b6caf0',
    'docs/experience-evidence.md':'4804b8dffa92f6092f9c20b64cac563b09ee0885',
}
CORE_BLOBS={
    '__init__.py':'be3e714822a58044fd955c76fddef30b3d4beb5c','budget.py':'7103e49eb600de1273be9f606c5bf15ae8dff0a5',
    'contract.py':'617c717eef309bde28ee98d558ffb1d76364bf21','demo.py':'c173c78df1290f81d33b8cd8141693e1350e6b68',
    'engine.py':'e1ddb7a8d4bc5fdc387d26c53e3b506c743dce30','offline.py':'76852d18deee0bb9d0ebce2770ec9ee29f5303d1',
    'policy.py':'4070bc531c8a66d161a17c1f70e3c5b3332a98d3','release_reader.py':'1695348d9a1831a980516c57f31dda42a6c353c5',
    'store.py':'70d60cf0b9171f00203eb2851ac7498edacfac6d',
    'authorized.py':'9335accdb73dfadd1ae648d41dff6d72447c36fb',
    'semantic.py':'fda0f1e3631d2c1c6e8d1f9437295d3a70f057ea',
    'exact_use.py':'b8deb6b766cba8a8d8f4aaad67abe91758ca1768',
}
EXPERIMENTAL_CLE_MODULES={
    'learning_core','learning_evidence_adapter','learning_host',
    'learning_admission_port','learning_authority_port',
    'cle_admission_registry','cle_shadow_profile',
    'cle_active_manifest','cle_active_profile','cle_exact_host','cle_budget',
}
DETACHED_HOST_MODULES={
    'learning_host.py','learning_authority_port.py','learning_admission_port.py',
    'cle_admission_registry.py','cle_shadow_profile.py',
    'cle_active_manifest.py','cle_active_profile.py','cle_exact_host.py',
}
INERT_PRODUCT_HOOKS={
    'app.py':{
        'modules':{'learning_host'},
        'functions':{'Handler.do_GET'},
        'attrs':{'status'},
        'allow_eager':False,
    },
    'autonomous_engine.py':{
        'modules':{'cle_budget'},
        'functions':{'finish_action.op'},
        'attrs':{'record_action'},
        'allow_eager':False,
    },
    'security_control.py':{
        'modules':{'cle_budget'},
        'sites':{
            'SecurityControl._reserve_checked':{'reserve_execution'},
            'SecurityControl._dispatch_checked':{'check_execution'},
            'SecurityControl._check_running_checked':{'check_running_execution'},
            'SecurityControl.revoke_mission':{'revoke'},
            'SecurityControl.emergency_stop':{'revoke'},
            'SecurityControl.recover':{'recover'},
            'SecurityControl._scanner_catalog':{'TABLES','SCHEMA'},
            'SecurityControl._scanner_dispatch_fixture':{'installed'},
        },
        'allow_eager':True,
    },
    'engine.py':{
        'modules':{'cle_budget'},
        'sites':{
            '_revision_proposal':{'installed'},
            'start_revision':{'installed'},
        },
        'allow_eager':False,
    },
    'security_state.py':{
        'modules':{'cle_budget'},
        'functions':{'snapshot'},
        'attrs':set(),
        'allow_eager':False,
        'from_names':{'TABLES'},
    },
}


# Literal, reviewed statements and surrounding transaction contexts. These
# are AST shapes, not a bypass by source hash or a permission for new hooks.
EXACT_OFF_SITES={
    'security_control.py':{
        'SecurityControl._reserve_checked':(
            'cle_budget.reserve_execution(db,ident,request,self._now())',()),
        'SecurityControl._dispatch_checked':(
            'cle_budget.check_execution(db,lease.execution_id,request,self._now())',()),
        'SecurityControl._check_running_checked':(
            'cle_budget.check_running_execution(db,execution_id,mission_id,self._now())',()),
        'SecurityControl.revoke_mission':(
            'cle_budget.revoke(db,mission_id)',("with LAUNCH_GATE,self._tx(_software_op='revoke_mission') as db:",)),
        'SecurityControl.emergency_stop':(
            'cle_budget.revoke(db)',('with LAUNCH_GATE,self._tx() as db:',)),
        'SecurityControl.recover':(
            'cle_budget.recover(db)',('with self._tx() as db:',)),
        'SecurityControl._scanner_catalog':(
            'if set(tables)&set(cle_budget.TABLES):\n for sql in cle_budget.SCHEMA:expected[sql.split()[2]]=sql',()),
        'SecurityControl._scanner_dispatch_fixture':(
            'if cle_budget.installed(db):\n db.execute("UPDATE cle_charge SET deadline=min(deadline,?) WHERE id=?",(deadline,execution_id))',
            ('with self._tx() as db:',)),
    },
    'engine.py':{
        '_revision_proposal':(
            "if cle_budget.installed(db):raise SecurityDenied('classic_revision_cle_hold')",()),
        'start_revision':(
            "if cle_budget.installed(db):raise SecurityDenied('classic_revision_cle_hold')",
            ('with LAUNCH_GATE,LOCK:','with conn() as db:')),
    },
}


def _exact_off_sites(filename,tree,parents,enclosing_fn):
    """Match all and only the recorded statements, contexts and imports."""
    def shape(node):
        return ast.dump(node,include_attributes=False)

    def require(ok,label):
        if not ok:
            raise AssertionError(f'{filename}: exact OFF site {label}')

    def context(node,fn,headers):
        # Only the reviewed bodies are permitted, not decorators, orelse,
        # try/except wrappers, nested conditionals, or arbitrary new contexts.
        child=node
        for header in reversed(headers):
            parent=parents.get(child)
            expected=ast.parse(header+'\n pass').body[0]
            require(isinstance(parent,ast.With) and child in parent.body
                    and [shape(x) for x in parent.items]==[shape(x) for x in expected.items],
                    (fn,'transaction context'))
            child=parent
        parent=parents.get(child)
        require(type(parent) is ast.FunctionDef and child in parent.body
                and parent.name==fn.rsplit('.',1)[-1],(fn,'function body'))
        if '.' in fn:
            cls=parents.get(parent)
            require(type(cls) is ast.ClassDef and cls.name==fn.split('.')[0]
                    and parent in cls.body and parents.get(cls) is tree and cls in tree.body,
                    (fn,'class'))
        else:
            require(parents.get(parent) is tree and parent in tree.body,(fn,'module'))

    matched_names=set()
    matched_imports=set()
    for fn,(literal,headers) in EXACT_OFF_SITES[filename].items():
        expected=shape(ast.parse(literal).body[0])
        candidates=[n for n in ast.walk(tree) if isinstance(n,ast.stmt)
                    and enclosing_fn(n)==fn and shape(n)==expected]
        require(len(candidates)==1,(fn,'one exact statement'))
        node=candidates[0]
        context(node,fn,headers)
        matched_names.update(n for n in ast.walk(node)
                             if isinstance(n,ast.Name) and n.id=='cle_budget')
        if filename=='engine.py':
            # No intervening action or altered return: the installed check
            # immediately follows the exact lazy import after the joined
            # authority, before the original checkpoint access.
            body=parents[node].body
            i=body.index(node)
            require(i>=2 and i+1<len(body),(fn,'guard order'))
            require(shape(body[i-2])==shape(ast.parse('ledger=SecurityControl.in_transaction(db)').body[0])
                    and shape(body[i-1])==shape(ast.parse('import cle_budget').body[0])
                    and shape(body[i+1])==shape(ast.parse('m=_classic_checkpoint(db,mid)').body[0]),
                    (fn,'adjacent guard'))
            matched_imports.add(body[i-1])
    if filename=='security_control.py':
        imports=[n for n in tree.body if shape(n)==shape(ast.parse('import cle_budget').body[0])]
        require(len(imports)==1,'one unaliased module import')
        matched_imports.add(imports[0])

    # The ordinary import scanner remains in force. In these two files
    # additionally account for every cle_budget binding/reference, so the
    # allowed import cannot be reused as a bare value/getattr/aliased hook.
    for node in ast.walk(tree):
        if isinstance(node,ast.Import) and any(a.name.split('.',1)[0]=='cle_budget' for a in node.names):
            require(node in matched_imports and shape(node)==shape(ast.parse('import cle_budget').body[0]),
                    'unapproved import site or alias')
        if isinstance(node,ast.Name) and node.id=='cle_budget':
            require(node in matched_names and isinstance(node.ctx,ast.Load),'unapproved reference')
        if isinstance(node,ast.alias):
            require(node.asname!='cle_budget' and
                    (node.name!='cle_budget' or parents.get(node) in matched_imports),
                    'shadowed module import')
        if isinstance(node,(ast.ExceptHandler,ast.MatchAs,ast.MatchStar)) and node.name=='cle_budget':
            require(False,'shadowed module binding')
        if isinstance(node,ast.MatchMapping) and node.rest=='cle_budget':
            require(False,'shadowed module binding')
        if isinstance(node,(ast.Global,ast.Nonlocal)):
            require('cle_budget' not in node.names,'changed module binding')
        if isinstance(node,ast.arg) and node.arg=='cle_budget':
            require(False,'shadowed module argument')
        if isinstance(node,ast.Constant) and isinstance(node.value,str):
            require(node.value.split('.',1)[0]!='cle_budget','dynamic module reference')
        if isinstance(node,(ast.FunctionDef,ast.AsyncFunctionDef,ast.ClassDef)) and node.name=='cle_budget':
            require(False,'shadowed module name')



def _scan_off_import_boundary(filename, source_text):
    tree=ast.parse(source_text,filename=filename)
    parents={child:parent for parent in ast.walk(tree) for child in ast.iter_child_nodes(parent)}
    def enclosing_fn(node):
        names=[]
        inside_fn=False
        parent=parents.get(node)
        while parent is not None:
            if isinstance(parent,(ast.FunctionDef,ast.AsyncFunctionDef)):
                inside_fn=True
                names.append(parent.name)
            elif isinstance(parent,ast.ClassDef):
                names.append(parent.name)
            parent=parents.get(parent)
        return '.'.join(reversed(names)) if inside_fn else None
    if filename=='learning_evidence_adapter.py':
        return
    if filename=='cle_budget.py':
        forbidden=EXPERIMENTAL_CLE_MODULES-{'cle_budget'}
        aliases=set()
        for node in ast.walk(tree):
            if isinstance(node,ast.Import):
                for alias in node.names:
                    root=alias.name.split('.',1)[0]
                    if root not in forbidden:
                        continue
                    if root!='cle_active_profile' or enclosing_fn(node)!='check_operation':
                        raise AssertionError(f'{filename}: unexpected CLE import {alias.name}')
                    aliases.add(alias.asname or root)
            elif isinstance(node,ast.ImportFrom):
                root=(node.module or '').split('.',1)[0]
                if root in forbidden:
                    raise AssertionError(f'{filename}: unexpected CLE from-import {node.module}')
        for node in ast.walk(tree):
            if isinstance(node,ast.Attribute) and isinstance(node.value,ast.Name) and node.value.id in aliases:
                if enclosing_fn(node)!='check_operation' or node.attr!='require_active_harness':
                    raise AssertionError(f'{filename}: unexpected cle_active_profile access {node.attr}')
        return
    if filename in DETACHED_HOST_MODULES:
        lazy_only={'learning_core','learning_evidence_adapter'}
        if filename=='learning_host.py':
            lazy_only=EXPERIMENTAL_CLE_MODULES-{'cle_budget','learning_host'}
        for node in ast.walk(tree):
            if isinstance(node,ast.Import):
                names=[x.name.split('.',1)[0] for x in node.names]
            elif isinstance(node,ast.ImportFrom):
                names=[(node.module or '').split('.',1)[0]]
            else:
                continue
            if any(n in lazy_only for n in names):
                if enclosing_fn(node) is None:
                    raise AssertionError(f'{filename}: eager CLE/Core import {names}')
        return
    hook=INERT_PRODUCT_HOOKS.get(filename)
    allowed_mods=hook['modules'] if hook else set()
    aliases=set(allowed_mods)
    for node in ast.walk(tree):
        if isinstance(node,ast.Import):
            for alias in node.names:
                root=alias.name.split('.',1)[0]
                if root not in EXPERIMENTAL_CLE_MODULES:
                    continue
                if root not in allowed_mods:
                    raise AssertionError(f'{filename}: forbidden CLE import {alias.name}')
                fn=enclosing_fn(node)
                if fn is None and not hook['allow_eager']:
                    raise AssertionError(f'{filename}: eager CLE import {alias.name}')
                if fn is not None and fn not in hook.get('sites',hook.get('functions',())):
                    raise AssertionError(f'{filename}: CLE import {alias.name} in unapproved function {fn}')
                aliases.add(alias.asname or root)
        elif isinstance(node,ast.ImportFrom):
            root=(node.module or '').split('.',1)[0]
            if root not in EXPERIMENTAL_CLE_MODULES:
                continue
            if root not in allowed_mods or 'from_names' not in (hook or {}):
                raise AssertionError(f'{filename}: forbidden CLE from-import {node.module}')
            fn=enclosing_fn(node)
            if fn not in hook.get('sites',hook.get('functions',())):
                raise AssertionError(f'{filename}: CLE from-import in unapproved function {fn}')
            imported={x.name for x in node.names}
            if not imported<=hook['from_names']:
                raise AssertionError(f'{filename}: forbidden CLE symbol import {sorted(imported)}')
        elif isinstance(node,ast.Call):
            if isinstance(node.func,ast.Name) and node.func.id=='__import__' and node.args:
                arg=node.args[0]
                if isinstance(arg,ast.Constant) and isinstance(arg.value,str) and arg.value.split('.',1)[0] in EXPERIMENTAL_CLE_MODULES:
                    raise AssertionError(f'{filename}: dynamic __import__ of {arg.value}')
            elif isinstance(node.func,ast.Attribute) and node.func.attr=='import_module' and node.args:
                arg=node.args[0]
                if isinstance(arg,ast.Constant) and isinstance(arg.value,str) and arg.value.split('.',1)[0] in EXPERIMENTAL_CLE_MODULES:
                    raise AssertionError(f'{filename}: dynamic import_module of {arg.value}')
    if hook:
        for node in ast.walk(tree):
            if isinstance(node,ast.Attribute) and isinstance(node.value,ast.Name) and node.value.id in aliases:
                fn=enclosing_fn(node)
                if 'sites' in hook:
                    allowed_attrs=hook['sites'].get(fn,set())
                else:
                    allowed_attrs=hook['attrs'] if fn in hook['functions'] else set()
                if node.attr not in allowed_attrs:
                    raise AssertionError(f'{filename}: unapproved CLE access {node.value.id}.{node.attr} in {fn}')
    if filename in EXACT_OFF_SITES:
        _exact_off_sites(filename,tree,parents,enclosing_fn)

def git_blob(path):
    raw=Path(path).read_bytes().replace(b'\r\n',b'\n')
    return hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()

class LearningOffBoundaryTests(unittest.TestCase):
    def test_product_runtime_off_no_reader_store_budget_or_core_effects(self):
        import autonomous_engine as ae
        import learning_host as host
        import cle_budget
        import app
        import http_routes
        with tempfile.TemporaryDirectory() as td,isolated_storage(td),ExitStack() as stack:
            forbidden=[]
            for obj,names in ((LearningStore,('__init__',)),(ExperienceReader,('__init__',)),
                              (LearningEngine,('__init__','ingest','detect','extract','validate','retrieve','admit_authorized_observation','retrieve_authorized','reverify_for_consumption')),
                              (budget,('initialize','reserve'))):
                for name in names:
                    forbidden.append(stack.enter_context(patch.object(obj,name,side_effect=AssertionError('OFF touched Learning'))))
            self.assertEqual(host.status()['mode'],'OFF')
            handler=object.__new__(app.Handler)
            route=http_routes.parse('GET','/api/learning/status')
            self.assertTrue(route.private)
            handler.headers={'X-Studio-Token':app.TOKEN}
            handler.validated_route=lambda:route
            handler.guard=lambda:None
            result=[];handler.respond=lambda code,body,*args:result.append((code,body))
            handler.do_GET()
            self.assertEqual(result[0][0],200);self.assertEqual(result[0][1]['mode'],'OFF')
            self.assertFalse((Path(td)/'learning').exists())
            self.assertFalse((Path(td)/'studio.sqlite').exists())
            with patch.object(ae.tools,'invoke',side_effect=AssertionError('inference forbidden')) as inference:
                m=ae.create('synthetic OFF demo',mode='demo');ae.claim(m['id']);ae.run_loop(m['id'])
                inference.assert_not_called()
            self.assertIn(ae.get(m['id'])['status'],('completed','completed_unreviewed'))
            self.assertFalse((Path(td)/'learning').exists())
            with closing(sqlite3.connect(Path(td)/'studio.sqlite')) as db:
                self.assertFalse(cle_budget.installed(db))
                self.assertGreater(db.execute('SELECT COUNT(*) FROM agent_events').fetchone()[0],0)
            for mock in forbidden:mock.assert_not_called()

    def test_off_status_does_not_open_preexisting_learning_data(self):
        import learning_host as host
        with tempfile.TemporaryDirectory() as td,isolated_storage(td):
            p=Path(td)/'learning';p.mkdir();db=p/'observe.sqlite';db.write_bytes(b'opaque existing bytes')
            with patch.object(host,'_runtime',side_effect=AssertionError('OFF opened storage')):
                self.assertEqual(host.status()['mode'],'OFF')
            self.assertEqual(db.read_bytes(),b'opaque existing bytes')
    def test_learning_engine_defaults_to_off(self):
        self.assertIs(inspect.signature(LearningEngine).parameters['mode'].default,Mode.OFF)
    def test_shared_experience_contract_files_match_v0124_baseline(self):
        for relative,expected in CONTRACT_BLOBS.items():
            with self.subTest(path=relative):self.assertEqual(git_blob(ROOT/relative),expected)
    def test_core_source_matches_the_exact_approved_blobs(self):
        for relative,expected in CORE_BLOBS.items():
            with self.subTest(path=relative):
                self.assertEqual(git_blob(ROOT/'learning_core'/relative),expected)

    def test_detached_learning_imports_are_limited_to_explicit_host_functions(self):
        # Reconciles Worker I's detached-only AST check with the approved host
        # imports. No arbitrary modules, top-level Core imports or activation.
        allowed={'learning_host.py','learning_authority_port.py','learning_admission_port.py','cle_admission_registry.py','cle_shadow_profile.py','cle_active_manifest.py','cle_active_profile.py','cle_exact_host.py'}
        for path in ROOT.glob('*.py'):
            if path.name=='learning_evidence_adapter.py':continue
            tree=ast.parse(path.read_text(encoding='utf-8'),filename=str(path))
            parents={child:parent for parent in ast.walk(tree) for child in ast.iter_child_nodes(parent)}
            for node in ast.walk(tree):
                if isinstance(node,ast.Import):names=[x.name for x in node.names]
                elif isinstance(node,ast.ImportFrom):names=[node.module or '']
                else:continue
                if not any(n.split('.',1)[0] in {'learning_core','learning_evidence_adapter'} for n in names):continue
                self.assertIn(path.name,allowed)
                parent=parents.get(node);inside=False
                while parent is not None:
                    if isinstance(parent,(ast.FunctionDef,ast.AsyncFunctionDef)):inside=True;break
                    parent=parents.get(parent)
                self.assertTrue(inside,f'{path.name}: eager Core import')

    def test_OFF_R01_http_boundary(self):
        import app
        import export_guard
        import learning_host
        expected_off={'mode':'OFF','running':False,'shadow':'BLOCKED','active':'UNAVAILABLE','last_operation':None,'last_result':None}
        with learning_host._STATUS_LOCK:
            previous_status=learning_host.status()
            def restore_status():
                with learning_host._STATUS_LOCK:
                    learning_host._STATUS.clear()
                    learning_host._STATUS.update(previous_status)
            self.addCleanup(restore_status)
            learning_host._STATUS.clear()
            learning_host._STATUS.update(expected_off)
        marker='synthetic-off-r01-secret'
        export_guard.register_secret(marker)
        self.addCleanup(export_guard._SESSION_SECRETS.discard,marker)
        with tempfile.TemporaryDirectory() as td,isolated_storage(td),app.LocalServer(('127.0.0.1',0),app.Handler) as server:
            port=server.server_address[1]
            with patch.object(app,'PORT',port):
                thread=threading.Thread(target=server.serve_forever,daemon=True)
                thread.start()
                try:
                    def req(method,target,headers=None):
                        conn=http.client.HTTPConnection('127.0.0.1',port,timeout=5)
                        try:
                            conn.request(method,target,headers=headers or {})
                            resp=conn.getresponse()
                            return resp.status,resp.headers,resp.read()
                        finally:
                            conn.close()
                    # Negative controls: missing token, wrong token, noncanonical target, query, wrong method, cross-origin
                    for method,target,headers,expected in (
                        ('GET','/api/learning/status',{},403),
                        ('GET','/api/learning/status',{'X-Studio-Token':'invalid-token'},403),
                        ('GET','//api/learning/status',{'X-Studio-Token':app.TOKEN},400),
                        ('GET','/api/learning/status?extra=1',{'X-Studio-Token':app.TOKEN},400),
                        ('POST','/api/learning/status',{'X-Studio-Token':app.TOKEN,'Content-Length':'2','Content-Type':'application/json'},400),
                        ('GET','/api/learning/status',{'X-Studio-Token':app.TOKEN,'Origin':'http://evil.example'},400),
                        ('GET','/api/learning/status',{'X-Studio-Token':app.TOKEN,'Sec-Fetch-Site':'cross-site'},400),
                    ):
                        status,_,body=req(method,target,headers)
                        self.assertEqual(status,expected,(method,target,headers,body))
                    # Positive control: real auth + route + Handler.respond + export_guard
                    status,hdrs,body=req('GET','/api/learning/status',{'X-Studio-Token':app.TOKEN})
                    self.assertEqual(status,200)
                    self.assertEqual(hdrs.get('Cache-Control'),'no-store')
                    self.assertEqual(hdrs.get('X-Content-Type-Options'),'nosniff')
                    self.assertEqual(json.loads(body),expected_off)
                    self.assertFalse((Path(td)/'learning').exists())
                    self.assertFalse((Path(td)/'studio.sqlite').exists())
                    # Legitimate prior metadata remains visible through the real status() path.
                    historical={**expected_off,'last_operation':'synthetic-prior-operation',
                                'last_result':{'operation':'synthetic-prior-operation','purpose':'observe','state':'UNCERTAIN'}}
                    learning_host._status(last_operation=historical['last_operation'],last_result=historical['last_result'])
                    status,_,body=req('GET','/api/learning/status',{'X-Studio-Token':app.TOKEN})
                    self.assertEqual(status,200)
                    self.assertEqual(json.loads(body),historical)
                    # Negative control: known synthetic secret blocked by real Handler.respond + export_guard
                    with patch('learning_host.status',return_value={'mode':'OFF','running':False,'shadow':'BLOCKED','active':'UNAVAILABLE','last_operation':None,'last_result':marker}):
                        status,_,body=req('GET','/api/learning/status',{'X-Studio-Token':app.TOKEN})
                    self.assertEqual(status,403)
                    self.assertNotIn(marker.encode('utf-8'),body)
                    self.assertEqual(json.loads(body),{'error':'Export blocat: credentiale cunoscute sau verificare indisponibila'})
                finally:
                    server.shutdown();thread.join(timeout=5)

    def test_OFF_R02_import_boundary(self):
        for path in ROOT.glob('*.py'):
            with self.subTest(path=path.name):
                _scan_off_import_boundary(path.name,path.read_text(encoding='utf-8'))
        # Negative controls: synthetic boundary violations must be caught
        violations=[
            ('engine.py','import learning_admission_port\n'),
            ('engine.py','import learning_authority_port\n'),
            ('engine.py','import cle_shadow_profile\n'),
            ('engine.py','import cle_active_profile\n'),
            ('engine.py','import cle_active_manifest\n'),
            ('engine.py','import cle_exact_host\n'),
            ('engine.py','import cle_admission_registry\n'),
            ('engine.py','import learning_host\n'),
            ('engine.py','from learning_core import LearningEngine\n'),
            ('engine.py','import importlib\ndef f(): importlib.import_module("cle_active_profile")\n'),
            ('app.py','class Handler:\n def do_GET(self):\n  import learning_host\n  return learning_host.observe()\n'),
            ('app.py','class Handler:\n def do_GET(self):\n  import learning_host\n  return learning_host.shadow()\n'),
            ('app.py','def helper():\n import learning_host\n return learning_host.status()\n'),
            ('autonomous_engine.py','def finish_action():\n def op():\n  import cle_budget\n  cle_budget.activate()\n'),
            ('security_control.py','import cle_budget\nclass SecurityControl:\n def reserve(self,db):\n  cle_budget.operation(db)\n'),
            ('security_state.py','def snapshot(db):\n from cle_budget import activate\n'),
            ('learning_host.py','import learning_core\n'),
            ('learning_host.py','import cle_active_profile\n'),
            ('cle_budget.py','import cle_active_profile\n'),
            ('cle_budget.py','def check_operation():\n import cle_active_profile\n cle_active_profile.initialize()\n'),
        ]
        for filename,source in violations:
            with self.subTest(violation=(filename,source.strip())):
                with self.assertRaises(AssertionError):
                    _scan_off_import_boundary(filename,source)

    def test_OFF_R02_exact_existing_hook_reconciliation(self):
        # Mutate only in-memory AST input, never a product file or runtime.
        sc=(ROOT/'security_control.py').read_text(encoding='utf-8')
        en=(ROOT/'engine.py').read_text(encoding='utf-8')
        reserve='cle_budget.reserve_execution(db,ident,request,self._now())'
        dispatch='cle_budget.check_execution(db,lease.execution_id,request,self._now())'
        guard="if cle_budget.installed(db):raise SecurityDenied('classic_revision_cle_hold')"
        catalog='if set(tables)&set(cle_budget.TABLES):'
        deadline='db.execute("UPDATE cle_charge SET deadline=min(deadline,?) WHERE id=?",(deadline,execution_id))'
        cases=[
            ('security_control.py','wrong method',reserve,reserve.replace('reserve_execution','activate')),
            ('security_control.py','swapped pair',reserve,reserve.replace('reserve_execution','check_execution')),
            ('security_control.py','duplicate same approved call',reserve,reserve+'\n        '+reserve),
            ('security_control.py','missing approved call',reserve,'pass'),
            ('security_control.py','wrong arguments',dispatch,dispatch.replace('lease.execution_id','lease.mission_id')),
            ('security_control.py','extra keyword',reserve,reserve[:-1]+',now=0)'),
            ('security_control.py','wrong revoke argument','cle_budget.revoke(db,mission_id)','cle_budget.revoke(db)'),
            ('security_control.py','wrong transaction',"with LAUNCH_GATE,self._tx(_software_op='revoke_mission') as db:",
             'with self._tx() as db:'),
            ('security_control.py','wrong catalogue attribute',catalog,catalog.replace('TABLES','SCHEMA')),
            ('security_control.py','extra catalogue access',catalog,'unused=cle_budget.TABLES\n        '+catalog),
            ('security_control.py','catalogue wrong site',reserve,'unused=cle_budget.TABLES\n        '+reserve),
            ('security_control.py','catalogue weakened guard',catalog,'if True or set(tables)&set(cle_budget.TABLES):'),
            ('security_control.py','deadline changed',deadline,deadline.replace('min(deadline,?)','?')),
            ('security_control.py','installed wrong argument','if cle_budget.installed(db):','if cle_budget.installed(other):'),
            ('security_control.py','unapproved bare reference',reserve,'alias=cle_budget\n        '+reserve),
            ('security_control.py','import alias','import cle_budget','import cle_budget as cb'),
            ('security_control.py','duplicate import','import cle_budget','import cle_budget\nimport cle_budget'),
            ('engine.py','eager import','import cle_budget','import cle_budget', 'prefix'),
            ('engine.py','misplaced lazy import','import cle_budget','pass\n    import cle_budget', 'append'),
            ('engine.py','direct from import','import cle_budget','from cle_budget import installed'),
            ('engine.py','dynamic direct import','import cle_budget','cle_budget=__import__("cle_budget")'),
            ('engine.py','dynamic importlib alias','import cle_budget','from importlib import import_module as load_module\n    cle_budget=load_module("cle_budget")'),
            ('engine.py','import alias','import cle_budget','import cle_budget as cb'),
            ('engine.py','altered hold',guard,guard.replace('classic_revision_cle_hold','other')),
            ('engine.py','altered return',guard,'if cle_budget.installed(db):return None'),
            ('engine.py','altered operation',guard,'if cle_budget.installed(db):other_operation(db)'),
            ('engine.py','wrong arguments',guard,guard.replace('installed(db)','installed(other)')),
            ('engine.py','activation',guard,guard+'\n    cle_budget.activate(db)'),
            ('engine.py','extra approved guard',guard,guard+'\n    '+guard),
            ('engine.py','negated guard',guard,guard.replace('if cle_budget','if not cle_budget')),
            ('engine.py','wrong placement',guard,'if False:\n        '+guard),
            ('engine.py','intervening operation',guard,'other_operation(db)\n    '+guard),
            ('engine.py','alias bare value',guard,'alias=cle_budget\n    '+guard),
            ('engine.py','dynamic getattr',guard,'if getattr(cle_budget,"installed")(db):raise SecurityDenied("classic_revision_cle_hold")'),
            ('engine.py','missing guard',guard,'pass'),
            ('engine.py','second guard conditional return',guard,'if cle_budget.installed(db):return None','last'),
            ('engine.py','second guard wrong database',guard,guard.replace('installed(db)','installed(other)'),'last'),
            ('engine.py','second guard duplicated',guard,guard+'\n            '+guard,'last'),
            ('engine.py','second import alias','import cle_budget','import cle_budget as cb','last'),
            ('engine.py','second guard wrong hold',guard,guard.replace('classic_revision_cle_hold','other'),'last'),
            ('engine.py','second guard intervening operation',guard,'other_operation(db)\n            '+guard,'last'),
            ('engine.py','second guard wrong with context',"with conn() as db:\n            db.execute('BEGIN IMMEDIATE')\n            ledger=SecurityControl.in_transaction(db)\n            import cle_budget",
             "with other_conn() as db:\n            db.execute('BEGIN IMMEDIATE')\n            ledger=SecurityControl.in_transaction(db)\n            import cle_budget"),
            ('security_control.py','wrong SC lazy import',reserve,'import cle_budget\n        '+reserve),
            ('security_control.py','rebound module name',reserve,'cle_budget=other\n        '+reserve),
            ('engine.py','alias through other import','import cle_budget','import other as cle_budget\n    import cle_budget'),
        ]
        for filename,label,old,new,*special in cases:
            source=sc if filename=='security_control.py' else en
            with self.subTest(filename=filename,case=label):
                self.assertIn(old,source)
                if special==['prefix']:
                    changed='import cle_budget\n'+source
                elif special==['append']:
                    changed=source+'\ndef unrelated():\n    import cle_budget\n'
                elif special==['last']:
                    head,_,tail=source.rpartition(old)
                    changed=head+new+tail
                else:
                    changed=source.replace(old,new,1)
                self.assertNotEqual(changed,source)
                # A SyntaxError is not a security rejection.
                ast.parse(changed)
                with self.assertRaises(AssertionError):
                    _scan_off_import_boundary(filename,changed)

    def test_OFF_R03_restricted_and_off(self):
        script=textwrap.dedent("""
            import hashlib, json, sys, time
            from contextlib import ExitStack, closing
            from pathlib import Path
            from unittest.mock import patch
            import autonomous_engine as ae
            import cle_budget
            import engine as classic
            import engineering_execution as ex
            import execution_authority as authority
            import learning_host as host
            import restricted_policy
            import security_state
            import storage_paths
            from experience_errors import ExecutionError
            from experience_journal import ExperienceReader
            from learning_core import LearningEngine, LearningStore, budget as core_budget
            from security_control import POLICY, SecurityControl, SecurityDenied

            assert restricted_policy.RESTRICTED_SESSION is True
            assert authority.RESTRICTED_SESSION is True
            assert authority.native_simulation_denied() is True
            assert host.status()['mode'] == 'OFF'

            root = storage_paths.workspace_data()
            with ExitStack() as stack:
                traps = []
                for obj, names in (
                    (LearningStore, ('__init__',)),
                    (ExperienceReader, ('__init__',)),
                    (LearningEngine, ('__init__', 'ingest', 'detect', 'extract', 'validate', 'retrieve', 'admit_authorized_observation', 'retrieve_authorized', 'reverify_for_consumption')),
                    (core_budget, ('initialize', 'reserve')),
                    (cle_budget, ('activate', 'operation', 'reserve')),
                    (ae.tools, ('invoke',)),
                ):
                    for name in names:
                        traps.append(stack.enter_context(patch.object(obj, name, side_effect=AssertionError(f'unexpected call: {obj}.{name}'))))

                def wait_classic(mid, states):
                    for _ in range(300):
                        m = classic.get(mid)
                        if m['status'] in states and mid not in classic.ACTIVE:
                            return m
                        time.sleep(0.02)
                    raise AssertionError('classic mission timeout')

                # Classic path: positive demo + negative simulate denial
                m = classic.create('Restricted OFF classic', 'demo', [])
                m = wait_classic(m['id'], {'approval', 'failed'})
                assert m['status'] == 'approval', m
                classic.start(m['id'])
                m = wait_classic(m['id'], {'done', 'failed'})
                assert m['status'] == 'done', m
                assert len([t for t in m['tasks'] if t['status'] == 'done']) == 4

                for fn in (
                    lambda: authority.request({'id': m['id'], 'deadline': time.time() + 300}, 'simulate', {'model': 'mesh_rectangle', 'parameters': {}}),
                    lambda: ex.run({'model': 'mesh_rectangle', 'parameters': {}}, root),
                ):
                    try:
                        fn()
                    except SecurityDenied:
                        pass
                    else:
                        raise AssertionError('Restricted allowed simulation on classic path')

                # Autonomous path: positive demo + negative simulate denial
                am = ae.create('Restricted OFF autonomous', mode='demo')
                ae.claim(am['id'])
                ae.run_loop(am['id'])
                assert ae.get(am['id'])['status'] in ('completed', 'completed_unreviewed')

                try:
                    ae.create('Restricted autonomous sim denied', engineering=True)
                except ValueError:
                    pass
                else:
                    raise AssertionError('Restricted allowed engineering autonomous creation')

                try:
                    ae.validate({**ae.get(am['id']), 'engineering_models': ['rc_charge']}, {'kind': 'simulate', 'reason': 'denied', 'args': {'model': 'rc_charge', 'parameters': {}}, 'evidence': []})
                except ExecutionError:
                    pass
                else:
                    raise AssertionError('Restricted allowed autonomous simulate validation')

                for t in traps:
                    t.assert_not_called()

            assert not (root / 'learning').exists()
            assert host.status()['mode'] == 'OFF'
            studio = root / 'studio.sqlite'
            assert studio.is_file()
            with closing(security_state.connect(studio, must_exist=True)) as db:
                assert cle_budget.installed(db) is False
                assert db.execute("SELECT name FROM sqlite_master WHERE type='table' AND name LIKE 'cle_%'").fetchall() == []
                assert db.execute('SELECT policy, stopped FROM control WHERE singleton=1').fetchone() == (POLICY.identity, 0)
                assert db.execute('SELECT * FROM execution_activity').fetchone() is None
                for mid in (m['id'], am['id']):
                    row = db.execute('SELECT policy, revoked FROM grants WHERE mission=?', (mid,)).fetchone()
                    assert row == (POLICY.identity, 0), (mid, row)
                assert db.execute("SELECT COUNT(*) FROM executions WHERE mission=? AND action='calculate' AND state='succeeded' AND cleanup=1", (m['id'],)).fetchone()[0] == 4
                assert db.execute("SELECT COUNT(*) FROM executions WHERE mission=? AND state='succeeded' AND cleanup=1", (am['id'],)).fetchone()[0] >= 2
                assert db.execute("SELECT COUNT(*) FROM executions WHERE action='simulate'").fetchone()[0] == 0
                # Independent baseline (c62dafaa) authority snapshot computation
                h = hashlib.sha256()
                for table in ('control', 'grants', 'executions', 'execution_activity'):
                    schema = db.execute("SELECT sql FROM sqlite_master WHERE name=?", (table,)).fetchone()
                    h.update(json.dumps(tuple(schema), ensure_ascii=True).encode() + b'\\n')
                    for row in db.execute('SELECT * FROM ' + table + ' ORDER BY 1'):
                        h.update(json.dumps(tuple(row), ensure_ascii=True, allow_nan=False, separators=(',', ':')).encode() + b'\\n')
                baseline_digest = h.hexdigest()
                assert security_state.snapshot(db) == baseline_digest
                anchor = json.loads(security_state.anchor_path(studio).read_text(encoding='ascii'))
                assert anchor == {'schema': 1, 'sha256': baseline_digest}
        """)
        with tempfile.TemporaryDirectory(prefix='nazera-off-r03-') as td:
            root=Path(td).resolve()
            env={k:v for k,v in os.environ.items() if k.upper() not in {
                'GEMINI_API_KEY','GOOGLE_API_KEY','GROQ_API_KEY','NVIDIA_API_KEY',
                'NVIDIA_NIM_API_KEY','OPENROUTER_API_KEY','COHERE_API_KEY',
                'CLOUDFLARE_API_TOKEN','OPENAI_API_KEY','ANTHROPIC_API_KEY','HF_TOKEN','GITHUB_TOKEN'}}
            env.update(RSA_DATA=str(root/'data'),LOCALAPPDATA=str(root/'localappdata'),
                       GEMINI_API_KEY='',PYTHONUTF8='1',PYTHONIOENCODING='utf-8',
                       PYTHONNOUSERSITE='1',NAZERA_SESSION_POLICY='restricted',
                       PYTHONPATH=os.pathsep.join((str(ROOT),str(ROOT/'tests'))))
            result=subprocess.run([sys.executable,'-B','-X','utf8','-c',script],
                                  cwd=ROOT,env=env,capture_output=True,text=True,timeout=60)
            self.assertEqual(result.returncode,0,result.stdout+'\n'+result.stderr)

if __name__=='__main__':unittest.main()
