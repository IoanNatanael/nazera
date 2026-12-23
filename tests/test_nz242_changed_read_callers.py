"""NZ242 uncovered read callers; reuse exact existing private fixture."""
import ast
import base64
from contextlib import closing
from pathlib import Path
import sqlite3
import threading
import unittest
from unittest.mock import Mock, patch

import execution_authority as auth
import safe_artifacts as safe
import security_control as sc
import security_state as state
import storage_paths
import test_classic_artifact_provenance as classic
import test_operator_pairing as pairing


class ChangedReadCallers(unittest.TestCase):
    def fixture(self, cls=classic.ClassicProvenance):
        c=cls()
        self.addCleanup(c.doCleanups)
        c.setUp()
        return c

    def idle(self,c):
        # Exact production function, no live server import or listener.
        source=(Path(__file__).resolve().parents[1]/'app.py').read_bytes()
        node=next(n for n in ast.parse(source).body
                  if isinstance(n,ast.FunctionDef) and n.name=='check_legacy_idle')
        ns={'e':c.e}
        exec(compile(ast.Module(body=[node],type_ignores=[]),'app.py','exec'),ns)
        return ns['check_legacy_idle']

    def test_q01_absent_and_anchored_no_missions_startup(self):
        c=self.fixture()
        for name,anchored in (('absent',False),('anchored',True)):
            root=c.base/name;root.mkdir(mode=0o700)
            path=root/'studio.sqlite';marker=state.anchor_path(path)
            with patch.object(c.e,'workspace_data',return_value=root), \
                 patch.object(storage_paths,'workspace_data',return_value=root), \
                 patch.object(auth,'_STOP',threading.Event()), \
                 patch.object(auth,'_OPERATOR_OWNERS',set()),patch.object(auth,'_LIVE',{}):
                if anchored:
                    # Install only the actual anchored authority, no missions table.
                    with closing(state.connect(path)) as db:
                        db.execute('BEGIN IMMEDIATE')
                        sc.SecurityControl.in_transaction(db,install=True)
                        db.commit()
                    before=(path.read_bytes(),marker.read_bytes())
                else:
                    self.assertFalse(path.exists());self.assertFalse(marker.exists())
                self.assertEqual(c.e.all_missions(),[])
                c.e.recover()
                c.deny(lambda:c.e.get(c.mid))
                if anchored:
                    self.assertEqual((path.read_bytes(),marker.read_bytes()),before)
                    with state.read_transaction(path) as db:
                        self.assertIsNone(db.execute("SELECT 1 FROM sqlite_master WHERE name='missions'").fetchone())
                else:
                    self.assertFalse(path.exists());self.assertFalse(marker.exists())
                # Actual startup authority recovery is the explicit writer boundary.
                auth.startup_recover()
                self.assertTrue(marker.is_file());self.assertEqual(c.e.all_missions(),[])
                with state.read_transaction(path) as db:
                    self.assertIsNotNone(db.execute("SELECT 1 FROM sqlite_master WHERE name='missions'").fetchone())
                    self.assertEqual(db.execute('SELECT stopped FROM control').fetchone(),(0,))

    def test_q02_planning_recovery_classic_state_and_coexistence(self):
        c=self.fixture();a,b=c.m['tasks']
        c.m['status']='planning';a['status']='running'
        b.update(status='pending',classic_uncertain=True);c.e.save(c.m)
        check=self.idle(c)
        self.assertEqual(auth.classic_state(c.mid)['status'],'planning')
        with self.assertRaises(ValueError):check()
        c.e.recover();raw=c.e.get(c.mid)
        self.assertEqual(raw['status'],'interrupted')
        self.assertTrue(raw['tasks'][0]['classic_uncertain'])
        self.assertTrue(raw['tasks'][1]['classic_uncertain'])
        c.deny(lambda:auth.classic_state(c.mid))
        self.assertIsNone(check())
        path=c.base/'studio.sqlite'
        with closing(sqlite3.connect(path.as_uri()+'?mode=rw',uri=True,timeout=0,isolation_level=None)) as db:
            db.execute('BEGIN EXCLUSIVE')
            try:
                c.deny(check);c.deny(lambda:auth.classic_state(c.mid))
            finally:db.rollback()

    def test_q03_locked_list_detail_download_prompt_refuse_before_read(self):
        p=self.fixture(pairing.Pairing);p.paired()
        c=self.fixture();a,b=c.m['tasks']
        leaf=c.leaf(a,'QUALIFIED_SYNTHETIC_OUTPUT');c.select(a,leaf)
        b.update(provider='chatgpt',status='waiting')
        prompt='BOUND_SYNTHETIC_PROMPT'
        b['prompt_digest']=safe.write_text(c.root,'b/prompt.txt',prompt,exclusive=True)
        c.m['status']='waiting';c.e.save(c.m)
        handle=c._public_handle()
        base='/api/missions/'+c.mid
        targets=('/api/missions',base,base+'/files/'+handle,base+'/prompt/b')
        def get(target):
            wire=p.wire(b'',method=b'GET',path=target.encode(),token=pairing.SESSION.encode())
            return p.handler(wire)[1].split(b'\r\n\r\n',1)
        with patch.object(p.app,'e',c.e),patch.object(p.app.export_guard,'downloadable',create=True,return_value=True):
            for target in targets:
                self.assertIn(b'200 OK',get(target)[0],target)
            self.assertEqual(get(targets[2])[1],leaf.text.encode())
            self.assertIn(prompt.encode(),get(targets[3])[1])
            path=c.base/'studio.sqlite'
            with closing(sqlite3.connect(path.as_uri()+'?mode=rw',uri=True,timeout=0,isolation_level=None)) as db:
                db.execute('BEGIN EXCLUSIVE')
                try:
                    with patch.object(safe,'read_snapshot',side_effect=AssertionError('locked read')) as read:
                        for target in targets:
                            head,body=get(target)
                            self.assertIn(b'400',head,target)
                            self.assertNotIn(leaf.text.encode(),body)
                            self.assertNotIn(prompt.encode(),body)
                            self.assertNotIn(handle.encode(),body)
                        read.assert_not_called()
                finally:db.rollback()
            self.assertEqual(get(targets[2])[1],leaf.text.encode())
            self.assertIn(prompt.encode(),get(targets[3])[1])

    def test_q04_mutating_callers_locked_then_configure_edit_attach_start_resume(self):
        c=self.fixture();a,b=c.m['tasks']
        c.m['status']='approval';a['status']='pending'
        b.update(provider='python',status='pending',params={});c.e.save(c.m)
        path=c.base/'studio.sqlite';before=c.e.get(c.mid)
        params={'synthetic':1}
        encoded=base64.b64encode(b'a,b\n1,2').decode()
        with patch.object(c.stubs['research_tools'],'validate_wind',create=True,return_value=params) as validate, \
             patch.object(c.e.threading,'Thread') as thread:
            with closing(sqlite3.connect(path.as_uri()+'?mode=rw',uri=True,timeout=0,isolation_level=None)) as db:
                db.execute('BEGIN EXCLUSIVE')
                try:
                    with patch.object(safe,'write_snapshot',side_effect=AssertionError('locked write')) as write:
                        for call in (lambda:c.e.configure_mission(c.mid,'eco',20,False),
                                     lambda:c.e.edit_task(c.mid,'b',params),
                                     lambda:c.e.upload_dataset(c.mid,'fixture.csv',encoded),
                                     lambda:c.e.start(c.mid),
                                     lambda:c.e.start(c.mid,retry=True),
                                     lambda:c.e.start(c.mid,resume=True)):
                            c.deny(call)
                        write.assert_not_called();thread.assert_not_called();validate.assert_not_called()
                finally:db.rollback()
            self.assertEqual(c.e.get(c.mid),before)
            configured=c.e.configure_mission(c.mid,'eco',20,False)
            self.assertEqual(configured['profile'],'eco')
            edited=c.e.edit_task(c.mid,'b',params)
            self.assertEqual(edited['tasks'][1]['params'],params)
            attached=c.e.upload_dataset(c.mid,'fixture.csv',encoded)
            self.assertIn('fixture.csv',attached['datasets'])
            self.assertEqual((c.root/'datasets/fixture.csv').read_bytes(),b'a,b\n1,2')
            # Worker thread mocked: only real admission/checkpoint path qualified.
            try:
                started=c.e.start(c.mid)
                self.assertEqual(started['status'],'running')
                self.assertEqual(c.e.get(c.mid)['status'],'running')
                thread.assert_called_once()
                c.e.ACTIVE.discard(c.mid)
                waiting=c.e.get(c.mid);waiting['status']='waiting';c.e.save(waiting)
                resumed=c.e.start(c.mid,resume=True)
                self.assertEqual(resumed['status'],'running')
                self.assertEqual(c.e.get(c.mid)['status'],'running')
                self.assertEqual(thread.call_count,2)
            finally:
                c.e.ACTIVE.discard(c.mid)

    def test_q05_unsupported_wal_denied_without_conversion(self):
        c=self.fixture();a=c.m['tasks'][0];leaf=c.leaf(a);c.select(a,leaf)
        m=c.e.get(c.mid);handle=c._public_handle()
        path=c.base/'studio.sqlite';anchor=state.anchor_path(path);before=anchor.read_bytes()
        # Explicit test-only alteration to a private fixture, not product configuration.
        with closing(sqlite3.connect(path.as_uri()+'?mode=rw',uri=True,isolation_level=None)) as db:
            self.assertEqual(db.execute('PRAGMA journal_mode').fetchone(),('delete',))
            self.assertEqual(db.execute('PRAGMA journal_mode=WAL').fetchone(),('wal',))
            c.deny(lambda:c.e.get(c.mid));c.deny(c.e.all_missions)
            c.deny(lambda:c.e.read_public_artifact(c.mid,handle))
            self.assertEqual(c.e.public_mission(m,include_artifacts=True)['artifacts'],[])
            self.assertEqual(db.execute('PRAGMA journal_mode').fetchone(),('wal',))
        self.assertEqual(anchor.read_bytes(),before)
