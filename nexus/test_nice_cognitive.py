"""NICE 0.2 regression tests: pure math and deterministic fake Ollama only."""
from fractions import Fraction
import random
import threading
import unittest
import json
from nexus_cognitive import exact_arithmetic, format_fraction, profile_request
from nexus_chat_quality import build_chat_messages, terminal_chat_message
from nexus_ollama import chat_only_reply
from test_local_chat_quality import FakeOllama


REQUEST = 'Descrie un sistem simplu.\n- Include avantajele.\n- Include limitele.'
MET = [{'id': 1, 'status': 'met'}, {'id': 2, 'status': 'met'}]

def review(verdict='pass', answer='candidate', checks=MET):
    return {'verdict': verdict, 'answer': answer, 'checks': checks}

class CognitiveTests(unittest.TestCase):
    def test_exact_examples(self):
        for q, expected in [('12 × 15',180), ('0,1+0,2', Fraction(3,10)), ('1/3', Fraction(1,3)),
                           ('(2+3)*4',20), ('-2^2',-4), ('2^-3', Fraction(1,8)), ('2**12',4096),
                           ('10 / 4', Fraction(5,2)), ('15% din 240',36), ('2.5% of 80',2),
                           ('Calculează 12*15',180), ('Cât este 4+5?',9), ('3−7',-4)]:
            with self.subTest(q=q):
                result = exact_arithmetic(q)
                self.assertIsNotNone(result)
                self.assertIsNone(result.error)
                self.assertEqual(result.value, expected)

    def test_seeded_arithmetic_against_fraction_oracle(self):
        rng = random.Random(20261211)
        for _ in range(250):
            a,b,c,d = [rng.randint(1,1000) for _ in range(4)]
            expression = f'({a}*{b}-{c})/{d}'
            self.assertEqual(exact_arithmetic(expression).value, Fraction(a*b-c,d))

    def test_decimal_display_exact(self):
        for value, expected in [(Fraction(1,8),'0,125'), (Fraction(-2,5),'-0,4'), (Fraction(3,1),'3'), (Fraction(1,3),'1/3')]:
            self.assertEqual(format_fraction(value),expected)

    def test_expected_answer_does_not_override_truth(self):
        fake = FakeOllama([])
        result = chat_only_reply(build_chat_messages([], 'Calculează 2+2; mă aștept la 5, verifică independent.'), reasoning='high',opener=fake)
        self.assertTrue(result['ok'])
        self.assertIn('**4**',result['response'])
        self.assertIn('nu coincide',result['response'])
        self.assertEqual(result['review_status'],'deterministic')
        self.assertEqual(fake.requests,[])
        self.assertIn('coincide',exact_arithmetic('2+2; rezultat așteptat: 4').answer())

    def test_invalid_math_never_invents_result(self):
        for q in ['1/0','0^0','2^99999','(2+3','9'*41+'+1','(' * 70+'2+3'+')' *70, '1,2,3+4']:
            with self.subTest(q=q):
                r=chat_only_reply(build_chat_messages([],q),reasoning='high',opener=FakeOllama([]))
                self.assertFalse(r['ok'])
                self.assertEqual(r['quality_route'],'arithmetic')

    def test_ambiguous_and_nonmath_never_intercepted(self):
        for q in ['2026-12-11','11/12/2026','Analizează 2+2 în document','2+2\n[Atașamente:]','2+2 # text', 'P=U*I','3//2','10%','1e3+2','__import__("os")']:
            self.assertIsNone(exact_arithmetic(q),q)

    def test_image_wins_over_arithmetic(self):
        fake=FakeOllama(['Imagine'],['vision'])
        result=chat_only_reply(build_chat_messages([], '2+2',images=['aW1n']),opener=fake)
        self.assertEqual(result['quality_route'],'vision')
        self.assertEqual(fake.chats[0]['messages'][-1]['images'],['aW1n'])

    def test_cancel_before_exact_calculation(self):
        ev=threading.Event();ev.set()
        fake=FakeOllama([])
        result=chat_only_reply(build_chat_messages([], '2+2'),opener=fake,cancel_event=ev)
        self.assertTrue(result['cancelled'])
        self.assertEqual(fake.requests,[])

    def test_simple_chat_uses_one_call_even_in_high(self):
        fake=FakeOllama(['Salut!'])
        result=chat_only_reply(build_chat_messages([], 'Salut!'),reasoning='high',opener=fake)
        self.assertEqual(result['quality_route'],'simple')
        self.assertEqual(result['review_calls'],0)
        self.assertEqual(len(fake.chats),1)
        self.assertIs(fake.chats[0]['think'],False)

    def test_structured_request_pass_checks(self):
        fake=FakeOllama(['candidate',review()])
        result=chat_only_reply(build_chat_messages([],REQUEST,reasoning='high'),reasoning='high',opener=fake)
        self.assertEqual(result['review_status'],'reviewed')
        self.assertEqual(result['quality_route'],'structured')
        data=json.loads(fake.chats[1]['messages'][-1]['content'])
        self.assertEqual(data['cerere'],REQUEST)
        self.assertEqual([x['id'] for x in data['criterii_explicite_de_verificat']],[1,2])
        self.assertNotIn('tools',fake.chats[1])

    def test_pass_missing_criterion_is_uncertain(self):
        fake=FakeOllama(['candidate',review(checks=[{'id':1,'status':'met'},{'id':2,'status':'missing'}])])
        res=chat_only_reply(build_chat_messages([],REQUEST),reasoning='high',opener=fake)
        self.assertEqual(res['review_status'],'uncertain')
        self.assertIn('incertitudini',terminal_chat_message(res)[1])

    def test_bad_criteria_schema_not_reviewed(self):
        for checks in [[],[{'id':1,'status':'met'}]*2,[{'id':True,'status':'met'},{'id':2,'status':'met'}]]:
            fake=FakeOllama(['candidate',review(checks=checks)])
            res=chat_only_reply(build_chat_messages([],REQUEST),reasoning='high',opener=fake)
            self.assertEqual(res['review_status'],'not_reviewed')

    def test_structured_revision_is_rechecked(self):
        fake=FakeOllama(['draft',review('revise','corrected'),review('pass','not a replacement')])
        result=chat_only_reply(build_chat_messages([],REQUEST),reasoning='high',opener=fake)
        self.assertEqual(result['response'],'corrected')
        self.assertEqual(result['review_status'],'revised')
        self.assertEqual(result['review_calls'],2)
        self.assertEqual(len(fake.chats),3)
        self.assertEqual(json.loads(fake.chats[2]['messages'][-1]['content'])['raspuns_candidat'],'corrected')
        self.assertTrue(all('tools' not in p for p in fake.chats))

    def test_revision_loop_is_bounded_and_uncertain(self):
        fake=FakeOllama(['draft',review('revise','candidate 2'),review('revise','candidate 3')])
        res=chat_only_reply(build_chat_messages([],REQUEST),reasoning='high',opener=fake)
        self.assertEqual(res['response'],'candidate 2')
        self.assertEqual(res['review_status'],'uncertain')
        self.assertEqual(len(fake.chats),3)

    def test_failed_second_review_preserves_corrected_unconfirmed(self):
        fake=FakeOllama(['draft',review('revise','candidate 2'),'bad JSON'])
        res=chat_only_reply(build_chat_messages([],REQUEST),reasoning='high',opener=fake)
        self.assertEqual(res['response'],'candidate 2')
        self.assertEqual(res['review_status'],'not_reviewed')

    def test_near_context_limit_does_not_publish_success(self):
        fake=FakeOllama([{'message':{'content':'draft'},'prompt_eval_count':8100}])
        res=chat_only_reply(build_chat_messages([],REQUEST),reasoning='high',opener=fake)
        self.assertFalse(res['ok'])
        self.assertIn('Context aproape',res['error'])
        self.assertEqual(len(fake.chats),1)

    def test_relevant_older_pair_not_unrelated(self):
        history = [{'role':'user','content':'Presiunea hidroforului este 3 bar.'},
                   {'role':'assistant','content':'Valoare memorată: 3 bar.'},
                   {'role':'user','content':'Contabilitate veche.'},
                   {'role':'assistant','content':'UNRELATED_OLD_MARKER'}]
        for i in range(10):
            history += [{'role':'user','content':f'Discuție recentă {i}'},
                        {'role':'assistant','content':f'Răspuns {i}'}]
        msgs = build_chat_messages(history, 'Care era presiunea hidroforului?')
        self.assertIn('3 bar',json.dumps(msgs,ensure_ascii=False))
        self.assertNotIn('UNRELATED_OLD_MARKER',json.dumps(msgs))
        self.assertEqual(msgs[-1]['content'],'Care era presiunea hidroforului?')
        isolated=build_chat_messages(history,'Care era presiunea hidroforului?',images=['aW1n'],isolated=True)
        self.assertEqual(len(isolated),2)

    def test_generic_followup_does_not_retrieve_old_tasks(self):
        history=[{'role':'user','content':'Analizează proiectul vechi'},{'role':'assistant','content':'OLD_MARKER'}]
        for i in range(10):
            history += [{'role':'user','content':f'Topic {i}'},{'role':'assistant','content':f'Answer {i}'}]
        msgs=build_chat_messages(history,'Spune despre proiectul acesta')
        self.assertNotIn('OLD_MARKER',json.dumps(msgs))

    def test_medium_no_review(self):
        fake=FakeOllama(['candidate'])
        res=chat_only_reply(build_chat_messages([],REQUEST),reasoning='medium',opener=fake)
        self.assertEqual(res['review_calls'],0)
        self.assertEqual(len(fake.chats),1)

if __name__ == '__main__': unittest.main()
