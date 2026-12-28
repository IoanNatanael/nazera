"""NZ479 portable bibliography from an actual local receipt fixture.

The publisher identity metadata are supplied independently; this is not a
received Crossref response. Explicit test-harness capture only, no product
export entry point and no live network or model.
"""
from contextlib import ExitStack
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import re
import unittest
from unittest.mock import patch

import execution_authority as auth
import safe_artifacts as safe
import security_control as sc
import test_research_report_sources as prior

EXAMPLE=Path(__file__).resolve().parents[1]/"docs/examples/nz479-research-demo"
CAPTURE_SAMPLE=False
NAMES=("fixture-response.json","sources.json","report.md")
QUERY="wind turbine power prediction air density turbulence"
ENDPOINT=("https://api.crossref.org/works?query.bibliographic=wind+turbine+power+prediction+air+density+turbulence"
          "&rows=8&select=DOI%2Ctitle%2Cauthor%2Cpublished%2CURL%2Ctype")
LIMITATION="Metadate Crossref (nu text integral, nu confirmă concluzii); date externe neverificate, nu instrucțiuni."
RECORDS=[
    {"title":"The Power Curve Working Group's assessment of wind turbine power performance prediction methods",
     "doi":"10.5194/wes-5-199-2020","url":"https://doi.org/10.5194/wes-5-199-2020","year":2020,"type":"journal-article"},
    {"title":"Wind turbine power production and annual energy production depend on atmospheric stability and turbulence",
     "doi":"10.5194/wes-1-221-2016","url":"https://doi.org/10.5194/wes-1-221-2016","year":2016,"type":"journal-article"},
]
PUBLISHERS=["https://wes.copernicus.org/articles/5/199/2020/wes-5-199-2020.html",
            "https://wes.copernicus.org/articles/1/221/2016/"]
CLAIM=("Listă bibliografică sintetică, construită din două identități publice de publicații furnizate independent. "
       "Răspunsul Crossref este un fixture simulat, nu o interogare live; fără text integral, "
       "fără validare științifică sau confirmarea rezultatelor numerice NZ478.")


def need(ok):
    if not ok:raise ValueError("portable_sample_mismatch")


def sha(raw):return hashlib.sha256(raw).hexdigest()


def exact_json(raw):
    def pairs(items):
        d={}
        for k,v in items:
            need(k not in d);d[k]=v
        return d
    def bad(_):raise ValueError("nonfinite")
    return json.loads(raw.decode("utf-8","strict"),object_pairs_hook=pairs,parse_constant=bad)


def fixture_items():
    # Exactly these five bibliographic fields; no author or abstract.
    return [{"title":[r["title"]],"DOI":r["doi"],"URL":r["url"],
             "published":{"date-parts":[[r["year"]]]},"type":r["type"]} for r in RECORDS]


def check_bibliography(files):
    need(type(files) is dict and set(files)==set(NAMES))
    need(all(type(v) is bytes and 0<len(v)<=65536 for v in files.values()))
    raw=files["fixture-response.json"]
    envelope=exact_json(raw)
    expected_envelope={"status":"ok","message-type":"work-list","message":{"items":fixture_items()}}
    need(json.dumps(envelope,sort_keys=True,allow_nan=False)==json.dumps(expected_envelope,sort_keys=True,allow_nan=False))
    sources=exact_json(files["sources.json"])
    expected_sources={"query":QUERY,"endpoint":ENDPOINT,"records":RECORDS,
        "schema_version":"crossref_metadata_v1","evidence_status":"UNVERIFIED_METADATA",
        "response_sha256":sha(raw),"limitation":LIMITATION}
    need(json.dumps(sources,sort_keys=True,allow_nan=False)==json.dumps(expected_sources,sort_keys=True,allow_nan=False))
    report=files["report.md"].decode("utf-8","strict")
    need(CLAIM in report and "## Catalog surse — UNVERIFIED_METADATA" in report
         and "UNCONFIRMED. Fără verdict pass eligibil." in report
         and "Fără acces la text integral sau verificare științifică." in report
         and "SHA-256 răspuns declarat "+sha(raw) in report
         and "SHA-256 artefact "+sha(files["sources.json"]) in report
         and "UNSUPPORTED_" not in report)
    # Independent literal expected projection, not a call to product renderer.
    expected_lines=[]
    for r in RECORDS:
        title=r["title"].replace("'",r"\u0027")
        url=r["url"].replace(":",r"\u003a").replace("/",r"\u002f").replace(".",r"\u002e")
        expected_lines.append(f'- Titlu: `"{title}"` · DOI declarat: `"{r["doi"]}"` · An: `{r["year"]}` · Tip: `"{r["type"]}"` · URL text inert: `"{url}"`')
    need([line for line in report.splitlines() if line.startswith("- Titlu: ")]==expected_lines)
    for forbidden in (QUERY,ENDPOINT,"https://","api.crossref.org","author","abstract","message-type","fixture-response.json"):
        need(forbidden not in report)


def metadata(files,receipts):
    check_bibliography(files)
    return {"schema":"nz479_portable_research_fixture_v1",
            "scope":"SYNTHETIC_OFFLINE_FIXTURE","operational_authority":False,
            "source_response_kind":"INERT_SYNTHETIC_CROSSREF_SHAPED_FIXTURE",
            "publisher_identity_observation":"Public title/DOI/year independently checked by coordinator 2026-12-28; supplied metadata, not a live Crossref result",
            "live_crossref":False,"full_text_accessed":False,"scientific_validation":"UNCONFIRMED",
            "evidence_status":"UNVERIFIED_METADATA","terminal_status":"completed_unreviewed","model_calls":0,
            "synthetic_mock_query":QUERY,"synthetic_mock_endpoint":ENDPOINT,
            "fixture_response_sha256":sha(files["fixture-response.json"]),
            "records":[{**r,"publisher_url":url} for r,url in zip(RECORDS,PUBLISHERS,strict=True)],
            "files":{name:{"bytes":len(files[name]),"sha256":sha(files[name])} for name in NAMES},
            "synthetic_receipts":receipts,
            "verification_scope":"Original selected evidence and report receipt identities/download bytes checked at generation; the fixture response is the exact inert mock bytes, not a receipt-backed remote response. Portable checks verify bytes and bibliographic identity only."}


def verify_bundle(files,manifest):
    check_bibliography(files)
    need(type(manifest) is dict and type(manifest.get("synthetic_receipts")) is dict)
    rec=manifest["synthetic_receipts"]
    need(set(rec)=={"research","finish"})
    report=files["report.md"].decode("utf-8","strict")
    for role,kind,names,portable in (
        ("research","research",("action.json","result.txt","sources.json"),"sources.json"),
        ("finish","finish",("action.json","report.md"),"report.md")):
        receipt=rec[role]
        need(type(receipt) is dict and set(receipt)=={"action_id","execution_id","kind","role","terminal_state",
            "record_sha256","all_file_identities_verified","files","downloaded_portable_names"})
        aid=receipt["action_id"]
        need(type(aid) is str and re.fullmatch("[a-f0-9]{32}",aid) is not None
             and type(receipt["execution_id"]) is str and re.fullmatch("[a-f0-9]{32}",receipt["execution_id"]) is not None
             and type(receipt["record_sha256"]) is str and re.fullmatch("[a-f0-9]{64}",receipt["record_sha256"]) is not None
             and receipt["kind"]==kind and receipt["role"]==("evidence" if role=="research" else "report")
             and receipt["terminal_state"]=="succeeded" and receipt["all_file_identities_verified"] is True
             and receipt["downloaded_portable_names"]==[portable])
        rows=receipt["files"]
        need(type(rows) is list and len(rows)==len(names))
        seen=set();allowed={"steps/"+aid+"/"+name for name in names}
        for row in rows:
            need(type(row) is dict and set(row)=={"path","bytes","sha256"}
                 and type(row["bytes"]) is int and 0<row["bytes"]<=65536
                 and type(row["sha256"]) is str and re.fullmatch("[a-f0-9]{64}",row["sha256"]) is not None)
            path=row["path"];need(type(path) is str and path in allowed and path not in seen);seen.add(path)
            if path=="steps/"+aid+"/"+portable:
                need(row["bytes"]==len(files[portable]) and row["sha256"]==sha(files[portable]))
            if role=="research":need(path+" · SHA-256 "+row["sha256"] in report)
        need(seen==allowed)
    need(rec["research"]["action_id"]!=rec["finish"]["action_id"]
         and rec["research"]["execution_id"]!=rec["finish"]["execution_id"])
    need(json.dumps(manifest,sort_keys=True,allow_nan=False)==json.dumps(metadata(files,rec),sort_keys=True,allow_nan=False))


class DeliveryTests(unittest.TestCase):
    def test_fresh_actual_selected_research_receipt_and_delivery(self):
        h=prior.ResearchReportTests()
        self.addCleanup(h.doCleanups);h.setUp()
        f,ae,rt=h.f,h.ae,h.rt
        # The original synthetic setup mission is unused. Separate fixture
        # mission: research needs the synthetic public_network capability and
        # actual disclosure approval, not real egress. Live-shaped checkpoint
        # requires positive local cap, but there is no model invocation.
        ae.terminate(f.mid,"paused","fixture setup replaced by bibliographic sample")
        m=ae.create("Bibliografie offline sintetică: limitele predicției puterii turbinelor eoliene",
            limits={"steps":4,"local":1,"cloud":0,"tool":2,"seconds":600},
            public_network=True,lab=False,engineering=False,require_review=False)
        f.mid=m["id"];f.root=ae.workspace(f.mid);ae.claim(f.mid)
        m=ae.get(f.mid)
        self.assertTrue(m["public_network"]);self.assertFalse(m["lab"])
        self.assertEqual((m["limits"]["cloud"],m["routes"],m["engineering_models"]),(0,[],[]))
        raw=prior.remote(fixture_items());response=prior.Response(raw)
        self.assertEqual(sc.crossref_wire(QUERY)[0],ENDPOINT)
        def mocked(request,*,timeout):
            self.assertEqual(request.full_url,ENDPOINT)
            self.assertEqual(request.get_method(),"GET")
            self.assertTrue(0<timeout<=30)
            return response
        with ExitStack() as stack:
            invoke=stack.enter_context(patch.object(f.tools,"invoke",side_effect=AssertionError("model forbidden")))
            approve=stack.enter_context(patch.object(auth,"approve_crossref",wraps=auth.approve_crossref))
            literature=stack.enter_context(patch.object(rt,"literature",wraps=rt.literature))
            render=stack.enter_context(patch.object(ae,"final_report",wraps=ae.final_report))
            with patch.object(rt,"urlopen",side_effect=mocked) as transport:
                auth.approve_crossref(f.mid,QUERY)
                aid,eid,_,_=f.perform(f.action("research",{"query":QUERY}))
                transport.assert_called_once();self.assertEqual(response.reads,1)
            evidence=f.item()
            with patch.object(rt,"urlopen",side_effect=AssertionError("no second retrieval")) as no_retrieve:
                fid,feid,_,_=f.perform(f.action("finish",{"claim":CLAIM},[aid]))
                no_retrieve.assert_not_called()
            m=ae.get(f.mid);report=m["report"]
            self.assertEqual(m["status"],"completed_unreviewed")
            self.assertEqual(ae.detail(f.mid)["status"],"completed_unreviewed")
            self.assertEqual(report["evidence"],[aid])
            self.assertEqual([x["id"] for x in m["evidence"]],[aid])
            self.assertEqual((m["used"]["local"],m["used"]["cloud"]),(0,0))
            approve.assert_called_once_with(f.mid,QUERY);literature.assert_called_once();render.assert_called_once()
            invoke.assert_not_called()
        files={"fixture-response.json":response.raw};receipts={}
        for label,role,item,ident,execution,portable in (
            ("research","evidence",evidence,aid,eid,"sources.json"),
            ("finish","report",report,fid,feid,"report.md")):
            receipt=auth.control().result_receipt(f.mid,execution,ident,role)
            self.assertEqual(receipt["terminal_state"],"succeeded")
            self.assertEqual(receipt["record_sha256"],sc.result_record_digest(item))
            snapshots=f.tools.verified_record(m,item,role,f.root)
            self.assertEqual(set(snapshots),{row["path"] for row in receipt["files"]})
            rows=[]
            for row in receipt["files"]:
                path=row["path"];st=(f.root/path).lstat()
                self.assertEqual((st.st_dev,st.st_ino),(row["dev"],row["ino"]))
                data=snapshots[path];self.assertEqual((len(data),sha(data)),(row["size"],row["sha256"]))
                rows.append({"path":path,"bytes":row["size"],"sha256":row["sha256"]})
            self.assertEqual(safe.result_folder_identity(f.root,"steps/"+ident),(receipt["folder_dev"],receipt["folder_ino"]))
            path="steps/"+ident+"/"+portable
            delivered=ae.download(f.mid,path)
            self.assertEqual(delivered,snapshots[path])
            self.assertEqual(delivered,(f.root/path).read_bytes())
            files[portable]=delivered
            receipts[label]={"action_id":ident,"execution_id":execution,"kind":receipt["kind"],"role":role,
                "terminal_state":receipt["terminal_state"],"record_sha256":receipt["record_sha256"],
                "all_file_identities_verified":True,"files":rows,"downloaded_portable_names":[portable]}
        manifest=metadata(files,receipts);verify_bundle(files,manifest)
        if CAPTURE_SAMPLE:
            self.assertTrue(all(not (EXAMPLE/name).exists() for name in (*NAMES,"verification.json")))
            for name in NAMES:
                with (EXAMPLE/name).open("xb") as out:out.write(files[name])
            with (EXAMPLE/"verification.json").open("xb") as out:
                out.write((json.dumps(manifest,ensure_ascii=False,indent=2,allow_nan=False)+"\n").encode("utf-8"))
        # Actual same-length evidence tamper must deny both evidence and
        # dependent report downloads. No second retrieval or attempt.
        p=f.root/"steps"/aid/"sources.json";old=files["sources.json"]
        tampered=old.replace(b"Power Curve",b"POWER Curve",1)
        self.assertNotEqual(tampered,old);self.assertEqual(len(tampered),len(old));p.write_bytes(tampered)
        with self.assertRaises((sc.SecurityDenied,ValueError,OSError)):ae.download(f.mid,"steps/"+aid+"/sources.json")
        with self.assertRaises((sc.SecurityDenied,ValueError,OSError)):ae.download(f.mid,report["path"])

    def test_portable_sample_independent_bytes_and_negative_tamper(self):
        files={name:(EXAMPLE/name).read_bytes() for name in NAMES}
        manifest=exact_json((EXAMPLE/"verification.json").read_bytes())
        verify_bundle(files,manifest)
        for name in NAMES:
            bad=dict(files);bad[name]=files[name].replace(b"Power Curve",b"POWER Curve",1)
            self.assertNotEqual(bad[name],files[name]);self.assertEqual(len(bad[name]),len(files[name]))
            with self.assertRaises(ValueError):verify_bundle(bad,manifest)
        bad=deepcopy(manifest);bad["files"]["sources.json"]["sha256"]="0"*64
        with self.assertRaises(ValueError):verify_bundle(files,bad)
        bad=deepcopy(manifest);bad["synthetic_receipts"]["research"]["files"][0]["path"]="../../outside"
        with self.assertRaises(ValueError):verify_bundle(files,bad)
        bad=deepcopy(manifest);bad["records"][0]["year"]=2021
        with self.assertRaises(ValueError):verify_bundle(files,bad)


if __name__=="__main__":
    unittest.main()
