"""Pure rendered artifacts, synthetic telemetry and exact independent checks."""
import hashlib
from fractions import Fraction as F
import unittest
from unittest.mock import patch
from xml.etree import ElementTree as ET
import battery_telemetry as b
import battery_telemetry_report as r
from test_battery_telemetry import csv, ROWS

NS="{http://www.w3.org/2000/svg}"


class ReportTests(unittest.TestCase):
    def assert_safe(self,svg):
        doc=ET.fromstring(svg)
        self.assertEqual(doc.tag,NS+"svg")
        permitted={
            "svg":{"width","height","viewBox"},"title":set(),"desc":set(),
            "rect":{"x","y","width","height","fill"},
            "line":{"x1","y1","x2","y2","stroke","stroke-dasharray"},
            "text":{"x","y","font-size","fill","text-anchor"},
            "polyline":{"points","fill","stroke","stroke-width"},
        }
        for item in doc.iter():
            self.assertTrue(item.tag.startswith(NS))
            tag=item.tag[len(NS):];self.assertIn(tag,permitted)
            self.assertLessEqual(set(item.attrib),permitted[tag])
            for name,value in item.attrib.items():
                self.assertNotIn("url",value.lower());self.assertNotIn(":",value)
                if name=="points":
                    self.assertRegex(value,r"^[0-9]+,[0-9]+(?: [0-9]+,[0-9]+)+$")
                elif name in {"fill","stroke"}:
                    self.assertRegex(value,r"^(?:none|#[0-9a-f]{6})$")
                elif name=="text-anchor":
                    self.assertEqual(value,"end")
                else:
                    self.assertRegex(value,r"^[0-9]+(?: [0-9]+)*$")
        for forbidden in ("<script","<foreignObject","href=", "onclick=", "<html","<!DOCTYPE","<!ENTITY","<image"):
            self.assertNotIn(forbidden,svg)
        self.assertLessEqual(len(svg.encode("utf-8")),r.MAX_SVG_BYTES)
        return doc

    def test_one_parse_metrics_and_same_domain_cumulative_energy(self):
        raw=csv(*ROWS)
        with patch.object(r,"_analyze_csv_bytes",wraps=b._analyze_csv_bytes) as parser:
            out=r.build_analysis_report(raw)
            parser.assert_called_once()
        self.assertEqual(out.metrics,b.analyze_csv_bytes(raw))
        self.assertEqual(out.source_sha256,hashlib.sha256(raw).hexdigest())
        self.assertEqual(out.plotted_samples,3)
        doc=self.assert_safe(out.svg)
        polylines=doc.findall(NS+"polyline")
        self.assertEqual(len(polylines),4)
        # actual irregular time: t=10,70,190 -> pixels x150,350,750.
        for poly in polylines:
            points=[tuple(map(int,p.split(","))) for p in poly.attrib["points"].split()]
            self.assertEqual([x for x,y in points],[150,350,750])
        integral,counter=polylines[-2:]
        # shared y-axis 0..1.4Wh, endpoint device delta=1.4 and integral=1.35.
        self.assertEqual(integral.attrib["points"].split()[-1],"750,454")
        self.assertEqual(counter.attrib["points"].split()[-1],"750,450")
        self.assertIn("| Energie (Wh) | 50 | 51.4 | 1.4 | 1.35 |",out.markdown)
        self.assertIn("| Sarcină (Ah) | 5 | 5.12 | 0.12 | 7/60 (aprox. 0.116667) |",out.markdown)
        self.assertIn(out.source_sha256,out.markdown)
        self.assertNotIn("DESCARCARE",out.markdown+out.svg)

    def test_zero_range_and_fractional_nonzero_time(self):
        out=r.build_analysis_report(csv(b"10.000000001,12,0,0,8,90,TEST",
                                         b"10.000000002,12,0,0,8,90,AVERTIZARE"))
        doc=self.assert_safe(out.svg)
        self.assertEqual(out.metrics.duration_seconds,F(1,10**9))
        self.assertEqual(out.metrics.integrated_wh,0)
        for node in doc.findall(NS+"polyline"):
            points=[p.split(",") for p in node.attrib["points"].split()]
            self.assertEqual([p[0] for p in points],["150","750"])
            self.assertEqual(points[0][1],points[1][1])
        self.assertIn("10.000000001 s",out.svg)
        self.assertNotIn("AVERTIZARE",out.markdown+out.svg)
        self.assertNotIn("TEST",out.markdown+out.svg)

    def test_malformed_input_no_hash_or_artifacts(self):
        for raw in (csv(*ROWS,b"200,12,0,0,0,0,OK"),csv(ROWS[0],b"70,12,=1,36,5,50,OK"),
                    csv(ROWS[0],b"70,12,1,36,5,50,<script>"),b"x"*(b.MAX_BYTES+1)):
            with self.subTest(raw_len=len(raw)),patch.object(r,"_svg") as svg,patch.object(r,"_markdown") as md,patch.object(r,"sha256") as digest:
                self.assertEqual(r.build_analysis_report(raw),b.analyze_csv_bytes(raw))
                svg.assert_not_called();md.assert_not_called();digest.assert_not_called()

    def test_long_series_bounded_endpoints_and_global_extrema(self):
        rows=[f"{i},1,1,1,0,0,OK".encode() for i in range(2500)]
        rows[777]=b"777,99,1,1,0,0,OK"
        rows[779]=b"779,1,99,1,0,0,OK"
        missing=b.MAX_BYTES-len(csv(*rows))
        self.assertGreater(missing,0)
        for i,row in enumerate(rows):
            if not missing:
                break
            fields=row.split(b",");add=min(12-len(fields[1]),missing)
            fields[1]=b"0"*add+fields[1]
            rows[i]=b",".join(fields);missing-=add
        self.assertEqual(missing,0)
        raw=csv(*rows)
        self.assertEqual(len(raw),b.MAX_BYTES)
        out=r.build_analysis_report(raw)
        self.assertEqual(out.metrics.rows,2500)
        self.assertLessEqual(out.plotted_samples,r.MAX_PLOT_POINTS)
        self.assertLess(out.plotted_samples,out.metrics.rows)
        doc=self.assert_safe(out.svg)
        for idx,node in enumerate(doc.findall(NS+"polyline")):
            points=[tuple(map(int,p.split(","))) for p in node.attrib["points"].split()]
            self.assertEqual(len(points),out.plotted_samples)
            self.assertEqual((points[0][0],points[-1][0]),(150,750))
            if idx<2:self.assertIn(34+idx*190+36,[y for x,y in points])
        self.assertLessEqual(len(out.markdown.encode("utf-8")),r.MAX_MARKDOWN_BYTES)
        self.assertEqual(out,r.build_analysis_report(raw))
        self.assertEqual(r.build_analysis_report(raw+b"\n"),b.Invalid("SIZE"))

    def test_max_numeric_domain_safe_exact_metrics(self):
        raw=csv(b"0,999999999999.999999999,0,0,0,0,OK",
                b"999999999999.999999999,0,999999999999.999999999,999999999999.999999999,0,0,OK")
        out=r.build_analysis_report(raw)
        self.assertEqual(out.metrics,b.analyze_csv_bytes(raw))
        self.assert_safe(out.svg)
        self.assertIn("~",out.svg)
        self.assertLessEqual(len(out.markdown.encode("utf-8")),r.MAX_MARKDOWN_BYTES)

    def test_first_warning_timestamp_and_marker_only_logger_observation(self):
        raw=csv(ROWS[0],ROWS[1].replace(b"DESCARCARE",b"AVERTIZARE"),
                ROWS[2].replace(b"STOPPED",b"AVERTIZARE"))
        out=r.build_analysis_report(raw)
        self.assertEqual(out.metrics,b.analyze_csv_bytes(raw))
        self.assertEqual(out.first_warning_seconds,F(70))
        self.assertIn("Prima avertizare observată în jurnal: 70 s.",out.markdown)
        doc=self.assert_safe(out.svg)
        markers=[line for line in doc.findall(NS+"line") if line.get("stroke-dasharray")]
        self.assertEqual(len(markers),3)
        self.assertTrue(all(m.get("x1")==m.get("x2")=="350" for m in markers))
        self.assertNotIn("AVERTIZARE",out.markdown+out.svg)
        absent=r.build_analysis_report(csv(*ROWS))
        self.assertIsNone(absent.first_warning_seconds)
        self.assertNotIn("stroke-dasharray",absent.svg)
