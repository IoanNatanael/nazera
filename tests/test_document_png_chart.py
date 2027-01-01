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
        self.assertEqual(p.sha256,"711c62cd00210c6a48b051921fd61550a33cebd0b34e08b2b4ef9a8e9425a216")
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

    def test_dense_marker_selection_preserves_all_geometry_and_extrema(self):
        points=tuple((F(i), F(1000) if i==211 else F(-100) if i==313 else F(i,113))
                     for i in range(510))
        indices=png._marker_indices(points)
        self.assertLessEqual(len(indices),18)
        self.assertEqual(indices,png._marker_indices(points))
        self.assertTrue({0,509,211,313}.issubset(indices))
        pixels=png._series_pixels(points,172,1350,162,704,F(0),F(509),F(-100),F(1000))
        self.assertEqual(len(pixels),510)
        self.assertEqual(pixels[211][1],162);self.assertEqual(pixels[313][1],704)
        self.assertTrue(all(172<=x<=1350 and 162<=y<=704 for x,y in pixels))

    def test_readable_ticks_nonterminating_and_close_domain(self):
        self.assertEqual(png._png_tick(F(1,3)),"~0.333333")
        self.assertEqual(png._png_tick(F(7,20)),"0.35")
        self.assertNotIn("/",png._png_tick(F(4115,2263)))
        labels=png._axis_labels(F(0),F(7,5))
        self.assertEqual(tuple(i for i,_ in labels),(0,1,2,3,4))
        self.assertEqual(labels[2],(2,"0.7"))
        narrow=png._axis_labels(F(10**18,10**9),F(10**18+1,10**9))
        self.assertLessEqual(len(narrow),2)
        self.assertTrue(all(len(t)<=14 and "/" not in t for _,t in narrow))

    def test_actual_dense_510_points_with_fraction_endpoint(self):
        self.clean()
        c=dense_chart()
        a=png.build_png(c)
        self.assertIs(type(a),png.PngResult)
        self.assertEqual(a,png.build_png(c))
        from PIL import Image
        im=Image.open(BytesIO(a.png));im.load()
        self.assertEqual((im.size,im.mode),((1400,900),"RGB"))
        colors=im.getcolors(maxcolors=1400*900)
        self.assertTrue(any(color==png._COLORS[0] for _,color in colors))
        self.assertTrue(any(color==png._COLORS[1] for _,color in colors))
        self.assertEqual(im.getpixel((0,0)),(255,255,255))


def dense_chart():
    # Entirely synthetic, deliberately irregular density and rational domain.
    points=tuple(d.ChartPoint(i*3,F(i*7,113)+F(i%31,101)) for i in range(510))
    return d.LineChart("Evoluție sintetică densă","Timp","s","Energie","Wh",
                       (d.ChartSeries("Serie cu 510 probe",points),
                        d.ChartSeries("Referință sintetică",(d.ChartPoint(0,0),
                            d.ChartPoint(1527,F(4115,2263))))))
