"""Offline checks for CI and lock inventory. No native solver or Docker execution."""
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import ci_check
import lab_reproducibility as lr

class QualityInfrastructureTests(unittest.TestCase):
    def fixture(self):
        return {'format':1,'image_id':'sha256:'+'1'*64,'platform':'linux/amd64','python':'3.12.10',
                'packages':{name:'1.2.3' for name in lr.REQUIRED}}

    def test_inventory_and_lock_normalized(self):
        record=self.fixture()
        self.assertEqual(lr.requirements(record).splitlines(),[name+'==1.2.3' for name in sorted(lr.REQUIRED)])
        self.assertTrue(lr.compare(record,{**record,'image_id':'sha256:'+'2'*64}))

    def test_reject_injection_and_duplicate_inventory(self):
        rows=[[name,'1.2.3'] for name in lr.REQUIRED]
        for extra in (['numpy','2.0'],['evil --index-url','1.2'],['evil','1.0\n-r /tmp/evil'],['evil','https://invalid']):
            with self.subTest(extra=extra),self.assertRaises(ValueError):
                lr.packages(rows+[extra])

    def test_candidate_exact_match_not_same_digest(self):
        record=self.fixture()
        changed={**record,'packages':{**record['packages'],'numpy':'2.0'}}
        with self.assertRaises(ValueError):lr.compare(record,changed)
        with self.assertRaises(ValueError):lr.compare(record,{**record,'python':'3.12.11'})

    def test_capture_is_local_and_no_overwrite(self):
        with tempfile.TemporaryDirectory() as td,patch.object(lr,'LOCK',Path(td)/'lock.json'),patch.object(lr,'inventory',return_value=self.fixture()):
            lr.capture('unix:///var/run/docker.sock')
            self.assertEqual(lr.read_lock(),lr.validate(self.fixture()))
            with self.assertRaises(FileExistsError):lr.capture('unix:///var/run/docker.sock')

    def test_build_rejects_unpinned_base(self):
        with patch.object(lr,'docker') as docker:
            with self.assertRaises(ValueError):lr.build('unix:///var/run/docker.sock','python:3.12-slim')
            docker.assert_not_called()

    def test_no_remote_docker_context(self):
        with patch.object(lr,'call',return_value='"tcp://remote.example:2375"'):
            with self.assertRaises(RuntimeError):lr.local_host()

    def test_ci_temp_profile_and_no_inherited_model_keys(self):
        with tempfile.TemporaryDirectory() as td,patch.dict(os.environ,{'GROQ_API_KEY':'synthetic','GEMINI_API_KEY':'synthetic','OPENAI_API_KEY':'synthetic'}):
            env=ci_check.test_env(Path(td))
            self.assertEqual(env['RSA_DATA'],str(Path(td)/'data'))
            self.assertEqual(env['GEMINI_API_KEY'],'')
            self.assertNotIn('GROQ_API_KEY',env)
            self.assertNotIn('OPENAI_API_KEY',env)
