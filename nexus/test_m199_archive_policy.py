"""M199 standalone authority guard tests; no orchestrator/UI/model dependencies."""
import hashlib
import json
import sqlite3
import threading
import time
import unittest

from aml.operation_actions import withdrawn_uncertain_authorized, mission_retired, visible_operational_issue

MID="M-199-POLICY"
ORIGIN="https://chatgpt.com/c/fixture-coordinator"
REASON="Authorization permanently withdrawn"


class Store:
    def __init__(self):
        self._lock=threading.RLock()
        self.db=sqlite3.connect(":memory:")
        self.db.row_factory=sqlite3.Row
        self.db.executescript(
            "CREATE TABLE settings(key TEXT PRIMARY KEY,value TEXT NOT NULL);"
            "CREATE TABLE events(seq INTEGER PRIMARY KEY,mission TEXT,event TEXT,detail TEXT);")
    def get_setting(self,key,default=None):
        row=self.db.execute("SELECT value FROM settings WHERE key=?",(key,)).fetchone()
        return row["value"] if row else default
    def setting(self,key,value):
        self.db.execute("INSERT OR REPLACE INTO settings(key,value) VALUES(?,?)",(key,value))
    def event(self,mid,status,reason):
        self.db.execute("INSERT INTO events(mission,event,detail) VALUES(?,?,?)",
                        (mid,"COORD_MISSION_"+status,reason))


class ArchiveAuthorityTests(unittest.TestCase):
    def setUp(self):
        self.store=Store()
        self.addCleanup(self.store.db.close)
        self.row=dict(id=MID,state="UNCERTAIN",source="coordinator",archived=0)
        self.text=json.dumps(dict(missions=[],
                      mission_dispositions=[dict(id=MID,status="WITHDRAWN",reason=REASON)]))
        self.digest=hashlib.sha256(self.text.encode()).hexdigest()
        self.record=dict(id=MID,status="WITHDRAWN",reason=REASON,
                         origin=ORIGIN,digest=self.digest,at=time.time())

    def bind(self,receipt=True,event=True):
        self.store.setting("coordinator_disposition:"+MID,json.dumps(self.record))
        if receipt:
            self.store.setting("coordinator_decision:"+self.digest,
                               json.dumps(dict(origin=ORIGIN,text=self.text)))
        if event:
            self.store.event(MID,self.record["status"],REASON)

    def test_authentic_withdrawal(self):
        self.bind()
        self.assertTrue(withdrawn_uncertain_authorized(self.store,self.row))
        self.assertTrue(mission_retired(self.store,MID))
        self.assertFalse(visible_operational_issue(self.store,self.row))

    def test_closed_is_terminal_without_fabricated_completion(self):
        self.record["status"]="CLOSED"
        self.bind()
        self.assertTrue(withdrawn_uncertain_authorized(self.store,self.row))
        self.assertEqual(self.row["state"],"UNCERTAIN")

    def test_unwithdrawn_uncertain_refused(self):
        self.assertFalse(withdrawn_uncertain_authorized(self.store,self.row))
        self.assertTrue(visible_operational_issue(self.store,self.row))

    def test_bare_setting_no_receipt_refused(self):
        self.bind(receipt=False)
        self.assertTrue(mission_retired(self.store,MID))
        self.assertFalse(withdrawn_uncertain_authorized(self.store,self.row))

    def test_missing_event_refused(self):
        self.bind(event=False)
        self.assertFalse(withdrawn_uncertain_authorized(self.store,self.row))

    def test_corrupted_receipt_hash_refused(self):
        self.bind()
        self.store.setting("coordinator_decision:"+self.digest,
                           json.dumps(dict(origin=ORIGIN,text="Not the original signed receipt")))
        self.assertFalse(withdrawn_uncertain_authorized(self.store,self.row))

    def test_wrong_receipt_origin_refused(self):
        self.bind()
        self.store.setting("coordinator_decision:"+self.digest,
                           json.dumps(dict(origin="https://chatgpt.com/c/unrelated",text=self.text)))
        self.assertFalse(withdrawn_uncertain_authorized(self.store,self.row))

    def test_wrong_event_detail_refused(self):
        self.bind(event=False)
        self.store.event(MID,"WITHDRAWN","Altered reason")
        self.assertFalse(withdrawn_uncertain_authorized(self.store,self.row))

    def test_source_and_state_gates(self):
        self.bind()
        for state,source in (("APPROVED","coordinator"),
                             ("DISPATCHED","coordinator"),
                             ("UNCERTAIN","ui:local_chat")):
            with self.subTest(state=state,source=source):
                self.assertFalse(withdrawn_uncertain_authorized(
                    self.store,dict(self.row,state=state,source=source)))

    def test_malformed_record_digest_or_authority(self):
        self.bind()
        for field,value in (("status","PENDING"),("digest","garbage"),
                            ("reason",""),("at",float("inf")),("id","M-OTHER")):
            with self.subTest(field=field):
                old=self.record[field]
                self.record[field]=value
                self.store.setting("coordinator_disposition:"+MID,
                                   json.dumps(self.record))
                self.assertFalse(withdrawn_uncertain_authorized(self.store,self.row))
                self.record[field]=old
        self.store.setting("coordinator_disposition:"+MID,json.dumps(self.record))
        self.assertTrue(withdrawn_uncertain_authorized(self.store,self.row))


if __name__=="__main__":
    unittest.main()
