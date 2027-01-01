"""Deterministic diagnostic-only synthetic traces and paired report oracles."""
import importlib.util
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1]
SCRIPT=ROOT/"docs"/"examples"/"nz532-g3-plc-reference"/"diagnostic_experiment.py"
REPORT=SCRIPT.with_name("diagnostic_results.md")
spec=importlib.util.spec_from_file_location("nz674_diagnostic_experiment",SCRIPT)
experiment=importlib.util.module_from_spec(spec)
sys.modules[spec.name]=experiment
spec.loader.exec_module(experiment)


class Tests(unittest.TestCase):
    def setUp(self):
        self.runs=experiment.generate(experiment.HOLDOUT_SEEDS)

    def test_exact_frozen_trace_hashes_and_disjoint_seed_split(self):
        calibration=experiment.generate(experiment.CALIBRATION_SEEDS)
        self.assertEqual(len(calibration),120)
        self.assertEqual(len(self.runs),240)
        self.assertEqual(experiment.digest(calibration),
                         "7c0c471e1fc18d3c78ab416ab310af1329490590f24c1b3104a1447fff7ef9f9")
        self.assertEqual(experiment.digest(self.runs),
                         "bc4d7a20c18a7f09104a183243497aec6e213b9bc81c49a5469367e4a871a8da")
        self.assertFalse({r.id for r in calibration}&{r.id for r in self.runs})
        self.assertEqual(len({r.id for r in self.runs}),240)
        for label in experiment.LABELS:
            self.assertEqual(sum(r.label==label for r in self.runs),40)
        self.assertTrue(all(len(r.observations)==12 for r in self.runs))

    def test_same_observations_only_never_labels_or_ids(self):
        seen_a=[];seen_b=[]
        original_a=experiment.baseline;original_b=experiment.candidate
        def a(observations):
            seen_a.append(observations)
            return original_a(observations)
        def b(observations):
            seen_b.append(observations)
            return original_b(observations)
        before=experiment.digest(self.runs)
        with patch.object(experiment,"baseline",a),patch.object(experiment,"candidate",b):
            experiment.predict_pair(self.runs)
        self.assertEqual(len(seen_a),len(self.runs))
        self.assertTrue(all(x is y is r.observations for x,y,r in zip(seen_a,seen_b,self.runs)))
        self.assertEqual(experiment.digest(self.runs),before)

    def test_missing_is_abstention_not_zero_or_clean(self):
        observations=tuple(experiment.Tick(.12,None,.1,False) for _ in range(12))
        self.assertIsNone(experiment.summarize(observations))
        self.assertEqual(experiment.baseline(observations),experiment.ABSTAIN)
        self.assertEqual(experiment.candidate(observations),experiment.ABSTAIN)

    def test_confusion_and_denominator_exact(self):
        pairs=experiment.predict_pair(self.runs)
        a,b=(experiment.metrics(self.runs,v) for v in zip(*pairs))
        for m in (a,b):
            self.assertEqual((m["known"],m["anomalies"],m["clean"],m["ambiguous"]),(200,160,40,40))
            self.assertEqual(m["missing"],m["missing_abstain"])
            self.assertEqual(sum(sum(row.values()) for row in m["matrix"].values()),240)
            self.assertEqual(m["recall"],m["tp"]/160)
            self.assertEqual(m["precision"],m["tp"]/(m["tp"]+m["fp"]))
        self.assertEqual((a["correct"],b["correct"]),(149,159))
        self.assertEqual((a["tp"],b["tp"]),(114,123))
        self.assertEqual((a["known_abstain"],b["known_abstain"]),(25,39))
        self.assertEqual((a["ambiguous_abstain"],b["ambiguous_abstain"]),(29,39))
        self.assertEqual(experiment.paired_ci(self.runs,pairs),(-.015,.105))

    def test_actual_command_matches_committed_report_and_nonconfirmation(self):
        result=subprocess.run([sys.executable,"-I","-S","-B",str(SCRIPT)],capture_output=True,timeout=10)
        self.assertEqual(result.returncode,0,result.stderr.decode())
        # Python stdout newline conversion on Windows is normalized only here;
        # canonical artifact remains UTF-8 LF.
        self.assertEqual(result.stdout.replace(b"\r\n",b"\n"),REPORT.read_bytes())
        text=result.stdout.decode()
        self.assertIn("NECONFIRMAT",text)
        self.assertIn("[-1.5, +10.5] pp",text)
        self.assertIn("congestie (60.0%)",text)
        self.assertNotIn("PASS_SINTETIC",text)
        self.assertIn("NOT_RUN",text)


if __name__=="__main__":
    unittest.main()
