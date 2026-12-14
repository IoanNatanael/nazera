"""Read-only CCO-04 synthetic review regressions."""
import copy
import unittest
from nexus_ui.report_diagnostic import review_group, review_summary, local_review_summary
from test_cco_review import fixture

class OutcomeTests(unittest.TestCase):
    def test_missing_report_distinct(self):
        row={'report_id':'','mission_ids':['A'],'phase':'NO_ASSOCIATED_REPORT'}
        self.assertEqual(review_group(row,row)['state'],'NO_REPORT')
        self.assertIn('fără raport: 1',review_summary([review_group(row,row)]))

    def test_stale_local_result_distinct(self):
        row,status=fixture()
        status['mission_evidence']['A']['version_matches']=False
        self.assertEqual(review_group(row,status)['state'],'STALE')
        self.assertIn('versiuni diferite: 1',review_summary([review_group(row,status)]))

    def test_missing_member_distinct(self):
        row,status=fixture(states=('MISSING','RESULT_READY'))
        self.assertEqual(review_group(row,status)['state'],'STATE_CONFLICT')

    def test_current_unconfirmed_remains_open(self):
        row,status=fixture()
        self.assertEqual(review_group(row,status)['state'],'OPEN')

    def test_copy_local_only_and_preserves_input(self):
        row,status=fixture()
        status.update(scan_code='NOT_VISIBLE', transmission_initiated=True, message_observed=False,
                      report_text='private report body', coordinator_url='https://example.invalid/private')
        original=copy.deepcopy((row,status))
        summary=local_review_summary([(row,status)])
        self.assertIn('NOT_VISIBLE',summary)
        self.assertIn('Transmitere inițiată: da; mesaj observat: nu; răspuns înregistrat: nu',summary)
        self.assertNotIn('private',summary)
        self.assertEqual(original,(row,status))

    def test_failed_read_is_not_negative_evidence(self):
        row,status=fixture()
        status.update(ok=False, message_observed=False, scan_code='untrusted text')
        summary=local_review_summary([(row,status)])
        self.assertIn('mesaj observat: necunoscut',summary)
        self.assertNotIn('untrusted text',summary)

    def test_mixed_groups(self):
        a=fixture(confirmed=True, states=('REPORTED','REPORTED'))
        b=fixture()
        b[1]['mission_evidence']['A']['version_matches']=False
        result=local_review_summary([a,b])
        self.assertIn('închise local: 1',result)
        self.assertIn('versiuni diferite: 1',result)
        self.assertIn('nu transmite rapoarte',result)

if __name__=='__main__': unittest.main()
