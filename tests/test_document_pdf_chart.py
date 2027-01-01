"""Synthetic vector charts in the exact isolated D1 PDF host."""
from dataclasses import replace
from fractions import Fraction as F
from io import BytesIO
import unittest
from unittest.mock import patch
import document_pdf_report as d
from test_document_pdf_report import sample


def chart():
    return d.LineChart("Evoluție sintetică", "Timp observat", "s", "Energie", "Wh",
        (d.ChartSeries("Calcul integral",(d.ChartPoint(10,0),d.ChartPoint(70,F(1,2)),d.ChartPoint(190,F(27,20)))),
         d.ChartSeries("Diferență contor",(d.ChartPoint(10,0),d.ChartPoint(190,F(7,5))))))


class ChartTests(unittest.TestCase):
    def reader(self,result):
        from pypdf import PdfReader
        self.assertIs(type(result),d.PdfResult)
        return PdfReader(BytesIO(result.pdf),strict=True)

    def test_exact_unchanged_no_chart_bytes_and_deterministic_pdf(self):
        base=d.build_pdf(sample())
        self.assertIs(type(base),d.PdfResult)
        self.assertEqual(base.sha256,"2d4b8596c0f30e0b1478bc7de0ea42f0a2da3713491826b20a337f6578f1f71e")
        self.assertEqual(base,d.build_pdf(sample(),charts=()))
        a=d.build_pdf(sample(),charts=(chart(),))
        self.assertIs(type(a),d.PdfResult)
        self.assertEqual(a,d.build_pdf(sample(),charts=(chart(),)))
        self.assertNotEqual(a.sha256,base.sha256)

    def test_exact_geometry_irregular_x_and_shared_y(self):
        result=d.build_pdf(sample(),charts=(chart(),))
        reader=self.reader(result)
        page=next(p for p in reader.pages if "Evoluție sintetică" in p.extract_text())
        text=page.extract_text()
        for value in ("Timp observat (s)","Energie (Wh)","Calcul integral","Diferență contor",
                      "Limite exacte X: 10 .. 190; Y: 0 .. 7/5"):
            self.assertIn(value,text)
        # Actual PDF path commands; normalized irregular x: 10,70,190.
        ops=page.get_contents().operations
        paths=[];current=[]
        for operands,op in ops:
            if op==b"m":current=[tuple(map(float,operands))]
            elif op==b"l":current.append(tuple(map(float,operands)))
            elif op==b"S" and current:
                paths.append(current);current=[]
        first=next(p for p in paths if len(p)==3)
        second=next(p for p in paths if len(p)==2 and
                    abs(p[0][0]-first[0][0])<0.01 and abs(p[-1][0]-first[-1][0])<0.01
                    and p[-1][1]>first[-1][1])
        self.assertAlmostEqual((first[1][0]-first[0][0])/(first[-1][0]-first[0][0]),1/3,places=5)
        self.assertAlmostEqual((first[-1][1]-first[0][1])/(second[-1][1]-second[0][1]),27/28,places=5)
        for path in (first,second):
            self.assertTrue(all(50<=x<=float(page.mediabox.width)-50 and 57<=y<=float(page.mediabox.height)-50 for x,y in path))
        for p in reader.pages:self.assertNotIn("/Annots",p)
        self.assertNotIn("/OpenAction",reader.root_object)
        self.assertNotIn("/AcroForm",reader.root_object)
        from pypdf.generic import DictionaryObject,ArrayObject,IndirectObject
        forbidden={"/AA","/OpenAction","/AcroForm","/Names","/JavaScript",
                   "/JS","/URI","/Launch","/EmbeddedFiles","/Annots","/RichMedia"}
        seen=set()
        def visit(obj):
            if isinstance(obj,IndirectObject):
                key=(obj.idnum,obj.generation)
                if key in seen:return
                seen.add(key);visit(obj.get_object())
            elif isinstance(obj,DictionaryObject):
                self.assertFalse(forbidden.intersection(obj.keys()))
                self.assertNotEqual(obj.get("/Subtype"),"/Image")
                for value in obj.values():visit(value)
            elif isinstance(obj,ArrayObject):
                for value in obj:visit(value)
        visit(reader.trailer)
        self.assertIn("1.4",text)

    def test_flat_zero_negative_and_narrow_exact_bounds(self):
        c=chart()
        flat=replace(c,series=(d.ChartSeries("Zero",(d.ChartPoint(-3,0),d.ChartPoint(0,0))),))
        narrow=replace(c,title="Interval îngust",series=(d.ChartSeries("Date exacte",
            (d.ChartPoint(F(10**18,10**9),F(-1,3)),
             d.ChartPoint(F(10**18+1,10**9),F(-1,3)))),))
        out=d.build_pdf(sample(),charts=(flat,narrow))
        reader=self.reader(out);text=" ".join(p.extract_text() for p in reader.pages)
        self.assertIn("Limite exacte X: -3 .. 0; Y: 0 .. 0",text)
        self.assertIn("1000000000000000001/1000000000",text.replace("\n",""))
        self.assertIn("Y: -1/3 .. -1/3",text)
        self.assertLessEqual(len(out.pdf),d.MAX_PDF_BYTES)

    def test_bounds_and_malformed_refuse_before_renderer(self):
        c=chart();series=c.series[0]
        def points(*pts):return replace(c,series=(replace(series,points=pts),))
        bad=([],(c,)*4,(replace(c,x_unit=""),),(replace(c,title="https://invalid"),),
             (replace(c,series=(series,series)),),
             (points(d.ChartPoint(0,0),d.ChartPoint(0,1)),),
             (points(d.ChartPoint(0,0),d.ChartPoint(1,float("nan"))),),
             (points(d.ChartPoint(0,0),d.ChartPoint(1,float("inf"))),),
             (points(d.ChartPoint(0,0),d.ChartPoint(True,1)),),
             (points(d.ChartPoint(0,0),d.ChartPoint(1,10**13)),),
             (points(d.ChartPoint(0,0),d.ChartPoint(1,F(1,2**129))),),
             (replace(c,series=(replace(series,points=tuple(d.ChartPoint(i,0) for i in range(513))),)),),
             (replace(c,series=(replace(series,points=tuple(d.ChartPoint(i,0) for i in range(300))),
                 d.ChartSeries("Altă serie",tuple(d.ChartPoint(i,0) for i in range(213))))),))
        with patch.object(d,"_renderer") as renderer:
            for charts in bad:
                with self.subTest(charts_type=type(charts)):
                    self.assertIs(type(d.build_pdf(sample(),charts=charts)),d.Refused)
            renderer.assert_not_called()

    def test_exact_point_cap_three_charts_and_page_limit(self):
        c=replace(chart(),series=(d.ChartSeries("Serie limită",tuple(d.ChartPoint(i,i%100) for i in range(512))),))
        out=d.build_pdf(sample(True),charts=(c,c,c))
        reader=self.reader(out)
        self.assertLessEqual(out.pages,d.MAX_PAGES)
        self.assertEqual(sum(p.extract_text().count("Serie limită") for p in reader.pages),3)
        self.assertLessEqual(len(out.pdf),d.MAX_PDF_BYTES)
        with patch.object(d,"MAX_PAGES",1):
            self.assertEqual(d.build_pdf(sample(),charts=(c,c,c)),d.Refused("LIMIT"))
