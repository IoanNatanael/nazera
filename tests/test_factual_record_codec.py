import importlib.util
from dataclasses import replace
from pathlib import Path
import sys
import unittest
import json

spec = importlib.util.spec_from_file_location('nz620_codec', Path(__file__).resolve().parents[1] / 'factual_record_codec.py')
m = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = m
spec.loader.exec_module(m)

class CodecTests(unittest.TestCase):
    def setUp(self):
        self.r = m.FactualRecord('a'*32, 1, 'personal', 'preference',
            'I want red car with gold wheels', 'USER_REPORTED', 6, 100, None, 'active')

    def reject(self, **kw):
        with self.assertRaises(m.CodecError):
            m.encode(replace(self.r, **kw))

    def test_roundtrip(self):
        raw = m.encode(self.r)
        self.assertEqual(m.decode(raw), self.r)
        self.assertEqual(m.encode(m.decode(raw)), raw)
        self.assertIn(b'I want red car with gold wheels', raw)

    def test_unicode(self):
        r = replace(self.r, value='Mașină roșie cu jante aurii')
        self.assertEqual(m.decode(m.encode(r)), r)

    def test_scope(self):
        r = replace(self.r, scope='project:'+'b'*32)
        self.assertEqual(m.decode(m.encode(r)), r)
        for scope in ('global', 'project:', 'project:'+'B'*32, None):
            self.reject(scope=scope)

    def test_kinds(self):
        for kind, importance in [('pin',10),('requirement',9),('decision',8),('preference',6),('context',4),('context',5)]:
            r = replace(self.r, kind=kind, importance=importance)
            self.assertEqual(m.decode(m.encode(r)), r)
        self.reject(kind='noise', importance=0)
        self.reject(importance=10)
        self.reject(importance=True)

    def test_secret(self):
        for value in ('password=fixture', 'SYNTHETIC_KNOWN_SECRET', 'Bearer fixture', 'api_key: fixture'):
            with self.assertRaisesRegex(m.CodecError, '^HOLD_SECRET$'):
                m.encode(replace(self.r, value=value))

    def test_authority(self):
        self.assertFalse(m.decode(m.encode(self.r)).operational_authority)
        r = replace(self.r, provenance='INFERRED_CANDIDATE')
        self.assertEqual(m.decode(m.encode(r)).provenance, 'INFERRED_CANDIDATE')
        self.reject(provenance='INDEPENDENTLY_VERIFIED')
        obj = json.loads(m.encode(r)); obj['operational_authority'] = True
        with self.assertRaises(m.CodecError):
            m.decode(json.dumps(obj).encode())

    def test_limits(self):
        self.reject(value='é'*513)
        self.reject(value='x'*1025)
        self.reject(value='\ud800')
        self.reject(value='')
        self.reject(value='x\x00')
        self.assertEqual(m.decode(m.encode(replace(self.r,value='é'*512))).value,'é'*512)
        for raw in (b'x'*4097, b'', bytearray(m.encode(self.r))):
            with self.assertRaises(m.CodecError): m.decode(raw)

    def test_malformed(self):
        raw = m.encode(self.r)
        for bad in (b'\xff', b'[]', b'{', b' '+raw, raw[:-1]+b',"revision":1}', b'{"x":NaN}', b'['*2000+b']'*2000):
            with self.assertRaises(m.CodecError): m.decode(bad)

    def test_source_time_status(self):
        for kw in (dict(source_message_id='x'),dict(revision=True),dict(revision=0),dict(timestamp=-1),dict(expiry=100),dict(expiry=True),dict(status='unknown'),dict(status='deleted')):
            self.reject(**kw)
        r = replace(self.r,status='deleted',value='')
        self.assertEqual(m.decode(m.encode(r)),r)
        r = replace(self.r,expiry=101)
        self.assertEqual(m.decode(m.encode(r)),r)

if __name__ == '__main__': unittest.main()
