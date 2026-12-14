"""Local-only tests for deferred reply review and conservation."""
import ast
import hashlib
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
from typing import Any
import unittest
from nexus_orchestrator import OrchestratorStore
from nexus_ui.ops_helpers import deferred_reply_provenance, dismiss_deferred_reply


URL = 'https://example.invalid/c/synthetic'
OTHER = 'https://example.invalid/c/other'
TEXT = 'Synthetic conserved reply.'
DIGEST = hashlib.sha256(TEXT.encode()).hexdigest()
RID = 'REP-LOCAL'
SRC = f'deferred_reply:{RID}:{DIGEST}'
DST = f'dismissed_deferred_reply:{RID}:{DIGEST}'


class ProvenanceTests(unittest.TestCase):
    def test_hash_and_origin_classification(self):
        for response, original, saved, current, expected in (
                (TEXT, URL, URL, URL+'?view=1', 'CONSISTENT'),
                (TEXT, URL, '', URL, 'MANUAL_REVIEW'),
                (TEXT, '', '', URL, 'NO_REPORT_ORIGIN'),
                (TEXT, URL, URL, OTHER, 'MAPPING_CHANGED'),
                (TEXT, URL, OTHER, URL, 'ORIGIN_CONFLICT'),
                (TEXT+'changed', URL, URL, URL, 'INVALID_HASH')):
            with self.subTest(expected=expected):
                result=deferred_reply_provenance(response,DIGEST,original,saved,current)
                self.assertEqual(result['provenance_state'],expected)
                self.assertEqual(result['can_review'],expected in ('CONSISTENT','MANUAL_REVIEW'))
                self.assertEqual(result['reply_origin'],saved)
                if not result['can_review']:
                    self.assertEqual(result['conversation_url'],'')


class ArchiveTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.store=OrchestratorStore(Path(self.tmp.name)/'store'); self.addCleanup(self.store.close)
        self.store.set_setting(SRC,TEXT)

    def test_safe_archive_no_ack(self):
        self.assertTrue(dismiss_deferred_reply(self.store,RID,DIGEST))
        self.assertIsNone(self.store.get_setting(SRC))
        self.assertEqual(self.store.get_setting(DST),TEXT)
        self.assertIsNone(self.store.get_setting('report_reply:'+RID))
        self.assertFalse(dismiss_deferred_reply(self.store,RID,DIGEST))

    def test_conflicting_archive_preserved(self):
        self.store.set_setting(DST,'Earlier different evidence')
        self.assertFalse(dismiss_deferred_reply(self.store,RID,DIGEST))
        self.assertEqual(self.store.get_setting(SRC),TEXT)
        self.assertEqual(self.store.get_setting(DST),'Earlier different evidence')

    def test_changed_source_preserved(self):
        self.store.set_setting(SRC,'Changed evidence')
        self.assertFalse(dismiss_deferred_reply(self.store,RID,DIGEST))
        self.assertEqual(self.store.get_setting(SRC),'Changed evidence')
        self.assertIsNone(self.store.get_setting(DST))

    def test_already_confirmed_preserved(self):
        self.store.set_setting('report_reply:'+RID,DIGEST)
        self.assertFalse(dismiss_deferred_reply(self.store,RID,DIGEST))
        self.assertEqual(self.store.get_setting(SRC),TEXT)
        self.assertIsNone(self.store.get_setting(DST))

    def test_identical_archive_preserves_copy(self):
        self.store.set_setting(DST,TEXT)
        self.assertTrue(dismiss_deferred_reply(self.store,RID,DIGEST))
        self.assertEqual(self.store.get_setting(DST),TEXT)
        self.assertIsNone(self.store.get_setting(SRC))

    def test_backend_does_not_invent_response_origin(self):
        # Execute actual local read method without starting Qt or a bridge.
        src=Path(__file__).parent/'nexus_ui'/'backend.py'
        cls=next(n for n in ast.parse(src.read_text()).body if isinstance(n,ast.ClassDef) and n.name=='BackendAdapter')
        node=next(n for n in cls.body if isinstance(n,ast.FunctionDef) and n.name=='deferred_replies_for_review')
        ns={'Any':Any,'json':json}
        exec(compile(ast.Module(body=[node],type_ignores=[]),str(src),'exec'),ns)
        self.store.set_setting('deferred_report:'+RID,json.dumps({'id':RID,'mission_ids':['M-LOCAL']}))
        self.store.set_setting('delivery_origin:'+RID,URL)
        fake=SimpleNamespace(store=self.store,desk=SimpleNamespace(mapping=lambda:{'COORDONATOR':URL}))
        read=ns['deferred_replies_for_review']
        result=read(fake)[0]
        self.assertEqual(result['reply_origin'],'')
        self.assertEqual(result['provenance_state'],'MANUAL_REVIEW')
        self.store.set_setting(f'deferred_reply_origin:{RID}:{DIGEST}',OTHER)
        result=read(fake)[0]
        self.assertEqual(result['reply_origin'],OTHER)
        self.assertFalse(result['can_review'])
        self.assertEqual(result['conversation_url'],'')

if __name__=='__main__': unittest.main()
