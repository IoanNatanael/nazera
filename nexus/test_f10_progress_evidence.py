"""Read-only persisted report inventory regressions; synthetic data only."""
import copy
import json
import unittest
from nexus_ui.report_diagnostic import report_index


class ProgressEvidenceTests(unittest.TestCase):
    def test_duplicate_json_keys_are_not_associated(self):
        rows = [('deferred_report:R1', '{"id":"other","id":"R1","mission_ids":["M1"]}'),
                ('confirmed_report:R2', '{"id":"R2","mission_ids":["old"],"mission_ids":["M1"]}')]
        ids, invalid = report_index(rows, '', {'M1'})
        self.assertEqual(ids, [])
        self.assertEqual([x['report_id'] for x in invalid], ['R1', 'R2'])

    def test_duplicate_membership_not_accepted(self):
        raw = json.dumps({'id':'R1', 'mission_ids':['M1','M1']})
        ids, invalid = report_index([], raw, {'M1'})
        self.assertEqual(ids, [])
        self.assertEqual(invalid[0]['report_id'], 'pending_report_json')

    def test_missing_membership_and_nonfinite_metadata_visible(self):
        rows = [('deferred_report:R1', '{"id":"R1"}'),
                ('confirmed_report:R2', '{"id":"R2","mission_ids":["M1"],"value":NaN}')]
        ids, invalid = report_index(rows, '', {'M1'})
        self.assertEqual(ids, [])
        self.assertEqual([x['report_id'] for x in invalid], ['R1','R2'])

    def test_invalid_key_does_not_hide_valid_report(self):
        raw = json.dumps({'id':'R1', 'mission_ids':['M1']})
        rows = [('deferred_report', raw), ('other:R1', raw),
                ('deferred_report:', raw), ('confirmed_report:R1', raw)]
        ids, invalid = report_index(rows, '', {'M1'})
        self.assertEqual(ids, ['R1'])
        self.assertEqual(len(invalid), 3)
        self.assertTrue(all(not x['ok'] for x in invalid))

    def test_valid_existing_evidence_remains_read_only(self):
        raw = json.dumps({'id':'R1', 'mission_ids':['M1','M2']})
        rows = [('deferred_report:R1', raw), ('confirmed_report:R1', raw),
                ('deferred_report:R2', json.dumps({'id':'R2','mission_ids':['old']}))]
        current = {'M1'}
        before = copy.deepcopy((rows,current))
        ids, invalid = report_index(rows, raw, current)
        self.assertEqual((ids,invalid), (['R1'],[]))
        self.assertEqual((rows,current),before)


if __name__ == '__main__':
    unittest.main()
