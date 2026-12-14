"""Synthetic screenshot checks; no desktop capture, real model or external access."""
import base64
import copy
import functools
import hashlib
import json
import struct
import threading
import unittest
import zlib
from unittest.mock import Mock

from nexus_desktop_interaction import (desktop_command, command_from_message, describe_snapshots,
    desktop_messages, parse_report, handle_desktop, last_task_was_desktop, expected_count, MAX_IMAGE)
from nexus_ollama import chat_only_reply
from test_nice_adaptive import MetadataFake, metadata


def png(rgb):
    def chunk(tag, data):
        return struct.pack('>I', len(data)) + tag + data + struct.pack('>I', zlib.crc32(tag+data))
    return (b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR', struct.pack('>IIBBBBB', 1, 1, 8, 2, 0, 0, 0))
            +chunk(b'IDAT', zlib.compress(b'\x00'+bytes(rgb)))+chunk(b'IEND', b''))


def encoded(rgb):
    return base64.b64encode(png(rgb)).decode('ascii')


ONE = [encoded((0,0,255))]
TWO = [ONE[0], encoded((0,255,0))]
REQ = 'Rezultatul așteptat: zona selectată este verde.'


def report(compare=False, verdict='observat'):
    return {'observatii': ([{'captura':'ÎNAINTE','text':'Albastru'}, {'captura':'DUPĂ','text':'Verde'}]
                            if compare else [{'captura':'CURENTĂ','text':'Albastru'}]),
            'verdict': verdict, 'explicatie':'Interpretare vizuală', 'incertitudini': ['Starea PC nu este verificată.'],
            'pas_manual':'Compară personal culoarea.'}


def fake_result(obj=None, status='reviewed'):
    return {'ok':True, 'response':json.dumps(report() if obj is None else obj, ensure_ascii=False), 'review_status':status}


class DesktopTests(unittest.TestCase):
    def test_literal_commands(self):
        self.assertEqual(desktop_command('/desktop\nCe vezi?'),('/desktop','Ce vezi?'))
        self.assertEqual(desktop_command('/desktop-verifica x'),('/desktop-verifica','x'))
        for s in ('/desktopx','/desktop-verificare','explică /desktop', ' /desktopx /desktop'):
            self.assertIsNone(desktop_command(s))
        with self.assertRaises(ValueError): expected_count('/desktop-x')

    def test_attachment_metadata_not_request(self):
        p='/desktop '+REQ+'\n\n[Atașamente:]\n- path'
        self.assertEqual(command_from_message(p,'/desktop '+REQ),('/desktop',REQ))
        self.assertIsNone(command_from_message('text\n[Atașamente:]\n/desktop malicious'))
        with self.assertRaises(ValueError): command_from_message(p,'/desktop another request')

    def test_count_is_exact(self):
        for cmd, images in [('/desktop',None),('/desktop',[]),('/desktop',TWO),('/desktop-verifica',ONE),('/desktop-verifica',TWO+ONE)]:
            with self.subTest(cmd=cmd,images=images), self.assertRaises(ValueError): describe_snapshots(cmd,images)

    def test_identity_matches_exact_payload_order(self):
        ss=describe_snapshots('/desktop-verifica',TWO)
        self.assertEqual([x.label for x in ss],['ÎNAINTE','DUPĂ'])
        self.assertEqual([x.digest for x in ss],[hashlib.sha256(base64.b64decode(x)).hexdigest() for x in TWO])
        self.assertEqual((ss[0].width,ss[0].height),(1,1))
        self.assertEqual(describe_snapshots('/desktop-verifica',list(reversed(TWO)))[0].digest,ss[1].digest)

    def test_invalid_images_rejected(self):
        for image in ('***','aW1n',12,base64.b64encode(b'\x89PNG\r\n\x1a\n').decode(), 'A'*(4*((MAX_IMAGE+2)//3)+1)):
            with self.subTest(kind=type(image)),self.assertRaises(ValueError): describe_snapshots('/desktop',[image])

    def test_dimensions_and_header_bounded(self):
        for w,h in ((0,1),(1,0),(1601,1),(1,1601)):
            raw=bytearray(base64.b64decode(ONE[0]));raw[16:24]=struct.pack('>II',w,h)
            with self.assertRaises(ValueError): describe_snapshots('/desktop',[base64.b64encode(raw).decode()])

    def test_duplicate_capture_refused(self):
        with self.assertRaises(ValueError): describe_snapshots('/desktop-verifica',ONE+ONE)

    def test_request_is_preserved_in_review_input(self):
        s=describe_snapshots('/desktop-verifica',TWO)
        msgs=desktop_messages('/desktop-verifica',REQ,TWO,s)
        self.assertEqual(len(msgs),2)
        self.assertEqual(json.loads(msgs[-1]['content'])['obiectiv_utilizator'],REQ)
        self.assertEqual(msgs[-1]['images'],TWO)
        self.assertNotIn('tools',msgs[-1])

    def test_invalid_request_no_inference(self):
        infer=Mock()
        for req in ('','x'*2001,'a\0b'):
            r=handle_desktop('/desktop',req,ONE,infer=infer,model='mock')
            self.assertFalse(r['ok'])
        infer.assert_not_called()

    def test_invalid_image_no_inference(self):
        infer=Mock()
        self.assertFalse(handle_desktop('/desktop-verifica',REQ,ONE+ONE,infer=infer,model='mock')['ok'])
        infer.assert_not_called()

    def test_report_only_exact_schema(self):
        ss=describe_snapshots('/desktop',ONE)
        for obj in [[],{},dict(report(),tool='run'),dict(report(),verdict='done'),dict(report(),incertitudini='x'),dict(report(),pas_manual={}),dict(report(),explicatie='')]:
            with self.subTest(obj=obj),self.assertRaises(ValueError): parse_report(json.dumps(obj),ss)
        with self.assertRaises(ValueError): parse_report('{"verdict":"incert","verdict":"observat"}',ss)

    def test_report_coverage_and_order(self):
        ss=describe_snapshots('/desktop-verifica',TWO)
        obj=report(True)
        for obs in (obj['observatii'][:1],list(reversed(obj['observatii'])),obj['observatii'][:1]*2):
            bad=dict(obj,observatii=obs)
            with self.assertRaises(ValueError): parse_report(json.dumps(bad),ss)
        self.assertEqual(parse_report(json.dumps(obj),ss),obj)

    def test_advisory_only_high_forced(self):
        infer=Mock(return_value=fake_result(report(True)))
        r=handle_desktop('/desktop-verifica',REQ,TWO,infer=infer,model='chosen')
        self.assertTrue(r['ok']);self.assertIn('Acțiuni desktop efectuate de NEXUS: 0',r['response'])
        self.assertIn('Verdict vizual estimat: OBSERVAT',r['response'])
        self.assertIn('nu este executată',r['response'])
        self.assertEqual(infer.call_args.kwargs['reasoning'],'high')
        self.assertEqual(infer.call_args.kwargs['model'],'chosen')
        self.assertTrue(infer.call_args.kwargs['json_output'])
        self.assertNotIn('workspace',infer.call_args.kwargs)

    def test_uncertain_suppresses_suggestion(self):
        for result in (fake_result(report(verdict='incert')),fake_result(status='not_reviewed'),fake_result(status='uncertain')):
            r=handle_desktop('/desktop',REQ,ONE,infer=Mock(return_value=result),model='mock')
            self.assertFalse(r['ok']);self.assertEqual(r['state'],'UNCERTAIN')
            self.assertIn('Verdict vizual estimat: INCERT',r['response'])
            self.assertNotIn('Compară personal culoarea.',r['response'])

    def test_model_error_no_success(self):
        r=handle_desktop('/desktop',REQ,ONE,infer=Mock(return_value={'ok':False,'response':'partial','error':'incomplete'}),model='mock')
        self.assertFalse(r['ok']);self.assertEqual(r['response'],'');self.assertEqual(r['error'],'incomplete')

    def test_malformed_model_answer_refused(self):
        r=handle_desktop('/desktop',REQ,ONE,infer=Mock(return_value={'ok':True,'response':'not json','review_status':'reviewed'}),model='mock')
        self.assertFalse(r['ok']);self.assertIn('respins',r['error'])

    def test_cancel_before_inference(self):
        ev=threading.Event();ev.set();infer=Mock()
        self.assertTrue(handle_desktop('/desktop',REQ,ONE,infer=infer,model='mock',cancel=ev)['cancelled'])
        infer.assert_not_called()

    def test_cancel_during_inference(self):
        ev=threading.Event()
        def stop(*args,**kwargs):
            ev.set();return fake_result()
        r=handle_desktop('/desktop',REQ,ONE,infer=stop,model='mock',cancel=ev)
        self.assertTrue(r['cancelled']);self.assertEqual(r['response'],'')

    def test_resume_never_reuses_old_desktop_capture(self):
        history=[{'role':'user','content':'/desktop '+REQ+'\n[Atașamente:]\n- png'}, {'role':'assistant','content':'advice'}, {'role':'user','content':'continuă'}]
        self.assertTrue(last_task_was_desktop(history))
        self.assertFalse(last_task_was_desktop(history+[{'role':'user','content':'altă sarcină'}]))

    def test_transport_high_sees_both_images_in_order(self):
        obj=report(True)
        fake=MetadataFake([obj,{'verdict':'pass','answer':'ok'}],metadata(8192,('vision','completion')))
        r=handle_desktop('/desktop-verifica',REQ,TWO,infer=functools.partial(chat_only_reply,opener=fake),model='mock')
        self.assertTrue(r['ok'],r)
        self.assertEqual(len(fake.chats),2)
        for p in fake.chats:
            self.assertEqual(p['messages'][-1]['images'],TWO);self.assertNotIn('tools',p)
            self.assertEqual(p['format'],'json')
        self.assertIn(REQ,fake.chats[1]['messages'][-1]['content'])

    def test_nonvision_model_rejected(self):
        fake=MetadataFake([],metadata(8192,('completion',)))
        r=handle_desktop('/desktop',REQ,ONE,infer=functools.partial(chat_only_reply,opener=fake),model='mock')
        self.assertFalse(r['ok']);self.assertIn('vision',r['error']);self.assertEqual(fake.chats,[])

    def test_review_correction_schema_checked(self):
        fake=MetadataFake([report(),{'verdict':'revise','answer':'not a report'}],metadata(8192,('vision','completion')))
        r=handle_desktop('/desktop',REQ,ONE,infer=functools.partial(chat_only_reply,opener=fake),model='mock')
        self.assertFalse(r['ok']);self.assertIn('respins',r['error'])


if __name__=='__main__': unittest.main()
