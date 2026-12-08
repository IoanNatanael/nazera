"""OFF means no Learning effects at actual runtime boundaries, not no imports."""
import hashlib
import ast
import inspect
import json
from pathlib import Path
import sqlite3
import tempfile
import unittest
from contextlib import ExitStack,closing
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

if __name__=='__main__':unittest.main()
