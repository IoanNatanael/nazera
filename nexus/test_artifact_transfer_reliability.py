import hashlib
from pathlib import Path
import tempfile
import unittest
import zipfile

from nexus_orchestrator import (OrchestratorStore, missing_promised_zips,
                                promised_zip_names, required_artifacts_preflight)
from recover_artifact import recover


class ArtifactTransferReliabilityTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.store = OrchestratorStore(self.root / 'data')
        self.addCleanup(self.store.close)
        self.zip_path = self.root / 'sample.zip'
        with zipfile.ZipFile(self.zip_path, 'w') as archive:
            archive.writestr('hello.txt', 'harmless')
        self.raw = self.zip_path.read_bytes()
        self.sha = hashlib.sha256(self.raw).hexdigest()

    def test_formulations_markdown_and_multiple_files(self):
        text = ('Descarcă first.zip\n[Download second.zip](sandbox:/mnt/data/second.zip)\n'
                'descarca third.zip\nDownload `fourth.zip`\n'
                'Descarcă arhiva: fifth.zip\n'
                'Fișierul sixth.zip este disponibil pentru descărcare\n'
                '[Arhivă](sandbox:/mnt/data/seventh.zip)')
        self.assertEqual(promised_zip_names(text),
                         ['first.zip', 'second.zip', 'third.zip', 'fourth.zip',
                          'fifth.zip', 'sixth.zip', 'seventh.zip'])

    def test_missing_corrupt_and_incomplete_transfer(self):
        response = 'Descarcă sample.zip\nDownload other.zip'
        self.assertEqual(len(missing_promised_zips(self.store.artifacts, 'P', response)), 2)
        art = self.store.artifacts.save_artifact('P', 'sample.zip', self.raw, artifact_type='zip')
        self.assertEqual(len(missing_promised_zips(self.store.artifacts, 'P', response)), 1)
        Path(art['file_path']).write_bytes(b'corrupted')
        self.assertEqual(len(missing_promised_zips(self.store.artifacts, 'P', response)), 2)
        Path(art['file_path']).unlink()
        self.assertIn('lips', missing_promised_zips(self.store.artifacts, 'P', response)[0].lower())

    def test_recover_one_zip_and_preflight_recipient(self):
        response = f'Descarcă sample.zip\nSHA-256: {self.sha}'
        prompt = f'FAZA 1\n- Fisier: sample.zip\n- Dimensiune: {len(self.raw)} bytes\n- SHA-256: {self.sha}'
        self.store.add_missions([
            {'id': 'P', 'agent': 'WORKER_GPT_I', 'scope': 'LOCAL_AND_GIT', 'prompt': 'produce'},
            {'id': 'R', 'agent': 'OLLAMA_LOCAL', 'scope': 'LOCAL_AND_GIT', 'prompt': prompt},
        ], auto_approve=True)
        self.store.record_result('P', response)
        self.store.set_setting('codex_workspace', str(self.root / 'recipient'))
        ok, _, _ = required_artifacts_preflight(self.store.artifacts, self.store.get('R'))
        self.assertFalse(ok)
        (self.root / 'recipient').mkdir()
        art = recover(self.store, 'P', 'R', self.zip_path)
        self.assertTrue(self.store.artifacts.verify_artifact(art['artifact_id'])[0])
        self.assertEqual((self.root / 'recipient' / 'sample.zip').read_bytes(), self.raw)
        ok, _, _ = required_artifacts_preflight(self.store.artifacts, self.store.get('R'))
        self.assertTrue(ok)
        self.assertEqual(self.store.get('P')['state'], 'RESULT_READY')

    def test_recovery_rejects_wrong_hash(self):
        self.store.add_missions([
            {'id': 'P', 'agent': 'WORKER_GPT_I', 'scope': 'LOCAL_AND_GIT', 'prompt': 'produce'},
            {'id': 'R', 'agent': 'OLLAMA_LOCAL', 'scope': 'LOCAL_AND_GIT', 'prompt': 'Fisier: sample.zip'},
        ], auto_approve=True)
        self.store.record_result('P', 'Descarcă sample.zip\nSHA-256: ' + '0' * 64)
        with self.assertRaisesRegex(ValueError, 'SHA-256'):
            recover(self.store, 'P', 'R', self.zip_path)

    def test_browser_claim_waits_for_required_artifact(self):
        prompt = 'FAZA 1\n- Fisier: sample.zip'
        self.store.add_missions([
            {'id': 'R', 'agent': 'WORKER_GPT_II', 'scope': 'LOCAL_AND_GIT', 'prompt': prompt},
        ], auto_approve=True)
        self.assertIsNone(self.store.next_for_agent('WORKER_GPT_II', claim=True))
        self.assertEqual(self.store.get('R')['state'], 'BLOCKED')
        self.assertIsNone(self.store.get('R')['attempt_id'])

    def test_declared_hash_must_match_verified_file(self):
        response = 'Descarcă sample.zip\nSHA-256: ' + '0' * 64
        self.store.artifacts.save_artifact('P', 'sample.zip', self.raw, artifact_type='zip')
        self.assertIn('SHA-256', missing_promised_zips(self.store.artifacts, 'P', response)[0])

    def test_same_name_different_bytes_never_overwrites_recipient(self):
        first = self.store.artifacts.save_artifact('P', 'sample.zip', self.raw, artifact_type='zip')
        other = self.store.artifacts.save_artifact('P', 'sample.zip', b'other zip bytes', artifact_type='zip')
        self.assertNotEqual(first['artifact_id'], other['artifact_id'])
        self.assertTrue(self.store.artifacts.verify_artifact(first['artifact_id'])[0])
        self.assertTrue(self.store.artifacts.verify_artifact(other['artifact_id'])[0])
        response = f'Descarcă sample.zip\nSHA-256: {self.sha}'
        self.assertEqual(missing_promised_zips(self.store.artifacts, 'P', response), [])
        mission = {'prompt': f'- Fisier: sample.zip\n- Dimensiune: {len(self.raw)} bytes\n- SHA-256: {self.sha}',
                   'depends_on': None}
        ok, _, selected = required_artifacts_preflight(self.store.artifacts, mission)
        self.assertTrue(ok)
        self.assertEqual(selected[0]['artifact_id'], first['artifact_id'])
        destination = self.root / 'recipient'
        self.store.artifacts.transfer_artifact(other['artifact_id'], destination, 'R')
        with self.assertRaisesRegex(ValueError, 'același nume'):
            self.store.artifacts.transfer_artifact(first['artifact_id'], destination, 'R')
        self.assertEqual((destination / 'sample.zip').read_bytes(), b'other zip bytes')


if __name__ == '__main__':
    unittest.main()
