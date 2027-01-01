"""Offline typed Word charts, exact legacy compatibility and independent OOXML parser."""
from dataclasses import replace
from hashlib import sha256
from io import BytesIO
from unittest import TestCase
from unittest.mock import patch
from xml.etree import ElementTree as ET
from zipfile import ZipFile
import sys
import document_docx_report as word
import document_pdf_report as d
import document_png_chart as png
from test_document_docx_report import sample
from test_document_pdf_chart import chart

BASE={None:'33bd9e456bdbf78bee1e33d3564e3219742dcb4b1a6398f2180534fac2821356',
'classic':'2c78af3d3a495817d0e65ab2b30f0a49a1583eb9b230051a0dcde7ee17c46310',
'minimal_print':'c550608746505c5b5d3506d3f851a56cd7bc1e89a1003e4d6caa6efa072ef002',
 'technical':'072f88ff6e52cf8e38bcd871bc2b6808a9f5a3235c833705c1128deb088e8070',
 'sidebar':'16123912261bfe512fbc762fb50ca82b4a8b375b3bdd9cb179750ebfb7caa0f3',
 'executive':'e19324624be71b03cb549f691fb45300498414517afe17a78416674708208293',
 'audit':'91b053709768a1cb113daad42ba748a1a72505843f9b41c9bd50fdcf101b2308',
 'modern_editorial':'bb2422a258022a48fd7a0d37a1594fc2113442390d2803f1fe1b92ee359db487',
 'compact_engineering':'c0ad2ecdfc5ba3a9761f8fcaddeaec1cf473dd7dcfa1d30c5f1ee1dd8fac3a9c'}

class WordCharts(TestCase):
    def test_exact_legacy_hash_all_presets_and_no_renderer(self):
        with patch.object(png,'build_png',side_effect=AssertionError('no renderer')):
            for preset,digest in BASE.items():
                self.assertEqual(word.build_docx(sample(),template_id=preset).sha256,digest)
                self.assertEqual(word.build_docx(sample(),template_id=preset,charts=()).sha256,digest)

    def test_invalid_refused_before_any_renderer(self):
        with patch.object(png,'build_png',side_effect=AssertionError('no renderer')):
            for charts in ([], (b'png',), (chart(),)*4, (replace(chart(),series=()),)):
                self.assertIs(type(word.build_docx(sample(),charts=charts)),word.Refused)
            self.assertIs(type(word.build_docx(replace(sample(),title=''),charts=(chart(),))),word.Refused)
            self.assertEqual(word.build_docx(sample(),template_id='unknown',charts=(chart(),)),word.Refused('TEMPLATE'))

    def test_refusal_or_invalid_renderer_output_is_fail_closed(self):
        for fake,reason in ((d.Refused('HOST'),'CHART_HOLD'),(object(),'CHART_FORMAT'),(png.PngResult(b'bad',1400,900,sha256(b'bad').hexdigest()),'CHART_FORMAT')):
            with patch.object(png,'build_png',return_value=fake),patch.object(word,'_parts',side_effect=AssertionError('partial package')):
                self.assertEqual(word.build_docx(sample(),charts=(chart(),)),word.Refused(reason))

    def test_actual_pngs_relationships_and_edit_save_reopen(self):
        with patch.object(sys,'path',list(d._CLEAN_PATH)):
            image=png.build_png(chart());self.assertIs(type(image),png.PngResult)
            result=word.build_docx(sample(),template_id='technical',charts=(chart(),chart()))
            self.assertIs(type(result),word.DocxResult)
            self.assertEqual(result,word.build_docx(sample(),template_id='technical',charts=(chart(),chart())))
        self.assertEqual(result.sha256,sha256(result.docx).hexdigest())
        with ZipFile(BytesIO(result.docx)) as z:
            self.assertIsNone(z.testzip());self.assertEqual(len(z.namelist()),10)
            for i in (1,2):self.assertEqual(z.read(f'word/media/chart{i}.png'),image.png)
            rels=ET.fromstring(z.read('word/_rels/document.xml.rels'))
            self.assertEqual([x.get('Target') for x in rels],['styles.xml','header1.xml','footer1.xml','media/chart1.png','media/chart2.png'])
            self.assertTrue(all('TargetMode' not in x.attrib for x in rels))
            root=ET.fromstring(z.read('word/document.xml'))
            self.assertEqual([x.get('{'+word._R+'}embed') for x in root.iter('{'+word._A+'}blip')],['rId4','rId5'])
        from docx import Document
        doc=Document(BytesIO(result.docx));self.assertEqual(len(doc.inline_shapes),2)
        self.assertEqual([(int(p.width),int(p.height)) for p in doc.inline_shapes],[(5600000,3600000)]*2)
        self.assertEqual(doc.tables[0].cell(1,0).text,'Tensiune')
        self.assertEqual(sum('Grafic raster static' in p.text for p in doc.paragraphs),2)
        doc.paragraphs[0].text='Titlu editat';doc.tables[0].cell(1,1).text='13,0'
        out=BytesIO();doc.save(out);again=Document(BytesIO(out.getvalue()))
        self.assertEqual(again.paragraphs[0].text,'Titlu editat');self.assertEqual(again.tables[0].cell(1,1).text,'13,0');self.assertEqual(len(again.inline_shapes),2)
