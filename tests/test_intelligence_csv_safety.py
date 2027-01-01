"""Synthetic benchmark CSV text-cell safety; no spreadsheet is executed."""
import csv
import io
import json
import unittest
from unittest.mock import patch

import export_guard
import intelligence_lab as il


HEADER = ['model','version','test','score','automatic','manual','seconds',
          'input_tokens','output_tokens','reasoning_tokens','requests','error',
          'id','suite','outcome','finish_reason','max_output_tokens','timeout_seconds']


def record(version='v1', error='ordinary', finish='stop'):
    return {'model_key':'manual:fixture','usage':{'modelVersion':version,
            'finishReason':finish,'promptTokenCount':12,'candidatesTokenCount':4,
            'thoughtsTokenCount':None,'requests':0},
            'grade':{'points':-2.5},'evaluation':{'automatic':0},'test':'E02',
            'score':-1,'seconds':1.5,'error':error,'id':'fixture-id',
            'suite':'fixture-suite','outcome':'scored',
            'settings':{'max_output_tokens':300,'timeout_seconds':30}}


class IntelligenceCsvSafety(unittest.TestCase):
    def setUp(self):
        self.row=record()
        self.enterContext(patch.object(il, 'records', side_effect=lambda: [self.row]))
        self.enterContext(patch.object(il, 'profiles', return_value=[]))
        self.enterContext(patch.object(il, 'approved', return_value=[]))
        self.enterContext(patch.object(export_guard, 'known_secrets', return_value=set()))

    def csv_row(self):
        rows=list(csv.reader(io.StringIO(il.export('csv'), newline='')))
        self.assertEqual(len(rows),2)
        self.assertEqual(rows[0],HEADER)
        self.assertEqual(len(rows[1]),len(HEADER))
        return dict(zip(HEADER,rows[1]))

    def test_numeric_fields_unchanged(self):
        row=self.csv_row()
        for key, expected in {'score':'-1','automatic':'0','manual':'-2.5',
                              'seconds':'1.5','input_tokens':'12','output_tokens':'4',
                              'reasoning_tokens':'','requests':'0',
                              'max_output_tokens':'300','timeout_seconds':'30'}.items():
            self.assertEqual(row[key],expected)
        for value in (None,False,0,-1,-2.5):
            self.assertIs(il._csv_text_cell(value),value)

    def test_formula_and_prefix_text_neutralized(self):
        for value in ('=fixture','+fixture','-fixture','@fixture','＝fixture','＋fixture',
                      '－fixture','＠fixture',' =fixture','\tfixture','\rfixture',
                      '\nfixture','\x00fixture','\u200bfixture','\ufefffixture',
                      '\u00a0fixture','-7'):
            with self.subTest(value=value):
                self.row=record(value,value,value)
                row=self.csv_row()
                for key in ('version','error','finish_reason'):
                    self.assertEqual(row[key],"'"+value)

    def test_quotes_multiline_and_safe_text_preserved(self):
        value='normal, "quoted"\r\nline 2'
        self.row=record(value,value,"v1=ordinary")
        row=self.csv_row()
        self.assertEqual(row['version'],value)
        self.assertEqual(row['error'],value)
        self.assertEqual(row['finish_reason'],'v1=ordinary')
        self.assertEqual(row['model'],'manual:fixture')
        self.row=record('','ordinary','')
        row=self.csv_row()
        self.assertEqual(row['version'],'')
        self.assertEqual(row['finish_reason'],'')

    def test_all_string_columns_share_boundary(self):
        self.row=record()
        for key in ('model_key','test','id','suite','outcome'):
            self.row[key]='=fixture'
        row=self.csv_row()
        for key in ('model','test','id','suite','outcome'):
            self.assertEqual(row[key],"'=fixture")

    def test_json_and_md_are_not_csv_escaped(self):
        self.row=record('=fixture','-fixture','@fixture')
        data=json.loads(il.export('json'))
        self.assertEqual(data['results'],[self.row])
        with patch.object(il,'profiles',return_value=[{
                'model_key':'manual:fixture','version':'=fixture',
                'overall':1,'scores':{'E02':2}}]):
            md=il.export('md')
        self.assertIn('## manual:fixture · =fixture\n',md)
        self.assertNotIn("'=fixture",md)

    def test_export_guard_still_refuses_known_secret(self):
        marker='fixture-only-credential'
        self.row=record(error='='+marker)
        with patch.object(export_guard,'known_secrets',return_value={marker}):
            with self.assertRaises(PermissionError):
                il.export('csv')
