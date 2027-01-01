"""Actual protected fixture memory console; no listener or profile."""
from contextlib import closing, contextmanager
from dataclasses import replace
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"tools/operator_rehearsal"))
from controlled_memory_preview import MemoryConsole, NOTE, CORRECTION, PEER
from controlled_project_preview import _session


@contextmanager
def fixture():
    with _session() as p, tempfile.TemporaryDirectory(dir="/tmp") as name:
        path=Path(name)/"memory.sqlite"
        with closing(MemoryConsole(p,path)) as ui:
            yield p,ui
    assert not path.exists()


class Tests(unittest.TestCase):
    def test_walkthrough_cli(self):
        r=subprocess.run([sys.executable,"-I","-S","-B",
            "tools/operator_rehearsal/controlled_memory_preview.py","--walkthrough"],
            cwd=ROOT,encoding="utf-8",capture_output=True,timeout=20)
        self.assertEqual(r.returncode,0,r.stderr)
        self.assertEqual(r.stderr,"")
        self.assertIn("revizie 1 · declarat de utilizator: "+NOTE,r.stdout)
        self.assertIn("revizie 2 · declarat de utilizator: "+CORRECTION,r.stdout)
        self.assertIn("revizie 1 · declarat de utilizator: "+PEER,r.stdout)
        self.assertIn("SQLite redeschis · Memorie activă: goală",r.stdout)
        self.assertIn("HOLD: inspectarea nu este disponibilă.",r.stdout)
        self.assertEqual(r.stdout.count("SAVED_VERIFIED"),2)
        self.assertIn("PASS_MEMORY_PREVIEW | TEMP_REMOVED | OPERATIONAL_AUTHORITY_FALSE",r.stdout)

    def test_explicit_correction_readback_and_history_unchanged(self):
        with fixture() as (p,u):
            before=p.history()
            old=u._row(u._scope())
            self.assertEqual(old.value,NOTE)
            u.propose("CORRECT")
            self.assertEqual(u._row(u._scope()),old)
            u.cancel()
            self.assertTrue(u.confirm().startswith("HOLD"))
            self.assertEqual(u._row(u._scope()),old)
            u.propose("CORRECT")
            intent=u.pending
            self.assertIn("SAVED_VERIFIED",u.confirm())
            corrected=u._row(u._scope())
            self.assertEqual((corrected.revision,corrected.value),(2,CORRECTION))
            self.assertEqual(p.history(),before)
            u.pending=intent
            self.assertTrue(u.confirm().startswith("HOLD"))
            self.assertEqual(u._row(u._scope()),corrected)

    def test_forget_tombstone_reopen_no_resurrection_and_peer_unchanged(self):
        with fixture() as (p,u):
            orig=u._row(u._scope())
            u.propose("FORGET")
            self.assertIn("SAVED_VERIFIED",u.confirm())
            tomb=u._row(u._scope())
            self.assertEqual((tomb.revision,tomb.status,tomb.value),(2,"deleted",""))
            self.assertIn("goală",u.reopen())
            with self.assertRaises(u.store.StoreHold):
                u.store.put(u.db,replace(orig,revision=3,timestamp=3),scope=u._scope(),enabled=True,stop=False)
            self.assertEqual(u._row(u._scope()),tomb)
            u.switch()
            self.assertIn(PEER,u.inspect())
            self.assertNotIn(NOTE,u.inspect())
            self.assertTrue(u.propose("FORGET").startswith("HOLD"))
            self.assertTrue(u.confirm().startswith("HOLD"))

    def test_scope_and_generation_stale_confirm_held(self):
        with fixture() as (p,u):
            u.propose("CORRECT");intent=u.pending
            u.switch();u.pending=intent
            self.assertTrue(u.confirm().startswith("HOLD"))
            self.assertIn(PEER,u.inspect())
            u.switch()
            self.assertIn(NOTE,u.inspect())
            u.propose("CORRECT");intent=u.pending
            u.reopen();u.pending=intent
            self.assertTrue(u.confirm().startswith("HOLD"))
            self.assertIn(NOTE,u.inspect())

    def test_stale_record_and_precommit_stop_hold_without_write(self):
        with fixture() as (p,u):
            u.propose("CORRECT")
            old=u._row(u._scope())
            u.store.put(u.db,replace(old,revision=2,timestamp=2,value="alt exemplu"),scope=u._scope(),enabled=True,stop=False)
            with patch.object(u.store,"put",side_effect=AssertionError("must not write")) as w:
                self.assertTrue(u.confirm().startswith("HOLD"))
                w.assert_not_called()
            self.assertIn("alt exemplu",u.inspect())
        with fixture() as (p,u):
            u.propose("FORGET");intent=u.pending
            u.stop();u.pending=intent
            with patch.object(u.store,"put",side_effect=AssertionError("must not write")) as w:
                self.assertTrue(u.confirm().startswith("HOLD"))
                w.assert_not_called()

    def test_postcommit_stop_uncertain_no_replay(self):
        with fixture() as (p,u):
            u.propose("FORGET");intent=u.pending
            real=u.store.put
            def stop_after(*a,**kw):
                result=real(*a,**kw);p.stop();return result
            with patch.object(u.store,"put",side_effect=stop_after) as w:
                self.assertTrue(u.confirm().startswith("UNCERTAIN"))
                u.pending=intent
                self.assertTrue(u.confirm().startswith("HOLD"))
                self.assertEqual(w.call_count,1)
            raw=u.db.execute("SELECT content FROM chunks WHERE source=?",(u.known["Atlas"],)).fetchone()[0]
            self.assertIn('"status":"deleted"',raw)
            self.assertNotIn(NOTE,raw)
            self.assertTrue(u.inspect().startswith("HOLD"))


if __name__=="__main__":
    unittest.main()
