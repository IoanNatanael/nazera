"""Actual synthetic PNG bytes and exact existing PDF geometry parity."""
from dataclasses import replace
from fractions import Fraction as F
from io import BytesIO
import os
import sys
import unittest
from unittest.mock import patch
import zlib

import document_pdf_report as d
import document_png_chart as png
from test_document_pdf_chart import chart
from test_document_pdf_report import sample


class PngChartTests(unittest.TestCase):
    def clean(self):
        self.enterContext(patch.object(sys,"path",list(d._CLEAN_PATH)))

    def test_exact_pdf_bytes_unchanged(self):
        self.clean()
        self.assertEqual(d.build_pdf(sample()).sha256,
                         "2d4b8596c0f30e0b1478bc7de0ea42f0a2da3713491826b20a337f6578f1f71e")
        self.assertEqual(d.build_pdf(sample(),charts=(chart(),)).sha256,
                         "5452567e53b49819cde84121e253db7e9ce7617163b3660ac1ec1e76828711c7")

    def test_actual_png_deterministic_geometry_and_independent_decode(self):
        self.clean()
        p=png.build_png(chart())
        self.assertIs(type(p),png.PngResult)
        self.assertEqual(p,png.build_png(chart()))
        self.assertEqual(p.sha256,"c9df5f5d39087cc327ecc1f1ce4daca41628a003feac56cb1db67bc8f8025bec")
        self.assertLessEqual(len(p.png),png.MAX_PNG_BYTES)
        self.assertNotIn("PIL.PngImagePlugin",sys.modules)
        self.assertNotIn("PIL.ImageMath",sys.modules)
        from PIL import Image
        im=Image.open(BytesIO(p.png));im.load()
        self.assertEqual((im.format,im.mode,im.size),("PNG","RGB",(1400,900)))
        self.assertEqual(im.getpixel((565,510)),png._COLORS[0])
        self.assertEqual(im.getpixel((1350,162)),png._COLORS[1])
        self.assertEqual(im.info,{})

    def test_flat_negative_narrow_and_exact_point_cap(self):
        self.clean()
        c=chart()
        flat=replace(c,series=(d.ChartSeries("Zero",(d.ChartPoint(-3,0),d.ChartPoint(0,0))),))
        narrow=replace(c,series=(d.ChartSeries("Date exacte",(d.ChartPoint(F(10**18,10**9),F(-1,3)),
                         d.ChartPoint(F(10**18+1,10**9),F(-1,3)))),))
        cap=replace(c,series=(d.ChartSeries("Serie limită",tuple(d.ChartPoint(i,i%100) for i in range(512))),))
        for value in (flat,narrow,cap):
            self.assertIs(type(png.build_png(value)),png.PngResult)
        pts,xmin,xmax,ymin,ymax=d._chart_geometry(narrow)
        self.assertEqual(d._chart_normalize(*pts[0][0],xmin,xmax,ymin,ymax),(F(0),F(1,2)))

    def test_invalid_refused_before_renderer(self):
        c=chart();s=c.series[0]
        bad=(None,replace(c,title="https://invalid"),replace(c,x_unit=""),replace(c,title="Emoji 😀"),
             replace(c,series=(replace(s,points=(d.ChartPoint(0,0),d.ChartPoint(1,float("nan")))),)),
             replace(c,series=(replace(s,points=(d.ChartPoint(0,0),d.ChartPoint(0,1))),)),
             replace(c,series=(replace(s,points=tuple(d.ChartPoint(i,0) for i in range(513))),)))
        with patch.object(png,"_renderer") as render:
            for x in bad:self.assertIs(type(png.build_png(x)),d.Refused)
            render.assert_not_called()

    def test_host_ambient_and_dependency_drift_refused_without_pillow(self):
        self.clean()
        with patch.dict(os.environ,{"PILLOW_ALIGNMENT":"64"}):
            self.assertEqual(png.build_png(chart()),d.Refused("HOST"))
        with patch.object(png,"_PILLOW_DIGEST","0"*64):
            self.assertEqual(png.build_png(chart()),d.Refused("DEPENDENCY"))
        self.assertNotIn("PIL",sys.modules)

    def test_png_structure_mutations_refused(self):
        pixels=bytes(png.WIDTH*png.HEIGHT*3)
        rows=b"".join(b"\0"+pixels[i:i+png.WIDTH*3] for i in range(0,len(pixels),png.WIDTH*3))
        raw=png._encode(pixels)
        for bad in (raw+b"trailing",raw[:-1],raw[:33]+png._chunk(b"tEXt",b"data")+raw[33:]):
            with self.assertRaises(d._Refusal):png._verify(bad,rows)
        mutant=bytearray(raw);mutant[29]^=1
        with self.assertRaises(d._Refusal):png._verify(bytes(mutant),rows)

    def test_exact_allowed_glyphs_in_both_pinned_fonts(self):
        self.clean()
        from fontTools.ttLib import TTFont
        for font_bytes in png._font_bytes():
            cmap=TTFont(BytesIO(font_bytes)).getBestCmap()
            self.assertTrue(all(ord(c) in cmap and cmap[ord(c)]!=".notdef" for c in png._ALLOWED))
