"""Crash injection in actual independent processes. All effects are synthetic."""
import os
import subprocess
import sys
import tempfile
import unittest

CHILD="""
import os,sys
import execution_authority as a
import quotas
route='gemini:gemini-4-hydrogen'
def operation():
    a.provider_sink(route,'synthetic crash identity',{})
    if sys.argv[1]=='bound':os._exit(91)
    row=quotas.reserve('gemini-4-hydrogen',123,execution_id=a.current().execution_id)
    if sys.argv[1]=='reserved':os._exit(91)
    a.record_quota(route,'gemini:'+str(row))
    if sys.argv[1]=='receipt':os._exit(91)
    a.begin_transport()
    if sys.argv[1]=='settled':quotas.settle(row,17)
    os._exit(91)
a.operator_call('delegate',{'prompt':'synthetic crash identity'},operation,route=route)
"""
REOPEN="""
import sys
import execution_authority as a
import quotas
from security_control import SecurityDenied
a.startup_recover()
route='gemini:gemini-4-hydrogen'
with quotas.connection() as c:
    rows=c.execute('SELECT tokens FROM calls').fetchall()
    links=c.execute('SELECT count(*) FROM quota_execution_links').fetchone()[0]
    assert len(rows)==links==int(sys.argv[1]),(rows,links)
    if links:assert rows[0][0]==int(sys.argv[2]),rows
try:
    a.operator_call('delegate',{'prompt':'synthetic crash identity'},
        lambda:a.provider_sink(route,'synthetic crash identity',{}),route=route)
except SecurityDenied:pass
else:raise AssertionError('uncertain effect replay permitted')
with quotas.connection() as c:assert c.execute('SELECT count(*) FROM calls').fetchone()[0]==int(sys.argv[1])
print('RECOVERY_OK')
"""

class ExternalCrashTests(unittest.TestCase):
    def test_fault_windows_preserve_charges_and_exclude_exact_replay(self):
        for phase in ('bound','reserved','receipt','sent','settled'):
            with self.subTest(phase=phase),tempfile.TemporaryDirectory() as td:
                env={**os.environ,'RSA_DATA':td,'LOCALAPPDATA':td,'GEMINI_API_KEY':''}
                child=subprocess.run([sys.executable,'-B','-X','utf8','-c',CHILD,phase],env=env,capture_output=True,text=True,timeout=30)
                self.assertEqual(child.returncode,91,child.stderr)
                result=subprocess.run([sys.executable,'-B','-X','utf8','-c',REOPEN,str(int(phase!='bound')),str(17 if phase=='settled' else 123)],env=env,capture_output=True,text=True,timeout=30)
                self.assertEqual(result.returncode,0,result.stderr)
                self.assertIn('RECOVERY_OK',result.stdout)

    def test_quota_restore_cannot_discard_reservation(self):
        import quotas,sqlite3
        from pathlib import Path
        from contextlib import closing
        from storage_fixtures import isolated_storage
        from security_control import SecurityDenied
        with tempfile.TemporaryDirectory() as td,isolated_storage(td):
            path=Path(td)/'quota.sqlite'
            old=Path(td)/'old.sqlite'
            with quotas.connection() as c,closing(sqlite3.connect(old)) as backup:c.backup(backup)
            quotas.reserve('gemini-4-hydrogen',123,execution_id='synthetic-reservation')
            with closing(sqlite3.connect(old)) as src,closing(sqlite3.connect(path)) as dst:src.backup(dst)
            with self.assertRaises(SecurityDenied):
                quotas.reserve('gemini-4-hydrogen',123,execution_id='new-reservation')
