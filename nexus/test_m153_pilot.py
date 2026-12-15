"""Console-equivalent pilot on the exact NAZERA synthetic file, not live inference."""
import json
from pathlib import Path
import sys
import unittest

from nexus_opencode_host import execute_host
import test_m151_host as fixture

SOURCE = 'nexus/qualification/nx_e2/input/sample.py'
BLOB = '1ad07a75bbabad4c9ce8e4cdb143180541ea3cd2'
ORIGINAL = '"""Synthetic fixture. No external dependencies."""\n\n\ndef total(values):\n    return sum(values) + 1\n'
CHECK = "import runpy; total=runpy.run_path('"+SOURCE+"')['total']; assert total([])==0; assert total([1,2,3])==6; assert total([-5,2])==-3"


class PilotTests(unittest.TestCase):
    setUp=fixture.HostTests.setUp
    git=fixture.HostTests.git
    job=fixture.HostTests.job

    def test_exact_na_zera_sample_and_local_test(self):
        path=self.src/SOURCE
        path.parent.mkdir(parents=True)
        path.write_text(ORIGINAL)
        self.assertEqual(self.git(self.src,'hash-object',str(path)),BLOB)
        self.git(self.src,'add',SOURCE)
        self.git(self.src,'commit','-m','exact NAZERA sample fixture')
        head=self.git(self.src,'rev-parse','HEAD')
        self.git(self.src,'push',str(self.remote),'feature/example')
        # Substitute only the model edit and namespace launcher; keep actual
        # runtime protocol, Git and host-observed test subprocesses.
        text=self.worker.read_text()
        old="Path('value.py').write_text('value = 3\\n')"
        self.assertIn(old,text)
        text=text.replace(old,f"p=Path({SOURCE!r}); p.write_text(p.read_text().replace('sum(values) + 1','sum(values)'))")
        self.worker.write_text(text)
        job=self.job(201,source_commit=head,source_path=SOURCE,source_blob=BLOB,
                     tests=[[sys.executable,'-B','-c',CHECK]])
        result=execute_host(job,str(self.config_path),self.cancel)
        self.assertEqual(result.status,'SUCCESS',result)
        self.assertEqual(result.evidence['tests'],{'baseline':[1],'final':[0]})
        self.assertEqual(result.evidence['source']['requested_file']['blob'],BLOB)
        work=Path(result.evidence['workspace_path'])
        self.assertEqual((work/SOURCE).read_text(),ORIGINAL.replace('sum(values) + 1','sum(values)'))
        self.assertEqual(self.git(work,'rev-parse','HEAD'),head)
        self.assertEqual((self.src/SOURCE).read_text(),ORIGINAL)
        self.assertNotIn(self.branch,self.git(self.remote,'show-ref'))
        self.assertEqual(self.launch.call_count,1)
        self.assertEqual(self.opener.open.call_count,1)


if __name__=='__main__':
    unittest.main()
