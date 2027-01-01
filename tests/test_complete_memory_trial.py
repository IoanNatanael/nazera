import contextlib
import importlib.util
import io
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

PATH=Path(__file__).resolve().parents[1]/'tools/operator_rehearsal/complete_memory_trial.py'
spec=importlib.util.spec_from_file_location('complete_memory_trial',PATH)
trial=importlib.util.module_from_spec(spec);spec.loader.exec_module(trial)


class Tests(unittest.TestCase):
    def run_main(self,output):
        sink=io.StringIO()
        with patch.object(trial,'verify_pins'),patch.object(trial,'capture',side_effect=output) as child,contextlib.redirect_stdout(sink):
            status=trial.main([])
        return status,sink.getvalue(),child.call_count

    def test_exact_pins(self):trial.verify_pins()

    def test_missing_base_or_child_markers_hold_without_partial_output(self):
        old='PASS_COMPLETE_OPERATOR_TRIAL | 5/5 | OPERATIONAL_AUTHORITY_FALSE | HOLD_CURRENT_START\n'
        for output,count in (([('bad',0)],1), ([(old,0),('PASS_FIXED_MEMORY_ASSERTIONS | 3\n',0)],2)):
            with self.subTest(count=count):
                result,text,calls=self.run_main(output)
                self.assertEqual((result,text,calls),(3,trial.HOLD+'\n',count))

    def test_exact_markers_and_extra_argument_refused(self):
        old='PASS_COMPLETE_OPERATOR_TRIAL | 5/5 | OPERATIONAL_AUTHORITY_FALSE | HOLD_CURRENT_START\n'
        result,text,calls=self.run_main([(old,0),('PASS_FIXED_MEMORY_ASSERTIONS | 4\n',0),('PASS_FIXED_MEMORY_ASSERTIONS | 3\n',0),('PASS_FIXED_MEMORY_ASSERTIONS | 3\n',0)])
        self.assertEqual((result,calls),(0,4));self.assertTrue(text.endswith(trial.FINAL+'\n'))
        with patch.object(trial,'capture') as child,contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(trial.main(['--arbitrary']),3);child.assert_not_called()
