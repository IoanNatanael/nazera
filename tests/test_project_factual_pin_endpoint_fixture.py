"""Actual protected append and literal factual pin on disposable fixtures."""
from dataclasses import replace
import sqlite3
import tempfile
from pathlib import Path
import unittest
from unittest.mock import patch

from factual_catalog_fixture import SCHEMA
import factual_pin_fixture as pin
import factual_store_fixture as facts
import project_factual_pin_endpoint_fixture as endpoint
import project_factual_append_receipt_fixture as appended
import project_read_only_http as read
import test_project_factual_append_receipt_fixture as prior

NOTE = prior.NOTE


class EndpointTests(unittest.TestCase):
    snapshot = prior.Tests.snapshot
    url = prior.Tests.url
    run_append = prior.Tests.run_append
    snapshot_note = prior.Tests.snapshot_note

    def setUp(self):
        prior.Tests.setUp(self)
        self.receipt = self.run_append()
        self.assertEqual(self.receipt.status, 'RECEIPT_READY')
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name) / 'facts.sqlite'
        self.db = sqlite3.connect(self.path)
        self.addCleanup(self.db.close)
        self.db.execute(SCHEMA)
        self.pin_binding = endpoint.bind_fixture(self.binding, self.receipt, self.db)
        self.selection = endpoint.SelectionAuthority(self.pin_binding, self.read, self.db,
                                                     self.p, self.c, None, True, False)
        result = endpoint.selected_source(self.pin_binding, lambda: self.selection)
        self.assertEqual(result['status'], 'SOURCE_READY')
        self.source = pin.CurrentSource(**result['source'])
        self.payload = {'status':'PIN_CONFIRMATION_REQUIRED','operational_authority':False,
                        'project':self.p,'conversation':self.c,'message':self.source.message,
                        'revision':1,'start':3,'end':len(NOTE.encode('utf-16-le'))//2,
                        'fragment':NOTE[2:]}
        self.consent = pin.PinConsent(pin.parse_ui_request(self.payload), self.source, 1, True)
        self.pin_intent = endpoint.PinIntent(self.pin_binding, self.consent)
        self.selection = replace(self.selection, intent=self.pin_intent)

    def invoke(self, payload=None, intent=None, observer=None, binding=None):
        return endpoint.selected_pin(
            self.pin_binding if binding is None else binding,
            self.payload if payload is None else payload,
            self.pin_intent if intent is None else intent,
            (lambda: self.selection) if observer is None else observer)

    def assert_status(self, result, status):
        self.assertEqual(result, {'status':status, 'operational_authority':False})

    def rows(self):
        return self.db.execute('SELECT * FROM chunks ORDER BY id').fetchall()

    def test_exact_selected_projection_and_actual_pin_no_history_serialization(self):
        before = self.snapshot()
        with patch.object(read, 'fixture_get', side_effect=AssertionError('do not serialize history')):
            preview = endpoint.selected_source(self.pin_binding, lambda:replace(self.selection,intent=None))
            self.assertEqual(set(preview), {'status','operational_authority','source'})
            self.assertEqual(preview['source']['text'], NOTE)
            self.assertEqual(set(preview['source']), {'project','conversation','message','revision','role','text'})
            self.assertNotIn('PRIVATE_DRAFT_A', repr(preview))
            self.assertNotIn('FOREIGN_MESSAGE_B', repr(preview))
            with patch.object(pin,'pin_from_ui',wraps=pin.pin_from_ui) as writer:
                self.assert_status(self.invoke(),'STORED')
                self.assert_status(self.invoke(),'HOLD')
                self.assertEqual(writer.call_count,1)
        self.assertEqual(self.snapshot(),before)
        with sqlite3.connect(self.path) as reopened:
            fact, = facts.read(reopened, scope='project:'+self.p,enabled=True,stop=False,now=3*86400)
            self.assertEqual((fact.value,fact.provenance,fact.kind,fact.importance,fact.revision),
                             (NOTE[2:],'USER_REPORTED','pin',10,1))
            self.assertEqual(facts.read(reopened,scope='project:'+self.q,enabled=True,stop=False,now=3*86400),())

    def test_new_independent_same_consent_exact_unchanged_once(self):
        self.assert_status(self.invoke(),'STORED')
        rows=self.rows()
        intent=endpoint.PinIntent(self.pin_binding,self.consent)
        state=replace(self.selection,intent=intent)
        self.assert_status(self.invoke(intent=intent,observer=lambda:state),'UNCHANGED')
        self.assert_status(self.invoke(intent=intent,observer=lambda:state),'HOLD')
        self.assertEqual(self.rows(),rows)

    def test_wrong_payload_and_no_pin_consent(self):
        for changed in ({'project':self.q},{'conversation':self.d},{'message':'f'*32},
                        {'revision':2},{'fragment':'other'},{'start':0},{'extra':True},
                        {'operational_authority':True}):
            self.assert_status(self.invoke(payload={**self.payload,**changed}),'HOLD')
        for change in ({'confirmed':False},{'confirmed':1},{'timestamp':True},
                       {'source':replace(self.source,text='another literal')}):
            intent=endpoint.PinIntent(self.pin_binding,replace(self.consent,**change))
            self.assert_status(self.invoke(intent=intent,observer=lambda:replace(self.selection,intent=intent)),'HOLD')
        self.assertEqual(self.rows(),[])

    def test_invalid_span_matching_consent_still_refused(self):
        for start,end,fragment in ((1,2,'😀'), (0,2,'wrong'),(3,4,'wrong')):
            payload={**self.payload,'start':start,'end':end,'fragment':fragment}
            consent=replace(self.consent,request=pin.parse_ui_request(payload))
            intent=endpoint.PinIntent(self.pin_binding,consent)
            self.assert_status(self.invoke(payload,intent,lambda:replace(self.selection,intent=intent)),'HOLD')
        self.assertEqual(self.rows(),[])

    def test_authority_owner_store_selection_and_controls(self):
        for change in ({'owner':object()},{'connection':object()},{'binding':replace(self.pin_binding)},
                       {'project':self.q},{'conversation':self.d},{'enabled':False},{'stop':True},
                       {'enabled':1},{'intent':None}):
            intent=endpoint.PinIntent(self.pin_binding,self.consent)
            state=replace(replace(self.selection,intent=intent),**change)
            with patch.object(pin,'pin_from_ui') as writer:
                self.assert_status(self.invoke(intent=intent,observer=lambda:state),'HOLD')
                writer.assert_not_called()
        self.assertEqual(self.rows(),[])

    def test_actual_stop_before_store_and_consumed_consent(self):
        self.f.latch.set()
        with patch.object(pin,'pin_from_ui') as writer:
            self.assert_status(self.invoke(),'HOLD')
            writer.assert_not_called()
        self.assert_status(self.invoke(),'HOLD')
        self.assertEqual(self.rows(),[])

    def test_commit_then_stop_uncertain_no_replay(self):
        real=pin.put
        def put(*a,**kw):
            status=real(*a,**kw)
            self.f.latch.set()
            return status
        with patch.object(pin,'put',side_effect=put) as writer:
            self.assert_status(self.invoke(),'UNCERTAIN')
            self.assert_status(self.invoke(),'HOLD')
            self.assertEqual(writer.call_count,1)
        self.assertEqual(len(self.rows()),1)

    def test_wrong_receipt_binding_and_unreceipted_source_refused(self):
        bad=appended.ReceiptBinding(replace(self.read),self.binding.append)
        with self.assertRaises(Exception):
            endpoint.bind_fixture(bad,self.receipt,self.db)
        with self.assertRaises(Exception):
            endpoint.bind_fixture(self.binding,appended.HOLD,self.db)
        # A note unreceipted by NZ647 cannot be selected as the receipt source.
        self.assert_status(endpoint.selected_source(self.pin_binding,
                           lambda:replace(self.selection,intent=None,conversation=self.d)),'HOLD')
        self.assertEqual(self.rows(),[])

    def test_postcommit_false_ack_uncertain(self):
        real=pin.pin_from_ui
        def writer(*args):
            self.assertEqual(real(*args),pin.PinResult('STORED'))
            return pin.HOLD
        with patch.object(pin,'pin_from_ui',side_effect=writer) as mocked:
            self.assert_status(self.invoke(),'UNCERTAIN')
            self.assert_status(self.invoke(),'HOLD')
            self.assertEqual(mocked.call_count,1)
        self.assertEqual(len(self.rows()),1)

    def test_false_success_with_no_write_is_uncertain(self):
        with patch.object(pin,'pin_from_ui',return_value=pin.PinResult('STORED')):
            self.assert_status(self.invoke(),'UNCERTAIN')
        self.assertEqual(self.rows(),[])


if __name__ == '__main__':
    unittest.main()
