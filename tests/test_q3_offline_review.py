"""Offline bundle reader and cross-component incomplete/FAIL precedence."""
import tempfile
from pathlib import Path
import unittest
from test_docker_network_qualification import raw_fixture,bundle
from q3_offline_review import review
from q3_evidence_harness import qualify_offline

class ReviewTests(unittest.TestCase):
    def test_bundle_review_and_manifest_digest(self):
        pb,ph,mb,mh,raw=bundle(*raw_fixture())
        with tempfile.TemporaryDirectory() as td:
            root=Path(td);(root/'raw').mkdir();plan=root/'approved-plan.json';plan.write_bytes(pb);(root/'manifest.json').write_bytes(mb)
            for k,v in raw.items():(root/'raw'/k).write_bytes(v)
            r=review(root,plan,ph,mh);self.assertEqual(r['status'],'PASS');self.assertEqual(r['operational_status'],'BLOCKED')
            (root/'raw'/'extra.txt').write_bytes(b'extra');self.assertEqual(review(root,plan,ph,mh)['status'],'BLOCKED')
            (root/'raw'/'extra.txt').unlink();self.assertEqual(review(root,plan,ph,'0'*64)['status'],'BLOCKED')
    def test_missing_client_does_not_mask_independent_negative_reception(self):
        i,p,r=raw_fixture();del r['client-probes.json']
        next(x for x in r['service-observations.json']['receipts'] if x['target_id']=='dns6' and x['phase']=='attempt')['received']=True
        self.assertEqual(qualify_offline(*bundle(i,p,r))['status'],'FAIL')
    def test_missing_events_does_not_mask_remaining_volume(self):
        i,p,r=raw_fixture();del r['docker-events.json'];r['cleanup.json']['volume']['state']='present'
        self.assertEqual(qualify_offline(*bundle(i,p,r))['status'],'FAIL')

    def test_normalizer_source_identity_required_even_with_rehashed_bundle(self):
        i,p,r=raw_fixture();i['normalizer_sha']='9'*64;p['normalizer_sha']=i['normalizer_sha']
        for record in r.values():record['identity']['normalizer_sha']=i['normalizer_sha']
        self.assertEqual(qualify_offline(*bundle(i,p,r))['status'],'BLOCKED')

    def test_controller_bounded_positive_and_abort(self):
        from q3_session_controller import SessionRecorder
        i,p,r=raw_fixture();pb,ph,_,_,raw=bundle(i,p,r)
        stop=[False];clock=[0.0]
        rec=SessionRecorder(pb,ph,i,clock=lambda:clock[0],stop=lambda:stop[0],seconds=10)
        with self.assertRaises(ValueError):rec.advance('runtime_started',2000,i['container_id'])
        for event in r['docker-events.json']['events']:rec.advance(event['phase'],event['time_ns'],event['container_id'])
        for name,value in raw.items():rec.record(name,value)
        with self.assertRaises(ValueError):rec.record('cleanup.json',raw['cleanup.json'])
        mb,mh,rr=rec.seal();verdict=qualify_offline(pb,ph,mb,mh,rr)
        self.assertEqual(verdict['status'],'PASS');self.assertEqual(verdict['operational_status'],'BLOCKED')
        stop[0]=True
        with self.assertRaises(RuntimeError):rec.seal()
        rec=SessionRecorder(pb,ph,i,clock=lambda:clock[0],seconds=10)
        clock[0]=10.0
        with self.assertRaises(RuntimeError):rec.record('cleanup.json',raw['cleanup.json'])
