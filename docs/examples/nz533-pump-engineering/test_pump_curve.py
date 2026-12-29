"""Independent numerical and format oracles, no computation mocks."""
import csv
from dataclasses import replace
import math
import unittest
import xml.etree.ElementTree as ET

from pump_curve import Parameters, curve, csv_text, svg_text, report_text, parse_args, sensitivity


GOLDEN = (
    (0.0, 8.0, 0.0, 0.0),
    (0.5, 8.142811851951798, 11.072391985987757, 17.03444920921193),
    (1.0, 8.571247407807192, 23.309935887902054, 35.861439827541616),
    (1.5, 9.285306667566184, 37.87778362166943, 58.27351326410681),
    (2.0, 10.28498963122877, 55.94108710321641, 86.06321092802524),
)


def independent(p, q):
    flow = q / 3600
    head = p.hstatic + (p.friction*p.length/p.diameter+p.sum_k)*8*flow**2/(math.pi**2*9.81*p.diameter**4)
    ph = p.density*9.81*flow*head
    return head, ph, ph/p.efficiency


class PumpCurveTests(unittest.TestCase):
    def assert_triplet(self, actual, expected):
        for a, b in zip(actual, expected):
            self.assertTrue(math.isclose(a, b, rel_tol=1e-12, abs_tol=1e-12), (a, b))

    def test_literal_five_points(self):
        rows = curve()
        self.assertEqual(len(rows), 5)
        for row, (q, *expected) in zip(rows, GOLDEN):
            self.assertEqual(row.q_m3_h, q)
            self.assert_triplet((row.head_m, row.hydraulic_w, row.shaft_w), expected)

    def test_independent_closed_form(self):
        for p in (Parameters(), Parameters(12, .032, 45, .03, 7, .8, 1000, 4, 17)):
            for row in curve(p):
                self.assert_triplet((row.head_m, row.hydraulic_w, row.shaft_w), independent(p, row.q_m3_h))

    def test_monotonic_loss_and_power(self):
        rows = curve(Parameters(points=101))
        for a, b in zip(rows, rows[1:]):
            for name in ("friction_head_m", "minor_head_m", "head_m", "hydraulic_w", "shaft_w"):
                self.assertLess(getattr(a, name), getattr(b, name))

    def test_quadratic_losses(self):
        a, b = curve()[2], curve()[-1]
        self.assertAlmostEqual(b.friction_head_m, 4*a.friction_head_m)
        self.assertAlmostEqual(b.minor_head_m, 4*a.minor_head_m)
        self.assertAlmostEqual(b.head_m-8, 4*(a.head_m-8))

    def test_six_sensitivity_cases(self):
        p = Parameters()
        rows = sensitivity(p)
        self.assertEqual([(d,f) for d,f,_ in rows], [(d,f) for d in (.025,.032) for f in (.02,.025,.03)])
        for d,f,row in rows:
            self.assert_triplet((row.head_m,row.hydraulic_w,row.shaft_w), independent(replace(p,diameter=d,friction=f),2))
        for a,b in zip(rows[:3],rows[3:]):
            self.assertGreater(a[2].head_m,b[2].head_m)
            self.assertGreater(a[2].shaft_w,b[2].shaft_w)
        for a,b,c in (rows[:3],rows[3:]):
            self.assertLess(a[2].head_m,b[2].head_m)
            self.assertLess(b[2].head_m,c[2].head_m)

    def test_efficiency_only_changes_shaft(self):
        a = curve()[-1]
        b = curve(Parameters(efficiency=.8))[-1]
        self.assertEqual(a.head_m,b.head_m)
        self.assertEqual(a.hydraulic_w,b.hydraulic_w)
        self.assertAlmostEqual(a.shaft_w*.65,b.shaft_w*.8)

    def test_density_only_changes_power(self):
        a = curve()[-1]
        b = curve(Parameters(density=1000))[-1]
        self.assertEqual(a.head_m,b.head_m)
        self.assertAlmostEqual(b.hydraulic_w/a.hydraulic_w,1000/998)

    def test_zero_flow(self):
        for row in curve(Parameters(qmax=0)):
            self.assertEqual((row.q_m3_h,row.velocity_m_s,row.friction_head_m,row.minor_head_m,row.head_m,row.hydraulic_w,row.shaft_w),(0,0,0,0,8,0,0))

    def test_zero_losses(self):
        rows = curve(Parameters(length=0,sum_k=0,efficiency=1))
        self.assertTrue(all(r.head_m==8 and r.shaft_w==r.hydraulic_w for r in rows))

    def test_invalid_finite_ranges(self):
        for name, values in {"diameter":(0,-1,.0009,5.1),"efficiency":(0,-.1,1.01),
                             "length":(-1,10001),"qmax":(-1,1001),"friction":(-1,1.01),
                             "sum_k":(-1,1001),"hstatic":(-1,1001),"density":(899,1101)}.items():
            for value in values:
                with self.subTest(name=name,value=value), self.assertRaises(ValueError):
                    curve(replace(Parameters(),**{name:value}))

    def test_nan_inf_bool_and_wrong_type(self):
        for name in ("hstatic","diameter","length","friction","sum_k","efficiency","density","qmax"):
            for value in (float("nan"),float("inf"),float("-inf"),True,"1",None,10**500):
                with self.subTest(name=name,value=type(value)), self.assertRaises(ValueError):
                    curve(replace(Parameters(),**{name:value}))
        with self.assertRaises(ValueError):
            curve({})

    def test_points_bounds(self):
        for points in (-1,0,1,102,2.0,True):
            with self.assertRaises(ValueError):
                curve(Parameters(points=points))
        self.assertEqual(len(curve(Parameters(points=2))),2)
        self.assertEqual(len(curve(Parameters(points=101))),101)

    def test_cli_exact_parameters(self):
        mode,p = parse_args(["report","--hstatic","12","--diameter",".032","--length","45","--friction",".03","--sum-k","7","--efficiency",".8","--density","1000","--qmax","4","--points","17"])
        self.assertEqual(mode,"report")
        self.assertEqual(p,Parameters(12,.032,45,.03,7,.8,1000,4,17))

    def test_cli_refusals(self):
        for args in ([],["bad"],["csv","/tmp/x"],["csv","--unknown","1"],
                     ["csv","--qmax","1","--qmax","2"],["csv","--qmax","NaN"],
                     ["svg","--diameter","Inf"],["report","--points","2.0"],
                     ["csv","--length","-1"],["csv","--qmax","1e3"],
                     ["csv","--diameter","file:///tmp/x"],["csv","--points","1000"],
                     ["csv","--density","９９８"],["csv","--qmax","1"*33]):
            with self.subTest(args=args), self.assertRaises(ValueError):
                parse_args(args)

    def test_csv_schema_and_numbers(self):
        raw = csv_text(Parameters())
        self.assertTrue(raw.endswith("\n"))
        rows = list(csv.DictReader(raw.splitlines()))
        self.assertEqual(len(rows),5)
        self.assertEqual(set(rows[0]),{"q_m3_h","velocity_m_s","friction_head_m","minor_head_m","head_m","hydraulic_w","shaft_w"})
        for row,(q,h,ph,ps) in zip(rows,GOLDEN):
            self.assertEqual(float(row["q_m3_h"]),q)
            for name,v in (("head_m",h),("hydraulic_w",ph),("shaft_w",ps)):
                self.assertTrue(math.isclose(float(row[name]),v,rel_tol=1e-10,abs_tol=1e-12))

    def test_svg_safe_geometry_and_axes(self):
        raw = svg_text(Parameters())
        ns = "{http://www.w3.org/2000/svg}"
        root = ET.fromstring(raw)
        self.assertEqual(root.tag,ns+"svg")
        self.assertEqual(len(root.findall(".//"+ns+"polyline")),2)
        self.assertEqual(len(root.findall(".//"+ns+"circle")),10)
        self.assertIn("Înălțime totală H (m)",raw)
        self.assertIn("Putere la arbore P (W)",raw)
        self.assertEqual(raw.count("Debit Q (m³/h)"),2)
        for el in root.iter():
            self.assertIn(el.tag.removeprefix(ns),{"svg","title","desc","rect","g","text","path","polyline","circle"})
            self.assertFalse(any(k.lower().startswith("on") or "href" in k for k in el.attrib))
        self.assertEqual(raw.count("http"),1)

    def test_report_and_sensitivity(self):
        raw = report_text(Parameters())
        self.assertIn("MODEL_ASSUMPTIONS_NOT_MEASURED",raw)
        self.assertIn("86.063210928",raw)
        self.assertIn("NPSH",raw)
        self.assertIn("nu putere electrică",raw)
        self.assertEqual(raw.count("https://"),2)
        self.assertEqual(raw.count("| 0.032 |"),3)

    def test_output_bound_and_degenerate_plot(self):
        p = Parameters(1000,.001,10000,1,1000,.01,1100,1000,101)
        for formatter in (csv_text,svg_text,report_text):
            a = formatter(p)
            self.assertEqual(a,formatter(p))
            self.assertLessEqual(len(a.encode("utf-8")),65536)
        self.assertIsNotNone(ET.fromstring(svg_text(Parameters(qmax=0,hstatic=0))))

if __name__ == "__main__":
    unittest.main(verbosity=2)
