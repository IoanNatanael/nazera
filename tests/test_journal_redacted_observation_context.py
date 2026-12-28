"""Pure journal-context contract: no DB, mission creation, model or effect."""
from copy import deepcopy
import json
import unittest

import experience_journal as journal

HISTORY={'kind':'history','provenance':'UNCONFIRMED'}
SENTINEL='synthetic confidential observation body'


def mission():
    return {'mode':'demo','director':'local','local_model':'fixture-inert',
            'schema':1,'id':'a'*32,'limits':{'steps':40,'local':0,'cloud':0,'tool':3,'seconds':180},
            'used':{'steps':40,'local':0,'cloud':0,'tool':1},'deadline':1700000180,
            'cloud_confirmed':False,'public_network':False,'lab':False,'require_review':False,
            'engineering_models':[],'routes':[],'evidence':[{'id':'b'*32}],
            'observations':[{'step':17,'kind':'action_failed','message':SENTINEL}]}


def view(observations):
    return {'allowed_actions':['calculate','isa','finish','stop'],
            'remaining':{'steps':0,'local':0,'cloud':0,'tool':2},
            'evidence':[{'id':'b'*32,'summary':'summary','paths':['synthetic/path']}],
            'older_evidence_ids':['c'*32],'recent_observations':observations,
            'reviews':[{}],'uncertain':[{}]}


class RedactedObservationTests(unittest.TestCase):
    def assert_context(self,observations,steps):
        m=mission();v=view(observations);before=(deepcopy(m),deepcopy(v))
        expected=journal.context(m,'decision')
        expected['director_view']={'allowed_actions':['calculate','isa','finish','stop'],
            'remaining':{'steps':0,'local':0,'cloud':0,'tool':2},
            'evidence_previews':[{'id':'b'*32,'summary_chars':7,'artifact_count':1}],
            'older_evidence_ids':['c'*32],'observation_steps':steps,
            'review_count':1,'uncertain_count':1,'text_retained':False}
        actual=journal.context(m,'decision',visible=v)
        self.assertEqual(actual,expected)
        self.assertEqual((m,v),before)
        self.assertNotIn(SENTINEL,json.dumps(actual))
        return actual

    def test_empty_preserves_exact_other_fields(self):
        actual=self.assert_context([],[])
        self.assertEqual(actual['recent_observations'],[{'step':17,'kind':'action_failed'}])

    def test_exact_singleton_redaction_no_invented_step(self):
        actual=self.assert_context([dict(HISTORY)],[])
        self.assertEqual(actual['director_view']['observation_steps'],[])
        self.assertEqual(actual['recent_observations'],[{'step':17,'kind':'action_failed'}])

    def test_old_producer_exact_typed_shape_only_steps(self):
        # Original decision_state used m['observations'][-4:], whose
        # observe producer created these exact three keys with bounded
        # step/kind/message. Preserve only their historical step list.
        old=[{'step':1,'kind':'action_failed','message':SENTINEL},
             {'step':2,'kind':'action_success','message':'synthetic'},
             {'step':39,'kind':'review_pass','message':''},
             {'step':40,'kind':'budget','message':'bounded'}]
        self.assert_context(old,[1,2,39,40])

    def test_malformed_mixed_or_unbounded_history_refuses(self):
        typed={'step':1,'kind':'action_failed','message':'synthetic'}
        for bad in (None,{},(),[None],[{}],[HISTORY,HISTORY],[HISTORY,typed],[typed,HISTORY],
                    [{**HISTORY,'step':1}],[{'kind':'history'}],
                    [{'kind':'history','provenance':'CONFIRMED'}],
                    [{**typed,'extra':'unexpected'}],[{'step':1,'kind':'action_failed'}],
                    [{**typed,'step':True}],[{**typed,'step':0}],[{**typed,'step':41}],
                    [{**typed,'step':'1'}],[{**typed,'step':1.0}],
                    [{**typed,'kind':'history'}],[{**typed,'kind':True}],
                    [{**typed,'message':0}],[{**typed,'message':'x'*501}],
                    [typed]*5):
            with self.subTest(bad=bad):
                m=mission();v=view(bad);before=(deepcopy(m),deepcopy(v))
                with self.assertRaisesRegex(ValueError,'Invalid director observation history'):
                    journal.context(m,'decision',visible=v)
                self.assertEqual((m,v),before)

    def test_action_and_unprojected_context_unchanged(self):
        m=mission()
        action={'route':None,'kind':'calculate','args':{'expression':'1/0','unit':'1'},
                'evidence':[],'fingerprint':'d'*64}
        actual=journal.context(m,'action',action)
        self.assertNotIn('director_view',actual)
        self.assertEqual(actual['recent_observations'],[{'step':17,'kind':'action_failed'}])
        self.assertEqual(actual['input_action']['args'],{'expression':'1/0'})
        self.assertNotIn(SENTINEL,json.dumps(actual))
