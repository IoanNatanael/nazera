"""NZ446: actual literature path, inert synthetic responses only.

No authentic DOI/source or network qualification. The historical disclosure
source remains unchanged; FramedDisclosureFixture supplies the genuine
anchored workspace and complete HTTP framing missing from the old fixture.
"""
import ast
from contextlib import closing
from email.message import Message
import hashlib
from io import BytesIO
import json
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import Mock,patch
from urllib.parse import urlsplit
from urllib.request import Request

import execution_authority as auth
import evidence_integrity as integrity
import research_tools as research
import secure_http as net
import security_control as sc
import security_state as host
import storage_paths
from identity import USER_AGENT
import test_crossref_disclosure as prior

QUERY="energie eoliană + Ελληνικά 漢字"
FOLDER=Path("synthetic-folder")
EXPECTED_ERROR="Crossref: metadate invalide"
MARKER="SYNTHETIC_DISCARDED_NOT_EXPORTED"


def body(items,**extra):
    return json.dumps({"status":"ok","message-type":"work-list","message":{"items":items,**extra}},
                      ensure_ascii=False,allow_nan=False).encode("utf-8")


class Response:
    def __init__(self,raw):
        self.raw=raw;self.reads=[];self.entered=0;self.exited=0
    def __enter__(self):self.entered+=1;return self
    def __exit__(self,*args):self.exited+=1
    def read(self,cap):self.reads.append(cap);return self.raw


class MetadataTests(unittest.TestCase):
    def invoke(self,raw,*,error=None,seconds=12):
        response=Response(raw)
        with patch.object(auth,"tool_sink",return_value=SimpleNamespace(seconds=seconds)) as sink, \
             patch.object(research,"urlopen",return_value=response) as transport, \
             patch.object(auth,"recheck",return_value=SimpleNamespace(seconds=seconds)) as recheck, \
             patch.object(research.safe,"write_text") as writer, \
             patch.object(net,"urlopen",side_effect=AssertionError("unexpected additional transport")) as extra:
            if error is not None:
                with self.assertRaises(RuntimeError) as raised:research.literature(QUERY,FOLDER)
                self.assertEqual(str(raised.exception),error)
                self.assertNotIn(MARKER,str(raised.exception));writer.assert_not_called()
                recheck.assert_not_called()
                output=None;artifact=None
            else:
                output=research.literature(QUERY,FOLDER)
                recheck.assert_called_once_with()
                writer.assert_called_once();folder,name,encoded=writer.call_args.args
                self.assertEqual((folder,name),(FOLDER,"sources.json"))
                self.assertFalse(writer.call_args.kwargs)
                artifact=json.loads(encoded)
                self.assertNotIn(MARKER,encoded);self.assertNotIn(MARKER,output)
            sink.assert_called_once_with("research","crossref",{"query":QUERY})
            transport.assert_called_once();request=transport.call_args.args[0]
            self.assertIsInstance(request,Request)
            self.assertEqual((request.full_url,request.get_method(),request.data),
                             (sc.crossref_wire(QUERY)[0],"GET",None))
            self.assertEqual(request.get_header("User-agent"),f"{USER_AGENT} (local research)")
            self.assertEqual(transport.call_args.kwargs,{"timeout":min(30,seconds)})
            self.assertEqual((response.entered,response.exited,response.reads),(1,1,[2_000_000]))
            extra.assert_not_called()
        return output,artifact
    def reject(self,raw):self.invoke(raw,error=EXPECTED_ERROR)
    def positive(self,raw):
        output,artifact=self.invoke(raw)
        self.assertEqual(set(artifact),{"query","endpoint","records","schema_version","evidence_status","response_sha256","limitation"})
        self.assertEqual(artifact["query"],QUERY)
        self.assertEqual(artifact["endpoint"],sc.crossref_wire(QUERY)[0])
        self.assertEqual(artifact["schema_version"],"crossref_metadata_v1")
        self.assertEqual(artifact["evidence_status"],"UNVERIFIED_METADATA")
        self.assertEqual(artifact["response_sha256"],hashlib.sha256(raw).hexdigest())
        self.assertIn(artifact["response_sha256"],output);self.assertIn("UNVERIFIED_METADATA",output)
        self.assertIn("nu text integral, nu confirmă concluzii",artifact["limitation"])
        self.assertIn("nu instrucțiuni",artifact["limitation"])
        for r in artifact["records"]:self.assertEqual(set(r),{"title","doi","url","year","type"})
        return output,artifact
    def test_E01_exact_provenance_unicode_and_metadata_only(self):
        raw=body([{"title":["Vânt — Ελληνικά 漢字"],"DOI":"10.1234/Fixture-Study",
                   "URL":"https://doi.org/10.1234/Fixture-Study","published":{"date-parts":[[2024,2,29]]},
                   "type":"journal-article","abstract":MARKER+"\nabstract","author":[{"given":MARKER}],
                   "future":{"odd":MARKER}}],unknown=MARKER)
        output,a=self.positive(raw)
        self.assertEqual(a["records"],[{"title":"Vânt — Ελληνικά 漢字","doi":"10.1234/Fixture-Study",
              "url":"https://doi.org/10.1234/Fixture-Study","year":2024,"type":"journal-article"}])
        self.assertEqual(integrity.document_origins(a["records"]),
            ["crossref:doi:"+hashlib.sha256(b"10.1234/fixture-study").hexdigest()])
        self.assertNotIn('"author"',output);self.assertNotIn('"abstract"',output)
    def test_E02_sparse_historical_fixture_exact_shape_no_origin(self):
        raw=b'{"message":{"items":[{"title":["fixture"],"DOI":"synthetic"}]}}'
        _,a=self.positive(raw)
        self.assertEqual(a["records"],[{"title":"fixture","doi":"synthetic","url":None,"year":None,"type":None}])
        self.assertEqual(integrity.document_origins(a["records"]),[])
    def test_E03_explicit_missing_no_fabricated_date_or_source(self):
        _,a=self.positive(body([{},{"title":[],"DOI":None,"URL":None,"published":{},"type":None},
                                 {"title":None,"published":{"date-parts":None}},
                                 {"published":{"date-parts":[]}}]))
        self.assertEqual(a["records"],[{"title":"","doi":None,"url":None,"year":None,"type":None}]*4)
    def test_E04_determinism_digest_exact_received_bytes_not_reencoding(self):
        raw=body([{"title":["a"]}]);first=self.positive(raw);again=self.positive(raw)
        self.assertEqual(first,again)
        changed=self.positive(raw+b" \n")
        self.assertEqual(first[1]["records"],changed[1]["records"])
        self.assertNotEqual(first[1]["response_sha256"],changed[1]["response_sha256"])
    def test_E05_invalid_utf8_bom_json_and_nonbytes(self):
        for raw in (b"",b"\xff",b"\xef\xbb\xbf"+body([{}]),b'{"message":',body([{}])+b" {}",
                    b'{"message":{"items":[{"title":["\xff"]}]}}',bytearray(body([{}])),"{}"):
            with self.subTest(raw_type=type(raw).__name__,size=len(raw)):self.reject(raw)
    def test_E06_duplicate_keys_in_projected_and_unknown_data(self):
        for raw in (b'{"message":{"items":[]},"message":{"items":[{}]}}',
                    b'{"message":{"items":[{"title":["a"],"title":["b"]}]}}',
                    b'{"message":{"items":[{"DOI":"synthetic","D\\u004fI":"synthetic"}]}}',
                    b'{"message":{"items":[{"title":["ok"],"unknown":{"a":1,"a":2}}]}}'):
            with self.subTest(raw=raw):self.reject(raw)
    def test_E07_nonfinite_and_oversized_numeric_tokens_even_unknown(self):
        for token in (b"NaN",b"Infinity",b"-Infinity",b"1e999",b"9"*129):
            self.reject(b'{"message":{"items":[{"title":["ok"],"discard":'+token+b'}]}}')
        self.positive(b'{"message":{"items":[{"title":["ok"],"discard":1e4}]}}')
    def test_E08_shape_status_and_malformed_items(self):
        for v in (None,[],{},{"message":None},{"message":[]},{"message":{}},{"message":{"items":None}},
                  {"message":{"items":{}}},{"message":{"items":["not a record"]}},
                  {"message":{"items":[{}]},"status":"failed"},
                  {"message":{"items":[{}]},"message-type":"wrong"}):
            self.reject(json.dumps(v).encode())
    def test_E09_wire_rows_boundary_and_empty_result(self):
        self.positive(body([{"title":[str(i)]} for i in range(8)]))
        self.reject(body([{}]*9))
        self.invoke(body([]),error="Crossref: fără rezultate")
    def test_E10_exact_body_limit_and_oversize(self):
        raw=body([{"title":["a"]}]);at_limit=raw+b" "*(2_000_000-len(raw))
        self.positive(at_limit);self.reject(at_limit+b" ")
    def test_E11_depth_bound_before_parse_and_quoted_delimiters(self):
        self.positive(body([{"title":["literal } ] [ { \\ \""]}]))
        # root/message/items/record = 4 nested containers, then 28 lists.
        self.positive(b'{"message":{"items":[{"title":["ok"],"unknown":'+b"["*28+b"0"+b"]"*28+b'}]}}')
        self.reject(b'{"message":{"items":[{"title":["ok"],"unknown":'+b"["*29+b"0"+b"]"*29+b'}]}}')
        self.reject(b"["*2000+b"]"*2000)
        self.reject(b'{"message":{"items":[{"unknown":['+b"0,"*100_001+b"0]}]}}")
    def test_E12_title_type_cardinality_and_utf8_limit(self):
        self.positive(body([{"title":["é"*2048]}]))
        for value in ("not-list",True,{},[False],[None],["x"]*9,["é"*2049],["ok","é"*2049]):
            self.reject(body([{"title":value}]))
    def test_E13_all_control_categories_and_unpaired_surrogates(self):
        for c in ("\x00","\n","\t","\x7f","\x85","\u202e","\u200b","\u2028","\u2029"):
            self.reject(body([{"title":["a"+c+"b"]}]))
        self.reject(b'{"message":{"items":[{"title":["\\ud800"]}]}}')
        self.reject(b'{"message":{"items":[{"title":["a"],"ignored":"\\udfff"}]}}')
        self.reject(b'{"message":{"items":[{"title":["a"],"\\u0085":"value"}]}}')
    def test_E14_doi_type_syntax_length_and_type_field(self):
        self.positive(body([{"DOI":"10.1234/"+"a"*180,"type":"a"*64}]))
        for doi in (True,12,{},["synthetic"],"",MARKER,"https://doi.org/10.1234/a","10.1234/"+"a"*181,"10.1234/a\x85"):
            self.reject(body([{"DOI":doi}]))
        for kind in (True,1,{},["journal-article"],"","a"*65,"article news","article\n"):
            self.reject(body([{"type":kind}]))
    def test_E15_date_precision_and_invalid_calendar_no_fallback(self):
        _,a=self.positive(body([{"published":{"date-parts":[[2020]]}},
                                {"published":{"date-parts":[[2020,2]]}}]))
        self.assertEqual([r["year"] for r in a["records"]],[2020,2020])
        for bad in (True,1,[],{"date-parts":[[]]},{"date-parts":[[None]]},{"date-parts":[[True]]},
                    {"date-parts":[["2020"]]},{"date-parts":[[0]]},{"date-parts":[[-1]]},
                    {"date-parts":[[10000]]},{"date-parts":[[2020,0]]},{"date-parts":[[2023,2,29]]},
                    {"date-parts":[[2020,1,1,1]]},{"date-parts":[[2020],[2021]]}):
            self.reject(body([{"published":bad,"issued":{"date-parts":[[2020]]}}]))
    def test_E16_url_safe_inert_syntax_and_exact_bound(self):
        good="https://doi.org/10.1234/fixture%28a%29"
        long="https://example.org/"+("a"*(2048-len("https://example.org/")))
        _,a=self.positive(body([{"URL":good},{"URL":long}]))
        self.assertEqual([r["url"] for r in a["records"]],[good,long])
        self.reject(body([{"URL":long+"a"}]))
    def test_E17_ambiguous_urls_rejected_no_dereference(self):
        for url in (False,[],1,"", "http://example.org/x","javascript:alert(1)","//example.org/a",
                    "https://user:pass@example.org/a","https://example.org:443/a","https://127.0.0.1/a",
                    "https://[::1]/a","https://host.local/a","https://example.org./a","https://example..org/a",
                    "https://example.org/a?token=secret","https://example.org/a#frag",
                    "https://example.org/a/../b","https://example.org/a/%2e%2e/b",
                    "https://example.org/a/%252e%252e/b","https://example.org/a%2Fb",
                    "https://example.org/a%5cb","https://example.org/%00","https://example.org/%0a",
                    "https://example.org/%20","https://example.org/%zz","https://example.org/%",
                    "https://example.org/a\\b","https://example.org//a","https://example.org/a b",
                    "https://example.org/a\x85"):
            with self.subTest(url=url):self.reject(body([{"URL":url}]))
    def test_E18_invalid_second_record_never_partial_write_or_remote_echo(self):
        self.reject(body([{"title":["valid"]},{"title":MARKER}]))
        self.reject(body([{"title":["valid"]},{"URL":"https://example.org/"+MARKER+"?x=1"}]))
    def test_E19_authority_denial_before_transport_and_writer(self):
        with patch.object(auth,"tool_sink",side_effect=sc.SecurityDenied("emergency_stop")) as sink, \
             patch.object(research,"urlopen") as transport,patch.object(research.safe,"write_text") as write:
            with self.assertRaisesRegex(sc.SecurityDenied,"emergency_stop"):
                research.literature(QUERY,FOLDER)
            sink.assert_called_once();transport.assert_not_called();write.assert_not_called()
    def test_E20_transport_framing_and_timeout_preserved_no_write(self):
        for err in (sc.SecurityDenied("response_size_limit"),sc.SecurityDenied("response_truncated"),TimeoutError("response_deadline")):
            with patch.object(auth,"tool_sink",return_value=SimpleNamespace(seconds=120)), \
                 patch.object(research,"urlopen",side_effect=err) as transport,patch.object(research.safe,"write_text") as write:
                with self.assertRaises(type(err)) as raised:research.literature(QUERY,FOLDER)
                self.assertIs(raised.exception,err);transport.assert_called_once()
                self.assertEqual(transport.call_args.kwargs,{"timeout":30});write.assert_not_called()
    def test_E21_safe_writer_failure_no_retry(self):
        raw=body([{"title":["valid"]}])
        with patch.object(auth,"tool_sink",return_value=SimpleNamespace(seconds=12)), \
             patch.object(research,"urlopen",return_value=Response(raw)) as transport, \
             patch.object(auth,"recheck",return_value=SimpleNamespace(seconds=12)), \
             patch.object(research.safe,"write_text",side_effect=OSError("fixture disk")) as write:
            with self.assertRaisesRegex(OSError,"fixture disk"):research.literature(QUERY,FOLDER)
            transport.assert_called_once();write.assert_called_once()


class FramedDisclosureFixture(prior.DisclosureTests):
    """Adapt only fixture construction, never historical oracle bodies.

    The original raw suite has a pre-existing wrong workspace path, obsolete
    _revision_edge stub and unframed response. Keep it separately reported.
    Existing exact lineage check extracted from pinned production source, not
    a favorable stub; no full engine/provider import.
    """
    def setUp(self):
        super().setUp()
        bind=patch.object(storage_paths,"workspace_data",return_value=self.path.parent)
        bind.start();self.addCleanup(bind.stop)
        code=(prior.ROOT/"engine.py").read_text(encoding="utf-8")
        tree=ast.parse(code)
        node=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=="_revision_edge")
        exec(compile(ast.Module(body=[node],type_ignores=[]),str(prior.ROOT/"engine.py"),"exec"),
             self.engine.__dict__)
        self.engine.SecurityDenied=sc.SecurityDenied
        self.raw=b'{"message":{"items":[{"title":["fixture"],"DOI":"synthetic"}]}}'
    def fake_open(self,request,timeout):
        # Actual existing socketless wire path plus complete finite framing.
        url=urlsplit(request.full_url)
        c=net._HTTPS(url.hostname);c.sock=self.sock;c._metadata=False
        c.request("GET",url.path+"?"+url.query,headers={**dict(request.header_items()),"Connection":"close"})
        raw=BytesIO(self.raw);headers=Message();headers["Content-Length"]=str(len(self.raw))
        response=SimpleNamespace(headers=headers,status=200,chunked=False,length=len(self.raw),close=Mock())
        def read(n):
            data=raw.read(n);response.length-=len(data);return data
        response.read1=read
        return response

    def test_E22_actual_anchored_disclosure_complete_framing_exact_receipt(self):
        self.raw=body([{"title":["fixture"],"DOI":"10.1234/synthetic","URL":"https://doi.org/10.1234/synthetic",
                        "author":[{"given":MARKER}],"published":{"date-parts":[[2024]]}}])
        receipt=self.approve(query=prior.QUERY);lease,scope=self.admitted()
        rt=self.load("research_tools")
        with scope:
            result=rt.literature(prior.QUERY,self.path.parent)
            with self.assertRaises(sc.SecurityDenied):net.urlopen(Request(receipt["url"],headers=prior.HEADERS))
        self.opener.open.assert_called_once();self.sock.sendall.assert_called_once()
        self.assertTrue(self.sock.sendall.call_args.args[0].startswith(sc.crossref_wire(prior.QUERY)[1]))
        self.safe.write_text.assert_called_once()
        a=json.loads(self.safe.write_text.call_args.args[2])
        self.assertEqual(a["response_sha256"],hashlib.sha256(self.raw).hexdigest())
        self.assertEqual(a["records"][0]["year"],2024)
        self.assertIn("UNVERIFIED_METADATA",result);self.assertNotIn(MARKER,result)
        with closing(host.connect(self.path)) as db:
            approvals=json.loads(db.execute("SELECT crossref_approvals FROM grants WHERE mission=?",(prior.MID,)).fetchone()[0])
        self.assertIs(approvals[0]["consumed"],True)
        self.assertEqual(approvals[0]["execution_id"],lease.execution_id)

    def test_E23_actual_anchored_denied_parse_consumes_disclosure_no_retry(self):
        self.raw=b'{"message":{"items":[{"title":["valid"]},{"title":"wrong"}]}}'
        self.approve();lease,scope=self.admitted();rt=self.load("research_tools")
        with scope:
            with self.assertRaisesRegex(RuntimeError,EXPECTED_ERROR):
                rt.literature(prior.QUERY,self.path.parent)
            with self.assertRaises(sc.SecurityDenied):rt.literature(prior.QUERY,self.path.parent)
        self.safe.write_text.assert_not_called();self.opener.open.assert_called_once();self.sock.sendall.assert_called_once()

    def test_E24_actual_extracted_revision_orphan_negative(self):
        with closing(host.connect(self.path)) as db:
            db.execute("BEGIN IMMEDIATE")
            ledger=sc.SecurityControl.in_transaction(db)
            with self.assertRaisesRegex(sc.SecurityDenied,"classic_revision_orphan"):
                self.engine._revision_edge(ledger,{"id":prior.MID,"revision_id":"not anchored"})
            db.rollback()
        self.opener.open.assert_not_called();self.safe.write_text.assert_not_called()

    def test_E25_real_stop_after_parse_before_write_no_artifact(self):
        import threading
        latch=threading.Event()
        self.approve();_,scope=self.admitted();rt=self.load("research_tools")
        actual=rt._metadata_records
        def parsed(raw):
            records=actual(raw);latch.set();return records
        with patch.object(auth,"is_stopped",side_effect=latch.is_set), \
             patch.object(rt,"_metadata_records",side_effect=parsed):
            with scope:
                with self.assertRaisesRegex(sc.SecurityDenied,"emergency_stop"):
                    rt.literature(prior.QUERY,self.path.parent)
        self.opener.open.assert_called_once();self.sock.sendall.assert_called_once()
        self.safe.write_text.assert_not_called()
