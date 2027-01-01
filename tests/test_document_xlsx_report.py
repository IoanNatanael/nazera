"""Synthetic XLSX package/native cell/precision controls, no external effects."""
from dataclasses import replace
from fractions import Fraction as F
from decimal import Decimal
from hashlib import sha256
from io import BytesIO
import unittest
from unittest.mock import patch
from zipfile import ZipFile, ZIP_STORED
from xml.etree import ElementTree as ET
import document_xlsx_report as x
import document_pdf_report as pdf
from test_document_docx_report import sample as summary

S="{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
R="{http://schemas.openxmlformats.org/package/2006/relationships}"
PARTS=("[Content_Types].xml","_rels/.rels","xl/workbook.xml","xl/_rels/workbook.xml.rels",
       "xl/styles.xml","xl/worksheets/sheet1.xml","xl/worksheets/sheet2.xml")


def sample():
    return x.WorkbookReport(summary(),(x.Column("Timp","s","NUMBER"),
        x.Column("Tensiune","V","NUMBER"),x.Column("Notă","fără unitate","TEXT")),
        ((10,F(121,10),"=1+1"),(70,F(1,3),"+CMD"),
         (190,F(-7,60),"-3+5"),(200,0,"@SUM(A1)"),
         (201,F(1,2**100),'<f>1+2</f> & ă â î ș ț'),
         (202,F(1234567890123455,10000),'=HYPERLINK("https://invalid","text")')))


class XlsxTests(unittest.TestCase):
    def package(self,result):
        self.assertIs(type(result),x.XlsxResult)
        return ZipFile(BytesIO(result.xlsx))

    def test_exact_package_and_literal_text_no_formula_or_links(self):
        result=x.build_xlsx(sample())
        self.assertEqual(result,x.build_xlsx(sample()))
        self.assertEqual(result.sha256,sha256(result.xlsx).hexdigest())
        with self.package(result) as z:
            self.assertEqual(tuple(z.namelist()),PARTS)
            self.assertIsNone(z.testzip())
            for info in z.infolist():
                self.assertEqual(info.compress_type,ZIP_STORED)
                self.assertEqual(info.date_time,(1980,1,1,0,0,0))
                self.assertEqual(info.external_attr>>16,0o600)
                raw=z.read(info)
                self.assertNotIn(b"<!DOCTYPE",raw);self.assertNotIn(b"<!ENTITY",raw)
                ET.fromstring(raw)
            for path,targets in (("_rels/.rels",("xl/workbook.xml",)),("xl/_rels/workbook.xml.rels",("worksheets/sheet1.xml","worksheets/sheet2.xml","styles.xml"))):
                rels=ET.fromstring(z.read(path))
                self.assertEqual(tuple(r.get("Target") for r in rels),targets)
                self.assertTrue(all(r.tag==R+"Relationship" and r.get("TargetMode") is None for r in rels))
            for path in ("xl/worksheets/sheet1.xml","xl/worksheets/sheet2.xml"):
                root=ET.fromstring(z.read(path))
                for tag in ("f","hyperlink","drawing","oleObject","extLst","externalLink"):
                    self.assertFalse(list(root.iter(S+tag)))
            data=ET.fromstring(z.read("xl/worksheets/sheet2.xml"))
            texts=[n.text for n in data.iter(S+"t")]
            for row in sample().rows:self.assertIn(row[2],texts)
            self.assertIn("1/3",texts)
            self.assertNotIn(b"macroEnabled",z.read("[Content_Types].xml"))

    def test_independent_native_cell_precision_and_edit_reopen(self):
        from openpyxl import load_workbook
        result=x.build_xlsx(sample())
        wb=load_workbook(BytesIO(result.xlsx),data_only=False)
        self.assertEqual(wb.sheetnames,["Rezumat","Date"])
        data=wb["Date"]
        self.assertEqual(data.freeze_panes,"A3")
        self.assertEqual(tuple(data.cell(2,i).value for i in range(1,6)),("s","s","V","V","fără unitate"))
        self.assertEqual(data["A3"].value,10);self.assertEqual(data["A3"].data_type,"n")
        self.assertEqual(data["C3"].value,12.1);self.assertEqual(data["C3"].data_type,"n")
        self.assertEqual(data["D3"].value,"121/10")
        self.assertEqual(data["C4"].value,0.333333333333333);self.assertEqual(data["D4"].value,"1/3")
        self.assertEqual(data["C5"].value,-0.116666666666667)
        self.assertEqual(data["C6"].value,0)
        self.assertEqual(data["D7"].value,str(F(1,2**100)))
        self.assertAlmostEqual(data["C7"].value,float(F(1,2**100)),delta=1e-43)
        self.assertEqual(data["D8"].value,str(sample().rows[5][1]))
        # exact half-even projection at 15 significant decimal digits
        self.assertEqual(Decimal(str(data["C8"].value)),Decimal("123456789012.346"))
        for i,row in enumerate(sample().rows,3):
            self.assertEqual(data.cell(i,5).value,row[2])
            self.assertEqual(data.cell(i,5).data_type,"s")
        self.assertIn("ă â î ș ț Ă Â Î Ș Ț",wb["Rezumat"]["A4"].value)
        data["A3"]=11;data["E3"]="Editat"
        changed=BytesIO();wb.save(changed);changed.seek(0)
        reopened=load_workbook(changed)
        self.assertEqual(reopened["Date"]["A3"].value,11)
        self.assertEqual(reopened["Date"]["E3"].value,"Editat")

    def test_malformed_refuses_before_zip_no_implicit_numeric_inference(self):
        d=sample();row=d.rows[0]
        bad=(None,replace(d,columns=[]),replace(d,rows=[]),replace(d,columns=d.columns*3),
             replace(d,rows=d.rows*100),replace(d,rows=((10,12),)),
             replace(d,rows=((10,"12.1","text"),)),replace(d,rows=((True,1,"text"),)),
             replace(d,rows=((1,float("nan"),"text"),)),replace(d,rows=((1,float("inf"),"text"),)),
             replace(d,rows=((1,10**13,"text"),)),replace(d,rows=((1,F(1,2**129),"text"),)),
             replace(d,rows=((1,1,"x"*257),)),replace(d,rows=((1,1,"bad\x00"),)),
             replace(d,rows=((1,1,"bad\ufffe"),)),replace(d,rows=((1,1,42),)))
        with patch.object(x,"ZipFile") as pack,patch.object(pdf,"_renderer") as renderer:
            for case in bad:self.assertIs(type(x.build_xlsx(case)),x.Refused)
            pack.assert_not_called();renderer.assert_not_called()

    def test_row_total_and_output_caps(self):
        data=x.WorkbookReport(summary(),(x.Column("T","s","NUMBER"),),tuple((i,) for i in range(512)))
        result=x.build_xlsx(data);self.assertIs(type(result),x.XlsxResult)
        self.assertLessEqual(len(result.xlsx),x.MAX_XLSX_BYTES)
        self.assertEqual(x.build_xlsx(replace(data,rows=data.rows+((513,),))),x.Refused("SHAPE"))
        text=x.WorkbookReport(summary(),(x.Column("Notă","-","TEXT"),),tuple(("a"*256,) for _ in range(512)))
        self.assertEqual(x.build_xlsx(text),x.Refused("LIMIT"))
        with patch.object(x,"MAX_XLSX_BYTES",1):
            self.assertEqual(x.build_xlsx(data),x.Refused("LIMIT"))

    def test_number_context_independent_and_summary_metrics_remain_literal(self):
        from decimal import getcontext
        from openpyxl import load_workbook
        d=sample();before=x.build_xlsx(d)
        ctx=getcontext();old=ctx.prec
        try:
            ctx.prec=2
            self.assertEqual(before,x.build_xlsx(d))
        finally:ctx.prec=old
        wb=load_workbook(BytesIO(before.xlsx))
        summary_sheet=wb["Rezumat"]
        metric=next(row for row in summary_sheet.iter_rows() if row[0].value=="Tensiune")
        self.assertEqual(metric[1].value,"12,0");self.assertEqual(metric[1].data_type,"s")

    def test_expanded_header_collision_and_reserved_prefix_refused_before_zip(self):
        for columns in ((x.Column("T","s","NUMBER"),x.Column("Sursă exactă: T","-","TEXT")),
                        (x.Column("T","s","NUMBER"),x.Column(" SURsĂ EXACTĂ: T ","-","TEXT")),
                        (x.Column("T","s","NUMBER"),x.Column(" t ","-","TEXT")),
                        (x.Column("Sursă exactă: rezervat","-","TEXT"),)):
            data=x.WorkbookReport(summary(),columns,(tuple(1 if c.kind=="NUMBER" else "literal" for c in columns),))
            with patch.object(x,"ZipFile") as pack:
                self.assertEqual(x.build_xlsx(data),x.Refused("SHAPE"))
                pack.assert_not_called()

    def test_decimal_default_context_drift_and_exact_half_even_ties(self):
        from decimal import DefaultContext, Inexact, Rounded, Underflow, Overflow, ROUND_UP
        from openpyxl import load_workbook
        data=x.WorkbookReport(summary(),(x.Column("Valoare","-","NUMBER"),),
              ((F(1234567890123445,10000),),(F(1234567890123455,10000),),(F(1,2**127),)))
        before=x.build_xlsx(data);self.assertIs(type(before),x.XlsxResult)
        old=DefaultContext.copy()
        try:
            DefaultContext.prec=2;DefaultContext.rounding=ROUND_UP
            DefaultContext.Emin=-2;DefaultContext.Emax=2
            DefaultContext.capitals=0;DefaultContext.clamp=1
            for signal in (Inexact,Rounded,Underflow,Overflow):
                DefaultContext.traps[signal]=True
            DefaultContext.flags[Inexact]=True
            self.assertEqual(before,x.build_xlsx(data))
        finally:
            for field in ("prec","rounding","Emin","Emax","capitals","clamp"):
                setattr(DefaultContext,field,getattr(old,field))
            for signal in old.traps:DefaultContext.traps[signal]=old.traps[signal]
            for signal in old.flags:DefaultContext.flags[signal]=old.flags[signal]
        with self.package(before) as archive:
            root=ET.fromstring(archive.read("xl/worksheets/sheet2.xml"))
            numbers={c.get("r"):c.find(S+"v").text for c in root.iter(S+"c") if c.get("t")=="n"}
            self.assertEqual(numbers["A3"],"123456789012.344")
            self.assertEqual(numbers["A4"],"123456789012.346")
        workbook=load_workbook(BytesIO(before.xlsx))
        self.assertEqual(workbook["Date"]["B5"].value,str(F(1,2**127)))
        self.assertEqual(x.build_xlsx(replace(data,rows=((F(1,2**128),),))),x.Refused("NUMBER"))
