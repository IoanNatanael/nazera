"""Read-only CCO-03 report review tests with synthetic local data."""
import copy
import unittest
from nexus_ui.report_diagnostic import review_group, review_summary
import test_performance_r2 as base


def fixture(*, confirmed=False, states=('RESULT_READY', 'RESULT_READY')):
    row = {'report_id': 'REP-DEMO', 'mission_ids': ['A','B'], 'result_versions': {'A': 1, 'B': 2}}
    status = {**copy.deepcopy(row), 'ok': True, 'response_confirmed': confirmed,
              'mission_evidence': {mid: {'state': state, 'held': False, 'version_matches': state == 'RESULT_READY'}
                                   for mid, state in zip(row['mission_ids'], states)}}
    return row, status


class ReviewTests(unittest.TestCase):
    def test_receipt_not_local_closure(self):
        row, status = fixture(confirmed=True)
        g = review_group(row, status)
        self.assertEqual(g['state'], 'RECEIPT_CONFLICT')
        self.assertIn('RESULT_READY', g['detail'])
        self.assertNotEqual(review_group(row, fixture(confirmed=True, states=('REPORTED','MISSING'))[1])['state'], 'LOCAL_CLOSED')

    def test_full_group_local_states(self):
        row, status = fixture(confirmed=True, states=('REPORTED','REPORTED'))
        self.assertEqual(review_group(row,status)['state'], 'LOCAL_CLOSED')
        self.assertIn('nu dovedesc', review_group(row,status)['detail'])
        status['response_confirmed'] = False
        self.assertEqual(review_group(row,status)['state'], 'STATE_CONFLICT')

    def test_changed_version_and_identity_are_unverified(self):
        row, status = fixture(confirmed=True, states=('REPORTED','REPORTED'))
        for change in ({'report_id':'OTHER'}, {'result_versions':{'A':9,'B':2}},
                       {'mission_ids':['A','A','B']}, {'mission_evidence': {'A':{'state':'REPORTED'}}},
                       {'ok':False}, {'mission_ids':[{}]}, {'mission_evidence': {'A':[], 'B':{}}}):
            with self.subTest(change=change):
                self.assertEqual(review_group(row, {**status, **change})['state'], 'UNVERIFIED')
        self.assertEqual(review_group({'report_id':''}, {})['state'], 'UNVERIFIED')
        self.assertEqual(review_group(row, None)['state'], 'UNVERIFIED')

    def test_deferred_reply_is_not_closure(self):
        row, status = fixture()
        status['deferred_reply_saved']=True
        self.assertEqual(review_group(row,status)['state'], 'REVIEW')

    def test_summary_distinguishes_all_states(self):
        groups=[]
        for state in ('LOCAL_CLOSED','REVIEW','RECEIPT_CONFLICT','OPEN','UNVERIFIED'):
            groups.append({'state':state})
        summary=review_summary(groups)
        for part in ('Grupuri urmărite: 5','închise local: 1','de revizuit: 1','conflicte: 1','neconfirmate: 1','neverificate: 1'):
            self.assertIn(part, summary)
        self.assertIn('închise local: 0', review_summary([]))

    def test_classifier_does_not_change_input(self):
        row, status=fixture()
        before=copy.deepcopy((row,status))
        review_group(row,status)
        self.assertEqual((row,status),before)


class ChannelEvidenceTests(unittest.TestCase):
    def test_only_recent_matching_heartbeat_is_connected(self):
        from aml.continuity_status import coordinator_channel_state as state
        mapped='https://example.invalid/c/test'
        self.assertEqual(state(mapped, {'url':mapped+'?view=1','ts':55}, 100)[0], 'conectat')
        for poll in ({}, {'url':'other','ts':99}, {'url':mapped,'ts':54.9},
                     {'url':mapped,'ts':101}, {'url':mapped,'ts':None},
                     {'url':mapped,'ts':'nan'}, {'url':mapped,'ts':'inf'},
                     {'url':mapped,'ts':'bad'}):
            with self.subTest(poll=poll):
                self.assertEqual(state(mapped,poll,100)[0],'neconfirmat')
        self.assertEqual(state('',{},100)[0],'neasociat')
        self.assertEqual(state(mapped,{'url':mapped,'ts':99},100,bridge_available=False)[0],'neconfirmat')
        self.assertIn('nu confirmă',state(mapped,{'url':mapped,'ts':99},100)[1])


class BackendReviewTests(unittest.TestCase):
    setUp = base.BackendMethodTests.setUp
    status = base.BackendMethodTests.status

    def test_local_evidence_is_read_only(self):
        statements=[]
        self.b.store.db.set_trace_callback(statements.append)
        try:
            status=self.status()
        finally:
            self.b.store.db.set_trace_callback(None)
        self.assertEqual(status['mission_evidence']['M-R2'], {'state':'RESULT_READY','version_matches':True,'held':True})
        self.assertTrue(all(x.lstrip().upper().startswith('SELECT') for x in statements), statements)
        self.assertEqual(self.b.store.get('M-R2')['state'],'RESULT_READY')
        self.assertIsNone(self.b.autopilot.pending_report)

    def test_every_member_observed_even_when_first_missing(self):
        import json
        report=json.loads(self.b.store.get_setting('deferred_report:REP-R2'))
        report['mission_ids'].insert(0,'M-MISSING')
        report['result_versions']['M-MISSING']=1
        self.b.store.set_setting('deferred_report:REP-R2',json.dumps(report))
        status=self.status()
        self.assertEqual(status['mission_evidence']['M-MISSING']['state'],'MISSING')
        self.assertEqual(status['mission_evidence']['M-R2']['state'],'RESULT_READY')
        self.assertFalse(status['can_first_send'] or status['can_recover'])


if __name__ == '__main__':
    unittest.main()
