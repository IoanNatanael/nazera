"""Integration boundary checks: Core is packaged but not wired into product runtime."""
import ast
import hashlib
from pathlib import Path
import inspect
import unittest

from learning_core import LearningEngine, Mode


ROOT=Path(__file__).resolve().parents[1]
CONTRACT_BLOBS={
    'experience_journal.py':'43cc47b7922d65d7b5b3582b5ed3440cce0f7055',
    'experience_errors.py':'eabdba12f90d5823392188de59e35f8ae6a48da5',
    'evidence_integrity.py':'961c675c3d18b029feb94ac84179d6f6a8b6caf0',
    'docs/experience-evidence.md':'4804b8dffa92f6092f9c20b64cac563b09ee0885',
}


def git_blob(path):
    raw=Path(path).read_bytes().replace(b'\r\n',b'\n')
    return hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()


class LearningOffBoundaryTests(unittest.TestCase):
    def test_product_runtime_has_no_learning_core_imports(self):
        for path in ROOT.glob('*.py'):
            tree=ast.parse(path.read_text(encoding='utf-8'),filename=str(path))
            for node in ast.walk(tree):
                if isinstance(node,ast.Import):
                    names=[item.name for item in node.names]
                elif isinstance(node,ast.ImportFrom):
                    names=[node.module or '']
                else:
                    continue
                self.assertFalse(any(name=='learning_core' or name.startswith('learning_core.') for name in names),
                                 f'{path.name} imports Learning Core')

    def test_learning_engine_defaults_to_off(self):
        self.assertIs(inspect.signature(LearningEngine).parameters['mode'].default,Mode.OFF)

    def test_shared_experience_contract_files_match_v0124_baseline(self):
        for relative,expected in CONTRACT_BLOBS.items():
            with self.subTest(path=relative):
                self.assertEqual(git_blob(ROOT/relative),expected)


if __name__=='__main__':
    unittest.main()
