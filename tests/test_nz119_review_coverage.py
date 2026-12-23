"""Synthetic H08 checks. Run offline with an isolated RSA_DATA."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import test_artifact_provenance as provenance
from safe_artifacts import read_snapshot
from security_control import SecurityDenied


class Coverage(unittest.TestCase):
    def setUp(self):
        # Explicit H08-only byte-consistency fixture. No claim of H07 receipts.
        # Fresh actual H07 modules/stubs, then narrowly scoped snapshot adapter
        # for these legacy unit records only. O21 has no such patch.
        global ae, tools
        fixture=provenance.ProvenanceTests()
        self.addCleanup(fixture.doCleanups)
        fixture.setUp()
        ae,tools=fixture.ae,fixture.tools
        self.fixture=fixture
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.ids = ['a'*32]
        self.claim = 'synthetic claim'
        self.route = 'groq:openai/gpt-oss-20b'
        self.m = dict(id='b'*32, goal='private goal', director='local', local_model='qwen3:4b',
                      evidence=[], reviews=[], require_review=True, title='test', uncertain=[], used={}, mode='live', attempts={}, status='running')
        self.enterContext(patch.object(ae,'workspace',return_value=self.root))
        self.enterContext(patch.object(tools,'verified_record',side_effect=self.unit_snapshot))
        self.enterContext(patch.object(tools,'evidence_rows',side_effect=self.unit_rows))
        self.source = self.folder(self.ids[0], 'calculate')
        self.record()

    def unit_snapshot(self,m,item,role,root,**kw):
        if Path(root)!=self.root or m['id']!=self.m['id'] or role not in ('evidence','review'):
            raise SecurityDenied('unit fixture scope')
        key='evidence' if role=='evidence' else 'reviews'
        if sum(row is item or row==item for row in m[key])!=1:
            raise SecurityDenied('unit fixture identity')
        return {r['path']:read_snapshot(root,r['path'],tools.MAX_FILE,size=r['bytes'],digest=r['sha256'])
                for r in item['files']}

    def unit_rows(self,m,ids,root,**kw):
        # H08 validates graph closure itself in these unit tests. Do not waive H07
        # in production; the separate O21 suite uses actual evidence_rows/ledger.
        if len(ids)>6 or len(set(ids))!=len(ids):raise SecurityDenied('unit fixture bounds')
        by={x['id']:x for x in m['evidence']}
        return [(by[i],self.unit_snapshot(m,by[i],'evidence',root)) for i in ids]

    def folder(self, ident, kind):
        folder = self.root/'steps'/ident
        folder.mkdir(parents=True)
        return folder

    def write_action(self, folder, action):
        payload = dict(kind=action['kind'], args=action['args'], evidence=sorted(action['evidence']))
        action['fingerprint'] = ae.hashlib.sha256(ae.dump(payload).encode()).hexdigest()
        (folder/'action.json').write_bytes(ae.dump(ae.journal.action_summary(action)).encode())

    def calculation(self, folder, expr, refs):
        action = ae.validate(self.m, dict(kind='calculate', reason='synthetic',
                            args=dict(expression=expr, unit='private result'), evidence=refs))
        self.write_action(folder, action)
        result = tools._execute_impl(self.m, action, self.root, folder)
        return dict(id=folder.name, kind='calculate', route=None, evidence=refs,
                    files=result['files'], evidence_metadata=result['evidence_metadata'])

    def record(self, text=None, kind='calculate', expr='2+3'):
        self.item = self.calculation(self.source, expr, [])
        if text is not None or kind!='calculate':
            if text is not None:
                (self.source/'result.txt').write_bytes(text.encode())
            files = tools.manifest(self.root, self.source)
            digest = 'sha256:'+files[1]['sha256']
            meta = tools.integrity.build_evidence(kind, self.ids[0], [], [], [], digest)
            self.item.update(kind=kind, files=files, evidence_metadata=meta)
        self.m['evidence'] = [self.item]

    def review(self, verdict='pass'):
        ident = f"{len(self.m['reviews'])+1:032x}"
        folder = self.folder(ident, 'review')
        action = dict(kind='review', route=self.route, args=dict(claim=self.claim), evidence=self.ids[:])
        self.write_action(folder, action)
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

        def altered(*args, **kwargs):
            context, views = original(*args, **kwargs)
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
        # The donor mocked finalize with no receipt. Exercise the same terminal
        # oracle now on a distinct real H07 fixture, with no unit snapshot patch.
        real=provenance.ProvenanceTests()
        try:
            real.setUp()
            ident,_,_,_=real.perform()
            real.coverage_review([ident],verdict='revise')
            real.perform(real.action('finish',{'claim':'coverage claim'},[ident]))
            self.assertEqual(real.ae.get(real.mid)['status'],'completed_unreviewed')
        finally:real.doCleanups()

    def test_export(self):
        row = self.review()
        self.assertNotIn(row['coverage_binding'], json.dumps(ae._result_projection(self.m)))
        meta = ae.export_evidence(row)
        self.assertEqual(meta['access_class'], 'metadata_only')
        self.assertEqual(meta['epistemic_status'], 'uncertain')
        for value in ('private', self.claim, row['coverage_binding'], 'scientific'):
            self.assertNotIn(value, json.dumps(meta))

    def test_o17_missing_dependency(self):
        self.review()
        self.assertIsNotNone(self.match())
        self.item['evidence_metadata']['dependency_evidence_ids'] = ['c'*32]
        self.assertIsNone(self.match())

    def corrupt_action(self, transform):
        path = self.source/'action.json'
        path.write_bytes(transform(path.read_text()).encode())
        self.item['files'] = tools.manifest(self.root, self.source)
        self.review()
        self.assertIsNone(self.match())

    def test_o18_probative(self):
        self.review()
        self.assertIsNotNone(self.match())
        self.assertNotIn('fingerprint', self.prompt)
        for change in (dict(extra='hidden'), dict(args=dict(expression='5')),
                       dict(omitted_args=[]), dict(fingerprint='0'*64),
                       dict(route=self.route), dict(evidence=['c'*32]), dict(kind='isa')):
            with self.subTest(change=change):
                self.record()
                self.corrupt_action(lambda raw: ae.dump({**json.loads(raw), **change}))

    def test_o19_order_and_duplicate(self):
        second = 'c'*32
        self.m['evidence'].append(self.calculation(self.folder(second,'calculate'),'6+1',self.ids[:]))
        self.ids.append(second)
        row = self.review()
        self.assertIs(self.match(), row)
        self.ids.reverse()
        self.assertIsNone(self.match())
        self.ids.reverse()
        self.ids.append(second)
        self.assertIsNone(self.match())
        self.ids.pop()
        self.m['evidence'].append(dict(self.item))
        self.assertIsNone(self.match())

    def test_o20_old_binding(self):
        row = self.review()
        self.record(expr='3+4')
        self.assertIsNone(self.match())
        fresh = self.review()
        self.assertIs(self.match(), fresh)
        fresh['coverage_binding'] = row['coverage_binding']
        self.assertIsNone(self.match())

    def test_o22_duplicate_and_extra(self):
        self.corrupt_action(lambda raw: '{"kind": "calculate", '+raw[1:])
        self.record()
        text = (self.source/'result.txt').read_text()
        for bad in ('{"value": 5.0, '+text[1:], text+' extra',
                    text.replace('5.0','6.0'), text.replace('private result','other'),
                    text.replace('Numeric','Unsupported')):
            self.record(bad)
            self.review()
            self.assertIsNone(self.match())

    def test_cycle(self):
        self.review()
        self.item['evidence_metadata']['dependency_evidence_ids'] = self.ids[:]
        self.assertIsNone(self.match())

    def test_unknown_route(self):
        self.review()
        self.item.pop('route')
        self.assertIsNone(self.match())
        self.item['route'] = 'unknown:model'
        self.assertIsNone(self.match())

    def test_review_summary_extra(self):
        original = self.write_action

        def extended(folder, action):
            original(folder, action)
            path = folder/'action.json'
            path.write_bytes(ae.dump(dict(json.loads(path.read_bytes()), extra='hidden')).encode())

        with patch.object(self, 'write_action', extended):
            self.review()
        self.assertNotIn('hidden', self.prompt)
        self.assertIsNone(self.match())

    def test_family(self):
        self.m['director'] = self.route
        self.review()
        self.assertIsNone(self.match())

    def test_deep_missing(self):
        second = 'c'*32
        self.m['evidence'].append(self.calculation(self.folder(second,'calculate'),'6+1',self.ids[:]))
        self.ids[:] = [second]
        self.item['evidence_metadata']['dependency_evidence_ids'] = ['e'*32]
        self.review()
        self.assertIsNone(self.match())
