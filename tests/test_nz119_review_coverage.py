"""Synthetic H08 checks. Run offline with an isolated RSA_DATA."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import autonomous_engine as ae
import autonomous_tools as tools


class Coverage(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch('export_guard.known_secrets', return_value=set()))
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.ids = ['a'*32]
        self.claim = 'synthetic claim'
        self.route = 'groq:synthetic'
        self.m = dict(id='b'*32, goal='private goal', director='local', local_model='qwen3:4b',
                      evidence=[], reviews=[], require_review=True, title='test', uncertain=[], used={})
        self.source = self.folder(self.ids[0], 'calculate')
        self.record()

    def folder(self, ident, kind):
        folder = self.root/'steps'/ident
        folder.mkdir(parents=True)
        (folder/'action.json').write_text(json.dumps(dict(kind=kind)))
        return folder

    def record(self, text='private result', kind='calculate'):
        (self.source/'result.txt').write_text(text, encoding='utf8')
        files = tools.manifest(self.root, self.source)
        digest = 'sha256:'+next(x['sha256'] for x in files if x['path'].endswith('/result.txt'))
        meta = tools.integrity.build_evidence(kind, self.ids[0], [], [], [], digest)
        self.item = dict(id=self.ids[0], kind=kind, files=files, evidence_metadata=meta)
        self.m['evidence'] = [self.item]

    def review(self, verdict='pass'):
        ident = f"{len(self.m['reviews'])+1:032x}"
        folder = self.folder(ident, 'review')
        action = dict(kind='review', route=self.route, args=dict(claim=self.claim), evidence=self.ids[:])
        response = json.dumps(dict(verdict=verdict, findings='private findings'))
        with patch.object(tools, 'invoke', return_value=(response, {})) as invoke:
            result = tools._execute_impl(self.m, action, self.root, folder)
            self.prompt = invoke.call_args.args[2]
        row = dict(result['review'], id=ident, files=result['files'],
                   evidence_metadata=result['evidence_metadata'])
        self.m['reviews'].append(row)
        return row

    def match(self):
        return ae.matching_review(self.m, self.claim, self.ids, self.root)

    def test_complete(self):
        row = self.review()
        self.assertIn('private result', self.prompt)
        self.assertIs(self.match(), row)

    def test_truncated(self):
        self.record('x'*2500+'omitted')
        self.review()
        self.assertNotIn('omitted', self.prompt)
        self.assertIsNone(self.match())

    def test_csv(self):
        (self.source/'data.csv').write_text('private csv')
        self.record()
        self.review()
        self.assertNotIn('private csv', self.prompt)
        self.assertIsNone(self.match())

    def test_identity(self):
        row = self.review()
        for key, value in [('id', 'e'*32), ('route', 'groq:other'), ('evidence', ['f'*32])]:
            with patch.dict(row, {key:value}):
                self.assertIsNone(self.match())

    def test_digest(self):
        self.review()
        self.record('changed result')
        self.assertIsNone(self.match())

    def test_fragment(self):
        original = tools.evidence_bundle

        def altered(*args):
            context, views = original(*args)
            return context.replace('private result', 'altered result'), views

        with patch.object(tools, 'evidence_bundle', altered):
            self.review()
        self.assertIsNone(self.match())

    def test_claim(self):
        self.review()['claim'] = self.claim = 'other claim'
        self.assertIsNone(self.match())

    def test_legacy(self):
        self.review().pop('coverage_binding')
        self.assertIsNone(self.match())

    def test_latest_revise(self):
        self.review()
        self.review('revise')
        self.assertIsNone(self.match())

    def test_latest_incomplete(self):
        self.review()
        self.review().pop('context_audit')
        self.assertIsNone(self.match())

    def test_transitive(self):
        parent = 'c'*32
        self.item['evidence'] = [parent]
        self.m['evidence'].append(dict(id=parent, route=self.route))
        self.review()
        self.assertIsNone(self.match())

    def test_no_response(self):
        row = self.review()
        (self.root/'steps'/row['id']/'result.txt').unlink()
        self.assertIsNone(self.match())

    def test_unknown_scope(self):
        self.record(kind='inspect')
        self.review()
        self.assertIsNone(self.match())

    def finish(self):
        self.review().pop('coverage_binding')
        action = dict(args=dict(claim=self.claim), evidence=self.ids)
        return ae.final_report(self.m, action, self.root, self.folder('d'*32, 'finish'))

    def test_required(self):
        with self.assertRaisesRegex(ValueError, 'Review invalid'):
            self.finish()

    def test_optional(self):
        self.m['require_review'] = False
        result = self.finish()
        self.assertIsNone(result['review'])
        ident = 'd'*32
        action = dict(kind='finish', fingerprint='fp', evidence=self.ids)
        self.m.update(inflight=dict(id=ident, phase='action', action=action, security_execution='mock'),
                      attempts={'fp':['running']})
        with (patch.object(ae, 'change', lambda mid, op: op(None, self.m)),
              patch.object(ae, '_security_finalize', return_value='succeeded'),
              patch.object(ae.journal, 'terminal', return_value={'usage':{}}),
              patch.object(ae, 'event'), patch('cle_budget.record_action')):
            ae.finish_action(self.m['id'], ident, result)
        self.assertEqual(self.m['status'], 'completed_unreviewed')

    def test_export(self):
        row = self.review()
        meta = ae.export_evidence(row)
        self.assertEqual(meta['access_class'], 'metadata_only')
        self.assertEqual(meta['epistemic_status'], 'uncertain')
        for value in ('private', self.claim, row['coverage_binding'], 'scientific'):
            self.assertNotIn(value, json.dumps(meta))
