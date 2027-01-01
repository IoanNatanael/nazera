"""Synthetic neutral report presets; retain exact legacy behavior."""
from dataclasses import replace
from io import BytesIO
from unittest.mock import patch
from zipfile import ZipFile
from xml.etree import ElementTree as ET
import unittest
import document_pdf_report as pdf
import document_docx_report as docx
import document_report_templates as templates
from test_document_pdf_report import sample as pdf_sample
from test_document_docx_report import sample as word_sample
from test_document_pdf_chart import chart

W="{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
R="{http://schemas.openxmlformats.org/package/2006/relationships}"


class TemplateTests(unittest.TestCase):
    def test_exact_legacy_pdf_and_docx_bytes(self):
        a=pdf.build_pdf(pdf_sample());b=docx.build_docx(word_sample())
        self.assertEqual(a.sha256,"2d4b8596c0f30e0b1478bc7de0ea42f0a2da3713491826b20a337f6578f1f71e")
        self.assertEqual(b.sha256,"33bd9e456bdbf78bee1e33d3564e3219742dcb4b1a6398f2180534fac2821356")
        self.assertEqual(a,pdf.build_pdf(pdf_sample(),template_id=None))
        self.assertEqual(b,docx.build_docx(word_sample(),template_id=None))

    def test_unknown_ids_refuse_before_renderer_and_zip(self):
        with patch.object(pdf,"_renderer") as renderer,patch.object(docx,"ZipFile") as pack:
            for id in ("", "CLASSIC", "../classic", "https://invalid",{},1,False):
                self.assertEqual(pdf.build_pdf(pdf_sample(),template_id=id),pdf.Refused("TEMPLATE"))
                self.assertEqual(docx.build_docx(word_sample(),template_id=id),docx.Refused("TEMPLATE"))
            renderer.assert_not_called();pack.assert_not_called()
        with self.assertRaises(TypeError):templates.PRESETS["external"]=object()

    def test_all_presets_content_neutral_metadata_and_distinct(self):
        from pypdf import PdfReader
        from docx import Document
        hashes_pdf=set();hashes_docx=set()
        for id in templates.PRESETS:
            with self.subTest(id=id):
                a=pdf.build_pdf(pdf_sample(),charts=(chart(),),template_id=id)
                b=docx.build_docx(word_sample(),template_id=id)
                self.assertIs(type(a),pdf.PdfResult);self.assertIs(type(b),docx.DocxResult)
                hashes_pdf.add(a.sha256);hashes_docx.add(b.sha256)
                reader=PdfReader(BytesIO(a.pdf),strict=True)
                text=" ".join(p.extract_text() for p in reader.pages)
                self.assertNotIn("NAZERA",text)
                self.assertEqual(reader.metadata.title,pdf_sample().title)
                self.assertEqual(reader.metadata.author,"")
                for t in ("ă â î ș ț Ă Â Î Ș Ț","Mărimi și valori","Evoluție sintetică","Sursă","Pagina 1"):
                    self.assertIn(t,text)
                self.assertNotIn("/OpenAction",reader.root_object)
                for page in reader.pages:self.assertNotIn("/Annots",page)
                d=Document(BytesIO(b.docx))
                self.assertEqual(d.core_properties.title,word_sample().title)
                self.assertEqual(d.core_properties.author,"")
                self.assertNotIn("NAZERA",d.sections[0].header.paragraphs[0].text)
                self.assertEqual(d.paragraphs[0].text,word_sample().title)
                self.assertEqual(d.tables[0].rows[1].cells[1].text,"12,0")
                self.assertIn("ă â î ș ț Ă Â Î Ș Ț",d.paragraphs[3].text)
                with ZipFile(BytesIO(b.docx)) as z:
                    self.assertEqual(len(z.namelist()),8)
                    for name in ("_rels/.rels","word/_rels/document.xml.rels"):
                        self.assertTrue(all(r.tag==R+"Relationship" and r.get("TargetMode") is None for r in ET.fromstring(z.read(name))))
        self.assertEqual(len(hashes_pdf),len(templates.PRESETS))
        self.assertEqual(len(hashes_docx),len(templates.PRESETS))

    def test_multipage_extremes_and_chart_limits_preserved(self):
        from pypdf import PdfReader
        for id in ("classic","minimal_print","sidebar","compact_engineering"):
            a=pdf.build_pdf(pdf_sample(True),charts=(chart(),),template_id=id)
            self.assertIs(type(a),pdf.PdfResult)
            self.assertGreater(a.pages,2);self.assertLessEqual(a.pages,pdf.MAX_PAGES)
            reader=PdfReader(BytesIO(a.pdf))
            for i,page in enumerate(reader.pages,1):
                self.assertIn(f"Pagina {i}",page.extract_text())
                self.assertNotIn("NAZERA",page.extract_text())
            self.assertIs(type(docx.build_docx(word_sample(True),template_id=id)),docx.DocxResult)
        with patch.object(pdf,"_renderer") as renderer:
            self.assertEqual(pdf.build_pdf(pdf_sample(),charts=(chart(),)*4,template_id="classic"),pdf.Refused("CHART_SHAPE"))
            renderer.assert_not_called()

    def test_explicit_classic_serif_dependency_failure_no_legacy_change(self):
        normal=pdf.build_pdf(pdf_sample())
        with patch.object(pdf,"_SERIF_FONTS",None),patch.object(pdf,"_SERIF_FILES",
                (("NAZERAD1FakeSerif","/nonexistent/nazera-serif.ttf","0"*64),)):
            self.assertEqual(pdf.build_pdf(pdf_sample(),template_id="classic"),pdf.Refused("FONT"))
            self.assertEqual(normal,pdf.build_pdf(pdf_sample()))
