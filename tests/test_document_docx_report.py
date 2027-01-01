"""Synthetic editable DOCX package controls without a renderer or network."""
from dataclasses import replace
from hashlib import sha256
from io import BytesIO
import unittest
from unittest.mock import patch
from zipfile import ZipFile, ZIP_STORED
from xml.etree import ElementTree as ET
import document_docx_report as d
import document_pdf_report as pdf

W="{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
R="{http://schemas.openxmlformats.org/package/2006/relationships}"
PARTS=("[Content_Types].xml","_rels/.rels","word/document.xml","word/styles.xml",
       "word/_rels/document.xml.rels","word/header1.xml","word/footer1.xml")


def sample(long=False):
    sections=(pdf.Section("Rezumat",("Măsurători sintetice: ă â î ș ț Ă Â Î Ș Ț. <script>literal & text</script>.","Nicio valoare nu reprezintă un test fizic.")),)
    rows=(pdf.Metric("Tensiune","12,0","V"),pdf.Metric("Curent","0,100","A"))
    if long:
        sections+=(pdf.Section("Metodă și observații",tuple(("Text sintetic verificabil. "*40)+f" Rândul {i}." for i in range(5))),)
        rows+=tuple(pdf.Metric(f"Mărime sintetică {i}","1234567890"*7,"unitate explicită") for i in range(40))
    return pdf.Report("Analiză tehnică","Raport exclusiv sintetic",sections,rows,
                      "Exemplu sintetic, fără sursă externă.",("Nu se deduce autonomia.","Limitare: nu există date reale."))


class DocxTests(unittest.TestCase):
    def package(self,result):
        self.assertIs(type(result),d.DocxResult)
        return ZipFile(BytesIO(result.docx))

    def test_deterministic_exact_parts_fixed_zip_metadata_and_limits(self):
        result=d.build_docx(sample())
        self.assertEqual(result,d.build_docx(sample()))
        self.assertEqual(result.sha256,sha256(result.docx).hexdigest())
        self.assertLessEqual(len(result.docx),d.MAX_DOCX_BYTES)
        with self.package(result) as z:
            self.assertEqual(tuple(z.namelist()),PARTS)
            self.assertIsNone(z.testzip())
            for info in z.infolist():
                self.assertEqual(info.date_time,(1980,1,1,0,0,0))
                self.assertEqual(info.compress_type,ZIP_STORED)
                self.assertEqual(info.external_attr>>16,0o600)
                raw=z.read(info)
                self.assertNotIn(b"<!DOCTYPE",raw);self.assertNotIn(b"<!ENTITY",raw)
                ET.fromstring(raw)
        with patch.object(d,"MAX_DOCX_BYTES",1):
            self.assertEqual(d.build_docx(sample()),d.Refused("LIMIT"))

    def test_fixed_internal_relationships_no_active_parts_or_dynamic_xml(self):
        payload="</w:t><w:hyperlink r:id='evil'><w:t>literal & value</w:t></w:hyperlink>"
        report=replace(sample(),source_note=payload)
        with self.package(d.build_docx(report)) as z:
            doc=ET.fromstring(z.read("word/document.xml"))
            self.assertIn(payload,[n.text for n in doc.iter(W+"t")])
            for tag in ("hyperlink","object","drawing","altChunk","instrText","fldSimple","sdt","customXml"):
                self.assertFalse(list(doc.iter(W+tag)))
            for file,targets in (("_rels/.rels",("word/document.xml",)),("word/_rels/document.xml.rels",("styles.xml","header1.xml","footer1.xml"))):
                rels=ET.fromstring(z.read(file))
                self.assertEqual(tuple(r.get("Target") for r in rels),targets)
                self.assertTrue(all(r.tag==R+"Relationship" and r.get("TargetMode") is None for r in rels))
            footer=ET.fromstring(z.read("word/footer1.xml"))
            self.assertEqual([x.get(W+"instr") for x in footer.iter(W+"fldSimple")],["PAGE"])
            self.assertNotIn(b"macroEnabled",z.read("[Content_Types].xml"))

    def test_independent_python_docx_editable_text_and_table(self):
        from docx import Document
        data=sample(True);result=d.build_docx(data)
        doc=Document(BytesIO(result.docx))
        self.assertEqual(doc.paragraphs[0].text,data.title)
        self.assertEqual(doc.paragraphs[0].style.name,"Title")
        self.assertIn("ă â î ș ț Ă Â Î Ș Ț",doc.paragraphs[3].text)
        self.assertEqual(len(doc.tables),1)
        table=doc.tables[0]
        self.assertEqual(tuple(c.text for c in table.rows[0].cells),("Mărime","Valoare","Unitate"))
        self.assertEqual(len(table.rows),len(data.metrics)+1)
        for row,metric in zip(table.rows[1:],data.metrics):
            self.assertEqual(tuple(c.text for c in row.cells),(metric.label,metric.value,metric.unit))
        self.assertEqual(doc.sections[0].page_width.twips,11906)
        self.assertEqual(doc.sections[0].page_height.twips,16838)
        self.assertEqual(doc.sections[0].left_margin.twips,1134)
        self.assertIn("NAZERA",doc.sections[0].header.paragraphs[0].text)
        doc.paragraphs[0].text="Titlu editat"
        table.rows[1].cells[1].text="13,0"
        changed=BytesIO();doc.save(changed);changed.seek(0)
        restored=Document(changed)
        self.assertEqual(restored.paragraphs[0].text,"Titlu editat")
        self.assertEqual(restored.tables[0].rows[1].cells[1].text,"13,0")
        self.assertLessEqual(len(result.docx),d.MAX_DOCX_BYTES)

    def test_shared_validation_refuses_before_zip_and_no_pdf_import_effect(self):
        report=sample()
        bad=(None,replace(report,title=""),replace(report,title="x"*121),
             replace(report,source_note="https://invalid"),replace(report,title="bad\u202e"),
             replace(report,title="bad\x00"),replace(report,title="bad\ufffe"),
             replace(report,metrics=(pdf.Metric("A","1",""),)),
             replace(report,sections=(pdf.Section("A",("x"*1600,)*11),)))
        with patch.object(d,"ZipFile") as writer,patch.object(pdf,"_renderer") as renderer:
            for case in bad:self.assertIs(type(d.build_docx(case)),d.Refused)
            writer.assert_not_called();renderer.assert_not_called()
        with patch.object(pdf,"_renderer") as renderer:
            self.assertIs(type(d.build_docx(report)),d.DocxResult)
            renderer.assert_not_called()

    def test_maximal_rows_heading_and_repeated_header_semantics(self):
        data=replace(sample(),metrics=tuple(pdf.Metric(f"Mărime {i}","1","V") for i in range(64)))
        with self.package(d.build_docx(data)) as z:
            doc=ET.fromstring(z.read("word/document.xml"))
            rows=list(doc.iter(W+"tr"))
            self.assertEqual(len(rows),65)
            self.assertIsNotNone(rows[0].find(f"{W}trPr/{W}tblHeader"))
            self.assertTrue(all(row.find(f"{W}trPr/{W}cantSplit") is not None for row in rows))
            self.assertTrue(all(p.find(f"{W}pPr/{W}keepNext") is not None for p in rows[0].iter(W+"p")))
            styles=ET.fromstring(z.read("word/styles.xml"))
            heading=next(s for s in styles if s.get(W+"styleId")=="Heading1")
            self.assertIsNotNone(heading.find(f"{W}pPr/{W}keepNext"))
            self.assertIsNotNone(heading.find(f"{W}pPr/{W}outlineLvl"))
        self.assertEqual(d.build_docx(replace(data,metrics=data.metrics+(pdf.Metric("Extra","1","V"),))),d.Refused("SHAPE"))
