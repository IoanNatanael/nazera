import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import native_registry as nr

class NativeApprovalTests(unittest.TestCase):
    def test_explicit_approval_and_mutation(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d).resolve();exe=root/'solver.exe';exe.write_bytes(b'fixture')
            registry=root/'approved-executables.json'
            with patch.object(nr,'registry_path',return_value=registry):
                self.assertFalse(nr.approved('gmsh',exe,'mesh_rectangle'))
                registry.write_text(json.dumps({'schema':1,'executables':{'gmsh':{
                    'path':str(exe),'sha256':nr.digest_file(exe),'version':'fixture',
                    'templates':['mesh_rectangle'],'profile':'trusted-native','status':'approved','approved_at':'2020-01-01T00:00:00+00:00'}}}),encoding='utf-8')
                self.assertTrue(nr.approved('gmsh',exe,'mesh_rectangle'))
                self.assertFalse(nr.approved('gmsh',exe,'other'))
                exe.write_bytes(b'changed')
                self.assertFalse(nr.approved('gmsh',exe,'mesh_rectangle'))
                registry.write_text('{broken',encoding='utf-8')
                self.assertFalse(nr.approved('gmsh',exe,'mesh_rectangle'))

    def test_exact_native_command_contract(self):
        import engineering_runtime as rt
        self.assertTrue(rt.native_command_allowed('rc_charge','ngspice',['-b','rc.cir'],'ngspice-rc',None))
        for args in (['-b','rc.cir','--extra'],['-b','../rc.cir'],['-b','other.cir']):
            self.assertFalse(rt.native_command_allowed('rc_charge','ngspice',args,'ngspice-rc',None))
        self.assertFalse(rt.native_command_allowed('mesh_rectangle','ngspice',['-b','rc.cir'],'ngspice-rc',None))
