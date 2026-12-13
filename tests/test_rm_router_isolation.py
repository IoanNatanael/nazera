"""M-035 I3-T23..24: static/pure boundaries and exact accepted R2 pins."""
import ast
import hashlib
from pathlib import Path
import unittest
from resource_management import router as rt
from test_rm_router import candidate,request,D

ROOT=Path(__file__).resolve().parents[1]
# Pins are the byte-identical M-032 postimages; T15 inventory update is the sole exception.
PINS={
'docs/telemetry-policy.json':'dd37174b751ab54df1a905d12a6db5ae36f5674f',
'docs/rm-i1-foundation.md':'11fd375297a51dd6f23542d37a7c9d3f4e38148e',
'docs/rm-i2-quotas-capacity.md':'30a02adfc49b1a865fed17f5cbbcd5aca7c0133e',
'resource_management/competency.py':'9499f2bdd2ca538ec3e30d41c43a7f3d52c03821',
'resource_management/telemetry.py':'3c0f95d66700feadb043a5da13487c964421db40',
'resource_management/__init__.py':'f7b46d57105faaaaba608a917d3e546f995856d9',
'resource_management/catalog.py':'9e1be9bd567b3422bf09a050058fd33e6613dffe',
'resource_management/capacity.py':'35617d21fdfe632c1897f95ce49f680a9624c2f8',
'resource_management/contracts.py':'c576ce9fdbe9eaa3b56d6e31c9e26431adfb3a85',
'tests/test_rm_cost.py':'599fa5795b94c6b0e109c168c3ee341f90ec39ee',
'tests/test_rm_capacity.py':'2a6a9a62edbd6b586a3b61c911061813408d2974',
'tests/test_rm_telemetry.py':'1622477f91bc488c55cf28aa97abbbf4ab376cee',
}

def blob(data): return hashlib.sha1(b'blob '+str(len(data)).encode()+b'\0'+data).hexdigest()


class IsolationTests(unittest.TestCase):
    def test_I3_T23_pure_interfaces_and_alternatives(self):
        tree=ast.parse((ROOT/'resource_management/router.py').read_text(encoding='utf-8'))
        for n in ast.walk(tree):
            if isinstance(n,ast.Import): self.assertTrue(all(a.name in {'json'} for a in n.names))
            if isinstance(n,ast.ImportFrom):
                if n.level: self.assertIn(n.module,(None,'catalog'))
                else: self.assertIn(n.module,('dataclasses','datetime','enum'))
            if isinstance(n,ast.Call):
                if isinstance(n.func,ast.Name): self.assertNotIn(n.func.id,{'open','exec','eval','__import__','getenv','input'})
                if isinstance(n.func,ast.Attribute): self.assertNotIn(n.func.attr,{'now','utcnow','time','execute','reserve','dispatch','authorize','grant','retry','fallback_execute'})
        for name in ('execute','dispatch','reserve','authorize','grant','retry','fallback_execute'):
            self.assertFalse(hasattr(rt,name))
        a,b=candidate(),candidate(name='model-B'); req=request(a,b); before=rt.fingerprint(req)
        result=rt.plan(req); self.assertIs(result.decision_status,D.SELECTED); self.assertEqual(len(result.ranked_candidates),2)
        self.assertTrue(result.informational_only); self.assertEqual(before,rt.fingerprint(req)); self.assertEqual(result,rt.plan(req))

    def test_I3_T24_exact_conservation(self):
        for path,sha in PINS.items(): self.assertEqual(blob((ROOT/path).read_bytes()),sha,path)
        # Only I1-T01 import-shape compatibility changed for the cumulative suite.
        # The previous M-087 file blob was 8d93edfd1dd7be2939d72664fe68f8b46f3cba95;
        # the reviewed cumulative test file is pinned to f772febf989435e4c2e1e28798dd358e8dffc1a0.
        path=ROOT/'tests/test_rm_i1_foundation.py'
        self.assertEqual(blob(path.read_bytes()),'f772febf989435e4c2e1e28798dd358e8dffc1a0')
        # Exercise only the authorized T15 conservation check, not prior qualification suites.
        from test_rm_i1_foundation import RMFoundationTests
        RMFoundationTests('test_I1_T15_package_boundary_and_baseline_pins').test_I1_T15_package_boundary_and_baseline_pins()
        self.assertEqual({p.name for p in (ROOT/'resource_management').glob('*.py')},{'__init__.py','contracts.py','catalog.py','competency.py','capacity.py','telemetry.py','router.py'})
