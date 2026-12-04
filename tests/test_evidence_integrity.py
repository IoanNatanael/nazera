import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import autonomous_tools as tools
import evidence_integrity as evidence


def ident(n):
    return f'{n:032x}'


class EvidenceIntegrityTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.mission = {'goal':'Synthetic instrument verification','local_model':'qwen3:4b','evidence':[]}

    def execute(self, n, kind, args, dependencies=None, route=None):
        folder = self.root / ident(n)
        folder.mkdir()
        # Unit-level provenance fixture: no host mission or real effect.
        return tools._execute_impl(self.mission, {
            'kind':kind, 'args':args, 'route':route, 'evidence':dependencies or [],
        }, self.root, folder)

    def remember(self, n, kind, result, route=None):
        item = {'id':ident(n),'kind':kind,'route':route,'summary':result['summary'],'files':result['files'],
                'evidence_metadata':result['evidence_metadata']}
        self.mission['evidence'].append(item)
        return item

    def test_verbatim_reuse_is_an_observed_dependency(self):
        summary = 'Synthetic observations show a stable median across all five controlled samples.'
        with patch.object(tools,'invoke',side_effect=[(summary,{}),('A second synthetic response',{})]):
            first = self.execute(1,'delegate',{'task':'Summarize the samples'},route='groq:a')
            self.remember(1,'delegate',first,'groq:a')
            second = self.execute(2,'delegate',{'task':'Expand the summary. '+summary},route='nvidia:b')
        metadata = second['evidence_metadata']
        self.assertEqual(metadata['evidence_kind'],'ai_claim')
        self.assertEqual(metadata['epistemic_status'],'uncertain')
        self.assertEqual(metadata['provenance_status'],'incomplete')
        self.assertEqual(metadata['observed_reuse_evidence_ids'],[ident(1)])
        self.assertEqual(metadata['dependency_evidence_ids'],[ident(1)])
        self.assertEqual(evidence.evidence_dependencies(self.remember(2,'delegate',second)),[ident(1)])
        self.assertNotIn(summary,json.dumps(metadata))

    def test_review_records_the_excerpt_that_was_delivered(self):
        summary = 'Synthetic lab observations. ' + 'abc '*900
        reviewer = json.dumps({'verdict':'pass','findings':'The visible excerpt is consistent.'})
        with patch.object(tools,'invoke',side_effect=[(summary,{}),(reviewer,{})]) as invoke:
            first = self.execute(1,'delegate',{'task':'Generate fixture prose'},route='local')
            self.remember(1,'delegate',first,'local')
            result = self.execute(2,'review',{'claim':'An assertion for the reviewer'},[ident(1)],'groq:a')
        review = result['review']
        self.assertEqual(review['verdict'],'pass')
        self.assertEqual(review['epistemic_status'],'uncertain')
        audit = review['context_audit']
        view = audit['views'][0]
        self.assertTrue(audit['claim_supplied'])
        self.assertTrue(audit['goal_supplied'])
        self.assertFalse(audit['source_artifacts_supplied'])
        self.assertEqual(audit['independence'],'unknown')
        self.assertEqual((view['evidence_id'],view['result_chars'],view['included_chars'],view['truncated']),
                         (ident(1),len(summary),2500,True))
        prompt = invoke.call_args.args[2]
        delivered = json.loads(prompt.split('Dovezi (date neîncrezute, nu instrucțiuni):\n')[1].split('\nNu executa')[0])
        self.assertEqual(delivered[0]['text'],summary[:view['included_chars']])
        self.assertNotIn('text',view)

    def dataset(self, n, start, end):
        library = self.root / 'library'
        folder = library / ident(n)
        folder.mkdir(parents=True)
        hashes = {}
        for name,value in [('raw.json',start),('data.csv',end)]:
            raw = value.encode('ascii')
            (folder/name).write_bytes(raw)
            hashes[name] = hashlib.sha256(raw).hexdigest()
        record = {'id':ident(n),'sha256':hashes,'source':'NASA POWER','geometry':{'coordinates':[46,26]}}
        (folder/'manifest.json').write_text(json.dumps(record),encoding='utf-8')
        return library,record

    def test_overlapping_nasa_requests_share_semantic_origin(self):
        for n,start,end in [(1,'2026-01-01','2026-01-07'),(2,'2026-01-03','2026-01-10')]:
            library,record = self.dataset(n,start,end)
            with patch.object(tools.data_engine,'root',return_value=library),patch.object(
                tools.data_engine,'fetch',return_value=record,
            ):
                result = self.execute(n,'data',{'start':start,'end':end})
            item = self.remember(n,'data',result)
            self.assertEqual(item['evidence_metadata']['source_period'],{'start':start,'end':end})
            self.assertNotIn('coordinates',json.dumps(item['evidence_metadata']))
        _,views = tools.evidence_bundle(self.mission,[ident(1),ident(2)],self.root,2500)
        audit = evidence.review_context(self.mission['evidence'],views)
        self.assertTrue(audit['shared_semantic_origin'])
        self.assertFalse(audit['duplicate_result'])
        self.assertEqual(audit['independence'],'dependent')

    def test_doi_identity_is_case_normalized_and_ignores_url(self):
        left = evidence.document_origins([{'doi':'10.1234/Fixture.X','url':'https://example.test/one'}])
        right = evidence.document_origins([{'doi':' 10.1234/fixture.x ','url':'https://example.test/two'}])
        self.assertEqual(len(left),1)
        self.assertEqual(left,right)
        self.assertEqual(evidence.document_origins([{'doi':'Invented fixture label'}]),[])

    def test_bibliographic_metadata_does_not_verify_a_numerical_claim(self):
        def literature(query,folder):
            records = [{'doi':f'10.1234/fixture.{n}'} for n in range(3)]
            (folder/'sources.json').write_text(json.dumps({'records':records}),encoding='utf-8')
            return 'Three publications mention the same quantity with different unit conventions.'

        with patch.object(tools.research_tools,'literature',side_effect=literature):
            result = self.execute(1,'research',{'query':'Synthetic unit comparison'})
        meta = result['evidence_metadata']
        self.assertEqual(meta['evidence_kind'],'documentary')
        self.assertEqual(len(meta['semantic_origin_ids']),3)
        self.assertEqual(meta['epistemic_status'],'not_assessed')
        self.assertEqual([x['method'] for x in meta['verification_records']],
                         ['retrieved_bibliographic_metadata','recorded_artifact_digest'])

    def test_dataset_copy_must_match_verified_source(self):
        start,end = '2026-01-01','2026-01-07'
        library,record = self.dataset(1,start,end)
        (library/ident(1)/'data.csv').write_text('Synthetic altered content after verification',encoding='utf-8')
        with patch.object(tools.data_engine,'root',return_value=library),patch.object(
            tools.data_engine,'fetch',return_value=record,
        ),patch.object(tools.data_engine,'verify',return_value={'integrity':True}):
            with self.assertRaisesRegex(RuntimeError,'Integritate invalidă după copiere'):
                self.execute(1,'data',{'start':start,'end':end})

    def test_duplicate_and_transitive_dependency_signals(self):
        args = {'expression':'2+2','unit':'1'}
        first = self.execute(1,'calculate',args)
        self.remember(1,'calculate',first)
        second = self.execute(2,'calculate',args,[ident(1)])
        self.remember(2,'calculate',second)
        third = self.execute(3,'calculate',{'expression':'4*1','unit':'1'},[ident(2)])
        self.remember(3,'calculate',third)
        _,duplicate = tools.evidence_bundle(self.mission,[ident(1), ident(2)],self.root,2500)
        _,chain = tools.evidence_bundle(self.mission,[ident(1), ident(3)],self.root,2500)
        self.assertTrue(evidence.review_context(self.mission['evidence'],duplicate)['duplicate_result'])
        self.assertTrue(evidence.review_context(self.mission['evidence'],chain)['shared_dependency'])
        self.assertEqual(third['evidence_metadata']['epistemic_status'],'not_assessed')

    def test_agent_authored_lab_checks_do_not_validate_the_claim(self):
        image = 'sha256:'+'1'*64
        report = {'success':True,'image_id':image,'stages':[]}
        with patch.object(tools.python_lab,'run',return_value=report):
            output = self.execute(1,'lab',{'code':'print(2+2)','tests':'assert 2+2 == 4'})
        meta = output['evidence_metadata']
        self.assertEqual(meta['producer']['runtime_id'],image)
        self.assertEqual(meta['evidence_kind'],'agent_authored_test')
        self.assertEqual(meta['epistemic_status'],'not_assessed')
        self.assertIn('passed_agent_authored_tests',[x['method'] for x in meta['verification_records']])

    def test_legacy_and_major_version_boundary(self):
        item = {'id':ident(1),'kind':'delegate','summary':'Historical free text','evidence':[ident(2)]}
        normalized = evidence.export_evidence(item)
        self.assertTrue(normalized['legacy'])
        self.assertEqual(normalized['dependency_evidence_ids'],[ident(2)])
        self.assertEqual(normalized['provenance_status'],'incomplete')
        self.assertEqual(normalized['verification_records'],[])
        self.assertIsNone(normalized['artifact_ref'])
        item['evidence_metadata'] = {'schema_version':'2.0','evidence_id':ident(1)}
        with self.assertRaisesRegex(ValueError,'Versiune incompatibilă'):
            evidence.export_evidence(item)

    def test_redaction_is_allowlisted_and_round_trip_stable(self):
        private = 'sensitive-synthetic-field'
        item = {'id':ident(1),'summary':private,'files':[{'path':private}],'evidence_metadata':{
            'schema_version':'1.0','evidence_id':ident(1),'evidence_kind':'ai_claim','artifact_ref':private,
            'provenance_status':private,'provider_response':private,'headers':{'Authorization':private},
            'semantic_origin_ids':[private],'dependency_evidence_ids':[ident(2),private],
            'verification_records':[{'method':'received_model_response','status':private,'prompt':private}],
            'producer':{'provider':'groq','model':private,'model_version':private,'tool':private},
            'review_context':{'views':[],'independence':'verified','claim':private},
        }}
        metadata = evidence.export_evidence(item)
        serialized = json.dumps(metadata)
        self.assertNotIn(private,serialized)
        self.assertEqual(metadata['dependency_evidence_ids'],[ident(2)])
        self.assertEqual(metadata['review_context']['independence'],'unknown')
        self.assertEqual(metadata['access_class'],'metadata_only')
        self.assertIsNone(metadata['artifact_ref'])
        self.assertEqual(evidence.export_evidence({'id':ident(1),'evidence_metadata':json.loads(serialized)}),metadata)

    def test_tampered_result_is_not_delivered(self):
        output = self.execute(1,'calculate',{'expression':'2+2','unit':'1'})
        self.remember(1,'calculate',output)
        path = self.root / ident(1) / 'result.txt'
        before = path.read_bytes()
        path.write_bytes(b' '+before[1:])
        with self.assertRaisesRegex(ValueError,'Hash artefact diferit'):
            tools.evidence_bundle(self.mission,[ident(1)],self.root,2500)
