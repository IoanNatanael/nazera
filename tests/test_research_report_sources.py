"""NZ447: real anchored fixture receipts, no provider, model or live profile.

Valid current sources use the actual pinned NZ446 literature writer with a
bounded fake response. Historical/malformed fixtures are captured and sealed
through the original host transaction to exercise the consumer, not by
forging a favorable verified_record/evidence_rows response.
"""
from contextlib import closing
from copy import deepcopy
import hashlib
import importlib.util
import json
from pathlib import Path
import unittest
from unittest.mock import patch
import uuid

import test_artifact_provenance as provenance
import execution_authority as auth
import safe_artifacts as safe
import security_control as sc
import security_state as host

MARKER_QUERY="PRIVATEAPPROVEDQUERY"
MARKER_AUTHOR="DISCARDEDAUTHORFIXTURE"
MARKER_ABSTRACT="DISCARDEDABSTRACTFIXTURE"
CLAIM="synthetic unconfirmed conclusion"
ROOT=Path(__file__).resolve().parents[1]


def remote(items):
    return json.dumps({"status":"ok","message-type":"work-list","message":{"items":items}},
                      ensure_ascii=False,allow_nan=False).encode("utf-8")


class Response:
    def __init__(self,raw):self.raw=raw;self.reads=0
    def __enter__(self):return self
    def __exit__(self,*args):pass
    def read(self,limit):
        self.reads+=1
        if limit!=2_000_000:raise AssertionError("unexpected read bound")
        return self.raw


class ResearchReportTests(unittest.TestCase):
    def setUp(self):
        self.f=provenance.ProvenanceTests()
        self.addCleanup(self.f.doCleanups);self.f.setUp()
        self.ae=self.f.ae;self.tools=self.f.tools
        spec=importlib.util.spec_from_file_location("nz447_exact_research",ROOT/"research_tools.py")
        self.rt=importlib.util.module_from_spec(spec);spec.loader.exec_module(self.rt)
        self.tools.research_tools=self.rt
        self.seq=0
    @property
    def mid(self):return self.f.mid
    @property
    def root(self):return self.f.root
    def query(self):
        self.seq+=1;return MARKER_QUERY+str(self.seq)
    def action(self,ids):return self.f.action("finish",{"claim":CLAIM},ids)
    def current(self,items,refs=()):
        query=self.query();raw=remote(items);response=Response(raw)
        auth.approve_crossref(self.mid,query)
        action=self.f.action("research",{"query":query},refs)
        # Exact producer, actual tool_sink and authority recheck; fake transport
        # only. Real capture, files, manifest, terminal result receipt.
        with patch.object(self.rt,"urlopen",return_value=response) as url:
            ident,execution,result,capture=self.f.perform(action)
        url.assert_called_once();self.assertEqual(response.reads,1)
        self.assertEqual(url.call_args.args[0].full_url,sc.crossref_wire(query)[0])
        item=self.f.item();receipt=auth.control().result_receipt(self.mid,execution,ident,"evidence")
        self.assertEqual(receipt["terminal_state"],"succeeded")
        self.assertEqual(receipt["kind"],"research")
        self.assertEqual(receipt["record_sha256"],sc.result_record_digest(item))
        artifact=(self.root/"steps"/ident/"sources.json").read_bytes()
        row=next(r for r in receipt["files"] if r["path"].endswith("/sources.json"))
        self.assertEqual(row["sha256"],hashlib.sha256(artifact).hexdigest())
        self.assertEqual(json.loads(artifact)["response_sha256"],hashlib.sha256(raw).hexdigest())
        return ident,hashlib.sha256(artifact).hexdigest(),hashlib.sha256(raw).hexdigest()
    def historical(self,raw,*,query=None,name="sources.json",refs=()):
        """Synthetic already-delivered artifact fixture; same real receipt
        capture/admission/finalization, no network effect. Deliberately may
        contain an older or malformed payload not producible by NZ446.
        """
        query=query or self.query()
        auth.approve_crossref(self.mid,query)
        a=self.f.action("research",{"query":query},refs)
        ident,m=self.f.pending(a)
        with safe.capture_result(self.root,self.mid,ident) as capture:
            safe.write_text(self.root,"steps/"+ident+"/action.json",self.ae.dump(self.ae.journal.action_summary(a)),exclusive=True)
            folder=self.root/"steps"/ident
            m=self.ae.admit_action(self.mid,a);f=m["inflight"]
            execution=f["security_execution"]
            with auth.scope(self.mid,execution,"research","crossref",f["security_seconds"],args=a,refs=a["evidence"]):
                safe.bind_result_execution(self.mid,execution,ident)
                auth.tool_sink("research","crossref",{"query":query})
                if raw is not None:safe.write_snapshot(folder,name,raw,exclusive=True)
                safe.write_text(folder,"result.txt","synthetic historical metadata only",exclusive=True)
                result={"summary":"synthetic historical metadata only","files":self.tools.manifest(self.root,folder),"usage":{}}
        self.ae.finish_action(self.mid,ident,result=result,capture=capture)
        item=self.f.item();r=auth.control().result_receipt(self.mid,execution,ident,"evidence")
        self.assertEqual(r["record_sha256"],sc.result_record_digest(item))
        return ident
    def source_doc(self,query,records,**kw):
        doc={"query":query,"endpoint":sc.crossref_wire(query)[0],"records":records,
             "schema_version":"crossref_metadata_v1","evidence_status":"UNVERIFIED_METADATA",
             "response_sha256":"a"*64,"limitation":self.rt._CROSSREF_LIMITATION}
        doc.update(kw);return json.dumps(doc,ensure_ascii=False).encode("utf-8")
    @staticmethod
    def record(title="fixture title",doi="10.1234/fixture",url=None,year=2024,kind="journal-article"):
        return dict(title=title,doi=doi,url=url,year=year,type=kind)
    def finish(self,ids,*,terminal=True,watch=False):
        actual=self.ae.final_report
        observed={}
        def render(m,a,root,folder):
            with patch.object(self.tools,"evidence_rows",wraps=self.tools.evidence_rows) as rows, \
                 patch.object(safe,"read_snapshot",wraps=safe.read_snapshot) as reads, \
                 patch.object(self.tools,"invoke",side_effect=AssertionError("no model")) as invoke, \
                 patch.object(self.rt,"urlopen",side_effect=AssertionError("no network")) as network:
                result=actual(m,a,root,folder)
                invoke.assert_not_called();network.assert_not_called()
                observed["rows"]=rows.call_count
                observed["paths"]=[call.args[1] for call in reads.call_args_list]
                observed["m"]=deepcopy(m)
                return result
        with patch.object(self.ae,"final_report",side_effect=render):
            ident,execution,result,capture=self.f.perform(self.action(ids),finish=terminal)
        raw=(self.root/"steps"/ident/"report.md").read_bytes()
        self.assertEqual(observed["rows"],1)
        if terminal:
            m=self.ae.get(self.mid);report=m["report"]
            self.assertEqual(m["status"],"completed_unreviewed")
            receipt=auth.control().result_receipt(self.mid,execution,ident,"report")
            row=next(f for f in receipt["files"] if f["path"].endswith("/report.md"))
            self.assertEqual(row["sha256"],hashlib.sha256(raw).hexdigest())
            self.assertEqual(receipt["record_sha256"],sc.result_record_digest(report))
            self.assertEqual((row["sha256"],row["size"]),(report["sha256"],report["bytes"]))
            self.assertEqual(self.ae.download(self.mid,report["path"]),raw)
        return raw.decode("utf-8"),ident,execution,result,capture,observed
    @staticmethod
    def section(report):
        return report.split("## Catalog surse — UNVERIFIED_METADATA",1)[1].split("## Review",1)[0]
    def denied_render(self,m,ids,reason=None):
        folder=self.root/"unused-report"
        with patch.object(safe,"write_text",side_effect=AssertionError("no report write")) as write, \
             patch.object(self.rt,"urlopen",side_effect=AssertionError("no network")) as url:
            with self.assertRaises((sc.SecurityDenied,ValueError,KeyError,OSError)) as err:
                self.ae.final_report(m,self.action(ids),self.root,folder)
            if reason:self.assertIn(reason,str(err.exception))
            write.assert_not_called();url.assert_not_called()
        self.assertFalse(folder.exists())

    def test_R01_current_exact_receipt_selected_only_and_no_duplicate_reads(self):
        parent=self.current([{"title":["PARENTUNSELECTED"],"DOI":"synthetic"}])[0]
        selected,artifact,digest=self.current([{"title":["SELECTEDTITLE"],"DOI":"10.1234/fixture",
             "URL":"https://doi.org/10.1234/fixture","published":{"date-parts":[[2024]]},
             "type":"journal-article","author":[{"given":MARKER_AUTHOR}],"abstract":MARKER_ABSTRACT}],refs=[parent])
        unrelated=self.current([{"title":["UNRELATEDTITLE"]}])[0]
        report,_,_,_,_,seen=self.finish([selected])
        section=self.section(report)
        for v in (selected,artifact,digest,"SELECTEDTITLE","10.1234/fixture","2024","journal-article"):
            self.assertIn(v,section)
        for v in (parent,unrelated,"PARENTUNSELECTED","UNRELATEDTITLE",MARKER_QUERY,MARKER_AUTHOR,MARKER_ABSTRACT,
                  "api.crossref.org","https://"):
            self.assertNotIn(v,section)
        self.assertEqual(seen["paths"].count(f"steps/{selected}/sources.json"),1)
        self.assertEqual(seen["paths"].count(f"steps/{parent}/sources.json"),1) # coverage ancestry only
        self.assertNotIn(f"steps/{unrelated}/sources.json",seen["paths"])
        self.assertIn("UNCONFIRMED. Fără verdict pass eligibil.",report)
    def test_R02_selected_order_sparse_and_synthetic_doi_not_origin(self):
        first,_,_=self.current([{"title":["FIRSTTITLE"],"DOI":"synthetic"}])
        second,_,_=self.current([{"title":["SECONDTITLE"],"published":{"date-parts":[[2023]]}}])
        report,*_=self.finish([second,first])
        section=self.section(report)
        self.assertLess(section.index("SECONDTITLE"),section.index("FIRSTTITLE"))
        self.assertIn('DOI declarat: `"synthetic"` (marcaj sintetic, nu DOI)',section)
        self.assertIn("An: lipsă",section);self.assertIn("Tip: lipsă",section);self.assertIn("URL text inert: lipsă",section)
        self.assertEqual(self.tools.integrity.document_origins([{"doi":"synthetic"}]),[])
    def test_R03_literal_markdown_html_url_and_fence_inert(self):
        title='<script>alert(1)</script> [link](https://evil.example) **bold** ``` &'
        ident,_,_=self.current([{"title":[title],"DOI":"10.1234/fixture","URL":"https://doi.org/10.1234/fixture"}])
        report,*_=self.finish([ident]);section=self.section(report)
        for forbidden in ("<script>","</script>","[link]","**bold**","```","https://","evil.example)"):
            self.assertNotIn(forbidden,section)
        self.assertIn(r'\u003cscript\u003e',section)
        self.assertIn(r'\u0060\u0060\u0060',section)
        self.assertIn(r'https\u003a\u002f\u002fdoi\u002eorg',section)
        self.assertIn("10.1234/fixture",section)
    def test_R04_legacy_receipt_explicit_unsupported_no_values(self):
        raw=json.dumps({"query":"LEGACYPRIVATEQUERY","endpoint":"https://example.test/secret",
                         "records":[{"title":"LEGACYTITLE","doi":"10.1234/legacy"}]}).encode()
        ident=self.historical(raw)
        report,*_=self.finish([ident]);section=self.section(report)
        self.assertIn("UNSUPPORTED_SCHEMA_OR_LEGACY",section);self.assertIn(hashlib.sha256(raw).hexdigest(),section)
        for v in ("LEGACYPRIVATEQUERY","LEGACYTITLE","10.1234/legacy","example.test","SHA-256 răspuns declarat "):
            self.assertNotIn(v,section)
    def test_R05_missing_exact_source_path_no_fallback_to_nested_artifact(self):
        missing=self.historical(None)
        nested=self.historical(b'{"records":[{"title":"NESTEDPRIVATESOURCE"}]}',name="nested/sources.json")
        report,*_=self.finish([missing,nested]);section=self.section(report)
        self.assertEqual(section.count("UNSUPPORTED_MISSING"),2)
        self.assertIn(missing,section);self.assertIn(nested,section)
        self.assertNotIn("NESTEDPRIVATESOURCE",section);self.assertNotIn("SHA-256 răspuns declarat ",section)
    def test_R06_malformed_receipt_verified_json_duplicate_and_bad_fields(self):
        q=self.query()
        duplicate=b'{"schema_version":"crossref_metadata_v1","schema_version":"crossref_metadata_v1","records":[{"title":"DUPLICATEMARKER"}]}'
        a=self.historical(duplicate,query=q)
        q=self.query();raw=self.source_doc(q,[self.record(title="BADFIELDMARKER",year=True)])
        b=self.historical(raw,query=q)
        q=self.query();c=self.historical(self.source_doc(q,[self.record(title="BADURLMARKER",url="javascript:alert(1)")]),query=q)
        report,*_=self.finish([a,b,c]);section=self.section(report)
        self.assertEqual(section.count("UNSUPPORTED_SCHEMA_OR_LEGACY"),3)
        for v in ("DUPLICATEMARKER","BADFIELDMARKER","BADURLMARKER","javascript","SHA-256 răspuns declarat "):
            self.assertNotIn(v,section)
    def test_R07_invalid_response_pin_unknown_fields_and_action_query_mismatch(self):
        q=self.query();a=self.historical(self.source_doc(q,[self.record("BADDIGESTMARKER")],response_sha256="not a hash"),query=q)
        q=self.query();b=self.historical(self.source_doc(q,[{**self.record("UNKNOWNFIELDMARKER"),"author":"HIDDENAUTHOR"}]),query=q)
        q=self.query();other=self.query();c=self.historical(self.source_doc(other,[self.record("MISMATCHEDQUERYMARKER")]),query=q)
        report,*_=self.finish([a,b,c]);section=self.section(report)
        self.assertEqual(section.count("UNSUPPORTED_SCHEMA_OR_LEGACY"),3)
        for v in ("BADDIGESTMARKER","UNKNOWNFIELDMARKER","HIDDENAUTHOR","MISMATCHEDQUERYMARKER","SHA-256 răspuns declarat "):
            self.assertNotIn(v,section)
    def test_R08_oversize_anchored_artifact_marked_without_parsing(self):
        raw=b'{"title":"OVERSIZEMARKER","padding":"'+b"x"*(128*1024)+b'"}'
        ident=self.historical(raw)
        with patch.object(self.rt,"_metadata_json",side_effect=AssertionError("must not parse oversized artifact")) as parse:
            report,*_=self.finish([ident]);parse.assert_not_called()
        section=self.section(report)
        self.assertIn("UNSUPPORTED_SIZE",section);self.assertIn(hashlib.sha256(raw).hexdigest(),section)
        self.assertNotIn("OVERSIZEMARKER",section)
    def test_R09_actual_same_size_source_bytes_changed_no_report_write(self):
        ident,_,_=self.current([{"title":["original title"]}])
        p=self.root/"steps"/ident/"sources.json";raw=p.read_bytes()
        changed=raw.replace(b"original",b"modified")
        self.assertEqual(len(changed),len(raw));self.assertNotEqual(changed,raw);p.write_bytes(changed)
        self.denied_render(self.ae.get(self.mid),[ident])
    def test_R10_actual_file_identity_replacement_same_bytes_no_report(self):
        ident,_,_=self.current([{"title":["same bytes"]}])
        p=self.root/"steps"/ident/"sources.json";raw=p.read_bytes()
        replacement=p.with_name("replacement");replacement.write_bytes(raw);replacement.replace(p)
        self.denied_render(self.ae.get(self.mid),[ident])
    def test_R11_unanchored_or_changed_record_refused_no_report(self):
        ident,_,_=self.current([{"title":["current"]}])
        m=self.ae.get(self.mid);forged=deepcopy(m);forged["evidence"][-1]["summary"]="changed"
        self.denied_render(forged,[ident])
        forged=deepcopy(m);forged["evidence"][-1].pop("execution_id")
        self.denied_render(forged,[ident])
        self.denied_render(m,["f"*32])
    def test_R12_other_mission_genuine_receipt_never_read_in_selected_scope(self):
        first,_,_=self.current([{"title":["FIRSTMISSION"]}])
        original_mid,original_root=self.mid,self.root
        self.ae.terminate(original_mid,"paused","fixture switch")
        second=self.ae.create("other isolated mission",public_network=True,limits={"steps":12,"tool":10,"seconds":600})
        self.ae.claim(second["id"]);self.f.mid=second["id"];self.f.root=self.ae.workspace(self.mid)
        try:
            foreign,_,_=self.current([{"title":["FOREIGNMISSIONTITLE"]}])
            foreign_item=deepcopy(self.f.item())
            receipt=auth.control().result_receipt(self.mid,foreign_item["execution_id"],foreign,"evidence")
            self.assertEqual(receipt["mission_id"],self.mid)
        finally:self.f.mid=original_mid;self.f.root=original_root
        m=self.ae.get(original_mid);m["evidence"].append(foreign_item)
        with patch.object(safe,"read_snapshot",wraps=safe.read_snapshot) as read:
            self.denied_render(m,[foreign])
            read.assert_not_called()
        self.assertIn(first,[x["id"] for x in m["evidence"]])
    def test_R13_terminal_recheck_source_drift_no_report_receipt(self):
        ident,_,_=self.current([{"title":["before terminal"]}])
        report,finish,execution,result,capture,_=self.finish([ident],terminal=False)
        self.assertIn("before terminal",report)
        p=self.root/"steps"/ident/"sources.json";raw=p.read_bytes();p.write_bytes(raw.replace(b"before",b"AFTER!"))
        with self.assertRaises((sc.SecurityDenied,ValueError,OSError)):
            self.ae.finish_action(self.mid,finish,result=result,capture=capture)
        self.assertEqual(auth.control().state(execution),"started")
        self.assertIsNone(self.ae.get(self.mid)["report"])
        with self.assertRaises(sc.SecurityDenied):auth.control().result_receipt(self.mid,execution,finish,"report")
    def test_R14_terminal_rollback_report_hash_no_receipt(self):
        ident,_,_=self.current([{"title":["rollback fixture"]}])
        _,finish,execution,result,capture,_=self.finish([ident],terminal=False)
        with patch.object(self.ae,"save",side_effect=RuntimeError("fixture rollback")):
            with self.assertRaisesRegex(RuntimeError,"fixture rollback"):
                self.ae.finish_action(self.mid,finish,result=result,capture=capture)
        self.assertIsNone(self.ae.get(self.mid)["report"])
        self.assertEqual(auth.control().state(execution),"started")
        with self.assertRaises(sc.SecurityDenied):auth.control().result_receipt(self.mid,execution,finish,"report")
    def test_R15_required_review_never_relaxed_for_research(self):
        ident,_,_=self.current([{"title":["not scientific proof"]}])
        self.f.checkpoint(lambda m:m.update(require_review=True))
        self.denied_render(self.ae.get(self.mid),[ident],"Review invalid")
    def test_R16_total_record_and_selected_bounds_48_valid(self):
        ids=[]
        for i in range(6):
            ident,_,_=self.current([{"title":[f"source {i}-{n}"]} for n in range(8)])
            ids.append(ident)
        self.denied_render(self.ae.get(self.mid),ids+[ids[0]],"evidence_limit_or_duplicate")
        report,*_=self.finish(ids);section=self.section(report)
        self.assertEqual(section.count("- Titlu:"),48)
        self.assertLessEqual(len(section.encode("utf-8")),self.ae._REPORT_SOURCE_SECTION_LIMIT)
    def test_R17_total_byte_cap_hold_no_partial_field_or_report(self):
        ids=[self.current([{"title":["A"*4096]} for _ in range(8)])[0] for _ in range(2)]
        self.denied_render(self.ae.get(self.mid),ids,"research_source_section_limit")
    def test_R18_nonresearch_exact_legacy_report_bytes_and_two_value_contract(self):
        ident,_,_,_=self.f.perform()
        report,_,_,result,_,seen=self.finish([ident])
        m=seen["m"];item=next(x for x in m["evidence"] if x["id"]==ident)
        expected=['# '+m['title'],'## Obiectiv',m['goal'],'## Concluzie propusă',CLAIM,'## Dovezi cu hash verificat',
                  '- '+ident+' · '+item['kind']+' · '+str(item.get('route') or 'instrument determinist')]
        expected += ['  - '+row['path']+' · SHA-256 '+row['sha256'] for row in item['files']]
        expected+=['## Review','UNCONFIRMED. Fără verdict pass eligibil.','## Limite',
                  'Integritatea fișierelor nu demonstrează corectitudinea științifică. Review AI nu este validare experimentală. Calculele depind de date și ipoteze.',
                  'Acțiuni incerte anterioare: '+str(len(m['uncertain']))+'. Resurse rezervate: '+self.ae.dump(m['used'])]
        self.assertEqual(report,'\n\n'.join(expected));self.assertNotIn("Catalog surse",report)
        self.assertEqual(self.ae._finish_inputs(m,CLAIM,[ident],self.root),(None,result["finish_binding"]))

    def test_R19_actual_ledger_receipt_tamper_no_new_report(self):
        import sqlite3
        ident,_,_=self.current([{"title":["RECEIPTTAMPERMARKER"]}])
        m=self.ae.get(self.mid);execution=m["evidence"][-1]["execution_id"]
        anchor=host.anchor_path(self.f.path).read_bytes()
        with closing(sqlite3.connect(self.f.path)) as db,db:
            db.execute("UPDATE executions SET result_binding=NULL WHERE id=?",(execution,))
        self.assertEqual(host.anchor_path(self.f.path).read_bytes(),anchor)
        self.denied_render(m,[ident])

    def test_R20_failed_research_diagnostic_receipt_not_selected_as_evidence(self):
        query=self.query();auth.approve_crossref(self.mid,query)
        response=Response(remote([{"title":["FAILEDRESEARCHMARKER"]}]))
        with patch.object(self.rt,"urlopen",return_value=response):
            ident,execution,_,_=self.f.perform(self.f.action("research",{"query":query}),err="fixture failure")
        m=self.ae.get(self.mid);self.assertEqual(m["evidence"],[])
        row=m["diagnostics"][-1]
        receipt=auth.control().result_receipt(self.mid,execution,ident,"diagnostic")
        self.assertEqual(receipt["terminal_state"],"failed")
        m["evidence"].append(row)
        self.denied_render(m,[ident])

    def test_R21_durable_stop_after_prepare_no_success_report(self):
        ident,_,_=self.current([{"title":["STOPBOUNDARY"]}])
        _,finish,execution,result,capture,_=self.finish([ident],terminal=False)
        auth.control().emergency_stop()
        try:self.ae.finish_action(self.mid,finish,result=result,capture=capture)
        except sc.SecurityDenied:pass
        self.assertIsNone(self.ae.get(self.mid)["report"])
        self.assertNotEqual(auth.control().state(execution),"succeeded")
        with self.assertRaises(sc.SecurityDenied):auth.control().result_receipt(self.mid,execution,finish,"report")
