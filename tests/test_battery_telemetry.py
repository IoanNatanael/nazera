"""Synthetic discharge telemetry only; independent arithmetic oracles."""
import unittest
from fractions import Fraction as F
import battery_telemetry as b

H=b.HEADER.encode()
ROWS=(b"10,12,1,10,5,50,RUNNING",
      b"70,12.1,3,36,5.04,50.4,DESCARCARE",
      b"190,11.8,2,22,5.12,51.4,STOPPED")


def csv(*rows,sep=b"\n",ending=True):
    return sep.join((H,)+rows)+(sep if ending else b"")


class TelemetryTests(unittest.TestCase):
    def test_irregular_sampling_independent_area_and_counter_deltas(self):
        r=b.analyze_csv_bytes(csv(*ROWS))
        self.assertIs(type(r),b.Report)
        self.assertEqual((r.rows,r.start_seconds,r.end_seconds,r.duration_seconds),
                         (3,F(10),F(190),F(180)))
        self.assertEqual(r.sample_interval_seconds,b.Range(F(60),F(120)))
        self.assertEqual(r.mean_interval_seconds,F(90))
        self.assertEqual(r.voltage_v,b.Range(F("11.8"),F("12.1")))
        self.assertEqual(r.current_a,b.Range(F(1),F(3)))
        self.assertEqual(r.reported_power_w,b.Range(F(10),F(36)))
        # Independent area as rectangle plus signed triangular change, in
        # amp-seconds and watt-seconds; not the implementation's endpoint sum.
        ah=(60*1+F(60*2,2)+120*3-F(120,2))/3600
        wh=(60*10+F(60*26,2)+120*36-F(120*14,2))/3600
        self.assertEqual(r.integrated_ah,ah)
        self.assertEqual(r.integrated_wh,wh)
        self.assertEqual(r.counter_ah,b.Counter(F(5),F("5.12"),F(".12")))
        self.assertEqual(r.counter_wh,b.Counter(F(50),F("51.4"),F("1.4")))
        self.assertNotEqual(r.integrated_ah,r.counter_ah.delta)
        self.assertNotEqual(r.integrated_wh,r.counter_wh.delta)
        self.assertEqual(r.status_counts,(("DESCARCARE",1),("RUNNING",1),("STOPPED",1)))

    def test_exact_fractional_seconds_nonzero_start_and_zero_current(self):
        r=b.analyze_csv_bytes(csv(b"100.000000001,12,0,0,7,9,OK",
                                  b"100.000000002,12,0,0,7,9,OPRIT"))
        self.assertEqual(r.duration_seconds,F(1,10**9))
        self.assertEqual(r.integrated_ah,0);self.assertEqual(r.integrated_wh,0)
        self.assertEqual(r.counter_ah.delta,0);self.assertEqual(r.counter_wh.delta,0)

    def test_supported_framings_no_normalization_guess(self):
        expected=b.analyze_csv_bytes(csv(*ROWS))
        for sep in (b"\n",b"\r\n"):
            for ending in (True,False):
                self.assertEqual(b.analyze_csv_bytes(csv(*ROWS,sep=sep,ending=ending)),expected)
        self.assertEqual(b.analyze_csv_bytes(csv(*ROWS).replace(b"\n",b"\r\n",1)),
                         b.Invalid("FRAMING"))
        self.assertEqual(b.analyze_csv_bytes(csv(*ROWS,sep=b"\r")),b.Invalid("FRAMING"))
        self.assertEqual(b.analyze_csv_bytes(b"\xef\xbb\xbf"+csv(*ROWS)),b.Invalid("HEADER"))

    def test_shape_invalid_never_partial_report(self):
        for raw,reason in ((bytearray(csv(*ROWS)),"INPUT_TYPE"),(b"","SIZE"),
                           (b"\xff"+csv(*ROWS),"ENCODING"),(csv(ROWS[0]),"ROW_COUNT"),
                           (b"Time,V,A,W,Ah,Wh,Status\n"+b"\n".join(ROWS),"HEADER"),
                           (csv(ROWS[0],b"70,12,3,36,5.04,50.4"),"FIELD_COUNT"),
                           (csv(ROWS[0],b""),"FRAMING")):
            with self.subTest(reason=reason):
                r=b.analyze_csv_bytes(raw);self.assertIs(type(r),b.Invalid)
                self.assertEqual(r.reason,reason)

    def test_number_formula_and_status_injection(self):
        for bad in (b"-1",b"+1",b"=1+1",b"@SUM(1)",b"1e2",b"NaN",b"inf",
                    b"1.0000000001",b"1234567890123",b" 1",b"1 ",b".5",b"1."):
            with self.subTest(bad=bad):
                row=b",".join((b"70",b"12",bad,b"36",b"5.04",b"50.4",b"OK"))
                self.assertEqual(b.analyze_csv_bytes(csv(ROWS[0],row)),b.Invalid("NUMBER",2))
        for status in (b"CHARGING",b"=CMD",b"@foo",b"arbitrary"):
            row=b"70,12,3,36,5.04,50.4,"+status
            self.assertEqual(b.analyze_csv_bytes(csv(ROWS[0],row)),b.Invalid("STATUS",2))
        for row in (b'70,12,3,36,5.04,50.4,"OK"',b"70,12,3,36,5.04,50.4,OK\x00",
                    b'70,12,3,36,5.04,50.4,"OK\nSTOPPED"'):
            r=b.analyze_csv_bytes(csv(ROWS[0],row))
            self.assertIs(type(r),b.Invalid)
            self.assertEqual(r.reason,"FRAMING")

    def test_time_and_counter_order_refuse_reset_and_duplicates(self):
        for row,reason in ((b"10,12,3,36,5.04,50.4,OK","TIME_ORDER"),
                           (b"9.9,12,3,36,5.04,50.4,OK","TIME_ORDER"),
                           (b"70,12,3,36,4.99,50.4,OK","COUNTER_ORDER"),
                           (b"70,12,3,36,5.04,49.9,OK","COUNTER_ORDER")):
            self.assertEqual(b.analyze_csv_bytes(csv(ROWS[0],row)),b.Invalid(reason,2))

    def test_caps_and_max_numeric_domain(self):
        self.assertEqual(b.analyze_csv_bytes(b"x"*(b.MAX_BYTES+1)),b.Invalid("SIZE"))
        self.assertEqual(b.analyze_csv_bytes(H+b"\n"*(b.MAX_ROWS+2)),
                         b.Invalid("ROW_COUNT"))
        self.assertEqual(b.analyze_csv_bytes(csv(ROWS[0],b"x"*(b.MAX_ROW_CHARS+1))),
                         b.Invalid("FRAMING",2))
        r=b.analyze_csv_bytes(csv(b"0,999999999999.999999999,0,0,0,0,OK",
            b"999999999999.999999999,0,999999999999.999999999,999999999999.999999999,0,0,OK"))
        n=F("999999999999.999999999")
        self.assertEqual(r.integrated_ah,n*n/7200)
        self.assertEqual(r.integrated_wh,n*n/7200)

    def test_status_exact_unicode_and_nonnegative_each_field(self):
        row="70,0,0,0,5,50,DESCĂRCARE".encode()
        r=b.analyze_csv_bytes(csv(ROWS[0],row))
        self.assertIn(("DESCĂRCARE",1),r.status_counts)
        fields=row.split(b",")
        for idx in range(6):
            mutated=fields[:];mutated[idx]=b"-0.1"
            self.assertEqual(b.analyze_csv_bytes(csv(ROWS[0],b",".join(mutated))),
                             b.Invalid("NUMBER",2))

    def test_exact_byte_cap_and_generic_observation_statuses(self):
        rows=[f"{i},1,1,1,0,0,TEST".encode() for i in range(2500)]
        rows[-1]=b"2499,1,1,1,0,0,AVERTIZARE"
        base=csv(*rows)
        remaining=b.MAX_BYTES-len(base)
        self.assertGreater(remaining,0)
        for i,row in enumerate(rows):
            if not remaining:
                break
            fields=row.split(b",")
            add=min(11,remaining)
            fields[1]=b"0"*add+fields[1]
            rows[i]=b",".join(fields)
            remaining-=add
        self.assertEqual(remaining,0)
        exact=csv(*rows)
        self.assertEqual(len(exact),b.MAX_BYTES)
        report=b.analyze_csv_bytes(exact)
        self.assertIs(type(report),b.Report)
        self.assertEqual(report.rows,2500)
        self.assertEqual(report.status_counts,(("AVERTIZARE",1),("TEST",2499)))
        self.assertEqual(report.integrated_ah,F(2499,3600))
        self.assertEqual(report.integrated_wh,F(2499,3600))
        self.assertEqual(b.analyze_csv_bytes(exact+b"\n"),b.Invalid("SIZE"))
